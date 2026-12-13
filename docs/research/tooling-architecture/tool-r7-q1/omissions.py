"""Apply one in-memory source change per isolated Python test process."""
import hashlib
import importlib.machinery
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

ROOT = Path.cwd()
OWNER = "trial_owner"
RUN = "qualify-native-ctest"
TESTS = [
    ("exclusive wait", OWNER, 'self.record("acquire", self.pid)',
     'self.record("acquire", self.pid)\n                    self.ops.reap(self.pid)',
     "Retirement.test_q01_q02_preserve_natural", "exclusive consuming wait count"),
    ("reservation", OWNER, 'self.record(name, at=now)', 'self.ops.reap(self.pid)\n        self.record(name, at=now)',
     "Retirement.test_q03_surviving_writer", "reservation lost before TERM"),
    ("escalation recheck", OWNER, 'if not self.request("kill", signal.SIGKILL):',
     'self.ops.send(self.pid, signal.SIGKILL)\n        if False:',
     "Retirement.test_escalation_boundary", "KILL after graceful drain"),
    ("permanent seal", OWNER, 'self.sealed = True', 'self.sealed = False',
     "Retirement.test_q01_q02_preserve_natural", "consuming wait before seal"),
    ("terminal consistency", OWNER, 'elif self.first != status:', 'elif False:',
     "Retirement.test_q12_conflict", "contradictory status accepted"),
    ("failure latch", OWNER, 'self.failed = True', 'self.failed = op != "absent"',
     "Retirement.test_q10_q11_loss_and_permission", "retirement failure not latched"),
    ("observer shutdown", "trial_sampling", 'self.data["observers_closed"] = False',
     'self.data["observers_closed"] = True', "Native.test_q15_failed_shutdown", "delayed observer accepted"),
    ("artifact inhibition", RUN, 'raise RuntimeError(f"Unconfirmed trial retirement. Preserve {build} and {trial}")',
     "pass", "Orchestration.test_q17_q18_q19_refuse_unsettled", "unsettled artifact collection"),
    ("restart refusal", "trial_reservation", "for directory in (build, evidence):", "for directory in ():",
     "Orchestration.test_next_invocation_boundary", "admitted a later invocation"),
    ("independent replay", "trial_evidence", 'require(row["retired"] is retired, "unsupported retirement claim")',
     'retired = row["retired"]', "Retirement.test_q20_q21_receipt_reconstruction", "ValueError not raised"),
]


def child(index, mutate):
    _, module, before, after, selection, _ = TESTS[index]
    path = ROOT / "tools" / (module + ".py")
    source = path.read_text()
    assert source.count(before) == 1
    if mutate:
        source = source.replace(before, after)
    changed = compile(source, str(path), "exec")
    original = importlib.machinery.SourceFileLoader.get_code

    def override(loader, name):
        if Path(loader.path).resolve() == path:
            print("compiled", hashlib.sha256(source.encode()).hexdigest(), flush=True)
            return changed
        return original(loader, name)

    def forbidden(*args):
        raise AssertionError("unexpected real signal request")

    os.killpg = os.kill = forbidden
    importlib.machinery.SourceFileLoader.get_code = override
    name = "test_qualify_native_ctest" if selection.startswith("Orchestration") else "test_trial_owner"
    path_test = ROOT / "tests/integration" / (name + ".py")
    sys.path.insert(0, str(path_test.parent))
    sys.argv = [str(path_test), "-v", selection]
    runpy.run_path(str(path_test), run_name="__main__")


def run():
    results = []
    for index, (name, module, _, _, selection, expected) in enumerate(TESTS):
        row = dict(omission=name, module=module, test=selection, expected=expected)
        for mode in ("intact", "altered"):
            process = subprocess.run([sys.executable, "-B", __file__, str(index), mode], capture_output=True,
                                     text=True, timeout=20)
            log = process.stderr
            assert process.stdout.startswith("compiled ") and selection.split(".")[1] in log, (name, process.stdout, log)
            assert "Ran 1 test" in log and "ERROR:" not in log and "unexpected real signal" not in log, log
            observed = [line for line in log.splitlines() if "AssertionError:" in line or expected in line]
            row[mode] = dict(exit=process.returncode, source=process.stdout.split()[1], diagnostics=observed)
            if mode == "intact":
                assert process.returncode == 0 and log.rstrip().endswith("OK"), log
            else:
                assert process.returncode == 1 and "FAILED (failures=" in log and expected in log, (name, log)
        assert row["intact"]["source"] != row["altered"]["source"]
        results.append(row)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    if len(sys.argv) == 3:
        child(int(sys.argv[1]), sys.argv[2] == "altered")
    else:
        run()
