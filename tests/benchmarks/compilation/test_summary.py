"""Small evidence-integrity and scenario-contract tests; no compiler workload runs."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import summarize


def example_row(n=1000):
    epoch = 1_700_000_000_000_000_000
    samples = [{"unix_ns": epoch + ms * 1_000_000,
                "scan_start_unix_ns": epoch + ms * 1_000_000 - 100_000,
                "scan_end_unix_ns": epoch + ms * 1_000_000,
                "rss_bytes": rss, "processes": 1 if ms < 60 else 2,
                "disk_bytes": disk, "allocated_disk_bytes": 4096}
               for ms, rss, disk in ((5, 40, 0), (35, 64, 0), (45, 96, 100),
                                     (70, 128, 200), (105, 0, 4096))]
    stages = []
    for name, first, last, rss in (("compilation", 0, 100, 0),
                                  ("input_parsing", 0, 10, 40),
                                  ("function_discovery", 10, 20, 48),
                                  ("recovery", 20, 30, 56),
                                  ("group_analysis", 30, 40, 64),
                                  ("ir_construction", 40, 50, 96),
                                  ("ir_verification", 50, 55, 96),
                                  ("ir_serialization", 55, 60, 96),
                                  ("code_generation", 60, 80, 64),
                                  ("native_linking", 80, 95, 64),
                                  ("native_publication", 95, 100, 64)):
        selected = [sample for sample in samples
                    if epoch + first * 1_000_000 <= sample["unix_ns"] <= epoch + last * 1_000_000]
        stages.append({"stage": name, "start_unix_ns": epoch + first * 1_000_000,
                       "end_unix_ns": epoch + last * 1_000_000,
                       "wall_seconds": (last - first) / 1000,
                       "parent_cpu_seconds": (last - first) / 2000,
                       "parent_rss_start_bytes": 40, "parent_rss_end_bytes": rss,
                       "parent_lifetime_peak_rss_start_bytes": 40,
                       "parent_lifetime_peak_rss_end_bytes": 96,
                       "complete": True, "failed": False,
                       "process_group_sample_count": len(selected),
                       "sampled_process_group_peak_rss_bytes": max((s["rss_bytes"] for s in selected), default=None)})
    counts = {"catalogue_functions": 2, "recovered_functions": 2, "recovered_basic_blocks": 2,
              "recovered_instructions": n, "recovered_code_bytes": n * 3,
              "call_graph_edges": 1, "callback_target_edges": 0, "llvm_instructions": n * 12,
              "serialized_ir_bytes": n * 100, "native_object_bytes": 1024,
              "native_object_text_bytes": 256, "final_executable_bytes": 4096,
              "final_executable_text_bytes": 1024}
    row = {"id": f"wide-{n}-O0-r1", "workload": f"wide-{n}", "target": n,
           "optimization": "O0", "mode": "native", "repetition": 1, "status": "passed",
           "input_sha256": hashlib.sha256(b"PE input").hexdigest(),
           "output_bytes": 4096, "output_sha256": hashlib.sha256(b"x" * 4096).hexdigest(),
           "validation_errors": [], "diagnostics": [],
           "profile": {"schema": "forge.compilation-profile.v1", "pid": 123,
                       "success": True, "counts": counts, "stages": stages},
           "receipt": {"pid": 123, "returncode": 0, "stop_reason": None,
                       "wall_seconds": 0.11, "sampler_wall_seconds": 0.001, "sampling_errors": [],
                       "samples": samples, "sampled_process_group_peak_rss_bytes": 128,
                       "sampled_work_directory_peak_logical_bytes": 4096,
                       "sampled_work_directory_peak_allocated_bytes": 4096,
                       "final_work_directory": {"logical_bytes": 4096, "allocated_bytes": 4096},
                       "wait4": {"user_seconds": 0.08, "system_seconds": 0.01},
                       "processes": [{"command": "/bin/driver", "sampled_peak_rss_bytes": 96},
                                     {"command": "/bin/llc", "sampled_peak_rss_bytes": 64}]}}
    row["amplification"] = {key: value for key, value in summarize.observations(row).items()
                            if key.endswith("per_recovered_code_byte") or key in {
                                "observed_end_to_end_rss_estimate_bytes", "guest_instructions_per_second"}}
    source = {"parameters": {"family": "wide", "target": n, "functions": 0, "body": 0,
                             "fanout": 0, "data_bytes": 0},
              "catalogue_functions": 2, "expected_reachable_functions": 2,
              "expected_reachable_instructions": n, "expected_call_edges": 1,
              "pe": {"sha256": row["input_sha256"], "file_bytes": 8,
                     "executable_section_bytes": n * 3}}
    return row, source


def write_experiment(root, row, source, *, keep_output=False):
    (root / "manifest.json").write_text(json.dumps({"measurement_revision": "test-only",
                                                    "native_darwin_arm64": True}))
    (root / "results.json").write_text(json.dumps([row]))
    (root / (row["workload"] + "-input.json")).write_text(json.dumps(source))
    image = root / "inputs" / row["workload"] / "input.exe"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"PE input")
    if keep_output:
        output = root / "runs" / row["id"] / "work" / "program"
        output.parent.mkdir(parents=True)
        output.write_bytes(b"x" * 4096)


def model_group(n, family="wide"):
    return {"workload": f"{family}-{n}", "optimization": "O0", "mode": "native",
            "passed_runs": 3, "parameters": {"family": family, "target": n, "body": 0},
            "counts": {"recovered_instructions": {"median": n}},
            "metrics": {key: {"median": value} for key, value in (
                ("observed_end_to_end_rss_estimate_bytes", 100_000_000 + 10_000 * n),
                ("global_analysis_boundary_parent_rss_bytes", 30_000_000 + 2_000 * n),
                ("backend_increment_observation_difference_bytes", 70_000_000 + 8_000 * n),
                ("wall_seconds", 0.1 + n / 10_000))}}


class SummaryTests(unittest.TestCase):
    def test_variability_preserves_missing_and_unscaled_mad(self):
        self.assertEqual(summarize.distribution([10, 10, 13, None]),
                         {"n": 3, "missing": 1, "min": 10, "median": 10, "max": 13, "mad": 0})
        with self.assertRaises(ValueError):
            summarize.distribution([float("nan")])

    def test_observation_does_not_sum_independent_peaks(self):
        row, _ = example_row()
        for stage in row["profile"]["stages"]:
            stage["parent_lifetime_peak_rss_end_bytes"] = 200
        self.assertEqual(summarize.observations(row)["observed_end_to_end_rss_estimate_bytes"], 200)
        self.assertEqual(summarize.observations(row)["native_object_text_bytes_per_recovered_code_byte"], 256 / 3000)

    def test_actual_counts_and_artifact_identity_drive_summary(self):
        row, source = example_row()
        row["target"] = 999_999
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            write_experiment(root, row, source, keep_output=True)
            result = summarize.summarize(root)
            self.assertTrue(result["validation"]["passed"])
            self.assertEqual(result["groups"][0]["counts"]["recovered_instructions"]["median"], 1000)
            self.assertEqual(result["groups"][0]["stages"]["code_generation"]["parent_cpu_seconds"]["median"], 0.01)
            self.assertTrue(all(item["status"] == "verified" for item in result["validation"]["artifact_checks"]))
            (root / "runs" / row["id"] / "work" / "program").write_bytes(b"y" * 4096)
            bad = summarize.summarize(root)
            self.assertFalse(bad["validation"]["passed"])
            self.assertEqual(bad["groups"][0]["passed_runs"], 0)
            self.assertEqual(bad["groups"][0]["statuses"], {"evidence-invalid": 1})
            self.assertEqual(bad["large_application_scenarios"]["series"], [])

    def test_scan_and_stage_peak_corruption_is_rejected(self):
        row, source = example_row()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            write_experiment(root, row, source)
            row["receipt"]["samples"][3]["rss_bytes"] = 200
            errors, _ = summarize.validate_row(root, row, {row["workload"]: source})
            self.assertTrue(any("process-group peak" in error for error in errors))
            self.assertTrue(any("stage RSS" in error for error in errors))

    def test_boundary_straddling_scan_is_not_a_stage_observation(self):
        row, source = example_row()
        stage = next(item for item in row["profile"]["stages"] if item["stage"] == "ir_construction")
        row["receipt"]["samples"][2]["scan_start_unix_ns"] = stage["start_unix_ns"] - 1
        stage.update(process_group_sample_count=0, sampled_process_group_peak_rss_bytes=None)
        with tempfile.TemporaryDirectory() as temporary:
            errors, _ = summarize.validate_row(Path(temporary), row, {row["workload"]: source})
        self.assertFalse(errors)

    def test_derived_factor_and_source_mismatch_are_rejected(self):
        row, source = example_row()
        row["amplification"]["guest_instructions_per_second"] *= 2
        source["expected_reachable_instructions"] += 1
        with tempfile.TemporaryDirectory() as temporary:
            errors, _ = summarize.validate_row(Path(temporary), row, {row["workload"]: source})
        self.assertTrue(any("amplification" in error for error in errors))
        self.assertTrue(any("source expectation" in error for error in errors))

    def test_passed_run_requires_successful_stages_and_known_schema(self):
        for mutation in ("only-failed-total", "failed-stage", "unknown-schema", "missing-o2-stage"):
            with self.subTest(mutation=mutation):
                row, source = example_row()
                if mutation == "only-failed-total":
                    row["profile"]["stages"] = [row["profile"]["stages"][0]]
                    row["profile"]["stages"][0]["failed"] = True
                elif mutation == "failed-stage":
                    row["profile"]["stages"][-1]["failed"] = True
                elif mutation == "unknown-schema":
                    row["profile"]["schema"] = "unrecognized-profile"
                else:
                    row["optimization"] = "O2"
                with tempfile.TemporaryDirectory() as temporary:
                    errors, _ = summarize.validate_row(Path(temporary), row, {row["workload"]: source})
                self.assertTrue(errors)
                if mutation == "only-failed-total":
                    self.assertTrue(any("omitted required pipeline stages" in error for error in errors))
                    self.assertTrue(any("failed or unclassified stage" in error for error in errors))

    def test_passed_run_requires_artifact_evidence_and_expected_counters(self):
        for mutation in ("all-missing", "missing-hash", "bad-hash", "missing-size", "missing-edges", "null-edges"):
            with self.subTest(mutation=mutation):
                row, source = example_row()
                row["amplification"] = {}
                if mutation in {"all-missing", "missing-hash"}:
                    row.pop("output_sha256")
                if mutation == "bad-hash":
                    row["output_sha256"] = "not-a-digest"
                if mutation in {"all-missing", "missing-size"}:
                    row.pop("output_bytes")
                    row["profile"]["counts"].pop("final_executable_bytes")
                if mutation in {"all-missing", "missing-edges"}:
                    row["profile"]["counts"].pop("call_graph_edges")
                if mutation == "null-edges":
                    row["profile"]["counts"]["call_graph_edges"] = None
                with tempfile.TemporaryDirectory() as temporary:
                    errors, _ = summarize.validate_row(Path(temporary), row, {row["workload"]: source})
                self.assertTrue(errors)
                if mutation == "all-missing":
                    self.assertTrue(any("output length" in error for error in errors))
                    self.assertTrue(any("SHA-256" in error for error in errors))
                    self.assertTrue(any("expected actual counter" in error for error in errors))

    def test_nonfinite_observations_cannot_be_accepted_as_success(self):
        for mutation in ("wall", "stage-cpu", "count"):
            with self.subTest(mutation=mutation):
                row, source = example_row()
                if mutation == "wall":
                    row["receipt"]["wall_seconds"] = float("nan")
                elif mutation == "stage-cpu":
                    row["profile"]["stages"][0]["parent_cpu_seconds"] = float("inf")
                else:
                    row["profile"]["counts"]["native_object_text_bytes"] = float("nan")
                with tempfile.TemporaryDirectory() as temporary:
                    errors, _ = summarize.validate_row(Path(temporary), row, {row["workload"]: source})
                self.assertTrue(errors)

    def test_missing_product_retained_as_limitation_and_timeouts_not_hidden(self):
        row, source = example_row()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            write_experiment(root, row, source)
            failed = copy.deepcopy(row)
            failed.update(id="wide-1000-O0-r2", repetition=2, status="timeout", profile=None,
                          amplification={}, output_sha256=None)
            failed["receipt"].update(returncode=-9, stop_reason="timeout")
            skipped = {"id": "wide-1000000", "status": "not-run-total-experiment-budget"}
            build_failure = {"id": "branches-1000000", "status": "input-build-failure", "error": "tool timeout"}
            (root / "results.json").write_text(json.dumps([row, failed, skipped, build_failure]))
            result = summarize.summarize(root)
            self.assertTrue(result["validation"]["passed"])
            self.assertEqual(result["status_counts"]["timeout"], 1)
            self.assertEqual(result["not_run"], [skipped])
            self.assertEqual(result["input_build_failures"], [build_failure])
            self.assertEqual(result["groups"][0]["attempted_runs"], 2)
            self.assertEqual(result["groups"][0]["passed_runs"], 1)
            self.assertTrue(any(check["status"] == "not-retained" for check in result["validation"]["artifact_checks"]))

    def test_fewer_than_three_sizes_does_not_claim_fitted_scaling(self):
        model = summarize.fit_observations([{"instructions": 100, "bytes": 1000},
                                            {"instructions": 1000, "bytes": 2000}], "bytes")
        self.assertEqual(model["method"], "per_instruction_ratio_illustration")
        self.assertEqual(model["slope_per_instruction"], 10)

    def test_global_analysis_survives_hypothetical_bounded_units(self):
        result = summarize.scenario_models([model_group(n) for n in (1000, 10000, 100000)])
        series = result["series"][0]
        self.assertEqual(series["models"]["monolithic"]["method"], "descriptive_linear_observed_median_envelope")
        rows = [row for row in series["scenarios"] if row["memory_slope_multiplier"] == 1]
        self.assertEqual(rows[0]["unit_increment_projection_bytes"], rows[-1]["unit_increment_projection_bytes"])
        self.assertGreater(rows[-1]["hypothetical_partitioned_projection_bytes"], rows[0]["hypothetical_partitioned_projection_bytes"])
        self.assertEqual(rows[-1]["budgets"][0]["hypothetical_partitioned_relation"], "exceeds_budget")
        self.assertEqual(result["installed_memory_budgets"][0]["compilation_budget_bytes"], 5 * summarize.GIB)
        self.assertEqual(len(series["scenarios"]), 15)

    def test_constant_instruction_axes_are_excluded(self):
        result = summarize.scenario_models([model_group(1000, "independent"), model_group(1000, "data")])
        self.assertFalse(result["series"])
        self.assertEqual(len(result["excluded_instruction_scaling"]), 2)

    def test_duplicate_receipts_are_not_repeated_evidence(self):
        row, source = example_row()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            write_experiment(root, row, source)
            (root / "results.json").write_text(json.dumps([row, row]))
            result = summarize.summarize(root)
        self.assertFalse(result["validation"]["passed"])
        self.assertEqual(result["groups"][0]["attempted_runs"], 2)
        self.assertEqual(result["groups"][0]["passed_runs"], 0)
        self.assertFalse(result["large_application_scenarios"]["series"])

    def test_untrusted_artifact_identity_cannot_escape_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(ValueError):
                summarize.local_path(Path(temporary), "../unrelated")


if __name__ == "__main__":
    unittest.main()
