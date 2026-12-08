"""Small evidence-integrity and scenario-contract tests; no compiler workload runs."""

import faulthandler

if __name__ == "__main__":
    # Include imports and test collection in diagnostics before the unchanged
    # 30-second CTest limit. This only dumps; it does not interrupt execution.
    faulthandler.dump_traceback_later(25)

import copy
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import contracts
from evidence_fixtures import completion, write_json, write_native_experiment, write_rows
import summarize
import verify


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
                ("frontend_parent_lifetime_peak_rss_bytes", 50_000_000 + 2_000 * n),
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

    def test_frontend_observation_uses_high_water_before_ir(self):
        row, _ = example_row()
        stages = summarize.stage_values(row["profile"])
        stages["group_analysis"]["parent_lifetime_peak_rss_end_bytes"] = 128
        stages["compilation"]["parent_lifetime_peak_rss_end_bytes"] = 512
        values = summarize.observations(row)
        self.assertEqual(values["frontend_parent_lifetime_peak_rss_bytes"], 128)
        self.assertEqual(values["global_analysis_boundary_parent_rss_bytes"], 64)
        self.assertEqual(values["observed_end_to_end_rss_estimate_bytes"], 512)

    def test_actual_counts_and_artifact_identity_drive_summary(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, rows, _ = write_native_experiment(root, keep_output=True)
            row = rows[0]
            result = summarize.summarize(root)
            self.assertTrue(result["validation"]["passed"], result["validation"]["errors"])
            actual = row["profile"]["counts"]["recovered_instructions"]
            self.assertNotEqual(actual, row["target"])
            self.assertEqual(result["groups"][0]["counts"]["recovered_instructions"]["median"], actual)
            cpu = summarize.stage_values(row["profile"])["code_generation"]["parent_cpu_seconds"]
            self.assertEqual(result["groups"][0]["stages"]["code_generation"]["parent_cpu_seconds"]["median"], cpu)
            products = [item for item in result["validation"]["artifact_checks"]
                        if item["path"].endswith("work/program")]
            self.assertTrue(products and all(item["status"] == "verified" for item in products))
            (root / "runs" / row["id"] / "work" / "program").write_bytes(b"y" * row["output_bytes"])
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
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, rows, _ = write_native_experiment(root, workload="recursive-100000")
            self.assertEqual([row["status"] for row in rows], ["passed", "timeout"])
            manifest["configuration"].update(sizes="100000,1000000,2000000", total_seconds=30)
            write_json(root / "manifest.json", manifest)
            build_failure = {"id": "recursive-1000000", "status": "input-build-failure", "error": "tool timeout"}
            skipped = {"id": "recursive-2000000", "status": "not-run-total-experiment-budget"}
            rows.extend([build_failure, skipped])
            write_rows(root, rows)
            write_json(root / "completion.json", completion(rows, wall_seconds=40))
            result = summarize.summarize(root)
            self.assertTrue(result["validation"]["passed"], result["validation"]["errors"])
            self.assertEqual(result["status_counts"]["timeout"], 1)
            self.assertEqual(result["not_run"], [skipped])
            self.assertEqual(result["input_build_failures"], [build_failure])
            self.assertEqual(result["groups"][0]["attempted_runs"], 1)
            self.assertEqual(result["groups"][0]["passed_runs"], 1)
            self.assertTrue(any(check["status"] == "not-retained" for check in result["validation"]["artifact_checks"]))
            self.assertTrue(result["qualification"]["inventory_complete"])
            self.assertFalse(result["qualification"]["matrix_complete"])
            self.assertFalse(result["large_application_scenarios"]["series"])
            self.assertEqual(result["large_application_scenarios"]["qualification"], "withheld_due_to_partial_experiment")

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
        self.assertEqual(rows[0]["unit_monolithic_projection_bytes"], rows[-1]["unit_monolithic_projection_bytes"])
        self.assertGreater(rows[-1]["hypothetical_partitioned_projection_bytes"], rows[0]["hypothetical_partitioned_projection_bytes"])
        self.assertEqual(rows[-1]["budgets"][0]["hypothetical_partitioned_relation"], "exceeds_budget")
        self.assertEqual(result["installed_memory_budgets"][0]["compilation_budget_bytes"], 5 * summarize.GIB)
        self.assertEqual(len(series["scenarios"]), 15)

    def test_cancelled_rss_difference_does_not_remove_unit_memory(self):
        groups = []
        for n in (1000, 10000, 100000):
            row, _ = example_row(n)
            stages = summarize.stage_values(row["profile"])
            # Illustrative release/reuse: a 160-byte retained boundary can hide
            # the later sampled compiler-plus-child peak of 128 bytes.
            stages["group_analysis"]["parent_rss_end_bytes"] = 160
            stages["ir_construction"]["parent_rss_start_bytes"] = 160
            for stage in stages.values():
                stage["parent_lifetime_peak_rss_end_bytes"] = 200
            values = summarize.observations(row)
            self.assertEqual(values["backend_increment_observation_difference_bytes"], 0)
            self.assertGreater(row["receipt"]["processes"][1]["sampled_peak_rss_bytes"], 0)
            group = model_group(n)
            for key in group["metrics"]:
                group["metrics"][key]["median"] = values[key]
            groups.append(group)
        result = summarize.scenario_models(groups, workers=2)
        scenario = next(item for item in result["series"][0]["scenarios"]
                        if item["guest_instructions"] == 100000 and item["memory_slope_multiplier"] == 1)
        self.assertEqual(scenario["unit_increment_projection_bytes"], 0)
        self.assertEqual(scenario["unit_monolithic_projection_bytes"], 200)
        self.assertEqual(scenario["cancellation_sensitive_reuse_projection_bytes"], 160)
        self.assertEqual(scenario["hypothetical_partitioned_projection_bytes"], 560)

    def test_frontend_peak_can_dominate_partition_scenario(self):
        groups = [model_group(n) for n in (1000, 10000, 100000)]
        for group in groups:
            n = group["counts"]["recovered_instructions"]["median"]
            group["metrics"]["frontend_parent_lifetime_peak_rss_bytes"]["median"] = 80_000_000 + 9_000 * n
        result = summarize.scenario_models(groups)
        scenario = next(item for item in result["series"][0]["scenarios"]
                        if item["guest_instructions"] == 100000 and item["memory_slope_multiplier"] == 1)
        self.assertGreater(scenario["frontend_peak_projection_bytes"],
                           scenario["global_analysis_projection_bytes"] + scenario["unit_monolithic_projection_bytes"])
        self.assertEqual(scenario["hypothetical_partitioned_projection_bytes"],
                         scenario["frontend_peak_projection_bytes"])

    def test_missing_frontend_peak_withholds_principal_projection(self):
        groups = [model_group(n) for n in (1000, 10000, 100000)]
        for group in groups:
            group["metrics"]["frontend_parent_lifetime_peak_rss_bytes"]["median"] = None
        result = summarize.scenario_models(groups)
        for scenario in result["series"][0]["scenarios"]:
            self.assertIsNone(scenario["hypothetical_partitioned_projection_bytes"])
            self.assertIsNone(scenario["frontend_peak_projection_bytes"])
            self.assertIsNotNone(scenario["cancellation_sensitive_reuse_projection_bytes"])
            self.assertTrue(all(row["hypothetical_partitioned_relation"] is None for row in scenario["budgets"]))

    def test_constant_instruction_axes_are_excluded(self):
        result = summarize.scenario_models([model_group(1000, "independent"), model_group(1000, "data")])
        self.assertFalse(result["series"])
        self.assertEqual(len(result["excluded_instruction_scaling"]), 2)

    def test_duplicate_receipts_are_not_repeated_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _, rows, _ = write_native_experiment(root)
            write_rows(root, [rows[0], rows[0], rows[1]])
            result = summarize.summarize(root)
        self.assertFalse(result["validation"]["passed"])
        self.assertEqual(result["groups"][0]["attempted_runs"], 2)
        self.assertEqual(result["groups"][0]["passed_runs"], 0)
        self.assertFalse(result["large_application_scenarios"]["series"])

    def test_untrusted_artifact_identity_cannot_escape_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(ValueError):
                summarize.local_path(Path(temporary), "../unrelated")

    def test_omitted_artifacts_still_require_consistent_digest_identities(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            write_native_experiment(root)
            write_json(root / "sha256.json", {"inputs/wide-1000/input.exe": "0" * 64})
            result = summarize.summarize(root)
        self.assertFalse(result["validation"]["passed"])
        self.assertTrue(any("conflicting artifact identities" in item["error"]
                            for item in result["validation"]["errors"]))
        self.assertFalse(result["large_application_scenarios"]["series"])

    def test_malformed_execution_records_fail_without_losing_report(self):
        for mutation in ("missing-id", "non-object", "missing-samples"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                _, rows, _ = write_native_experiment(root)
                if mutation == "missing-id":
                    rows[0].pop("id")
                elif mutation == "non-object":
                    rows[0] = None
                else:
                    rows[0]["receipt"].pop("samples")
                write_json(root / "results.json", rows)
                result = summarize.summarize(root)
                self.assertFalse(result["validation"]["passed"])
                self.assertFalse(result["large_application_scenarios"]["series"])


class CaptureVerifierTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.repository = self.root / "history"
        self.repository.mkdir()
        self.git("-c", "init.defaultBranch=main", "init", "-q")
        self.workflow = ".github/workflows/compilation-scalability-native.yml"
        self.directory = self.root / "capture"
        self.manifest, rows, _ = write_native_experiment(self.directory)
        # These capture/source-integrity tests use an explicit two-cell test
        # contract. The production workflow's full matrix has independent
        # inventory controls and four-capture integration coverage.
        self.fixture_configuration = copy.deepcopy(self.manifest["configuration"])
        production_matrix_contract = contracts.hosted_matrix_contract

        def fixture_matrix_contract(workflow_hash, committed, producers=contracts.PRODUCERS):
            contract = production_matrix_contract(workflow_hash, committed, producers)
            for origin in ("workflow_values", "producer_defaults"):
                contract[origin] = {key: self.fixture_configuration[key] for key in contract[origin]}
            contract["external_workloads"] = []
            return contract

        patch = mock.patch.object(contracts, "hosted_matrix_contract", side_effect=fixture_matrix_contract)
        patch.start()
        self.addCleanup(patch.stop)
        producer_names = set(self.manifest["producer_sha256"]) | set(contracts.BUILD1A_PRODUCERS)
        paths = {f"{verify.PRODUCER_DIRECTORY}/{name}" for name in producer_names}
        paths.update(contracts.CURRENT_SOURCE_CONTRACT)
        # A synthetic current capture binds real current sources and adds
        # explicitly synthetic release records to the copied native streams.
        # It cannot opt into a historical schema by copying historical hashes.
        sources = {name: (verify.ROOT / name).read_text() for name in paths}
        sources.update({"compiler/probe.cpp": "baseline compiler\n",
                        "tests/CMakeLists.txt": "add_executable(driver driver.cpp)\n",
                        self.workflow: (verify.ROOT / self.workflow).read_text()})
        self.baseline = self.commit(sources, "audited baseline")
        self.revision = self.commit({"compiler/probe.cpp": "measured compiler\n"}, "capture")
        self.manifest.update({
            "schema": "forge.compilation-experiment.v1", "measurement_revision": self.revision,
            "audited_baseline": self.baseline, "native_darwin_arm64": True,
            "run_id": "123", "run_attempt": "2", "git_status": {"returncode": 0, "stdout": ""},
            "source_sha256": dict(contracts.CURRENT_SOURCE_CONTRACT),
            "producer_sha256": {name: hashlib.sha256(sources[f"{verify.PRODUCER_DIRECTORY}/{name}"].encode()).hexdigest()
                                for name in producer_names}})
        (self.directory / "manifest.json").write_text(json.dumps(self.manifest))
        from test_profile_compatibility import release_record
        for row in rows:
            stream = self.directory / "runs" / row["id"] / "stderr.txt"
            profile = next(value for value in map(json.loads, stream.read_text().splitlines())
                           if value.get("schema") == "forge.compilation-profile.v1")
            row["lifetimes"] = release_record(profile)
            stream.write_text(json.dumps(row["lifetimes"]) + "\n" + stream.read_text())
        write_rows(self.directory, rows)
        self.capture = {
            "schema": "forge.compilation-capture.v1", "audited_baseline": self.baseline,
            "measurement_revision": self.revision,
            "run": {"id": 123, "attempt": 2, "head_sha": self.revision,
                    "url": "https://github.com/RecastIR/forge/actions/runs/123", "workflow": self.workflow,
                    "conclusion": "success"},
            "artifact": {"id": 456, "name": f"compilation-scalability-native-{self.revision}-a2",
                         "size_in_bytes": 1, "digest": "sha256:" + "a" * 64,
                         "archive_sha256": "a" * 64,
                         "workflow_run": {"id": 123, "head_sha": self.revision}},
            "provenance": {"workflow_run": "provenance/workflow-run.json", "artifact": "provenance/artifact.json"}}
        write_json(self.directory / "provenance/workflow-run.json", {
            "id": 123, "head_sha": self.revision, "run_attempt": 2, "path": self.workflow,
            "html_url": self.capture["run"]["url"], "status": "completed", "conclusion": "success",
            "repository": {"full_name": "RecastIR/forge"}})
        write_json(self.directory / "provenance/artifact.json", {
            key: value for key, value in self.capture["artifact"].items() if key != "archive_sha256"})
        self.refresh_capture()

    def git(self, *args):
        environment = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                       "GIT_AUTHOR_NAME": "Forge", "GIT_AUTHOR_EMAIL": "forge@example.invalid",
                       "GIT_COMMITTER_NAME": "Forge", "GIT_COMMITTER_EMAIL": "forge@example.invalid"}
        return subprocess.run(["git", "-C", str(self.repository), *args], env=environment,
                              capture_output=True, check=True, text=True,
                              timeout=contracts.GIT_TIMEOUT_SECONDS).stdout.strip()

    def commit(self, files, message):
        for name, text in files.items():
            path = self.repository / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def refresh_capture(self):
        self.capture["retained_file_sha256"] = {
            path.relative_to(self.directory).as_posix(): summarize.digest(path)
            for path in self.directory.rglob("*") if path.is_file() and path.name != "capture.json"}
        (self.directory / "capture.json").write_text(json.dumps(self.capture))

    def inspect(self, target=None):
        return verify.verify_capture(self.directory, self.repository, target)

    def test_historical_sources_ignore_later_working_tree_edits(self):
        (self.repository / "compiler/probe.cpp").write_text("uncommitted later compiler\n")
        (self.repository / verify.PRODUCER_DIRECTORY / "run.py").write_text("uncommitted later producer\n")
        result = self.inspect("HEAD")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["applicability"]["status"], "unchanged")
        self.assertEqual(result["applicability"]["requested_target"], "HEAD")
        self.assertEqual(result["applicability"]["target_revision"], self.revision)
        self.assertTrue(result["historical_integrity"]["products_not_retained"])
        self.assertEqual(result["measurement_outcomes"]["successful_native_cells"], 2)
        self.assertTrue(result["measurement_outcomes"]["native_environment"])

    def test_new_capture_summary_binds_its_workflow_from_history(self):
        with mock.patch.object(summarize, "History", return_value=verify.History(
                self.repository, timeout=contracts.GIT_TIMEOUT_SECONDS)):
            result = summarize.summarize(self.directory)
        self.assertTrue(result["validation"]["passed"], result["validation"]["errors"])
        changed = self.commit({self.workflow: "name: unqualified calibration configuration\n"}, "unknown workflow")
        self.manifest["measurement_revision"] = changed
        write_json(self.directory / "manifest.json", self.manifest)
        with mock.patch.object(summarize, "History", return_value=verify.History(
                self.repository, timeout=contracts.GIT_TIMEOUT_SECONDS)):
            result = summarize.summarize(self.directory)
        self.assertFalse(result["validation"]["passed"])
        self.assertTrue(any("workflow contract" in item["error"] for item in result["validation"]["errors"]))

    def test_integrity_pass_does_not_imply_native_success(self):
        # Actual admission rejections retain completed failed profiles and the
        # matching diagnostic. Missing profiles cannot authorize arbitrary labels.
        import shutil
        shutil.rmtree(self.directory / "runs")
        (self.directory / "wide-1000-input.json").unlink()
        fixture_manifest, _, _ = write_native_experiment(self.directory, workload="large-body-100000")
        self.manifest["configuration"] = fixture_manifest["configuration"]
        self.fixture_configuration = copy.deepcopy(fixture_manifest["configuration"])
        write_json(self.directory / "manifest.json", self.manifest)
        self.refresh_capture()
        result = self.inspect()
        self.assertEqual(result["status"], "passed", result)
        self.assertEqual(result["measurement_outcomes"]["successful_native_cells"], 0)
        self.assertEqual(result["measurement_outcomes"]["status_counts"], {"unsupported": 2})

    def test_native_outcome_contradiction_is_rejected(self):
        path = self.directory / "completion.json"
        completion = json.loads(path.read_text())
        completion["successful_native_cells"] = 0
        path.write_text(json.dumps(completion))
        self.refresh_capture()
        self.assertEqual(self.inspect()["status"], "failed")

    def test_summary_only_source_change_does_not_requalify_or_invalidate(self):
        self.commit({f"{verify.PRODUCER_DIRECTORY}/summarize.py": "# later summary\n",
                     f"{verify.PRODUCER_DIRECTORY}/test_summary.py": "# later tests\n"}, "summary only")
        result = self.inspect("HEAD")
        self.assertEqual(result["historical_integrity"]["status"], "passed")
        self.assertEqual(result["applicability"]["status"], "unchanged")
        changed_revision = self.commit({"tests/CMakeLists.txt": "# test-only registration change\n"},
                                       "build identity change")
        result = self.inspect("HEAD")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["applicability"]["status"], "changed")
        self.assertEqual(result["applicability"]["requested_target"], "HEAD")
        self.assertEqual(result["applicability"]["target_revision"], changed_revision)
        self.assertIn("tests/CMakeLists.txt", result["applicability"]["changed_paths"])

    def test_recorded_workflow_is_in_source_applicability_scope(self):
        self.commit({self.workflow: "name: changed capture configuration\n"}, "workflow changed")
        result = self.inspect("HEAD")
        self.assertEqual(result["historical_integrity"]["status"], "passed")
        self.assertEqual(result["applicability"]["status"], "changed")
        self.assertEqual(result["applicability"]["changed_paths"], [self.workflow])

    def test_missing_revision_and_target_are_incomplete(self):
        missing = "f" * 40
        self.manifest["measurement_revision"] = missing
        (self.directory / "manifest.json").write_text(json.dumps(self.manifest))
        self.capture["measurement_revision"] = self.capture["run"]["head_sha"] = missing
        self.capture["artifact"]["name"] = f"compilation-scalability-native-{missing}-a2"
        self.refresh_capture()
        self.assertEqual(self.inspect()["status"], "incomplete")
        self.manifest["measurement_revision"] = self.revision
        (self.directory / "manifest.json").write_text(json.dumps(self.manifest))
        self.capture["measurement_revision"] = self.capture["run"]["head_sha"] = self.revision
        self.capture["artifact"]["name"] = f"compilation-scalability-native-{self.revision}-a2"
        self.refresh_capture()
        result = self.inspect(missing)
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["historical_integrity"]["status"], "passed")
        self.assertEqual(result["applicability"]["status"], "unknown")
        self.assertEqual(result["applicability"]["requested_target"], missing)
        self.assertIsNone(result["applicability"]["target_revision"])

    def test_missing_retained_record_is_incomplete(self):
        (self.directory / "completion.json").unlink()
        self.assertEqual(self.inspect()["status"], "incomplete")

    def test_raw_per_run_receipt_must_be_retained_and_match_results(self):
        path = next(self.directory.glob("runs/*/receipt.json"))
        row = json.loads(path.read_text())
        row["target"] += 1
        path.write_text(json.dumps(row))
        self.refresh_capture()
        self.assertEqual(self.inspect()["status"], "failed")
        path.unlink()
        self.refresh_capture()
        self.assertEqual(self.inspect()["status"], "incomplete")

    def test_raw_digest_and_committed_producer_mismatches_fail(self):
        manifest_path = self.directory / "manifest.json"
        self.manifest["producer_sha256"]["run.py"] = "0" * 64
        manifest_path.write_text(json.dumps(self.manifest))
        self.assertEqual(self.inspect()["status"], "failed")
        self.refresh_capture()
        result = self.inspect()
        self.assertEqual(result["status"], "failed")
        self.assertIn("committed capture source", result["historical_integrity"]["reason"])

    def test_run_revision_and_ancestry_contradictions_fail(self):
        self.manifest["run_attempt"] = "3"
        (self.directory / "manifest.json").write_text(json.dumps(self.manifest))
        self.refresh_capture()
        self.assertEqual(self.inspect()["status"], "failed")
        self.manifest["run_attempt"] = "2"
        future = self.commit({"compiler/probe.cpp": "future\n"}, "future baseline is not an ancestor")
        self.manifest["audited_baseline"] = self.capture["audited_baseline"] = future
        (self.directory / "manifest.json").write_text(json.dumps(self.manifest))
        self.refresh_capture()
        result = self.inspect()
        self.assertEqual(result["status"], "failed")
        self.assertIn("does not descend", result["historical_integrity"]["reason"])

    def test_hashes_cannot_make_invalid_measurements_pass(self):
        path = self.directory / "results.json"
        rows = json.loads(path.read_text())
        rows[0]["profile"]["stages"][0]["failed"] = True
        path.write_text(json.dumps(rows))
        (self.directory / "runs" / rows[0]["id"] / "receipt.json").write_text(json.dumps(rows[0]))
        self.refresh_capture()
        result = self.inspect()
        self.assertEqual(result["status"], "failed")
        self.assertIn("measurement evidence failed", result["historical_integrity"]["reason"])

    def test_output_is_outside_capture_and_exit_codes_are_distinct(self):
        output = self.root / "verification.json"
        arguments = ["--directory", str(self.directory), "--history", str(self.repository),
                     "--output", str(output)]
        self.assertEqual(verify.main(arguments), 0)
        self.assertEqual(json.loads(output.read_text())["status"], "passed")
        (self.directory / "completion.json").unlink()
        self.assertEqual(verify.main(arguments), 2)
        (self.directory / "completion.json").write_text("changed")
        self.assertEqual(verify.main(arguments), 1)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            verify.main(arguments[:-1] + [str(self.directory / "verification.json")])
        self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    # Keep the existing lightweight CTest entry while exercising all evidence
    # consumers. No native scale matrix or compiler process is launched here.
    try:
        unittest.main(module=None, argv=[sys.argv[0], "test_summary", "test_inventory", "test_observations",
                                         "test_verification", "test_ledger_evidence", "test_calibration_evidence",
                                         "test_profile_compatibility",
                                         "test_validation_budget", "test_profile_validation",
                                         *sys.argv[1:]])
    finally:
        faulthandler.cancel_dump_traceback_later()
