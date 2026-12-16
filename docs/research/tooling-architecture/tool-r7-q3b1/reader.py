"""Independent Q3b.1 contract checks over the same observations read by BUILD.

Adapted from the superseded Q3b reader. Boundary rows also follow the
frozen windows.tsv. BUILD rows must match the superseded campaign byte for
byte, and shared R7 rows may differ only by the added retirement offset.
Every launched row also reconciles its ordered trace with the platform call
log, counts and boundary clocks under the frozen lifecycle.md contract.
"""
import copy
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NS = 1_000_000_000
SUPERSEDED = HERE.parent/"tool-r7-q3b/evidence"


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


def windows():
    with (HERE/"windows.tsv").open() as stream:
        rows = list(csv.reader(stream, delimiter="\t"))
    check(rows[0] == ["case","window","timeout","cancelled","survivor","failures"], "windows header")
    return {r[0]:dict(window=r[1],timeout=r[2]=="1",cancelled=r[3]=="1",survivor=r[4]=="1",
                      failures=set() if r[5]=="-" else set(r[5].split(","))) for r in rows[1:]}


WINDOWS = windows()


def boundary(row, rule):
    # Admission reserved the allowance after the cutoff. Retirement ended
    # no later than the boundary and its size matches the frozen window.
    budget, allowance = row["Budget"], 5 * NS
    cutoff, retiring, end = (row.get(k) for k in ("Cutoff","Retiring","Boundary"))
    check(None not in (cutoff, retiring, end), "boundary clocks")
    check(cutoff + allowance <= end, "reserved allowance")
    check(retiring + budget <= end, "boundary extension")
    if rule == "full":
        check(budget == allowance, "full window")
    elif rule == "capped":
        check(0 < budget < allowance and retiring + budget == end, "capped window")
    else:
        check(rule == "expired" and budget <= 0, "expired window")


CALLS = ("open","start","close","exit","members","stop","wait","absence","release")
# The test kit records only the first calls of each polled kind (script.go).
CAP = {"exit": 5, "members": 5, "wait": 4}
COUNTED = ("exit", "members", "wait")
LIFECYCLE = ("observe","members","authority","recheck","kill","stop_expired",
             "settlement_poll","additional","settle","reap","absent")


def boundary_refused(row, step):
    error = step.get("error") or ""
    if "enclosing boundary reached" in error:
        return True
    if None in (row.get("Retiring"), row.get("Boundary")):
        return False
    return "deadline exceeded" in error and row["Retiring"] + row["Budget"] == row["Boundary"]


def account(row, steps, body, first):
    # Parse the lifecycle calls step by step. A state is the log position and
    # the recorded count of each capped kind. Calls past the cap are issued
    # but not recorded, so the parse consumes them invisibly.
    def emit(states, kind):
        out = set()
        for pos, counts in states:
            if kind in CAP and counts[COUNTED.index(kind)] >= CAP[kind]:
                out.add((pos, counts))
            elif pos < len(body) and body[pos] == kind:
                if kind in CAP:
                    i = COUNTED.index(kind)
                    counts = counts[:i] + (counts[i] + 1,) + counts[i+1:]
                out.add((pos + 1, counts))
        return out

    def run(states, kinds):
        for kind in kinds:
            states = emit(states, kind)
        return states

    def repeat(states, kinds, least):
        for _ in range(least):
            states = run(states, kinds)
        seen = frontier = set(states)
        while frontier:
            frontier = run(frontier, kinds) - seen
            seen = seen | frontier
        return seen

    states = {(0, (0, 0, 0))}
    known = False
    i = 0
    while i < len(steps):
        step = steps[i]
        op = step["operation"]
        refused = boundary_refused(row, step)
        if op not in LIFECYCLE or first is not None and i > first:
            pass
        elif op == "observe":
            states = repeat(states, ["exit"], 0 if refused else 1)
        elif op in ("members", "recheck"):
            states = states if refused else emit(states, "members")
        elif op == "authority":
            states = states if refused else emit(states, "exit")
        elif op == "kill":
            states = states if refused else emit(states, "stop")
        elif op in ("settlement_poll", "settle"):
            group = [s["operation"] for s in steps[i:i+3]]
            witnessed = op == "settlement_poll"
            check(group == ["settlement_poll","additional","settle"] if witnessed else True, "settlement group")
            if not known:
                states = repeat(states, ["exit"], 0)
            if witnessed:
                states = repeat(run(states, ["exit","members"]), ["exit","members"], 0)
                i += 2
            final = steps[i]
            if "members" in final:
                states = run(states, ["exit","members"])
            elif boundary_refused(row, final):
                states = run(states, ["exit"]) | (set() if "exit" in final else states)
            elif "terminal_conflict" in final or not final.get("error"):
                states = run(states, ["exit"])
            else:
                states = run(states, ["exit"]) | run(states, ["exit","members"])
            step = final
        elif op == "reap":
            states = repeat(states, ["wait"], 0 if refused else 1)
        elif op == "absent":
            states = states if refused else emit(states, "absence")
        known = known or "exit" in step
        i += 1
    return any(pos == len(body) for pos, _ in states)


