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
        self.assertEqual((result.lifecycle["schema"], result.lifecycle["outcome"]), (lifecycle.SCHEMA, "completed"))
        self.assertEqual(result.lifecycle["cleanup"]["status"], "not-required")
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
        self.assertTrue(result.lifecycle["cleanup"]["required"])
        self.assertEqual(result.lifecycle["cleanup"]["surviving"], [])
        self.assertEqual(result.lifecycle["cleanup"]["status"], "confirmed")
        self.assertFalse(alive(grandchild))
        # Listing which descendants remained needs a process listing; a host that denies one
        # (hosted macOS denies ps) must say so instead of reporting an empty list.
        listing = result.lifecycle["membership_at_completion"]
        if listing["complete"]:
            self.assertIn(grandchild, result.lifecycle["descendants_at_completion"])
        else:
            self.assertNotIn("descendants_at_completion", result.lifecycle)
            self.assertIsNotNone(listing["error"])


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
        self.assertEqual(record["termination"]["window_outcome"], "late-exit")
        self.assertEqual((record["termination"]["ended_by"], record["termination"]["late_status"]),
                         ("guest-after-deadline", 0))

    def test_stall_through_the_diagnostic_window_is_persistence_not_permanence(self):
        _, record = self.expire(child("import time; time.sleep(60)"), timeout=0.5, diagnostic_seconds=0.5)
        termination = record["termination"]
        self.assertEqual((termination["window_outcome"], termination["ended_by"]), ("persisted", "observer"))
        self.assertGreaterEqual(termination["observed_alive_seconds"], 1.0)
        self.assertEqual(record["outcome"], "timeout")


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
    """The capture parent's failure record attributes a failure only when the parent reported it."""

    def launch(self, status, files, stderr=b""):
        import crt_streams

        def parent(command, timeout, cwd, **streams):
            for name, data in files.items():
                (Path(cwd) / name).write_bytes(data)
            return subprocess.CompletedProcess(command, status, b"", stderr)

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

    def classified(self, record):
        return record["failure_record"]["state"], record["attribution"]

    def test_reported_loader_failure(self):
        record = self.launch(1, {"failure": b"category=loader code=0x00000002 detail=create-process\n"})
        self.assertEqual((record["schema"], record["parent_exit"], record["ready"], record["exit_record"]),
                         ("forge.wine-capture-failure.v2", 1, False, False))
        self.assertEqual(record["parent_failure"], "category=loader code=0x00000002 detail=create-process\n")
        self.assertEqual(self.classified(record), ("valid", "capture-parent"))
        self.assertEqual(record["failure_record"]["code"], 2)
        self.assertEqual(record["stderr"]["size"], 0)

    def test_unreported_exit_is_unresolved(self):
        # Without positive evidence the failing component is unknown; it is never attributed to Wine.
        record = self.launch(1, {})
        self.assertEqual((record["parent_exit"], record["ready"], record["parent_failure"]), (1, False, None))
        self.assertEqual(self.classified(record), ("missing", "unresolved"))

    def test_malformed_records_are_unresolved(self):
        for text in (b"category=loader code=0x00000002 detail=create-process",  # no newline: incomplete
                     b"category=loader code=0x2\n", b"category=crash code=0x00000002\n", b"",
                     b"category=loader code=0x00000002\ncategory=usage code=0x00000000\n"):
            with self.subTest(text=text):
                self.assertEqual(self.classified(self.launch(1, {"failure": text})), ("malformed", "unresolved"))

    def test_record_for_another_status_is_inconsistent(self):
        record = self.launch(3, {"failure": b"category=loader code=0x00000002\n"})
        self.assertEqual(self.classified(record), ("inconsistent", "unresolved"))

    def test_leftover_temporary_record_is_an_incomplete_publication(self):
        record = self.launch(2, {"failure.tmp": b"category=oper"})
        self.assertEqual(self.classified(record), ("incomplete-publication", "unresolved"))

    def test_reported_publication_failure_is_attributed_to_the_parent(self):
        stderr = b"failure record not published: create (Win32 5)\r\ncannot open command: command.bin\r\n"
        record = self.launch(3, {}, stderr)
        self.assertEqual(self.classified(record), ("publication-failed", "capture-parent"))
        self.assertEqual((record["failure_record"]["step"], record["failure_record"]["win32_error"]), ("create", 5))

    def test_publication_report_with_a_foreign_status_is_unresolved(self):
        # The parent never exits 0xc0000005; text on stderr alone does not show it reported.
        record = self.launch(0xc0000005, {}, b"failure record not published: write (Win32 112)\n")
        self.assertEqual(self.classified(record), ("publication-failed", "unresolved"))

    def test_missing_readiness_is_a_failure_even_with_status_zero(self):
        record = self.launch(0, {"exit.bin": bytes(4)})
        self.assertEqual((record["parent_exit"], record["ready"], record["exit_record"]), (0, False, True))
        self.assertEqual(self.classified(record), ("missing", "unresolved"))


