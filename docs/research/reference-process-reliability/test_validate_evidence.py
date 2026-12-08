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
        self.narrative = Path(temporary.name) / "reference-process-reliability.md"
        shutil.copyfile(HERE.parent / self.narrative.name, self.narrative)

    def edit(self, name, change):
        path = self.directory / name
        document = json.loads(path.read_text())
        change(document)
        path.write_text(json.dumps(document))

    def status(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as errors:
            status = validate_evidence.main(["--directory", str(self.directory),
                                             "--repository", str(HERE.parents[2])])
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


    def test_inventory_covers_every_cited_run_and_job(self):
        self.rejects("artifacts.json", lambda inventory: inventory["runs"].pop(0), "has no inventory entry")
        self.setUp()

        def drop_job(inventory):
            run = next(run for run in inventory["runs"] if run["run_id"] == 48059787128)
            run["jobs"] = [job for job in run["jobs"] if job["job_id"] != 147454673697]
        self.rejects("artifacts.json", drop_job, "has no log entry")

    def test_non_preserved_entries_need_a_reason(self):
        def unexplained(inventory):
            artifact = next(row for run in inventory["runs"] for row in run["artifacts"]
                            if row["status"] == "metadata-only")
            del artifact["reason"]
        self.rejects("artifacts.json", unexplained, "needs a reason")

    def test_preserved_files_must_match_their_digests(self):
        path = next((self.directory / "archive/48059787128").rglob("launches.jsonl"))
        path.write_text(path.read_text().replace('"completed"', '"error"', 1))
        self.assertEqual(self.status(), 1)
        self.assertIn("differs from its digest", self.errors)

    def test_archive_files_must_be_listed(self):
        (self.directory / "archive/extra.txt").write_text("unlisted\n")
        self.assertEqual(self.status(), 1)
        self.assertIn("unlisted or missing", self.errors)

    def test_shared_executable_manifest_must_be_preserved(self):
        def other(ledger):
            ledger["inputs"]["executable_manifest_sha256"] = "0" * 64
        self.rejects("incidents.json", other, "shared executable manifest is not preserved")

    def test_historical_statement_must_remain_in_the_ledger(self):
        def rewrite(ledger):
            ledger["incidents"][2]["correction"] = "Rewritten in place."
        self.rejects("incidents.json", rewrite, "no longer holds the corrected statement")

    def test_narrative_must_not_restate_a_corrected_claim(self):
        corrections = json.loads((self.directory / "corrections.json").read_text())
        original = next(row for row in corrections["corrections"] if row["id"] == "C2")["original"]
        self.narrative.write_text(self.narrative.read_text() + "\n" + original + "\n")
        self.assertEqual(self.status(), 1)
        self.assertIn("C2: the narrative still states the original", self.errors)

    def test_narrative_must_link_its_corrections(self):
        self.narrative.write_text(self.narrative.read_text().replace(
            "reference-process-reliability/corrections.json", "corrections"))
        self.assertEqual(self.status(), 1)
        self.assertIn("does not link its corrections", self.errors)

    def test_correction_evidence_must_exist(self):
        def missing(document):
            document["corrections"][0]["evidence"] = ["archive/absent.json"]
        self.rejects("corrections.json", missing, "absent.json is missing")

    def test_later_verification_is_recounted(self):
        def inflate(document):
            next(row for row in document["corrections"] if row["kind"] == "verified-later")["derivation"]["completed"] += 1
        self.rejects("corrections.json", inflate, "recomputed 14333 completed")
        self.setUp()

        def wrong_status(document):
            derivation = next(row for row in document["corrections"] if row["kind"] == "verified-later")["derivation"]
            derivation["expected_status"]["24"] = 42
        self.rejects("corrections.json", wrong_status, "is not the pinned one")

    def test_reduced_launch_records_are_recounted(self):
        def inflate(document):
            next(row for row in document["corrections"] if row["id"] == "C15")["derivation"]["not_completed"] -= 1
        self.rejects("corrections.json", inflate, "recomputed 680821 completed and 169 other")
        self.setUp()

        def wrong_status(document):
            derivation = next(row for row in document["corrections"] if row["id"] == "C15")["derivation"]
            derivation["expected_status"]["dynamic-tls"] = 3
        self.rejects("corrections.json", wrong_status, "dynamic-tls status 0x2a is not the pinned one")

    def test_correction_must_name_a_recorded_revision(self):
        def unrecorded(document):
            document["corrections"][0]["revision"] = "0" * 40
        self.rejects("corrections.json", unrecorded, "C1: revision is not a recorded revision")
        self.setUp()

        def removal(document):
            document["corrections"][1]["removed_in"] = "main"
        self.rejects("corrections.json", removal, "C2: removed_in is not a recorded revision")

    def test_below_capture_parent_needs_positive_evidence(self):
        def attribute(ledger):
            ledger["incidents"][3]["attribution"] = "below-capture-parent"
        self.rejects("incidents.json", attribute, "needs positive evidence")
        self.setUp()

        def unresolved(ledger):
            ledger["incidents"][3]["attribution"] = "unresolved"
        self.edit("incidents.json", unresolved)
        self.assertEqual(self.status(), 0, self.errors)

    def test_lifecycle_records_must_have_a_readable_schema(self):
        # Retained records are digest-bound, so the reader is checked on a new record.
        record = json.loads(next(self.directory.rglob("*.lifecycle.json")).read_text())
        path = self.directory / "reproductions/new.lifecycle.json"
        for schema, extra, accepted in (("forge.reference-lifecycle.v3", {}, False),
                                        ("forge.reference-lifecycle.v2", {}, False),
                                        ("forge.reference-lifecycle.v2", {"outcome": "timeout",
                                         "failure_kinds": ["timeout"], "termination": {}}, True)):
            with self.subTest(schema=schema, extra=sorted(extra)):
                path.write_text(json.dumps({**record, "schema": schema, **extra}))
                if accepted:
                    validate_evidence.check_lifecycle_records(self.directory)
                else:
                    with self.assertRaises(validate_evidence.Invalid):
                        validate_evidence.check_lifecycle_records(self.directory)

    def test_summaries_are_counted_by_their_schema(self):
        rows = {"a": {"outcomes": {"completed": 2, "error": 1}, "classifications": {"timeout": 5}}}
        self.assertEqual(validate_evidence.summary_counts({"labels": rows}, "v1 without schema"), 3)
        self.assertEqual(validate_evidence.summary_counts(
            {"schema": "forge.reference-reliability-run.v2", "labels": rows}, "v2"), 5)
        with self.assertRaisesRegex(validate_evidence.Invalid, "unreadable summary schema"):
            validate_evidence.summary_counts({"schema": "forge.reference-reliability-run.v9", "labels": rows}, "v9")

if __name__ == "__main__":
    unittest.main()
