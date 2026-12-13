"""Run only against the pinned, uncorrected checkout. No signal reaches the kernel."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

base = Path(sys.argv[1]).resolve()
assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=base).strip() == b"86b87ea4d9213d15642877f60084ea251d3ad29c"
sys.path.insert(0, str(base / "tools"))
spec = importlib.util.spec_from_file_location("old", base / "tools/qualify-native-ctest.py")
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
program = """
import os, sys, time
from pathlib import Path
def await_release():
    end = time.monotonic() + 12
    while not Path("release").exists() and time.monotonic() < end:
        time.sleep(.005)
if sys.argv[1] == "writer":
    if os.fork():
        os._exit(0)
    Path("ready").touch()
    await_release()
    print("late bytes", flush=True)
    os.close(1)
    os.close(2)
    Path("closed").touch()
    os._exit(0)
Path("ready").touch()
if sys.argv[1] != "natural":
    await_release()
sys.exit(7 if sys.argv[1] == "timeout" else 0)
"""


def rendezvous(path):
    until = time.monotonic() + 5
    while not path.exists():
        assert time.monotonic() < until, path
        time.sleep(.005)


def execute(mode, root):
    events = []
    waiter = os.waitpid

    def wait(pid, flags):
        result = waiter(pid, flags)
        if result[0]:
            events.append(["consumed", os.waitstatus_to_exitcode(result[1])])
        return result

    class Child(subprocess.Popen):
        def __init__(self, command, **kwargs):
            super().__init__([sys.executable, "-IB", "-c", program, mode], **(kwargs | {"cwd": root}))
            rendezvous(root / "ready")
            events.append(["acquired", self.pid])

        def wait(self, timeout=None):
            if timeout == old.TRIAL_TIMEOUT and mode in ("term", "timeout"):
                events.append(["injected deadline"])
                raise subprocess.TimeoutExpired(self.args, timeout)
            return super().wait(timeout)

    def intercept(pid, sig):
        assert pid == events[0][1]
        events.append([sig.name, {"reserved": not any(e[0] == "consumed" for e in events)}])
        (root / "release").touch()

    def cleanup(pid, known):
        # Inject survivor at the observation boundary. Writer also holds real output.
        events.append(["settlement", mode in ("writer", "natural")])
        return {"after_settling": [{"group": pid}] if mode in ("writer", "natural") else []}

    try:
        with patch.object(old, "sample_processes", lambda *a: None), patch.object(old, "record_memory", lambda m: {}), \
                patch.object(old, "observe_cleanup", cleanup), patch.object(subprocess, "Popen", Child), \
                patch.object(os, "killpg", intercept), patch.object(os, "waitpid", wait):
            result = old.run_ctest(root, root, 1)
    finally:
        (root / "release").touch()
    if mode == "writer":
        rendezvous(root / "closed")
        assert b"late bytes" in (root / "ctest.log").read_bytes()
        events.append(["late output confirmed"])
    assert sum(e[0] == "consumed" for e in events) == 1
    assert ["SIGKILL", {"reserved": False}] in events
    assert ["SIGTERM", {"reserved": mode in ("term", "timeout")}] in events
    return dict(case=mode, sequence=events, consuming_waits=1, primary="timeout" if result["timed_out"] else "exit 0",
                ctest_exit=result["ctest_exit"], cleanup=result["cleanup"], signal_delivery=False)


def admission(root):
    build = root / "dev"
    logs = build / "Testing/Temporary"
    logs.mkdir(parents=True)
    (root / "setup").mkdir()
    old.write_json(root / "setup/inventory.json", {"tests": []})
    calls = []

    def simulate(build, trial, workers, profile):
        calls.append(str(trial.relative_to(root)))
        (logs / "LastTest.log").write_text("still mutable")
        return {"cleanup": {"after_settling": [{"group": 123}]}}

    with patch.multiple(old, checked_output=lambda *a: '{"tests":[]}', configured_commands=lambda *a: [],
                        run_ctest=simulate):
        for i in (1, 2):
            try:
                old.measure(build, root, i, [1, 2])
            except RuntimeError as e:
                assert "Could not verify" in str(e)
            else:
                raise AssertionError("expected same-invocation failure")
            assert (old.trial_dir(root, i, 1) / "LastTest.log").read_text() == "still mutable"
    assert calls == ["round-1/jobs-1", "round-2/jobs-1"]
    return dict(case="downstream", launches=calls, consuming_waits=0, primary="injected", cleanup="unconfirmed",
                log_copied=True, same_call_next=False, separate_round_admitted=True, signals=[])


rows = []
for scenario in ("natural", "term", "timeout", "writer", "downstream"):
    with tempfile.TemporaryDirectory() as temp:
        rows.append(admission(Path(temp)) if scenario == "downstream" else execute(scenario, Path(temp)))
print(json.dumps(rows, indent=2))
