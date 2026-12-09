"""Own the validator profiler's cooperating POSIX workers.

The outer attempt owns one process group. Nested attempts inherit that group and
delegate its final retirement to the outer owner. Python workers may create
ordinary Popen children on their main thread before cleanup begins; children
must remain in the group and retire their own children. Popen lifecycle calls
also belong to that thread; raw waitpid and private process APIs are unsupported.
This is a restricted test-tool contract, not containment of arbitrary native code
or deliberately escaping executables.

A private pipe observes direct-worker exit without reaping it. Keeping that child
waitable reserves its PID until destructive cleanup ends; after reaping, only
nondestructive group probes are permitted. Darwin's bounded owned-group query
avoids signalling a group containing only its exited leader. No external process
listing tool is needed.
"""

from contextlib import contextmanager
import ctypes
from dataclasses import dataclass
import fcntl
import inspect
import math
import os
import select
import signal
import stat
import subprocess
import sys
import threading
import time
import uuid


CLEANUP_SECONDS = 1.0
GRACE_SECONDS = 0.25
OWNER_ID = "FORGE_PROFILE_OWNER_ID"
OWNER_GROUP = "FORGE_PROFILE_OWNER_GROUP"
LIFECYCLE_FD = "FORGE_PROFILE_LIFECYCLE_FD"
_POPEN = subprocess.Popen
_POPEN_SIGNATURE = inspect.signature(_POPEN.__init__)
_SIGNAL = signal.signal
_STATE = threading.local()
_ACTIVE = None


class OwnershipError(RuntimeError):
    """The requested operation is outside the supported ownership contract."""


class WorkerStopped(BaseException):
    """Cooperative cancellation; nested observers must clean up and re-raise."""


@dataclass(frozen=True)
class Context:
    owner_id: str
    group: int
    lifecycle_fd: int | None = None


def current_context():
    """Read explicit inherited ownership, including across profiler module aliases."""
    identity, group = os.environ.get(OWNER_ID), os.environ.get(OWNER_GROUP)
    descriptor = os.environ.get(LIFECYCLE_FD)
    if identity is None and group is None and descriptor is None:
        return None
    if not identity or not group:
        raise OwnershipError("incomplete profiler ownership environment")
    try:
        if group == "self":
            group = os.getpid()
            if os.getsid(0) != group:
                raise OwnershipError("root worker did not create its own session")
        group = int(group)
        descriptor = int(descriptor) if descriptor is not None else None
    except ValueError as error:
        raise OwnershipError("invalid profiler ownership environment") from error
    if group <= 0 or group != os.getpgrp() or descriptor is not None and descriptor < 3:
        raise OwnershipError("worker left its declared process group or lost its lifecycle descriptor")
    return Context(identity, group, descriptor)


def _main_thread():
    if threading.current_thread() is not threading.main_thread():
        raise OwnershipError("profiler child lifecycle operations require the main thread")


def _darwin_group_members(group):
    """Observe at most two members of an owned group, including its zombie leader.

    XNU killpg1 excludes zombies and can return EPERM for a zombie-only
    group. A two-slot query distinguishes a sole reserved leader from every
    larger group without allocating from a racy process-count estimate.
    """
    library = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
    query = library.proc_listpgrppids
    query.argtypes = (ctypes.c_int, ctypes.c_void_p, ctypes.c_int)
    query.restype = ctypes.c_int
    members = (ctypes.c_int * 2)()
    ctypes.set_errno(0)
    count = query(group, members, ctypes.sizeof(members))
    if count <= 0 or count > len(members):
        error = ctypes.get_errno()
        raise OSError(error, "could not observe the reserved Darwin process group")
    result = tuple(members[:count])
    if any(pid <= 0 for pid in result) or len(set(result)) != len(result):
        raise OwnershipError("invalid Darwin process-group membership")
    return result