class FakeJob:
    """Win32 job mechanisms for JobOwner, with injectable faults.

    By default one member (101) is listed before termination and the job is empty
    afterwards, as Windows reports it while the member's exit still lags.
    """

    def __init__(self, unsignalled=(), terminate_error=None, before=None, after=None, open_errors=()):
        self.unsignalled = set(unsignalled)
        self.terminate_error = terminate_error
        self.before = before or lifecycle.Membership((101,), True)
        self.after = after or lifecycle.Membership((), True)
        self.open_errors = list(open_errors)
        self.closed = []
        self.calls = []

    def open_members(self, job):
        return {pid: f"member-{pid}" for pid in self.before.pids}, self.before, self.open_errors

    def terminate_job(self, job, status):
        self.calls.append(("terminate_job", status))
        return self.terminate_error

    def await_handles(self, handles, seconds):
        return {pid: "not signalled" for pid in handles if pid in self.unsignalled}

    def job_processes(self, job):
        return self.after

    def close(self, handle):
        self.closed.append(handle)

    def create_job(self, flags):
        self.calls.append(("create_job", flags))
        return "job"

    def assign(self, job, process):
        self.calls.append(("assign", job))

    def resume(self, process):
        self.calls.append(("resume", process))


class FakeGuest:
    """A tracked guest whose handle is signalled unless it is told to hang."""

    pid = 4242
    _handle = 7

    def __init__(self, hangs=False):
        self.hangs = hangs
        self.killed = False

    def wait(self, timeout):
        if self.hangs:
            raise subprocess.TimeoutExpired("guest", timeout)
        return 0

    def poll(self):
        return None if self.hangs else 0

    def kill(self):
        self.killed = True


