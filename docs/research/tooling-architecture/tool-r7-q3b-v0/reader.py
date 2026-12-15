"""Independent synthetic evidence reader. No dispatch, host lookup or Go verdict as oracle."""
import csv
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from bindings import (FREEZE, SUBJECT, TREE, TOOLS, PRIOR, ROOT, digest, load,
                      module, require, save, sha, verify_pins)

contract = module(PRIOR.parent/"reader.py")
NS = 10**9


def oracle():
    with (HERE/"expect.tsv").open() as stream:
        next(stream)
        rules = {r["key"]: r for r in csv.DictReader(stream, delimiter="\t")}
    with (HERE/"cases.tsv").open() as stream:
        cases = list(csv.DictReader(stream, delimiter="\t"))
    names = [f"{prefix}{n:02}.{rep}" for prefix, size, count in
             [("S", 12, 2), ("C", 17, 1), ("T", 10, 2)]
             for n in range(1, size+1) for rep in range(1, count+1)]
    require([c["id"] for c in cases] == names, "case inventory")
    ordered = [c["id"]+"/"+key for c in cases
               for key in c["invocations"].split()+[c["companion"]] if key != "-"]
    require(ordered == list(VECTORS) and len(ordered) == 87, "invocation inventory")
    return rules


VECTORS = load(HERE/"vectors.json")
EXPECTED = load(HERE/"oracle.json")
RULES = oracle()


def producers(source):
    require(source["kind"] == "synthetic", "unapproved live evidence")
    require([source[k] for k in ("subject", "tree", "tools", "freeze")] ==
            [SUBJECT, TREE, TOOLS, FREEZE], "foreign producer")
    files = ("inputs.sha256 fixture.py vectors.json oracle.json cases.tsv expect.tsv "
             "platform.go.txt build.go.txt ctest.go.txt preparation.go.txt preparation.json fixture_ctest.py controls.py observer.py driver.py verify.py bindings.py reader.py allocation.json")
    require(source["inputs"] == {k: sha((HERE/k).read_bytes()) for k in files.split()}, "input digest")
    expected = load(PRIOR/"impact.json")["selections"]
    maps = source["maps"]
    require(set(maps) == {"compilation-units", "launcher", "bootstrap", "worker/darwin/arm64",
                          "runner/darwin"}, "producer selection")
    for name, entries in maps.items():
        require(len(entries) == expected[name]["after"], "producer count")
        require(digest(entries) == expected[name]["after_sha256"], "producer digest")
    require(maps["compilation-units"] == load(PRIOR/"snapshot.json")["Sources"], "wrong snapshot")


def clocks(row, key, calls):
    end = row["Boundary"]
    start, cutoff = row["Started"], row["Cutoff"]
    retiring, budget = row["Retiring"], row["Budget"]
    r7 = row["ID"].startswith("T")
    last = 0
    for call in calls:
        begin, finish = call["Begin"], call["End"]
        if end and call["Op"] in ("exit", "members", "stop", "wait", "absence"):
            require(begin < end, "post-expiry call")
        require(type(begin) is type(finish) is int and last <= begin <= finish, "clock order")
        last = finish
    if not start:
        require(not retiring and not budget and not row["Trace"].get("pid"), "unacquired clock")
        if key == "no-room":
            require(end == 2_000_000 and end-calls[0]["End"] <= 5*NS, "early refusal")
        return
    require(calls[1]["End"] == start and start <= retiring <= last, "acquisition clock")
    require(last-retiring == row["Trace"]["retirement_ns"], "retirement clock")
    if r7:
        require(end == (5_002_000_000 if key in ("acquire", "exit-race", "exhausted") else 15*NS),
                "boundary")
        require(cutoff+5*NS == end, "cutoff reserve")
        require(retiring+budget <= end, "boundary extension")
        require(budget == min(5*NS, end-retiring) > 0, "second window")
        if key == "acquire":
            require(calls[1]["Begin"] < cutoff < start and retiring >= start, "launch race")
        if key == "exit-race":
            polls = [c for c in calls if c["Op"] == "exit"]
            require(polls[0]["Result"] == "pending" and polls[0]["Begin"] < cutoff and
                    any(c["Begin"] == cutoff and c["Result"] == "0" for c in polls), "exit race")
        if key == "exhausted":
            require(last >= end and calls[-1]["Begin"] >= end and
                    all("deadline" in step.get("error", "") for step in row["Trace"]["steps"]
                        if step["operation"] in ("settle", "reap")), "exhaustion")
    else:
        duration = 10 if row["ID"].startswith("S") else int(RULES[key]["outer_s"])-1
        require(not end and budget == NS and cutoff == calls[0]["End"]+duration*NS, "BUILD window")
    require(not row["Trace"]["retired"] or last <= retiring+budget, "late retirement")


