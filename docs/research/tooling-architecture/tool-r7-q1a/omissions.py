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
    ("group and parent attribution", "trial_evidence", "    reached = set(seeds)", "    reached = set(rows)",
     "QualificationEvidence.test_c04_c05_c17_recomputed_foreign", "admitted unrelated process"),
    ("outside identity continuity", "trial_evidence",
     '        for pid, value in results.items():\n            previous = self.open.setdefault(pid, None)',
     '        for pid, value in results.items():\n            previous = value if pid in self.open else None',
     "QualificationEvidence.test_c08_reused_pid", "accepted reused identity"),
    ("incomplete discovery", "trial_sampling", 'self.finish("failed", f"{self.kind}: {error}")',
     'self.outside.clear()\n            self.finish("failed", f"{self.kind}: {error}")',
     "FamilySampling.test_c11_memory_failure", "memory failure lost obligation"),
    ("unresolved lookup", "trial_sampling", "            failed = True\n        else:\n            verified",
     "            del outside[pid]\n            failed = True\n        else:\n            verified",
     "FamilySampling.test_c09_c10_failed_first_identity", "unresolved observation erased"),
    ("final coverage", "trial_evidence", 'observations(item["final"], self.open.keys())',
     'observations(item["final"], {p for p, _ in item["final"]})',
     "QualificationEvidence.test_c16_missing_final", "missing final accepted"),
    ("clearance reconstruction", "trial_evidence", 'require(data["family_clear"] is clear, "unsupported family clearance")',
     'clear = data["family_clear"]', "QualificationEvidence.test_c14_c15_c22_final_outcomes", "trusted clearance"),
    ("artifact inhibition", RUN, "if not result.safe:", "if not outcome.retired:",
     "Orchestration.test_c19_family_inhibits_publication", "unsafe family collection"),
    ("restart refusal", "trial_reservation", "for directory in (build, evidence):", "for directory in ():",
     "Orchestration.test_c20_family_restart_refusal", "unsafe family restart"),
    ("measurement reconstruction", "trial_evidence",
     'require(data["resource_measurement_complete"] is complete, "unsupported measurement completeness")',
     'complete = data["resource_measurement_complete"]',
     "QualificationEvidence.test_c21_unsupported_completeness", "accepted empty success"),
    ("generation compatibility", "trial_evidence", 'receipt["schema"] == data["schema"] == SCHEMA and ',
     '', "QualificationEvidence.test_c23_v2_and_mixed_generations", "accepted mixed generation"),
    ("descendants of retained members", "trial_sampling", "closure(children, group | (outside.keys() & table.keys()))",
     "closure(children, group) | (outside.keys() & table.keys())",
     "FamilySampling.test_c06_c07_retained_parent_and_independent_child", "missed child of retained member"),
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
    name = "test_qualify_native_ctest" if selection.startswith(("Orchestration", "QualificationEvidence")) else "test_trial_owner"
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
            row[mode] = dict(exit=process.returncode, source=process.stdout.split()[1], diagnostics=observed,
                             command=["python3.12", "-B", "omissions.py", str(index), mode])
            if mode == "intact":
                assert process.returncode == 0 and log.rstrip().endswith("OK"), log
            else:
                assert process.returncode == 1 and "FAILED (failures=" in log and any(expected in line and "AssertionError:" in line for line in observed), (name, log)
        assert row["intact"]["source"] != row["altered"]["source"]
        results.append(row)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    if len(sys.argv) == 3:
        child(int(sys.argv[1]), sys.argv[2] == "altered")
    else:
        run()
