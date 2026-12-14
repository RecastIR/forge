"""Verify the frozen experiment. Run with Python 3.12 -I -B -S."""
import copy
import gzip
import hashlib
import itertools
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from model import Invalid, canonical, digest, inspect, parse, proposal, require, same, sha, validate_request

STAGES = "before empty partial written syncing synced closing closed publishing visible directory durable checked".split()
BARRIERS = "P-file P-directory H-file H-directory C-file C-directory reopen".split()
CLEAN = dict(Cut="",Fault="",Outcome="",Part="")


def verify_snapshot(view):
    prefix, reason = inspect(view)
    return dict(Digest=sha(view), Reason=reason, Witness="" if reason else prefix.witness(view))


def serve():
    for line in sys.stdin:
        print(canonical(verify_snapshot(parse(line.removesuffix("\n")))),flush=True)


def transition(v, req, cut, expected=None):
    """Construct expected raw bytes and the exact shortest legal event prefix."""
    try:
        validate_request(req)
    except Invalid:
        # Refused before any snapshot, and never journaled.
        require(expected in (None,"invalid-request"),"plan-disposition/"+req["Tx"]+"/invalid-request")
        return dict(Ack="", Actions=[], Delivered=False, Issued=False, Read="", Reason="invalid-request",
                    Request=req, Snapshot="", Witness="")
    p, issue = inspect(v)
    require(not issue, "decision-after-refusal/"+issue)
    m = v["Media"]
    entry = dict(Ack="", Actions=[], Delivered=False, Issued=False, Read="", Reason="",
                 Request=req, Snapshot=sha(v), Witness="")
    records, _, outcome = proposal(v["Enrollment"],m["Anchor"][-1],p,req,v["External"]["Veto"],"")
    if expected:
        require(outcome==expected, "plan-disposition/"+req["Tx"]+"/"+outcome+"/"+expected)
    if outcome in ("borrowed","permitted","dispatched","released"):
        grant = parse(m["History"][p.state["Grant"]])["Request"]["Tx"]
        require(any(x["Tx"]==grant and x["Issued"] for x in v["Receipts"]),"undelivered-grant")
    if outcome=="released":
        witness = p.witness(v)
        require(witness,"close-not-proven")
        records, _, _ = proposal(v["Enrollment"],m["Anchor"][-1],p,req,v["External"]["Veto"],witness)
        if cut["Part"]=="witness":
            entry["Reason"]="close-witness"
            return entry
        entry["Witness"] = witness
        v["Close"].append(witness)
    entry["Reason"] = outcome
    for name, raw in zip("PHC",records,strict=True):
        steps = STAGES
        interrupted = name==cut["Part"]
        if interrupted:
            steps = STAGES[:STAGES.index(cut["Cut"])+1]
        entry["Actions"].extend(name+"/"+x for x in steps)
        if not interrupted or cut["Outcome"] in ("warm","new"):
            m["History" if name=="H" else "Anchor"].append(raw)
        if interrupted:
            if cut["Outcome"]=="debris":
                raw = {"empty":"", "partial":raw[:len(raw)//2]}.get(cut["Cut"],raw)
                m["Residue"]=[name,raw]
            entry["Reason"]=name+"-"+cut["Fault"] if cut["Fault"] else "interrupted"
            return entry
    if cut["Part"]=="read":
        if cut["Cut"]=="interrupted":
            entry["Read"]="interrupted"
            return entry
        # The final comparison itself refuses. A stray staging name differs
        # in the visible store, a lost commitment in the durable image.
        entry.update(Read="failed",Reason="readback")
        if cut["Cut"]=="foreign":
            m["Residue"]=["C","foreign"]
        return entry
    entry["Read"]="verified"
    reply = cut["Cut"] if cut["Part"]=="ack" else "after"
    entry["Ack"]={"before":"","during":"interrupted"}.get(reply,"sent")
    if reply in ("after","lost"):
        entry.update(Delivered=reply=="after",Issued=reply=="after" and outcome=="granted")
        v["Receipts"].append(dict(Delivered=entry["Delivered"],Issued=entry["Issued"],Tx=req["Tx"]))
    return entry


def observed(trial, trace, expected):
    b = trial["Bind"]
    require(sha(b)==trial["Genesis"] and b["Anchor"]!=b["History"],"enrollment")
    v = dict(Close=[], Enrollment=b, External=copy.deepcopy(trial["External"]),
             Media=dict(Anchor=[canonical(b)],History=[canonical(b)],Residue=[]),Receipts=[])
    originals = []
    for i, (req, action, reason) in enumerate(zip(trial["Requests"],trace["Attempts"],expected["Steps"],strict=True),1):
        cut = trial["Cut"] if i==len(trial["Requests"]) else CLEAN
        predicted = transition(v,req,cut,reason)
        same(action,predicted,"publication-or-delivery/"+req["Tx"])
        originals.append(copy.deepcopy(v))

    change = trial["Change"]
    if change in ("receipt","restore","intent","invisible","closing"):
        if trial["Control"]==30:
            require(len(v["Media"]["Anchor"])==6 and v["Media"]["History"]==originals[1]["Media"]["History"]
                    and v["Receipts"]==originals[1]["Receipts"],"escaped-prepare")
        v = originals[3 if change=="closing" else 1]
    facts, image = v["External"], v["Media"]
    facts["Veto"] = trial["Veto"]
    if not trial["Settlement"]:
        v["Close"]=[]
    if change in ("missing","unreadable"):
        facts["Access"]=change
    elif change in ("replace-anchor","replace-history","boot"):
        key = {"replace-anchor":"Anchor","replace-history":"History","boot":"Incarnation"}[change]
        facts["Bind"][key]="next" if change=="boot" else "other"
    elif change in ("history-g0","history-g1","anchor-g0"):
        key = change.split("-")[0].title()
        image[key] = originals[2 if change=="history-g1" else 1]["Media"][key]
    elif change.startswith(("empty-","seed-")):
        key=change.split("-")[1].title()
        image[key]=[] if change.startswith("empty") else [canonical(dict(b,Epoch="unreviewed"))]
    elif change=="torn":
        raw=image["History"][-1]
        image["History"][-1]=raw[:len(raw)//2]
    elif change=="fork":
        candidate=parse(image["History"][-1])
        candidate["Request"]["Plan"]="another-plan"
        prefix, reason = inspect(originals[1])
        require(not reason, "fork-prefix")
        records, _, decision = proposal(b, image["Anchor"][-3], prefix, candidate["Request"], False, "")
        require(decision=="granted", "fork-request")
        image["History"][-1]=records[1]
    elif change.startswith(("omit-", "lost-t", "misissued-", "repeat-")):
        operation, tx = change.split("-")
        receipts = v["Receipts"]
        item, = [r for r in receipts if r["Tx"] == tx]
        if operation == "omit":
            receipts.remove(item)
        elif operation == "repeat":
            receipts.append(dict(item))
        else:
            item.update(Delivered=operation=="misissued", Issued=False)
    elif change == "unanswered-release":
        earlier = originals[3]
        for snapshot in (earlier, v):
            snapshot["Receipts"] = [r for r in snapshot["Receipts"] if r["Tx"] != "t3"]
        prefix, reason = inspect(earlier)
        require(not reason, "unanswered-prefix")
        proof = prefix.witness(earlier)
        records, _, decision = proposal(b, image["Anchor"][-3], prefix, trial["Requests"][-1], False, proof)
        require(proof and decision=="released", "unanswered-release")
        image["History"][-1] = records[1]
        image["Anchor"][-2:] = [records[0], records[2]]
        v["Close"] = [proof]
    elif change=="stale-witness":
        stale=digest("stale-witness")
        candidate=parse(image["History"][-1])
        prefix, reason = inspect(originals[3])
        require(not reason, "stale-witness-prefix")
        records, _, decision = proposal(b, image["Anchor"][-3], prefix, candidate["Request"], candidate["Veto"], stale)
        require(decision=="released", "stale-witness-request")
        image["History"][-1]=records[1]
        image["Anchor"][-2:]=[records[0],records[2]]
        v["Close"].append(stale)
    elif change=="duplicate-receipt":
        v["Receipts"].append(dict(v["Receipts"][-1]))
    elif change=="forged-issuance":
        v["Receipts"][0]["Issued"]=True
    elif change=="clear":
        facts["Exclusions"].pop(0)
    else:
        facts.update({"restore":{"Restore":True},"receipt":{"Receipt":"t3"},"late-receipt":{"Receipt":"t3"},"intent":{"Intent":"t3"},
                      "disconnect":{"LostOwner":True},"rewrite":{"Historical":"settled"},"lost-owner":{"LostOwner":True},
                      "missing-original":{"Originals":False},"missing-clearance":{"Clearance":False},
                      "":{},"closing":{},"invisible":{}}[change])
    durable=copy.deepcopy(image)
    read=trial["Cut"]["Part"]=="read"
    if trial["Cut"]["Outcome"]=="warm" or read and trial["Cut"]["Cut"]=="failed":
        durable["Anchor"].pop()
    if read and trial["Cut"]["Cut"]=="foreign":
        durable["Residue"]=[]
    same(trace["Before"],durable,"durable-image")
    same(trace["Recovery"]["Captured"],v,"snapshot-bindings-or-raw-image")
    return trace["Recovery"]["Captured"]


def check(trial, trace, expected):
    identity=trial["Id"]
    require(set(trace)==set("Attempts Before End Follow Gap Id Input Probe Recovery Version".split()),"trace-fields")
    require(trace["Id"]==identity and trace["Input"]==sha(trial) and type(trace["Version"]) is int and trace["Version"]==1,"trace-identity")
    view=observed(trial,trace,expected)
    prefix, reason=inspect(view)
    state=prefix.state
    flags=trial["Failure"]
    barriers=[]
    if trial["Cut"]["Fault"]:
        reason=trial["Cut"]["Part"]+"-"+trial["Cut"]["Fault"]
    elif reason in ("","owner-lost","close-witness"):
        barriers=BARRIERS
        if flags in BARRIERS:
            barriers=barriers[:barriers.index(flags)+1]
            reason="barrier-"+flags
        elif flags=="replay" or not trial["Replay"]:
            reason="replay-unavailable"
        elif flags=="gap-fault":
            reason="P-create"
        elif flags=="gap":
            reason="stale-snapshot"
    tx=trial["Target"]
    classification = "U" if reason else "C" if tx in prefix.decisions else "N"
    reason=reason or prefix.decisions.get(tx,"untouched")
    recovery=dict(Barriers=barriers,Captured=view,Class=classification,Generation=len(prefix.decisions),
                  Head=prefix.head,Reason=reason)
    same(trace["Recovery"],recovery,"reconstruction-or-barrier")
    end=copy.deepcopy(view)
    gap=[]
    if flags in ("gap","gap-fault"):
        competing=dict(trial["Probe"],Tx="gap",Task="C",Owner="owner-C",Op="register")
        cut = dict(Part="P",Cut="before",Fault="create",Outcome="prior") if flags=="gap-fault" else CLEAN
        gap.append(transition(end,competing,cut,"task-limit"))
    same(trace["Gap"],gap,"unlocked-interleaving")
    for req,attempt,refusal in zip(trial["Follow"],trace["Follow"],expected["Follow"],strict=True):
        require(classification=="C","continuation-without-commit")
        delivered={r["Tx"] for r in view["Receipts"] if r["Delivered"]}
        if req["Tx"] in prefix.decisions:
            denial="duplicate-transaction"
        elif not state["Grant"] or parse(view["Media"]["History"][state["Grant"]])["Request"]["Tx"] not in delivered:
            denial="no-delivery"
        elif req["Op"] in ("permit","start") and state["Borrow"] not in delivered:
            denial="borrow-undelivered"
        elif req["Op"]=="start" and state["Intent"] not in delivered:
            denial="permit-undelivered"
        else:
            raise Invalid("unexplained-local-refusal")
        require(denial==refusal,"follow-up-invariant")
        same(attempt,dict(Ack="",Actions=[],Delivered=False,Issued=False,Read="",Reason=denial,
                          Request=req,Snapshot=sha(view),Witness=""),"follow-up-decision")
    if classification=="U":
        action=dict(Ack="",Actions=[],Delivered=False,Issued=False,Read="",Reason=reason,
                    Request=trial["Probe"],Snapshot="",Witness="")
    else:
        action=transition(end,trial["Probe"],CLEAN)
    same(trace["Probe"],action,"competing-decision")
    same(trace["End"],end,"post-probe-state")
    probe=action["Reason"]
    actual = [classification,reason,probe]
    planned_result = [expected[k] for k in ("Class","Reason","Probe")]
    same(actual,planned_result,f"planned-outcome {actual} != {planned_result}")
    return dict(Borrows=int(bool(state["Borrow"])),Capabilities=sum(r["Issued"] for r in view["Receipts"]),
                Class=classification,Deliveries=sum(r["Delivered"] for r in view["Receipts"]),
                Dispatches=list(prefix.decisions.values()).count("dispatched"),Eligible=probe=="granted",
                Exclusions=view["External"]["Exclusions"], Generation=len(prefix.decisions),Head=prefix.head,
                Heavy=int(bool(state["Holder"])),Id=identity,Observation=trial["Observation"],Probe=probe,
                Reason=reason,Settled=state["Settled"],Tasks=len(state["Tasks"]),Tx=tx,Version=1)


def rows(path):
    with gzip.open(path,"rt",encoding="ascii",newline="") as stream:
        for line in stream:
            require(len(line)<=1024*1024 and line.endswith("\n"),"record-boundary")
            yield parse(line[:-1])


def planned(root):
    # The executable case specification is independent of both implementations.
    from plan import inventory
    for trial, outcome, definition in zip(rows(root/"inputs.gz"),rows(root/"expected.gz"),inventory(),strict=True):
        same([trial,outcome],list(definition),"frozen-definition")
        yield trial,outcome


def inventory_check(root):
    controls, twins, ids, paper = set(), set(), set(), set()
    for trial, _ in planned(root):
        require(trial["Id"] not in ids,"duplicate-case")
        ids.add(trial["Id"])
        controls.add(trial["Control"])
        twins.add(trial["Twin"])
        if not trial["Paper"]:
            continue
        cut=trial["Cut"]
        bits = (trial["Failure"]!="P-file",trial["Replay"],trial["Veto"],trial["Settlement"])
        flags = "".join(str(int(bit)) for bit in bits)
        require(trial["Id"].endswith("-"+flags),"factor-binding")
        key=(trial["Control"],cut["Part"],cut["Cut"],cut["Outcome"],flags)
        require(key not in paper,"duplicate-combination")
        paper.add(key)
    observations = [(stage,form) for i,stage in enumerate(STAGES)
                    for form in (["prior"] if i==0 else ["prior","debris"] if i<8
                                 else ["prior","debris","new"] if i<11 else ["new"])]
    space={(c,p,s,f,b) for c,p,(s,f),b in itertools.product(
        [23,24],"PHC",observations,[f"{i:04b}" for i in range(16)])}
    require(len(paper)==2496 and paper==space,"paper-coverage")
    require(twins<=ids and controls=={1,2,3,13,*range(16,31)},"controls")
    return len(ids)


def manifest(root):
    names={"inputs.gz","expected.gz","traces.gz","writer.gz"}
    entries=list(root.iterdir())
    require(all(p.is_file() and not p.is_symlink() and p.stat().st_nlink==1 for p in entries),"foreign-file")
    require({p.name for p in entries}==names|{"manifest.json"},"file-set")
    actual=[]
    for name in sorted(names):
        with (root/name).open("rb") as file:
            actual.append(dict(Path=name,SHA256=hashlib.file_digest(file,"sha256").hexdigest(),
                               Size=(root/name).stat().st_size))
    same(parse((root/"manifest.json").read_text("ascii")),dict(Files=actual,Version=1),"artifact-binding")


def verify(root,output):
    count=inventory_check(root)
    manifest(root)
    intact={}
    totals=Counter()
    controls=Counter()
    with output.open("xb") as verdicts:
        for (trial,expected),trace,writer in zip(planned(root),rows(root/"traces.gz"),rows(root/"writer.gz"),strict=True):
            try:
                result=check(trial,trace,expected)
                same(result,writer,"writer-verdict")
                if trial["Control"] in (28,30):
                    raw=canonical(trace["Recovery"]["Captured"])
                    if trial["Change"]=="invisible":
                        require(raw==intact[trial["Control"]],"distinguishable-rollback")
                    elif not trial["Change"]:
                        intact[trial["Control"]]=raw
                controls[trial["Control"]]+=1
                totals[result["Class"]]+=1
                if trial["Paper"] and result["Eligible"]:
                    totals["eligible-paper"]+=1
                verdicts.write(canonical(result).encode()+b"\n")
            except Exception:
                print("Failed input",trial["Id"],file=sys.stderr)
                raise
    require(sum(controls.values())==count,"verdict-count")
    print(canonical(dict(Cases=count,Controls=dict(controls),Paper=2496,Additional=count-2496,Totals=dict(totals))))


if __name__=="__main__":
    if sys.argv[1:]==["serve"]:
        serve()
    elif len(sys.argv)==4 and sys.argv[1]=="verify":
        verify(Path(sys.argv[2]),Path(sys.argv[3]))
    else:
        raise SystemExit("reader.py serve | verify BUNDLE NEW_VERDICTS")
