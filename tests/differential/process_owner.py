"""Own differential commands without releasing their group identity before cleanup.

Only this owner may reap its direct child; SIGCHLD must retain its default
disposition. Descendants must remain in the new session's process group.
This is not containment for executables that deliberately detach.
"""
from contextlib import closing, contextmanager
import errno
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import threading
import time

# Reuse the reviewed bounded kernel query without activating profiler guards.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks/compilation"))
from profile_ownership import CLEANUP_SECONDS, _darwin_group_members


class CleanupFailure(ValueError):
    def __init__(self, result):
        super().__init__(f"differential cleanup unconfirmed (reap returncode={result['returncode']}): "
                         + "; ".join(result["errors"]))
        self.cleanup = result


@contextmanager
def cleanup_stops():
    """Repeated user stops cannot interrupt the bounded retirement sequence."""
    previous = {}
    if threading.current_thread() is threading.main_thread():
        for sig in (signal.SIGINT, signal.SIGTERM):
            previous[sig] = signal.signal(sig, signal.SIG_IGN)
    try:
        yield
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


class ProcessOwner:
    def __init__(self, args, **options):
        if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
            raise ValueError("differential owner requires default SIGCHLD and exclusive reaping")
        if sys.platform != "darwin" and not hasattr(os, "WNOWAIT"):
            raise ValueError("non-reaping process observation is unavailable")
        self._lock = threading.RLock()
        self._process = None
        self._exited = False
        self.cancelled = False
        self._signals_finished = False
        self._group_had_descendants = False
        self._errors = []
        self.cleanup = None
        owner = self

        class OwnedProcess(subprocess.Popen):
            def __init__(process, *arguments, **keywords):
                owner._process = process
                super().__init__(*arguments, **keywords)

        try:
            OwnedProcess(args, start_new_session=True, **options)
        except BaseException as error:
            if getattr(self._process, "pid", None) is not None:
                # Popen may reap a failed exec before raising its launch error.
                if self.returncode is not None:
                    self._signals_finished = True
                error.cleanup = self.close()
                if error.cleanup["status"] != "confirmed":
                    error.add_note(str(CleanupFailure(error.cleanup)))
            raise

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

    def _observe(self, timeout):
        """Observe exit, never poll/wait the Popen leader before group cleanup."""
        timeout = None if timeout is None else max(0, timeout)
        deadline = None if timeout is None else time.monotonic() + max(0, timeout)
        if sys.platform == "darwin":
            with closing(select.kqueue()) as queue:
                event = select.kevent(self.pid, filter=select.KQ_FILTER_PROC,
                                     flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT,
                                     fflags=select.KQ_NOTE_EXIT)
                try:
                    events = queue.control([event], 1, timeout)
                except ProcessLookupError:
                    # An already-exited child can no longer accept a knote.
                    # Exclusive reaping still reserves its PID for cleanup.
                    return True
                if events and events[0].flags & select.KQ_EV_ERROR:
                    if events[0].data == errno.ESRCH:
                        return True
                    raise OSError(events[0].data, "Darwin exit observation failed")
                return bool(events and events[0].fflags & select.KQ_NOTE_EXIT)
        while True:
            try:
                result = os.waitid(os.P_PID, self.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
            except ChildProcessError:
                with self._lock:
                    self._signals_finished = True
                    self._errors.append("exclusive child ownership lost before cleanup")
                raise
            if result is not None:
                return True
            if deadline is not None and time.monotonic() >= deadline:
                return False
            time.sleep(0.001 if deadline is None else min(0.001, max(0, deadline - time.monotonic())))

    def wait(self, timeout=None):
        if self.cleanup is None and not self._observe(timeout):
            raise subprocess.TimeoutExpired(self._process.args, timeout)
        with self._lock:
            if self.cleanup is None:
                self._exited = True
                self.close()
            if self.cancelled:
                raise KeyboardInterrupt("differential worker cancelled")
            if not self.cleanup["direct_reaped"]:
                raise CleanupFailure(self.cleanup)
            if not self._exited:
                raise ValueError("command was closed before observing its exit")
            return self.returncode

    def terminate_group(self):
        with self._lock:
            if self._signals_finished or self.cancelled:
                return
            # Reserve a natural exit already visible at the cancellation boundary.
            try:
                self._exited = self._exited or self._observe(0)
            except OSError as error:
                self._errors.append(f"cancellation exit observation: {error}")
            self.cancelled = not self._exited
            self._terminate_group()

    def _send(self, operation, function, identity, sig):
        try:
            function(identity, sig)
        except ProcessLookupError:
            pass
        except Exception as error:
            self._errors.append(f"{operation}({identity}, {sig}): {error}")

    def _terminate_group(self):
        """Signal only while close still reserves the leader."""
        with self._lock:
            if self._signals_finished:
                return
            if self.returncode is not None:
                self._errors.append("leader reaped outside differential owner")
                self._signals_finished = True
                return
            sole_exited = False
            if self._exited and sys.platform == "darwin":
                try:
                    members = _darwin_group_members(self.pid)
                    sole_exited = members == (self.pid,)
                    self._group_had_descendants = any(pid != self.pid for pid in members)
                except Exception as error:
                    self._errors.append(f"Darwin group membership: {error}")
            if not sole_exited:
                self._send("killpg", os.killpg, self.pid, signal.SIGKILL)
            # Also covers a constructor exception before setsid completed.
            self._send("kill", os.kill, self.pid, signal.SIGKILL)
            self._signals_finished = True

    def close(self):
        with self._lock, cleanup_stops():
            if self.cleanup is not None:
                return self.cleanup
            deadline = time.monotonic() + CLEANUP_SECONDS
            result = self.cleanup = {"status": "unconfirmed", "group": self.pid,
                                     "direct_reaped": False, "group_empty": False,
                                     "returncode": None, "exit_observed": self._exited and not self.cancelled,
                                     "errors": self._errors}
            try:
                self._terminate_group()
                # On Darwin a retiring orphan can leave a zombie-only group
                # after leader reap. Keep its identity reserved while known
                # descendants settle, within the original cleanup budget.
                if self._group_had_descendants and not self._errors:
                    try:
                        while time.monotonic() < deadline and _darwin_group_members(self.pid) != (self.pid,):
                            time.sleep(min(0.01, max(0, deadline - time.monotonic())))
                    except Exception as error:
                        self._errors.append(f"Darwin group settlement: {error}")
                try:
                    result["returncode"] = self._process.wait(timeout=max(0, deadline - time.monotonic()))
                    result["direct_reaped"] = True
                except Exception as error:
                    self._errors.append(f"leader wait: {error}")
                while True:
                    try:
                        os.killpg(self.pid, 0)
                    except ProcessLookupError:
                        result["group_empty"] = True
                        break
                    except OSError as error:
                        self._errors.append(f"group absence probe: {error}")
                        break
                    if time.monotonic() >= deadline:
                        self._errors.append("group absence not confirmed before cleanup deadline")
                        break
                    time.sleep(min(0.01, max(0, deadline - time.monotonic())))
            finally:
                for stream in (self._process.stdin, self.stdout, self.stderr):
                    if stream is not None and not stream.closed:
                        try:
                            stream.close()
                        except Exception as error:
                            self._errors.append(f"stream close: {error}")
                if result["direct_reaped"] and result["group_empty"] and not self._errors:
                    result["status"] = "confirmed"
            return result
