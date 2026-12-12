"""Recompute R5 review membership without changing any qualification records."""
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"tool-r4"))
import assess as previous
from assess import MAIN, proposal, assert_equal, snapshot, hashes, relative

R4 = "c61a732503a25680d04f318071cf20088e14ab71"
OUT = Path(os.environ["OUT"]).resolve()


def regression():
    data = {}
    inherited = json.loads((HERE.parent/"tool-r4/qualification.json").read_bytes())["regression"]
    for suite in ("test_coverage","test_qualification_evidence"):
        results = {label:previous.assertions(OUT/f"{label}.{suite}.log") for label in ("i","r4","r5")}
        assert_equal(results["i"],inherited[suite]["integrated"])
        assert_equal(results["r4"],inherited[suite]["common_and_combined"])
        assert_equal(results["r5"],results["r4"])
        data[suite] = results
    return data


def assessment():
    baseline = proposal.baseline_footprint(MAIN,Path(os.environ["I"]))
    structural, historical = (json.loads((OUT/f"r5.{mode}.json").read_bytes())
                              for mode in ("structural", "historical"))
    tested = historical["evidence"]["target_revision"]
    review = {relative(p) for p in HERE.glob("*.py")}
    review.update(("tools/test-forge.sh","tools/native_oracles.py","cmake/workflow.py",
                   ".github/actions/native-test/action.yml",".github/actions/presets-quality/action.yml",
                   ".github/workflows/ci.yml",".github/workflows/bench-native.yml",
                   "tests/integration/test_process_inventory.py","tests/integration/test_build.py",
                   "tests/integration/process_evidence_fixtures.py","tests/integration/lift_evidence_fixtures.py",
                   "tests/differential/test_coverage.py","tests/differential/test_qualification_evidence.py"))
    comparator = {p for p in review if not p.startswith("docs/")}
    scope = previous.project(baseline,tested,ledger=OUT/"lifecycle.json",review_inputs=review)
    assert_equal(scope["main_only_tools"],[])
    paths = set(scope["paths"])
    assert_equal(snapshot(R4,comparator),hashes(comparator))
    assert_equal(snapshot(MAIN,{p for p in paths if p.startswith("tools/qr-inventory/")}),
                 hashes({"tools/qr-inventory/main.go","tools/qr-inventory/main_test.go"}))
    stage = json.loads((OUT/"stage-session.json").read_bytes())
    offline = json.loads((OUT/"offline.json").read_bytes())
    for rev,worker in ((offline["revision"],offline["executable"]),(stage["revision"],stage["worker"])):
        assert_equal((rev,worker),(tested,scope["worker"]["executable_sha256"]))
    return dict(integrated=MAIN,accepted=R4,tested=tested,projection=scope,
                r4_delta=previous.changes(snapshot(R4,paths),scope["paths"]),
                integrated_comparator=snapshot(MAIN,comparator),
                structural=previous.validation(structural,scope),historical=previous.validation(historical,scope),
                owner_inputs=previous.ownership(baseline),regression=regression())


if __name__=="__main__":
    print(json.dumps(assessment(),indent=1,sort_keys=True))
