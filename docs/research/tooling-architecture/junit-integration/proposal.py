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
GO_LOADER = "tools/ctest-junit/selections.go"
BUILDER = "tools/build-ctest-junit.sh"
LOADER = "tests/integration/ctest_selections.py"
TRIAL_TEST = "tests/integration/test_qualify_native_ctest.py"
BUILD_TEST = "tests/integration/test_build.py"
COVERAGE_TEST = "tests/differential/test_coverage.py"
REVIEWED = "0b5643d1d2a078a91acd0b8614d20b6bd30e8a12"


def proposal(base):
    footprint = inspect(base)
    data = json.loads(prior["base_file"](base, "tests/differential/qualification-associations.json"))
    contracts = {o["id"]: o for o in data["observation_contracts"]}
    active = {o["id"]: contracts[o["id"]] for o in footprint["selected"]}
    production = sorted(p for p in footprint["candidate_sources"] if not p.endswith("_test.go"))
    for path, digest in footprint["candidate_sources"].items():
        assert_equal(digest, prior["verify_path"](base, path))
    # Four independent reviews contribute to one prospective activation.
    # selections.go becomes the embedded data loader at the same path.
    reviews = {
        "tool2d2s": dict(purpose="canonical shared selection data and both loaders",
                         change=[ORACLE, LIFT, GO_LOADER, COVERAGE_TEST],
                         bind=[SELECTIONS, LOADER, GO_LOADER],
                         evidence=["selection", "registration", "producer", "trial"]),
        "tool2d2b": dict(purpose="build once and verify executable identity",
                         change=["Makefile", NATIVE, PRESETS, BUILD_TEST],
                         bind=production + ["tools/go.mod", BUILDER, "Makefile", PRESETS, BUILD_TEST],
                         evidence=["Darwin provisioning", "concurrency", "executable identity", "installed cost"]),
        "tool2d2g": dict(purpose="standalone native and Release gates",
                         change=[SHELL, COVERAGE_TEST], bind=[COVERAGE_TEST],
                         evidence=["gate", "producer", "adverse controls"]),
        "tool2d2f": dict(purpose="CTest filter generation and transport",
                         change=[SHELL, COVERAGE_TEST], bind=["cmake/workflow.py", "CMakePresets.json", COVERAGE_TEST],
                         evidence=["filter", "registration"]),
    }

    def combined(field):
        return sorted({item for review in reviews.values() for item in review[field]})

    stage = dict(reviews=list(reviews), change=combined("change"), bind=combined("bind"),
                 evidence=sorted({*combined("evidence"), "ordinary", "aggregate", "compatibility", "replay"}),
                 prerequisite="shared data consumed by both languages before any active Go authority",
                 applies_to="all listed contracts via changed whole-file bindings",
                 to_sha256=None, to_form_sha256=None)
    sources = set(footprint["active_source_sha256"])
    paths = sources | set(stage["change"]) | set(stage["bind"]) | {
        TRIAL, TRIAL_TEST, COMPARE, BENCH, CI, "tools/build-shared-scalar.sh",
    }
    bindings = {}
    for path in sorted(paths):
        planned = path in {SELECTIONS, LOADER, BUILDER}
        if planned and (ROOT / path).exists():
            raise ValueError(f"reassess proposed input already present at {path}")
        bindings[path] = dict(selected_count=sum(path in c["sources"] for c in active.values()),
                              base_sha256=None if planned else prior["verify_path"](base, path))

    rows = []
    for entry in footprint["selected"]:
        name = entry["id"]
        contract = active[name]
        forms = sorted(f["id"] for f in data["forms"] if any(
            a.get("observation_contract") == name for a in f["associations"]))
        scope = set(contract["sources"])
        if not {SHELL, ORACLE, LIFT, INVENTORY, NATIVE, HOST}.issubset(scope):
            raise ValueError(f"reassess the shared observer scope for {name}")
        # The earlier split proposal was never active. Roll back directly to
        # the actual selected object and distinguish the new scope by name.
        successor = name.rsplit(".", 2)[0] + ".tool2d2combined.v1"
        if successor in contracts:
            raise ValueError(f"existing successor {successor}")
        scope.update(stage["bind"])
        if not set(stage["change"]).issubset(scope):
            raise ValueError(f"unbound change for {name}")
        transition = dict(stage="tool2d2", proposed=successor, rollback=name, source_count=len(scope))
        rows.append(dict(selected=name, from_sha256=entry["contract_sha256"], case=entry["case"],
                         forms=forms, observations=contract["observations"],
                         comparison_policy=contract["comparison_policy"],
                         configurations=sorted(contract["definition"]["configurations"]),
                         family="managed" if entry["case"].startswith("managed/") else "ordinary",
                         transitions=[transition]))
    assert_equal(sorted({f for r in rows for f in r["forms"]}), footprint["forms_to_review_at_authority_cutover"])
    assert_equal(len({r["transitions"][0]["proposed"] for r in rows}), len(rows))
    return dict(status="proposal only, no successors approved or activated", base=footprint["base"],
                decision_review=REVIEWED, decisions="TOOL-D13 through TOOL-D18 accepted with sequencing amendment",
                selection=dict(owner=SELECTIONS, python_loader=LOADER, go_loader=GO_LOADER,
                               generated_definitions_allowed=False),
                deferred=["scoped immutable reuse investigation", "producer delegation", "retirement"],
                retain="Python in-process callers, independent rereads, producer admission and aggregate verification",
                unresolved="null future digests require final source, reviewed predecessor and complete form projection",
                preserve="case, manifest, inputs, definitions, configurations, scope, limitations, observations, "
                         "comparison policy, references, all original form obligations and associations except selected ID",
                applicability="Only this integrated base. Recompute for any drift. No fresh execution or support claim.",
                stages={"tool2d2": stage}, independent_reviews=reviews,
                runtime=dict(toolchain="go1.27.4", compiler_distribution_sha256=None, binary_sha256=None,
                             report_sha256=None, configured_inventory_sha256=None, producer_revision=None,
                             receipt="resolve for each authorized platform, role, run and attempt"),
                current_bindings=bindings, current_form_digests=footprint["form_digests"],
                contracts=rows)


if __name__ == "__main__":
    print(json.dumps(proposal(sys.argv[1]), indent=2))
