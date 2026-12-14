"""Reader specificity checks. Each alteration starts from an accepted record."""
import copy
import gzip
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reader
from model import Invalid, canonical, digest, inspect, parse, require, sha, validate_request

outcomes = {}


def reject(name, wanted, function):
    try:
        function()
    except Invalid as exc:
        require(str(exc)==wanted, name+"/"+str(exc))
        outcomes[name]=str(exc)
        return
    raise Invalid("unexpected acceptance/"+name)


def exercise(root, dest):
    reader.manifest(root)
    baseline={}
    for (trial,expected),trace in zip(reader.planned(root),reader.rows(root/"traces.gz"),strict=True):
        if trial["Id"] in ("C23-clean","C24-clean","C03-clean","C29-visible-ok"):
            reader.check(trial,trace,expected)
            baseline[trial["Id"]]=(trial,expected,trace)
    require(len(baseline)==4,"missing-twin")

    def mutation(name, case, edit, diagnostic):
        trial,expected,trace=copy.deepcopy(baseline[case])
        edit(trace)
        # Check the semantic reader directly on canonical altered bytes,
        # independently of the transport checksum.
        raw=canonical(trace)
        with gzip.GzipFile(dest/(name+".gz"),"wb",mtime=0) as data:
            data.write(raw.encode())
        reject(name,diagnostic,lambda:reader.check(trial,parse(raw),expected))

    mutation("barrier","C29-visible-ok",lambda x:x["Recovery"]["Barriers"].pop(2),"reconstruction-or-barrier")
    mutation("double-issue","C24-clean",lambda x:x["Attempts"][-1].update(Issued=True),"publication-or-delivery/t5")
    mutation("missing-sync","C23-clean",lambda x:x["Attempts"][-1]["Actions"].remove("C/durable"),"publication-or-delivery/t3")
    mutation("post-release-revival","C24-clean",lambda x:x["End"]["Receipts"].append(x["End"]["Receipts"][2]),"post-probe-state")
    mutation("silent-skip","C03-clean",lambda x:x["Attempts"][5].update(Delivered=False),"publication-or-delivery/t6")

    # Rebuild both commitment hashes for a forged denial. Neither chain
    # nor the transport layer can be the reason for the policy rejection.
    v=copy.deepcopy(baseline["C23-clean"][2]["Recovery"]["Captured"])
    require(not inspect(v)[1],"intact-pair")
    m=v["Media"]
    h,p,c=map(parse,(m["History"][-1],*m["Anchor"][-2:]))
    for obj in (h,p,c):
        obj["Reason"]="busy"
    p["Head"]=c["Head"]=sha(h)
    c["Parent"]=sha(p)
    m["History"][-1]=canonical(h)
    m["Anchor"][-2:]=map(canonical,(p,c))
    require(digest(m["History"][-1])==p["Head"]==c["Head"] and digest(m["Anchor"][-2])==c["Parent"],"rehashed links")
    (dest/"forged.json").write_text(canonical(v))
    require(inspect(v)[1]=="decision","rehashed disposition")
    outcomes["forged-disposition"]="decision"

    duplicate=copy.deepcopy(baseline["C23-clean"][2]["Recovery"]["Captured"])
    duplicate["Receipts"].append(duplicate["Receipts"][-1].copy())
    require(inspect(parse(canonical(duplicate)))[1]=="foreign-or-repeated-receipt","duplicate-grant-receipt")
    outcomes["duplicate-grant-receipt"]="foreign-or-repeated-receipt"
    (dest/"duplicate.json").write_text(canonical(duplicate))

    trial=baseline["C23-clean"][0]
    require(sha(trial["Bind"])=="93583d487ba3131d064ee660e11283234c8352b3c47b15a21a960ab632ed3e75","genesis vector")
    request=trial["Requests"][-1]
    validate_request(request)
    require(sha(request)=="d91c1b4b88fae75bd2e23cdaffdbccc123e5fea4e78d04f89c61955c053c8431","request vector")
    for label,wrong,diag in [
            ("version",dict(request,Version=2),"version"),
            ("unknown",dict(request,Extra=0),"fields"),
            ("implicit",{k:v for k,v in request.items() if k!="Budget"},"fields"),
            ("bool-counter",dict(request,At=True),"counter")]:
        reject(label,diag,lambda:validate_request(wrong))
    for text,diag in [('{"a":1,"a":2}',"duplicate-key"),('{"b":0,"a":0}',"noncanonical"),
                      ("1.0","counter"),("-1","counter"),("9223372036854775808","counter"),
                      ('"π"',"non-ascii"),('0 ',"noncanonical")]:
        reject("parse-"+str(len(outcomes)),diag,lambda:parse(text))

    # The live verifier answers the same snapshot with a refusal and survives.
    served=reader.verify_snapshot(parse(canonical(duplicate)))
    require(served["Reason"]=="foreign-or-repeated-receipt" and not served["Witness"],"served-receipt-refusal")
    outcomes["served-duplicate-receipt"]=served["Reason"]

    copy_root=dest/"transport"
    shutil.copytree(root,copy_root)
    reader.manifest(copy_root)
    extra=copy_root/"extra"
    extra.write_bytes(b"")
    reject("extra","file-set",lambda:reader.manifest(copy_root))
    extra.rename(dest/"extra")
    (copy_root/"writer.gz").rename(dest/"missing")
    reject("missing","file-set",lambda:reader.manifest(copy_root))
    (dest/"missing").rename(copy_root/"writer.gz")
    with (copy_root/"writer.gz").open("ab") as altered:
        altered.write(b"x")
    reject("size-digest","artifact-binding",lambda:reader.manifest(copy_root))

    # Deliberately reseal a modified writer stream. Preserve the independent
    # input inventory, so the expected error is its first foreign occurrence.
    trace=next(reader.rows(root/"traces.gz"))
    first=trace["Id"]
    trace["Id"]="foreign"
    with gzip.GzipFile(copy_root/"traces.gz","wb",mtime=0) as f:
        f.write((canonical(trace)+"\n").encode())
    p=copy_root/"manifest.json"
    doc=json.loads(p.read_bytes())
    for item in doc["Files"]:
        data=(copy_root/item["Path"]).read_bytes()
        item.update(SHA256=hashlib.sha256(data).hexdigest(),Size=len(data))
    p.write_text(canonical(doc))
    reader.manifest(copy_root)
    reject("resealed-foreign","trace-identity",lambda:reader.verify(copy_root,dest/"refused.jsonl"))
    trace.update(Id=first,Version=True)
    with gzip.GzipFile(copy_root/"traces.gz","wb",mtime=0) as f:
        f.write((canonical(trace)+"\n").encode())
    for item in doc["Files"]:
        if item["Path"]=="traces.gz":
            data=(copy_root/"traces.gz").read_bytes()
            item.update(SHA256=hashlib.sha256(data).hexdigest(),Size=len(data))
    p.write_text(canonical(doc))
    reader.manifest(copy_root)
    reject("resealed-bool-version","trace-identity",lambda:reader.verify(copy_root,dest/"bool.jsonl"))
    print(canonical(outcomes))
    (dest/"adverse.json").write_text(canonical(outcomes))


if __name__=="__main__":
    target=Path(sys.argv[2])
    target.mkdir()
    exercise(Path(sys.argv[1]),target)
