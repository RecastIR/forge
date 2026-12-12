"""Join the repository's reader footprint to reviewed associations. Print a proposal only."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "junit-policy"))
from footprint import ROOT, inspect, prior
from validate import assert_equal

ACTIONS = ".github/actions/"
NATIVE = ACTIONS + "native-test/action.yml"
PRESETS = ACTIONS + "presets-quality/action.yml"
SHELL = "tools/test-forge.sh"
ORACLE = "tools/native_oracles.py"
HOST = "tools/host_evidence.py"
LIFT = "tests/integration/lift_inventory.py"
INVENTORY = "tests/integration/lift-inventory.json"
TRIAL = "tools/qualify-native-ctest.py"
COMPARE = "tests/differential/compare_hosts.py"
CI = ".github/workflows/ci.yml"
BENCH = ".github/workflows/bench-native.yml"
SELECTIONS = "tools/ctest-junit/selections.json"
GENERATOR = HERE.parent.relative_to(ROOT).as_posix() + "/junit-policy/selections.py"
LOADER = "tests/integration/ctest_selections.py"
TRIAL_TEST = "tests/integration/test_qualify_native_ctest.py"
BUILD_TEST = "tests/integration/test_build.py"
COVERAGE_TEST = "tests/differential/test_coverage.py"
ADAPTER = "tools/ctest_projection.py"


def proposal(base):
    footprint = inspect(base)
    data = json.loads(prior["base_file"](base, "tests/differential/qualification-associations.json"))
    contracts = {o["id"]: o for o in data["observation_contracts"]}
    active = {o["id"]: contracts[o["id"]] for o in footprint["selected"]}
    production = sorted(p for p in footprint["candidate_sources"] if not p.endswith("_test.go"))
    for path, digest in footprint["candidate_sources"].items():
        assert_equal(digest, prior["verify_path"](base, path))
    stages = {
        "tool2d2": dict(change=[SHELL, NATIVE, PRESETS, "Makefile", COVERAGE_TEST, BUILD_TEST],
                        bind=production + ["tools/go.mod", "tools/build-ctest-junit.sh", "Makefile",
                                           GENERATOR, PRESETS, "cmake/workflow.py", "CMakePresets.json",
                                           COVERAGE_TEST, BUILD_TEST],
                        evidence=["gate", "filter", "ordinary", "compatibility", "replay"]),
        "tool2d3s": dict(change=[ORACLE, LIFT, "tools/ctest-junit/selections.go", "tools/build-ctest-junit.sh",
                                 COVERAGE_TEST],
                         bind=[SELECTIONS, LOADER], unbind=[GENERATOR],
                         evidence=["selection", "gate", "filter", "ordinary", "trial", "compatibility", "replay"]),
        "tool2d3p": dict(change=[HOST, CI, COVERAGE_TEST], reviews=["tool2d3t", "tool2d3h"],
                         bind=[ADAPTER, CI, TRIAL, TRIAL_TEST, COMPARE],
                         evidence=["producer", "trial", "ordinary", "compatibility", "replay"]),
        "tool2d4": dict(change=[ORACLE, LIFT, COVERAGE_TEST],
                        unbind=[ORACLE], evidence=["zero live users", "ordinary", "gate", "filter",
                                                  "trial", "compatibility", "replay"]),
    }
    reviews = {
        "tool2d3t": dict(change=[TRIAL, TRIAL_TEST, BENCH, ADAPTER], evidence=["trial", "replay"]),
        "tool2d3h": dict(change=[COMPARE, BENCH, ADAPTER], evidence=["compatibility", "replay"]),
    }
    # A conservative common extension for the ordinary and managed observers.
    for step in stages.values():
        step["applies_to"] = "all listed contracts via changed whole-file binding"
        step["to_sha256"] = None
        step["to_form_sha256"] = None
    sources = set(footprint["active_source_sha256"])
    paths = sources | {INVENTORY, "tests/differential/qualification_evidence.py",
                       "tools/build-shared-scalar.sh", BENCH}
    paths.update(p for s in stages.values() for k in ("change", "bind") for p in s.get(k, []))
    bindings = {}
    for path in sorted(paths):
        present = (ROOT / path).is_file()
        if not present and path not in {SELECTIONS, LOADER, ADAPTER, "tools/build-ctest-junit.sh"}:
            raise ValueError(f"missing transition input {path}")
        bindings[path] = dict(selected_count=sum(path in c["sources"] for c in active.values()),
                              base_sha256=prior["verify_path"](base, path) if present else None)
    for review in reviews.values():
        if any(bindings[path]["selected_count"] for path in review["change"]):
            raise ValueError("independent review now changes a bound file")
        review["directly_selected"] = []
        review["rollback"] = "retain 3s callers until joint activation with 3p"
    rows = []
    for entry in footprint["selected"]:
        name = entry["id"]
        contract = active[name]
        forms = sorted(f["id"] for f in data["forms"] if any(
            a.get("observation_contract") == name for a in f["associations"]))
        scope = set(contract["sources"])
        if not {SHELL, ORACLE, LIFT, INVENTORY, NATIVE, HOST}.issubset(scope):
            raise ValueError(f"reassess the shared observer scope for {name}")
        chain = []
        previous = name
        for tag, stage in stages.items():
            if not scope.intersection(stage["change"]):
                raise ValueError(f"{name} no longer shares the {tag} change")
            successor = name.rsplit(".", 2)[0] + "." + tag + ".v1"
            if successor in contracts:
                raise ValueError(f"existing successor {successor}")
            scope.update(stage.get("bind", []))
            scope.difference_update(stage.get("unbind", []))
            chain.append(dict(stage=tag, proposed=successor, rollback=previous, source_count=len(scope)))
            previous = successor
        rows.append(dict(selected=name, from_sha256=entry["contract_sha256"], case=entry["case"],
                         forms=forms, observations=contract["observations"],
                         comparison_policy=contract["comparison_policy"],
                         configurations=sorted(contract["definition"]["configurations"]),
                         family="managed" if entry["case"].startswith("managed/") else "ordinary",
                         transitions=chain))
    assert_equal(sorted({f for r in rows for f in r["forms"]}), footprint["forms_to_review_at_authority_cutover"])
    for tag in stages:
        ids = [t["proposed"] for r in rows for t in r["transitions"] if t["stage"] == tag]
        assert_equal(len(set(ids)), len(rows))
    return dict(status="proposal only, no successors approved or activated", base=footprint["base"],
                unresolved="null future digests require final source, reviewed predecessor and complete form projection",
                preserve="case, manifest, inputs, definitions, configurations, scope, limitations, observations, "
                         "comparison policy, references, all original form obligations and associations except selected ID",
                applicability="Only this integrated base. Recompute for any drift. No fresh execution or support claim.",
                stages=stages, independent_reviews=reviews,
                runtime=dict(toolchain="go1.27.4", compiler_distribution_sha256=None, binary_sha256=None,
                             report_sha256=None, configured_inventory_sha256=None, producer_revision=None,
                             receipt="resolve for each authorized platform, role, run and attempt"),
                current_bindings=bindings, current_form_digests=footprint["form_digests"],
                contracts=rows)


if __name__ == "__main__":
    print(json.dumps(proposal(sys.argv[1]), indent=2))
