"""One consuming waiter per differential command, including worker cancellation."""
from contextlib import contextmanager
from invocation import Attempt, argv_digest
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

from retirement import SCHEMA, summarize

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
# Only the already reviewed Darwin waitid adapter. No trial policy or stop scope.
from trial_owner import Darwin
from profile_ownership import CLEANUP_SECONDS, _darwin_group_members


class CleanupFailure(ValueError):
    def __init__(self, result):
        super().__init__(f"differential cleanup unconfirmed (reap returncode={result['returncode']}): "
                         + "; ".join(result["errors"]))
        self.cleanup = result


@contextmanager
def deferred_stops(request):
    """The main thread may record a stop even during fork, registration or wait."""
    previous = {}
    try:
        if threading.current_thread() is threading.main_thread():
            for sig in (signal.SIGINT, signal.SIGTERM):
                previous[sig] = signal.signal(sig, request)
        yield
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


class OwnedProcess(subprocess.Popen):
    """Popen owns failed exec until transfer. Never enlist the deferred reaper."""
    def __init__(self, owner, *args, **kwargs):
        owner._process = self
        super().__init__(*args, **kwargs)

    def __del__(self):
        # The command owner records even an outstanding wait. GC has no authority.
        pass

    def _implicit_wait(self, *args, **kwargs):
        raise RuntimeError("only the differential owner may consume child status")

    __enter__ = __exit__ = wait = poll = _internal_poll = _wait = _implicit_wait


def linux_status(pid):
    info = os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    if info is None:
        return None
    if info.si_pid != pid or info.si_signo != signal.SIGCHLD:
        raise ChildProcessError("unexpected child identity")
    if info.si_code == os.CLD_EXITED and 0 <= info.si_status <= 255:
        return info.si_status
    if info.si_code in (os.CLD_KILLED, os.CLD_DUMPED) and 0 < info.si_status < 128:
        return -info.si_status
    raise ValueError("unexpected Linux waitid result")


# Real enumeration is confined to the isolated Linux test harness. No
# environment variable or production CLI option can grant this authority.
linux_members = None


