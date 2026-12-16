"""Adapted from V.0 controls. Reconcile the original catalogue by label. Every negative must fail at the named check."""
from copy import deepcopy

from bindings import SUBJECT, git, require, digest, load, sha
from driver import HERE, MIB, Recorder, admit, sequence, price
from reader import producers, check_schedule
from replay import compare, reconcile
import csv
import baseline
import reader as v0
import operations
import uncapped


# V.0's only check of a supplied drain deadline, in its own overlay.
V0_PREDICATE = "if until.Sub(x.Now) > ctestRetirement {"
RETIREMENT = "const ctestRetirement = 5 * time.Second"


def exercise(rows, outside, sources, schedule, decisions, faults, sidecar):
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

    groups = operations.groups([r for r in rows if r["ID"].startswith("T")])
    by_owner = {o["ID"]: o for o in decisions}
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
            who = operations.owner(name)
            op, legs = by_owner[who], groups[who]
            if op["Claim"] and source is legs[-1]:
                names = [r["ID"] for r in legs]
                # Inherited labels and reasons on the renamed decision fields.
                for label, why, change_op in (
                        ("lost-claim", "logical claim", dict(Claim=False)),
                        ("cleanup-as-release", "false release", dict(SilentHelperRelease=True)),
                        ("false-ack", "Make acknowledgement", dict(ComputedAck=0))):
                    reject(name+"/"+label, why,
                           lambda: operations.operation(dict(op, **change_op), legs, names))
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
    original = load(HERE/"evidence/controls.json")["controls"]
    require(rejected == original["rejected"] and len(rejected) == 1140, "legacy catalogue")
    require(identical == original["adjacent_identical_polls"], "ambiguity inventory")
    require(partial == original["partial"], "preparation refusal")
    moved = {k: "operation" for k in rejected
             if k.endswith(("/lost-claim", "/cleanup-as-release", "/false-ack"))}
    result = dict(inherited=rejected.copy(), inherited_count=len(rejected),
                  relocated=moved, superseded=[], adjacent_identical_polls=identical, partial=partial,
                  complete_live_campaign=False)
    before = witnesses(faults)
    relabel, amendment = catalogue()
    added, relabelled = additions(reject, groups, by_owner, outside, rows, faults, relabel)
    amended = amend(reject, groups, decisions, faults, sidecar, amendment)
    new = {k:v for k, v in rejected.items() if k not in original["rejected"]}
    require(set(new) == added | amended and not added & amended, "unmapped additions")
    require(len(added) == 194 and len(relabelled) == 4 and len(amended) == 230, "amendment counts")
    result.update(before=before, added={k: new[k] for k in sorted(added)}, added_count=len(added),
                  relabelled=relabelled, amended={k: new[k] for k in sorted(amended)},
                  amended_count=len(amended), count=len(rejected))
    return result


def catalogue():
    """Split the frozen amendment catalogue into relabels and new controls."""
    with (baseline.HERE/"continuity.tsv").open() as f:
        rows = list(csv.reader(f, delimiter="\t"))
    require(rows[0] == ["finding", "selection", "mutation", "required check", "replaces"], "amendment catalogue")
    relabel, amendment = {}, []
    for finding, selection, mutation, why, replaces in rows[1:]:
        if replaces == "-":
            amendment.append((finding, selection, mutation, why))
        else:
            require((finding, selection, mutation) not in relabel, "amendment catalogue")
            relabel[finding, selection, mutation] = replaces, why
    return relabel, amendment


