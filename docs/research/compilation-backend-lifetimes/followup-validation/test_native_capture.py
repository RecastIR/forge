"""Deterministic controls for bounded native capture; no native compiler needed."""
from pathlib import Path
import signal
import sys
import tempfile
import unittest
from unittest.mock import patch

import native_capture as native


def successful_row(cell):
    counts = {name: 100 for name in native.observation.COUNTERS}
    return {**cell, "status": "passed", "profile": {"counts": counts},
            "output_sha256": ("a" if cell["role"] == "baseline" else "b") * 64,
            "metrics": {"wall_seconds": 1.0, "parent_backend_start_rss_bytes": None},
            "execution": {"status": "not-run-compilation-only"} if cell["family"] == "dense" else {
                "status": "passed", "expected_exit_status": native.expected_exit(cell["family"], cell["target"])}}


class NativeCapture(unittest.TestCase):
    def test_fixed_complete_alternating_plan(self):
        cells = native.plan()
        self.assertEqual(len(cells), 40)
        self.assertEqual(len({cell["id"] for cell in cells}), 40)
        self.assertEqual([(cell["role"], cell["optimization"], cell["repetition"]) for cell in cells[:8]], [
            ("baseline", "O0", 1), ("candidate", "O0", 1), ("baseline", "O2", 1), ("candidate", "O2", 1),
            ("candidate", "O2", 2), ("baseline", "O2", 2), ("candidate", "O0", 2), ("baseline", "O0", 2)])
        for family, target in native.WORKLOADS:
            selected = [cell for cell in cells if cell["family"] == family and cell["target"] == target]
            self.assertEqual(len(selected), 8)
            self.assertEqual({cell["mode"] for cell in selected}, {"native"})

    def test_reviewed_scalar_observations_and_dense_exclusion(self):
        self.assertEqual([native.expected_exit(family, target) for family, target in native.WORKLOADS],
                         [245, 132, None, 208, 29])
        with self.assertRaises(ValueError):
            native.expected_exit("recursive", 1000)
        with self.assertRaises(ValueError):
            native.expected_exit("wide", 1000000)

    def test_macho_identity_is_separate_from_execution_and_counts(self):
        baseline, candidate = [successful_row(cell) for cell in native.plan()[:2]]
        result = native.compare_pair(baseline, candidate)
        self.assertEqual(result["status"], "passed")
        self.assertFalse(result["native_executable_bytes_identical"])
        self.assertTrue(result["complete_count_vectors_equal"])
        self.assertTrue(result["finite_execution_observations_match"])
        candidate["profile"]["counts"]["final_executable_bytes"] += 4096
        result = native.compare_pair(baseline, candidate)
        self.assertEqual(result["status"], "passed")
        self.assertFalse(result["complete_count_vectors_equal"])
        candidate["profile"]["counts"]["recovered_instructions"] += 1
        self.assertEqual(native.compare_pair(baseline, candidate)["status"], "failed")

    def test_matching_failures_cannot_qualify_a_pair(self):
        baseline, candidate = [successful_row(cell) for cell in native.plan()[:2]]
        for row in (baseline, candidate):
            row["execution"] = {"status": "failed", "expected_exit_status": 245}
        self.assertEqual(native.compare_pair(baseline, candidate)["status"], "failed")
        for row in (baseline, candidate):
            row["status"] = "timeout"
        result = native.compare_pair(baseline, candidate)
        self.assertEqual(result["status"], "failed")
        self.assertNotIn("finite_execution_observations_match", result)

    def test_failed_groups_keep_identity_and_denominator(self):
        rows = [{**cell, "status": "not-run-total-experiment-budget"} for cell in native.plan()]
        report = native.summary(rows)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["successful_compilations"], 0)
        self.assertEqual(len(report["pairs"]), 20)
        self.assertEqual(len(report["groups"]), 10)
        for group in report["groups"]:
            self.assertIn(group["workload"], {f"{family}-{target}" for family, target in native.WORKLOADS})
            self.assertIn(group["optimization"], {"O0", "O2"})
            self.assertEqual(group["requested_pairs"], 2)
            self.assertEqual(group["successful_pairs"], 0)
            self.assertEqual(group["paired_candidate_minus_baseline"], {})

    def test_complete_finite_execution_denominator(self):
        report = native.summary([successful_row(cell) for cell in native.plan()])
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["successful_compilations"], 40)
        self.assertEqual(report["successful_finite_executions"], 32)
        self.assertEqual(report["successful_pairs"], 20)
        self.assertFalse(report["native_guest_qualification"])
        self.assertEqual(sum(pair["compilation_only"] for pair in report["pairs"]), 4)

    def test_no_samples_does_not_invent_overlap_measurement(self):
        stages = [{"stage": name, "start_unix_ns": start, "end_unix_ns": start + 10,
                   "parent_rss_start_bytes": 1000, "parent_lifetime_peak_rss_end_bytes": 2000,
                   "wall_seconds": 0.1} for name, start in (("code_generation", 10), ("native_linking", 30))]
        profile = {"stages": stages, "counts": {"final_executable_bytes": 100}}
        receipt = {"samples": [], "wall_seconds": 0.3, "sampled_process_group_peak_rss_bytes": 0,
                   "sampled_work_directory_peak_logical_bytes": 0,
                   "sampled_work_directory_peak_allocated_bytes": 0, "sampler_wall_seconds": 0.01}
        result = native.metrics(profile, receipt)
        self.assertIsNone(result["backend_interval_sampled_group_peak_rss_bytes"])
        self.assertIsNone(result["backend_interval_multiple_process_peak_rss_bytes"])
        self.assertEqual(result["backend_interval_multiple_process_sample_count"], 0)
        receipt["samples"] = [{"scan_start_unix_ns": 12, "scan_end_unix_ns": 13, "rss_bytes": 3500, "processes": 2},
                              {"scan_start_unix_ns": 19, "scan_end_unix_ns": 31, "rss_bytes": 5000, "processes": 3}]
        result = native.metrics(profile, receipt)
        self.assertEqual(result["backend_interval_multiple_process_peak_rss_bytes"], 3500)
        self.assertEqual(result["backend_interval_multiple_process_sample_count"], 1)
        self.assertEqual(result["parent_backend_start_rss_bytes"], 1000)

    def test_missing_metrics_stay_unavailable(self):
        self.assertEqual(native.stats([None, None]), {"median": None, "min": None, "max": None,
                                                   "available": 0, "requested": 2})

    def test_real_bounded_execution_checks_exit_and_streams(self):
        # Test the receipt path using tiny local processes, not an ARM64 claim.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            program = root / "program"
            cell = native.plan()[0]
            for index, body in enumerate(("raise SystemExit(245)", "raise SystemExit(125)",
                                          "print('unexpected'); raise SystemExit(245)")):
                program.write_text("#!" + sys.executable + "\n" + body + "\n")
                program.chmod(0o755)
                row = {**cell, "id": "execution-" + str(index)}
                result = native.execute(root, row, program)
                self.assertEqual(result["status"], "passed" if index == 0 else "failed")
                self.assertEqual(result["receipt"]["argv"], [str(program)])
                self.assertEqual(result["receipt"]["cleanup"]["status"], "no-nonterminal-members")
                self.assertEqual(result["receipt"]["cleanup"]["errors"], [])

    def test_preflight_timeout_kills_its_process_group(self):
        result = native.command([sys.executable, "-c", "import time; time.sleep(10)"], timeout=0.05)
        self.assertTrue(result["timed_out"])
        self.assertEqual(result["returncode"], -signal.SIGKILL)
        with self.assertRaises(ValueError):
            native.succeeded(result, "bounded build")

    def test_preflight_failure_retains_command_output(self):
        result = native.command([sys.executable, "-c", "import sys; sys.stderr.write('failure detail'); sys.exit(1)"])
        with self.assertRaises(ValueError) as raised:
            native.succeeded(result, "input generation")
        self.assertEqual(raised.exception.command_receipt, result)
        self.assertEqual(raised.exception.command_receipt["stderr"], "failure detail")

    def test_execution_sampling_error_cannot_pass(self):
        real_measure = native.measure
        def measurement_with_error(*args, **kwargs):
            receipt = real_measure(*args, **kwargs)
            receipt["sampling_errors"].append("injected process scan error")
            return receipt
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            program = root / "program"
            program.write_text("#!" + sys.executable + "\nraise SystemExit(245)\n")
            program.chmod(0o755)
            with patch.object(native, "measure", side_effect=measurement_with_error):
                result = native.execute(root, native.plan()[0], program)
            self.assertEqual(result["receipt"]["returncode"], 245)
            self.assertEqual(result["status"], "failed")
            self.assertTrue(any("sampling errors" in error for error in result["validation_errors"]))

    def test_build_configuration_rejects_changed_ownership_or_mode(self):
        root, directory = Path("/source"), Path("/source/build/release")
        cache = {"CMAKE_HOME_DIRECTORY": str(root), "CMAKE_CACHEFILE_DIR": str(directory),
                 "CMAKE_BUILD_TYPE": "Release", "FORGE_ENABLE_SANITIZERS": "OFF",
                 "BUILD_TESTING": "ON", "FORGE_BUILD_CLI": "ON", "CMAKE_CXX_COMPILER": "/tools/clang++",
                 "CMAKE_TOOLCHAIN_FILE": str(directory / "conan/conan_toolchain.cmake")}
        result = native.configuration(cache, root, directory)
        self.assertEqual(result["CMAKE_TOOLCHAIN_FILE"], "<build>/conan/conan_toolchain.cmake")
        for key, value in (("CMAKE_HOME_DIRECTORY", "/candidate"), ("CMAKE_CACHEFILE_DIR", "/other-build"),
                           ("CMAKE_BUILD_TYPE", "Debug"), ("FORGE_ENABLE_SANITIZERS", "ON"),
                           ("BUILD_TESTING", "OFF"), ("FORGE_BUILD_CLI", "OFF")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                native.configuration({**cache, key: value}, root, directory)


if __name__ == "__main__":
    unittest.main()
