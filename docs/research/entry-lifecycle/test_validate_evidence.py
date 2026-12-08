"""The retained CI.4c evidence validates, and each kind of contradiction is rejected.

The mutation tests use a small synthetic package so that every rule is exercised even while a
retained arm is recorded as not run.
"""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_evidence  # noqa: E402

FIXTURE = "lifecycle-return.exe"
OBSERVER = "lifecycle-observer.exe"


def launch(label, outcome="exited", process_exit=42, mismatches=(), observer_exit=0):
    return {"label": label, "id": "L01", "name": FIXTURE, "sha256": "a" * 64, "identity": "producer-sha256sums",
            "observation": {"outcome": outcome, "process_exit": process_exit, "observer_exit": observer_exit},
            "hypothesis_mismatches": list(mismatches)}


def report(environment, launches):
    return {"schema": validate_evidence.REPORT_SCHEMA, "environment": environment,
            "authority": validate_evidence.AUTHORITY[environment], "arm": "idle",
            "run": {"GITHUB_RUN_ID": "100", "GITHUB_RUN_ATTEMPT": "1"},
            "observer": {"name": OBSERVER, "sha256": "b" * 64, "identity": "producer-sha256sums"},
            "inputs_sha256sums": "c" * 64, "launches": launches}


class Synthetic(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        documents = {
            "fixtures.json": {"schema": validate_evidence.FIXTURES_SCHEMA, "producer": {"run_id": 1},
                              "sha256sums": "c" * 64, "sha256": {FIXTURE: "a" * 64, OBSERVER: "b" * 64}},
            "runs.json": {"schema": validate_evidence.RUNS_SCHEMA, "budget_runner_minutes": 60,
                          "used_runner_minutes": 12.5,
                          "runs": [{"run_id": 100, "jobs": [{"name": "windows", "runner_minutes": 9.5},
                                                           {"name": "wine", "runner_minutes": 3}],
                                    "reports": ["observations/windows/100-a1/windows-idle.json",
                                                "observations/wine/100-a1/wine-idle.json"]}]},
            "observations/windows/100-a1/windows-idle.json": report("windows", [launch("w0"), launch("w1")]),
            "observations/wine/100-a1/wine-idle.json": report("wine", [launch("v0", process_exit=7, mismatches=["x"])]),
            "findings.json": {"schema": validate_evidence.FINDINGS_SCHEMA, "fixtures": {"L01": {
                "windows-idle": {"launches": 2, "outcomes": {"exited": 2}, "process_exits": [42],
                                 "hypothesis_mismatches": 0, "observer_failures": 0,
                                 "conclusion": "Native Windows retires the process with the truncated DWORD."},
                "wine-idle": {"launches": 1, "outcomes": {"exited": 1}, "process_exits": [7],
                              "hypothesis_mismatches": 1, "observer_failures": 0,
                              "conclusion": "Wine differs; comparative only."}}}},
        }
        for name, document in documents.items():
            self.write(name, document)

    def write(self, name, document):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(document))
        self.seal()

    def seal(self):
        names = sorted(path.relative_to(self.root).as_posix() for path in self.root.rglob("*")
                       if path.is_file() and path.name != "SHA256SUMS")
        (self.root / "SHA256SUMS").write_text("".join(
            f"{hashlib.sha256((self.root / name).read_bytes()).hexdigest()}  {name}\n" for name in names))

    def edit(self, name, change):
        document = json.loads((self.root / name).read_text())
        change(document)
        self.write(name, document)

    def rejects(self, message):
        with self.assertRaises(validate_evidence.EvidenceError) as raised:
            validate_evidence.validate(self.root)
        self.assertIn(message, str(raised.exception))

    def test_consistent_package_passes(self):
        summary = validate_evidence.validate(self.root)
        self.assertEqual(summary, {"runs": 1, "reports": 2, "runner_minutes": 12.5, "fixtures_observed": 1})

    def test_unsealed_edit_is_rejected(self):
        path = self.root / "findings.json"
        path.write_text(path.read_text() + " ")
        self.rejects("findings.json: digest differs")

    def test_unlisted_retained_file_is_rejected(self):
        (self.root / "stray.json").write_text("{}")
        self.rejects("SHA256SUMS lists")

    def test_counts_must_follow_the_observations(self):
        self.edit("findings.json", lambda findings: findings["fixtures"]["L01"]["windows-idle"].update(launches=3))
        self.rejects("differs from the counts recomputed")

    def test_unrecorded_launch_is_counted(self):
        self.edit("observations/windows/100-a1/windows-idle.json",
                  lambda document: document["launches"].append(launch("w2", outcome="survived-horizon")))
        self.rejects("differs from the counts recomputed")

    def test_wine_cannot_claim_native_authority(self):
        self.edit("observations/wine/100-a1/wine-idle.json", lambda document: document.update(authority="authoritative"))
        self.rejects("wine must be comparative")

    def test_report_name_must_match_its_environment(self):
        def relabel(document):
            document.update(environment="wine", authority="comparative")
        self.edit("observations/windows/100-a1/windows-idle.json", relabel)
        self.rejects("file name differs")

    def test_wine_conclusion_must_name_wine(self):
        self.edit("findings.json", lambda findings: findings["fixtures"]["L01"]["wine-idle"].update(
            conclusion="The process exits with 7."))
        self.rejects("must name Wine")

    def test_launch_must_use_the_recorded_fixture(self):
        self.edit("fixtures.json", lambda fixtures: fixtures["sha256"].update({FIXTURE: "d" * 64}))
        self.rejects("is not the recorded fixture")

    def test_report_must_observe_the_recorded_package(self):
        self.edit("fixtures.json", lambda fixtures: fixtures.update(sha256sums="e" * 64))
        self.rejects("other than the recorded producer package")

    def test_observer_must_be_the_recorded_observer(self):
        self.edit("observations/wine/100-a1/wine-idle.json",
                  lambda document: document["observer"].update(sha256="f" * 64))
        self.rejects("not the recorded observer")

    def test_report_must_belong_to_its_run(self):
        self.edit("observations/wine/100-a1/wine-idle.json",
                  lambda document: document["run"].update(GITHUB_RUN_ID="101"))
        self.rejects("belongs to another run")

    def test_minutes_must_sum(self):
        self.edit("runs.json", lambda runs: runs.update(used_runner_minutes=10))
        self.rejects("jobs sum 12.5")

    def test_budget_is_enforced(self):
        def overrun(runs):
            runs["runs"][0]["jobs"][0]["runner_minutes"] = 58
            runs["used_runner_minutes"] = 61
        self.edit("runs.json", overrun)
        self.rejects("exceeds the 60-minute budget")

    def test_unlisted_observation_is_rejected(self):
        self.write("observations/windows/100-a1/windows-load.json", report("windows", []))
        self.rejects("unlisted observation files")


class Retained(unittest.TestCase):
    def test_retained_evidence_passes(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as errors:
            status = validate_evidence.main(["validate_evidence.py", str(HERE)])
        self.assertEqual(status, 0, errors.getvalue())


if __name__ == "__main__":
    unittest.main()
