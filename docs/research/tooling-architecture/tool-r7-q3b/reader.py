"""Independent contract checks over the same observations read by BUILD."""
import copy
import csv
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NS = 1_000_000_000


def check(ok, why):
    if not ok:
        raise ValueError(why)


def unique(pairs):
    check(len(dict(pairs)) == len(pairs), "duplicate key")
    return dict(pairs)


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def signed(value):
    if value is None:
        return None
    code, sig = value["code"], value["signal"]
    check(type(code) is type(sig) is int and
          ((code == -1 and 0 < sig < 128) or (0 <= code <= 255 and sig == 0)), "status")
    return -sig if sig else code


def verify(consumer, row, expected):
    name, primary, code, retired, stops, consumed, absence = expected
    trace = row["Trace"]
    steps = trace["steps"]
    ops = [step["operation"] for step in steps]
    calls = row["Operations"] or []
    by = dict(zip(ops, steps))
    check(row["Case"] == name and trace["primary"] == primary, "primary")
    check(len(by) == len(ops), "duplicate")
    check(row["Code"] == (None if code == "-" else int(code)), "return")
    check(trace["cancelled"] is (name in ("cancel", "pre-cancel", "race")), "cancel")
    check(row["Timeout"] is (primary == "timeout"), "timeout")
    check(trace["retired"] is bool(int(retired)), "retirement")
    check(row["Eligible"] is (name in ("normal", "interrupted", "pending-wait")), "eligibility")
    check([row["Stops"], row["Consumed"], row["Absence"]] == list(map(int, expected[4:])), "counts")
    check(calls.count("stop") == int(stops) and calls.count("absence") == int(absence), "platform")
    if name in ("before", "ignored", "launch", "pre-cancel"):
        check(not trace.get("pid") and not row["Releases"] and not row["Budget"], "nonstart")
        check(ops == (["launch"] if name == "launch" else []), "construction")
        check(calls == {"before": ["open"], "launch": ["open","start","close"]}.get(name, []), "pre-acquisition")
        return

    check(trace["pid"] == 41 and row["Releases"] == 1 and calls[-1] == "release", "handle")
    check(calls[:3] == ["open","start","close"] and calls.count("start") == 1, "acquisition")
    check(ops[0] == "acquire" and ops[-1] == "release" and "seal" in ops, "authority")
    ranks = "acquire observe members authority recheck kill settlement_poll additional settle seal reap absent release".split()
    check(ops == sorted(ops, key=ranks.index), "order")
    check(("observe" in ops) == (name != "after"), "observation")
    check(signed(by.get("observe", {}).get("exit")) == row["Code"], "primary sample")
    check(("kill" in ops) == bool(int(stops)), "stop")
    check(("absent" in ops) == bool(int(absence)), "final lookup")
    check(("exit" in by.get("reap", {})) == bool(int(consumed)), "consumption")
    lost = {"C07-lost":"observe", "C07-authority":"authority", "C07-reap":"reap"}.get(name)
    check([k for k in ops if by[k].get("ownership_lost")] == ([lost] if lost else []), "lost waiter")
    check(("members" in ops) == (lost != "observe"), "membership")
    check(("settle" in ops) == (lost not in ("observe","authority")), "settlement")
    check(("reap" in ops) == ("settle" in ops), "wait")
    if lost:
        check(set(ops[ops.index(lost)+1:]) <= {"seal","release"}, "post-loss")
    check(("authority" in ops) == (bool(int(stops)) or name in ("C07-authority","BUILD-F1")), "permission")
    check(("recheck" in ops) == ("exit" in by.get("authority", {})), "recheck")
    check(("additional" in ops) == ("settlement_poll" in ops) == (name in ("C06-poll","C05-persistent")), "poll")
    if stops == "1":
        check("authority" in ops and "error" not in by["authority"], "unauthorized stop")
        check("wait" not in calls[:calls.index("stop")], "post-wait action")
    if name == "pending-wait":
        check(calls.count("wait") == 3, "retry")
    budget = NS if consumer == "BUILD" else 5 * NS
    if name == "R7-expiry":
        check(0 < row["Budget"] < 2_000_000 and row["Elapsed"] > row["Budget"], "expiry")
    else:
        check(row["Budget"] == budget, "deadline")
    check(0 < trace["retirement_ns"] <= row["Elapsed"], "duration")
    if trace["retired"]:
        check(row["Elapsed"] <= row["Budget"] and not any("error" in s for s in steps), "late or failed")
        check(by["settle"]["members"] == [41] and "exit" in by["settle"], "drain")
    else:
        check(any("error" in s for s in steps) or row["Elapsed"] > row["Budget"], "unexplained failure")

    # Compare each phase with the first value, including zero and signal.
    samples = [(k, signed(by[k].get("exit"))) for k in ops
               if k in ("observe","authority","settlement_poll","settle","reap")]
    first = next((x for _,x in samples if x is not None), None)
    conflicts = {}
    for k, value in samples:
        if value is not None and value != first:
            conflicts[k] = "changed"
    if name == "C06-gone":
        check("exit" not in by["settle"], "pending")
        conflicts["settle"] = "disappeared"
    check(conflicts == {k: by[k]["terminal_conflict"] for k in ops if "terminal_conflict" in by[k]}, "conflict")
    if name.startswith("C06-") or name == "BUILD-F1":
        check(first == 0 and conflicts and not trace["retired"], "missing contradiction")
    expected_errors = {
        "C05-denied":"members", "C05-stop-denied":"kill", "C05-final-denied":"absent",
        "C05-persistent":"settle","C07-reuse":"absent","C07-release":"release","C07-timeout":"reap",
        "after":"acquire","observe":"observe",
    }
    failures = {k for k in ops if by[k].get("error")}
    check(failures == (set(conflicts) | {s for s in (lost,expected_errors.get(name)) if s}), "failure phase")
    if name == "BUILD-F1":
        check(set(conflicts) == {"settle","reap"} and "kill" not in ops, "F1")
    for k in ops:
        ids = by[k].get("members")
        if ids is not None:
            check(ids in ([41], [41,42]), "invalid members")
    if name in ("C05-member","C05-stop-denied","C05-persistent","C06-poll","C07-authority"):
        check(by["members"].get("members") == [41,42], "survivor")
    if name in ("C07-reuse","C05-final-denied"):
        check(by["absent"].get("error"), "absent")
    if name == "C07-timeout":
        check("error" in by["reap"] and row["Elapsed"] >= budget, "unconsumed")


