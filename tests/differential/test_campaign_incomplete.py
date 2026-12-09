"""Replay controls over actual CPU.3f.1 incomplete captures.

Every mutation stays in a temporary copy. Supply all three public-capture
directories explicitly; these tests never turn synthetic records into evidence.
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
import campaign_execution as execution


CAPTURES = {}
for option in ("no-producer", "no-unicorn", "no-as"):
    flag = "--" + option
    if flag in sys.argv:
        index = sys.argv.index(flag)
        CAPTURES[option] = Path(sys.argv[index + 1]).resolve()
        del sys.argv[index:index + 2]


@unittest.skipUnless(len(CAPTURES) == 3, "requires the three actual public incomplete-capture directories")
class IncompleteCampaign(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.select("no-producer")

    def select(self, name):
        self.directory = self.root / name
        if not self.directory.exists():
            shutil.copytree(CAPTURES[name], self.directory)
        self.report = json.loads((self.directory / "report.json").read_bytes())

    def validate(self):
        (self.directory / "report.json").write_bytes(campaign.canonical(self.report) + b"\n")
        return evidence.validate(self.directory, check_sources=False)

    def stage(self, label):
        return (next(row for row in self.report["commands"] if row["label"] == label),
                next(row for row in self.report["stage_receipts"] if row["stage"] == label))

    def rewrite_artifact(self, name, data):
        path = self.directory / name
        path.write_bytes(data)
        old = self.report["artifacts"][name]
        record = {"path": name, "sha256": campaign.file_digest(path), "bytes": len(data)}

        def rewrite(value):
            if isinstance(value, dict):
                if value == old:
                    return dict(record)
                if set(value) == {"path", "sha256", "size"} and Path(value["path"]).name == name:
                    return {"path": value["path"], "sha256": record["sha256"], "size": record["bytes"]}
                return {key: rewrite(item) for key, item in value.items()}
            if isinstance(value, list):
                return [rewrite(item) for item in value]
            return value

        self.report = rewrite(self.report)

    def fail_template_link(self):
        case = next(row for row in self.report["cases"] if row["template"] == 1)
        definition = next(row for row in self.report["definitions"] if row["identity"] == case["campaign_identity"])
        label = "link-reference/" + case["name"]
        public, raw = self.stage(label)
        public["exit_code"] = raw["returncode"] = 7
        public["stderr"] = raw["stderr"] = "test-only unsuccessful linker after valid preparation\n"
        prep = self.report["preparations"]["native/" + case["name"]]
        prep.update(status="failed", reason="test-only unsuccessful linker", error_type="CalledProcessError", failure_stage=label)
        case["executions"]["native-linux-x64"] = execution.missing(definition, prep["reason"],
            preparation="native/" + case["name"], status="not-attempted")
        return case

    def test_actual_incomplete_captures_preserve_independent_observations(self):
        for name, absent in (("no-producer", ("forge-linux-baseline", "forge-linux-o2")),
                             ("no-unicorn", ("unicorn",)), ("no-as", ("native-linux-x64",))):
            with self.subTest(capture=name):
                self.select(name)
                result = self.validate()
                self.assertEqual(result["evidence_integrity"], "valid")
                self.assertFalse(result["supplemental_complete"])
                self.assertFalse(result["qualification_eligible"])
                for configuration in ("unicorn", "native-linux-x64", "forge-linux-baseline", "forge-linux-o2"):
                    comparisons = sum(case["configurations"][configuration]["comparisons"] for case in result["campaigns"])
                    self.assertEqual(comparisons, 0 if configuration in absent else 288)

    def test_actual_unsuccessful_compiler_operation_retains_raw_failure(self):
        self.select("no-as")
        public, raw = self.stage("compile-reference-harness")
        self.assertTrue(raw["started"])
        self.assertEqual(raw["returncode"], 1)
        self.assertIn("as", raw["stderr"])
        self.assertTrue(raw["inputs"])
        self.assertEqual(raw["inputs"], raw["inputs_after"])
        self.assertEqual(public["stderr"], raw["stderr"])
        self.assertEqual(self.report["preparations"]["native-harness"]["failure_stage"], "compile-reference-harness")
        self.assertFalse(self.validate()["supplemental_complete"])

    def test_successful_aggregate_cannot_hide_missing_execution(self):
        self.report["status"] = "supplemental-complete"
        with self.assertRaisesRegex(ValueError, "asserted supplemental success"):
            self.validate()

    def test_completed_target_still_requires_successful_producer(self):
        self.select("no-unicorn")
        self.report.pop("producer_build")
        with self.assertRaisesRegex(ValueError, "production build provenance"):
            self.validate()

    def test_attempted_failed_producer_still_requires_its_selected_identity(self):
        self.report.pop("target_selection")
        with self.assertRaisesRegex(ValueError, "prerequisite identity"):
            self.validate()

    def test_unavailable_target_cannot_fabricate_variant_success(self):
        self.report["cases"][0]["variants"]["baseline"] = {
            "status": "matches", "verification": "succeeds", "ir": {"path": "absent.ll", "sha256": "0" * 64, "bytes": 1},
            "linux_execution": {"configuration": "forge-linux-baseline"}}
        with self.assertRaisesRegex(ValueError, "fabricates variant"):
            self.validate()

    def test_failed_preparation_cannot_claim_an_unrelated_failed_stage(self):
        self.select("no-as")
        self.report["preparations"]["native-harness"]["failure_stage"] = "assemble-reference/1"
        with self.assertRaisesRegex(ValueError, "failure stage"):
            self.validate()

    def test_nonzero_failure_cannot_claim_a_success_without_its_output(self):
        self.select("no-as")
        public, raw = self.stage("compile-reference-harness")
        public["exit_code"] = raw["returncode"] = 0
        with self.assertRaisesRegex(ValueError, "stage output snapshot missing"):
            self.validate()

    def test_timeout_cannot_also_claim_a_completed_exit_status(self):
        self.select("no-as")
        public, raw = self.stage("compile-reference-harness")
        public["status"] = "timeout"
        raw["timed_out"] = True
        with self.assertRaisesRegex(ValueError, "timed-out stage"):
            self.validate()

    def test_failed_stage_streams_cannot_disagree(self):
        self.select("no-as")
        public, _ = self.stage("compile-reference-harness")
        public["stderr"] = "unrelated failure"
        with self.assertRaisesRegex(ValueError, "stage outcome differs"):
            self.validate()

    def test_failed_stage_receipt_cannot_be_silently_omitted(self):
        self.select("no-as")
        self.report["stage_receipts"] = [row for row in self.report["stage_receipts"] if row["stage"] != "compile-reference-harness"]
        with self.assertRaisesRegex(ValueError, "missing raw stage receipt"):
            self.validate()

    def test_both_failed_stage_views_cannot_be_omitted_from_the_prefix(self):
        self.select("no-as")
        for group, key in (("commands", "label"), ("stage_receipts", "stage")):
            self.report[group] = [row for row in self.report[group] if row[key] != "compile-reference-harness"]
        with self.assertRaisesRegex(ValueError, "stage prefix differs"):
            self.validate()

    def test_failed_compiler_command_remains_bound_to_the_actual_harness(self):
        self.select("no-as")
        name = "docs/research/guest-instruction-qualification/pilot.s"
        source = self.report["sources"][name]
        path = str(Path(self.report["source_directory"]) / name)
        public, raw = self.stage("compile-reference-harness")
        for row in (public, raw):
            row["argv"][row["argv"].index("-c") + 1] = path
        for key in ("inputs", "inputs_after"):
            raw[key]["source"] = {"path": path, "sha256": source["sha256"], "size": source["bytes"]}
        evidence.stage_bindings(self.report)
        with self.assertRaisesRegex(ValueError, "preparation command binding"):
            self.validate()

    def test_artifact_basename_cannot_shadow_a_reviewed_source_path(self):
        name = "tests/support/native_harness.cpp"
        data = (campaign.ROOT / name).read_bytes() + b"\n// test-only alternate harness\n"
        path = self.directory / "native_harness.cpp"
        path.write_bytes(data)
        alternate = {"path": path.name, "sha256": campaign.file_digest(path), "bytes": len(data)}
        self.report["artifacts"][path.name] = alternate
        _, raw = self.stage("compile-reference-harness")
        for key in ("inputs", "inputs_after"):
            raw[key]["source"].update(sha256=alternate["sha256"], size=alternate["bytes"])
        with self.assertRaisesRegex(ValueError, "stage/artifact content binding"):
            self.validate()

    def test_completed_execution_cannot_follow_an_unsuccessful_preparation(self):
        case = self.report["cases"][0]
        preparation = self.report["preparations"]["native/" + case["name"]]
        preparation.update(status="failed", reason="test-only failure", error_type="ValueError",
                           failure_stage="native/" + case["name"] + "/validation")
        with self.assertRaisesRegex(ValueError, "execution contradicts unsuccessful preparation"):
            self.validate()

    def test_failed_link_preserves_valid_completed_reference_prefix(self):
        self.fail_template_link()
        self.assertEqual(self.validate()["evidence_integrity"], "valid")

    def test_failed_link_does_not_hide_rehashed_wrong_template_source(self):
        self.fail_template_link()
        self.rewrite_artifact("reference-template-1.s", (self.directory / "reference-template-0.s").read_bytes())
        evidence.stage_bindings(self.report)
        with self.assertRaisesRegex(ValueError, "assembly source differs from its declared template"):
            self.validate()

    def test_failed_link_does_not_hide_changed_symbol_extent(self):
        self.fail_template_link()
        public, raw = self.stage("reference-symbols/1")
        lines = public["stdout"].splitlines()
        for index, line in enumerate(lines):
            fields = line.split()
            if fields[0] == "cpuq_sequence":
                fields[2] = format(int(fields[2], 16) + 1, "x")
                lines[index] = " ".join(fields)
        public["stdout"] = raw["stdout"] = "\n".join(lines) + "\n"
        evidence.stage_bindings(self.report)
        with self.assertRaisesRegex(ValueError, "Linux symbol/byte extent differs"):
            self.validate()

    def test_completed_variant_prefix_cannot_omit_its_record(self):
        self.select("no-unicorn")
        case, definition = self.report["cases"][0], self.report["definitions"][0]
        case["executions"]["forge-linux-o2"] = execution.missing(definition, "test-only interruption before execution", status="not-attempted")
        case["variants"].pop("O2")
        with self.assertRaisesRegex(ValueError, "attempted target variant lacks its record"):
            self.validate()

    def test_incomplete_variant_still_checks_completed_ir_target(self):
        self.select("no-unicorn")
        case, definition = self.report["cases"][0], self.report["definitions"][0]
        case["executions"]["forge-linux-o2"] = execution.missing(definition, "test-only interruption before execution", status="not-attempted")
        item = case["variants"]["O2"]
        item.pop("linux_execution")
        item["status"] = "incomplete"
        self.assertEqual(self.validate()["evidence_integrity"], "valid")
        name = item["ir"]["path"]
        self.rewrite_artifact(name, (self.directory / name).read_bytes().replace(b"arm64-apple-macosx11.0.0", b"x86_64-unknown-linux-gnu"))
        evidence.stage_bindings(self.report)
        with self.assertRaisesRegex(ValueError, "target_triple"):
            self.validate()

    def test_variant_cannot_invent_failure_alongside_successful_execution(self):
        self.select("no-unicorn")
        self.report["cases"][0]["variants"]["O2"].update(status="failed", failure="test-only contradictory failure")
        with self.assertRaisesRegex(ValueError, "invents a failure"):
            self.validate()

    def test_current_producer_cannot_select_historical_schema(self):
        self.report["schema"] = "forge.cpu3f-experiment.v1"
        with self.assertRaisesRegex(ValueError, "exact producing revision"):
            self.validate()

    def retain_failure_capsules(self):
        self.report["failures"] = []
        for index, payload in enumerate(evidence.failure_payloads(self.report)):
            path = self.directory / f"test-only-launch-failure-{index}.json"
            path.write_bytes(campaign.canonical(payload))
            record = {"path": path.name, "sha256": campaign.file_digest(path), "bytes": path.stat().st_size}
            self.report["artifacts"][path.name] = record
            self.report["failures"].append(record)

    def test_actual_permission_error_launch_retains_valid_incomplete_evidence(self):
        # Relocate the test copy's recorded command/file paths together before
        # executing it. The original capture and its executable permissions are
        # untouched; this new outcome is retained only in the temporary copy.
        original_directory = self.report["capture_directory"]

        def relocate(value):
            if isinstance(value, dict):
                return {key: relocate(item) for key, item in value.items()}
            if isinstance(value, list):
                return [relocate(item) for item in value]
            if isinstance(value, str):
                return value.replace(original_directory, str(self.directory))
            return value

        self.report = relocate(self.report)
        case = next(row for row in self.report["cases"] if row["template"] == 1)
        definition = next(row for row in self.report["definitions"] if row["identity"] == case["campaign_identity"])
        previous = case["executions"]["native-linux-x64"]
        executable = self.directory / previous["executable"]["path"]
        executable.chmod(0o600)
        actual = execution.observe_batches(definition, executable)
        actual.update({key: previous[key] for key in ("executable", "object", "bridge")})
        case["executions"]["native-linux-x64"] = actual
        batch = actual["batches"][0]
        self.assertEqual(batch["process_status"], "unavailable")
        self.assertIsNone(batch["exit_code"])
        self.assertIn("Permission denied", batch["error"])
        self.assertEqual(batch["observations"], [])
        self.assertEqual(batch["stdout_hex"], "")
        self.assertEqual(batch["stderr_hex"], "")
        self.assertEqual(campaign.file_digest(executable), previous["executable"]["sha256"])
        self.retain_failure_capsules()
        result = self.validate()
        self.assertEqual(result["evidence_integrity"], "valid")
        self.assertFalse(result["supplemental_complete"])
        self.assertEqual(result["failure_capsules"], 1)
        self.assertEqual(sum(row["configurations"]["unicorn"]["comparisons"] for row in result["campaigns"]), 288)
        self.assertEqual(sum(row["configurations"]["native-linux-x64"]["comparisons"] for row in result["campaigns"]), 256)

    def test_unavailable_launch_cannot_borrow_completed_scalar_observations(self):
        case = next(row for row in self.report["cases"] if row["template"] == 1)
        definition = next(row for row in self.report["definitions"] if row["identity"] == case["campaign_identity"])
        result = case["executions"]["native-linux-x64"]
        batch = result["batches"][0]
        batch.update(campaign.parse_batch(definition["inputs"], bytes.fromhex(batch["stdout_hex"]),
                                          b"", None, "unavailable"))
        batch.update(error="test-only contradictory PermissionError", executable_before=None, executable_after=None)
        result["summary"]["status"] = "incomplete"
        self.retain_failure_capsules()
        # Stream/input/row accounting remains consistent; the contradiction is
        # a launch that never happened claiming the actual completed outputs.
        execution.validate_batch_evidence(definition, result)
        with self.assertRaisesRegex(ValueError, "unavailable batch launch"):
            self.validate()


if __name__ == "__main__":
    unittest.main()
