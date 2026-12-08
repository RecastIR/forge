"""Lifecycle-observer contracts, exercised with real child processes.

The same tests run in CTest on the development host (POSIX process groups) and on
the Windows reference job (Job objects), where `WindowsSnapshot` also runs.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lifecycle  # noqa: E402


def child(source):
    return [sys.executable, "-c", textwrap.dedent(source)]


def alive(pid):
    if sys.platform == "win32":
        import ctypes
        handle = ctypes.windll.kernel32.OpenProcess(0x1000 | 0x00100000, False, pid)  # QUERY_LIMITED | SYNCHRONIZE
        if not handle:
            return False
        try:
            return ctypes.windll.kernel32.WaitForSingleObject(handle, 0) == 0x102  # WAIT_TIMEOUT
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    # A zombie still answers signal 0; ps reports it as exited.
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(state) and not state.startswith("Z")


# Prints the grandchild's PID, then exits or sleeps as the test chooses.
SPAWN_GRANDCHILD = """
    import subprocess, sys, time
    keep = sys.argv[1] == "keep-pipe"
    grandchild = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
                                  stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  stdout=sys.stdout if keep else subprocess.DEVNULL)
    sys.stderr.write(f"{grandchild.pid}\\n")
    sys.stderr.flush()
    if sys.argv[2] == "sleep":
        time.sleep(60)
