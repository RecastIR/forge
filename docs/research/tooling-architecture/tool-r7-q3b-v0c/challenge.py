"""Frozen H2 challenges. The standalone witness uses the published V.0a reader."""
from copy import deepcopy
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "tool-r7-q3b-v0a"
sys.path.insert(0, str(PRIOR))
import baseline
import operations
from bindings import ROOT, SUBJECT, digest, git, load, require, save, sha

PUBLICATION = "9dc48a0f94ab58269c339a4b346ae0425e78fedc"
TREE = "56c76c6da2854e44af6f3903629a9837a60e8fd3"
MEASURED = "92cd1076d4f29f696e762a831fca5e13fc7396f0"
PASSES = ("controls", "unit", "full-first", "full-repeat")

# Label, operation, zero-based checkpoints, replacement, old outcome, new outcome.
ALL = tuple(range(9))
ACCEPT = "accepted"
SYNTAX = "marker digest syntax"
CASES = (
    ("empty", "T04.1", ALL, "", ACCEPT, SYNTAX),
    ("short", "T04.1", ALL, "a"*63, ACCEPT, SYNTAX),
    ("long", "T04.1", ALL, "a"*65, ACCEPT, SYNTAX),
    ("uppercase", "T04.1", ALL, "A"*64, ACCEPT, SYNTAX),
    ("non-hex", "T04.1", ALL, "g"*64, ACCEPT, SYNTAX),
    ("newline", "T04.1", ALL, "a"*64+"\n", ACCEPT, SYNTAX),
    ("retained-close", "T04.1", (8,), "", "marker release", SYNTAX),
    ("before-release", "T03.1", (7,), "", "marker digest", SYNTAX),
    ("fault", "T01.1/capped", (1,), "", "marker digest", SYNTAX),
    ("missing-field", "T04.1", (1,), None, "identity record", "identity record"),
    ("non-string", "T04.1", (1,), 17, "identity record", "identity record"),
    ("premature-absence", "T04.1", (1,), None, "held marker", "held marker"),
    ("retained-after-release", "T03.1", (8,), None, "marker release", "marker release"),
    ("different-held", "T04.1", (1,), "0"*64, "marker digest", "marker digest"),
    ("uniform-substitution", "T04.1", ALL, "0"*64, ACCEPT, ACCEPT),
)


def stage(root):
    """Verify lineage, manifests and the private bytes before any challenge."""
    require(git("rev-parse", PUBLICATION+"^{tree}", PUBLICATION+"^").decode().split()
            == [TREE, MEASURED], "publication lineage")
    git("merge-base", "--is-ancestor", PUBLICATION, "HEAD")
    require(not git("diff", "--name-only", PUBLICATION, "--", str(PRIOR.relative_to(ROOT))), "V.0a drift")
    require(baseline.attest() == load(PRIOR/"evidence/history.json"), "inherited manifests")

    manifest = baseline.original(PUBLICATION, PRIOR/"SHA256SUMS")
    require(manifest == (PRIOR/"SHA256SUMS").read_bytes(), "publication manifest")
    entries = manifest.decode().splitlines()
    hashes = {}
    for line in entries:
        expected, name = line.split("  ")
        name = name.removeprefix("./")
        require(sha((PRIOR/name).read_bytes()) == expected, "publication hash "+name)
        hashes[name] = expected
    require(len(hashes) == len(entries) == 48, "publication inventory")

    inputs = {}
    for folder in ("bundle", "identities"):
        target = root/folder
        shutil.copytree(PRIOR/"evidence"/folder, target)
        for path in sorted(target.iterdir()):
            name = folder+"/"+path.name
            inputs[name] = sha(path.read_bytes())
            require(inputs[name] == hashes["evidence/"+name], "private hash "+name)
    require(set(inputs) == {k.removeprefix("evidence/") for k in hashes
                            if k.startswith(("evidence/bundle/", "evidence/identities/"))}, "input inventory")
    pins = load(root/"bundle/amendment.json")
    require(pins == baseline.pins(), "amendment binding")
    for name, expected in pins["sources"].items():
        require(sha(baseline.original(MEASURED, PRIOR/name)) == expected, "measured source "+name)
    return dict(publication=PUBLICATION, tree=TREE, reader=MEASURED, subject=SUBJECT,
                manifest=sha(manifest), count=len(entries), inputs=inputs,
                challenge=sha(Path(__file__).read_bytes()))


def inventory(root):
    decisions = load(root/"bundle/operations.json")
    faults = load(root/"bundle/faults.json")
    records = {op["ID"]: op for op in decisions}
    records.update((name, trial["Operation"]) for name, trial in faults.items())
    require((len(decisions), len(faults), len(records)) == (22, 17, 39), "operation inventory")
    require(all(name == op["ID"] for name, op in records.items()), "fault identity")
    require(len(records["T04.1"]["Events"]) == 9 and not records["T04.1"]["HelperRelease"]
            and records["T04.1"]["Events"][8]["Kind"] == "close"
            and records["T03.1"]["HelperRelease"] and records["T03.1"]["Events"][7]["Kind"] == "decision"
            and records["T03.1"]["Events"][8]["Kind"] == "close", "challenge selection")
    return decisions, faults, records


def mutate(sidecar, label, name, indices, replacement):
    changed = deepcopy(sidecar)
    raw = changed[name]
    for index in indices:
        entry = raw[index]
        if label == "missing-field":
            del entry["Marker"]["SHA256"]
        elif label == "premature-absence":
            entry["Marker"] = None
        elif label == "retained-after-release":
            entry["Marker"] = deepcopy(raw[0]["Marker"])
        else:
            entry["Marker"]["SHA256"] = replacement

    # Reversing just the named fields must restore the whole private input.
    restored = deepcopy(changed)
    for index in indices:
        previous = sidecar[name][index]["Marker"]
        current = restored[name][index]["Marker"]
        require(current != previous, "ineffective mutation "+label)
        if label in ("premature-absence", "retained-after-release"):
            restored[name][index]["Marker"] = previous
        else:
            current["SHA256"] = previous["SHA256"]
    require(restored == sidecar, "unrelated mutation "+label)
    return changed


def exercise(check, records, sidecar, *, amended):
    results = {}
    for label, name, indices, replacement, old, new in CASES:
        require(label not in results, "duplicate challenge")
        require(check(records, sidecar) == 39, "intact twin "+label)
        changed = mutate(sidecar, label, name, indices, replacement)
        fingerprint = digest(changed)
        expected = new if amended else old
        try:
            count = check(records, changed)
        except ValueError as error:
            require(expected != ACCEPT and str(error) == expected, f"{label} failed elsewhere: {error}")
            outcome = str(error)
        else:
            require(count == 39 and expected == ACCEPT, "unexpected acceptance "+label)
            outcome = ACCEPT
        results[label] = dict(operation=name, indices=indices, changed=fingerprint, outcome=outcome)
    require(len(results) == 15, "challenge count")
    return results


def witness(root):
    pins = stage(root)
    _, _, records = inventory(root)
    before = {}
    for name in PASSES:
        sidecar = load(root/"identities"/(name+".json"))
        before[name] = exercise(operations.identities, records, sidecar, amended=False)
        print(name, "V.0a", before[name]["empty"]["outcome"], "nine empty digests", flush=True)
    save(root/"before.json", dict(pins=pins, passes=before))


if __name__ == "__main__":
    witness(Path(sys.argv[1]))