def lifecycle(row, key, rule):
    trace, calls = row["Trace"], row["Calls"]
    steps = trace["steps"]
    names = [s["operation"] for s in steps]
    ops = [c["Op"] for c in calls]
    require(names == EXPECTED["traces"][rule["trace"]].split(), "trace order")
    require(trace["primary"] == rule["primary"] and
            row["Code"] == (None if rule["code"] == "-" else int(rule["code"])), "primary")
    require(trace["retired"] is bool(int(rule["retired"])), "false retirement")
    require(trace["cancelled"] is (rule["primary"] == "cancelled" or key == "race"), "cancellation")
    require(row["Timeout"] is (rule["primary"] == "timeout" or key == "exit-race"), "timeout")
    clocks(row, key, calls)
    if not row["Started"]:
        require(ops == {"before": ["open"], "launch": ["open", "start", "close"],
                        "pre-cancel": [], "no-room": ["open", "close"]}[key], "refusal calls")
        errors = {"before":["too many open files"], "launch":["","exec format error",""],
                  "pre-cancel":[], "no-room":["",""]}
        require([c["Result"] for c in calls] == errors[key] and all(c["PID"] == 0 for c in calls)
                and not trace["retirement_ns"] and (key != "launch" or steps[0]["error"] == errors[key][1]),
                "construction result")
        return
    require(trace["pid"] == 41 and all(c["PID"] == (0 if c["Op"] in ("open","close") else 41)
                                     for c in calls), "leader identity")
    by = {s["operation"]: s for s in steps}
    # The old contract caps repeated calls. Check the full timestamped log
    # separately below, then project only the prefix allowed by that contract.
    projected = []
    for op in ops:
        if op not in contract.CAP or projected.count(op) < contract.CAP[op]:
            projected.append(op)
    consumed = int(rule["wait"] != "-")
    view = dict(Stops=int(rule["stop"]), Consumed=consumed, Absence=consumed)
    if row["Boundary"]:
        view.update({k: row[k] for k in ("Retiring", "Budget", "Boundary")})
    contract.reconcile(rule["script"], view, steps, names, by, projected)
    require(ops.count("stop") == int(rule["stop"]) and ops.count("absence") == consumed, "intervention")
    require(ops.count("wait") == (3 if rule["script"] == "pending-wait" else consumed), "wait count")
    if "wait" in ops:
        require(names.index("seal") < names.index("reap") and
                all(op in ("wait","absence","release") for op in ops[ops.index("wait"):]), "seal")
    waits = [c["Result"] for c in calls if c["Op"] == "wait"]
    if consumed:
        require(waits[-1] == rule["wait"] and contract.signed(by["reap"]["exit"]) == int(rule["wait"]),
                "consumption")
        require(waits[:-1] == (["interrupted system call","pending"] if len(waits)>1 else []),
                "pending wait")
        absence = next(c["Result"] for c in calls if c["Op"] == "absence")
        require(absence == {"missing": "operation not permitted", "reused": ""}.get(key,"no such process")
                and bool(by["absent"].get("error")) == (key in ("missing","reused")), "absence")
    conflicts = [s["operation"]+"="+s["terminal_conflict"] for s in steps if "terminal_conflict" in s]
    require((",".join(conflicts) or "-") == rule["conflicts"], "terminal conflict")
    require(contract.signed(by.get("observe", {}).get("exit")) == row["Code"], "primary sample")
    samples = [c["Result"] for c in calls if c["Op"] == "exit"]
    if rule["samples"] != "-":
        require(samples == [{"p":"pending","e":"input/output error"}.get(v,v)
                            for v in rule["samples"].split(",")], "sample script")
    if "kill" in names:
        require("authority" in names and not by["authority"].get("error") and
                ("exit" not in by["authority"] or len(by["recheck"]["members"]) == 2), "stop authority")
    if trace["retired"]:
        require(by["settle"].get("members") == [41] and by["settle"].get("exit") and
                not any("error" in s for s in steps), "group settlement")
    observations(calls, key, rule, by)
    require(not any(s.get("ownership_lost") for s in steps), "unexpected loss")


