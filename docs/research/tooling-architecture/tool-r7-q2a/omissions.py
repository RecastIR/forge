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
    ("scratch-root protection", "test_native_differential", "diff.native.scratch(OUTPUT.parent)",
     '__import__("tempfile").TemporaryDirectory(dir=diff.BUILD)', "scratch_location", "unprotected negative scratch"),
    ("reservation verification", "native", "stop.reservation.verify(*paths)", "pass",
     "lost_claim_before_launch", "reservation verification omitted"),
    ("durable refusal", "native", "if not stop.unsettled:", "if True:",
     "retained_after_return", "quarantine lost"),
    ("transfer inhibition", "native", "with admission(scratch, work):", "with nullcontext():",
     "intermediate_transfer_after_peer_refusal", "transferred after refusal"),
    ("invocation binding", "retirement", 'require(acquisition[3] == command_digest(facts), "acquired invocation differs")',
     "pass", "acquired", "accepted acquired invocation differs"),
    ("expected argv", "retirement", 'require(facts["argv"] == list(map(str, argv)), "expected argv for " + role)',
     "pass", "expected_argv", "accepted expected argv for lift"),
    ("actual argv", "retirement", 'require(acquisition[1] == argv_digest(argv), "acquired argv differs")',
     "pass", "acquired_argv", "accepted acquired argv differs"),
    ("case", "retirement", 'facts["fixture"] == name and facts["config"]', 'facts["config"]',
     "only_case", "accepted case, configuration or variant"),
    ("variant", "retirement", ' and facts["variant"] == variant,', ',', "variant", "accepted case, configuration or variant"),
    ("producer", "retirement", 'and facts.get("producer") == command_digest(producer)', '',
     "run", "accepted producer identity"),
    ("occurrence", "retirement", 'and facts["ordinal"] == pos', '', "occurrence", "accepted unique command occurrence"),
    ("configuration", "retirement", 'graphs[tree] == (facts["config"], facts["inputs"].get("configuration"))',
     "True", "only_graph", "accepted missing or foreign configuration authority"),
    ("completeness", "retirement", 'require(cursor == len(records), "unexpected command")', "pass",
     "completeness", "accepted unexpected command"),
    ("generation", "retirement", 'and trace["schema"] == SCHEMA', '', "generation", "accepted generation"),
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
assert raw.count(old) == 1, (old, raw.count(old))
effective = raw if mode == "intact" else raw.replace(old, new)
target = __import__(module)
exec(compile(effective, str(path), "exec"), vars(target))
import test_retirement
result = unittest.TestResult()
def forbidden(*args, **kwargs):
    raise AssertionError("unintercepted primitive")
with patch.object(os, "kill", forbidden), patch.object(os, "killpg", forbidden), \
        patch.object(os, "waitpid", forbidden), patch.object(subprocess.Popen, "__init__", forbidden):
    # Exercise isolated predicates even when a later redundant check would
    # also reject a full record. Never count that later rejection as a pass.
    if test == "scratch_location":
        from test_quarantine import Quarantine, negative, native
        class suite(Quarantine):
            def test_scratch_location(self):
                cls = negative.NativeDifferentialTests
                cls.setUpClass()
                self.addCleanup(cls.doClassCleanups)
                self.assertTrue(native.negative_projects.get().root.is_relative_to(self.root),
                                "unprotected negative scratch")
    elif test in ("only_case", "only_graph"):
        from test_invocation import Binding, rebind
        from retirement import check_graph
        class suite(Binding):
            def test_only_case(self):
                self.rows[0]["invocation"]["fixture"] = "unit/other"
                rebind(self.rows[0])
                self.rejected("case, configuration or variant")

            def test_only_graph(self):
                graphs = {}
                tree = self.rows[3]["invocation"]["graph"]
                check_graph(self.rows[3], graphs, tree)
                self.rows[4]["invocation"]["inputs"]["configuration"] = "f"*64
                rebind(self.rows[4])
                with self.assertRaisesRegex(ValueError, "missing or foreign configuration authority",
                                            msg="accepted missing or foreign configuration authority"):
                    check_graph(self.rows[4], graphs, tree)
    elif index < 11:
        suite = test_retirement.Retirement
    elif index < 15:
        from test_quarantine import Quarantine as suite
    else:
        from test_invocation import Binding as suite
    from contextlib import redirect_stderr
    from io import StringIO
    with redirect_stderr(StringIO()):
        suite("test_" + test).run(result)
messages = ["AssertionError:" + trace.split("AssertionError:", 1)[1].strip() for _, trace in result.failures]
assert not result.errors and not result.skipped and result.testsRun == 1, (result.errors, result.skipped)
assert (not messages if mode == "intact" else len(messages) == 1 and expected in messages[0]), messages
if index >= 11 and mode == "altered":
    assert "does not match" not in messages[0] and "Traceback" not in messages[0], messages
print(json.dumps(dict(command=[sys.executable, "-B", *sys.argv], boundary=label, mode=mode,
                      source=str(path), sha256=hashlib.sha256(effective.encode()).hexdigest(),
                      test=test, expected=expected if mode == "altered" else "pass", observed=messages or ["pass"])))
