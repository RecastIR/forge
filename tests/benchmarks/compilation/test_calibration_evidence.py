"""Offline negative controls for calibration evidence; no Git or native tools."""

import copy
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

import contracts
from validate_calibration import recompute_summary, validate_calibrations


ARCHIVES = contracts.ROOT / "docs/research/compilation-scalability"
FINAL = "native-a36f45f-observer-qualification.zip"


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def extract_calibration(archive_name, root, *, targets=(1000,)):
    with ZipFile(ARCHIVES / archive_name) as archive:
        for name in archive.namelist():
            if (name in {"manifest.json", "sha256.json"} or name in {f"large-body-{target}-input.json" for target in targets}
                    or any(name.startswith(f"calibration-{target}/") for target in targets)):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.read(name))


class CalibrationEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        extract_calibration(FINAL, self.root)
        self.path = self.root / "calibration-1000/calibration.json"
        self.report = json.loads(self.path.read_text())
        self.contract = contracts.resolve_contract(json.loads((self.root / "manifest.json").read_text()))

    def inspect(self):
        return validate_calibrations(self.root, self.contract)

    def assert_invalid(self, text):
        result = self.inspect()
        self.assertFalse(result["passed"])
        self.assertIn(text, json.dumps(result["errors"]))

    def row(self, configuration="profile-on_sampling-on"):
        return next(row for row in self.report["rows"] if row["configuration"] == configuration)

    def mutate_receipt(self, row, callback):
        path = self.root / "calibration-1000" / row["directory"] / "measurement.json"
        receipt = json.loads(path.read_text())
        callback(receipt)
        write_json(path, receipt)

    def test_all_four_capture_calibrations_are_independently_valid(self):
        for archive_name in ("native-2eeb9eb-evidence.zip", "native-177c453-validation-failure.zip",
                             "native-673631e-validation-failure.zip", FINAL):
            with self.subTest(archive=archive_name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                extract_calibration(archive_name, root, targets=(1000, 10000))
                contract = contracts.resolve_contract(json.loads((root / "manifest.json").read_text()))
                result = validate_calibrations(root, contract)
                self.assertTrue(result["passed"], result["errors"])
                self.assertEqual((result["cells"], result["successful_cells"]), (24, 24))

    def test_derived_wall_time_cannot_be_changed_with_its_summary(self):
        self.row()["wall_seconds"] += 1
        self.report["summary"].update(recompute_summary(self.report["rows"], self.report["repetitions"]))
        write_json(self.path, self.report)
        self.assert_invalid("wall duration differs from process receipt")

    def test_derived_cpu_cannot_be_changed_with_its_summary(self):
        self.row()["compiler_cpu_seconds"] += 1
        self.report["summary"].update(recompute_summary(self.report["rows"], self.report["repetitions"]))
        write_json(self.path, self.report)
        self.assert_invalid("CPU sum differs from process receipt")

    def test_changed_profile_counts_do_not_override_raw_stream(self):
        row = self.row()
        row["counts"]["recovered_instructions"] += 1
        path = self.root / "calibration-1000" / row["directory"] / "profile.json"
        profile = json.loads(path.read_text())
        profile["counts"] = row["counts"]
        write_json(path, profile)
        write_json(self.path, self.report)
        self.assert_invalid("profile/counters differ from raw compiler stream")

    def test_raw_profile_must_belong_to_its_measured_process(self):
        row = self.row()
        directory = self.root / "calibration-1000" / row["directory"]
        path = directory / "profile.json"
        profile = json.loads(path.read_text())
        profile["pid"] += 1
        write_json(path, profile)
        lines = (directory / "stderr.txt").read_text().splitlines()
        lines[-1] = json.dumps(profile)
        (directory / "stderr.txt").write_text("\n".join(lines) + "\n")
        self.assert_invalid("raw profile belongs to another measured process")

    def test_diagnostic_reclassification_is_rejected_even_when_aggregate_matches(self):
        row = self.row("profile-off_sampling-off")
        path = self.root / "calibration-1000" / row["directory"] / "stderr.txt"
        diagnostic = json.loads(path.read_text())
        diagnostic["category"] = "unsupported"
        path.write_text(json.dumps(diagnostic) + "\n")
        row["diagnostics"][0]["category"] = "unsupported"
        write_json(self.path, self.report)
        self.assert_invalid("publication diagnostic classification differs")

    def test_missing_or_duplicate_cell_cannot_be_hidden_by_completion_summary(self):
        for duplicate in (False, True):
            report = copy.deepcopy(self.report)
            if duplicate:
                report["rows"][0] = copy.deepcopy(report["rows"][1])
            else:
                report["rows"].pop()
            report["summary"].update(recompute_summary(report["rows"], report["repetitions"]))
            write_json(self.path, report)
            with self.subTest(duplicate=duplicate):
                self.assert_invalid("2x2 repetition/position inventory")

    def test_missing_expected_calibration_is_not_a_zero_cell_success(self):
        self.path.unlink()
        self.assert_invalid("reports differ from available workflow inputs")

    def test_configuration_and_actual_command_are_bound(self):
        row = self.row()
        row["argv"].remove("--profile")
        self.mutate_receipt(row, lambda receipt: receipt["argv"].remove("--profile"))
        write_json(self.path, self.report)
        self.assert_invalid("command contradicts its recorded factors")

    def test_failed_cleanup_remains_a_calibration_failure(self):
        self.mutate_receipt(self.row(), lambda receipt: receipt["cleanup"].update(status="drain-deadline", errors=["still alive"]))
        self.assert_invalid("observer cleanup failed")

    def test_current_sampled_cell_requires_cleanup_trace(self):
        self.mutate_receipt(self.row(), lambda receipt: receipt.pop("cleanup"))
        self.assert_invalid("requires structured cleanup evidence")

    def test_unsampled_cell_cannot_claim_sampled_rss(self):
        self.mutate_receipt(self.row("profile-off_sampling-off"), lambda receipt: receipt.update(sampled_process_group_peak_rss_bytes=1))
        self.assert_invalid("unsampled cell claims process-group resource measurements")

    def test_derived_median_ratio_is_recomputed(self):
        self.report["summary"]["ratios"]["combined_effect"]["wall_seconds_median_ratio"] *= 2
        write_json(self.path, self.report)
        self.assert_invalid("derived medians/ratios differ")

    def test_success_cannot_follow_an_unsuccessful_process_exit(self):
        row = self.row("profile-off_sampling-off")
        row["returncode"] = 1
        self.mutate_receipt(row, lambda receipt: receipt.update(returncode=1))
        write_json(self.path, self.report)
        self.assert_invalid("failure classification contradicts process diagnostics")

    def test_calibration_source_must_match_measurement_revision(self):
        self.report["source"]["revision"]["stdout"] = "f" * 40 + "\n"
        write_json(self.path, self.report)
        self.assert_invalid("calibration measurement revision differs")

    def test_publication_bytes_must_match_raw_profile_counter(self):
        self.row()["output"]["bytes"] += 1
        write_json(self.path, self.report)
        self.assert_invalid("published output length contradicts raw compiler artifact count")

    def test_repetition_count_cannot_shrink_the_workflow_inventory(self):
        self.report["rows"] = [row for row in self.report["rows"] if row["repetition"] == 1]
        self.report["repetitions"] = 1
        self.report["summary"].update(recompute_summary(self.report["rows"], 1))
        write_json(self.path, self.report)
        self.assert_invalid("configuration contradicts applicable native workflow: repetitions")

    def test_resource_configuration_must_match_the_bound_workflow(self):
        for field in ("timeout_seconds", "sample_interval_seconds"):
            report = copy.deepcopy(self.report)
            report[field] *= 2
            write_json(self.path, report)
            with self.subTest(field=field):
                self.assert_invalid("configuration contradicts applicable native workflow: " + field)

    def test_unknown_workflow_cannot_inherit_current_calibration_defaults(self):
        self.contract["calibration"] = None
        self.assert_invalid("workflow configuration is unqualified")

    def test_malformed_report_and_cell_return_structured_errors(self):
        for malformed in (["not a report"], {**self.report, "rows": [None]}):
            write_json(self.path, malformed)
            result = self.inspect()
            self.assertFalse(result["passed"])
            self.assertTrue(all(isinstance(error, dict) and "error" in error for error in result["errors"]))

    def test_omitted_output_hash_must_match_original_artifact_inventory(self):
        self.row("profile-off_sampling-off")["output"]["sha256"] = "0" * 64
        write_json(self.path, self.report)
        self.assert_invalid("published identity contradicts original artifact hash inventory")


if __name__ == "__main__":
    unittest.main()