def observations(calls, key, rule, by):
    """Reconstruct results as well as call order, including uncapped polls."""
    for call in calls:
        op = call["Op"]
        if op in ("open", "close", "start", "stop", "release"):
            error = {("after","close"):"input/output error", ("denied-stop","stop"):"operation not permitted"}
            require(call["Result"] == error.get((key,op), ""), "platform result")
    extra = rule["groups"].split(",")
    members = [c["Result"] for c in calls if c["Op"] == "members"]
    for i, value in enumerate(members, 1):
        secondary = (str(i) in extra or key == "exhausted" or
                     (key in ("survivor","denied-stop") and i <= 2))
        expected = "[41 42]" if secondary else "[41]"
        if key == "membership" and i == 2:
            expected = "[]operation not permitted"
        require(value == expected, "membership result")
    for field, i in (("members",0), ("recheck",1), ("additional",1), ("settle",-1)):
        if field in by:
            if field == "settle" and ("terminal_conflict" in by[field] or key in ("first-at-wait","membership")):
                require("members" not in by[field], "group after failure")
                continue
            require(by[field].get("members") == ([41,42] if members[i]=="[41 42]" else [41]), "group trace")
    samples = [c["Result"] for c in calls if c["Op"] == "exit"]
    if rule["samples"] == "-":
        expected = {"after":["pending","0"], "denied-observe":["input/output error","0"],
                    "cancel":["pending","pending","0"], "acquire":["pending","pending","-9"],
                    "exit-race":["pending","pending","0","0"],
                    "survivor":["0"]*3, "denied-stop":["0"]*3}
        if key == "exhausted":
            require(len(samples)>5 and samples[:4]==["pending"]*4 and
                    all(s=="-9" for s in samples[4:]) and len(members)==len(samples)-3,
                    "persistent survivor")
        else:
            require(samples == expected.get(key,[rule["code"]]*2), "scripted exit")
    for field, i in (("settle",-1), ("authority",1), ("settlement_poll",2)):
        if field not in by:
            continue
        if field == "authority":
            i = {"after":0, "C03-cancel":2, "C05-authority-wait":2, "exhausted":3}.get(key,1)
        if field == "settlement_poll" and key == "exhausted":
            i = 4
        value = samples[i]
        require(contract.signed(by[field].get("exit")) ==
                (None if value in ("input/output error","pending") else int(value)), "terminal trace")
    failures = {s.split("=")[0] for s in rule["conflicts"].split(",") if s != "-"}
    failures.update({"after":["acquire"],"denied-observe":["observe"],"denied-stop":["kill"],
                     "missing":["absent"],"reused":["absent"],"C16-observer":["observe"],
                     "first-at-wait":["observe","settle"],"membership":["observe","settle"],
                     "exhausted":["settle","reap"]}.get(key,[]))
    require({name for name, step in by.items() if step.get("error")} == failures, "trace failures")
    require(all("terminal status "+step["terminal_conflict"] == step["error"]
                for step in by.values() if "terminal_conflict" in step), "conflict diagnostic")


def external(row, witness, key):
    require(witness["id"] == row["ID"] and witness["kind"] == "synthetic", "observer attribution")
    if row["ID"].startswith("T"):
        started = [row["Calls"][1][k] for k in ("Begin","End")] if row["Started"] else []
        require(all(witness.get(k.lower()+"_ns") == row[k] for k in ("Cutoff","Retiring","Budget","Boundary"))
                and witness.get("start_ns") == started, "observer clocks")
    ids, final = witness["identities"], witness["final"]
    if row["Started"] == 0:
        require(not (ids or final or witness["events"]), "observer after refusal")
        return
    two = key in ("child","survivor","denied-stop","writer","exhausted")
    require([i["pid"] for i in ids] == ([41,42] if two else [41]), "outside identities")
    require(len(final) == len(ids), "missing final lookup")
    session = 17 if row["ID"].startswith("T") else 41
    for identity, end in zip(ids, final):
        pid = identity["pid"]
        require(identity["birth"] == end["birth"] == f'{row["ID"]}@{pid}' and
                end["pid"] == pid and identity["group"] == 41 and identity["session"] == session,
                "identity drift")
        wanted = {"missing":"unavailable","reused":"occupied","exhausted":"unresolved",
                  "writer":"unresolved"}.get(key, "absent")
        require(end["result"] == wanted and end["observed"] == ("different" if key=="reused" else None),
                "outside absence")
    events = {"continued":["stopped","nonterminal","continued"], "delayed":["finish"],
              "race":["cancel","exit"], "child":["writer-ready","writer-finish","leader-exit"],
              "writer":["writer-ready","leader-exit","drain-timeout"]}
    require(witness["events"] == ["ready"]+events.get(key, ["writer-ready","leader-exit","survivor"]
                                                     if two else []), "helper barriers")
    if key == "exit-race":
        require(witness.get("terminal_ns") == row["Cutoff"], "unobserved race")


