"""Owner/adapter controls; synthetic records are never qualification evidence."""

import copy
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from pathlib import Path
from unittest import mock
from zipfile import ZipFile

import qualification_evidence as evidence


def synthetic_validation_result():
    """An explicitly synthetic reader result to test projection, not certification."""
    ledger = evidence.read_json(evidence.RESEARCH / "captures.json")
    selected = ledger["selected_comparison_captures"]
    return {
        "schema": "synthetic-adapter-test-only",
        "ledger_sha256": evidence.sha256((evidence.RESEARCH / "captures.json").read_bytes()),
        "selected_comparison": {"captures": selected},
        "historical_receipts": [{key: row[key] for key in ("id", "sha256", "source_revision")}
                                for row in ledger["captures"]],
        "captures": [{**{key: row[key] for key in ("id", "mode", "status")}, "backends": {}}
                     for row in ledger["captures"]],
        "scope": "Synthetic adapter test; no historical evidence validation was performed.",
    }


def synthetic_hosted_result():
    """Synthetic trusted-owner output; never evidence of an executed instruction."""
    import differential

    revision = "a" * 40
    run = "42-2-" + revision
    cases, _ = evidence.load_catalog()
    report = {"schema_version": 1, "environment": "github-actions", "gate": "passed", "errors": [],
              "revision": revision, "run_id": run, "target": "macos-arm64", "cases": [],
              "jobs": dict.fromkeys(("macos-dev", "macos-sanitize", "windows-fixtures"), "success"),
              "producers": {}, "hosts": {}, "job_stages": {}, "configurations": {}}
    for build, role, artifact in (("debug", "sanitize", "301"), ("release", "dev", "302")):
        report["producers"][build] = {
            "run_id": "42-1-" + revision, "artifact_id": artifact, "fixture_artifact_id": "300",
            "native_tools": dict.fromkeys(("forge", "recovery_contract", "lift_contract"), "b" * 64)}
        report["hosts"][role] = {"system": "Darwin", "architecture": "arm64"}
        report["job_stages"][f"macos-{role}"] = {f"differential_{build}": "success"}
        report["configurations"][build] = {"build": {"build_config": build, "reproducible": True}}
        for name in evidence.ORDINARY_OBSERVATIONS:
            provenance = cases[f"differential/{name}"]["configurations"][f"differential-{build}-wine"]["provenance"]
            report["cases"].append({
                "fixture_id": name, "config": build, "target": "macos-arm64", "status": "passed",
                "scope": "function", "executed": True, "reference_status": "validated",
                "stages": dict.fromkeys(differential.STAGES, "passed"), "forge_sha256": "b" * 64,
                "binary_sha256": "c" * 64, "validated_result_sha256": "d" * 64,
                "reference": {"execution_backend": "wine", "container_platform": "linux/amd64",
                              "container_image_id": "sha256:" + "e" * 64, "result_sha256": "f" * 64,
                              "wine_version": "synthetic-test-only", "runner_version": "synthetic-test-only",
                              "manifest_sha256": provenance["manifest_sha256"], "path": f"{build}/{name}",
                              "manifest_file": provenance["manifest"].removeprefix("tests/differential/")},
                "variant_artifacts": {
                    "baseline": {"canonical_ir_sha256": "1" * 64, "compiler_ir_sha256": "1" * 64},
                    "o2": {"canonical_ir_sha256": "1" * 64, "compiler_ir_sha256": "2" * 64}},
            })
    return report


