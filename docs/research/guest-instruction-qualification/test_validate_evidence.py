"""Regression tests for the CPU.3a.1 evidence policy, without native execution.

The structure/control tests are hermetic and read the unchanged retained JSON.
The ledger/history tests additionally need the recorded Git objects; missing
history is an explicit skip in that group and an error in the validator itself.
"""

import copy
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

from pilot import FUNCTIONS, canonical, sha256
from evidence_revisions import MissingEvidence, MissingHistory
from execution_evidence import validate_execution
from supplemental_controls import (OBSERVATION_CONTROLS, UNICORN_EXECUTION_CONTROLS, command, incompatible_llvm,
                                   incompatible_platform, incompatible_unicorn,
                                   reference_digest, run_controls, summarize_controls)

SPEC = importlib.util.spec_from_file_location("cpu3a_evidence_under_test", HERE / "validate_evidence.py")
evidence = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(evidence)

ORIGINAL_DIGESTS = {
    "linux-reference.json": "7c0eb90c29862d56d38db180316e0ffd3fd01b32bd85860761b0d98fb0f0d899",
    "darwin-dll-rejected.json": "338d381ff94687bae585fdfff39dfcdc3e3d32bbe1bd7c195b4183a54fca1194",
    "windows-prerequisite-rejected.json": "653a9469b0724ed0e11af5a38f676325beb57716b525fe121dde6d9784ab85d8",
    "linux-exe-producer.json": "b6c3abcbb74a2dce4e4ad6815d9b2cca15f54d0774071fb6fe783b8792818b29",
    "darwin-exe.json": "393b5b0eed8135426eed429d43b360cc03ecab85a444c44d1f9ea263188e79f3",
    "windows-dll.json": "0218b9c979e2ea345765a9d63bd4851e135692d8eae5334ff9aeb135db482eed",
}
RECEIPTS = {name: json.loads((HERE / "evidence" / name).read_bytes()) for name in ORIGINAL_DIGESTS}
SELECTED = ("linux-exe-producer.json", "darwin-exe.json", "windows-dll.json")


def validate_structure(receipt):
    return evidence.validate_completed_receipt(receipt, check_sources=False)


def unavailable_unicorn():
    receipt = copy.deepcopy(RECEIPTS["darwin-exe.json"])
    receipt["runs"]["unicorn"] = {"status": "unavailable", "reason": "optional Unicorn package missing"}
    reference = receipt["reference_identity"]
    reference["version"] = None
    del reference["unicorn_core_version"]
    del reference["unicorn_cpu_model_policy"]
    reference_digest(receipt)
    return receipt


class RetainedStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.control_records = []
        for name in SELECTED:
            cls.control_records.extend({"capture": name, **record} for record in
                                       run_controls(RECEIPTS[name], validator=validate_structure))

    def test_original_receipt_bytes_are_preserved(self):
        for name, expected in ORIGINAL_DIGESTS.items():
            with self.subTest(receipt=name):
                self.assertEqual(sha256((HERE / "evidence" / name).read_bytes()), expected)

    def test_all_genuine_completed_receipts_are_accepted(self):
        for name, receipt in RECEIPTS.items():
            if receipt["status"] == "completed":
                with self.subTest(receipt=name):
                    report = validate_structure(receipt)
                    self.assertEqual(report["policy"], "forge.cpu3a-validation.v2")
                    self.assertEqual(report["applicability"]["status"], "applicable")
                    self.assertEqual(report["execution_evidence"]["status"], "validated")

    def test_historical_failures_are_never_successful_observations(self):
        failures = [receipt for receipt in RECEIPTS.values() if receipt["status"] == "failed"]
        self.assertEqual(len(failures), 2)
        for receipt in failures:
            with self.subTest(mode=receipt["mode"]):
                with self.assertRaisesRegex(ValueError, "capture did not complete"):
                    validate_structure(receipt)
                rows = evidence.backend_summary(receipt)
                self.assertTrue(all(row["status"] == "not-run" for row in rows.values()))
                self.assertEqual(sum(row["observations"] for row in rows.values()), 0)
                self.assertTrue(receipt["failure"])

    def test_each_backend_independently_rejects_every_observation_control(self):
        by_backend = {}
        for row in self.control_records:
            if row["name"] in OBSERVATION_CONTROLS:
                by_backend.setdefault(row["backend"], []).append(row)
        self.assertEqual(set(by_backend), {"forge-baseline", "forge-o2", "unicorn",
                                         "native-windows-x64", "native-linux-x64"})
        for backend, rows in by_backend.items():
            with self.subTest(backend=backend):
                self.assertEqual({row["name"] for row in rows}, set(OBSERVATION_CONTROLS))
                self.assertEqual(len(rows), len(OBSERVATION_CONTROLS))
                self.assertTrue(all(row["status"] == "rejected" for row in rows), rows)

    def test_all_execution_and_applicability_controls_fail_for_intended_reason(self):
        for row in self.control_records:
            with self.subTest(capture=row["capture"], backend=row.get("backend"), control=row["name"]):
                if row["status"] == "non-applicable":
                    self.assertEqual(row["backend"], "native-windows-x64")
                    self.assertIn("no executable is built", row["reason"])
                else:
                    self.assertEqual(row["status"], "rejected", row)
                    self.assertIn(row["expected_reason"], row["reason"])

    def test_control_accounting_is_separate_from_instruction_observations(self):
        summary = summarize_controls(self.control_records)
        self.assertEqual(summary, {
            "unique_control_types": 34, "backend_control_executions": 87,
            "capture_control_executions": 20, "rejected_mutations": 107,
            "unexpectedly_accepted_mutations": 0, "unexpected_rejections": 0,
            "unavailable_controls": 0, "non_applicable_controls": 3,
            "additional_semantic_observations": 0,
        })

    def test_controls_leave_original_fields_and_results_unchanged(self):
        for name in SELECTED:
            receipt = copy.deepcopy(RECEIPTS[name])
            before = copy.deepcopy(receipt)
            run_controls(receipt, validator=validate_structure)
            with self.subTest(receipt=name):
                self.assertEqual(receipt, before)
                self.assertEqual(len(receipt["negative_controls"]), 10)

    def test_wrong_reason_and_accepted_controls_are_not_counted_as_rejections(self):
        accepted = run_controls(RECEIPTS["linux-exe-producer.json"], validator=lambda value: None)
        summary = summarize_controls(accepted)
        self.assertEqual(summary["rejected_mutations"], 0)
        self.assertGreater(summary["unexpectedly_accepted_mutations"], 0)
        calls = 0

        def wrong_reason(value):
            nonlocal calls
            calls += 1
            if calls > 1:
                raise ValueError("unrelated validation failure")

        rows = run_controls(RECEIPTS["linux-exe-producer.json"], validator=wrong_reason)
        summary = summarize_controls(rows)
        self.assertEqual(summary["rejected_mutations"], 0)
        self.assertEqual(summary["unexpected_rejections"], len(rows))

    def test_identical_artifact_hashes_do_not_substitute_configuration_identity(self):
        receipt = copy.deepcopy(RECEIPTS["darwin-exe.json"])
        artifacts = receipt["artifact_sha256"]
        for name in FUNCTIONS:
            for baseline, optimized in ((name + ".ll", name + ".o2.ll"),
                                        (name + "forge-baseline.o", name + "forge-o2.o"),
                                        (name + "forge-baseline", name + "forge-o2")):
                artifacts[optimized] = artifacts[baseline]
        validate_structure(receipt)
        command(receipt, "forge-o2/cpuq_add8")["argv"] = copy.deepcopy(
            command(receipt, "forge-baseline/cpuq_add8")["argv"])
        with self.assertRaisesRegex(ValueError, "execution-binding: command arguments differ: forge-o2/cpuq_add8"):
            validate_structure(receipt)

    def test_o2_cannot_consume_baseline_ir(self):
        receipt = copy.deepcopy(RECEIPTS["darwin-exe.json"])
        codegen = command(receipt, "codegen/forge-o2/cpuq_add8")
        codegen["argv"] = [arg.replace("cpuq_add8.o2.ll", "cpuq_add8.ll") for arg in codegen["argv"]]
        with self.assertRaisesRegex(ValueError, "command arguments differ: codegen/forge-o2/cpuq_add8"):
            validate_structure(receipt)

    def test_build_must_precede_execution(self):
        receipt = copy.deepcopy(RECEIPTS["linux-exe-producer.json"])
        rows = receipt["commands"]
        left = rows.index(command(receipt, "link-reference/cpuq_add8"))
        right = rows.index(command(receipt, "native-linux-x64/cpuq_add8"))
        rows[left], rows[right] = rows[right], rows[left]
        with self.assertRaisesRegex(ValueError, "unexpected command or stage order"):
            validate_structure(receipt)

    def test_execution_timeout_cannot_be_hidden_by_a_successful_observation(self):
        receipt = copy.deepcopy(RECEIPTS["linux-exe-producer.json"])
        command(receipt, "native-linux-x64/cpuq_add8")["elapsed_seconds"] = 46
        with self.assertRaisesRegex(ValueError, "execution limit exceeded"):
            validate_structure(receipt)

    def test_total_duration_cannot_contradict_completed_execution(self):
        receipt = copy.deepcopy(RECEIPTS["linux-exe-producer.json"])
        receipt["elapsed_seconds"] = 0
        with self.assertRaisesRegex(ValueError, "execution-binding: command duration exceeds capture"):
            validate_structure(receipt)

    def test_required_ir_object_and_executable_identities_are_checked(self):
        for artifact in ("cpuq_add8.ll", "cpuq_add8.o2.ll", "cpuq_add8forge-baseline.o",
                         "cpuq_add8forge-o2.o", "cpuq_add8forge-baseline", "cpuq_add8forge-o2"):
            receipt = copy.deepcopy(RECEIPTS["darwin-exe.json"])
            del receipt["artifact_sha256"][artifact]
            with self.subTest(artifact=artifact), self.assertRaisesRegex(
                    ValueError, "missing or invalid artifact identity"):
                validate_structure(receipt)

    def test_digest_consistent_incompatible_toolchains_are_rejected_as_inapplicable(self):
        for mutation, reason in ((incompatible_unicorn, "Unicorn version requires 2.1.4"),
                                 (incompatible_llvm, "LLVM version requires 23.1.5"),
                                 (incompatible_platform, "native platform differs")):
            receipt = copy.deepcopy(RECEIPTS["darwin-exe.json"])
            mutation(receipt)
            self.assertEqual(receipt["reference_identity_sha256"], sha256(canonical(receipt["reference_identity"])))
            self.assertEqual(receipt["forge_producer_sha256"],
                             sha256((json.dumps(receipt["forge_producer"], indent=2) + "\n").encode()))
            with self.subTest(mutation=mutation.__name__), self.assertRaisesRegex(ValueError, "applicability: " + reason):
                validate_structure(receipt)

    def test_descriptive_environment_variation_does_not_require_identical_cpu_or_os(self):
        for name in SELECTED:
            receipt = copy.deepcopy(RECEIPTS[name])
            receipt["host"].update(release="alternative release", version="alternative build", processor="another CPU")
            receipt["reference_identity"]["host"] = copy.deepcopy(receipt["host"])
            if receipt["mode"] == "windows-reference":
                receipt["reference_identity"]["version"][:2] = [receipt["host"]["release"], receipt["host"]["version"]]
            if receipt["mode"] == "linux-reference":
                receipt["reference_identity"]["cpuinfo"] = "vendor_id: another vendor\nmicrocode: another revision"
            reference_digest(receipt)
            with self.subTest(receipt=name):
                validate_structure(receipt)

    def test_unavailable_unicorn_is_readable_but_explicitly_incomplete(self):
        receipt = unavailable_unicorn()
        report = validate_structure(receipt)
        self.assertEqual(report["applicability"]["status"], "unavailable-reference")
        self.assertEqual(report["execution_evidence"]["status"], "incomplete")
        summary = evidence.backend_summary(receipt)["unicorn"]
        self.assertEqual((summary["status"], summary["observations"]), ("unavailable", 0))
        controls = run_controls(receipt, validator=validate_structure)
        summary = summarize_controls(controls)
        self.assertEqual(summary["unavailable_controls"], len(OBSERVATION_CONTROLS) + len(UNICORN_EXECUTION_CONTROLS) + 2)
        self.assertEqual(summary["unexpected_rejections"], 0)
        self.assertEqual(summary["unexpectedly_accepted_mutations"], 0)

    def test_contradictory_unavailable_reference_is_rejected(self):
        receipt = copy.deepcopy(RECEIPTS["darwin-exe.json"])
        receipt["runs"]["unicorn"] = {"status": "unavailable", "reason": "missing dependency"}
        with self.assertRaisesRegex(ValueError, "unavailable Unicorn has contradictory execution identity"):
            validate_structure(receipt)

    def test_missing_history_is_an_error_without_fallback(self):
        history = mock.Mock()
        history.commit.side_effect = MissingHistory("recorded producer unavailable")
        with self.assertRaisesRegex(MissingEvidence, "recorded producer unavailable"):
            evidence.validate_historical_contract(RECEIPTS["darwin-exe.json"], history)
        history.read.assert_not_called()

    def test_missing_historical_dependency_is_an_error_without_current_source_substitution(self):
        history = mock.Mock()
        receipt = RECEIPTS["darwin-exe.json"]
        history.commit.return_value = receipt["source_revision"]
        history.object_id.return_value = None
        with self.assertRaisesRegex(MissingEvidence, "missing historical dependency"):
            evidence.validate_historical_contract(receipt, history)
        history.read.assert_not_called()
        with self.assertRaisesRegex(MissingEvidence, "missing original pilot assembly"):
            validate_execution(receipt)
        with self.assertRaisesRegex(ValueError, "assembly source identity differs"):
            validate_execution(receipt, assembly_source=b"unrelated replacement assembly\n")

    def test_missing_ledger_cannot_succeed(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(MissingEvidence, "missing capture ledger"):
                evidence.validate(Path(temporary) / "absent.json")


class LedgerHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.report = evidence.validate(HERE / "captures.json")
        except MissingEvidence as error:
            raise unittest.SkipTest(f"CPU.3a historical dependencies unavailable: {error}") from error

    def test_selected_cohort_accounting_is_unchanged(self):
        selection = self.report["selected_comparison"]
        self.assertEqual(selection["captures"], ["linux-exe-producer", "darwin-exe", "windows-dll"])
        self.assertEqual(selection["source_revision"], "9e6d5b325b09b059ccfb9f59c25bf6e1d9699107")
        self.assertEqual(len(selection["backends"]), 5)
        self.assertEqual(selection["scalar_observations"], 2320)
        self.assertTrue(all(row["observations"] == 464 and row["probes"] == 7 and row["status"] == "completed"
                            for row in selection["backends"].values()))

    def test_all_six_original_receipts_and_both_failures_remain_in_ledger(self):
        self.assertEqual(len(self.report["captures"]), 6)
        failures = [row for row in self.report["captures"] if row["status"] == "failed"]
        self.assertEqual({row["id"] for row in failures}, {"darwin-dll-rejected", "windows-prerequisite-rejected"})
        self.assertTrue(all(sum(item["observations"] for item in row["backends"].values()) == 0 for row in failures))
        self.assertTrue(all(row["historical_validation"]["status"] == "failed-capture-retained" for row in failures))

    def test_original_producer_contracts_and_controls_are_replayed_separately(self):
        completed = [row for row in self.report["captures"] if row["status"] == "completed"]
        self.assertEqual(len(completed), 4)
        for row in completed:
            with self.subTest(capture=row["id"]):
                original = row["historical_validation"]
                self.assertEqual(original["policy"], "forge.cpu3a-pilot.v1")
                self.assertEqual(original["status"], "validated")
                self.assertEqual(original["source_revision"], row["source_revision"])
                self.assertEqual(original["control_executions"], 10)
                self.assertEqual(original["rejected_mutations"], 10)
        supplemental = self.report["supplemental_negative_controls"]
        self.assertEqual(supplemental["selected_comparison"]["rejected_mutations"], 107)
        self.assertEqual(supplemental["all_completed_captures"]["rejected_mutations"], 131)
        self.assertEqual(supplemental["new_instruction_observations"], 0)

    def test_selection_rejects_duplicates_failed_missing_and_historical_producers(self):
        for selected, reason in (
                (["linux-exe-producer", "darwin-exe", "darwin-exe"], "three distinct captures"),
                (["linux-exe-producer", "darwin-dll-rejected", "windows-dll"], "missing or failed capture"),
                (["linux-exe-producer", "darwin-exe", "absent"], "missing or failed capture"),
                (["linux-reference", "darwin-exe", "windows-dll"], "inputs or producers differ")):
            with self.subTest(selected=selected), tempfile.TemporaryDirectory() as temporary:
                target = Path(temporary)
                shutil.copytree(HERE / "evidence", target / "evidence")
                ledger = json.loads((HERE / "captures.json").read_bytes())
                ledger["selected_comparison_captures"] = selected
                path = target / "captures.json"
                path.write_text(json.dumps(ledger))
                with self.assertRaisesRegex(ValueError, reason):
                    evidence.validate(path)

    def test_missing_retained_receipt_is_unavailable_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary)
            shutil.copy2(HERE / "captures.json", target / "captures.json")
            with self.assertRaisesRegex(MissingEvidence, "missing retained receipt"):
                evidence.validate(target / "captures.json")

    def test_selected_cohort_cannot_include_unavailable_unicorn(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary)
            shutil.copytree(HERE / "evidence", target / "evidence")
            ledger = json.loads((HERE / "captures.json").read_bytes())
            darwin = unavailable_unicorn()
            darwin_raw = (json.dumps(darwin, indent=2) + "\n").encode()
            darwin_digest = sha256(darwin_raw)
            (target / "evidence/darwin-exe.json").write_bytes(darwin_raw)
            windows = copy.deepcopy(RECEIPTS["windows-dll.json"])
            windows["forge_receipt_sha256"] = darwin_digest
            windows_raw = (json.dumps(windows, indent=2) + "\n").encode()
            (target / "evidence/windows-dll.json").write_bytes(windows_raw)
            for entry in ledger["captures"]:
                if entry["id"] == "darwin-exe":
                    entry["sha256"] = darwin_digest
                elif entry["id"] == "windows-dll":
                    entry["sha256"] = sha256(windows_raw)
            path = target / "captures.json"
            path.write_text(json.dumps(ledger))
            with self.assertRaisesRegex(ValueError, "selected comparison contains unavailable execution"):
                evidence.validate(path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
