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
BOUNDARY_REVIEW = "00e7906d8ec7bc1a27661a16a4cc4ddbbdb7e6ec"
PROVISION_REVIEW = "633a533ff57ff335d38abb880dd3b5ffdaf7641c"
SELECTION_REVIEW = "950b4851fb4257b49e20fdb727b8e31665799d6b"
LOADER = "tests/integration/ctest_selections.py"
TRIAL_TEST = "tests/integration/test_qualify_native_ctest.py"
BUILD_TEST = "tests/integration/test_build.py"
COVERAGE_TEST = "tests/differential/test_coverage.py"
POLICY = "docs/research/tooling-architecture/junit-policy/"
GO = "tools/ctest-junit/"
QUALIFICATION = "tests/differential/"
IMPLEMENTED = (ORACLE, LIFT, LOADER, SELECTIONS, GO_LOADER, COVERAGE_TEST,
               GO + "main.go", GO + "policy.go", GO + "lift.go")
CONTROLS = tuple(GO + name for name in ("benchmark_test.go", "lift_test.go", "policy_test.go", "selection_test.go",
                                       "testdata/selection-controls.json")) + tuple(
    POLICY + name for name in ("compare.py", "mutations.py", "selection_checks.py", "footprint.py"))

BASE = "8ad875fa00ec1c9030191f0a828325993e09a683"
SUSPENDED = "fd346e789b313d09f4f29c9b4aeea6312c910fab"
INTEGRATION = HERE.relative_to(ROOT).as_posix() + "/"
PROCESS = {"tests/integration/process_inventory.py", "tests/integration/process-inventory.json",
           "tests/integration/process_execution.py", "tests/integration/test_process_inventory.py",
           "tests/integration/process_evidence_fixtures.py", "tests/integration/test_process.py"}


def baseline_footprint(base, checkout):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout).decode().strip()
    assert_equal(head, base)
    with tempfile.TemporaryDirectory(prefix="forge-integrated-footprint-") as temp:
        record = Path(temp) / "footprint.json"
        subprocess.run([sys.executable, "-B", POLICY + "footprint.py", "--base", base, "--record", record],
                       cwd=checkout, check=True, stdout=subprocess.DEVNULL)
        return json.loads(record.read_bytes())


