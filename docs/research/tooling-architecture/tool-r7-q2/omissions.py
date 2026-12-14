"""One isolated process per control. Kernel intercepts every child operation."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

mutations = [
    ("exclusive waiter", "process_owner", 'raise RuntimeError("only the differential owner may consume child status")',
     "return os.waitpid(self.pid, 0)", "reserved_and_sealed", "implicit wait permitted"),
    ("reserved leader", "process_owner", 'self.record("request", target)',
     'self.record("request", target)\n        os.waitpid(self.pid, 0)', "reserved_and_sealed",
     "wait before sealing or duplicate consumption"),
    ("authority revalidation", "process_owner", 'status = self.sample()\n        self.record("authority", status)',
     'status = self.first\n        self.record("authority", status)', "revalidate", "operation after authority loss"),
    ("singleton before reap", "retirement", "if status is not None and members == [pid]:",
     "if status is not None:", "singleton_required", "accepted extra member"),
    ("permanent seal", "process_owner", 'self.sealed = True\n            self.record("seal")',
     'self.record("seal")', "reserved_and_sealed", "wait before sealing or duplicate consumption"),
    ("terminal consistency", "process_owner", "if self.first is not None and status != self.first:",
     "if False:", "conflict", "changed sample ignored"),
    ("permanent failure", "retirement", 'errors.append(value[0] + ": " + value[1])',
     "pass", "permanent_failure", "earlier failure forgotten"),
    ("final absence", "retirement", " or not absent or closed", " or closed", "final_absence_required",
     "missing absence admitted"),
    ("EPERM restrictive", "process_owner", "except ProcessLookupError:\n                self.record(\"absence\"",
     "except (ProcessLookupError, PermissionError):\n                self.record(\"absence\"",
     "probes", "absence outcome misclassified"),
    ("continuation", "native", "def check(self):\n        if self.unsettled:", "def check(self):\n        return\n        if self.unsettled:",
     "no_continuation", "admitted after uncertainty"),
    ("independent reconstruction", "retirement",
     'require(json.dumps(derived, sort_keys=True) == json.dumps(cleanup, sort_keys=True), "contradictory summary")',
     "pass", "incomplete_and_contradictory_receipts", "contradictory summary admitted"),
]

if len(sys.argv) == 1:
    results = []
    for i, change in enumerate(mutations):
        for mode in ("intact", "altered"):
            command = [sys.executable, "-B", sys.argv[0], str(i), mode]
            run = subprocess.run(command, timeout=10, capture_output=True, text=True)
            if run.returncode or run.stderr:
                raise RuntimeError((command, run.stdout, run.stderr))
            results.append(json.loads(run.stdout))
    print(json.dumps(results, indent=2))
    sys.exit()

index, mode = int(sys.argv[1]), sys.argv[2]
label, module, old, new, test, expected = mutations[index]
sys.path.insert(0, "tests/differential")
path = Path("tests/differential", module + ".py")
raw = path.read_text()
assert raw.count(old) == 1
effective = raw if mode == "intact" else raw.replace(old, new)
target = __import__(module)
exec(compile(effective, str(path), "exec"), vars(target))
import test_retirement
result = unittest.TestResult()
def forbidden(*args, **kwargs):
    raise AssertionError("unintercepted primitive")
with patch.object(os, "kill", forbidden), patch.object(os, "killpg", forbidden), \
        patch.object(os, "waitpid", forbidden), patch.object(subprocess.Popen, "__init__", forbidden):
    test_retirement.Retirement("test_" + test).run(result)
messages = ["AssertionError:" + trace.split("AssertionError:", 1)[1].strip() for _, trace in result.failures]
assert not result.errors and not result.skipped and result.testsRun == 1, (result.errors, result.skipped)
assert (not messages if mode == "intact" else len(messages) == 1 and expected in messages[0]), messages
print(json.dumps(dict(command=[sys.executable, "-B", *sys.argv], boundary=label, mode=mode,
                      source=str(path), sha256=hashlib.sha256(effective.encode()).hexdigest(),
                      test=test, expected=expected if mode == "altered" else "pass", observed=messages or ["pass"])))
