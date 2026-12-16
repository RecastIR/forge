"""V.0c identity verification over the four retained V.0a passes."""
from collections import Counter
from pathlib import Path
import re
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import challenge
from challenge import PRIOR, PASSES
import baseline
from bindings import digest, git, load, module, require, save, sha
import operations
import replay

FREEZE = "de9dec7217943a9b85252784089700f91eed2f04"
WITNESS = "fd61ef5b47905b3fd18d36aaec341e248ceb5cb0"


def identities(records, sidecar):
    """Shape owns non-strings. Continuity owns presence, agreement and release."""
    require(operations.well_formed(records, sidecar), "identity record")
    for name, entries in sidecar.items():
        for index, entry in enumerate(entries):
            marker = entry["Marker"]
            if marker is not None and not re.fullmatch(r"[0-9a-f]{64}", marker["SHA256"]):
                error = ValueError("marker digest syntax")
                error.add_note(f"{name} checkpoint {index}")
                raise error
    return operations.identities(records, sidecar)


def bind_witness(root):
    require(git("rev-parse", WITNESS+"^", FREEZE+"^").decode().split()
            == [FREEZE, challenge.PUBLICATION], "V.0c lineage")
    git("merge-base", "--is-ancestor", WITNESS, "HEAD")
    for name in ("contract.md", "challenge.py"):
        require((HERE/name).read_bytes() == baseline.original(FREEZE, HERE/name), "changed freeze "+name)
    before = HERE/"evidence/before.json"
    require((root/"before.json").read_bytes() == before.read_bytes() == baseline.original(WITNESS, before),
            "pre-correction witness drift")
    sources = {name: sha((HERE/name).read_bytes()) for name in
               ("contract.md", "challenge.py", "amendment.py", "verify.py")}
    return dict(freeze=FREEZE, witness=WITNESS, before=sha(before.read_bytes()), sources=sources,
                sampler=sha((HERE.parent/"tool-r7-q4a/validate.py").read_bytes()))


def controls(groups, decisions, faults, sidecar, expected):
    """Run the unmodified challenge generator with the amended identity dependency."""
    observed = {}
    identity_calls = 0

    def checked(records, raw):
        nonlocal identity_calls
        identity_calls += 1
        return identities(records, raw)

    def reject(label, reason, action):
        require(label not in observed, "duplicate label "+label)
        try:
            action()
        except ValueError as error:
            require(str(error) == reason, f"{label} failed elsewhere: {error}")
            observed[label] = str(error)
            return
        raise AssertionError("accepted "+label)

    # Only this private module instance sees the two test dependencies.
    # The pinned reader remains available unchanged for the before witness.
    adverse = module(PRIOR/"adverse.py")
    adverse.operations = SimpleNamespace(identities=checked, operation=operations.operation)
    _, catalogue = adverse.catalogue()
    labels = adverse.amend(reject, groups, decisions, faults, sidecar, catalogue)
    require(identity_calls == 1+198, "identity control coverage")
    require(len(labels) == 230 and labels == set(observed) and observed == expected, "amendment catalogue")
    return digest(observed)


def validate_pass(root, name, expected, before):
    decisions, faults, records = challenge.inventory(root)
    path = root/"identities"/(name+".json")
    sidecar = load(path)
    require(identities(records, sidecar) == 39, "identity coverage")
    entries = [entry for raw in sidecar.values() for entry in raw]
    absent = sum(entry["Marker"] is None for entry in entries)
    require((len(entries), absent) == (297, 6), "checkpoint inventory")

    # The original offline reader also checks the child and fault outcomes.
    # It writes only to the private bundle and never executes the schedule.
    bundle = root/"bundle"
    replay.validate(bundle, "unit", path)
    require((bundle/"verdict.json").read_bytes() == (PRIOR/"evidence/bundle/verdict.json").read_bytes(),
            "V.0a verdict drift")
    groups = operations.groups(load(bundle/"R7.json"))
    amended = controls(groups, decisions, faults, sidecar, expected)
    challenges = challenge.exercise(identities, records, sidecar, amended=True)
    require({k: v["changed"] for k, v in challenges.items()} ==
            {k: v["changed"] for k, v in before.items()}, "challenge input drift")
    outcomes = Counter(row["outcome"] for row in challenges.values())
    print(name, "V.0c", dict(outcomes), "230 amendment controls matched", flush=True)
    return dict(checkpoints=len(entries), valid=len(entries)-absent, absent=absent,
                helper_releases=sum(op["HelperRelease"] for op in decisions),
                evidence_refusals={k: op["EvidenceProbe"]["Error"] for k, op in records.items()
                                   if op["EvidenceProbe"]["Reached"]},
                diagnostics={k: dict(code=legs[1]["Code"], stderr=legs[1]["Data"][1]["Raw"],
                                     claim=records[k]["Claim"], reuse_refused=records[k]["ReuseRefused"])
                             for k, legs in groups.items() if k.startswith("T04.")},
                amendment_sha256=amended, challenges=challenges)


def validate(root):
    challenge.witness(root)
    pins = bind_witness(root)
    historical = load(PRIOR/"evidence/controls.json")["controls"]
    require(historical["count"] == 1564 and historical["amended_count"] == 230, "historical counts")
    before = load(root/"before.json")["passes"]
    passes = {name: validate_pass(root, name, historical["amended"], before[name]) for name in PASSES}
    totals = {key: sum(row[key] for row in passes.values()) for key in ("checkpoints", "valid", "absent")}
    outcomes = Counter(case["outcome"] for row in passes.values() for case in row["challenges"].values())
    require(outcomes == {"marker digest syntax": 36, "identity record": 8, "held marker": 4,
                         "marker release": 4, "marker digest": 4, "accepted": 4}, "control coverage")
    save(root/"verdict.json", dict(pins=pins, passes=passes, totals=totals, outcomes=outcomes,
                                   historical=historical["count"], replayed_labels=len(historical["amended"]),
                                   new_refusals=outcomes.total()-outcomes["accepted"], live_credit=0))


if __name__ == "__main__":
    validate(Path(sys.argv[1]))
