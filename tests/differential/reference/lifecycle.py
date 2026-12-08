"""Run one reference process and observe its lifecycle phases separately.

`subprocess.run` reports a deadline as one undifferentiated timeout. It cannot say
whether the guest was still running, had exited while another handle kept a pipe
open, or had produced its output but not finished terminating. On Windows it also
kills only the direct child and then drains the pipes without a deadline.

`run` keeps these completion conditions apart:

1. guest termination: the process object is signalled;
2. stream completion: each captured pipe reached EOF;
3. exit status: read only from a process that terminated by itself;
4. descendant cleanup: every process the guest created is owned by a Windows Job
   object (or a POSIX process group) and is terminated with it;
5. observer success: none of the above failed.

A missed deadline always raises `LifecycleTimeout`, a `subprocess.TimeoutExpired`,
and never returns an observation. The exception carries a `forge.reference-lifecycle.v1`
record. The record holds stream lengths and digests but never stream bytes, so it
is safe to retain for cases whose output is private.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time


SCHEMA = "forge.reference-lifecycle.v1"
# Exit status written by the observer when it terminates a job. Distinct from every
# expected guest status in the reference fixtures.
TERMINATION_STATUS = 0xF0
CLEANUP_SECONDS = 5.0
EVIDENCE_VARIABLE = "FORGE_LIFECYCLE_EVIDENCE"
DIAGNOSTIC_VARIABLE = "FORGE_LIFECYCLE_DIAGNOSTIC_SECONDS"
DUMP_VARIABLE = "FORGE_LIFECYCLE_DUMPS"
SUMMARY_KEYS = ("phase", "process_terminated", "last_observation", "parent_exit", "ready", "parent_failure")


class LifecycleTimeout(subprocess.TimeoutExpired):
    """The deadline expired before the guest terminated and its streams completed."""

    def __init__(self, cmd, timeout, output, stderr, lifecycle):
        super().__init__(cmd, timeout, output, stderr)
        self.lifecycle = lifecycle

    def __str__(self):
        return f"{super().__str__()} [{self.lifecycle['phase']}]"


class ObserverFailure(RuntimeError):
    """The observer could not establish ownership or observation of the guest."""

    def __init__(self, message, lifecycle):
        super().__init__(message)
        self.lifecycle = lifecycle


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
        except OSError as error:
            self.error = f"{type(error).__name__}: {error}"

    def join(self, seconds):
        self.thread.join(max(0.0, seconds))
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
                  "redirection": {"stdout": redirection(stdout), "stderr": redirection(stderr)},
                  "observations": [], "errors": []}

        def observe(event, **detail):
            record["observations"].append({"event": event, "seconds": round(time.monotonic() - start, 6), **detail})

        observe("created")
        try:
            owner.adopt(process)
        except OSError as error:
            record["errors"].append(f"adopt: {error}")
            observe("ownership-failed")
            owner.terminate(process, record)
            raise ObserverFailure(f"could not own {argv[0]}: {error}", finalize(record, process, [])) from error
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

        if exit_at is not None and all(not reader.thread.is_alive() for reader in readers):
            record["phase"] = "completed"
            record["guest_status"] = process.returncode & 0xffffffff
            for reader in readers:
                if reader.error:
                    record["errors"].append(f"{reader.name}: {reader.error}")
            residual = owner.residual()
            if residual:
                # The guest's own observation is complete; its descendants are not part of it.
                record["descendants_at_completion"] = residual
                record["snapshot"] = owner.snapshot(process, private)
                owner.terminate(process, record)
                observe("descendants-terminated")
            finalize(record, process, readers)
            if record["errors"]:
                raise ObserverFailure(f"stream observation failed for {argv[0]}", record)
            outputs = {reader.name: reader.data() for reader in readers}
            result = subprocess.CompletedProcess(argv, process.returncode, outputs.get("stdout"), outputs.get("stderr"))
            result.lifecycle = record
            return result

        # The deadline expired. Attribute it before anything changes the process state.
        open_streams = [reader.name for reader in readers if reader.thread.is_alive()]
        if exit_at is None:
            record["phase"] = "awaiting-exit-and-eof" if open_streams else "awaiting-exit"
        else:
            record["phase"] = "awaiting-eof-after-exit"
        record["open_streams"] = open_streams
        observe("deadline", phase=record["phase"])
        record["snapshot"] = owner.snapshot(process, private)
        observe("snapshot")

        if diagnostic_seconds:
            # Observation only: a late termination is recorded but never accepted.
            late = wait_for_exit(process, time.monotonic() + diagnostic_seconds)
            if late is not None:
                observe("late-exit", status=process.returncode & 0xffffffff)
            else:
                observe("diagnostic-window-expired", seconds_waited=diagnostic_seconds)
                record["late_snapshot"] = owner.snapshot(process, private)

        owner.terminate(process, record)
        observe("terminated" if process.poll() is not None else "termination-unconfirmed")
        for reader in readers:
            if reader.join(CLEANUP_SECONDS):
                observe("eof-after-cleanup", stream=reader.name)
            else:
                observe("eof-unobserved-after-cleanup", stream=reader.name)
        finalize(record, process, readers)
        outputs = {reader.name: reader.data() for reader in readers}
        raise LifecycleTimeout(argv, timeout, outputs.get("stdout"), outputs.get("stderr"), record)
    finally:
        # Every exit, including an observer error, releases the pipe ends and the job.
        release(process, readers)
        owner.close()


def release(process, readers):
    """Close the observer's pipe ends that no reader thread still uses.

    A reader still blocked after cleanup (recorded as eof-unobserved-after-cleanup)
    keeps its end: closing a descriptor under a blocked read would let the number
    be reused while the thread still reads from it.
    """
    in_use = {id(reader.pipe) for reader in readers if reader.thread.is_alive()}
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


def finalize(record, process, readers):
    record["process_terminated"] = process.poll() is not None
    record.setdefault("guest_status", None)
    record["streams"] = {reader.name: reader.summary() for reader in readers}
    last = record["observations"][-1] if record["observations"] else None
    record["last_observation"] = last["event"] if last else None
    return record


def owner_class():
    return JobOwner if sys.platform == "win32" else GroupOwner


class GroupOwner:
    """POSIX ownership: the guest leads a new session, so its group can be killed."""

    def spawn(self, argv, **streams):
        return subprocess.Popen(argv, start_new_session=True, **streams)

    def adopt(self, process):
        self.group = process.pid

    def members(self):
        try:
            listed = subprocess.run(["pgrep", "-g", str(self.group)], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired) as error:
            return {"error": str(error)}
        return sorted(int(pid) for pid in listed.stdout.split())

    def residual(self):
        members = self.members()
        return members if isinstance(members, list) else []

    def snapshot(self, process, private):
        return {"exit_status": process.poll(), "members": self.members()}

    def terminate(self, process, record):
        import signal
        try:
            os.killpg(self.group, signal.SIGKILL)
            record["cleanup"] = {"signal": "SIGKILL", "group": self.group}
        except ProcessLookupError:
            record["cleanup"] = {"signal": "SIGKILL", "group": self.group, "result": "no surviving members"}
        except (AttributeError, OSError) as error:
            # adopt() failed before the group was recorded.
            process.kill()
            record["cleanup"] = {"signal": "SIGKILL", "error": str(error)}
        try:
            process.wait(CLEANUP_SECONDS)
        except subprocess.TimeoutExpired:
            record["errors"].append("guest did not terminate after SIGKILL")
        deadline = time.monotonic() + CLEANUP_SECONDS
        while time.monotonic() < deadline:
            if self.members() == []:
                break
            time.sleep(0.05)
        record["cleanup"]["surviving"] = self.members()

    def close(self):
        # Mirror KILL_ON_JOB_CLOSE: no member outlives the observation, even after an observer error.
        import signal
        try:
            os.killpg(self.group, signal.SIGKILL)
        except (AttributeError, ProcessLookupError):
            pass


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

    def spawn(self, argv, **streams):
        return subprocess.Popen(argv, creationflags=self.CREATE_SUSPENDED, **streams)

    def adopt(self, process):
        job = self.win32.create_job(self.KILL_ON_JOB_CLOSE)
        try:
            # Popen keeps the process handle with full access in its private _handle.
            self.win32.assign(job, int(process._handle))
        except OSError:
            # The guest is outside the job, so terminate() must kill it directly.
            self.win32.close(job)
            raise
        self.job = job
        self.win32.resume(int(process._handle))

    def residual(self):
        members = self.win32.job_processes(self.job)
        return members if isinstance(members, list) else []

    def snapshot(self, process, private):
        dumps = os.environ.get(DUMP_VARIABLE)
        dump_directory = Path(dumps) if dumps and not private else None
        return self.win32.snapshot(int(process._handle), process.pid, self.job, dump_directory)

    def terminate(self, process, record):
        cleanup = record["cleanup"] = {}
        if self.job is None:
            process.kill()
            cleanup["method"] = "TerminateProcess"
            self.await_guest(process, record)
            return
        cleanup["method"] = "TerminateJobObject"
        # Opened before termination: an emptied job list does not mean its members have exited.
        members = self.win32.open_members(self.job)
        try:
            cleanup["error"] = self.win32.terminate_job(self.job, TERMINATION_STATUS)
            self.await_guest(process, record)
            surviving = set(self.win32.await_handles(members, CLEANUP_SECONDS))
        finally:
            for handle in members.values():
                self.win32.close(handle)
        listed = self.win32.job_processes(self.job)
        if isinstance(listed, list):
            surviving.update(listed)
        else:
            record["errors"].append(f"job query after termination: {listed}")
        cleanup["surviving"] = sorted(surviving)

    @staticmethod
    def await_guest(process, record):
        try:
            process.wait(CLEANUP_SECONDS)
        except subprocess.TimeoutExpired:
            record["errors"].append("guest did not terminate after job termination")

    def close(self):
        if self.job is not None:
            self.win32.close(self.job)
            self.job = None


def retain(record, label, directory=None):
    """Persist a lifecycle record where CI retains it, and summarize it in the log.

    The directory defaults to FORGE_LIFECYCLE_EVIDENCE; without either, only the
    one-line summary is written to stderr.
    """
    summary = f"retained {record.get('schema')} for {label}: " + ", ".join(
        f"{key}={record[key]}" for key in SUMMARY_KEYS if key in record)
    print(summary, file=sys.stderr, flush=True)
    directory = directory or os.environ.get(EVIDENCE_VARIABLE)
    if not directory:
        return None
    path = Path(directory)
    path.mkdir(parents=True, exist_ok=True)
    target = path / f"{label}-{os.getpid()}-{time.time_ns()}.lifecycle.json"
    target.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return target
