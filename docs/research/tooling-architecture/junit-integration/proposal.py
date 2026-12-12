"""Join the repository's reader footprint to reviewed associations. Print a proposal only."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "junit-policy"))
from footprint import ROOT, dynamic_inputs, prior
from validate import REPLAY, assert_equal
from qualification_evidence import load_catalog, managed_owner, pilot
from qualification_observations import assess_many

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
REVIEWED = "f24c80126fbd0ff4a433d083fd4e8ecb2eff0991"
POLICY = "docs/research/tooling-architecture/junit-policy/"
GO = "tools/ctest-junit/"
QUALIFICATION = "tests/differential/"
IMPLEMENTED = (ORACLE, LIFT, LOADER, SELECTIONS, GO_LOADER, COVERAGE_TEST,
               GO + "main.go", GO + "policy.go", GO + "lift.go")
CONTROLS = tuple(GO + name for name in ("benchmark_test.go", "lift_test.go", "policy_test.go", "selection_test.go",
                                       "testdata/selection-controls.json")) + tuple(
    POLICY + name for name in ("compare.py", "mutations.py", "selection_checks.py", "footprint.py"))


def baseline_footprint(base, checkout):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout).decode().strip()
    assert_equal(head, base)
    with tempfile.TemporaryDirectory(prefix="forge-integrated-footprint-") as temp:
        record = Path(temp) / "footprint.json"
        subprocess.run([sys.executable, "-B", POLICY + "footprint.py", "--base", base, "--record", record],
                       cwd=checkout, check=True, stdout=subprocess.DEVNULL)
        return json.loads(record.read_bytes())


def proposal(base, baseline_checkout):
    base = prior["git"]("rev-parse", base).decode().strip()
    footprint = baseline_footprint(base, baseline_checkout)
    tracked = set(prior["git"]("ls-tree", "-r", "--name-only", "-z", base).decode().split("\0"))
    data = json.loads(prior["base_file"](base, QUALIFICATION + "qualification-associations.json"))
    for path in footprint["other_preserved_sha256"]:
        prior["verify_path"](base, path)
    assert_equal(dynamic_inputs(base), footprint["dynamic_inputs"])
    assert_equal(prior["shared_scalar"](base), footprint["shared_scalar_inputs"])

    def identities(path):
        return dict(base_sha256=REPLAY.digest(prior["base_file"](base, path)) if path in tracked else None,
                    tool2d2s_sha256=REPLAY.digest((ROOT / path).read_bytes()) if (ROOT / path).is_file() else None)

    implementation = {path: identities(path) for path in sorted(set(IMPLEMENTED + CONTROLS))}
    for path, digests in implementation.items():
        if digests["tool2d2s_sha256"] is None or digests["tool2d2s_sha256"] == digests["base_sha256"]:
            raise ValueError(f"expected a 2s source change at {path}")
    contracts = {o["id"]: o for o in data["observation_contracts"]}
    active = {o["id"]: contracts[o["id"]] for o in footprint["selected"]}
    production = sorted(p for p in footprint["candidate_sources"] if not p.endswith("_test.go"))
    cases, _ = load_catalog()
    changed = {name: assessment["changed_identities"] for name, assessment in assess_many(
        active.values(), cases).items()}
    for name, contract in active.items():
        expected = [{"identity": "source:" + path, "reviewed": digest,
                     "current": implementation[path]["tool2d2s_sha256"]}
                    for path, digest in sorted(contract["sources"].items()) if path in IMPLEMENTED]
        assert_equal(changed[name], expected)

    memory = managed_owner()
    managed_closures = {}
    for attr in ("LEGACY_SOURCE_PATHS", "PRE_HOST_SOURCE_PATHS", "PRE_EXEC_SOURCE_PATHS", "SOURCE_PATHS"):
        sources = {path: prior["verify_path"](base, path) for path in sorted(set(getattr(memory, attr)))}
        managed_closures[attr] = dict(count=len(sources), sha256=REPLAY.digest(
            json.dumps(sources, sort_keys=True, separators=(",", ":")).encode()))
    pilot_changes = {path: digests for path, digests in implementation.items() if path in pilot.PRODUCERS or any(
        path == scope or path.startswith(scope + "/") for scope in pilot.SOURCE_SCOPE)}
    # Four independent reviews contribute to one prospective activation.
    # selections.go becomes the embedded data loader at the same path.
    reviews = {
        "tool2d2s": dict(purpose="canonical shared selection data and both loaders",
                         change=sorted(set(IMPLEMENTED) - {SELECTIONS, LOADER}),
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
        if path == BUILDER:
            if path in tracked or (ROOT / path).exists():
                raise ValueError(f"reassess future provisioning source at {path}")
            digest = None
        elif path in implementation:
            digest = implementation[path]["base_sha256"]
        else:
            digest = prior["verify_path"](base, path)
        bindings[path] = dict(selected_count=sum(path in c["sources"] for c in active.values()),
                              base_sha256=digest, tool2d2s_sha256=implementation.get(path, {}).get("tool2d2s_sha256"))

    rows = []
    projected = set()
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
        projected.update(scope)
        if not set(stage["change"]).issubset(scope):
            raise ValueError(f"unbound change for {name}")
        transition = dict(stage="tool2d2", proposed=successor, rollback=name, source_count=len(scope))
        rows.append(dict(selected=name, from_sha256=entry["contract_sha256"], case=entry["case"],
                         forms=forms, tool2d2s_changed_identities=changed[name],
                         observations=contract["observations"],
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
                tool2d2s=dict(status="implemented, candidate source identities only",
                             selected_contracts=len(rows),
                             affected_forms=len({form for row in rows for form in row["forms"]}),
                             projected_distinct_source_paths=len(projected),
                             selected_contracts_with_source_drift=sum(bool(rows) for rows in changed.values()),
                             implementation_sources=implementation,
                             protected_input_count=len(footprint["other_preserved_sha256"]),
                             shared_scalar_input_count=len(footprint["shared_scalar_inputs"]),
                             dynamic_inputs=footprint["dynamic_inputs"],
                             managed_capture_source_closures=managed_closures,
                             pilot_source_changes=pilot_changes),
                runtime=dict(toolchain="go1.27.4", compiler_distribution_sha256=None, binary_sha256=None,
                             report_sha256=None, configured_inventory_sha256=None, producer_revision=None,
                             receipt="resolve for each authorized platform, role, run and attempt"),
                current_bindings=bindings, current_form_digests=footprint["form_digests"],
                contracts=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("--baseline-checkout", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(proposal(args.base, args.baseline_checkout.resolve()), indent=2))