class QualificationEvidenceTests(unittest.TestCase):
    def setUp(self):
        # Historical reader results in this suite are synthetic. Simulate its
        # supported interpreter without changing the process-wide sys module;
        # structural tests must also run on the repository's Python 3.9 floor.
        version = mock.patch.object(evidence, "sys", SimpleNamespace(version_info=(3, 12, 0)))
        version.start()
        self.addCleanup(version.stop)

    def test_structural_catalog_never_claims_execution(self):
        with mock.patch.object(evidence.pilot_evidence, "validate") as historical, \
                mock.patch.object(evidence.pilot, "catalog", side_effect=AssertionError("no historical generator")):
            cases, metadata = evidence.load_catalog()
        historical.assert_not_called()
        self.assertEqual(metadata["mode"], "structural-only")
        self.assertEqual(metadata["pilot"]["status"], "not-run")
        self.assertFalse(metadata["incomplete"])
        self.assertEqual(len(cases), 36)
        for case in cases.values():
            self.assertTrue(case["observations"])
            self.assertTrue(case["limitations"])
            self.assertNotIn("expected", case)
            self.assertNotIn("inputs", case)
            for outcome in case["configurations"].values():
                self.assertEqual(outcome["status"], "missing")
                self.assertEqual(outcome["historical_status"], "missing")

    def test_original_pilot_observation_boundaries(self):
        cases, _ = evidence.load_catalog()
        self.assertEqual(cases["cpu3a/cpuq_add8"]["observations"], ["add-result8", "add-flags-six"])
        self.assertEqual(cases["cpu3a/cpuq_shift32"]["observations"], ["shr-result32", "shr-flags-four"])
        self.assertEqual(cases["cpu3a/cpuq_memory"]["observations"], ["stack-slot-readback"])
        self.assertEqual(cases["cpu3a/cpuq_sequence"]["observations"], ["cmp-carry-branch-result"])
        for row in evidence.read_json(evidence.RESEARCH / "evidence/darwin-exe.json")["catalog"]:
            case = cases[f"cpu3a/{row['name']}"]
            self.assertEqual(case["comparison_policy"], row["comparison"])
            self.assertEqual(case["scope"], row["observes"])

    def test_ordinary_case_definitions_do_not_claim_passing_evidence(self):
        cases, _ = evidence.load_catalog()
        case = cases["differential/arithmetic/flag_add"]
        self.assertEqual(case["observations"], ["add-flags-six"])
        self.assertNotIn("add-result8", case["observations"])
        self.assertEqual(len(case["configurations"]), 6)
        for name, outcome in case["configurations"].items():
            self.assertEqual(outcome["status"], "missing")
            self.assertEqual(outcome["provenance"]["fixture_id"], "arithmetic/flag_add")
            self.assertEqual(outcome["role"], "reference" if name.endswith("wine") else "target")

    def test_unknown_ordinary_case_rejects(self):
        with mock.patch.dict(evidence.ORDINARY_OBSERVATIONS, {"does/not_exist": ("unknown",)}):
            with self.assertRaisesRegex(ValueError, "unknown ordinary qualification case"):
                evidence.load_catalog()

    def test_disabled_ordinary_case_rejects(self):
        import differential
        catalog = evidence.manifest_catalog(differential.SUITE)
        definitions = differential.case_definitions(catalog, differential.SUITE / "cases.json")
        definitions["arithmetic/flag_add", "debug"] = {"blocked_reason": "synthetic disabled case"}
        with mock.patch.object(differential, "case_definitions", return_value=definitions):
            with self.assertRaisesRegex(ValueError, "not enabled"):
                evidence.load_catalog()

    def test_missing_history_is_unavailable_not_success(self):
        with mock.patch.object(evidence.pilot_evidence, "validate",
                               side_effect=evidence.MissingEvidence("synthetic missing Git history")), \
                mock.patch.object(evidence, "audit_support", return_value={"status": "synthetic"}):
            cases, metadata = evidence.load_cases()
        self.assertEqual(metadata["pilot"]["status"], "incomplete")
        self.assertTrue(metadata["incomplete"])
        for name, case in cases.items():
            expected = "unavailable" if name.startswith("cpu3a/") else "missing"
            self.assertTrue(all(row["status"] == expected for row in case["configurations"].values()))

    def test_python39_retains_structural_use_and_explicitly_unavailable_history(self):
        with mock.patch.object(evidence.sys, "version_info", (3, 9, 20)), \
                mock.patch.object(evidence.pilot_evidence, "validate") as historical, \
                mock.patch.object(evidence, "audit_support", return_value={"status": "synthetic"}):
            structural, _ = evidence.load_catalog()
            cases, metadata = evidence.load_cases()
        historical.assert_not_called()
        self.assertEqual(len(structural), 36)
        self.assertTrue(metadata["incomplete"])
        self.assertIn("requires Python 3.10 or newer", metadata["pilot"]["reason"])
        self.assertTrue(all(row["status"] == "unavailable"
                            for row in cases["cpu3a/cpuq_add8"]["configurations"].values()))

    def test_missing_historical_provenance_is_unavailable(self):
        with mock.patch.object(evidence.pilot_evidence, "validate",
                               side_effect=evidence.MissingEvidence("synthetic missing historical producer provenance")), \
                mock.patch.object(evidence, "audit_support", return_value={"status": "synthetic"}):
            cases, metadata = evidence.load_cases()
        self.assertTrue(metadata["incomplete"])
        self.assertIn("missing historical producer provenance", metadata["pilot"]["reason"])
        for outcome in cases["cpu3a/cpuq_add8"]["configurations"].values():
            self.assertEqual(outcome["historical_status"], "unavailable")
            self.assertEqual(outcome["status"], "unavailable")

    def test_missing_retained_receipt_is_unavailable(self):
        with mock.patch.object(evidence.pilot_evidence, "validate",
                               side_effect=FileNotFoundError("synthetic missing retained receipt")), \
                mock.patch.object(evidence, "audit_support", return_value={"status": "synthetic"}):
            cases, metadata = evidence.load_cases()
        self.assertTrue(metadata["incomplete"])
        self.assertIn("missing retained receipt", metadata["pilot"]["reason"])
        for outcome in cases["cpu3a/cpuq_add8"]["configurations"].values():
            self.assertEqual(outcome["status"], "unavailable")

    def test_missing_support_audit_provenance_marks_report_incomplete(self):
        with mock.patch.object(evidence.pilot_evidence, "validate", return_value=synthetic_validation_result()), \
                mock.patch.object(evidence, "source_applicability", return_value={"status": "unchanged"}), \
                mock.patch.object(evidence, "audit_support", side_effect=evidence.MissingEvidence("synthetic missing audit")):
            _, metadata = evidence.load_cases()
        self.assertEqual(metadata["pilot"]["status"], "validated")
        self.assertEqual(metadata["support_audit"]["status"], "incomplete")
        self.assertTrue(metadata["incomplete"])

    def test_contradictory_evidence_is_rejected(self):
        with mock.patch.object(evidence.pilot_evidence, "validate",
                               side_effect=ValueError("synthetic contradictory producer")):
            with self.assertRaisesRegex(ValueError, "contradictory producer"):
                evidence.load_cases()

    def test_changed_ledger_cannot_substitute_unvalidated_receipts(self):
        validation = synthetic_validation_result()
        validation["ledger_sha256"] = "0" * 64
        with mock.patch.object(evidence.pilot_evidence, "validate", return_value=validation):
            with self.assertRaisesRegex(ValueError, "ledger changed after validation"):
                evidence.load_cases()

    def test_validated_historical_success_and_current_staleness_are_separate(self):
        validation = synthetic_validation_result()
        for applicability, expected in (("unchanged", "passed"), ("changed", "stale")):
            with self.subTest(applicability=applicability), \
                    mock.patch.object(evidence.pilot_evidence, "validate", return_value=validation) as reader, \
                    mock.patch.object(evidence, "source_applicability", return_value={"status": applicability}), \
                    mock.patch.object(evidence, "audit_support", return_value={"status": "synthetic"}):
                cases, metadata = evidence.load_cases()
            reader.assert_called_once_with(evidence.RESEARCH / "captures.json")
            self.assertEqual(metadata["pilot"]["status"], "validated")
            self.assertFalse(metadata["incomplete"])
            for name, case in cases.items():
                if not name.startswith("cpu3a/"):
                    continue
                self.assertEqual(set(case["configurations"]), set(evidence.CONFIGURATIONS) -
                                 {name for name in evidence.CONFIGURATIONS if name.startswith(("differential-", "managed-"))})
                for outcome in case["configurations"].values():
                    self.assertEqual(outcome["status"], expected)
                    self.assertEqual(outcome["historical_status"], "passed")
                    self.assertEqual(outcome["provenance"]["validation_policy"], "synthetic-adapter-test-only")
                    self.assertGreater(outcome["provenance"]["observations"], 0)

    def test_source_applicability_preserves_original_producer_and_tree_scopes(self):
        receipt = evidence.read_json(evidence.RESEARCH / "evidence/darwin-exe.json")
        history = mock.Mock()
        history.commit.return_value = "a" * 40
        with mock.patch.object(evidence, "compare", return_value={"status": "unchanged"}) as compare, \
                mock.patch.object(evidence, "working_changes", return_value=["tests/new_semantics.py"]) as dirty:
            result = evidence.source_applicability(receipt, "HEAD", history)
        observation = compare.call_args_list[0].args[1]
        self.assertEqual(observation.revision, receipt["source_revision"])
        self.assertEqual(observation.files, receipt["source_files"])
        self.assertEqual(set(observation.trees), set(receipt["production_source_objects"]))
        self.assertEqual(set(dirty.call_args.args[0]),
                         set(receipt["source_files"]) | set(receipt["production_source_objects"])
                         | set(evidence.ADDITIONAL_APPLICABILITY_SCOPE))
        self.assertEqual(set(compare.call_args_list[1].args[1].trees), set(evidence.ADDITIONAL_APPLICABILITY_SCOPE))
        self.assertEqual(result["status"], "changed")
        self.assertEqual(result["working_changes"], ["tests/new_semantics.py"])

    def test_toolchain_only_change_requires_reassessment_without_rewriting_receipt_scope(self):
        receipt = evidence.read_json(evidence.RESEARCH / "evidence/darwin-exe.json")
        before = copy.deepcopy(receipt)
        history = mock.Mock()
        history.commit.return_value = "a" * 40
        with mock.patch.object(evidence, "compare", side_effect=[
                {"status": "unchanged"}, {"status": "changed", "changed_paths": ["requirements-build.txt"]}]), \
                mock.patch.object(evidence, "working_changes", return_value=[]):
            result = evidence.source_applicability(receipt, "HEAD", history)
        self.assertEqual(result["status"], "changed")
        self.assertEqual(result["original_scope"]["status"], "unchanged")
        self.assertEqual(result["additional_requirement"]["changed_paths"], ["requirements-build.txt"])
        self.assertEqual(receipt, before)

    def test_historical_target_does_not_inherit_unrelated_working_tree(self):
        receipt = evidence.read_json(evidence.RESEARCH / "evidence/darwin-exe.json")
        history = mock.Mock()
        history.commit.side_effect = lambda revision: "a" * 40 if revision == "HEAD" else "b" * 40
        with mock.patch.object(evidence, "compare", return_value={"status": "unchanged"}), \
                mock.patch.object(evidence, "working_changes") as dirty:
            result = evidence.source_applicability(receipt, "b" * 40, history)
        dirty.assert_not_called()
        self.assertEqual(result["status"], "unchanged")

    def test_missing_target_remains_unavailable_applicability(self):
        receipt = evidence.read_json(evidence.RESEARCH / "evidence/darwin-exe.json")
        history = mock.Mock()
        with mock.patch.object(evidence, "compare", return_value={"status": "unknown", "reason": "missing target"}), \
                mock.patch.object(evidence, "working_changes") as dirty:
            result = evidence.source_applicability(receipt, "b" * 40, history)
        dirty.assert_not_called()
        history.commit.assert_not_called()
        self.assertEqual(result["status"], "unknown")

    def test_adapter_never_changes_original_receipt_bytes(self):
        paths = [evidence.RESEARCH / "captures.json", *sorted((evidence.RESEARCH / "evidence").glob("*.json"))]
        before = {path: path.read_bytes() for path in paths}
        with mock.patch.object(evidence.pilot_evidence, "validate", return_value=synthetic_validation_result()), \
                mock.patch.object(evidence, "source_applicability", return_value={"status": "changed"}), \
                mock.patch.object(evidence, "audit_support", return_value={"status": "synthetic"}):
            evidence.load_cases()
        self.assertEqual(before, {path: path.read_bytes() for path in paths})

    def test_working_changes_include_new_modified_and_removed_files(self):
        with tempfile.TemporaryDirectory(prefix="forge-qualification-source-test-") as temporary:
            root = Path(temporary)

            def git(*args):
                subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

            git("init", "-q")
            (root / "tests").mkdir()
            (root / "tests/modified").write_text("original")
            (root / "tests/removed").write_text("original")
            git("add", "tests")
            git("-c", "user.name=Structural Test", "-c", "user.email=structural@example.invalid",
                "commit", "-qm", "synthetic source baseline")
            (root / "tests/modified").write_text("changed")
            (root / "tests/removed").unlink()
            (root / "tests/new").write_text("new")
            (root / "unrelated").write_text("outside scope")
            self.assertEqual(evidence.working_changes(["tests"], root),
                             ["tests/modified", "tests/new", "tests/removed"])