@contextmanager
def _ignore_stops():
    """A second cooperative stop must not interrupt an already bounded cleanup."""
    previous = None
    if _ACTIVE is not None and threading.current_thread() is threading.main_thread():
        previous = signal.getsignal(signal.SIGTERM)
        _SIGNAL(signal.SIGTERM, signal.SIG_IGN)
    try:
        yield
    finally:
        if previous is not None:
            _SIGNAL(signal.SIGTERM, previous)


class AttemptOwner:
    """Own one unreaped direct worker and, for a root attempt, its process group."""

    def __init__(self, command, *, cwd, stdout, stderr):
        if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
            raise OwnershipError("profiler ownership requires default SIGCHLD and exclusive child reaping")
        inherited = current_context()
        self.is_root = inherited is None
        self.process = None
        self.context = None
        self._reader = None
        self._eof = False
        self._cleanup = None
        self._signals_finished = False
        environment = dict(os.environ)
        environment[OWNER_ID] = uuid.uuid4().hex if self.is_root else inherited.owner_id
        environment[OWNER_GROUP] = "self" if self.is_root else str(inherited.group)
        previous = getattr(_STATE, "attempt_fd", None)
        owner = self

        class AttemptProcess(subprocess.Popen):
            def __init__(process, *args, **kwargs):
                # Retain the object before Popen can fork: a Python exception
                # during its constructor must not lose an already-created child.
                owner.process = process
                super().__init__(*args, **kwargs)

            def poll(process):
                if owner.is_root and not owner._signals_finished:
                    raise OwnershipError("root worker must remain unreaped until ownership cleanup")
                return super().poll()

            def wait(process, *args, **kwargs):
                if owner.is_root and not owner._signals_finished:
                    raise OwnershipError("root worker must remain unreaped until ownership cleanup")
                return super().wait(*args, **kwargs)

        writer = None
        descriptor_errors = []
        try:
            self._reader, writer = os.pipe()
            environment[LIFECYCLE_FD] = str(writer)
            _STATE.attempt_fd = writer
            AttemptProcess(command, cwd=cwd, stdout=stdout, stderr=stderr, env=environment,
                           close_fds=True, pass_fds=(writer,), start_new_session=self.is_root)
            self.context = Context(environment[OWNER_ID], self.process.pid if self.is_root else inherited.group)
            descriptor, writer = writer, None
            try:
                os.close(descriptor)
            except Exception as error:
                descriptor_errors.append(f"lifecycle writer close: {type(error).__name__}: {error}")
                raise
        except BaseException as error:
            if writer is not None:
                descriptor, writer = writer, None
                try:
                    os.close(descriptor)
                except Exception as close_error:
                    descriptor_errors.append(f"lifecycle writer close: {type(close_error).__name__}: {close_error}")
            if getattr(self.process, "pid", None) is not None:
                self.context = Context(environment[OWNER_ID], self.process.pid if self.is_root else inherited.group)
                error.cleanup = self.close()
            elif self._reader is not None:
                descriptor, self._reader = self._reader, None
                try:
                    os.close(descriptor)
                except Exception as close_error:
                    descriptor_errors.append(f"lifecycle reader close: {type(close_error).__name__}: {close_error}")
            if descriptor_errors:
                cleanup = getattr(error, "cleanup", {"scope": "launch", "errors": []})
                cleanup["status"] = "failed"
                cleanup["errors"].extend(descriptor_errors)
                error.cleanup = cleanup
            raise
        finally:
            _STATE.attempt_fd = previous
            if writer is not None:
                os.close(writer)

    def observe(self, timeout):
        """Observe only EOF, leaving the direct child's PID reserved until close()."""
        if not math.isfinite(timeout) or timeout < 0:
            raise ValueError("observation timeout must be finite and nonnegative")
        if self._eof:
            return True
        deadline = time.monotonic() + timeout
        while True:
            ready, _, _ = select.select([self._reader], [], [], max(0.0, deadline - time.monotonic()))
            if not ready:
                return False
            if os.read(self._reader, 1):
                raise OwnershipError("unexpected data on the worker lifecycle pipe")
            self._eof = True
            return True

    def close(self):
        """Retire the owned boundary once; never signal a released PID or PGID."""
        if self._cleanup is not None:
            return self._cleanup
        start = time.monotonic()
        deadline = start + CLEANUP_SECONDS
        result = self._cleanup = {
            "status": "unconfirmed", "owner_id": self.context.owner_id, "group": self.context.group,
            "worker_pid": self.process.pid, "scope": "process-group" if self.is_root else "direct-worker",
            "delegated": not self.is_root, "direct_reaped": False, "group_empty": None,
            "operations": [], "errors": []}
        failed = False

        def send(operation, function, *arguments):
            nonlocal failed
            try:
                function(*arguments)
                result["operations"].append({"operation": operation, "error": None})
            except ProcessLookupError:
                result["operations"].append({"operation": operation, "error": None, "result": "absent"})
            except Exception as error:
                failed = True
                detail = f"{operation}: {type(error).__name__}: {error}"
                result["operations"].append({"operation": operation, "error": detail})
                result["errors"].append(detail)

        with _ignore_stops():
            try:
                # poll()/wait() must not precede the final destructive group
                # signal. The unreaped leader pins the numeric group identity.
                if self.process.returncode is not None:
                    if self.is_root:
                        failed = True
                        result["errors"].append("group leader was reaped before ownership cleanup")
                else:
                    if not self._eof:
                        send("SIGTERM direct worker", os.kill, self.process.pid, signal.SIGTERM)
                        try:
                            self.observe(min(GRACE_SECONDS, max(0.0, deadline - time.monotonic())))
                        except Exception as error:
                            result["errors"].append(f"cleanup observation: {type(error).__name__}: {error}")
                    if self.is_root:
                        sole_exited_leader = False
                        if self._eof and sys.platform == "darwin":
                            try:
                                members = _darwin_group_members(self.context.group)
                                sole_exited_leader = members == (self.process.pid,)
                                result["operations"].append({"operation": "Darwin group membership",
                                    "members": list(members), "complete": len(members) < 2,
                                    "error": None, "result": "sole exited leader" if sole_exited_leader
                                    else "group signal required"})
                            except Exception as error:
                                # This observation only permits omitting an
                                # unnecessary signal. If unavailable, retain
                                # the ordinary enforced-cleanup requirements.
                                result["operations"].append({"operation": "Darwin group membership",
                                    "error": f"{type(error).__name__}: {error}",
                                    "result": "group signal required"})
                        if not sole_exited_leader:
                            send("SIGKILL process group", os.killpg, self.context.group, signal.SIGKILL)
                        # A constructor exception can precede the child's
                        # setsid(). The reserved direct PID is still ours.
                        send("SIGKILL direct worker", os.kill, self.process.pid, signal.SIGKILL)
                    elif not self._eof:
                        send("SIGKILL direct worker", os.kill, self.process.pid, signal.SIGKILL)

                self._signals_finished = True
                try:
                    self.process.wait(timeout=max(0.0, deadline - time.monotonic()))
                    result["direct_reaped"] = True
                except subprocess.TimeoutExpired:
                    result["errors"].append("direct worker was not reaped before the cleanup deadline")
                except Exception as error:
                    failed = True
                    result["errors"].append(f"wait: {type(error).__name__}: {error}")

                if self.is_root:
                    while True:
                        try:
                            os.killpg(self.context.group, 0)
                            result["group_empty"] = False
                        except ProcessLookupError:
                            result["group_empty"] = True
                            break
                        except Exception as error:
                            result["errors"].append(f"group probe: {type(error).__name__}: {error}")
                            break
                        if time.monotonic() >= deadline:
                            break
                        time.sleep(min(0.01, max(0.0, deadline - time.monotonic())))
            finally:
                reader, self._reader = self._reader, None
                if reader is not None:
                    try:
                        os.close(reader)
                    except Exception as error:
                        failed = True
                        result["errors"].append(f"lifecycle close: {type(error).__name__}: {error}")
                result["seconds"] = time.monotonic() - start
                if failed:
                    result["status"] = "failed"
                elif (self.is_root and result["direct_reaped"] and result["group_empty"]
                      and not result["errors"]):
                    result["status"] = "confirmed"
        return result


