"""Prospective source review only. Never write a protected association."""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "junit-integration"))
from proposal import baseline_footprint, dynamic_inputs, load_catalog, managed_owner, pilot, prior, ROOT, assess_many

MAIN = "1cc33fb916ac36853261f6abcadfb2fb3136cd81"
COMMON = "5dd4d5718283af9f5621ff8b6ad5a69cc523ca77"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def assess(integrated):
    baseline = baseline_footprint(MAIN, integrated)
    shared = prior["shared_scalar"](MAIN)
    dynamic = dynamic_inputs(MAIN)
    assert shared == baseline["shared_scalar_inputs"] and dynamic == baseline["dynamic_inputs"]
    association = "tests/differential/qualification-associations.json"
    for name in (association, "tests/differential/qualification-baseline.json"):
        prior["verify_path"](MAIN, name)
    data = json.loads(prior["base_file"](MAIN, association))
    selected = {c["id"]: c for c in baseline["selected"]}
    active = [row for row in data["observation_contracts"] if row["id"] in selected]
    cases, _ = load_catalog()
    assessment = assess_many(active, cases)
    diff = prior["git"]("diff", "--name-only", COMMON, "HEAD").decode().splitlines()
    implementation = sorted(p for p in diff if p.startswith("tools/"))
    controls = [str(p.relative_to(ROOT)) for p in sorted(HERE.glob("*.py"))]
    assert not [p for p in diff if p not in implementation and not p.startswith(str(HERE.relative_to(ROOT)) + "/")]
    # The live guard deliberately checks a superset of compiler-selected files.
    guard = set(prior["git"]("ls-files", "tools").decode().splitlines())
    guard.update("tests/integration/" + p for p in ("ctest_selections.py", "lift_inventory.py", "lift-inventory.json"))
    original = json.loads((HERE.parent / "junit-integration/transitions.json").read_bytes())
    extra = guard | set(controls) | set(original["stages"]["tool2d2"]["bind"])
    projected = extra | set(baseline["active_source_sha256"])
    bindings = {p: digest((ROOT / p).read_bytes()) for p in sorted(projected)}
    rows = []
    for row in active:
        key = row["id"]
        changes = [dict(identity="source:" + p, reviewed=old, current=bindings[p])
                   for p, old in sorted(row["sources"].items()) if bindings[p] != old]
        assert assessment[key]["changed_identities"] == changes
        assert selected[key]["contract_sha256"] == assessment[key]["contract_sha256"]
        forms = [f["id"] for f in data["forms"] if any(
            a.get("observation_contract") == key for a in f["associations"])]
        rows.append(dict(contract=key, predecessor=assessment[key]["contract_sha256"],
                         forms=forms, drift=[c["identity"] for c in changes],
                         projected_sources=len(extra | set(row["sources"]))))
    managed = {}
    for attr in ("LEGACY_SOURCE_PATHS", "PRE_HOST_SOURCE_PATHS", "PRE_EXEC_SOURCE_PATHS",
                 "PRE_SPLIT_SOURCE_PATHS", "SOURCE_PATHS"):
        items = {p: prior["verify_path"](MAIN, p) for p in sorted(set(getattr(managed_owner(), attr)))}
        managed[attr] = dict(count=len(items), digest=digest(json.dumps(items, sort_keys=True).encode()))
    changes = prior["git"]("diff", "--name-only", MAIN, "HEAD").decode().splitlines()
    pilot_delta = [p for p in changes if p in pilot.PRODUCERS or any(
        p == scope or p.startswith(scope + "/") for scope in pilot.SOURCE_SCOPE)]
    return dict(integrated=MAIN, common=COMMON, status="prospective only", r3_sources=implementation,
                controls=controls, active_source_count=len(baseline["active_source_sha256"]),
                observations=baseline["historical_observation_objects"], selected=len(rows),
                forms=sorted({form for row in rows for form in row["forms"]}),
                guard_count=len(guard), projected_count=len(projected), shared_scalar=len(shared),
                managed=managed, dynamic=dynamic, pilot_changes=pilot_delta, contracts=rows,
                projected_sha256=bindings)


if __name__ == "__main__":
    print(json.dumps(assess(Path(sys.argv[1]).resolve()), indent=2))