class HostedOrdinaryAssociationTests(unittest.TestCase):
    """Synthetic owner records exercise binding, not the existing execution reader."""

    def project(self, report, dirty=()):
        with mock.patch.object(evidence, "History") as history, \
                mock.patch.object(evidence, "working_changes", return_value=list(dirty)):
            history.return_value.commit.return_value = "a" * 40
            return evidence.load_hosted_cases(report)

    def test_fresh_owner_results_supply_only_ordinary_configurations(self):
        report = synthetic_hosted_result()
        cases, metadata = self.project(report)
        self.assertEqual(metadata["mode"], "hosted-ordinary")
        self.assertEqual(metadata["pilot"]["status"], "not-run")
        self.assertEqual(metadata["target_revision"], report["revision"])
        self.assertFalse(metadata["incomplete"])
        for name, case in cases.items():
            for configuration, outcome in case["configurations"].items():
                expected = "passed" if name.startswith("differential/") and not configuration.endswith("-windows") else "missing"
                self.assertEqual(outcome["status"], expected)
                if expected == "passed":
                    self.assertEqual(outcome["provenance"]["source_revision"], report["revision"])
                    self.assertEqual(outcome["provenance"]["reference"]["execution_backend"], "wine")

    def test_complete_ordinary_projection_does_not_qualify_enclosing_instruction(self):
        import qualification
        cases, _ = self.project(synthetic_hosted_result())
        report = qualification.evaluate(qualification.read_json(qualification.ASSOCIATIONS), cases,
                                        evidence.CONFIGURATIONS, qualification.read_json(qualification.BASELINE))
        forms = {row["id"]: row for row in report["forms"]}
        for name in ("x86-64.observation.differential-flag-add", "x86-64.observation.differential-shift-dword"):
            self.assertEqual(forms[name]["kind"], "observation")
            self.assertEqual(forms[name]["status"], "qualified")
        for name in ("x86-64.add.r8-r8.low-byte.leaf", "x86-64.shr.r32-cl.leaf"):
            self.assertEqual(forms[name]["kind"], "instruction")
            self.assertNotEqual(forms[name]["status"], "qualified")
        audit = evidence.read_json(evidence.RESEARCH / "support-inventory.json")
        self.assertEqual(len(audit["categories"]), 49)
        self.assertTrue(all(row["qualification_status"] == "unknown" for row in audit["categories"]))

    def test_complete_sequence_evidence_preserves_unresolved_instruction_and_pilot_claims(self):
        import qualification

        cases, _ = self.project(synthetic_hosted_result())
        report = qualification.evaluate(qualification.read_json(qualification.ASSOCIATIONS), cases,
                                        evidence.CONFIGURATIONS, qualification.read_json(qualification.BASELINE))
        sequences = [row for row in report["forms"]
                     if row["id"].startswith("x86-64.sequence.differential-sequence-")]
        self.assertEqual(len(sequences), 6)
        self.assertTrue(all(row["kind"] == "sequence" and row["status"] == "qualified" for row in sequences))
        for form in report["forms"]:
            if form["kind"] == "instruction" or form["id"] in {
                    "x86-64.sequence.cmp-mov-lea-jb.leaf", "x86-64.observation.stack-overlap-readback.leaf"}:
                self.assertNotEqual(form["status"], "qualified", form["id"])
                if form["id"] in {"x86-64.imul.r32-r32-imm32", *{"x86-64.and.m32-imm32", "x86-64.cmp.m32-r32", "x86-64.cmp.m32-imm32",
                     "x86-64.cmp.m64-imm32", "x86-64.or.r32-m32"}}:
                    self.assertEqual(form["status"], "partial")
                elif form["admission"]["status"] != "unsupported":
                    self.assertTrue(any(row["classification"] in {"unresolved", "deferred"}
                                        for row in form["obligations"]), form["id"])

    def test_memory_instruction_requires_both_live_owners(self):
        import coverage_report
        report = synthetic_hosted_result()
        report["memory_operands_windows"] = {
            "memory_" + form: {build: {"source_revision": report["revision"], "fixture_artifact_id": "300"}
                              for build in ("debug", "release")} for form in evidence.MEMORY_FORMS}
        memory_cases, _ = evidence.load_catalog()
        for name, case in memory_cases.items():
            if name.startswith("managed/"):
                for outcome in case["configurations"].values():
                    outcome.update(status="passed", historical_status="passed", provenance={"synthetic": "adapter control only"},
                                   source_applicability={"status": "unchanged"})
        claims = ["x86-64.and.m32-imm32", "x86-64.cmp.m32-r32", "x86-64.cmp.m32-imm32",
                  "x86-64.cmp.m64-imm32", "x86-64.or.r32-m32"]
        with mock.patch.object(evidence, "History") as history, \
                mock.patch.object(evidence, "working_changes", return_value=[]), \
                mock.patch.object(evidence, "load_memory_cases", return_value=(memory_cases, {"synthetic": True})) as owner:
            history.return_value.commit.return_value = report["revision"]
            absent = coverage_report.hosted_qualification(report, claims)
            self.assertEqual(absent["acceptance"]["status"], "failed")
            owner.assert_not_called()
            passed = coverage_report.hosted_qualification(report, claims, memory_receipts=["dev.json", "sanitize.json"])
            owner.assert_called_once_with(["dev.json", "sanitize.json"], report["revision"], hosted=True)
            self.assertEqual(passed["acceptance"]["status"], "passed")
            memory_cases["managed/memory-and32mi"]["configurations"]["managed-dev-baseline"]["status"] = "failed"
            failed = coverage_report.hosted_qualification(report, claims, memory_receipts=["dev.json", "sanitize.json"])
            self.assertEqual(failed["acceptance"]["status"], "failed")
            self.assertEqual(next(row for row in failed["forms"] if row["id"] == claims[0])["status"], "failed")

    def test_failed_owner_imports_no_success_and_preserves_exact_failure(self):
        report = synthetic_hosted_result()
        report["gate"] = "failed"
        report["errors"] = ["synthetic failed reference producer"]
        report["cases"][0].update(status="failed", reason="baseline: synthetic stdout mismatch")
        cases, metadata = self.project(report)
        self.assertTrue(metadata["incomplete"])
        self.assertEqual(metadata["ordinary_owner"]["errors"], report["errors"])
        self.assertEqual(metadata["ordinary_owner"]["case_outcomes"][0]["reason"],
                         "baseline: synthetic stdout mismatch")
        broad = cases["differential/arithmetic/flag_add"]["owner_outcomes"]
        self.assertEqual((broad[0]["status"], broad[0]["scope"]), ("failed", "fixture-build"))
        self.assertNotIn("variant", broad[0])
        for name, case in cases.items():
            if name.startswith("differential/"):
                self.assertTrue(all(row["status"] == "unavailable" for row in case["configurations"].values()))

    def test_missing_failed_or_skipped_configuration_cannot_be_imported(self):
        for mode in ("missing", "failed", "skipped", "wrong-build", "duplicate"):
            report = synthetic_hosted_result()
            if mode == "missing":
                report["cases"].pop()
            elif mode == "wrong-build":
                report["cases"][0]["config"] = "release"
            elif mode == "duplicate":
                report["cases"].append(copy.deepcopy(report["cases"][0]))
            else:
                report["cases"][0]["status"] = mode
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.project(report)

    def test_missing_or_incompatible_producers_are_rejected(self):
        for mode in ("missing", "wrong-revision", "future-attempt", "wrong-forge", "wrong-platform", "skipped-stage"):
            report = synthetic_hosted_result()
            if mode == "missing":
                del report["producers"]["debug"]
            elif mode == "wrong-revision":
                report["producers"]["debug"]["run_id"] = "42-1-" + "c" * 40
            elif mode == "future-attempt":
                report["producers"]["debug"]["run_id"] = "42-3-" + "a" * 40
            elif mode == "wrong-forge":
                report["producers"]["debug"]["native_tools"]["forge"] = "e" * 64
            elif mode == "wrong-platform":
                report["hosts"]["sanitize"]["architecture"] = "x86_64"
            else:
                report["job_stages"]["macos-sanitize"]["differential_debug"] = "skipped"
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.project(report)

    def test_missing_or_incompatible_reference_is_rejected(self):
        for mode in ("missing", "unvalidated", "backend", "manifest", "configuration", "image"):
            report = synthetic_hosted_result()
            row = report["cases"][0]
            if mode == "missing":
                del row["reference"]
            elif mode == "unvalidated":
                row["reference_status"] = "invalid"
            elif mode == "backend":
                row["reference"]["execution_backend"] = "native-windows-x64"
            elif mode == "manifest":
                row["reference"]["manifest_sha256"] = "0" * 64
            elif mode == "configuration":
                row["reference"]["path"] = "release/arithmetic/flag_add"
            else:
                row["reference"]["container_image_id"] = "unknown"
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.project(report)

    def test_missing_or_mixed_variant_artifacts_are_rejected(self):
        for mode in ("missing-o2", "mismatched-canonical", "missing-result", "duplicated-artifact"):
            report = synthetic_hosted_result()
            row = report["cases"][0]
            if mode == "missing-o2":
                del row["variant_artifacts"]["o2"]
            elif mode == "mismatched-canonical":
                row["variant_artifacts"]["o2"]["canonical_ir_sha256"] = "e" * 64
            elif mode == "missing-result":
                del row["validated_result_sha256"]
            else:
                report["producers"]["release"]["artifact_id"] = report["producers"]["debug"]["artifact_id"]
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.project(report)

    def test_local_wrong_source_or_dirty_source_cannot_import_success(self):
        report = synthetic_hosted_result()
        for mode in ("local", "wrong-source", "dirty"):
            value = copy.deepcopy(report)
            if mode == "local":
                value["environment"] = "local"
            elif mode == "wrong-source":
                value["revision"] = "b" * 40
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.project(value, dirty=["requirements-build.txt"] if mode == "dirty" else [])

    def test_report_option_rejects_local_and_preserves_coverage_diagnostics(self):
        import coverage_report
        import differential
        report = synthetic_hosted_result()
        with tempfile.TemporaryDirectory(prefix="forge-qualification-cli-test-") as temporary:
            root = Path(temporary)
            output = root / "qualification.json"
            with mock.patch.object(coverage_report, "aggregate", return_value=report), \
                    mock.patch.object(coverage_report, "markdown", return_value="synthetic summary"), \
                    mock.patch.object(differential, "BUILD", root), \
                    mock.patch.dict(os.environ, {"FORGE_TEST_RUN_ID": report["run_id"]}), \
                    mock.patch("sys.argv", ["coverage_report.py", "--qualification-report", str(output)]), \
                    contextlib.redirect_stdout(io.StringIO()):
                result = coverage_report.main()
            self.assertEqual(result, 1)
            saved = json.loads((root / "differential/coverage/coverage.json").read_bytes())
            self.assertEqual(saved["gate"], "failed")
            self.assertIn("requires fresh --jobs", saved["errors"][-1])
            self.assertTrue(json.loads(output.read_bytes())["validation_failures"])

    def test_hosted_report_option_emits_derived_observation_claims(self):
        import coverage_report
        import differential
        report = synthetic_hosted_result()
        with tempfile.TemporaryDirectory(prefix="forge-qualification-hosted-cli-test-") as temporary:
            root = Path(temporary)
            output = root / "qualification.json"
            with mock.patch.object(coverage_report, "hosted_report", return_value=report) as owner, \
                    mock.patch.object(coverage_report, "markdown", return_value="synthetic summary"), \
                    mock.patch.object(differential, "BUILD", root), \
                    mock.patch.object(evidence, "History") as history, \
                    mock.patch.object(evidence, "working_changes", return_value=[]), \
                    mock.patch.dict(os.environ, {"FORGE_TEST_RUN_ID": report["run_id"]}), \
                    mock.patch("sys.argv", ["coverage_report.py", "--jobs", "{}",
                                            "--qualification-report", str(output)]), \
                    contextlib.redirect_stdout(io.StringIO()):
                history.return_value.commit.return_value = report["revision"]
                result = coverage_report.main()
            owner.assert_called_once()
            self.assertEqual(result, 0)
            saved = json.loads(output.read_bytes())
            self.assertEqual(saved["mode"], "hosted-ordinary")
            self.assertEqual(saved["evidence"]["pilot"]["status"], "not-run")
            qualified = [row for row in saved["forms"] if row["status"] == "qualified"]
            self.assertEqual(len(qualified), 13)
            self.assertEqual(sum(row["kind"] == "observation" for row in qualified), 7)
            self.assertEqual(sum(row["kind"] == "sequence" for row in qualified), 6)
            self.assertEqual(json.loads((root / "differential/coverage/coverage.json").read_bytes())["gate"], "passed")

    def test_bridge_failure_fails_requested_check_and_retains_owner_report(self):
        import coverage_report
        import differential
        report = synthetic_hosted_result()
        with tempfile.TemporaryDirectory(prefix="forge-qualification-hosted-failure-test-") as temporary:
            root = Path(temporary)
            output = root / "qualification.json"
            with mock.patch.object(coverage_report, "hosted_report", return_value=report), \
                    mock.patch.object(coverage_report, "markdown", return_value="synthetic summary"), \
                    mock.patch.object(differential, "BUILD", root), \
                    mock.patch.object(evidence, "load_hosted_cases", side_effect=ValueError("synthetic invalid producer")), \
                    mock.patch.dict(os.environ, {"FORGE_TEST_RUN_ID": report["run_id"]}), \
                    mock.patch("sys.argv", ["coverage_report.py", "--jobs", "{}",
                                            "--qualification-report", str(output)]), \
                    contextlib.redirect_stdout(io.StringIO()):
                result = coverage_report.main()
            self.assertEqual(result, 1)
            saved = json.loads((root / "differential/coverage/coverage.json").read_bytes())
            self.assertEqual(saved["gate"], "failed")
            self.assertEqual(saved["cases"], report["cases"])
            self.assertIn("synthetic invalid producer", saved["errors"][-1])
            self.assertEqual(json.loads(output.read_bytes())["forms"], [])