class WorkerOwnership:
    """Retire direct children, retaining the disposable worker's guards until OS exit."""

    def __init__(self):
        _main_thread()
        self.context = current_context()
        if self.context is None or self.context.lifecycle_fd is None:
            raise OwnershipError("profiling workers require an AttemptOwner lifecycle descriptor")
        descriptor = self.context.lifecycle_fd
        if (not stat.S_ISFIFO(os.fstat(descriptor).st_mode)
                or fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE != os.O_WRONLY):
            raise OwnershipError("worker lifecycle descriptor is not a pipe writer")
        self.children = []
        self.cleanup_result = None
        self.stopping = False

    def __enter__(self):
        global _ACTIVE
        if _ACTIVE is not None:
            raise OwnershipError("worker ownership is already installed")
        if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
            raise OwnershipError("profiler ownership requires default SIGCHLD")
        os.environ[OWNER_GROUP] = str(self.context.group)
        os.set_inheritable(self.context.lifecycle_fd, False)
        _ACTIVE = self

        def stopped(signum, frame):
            if not self.stopping:
                self.stopping = True
                raise WorkerStopped("owning attempt requested worker termination")

        def denied(*args, **kwargs):
            raise OwnershipError("direct process creation or detachment is outside the profiler worker contract")

        def guarded_signal(signum, handler):
            if signum in (signal.SIGTERM, signal.SIGCHLD):
                raise OwnershipError("profiler ownership reserves SIGTERM and SIGCHLD")
            return _SIGNAL(signum, handler)

        owner = self

        class OwnedPopen(_POPEN):
            def __init__(process, *args, **kwargs):
                _main_thread()
                if owner.stopping:
                    raise OwnershipError("profiler children must be created on the main thread before cleanup")
                bound = _POPEN_SIGNATURE.bind(process, *args, **kwargs)
                values = bound.arguments
                if (values.get("start_new_session", False) or values.get("process_group") not in (None, -1)
                        or values.get("preexec_fn") is not None or values.get("shell", False)
                        or not values.get("close_fds", True)):
                    raise OwnershipError("Popen must inherit the profiler group without preexec, shell or open descriptors")
                environment = dict(os.environ if values.get("env") is None else values["env"])
                if (environment.get(OWNER_ID) != owner.context.owner_id
                        or environment.get(OWNER_GROUP) != str(owner.context.group)):
                    raise OwnershipError("Popen cannot remove or replace profiler ownership")
                attempt_fd = getattr(_STATE, "attempt_fd", None)
                permitted = (attempt_fd,) if attempt_fd is not None else ()
                if tuple(values.get("pass_fds", ())) != permitted:
                    raise OwnershipError("only AttemptOwner may pass a profiler lifecycle descriptor")
                if attempt_fd is None:
                    if environment.get(LIFECYCLE_FD) not in (None, str(owner.context.lifecycle_fd)):
                        raise OwnershipError("Popen cannot replace the profiler lifecycle descriptor")
                    environment.pop(LIFECYCLE_FD, None)
                elif environment.get(LIFECYCLE_FD) != str(attempt_fd):
                    raise OwnershipError("AttemptOwner lifecycle descriptor does not match the child environment")
                values["env"] = environment
                depth = getattr(_STATE, "popen_depth", 0)
                try:
                    _STATE.popen_depth = depth + 1
                    super().__init__(*bound.args[1:], **bound.kwargs)
                finally:
                    if getattr(process, "pid", None) is not None:
                        owner.children.append(process)
                    _STATE.popen_depth = depth

            def poll(process):
                _main_thread()
                return super().poll()

            def wait(process, *args, **kwargs):
                _main_thread()
                return super().wait(*args, **kwargs)

            def send_signal(process, signum):
                _main_thread()
                return super().send_signal(signum)

        def audit(event, arguments):
            if event == "subprocess.Popen" or event in {"os.fork", "os.forkpty", "os.posix_spawn"}:
                if self.stopping or not getattr(_STATE, "popen_depth", 0):
                    denied()
            elif event in {"os.exec", "os.system"}:
                denied()

        try:
            _SIGNAL(signal.SIGTERM, stopped)
            subprocess.Popen = OwnedPopen
            signal.signal = guarded_signal
            for module in (os, sys.modules[os.name]):
                for name in ("setsid", "setpgid"):
                    setattr(module, name, denied)
            sys.addaudithook(audit)
        except BaseException:
            self.__exit__(*sys.exc_info())
            raise
        return self

    def __exit__(self, exception_type, exception, traceback):
        self.stopping = True
        _SIGNAL(signal.SIGTERM, signal.SIG_IGN)
        try:
            self.cleanup_result = self._retire_children()
        except BaseException as error:
            self.cleanup_result = {"status": "failed", "scope": "direct_children",
                                   "owner_id": self.context.owner_id, "group": self.context.group,
                                   "errors": [f"child retirement: {type(error).__name__}: {error}"]}
            if not isinstance(error, Exception) and exception is None:
                raise
        # Metrics publication is followed by atexit callbacks and other Python
        # finalizers. Keep the owner, guarded APIs and audit hook installed so
        # none can create an untracked child after this final retirement. OS
        # exit closes the lifecycle writer; the parent retains its SIGKILL bound.
        return False

    def _retire_children(self):
        start = time.monotonic()
        deadline = start + CLEANUP_SECONDS
        grace = start + GRACE_SECONDS
        result = {"status": "unconfirmed", "scope": "direct_children", "owner_id": self.context.owner_id,
                  "group": self.context.group, "tracked": len(self.children), "reaped": 0, "errors": []}
        failed = False
        for child in self.children:
            if time.monotonic() >= deadline:
                result["errors"].append("direct-child termination deadline expired")
                break
            try:
                if child.poll() is None:
                    child.terminate()
            except Exception as error:
                failed = True
                result["errors"].append(f"SIGTERM {child.pid}: {type(error).__name__}: {error}")
        for child in self.children:
            if time.monotonic() >= deadline:
                result["errors"].append("direct-child termination deadline expired")
                break
            try:
                child.wait(timeout=max(0.0, grace - time.monotonic()))
            except subprocess.TimeoutExpired:
                try:
                    child.kill()
                except Exception as error:
                    failed = True
                    result["errors"].append(f"SIGKILL {child.pid}: {type(error).__name__}: {error}")
            except Exception as error:
                failed = True
                result["errors"].append(f"wait {child.pid}: {type(error).__name__}: {error}")
        for child in self.children:
            if time.monotonic() >= deadline:
                result["errors"].append("direct-child reaping deadline expired")
                break
            try:
                child.wait(timeout=max(0.0, deadline - time.monotonic()))
                result["reaped"] += 1
            except subprocess.TimeoutExpired:
                result["errors"].append(f"child {child.pid} was not reaped before the cleanup deadline")
            except Exception as error:
                failed = True
                result["errors"].append(f"wait {child.pid}: {type(error).__name__}: {error}")
        result["seconds"] = time.monotonic() - start
        if failed:
            result["status"] = "failed"
        elif result["reaped"] == result["tracked"] and not result["errors"]:
            result["status"] = "confirmed"
        return result


def install_worker():
    return WorkerOwnership()
