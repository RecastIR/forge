"""Hermetic research harness tests; no large workloads or native builds."""
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest import mock

import calibrate
import measure
import run
import workloads


class WorkloadTests(unittest.TestCase):
    def test_deterministic_source_and_graphs(self):
        for family in workloads.FAMILIES:
            with self.subTest(family=family):
                spec = workloads.Workload(family, 1000)
                first = workloads.generate(spec)
                self.assertEqual(first, workloads.generate(spec))
                source, manifest = first
                self.assertEqual(source.count(".seh_proc "), manifest["catalogue_functions"])
                self.assertEqual(source.count(".seh_endproc"), manifest["catalogue_functions"])
                self.assertGreater(manifest["expected_reachable_instructions"], 0)
                if family == "independent":
                    self.assertEqual(manifest["expected_reachable_functions"], 1)
                    self.assertGreater(manifest["catalogue_functions"], 1)
                else:
                    self.assertEqual(manifest["expected_reachable_functions"], manifest["catalogue_functions"])
                self.assertEqual(source.count("    call "), manifest["expected_call_edges"])

    def test_independent_controls(self):
        _, small = workloads.generate(workloads.Workload("dense", 1000, functions=8, fanout=2, body=4))
        _, full = workloads.generate(workloads.Workload("dense", 1000, functions=8, body=4))
        self.assertEqual(small["expected_call_edges"], 13)
        self.assertEqual(full["expected_call_edges"], 28)
        self.assertGreater(full["expected_reachable_instructions"], small["expected_reachable_instructions"])

    def test_invalid_parameters(self):
        for spec in (workloads.Workload("absent", 1000), workloads.Workload("wide", -1),
                     workloads.Workload("branches", 1000, functions=2),
                     workloads.Workload("recursive", 1000, functions=1),
                     workloads.Workload("dense", 1000, functions=100000),
                     workloads.Workload("wide", 1000, functions=100000, body=100000),
                     workloads.Workload("branches", 1000, body=25000000),
                     workloads.Workload("large-body", 1000, body=25000000),
                     workloads.Workload("data", 1000, data_bytes=-1)):
            with self.assertRaises(ValueError):
                workloads.generate(spec)

    def test_independent_pe_inventory_rejects_corruption(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "input.exe"
            path.write_bytes(b"MZ")
            with self.assertRaisesRegex(ValueError, "truncated"):
                workloads.pe_inventory(path)
            data = bytearray(512)
            data[:2] = b"MZ"
            struct.pack_into("<I", data, 0x3c, 0x80)
            data[0x80:0x84] = b"PE\0\0"
            struct.pack_into("<HHI", data, 0x84, 0x8664, 1, 0)
            struct.pack_into("<H", data, 0x94, 240)
            struct.pack_into("<H", data, 0x98, 0x20b)
            struct.pack_into("<8sIIII", data, 0x188, b".text", 100, 0x1000, 1000, 512)
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "section exceeds"):
                workloads.pe_inventory(path)


class MeasureTests(unittest.TestCase):
    def test_cpu_time_formats(self):
        self.assertEqual(measure.cpu_seconds("00:01.25"), 1.25)
        self.assertEqual(measure.cpu_seconds("02:03:04"), 7384)
        self.assertEqual(measure.cpu_seconds("1-00:00:01"), 86401)

    def test_darwin_process_rows_convert_units_and_preserve_commands(self):
        output = (" 42 1 42 128 00:01.25 S /usr/bin/python\n"
                  " 43 42 42 256 1-00:00:01 R /tmp/path with spaces/program\n")
        with mock.patch.object(measure.platform, "system", return_value="Darwin"), \
                mock.patch.object(measure.subprocess, "run") as process:
            process.return_value.stdout = output
            rows = measure.process_rows()
        self.assertEqual(rows, [
            {"pid": 42, "ppid": 1, "pgid": 42, "rss_bytes": 131072, "cpu_seconds": 1.25,
             "state": "S", "command": "/usr/bin/python", "identity": "42"},
            {"pid": 43, "ppid": 42, "pgid": 42, "rss_bytes": 262144, "cpu_seconds": 86401,
             "state": "R", "command": "/tmp/path with spaces/program", "identity": "43"},
        ])
        process.assert_called_once_with(
            ["/bin/ps", "-axo", "pid=,ppid=,pgid=,rss=,time=,stat=,comm="],
            capture_output=True, text=True, check=True, timeout=5)

    def test_darwin_observation_denial_is_not_an_empty_process_table(self):
        denied = PermissionError(1, "Operation not permitted", "/bin/ps")
        with mock.patch.object(measure.platform, "system", return_value="Darwin"), \
                mock.patch.object(measure.subprocess, "run", side_effect=denied):
            with self.assertRaises(PermissionError) as raised:
                measure.process_rows()
        self.assertIs(raised.exception, denied)


