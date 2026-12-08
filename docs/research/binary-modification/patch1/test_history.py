#!/usr/bin/env python3
"""Hermetic validator controls; synthetic records are never execution evidence."""

import contextlib
import copy
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import verify_history as verifier

GIT_ENV = {
    **os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Forge test", "GIT_AUTHOR_EMAIL": "forge@example.invalid",
    "GIT_COMMITTER_NAME": "Forge test", "GIT_COMMITTER_EMAIL": "forge@example.invalid",
}


class HistoricalCaptureTests(unittest.TestCase):
    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], env=GIT_ENV,
                              capture_output=True, check=True).stdout.decode().strip()

    def write(self, path, raw):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)

    def commit(self, message):
        self.git("add", "-A")
        self.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("-c", "init.defaultBranch=main", "init", "-q")
        self.write("README.md", b"temporary independent history\n")
        self.baseline = self.commit("baseline")
        self.baseline_patch = patch.object(verifier, "BASELINE", self.baseline)
        self.baseline_patch.start()
        self.addCleanup(self.baseline_patch.stop)
        self.source_files = {verifier.PREFIX + "/" + name for name in verifier.REQUIRED_SOURCES} | verifier.SHARED_SOURCES
        for path in self.source_files:
            self.write(path, ("synthetic source contract: " + path + "\n").encode())
        self.write(verifier.PREFIX + "/test_history.py",
                   b"class HistoricalCaptureTests:\n    def test_synthetic(self):\n        pass\n")
        self.write(verifier.PREFIX + "/model_test.go",
                   b"package main\nfunc TestCoreE1ThroughE5(t *testing.T) {}\nfunc TestIndependentCompleteIdentityVectors(t *testing.T) {}\n")
        self.write(verifier.PREFIX + "/qualification_test.go",
                   b"package main\nfunc TestQualificationFiniteInventory(t *testing.T) {}\n")
        inventory = {"schema": "PATCH.1/case-inventory-v1",
                     "core_cases": {"E1.fixture": "success", "E2.fixture": "success"},
                     "qualification_cases": {"E6.fixture": "rejection"}}
        self.write(verifier.PREFIX + "/inventory-v1.json", json.dumps(inventory).encode())
        self.producer = self.commit("synthetic producer; never executed")
        self.evidence = verifier.PREFIX + "/evidence/test-capture"
        self.lanes = [{"id": name, "status": "not-executed", "reason": "synthetic validator control"}
                      for name in sorted(verifier.LANES)]
        self.report = {
            "schema": "PATCH.1/observations-v1", "baseline": self.baseline,
            "contract": "PATCH.1/model-v1", "identity_version": "PATCH.1/identity-v1",
            "qualification_contract": "PATCH.1/qualification-model-v1",
            "profile": "synthetic-pe32plus-amd64-mov32-v1", "guest": "windows-amd64-pe32plus",
            "core_cases": [{"case": name, "passed": True, "expected": "success", "actual": "success"}
                           for name in ("E1.fixture", "E2.fixture")],
            "qualification_cases": [{"case": "E6.fixture", "meets_expectation": True,
                                     "expected_assessment": "rejection", "actual_assessment": "rejection"}],
            "unexecuted_lanes": self.lanes, "limitations": ["synthetic validator input"],
            "all_model_expectations_met": True,
        }
        self.events = []
        for name in ("TestCoreE1ThroughE5", "TestCoreE1ThroughE5/E1.fixture", "TestCoreE1ThroughE5/E2.fixture",
                     "TestIndependentCompleteIdentityVectors",
                     "TestQualificationFiniteInventory", "TestQualificationFiniteInventory/E6.fixture"):
            self.events.extend([{"Action": "run", "Test": name}, {"Action": "pass", "Test": name}])
        self.events.append({"Action": "pass"})
        commands = {
            "go-test": ["/tools/go", "test", "-count=1", "-json", "."],
            "go-vet": ["/tools/go", "vet", "."],
            "go-build": ["/tools/go", "build", "-o", "/private/model", "."],
            "gofmt": ["/tools/gofmt", "-l", *sorted(Path(path).name for path in self.source_files if path.endswith(".go"))],
            "model": ["/private/model"],
            "history-tests": ["python3", "-B", "test_history.py"],
        }
        self.artifacts = {"report.json": json.dumps(self.report).encode(),
                          "go-test.jsonl": self.event_bytes()}
        self.commands = []
        for name, argv in commands.items():
            stdout = "report.json" if name == "model" else "go-test.jsonl" if name == "go-test" else name + ".stdout"
            stderr = name + ".stderr"
            self.artifacts.setdefault(stdout, b"")
            self.artifacts[stderr] = b""
            self.commands.append({"id": name, "argv": argv, "cwd": "/producer/" + verifier.PREFIX,
                                  "exit_code": 0, "stdout": stdout, "stderr": stderr})
        self.artifacts["history-tests.stderr"] = b"Ran 1 test in 0.001s\n\nOK\n"
        self.record = {
            "schema": "PATCH.1/evidence-v1", "baseline": self.baseline, "producer": self.producer,
            "producer_files": {path: verifier.identity((self.root / path).read_bytes()) for path in self.source_files},
            "artifacts": {}, "commands": self.commands, "lanes": self.lanes,
            "host": {"kind": "synthetic-not-executed"}, "limitations": ["validator mechanism test only"],
        }
        self.capture = self.publish("capture")

    def event_bytes(self):
        return b"\n".join(json.dumps(event).encode() for event in self.events) + b"\n"

    def publish(self, message):
        self.record["artifacts"] = {name: verifier.identity(raw) for name, raw in self.artifacts.items()}
        for name, raw in self.artifacts.items():
            self.write(self.evidence + "/" + name, raw)
        self.write(self.evidence + "/validation.json", json.dumps(self.record).encode())
        return self.commit(message)

    def verify(self, **overrides):
        values = {"history_root": self.root, "producer": self.producer, "capture": self.capture,
                  "evidence": self.evidence, "applicability": None}
        values.update(overrides)
        return verifier.verify(**values)

    def test_valid_history_and_current_source_are_separate(self):
        result = self.verify(applicability=self.producer)
        self.assertEqual((result["status"], result["applicability"]["status"]), ("valid", "unchanged"))
        self.assertEqual(result["outcomes"], {"recorded_go_tests": 6, "recorded_model_cases": 3})
        self.write(verifier.PREFIX + "/fixture.go", b"changed current source\n")
        self.assertEqual(self.verify(applicability=self.producer)["status"], "valid")
        changed = self.commit("later source")
        result = self.verify(applicability=changed)
        self.assertEqual((result["status"], result["applicability"]["status"]), ("valid", "changed"))
        self.assertEqual(self.verify(applicability="0" * 40)["applicability"]["status"], "unknown")
        self.assertEqual(self.verify()["applicability"]["status"], "unknown")

    def test_capture_bytes_cannot_be_rehashed_locally(self):
        self.artifacts["report.json"] += b"\n"
        self.record["artifacts"]["report.json"] = verifier.identity(self.artifacts["report.json"])
        self.write(self.evidence + "/report.json", self.artifacts["report.json"])
        self.write(self.evidence + "/validation.json", json.dumps(self.record).encode())
        with self.assertRaisesRegex(ValueError, "capture bytes differ"):
            self.verify()

    def test_missing_disk_record_is_incomplete(self):
        (self.root / self.evidence / "report.json").unlink()
        with self.assertRaises(verifier.MissingEvidence):
            self.verify()

    def test_required_missing_git_blob_is_incomplete(self):
        blob = self.git("rev-parse", self.producer + ":" + verifier.PREFIX + "/fixture.go")
        (self.root / ".git/objects" / blob[:2] / blob[2:]).unlink()
        with self.assertRaises(verifier.MissingEvidence):
            self.verify()

    def test_missing_optional_current_blob_stays_unknown(self):
        self.write(verifier.PREFIX + "/fixture.go", b"unique changed applicability source\n")
        changed = self.commit("changed current source")
        blob = self.git("rev-parse", changed + ":" + verifier.PREFIX + "/fixture.go")
        (self.root / ".git/objects" / blob[:2] / blob[2:]).unlink()
        result = self.verify(applicability=changed)
        self.assertEqual((result["status"], result["applicability"]["status"]), ("valid", "unknown"))

    def test_receipt_cannot_select_alternate_identical_source_producer(self):
        self.git("-c", "commit.gpgsign=false", "commit", "--allow-empty", "-q", "-m", "same source different producer")
        alternate = self.git("rev-parse", "HEAD")
        self.record["producer"] = alternate
        self.capture = self.publish("incorrect producer claim")
        with self.assertRaisesRegex(ValueError, "independently selected authority"):
            self.verify()

    def test_source_digest_and_inventory_come_from_selected_producer(self):
        source = verifier.PREFIX + "/fixture.go"
        self.record["producer_files"][source] = verifier.identity(b"different source")
        self.capture = self.publish("contradictory source identity")
        with self.assertRaisesRegex(ValueError, "producer identity mismatch"):
            self.verify()
        del self.record["producer_files"][source]
        self.capture = self.publish("missing source record")
        with self.assertRaises(verifier.MissingEvidence):
            self.verify()

    def test_inventory_derives_additional_producer_python_source(self):
        self.write(verifier.PREFIX + "/extra.py", b"additional producer input\n")
        self.producer = self.commit("extend producer source scope")
        self.record["producer"] = self.producer
        self.capture = self.publish("capture omitting extra source")
        with self.assertRaisesRegex(verifier.MissingEvidence, "producer sources"):
            self.verify()

    def test_skipped_and_incomplete_tests_cannot_become_success(self):
        self.events[1]["Action"] = "skip"
        self.artifacts["go-test.jsonl"] = self.event_bytes()
        self.capture = self.publish("skipped test")
        with self.assertRaisesRegex(ValueError, "skipped recorded Go test"):
            self.verify()
        self.events[1]["Action"] = "pass"
        self.events.pop()
        self.artifacts["go-test.jsonl"] = self.event_bytes()
        self.capture = self.publish("missing package completion")
        with self.assertRaisesRegex(ValueError, "incomplete test execution"):
            self.verify()

    def test_report_inventory_must_match_executed_cases(self):
        self.report["core_cases"][0]["case"] = "E1.unexecuted"
        self.artifacts["report.json"] = json.dumps(self.report).encode()
        self.capture = self.publish("unexecuted report case")
        with self.assertRaisesRegex(ValueError, "independently selected case inventory"):
            self.verify()

    def test_coordinated_case_and_transcript_deletion_rejects(self):
        self.report["core_cases"] = self.report["core_cases"][:1]
        self.events = [event for event in self.events if event.get("Test") != "TestCoreE1ThroughE5/E2.fixture"]
        self.artifacts["report.json"] = json.dumps(self.report).encode()
        self.artifacts["go-test.jsonl"] = self.event_bytes()
        self.capture = self.publish("coordinated incomplete inventory")
        with self.assertRaisesRegex(ValueError, "independently selected case inventory"):
            self.verify()

    def test_current_catalog_is_not_historical_authority(self):
        self.write(verifier.PREFIX + "/inventory-v1.json", b"{}")
        self.assertEqual(self.verify()["status"], "valid")

    def test_missing_entire_focused_test_rejects(self):
        self.events = [event for event in self.events if event.get("Test") != "TestIndependentCompleteIdentityVectors"]
        self.artifacts["go-test.jsonl"] = self.event_bytes()
        self.capture = self.publish("omitted whole focused test")
        with self.assertRaisesRegex(ValueError, "incomplete test execution"):
            self.verify()

    def test_history_and_format_command_labels_are_not_success_evidence(self):
        self.artifacts["history-tests.stderr"] = b""
        self.capture = self.publish("empty successful history test label")
        with self.assertRaisesRegex(ValueError, "complete successful unittest"):
            self.verify()
        self.artifacts["history-tests.stderr"] = b"Ran 1 test in 0.001s\n\nOK\n"
        command = next(row for row in self.record["commands"] if row["id"] == "gofmt")
        command["argv"] = ["/tools/gofmt", "-h"]
        self.capture = self.publish("wrong formatter selection")
        with self.assertRaisesRegex(ValueError, "every producer Go source"):
            self.verify()
        command["argv"] = ["/tools/gofmt", "-l", *sorted(Path(path).name for path in self.source_files if path.endswith(".go"))]
        command["argv"][2] = "../elsewhere/" + command["argv"][2]
        self.capture = self.publish("wrong formatter source directory")
        with self.assertRaisesRegex(ValueError, "outside the producer package"):
            self.verify()

    def test_command_failure_and_selected_subset_are_rejected(self):
        command = next(row for row in self.record["commands"] if row["id"] == "go-test")
        command["exit_code"] = 1
        self.capture = self.publish("failed command")
        with self.assertRaisesRegex(ValueError, "did not complete successfully"):
            self.verify()
        command["exit_code"] = 0
        command["argv"].insert(-1, "-run=OnlyOne")
        self.capture = self.publish("test subset")
        with self.assertRaisesRegex(ValueError, "command selection mismatch"):
            self.verify()

    def test_native_lane_cannot_be_promoted(self):
        self.report["unexecuted_lanes"] = copy.deepcopy(self.lanes)
        self.report["unexecuted_lanes"][0]["status"] = "passed"
        self.record["lanes"] = self.report["unexecuted_lanes"]
        self.artifacts["report.json"] = json.dumps(self.report).encode()
        self.capture = self.publish("invented native pass")
        with self.assertRaisesRegex(ValueError, "integration disposition"):
            self.verify()

    def test_paths_symlinks_and_extra_files_reject(self):
        with self.assertRaises(ValueError):
            self.verify(evidence="../outside")
        path = self.root / self.evidence / "go-vet.stdout"
        path.unlink()
        path.symlink_to("go-vet.stderr")
        with self.assertRaisesRegex(ValueError, "nonregular evidence"):
            self.verify()
        path.unlink()
        path.write_bytes(b"")
        self.write(self.evidence + "/extra.stdout", b"unlisted")
        with self.assertRaisesRegex(ValueError, "unexpected capture files"):
            self.verify()

    def test_duplicate_json_members_reject(self):
        path = self.root / self.evidence / "validation.json"
        raw = path.read_bytes().replace(b'{', b'{"schema":"PATCH.1/evidence-v1",', 1)
        path.write_bytes(raw)
        self.capture = self.commit("ambiguous receipt")
        with self.assertRaisesRegex(ValueError, "duplicate JSON member"):
            self.verify()

    def test_cli_exit_classifications(self):
        arguments = ["--history", str(self.root), "--producer", self.producer,
                     "--capture", self.capture, "--evidence", self.evidence]
        for expected, producer in ((0, self.producer), (2, "0" * 40), (1, "not-a-commit")):
            with self.subTest(expected=expected):
                args = arguments[:]
                args[3] = producer
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    actual = verifier.main(args)
                self.assertEqual(actual, expected)
                self.assertEqual(json.loads(output.getvalue())["status"], {0: "valid", 1: "invalid", 2: "incomplete"}[expected])


if __name__ == "__main__":
    unittest.main(verbosity=2)
