"""The single main-thread waiter for one Darwin qualification trial."""
import ctypes
import errno
import os
from pathlib import Path
import signal
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests/benchmarks/compilation"))
from profile_ownership import _darwin_group_members

SECOND = 1_000_000_000
PHASE = 5 * SECOND
TRIAL_TIMEOUT = 1500 * SECOND


class Stops:
    """A handler can latch a request. It cannot unwind spawn, wait or cleanup."""
    requested = None

    def __enter__(self):
        if threading.current_thread() is not threading.main_thread() or threading.active_count() != 1:
            raise RuntimeError("trial requires an exclusive main thread")
        self.saved = {}
        try:
            for sig in (signal.SIGINT, signal.SIGTERM):
                self.saved[sig] = signal.signal(sig, self.request)
        except BaseException:
            self.__exit__()
            raise
        return self

    def request(self, sig, frame):
        if self.requested is None:
            self.requested = int(sig)

    def __exit__(self, *args):
        for sig, handler in self.saved.items():
            signal.signal(sig, handler)


class ChildInfo(ctypes.Structure):
    # Darwin arm64 sys/signal.h, including the entire kernel output buffer.
    _fields_ = [(name, ctypes.c_int32) for name in ("signo", "error", "code", "pid", "uid", "status")] + [
        ("remaining", ctypes.c_uint64 * 10)]


class Darwin:
    def __init__(self):
        if sys.platform != "darwin" or ctypes.sizeof(ChildInfo) != 104:
            raise RuntimeError("unsupported Darwin waitid ABI")
        self.waitid = ctypes.CDLL(None, use_errno=True).waitid
        self.waitid.argtypes = (ctypes.c_int, ctypes.c_uint, ctypes.POINTER(ChildInfo), ctypes.c_int)
        self.waitid.restype = ctypes.c_int

    def observe(self, pid):
        info = ChildInfo()
        flags = os.WEXITED | os.WNOHANG | os.WNOWAIT
        if self.waitid(os.P_PID, pid, ctypes.byref(info), flags) != 0:
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code))
        if info.error:
            raise OSError(info.error, "waitid siginfo")
        if not any((info.signo, info.code, info.pid, info.status)):
            return None
        if info.signo != signal.SIGCHLD or info.pid != pid:
            raise ValueError("wrong waitid identity")
        if info.code == os.CLD_EXITED and 0 <= info.status <= 255:
            return info.status
        if info.code in (os.CLD_KILLED, os.CLD_DUMPED) and 0 < info.status < 128:
            return -info.status
        if info.code in (os.CLD_TRAPPED, os.CLD_STOPPED, os.CLD_CONTINUED):
            return None
        raise ValueError("invalid waitid disposition")

    @staticmethod
    def members(pid):
        return list(_darwin_group_members(pid))

    @staticmethod
    def send(pid, sig):
        os.killpg(pid, sig)

    @staticmethod
    def reap(pid):
        got, status = os.waitpid(pid, os.WNOHANG)
        if not got:
            return None
        if got != pid:
            raise ChildProcessError("unexpected consuming wait identity")
        return os.waitstatus_to_exitcode(status)

    @staticmethod
    def absent(pid):
        try:
            os.killpg(pid, 0)
        except ProcessLookupError:
            return
        raise RuntimeError("group still present after reap")


def spawn(command, env, log):
    # Unlike Popen there is no object with an implicit poll or finalizer.
    actions = [(os.POSIX_SPAWN_DUP2, log.fileno(), fd) for fd in (1, 2)]
    for name in os.listdir("/dev/fd"):
        if name.isdecimal() and int(name) > 2:
            try:
                if os.get_inheritable(int(name)):
                    actions.append((os.POSIX_SPAWN_CLOSE, int(name)))
            except OSError as error:
                if error.errno != errno.EBADF:
                    raise
    return os.posix_spawn(command[0], command, env, setsid=True, file_actions=actions,
                          setsigdef=(signal.SIGPIPE, signal.SIGXFSZ))


def diagnostic(error):
    return f"{type(error).__name__}: {error}"


