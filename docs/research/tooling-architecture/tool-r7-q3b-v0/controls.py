"""Semantic mutations. Every negative must fail at the named check."""
from copy import deepcopy

from bindings import require, digest, load, sha
from driver import HERE, MIB, Recorder, admit, sequence, price
from reader import compare, producers, reconcile, check_schedule


def exercise(rows, outside, sources, schedule):
    rejected = {}
    identical = []

    def reject(label, expected, action):
        require(label not in rejected, "duplicate control")
        try:
            action()
        except ValueError as error:
            require(str(error) == expected, f"{label} failed elsewhere: {error}")
            rejected[label] = expected
            return
        raise AssertionError("accepted "+label)

    reject("omit-case", "missing or reordered invocation", lambda: reconcile(rows[5:], outside[5:]))
    reject("duplicate", "duplicate invocation", lambda: reconcile(rows+[rows[0]], outside+[outside[0]]))
    reject("foreign", "foreign producer", lambda: producers(dict(sources, subject="0"*40)))
    reject("foreign-kind", "unapproved live evidence", lambda: producers(dict(sources, kind="native")))
    reject("unstaged", "input digest", lambda: producers(dict(sources, inputs={})))
    for key, entries in sources["maps"].items():
        for action, why in (("changed", "producer digest"), ("missing", "producer count")):
            bad = deepcopy(sources)
            path = next(iter(entries))
            if action == "changed":
                bad["maps"][key][path] = "0"*64
            else:
                del bad["maps"][key][path]
            reject(action+"-"+key, why, lambda: producers(bad))

    for source, proof in zip(rows, outside):
        name = source["ID"]

        def change(label, why, mutate):
            row, obs = deepcopy(source), deepcopy(proof)
            mutate(row, obs)
            reject(name+"/"+label, why, lambda: compare(row, obs))

        if name.startswith("T"):
            change("missing-clock", "observer clocks", lambda r, w: w.pop("retiring_ns"))
            change("sentinel", "downstream sentinel", lambda r, w: r.update(Sentinel=not r["Sentinel"]))
        if not source["Started"]:
            if source["Calls"]:
                change("construction", "construction result", lambda r, w: r["Calls"][0].update(PID=99))
            continue
        change("missing-probe", "missing final lookup", lambda r, w: w["final"].pop())
        change("reuse", "identity drift", lambda r, w: w["identities"][0].update(birth="new"))
        change("lost-seal", "trace order", lambda r, w: r["Trace"]["steps"].remove({"operation":"seal"}))
        change("settlement", "false retirement",
               lambda r, w: r["Trace"].update(retired=not r["Trace"]["retired"]))
        change("swapped-command", "command binding", lambda r, w: r["Argv"].append("extra"))
        change("cwd", "command binding", lambda r, w: r.update(Cwd="$FOREIGN"))
        change("changed-bytes", "stream integrity", lambda r, w: r["Data"][0].update(Raw="tampered"))
        change("rehashed-output", "transport bytes", lambda r, w: r["Data"][0].update(
            Raw="tampered", Size=8, SHA256=sha(b"tampered")))
        change("raw-members", "membership result",
               lambda r, w: next(c for c in r["Calls"] if c["Op"] == "members").update(Result="[88]"))
        if source["Trace"]["retired"]:
            change("trace-terminal", "terminal trace", lambda r, w: next(
                s for s in r["Trace"]["steps"] if s["operation"] == "settle").update(exit={"code":89,"signal":0}))
        if name.startswith("C"):
            change("file", "file identity", lambda r, w: r.update(SameFile=False))
            if source["Streams"] == "partial":
                change("partial", "partial publication", lambda r, w: r.update(Streams="retained"))
        if name.startswith("T"):
            change("make", "Make vector", lambda r, w: r["MakeArgv"].append("--always-make"))
            change("post-expiry", "post-expiry call",
                   lambda r, w: r["Calls"][3].update(Begin=r["Boundary"]))
            change("second-window", "second window", lambda r, w: r.update(Budget=r["Budget"]-1))
            change("extension", "boundary extension",
                   lambda r, w: r.update(Budget=r["Boundary"]-r["Retiring"]+1))
            change("reserve", "cutoff reserve", lambda r, w: r.update(Cutoff=r["Cutoff"]+1))
            if source["Claim"]:
                change("lost-claim", "logical claim", lambda r, w: r.update(Claim=False))
                change("cleanup-as-release", "false release", lambda r, w: r.update(SilentRelease=True))
                change("false-ack", "Make acknowledgement", lambda r, w: r.update(Ack=0))
            if name.endswith("/exit-race"):
                change("race", "unobserved race", lambda r, w: w.pop("terminal_ns"))
        # Deliberately project away timestamps and compare only adjacent poll
        # observations. These are ambiguity counts, never claimed rejections.
        calls = source["Calls"]
        for i, (a, b) in enumerate(zip(calls, calls[1:])):
            if a["Op"] in ("exit", "members") and all(a[k] == b[k] for k in ("Op","PID","Result")):
                identical.append([name, i, i+1])

    for index, row in enumerate(schedule["prepare"]):
        for field in ("argv","cwd"):
            altered = deepcopy(schedule)
            altered["prepare"][index][field] = None
            reject(row["id"]+"/"+field, "preparation vector", lambda: check_schedule(altered))

    altered = deepcopy(schedule)
    altered["platform"].pop()
    reject("missing-platform-row", "expanded inventory", lambda: check_schedule(altered))
    altered = deepcopy(schedule)
    altered["platform"][0]["role"] = "build"
    reject("changed-role", "nested order", lambda: check_schedule(altered))

    synthetic = dict(kind="synthetic", developers=2, heavy=1, isolated=True, exclusive=True, enforced=True)

    def token(m):
        return {"manifest":digest(m), "from":0, "until":2400, "authority":"recording-only"}

    approval = token(synthetic)
    for label, evidence, why in (
        ("missing", None, "missing approval"),
        ("stale", dict(approval, until=0), "stale approval"),
        ("future", dict(approval, **{"from":1}), "stale approval"),
        ("different", dict(approval, manifest="wrong"), "wrong manifest"),
        ("q4a", dict(approval, authority="Q4a"), "invalid authority")
    ):
        recorder = Recorder()
        reject(label, why, lambda: sequence(synthetic, evidence, recorder))
        require(not recorder.rows, "early dispatch")
    physical = load(HERE/"allocation.json")
    reject("physical", "unbound physical allocation", lambda: admit(physical, token(physical), 0))
    for k, v, why in (("heavy",2,"capacity"), ("developers",3,"capacity"), ("isolated",False,"isolation"),
                      ("exclusive",False,"isolation"), ("enforced",False,"sampling only")):
        case = dict(synthetic, **{k:v})
        reject(k, why, lambda: admit(case, token(case), 0))

    partial = {}
    for split in (False, True):
        recorder = Recorder()
        key = "split-model" if split else "indivisible"
        reject(key, "insufficient time reserve", lambda: sequence(synthetic, approval, recorder, split=split))
        partial[key] = [r["id"] for r in recorder.rows]
        require(len(recorder.rows) == (5 if split else 1), "wrong stop point")
        reject(key+"/retry", "already stopped", lambda: recorder.offer({},0,600,1))

    for label, elapsed, left, seconds, rss, disk, why in (
        ("wall",2400,60,1,0,0,"containment margin"),
        ("rss",0,60,1,1536,0,"containment margin"),
        ("scratch",0,60,1,0,1536,"containment margin"),
        ("margin",2390,30,11,0,0,"insufficient time reserve"),
        ("phase",0,20,21,0,0,"insufficient time reserve"),
        ("reserve-rss",0,60,1,1535,0,"insufficient resource reserve"),
        ("reserve-disk",0,60,1,0,1535,"insufficient resource reserve")
    ):
        rec = Recorder()
        reject(label, why, lambda: rec.offer({},elapsed,left,seconds,rss*MIB,disk*MIB,(2*MIB,2*MIB)))
        require(not rec.rows, "over-budget launch")
    charges = {k:[MIB,MIB] for k in "owner monitors family compiler checkout cache copies evidence replay".split()}
    require(price(charges) == [9*MIB,9*MIB], "whole family")
    reject("missed-monitor", "incomplete resource envelope",
           lambda: price({k:v for k,v in charges.items() if k!="monitors"}))
    for index in (0,1):
        for value, reason in ((1536,"resource margin"),(2049,"hard resource limit")):
            changed = deepcopy(charges)
            changed["family"][index] = value*MIB-8*MIB
            reject(f"{value}/{index}", reason, lambda: price(changed))
    for reason in load(HERE/"oracle.json")["abort"]:
        rec = Recorder()
        rec.offer({"id":"retained"},0,15,15)
        reject("stop/"+reason, reason, lambda: rec.offer({},1,15,1,incident=reason))
        reject("reuse/"+reason, "already stopped", lambda: rec.offer({},2,15,1))
        require(rec.rows == [{"id":"retained"}], "lost partial evidence")
    return dict(rejected=rejected, count=len(rejected), adjacent_identical_polls=identical,
                partial=partial, complete_live_campaign=False)