class OrdinaryFailureAccountingTests(unittest.TestCase):
    """Exercise owner validation on real publication formats before association.

    The existing coverage test's executions are controlled test doubles. Mapping
    their case ID to the ordinary catalog below is explicitly test-only; no
    synthetic publication or observation enters the production inventory.
    """

    def setUp(self):
        from test_coverage import CoverageTests

        self.fixture = CoverageTests("test_actual_matrix")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.addCleanup(self.fixture.tearDown)

    def owner(self, needs=None):
        return self.fixture.hosted(needs or self.fixture.needs())

    def project(self, owner):
        report = synthetic_hosted_result()
        report.update(gate=owner["gate"], errors=owner["errors"], jobs=owner["jobs"],
                      job_stages=owner["job_stages"],
                      qualification_outcomes=copy.deepcopy(owner["qualification_outcomes"]))
        for row in owner["cases"]:
            if row["fixture_id"] != "unit/enabled":
                continue
            selected = next(item for item in report["cases"]
                            if item["fixture_id"] == "arithmetic/flag_add" and item["config"] == row["config"])
            selected.update({key: copy.deepcopy(row[key]) for key in
                             ("status", "reason", "stages", "reference_status", "qualification_outcomes") if key in row})
            for outcome in selected["qualification_outcomes"]:
                outcome["fixture_id"] = "arithmetic/flag_add"
        cases, metadata = evidence.load_hosted_cases(report)
        self.assertTrue(metadata["incomplete"])
        for name, case in cases.items():
            if name.startswith("differential/"):
                self.assertFalse(any(row["status"] == "passed" for row in case["configurations"].values()))
        return cases["differential/arithmetic/flag_add"], metadata

    def test_actual_semantic_mismatch_keeps_only_validated_variant_failure(self):
        folder = self.fixture.output / "release/unit/enabled"
        (folder / "baseline/stdout.bin").write_bytes(b"synthetic mismatch")
        owner = self.owner()
        self.assertEqual(owner["gate"], "failed")
        row = next(row for row in owner["cases"] if row["status"] == "failed")
        self.assertEqual(len(row["qualification_outcomes"]), 1)
        fact = row["qualification_outcomes"][0]
        self.assertEqual((fact["status"], fact["scope"], fact["variant"], fact["stage"]),
                         ("failed", "fixture-variant", "baseline", "comparison"))
        case, metadata = self.project(owner)
        self.assertEqual(case["configurations"]["differential-release-baseline"]["status"], "failed")
        self.assertEqual(case["configurations"]["differential-release-o2"]["status"], "unavailable")
        self.assertEqual(case["configurations"]["differential-release-wine"]["status"], "unavailable")
        failure = next(row for row in metadata["ordinary_owner"]["case_outcomes"]
                       if row["fixture_id"] == "arithmetic/flag_add" and row["config"] == "release")
        self.assertIn("synthetic mismatch", failure["reason"])

    def test_required_variant_build_and_execution_stage_failures_are_precise(self):
        import differential

        for variant, stage in (("baseline", "native_compilation"), ("o2", "native_execution")):
            with self.subTest(variant=variant, stage=stage):
                def build(ir, harness, work, config, current):
                    if current == variant and stage == "native_compilation":
                        raise ValueError("synthetic native compiler failed")
                    return self.fixture.build_fixture(ir, harness, work, config, current)

                def execute(exe, args, work, **capture):
                    if work.name == variant and stage == "native_execution":
                        raise differential.native.ExecutionFailure("timeout", "synthetic deadline")
                    return self.fixture.execute_fixture(exe, args, work, **capture)

                self.assertEqual(self.fixture.run_config("release", build=build, execute=execute), 1)
                needs = self.fixture.needs()
                needs["macos-dev"]["result"] = "failure"
                needs["macos-dev"]["outputs"]["release_outcome"] = "failure"
                owner = self.owner(needs)
                case, _ = self.project(owner)
                result = case["configurations"][f"differential-release-{variant}"]
                self.assertEqual(result["status"], "failed")
                self.assertEqual(result["provenance"]["owner_outcome"]["stage"], stage)
                other = "o2" if variant == "baseline" else "baseline"
                self.assertEqual(case["configurations"][f"differential-release-{other}"]["status"], "unavailable")

    def test_shared_lifting_failure_is_not_copied_to_baseline_and_o2(self):
        import differential

        with mock.patch.object(differential, "lift", side_effect=differential.Unsupported("synthetic unsupported lifting")):
            self.assertEqual(self.fixture.run_config("release", lift=differential.lift), 1)
        owner = self.owner()
        case, _ = self.project(owner)
        facts = [row for row in case["owner_outcomes"] if row["stage"] == "lifting"]
        self.assertEqual(len(facts), 1)
        self.assertEqual((facts[0]["status"], facts[0]["scope"]), ("failed", "fixture-build"))
        self.assertNotIn("variant", facts[0])
        self.assertTrue(all(row["status"] == "unavailable" for row in case["configurations"].values()))

    def test_build_level_failure_retains_broader_attribution(self):
        needs = self.fixture.needs()
        needs["macos-dev"]["result"] = "failure"
        needs["macos-dev"]["outputs"]["release_outcome"] = "failure"
        case, _ = self.project(self.owner(needs))
        facts = [row for row in case["owner_outcomes"] if row["stage"] == "differential_release"]
        self.assertEqual(len(facts), 1)
        self.assertEqual((facts[0]["status"], facts[0]["scope"]), ("failed", "build"))
        self.assertNotIn("variant", facts[0])
        self.assertTrue(all(row["status"] == "unavailable" for row in case["configurations"].values()))

    def test_missing_reference_producer_is_unavailable_without_fabricated_failure(self):
        needs = self.fixture.needs()
        del needs["windows-fixtures"]
        case, metadata = self.project(self.owner(needs))
        self.assertTrue(all(row["status"] == "unavailable" for row in case["configurations"].values()))
        self.assertTrue(case["owner_outcomes"])
        self.assertTrue(all(row["status"] == "unavailable" for row in case["owner_outcomes"]))
        self.assertEqual(metadata["ordinary_owner"]["jobs"]["windows-fixtures"], "missing")

    def test_skipped_execution_imports_no_success_from_present_result_files(self):
        needs = self.fixture.needs()
        needs["macos-dev"]["outputs"]["release_outcome"] = "skipped"
        case, _ = self.project(self.owner(needs))
        self.assertTrue(all(row["status"] == "unavailable" for row in case["configurations"].values()))
        facts = [row for row in case["owner_outcomes"] if row["stage"] == "differential_release"]
        self.assertEqual(facts[0]["status"], "unavailable")

    def test_incompatible_producer_identity_suppresses_unattributable_execution(self):
        needs = self.fixture.needs()
        needs["macos-dev"]["outputs"]["evidence_run_id"] = "42-1-" + "c" * 40
        (self.fixture.output / "release/unit/enabled/baseline/stdout.bin").write_bytes(b"mismatch")
        case, metadata = self.project(self.owner(needs))
        self.assertTrue(any(row["status"] == "incompatible" for row in case["owner_outcomes"]))
        self.assertTrue(all(row["status"] == "unavailable" for row in case["configurations"].values()))
        self.assertTrue(any(row["stage"] == "producer_identity"
                            for row in metadata["ordinary_owner"]["qualification_outcomes"]))

    def test_reference_identity_contradiction_remains_incompatible(self):
        import differential

        path = self.fixture.references / "release/unit/enabled/result.json"
        record = differential.read_json(path)
        record["binary_sha256"] = "0" * 64
        differential.write_json(path, record)
        case, _ = self.project(self.owner())
        result = case["configurations"]["differential-release-wine"]
        self.assertEqual(result["status"], "incompatible")
        self.assertEqual(result["failure_scope"], "reference")
        self.assertEqual(case["configurations"]["differential-release-baseline"]["status"], "unavailable")

    def test_failed_overall_gate_imports_no_unrelated_passing_cases(self):
        needs = self.fixture.needs()
        needs["critical-section-windows"]["result"] = "failure"
        stages = json.loads(needs["critical-section-windows"]["outputs"]["stages"])
        stages["oracle"] = "failure"
        needs["critical-section-windows"]["outputs"]["stages"] = json.dumps(stages)
        owner = self.owner(needs)
        self.assertTrue(any(row["status"] == "passed" for row in owner["cases"]))
        case, metadata = self.project(owner)
        self.assertTrue(all(row["status"] == "unavailable" for row in case["configurations"].values()))
        fact = next(row for row in metadata["ordinary_owner"]["qualification_outcomes"]
                    if row.get("producer") == "critical-section-windows")
        self.assertEqual((fact["status"], fact["scope"]), ("failed", "producer"))

    def test_failure_with_no_variant_identity_remains_at_case_build_scope(self):
        report = synthetic_hosted_result()
        report["gate"] = "failed"
        report["cases"][0].update(status="failed", reason="synthetic comparison failure with no variant attribution")
        cases, _ = evidence.load_hosted_cases(report)
        case = cases["differential/arithmetic/flag_add"]
        self.assertEqual(len(case["owner_outcomes"]), 1)
        self.assertEqual(case["owner_outcomes"][0]["scope"], "fixture-build")
        self.assertEqual(case["owner_outcomes"][0]["status"], "failed")
        self.assertNotIn("variant", case["owner_outcomes"][0])
        self.assertTrue(all(row["status"] == "unavailable" for row in case["configurations"].values()))

    def test_failure_with_unknown_build_remains_in_owner_diagnostics(self):
        report = synthetic_hosted_result()
        report["gate"] = "failed"
        report["cases"][0].update(status="failed", config="unattributed", reason="synthetic failed comparison")
        cases, metadata = evidence.load_hosted_cases(report)
        case = cases["differential/arithmetic/flag_add"]
        self.assertFalse(case["owner_outcomes"])
        self.assertTrue(all(row["status"] == "unavailable" for row in case["configurations"].values()))
        self.assertEqual(metadata["ordinary_owner"]["case_outcomes"][0]["status"], "failed")
        self.assertEqual(metadata["ordinary_owner"]["case_outcomes"][0]["config"], "unattributed")

    def test_multi_observation_failure_keeps_the_complete_fixture_scope(self):
        report = synthetic_hosted_result()
        report["gate"] = "failed"
        row = next(row for row in report["cases"]
                   if row["fixture_id"] == "arithmetic/shift_dword" and row["config"] == "release")
        row.update(status="failed", qualification_outcomes=[dict(
            status="failed", scope="fixture-variant", stage="comparison", fixture_id=row["fixture_id"],
            config="release", variant="o2", reason="synthetic complete-stream mismatch")])
        cases, _ = evidence.load_hosted_cases(report)
        case = cases["differential/arithmetic/shift_dword"]
        self.assertEqual(case["observations"], ["shr-result32", "shr-flags-four"])
        failure = case["configurations"]["differential-release-o2"]
        self.assertEqual(failure["status"], "failed")
        self.assertEqual(failure["failure_scope"], "fixture-variant")
        self.assertIn("not individual projected effects", failure["observation_scope"])
        self.assertNotIn("observation", failure["provenance"]["owner_outcome"])