def reconcile(name, row, steps, ops, by, calls):
    check(set(calls) <= set(CALLS), "call kind")
    check(calls[:3] == ["open","start","close"] and calls[-1] == "release" and
          all(calls.count(k) == 1 for k in ("open","start","close","release")), "envelope")
    body = calls[3:-1]
    phases = "".join("w" if k == "wait" else "a" if k == "absence" else "o" for k in body)
    check(re.fullmatch("o*w*a?", phases), "call order")
    refusals = [i for i, s in enumerate(steps) if s["operation"] in LIFECYCLE and boundary_refused(row, s)]
    first = refusals[0] if refusals else None
    if first is not None:
        check(all(boundary_refused(row, s) for s in steps[first:] if s["operation"] in LIFECYCLE), "monotonic boundary")
    if row.get("Boundary") is not None and row["Boundary"] <= 0:
        check(body == [], "lifecycle after boundary")
    blocked = first is not None and "reap" in ops and ops.index("reap") > first
    waits = 3 if name == "pending-wait" else 4 if name == "C07-timeout" else 0 if "reap" not in ops or blocked else 1
    check(calls.count("wait") == waits, "waits")
    consumed = "exit" in by.get("reap", {})
    check(row["Consumed"] == int(consumed) and (waits > 0 or not consumed), "consumption")
    check(row["Stops"] == calls.count("stop") and row["Absence"] == calls.count("absence"), "probe counts")
    check(account(row, steps, body, first), "call accounting")


