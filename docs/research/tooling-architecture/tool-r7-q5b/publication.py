"""Assemble redacted evidence in private scratch and check a published checkout."""
import gzip
from pathlib import Path
import re
import sys
from urllib.parse import unquote

sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit import CORE, DETAIL, READBACK, compare, describe, identity, seal
from bindings import Inputs, clean, files_under, impact, monitor, revision
from wire import FREEZE, HERE, MIB, SELF, encode, file, git, load, need, sha, trusted_root, write

NAMES = CORE|DETAIL|READBACK
EXTRA = {"comparison.json","impact.json","tools.json","resources.json","runs.json","upstream.json"}
PRIVATE = re.compile(rb"/(?:Users|private|opt/homebrew|var/folders|tmp)/|\b(?:q5a|q5b)-[a-z0-9_]{8}/")


def safe(path):
    body = file(path,8*MIB)
    if path.suffix==".gz":
        with gzip.open(path) as stream:
            body = stream.read(32*MIB+1)
        need(len(body)<=32*MIB,"evidence size")
    need(not PRIVATE.search(body),"personal or temporary path "+path.name)


def checked_run(root, mode):
    trusted_root(root)
    run = load(root/"resources.json")
    need(run["complete"] is True and run["mode"]==mode and 0<run["seconds"]<1740 and
         0<run["peak_disk"]<448*MIB and 0<run["peak_rss"]<768*MIB and
         0<run["child_high_water"]<768*MIB and run["samples"]>0 and
         all(c["exit"]==0 for c in run["commands"]),mode)
    return run


def checksum(directory):
    entries = []
    for name in sorted(NAMES|EXTRA):
        safe(directory/name)
        entries.append(sha(file(directory/name,8*MIB))+"  "+name+"\n")
    return "".join(entries).encode()


def package(root, args):
    inputs = Inputs(args[:6])
    inputs.verify()
    short, first, second, replay, comparison, previous = map(Path,args[6:])
    compare(root,first,second,replay)
    need(file(comparison/"comparison.json")==file(root/"comparison.json"),"comparison changed")
    upstream = monitor(previous,"compare")
    need(file(previous/"comparison.json")==file(inputs.evidence/"comparison.json"),"Q5a comparison")
    evidence = root/"evidence"
    evidence.mkdir()
    resources, runs = {}, {}
    for mode,name,directory in (("focused","L1",short), ("full","A",first), ("full","B",second),
                                ("replay","R",replay), ("compare","C",comparison)):
        resources[name] = checked_run(directory,mode)
        if mode=="compare":
            continue
        need(file(directory/"impact.json")==file(first/"impact.json"), "consumer drift")
        runs[name] = dict(read=describe(directory/"readback/verdict.json"),
                          ledger=describe(directory/"readback/ledger.jsonl.gz"),
                          retained=file(directory/"compare.log").decode().split())
        if mode!="replay":
            need(file(directory/"tools.json")==file(first/"tools.json"),"tool drift")
            runs[name]["tests"] = file(directory/"tests.log").decode().splitlines()
        if mode=="focused":
            for key in CORE:
                need(file(directory/"relocated/bundle"/key)==file(first/"relocated/bundle"/key),"L1 "+key)
    for names,source in ((CORE|DETAIL,first/"relocated/bundle"),(READBACK,first/"readback"),
                         ({"comparison.json"},comparison),({"impact.json","tools.json"},first)):
        for name in sorted(names):
            (evidence/name).write_bytes(file(source/name,8*MIB))
    write(evidence/"runs.json",runs)
    write(evidence/"resources.json",resources)
    write(evidence/"upstream.json",dict(comparison=upstream,
          comparison_sha256=sha(file(previous/"comparison.json")),replay=monitor(inputs.replay,"replay"),
          fixtures=monitor(inputs.negatives.parents[1],"q5b-fixtures"),
          contradiction=monitor(inputs.bad,"check"), unsupported=monitor(inputs.partial,"check"),
          expected_exit={"contradiction":1,"unsupported":1}))
    (evidence/"SHA256SUMS").write_bytes(checksum(evidence))
    print("evidence",sha(file(evidence/"SHA256SUMS")))


def links():
    count = 0
    for page in HERE.glob("*.md"):
        text = file(page).decode()
        for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)",text):
            url, _, anchor = target.partition("#")
            if url.startswith("https://"):
                match = re.fullmatch(r"https://github.com/RecastIR/forge/blob/([0-9a-f]{40})/(.+)",url)
                need(match and not anchor, "unverified link "+target)
                git("cat-file","-e",match[1]+":"+unquote(match[2]))
            else:
                path = (page.parent/unquote(url)).resolve(strict=True).relative_to(Path.cwd())
                need(not anchor and path.is_file(),target)
                git("cat-file","-e","HEAD:"+str(path))
            count += 1
        need("/Users/" not in text and not re.search(r"/private/tmp/q5[a-b]-[a-z0-9_]{8}",text),
             "host-specific path")
    need(count>=12,"document links")
    return count


def published(root):
    evidence = HERE/"evidence"
    need(files_under(evidence,40)==NAMES|EXTRA|{"SHA256SUMS"},"evidence membership")
    need(file(evidence/"SHA256SUMS")==checksum(evidence),"evidence digests")
    frozen = identity()
    proof = load(evidence/"comparison.json")
    need(proof["identity"]==frozen and proof["files"]=={k:describe(evidence/k) for k in NAMES},"ledger digests")
    head = git("rev-parse","HEAD").decode().strip()
    changes = git("diff","--name-only",frozen["measured"],head).decode().splitlines()
    need(changes and all(p.startswith(str(SELF)+"/evidence/") or p.endswith(".md") for p in changes),
         "publication scope")
    history = git("log","--format=%s",revision("candidate")+"..HEAD").decode().splitlines()
    need(all("[skip ci]" in line for line in history) and
         git("merge-base","HEAD",revision("candidate")).decode().strip()==revision("candidate"),"commits")
    prior = load(evidence/"impact.json")
    current = impact()
    need(prior["head"]==frozen["measured"] and prior["tree"]==frozen["tree"] and
         all(prior[k]==v for k,v in current.items() if k!="paths"),"new consumer")
    actual = dict(head=head,tree=git("rev-parse","HEAD^{tree}").decode().strip(),
                  docs=links(),files=len(current["paths"]),commits=len(history),freeze=FREEZE,
                  evidence=sha(file(evidence/"SHA256SUMS")))
    write(root/"publication.json",actual)
    # Copy only the committed stimulus and calculation. A separate reader
    # will rederive every result without touching the publication.
    source = root/"generated"
    source.mkdir()
    for name in CORE|DETAIL:
        (source/name).write_bytes(file(evidence/name,8*MIB))
    seal(root,"full")
    clean(Path.cwd())
    print(encode(actual).decode())


if __name__ == "__main__":
    if sys.argv[1]=="package":
        package(Path(sys.argv[2]),sys.argv[3:])
    elif sys.argv[1]=="published":
        published(Path(sys.argv[2]))
    else:
        raise SystemExit(2)