def verify_streams(path):
    records = read(path)
    check(set(records) == {"complete","deadline","overflow","delayed-writer","denied"}, "streams")
    for name,p in records.items():
        life = p["Lifecycle"]
        check(p["Exit"] == 0 and life["Trace"]["retired"] and life["Routing"] == "inventory", "stream primary")
        check(life["Complete"] is (name == "complete") and bool(p["Error"]) == (name != "complete"), "early completion")
        check((life["ElapsedNS"] > life["BudgetNS"]) == (name == "deadline"), "stream time")
    return {k:p["Lifecycle"]["Complete"] for k,p in records.items()}


def outside_group():
    # Independent negative joins with Q1a's retained detached descendant.
    # No sampling or rights to signal an identity outside the group.
    old = read(HERE.parent/"tool-r7-q1a/evidence/baseline.json")
    rows = old["reader"]["detached clear=False errors=False"]["peak"]["processes"]
    outside = {r["pid"] for r in rows if r["parent"] == 42 and r["group"] != 42}
    check(outside == {43}, "detached fixture")
    results = {}
    for phase in ("committed","discarded","memory_failure","identity_failure"):
        for result in ("present","changed","error","absent"):
            sample = old["sampler"][phase+" "+result]
            # A boolean without a bound final lookup cannot discharge a family.
            witnessed = (sample["lookups"] == [43,43] and sample["outside"] == {"43":[43,123,456]}
                         and result == "absent")
            check(witnessed == (phase != "identity_failure" and result == "absent"),"family witness")
            results[phase+" "+result] = dict(reported=sample["family_clear"], witnessed=witnessed,
                                             retain_scratch=not witnessed or phase!="committed",grant=False)
    for label, lookup in (("missing",{}), ("denied",{43:"error"}), ("present",{43:"present"}),
                          ("replaced",{43:"changed"}), ("final",{43:"absent"})):
        unresolved = sorted(pid for pid in outside if lookup.get(pid) != "absent")
        check(bool(unresolved) == (label != "final"), "family resolution")
        results[label] = dict(outstanding=unresolved, retain_scratch=bool(unresolved), grant=False)
    return results


def main(folder):
    with (HERE/"expected.tsv").open() as stream:
        expected = list(csv.reader(stream, delimiter="\t"))[1:]
    result = {"controls":{}, "omissions":{}, "family":outside_group(),
              "streams":verify_streams(folder/"streams.json")}
    result["mutations"] = {}
    for who in ("BUILD","R7"):
        path = folder/(who+".json")
        records = read(path)
        required = [r for r in expected if not r[0].startswith("R7-" if who=="BUILD" else "BUILD-")]
        verdicts, mutations = {}, []
        for row,want in zip(records,required,strict=True):
            verify(who,row,want)
            name = want[0]
            verdicts[name] = dict(primary=want[1],retired=bool(int(want[3])),eligible=row["Eligible"])
            for i,step in enumerate(row["Trace"]["steps"]):
                changed = copy.deepcopy(row)
                del changed["Trace"]["steps"][i]
                try:
                    verify(who,changed,want)
                except (ValueError, KeyError):
                    mutations.append([name,step["operation"]])
                else:
                    raise ValueError(f"accepted omission {who} {name} {step}")
            if name.startswith("C06-") or name == "BUILD-F1":
                for action in ("hide conflict","claim retirement","replace primary"):
                    changed = copy.deepcopy(row)
                    if action == "hide conflict":
                        for s in changed["Trace"]["steps"]:
                            s.pop("terminal_conflict",None)
                    elif action == "claim retirement":
                        changed["Trace"]["retired"] = True
                    else:
                        changed["Code"] = 7
                    try:
                        verify(who,changed,want)
                    except ValueError as error:
                        result["mutations"][who+"/"+name+"/"+action] = str(error)
                    else:
                        raise ValueError("accepted "+action)
        result["controls"][who] = verdicts
        result["omissions"][who] = mutations
        result[who] = hashlib.sha256(path.read_bytes()).hexdigest()
    (folder/"verdicts.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