class IndependentCaptureAccountingTests(unittest.TestCase):
    """Synthetic owner results exercise the existing adapter, never execution."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.inputs = {"schema": "synthetic-adapter-test-only"}
        self.input_raw = (json.dumps(self.inputs, indent=2) + "\n").encode()
        (self.root / "input.json").write_bytes(self.input_raw)
        self.validation = mock.patch.object(evidence.pilot, "validate_input_provenance")
        self.owner = mock.patch.object(evidence.pilot, "validate_independent_receipt", return_value=True)
        self.contract = mock.patch.object(evidence, "validate_independent_contract", return_value="v3")
        self.applicability = mock.patch.object(evidence, "source_applicability", return_value={"status": "unchanged"})
        self.history = mock.patch.object(evidence, "History")
        self.validator = self.validation.start()
        self.reader = self.owner.start()
        self.resolve_contract = self.contract.start()
        self.assess = self.applicability.start()
        self.history.start().return_value.commit.return_value = "a" * 40
        for patch in (self.validation, self.owner, self.contract, self.applicability, self.history):
            self.addCleanup(patch.stop)

    def receipt(self, mode, control=None):
        backends = {"darwin": ("forge-baseline", "forge-o2", "unicorn"),
                    "windows-reference": ("native-windows-x64",),
                    "linux-reference": ("native-linux-x64",)}[mode]
        return dict(schema="synthetic-adapter-test-only", input_sha256=evidence.sha256(self.input_raw),
                    mode=mode, status="completed", testing_control=control,
                    source_revision="a" * 40, producer_sha256="b" * 64,
                    runs={backend: {name: dict(status="completed", case_sha256="c" * 64)
                                    for name in evidence.pilot.FUNCTIONS} for backend in backends})

    def project(self, *receipts):
        paths = []
        for index, receipt in enumerate(receipts):
            path = self.root / f"receipt-{index}.json"
            path.write_text(json.dumps(receipt))
            paths.append(path)
        return evidence.load_independent_cases(self.root, paths)

    def form(self, cases):
        import qualification as q
        report = q.evaluate(q.read_json(q.ASSOCIATIONS), cases, evidence.CONFIGURATIONS, q.read_json(q.BASELINE))
        return next(row for row in report["forms"] if row["id"] == "x86-64.mov.ah-dl.leaf")

    def test_fresh_capture_reuses_case_definition_without_loading_history(self):
        with mock.patch.object(evidence.pilot_evidence, "validate") as historical:
            cases, metadata = self.project(self.receipt("darwin"), self.receipt("windows-reference"))
        historical.assert_not_called()
        self.assertEqual(self.reader.call_count, 2)
        self.validator.assert_called_once_with(self.inputs, self.root)
        self.assertFalse(metadata["incomplete"])
        self.assertEqual(metadata["pilot"]["status"], "not-imported")
        actual = cases["cpu3a/cpuq_alias8"]["configurations"]["forge-baseline"]
        self.assertEqual(actual["status"], "passed")
        self.assertEqual(actual["provenance"]["validation_policy"], "synthetic-adapter-test-only owner validation")

    def test_owner_contract_version_is_preserved_without_upgrading_historical_evidence(self):
        for schema in ("forge.cpu3a-pilot.v2", "forge.cpu3a-pilot.v3"):
            with self.subTest(schema=schema):
                target = self.receipt("darwin")
                target["schema"] = schema
                self.resolve_contract.return_value = schema.rsplit(".", 1)[1]
                cases, metadata = self.project(target, self.receipt("windows-reference"))
                observed = cases["cpu3a/cpuq_alias8"]["configurations"]["forge-baseline"]
                self.assertEqual(observed["provenance"]["validation_policy"], schema + " owner validation")
                self.assertEqual(metadata["independent_captures"][0]["receipt_schema"], schema)
                self.assertEqual(metadata["independent_contract"], schema.rsplit(".", 1)[1])

    def test_unattempted_target_retains_actual_setup_failure_and_completed_reference(self):
        for status in ("unavailable", "incompatible", "failed", "timeout"):
            with self.subTest(setup=status):
                target = self.receipt("darwin")
                target["status"] = "failed"
                target["target_setup"] = {"status": status, "stage": "synthetic-setup-control"}
                for backend in ("forge-baseline", "forge-o2"):
                    for row in target["runs"][backend].values():
                        row.update(status="not-run", stage="target-setup", reason="Recorded native prerequisite did not complete.")
                self.reader.side_effect = lambda value, *args, **kwargs: value["mode"] != "darwin"
                cases, metadata = self.project(target, self.receipt("windows-reference"))
                observed = cases["cpu3a/cpuq_alias8"]["configurations"]
                for backend in ("forge-baseline", "forge-o2"):
                    self.assertEqual(observed[backend]["status"], "missing")
                    self.assertEqual(observed[backend]["execution_status"], "missing")
                    self.assertEqual(observed[backend]["provenance"]["target_setup"], target["target_setup"])
                for backend in ("unicorn", "native-windows-x64"):
                    self.assertEqual(observed[backend]["status"], "passed")
                    self.assertNotIn("target_setup", observed[backend]["provenance"])
                self.assertEqual(metadata["independent_captures"][0]["target_setup"], target["target_setup"])
                self.assertTrue(metadata["incomplete"])
                self.assertNotEqual(self.form(cases)["status"], "qualified")

    def test_failed_target_and_passing_reference_remain_distinct(self):
        target = self.receipt("darwin")
        target["runs"]["forge-baseline"]["cpuq_alias8"].update(status="failed", stage="codegen", failure="Original target failure")
        self.reader.return_value = False
        cases, metadata = self.project(target, self.receipt("windows-reference"))
        observed = cases["cpu3a/cpuq_alias8"]["configurations"]
        self.assertEqual(observed["forge-baseline"]["status"], "failed")
        self.assertEqual(observed["forge-o2"]["status"], "passed")
        self.assertEqual(observed["native-windows-x64"]["status"], "passed")
        self.assertEqual(self.form(cases)["status"], "failed")
        self.assertTrue(metadata["incomplete"])

    def test_unavailable_supplementary_linux_does_not_require_a_fifth_configuration(self):
        reference = self.receipt("linux-reference")
        reference["status"] = "failed"
        for row in reference["runs"]["native-linux-x64"].values():
            row.update(status="unavailable", reason="Synthetic unavailable supplementary observation")
        self.reader.side_effect = lambda value, *args, **kwargs: value["mode"] != "linux-reference"
        cases, metadata = self.project(self.receipt("darwin"), self.receipt("windows-reference"), reference)
        self.assertFalse(metadata["incomplete"])
        self.assertEqual(metadata["missing_independent_configurations"], [])
        observed = cases["cpu3a/cpuq_alias8"]["configurations"]
        self.assertEqual(observed["native-linux-x64"]["status"], "unavailable")
        self.assertNotEqual(self.form(cases)["status"], "failed")

    def test_supplementary_linux_mismatch_remains_a_failed_observation(self):
        reference = self.receipt("linux-reference")
        reference["status"] = "failed"
        reference["runs"]["native-linux-x64"]["cpuq_alias8"].update(
            status="semantic-mismatch", failure="Synthetic original Linux mismatch")
        self.reader.side_effect = lambda value, *args, **kwargs: value["mode"] != "linux-reference"
        cases, metadata = self.project(self.receipt("darwin"), self.receipt("windows-reference"), reference)
        self.assertTrue(metadata["incomplete"])
        self.assertEqual(metadata["missing_independent_configurations"], [])
        self.assertEqual(self.form(cases)["status"], "failed")

    def test_invalid_supplementary_linux_is_rejected_before_accounting(self):
        def validate(value, *args, **kwargs):
            if value["mode"] == "linux-reference":
                raise ValueError("Linux body identity is invalid")
            return True
        self.reader.side_effect = validate
        with self.assertRaisesRegex(ValueError, "Linux body identity is invalid"):
            self.project(self.receipt("darwin"), self.receipt("windows-reference"), self.receipt("linux-reference"))

    def test_reference_failure_cannot_erase_target_failure(self):
        target, reference = self.receipt("darwin"), self.receipt("windows-reference")
        target["runs"]["forge-baseline"]["cpuq_alias8"].update(status="failed", failure="Original target failure")
        reference["runs"]["native-windows-x64"]["cpuq_alias8"].update(status="timeout", failure="Original reference timeout")
        cases, _ = self.project(target, reference)
        observed = cases["cpu3a/cpuq_alias8"]["configurations"]
        self.assertEqual(observed["forge-baseline"]["reason"], "Original target failure")
        self.assertEqual(observed["native-windows-x64"]["reason"], "Original reference timeout")
        self.assertEqual(self.form(cases)["status"], "failed")

    def test_not_attempted_o2_is_not_fabricated_from_baseline_or_reference(self):
        target = self.receipt("darwin")
        target["runs"]["forge-baseline"]["cpuq_alias8"].update(status="failed", failure="Original target failure")
        target["runs"]["forge-o2"]["cpuq_alias8"].update(status="not-run", reason="Original prerequisite failure")
        cases, _ = self.project(target, self.receipt("windows-reference"))
        self.assertEqual(cases["cpu3a/cpuq_alias8"]["configurations"]["forge-o2"]["status"], "missing")

    def test_missing_reference_is_incomplete_and_never_uses_historical_success(self):
        cases, metadata = self.project(self.receipt("darwin"))
        self.assertEqual(metadata["missing_independent_configurations"], ["native-windows-x64"])
        self.assertTrue(metadata["incomplete"])
        self.assertEqual(cases["cpu3a/cpuq_alias8"]["configurations"]["native-windows-x64"]["status"], "missing")
        self.assertNotEqual(self.form(cases)["status"], "qualified")

    def test_control_completions_remain_raw_outcomes_without_positive_qualification(self):
        target = self.receipt("darwin", control="forge-baseline/cpuq_alias8/codegen")
        target["runs"]["forge-baseline"]["cpuq_alias8"].update(status="failed", failure="Deliberately injected target failure")
        cases, metadata = self.project(target, self.receipt("windows-reference"))
        observed = cases["cpu3a/cpuq_alias8"]["configurations"]
        self.assertEqual(observed["forge-baseline"]["status"], "failed")
        self.assertEqual(observed["forge-o2"]["execution_status"], "passed")
        self.assertEqual(observed["forge-o2"]["status"], "missing")
        self.assertEqual(observed["native-windows-x64"]["status"], "passed")
        self.assertTrue(metadata["incomplete"])

    def test_changed_sources_cannot_hide_failure_or_reuse_fresh_success(self):
        self.assess.return_value = {"status": "changed"}
        target = self.receipt("darwin")
        target["runs"]["forge-baseline"]["cpuq_alias8"].update(status="failed", failure="Original target failure")
        cases, metadata = self.project(target, self.receipt("windows-reference"))
        observed = cases["cpu3a/cpuq_alias8"]["configurations"]
        self.assertEqual(observed["forge-baseline"]["status"], "failed")
        self.assertEqual(observed["forge-o2"]["status"], "stale")
        self.assertTrue(metadata["incomplete"])

    def test_duplicate_configuration_cannot_select_a_convenient_attempt(self):
        with self.assertRaisesRegex(ValueError, "duplicate an execution configuration"):
            self.project(self.receipt("darwin"), self.receipt("darwin"))

    def test_invalid_input_never_loads_unrelated_reference(self):
        self.validator.side_effect = ValueError("Unvalidated guest provenance")
        with self.assertRaisesRegex(ValueError, "Unvalidated guest provenance"):
            self.project(self.receipt("windows-reference"))
        self.reader.assert_not_called()

    def test_inconsistent_owner_receipt_is_rejected_without_fallback(self):
        self.reader.side_effect = ValueError("Unbound execution command")
        with self.assertRaisesRegex(ValueError, "Unbound execution command"):
            self.project(self.receipt("darwin"))


class IndependentSetupOwnerIntegration(unittest.TestCase):
    """Real Unicorn/file failure, synthetic input preparation and Git repository.

    This crosses the actual owner/adapter boundary without mocking a validation
    verdict. It is a testing control, not a new Darwin or Windows capture.
    """

    def test_completed_reference_survives_actual_missing_producer_through_adapter(self):
        if sys.version_info < (3, 10):
            self.skipTest("The original pilot catalog requires Python 3.10 or newer")
        try:
            import unicorn
        except ImportError:
            self.skipTest("Pinned Unicorn is unavailable for the real reference control")
        self.assertEqual(unicorn.__version__, "2.1.4")
        from test_independent_reference import provenance_v3

        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary).resolve()
            repository, inputs, output = (directory / name for name in ("repository", "inputs", "capture"))
            repository.mkdir()
            inputs.mkdir()
            for name in evidence.pilot.INDEPENDENT_PRODUCERS:
                path = repository / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((evidence.pilot.ROOT / name).read_bytes())
            for name in (*evidence.pilot.SOURCE_SCOPE, *evidence.ADDITIONAL_APPLICABILITY_SCOPE):
                path = repository / name
                if path.exists():
                    continue
                if "." in path.name and not path.name.startswith("."):
                    path.write_text("Synthetic owner-integration source scope; never a build.\n")
                else:
                    path.mkdir(parents=True)
                    (path / "scope.txt").write_text("Synthetic source identity for this control.\n")

            def git(*arguments):
                return subprocess.check_output(
                    ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
                     "-c", "user.name=Owner integration control", "-c", "user.email=control@example.invalid", *arguments],
                    cwd=repository, stderr=subprocess.PIPE, text=True).strip()

            git("init", "--quiet")
            git("add", ".")
            git("commit", "--quiet", "-m", "Synthetic owner integration source snapshot")
            revision = git("rev-parse", "HEAD")
            working_changes = evidence.working_changes
            with mock.patch.object(evidence.pilot, "ROOT", repository), \
                    mock.patch.object(evidence.pilot, "BASELINE", revision), \
                    mock.patch.object(evidence, "ROOT", repository), \
                    mock.patch.object(evidence, "working_changes", side_effect=lambda paths: working_changes(paths, repository)):
                provenance = provenance_v3(inputs)
                provenance.update(evidence.pilot.independent_sources(revision))
                (inputs / "input.json").write_text(json.dumps(provenance, indent=2) + "\n")
                args = SimpleNamespace(mode="darwin", output=output, input_directory=inputs,
                                       forge=directory / "absent-native" / "forge", llvm_bin=directory / "absent-llvm",
                                       expected_revision=revision, allow_dirty=False, inject_failure=None)
                # Only the declared host is simulated. Unicorn runs and the
                # nonexistent producer read raises its actual OS exception.
                with mock.patch.object(evidence.pilot.platform, "system", return_value="Darwin"), \
                        mock.patch.object(evidence.pilot.platform, "machine", return_value="arm64"), \
                        contextlib.redirect_stdout(io.StringIO()):
                    self.assertFalse(evidence.pilot.independent_capture(args))
                path = output / "receipt.json"
                receipt = json.loads(path.read_bytes())
                self.assertNotIn("validation_failure", receipt)
                self.assertEqual(receipt["target_setup"]["stage"], "producer-read")
                self.assertEqual(receipt["target_setup"]["status"], "unavailable")
                self.assertEqual(receipt["commands"], [])
                self.assertEqual(sum(row["observations"] for row in receipt["runs"]["unicorn"].values()), 464)

                cases, metadata = evidence.load_independent_cases(inputs, [path], required_contract="v3")
                observed = cases["cpu3a/cpuq_alias8"]["configurations"]
                self.assertEqual(observed["unicorn"]["status"], "passed")
                self.assertEqual(observed["forge-baseline"]["status"], "missing")
                self.assertEqual(observed["forge-o2"]["status"], "missing")
                self.assertEqual(observed["forge-baseline"]["provenance"]["target_setup"], receipt["target_setup"])
                self.assertTrue(metadata["incomplete"])
                self.assertEqual(metadata["independent_contract"], "v3")
                self.assertEqual(metadata["required_independent_contract"], "v3")

                missing_operation = copy.deepcopy(receipt)
                del missing_operation["target_setup"]["steps"][0]["error"]
                invalid_reference = copy.deepcopy(receipt)
                invalid_reference["reference_identity"]["version"] = "incompatible-test-version"
                downstream = copy.deepcopy(receipt)
                case = next(case for case in evidence.pilot.catalog() if case["name"] == "cpuq_alias8")
                row = copy.deepcopy(downstream["runs"]["unicorn"][case["name"]])
                downstream["runs"]["forge-baseline"][case["name"]] = row
                downstream["commands"].append({
                    "label": "forge-baseline/cpuq_alias8/execute", "status": "completed", "exit_code": 0,
                    "argv": [str(output / "cpuq_alias8forge-baseline")], "stdin": evidence.pilot.stdin_for(case),
                    "stdout": row["stdout"], "stderr": row["stderr"], "elapsed_seconds": row["elapsed_seconds"]})
                for changed, diagnostic in ((missing_operation, "operation evidence"),
                                            (invalid_reference, "Unicorn version"),
                                            (downstream, "prerequisite boundary")):
                    with self.subTest(invariant=diagnostic):
                        path.write_text(json.dumps(changed, indent=2) + "\n")
                        with self.assertRaisesRegex(ValueError, diagnostic):
                            evidence.load_independent_cases(inputs, [path])


class IndependentContractAcceptanceTests(unittest.TestCase):
    """Actual retained owners with an explicitly synthetic applicability result.

    Historical Git availability is outside this hermetic acceptance-policy
    control. Record, producer-contract and payload validation remain real.
    An unchanged source comparison cannot replace a required current contract.
    """

    @classmethod
    def setUpClass(cls):
        from test_independent_history import RUN415_DIGESTS

        cls.temporary = tempfile.TemporaryDirectory(prefix="forge-contract-acceptance-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        for stem in ("inputs", "target", "windows"):
            name = f"cpu3c-run415-{stem}-a1.zip"
            raw = (evidence.RESEARCH / "evidence" / name).read_bytes()
            if evidence.sha256(raw) != RUN415_DIGESTS[name]:
                raise AssertionError("original retained archive changed: " + name)
            with ZipFile(io.BytesIO(raw)) as archive:
                archive.extractall(cls.root / stem)
        cls.inputs = cls.root / "inputs"
        cls.receipts = [cls.root / "target/ordinary/receipt.json", cls.root / "windows/receipt.json"]
        cls.provenance = evidence.read_json(cls.inputs / "input.json")

    @contextlib.contextmanager
    def historical_scope(self):
        # The retained-record owner still executes. Only Git/source-currentness
        # routing is synthetic, so the stronger acceptance requirement must
        # reject even when source applicability would otherwise be unchanged.
        validate = evidence.pilot.validate_input_provenance
        with mock.patch.object(evidence.pilot, "validate_input_provenance",
                               side_effect=lambda value, directory: validate(value, directory, check_sources=False)), \
                mock.patch.object(evidence, "source_applicability", return_value={"status": "unchanged"}), \
                mock.patch.object(evidence, "History") as history:
            history.return_value.commit.return_value = self.provenance["source_revision"]
            yield

    def test_retained_v2_remains_readable_without_a_fresh_contract_requirement(self):
        with self.historical_scope():
            cases, metadata = evidence.load_independent_cases(self.inputs, self.receipts,
                                                              target=self.provenance["source_revision"])
        self.assertEqual(metadata["independent_contract"], "v2")
        self.assertIsNone(metadata["required_independent_contract"])
        self.assertFalse(metadata["incomplete"])
        for backend in ("forge-baseline", "forge-o2", "unicorn", "native-windows-x64"):
            observed = cases["cpu3a/cpuq_alias8"]["configurations"][backend]
            self.assertEqual(observed["status"], "passed")
            self.assertEqual(observed["provenance"]["producer_contract"], "v2")

    def test_current_contract_rejects_genuine_v2_even_with_unchanged_sources(self):
        with self.historical_scope(), self.assertRaisesRegex(ValueError, "contract.*v3|v3.*contract"):
            evidence.load_independent_cases(self.inputs, self.receipts,
                                            target=self.provenance["source_revision"], required_contract="v3")

    def invoke(self, *options):
        import qualification

        output = io.StringIO()
        argv = ["qualification.py", "--format", "json", "--independent-inputs", str(self.inputs)]
        for receipt in self.receipts:
            argv.extend(("--independent-receipt", str(receipt)))
        argv.extend(options)
        with self.historical_scope(), mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
            status = qualification.main()
        return status, json.loads(output.getvalue())

    def test_hosted_cli_requires_current_contract_before_qualification(self):
        status, report = self.invoke("--require-independent-contract", "v3")
        self.assertEqual(status, 1)
        self.assertEqual(report["forms"], [])
        self.assertRegex(" ".join(report["validation_failures"]), "contract.*v3|v3.*contract")

    def test_unknown_producer_contract_is_explicitly_incomplete(self):
        original = (self.inputs / "input.json").read_bytes()
        changed = copy.deepcopy(self.provenance)
        changed["source_files"]["docs/research/guest-instruction-qualification/pilot.py"] = "f" * 64
        changed["producer_sha256"] = evidence.sha256(evidence.pilot.canonical(changed["source_files"]))
        try:
            (self.inputs / "input.json").write_text(json.dumps(changed, indent=2) + "\n")
            status, report = self.invoke("--require-independent-contract", "v3")
        finally:
            (self.inputs / "input.json").write_bytes(original)
        self.assertEqual(status, 2)
        self.assertEqual(report["forms"], [])
        self.assertTrue(report["evidence"]["incomplete"])
        self.assertIn("producer contract", report["evidence"]["reason"])

    def test_required_contract_cannot_be_ignored_without_input_evidence(self):
        import qualification

        output = io.StringIO()
        with mock.patch.object(sys, "argv", ["qualification.py", "--format", "json", "--structural-only",
                                             "--require-independent-contract", "v3"]), contextlib.redirect_stdout(output):
            self.assertEqual(qualification.main(), 1)
        self.assertIn("needs independent input evidence", json.loads(output.getvalue())["validation_failures"][0])

    def test_hosted_nominal_and_control_paths_require_v3_and_preserve_named_claims(self):
        workflow = (evidence.ROOT / ".github/workflows/ci.yml").read_text()
        self.assertEqual(workflow.count("--require-independent-contract v3"), 2)
        self.assertEqual(workflow.count("--require-control --require-contract v3"), 2)
        self.assertEqual(re.findall(r"--require-qualified ([^\s]+)", workflow), [
            "x86-64.and.m32-imm32", "x86-64.cmp.m32-r32", "x86-64.cmp.m32-imm32",
            "x86-64.cmp.m64-imm32", "x86-64.or.r32-m32",
            "x86-64.imul.r32-r32-imm32",
            "x86-64.observation.differential-flag-add",
            "x86-64.observation.differential-shift-dword",
            "x86-64.observation.differential-observe-add-byte",
            "x86-64.observation.differential-observe-mov-ah",
            "x86-64.observation.differential-observe-mov-ax",
            "x86-64.observation.differential-observe-mov-eax",
            "x86-64.observation.differential-observe-shr-dword",
            "x86-64.sequence.differential-sequence-alias",
            "x86-64.sequence.differential-sequence-carry-borrow",
            "x86-64.sequence.differential-sequence-flag-preserve",
            "x86-64.sequence.differential-sequence-shift",
            "x86-64.sequence.differential-sequence-join",
            "x86-64.sequence.differential-sequence-stack",
            "x86-64.observation.managed-scalar-faults",
            "x86-64.observation.managed-exact-width",
            "x86-64.sequence.managed-prior-store",
            "x86-64.observation.managed-rep-progress",
            "x86-64.observation.managed-crossing-rejection",
        ])
        steps = re.findall(r"^      - .*?(?=^      - |^  \S|\Z)", workflow, re.MULTILINE | re.DOTALL)

        def step(identifier):
            matches = [block for block in steps if f"\n        id: {identifier}\n" in block]
            self.assertEqual(len(matches), 1)
            return matches[0]

        diagnostics = [block for block in steps if "name: cpu3c-preparation-diagnostics-" in block]
        self.assertEqual(len(diagnostics), 1)
        diagnostic = diagnostics[0]
        self.assertIn("if: ${{ !cancelled() && steps.cpu3c_prepare.outcome == 'failure' }}\n", diagnostic)
        self.assertIn("uses: actions/upload-artifact@v4\n", diagnostic)
        self.assertIn("path: ${{ runner.temp }}/cpu3c-inputs/receipt.json\n", diagnostic)
        self.assertNotRegex(diagnostic, r"(?m)^      (?:- |  )id:")
        self.assertEqual(workflow.count("cpu3c-preparation-diagnostics-"), 1)
        self.assertLess(workflow.index(step("cpu3c_prepare")), workflow.index(diagnostic))
        self.assertLess(workflow.index(diagnostic), workflow.index(step("cpu3c_inputs_upload")))
        self.assertNotIn("continue-on-error:", step("cpu3c_prepare"))
        for identifier in ("cpu3c_inputs_upload", "cpu3c_target", "cpu3c_control", "cpu3c_target_upload"):
            with self.subTest(step=identifier):
                self.assertIn("if: ${{ !cancelled() && steps.cpu3c_prepare.outcome == 'success' }}\n", step(identifier))
        self.assertIn("cpu3c_inputs_artifact_id: ${{ steps.cpu3c_inputs_upload.outputs.artifact-id }}\n", workflow)
        self.assertIn("if: ${{ !cancelled() && needs.macos-dev.outputs.cpu3c_inputs_artifact_id != '' }}\n",
                      step("cpu3c_inputs"))
        self.assertIn("artifact-ids: ${{ needs.macos-dev.outputs.cpu3c_inputs_artifact_id }}\n", step("cpu3c_inputs"))
        for identifier in ("cpu3c_reference", "cpu3c_reference_upload"):
            with self.subTest(step=identifier):
                self.assertIn("if: ${{ !cancelled() && steps.cpu3c_inputs.outcome == 'success' }}\n", step(identifier))


if __name__ == "__main__":
    unittest.main()