def witnesses(faults):
    """Reopen V.0 raw inputs, never overwrite the published verdict."""
    old = baseline.BUNDLE
    records = [r for phase in ("shared", "BUILD", "R7") for r in load(old/(phase+".json"))]
    outside = load(old/"outside.json")
    v0.reconcile(records, outside)
    result = {}
    for row, observed in zip(records, outside):
        uncapped.replay(row)
        name = row["ID"]
        if name.startswith("T10"):
            changed = deepcopy(row)
            calls = changed["Calls"]
            require(len(calls) == 5010 and calls[-3]["Begin"] == calls[-2]["End"] == 5_000_090_000
                    and [e["Op"] for e in calls[-3:-1]] == ["exit", "members"], "original T10")
            calls[-3], calls[-2] = calls[-2], calls[-3]
            v0.compare(changed, observed)
            try:
                uncapped.replay(changed)
            except ValueError as e:
                require(str(e) == "settlement order", "swap failed elsewhere")
            else:
                raise AssertionError("accepted original swap")
            result[name] = dict(unchanged=digest(row), swapped=digest(changed), accepted_v0=True,
                                rejected_v0a="settlement order", tail=calls[-3:])
        if name.startswith(("T02", "T03", "T04")):
            result[name] = {k: row[k] for k in ("Ack","Release","Claim","LockClosed","Started","Boundary")}
        if name.startswith("T06"):
            # Apply V.0's duration predicate, bound to its source text, to the
            # recorded restart trial. V.0a must reject the same record.
            entry = row["Calls"][-1]["End"]
            original = row["Retiring"] + row["Budget"]
            require(V0_PREDICATE in (baseline.V0/"ctest.go.txt").read_text() and RETIREMENT in git(
                "show", SUBJECT+":tools/internal/cteststage/retirement.go").decode().splitlines(), "V.0 predicate")
            trial = faults[operations.owner(name)+"/restart"]["Children"][0]
            drained = trial["Drain"]
            accepted = not drained["Supplied"] - drained["Entry"] > 5_000_000_000
            require(accepted and drained["Entry"] == entry and original == 5_000_040_000 and
                    drained["Supplied"] > original, "original T06")
            try:
                operations.drain(deepcopy(trial), "writer")
            except ValueError as e:
                require(str(e) == "original deadline", "restart failed elsewhere")
            else:
                raise AssertionError("accepted restarted deadline")
            result[name] = dict(released=entry, until=original, entry=drained["Entry"],
                                supplied=drained["Supplied"], v0_predicate=V0_PREDICATE,
                                accepted_v0=accepted, rejected_v0a="original deadline",
                                diagnostic=row["Failure"])
    require(len(result) == 16, "before witnesses")
    return result


