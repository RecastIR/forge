"""Run only at the consolidated baseline. No signal reaches the kernel."""
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

sys.path.insert(0, "tests/differential")
sys.path.insert(0, "tests/differential/reference")
import native
import process_owner as owner
import test_differential as tests

assert subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip() == "d2b5e9850d423aacb5df9c34719a29a76c9d3e6c"
results = {}
for scenario in ("running", "expired", "missing-leader", "lost-wait"):
    events = []
    def group(pid, sig):
        events.append("group" if sig else "absence")
        if not sig:
            raise ProcessLookupError()
    def members(pid):
        events.append("members")
        return (43,) if scenario == "missing-leader" else (42,43)
    def wait(process, timeout):
        events.append("wait")
        return 0
    def launch(process, *args, **kwargs):
        process.pid, process.returncode = 42, None
        process.stdin = process.stdout = process.stderr = None
    with patch.object(subprocess.Popen, "__init__", launch), patch.object(subprocess.Popen, "wait", wait), \
         patch.object(os, "killpg", group), patch.object(os, "kill", lambda *a: events.append("direct")), \
         patch.object(owner, "_darwin_group_members", members), patch.object(sys, "platform", "darwin"), \
         patch.object(owner, "CLEANUP_SECONDS", 0 if scenario == "expired" else 1):
        p = owner.ProcessOwner(["synthetic"])
        p._exited = scenario in ("expired", "missing-leader")
        if scenario == "lost-wait":
            with patch.object(p, "_observe", side_effect=ChildProcessError("lost wait")):
                p.terminate_group()
        receipt = p.close()
        results[scenario] = dict(events=events[:10], count=len(events), receipt=receipt)
results["summary_only"] = native.confirmed_cleanup(results["expired"]["receipt"], 0)
test = tests.ArtifactTests("test_compound_execution_reaches_case_and_suite")
test.setUp()
try:
    launches = []
    def failed(*args, **kwargs):
        launches.append(args[2].name)
        raise native.CleanupFailure(dict(status="unconfirmed", group=42, direct_reaped=True,
                                         group_empty=False, returncode=0, exit_observed=True, errors=["EPERM"]))
    with patch.object(tests.diff, "analyze", return_value=test.selected), patch.object(tests.diff, "lift", test.lift_fixture), \
         patch.object(native, "build", test.build_fixture), patch.object(native,"execute", failed):
        for i in range(2):
            assert test.invoke(test.case["fixture_id"])[0] == 1
        results["after_failure_and_restart"] = launches
finally:
    test.doCleanups()
print(json.dumps(results, indent=2))
