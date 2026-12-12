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


def integrated_drift(footprint, paths):
    """Keep the branch-specific replay separate from the newly integrated authority."""
    integrated = "8ad875fa00ec1c9030191f0a828325993e09a683"
    current = json.loads(prior["base_file"](integrated, QUALIFICATION + "qualification-associations.json"))
    observations = prior["qualification"].observation_projection(current)
    forms = prior["qualification"].contract_projection(current)
    selected = {row["case"]: row for row in observations if row["active"]}
    before = {row["case"]: row for row in footprint["selected"]}
    assert_equal(sorted(selected), sorted(before))
    changes = [dict(case=name, reviewed_owner=before[name]["id"], integrated_owner=row["id"],
                    integrated_sha256=row["contract_sha256"]) for name, row in sorted(selected.items())
               if row != before[name]]
    active_ids = {row["id"] for row in selected.values()}
    sources = {path for contract in current["observation_contracts"] if contract["id"] in active_ids
               for path in contract["sources"]}
    previous = footprint["active_source_sha256"]
    changed = sorted(path for path in set(previous) & sources
                     if REPLAY.digest(prior["base_file"](integrated, path)) != previous[path])
    return dict(status="blocked on A1.EXEC.1 reconciliation, no successor or rollback from the old base applies",
                integrated_main=integrated, retained_observations=len(observations), selected=len(selected),
                changed_owners=changes, changed_forms=[row for row in forms if row not in footprint["form_digests"]],
                active_source_count=len(sources), added_sources=sorted(sources - set(previous)),
                changed_sources=changed, removed_sources=sorted(set(previous) - sources),
                union_with_existing_candidate_paths=len(sources | paths), final_projection=None)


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
    accepted = json.loads(prior["base_file"](BOUNDARY_REVIEW, HERE.relative_to(ROOT).as_posix() + "/transitions.json"))
    assert_equal(accepted["tool2d2b"], reviewed["tool2d2b"])
    assert_equal(accepted["base"], base)
    assert_equal(reviewed["base"], base)
    assert_equal(reviewed["tool2d2s"], previous["tool2d2s"])
    prior_build = reviewed["tool2d2b"]["implementation_sources"]
    reviewed_sources = previous["tool2d2s"]["implementation_sources"]
    amendments = {GO + "main.go", POLICY + "footprint.py"}
    provision_sources = {BUILDER, VERIFIER, DISTRIBUTIONS, PROVISION, PROVISION_TEST,
                         "Makefile", NATIVE, PRESETS, *amendments}
    integration = HERE.relative_to(ROOT).as_posix() + "/"
    gate_sources = {SHELL, NATIVE, PRESETS, PROVISION, CI, BENCH, COVERAGE_TEST, POLICY + "footprint.py",
                    integration + "test_gates.py", integration + "test_probe.py"}
    # Keep code changes outside the implementation and review tooling visible.
    changed_files = set(prior["git"]("diff", "--name-only", BOUNDARY_REVIEW, "--").decode().splitlines())
    changed_files.update(prior["git"]("ls-files", "--others", "--exclude-standard").decode().splitlines())
    assert_equal(sorted(p for p in changed_files if not p.endswith(".md") and
                        p not in {integration + n for n in ("proposal.py", "transitions.json", "gate-results.json")}),
                 sorted(gate_sources))
    validation = runpy.run_path(str(ROOT / VERIFIER))
    record = validation["read_receipt"](receipt)
    subprocess.run([str(ROOT / BUILDER), "verify", "--receipt", str(receipt),
                    "--executable", record["executable"]["path"]], check=True, stdout=subprocess.DEVNULL)
    production = record["inputs"]["compilation"]
    assert_equal(set(production) - set(footprint["candidate_sources"]), {SELECTIONS, "tools/go.mod"})

    boundary = accepted["tool2d2b1"]
    assert_equal(set(boundary["implementation_sources"]), provision_sources)
    assert_equal(record["inputs"]["provisioning"], boundary["provisioning_inputs"])
    assert_equal(record["inputs"]["cross_language"], boundary["cross_language_inputs"])
    assert_equal(production, boundary["compiler_inputs"])
    assert_equal(record["schema_version"], boundary["receipt_schema"])
    assert_equal(record["quick_sha256"], boundary["quick_sha256"])
    assert_equal(set(reviewed_sources), set(IMPLEMENTED + CONTROLS))
    boundary_paths = set(prior["git"]("ls-tree", "-r", "--name-only", BOUNDARY_REVIEW).decode().splitlines())

    def identities(path):
        current = REPLAY.digest((ROOT / path).read_bytes())
        before = REPLAY.digest(prior["base_file"](BOUNDARY_REVIEW, path)) if path in boundary_paths else None
        if path not in gate_sources:
            assert_equal(current, before)
        return dict(base_sha256=REPLAY.digest(prior["base_file"](base, path)) if path in tracked else None,
                    tool2d2s_sha256=reviewed_sources.get(path, {}).get("tool2d2s_sha256"),
                    tool2d2b_sha256=prior_build.get(path, {}).get("tool2d2b_sha256"),
                    tool2d2b1_sha256=before, tool2d2g_sha256=current)

    implementation = {path: identities(path) for path in sorted(provision_sources | gate_sources | set(reviewed_sources))}
    for revision, field, sources in ((SELECTION_REVIEW, "tool2d2s_sha256", reviewed_sources),
                                     (PROVISION_REVIEW, "tool2d2b_sha256", prior_build),
                                     (BOUNDARY_REVIEW, "tool2d2b1_sha256", boundary["implementation_sources"])):
        for path, original in sources.items():
            assert_equal(original[field], REPLAY.digest(prior["base_file"](revision, path)))
    actions = {path: implementation[path] for path in (NATIVE, PRESETS, PROVISION, CI, BENCH)}
    dynamic = dynamic_inputs(base, candidate_action_changes=actions)
    assert_equal(dynamic, footprint["dynamic_inputs"])
    contracts = {o["id"]: o for o in data["observation_contracts"]}
    active = {o["id"]: contracts[o["id"]] for o in footprint["selected"]}
    cases, _ = load_catalog()
    changed = {name: assessment["changed_identities"] for name, assessment in assess_many(
        active.values(), cases).items()}
    previous_rows = {row["selected"]: row for row in previous["contracts"]}
    reviewed_drift = {row["selected"]: row["tool2d2b_changed_identities"] for row in accepted["contracts"]}
    for name, contract in active.items():
        expected = [{"identity": "source:" + path, "reviewed": digest,
                     "current": implementation[path]["tool2d2g_sha256"]}
                    for path, digest in sorted(contract["sources"].items())
                    if path in implementation and implementation[path]["tool2d2g_sha256"] != digest]
        assert_equal(sorted(changed[name], key=lambda item: item["identity"]), expected)
    memory = managed_owner()
    managed_closures = {}
    candidate_managed_closures = {}
    for attr in ("LEGACY_SOURCE_PATHS", "PRE_HOST_SOURCE_PATHS", "PRE_EXEC_SOURCE_PATHS", "SOURCE_PATHS"):
        sources = {path: implementation[path]["base_sha256"] if path in implementation
                   else prior["verify_path"](base, path) for path in sorted(set(getattr(memory, attr)))}
        candidate = {path: implementation[path]["tool2d2g_sha256"] if path in implementation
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
                         change=sorted(gate_sources), bind=sorted(gate_sources | {HOST, COMPARE, ORACLE, LIFT,
                             INVENTORY, QUALIFICATION + "coverage_report.py", QUALIFICATION + "qualification_evidence.py",
                             integration + "reports.py", integration + "bench.py", integration + "adapter.py"}),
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
        if path not in implementation:
            prior["verify_path"](base, path)
        bindings[path] = dict(selected_count=sum(path in c["sources"] for c in active.values()), **identities(path))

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
                         tool2d2b_changed_identities=reviewed_drift[name],
                         tool2d2g_changed_identities=changed[name],
                         observations=contract["observations"],
                         comparison_policy=contract["comparison_policy"],
                         configurations=sorted(contract["definition"]["configurations"]),
                         family="managed" if entry["case"].startswith("managed/") else "ordinary",
                         transitions=[transition]))
    assert_equal(sorted({f for r in rows for f in r["forms"]}), footprint["forms_to_review_at_authority_cutover"])
    assert_equal(len({r["transitions"][0]["proposed"] for r in rows}), len(rows))
    return dict(status="reviewed branch only, blocked on new integrated main, no successors approved or activated",
                base=footprint["base"], integrated_drift=integrated_drift(footprint, projected),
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
                tool2d2b1=boundary,
                tool2d2g=dict(status="candidate standalone gates only, Python Release filter retained",
                             reviewed_boundary=BOUNDARY_REVIEW, dynamic_inputs=dynamic,
                             directly_changed_sources=sorted({item["identity"] for items in changed.values()
                                                              for item in items}),
                             receipt_schema=record["schema_version"],
                             quick_sha256=record["quick_sha256"],
                             selected_contracts=len(rows),
                             affected_forms=len({form for row in rows for form in row["forms"]}),
                             projected_distinct_source_paths=len(projected),
                             implementation_sources={path: implementation[path] for path in sorted(gate_sources)},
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