class TrialOwner:
    def __init__(self, stops, ops=None, clock=time.monotonic_ns, sleep=time.sleep):
        self.ops = ops or Darwin()
        self.clock, self.sleep, self.stops = clock, sleep, stops
        self.pid = self.first = self.result = None
        self.sealed = self.lost = self.failed = False
        self.events = []

    def record(self, op, value=None, at=None):
        self.events.append([(self.clock() if at is None else at) - self.start, op, value])

    def run(self, command, env, log, directory, sampler):
        if self.pid is not None or self.result is not None:
            raise RuntimeError("trial owner already used")
        self.start = self.clock()
        primary = "launch_failure"
        try:
            if self.stops.requested:
                primary = "cancelled"
            else:
                if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
                    raise RuntimeError("exclusive wait requires default SIGCHLD")
                previous = os.open(".", os.O_RDONLY)
                try:
                    os.chdir(directory)
                    self.pid = spawn(command, env, log)
                    self.record("acquire", self.pid)
                finally:
                    try:
                        os.fchdir(previous)
                    finally:
                        os.close(previous)
                sampler.start(self.pid, self.start)
                primary = self.execute(sampler)
        except BaseException as error:
            primary = "exception" if self.pid is not None else "launch_failure"
            self.record(primary, diagnostic(error))
        self.primary = primary
        self.end = self.clock()
        self.record("primary", [primary, self.stops.requested], self.end)
        return self.retire()

    def execute(self, sampler):
        while True:
            status = self.observe("observe", running=True)
            if self.failed:
                return "observation_failure"
            if status is not None:
                return "signal" if status < 0 else "exit"
            if self.stops.requested or self.clock() >= self.start + TRIAL_TIMEOUT:
                # Bind a visible exit at the stop boundary before classifying it.
                status = self.observe("observe")
                if self.failed:
                    return "observation_failure"
                if status is not None:
                    return "signal" if status < 0 else "exit"
                return "cancelled" if self.stops.requested else "timeout"
            sampler.tick()
            self.sleep(0.01)

    def failure(self, op, error):
        self.failed = True
        self.lost |= isinstance(error, ChildProcessError)
        self.record("failure", [op, diagnostic(error), self.lost])

    def observe(self, op, running=False):
        try:
            if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
                raise ChildProcessError("changed SIGCHLD")
            status = self.ops.observe(self.pid)
        except BaseException as error:
            self.failure(op, error)
            return None
        if running and status is None:
            return None
        self.record(op, status)
        if self.first is None:
            self.first = status
        elif self.first != status:
            self.failure(op, ValueError("terminal status disappeared" if status is None else "terminal status changed"))
        return status

    def inspect(self, phase):
        status = self.observe(phase)
        if self.failed:
            return False
        members = list(self.ops.members(self.pid))
        if (len(members) not in (1, 2) or any(p <= 1 for p in members)
                or len(set(members)) != len(members) or len(members) == 1 and members != [self.pid]):
            raise ValueError("invalid group observation")
        self.record("members", members)
        return status is not None and members == [self.pid]

    def drain(self, phase, limit):
        while self.clock() < self.deadline:
            if self.inspect(phase):
                return True
            if self.failed or self.clock() >= limit:
                break
            self.pause(limit)
        return False

    def pause(self, limit):
        self.sleep(min(.02, max(0, limit - self.clock()) / SECOND))

    def request(self, name, sig):
        if self.failed or self.lost or self.sealed or self.clock() >= self.deadline:
            return False
        if self.inspect("before_" + name) or self.failed:
            return False
        # A leader can exit while the group census is in progress. Bind
        # that status and repeat membership before acting on the old sample.
        status = self.observe("authority")
        if self.failed or status is not None and self.inspect("recheck"):
            return False
        now = self.clock()
        if self.failed or self.sealed or self.lost or now >= self.deadline:
            return False
        self.record(name, at=now)
        self.ops.send(self.pid, sig)
        return True

    def settle(self):
        if self.failed:
            return False
        if self.first is not None and self.drain("drain", self.end + PHASE):
            return True
        if not self.request("term", signal.SIGTERM):
            return not self.failed and self.clock() < self.deadline
        if self.drain("grace", min(self.deadline, self.clock() + PHASE)):
            return True
        if not self.request("kill", signal.SIGKILL):
            return not self.failed and self.clock() < self.deadline
        return self.drain("settle", min(self.deadline, self.clock() + PHASE))

    def finish(self):
        while True:
            status = self.ops.reap(self.pid)
            if status is not None:
                self.record("reap", status)
                if self.first is not None and status != self.first:
                    self.failure("reap", ValueError("terminal status changed"))
                break
            if self.clock() >= self.deadline:
                self.failure("reap", TimeoutError("direct child outstanding"))
                return
            self.pause(self.deadline)
        try:
            self.ops.absent(self.pid)
            self.record("absent")
        except BaseException as error:
            self.failure("absent", error)

    def retire(self):
        if self.result is not None:
            return self.result
        self.deadline = self.end + (2 if self.primary in ("exception", "cancelled") else 3) * PHASE
        if self.pid is not None:
            try:
                if not self.settle() and not self.failed:
                    self.failure("settlement", TimeoutError("group not settled"))
            except BaseException as error:
                self.failure(self.events[-1][1], error)
            self.sealed = True
            self.record("seal")
            if not self.lost:
                try:
                    self.finish()
                except BaseException as error:
                    self.failure("reap", error)
        self.record("release", self.stops.requested)
        duration = self.events[-1][0] - (self.end - self.start)
        self.result = dict(events=self.events, primary=self.primary, execution_ns=self.end - self.start,
                           retirement_ns=duration, retired=self.pid is not None and not self.failed
                           and self.end + duration <= self.deadline)
        return self.result
