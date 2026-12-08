"""Run one reference process and observe its lifecycle phases separately.

`subprocess.run` reports a deadline as one undifferentiated timeout. It cannot say
whether the guest was still running, had exited while another handle kept a pipe
open, or had produced its output but not finished terminating. On Windows it also
kills only the direct child and then drains the pipes without a deadline.

`run` keeps these completion conditions apart:

1. guest termination: the process object is signalled;
2. stream completion: each captured pipe reached EOF without a reader error;
3. exit status: read only from a process that terminated by itself;
4. descendant cleanup: every process the guest created is owned by a Windows Job
   object (or a POSIX process group), and its termination is confirmed;
5. observer success: none of the above failed.

Cleanup is confirmed only when every termination operation succeeded, every tracked
process is known to have terminated, and a membership query succeeded and found the
ownership boundary empty. A failed query is never read as an empty one. A POSIX
descendant that leaves the process group (setsid or setpgid) is outside the boundary
and cannot be observed; Windows Job objects have no such escape for descendants
created after assignment.

A missed deadline always raises `LifecycleTimeout`, a `subprocess.TimeoutExpired`,
and never returns an observation. Unconfirmed cleanup after an otherwise complete
observation raises `ObserverFailure`. Both carry a `forge.reference-lifecycle.v2`
record, which keeps the primary classification and every later failure. The record
holds stream lengths and digests but never stream bytes, so it is safe to retain
for cases whose output is private. Version 1 records stay readable; they lack the
cleanup status, termination summary and module identities.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from typing import NamedTuple


SCHEMA = "forge.reference-lifecycle.v2"
READABLE_SCHEMAS = ("forge.reference-lifecycle.v1", SCHEMA)
# Exit status written by the observer when it terminates a job. Distinct from every
# expected guest status in the reference fixtures.
TERMINATION_STATUS = 0xF0
CLEANUP_SECONDS = 5.0
EVIDENCE_VARIABLE = "FORGE_LIFECYCLE_EVIDENCE"
DIAGNOSTIC_VARIABLE = "FORGE_LIFECYCLE_DIAGNOSTIC_SECONDS"
DUMP_VARIABLE = "FORGE_LIFECYCLE_DUMPS"
SUMMARY_KEYS = ("phase", "outcome", "failure_kinds", "process_terminated", "last_observation", "parent_exit",
                "ready", "parent_failure")


class Membership(NamedTuple):
    """The processes inside an ownership boundary, as one query observed them.

    `complete` is False when the query failed or could not list every member; the
    listed `pids` are then a lower bound and an empty list proves nothing.
    """

    pids: tuple
    complete: bool
    error: object = None

    @property
    def confirmed_empty(self):
        return self.complete and not self.pids and self.error is None

    def summary(self):
        return {"pids": sorted(self.pids), "complete": self.complete, "error": self.error}


class LifecycleTimeout(subprocess.TimeoutExpired):
    """The deadline expired before the guest terminated and its streams completed."""

    def __init__(self, cmd, timeout, output, stderr, lifecycle):
        super().__init__(cmd, timeout, output, stderr)
        self.lifecycle = lifecycle

    def __str__(self):
        return f"{super().__str__()} [{self.lifecycle['phase']}]"


class ObserverFailure(RuntimeError):
    """The observer could not establish ownership, observation or cleanup of the guest.

    `kind` is the first failure: `ownership`, `stream-reader` or `cleanup-unconfirmed`.
    The record's `guest_status` keeps a status the guest did report.
    """

    def __init__(self, message, lifecycle, kind="ownership"):
        super().__init__(message)
        self.lifecycle = lifecycle
        self.kind = kind


def digest(data):
    return {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


class StreamReader:
    """Drain one pipe on its own thread and record when EOF arrived."""

    def __init__(self, name, pipe, start):
        self.name = name
        self.pipe = pipe
        self.start = start
        self.chunks = []
        self.eof_at = None
        self.error = None
        self.thread = threading.Thread(target=self._drain, name=f"lifecycle-{name}", daemon=True)
        self.thread.start()

    def _drain(self):
        try:
            while True:
                chunk = os.read(self.pipe.fileno(), 65536)
                if not chunk:
                    break
                self.chunks.append(chunk)
            self.eof_at = time.monotonic() - self.start
        except Exception as error:  # Any reader failure is an observation failure, never EOF.
            self.error = f"{type(error).__name__}: {error}"

    def join(self, seconds):
        self.thread.join(max(0.0, seconds))
        return not self.thread.is_alive()

    @property
    def finished(self):
        return not self.thread.is_alive()

    def data(self):
        return b"".join(self.chunks)

    def summary(self):
        return {"eof_seconds": self.eof_at, "error": self.error, **digest(self.data())}


def environment_seconds(name, default):
    value = os.environ.get(name)
    if value is None:
        return default
    seconds = float(value)
    if seconds < 0:
        raise ValueError(f"{name} must not be negative")
    return seconds


def run(argv, timeout, stdin=None, stdout=None, stderr=None, capture_output=False, private=False,
        diagnostic_seconds=None, cwd=None, env=None):
    """Run argv to completion within timeout seconds, as subprocess.run would.

    Returns a CompletedProcess whose `lifecycle` attribute holds the phase timings.
    Raises LifecycleTimeout or ObserverFailure; a launch failure (for example a
    missing executable) propagates as the original OSError.
    """
    if capture_output:
        if stdout is not None or stderr is not None:
            raise ValueError("capture_output cannot be combined with stdout or stderr")
        stdout = stderr = subprocess.PIPE
    if diagnostic_seconds is None:
        diagnostic_seconds = environment_seconds(DIAGNOSTIC_VARIABLE, 0.0)

    owner = owner_class()()
    start = time.monotonic()
    process = owner.spawn(argv, stdin=stdin, stdout=stdout, stderr=stderr, cwd=cwd, env=env)
    readers = []
    try:
        record = {"schema": SCHEMA, "command": [str(arg) for arg in argv], "pid": process.pid,
                  "platform": sys.platform, "timeout_seconds": timeout, "private": private,
                  "ownership": owner.boundary(),
                  "redirection": {"stdout": redirection(stdout), "stderr": redirection(stderr)},
                  "observations": [], "errors": []}

        def observe(event, **detail):
            record["observations"].append({"event": event, "seconds": round(time.monotonic() - start, 6), **detail})

        observe("created")
        adopt(owner, process, record, observe, argv)
        observe("running")

        readers.extend(StreamReader(name, pipe, start)
                       for name, pipe in (("stdout", process.stdout), ("stderr", process.stderr)) if pipe is not None)
        deadline = start + timeout
        exit_at = wait_for_exit(process, deadline)
        if exit_at is not None:
            observe("exited", status=process.returncode & 0xffffffff)
        for reader in readers:
            if reader.join(deadline - time.monotonic()):
                observe("eof", stream=reader.name)

        if exit_at is not None and all(reader.finished for reader in readers):
            return complete(owner, process, record, readers, observe, argv, private, exit_at - start)
        expire(owner, process, record, readers, observe, argv, timeout, private, diagnostic_seconds, start,
               exit_at is not None)
    finally:
        # Every exit, including an observer error, releases the pipe ends and the job.
        release(process, readers)
        owner.close(process)


def adopt(owner, process, record, observe, argv):
    """Establish ownership of the suspended (Windows) or newly grouped (POSIX) guest.

    Any failure, not only an OSError, leaves the guest outside the boundary: it is
    terminated directly before ObserverFailure is raised.
    """
    try:
        owner.adopt(process)
    except Exception as error:
        record["errors"].append(f"adopt: {error}")
        observe("ownership-failed")
        owner.terminate(process, record)
        observe("terminated" if process.poll() is not None else "termination-unconfirmed")
        finalize(record, process, [], "observer-failure", ["ownership"])
        raise ObserverFailure(f"could not own {argv[0]}: {error}", record, "ownership") from error


def complete(owner, process, record, readers, observe, argv, private, exited_seconds):
    """The guest exited and every stream reached EOF: verify the boundary is empty."""
    record["phase"] = "completed"
    record["guest_status"] = process.returncode & 0xffffffff
    record["termination"] = {"deadline_expired": False, "diagnostic_window_seconds": None,
                             "window_outcome": "not-observed", "late_status": None,
                             "ended_by": "guest-before-deadline", "observed_alive_seconds": round(exited_seconds, 6)}
    failures = reader_failures(record, readers)

    membership = owner.membership()
    if membership.confirmed_empty:
        record["cleanup"] = {"required": False, "status": "not-required", "membership": membership.summary()}
    else:
        # The guest's own observation is complete; its descendants are not part of it,
        # but they must not outlive it.
        record["membership_at_completion"] = membership.summary()
        if membership.pids:
            record["descendants_at_completion"] = sorted(membership.pids)
            record["snapshot"] = diagnose(record, "snapshot", owner.snapshot, process, private)
        owner.terminate(process, record)
        record["cleanup"]["required"] = True
        observe("descendants-terminated" if record["cleanup"]["status"] == "confirmed" else "cleanup-unconfirmed")
    if record["cleanup"]["status"] == "unconfirmed":
        failures.append("cleanup-unconfirmed")
        record["errors"].append(f"cleanup unconfirmed: {cleanup_detail(record['cleanup'])}")

    finalize(record, process, readers, "observer-failure" if failures else "completed", failures)
    if failures:
        message = {"stream-reader": "stream observation failed", "cleanup-unconfirmed": "cleanup is unconfirmed"}
        raise ObserverFailure(f"{message[failures[0]]} for {argv[0]}", record, failures[0])
    outputs = {reader.name: reader.data() for reader in readers}
    result = subprocess.CompletedProcess(argv, process.returncode, outputs.get("stdout"), outputs.get("stderr"))
    result.lifecycle = record
    return result


def expire(owner, process, record, readers, observe, argv, timeout, private, diagnostic_seconds, start,
           exited_before_deadline):
    """The deadline expired. Attribute it before anything changes the process state."""
    open_streams = [reader.name for reader in readers if not reader.finished]
    if not exited_before_deadline:
        record["phase"] = "awaiting-exit-and-eof" if open_streams else "awaiting-exit"
    else:
        record["phase"] = "awaiting-eof-after-exit"
    record["open_streams"] = open_streams
    observe("deadline", phase=record["phase"])
    record["snapshot"] = diagnose(record, "snapshot", owner.snapshot, process, private)
    observe("snapshot")

    termination = record["termination"] = {
        "deadline_expired": True, "diagnostic_window_seconds": diagnostic_seconds or None,
        "window_outcome": "not-observed", "late_status": None, "ended_by": None, "observed_alive_seconds": None}
    if exited_before_deadline:
        termination["ended_by"] = "guest-before-deadline"
    elif diagnostic_seconds:
        # Observation only: a late termination is recorded but never accepted.
        late = wait_for_exit(process, time.monotonic() + diagnostic_seconds)
        if late is not None:
            observe("late-exit", status=process.returncode & 0xffffffff)
            termination.update(window_outcome="late-exit", late_status=process.returncode & 0xffffffff,
                               ended_by="guest-after-deadline", observed_alive_seconds=round(late - start, 6))
        else:
            observe("diagnostic-window-expired", seconds_waited=diagnostic_seconds)
            termination["window_outcome"] = "persisted"
            record["late_snapshot"] = diagnose(record, "late_snapshot", owner.snapshot, process, private)

    alive_at_cleanup = process.poll() is None
    if alive_at_cleanup:
        termination["observed_alive_seconds"] = round(time.monotonic() - start, 6)
    owner.terminate(process, record)
    record["cleanup"]["required"] = True
    terminated = process.poll() is not None
    observe("terminated" if terminated else "termination-unconfirmed")
    if alive_at_cleanup:
        termination["ended_by"] = "observer" if terminated else "unconfirmed"
    for reader in readers:
        if reader.join(CLEANUP_SECONDS):
            observe("eof-after-cleanup", stream=reader.name)
        else:
            observe("eof-unobserved-after-cleanup", stream=reader.name)

    failures = ["deadline", *reader_failures(record, readers)]
    if record["cleanup"]["status"] == "unconfirmed":
        failures.append("cleanup-unconfirmed")
        record["errors"].append(f"cleanup unconfirmed: {cleanup_detail(record['cleanup'])}")
    finalize(record, process, readers, "timeout", failures)
    outputs = {reader.name: reader.data() for reader in readers}
    raise LifecycleTimeout(argv, timeout, outputs.get("stdout"), outputs.get("stderr"), record)


def reader_failures(record, readers):
    failed = [reader for reader in readers if reader.error]
    for reader in failed:
        record["errors"].append(f"{reader.name}: {reader.error}")
    return ["stream-reader"] if failed else []


def cleanup_detail(cleanup):
    failed = [f"{op['operation']}: {op['error']}" for op in cleanup.get("operations", []) if op.get("error")]
    detail = {"surviving": cleanup.get("surviving"), "guest_terminated": cleanup.get("guest_terminated"),
              "membership": cleanup.get("membership"), "operations": failed}
    return json.dumps(detail, sort_keys=True, default=str)


def diagnose(record, label, function, *arguments):
    """Collect diagnostic evidence; a failure is recorded and never replaces the outcome."""
    try:
        return function(*arguments)
    except Exception as error:
        message = f"{label}: {type(error).__name__}: {error}"
        record.setdefault("diagnostic_errors", []).append(message)
        return {"error": message}


def release(process, readers):
    """Close the observer's pipe ends that no reader thread still uses.

    A reader still blocked after cleanup (recorded as eof-unobserved-after-cleanup)
    keeps its end: closing a descriptor under a blocked read would let the number
    be reused while the thread still reads from it.
    """
    in_use = {id(reader.pipe) for reader in readers if not reader.finished}
    for pipe in (process.stdin, process.stdout, process.stderr):
        if pipe is not None and id(pipe) not in in_use:
            pipe.close()


def redirection(stream):
    if stream is subprocess.PIPE:
        return "pipe"
    if stream is None:
        return "inherited"
    if stream is subprocess.DEVNULL:
        return "null"
    if stream is subprocess.STDOUT:
        return "stdout"
    return "handle"


def wait_for_exit(process, deadline):
    """Return the time the process was seen terminated, or None at the deadline."""
    try:
        process.wait(max(0.0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        return None
    return time.monotonic()


def await_guest(process, cleanup):
    """Wait, bounded, for the tracked guest itself; record whether it terminated."""
    try:
        process.wait(CLEANUP_SECONDS)
        cleanup["guest_terminated"] = True
    except subprocess.TimeoutExpired:
        cleanup["guest_terminated"] = False


def settle(cleanup, membership, extra_pending=()):
    """Derive the cleanup status from its operations, tracked processes and membership."""
    cleanup["membership"] = membership.summary()
    cleanup["surviving"] = sorted(set(membership.pids) | set(extra_pending))
    confirmed = (cleanup.get("guest_terminated") and membership.confirmed_empty and not extra_pending
                 and not any(op.get("error") for op in cleanup["operations"]))
    cleanup["status"] = "confirmed" if confirmed else "unconfirmed"


def finalize(record, process, readers, outcome, failure_kinds):
    record["outcome"] = outcome
    record["failure_kinds"] = failure_kinds
    record["process_terminated"] = process.poll() is not None
    record.setdefault("guest_status", None)
    record["streams"] = {reader.name: reader.summary() for reader in readers}
    last = record["observations"][-1] if record["observations"] else None
    record["last_observation"] = last["event"] if last else None
    return record


def owner_class():
    return JobOwner if sys.platform == "win32" else GroupOwner


class GroupOwner:
    """POSIX ownership: the guest leads a new session, so its group can be killed.

    The boundary is the process group. A descendant that creates its own session or
    group escapes it and is neither listed nor terminated.
    """

    def __init__(self):
        self.group = None

    @staticmethod
    def boundary():
        return {"mechanism": "process-group",
                "limitation": "descendants that call setsid or setpgid leave the observed boundary"}

    def spawn(self, argv, **streams):
        return subprocess.Popen(argv, start_new_session=True, **streams)

    def adopt(self, process):
        self.group = process.pid

    def occupied(self):
        """Ask the kernel whether any process in the group remains: True, False or an error.

        Signal 0 performs only the existence and permission checks; ESRCH means the group is empty.
        """
        try:
            os.killpg(self.group, 0)
        except ProcessLookupError:
            return False
        except OSError as error:
            return f"killpg(0): {type(error).__name__}: {error}"
        return True

    def membership(self):
        """List the live members of the group; a zombie has terminated and is excluded.

        The kernel confirms an empty group. ps only lists an occupied one, so a host that denies
        ps (hosted macOS runners report `/bin/ps: Operation not permitted`) can still confirm
        cleanup, while an occupied group it cannot list stays incomplete.
        """
        if self.group is None:
            return Membership((), False, "no process group was established")

        occupied = self.occupied()
        if occupied is False:
            return Membership((), True)
        if occupied is not True:
            return Membership((), False, occupied)

        try:
            listed = subprocess.run(["ps", "-A", "-o", "pid=,pgid=,stat="], capture_output=True, text=True,
                                    timeout=5)
        except (OSError, subprocess.TimeoutExpired) as error:
            return Membership((), False, f"ps: {type(error).__name__}: {error}")
        if listed.returncode != 0:
            return Membership((), False, f"ps exited {listed.returncode}: {listed.stderr.strip()[:200]}")
        pids = []
        for line in listed.stdout.splitlines():
            fields = line.split()
            if len(fields) < 3 or not fields[0].isdigit() or not fields[1].isdigit():
                return Membership(tuple(pids), False, f"unparseable ps line: {line[:200]!r}")
            if int(fields[1]) == self.group and not fields[2].startswith("Z"):
                pids.append(int(fields[0]))
        return Membership(tuple(sorted(pids)), True)

    def snapshot(self, process, private):
        return {"exit_status": process.poll(), "members": self.membership().summary()}

    def terminate(self, process, record):
        import signal
        cleanup = record["cleanup"] = {"method": "SIGKILL process group", "group": self.group, "operations": []}
        if self.group is None:
            cleanup["method"] = "SIGKILL guest"
            cleanup["operations"].append(kill(process, "kill"))
        else:
            try:
                os.killpg(self.group, signal.SIGKILL)
                cleanup["operations"].append({"operation": "killpg", "error": None})
            except ProcessLookupError:
                cleanup["operations"].append({"operation": "killpg", "error": None, "result": "no members"})
            except OSError as error:
                cleanup["operations"].append({"operation": "killpg", "error": str(error)})
        await_guest(process, cleanup)
        deadline = time.monotonic() + CLEANUP_SECONDS
        membership = self.membership()
        while not membership.confirmed_empty and time.monotonic() < deadline:
            time.sleep(0.05)
            membership = self.membership()
        settle(cleanup, membership)

    def close(self, process):
        # Mirror KILL_ON_JOB_CLOSE: no member outlives the observation, even after an observer error.
        import signal
        try:
            if self.group is not None:
                os.killpg(self.group, signal.SIGKILL)
            elif process.poll() is None:
                process.kill()
        except OSError:
            pass


def kill(process, operation):
    try:
        process.kill()
        return {"operation": operation, "error": None}
    except OSError as error:
        return {"operation": operation, "error": str(error)}


class JobOwner:
    """Windows ownership: the guest starts suspended and is resumed inside a job.

    KILL_ON_JOB_CLOSE ties every descendant's lifetime to the job handle, so a
    grandchild cannot outlive the observation while holding an inherited pipe.
    """

    CREATE_SUSPENDED = 0x00000004
    KILL_ON_JOB_CLOSE = 0x00002000

    def __init__(self):
        from lifecycle_windows import Win32
        self.win32 = Win32()
        self.job = None

    @staticmethod
    def boundary():
        return {"mechanism": "job-object", "limitation": None}

    def spawn(self, argv, **streams):
        return subprocess.Popen(argv, creationflags=self.CREATE_SUSPENDED, **streams)

    def adopt(self, process):
        job = self.win32.create_job(self.KILL_ON_JOB_CLOSE)
        try:
            # Popen keeps the process handle with full access in its private _handle.
            self.win32.assign(job, int(process._handle))
        except BaseException:
            # The guest is outside the job, so terminate() must kill it directly.
            self.win32.close(job)
            raise
        self.job = job
        self.win32.resume(int(process._handle))

    def membership(self):
        if self.job is None:
            return Membership((), False, "no job was established")
        return self.win32.job_processes(self.job)

    def snapshot(self, process, private):
        dumps = os.environ.get(DUMP_VARIABLE)
        dump_directory = Path(dumps) if dumps and not private else None
        return self.win32.snapshot(int(process._handle), process.pid, self.job, dump_directory)

    def terminate(self, process, record):
        cleanup = record["cleanup"] = {"operations": []}
        if self.job is None:
            # The guest never ran inside a job: it is still suspended, or was never resumed.
            cleanup["method"] = "TerminateProcess"
            cleanup["operations"].append(kill(process, "TerminateProcess"))
            await_guest(process, cleanup)
            settle(cleanup, Membership((), True))
            return
        cleanup["method"] = "TerminateJobObject"
        # Opened before termination: an emptied job list does not mean its members have exited.
        members, listed, open_errors = self.win32.open_members(self.job)
        pending = {}
        try:
            error = self.win32.terminate_job(self.job, TERMINATION_STATUS)
            cleanup["operations"].append({"operation": "TerminateJobObject", "error": error})
            await_guest(process, cleanup)
            pending = self.win32.await_handles(members, CLEANUP_SECONDS)
        finally:
            for handle in members.values():
                self.win32.close(handle)
        cleanup["members_before"] = listed.summary()
        for message in open_errors:
            cleanup["operations"].append({"operation": "open member", "error": message})
        if pending:
            cleanup["unsignalled"] = {str(pid): reason for pid, reason in sorted(pending.items())}
        final = self.win32.job_processes(self.job)
        if not listed.complete:
            # A member missing from the first listing was never tracked by a handle.
            final = Membership(final.pids, False, final.error or f"listing before termination: {listed.error}")
        settle(cleanup, final, pending)

    def close(self, process):
        try:
            if self.job is not None:
                self.win32.close(self.job)
                self.job = None
            elif process.poll() is None:
                # Never adopted: a suspended guest would otherwise outlive the observer.
                process.kill()
                process.wait(CLEANUP_SECONDS)
        except (OSError, subprocess.TimeoutExpired):
            pass


def retain(record, label, directory=None):
    """Persist a lifecycle record where CI retains it, and summarize it in the log.

    The directory defaults to FORGE_LIFECYCLE_EVIDENCE; without either, only the
    one-line summary is written to stderr. A record that cannot be written returns
    None after reporting why: publication never replaces the caller's failure.
    """
    summary = f"retained {record.get('schema')} for {label}: " + ", ".join(
        f"{key}={record[key]}" for key in SUMMARY_KEYS if key in record)
    print(summary, file=sys.stderr, flush=True)
    directory = directory or os.environ.get(EVIDENCE_VARIABLE)
    if not directory:
        return None
    try:
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        target = path / f"{label}-{os.getpid()}-{time.time_ns()}.lifecycle.json"
        target.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except (OSError, TypeError, ValueError) as error:
        print(f"could not retain lifecycle record for {label}: {type(error).__name__}: {error}",
              file=sys.stderr, flush=True)
        return None
    return target