def corrupt_calls(row, mutation):
    calls = row["Calls"]
    if mutation == "reverse-retries":
        waits = [c for c in calls if c["Op"] == "wait"]
        waits[0]["Result"], waits[1]["Result"] = waits[1]["Result"], waits[0]["Result"]
        return
    i = len(calls) - 3
    if mutation in ("middle-swap", "omit-pair", "extra-pair", "extra-members"):
        i -= 2 * (i // 4)
    require(calls[i]["Op"] == "exit" and calls[i+1]["Op"] == "members" and
            calls[i]["Begin"] == calls[i+1]["End"], "equal-time pair")
    if mutation.endswith("-swap"):
        calls[i], calls[i+1] = calls[i+1], calls[i]
    elif mutation == "omit-exit":
        del calls[i]
    elif mutation == "omit-members":
        del calls[i+1]
    elif mutation == "extra-exit":
        calls.insert(i, calls[i].copy())
    elif mutation == "extra-members":
        calls.insert(i+1, calls[i+1].copy())
    elif mutation == "omit-pair":
        del calls[i:i+2]
    elif mutation == "extra-pair":
        calls[i:i] = deepcopy(calls[i:i+2])
    elif mutation == "late-conflict":
        calls[i]["Result"] = "0"
    elif mutation == "false-lone":
        calls[i+1]["Result"] = "[41]"
    elif mutation == "post-seal-wait":
        calls.insert(-1,dict(calls[-1], Op="wait", Result="-9", End=calls[-1]["Begin"]))
    else:
        raise ValueError(mutation)


def corrupt_operation(mutation, op, legs):
    events = op["Events"]
    if mutation.startswith("early-"):
        kind = {"early-ack":"ack", "early-release":"decision", "early-close":"close"}[mutation]
        events.insert(3, events.pop(next(i for i,e in enumerate(events) if e["Kind"] == kind)))
    elif mutation.endswith("-replacement"):
        events[3][mutation.split("-")[0].title()] = "replacement"
    elif mutation == "reverse-legs":
        legs.reverse()
    elif mutation == "reset-expiry":
        legs[1]["Boundary"] += legs[0]["Completed"]
    elif mutation == "reset-clock":
        legs[1]["Calls"][0]["Begin"] = 0
    elif mutation == "duplicate-ack":
        events.insert(-4, events[-4].copy())
    elif mutation == "wrong-field":
        legs[1]["Field"] = legs[0]["Field"]
    elif mutation == "failed-first-continued":
        legs.append(legs[0])
    elif mutation == "second-without-room":
        legs[1]["Started"] = 10_000_010_000
    elif mutation == "missing-full":
        op["Full"] = False
    elif mutation == "missing-report":
        op["Report"] = False
    elif mutation == "lost-diagnostic":
        legs[1]["Data"][1]["Raw"] = ""
    else:
        raise ValueError(mutation)


def corrupt_drain(mutation, row, proof):
    data = row["Drain"]
    if mutation == "restarted":
        data["Supplied"] = data["Entry"] + 5_000_000_000
    elif mutation == "changed-entry":
        data["Entry"] += 1
    elif mutation == "omit-clock":
        del data["Completed"]
    elif mutation == "changed-completion":
        data["Completed"] -= 1
    elif mutation == "changed-elapsed":
        row["Elapsed"] += 1
    elif mutation == "missing-independent":
        del proof["drain_ns"]
    elif mutation == "uncapped":
        data["Supplied"] = row["Retiring"] + 5_000_000_000
    elif mutation == "invented-window":
        data["Supplied"] = 1
    elif mutation == "false-success":
        row["Complete"] = True
    elif mutation != "restarted-substitution":
        raise ValueError(mutation)


def additions(reject, groups, by_owner, outside, rows, faults, relabel):
    added, relabelled = set(), {}
    proofs = {w["id"]: w for w in outside}
    pairs = [k for k,v in groups.items() if len(v) == 2]
    listings = [r for group in groups.values() for r in group if r["Drain"] is not None]
    require(len(pairs) == 6 and len(listings) == 16, "control families")
    with (baseline.HERE/"mutations.tsv").open() as f:
        frozen = list(csv.reader(f, delimiter="\t"))[1:]
    used = set()
    for finding, selection, mutation, frozen_why in frozen:
        why = frozen_why
        if (finding, selection, mutation) in relabel:
            replaces, why = relabel[finding, selection, mutation]
            require(replaces == frozen_why, "amendment catalogue")
            used.add((finding, selection, mutation))

        def test(identity, action):
            label = f"{finding}/{identity}/{mutation}"
            reject(label, why, action)
            added.add(label)
            if why != frozen_why:
                relabelled[label] = dict(frozen=frozen_why, required=why)

        # Every control first replays its intact input in the same call.
        if finding == "F1":
            selected = [r for r in rows if (r["ID"].startswith("T10") if selection == "T10 both"
                                             else r["ID"].endswith("/interrupted-wait"))]
            require(len(selected) == (2 if selection == "T10 both" else 1), "call controls")
            for source in selected:
                uncapped.replay(deepcopy(source))
                row = deepcopy(source)
                corrupt_calls(row, mutation)
                test(row["ID"], lambda: uncapped.replay(row))
        elif finding == "F2":
            targets = [k for k in pairs if selection == "all pairs" or k.startswith(selection[:3])]
            require(len(targets) == (6 if selection == "all pairs" else 2), "pair controls")
            for name in targets:
                fault = {"failed-first-continued":"failed-first", "second-without-room":"second-no-room"}.get(mutation,"")
                if fault:
                    trial = deepcopy(faults[name+"/"+fault])
                    op, legs = trial["Operation"], trial["Children"]
                else:
                    op, legs = deepcopy(by_owner[name]), deepcopy(groups[name])
                names = [r["ID"] for r in groups[name]]
                operations.operation(deepcopy(op), deepcopy(legs), names, fault)
                corrupt_operation(mutation, op, legs)
                test(name, lambda: operations.operation(op, legs, names, fault))
        else:
            require(finding == "F3", "unknown finding")
            fault = ""
            if selection == "all scheduled listings":
                targets = listings
            elif selection == "T06 both":
                targets = [r for r in listings if r["ID"].startswith("T06")]
            else:
                fault = {"late EOF":"late", "capped":"capped", "refusal":"refusal"}[selection]
                targets = faults["T01.1/"+fault]["Children"]
            require(targets, "drain controls")
            for source in targets:
                name = source["ID"]
                key = name.split("/")[1]
                # A fault child has no outside proof of its own.
                proof = None if fault else proofs[name]
                operations.drain(deepcopy(source), key, deepcopy(proof), fault)
                row, proof = deepcopy(source), deepcopy(proof)
                if mutation == "restarted-substitution":
                    row = deepcopy(faults[operations.owner(name)+"/restart"]["Children"][0])
                corrupt_drain(mutation, row, proof)
                test(name, lambda: operations.drain(row, key, proof, fault))
    require(used == set(relabel), "unused relabel")
    return added, relabelled


def corrupt_identity(mutation, raw, records, name, sidecar, following):
    entry = raw[1]
    if mutation == "lock-descriptor":
        entry["Lock"]["Inode"] += 1
    elif mutation == "directory-replacement":
        entry["Lock"]["Inode"] += 1
        entry["Directory"]["Inode"] += 1
    elif mutation == "marker-gap":
        entry["Marker"] = None
    elif mutation == "marker-replacement":
        entry["Marker"]["Inode"] += 1
    elif mutation == "marker-rewrite":
        entry["Marker"]["SHA256"] = "0" * 64
    elif mutation == "retained-after-release":
        raw[-1]["Marker"] = deepcopy(raw[0]["Marker"])
    elif mutation == "lost-claim-marker":
        raw[-1]["Marker"] = None
    elif mutation == "missing-identity":
        raw.pop()
    elif mutation == "ordinal-drift":
        records[name]["Events"][1]["MarkerIdentity"] = 2
    elif mutation == "shared-identity":
        other = sidecar[following][0]
        for e in raw:
            e["Lock"], e["Directory"] = deepcopy(other["Lock"]), deepcopy(other["Directory"])
    else:
        raise ValueError(mutation)


def amend(reject, groups, decisions, faults, sidecar, amendment):
    """Run the amendment controls after the whole pass checks intact."""
    amended = set()
    records = {op["ID"]: op for op in decisions}
    records.update((k, v["Operation"]) for k, v in faults.items())
    operations.identities(records, sidecar)
    order = [op["ID"] for op in decisions]
    by_owner = {op["ID"]: op for op in decisions}
    selections = {
        "all operations": order,
        "released operations": [k for k in order if by_owner[k]["HelperRelease"]],
        "retained operations": [k for k in order if not by_owner[k]["HelperRelease"]],
        **{f"{case} both": [k for k in order if k.startswith(case+".") and "/" not in k]
           for case in ("T02", "T03", "T04")}}
    require([len(selections[k]) for k in ("all operations", "released operations", "retained operations",
                                           "T02 both", "T03 both", "T04 both")] == [22, 6, 16, 2, 2, 2],
            "amendment selections")
    probes = {"unreached-evidence": ("Reached", False), "released-evidence": ("HelperRelease", True),
              "silent-evidence": ("Error", ""), "reached-registration": ("Reached", True),
              "reached-diagnostic": ("Reached", True)}
    for finding, selection, mutation, why in amendment:
        for name in selections[selection]:
            label = f"{finding}/{name}/{mutation}"
            legs = groups[name]
            names = [r["ID"] for r in legs]
            op = deepcopy(by_owner[name])
            if mutation == "legacy-decision" or mutation in probes:
                operations.operation(deepcopy(op), deepcopy(legs), names)
                if mutation == "legacy-decision":
                    op["Release"] = op["HelperRelease"]
                else:
                    field, value = probes[mutation]
                    op["EvidenceProbe"][field] = value
                reject(label, why, lambda: operations.operation(op, deepcopy(legs), names))
            else:
                side, recs = deepcopy(sidecar), deepcopy(records)
                following = order[(order.index(name)+1) % len(order)]
                corrupt_identity(mutation, side[name], recs, name, sidecar, following)
                reject(label, why, lambda: operations.identities(recs, side))
            amended.add(label)
    return amended
