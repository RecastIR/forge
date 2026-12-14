"""Public harmless command traces and replay of legacy summaries. No PE or workload."""
import ast
import errno
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, "tests/differential")
import test_differential as tests
import native
from invocation import producer as plan, scope
import retirement

diff = tests.diff
checks = Path(os.environ["O"]) / "checks"
producer = os.environ["WORKER_REV"]
assert subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip() == producer
assert (platform.system(), platform.machine()) == ("Darwin", "arm64")


def historical():
    records = json.loads((checks / "history.json").read_bytes())
    source = subprocess.check_output(["git", "show", "d2b5e9850d423aacb5df9c34719a29a76c9d3e6c:tests/differential/native.py"])
    original = subprocess.check_output(["git", "show", records["ordinary"][3]["producer"] + ":tests/differential/native.py"])
    assert source == original
    function, = [node for node in ast.parse(source).body if getattr(node, "name", "") == "confirmed_cleanup"]
    namespace = {}
    exec(compile(ast.Module(body=[function], type_ignores=[]), "pinned native.py", "exec"), namespace)
    summaries = dict(sbb=records["sbb"]["o2"]["cleanup"], diagnostic=records["diagnostic"]["sbb"]["cleanup"])
    summaries.update({k: v["cleanup"] for k, v in records["workspace"]["variants"].items()})
    outcomes = {k: namespace["confirmed_cleanup"](v, 0) for k, v in summaries.items()}
    assert not outcomes["sbb"] and all(v for k, v in outcomes.items() if k != "sbb")
    assert not any(retirement.confirmed_cleanup(v, 0) for v in summaries.values())
    return dict(pinned_source_sha256=sha256(source).hexdigest(), historical=outcomes, current_admissions=[])


def restricted():
    test = tests.ArtifactTests("test_compound_execution_reaches_case_and_suite")
    test.setUp()
    launches = []
    real_probe = os.killpg
    def denied(pid, sig):
        if sig == 0:
            raise PermissionError(errno.EPERM, "injected after successful wait")
        return real_probe(pid, sig)
    try:
        # Keep a reference to the real command when installing the caller seam.
        execute = native.execute
        def observed(exe, args, work, **capture):
            launches.append(work.name)
            return execute(sys.executable, ["-c", "print(5)"], work, **capture)
        with patch.object(os, "killpg", denied), patch.object(diff, "analyze", return_value=test.selected), \
                patch.object(diff, "lift", test.lift_fixture), patch.object(native, "build", test.build_fixture), \
                patch.object(native, "execute", observed), patch.object(diff, "native_differences") as compare:
            name = test.case["fixture_id"]
            status, suite = test.invoke(name)
            folder = test.root / "output" / test.config / name
            assert status == 1 and suite["status"] == "failed"
            assert (folder / "baseline/stdout.bin").read_bytes() == test.wanted.stdout
            compare.assert_not_called()
            row = diff.read_json(folder / "result.json")
            actual = row["variants"]["baseline"]
            assert actual["native_process_status"] == 0 and actual["stages"]["comparison"] == "not_run"
            assert retirement.replay(actual["cleanup"])["status"] == "unconfirmed"
            with test.assertRaisesRegex(ValueError, "unsettled"):
                test.invoke(name)
            with test.assertRaisesRegex(ValueError, "unsettled"):
                diff.reject_unowned(folder)
            assert launches == ["baseline"]
            return dict(launches=launches, restart="refused", publication="refused", result=row, suite=suite)
    finally:
        test.doCleanups()


def traces():
    result = {}
    before = len(os.listdir("/dev/fd"))
    for name, script, options, expected in (
            ("natural", "print(5)", {}, 0),
            ("nonzero", "raise SystemExit(7)", {"require_zero": False}, 7),
            ("signal", "import os, signal; os.kill(os.getpid(),signal.SIGTERM)", {}, -signal.SIGTERM),
            ("output_limit", "import os,time; os.write(1, b'0123456789'); time.sleep(4)", {"limit": 4}, None),
            ("timeout", "import time; time.sleep(4)", {"timeout": .12}, None),
            ("writer", "import subprocess,sys; subprocess.Popen([sys.executable,'-c','import time; time.sleep(4)'])",
             {"timeout": .4}, None)):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            stage = plan("control", work)
            with native.invocation(work), native.commands() as records, scope(producer=stage, fixture=name):
                try:
                    output = native.execute(sys.executable, ["-c", script], work, **options)
                    assert output.exit_code == expected
                except native.ExecutionFailure as error:
                    assert error.outcome == {"writer": "timeout", "signal": "signaled"}.get(name, name)
                    assert error.status == expected
            assert len(records) == 1
            row, = records
            assert retirement.confirmed_cleanup(row["cleanup"], expected) == (expected is not None)
            assert row["cleanup"]["group_empty"] and row["cleanup"]["direct_reaped"]
            result[name] = dict(plan=stage, entry=row)
    after = len(os.listdir("/dev/fd"))
    assert before == after
    return dict(before=before, after=after, commands=result)


def verify(document):
    assert document["producer"] == producer
    for name, control in document["traces"]["commands"].items():
        row, stage = control["entry"], control["plan"]
        retirement.validate_history(dict(commands=[row], commands_sha256=retirement.command_digest([row])), stage)
        assert row["command"] == "execute" and row["invocation"]["fixture"] == name
        events = row["cleanup"]["retirement"]["events"]
        begin, = [v[2] for _, op, v in events if op == "primary"]
        assert events[-1][0] - begin < retirement.SECOND
        if name == "writer":
            assert any(op == "scan" and len(v[1]) == 2 for _, op, v in events)
    failed = document["denial"]["result"]["variants"]["baseline"]
    assert retirement.replay(failed["cleanup"])["status"] == "unconfirmed"
    assert [v for _, op, v in failed["cleanup"]["retirement"]["events"] if op == "absence"] == [errno.EPERM]
    assert document["legacy"] == historical()


if sys.argv[1:] == ["replay"]:
    verify(json.loads((checks / "observations.json").read_bytes()))
else:
    evidence = dict(producer=producer, platform=platform.platform(), python=sys.version,
                    legacy=historical(), traces=traces(), denial=restricted())
    verify(evidence)
    print(json.dumps(evidence, indent=2))