"""


class Completion(unittest.TestCase):
    def test_normal_termination_returns_observation(self):
        result = lifecycle.run(child("import sys; sys.stdout.write('ok'); sys.exit(3)"), 20, capture_output=True)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (3, b"ok", b""))
        self.assertEqual(result.lifecycle["phase"], "completed")
        self.assertEqual(result.lifecycle["guest_status"], 3)
        events = [entry["event"] for entry in result.lifecycle["observations"]]
        self.assertEqual(events[:3], ["created", "running", "exited"])
        self.assertEqual(events.count("eof"), 2)

    def test_guest_failure_keeps_its_status(self):
        result = lifecycle.run(child("import sys; sys.stderr.write('bad'); sys.exit(7)"), 20, capture_output=True)
        self.assertEqual((result.returncode, result.stderr), (7, b"bad"))
        self.assertEqual(result.lifecycle["errors"], [])

    def test_file_redirection_completes_on_exit(self):
        with tempfile.TemporaryFile() as output:
            result = lifecycle.run(child("print('x')"), 20, stdout=output, stderr=subprocess.DEVNULL)
            output.seek(0)
            self.assertEqual(output.read().strip(), b"x")
        self.assertEqual(result.lifecycle["redirection"], {"stdout": "handle", "stderr": "null"})
        self.assertEqual(result.lifecycle["streams"], {})

    def test_launcher_failure_is_not_a_guest_observation(self):
        with self.assertRaises(OSError):
            lifecycle.run([str(Path(tempfile.gettempdir()) / "forge-missing-reference.exe")], 5, capture_output=True)

    def test_descendants_left_after_completion_are_terminated(self):
        result = lifecycle.run(child(SPAWN_GRANDCHILD) + ["devnull", "exit"], 20, capture_output=True)
        grandchild = int(result.stderr)
        self.assertEqual(result.returncode, 0)
        self.assertIn(grandchild, result.lifecycle["descendants_at_completion"])
        self.assertEqual(result.lifecycle["cleanup"]["surviving"], [])
        self.assertFalse(alive(grandchild))


class Deadlines(unittest.TestCase):
    def expire(self, argv, timeout=1.5, **options):
        with self.assertRaises(lifecycle.LifecycleTimeout) as caught:
            lifecycle.run(argv, timeout, capture_output=True, **options)
        record = caught.exception.lifecycle
        self.assertTrue(record["process_terminated"])
        self.assertIsNone(record["guest_status"], "a terminated guest has no observed exit status")
        self.assertIsInstance(caught.exception, subprocess.TimeoutExpired)
        return caught.exception, record

    def test_complete_output_then_delayed_termination(self):
        error, record = self.expire(child("""
            import os, sys, time
            sys.stdout.write("done"); sys.stdout.flush()
            os.close(1); os.close(2)
            time.sleep(60)
        """))
        self.assertEqual(record["phase"], "awaiting-exit")
        self.assertEqual(error.output, b"done")
        self.assertEqual(record["open_streams"], [])
        self.assertIsNotNone(record["streams"]["stdout"]["eof_seconds"])

    def test_partial_output_then_timeout(self):
        error, record = self.expire(child("""
            import sys, time
            sys.stdout.write("par" + "tial"); sys.stdout.flush()
            time.sleep(60)
        """))
        self.assertEqual(record["phase"], "awaiting-exit-and-eof")
        self.assertEqual(error.output, b"partial")
        self.assertEqual(record["streams"]["stdout"]["size"], 7)
        self.assertNotIn("partial", json.dumps(record), "records hold digests, never stream bytes")

    def test_parent_exit_with_inherited_pipe_is_attributed(self):
        error, record = self.expire(child(SPAWN_GRANDCHILD) + ["keep-pipe", "exit"])
        grandchild = int(error.stderr)
        self.assertEqual(record["phase"], "awaiting-eof-after-exit")
        self.assertEqual(record["open_streams"], ["stdout"])
        self.assertIn("exited", [entry["event"] for entry in record["observations"]])
        self.assertEqual(record["cleanup"]["surviving"], [])
        self.assertFalse(alive(grandchild))
        self.assertIn("eof-after-cleanup", [entry["event"] for entry in record["observations"]])

    def test_timeout_cleanup_terminates_surviving_descendants(self):
        error, record = self.expire(child(SPAWN_GRANDCHILD) + ["devnull", "sleep"])
        grandchild = int(error.stderr)
        self.assertEqual(record["phase"], "awaiting-exit-and-eof")
        self.assertEqual(record["cleanup"]["surviving"], [])
        self.assertFalse(alive(grandchild))

    def test_late_termination_stays_a_failure(self):
        error, record = self.expire(child("import time; time.sleep(1.5)"), timeout=0.5, diagnostic_seconds=10)
        events = [entry["event"] for entry in record["observations"]]
        self.assertIn("late-exit", events)
        self.assertLess(events.index("deadline"), events.index("late-exit"))


class Retention(unittest.TestCase):
    def test_retained_record_is_written_and_summarized(self):
        record = {"schema": lifecycle.SCHEMA, "phase": "awaiting-exit", "command": ["guest.exe", "11"],
                  "process_terminated": True, "last_observation": "terminated"}
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.dict(os.environ, {lifecycle.EVIDENCE_VARIABLE: directory}), \
                mock.patch("sys.stderr") as stderr:
            path = lifecycle.retain(record, "file-11")
            self.assertEqual(json.loads(path.read_text()), record)
            self.assertTrue(path.name.startswith("file-11-"))
        self.assertIn("awaiting-exit", "".join(call.args[0] for call in stderr.write.call_args_list))

    def test_without_a_directory_only_the_log_summary_is_produced(self):
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch("sys.stderr"):
            os.environ.pop(lifecycle.EVIDENCE_VARIABLE, None)
            self.assertIsNone(lifecycle.retain({"phase": "completed", "command": ["a"]}, "x"))

    def test_negative_diagnostic_window_is_rejected(self):
        with mock.patch.dict(os.environ, {lifecycle.DIAGNOSTIC_VARIABLE: "-1"}):
            with self.assertRaises(ValueError):
                lifecycle.run(child("pass"), 5)


class CaptureParentAttribution(unittest.TestCase):
    """The Wine capture parent's own failure record separates its failures from Wine's."""

    def launch(self, status, files):
        import crt_streams

        def parent(command, timeout, cwd, **streams):
            for name, data in files.items():
                (Path(cwd) / name).write_bytes(data)
            return subprocess.CompletedProcess(command, status, b"", b"")

        with tempfile.TemporaryDirectory() as evidence, \
                mock.patch.dict(os.environ, {"FORGE_LIFECYCLE_EVIDENCE": evidence}), \
                mock.patch.object(lifecycle, "run", side_effect=parent), mock.patch("sys.stderr"):
            with self.assertRaises(crt_streams.CaptureParentFailure) as caught:
                crt_streams.launch(Path("/input/case.exe"), ["24"], "wine64", capture_output=True)
            retained = [json.loads(path.read_text()) for path in Path(evidence).iterdir()]
        self.assertEqual(retained, [caught.exception.record])
        self.assertTrue(str(caught.exception).startswith(
            "Wine capture parent failed before reporting case.exe ['24']: exit "))
        return caught.exception.record

    def test_reported_loader_failure(self):
        record = self.launch(1, {"failure": b"category=loader code=0x00000002 detail=create-process"})
        self.assertEqual((record["schema"], record["parent_exit"], record["ready"], record["exit_record"]),
                         ("forge.wine-capture-failure.v1", 1, False, False))
        self.assertEqual(record["parent_failure"], "category=loader code=0x00000002 detail=create-process")
        self.assertEqual(record["stderr"]["size"], 0)

    def test_unreported_exit_is_attributed_below_the_parent(self):
        record = self.launch(1, {})
        self.assertEqual((record["parent_exit"], record["ready"], record["parent_failure"]), (1, False, None))

    def test_missing_readiness_is_a_failure_even_with_status_zero(self):
        record = self.launch(0, {"exit.bin": bytes(4)})
        self.assertEqual((record["parent_exit"], record["ready"], record["exit_record"]), (0, False, True))


class FakeJob:
    """Win32 job mechanisms for JobOwner.terminate, with a member whose exit lags its job listing."""

    def __init__(self, unsignalled):
        self.unsignalled = unsignalled
        self.closed = []

    def open_members(self, job):
        return {101: "member-101"}

    def terminate_job(self, job, status):
        return None

    def await_handles(self, handles, seconds):
        return [pid for pid in handles if pid in self.unsignalled]

    def job_processes(self, job):
        return []  # The job no longer lists the member.

    def close(self, handle):
        self.closed.append(handle)


class FakeGuest:
    def wait(self, timeout):
        return 0


class JobCleanup(unittest.TestCase):
    def terminate(self, win32):
        owner = lifecycle.JobOwner.__new__(lifecycle.JobOwner)
        owner.win32, owner.job = win32, "job"
        record = {"errors": []}
        owner.terminate(FakeGuest(), record)
        return record

    def test_an_emptied_job_list_does_not_confirm_termination(self):
        win32 = FakeJob(unsignalled={101})
        record = self.terminate(win32)
        self.assertEqual(record["cleanup"]["surviving"], [101])
        self.assertEqual(win32.closed, ["member-101"])

    def test_signalled_members_are_confirmed_terminated(self):
        win32 = FakeJob(unsignalled=set())
        record = self.terminate(win32)
        self.assertEqual((record["cleanup"]["surviving"], record["errors"]), ([], []))
        self.assertEqual(win32.closed, ["member-101"])


@unittest.skipUnless(sys.platform == "win32", "Windows snapshot mechanism")
class WindowsSnapshot(unittest.TestCase):
    def test_stalled_guest_threads_are_located(self):
        error, record = Deadlines.expire(self, child("import time; time.sleep(60)"))
        snapshot = record["snapshot"]
        pid = error.lifecycle["pid"]
        self.assertEqual(snapshot["exit_code"], "still-active")
        self.assertIn(pid, snapshot["job_processes"])
        guest = snapshot["processes"][str(pid)]
        self.assertTrue(guest["threads"])
        self.assertTrue(any(thread.get("rip", "").lower().startswith("ntdll.dll+") for thread in guest["threads"]),
                        guest["threads"])
        self.assertIn("ntdll.dll", [name.lower() for name in guest["modules"]])
        self.assertTrue(snapshot["host_cpu"]["busiest"])
        self.assertEqual(record["cleanup"]["method"], "TerminateJobObject")

    def test_descendant_threads_are_located(self):
        error, record = Deadlines.expire(self, child(SPAWN_GRANDCHILD) + ["devnull", "sleep"])
        grandchild = int(error.stderr)
        self.assertIn(grandchild, record["snapshot"]["job_processes"])
        self.assertTrue(record["snapshot"]["processes"][str(grandchild)]["threads"])

    def test_private_guest_never_produces_a_dump(self):
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.dict(os.environ, {lifecycle.DUMP_VARIABLE: directory}):
            _, record = Deadlines.expire(self, child("import time; time.sleep(60)"), private=True)
            self.assertNotIn("minidump", json.dumps(record["snapshot"]))
            self.assertEqual(list(Path(directory).iterdir()), [])
            error, record = Deadlines.expire(self, child("import time; time.sleep(60)"))
            guest = record["snapshot"]["processes"][str(error.lifecycle["pid"])]
            self.assertGreater(guest["minidump"]["size"], 0)

    def test_failed_dump_leaves_no_file(self):
        import lifecycle_windows
        win32 = lifecycle_windows.Win32()
        # A SYNCHRONIZE-only handle cannot be read, so the dump must fail.
        handle = win32.kernel32.OpenProcess(0x00100000, False, os.getpid())
        self.assertTrue(handle)
        try:
            with tempfile.TemporaryDirectory() as directory:
                result = win32.minidump(handle, os.getpid(), Path(directory))
                self.assertIn("error", result)
                self.assertEqual(list(Path(directory).iterdir()), [])
        finally:
            win32.close(handle)

    def test_failed_job_assignment_kills_the_suspended_guest(self):
        import lifecycle_windows
        with mock.patch.object(lifecycle_windows.Win32, "assign", side_effect=OSError("assignment refused")):
            with self.assertRaises(lifecycle.ObserverFailure) as caught:
                lifecycle.run(child("import time; time.sleep(60)"), 30, capture_output=True)
        record = caught.exception.lifecycle
        self.assertEqual((record["cleanup"]["method"], record["process_terminated"]), ("TerminateProcess", True))
        self.assertEqual(record["errors"], ["adopt: assignment refused"])


if __name__ == "__main__":
    unittest.main()