class JobCleanup(unittest.TestCase):
    """Windows cleanup postconditions, with the Win32 calls replaced by FakeJob."""

    def owner(self, win32, job="job"):
        owner = lifecycle.JobOwner.__new__(lifecycle.JobOwner)
        owner.win32, owner.job = win32, job
        return owner

    def terminate(self, win32, guest=None):
        record = {"errors": []}
        self.owner(win32).terminate(guest or FakeGuest(), record)
        return record["cleanup"]

    def test_an_emptied_job_list_does_not_confirm_termination(self):
        win32 = FakeJob(unsignalled={101})
        cleanup = self.terminate(win32)
        self.assertEqual((cleanup["surviving"], cleanup["status"]), ([101], "unconfirmed"))
        self.assertEqual(cleanup["unsignalled"], {"101": "not signalled"})
        self.assertEqual(win32.closed, ["member-101"])

    def test_signalled_members_are_confirmed_terminated(self):
        win32 = FakeJob()
        cleanup = self.terminate(win32)
        self.assertEqual((cleanup["surviving"], cleanup["status"]), ([], "confirmed"))
        self.assertEqual(win32.calls, [("terminate_job", lifecycle.TERMINATION_STATUS)])
        self.assertEqual(win32.closed, ["member-101"])

    def test_failed_job_termination_is_unconfirmed(self):
        cleanup = self.terminate(FakeJob(terminate_error=5))
        self.assertEqual(cleanup["status"], "unconfirmed")
        self.assertIn({"operation": "TerminateJobObject", "error": 5}, cleanup["operations"])

    def test_failed_membership_query_is_not_an_empty_job(self):
        failed = lifecycle.Membership((), False, "QueryInformationJobObject query failed (Win32 6)")
        cleanup = self.terminate(FakeJob(after=failed))
        self.assertEqual(cleanup["status"], "unconfirmed")
        self.assertEqual(cleanup["membership"], {"pids": [], "complete": False, "error": failed.error})

    def test_truncated_listing_before_termination_is_unconfirmed(self):
        truncated = lifecycle.Membership((101,), False, "job lists 1 of 65 assigned processes")
        cleanup = self.terminate(FakeJob(before=truncated))
        self.assertEqual(cleanup["status"], "unconfirmed")
        self.assertFalse(cleanup["membership"]["complete"])

    def test_empty_job_with_an_unsignalled_guest_is_unconfirmed(self):
        cleanup = self.terminate(FakeJob(before=lifecycle.Membership((), True)), FakeGuest(hangs=True))
        self.assertEqual((cleanup["guest_terminated"], cleanup["status"]), (False, "unconfirmed"))

    def test_member_that_cannot_be_opened_is_unconfirmed(self):
        cleanup = self.terminate(FakeJob(open_errors=["OpenProcess 101 (Win32 5)"]))
        self.assertEqual(cleanup["status"], "unconfirmed")
        self.assertIn({"operation": "open member", "error": "OpenProcess 101 (Win32 5)"}, cleanup["operations"])

    def test_unowned_guest_is_terminated_directly(self):
        guest = FakeGuest()
        record = {"errors": []}
        self.owner(FakeJob(), job=None).terminate(guest, record)
        self.assertTrue(guest.killed)
        self.assertEqual((record["cleanup"]["method"], record["cleanup"]["status"]), ("TerminateProcess", "confirmed"))

    def test_failed_assignment_releases_the_job_and_leaves_the_guest_unowned(self):
        win32 = FakeJob()
        win32.assign = mock.Mock(side_effect=OSError("assignment refused"))
        owner = self.owner(win32, job=None)
        with self.assertRaises(OSError):
            owner.adopt(FakeGuest())
        self.assertEqual((owner.job, win32.closed), (None, ["job"]))

    def test_failed_resume_keeps_the_job_so_cleanup_terminates_it(self):
        win32 = FakeJob()
        win32.resume = mock.Mock(side_effect=OSError("NtResumeProcess failed"))
        owner = self.owner(win32, job=None)
        with self.assertRaises(OSError):
            owner.adopt(FakeGuest())
        self.assertEqual(owner.job, "job")
        record = {"errors": []}
        owner.terminate(FakeGuest(), record)
        self.assertEqual(record["cleanup"]["method"], "TerminateJobObject")

    def test_close_kills_a_guest_that_was_never_adopted(self):
        guest = FakeGuest(hangs=True)
        self.owner(FakeJob(), job=None).close(guest)
        self.assertTrue(guest.killed)

    def test_truncated_process_list_is_incomplete(self):
        import lifecycle_windows
        import struct
        listed = lifecycle_windows.parse_process_list(struct.pack("<IIQ", 65, 1, 101))
        self.assertEqual((listed.pids, listed.complete), ((101,), False))
        whole = lifecycle_windows.parse_process_list(struct.pack("<IIQQ", 2, 2, 9, 7))
        self.assertEqual((whole.pids, whole.complete), ((7, 9), True))
        self.assertFalse(lifecycle_windows.parse_process_list(b"\0" * 4).complete)


class FaultyOwner(lifecycle.GroupOwner):
    """A POSIX owner whose ownership transition fails after the guest was created."""

    def adopt(self, process):
        raise RuntimeError("ownership transition interrupted")


class ReaderFault:
    """An os module whose read fails, injected only into the observer's reader threads."""

    def __getattr__(self, name):
        return getattr(os, name)

    @staticmethod
    def read(descriptor, size):
        raise ValueError("I/O operation on closed file")