def proposal(base, baseline_checkout, receipt):
    assert_equal(prior["git"]("rev-parse", base).decode().strip(), BASE)
    footprint = baseline_footprint(BASE, baseline_checkout)
    data = json.loads(prior["base_file"](BASE, QUALIFICATION + "qualification-associations.json"))
    for path in footprint["other_preserved_sha256"]:
        prior["verify_path"](BASE, path)
    assert_equal(prior["shared_scalar"](BASE), footprint["shared_scalar_inputs"])
    assert_equal(dynamic_inputs(BASE), footprint["dynamic_inputs"])

    # Reopen the old proposals at their original objects. They have different predecessors.
    history = {}
    for revision in (SELECTION_REVIEW, PROVISION_REVIEW, BOUNDARY_REVIEW, SUSPENDED):
        raw = prior["base_file"](revision, INTEGRATION + "transitions.json")
        history[revision] = dict(base=json.loads(raw)["base"], proposal_sha256=REPLAY.digest(raw))
    accepted = json.loads(prior["base_file"](BOUNDARY_REVIEW, INTEGRATION + "transitions.json"))["tool2d2b1"]
    record = runpy.run_path(str(ROOT / VERIFIER))["read_receipt"](receipt)
    subprocess.run([str(ROOT / BUILDER), "verify", "--receipt", str(receipt),
                    "--executable", record["executable"]["path"]], check=True, stdout=subprocess.DEVNULL)
    inputs = record["inputs"]
    assert_equal(record["schema_version"], accepted["receipt_schema"])
    assert_equal(inputs["provisioning"], accepted["provisioning_inputs"])
    assert_equal(set(inputs["cross_language"]), {LOADER, LIFT, ORACLE})
    assert_equal(set(inputs["compilation"]) - set(footprint["candidate_sources"]), {SELECTIONS, "tools/go.mod"})
    for path, value in accepted["compiler_inputs"].items():
        if path != SELECTIONS:
            assert_equal(inputs["compilation"][path], value)

    # Existing owners remain bound per case. Include the candidate controls and
    # proposed consuming edges even where the integrated maps lack a direct binding.
    selection = {*IMPLEMENTED, *CONTROLS}
    provisioning = {BUILDER, VERIFIER, DISTRIBUTIONS, PROVISION, PROVISION_TEST, "Makefile", *inputs["compilation"]}
    authority = {SHELL, NATIVE, PRESETS, CI, BENCH, HOST, TRIAL, TRIAL_TEST, COMPARE, BUILD_TEST, INVENTORY,
                 QUALIFICATION + "coverage_report.py", QUALIFICATION + "qualification_evidence.py",
                 QUALIFICATION + "reference/workspace_reference.py", QUALIFICATION + "workspace.py",
                 "cmake/workflow.py", "CMakePresets.json", *PROCESS}
    evidence = {INTEGRATION + "current.py", INTEGRATION + "current.json"}
    extra = selection | provisioning | authority | evidence
    tracked = set(prior["git"]("ls-tree", "-r", "--name-only", "-z", BASE).decode().split("\0"))
    changes = set(prior["git"]("diff", "--name-only", BASE, "--").decode().splitlines())
    changes.update(prior["git"]("ls-files", "--others", "--exclude-standard").decode().splitlines())
    review_files = {INTEGRATION + name for name in ("proposal.py", "transitions.json", "reconciliation-results.json")}
    for path in sorted(changes - extra - review_files):
        if not path.endswith(".md"):
            # Frozen measurement drivers and results are evidence, not new consumers.
            prior["verify_path"](BOUNDARY_REVIEW, path)
    for path in authority:
        prior["verify_path"](BASE, path)
    active = {row["id"]: row for row in footprint["selected"]}
    contracts = {row["id"]: row for row in data["observation_contracts"]}
    cases, _ = load_catalog()
    assessments = assess_many([contracts[name] for name in active], cases)
    bindings = {}
    for path in sorted(set(footprint["active_source_sha256"]) | extra):
        original = REPLAY.digest(prior["base_file"](BASE, path)) if path in tracked else None
        current = REPLAY.digest((ROOT / path).read_bytes())
        bindings[path] = dict(selected_count=sum(path in contracts[n]["sources"] for n in active),
                              integrated_sha256=original, candidate_sha256=current)
    direct = {path for path, row in bindings.items() if row["selected_count"] and
              row["integrated_sha256"] != row["candidate_sha256"]}
    assert_equal(direct, {ORACLE, LIFT, "Makefile", COVERAGE_TEST})
    rows = []
    projected = set()
    for name, item in active.items():
        contract = contracts[name]
        expected = [dict(identity="source:" + path, reviewed=digest, current=bindings[path]["candidate_sha256"])
                    for path, digest in sorted(contract["sources"].items()) if path in direct]
        assert_equal(assessments[name]["changed_identities"], expected)
        assert_equal(assessments[name]["contract_sha256"], item["contract_sha256"])
        forms = sorted(f["id"] for f in data["forms"] if any(
            a.get("observation_contract") == name for a in f["associations"]))
        scope = set(contract["sources"]) | extra
        projected.update(scope)
        successor = name.rsplit(".", 2)[0] + ".tool2d2combined.v2"
        if successor in contracts:
            raise ValueError(f"successor already exists: {successor}")
        rows.append(dict(selected=name, from_sha256=item["contract_sha256"], case=item["case"], forms=forms,
                         changed_identities=expected, observations=contract["observations"],
                         comparison_policy=contract["comparison_policy"],
                         configurations=sorted(contract["definition"]["configurations"]),
                         transitions=[dict(stage="tool2d2", proposed=successor, rollback=name,
                                           source_count=len(scope), to_sha256=None, to_form_sha256=None)]))
    forms = sorted({form for row in rows for form in row["forms"]})
    assert_equal(forms, footprint["forms_to_review_at_authority_cutover"])
    assert_equal(len({r["transitions"][0]["proposed"] for r in rows}), len(rows))
    assert_equal(projected, set(bindings))

    memory = managed_owner()
    closures = {}
    for attr in ("LEGACY_SOURCE_PATHS", "PRE_HOST_SOURCE_PATHS", "PRE_EXEC_SOURCE_PATHS",
                 "PRE_SPLIT_SOURCE_PATHS", "SOURCE_PATHS"):
        values = {path: prior["verify_path"](BASE, path) for path in sorted(set(getattr(memory, attr)))}
        closures[attr] = dict(count=len(values), sha256=REPLAY.digest(
            json.dumps(values, sort_keys=True, separators=(",", ":")).encode()))
    pilot_changes = sorted(path for path in changes if path in pilot.PRODUCERS or any(
        path == scope or path.startswith(scope + "/") for scope in pilot.SOURCE_SCOPE))
    return dict(status="TOOL.2d.2r proposal only, Python gate authoritative, no successor activated",
                base=BASE, historical_proposals=history,
                selection=dict(owner=SELECTIONS, python_loader=LOADER, go_loader=GO_LOADER,
                               configured_native_owner=ORACLE, process_owner=sorted(PROCESS)),
                retain="Python preflight, process and full-suite admission, summaries, producer and aggregate verification",
                preserve="All retained observations, form obligations, inputs, references, limitations and comparison policy",
                unresolved="Reassess source closure at separately reviewed 2g and 2f and freeze before qualification",
                tool2d2r=dict(selected_contracts=len(rows), affected_forms=len(forms),
                             retained_observations=footprint["historical_observation_objects"],
                             integrated_source_paths=len(footprint["active_source_sha256"]),
                             projected_distinct_source_paths=len(projected), direct_changes=sorted(direct),
                             dynamic_inputs=footprint["dynamic_inputs"], shared_scalar_inputs=footprint["shared_scalar_inputs"],
                             managed_capture_source_closures=closures, pilot_source_changes=pilot_changes,
                             receipt_schema=record["schema_version"], quick_sha256=record["quick_sha256"],
                             observed_build_target=record["target"], inputs=inputs),
                stages=dict(tool2d2=dict(bind=sorted(extra), change=sorted(changes & extra),
                                          generic_gate_sha256=None, filter_sha256=None, activation=None)),
                runtime=dict(toolchain="go1.27.4", compiler_distribution_sha256=None, binary_sha256=None,
                             report_sha256=None, configured_inventory_sha256=None, producer_revision=None,
                             receipt="resolve separately for each qualified producer, run and attempt"),
                current_bindings=bindings, current_form_digests=footprint["form_digests"], contracts=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("--baseline-checkout", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(proposal(args.base, args.baseline_checkout.resolve(), args.receipt), indent=2))
