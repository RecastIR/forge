"""Mutation controls over an actual CPU.3f capture, invoked explicitly locally.

These modified records are test-only. They are never written into the retained
original capture or the qualification registry.
"""

import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import campaign
import campaign_evidence as evidence


CAPTURE = None
if "--capture" in sys.argv:
    at = sys.argv.index("--capture")
    CAPTURE = Path(sys.argv[at + 1]).resolve()
    del sys.argv[at:at + 2]


@unittest.skipUnless(CAPTURE is not None, "requires an actual --capture directory; test-only mutations are not semantic evidence")
class RetainedCampaign(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "capture"
        shutil.copytree(CAPTURE, self.root)
        self.report = json.loads((self.root / "report.json").read_bytes())

    def validate(self):
        (self.root / "report.json").write_bytes(campaign.canonical(self.report) + b"\n")
        # Each test mutates captured data, not historical committed source. The
        # separate public reader checks source applicability on the final run.
        return evidence.validate(self.root, check_sources=False)

    def test_original_capture_replays_with_native_requirements_incomplete(self):
        result = self.validate()
        self.assertTrue(result["supplemental_complete"])
        self.assertEqual(result["native_qualification"], "incomplete")

    def test_missing_each_required_or_supplemental_configuration_rejects(self):
        for name in ("unicorn", "forge-macos-baseline", "forge-macos-o2", "forge-linux-baseline", "forge-linux-o2"):
            with self.subTest(configuration=name):
                original = copy.deepcopy(self.report)
                self.report["cases"][0]["executions"].pop(name)
                with self.assertRaisesRegex(ValueError, "missing reference or target"):
                    self.validate()
                self.report = original

    def test_missing_observation_rejects(self):
        self.report["cases"][0]["executions"]["unicorn"]["rows"].pop()
        with self.assertRaisesRegex(ValueError, "incomplete observation matrix"):
            self.validate()

    def test_reordered_observation_rejects(self):
        self.report["cases"][0]["executions"]["forge-linux-baseline"]["rows"].reverse()
        with self.assertRaisesRegex(ValueError, "reordered|substituted"):
            self.validate()

    def test_wrong_batch_input_rejects_even_with_matching_counts(self):
        self.report["cases"][0]["executions"]["forge-linux-o2"]["batches"][0]["stdin"] = "0 0\n"
        with self.assertRaisesRegex(ValueError, "batch input stream"):
            self.validate()

    def test_passing_summary_cannot_hide_real_scalar_disagreement(self):
        self.report["cases"][0]["executions"]["unicorn"]["rows"][0]["actual"] ^= 1
        with self.assertRaisesRegex(ValueError, "summary"):
            self.validate()

    def test_unavailable_reference_cannot_become_an_agreement(self):
        actual = self.report["cases"][0]["executions"]["unicorn"]["rows"][0]
        actual.clear()
        actual.update(index=0, input=self.report["definitions"][0]["inputs"][0], status="unavailable")
        with self.assertRaisesRegex(ValueError, "summary"):
            self.validate()

    def test_changed_artifact_rejects(self):
        selected = self.report["cases"][0]["variants"]["O2"]["ir"]
        path = self.root / selected["path"]
        path.write_bytes(path.read_bytes() + b"\n; changed evidence\n")
        with self.assertRaisesRegex(ValueError, "changed evidence artifact"):
            self.validate()

    def test_rehashed_genuine_baseline_for_o2_substitution_rejects_at_stage_binding(self):
        case = self.report["cases"][0]
        old = copy.deepcopy(case["variants"]["O2"]["ir"])
        baseline = case["variants"]["baseline"]["ir"]
        path = self.root / old["path"]
        path.write_bytes((self.root / baseline["path"]).read_bytes())
        new = {"path": old["path"], "sha256": campaign.file_digest(path), "bytes": path.stat().st_size}
        case["variants"]["O2"]["ir"] = new
        self.report["artifacts"][old["path"]] = new
        with self.assertRaisesRegex(ValueError, "stage/artifact content binding"):
            self.validate()

    def test_rehashed_genuine_reference_bridge_substitution_rejects(self):
        first = self.report["cases"][0]["executions"]["native-linux-x64"]["bridge"]
        other = self.report["cases"][1]["executions"]["native-linux-x64"]["bridge"]
        path = self.root / first["path"]
        path.write_bytes((self.root / other["path"]).read_bytes())
        first.update(sha256=campaign.file_digest(path), bytes=path.stat().st_size)
        self.report["artifacts"][first["path"]] = dict(first)
        with self.assertRaisesRegex(ValueError, "stage/artifact content binding"):
            self.validate()

    def test_optimizer_pipeline_change_rejects(self):
        tag = self.report["cases"][0]["name"]
        for group, key in (("commands", "label"), ("stage_receipts", "stage")):
            row = next(row for row in self.report[group] if row[key] == "optimize/" + tag)
            row["argv"][2] = "-passes=verify"
        with self.assertRaisesRegex(ValueError, "O2 pipeline"):
            self.validate()

    def test_optimizer_tool_change_in_both_receipt_views_rejects(self):
        tag = self.report["cases"][0]["name"]
        for group, key in (("commands", "label"), ("stage_receipts", "stage")):
            row = next(row for row in self.report[group] if row[key] == "optimize/" + tag)
            row["argv"][0] = "/different/opt"
        with self.assertRaisesRegex(ValueError, "stage tool identity"):
            self.validate()

    def test_macos_label_cannot_promote_supplemental_execution(self):
        case = self.report["cases"][0]
        case["executions"]["forge-macos-baseline"] = copy.deepcopy(case["executions"]["forge-linux-baseline"])
        with self.assertRaisesRegex(ValueError, "cannot populate native"):
            self.validate()

    def test_missing_source_scope_cannot_hide_changed_dependency(self):
        self.report["sources"].pop("tests/integration/unicorn_reference.py")
        with self.assertRaisesRegex(ValueError, "source scope"):
            self.validate()

    def test_executable_changed_after_link_is_rejected(self):
        self.report["cases"][0]["executions"]["forge-linux-baseline"]["batches"][0]["executable_after"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "executable content binding"):
            self.validate()

    def test_missing_producer_record_rejects(self):
        self.report.pop("producer_build")
        with self.assertRaisesRegex(ValueError, "production build provenance"):
            self.validate()

    def test_reference_cannot_borrow_matching_forge_executable(self):
        actual = self.report["cases"][0]["executions"]
        ref = actual["native-linux-x64"]
        target = actual["forge-linux-baseline"]
        ref["executable"] = copy.deepcopy(target["executable"])
        for row in ref["batches"]:
            source = target["batches"][0]
            for key in ("executable", "executable_before", "executable_after"):
                row[key] = source[key]
        with self.assertRaisesRegex(ValueError, "stage output binding"):
            self.validate()

    def test_variant_cannot_borrow_the_other_darwin_object(self):
        variants = self.report["cases"][0]["variants"]
        variants["baseline"]["darwin_object"] = copy.deepcopy(variants["O2"]["darwin_object"])
        with self.assertRaisesRegex(ValueError, "stage output binding"):
            self.validate()

    def test_missing_executed_reduction_control_rejects(self):
        self.report.pop("reduction_control")
        with self.assertRaisesRegex(ValueError, "missing executed reduction"):
            self.validate()

    def test_rehashed_reduction_with_other_category_rejects(self):
        record = self.report["reduction_control"]
        path = self.root / record["path"]
        data = json.loads(path.read_bytes())
        data["reduction"]["attempts"][-1]["actual"] ^= 1
        path.write_bytes(campaign.canonical(data))
        record.update(sha256=campaign.file_digest(path), bytes=path.stat().st_size)
        self.report["artifacts"][record["path"]] = dict(record)
        with self.assertRaisesRegex(ValueError, "fails differently"):
            self.validate()

    def write_failure(self, payload):
        path = self.root / "test-only-failure.json"
        path.write_bytes(campaign.canonical(payload))
        record = {"path": path.name, "sha256": campaign.file_digest(path), "bytes": path.stat().st_size}
        self.report["artifacts"][path.name] = dict(record)
        self.report["failures"] = [record]

    def add_test_only_reference_mismatch(self):
        case, definition = self.report["cases"][0], self.report["definitions"][0]
        reference = case["executions"]["unicorn"]
        reference["rows"][0]["actual"] ^= 1
        reference["rows"][0]["architectural_observation"]["result"] ^= 1
        reference["summary"] = campaign.validate_matrix(definition, reference["rows"])
        self.report["status"] = "incomplete-or-failed"

    def test_matrix_failure_cannot_lose_its_capsule(self):
        self.add_test_only_reference_mismatch()
        with self.assertRaisesRegex(ValueError, "missing or extra failure capsule"):
            self.validate()
        self.write_failure(evidence.failure_payloads(self.report)[0])
        result = self.validate()
        self.assertFalse(result["supplemental_complete"])
        self.assertEqual(result["failure_capsules"], 1)

    def test_rehashed_capsule_cannot_substitute_another_input(self):
        self.add_test_only_reference_mismatch()
        failure = copy.deepcopy(evidence.failure_payloads(self.report)[0])
        failure["input"][0] ^= 1
        self.write_failure(failure)
        with self.assertRaisesRegex(ValueError, "capsule differs"):
            self.validate()

    def test_process_failure_with_all_outputs_is_not_attributed_to_last_input(self):
        case, definition = self.report["cases"][0], self.report["definitions"][0]
        result = case["executions"]["forge-linux-baseline"]
        batch = result["batches"][0]
        batch.update(campaign.parse_batch(definition["inputs"], bytes.fromhex(batch["stdout_hex"]),
                                         b"test-only process failure", 7, "exited"))
        result["summary"]["status"] = "incomplete"
        self.report["status"] = "incomplete-or-failed"
        failure = evidence.failure_payloads(self.report)[0]
        self.assertIsNone(failure["original_input_index"])
        self.assertIsNone(failure["input"])
        self.assertEqual(failure["all_failed_input_indices"], [])
        self.assertIsNone(failure["interrupted_batches"][0]["first_missing_input_index"])
        self.write_failure(failure)
        self.assertFalse(self.validate()["supplemental_complete"])


if __name__ == "__main__":
    unittest.main()
