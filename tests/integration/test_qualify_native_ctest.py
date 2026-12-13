"""Exercise qualification evidence and rejection without running the full suites."""
import gzip
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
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
        self.enterContext(patch.dict(os.environ, GITHUB_OUTPUT=""))
        self.evidence = Path(temp.name).resolve() / "evidence"
        self.evidence.mkdir()
        self.build = self.evidence.parent / "dev"
        self.build.mkdir()
        self.plan = {
            "preset": "dev", "schema": qualification.verifier.SCHEMA, "build": str(self.build),
            "rounds": qualification.trial_schedule((1, 3), 2),
        }
        self.names = sorted(NATIVE_TESTS)
        setup = self.evidence / "setup"
        setup.mkdir()
        qualification.write_json(setup / "inventory.json", {"tests": [configured(name) for name in self.names]})
        qualification.write_json(setup / "build-identity.json", {"forge": "built executable"})
        qualification.write_json(setup / "environment.json", {"revision": "synthetic"})
        self.plan["inputs"] = {p.name: qualification.digest(p) for p in setup.iterdir()}
        qualification.write_json(setup / "plan.json", self.plan)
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
        key = qualification.binding(self.plan, trial, round_id, workers)
        end = (12 - workers) * 1_000_000_000
        events = [[1, "acquire", 42], [end, "observe", exits], [end, "primary", ["exit", None]],
                  [end, "drain", exits], [end, "members", [42]]]
        if survivors:
            events[-1][-1].append(123)
            events.append([end, "failure", ["drain", "OSError: census failed", False]])
        events += [[end, "seal", None], [end, "reap", exits], [end, "absent", None], [end + 25, "release", None]]
        owner = dict(events=events, primary="exit", retired=not survivors, execution_ns=end, retirement_ns=25)
        qualification.write_json(trial / "retirement.json", dict(schema=qualification.verifier.SCHEMA,
                                                                  binding=key, owner=owner))
        memory = {name: dict(exit=0, stdout="observed", stderr="") for name in ("vm_stat", "swap_usage")}
        peak = dict(ns=1, processes=[dict(pid=42, group=42, rss_kib=1000)], rss_kib=1000, memory=memory)
        qualification.write_json(trial / "resources.json", {
            "schema": qualification.verifier.SCHEMA, "binding": key, "memory_before": memory, "memory_after": memory,
            "trace_closed": True, "observers_closed": True, "family_clear": True, "shutdown_ns": 10,
            "guest": "marker_absent", "disposition": "settled",
            "ctest_exit": exits, "timed_out": False, "seconds": float(12 - workers),
            "process_samples": samples, "sample_errors": list(sample_errors), "peak_rss": peak,
        })
        qualification.write_json(trial / "fixtures.json", {"metadata.exe": fixture_hash})
        qualification.write_json(trial / "build-identity.json", {"forge": binary_hash})
        (trial / "sanitizer.log").write_text(sanitizer)
        (trial / "ctest.log").write_text("CTest output")
        with gzip.open(trial / "processes.jsonl.gz", "wt") as trace:
            for n in range(samples):
                trace.write(json.dumps(peak | {"ns": n + 1}) + "\n")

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


    def test_q21_q22_failed_receipt_and_artifacts(self):
        trial = qualification.trial_dir(self.evidence, 2, 3)
        resources = qualification.read_json(trial / "resources.json")
        receipt = qualification.read_json(trial / "retirement.json")
        owner = receipt["owner"]
        owner["events"][-2][1:] = ["failure", ["absent", "PermissionError: refused", False]]
        owner["retired"] = False
        qualification.write_json(trial / "retirement.json", receipt)
        row = self.result(success=False)["runs"][2]
        self.assertIn("final evidence without confirmed settlement", str(row["evidence_errors"]))
        for name in ("behavior", "fixtures", "build-identity"):
            (trial / f"{name}.json").unlink()
        resources.update(guest="unconfirmed", disposition="partial")
        qualification.write_json(trial / "resources.json", resources)
        with patch.object(qualification, "junit_evidence", side_effect=AssertionError("read partial artifacts")):
            data = qualification.read_trial(trial, {}, "dev", receipt["binding"])
        self.assertEqual(data["errors"], [])
        self.assertFalse(data["retired"])
        comparison = self.result(success=False)
        self.assertFalse(any(level["qualified"] for level in comparison["levels"]))
        resources["qualified"] = True
        qualification.write_json(trial / "resources.json", resources)
        self.assertIn("unexpected trial fields", str(self.result(success=False)["runs"][2]["evidence_errors"]))

    def test_no_downgrade_or_cross_trial_and_trace_damage(self):
        trial = qualification.trial_dir(self.evidence, 2, 3)
        receipt = trial / "retirement.json"
        receipt.write_bytes((qualification.trial_dir(self.evidence, 1, 1) / receipt.name).read_bytes())
        self.assertIn("wrong trial generation", str(self.result(success=False)["runs"][2]["evidence_errors"]))
        self.write_trial(2, 3)
        (trial / "processes.jsonl.gz").write_bytes(b"incomplete")
        self.assertFalse(self.result(success=False)["runs"][2]["resource_measurement_complete"])
        self.write_trial(2, 3)
        (trial / "resources.json").write_text('{"ctest_exit":0,"cleanup":{"after_settling":[]}}')
        self.assertTrue(self.result(success=False)["runs"][2]["evidence_errors"])
        receipt.unlink()
        self.assertTrue(self.result(success=False)["runs"][2]["evidence_errors"])
        with self.assertRaisesRegex(ValueError, "original reader"):
            qualification.compare(self.evidence, self.plan | {"schema": "v1"})
        with self.assertRaisesRegex(ValueError, "duplicate field"):
            qualification.verifier.decode('{"retired":true,"retired":false}')


