"""Join the repository's reader footprint to reviewed associations. Print a proposal only."""
import argparse
import json
import runpy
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
VERIFIER = "tools/provision_ctest_junit.py"
DISTRIBUTIONS = "tools/ctest-junit-go-distributions.json"
PROVISION = ACTIONS + "ctest-junit-provision/action.yml"
PROVISION_TEST = "tests/integration/test_ctest_junit_provisioning.py"
PROVISION_REVIEW = "633a533ff57ff335d38abb880dd3b5ffdaf7641c"
SELECTION_REVIEW = "950b4851fb4257b49e20fdb727b8e31665799d6b"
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


def proposal(base, baseline_checkout, receipt):
    base = prior["git"]("rev-parse", base).decode().strip()
    footprint = baseline_footprint(base, baseline_checkout)
    tracked = set(prior["git"]("ls-tree", "-r", "--name-only", "-z", base).decode().split("\0"))
    data = json.loads(prior["base_file"](base, QUALIFICATION + "qualification-associations.json"))
    for path in footprint["other_preserved_sha256"]:
        prior["verify_path"](base, path)
    assert_equal(prior["shared_scalar"](base), footprint["shared_scalar_inputs"])
    previous = json.loads(prior["base_file"](SELECTION_REVIEW, HERE.relative_to(ROOT).as_posix() + "/transitions.json"))
    reviewed = json.loads(prior["base_file"](PROVISION_REVIEW, HERE.relative_to(ROOT).as_posix() + "/transitions.json"))
    assert_equal(reviewed["base"], base)
    assert_equal(reviewed["tool2d2s"], previous["tool2d2s"])
    prior_build = reviewed["tool2d2b"]["implementation_sources"]
    reviewed_sources = previous["tool2d2s"]["implementation_sources"]
    amendments = {GO + "main.go", POLICY + "footprint.py"}
    provision_sources = {BUILDER, VERIFIER, DISTRIBUTIONS, PROVISION, PROVISION_TEST,
                         "Makefile", NATIVE, PRESETS, *amendments}
    validation = runpy.run_path(str(ROOT / VERIFIER))
    record = validation["read_receipt"](receipt)
    subprocess.run([str(ROOT / BUILDER), "verify", "--receipt", str(receipt),
                    "--executable", record["executable"]["path"]], check=True, stdout=subprocess.DEVNULL)
    production = record["inputs"]["compilation"]
    assert_equal(set(production) - set(footprint["candidate_sources"]), {SELECTIONS, "tools/go.mod"})

    def identities(path):
        return dict(base_sha256=REPLAY.digest(prior["base_file"](base, path)) if path in tracked else None,
                    tool2d2s_sha256=reviewed_sources.get(path, {}).get("tool2d2s_sha256"),
                    tool2d2b_sha256=prior_build.get(path, {}).get("tool2d2b_sha256"),
                    tool2d2b1_sha256=REPLAY.digest((ROOT / path).read_bytes()))

    assert_equal(set(reviewed_sources), set(IMPLEMENTED + CONTROLS))
    implementation = {path: identities(path) for path in sorted(provision_sources)}
    for path, original in prior_build.items():
        assert_equal(original["tool2d2b_sha256"], REPLAY.digest(prior["base_file"](PROVISION_REVIEW, path)))
    for path, current in implementation.items():
        if path not in (PROVISION_TEST, BUILDER, VERIFIER):
            assert_equal(current["tool2d2b1_sha256"], current["tool2d2b_sha256"])
    assert_equal(set(record["inputs"]["provisioning"]), {BUILDER, DISTRIBUTIONS, VERIFIER})
    assert_equal(set(record["inputs"]["cross_language"]), {LOADER, LIFT, ORACLE})
    for path, original in reviewed_sources.items():
        current = identities(path)
        assert_equal({key: current[key] for key in original}, original)
        if path not in amendments:
            assert_equal(current["tool2d2b1_sha256"], original["tool2d2s_sha256"])
    assert_equal(dynamic_inputs(base, candidate_action_changes={path: implementation[path] for path in (NATIVE, PRESETS)}),
                 footprint["dynamic_inputs"])
    contracts = {o["id"]: o for o in data["observation_contracts"]}
    active = {o["id"]: contracts[o["id"]] for o in footprint["selected"]}
    cases, _ = load_catalog()
    changed = {name: assessment["changed_identities"] for name, assessment in assess_many(
        active.values(), cases).items()}
    previous_rows = {row["selected"]: row for row in previous["contracts"]}
    new_drift = {}
    for name, contract in active.items():
        expected = [{"identity": "source:" + path, "reviewed": digest,
                     "current": implementation[path]["tool2d2b1_sha256"]}
                    for path, digest in sorted(contract["sources"].items()) if path in implementation]
        new_drift[name] = expected
        assert_equal(sorted(changed[name], key=lambda item: item["identity"]),
                     sorted(previous_rows[name]["tool2d2s_changed_identities"] + expected,
                            key=lambda item: item["identity"]))

    reviewed_drift = {row["selected"]: row["tool2d2b_changed_identities"] for row in reviewed["contracts"]}
    assert_equal(new_drift, reviewed_drift)
    memory = managed_owner()
    managed_closures = {}
    candidate_managed_closures = {}
    for attr in ("LEGACY_SOURCE_PATHS", "PRE_HOST_SOURCE_PATHS", "PRE_EXEC_SOURCE_PATHS", "SOURCE_PATHS"):
        sources = {path: implementation[path]["base_sha256"] if path in implementation
                   else prior["verify_path"](base, path) for path in sorted(set(getattr(memory, attr)))}
        candidate = {path: implementation[path]["tool2d2b1_sha256"] if path in implementation
                     else digest for path, digest in sources.items()}
        for closure, values in ((managed_closures, sources), (candidate_managed_closures, candidate)):
            closure[attr] = dict(count=len(values), sha256=REPLAY.digest(
                json.dumps(values, sort_keys=True, separators=(",", ":")).encode()))
    assert_equal(managed_closures, previous["tool2d2s"]["managed_capture_source_closures"])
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
                         change=sorted(path for path in provision_sources if path in tracked),
                         bind=sorted(provision_sources | set(production) | {BUILD_TEST}),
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
        if path in implementation or path in reviewed_sources:
            digest = identities(path)["base_sha256"]
        else:
            digest = prior["verify_path"](base, path)
        bindings[path] = dict(selected_count=sum(path in c["sources"] for c in active.values()),
                              base_sha256=digest, tool2d2s_sha256=reviewed_sources.get(path, {}).get("tool2d2s_sha256"),
                              tool2d2b_sha256=prior_build.get(path, {}).get("tool2d2b_sha256"),
                              tool2d2b1_sha256=implementation.get(path, {}).get("tool2d2b1_sha256"))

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
                         forms=forms, tool2d2s_changed_identities=previous_rows[name]["tool2d2s_changed_identities"],
                         tool2d2b_changed_identities=new_drift[name],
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
                tool2d2s=previous["tool2d2s"],
                tool2d2b=reviewed["tool2d2b"],
                tool2d2b1=dict(status="TOOL-D14 amendment accepted, F1 closed, no authority transition",
                             reviewed_consumption="869d3ae7b4fe654a5fbd8ac6c8478eb9ae53c43a",
                             restriction="Reject active local assembly throughout the reader dependency closure",
                             reviewed_provisioning=PROVISION_REVIEW,
                             receipt_schema=record["schema_version"],
                             quick_sha256=record["quick_sha256"],
                             selected_contracts=len(rows),
                             affected_forms=len({form for row in rows for form in row["forms"]}),
                             projected_distinct_source_paths=len(projected),
                             selected_contracts_with_new_drift_since_2b=sum(
                                 items != reviewed_drift[name] for name, items in new_drift.items()),
                             implementation_sources=implementation,
                             observed_build_target=record["target"], compiler_inputs=production,
                             cross_language_inputs=record["inputs"]["cross_language"],
                             provisioning_inputs=record["inputs"]["provisioning"],
                             managed_capture_source_closures=candidate_managed_closures,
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
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(proposal(args.base, args.baseline_checkout.resolve(), args.receipt), indent=2))