@unittest.skipIf(sys.platform == "win32", "POSIX process-group fault injection")
class CleanupPostconditions(unittest.TestCase):
    """Cleanup, membership and diagnostic failures never produce a successful observation."""

    def setUp(self):
        patcher = mock.patch.object(lifecycle, "CLEANUP_SECONDS", 0.3)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_failed_membership_query_after_completion_is_an_observer_failure(self):
        failed = lifecycle.Membership((), False, "ps exited 1: ")
        with mock.patch.object(lifecycle.GroupOwner, "membership", return_value=failed):
            with self.assertRaises(lifecycle.ObserverFailure) as caught:
                lifecycle.run(child("import sys; sys.exit(5)"), 20, capture_output=True)
        record = caught.exception.lifecycle
        self.assertEqual(caught.exception.kind, "cleanup-unconfirmed")
        self.assertEqual((record["outcome"], record["guest_status"]), ("observer-failure", 5))
        self.assertEqual(record["cleanup"]["status"], "unconfirmed")
        self.assertTrue(any(error.startswith("cleanup unconfirmed") for error in record["errors"]))

    def test_surviving_descendant_after_completion_is_an_observer_failure(self):
        survivor = lifecycle.Membership((999999,), True)
        with mock.patch.object(lifecycle.GroupOwner, "membership", return_value=survivor):
            with self.assertRaises(lifecycle.ObserverFailure) as caught:
                lifecycle.run(child("pass"), 20, capture_output=True)
        record = caught.exception.lifecycle
        self.assertEqual((record["guest_status"], record["descendants_at_completion"]), (0, [999999]))
        self.assertEqual((record["cleanup"]["surviving"], record["cleanup"]["status"]), ([999999], "unconfirmed"))

    def test_cleanup_failure_after_a_timeout_keeps_the_timeout(self):
        failed = lifecycle.Membership((), False, "ps: OSError: unavailable")
        with mock.patch.object(lifecycle.GroupOwner, "membership", return_value=failed):
            with self.assertRaises(lifecycle.LifecycleTimeout) as caught:
                lifecycle.run(child("import time; time.sleep(60)"), 0.5, capture_output=True)
        record = caught.exception.lifecycle
        self.assertEqual((record["outcome"], record["failure_kinds"]), ("timeout", ["deadline", "cleanup-unconfirmed"]))
        self.assertEqual(record["termination"]["ended_by"], "observer")
        self.assertTrue(record["process_terminated"])

    def test_failed_snapshot_keeps_the_timeout_and_cleanup(self):
        with mock.patch.object(lifecycle.GroupOwner, "snapshot", side_effect=RuntimeError("snapshot broke")):
            with self.assertRaises(lifecycle.LifecycleTimeout) as caught:
                lifecycle.run(child("import time; time.sleep(60)"), 0.5, capture_output=True)
        record = caught.exception.lifecycle
        self.assertEqual(record["diagnostic_errors"], ["snapshot: RuntimeError: snapshot broke"])
        self.assertEqual((record["cleanup"]["status"], record["failure_kinds"]), ("confirmed", ["deadline"]))

    def test_stream_reader_failure_is_an_observer_failure_not_eof(self):
        with mock.patch.object(lifecycle, "os", ReaderFault()):
            with self.assertRaises(lifecycle.ObserverFailure) as caught:
                lifecycle.run(child("print('x')"), 20, capture_output=True)
        record = caught.exception.lifecycle
        self.assertEqual(caught.exception.kind, "stream-reader")
        self.assertIsNone(record["streams"]["stdout"]["eof_seconds"])
        self.assertIn("stdout: ValueError: I/O operation on closed file", record["errors"])

    def test_exception_during_ownership_transition_terminates_the_guest(self):
        with mock.patch.object(lifecycle, "owner_class", return_value=FaultyOwner):
            with self.assertRaises(lifecycle.ObserverFailure) as caught:
                lifecycle.run(child("import time; time.sleep(60)"), 20, capture_output=True)
        record = caught.exception.lifecycle
        self.assertEqual((caught.exception.kind, record["outcome"]), ("ownership", "observer-failure"))
        self.assertEqual(record["errors"], ["adopt: ownership transition interrupted"])
        self.assertFalse(alive(record["pid"]))

    def test_failed_process_listing_is_an_incomplete_membership(self):
        owner = lifecycle.GroupOwner()
        owner.group = 1
        failures = [subprocess.CompletedProcess(["ps"], 1, "", "ps: unavailable"), OSError("no ps"),
                    PermissionError(1, "Operation not permitted"),
                    subprocess.CompletedProcess(["ps"], 0, "garbage\n", "")]
        for failure in failures:
            with (self.subTest(failure=failure), mock.patch.object(lifecycle.GroupOwner, "occupied", return_value=True),
                  mock.patch.object(lifecycle.subprocess, "run", side_effect=[failure])):
                membership = owner.membership()
                self.assertFalse(membership.complete)
                self.assertFalse(membership.confirmed_empty)

    def test_terminated_but_unreaped_members_are_not_survivors(self):
        owner = lifecycle.GroupOwner()
        owner.group = 77
        listing = subprocess.CompletedProcess(["ps"], 0, "  77    77 Z\n  78    77 S\n  79    80 S\n", "")
        with (mock.patch.object(lifecycle.GroupOwner, "occupied", return_value=True),
              mock.patch.object(lifecycle.subprocess, "run", return_value=listing)):
            self.assertEqual(owner.membership(), lifecycle.Membership((78,), True))

    def test_kernel_confirms_an_empty_group_without_a_process_listing(self):
        owner = lifecycle.GroupOwner()
        owner.group = 77
        with (mock.patch.object(lifecycle.GroupOwner, "occupied", return_value=False),
              mock.patch.object(lifecycle.subprocess, "run", side_effect=AssertionError("ps must not run"))):
            self.assertTrue(owner.membership().confirmed_empty)

    def test_failed_kernel_probe_is_an_incomplete_membership(self):
        owner = lifecycle.GroupOwner()
        owner.group = 77
        with (mock.patch.object(lifecycle.GroupOwner, "occupied", return_value="killpg(0): PermissionError: denied"),
              mock.patch.object(lifecycle.subprocess, "run", side_effect=AssertionError("ps must not run"))):
            membership = owner.membership()
        self.assertEqual(membership, lifecycle.Membership((), False, "killpg(0): PermissionError: denied"))

    def test_kernel_probe_reports_a_real_group(self):
        guest = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True)
        owner = lifecycle.GroupOwner()
        owner.group = guest.pid
        try:
            self.assertIs(owner.occupied(), True)
        finally:
            guest.kill()
            guest.wait()
        self.assertIs(owner.occupied(), False)

    def test_denied_process_listing_still_completes_and_cleans_up(self):
        # Hosted macOS runners deny ps. Completion must still be confirmed by the kernel, and a
        # surviving descendant must still be terminated with confirmed cleanup.
        denied = PermissionError(1, "Operation not permitted")
        with mock.patch.object(lifecycle.subprocess, "run", side_effect=denied):
            result = lifecycle.run(child("import sys; sys.stdout.write('ok'); sys.exit(3)"), 20, capture_output=True)
            self.assertEqual((result.returncode, result.stdout), (3, b"ok"))
            self.assertEqual(result.lifecycle["cleanup"]["status"], "not-required")

            result = lifecycle.run(child(SPAWN_GRANDCHILD) + ["devnull", "exit"], 20, capture_output=True)
        grandchild = int(result.stderr)
        self.assertEqual(result.lifecycle["membership_at_completion"]["complete"], False)
        self.assertEqual(result.lifecycle["cleanup"]["status"], "confirmed")
        self.assertFalse(alive(grandchild))

    def test_retention_failure_does_not_raise(self):
        with tempfile.NamedTemporaryFile() as blocker, mock.patch("sys.stderr") as stderr:
            self.assertIsNone(lifecycle.retain({"phase": "awaiting-exit"}, "x", Path(blocker.name) / "under-a-file"))
        self.assertIn("could not retain", "".join(call.args[0] for call in stderr.write.call_args_list))