def verify(consumer, row, expected):
    name, primary, code, retired, stops, consumed, absence = expected
    rule = WINDOWS.get(name)
    trace = row["Trace"]
    steps = trace["steps"]
    ops = [step["operation"] for step in steps]
    calls = row["Operations"] or []
    by = dict(zip(ops, steps))
    check(row["Case"] == name and trace["primary"] == primary, "primary")
    check(len(by) == len(ops), "duplicate")
    check(row["Code"] == (None if code == "-" else int(code)), "return")
    check(trace["cancelled"] is (name in ("cancel", "pre-cancel", "race") or bool(rule and rule["cancelled"])), "cancel")
    check(row["Timeout"] is (rule["timeout"] if rule else primary == "timeout"), "timeout")
    clocks = [k for k in ("Cutoff","Retiring","Boundary") if k in row]
    if consumer == "BUILD" or name in ("before","ignored","launch","pre-cancel") or name == "R7-no-room":
        check(clocks == [], "unexpected clocks")
    elif rule is None:
        check(clocks == ["Retiring"] and row["Retiring"] > 0, "retirement offset")
    check(trace["retired"] is bool(int(retired)), "retirement")
    check(row["Eligible"] is (name in ("normal", "interrupted", "pending-wait")), "eligibility")
    check([row["Stops"], row["Consumed"], row["Absence"]] == list(map(int, expected[4:])), "counts")
    check(calls.count("stop") == int(stops) and calls.count("absence") == int(absence), "platform")
    if name in ("before", "ignored", "launch", "pre-cancel", "R7-no-room"):
        check(not trace.get("pid") and not row["Releases"] and not row["Budget"], "nonstart")
        check(ops == (["launch"] if name == "launch" else []), "construction")
        check(calls == {"before": ["open"], "launch": ["open","start","close"],
                        "R7-no-room": ["open","close"]}.get(name, []), "pre-acquisition")
        return

    check(trace["pid"] == 41 and row["Releases"] == 1 and calls[-1] == "release", "handle")
    check(calls[:3] == ["open","start","close"] and calls.count("start") == 1, "acquisition")
    check(ops[0] == "acquire" and ops[-1] == "release" and "seal" in ops, "authority")
    ranks = "acquire observe members authority recheck kill settlement_poll additional settle seal reap absent release".split()
    check(ops == sorted(ops, key=ranks.index), "order")
    reconcile(name, row, steps, ops, by, calls)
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
    survivor = name in ("C06-poll","C05-persistent") or bool(rule and rule["survivor"])
    check(("additional" in ops) == ("settlement_poll" in ops) == survivor, "poll")
    if stops == "1":
        check("authority" in ops and "error" not in by["authority"], "unauthorized stop")
        check("wait" not in calls[:calls.index("stop")], "post-wait action")
    if name == "pending-wait":
        check(calls.count("wait") == 3, "retry")
    budget = NS if consumer == "BUILD" else 5 * NS
    if rule:
        boundary(row, rule["window"])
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
    wanted = rule["failures"] if rule else {s for s in (lost,expected_errors.get(name)) if s}
    check(failures == (set(conflicts) | wanted), "failure phase")
    if rule and rule["failures"]:
        # Only local cleanup follows the boundary. No wait or probe was issued.
        check("wait" not in calls and "absence" not in calls and calls[-1] == "release", "post-boundary call")
        check(all("enclosing boundary reached" in by[k]["error"] or "deadline exceeded" in by[k]["error"]
                  for k in failures), "boundary refusal")
    if name == "BUILD-F1":
        check(set(conflicts) == {"settle","reap"} and "kill" not in ops, "F1")
    for k in ops:
        ids = by[k].get("members")
        if ids is not None:
            check(ids in ([41], [41,42]), "invalid members")
    if name in ("C05-member","C05-stop-denied","C05-persistent","C06-poll","C07-authority") or survivor:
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
        check(life.get("RetiringNS", 0) > 0 and "CutoffNS" not in life and "BoundaryNS" not in life, "stream clocks")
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


def parity(folder):
    # BUILD supplies no boundary. Its observations are unchanged byte for byte.
    check((folder/"BUILD.json").read_bytes() == (SUPERSEDED/"BUILD.json").read_bytes(), "BUILD parity")
    old = {r["Case"]:r for r in read(SUPERSEDED/"R7.json")}
    shared = 0
    for row in read(folder/"R7.json"):
        if row["Case"].startswith("R7-"):
            continue
        row = dict(row)
        retiring = row.pop("Retiring", None)
        check((retiring is None) == (not row["Trace"].get("pid")) and (retiring is None or retiring > 0) and
              row == old.pop(row["Case"]), "R7 parity "+row["Case"])
        shared += 1
    check(list(old) == ["R7-expiry"], "retired R7 case")
    return dict(BUILD="identical", R7_shared=shared, R7_difference="Retiring offset only", replaced=["R7-expiry"])


BOUNDARY_MUTATIONS = ("claim retirement","extend window","earlier boundary","late cutoff","hide refusal")


def catalogue():
    with (HERE/"mutations.tsv").open() as stream:
        rows = list(csv.reader(stream, delimiter="\t"))
    check(rows[0] == ["control","consumer","selection","action","calls","where","expected"], "catalogue header")
    return rows[1:]


def selected(selection, who, row):
    calls = row["Operations"] or []
    rule = WINDOWS.get(row["Case"]) if who == "R7" else None
    families = {
        "boundary-failure": bool(rule and rule["failures"]),
        "pre-start": row.get("Boundary") is not None and row["Boundary"] <= 0,
        "consumed": row["Consumed"] == 1,
        "absence": "absence" in calls,
        "waited": "wait" in calls,
        "launched": bool(row["Trace"].get("pid")),
    }
    return families[selection] if selection in families else selection == row["Case"]


def place(calls, where):
    last = len(calls) - 1 - calls[::-1].index("wait") if "wait" in calls else None
    return {"after:close": calls.index("close") + 1, "before:release": len(calls) - 1,
            "after:absence": calls.index("absence") + 1 if "absence" in calls else None,
            "before:absence": calls.index("absence") if "absence" in calls else None,
            "last:wait": last, "after:last:wait": None if last is None else last + 1}[where]