class ProcessOwner:
    def __init__(self, args, *, registry=None, attempt=None, **options):
        self._lock = threading.RLock()
        self._process = self.cleanup = self.first = None
        self._stop = {}
        self.lost = self.sealed = self.failed = self.cancelled = False
        self.registry = registry
        self.registered = False
        self.start = time.monotonic_ns()
        self.events = []
        args = tuple(args)
        self.command = argv_digest(args)
        self.attempt = attempt or Attempt.plan(args, options.get("cwd"), None)
        self.observe = Darwin().observe if sys.platform == "darwin" else linux_status
        if sys.platform != "darwin" and (sys.platform != "linux" or linux_members is None):
            raise ValueError("no verified Linux group visibility")
        if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
            raise ValueError("differential owner requires default SIGCHLD and exclusive reaping")
        try:
            if registry is not None:
                try:
                    registry.add(self)
                except KeyboardInterrupt:
                    raise
                except BaseException:
                    registry.refuse()
                    raise
                self.registered = True
            if self.requested is not None:
                raise KeyboardInterrupt("cancelled before launch")
            OwnedProcess(self, args, start_new_session=True, **options)
        except BaseException as error:
            if getattr(self._process, "pid", None) is not None:
                if self.returncode is not None:
                    # CPython already consumed a failed exec before transferring ownership.
                    self.sealed = True
                    error.cleanup = dict(status="not_applicable", launch="exec_failed",
                                         constructor_reap=self.returncode)
                else:
                    self.acquire()
                    error.cleanup = self.close("launch_failure")
            if self.cleanup is None:
                self.withdraw()
            raise
        self.acquire()

    def acquire(self):
        pipes = [name for name in ("stdin", "stdout", "stderr") if getattr(self._process, name) is not None]
        self.record("acquire", [self.pid, self.command, pipes, self.attempt.identity, self.registered])

    def record(self, op, value=None, at=None):
        self.events.append([(time.monotonic_ns() if at is None else at) - self.start, op, value])

    def failure(self, operation, error):
        self.failed = True
        if self.registry is not None:
            self.registry.refuse()
        self.lost |= isinstance(error, ChildProcessError)
        self.record("failure", [operation, f"{type(error).__name__}: {error}", self.lost])

    def withdraw(self):
        if self.registered:
            try:
                self.registry.remove(self)
            except BaseException as error:
                self.failure("active-process registration release", error)
                self.registry.refuse()
            else:
                self.registered = False

    @property
    def pid(self):
        return self._process.pid

    @property
    def returncode(self):
        return self._process.returncode

    @property
    def stdout(self):
        return self._process.stdout

    @property
    def stderr(self):
        return self._process.stderr

    @property
    def requested(self):
        return self._stop.get("start")

    def terminate_group(self, *unused, at=None):
        # Async request only. Never take the registry lock or wait in a handler.
        if not self.sealed:
            self._stop.setdefault("start", time.monotonic_ns() if at is None else at)

    def sample(self):
        if self.lost or self.sealed or self.returncode is not None or signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
            raise ChildProcessError("exclusive child ownership lost")
        status = self.observe(self.pid)
        if self.first is not None and status != self.first:
            self.record("conflict", status)
            raise ValueError("terminal status changed or disappeared")
        self.first = status
        return status

    def _observe(self, timeout):
        until = None if timeout is None else time.monotonic() + max(0, timeout)
        while True:
            try:
                if self.sample() is not None:
                    return True
            except BaseException as error:
                self.failure("exit observation", error)
                raise
            if self.requested is not None:
                return False
            if until is not None and time.monotonic() >= until:
                return False
            time.sleep(.002 if until is None else min(.002, max(0, until - time.monotonic())))

    def wait(self, timeout=None):
        with self._lock:
            if self.cleanup is None:
                if self.sealed:
                    raise ValueError("retirement already sealed")
                if self._observe(timeout):
                    self.close("exit")
                elif self.requested is not None:
                    self.close("cancelled")
                else:
                    raise subprocess.TimeoutExpired(self._process.args, timeout)
            if self.cancelled:
                raise KeyboardInterrupt("differential worker cancelled")
            if not self.cleanup["exit_observed"]:
                raise CleanupFailure(self.cleanup)
            return self.first

    def inspect(self):
        status = self.sample()
        members = list((_darwin_group_members if sys.platform == "darwin" else linux_members)(self.pid))
        self.record("scan", [status, members])
        if (len(members) not in (1, 2) or any(type(p) is not int or p <= 1 for p in members)
                or len(set(members)) != len(members) or len(members) == 1 and members != [self.pid]):
            raise ValueError("invalid group membership")
        return status is not None and members == [self.pid]

    def remaining(self):
        return max(0, self.deadline - time.monotonic_ns()) / 1e9

    def send(self, direct=False):
        status = self.sample()
        self.record("authority", status)
        if status is not None and (direct or self.inspect()):
            return True
        if status is not None:
            self.record("recheck", self.sample())
        if not self.remaining():
            raise TimeoutError("cleanup deadline expired before request")
        if self.sealed or self.lost or self.returncode is not None:
            raise ChildProcessError("destructive authority unavailable")
        target = "direct" if direct else "group"
        self.record("request", target)
        try:
            (os.kill if direct else os.killpg)(self.pid, signal.SIGKILL)
        except ProcessLookupError:
            self.record("result", "ESRCH")
        except OSError as error:
            self.record("result", error.errno or -1)
            self.failure("kill " + target, error)
            if not direct:
                # A refused group request cannot settle. Limit harm to a still
                # running direct child after a fresh, independent wait check.
                self.send(direct=True)
        else:
            self.record("result", 0)
        return False

    def settle(self):
        if not self.remaining():
            raise TimeoutError("cleanup deadline expired")
        if self.inspect():
            return
        if self.send():
            return
        while self.remaining():
            if self.inspect():
                return
            time.sleep(min(.01, self.remaining()))
        raise TimeoutError("group not settled before cleanup deadline")

    def finish(self):
        while True:
            pid, raw = os.waitpid(self.pid, os.WNOHANG)
            if pid:
                if pid != self.pid:
                    raise ChildProcessError("unexpected wait identity")
                self._process.returncode = os.waitstatus_to_exitcode(raw)
                self.record("reap", self.returncode)
                if self.first is not None and self.returncode != self.first:
                    self.failure("reap", ValueError("terminal status changed"))
                break
            if not self.remaining():
                raise TimeoutError("direct child outstanding")
            time.sleep(min(.002, self.remaining()))
        while True:
            try:
                os.killpg(self.pid, 0)
            except ProcessLookupError:
                self.record("absence", "ESRCH")
                return
            except OSError as error:
                self.record("absence", error.errno or -1)
                self.failure("group absence probe", error)
                return
            self.record("absence", "occupied")
            if not self.remaining():
                raise TimeoutError("group absence not confirmed before cleanup deadline")
            time.sleep(min(.01, self.remaining()))

    def close(self, reason="closed"):
        with self._lock:
            if self.cleanup is not None:
                return self.cleanup
            if self.sealed:
                raise ValueError("retirement already sealed")
            start = self.requested if self.requested is not None else time.monotonic_ns()
            self.deadline = start + int(CLEANUP_SECONDS * 1e9)
            if self.first is not None:
                reason = "exit"
            elif self.failed:
                reason = "observer_failure"
            elif reason in ("closed", "cancelled") and self.requested is not None:
                reason = "cancelled"
            self.cancelled = reason == "cancelled"
            self.record("primary", [reason, self.first, start - self.start])
            try:
                if not self.failed:
                    self.settle()
                    self.record("settled")
            except BaseException as error:
                self.failure("group membership or settlement", error)
            self.sealed = True
            self.record("seal")
            if not self.lost:
                try:
                    self.finish()
                except BaseException as error:
                    self.failure("leader wait or absence", error)
            for name in self.events[0][2][2]:
                try:
                    getattr(self._process, name).close()
                    self.record("close", name)
                except BaseException as error:
                    self.failure("stream close " + name, error)
            self.withdraw()
            if not self.remaining():
                self.failure("budget", TimeoutError("cleanup deadline expired"))
            self.record("release", not self.registered)
            trace = dict(schema=SCHEMA, events=self.events)
            try:
                self.cleanup = summarize(trace)
            except BaseException:
                if self.registry is not None:
                    self.registry.refuse()
                raise
            if self.cleanup["status"] != "confirmed" and self.registry is not None:
                self.registry.refuse()
            return self.cleanup
