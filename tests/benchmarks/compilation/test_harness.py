"""Hermetic research harness tests; no large workloads or native builds."""
import errno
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

    def cleanup_receipt(self, *, timed_out=True, signal_error=None, observation_error=None,
                        initial_signal_error=None, terminal_state=None, memory_limit=None):
        parent = {"pid": 42, "ppid": 1, "pgid": 42, "rss_bytes": 4096, "cpu_seconds": .1,
                  "state": "R", "command": "compiler", "identity": "42"}
        child = {**parent, "pid": 43, "ppid": 42, "identity": "43", "rss_bytes": 8192,
                 "state": "U", "cpu_seconds": 20}
        process = mock.Mock(pid=42, returncode=None)
        usage = mock.Mock(ru_utime=.25, ru_stime=.05, ru_maxrss=4096)
        scans = [[parent], [{**parent, "rss_bytes": 0}], [{**parent, "rss_bytes": 0}]] if timed_out else [[parent]]
        waits = [(0, 0, None), (0, 0, None), (42, 9, usage)] if timed_out else [(42, 0, usage)]
        terminal = [{**child, "state": terminal_state}] if terminal_state else []
        observations = iter([*scans, observation_error or [child], terminal])
        signals = ([initial_signal_error] if timed_out else []) + [signal_error]
        clock = [0.0]

        def observe():
            clock[0] += .1
            result = next(observations)
            if isinstance(result, Exception):
                raise result
            return result

        def sleep(seconds):
            clock[0] += seconds

        with tempfile.TemporaryDirectory() as temporary, \
                mock.patch.object(measure.subprocess, "Popen", return_value=process), \
                mock.patch.object(measure, "process_rows", side_effect=observe), \
                mock.patch.object(measure.os, "wait4", side_effect=waits), \
                mock.patch.object(measure.os, "killpg", side_effect=signals) as kill, \
                mock.patch.object(measure.time, "monotonic", side_effect=lambda: clock[0]), \
                mock.patch.object(measure.time, "time_ns", side_effect=lambda: int(clock[0] * 10**9)), \
                mock.patch.object(measure.time, "sleep", side_effect=sleep):
            receipt = measure.measure(["compiler"], Path(temporary) / "run",
                                      timeout=10 if memory_limit else .05, memory_limit=memory_limit)
        # Cleanup observations are not compiler samples or evidence of a larger peak.
        self.assertEqual([sample["rss_bytes"] for sample in receipt["samples"]],
                         [4096, 0, 0] if timed_out else [4096])
        self.assertEqual(receipt["sampled_process_group_peak_rss_bytes"], 4096)
        self.assertEqual([row["pid"] for row in receipt["processes"]], [42])
        self.assertEqual(receipt["processes"][0]["cpu_seconds"], .1)
        self.assertEqual(receipt["wait4"]["user_seconds"], .25)
        self.assertEqual(receipt["wait4"]["system_seconds"], .05)
        self.assertAlmostEqual(receipt["wall_seconds"], .3 if timed_out else .1)
        self.assertAlmostEqual(receipt["sampler_wall_seconds"], .3 if timed_out else .1)
        self.assertEqual(receipt["returncode"], -9 if timed_out else 0)
        stop_reason = ("sampled-memory-budget" if memory_limit else "timeout") if timed_out else None
        self.assertEqual(receipt["stop_reason"], stop_reason)
        return receipt, kill

    def test_signaled_group_drains_without_redundant_signal(self):
        for terminal_state in (None, "Z", "X"):
            with self.subTest(terminal_state=terminal_state):
                receipt, kill = self.cleanup_receipt(terminal_state=terminal_state)
                self.assertFalse(receipt["sampling_errors"])
                cleanup = receipt["cleanup"]
                self.assertTrue(cleanup["group_kill_sent"])
                self.assertEqual(cleanup["status"], "no-nonterminal-members")
                self.assertEqual(len(cleanup["observations"]), 2)
                self.assertEqual(cleanup["observations"][0]["members"][0]["state"], "U")
                expected_states = [terminal_state] if terminal_state else []
                self.assertEqual([row["state"] for row in cleanup["observations"][1]["members"]], expected_states)
                self.assertAlmostEqual(cleanup["wall_seconds"], .22)
                self.assertAlmostEqual(receipt["cleanup_wall_seconds"], .22)
                kill.assert_called_once_with(42, measure.signal.SIGKILL)

    def test_memory_guard_uses_the_same_accepted_signal_drain(self):
        receipt, kill = self.cleanup_receipt(memory_limit=1024)
        self.assertTrue(receipt["cleanup"]["group_kill_sent"])
        self.assertFalse(receipt["sampling_errors"])
        kill.assert_called_once_with(42, measure.signal.SIGKILL)

    def test_normal_cleanup_group_exit_between_scan_and_signal(self):
        receipt, kill = self.cleanup_receipt(
            timed_out=False, signal_error=ProcessLookupError(errno.ESRCH, "No such process"))
        self.assertFalse(receipt["sampling_errors"])
        self.assertFalse(receipt["cleanup"]["group_kill_sent"])
        self.assertEqual(receipt["cleanup"]["status"], "gone-before-cleanup-signal")
        kill.assert_called_once_with(42, measure.signal.SIGKILL)

    def test_initial_timeout_signal_esrch_does_not_claim_an_accepted_kill(self):
        receipt, kill = self.cleanup_receipt(
            initial_signal_error=ProcessLookupError(errno.ESRCH, "No such process"))
        self.assertFalse(receipt["cleanup"]["group_kill_sent"])
        self.assertEqual(receipt["sampling_errors"], ["descendants survived the compiler root"])
        self.assertEqual(kill.call_args_list, [mock.call(42, measure.signal.SIGKILL)] * 2)

    def test_live_child_after_normal_root_exit_remains_an_error(self):
        receipt, kill = self.cleanup_receipt(timed_out=False)
        self.assertEqual(receipt["cleanup"]["status"], "live-descendants")
        self.assertEqual(receipt["sampling_errors"], ["descendants survived the compiler root"])
        kill.assert_called_once_with(42, measure.signal.SIGKILL)

    def test_cleanup_signal_errors_remain_fatal(self):
        for error in (PermissionError(errno.EPERM, "Operation not permitted"),
                      OSError(errno.EIO, "Input/output error")):
            with self.subTest(error=error):
                receipt, kill = self.cleanup_receipt(timed_out=False, signal_error=error)
                self.assertEqual(receipt["cleanup"]["status"], "signal-error")
                self.assertEqual(receipt["sampling_errors"], [str(error)])
                kill.assert_called_once_with(42, measure.signal.SIGKILL)

    def test_cleanup_observation_error_is_not_group_disappearance(self):
        for error in (ProcessLookupError(errno.ESRCH, "process-table observation failed"),
                      PermissionError(errno.EPERM, "process-table observation denied")):
            with self.subTest(error=error):
                receipt, kill = self.cleanup_receipt(observation_error=error)
                self.assertEqual(receipt["sampling_errors"], [str(error)])
                self.assertEqual(receipt["cleanup"]["status"], "observation-error")
                self.assertEqual(receipt["cleanup"]["observations"][0]["error"], str(error))
                kill.assert_called_once_with(42, measure.signal.SIGKILL)

    def test_zero_rss_nonterminal_member_exhausts_drain_deadline(self):
        member = {"pid": 43, "ppid": 1, "pgid": 42, "rss_bytes": 0, "cpu_seconds": .1,
                  "state": "U", "command": "child", "identity": "43"}
        clock = [0.0]

        def sleep(seconds):
            clock[0] += seconds

        with mock.patch.object(measure, "process_rows", return_value=[member]), \
                mock.patch.object(measure.os, "killpg") as kill, \
                mock.patch.object(measure.time, "monotonic", side_effect=lambda: clock[0]), \
                mock.patch.object(measure.time, "sleep", side_effect=sleep):
            cleanup = measure.cleanup_group(42, True)
        self.assertEqual(cleanup["status"], "drain-deadline")
        self.assertEqual(cleanup["errors"], ["signaled process group did not drain within cleanup deadline"])
        self.assertGreater(len(cleanup["observations"]), 1)
        self.assertTrue(all(row["members"][0]["state"] == "U" for row in cleanup["observations"]))
        self.assertEqual(cleanup["wall_seconds"], 2.0)
        kill.assert_not_called()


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
