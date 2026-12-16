"""Independent offline replay of the corrected raw bundle."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baseline
from bindings import load, require, save, sha, verify_pins
import reader as v0
import operations
import uncapped


def compare(row, witness):
    if row["ID"].startswith("T"):
        operations.child(row, witness)
    else:
        v0.compare(row, witness)
        uncapped.replay(row)


def reconcile(rows, outside):
    ids = [row["ID"] for row in rows]
    require(len(ids) == len(set(ids)), "duplicate invocation")
    require(ids == list(v0.VECTORS), "missing or reordered invocation")
    require(len(outside) == len(rows), "observer count")
    for row, witness in zip(rows, outside):
        try:
            compare(row, witness)
        except ValueError as error:
            raise ValueError(row["ID"] + " " + str(error)) from error


def validate_faults(groups, faults):
    wanted = {}
    for name, legs in groups.items():
        if len(legs) == 2:
            variants = ["failed-first", "second-no-room"]
        elif name == "T01.1":
            variants = ["capped", "refusal", "late"]
        elif name.startswith("T06"):
            variants = ["restart"]
        else:
            continue
        for fault in variants:
            wanted[name+"/"+fault] = name, fault
    require(set(faults) == set(wanted), "fault inventory")
    for identity, (name, fault) in wanted.items():
        trial = faults[identity]
        legs = trial["Children"]
        names = [r["ID"] for r in groups[name]]
        require(not operations.operation(trial["Operation"], legs, names, fault), "fault released")
        for i, row in enumerate(legs):
            if fault == "restart":
                # Mutant data must itself be a faithfully recorded 60 µs
                # extension, with unchanged bytes and a real timeout.
                good = groups[name][0]
                require(row["Calls"] == good["Calls"] and row["Trace"] == good["Trace"]
                        and row["Data"] == good["Data"] and not row["Complete"] and not row["EOF"]
                        and row["Failure"].splitlines() == ["context deadline exceeded"] * 2
                        and row["Drain"] == dict(good["Drain"], Supplied=5_000_100_000, Completed=5_000_100_000)
                        and row["Elapsed"] == 5_000_060_000 and row["Completed"] == row["Drain"]["Completed"],
                        "restart witness")
                try:
                    operations.child(row, None)
                except ValueError as error:
                    require(str(error) == "original deadline", "wrong deadline rejection")
                else:
                    raise ValueError("accepted restarted deadline")
            else:
                operations.child(row, None, "" if fault == "second-no-room" and not i else fault)


def validate(bundle, mode, identities):
    verify_pins()
    # Raw identities differ between passes. Keep them out of the bundle.
    require(identities.resolve().parent != bundle.resolve(), "sidecar inside the bundle")
    require(load(bundle/"amendment.json") == baseline.pins(), "amendment binding")
    sources = load(bundle/"sources.json")
    v0.producers(sources)
    schedule = load(bundle/"schedule.json")
    v0.check_schedule(schedule)
    rows = []
    for phase in ("shared", "BUILD", "R7"):
        incoming = load(bundle/(phase+".in"))
        raw = load(bundle/(phase+".json"))
        require([r["ID"] for r in incoming] == [r["ID"] for r in raw], "phase mismatch")
        require(all(r["ID"].startswith({"shared":"S", "BUILD":"C", "R7":"T"}[phase]) for r in raw), "phase")
        for stimulus in incoming:
            name = stimulus["ID"]
            key = name.split("/")[1]
            rule, vec = v0.RULES[key], v0.VECTORS[name]
            require(stimulus == dict(ID=name, Key=key, Script=rule["script"], Wait=rule["wait"],
                                     Groups=rule["groups"], Samples=rule["samples"],
                                     Seconds=int(rule["outer_s"]), Cwd=vec["cwd"], Argv=vec["argv"]),
                    "changed stimulus")
        rows.extend(raw)
    outside = load(bundle/"outside.json")
    reconcile(rows, outside)
    grouped = operations.groups([r for r in rows if r["ID"].startswith("T")])
    decisions = load(bundle/"operations.json")
    owners = [r for r in schedule["platform"] if r["role"] == "Make"]
    require(len(owners) == len(grouped) == len(decisions) == 22, "owner inventory")
    helper_releases = 0
    for owner, (name, legs), decision in zip(owners, grouped.items(), decisions):
        require(owner["id"] == name+"/make" and owner["executable"] == "/usr/bin/make"
                and owner["wait"] == "makeProcess" and owner["owner"] == legs[0]["ID"]
                and all(row["MakeArgv"] == owner["argv"] and v0.VECTORS[row["ID"]]["cwd"] == owner["cwd"]
                        for row in legs), "Make owner")
        helper_releases += operations.operation(decision, legs, [r["ID"] for r in legs])
    for role in schedule["platform"]:
        if role["role"] == "writer":
            require(role["id"] == role["owner"]+"/writer" and role["limit"] == 4 and
                    role["owner"] in v0.VECTORS and v0.VECTORS[role["owner"]]["cwd"] == role["cwd"] and
                    role["argv"] == ["$PY","-I","-B","-S","$FIXTURE","writer"], "nested writer")
    faults = load(bundle/"faults.json")
    validate_faults(grouped, faults)
    sidecar = load(identities)
    records = {op["ID"]: op for op in decisions}
    records.update((k, v["Operation"]) for k, v in faults.items())
    probes = [op["EvidenceProbe"] for op in records.values()]
    result = dict(kind="synthetic", cases=61, invocations=len(rows), live_credit=0,
                  calls=sum(len(r["Calls"]) for r in rows), owners=len(decisions),
                  helper_releases=helper_releases, extra_fixtures=len(faults), max_seconds=schedule["seconds"],
                  identity_operations=operations.identities(records, sidecar),
                  evidence_callbacks=sum(p["Reached"] for p in probes),
                  evidence_refusals=sum(p["Reached"] and not p["HelperRelease"] for p in probes),
                  raw={p.name:sha(p.read_bytes()) for p in bundle.iterdir() if p.name != "verdict.json"})
    require((helper_releases, result["identity_operations"], result["evidence_callbacks"],
             result["evidence_refusals"]) == (6, 39, 2, 2), "amendment outcome")
    if mode == "controls":
        import adverse
        result["controls"] = adverse.exercise(rows, outside, sources, schedule, decisions, faults, sidecar)
    save(bundle/"verdict.json", result)


if __name__ == "__main__":
    validate(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]))