def variants(control, row):
    name, _, _, action, kinds, where, expected = control
    calls = row["Operations"]
    if action == "insert":
        check(expected == "reject", "catalogue expectation")
        at = place(calls, where)
        for kind in kinds.split(","):
            yield name+"/"+kind, calls[:at] + [kind] + calls[at:], False
    elif where == "each":
        check(action == "delete" and kinds == "any" and expected == "reject-unless-adjacent-poll", "catalogue sweep")
        for at, kind in enumerate(calls):
            poll = kind in ("exit","members") and kind in calls[max(0, at-1):at] + calls[at+1:at+2]
            yield f"{name}/{at}:{kind}", calls[:at] + calls[at+1:], poll
    else:
        check(action == "delete" and expected == "reject", "catalogue expectation")
        at = place(calls, where)
        check(calls[at] == kinds, "catalogue position")
        yield name, calls[:at] + calls[at+1:], False


def lifecycle_controls(who, row, want, result):
    for control in catalogue():
        if control[1] not in ("both", who) or not selected(control[2], who, row):
            continue
        for label, calls, poll in variants(control, row):
            changed = copy.deepcopy(row)
            changed["Operations"] = calls
            key = who+"/"+row["Case"]+"/"+label
            result["applied"][control[0]] = result["applied"].get(control[0], 0) + 1
            try:
                verify(who, changed, want)
            except (ValueError, KeyError) as error:
                result["rejected"][key] = str(error)
            else:
                check(poll, "accepted "+key)
                result["indistinguishable"].append(key)


def mutate(row, action):
    changed = copy.deepcopy(row)
    if action == "claim retirement":
        changed["Trace"]["retired"] = not changed["Trace"]["retired"]
    elif action == "extend window":
        changed["Budget"] += 1
    elif action == "earlier boundary":
        changed["Boundary"] -= 1
    elif action == "late cutoff":
        changed["Cutoff"] += 1
    else:
        for s in changed["Trace"]["steps"]:
            s.pop("error", None)
    return changed


def main(folder):
    with (HERE/"expected.tsv").open() as stream:
        expected = list(csv.reader(stream, delimiter="\t"))[1:]
    result = {"controls":{}, "omissions":{}, "family":outside_group(),
              "streams":verify_streams(folder/"streams.json")}
    result["mutations"] = {}
    result["lifecycle"] = dict(applied={}, rejected={}, indistinguishable=[])
    for who in ("BUILD","R7"):
        path = folder/(who+".json")
        records = read(path)
        required = [r for r in expected if not r[0].startswith("R7-" if who=="BUILD" else "BUILD-")]
        verdicts, mutations = {}, []
        for row,want in zip(records,required,strict=True):
            verify(who,row,want)
            name = want[0]
            verdicts[name] = dict(primary=want[1],retired=bool(int(want[3])),eligible=row["Eligible"])
            lifecycle_controls(who, row, want, result["lifecycle"])
            for i,step in enumerate(row["Trace"]["steps"]):
                changed = copy.deepcopy(row)
                del changed["Trace"]["steps"][i]
                try:
                    verify(who,changed,want)
                except (ValueError, KeyError):
                    mutations.append([name,step["operation"]])
                else:
                    raise ValueError(f"accepted omission {who} {name} {step}")
            if name in WINDOWS and name != "R7-no-room":
                for action in BOUNDARY_MUTATIONS:
                    try:
                        verify(who,mutate(row,action),want)
                    except ValueError as error:
                        result["mutations"][who+"/"+name+"/"+action] = str(error)
                    else:
                        if action != "hide refusal" or WINDOWS[name]["failures"]:
                            raise ValueError("accepted "+action+" "+name)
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
    check(set(WINDOWS) == {r[0] for r in expected if r[0].startswith("R7-")}, "frozen windows")
    # Every catalogue control must apply. A named control applies once.
    applied = result["lifecycle"]["applied"]
    for control in catalogue():
        families = ("boundary-failure","pre-start","consumed","absence","waited","launched")
        check(applied.get(control[0], 0) >= 1, "unapplied control "+control[0])
        if control[2] not in families:
            check(applied[control[0]] == 1, "named control "+control[0])
    result["parity"] = parity(folder)
    (folder/"verdicts.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