def compare(row, outside):
    name = row["ID"]
    key = name.split("/")[1]
    rule, vector = RULES[key], VECTORS[name]
    expected_start = key not in ("before","pre-cancel","no-room")
    require((row["Argv"],row["Cwd"]) == ((vector["argv"],vector["cwd"]) if expected_start else (None,"")),
            "command binding")
    lifecycle(row, key, rule)
    external(row, outside, key)
    require(len(row["Data"]) == 3, "missing stream")
    for entry, expected in zip(row["Data"], EXPECTED["bytes"][rule["bytes"]]):
        raw = entry["Raw"].encode()
        require(entry["SHA256"] == sha(raw) and entry["Size"] == len(raw), "stream integrity")
        require(raw == expected.encode(), "transport bytes")
    if name.startswith("S"):
        failures = {"before":"too many open files", "launch":"launch: exec format error",
                    "pre-cancel":"context canceled", "after":"acquire: input/output error",
                    "denied-observe":"observe: input/output error", "denied-stop":"kill: operation not permitted",
                    "missing":"absent: operation not permitted", "reused":"absent: group present after reap"}
        require(row["Failure"] == failures.get(key,""), "shared diagnostic")
        require(row["EOF"] == row["Trace"]["retired"], "shared EOF")
        return
    require(row["SameFile"], "file identity")
    if name.startswith("C"):
        stable = bool(int(rule["retired"]))
        require(row["Streams"] == ("retained" if stable else "partial") and row["EOF"] == stable,
                "partial publication")
        require(row["Eligible"] == row["Complete"] == (key in ("C01-natural","interrupted-wait")),
                "BUILD verdict")
        require(row["Repeated"] == (3 if key == "C13-repeat" else 0), "repeat close")
        require(row["ReuseRefused"] == (not stable and key != "C13-repeat"), "capture reuse")
        require(bool(row["Failure"]) != row["Complete"], "BUILD failure")
        return
    release = key in ("full", "selected")
    preset = "release" if release else "dev"
    path = vector["cwd"]+"/build/"+preset+"/required-tests.xml"
    flags = 'CTEST_ARGS=--test-output-size-passed 1048576 --test-output-size-failed 1048576 --output-junit "'+path+'"'
    flags += ' -R "^(cli)$$"' if release else " --timeout 900"
    require(row["MakeArgv"] == ["make","test","PRESET="+preset,"BUILD_TESTING=ON",flags], "Make vector")
    if key == "xml":
        case = ET.fromstring(row["Data"][2]["Raw"])
        require(case.tag == "testsuite" and [c.get("name") for c in case] == ["cli"], "fixture XML")
    complete = key in EXPECTED["ctest_complete"]
    allows = key in EXPECTED["ctest_ack_zero"]
    status = 7 if key == "diagnostic" else 5 if key in ("writer","overflow","denied","exit-race") else 1
    require(row["Complete"] == complete and row["Sentinel"] == complete and row["GuardStatus"] == status,
            "downstream sentinel")
    require(row["Ack"] == row["SilentAck"] == (0 if allows else 7 if key=="diagnostic" else 1),
            "Make acknowledgement")
    require(row["Release"] == row["SilentRelease"] == allows, "false release")
    require(row["Claim"] == row["ReuseRefused"] == (not allows) and row["LockClosed"], "logical claim")
    require(row["Routing"] == ("inventory" if "--show-only=json-v1" in vector["argv"] else "inherited"),
            "stream route")
    require(row["EOF"] == (key not in ("writer","denied","overflow","no-room","exhausted")), "EOF")
    require(bool(row["Failure"]) != allows, "R7 failure")
    diagnostic = {"writer":"deadline exceeded","overflow":"inventory exceeds limit",
                  "denied":"unexpected EOF","no-room":"do not fit","diagnostic":"exit status 7",
                  "exhausted":"enclosing boundary reached","cancel":"context canceled"}
    require(diagnostic.get(key, "") in row["Failure"], "failure attribution")


