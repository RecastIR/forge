"""The retained CI.4 evidence validates, and each kind of contradiction is rejected."""
import contextlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_evidence  # noqa: E402


class Evidence(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name) / "evidence"
        shutil.copytree(HERE, self.directory, ignore=shutil.ignore_patterns("*.py", "__pycache__"))

    def edit(self, name, change):
        path = self.directory / name
        document = json.loads(path.read_text())
        change(document)
        path.write_text(json.dumps(document))

    def status(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as errors:
            status = validate_evidence.main(["--directory", str(self.directory)])
        self.errors = errors.getvalue()
        return status

    def rejects(self, name, change, message):
        self.edit(name, change)
        self.assertEqual(self.status(), 1)
        self.assertIn(message, self.errors)

    def measured(self, document, arm):
        return next(job for run in document["runs"] for job in run["jobs"]
                    if job["arm"] == arm and job["outcome"] == "measured")

    def test_retained_evidence_passes(self):
        self.assertEqual(self.status(), 0, self.errors)

    def test_scan_totals_must_follow_the_stall_list(self):
        self.rejects("ci-scan.json", lambda scan: scan["stalls"].pop(), "stall_jobs differs")

    def test_windows_incident_must_be_a_scanned_stall(self):
        def unscanned(ledger):
            occurrence = next(incident for incident in ledger["incidents"]
                              if incident["backend"] == "windows-native")["occurrences"][0]
            occurrence["job_id"] += 1
        self.rejects("incidents.json", unscanned, "is not a scanned stall")

    def test_confirmed_root_cause_needs_evidence(self):
        def strip(ledger):
            confirmed = next(incident for incident in ledger["incidents"] if incident["root_cause"] == "confirmed")
            del confirmed["root_cause_evidence"]
        self.rejects("incidents.json", strip, "needs its evidence")

    def test_confirmed_root_cause_must_cite_a_measured_experiment(self):
        def unmeasured(ledger):
            confirmed = next(incident for incident in ledger["incidents"] if incident["root_cause"] == "confirmed")
            confirmed["root_cause_evidence"]["controlled_experiment"]["job_ids"] = [1]
        self.rejects("incidents.json", unmeasured, "must cite a measured controlled experiment")

    def test_isolated_lifecycle_records_are_bounded_by_failures(self):
        def lifecycle_free(document):
            for run in document["runs"]:
                for job in run["jobs"]:
                    if job["outcome"] == "measured" and job.get("failures"):
                        folder = self.directory / job["evidence"]
                        if any(folder.rglob("*.lifecycle.json")):
                            job["failures"] = 0
                            summary = folder / "isolated" / "summary.json"
                            data = json.loads(summary.read_text())
                            data["failures"] = 0
                            summary.write_text(json.dumps(data))
                            return
        self.rejects("reproductions.json", lifecycle_free, "more lifecycle records than failed launches")

    def test_reproduction_must_cite_measured_jobs(self):
        def uncited(ledger):
            ledger["incidents"][0]["reproduction_evidence"]["job_ids"] = [1]
        self.rejects("incidents.json", uncited, "must cite measured reproduction jobs")

    def test_abbreviated_revision_is_rejected(self):
        def abbreviate(ledger):
            occurrence = ledger["incidents"][0]["occurrences"][0]
            occurrence["head_sha"] = occurrence["head_sha"][:7]
        self.rejects("incidents.json", abbreviate, "full revision")

    def test_isolated_counts_must_match_the_summary(self):
        def inflate(document):
            self.measured(document, "wine-isolated")["launches"] += 1
        self.rejects("reproductions.json", inflate, "launch counts differ")

    def test_suite_counts_must_match_the_log(self):
        def hide_failure(document):
            job = self.measured(document, "windows-suite")
            job["failed_repetitions"] -= 1
        self.rejects("reproductions.json", hide_failure, "suite counts differ")

    def test_runner_minutes_follow_jobs_and_budget(self):
        def understate(document):
            document["runs"][0]["runner_minutes"] -= 1
        self.rejects("reproductions.json", understate, "differs from its jobs")

        self.setUp()

        def overspend(document):
            document["budget_runner_minutes"] = document["runner_minutes"] - 1
        self.rejects("reproductions.json", overspend, "budget exceeded")

    def test_unmeasured_job_cannot_carry_measurements(self):
        def fault(document):
            job = self.measured(document, "wine-isolated")
            job["outcome"] = "setup-fault"
        self.rejects("reproductions.json", fault, "cannot carry measurements")


if __name__ == "__main__":
    unittest.main()