class MinidumpFiles(unittest.TestCase):
    def test_failed_dump_removes_empty_and_partial_files(self):
        import lifecycle_windows

        win32 = lifecycle_windows.Win32.__new__(lifecycle_windows.Win32)
        for payload in (b"", b"partial dump"):
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as directory:
                def fail_write(process, pid, descriptor, *options):
                    os.write(descriptor, payload)
                    return 0

                writer = mock.Mock(side_effect=fail_write)
                dbghelp = mock.Mock(MiniDumpWriteDump=writer)
                msvcrt = mock.Mock(get_osfhandle=lambda descriptor: descriptor)
                with (mock.patch.object(lifecycle_windows.ctypes, "WinDLL", return_value=dbghelp, create=True),
                      mock.patch.object(lifecycle_windows.ctypes, "get_last_error", return_value=0x80070005,
                                        create=True), mock.patch.dict(sys.modules, {"msvcrt": msvcrt})):
                    result = win32.minidump(1, 4242, Path(directory))
                writer.assert_called_once()
                self.assertEqual(result, {"error": 0x80070005})
                self.assertEqual(list(Path(directory).iterdir()), [])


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
        modules = {module["name"].lower(): module for module in guest["modules"]}
        ntdll = modules["ntdll.dll"]["identity"]
        self.assertEqual((ntdll["name"], ntdll["machine"]), ("ntdll.dll", "x64"))
        self.assertRegex(ntdll["codeview"]["guid"], r"^[0-9A-F]{8}(-[0-9A-F]{4}){3}-[0-9A-F]{12}$")
        self.assertTrue(snapshot["host"]["version"])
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
        import msvcrt

        win32 = lifecycle_windows.Win32()
        handle = win32.kernel32.OpenProcess(lifecycle_windows.PROCESS_INSPECT, False, os.getpid())
        self.assertTrue(handle)
        try:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                protected = root / "read-only.dmp"
                protected.write_bytes(b"existing file")
                # DbgHelp can dump the current process despite a restricted process handle.
                # Instead force a real write failure with a valid read-only file handle.
                with protected.open("rb") as source:
                    destination = msvcrt.get_osfhandle(source.fileno())
                    with mock.patch.object(msvcrt, "get_osfhandle", return_value=destination):
                        result = win32.minidump(handle, os.getpid(), root / "dumps")
                self.assertIn("error", result)
                self.assertNotEqual(result["error"], 0)
                self.assertEqual(protected.read_bytes(), b"existing file")
                self.assertEqual(list((root / "dumps").iterdir()), [])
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
