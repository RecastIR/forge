"""Old profiler nested-worker escape; the disposable Linux harness owns/reaps every PID."""

import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import tempfile
import time
from unittest import mock


HERE = Path(__file__).resolve().parent
SOURCE = HERE / "old_profile_validation.py"
spec = importlib.util.spec_from_file_location("old_profile_validation", SOURCE)
profile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(profile)


def reap_owned(pid, seconds=2):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        found, status = os.waitpid(pid, os.WNOHANG)
        if found:
            return os.waitstatus_to_exitcode(status)
        select.select([], [], [], min(0.01, max(0, deadline - time.monotonic())))
    raise TimeoutError(f"owned child {pid} was not reaped within {seconds}s")


def read_ready(fd, seconds, length=256):
    if not select.select([fd], [], [], seconds)[0]:
        raise TimeoutError("fixture pipe handshake did not arrive")
    return os.read(fd, length)


def reap_remaining_owned(seconds=2):
    """Only this disposable harness's children, including adopted fixture children."""
    deadline = time.monotonic() + seconds
    reaped = []
    while time.monotonic() < deadline:
        try:
            found, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            return reaped
        if found:
            reaped.append({"pid": found, "exit_code": os.waitstatus_to_exitcode(status)})
        else:
            select.select([], [], [], min(0.01, max(0, deadline - time.monotonic())))
    raise TimeoutError("fixture children did not retire after closing every control pipe")


def main():
    if sys.platform != "linux":
        raise RuntimeError("This old-source negative-control harness uses Linux subreaping only for fixture cleanup")
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0):  # PR_SET_CHILD_SUBREAPER; scoped to this disposable harness.
        raise OSError(ctypes.get_errno(), "PR_SET_CHILD_SUBREAPER")
    evidence = {
        "scenario": "outer-timeout-with-active-nested-run-attempt",
        "source_revision": "98458fa2c43e904f24eff8f9e3b9e553714c6fe0",
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "fixture_cleanup": "exact owned PIDs; disposable Linux subreaper; bounded waits; no process listing",
    }
    with tempfile.TemporaryDirectory(prefix="forge-old-owner-") as temporary:
        root = Path(temporary)
        pipes = {}
        for name in ("ready", "control", "response"):
            os.mkfifo(root / name)
            pipes[name] = os.open(root / name, os.O_RDWR | os.O_NONBLOCK)
        child = root / "nested.py"
        child.write_text(
            "import json, os, select, sys\n"
            "from pathlib import Path\n"
            "root = Path(sys.argv[1])\n"
            "ready = os.open(root / 'ready', os.O_WRONLY | os.O_NONBLOCK)\n"
            "control = os.open(root / 'control', os.O_RDONLY | os.O_NONBLOCK)\n"
            "response = os.open(root / 'response', os.O_WRONLY | os.O_NONBLOCK)\n"
            "os.write(ready, (json.dumps({'pid': os.getpid(), 'pgid': os.getpgrp(), 'sid': os.getsid(0)}) + '\\n').encode())\n"
            "os.close(ready)\n"
            "while select.select([control], [], [], 10)[0]:\n"
            "    command = os.read(control, 1)\n"
            "    if command == b'p':\n"
            "        os.write(response, b'alive')\n"
            "    else:\n"
            "        break\n"
            "os.close(control)\n"
            "os.close(response)\n"
        )
        outer = root / "outer.py"
        outer.write_text(
            "import sys\n"
            "from pathlib import Path\n"
            f"sys.path.insert(0, {str(HERE)!r})\n"
            "import old_profile_validation as profile\n"
            f"profile.run_attempt([sys.executable, {str(child)!r}, {str(root)!r}], "
            f"Path({str(root / 'nested-attempt')!r}), 8, cwd=Path({str(root)!r}))\n"
        )
        command = [sys.executable, "-B", str(outer)]
        real_popen = subprocess.Popen
        process = None
        child_pid = None
        child_reaped = False

        def spawn(*args, **kwargs):
            nonlocal process, child_pid
            process = real_popen(*args, **kwargs)
            wait = process.wait
            first = True

            def synchronized_wait(timeout=None):
                nonlocal first, child_pid
                if first:
                    first = False
                    child_record = json.loads(read_ready(pipes["ready"], 5))
                    child_pid = child_record["pid"]
                    evidence["nested_worker"] = child_record
                    evidence["outer_worker"] = {"pid": process.pid, "pgid": os.getpgid(process.pid),
                                                "sid": os.getsid(process.pid)}
                return wait(timeout=timeout)

            process.wait = synchronized_wait
            return process

        try:
            with mock.patch.object(profile.subprocess, "Popen", side_effect=spawn):
                result = profile.run_attempt(command, root / "outer-attempt", 0.05, cwd=root)
            evidence["outer_result"] = result
            os.write(pipes["control"], b"p")
            evidence["nested_alive_after_outer_return"] = read_ready(pipes["response"], 2, 5) == b"alive"
            evidence["nested_owned_boundary_assertion"] = (
                "failed-as-expected" if evidence["nested_alive_after_outer_return"] else "passed")
            os.write(pipes["control"], b"q")
            evidence["nested_fixture_exit_code"] = reap_owned(child_pid)
            child_reaped = True
            evidence["outer_fixture_reaped"] = process.returncode is not None
        finally:
            for fd in pipes.values():
                os.close(fd)
            if process is not None and process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=2)
            if child_pid is not None and not child_reaped:
                try:
                    os.kill(child_pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                evidence["nested_fixture_exit_code"] = reap_owned(child_pid)
                child_reaped = True
            evidence["additional_owned_children_reaped"] = reap_remaining_owned()
            evidence["fixture_cleanup_confirmed"] = child_reaped and process is not None and process.returncode is not None
    (HERE / "result.json").write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
    print(json.dumps(evidence, indent=2, sort_keys=True))
    return 0 if evidence["nested_alive_after_outer_return"] and evidence["fixture_cleanup_confirmed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