class QualificationTests(unittest.TestCase):
    def fixture(self):
        receipt = {"pid": 42, "returncode": 0, "stop_reason": None, "wall_seconds": 1.0,
                   "sampling_errors": [], "sampled_process_group_peak_rss_bytes": 100,
                   "samples": [{"unix_ns": 15, "rss_bytes": 100}]}
        profile = {"schema": "forge.compilation-profile.v1", "pid": 42, "success": True,
                   "stages": [{"stage": "compilation", "complete": True, "failed": False,
                               "start_unix_ns": 10, "end_unix_ns": 20, "wall_seconds": 1.0,
                               "parent_lifetime_peak_rss_end_bytes": 80}],
                   "counts": {"catalogue_functions": 2, "recovered_functions": 2,
                              "recovered_instructions": 10, "call_graph_edges": 1,
                              "recovered_basic_blocks": 2, "recovered_code_bytes": 30,
                              "llvm_instructions": 200, "serialized_ir_bytes": 3000}}
        expected = {"catalogue_functions": 2, "expected_reachable_functions": 2,
                    "expected_reachable_instructions": 10, "expected_call_edges": 1}
        return receipt, profile, expected

    def test_valid_profile_uses_recovered_counts(self):
        receipt, profile, expected = self.fixture()
        result = run.qualify(receipt, json.dumps(profile), expected)
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["amplification"]["llvm_instructions_per_guest_instruction"], 20)
        self.assertEqual(result["amplification"]["rss_estimate_bytes_per_recovered_instruction"], 10)

    def test_stale_profile_or_lost_procedure_does_not_pass(self):
        for mutation in ("pid", "recovered", "missing", "success"):
            receipt, profile, expected = self.fixture()
            if mutation == "pid":
                profile["pid"] = 43
            elif mutation == "recovered":
                profile["counts"]["recovered_functions"] = 1
            elif mutation == "success":
                profile["success"] = False
            text = "" if mutation == "missing" else json.dumps(profile)
            result = run.qualify(receipt, text, expected)
            self.assertEqual(result["status"], "measurement-error")
            self.assertTrue(result["validation_errors"])

    def test_timeout_never_fabricates_counts(self):
        receipt, _, expected = self.fixture()
        receipt.update({"stop_reason": "timeout", "returncode": -9})
        result = run.qualify(receipt, "", expected)
        self.assertEqual(result["status"], "timeout")
        self.assertIsNone(result["profile"])


class CalibrationTests(unittest.TestCase):
    def test_each_round_has_all_configurations(self):
        for repetition in range(4):
            self.assertEqual(set(calibrate.order(repetition)), set(calibrate.CONFIGURATIONS))

    def test_incomplete_series_has_no_overhead_ratio(self):
        rows = [{"configuration": calibrate.configuration(profile, sampling),
                 "status": "passed", "wall_seconds": 1.0, "compiler_cpu_seconds": .5}
                for profile, sampling in calibrate.CONFIGURATIONS for _ in range(3)]
        complete = calibrate.summarize(rows, 3)
        self.assertEqual(complete["ratios"]["combined_effect"]["wall_seconds_median_ratio"], 1)
        rows[0]["status"] = "timeout"
        incomplete = calibrate.summarize(rows, 3)
        self.assertIsNone(incomplete["ratios"]["combined_effect"]["wall_seconds_median_ratio"])


if __name__ == "__main__":
    unittest.main()