def reconcile(rows, outside):
    names = [row["ID"] for row in rows]
    require(len(set(names)) == len(names), "duplicate invocation")
    require(names == list(VECTORS), "missing or reordered invocation")
    require(len(outside) == len(rows), "observer count")
    for row, witness in zip(rows, outside):
        try:
            compare(row, witness)
        except ValueError as failure:
            raise ValueError(row["ID"]+" "+str(failure)) from failure


def check_schedule(schedule):
    require(schedule["prepare"] == load(HERE/"preparation.json"), "preparation vector")
    require(schedule["seconds"] == {"shared":396, "build":322, "ctest":420} and
            schedule["scheduled"] == 61 and schedule["dispatched"] == 0 and schedule["synthetic"] is True,
            "accounting")

    recorded = schedule["platform"]
    require(len(recorded) == 117 and len({r["id"] for r in recorded}) == len(recorded), "expanded inventory")
    children = [r for r in recorded if r["role"] not in ("Make","writer")]
    require([r["id"] for r in children] == list(VECTORS), "dispatch order")
    for child in children:
        vec = VECTORS[child["id"]]
        require(all(child[k] == vec[k] for k in ("cwd","argv","mode")) and
                child["limit"] == int(RULES[child["id"].split("/")[1]]["outer_s"]) and
                child["wait"] == "reservedwait" and child["expected"] == vec["witness"], "dispatch vector")
    expected = []
    for name in VECTORS:
        case, key = name.split("/")
        if case.startswith("T") and key not in ("xml", "diagnostic", "selected"):
            owner = name if key in ("acquire", "exit-race") else case
            expected.append((owner+"/make", "Make"))
        expected.append((name, {"S":"shared", "C":"build", "T":"ctest"}[case[0]]))
        if key in ("child", "survivor", "denied-stop", "writer"):
            expected.append((name+"/writer", "writer"))
    require([(r["id"],r["role"]) for r in recorded] == expected, "nested order")


def validate(bundle, mode):
    verify_pins()
    sources = load(bundle/"sources.json")
    producers(sources)
    schedule = load(bundle/"schedule.json")
    check_schedule(schedule)
    recorded = schedule["platform"]
    rows = []
    for phase in ("shared","BUILD","R7"):
        incoming = load(bundle/(phase+".in"))
        raw = load(bundle/(phase+".json"))
        require([r["ID"] for r in incoming] == [r["ID"] for r in raw], "phase mismatch")
        require(all(r["ID"].startswith({"shared":"S","BUILD":"C","R7":"T"}[phase]) for r in incoming), "wrong phase")
        for stimulus in incoming:
            name = stimulus["ID"]
            key = name.split("/")[1]
            rule, vec = RULES[key], VECTORS[name]
            require(stimulus == dict(ID=name, Key=key, Script=rule["script"], Wait=rule["wait"],
                                     Groups=rule["groups"], Samples=rule["samples"],
                                     Seconds=int(rule["outer_s"]), Cwd=vec["cwd"], Argv=vec["argv"]),
                    "changed stimulus")
        rows.extend(raw)
    for role in recorded:
        if role["role"] == "Make":
            owners = [r for r in rows if r["ID"].startswith("T") and
                      (r["ID"] if r["ID"].endswith(("/acquire","/exit-race")) else r["ID"].split("/")[0])
                      == role["id"].removesuffix("/make")]
            require(owners and VECTORS[owners[0]["ID"]]["cwd"] == role["cwd"], "owner directory")
            require(owners and role["executable"] == "/usr/bin/make" and role["wait"] == "makeProcess" and
                    role["owner"] == owners[0]["ID"] and all(r["MakeArgv"] == role["argv"] for r in owners),
                    "Make owner")
        elif role["role"] == "writer":
            require(role["id"] == role["owner"]+"/writer" and role["limit"] == 4 and
                    role["owner"] in VECTORS and VECTORS[role["owner"]]["cwd"] == role["cwd"] and
                    role["argv"] == ["$PY","-I","-B","-S","$FIXTURE","writer"], "nested writer")
    outside = load(bundle/"outside.json")
    reconcile(rows, outside)
    result = dict(kind="synthetic", cases=61, invocations=len(rows), live_credit=0,
                  max_seconds=schedule["seconds"], raw={f.name:sha(f.read_bytes()) for f in bundle.iterdir()
                                                        if f.name != "verdict.json"})
    if mode == "controls":
        from controls import exercise
        result["controls"] = exercise(rows, outside, sources, schedule)
    save(bundle/"verdict.json", result)


if __name__ == "__main__":
    validate(Path(sys.argv[1]), sys.argv[2])
