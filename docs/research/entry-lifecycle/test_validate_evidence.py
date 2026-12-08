"""The retained CI.4c evidence validates, imports are immutable, and each contradiction is rejected.

Synthetic experiments are produced by the driver's own test builders against a throwaway Git
repository whose single commit holds the current experiment sources, so the validator re-derives
them at a recorded research revision exactly as it does for retained runs. Mutations re-seal every
aggregate (experiment INVENTORY, report, archive SHA256SUMS) so that only re-derivation from raw
evidence can detect them.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPOSITORY / "tests/differential/reference"))
import build_archive  # noqa: E402
import entry_lifecycle as driver  # noqa: E402
import test_entry_lifecycle as synthetic  # noqa: E402
import validate_evidence as evidence  # noqa: E402
from evidence_revisions import History, MissingEvidence  # noqa: E402

GIT_ENVIRONMENT = {**os.environ, "GIT_AUTHOR_NAME": "forge", "GIT_AUTHOR_EMAIL": "forge@example.invalid",
                   "GIT_COMMITTER_NAME": "forge", "GIT_COMMITTER_EMAIL": "forge@example.invalid",
                   "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}


def git(repository, *args):
    return subprocess.run(["git", "-C", str(repository), *args], check=True, capture_output=True,
                          env=GIT_ENVIRONMENT).stdout.decode().strip()


class RetainedArchive(unittest.TestCase):
    def test_the_retained_archive_validates(self):
        summary = evidence.validate(HERE, History(REPOSITORY))
        self.assertEqual(summary["runner_minutes"], json.loads((HERE / "runs.json").read_text())["used_runner_minutes"])
        self.assertLessEqual(summary["runner_minutes"], 60)


class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.repository = Path(cls.temporary.name) / "history"
        for source in driver.EXPERIMENT_SOURCES:
            (cls.repository / source).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPOSITORY / source, cls.repository / source)
        git(cls.repository, "init", "-q")
        git(cls.repository, "add", "-A")
        git(cls.repository, "commit", "-q", "-m", "research revision")
        cls.commit = git(cls.repository, "rev-parse", "HEAD")
        cls.history = History(cls.repository)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.root = self.dir / "archive"
        self.root.mkdir()
        for name in (*evidence.LEDGERS, *evidence.DERIVED, "SHA256SUMS"):
            shutil.copyfile(HERE / name, self.root / name)
        self.count = 0

    def experiment(self, run="900", attempt="1", environment="windows", arm="long", producer="4242",
                   producer_attempt="1"):
        """One synthetic artifact directory holding one experiment."""
        self.count += 1
        work = self.dir / f"work-{self.count}"
        admission, inputs = synthetic.synthesize_producer(work, run=producer, head=self.commit, root=self.repository,
                                                          attempt=producer_attempt)
        artifact = self.dir / f"artifact-{self.count}"
        synthetic.synthesize_experiment(artifact, admission, inputs, environment, arm, run=run, attempt=attempt,
                                        research=self.commit, root=self.repository)
        return artifact

    def import_(self, *artifacts):
        return build_archive.import_artifacts(self.root, self.history, artifacts)

    def validate(self):
        return evidence.validate(self.root, self.history)

    def reseal_archive(self):
        (self.root / "SHA256SUMS").write_text(evidence.sums_text(self.root))

    def retained(self, name):
        return self.root / "experiments" / name

    def edit_json(self, path, change):
        document = json.loads(path.read_text())
        change(document)
        driver.write_json(path, document)

    def snapshot(self):
        return {name: (self.root / name).read_bytes() for name in evidence.retained_files(self.root)}

    # --- Imports ----------------------------------------------------------------------------------

    def test_an_import_retains_raw_evidence_and_derives_the_rest(self):
        self.assertEqual(self.import_(self.experiment()), ["900-a1-windows-long"])
        summary = self.validate()
        self.assertEqual((summary["experiments"], summary["environments"]), (1, ["windows"]))
        launch = json.loads((self.retained("900-a1-windows-long") / "launches/L10-r1.json").read_text())
        self.assertIn("observation", launch["raw"])
        runs = json.loads((self.root / "runs.json").read_text())["runs"]
        self.assertEqual(runs, [{"run_id": "900", "attempt": "1", "research_commit": self.commit,
                                 "producer_run": "4242", "jobs": [], "experiments": ["900-a1-windows-long"]}])
        findings = json.loads((self.root / "findings.json").read_text())["fixtures"]
        self.assertEqual(findings["L10"]["windows-long"]["experiments"], ["900-a1-windows-long"])
        self.assertEqual(findings["L10"]["windows-long"]["authority"], "authoritative")

    def test_multiple_producers_runs_attempts_and_environments(self):
        imported = self.import_(self.experiment(), self.experiment(attempt="2", producer="4343"),
                                self.experiment(run="901", environment="wine", arm="idle"))
        self.assertEqual(imported, ["900-a1-windows-long", "900-a2-windows-long", "901-a1-wine-idle"])
        self.validate()
        producers = json.loads((self.root / "producers.json").read_text())["producers"]
        self.assertEqual(sorted(producers), ["4242", "4343"])
        runs = json.loads((self.root / "runs.json").read_text())["runs"]
        self.assertEqual([(run["run_id"], run["attempt"]) for run in runs], [("900", "1"), ("900", "2"), ("901", "1")])
        findings = json.loads((self.root / "findings.json").read_text())["fixtures"]
        self.assertEqual(findings["L07u"]["wine-idle"]["verdict"], "inapplicable")
        self.assertEqual(findings["L01"]["wine-idle"]["authority"], "comparative")

    def test_a_duplicate_import_changes_nothing(self):
        artifact = self.experiment()
        self.import_(artifact)
        before = self.snapshot()
        self.assertEqual(self.import_(artifact), [])
        self.assertEqual(self.snapshot(), before)

    def test_a_conflicting_import_is_rejected_and_nothing_is_written(self):
        self.import_(self.experiment())
        before = self.snapshot()
        other = self.experiment()
        directory = other / "900-a1-windows-long"
        driver.write_json(directory / "host.json", {"driver": {"platform": "another host"}})
        synthetic.reseal(directory)
        with self.assertRaisesRegex(evidence.EvidenceError, "already retained with other content"):
            self.import_(other)
        self.assertEqual(self.snapshot(), before)

    def test_a_conflicting_producer_identity_is_rejected(self):
        self.import_(self.experiment())
        before = self.snapshot()
        with self.assertRaisesRegex(evidence.EvidenceError, "admitted with another identity"):
            self.import_(self.experiment(run="901", producer_attempt="2"))
        self.assertEqual(self.snapshot(), before)

    def test_an_invalid_experiment_is_never_imported(self):
        artifact = self.experiment()
        directory = artifact / "900-a1-windows-long"
        self.edit_json(directory / "launches/L10-r1.json",
                       lambda doc: doc["derived"].update(status="observer-failure"))
        synthetic.reseal(directory)
        with self.assertRaisesRegex(evidence.EvidenceError, "differs from the raw evidence"):
            self.import_(artifact)
        self.assertFalse((self.root / "experiments").exists())

    def test_failed_and_incomplete_experiments_are_retained(self):
        artifact = self.experiment(arm="idle")
        self.import_(artifact)
        self.validate()
        report = json.loads((self.retained("900-a1-windows-idle") / "report.json").read_text())
        self.assertFalse(report["complete"])
        self.assertEqual(report["statuses"]["unavailable-required"], 3)

    # --- Contradictions (exit status 1) ------------------------------------------------------------

    def imported(self, arm="long", environment="windows"):
        self.import_(self.experiment(arm=arm, environment=environment))
        return self.retained(f"900-a1-{environment}-{arm}")

    def assertContradiction(self, pattern):
        self.reseal_archive()
        with self.assertRaisesRegex(evidence.EvidenceError, pattern):
            self.validate()

    def test_missing_raw_evidence(self):
        directory = self.imported()
        (directory / "launches/L10-r1.json").unlink()
        synthetic.reseal(directory)
        self.assertContradiction("launch files")

    def test_modified_raw_evidence(self):
        directory = self.imported()
        self.edit_json(directory / "launches/L10-r1.json", lambda doc: doc["raw"].update(
            records_hex=synthetic.records((1, 0)).hex()))
        synthetic.reseal(directory)
        self.assertContradiction("differs from the raw evidence")

    def test_modified_derived_results(self):
        directory = self.imported()
        self.edit_json(directory / "report.json", lambda doc: doc.update(complete=False))
        (directory / "INVENTORY").write_text(driver.inventory(directory))
        self.assertContradiction("report.json differs")

    def test_regenerated_findings_and_producers_are_recomputed(self):
        self.imported()
        self.edit_json(self.root / "findings.json",
                       lambda doc: doc["fixtures"]["L10"]["windows-long"].update(verdict="consistent"))
        self.assertContradiction("findings.json differs")
        self.import_()  # an empty import recomputes the derived files
        self.validate()
        self.edit_json(self.root / "producers.json", lambda doc: doc["producers"]["4242"].update(head_commit="0" * 40))
        self.assertContradiction("producers.json differs")

    def test_regenerated_but_invalid_metadata(self):
        directory = self.imported()
        self.edit_json(directory / "experiment.json", lambda doc: doc["research"]["sources"].update(
            {driver.DRIVER_PATH: "0" * 64}))
        synthetic.reseal(directory)
        self.assertContradiction("research sources differ")

    def test_wrong_attribution(self):
        directory = self.imported(arm="idle", environment="wine")
        self.edit_json(directory / "experiment.json", lambda doc: doc.update(authority="authoritative"))
        synthetic.reseal(directory)
        self.assertContradiction("attributed as authoritative")

    def test_interpretations_and_corrections(self):
        self.imported(arm="idle", environment="wine")
        name = "900-a1-wine-idle"

        def interpret(statement, authority="comparative", experiments=(name,)):
            driver.write_json(self.root / "interpretations.json", {
                "schema": evidence.INTERPRETATIONS_SCHEMA,
                "interpretations": [{"id": "I1", "fixture": "L01", "experiments": list(experiments),
                                     "authority": authority, "statement": statement}]})

        interpret("Under Wine the raw return exits with 42.")
        self.reseal_archive()
        self.validate()
        interpret("The raw return exits with 42.")
        self.assertContradiction("must name Wine")
        interpret("Under Wine the raw return exits with 42.", authority="authoritative")
        self.assertContradiction("authoritative but cites Wine")
        interpret("Under Wine the raw return exits with 42.", experiments=("999-a1-wine-idle",))
        self.assertContradiction("cites missing experiment")
        interpret("Under Wine the raw return exits with 42.")
        driver.write_json(self.root / "corrections.json", {
            "schema": evidence.CORRECTIONS_SCHEMA,
            "corrections": [{"id": "C1", "corrects": "I2", "reason": "typo", "statement": "Under Wine ..."}]})
        self.assertContradiction("corrects missing interpretation")

    def test_run_ledger_and_budget(self):
        self.imported()

        def ledger(change):
            self.edit_json(self.root / "runs.json", change)

        ledger(lambda doc: doc["runs"][0]["jobs"].append({"name": "windows", "runner_minutes": 30.5,
                                                          "conclusion": "success"}))
        self.assertContradiction("records 0 minutes")
        ledger(lambda doc: doc.update(used_runner_minutes=30.5))
        self.reseal_archive()
        self.validate()
        ledger(lambda doc: (doc["runs"][0]["jobs"].append({"name": "wine", "runner_minutes": 40,
                                                           "conclusion": "success"}),
                            doc.update(used_runner_minutes=70.5)))
        self.assertContradiction("exceeds the 60-minute budget")
        ledger(lambda doc: (doc["runs"][0]["jobs"].pop(), doc.update(used_runner_minutes=30.5),
                            doc["runs"][0].update(experiments=[])))
        self.assertContradiction("runs.json and experiments/ differ")

    def test_unlisted_files_are_rejected(self):
        self.imported()
        (self.root / "experiments" / "900-a1-windows-long" / "notes.txt").write_text("edited")
        with self.assertRaisesRegex(evidence.EvidenceError, "SHA256SUMS differs"):
            self.validate()
        self.assertContradiction("INVENTORY differs")

    # --- Missing evidence (exit status 2) -----------------------------------------------------------

    def test_missing_host_or_producer_records(self):
        for path in ("host.json", "producer/identity.json", "producer/admission.json"):
            with self.subTest(path=path):
                self.setUp()
                directory = self.imported()
                (directory / path).unlink()
                self.reseal_archive()
                with self.assertRaisesRegex(MissingEvidence, path):
                    self.validate()

    def test_a_missing_research_revision_is_missing_history(self):
        self.imported()
        empty = self.dir / "empty"
        empty.mkdir()
        git(empty, "init", "-q")
        with self.assertRaises(MissingEvidence):
            evidence.validate(self.root, History(empty))

    def test_command_line_exit_statuses(self):
        self.imported()
        arguments = ["--directory", str(self.root), "--history", str(self.repository)]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(evidence.main(arguments), 0)
            (self.retained("900-a1-windows-long") / "host.json").unlink()
            self.reseal_archive()
            self.assertEqual(evidence.main(arguments), 2)
            (self.root / "runs.json").write_text("{}")
            self.reseal_archive()
            self.assertEqual(evidence.main(arguments), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