class Orchestration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.build = self.root / "dev"
        self.logs = self.build / "Testing/Temporary"
        self.logs.mkdir(parents=True)
        self.fixture = self.build / "fixtures/Debug"
        self.fixture.mkdir(parents=True)
        self.evidence = self.root / "evidence"
        setup = self.evidence / "setup"
        setup.mkdir(parents=True)
        self.tests = [configured(n) for n in NATIVE_TESTS]
        for name, value in (("inventory", {"tests": self.tests}), ("environment", {}), ("build-identity", {})):
            qualification.write_json(setup / f"{name}.json", value)
        self.plan = dict(schema=qualification.verifier.SCHEMA, build=str(self.build), preset="dev",
                         rounds=[[1, 2], [2, 1]], inputs={p.name: qualification.digest(p) for p in setup.iterdir()})
        qualification.write_json(setup / "plan.json", self.plan)
        self.output = self.root / "actions"
        self.enterContext(patch.dict(os.environ, BUILD_ROOT=str(self.root), GITHUB_OUTPUT=str(self.output)))
        self.enterContext(patch.object(qualification, "checked_output", return_value=json.dumps({"tests": self.tests})))

    def failure(self, build, trial, key, stops, profile):
        self.fixture.mkdir()
        (self.fixture / "unsettled").write_text("original")
        (self.logs / "LastTest.log").write_text("potential writer")
        events = [[0, "acquire", 42], [1, "observe", 0], [1, "primary", ["exit", None]],
                  [2, "failure", ["drain", "ChildProcessError: lost", True]], [3, "seal", None], [4, "release", None]]
        owner = dict(events=events, primary="exit", execution_ns=1, retirement_ns=3, retired=False)
        receipt = dict(schema=qualification.verifier.SCHEMA, binding=key, owner=owner)
        data = dict(schema=qualification.verifier.SCHEMA, binding=key, ctest_exit=0, timed_out=False, seconds=0.0,
                    disposition="partial", guest="unconfirmed", process_samples=0, sample_errors=[], peak_rss={"rss_kib": 0},
                    shutdown_ns=1, trace_closed=True, observers_closed=True, family_clear=True,
                    memory_before={}, memory_after={})
        qualification.write_json(trial / "resources.json", data)
        qualification.write_json(trial / "retirement.json", receipt)
        return data, receipt

    def snapshot(self):
        return {str(p): (p.lstat().st_ino, p.lstat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
                for p in self.root.rglob("*")}

    def test_q17_q18_q19_refuse_unsettled(self):
        with patch.object(qualification, "run_ctest", side_effect=self.failure) as run, \
                patch.object(qualification, "collect", side_effect=AssertionError("unsettled artifact collection")):
            with self.assertRaisesRegex(RuntimeError, "Unconfirmed trial"):
                qualification.measure(self.build, self.evidence, 1, [1, 2])
            self.assertEqual(run.call_count, 1)
            self.assertFalse(self.output.exists())
            self.assertFalse((self.evidence / "round-1/jobs-2").exists())
            before = self.snapshot()
            for directory in (self.build, self.evidence):
                self.assertTrue((directory / ".ctest-unsettled").exists(), "missing durable reservation")
            with self.assertRaisesRegex(ValueError, "Managed or unsettled"):
                qualification.measure(self.build, self.evidence, 2, [2, 1])
            with self.assertRaisesRegex(ValueError, "Managed or unsettled"):
                qualification.setup(self.build, self.root / "other", "dev", [[1]])
            with self.assertRaisesRegex(ValueError, "Managed or unsettled"):
                qualification.compare(self.evidence, self.plan)
            if sys.platform == "darwin":
                for phase in ("measure", "compare", "setup"):
                    result = subprocess.run([sys.executable, "-B", qualification.__file__, "dev", "--phase", phase,
                                             "--round", "2", "--workers", "1,2", "--evidence-dir", self.evidence],
                                            capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("Managed or unsettled", result.stderr)
            self.assertEqual(before, self.snapshot())

    def test_next_invocation_boundary(self):
        with patch.object(qualification, "run_ctest", side_effect=self.failure):
            with self.assertRaisesRegex(RuntimeError, "Unconfirmed trial"):
                qualification.measure(self.build, self.evidence, 1, [1, 2])
        with patch.object(qualification, "measure_one", side_effect=AssertionError("admitted a later invocation")):
            with self.assertRaisesRegex(ValueError, "Managed or unsettled"):
                qualification.measure(self.build, self.evidence, 2, [2, 1])

    def test_foreign_guest_and_replaced_claim(self):
        claim = qualification.Reservation(self.build, self.evidence)
        guest = self.build / "guest-process.active"
        guest.touch()
        with self.assertRaisesRegex(ValueError, "guest-process.active"):
            claim.release()
        self.assertTrue(guest.exists())
        guest.unlink()
        marker = self.build / ".ctest-unsettled"
        marker.rename(self.root / "saved")
        marker.write_bytes(claim.token)
        with self.assertRaisesRegex(ValueError, "changed trial reservation"):
            claim.release()
        self.assertEqual(marker.read_bytes(), claim.token)

    def test_contender(self):
        with qualification.locked(self.build):
            with self.assertRaises(BlockingIOError):
                qualification.measure(self.build, self.evidence, 1, [1, 2])
        self.assertFalse((self.evidence / "round-1").exists())

    @unittest.skipUnless(sys.platform == "darwin", "Darwin trial runner")
    def test_miniature_ctest(self):
        # Real offline CTest + synthetic registration. No Forge command runs.
        (self.build / "CTestTestfile.cmake").write_text('add_test(mini "/bin/sleep" "0.4")\n')
        self.enterContext(patch.object(qualification, "OFFLINE", ["/usr/bin/env"]))
        with patch.object(qualification, "capture", return_value={"exit": 0, "stdout": "control", "stderr": ""}), \
                patch.object(qualification, "build_identity", return_value={"forge": "mini"}):
            qualification.measure(self.build, self.evidence, 1, [1, 2])
        self.assertEqual(self.output.read_text(), "trial_1=true\ntrial_2=true\n")
        for count in (1, 2):
            trial = qualification.trial_dir(self.evidence, 1, count)
            row = qualification.read_trial(trial, {}, "dev", qualification.binding(self.plan, trial, 1, count))
            self.assertTrue(row["retired"])
            self.assertTrue(row["complete"], row["resources"]["sample_errors"])
            self.assertIn("junit_error", row["behavior"])
            self.assertTrue((trial / "LastTest.log").is_file())
        for path in (self.build, self.evidence):
            self.assertFalse((path / ".ctest-unsettled").exists())
        self.assertFalse(qualification.compare(self.evidence, self.plan))

    def test_workflow_gates(self):
        root = TOOLS.parent / ".github"
        action = (root / "actions/native-qualification-round/action.yml").read_text()
        for count in range(1, 5):
            self.assertEqual(action.count(f"steps.measure.outputs.trial_{count} == 'true'"), 1)
        workflow = (root / "workflows/bench-native.yml").read_text()
        self.assertIn("steps.comparison.outputs.comparison == 'true'", workflow)


if __name__ == "__main__":
    unittest.main()
