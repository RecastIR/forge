"""Exercise qualification evidence and rejection without running the full suites."""
import gzip
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree


TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from native_oracles import NATIVE_TESTS
from process_evidence_fixtures import add_stream, configured

spec = importlib.util.spec_from_file_location("qualification", TOOLS / "qualify-native-ctest.py")
qualification = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qualification)


class QualificationEvidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.evidence = Path(temp.name)
        self.plan = {
            "preset": "dev",
            "rounds": qualification.trial_schedule((1, 3), 2),
        }
        self.names = sorted(NATIVE_TESTS)
        setup = self.evidence / "setup"
        setup.mkdir()
        qualification.write_json(setup / "inventory.json", {"tests": [configured(name) for name in self.names]})
        qualification.write_json(setup / "build-identity.json", {"forge": "built executable"})
        for round_id, workers in enumerate(self.plan["rounds"], 1):
            for count in workers:
                self.write_trial(round_id, count)

    def write_trial(self, round_id, workers, *, exits=0, samples=100, sample_errors=(), survivors=(),
                    fixture_hash="stable fixture", binary_hash="built executable", sanitizer="", failed=None,
                    skipped=None, omitted=None, duplicated=None, output="stable output"):
        trial = qualification.trial_dir(self.evidence, round_id, workers)
        trial.mkdir(parents=True, exist_ok=True)
        report = ElementTree.Element("testsuite")
        for name in self.names:
            if name == omitted:
                continue
            case = ElementTree.SubElement(report, "testcase", name=name, status="run")
            add_stream(case, run=qualification.process_policy.digest(str(trial.resolve())))
            if name in qualification.BEHAVIOR_TESTS:
                ElementTree.SubElement(case, "system-out").text = output
            if name == failed:
                ElementTree.SubElement(case, "failure")
            if name == skipped:
                case.set("status", "notrun")
                ElementTree.SubElement(case, "skipped")
            if name == duplicated:
                ElementTree.SubElement(report, "testcase", name=name, status="run")
        junit = trial / "required-tests.xml"
        ElementTree.ElementTree(report).write(junit)
        behavior = qualification.junit_evidence(junit)
        behavior["metadata"] = {"exit": 0, "stdout": "deterministic metadata", "stderr": ""}
        qualification.write_json(trial / "behavior.json", behavior)
        qualification.write_json(trial / "resources.json", {
            "ctest_exit": exits, "timed_out": False, "seconds": 12 - workers,
            "process_samples": samples, "sample_errors": list(sample_errors), "peak_rss": {"rss_kib": 1000},
            "cleanup": {"after_settling": list(survivors)},
        })
        qualification.write_json(trial / "fixtures.json", {"metadata.exe": fixture_hash})
        qualification.write_json(trial / "build-identity.json", {"forge": binary_hash})
        (trial / "sanitizer.log").write_text(sanitizer)
        (trial / "ctest.log").write_text("CTest output")
        with gzip.open(trial / "processes.jsonl.gz", "wt") as trace:
            trace.write('{"rss_kib":1000}\n')

    def result(self, *, success):
        self.assertIs(qualification.compare(self.evidence, self.plan), success)
        return qualification.read_json(self.evidence / "comparison.json")

    def test_complete_candidate(self):
        comparison = self.result(success=True)
        self.assertEqual(comparison["levels"][1], {
            "workers": 3, "qualified": True, "beats_serial_each_round": True, "median_seconds": 9,
        })

    def test_foreign_process_receipt_invalidates_trial(self):
        source = qualification.trial_dir(self.evidence, 1, 1) / "required-tests.xml"
        target = qualification.trial_dir(self.evidence, 2, 3) / "required-tests.xml"
        target.write_bytes(source.read_bytes())
        self.result(success=False)

    def test_requested_candidate_failures(self):
        for kwargs, failure in (
                ({"exits": 8, "failed": "native"}, "tests_failed"),
                ({"skipped": "differential"}, "oracles"),
                ({"omitted": "differential"}, "inventory"),
                ({"output": "changed output"}, "deterministic_behavior"),
                ({"fixture_hash": "wrong"}, "fixtures"),
                ({"binary_hash": "wrong"}, "binaries"),
                ({"sanitizer": "runtime error: ..."}, "sanitizer_diagnostics"),
                ({"samples": 0}, "resource_measurement_complete"),
                ({"sample_errors": ["ps timed out"]}, "resource_measurement_complete"),
                ({"survivors": [{"pid": 123}]}, "process_cleanup")):
            with self.subTest(failure=failure, kwargs=kwargs):
                self.write_trial(2, 3, **kwargs)
                comparison = self.result(success=False)
                candidate = next(row for row in comparison["runs"] if row["round"] == 2 and row["workers"] == 3)
                self.assertFalse(comparison["levels"][1]["qualified"])
                if failure == "tests_failed":
                    self.assertTrue(candidate[failure])
                elif failure == "resource_measurement_complete":
                    self.assertFalse(candidate[failure])
                    self.assertFalse(candidate["tests_failed"])
                    self.assertTrue(all(candidate["checks"].values()))
                else:
                    self.assertFalse(candidate["checks"][failure])

    def test_reservation_oracle_requires_one_successful_execution(self):
        # A configured runtime_reservation target is not evidence. The oracle check rejects a
        # missing, skipped, repeated or failed record; the outcome check also rejects a failed run.
        name = "runtime_reservation"
        junit = qualification.trial_dir(self.evidence, 2, 3) / "required-tests.xml"
        self.assertEqual(qualification.junit_evidence(junit)["missing_oracles"], [])
        for kwargs, checks in (({"omitted": name}, ("oracles",)), ({"skipped": name}, ("oracles",)),
                               ({"duplicated": name}, ("oracles",)),
                               ({"exits": 8, "failed": name}, ("oracles", "outcomes"))):
            with self.subTest(kwargs=kwargs):
                self.write_trial(2, 3, **kwargs)
                self.assertEqual(qualification.junit_evidence(junit)["missing_oracles"], [name])
                comparison = self.result(success=False)
                candidate = next(row for row in comparison["runs"] if row["round"] == 2 and row["workers"] == 3)
                for check in checks:
                    self.assertFalse(candidate["checks"][check])
                self.assertFalse(comparison["levels"][1]["qualified"])
                self.write_trial(2, 3)

    def test_missing_trial_and_invalid_baseline(self):
        missing = qualification.trial_dir(self.evidence, 2, 3)
        for path in missing.iterdir():
            path.unlink()
        comparison = self.result(success=False)
        candidate = next(row for row in comparison["runs"] if row["round"] == 2 and row["workers"] == 3)
        self.assertTrue(candidate["evidence_errors"])
        self.assertIsNone(comparison["levels"][1]["median_seconds"])

        self.write_trial(2, 3)
        self.write_trial(2, 1, samples=0)
        comparison = self.result(success=False)
        self.assertTrue(all(not level["qualified"] for level in comparison["levels"]))

    def test_missing_required_artifacts(self):
        trial = qualification.trial_dir(self.evidence, 2, 3)
        (trial / "processes.jsonl.gz").unlink()
        comparison = self.result(success=False)
        self.assertFalse(comparison["runs"][2]["resource_measurement_complete"])
        self.write_trial(2, 3)
        (trial / "required-tests.xml").unlink()
        comparison = self.result(success=False)
        self.assertTrue(comparison["runs"][2]["evidence_errors"])


if __name__ == "__main__":
    unittest.main()
