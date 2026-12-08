"""Focused reliability controls for the validator measurement tool."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import profile_validation as profile


class ProfileValidationTests(unittest.TestCase):
    def test_git_operation_excludes_worktree_and_config_arguments(self):
        self.assertEqual(profile.git_operation(["git", "-C", "/tmp/repo", "-c", "a=b", "cat-file", "--batch"]),
                         "cat-file")
        self.assertIsNone(profile.git_operation([sys.executable, "-c", "pass"]))

    def write_inventory_repository(self, root):
        files = {
            "tests/benchmarks/compilation/contracts.py": "SOURCE_CONTRACT = {'compiler/probe.cpp': 'recorded'}\n",
            "docs/research/evidence_revisions.py": "# history\n",
            "tests/CMakeLists.txt": "# tests\n",
            ".github/workflows/ci.yml": "name: CI\n",
            ".github/workflows/compilation-scalability-native.yml": "name: BUILD\n",
            "docs/research/compilation-scalability/execution-ledger.json": "{}\n",
            "compiler/probe.cpp": "// fixture\n",
        }
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        return files

    def test_inventory_includes_ledger_workflow_and_declared_fixture_sources(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            files = self.write_inventory_repository(root)
            before = profile.inventory(root)
            self.assertEqual(set(before["sources_sha256"]), set(files))
            for name in ("compiler/probe.cpp", "docs/research/compilation-scalability/execution-ledger.json",
                         ".github/workflows/compilation-scalability-native.yml"):
                (root / name).write_text("changed")
                self.assertNotEqual(profile.inventory(root)["sources_sha256"][name], before["sources_sha256"][name])
            (root / "tests/benchmarks/compilation/contracts.py").write_text(
                "SOURCE_CONTRACT = {'../outside.cpp': 'recorded'}\n")
            with self.assertRaisesRegex(ValueError, "escapes the repository"):
                profile.inventory(root)

    def test_inventory_accepts_repository_alias_but_rejects_external_source_link(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            root = directory / "repository"
            self.write_inventory_repository(root)
            alias = directory / "repository-alias"
            alias.symlink_to(root, target_is_directory=True)
            self.assertEqual(profile.inventory(alias), profile.inventory(root.resolve()))

            outside = directory / "outside.cpp"
            outside.write_text("// outside the repository\n")
            source = root / "compiler/probe.cpp"
            source.unlink()
            source.symlink_to(outside)
            with self.assertRaisesRegex(ValueError, "escapes the repository"):
                profile.inventory(alias)

    def test_failed_atomic_publication_preserves_previous_report(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "report.json"
            profile.write_json(path, {"status": "incomplete"})
            with mock.patch.object(Path, "replace", side_effect=OSError("publication failure")):
                with self.assertRaisesRegex(OSError, "publication failure"):
                    profile.write_json(path, {"status": "passed"})
            self.assertEqual(json.loads(path.read_text()), {"status": "incomplete"})
            self.assertEqual(list(path.parent.glob("*.tmp")), [])

    def run_script(self, text, *, timeout=5):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        script = root / "suite.py"
        script.write_text(text)
        directory = root / "attempt"
        command = [sys.executable, "-B", str(Path(profile.__file__).resolve()), "--worker-script", str(script),
                   "--output", str(directory / "metrics.json")]
        return profile.run_attempt(command, directory, timeout, cwd=root), directory

    def test_worker_counts_actual_tests_and_subprocesses(self):
        result, directory = self.run_script(
            "import subprocess, sys, unittest\n"
            "class Sample(unittest.TestCase):\n"
            "    def test_process(self):\n"
            "        subprocess.run([sys.executable, '-c', 'pass'], check=True)\n"
            "unittest.main()\n")
        self.assertEqual(result["status"], "passed", result)
        measurement = result["measurement"]
        self.assertEqual(measurement["tests"]["loaded"], 1)
        self.assertEqual(measurement["tests"]["run"], 1)
        self.assertEqual(measurement["subprocesses"]["subprocess_launch_attempts"], 1)
        self.assertTrue((directory / "stderr.txt").read_text().endswith("OK\n"))

    def test_failed_suite_is_retained_as_failed(self):
        result, directory = self.run_script(
            "import unittest\n"
            "class Sample(unittest.TestCase):\n"
            "    def test_failure(self):\n"
            "        self.fail('negative control')\n"
            "print('retained failure output', flush=True)\n"
            "unittest.main()\n")
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["measurement"]["tests"]["failures"], 1)
        self.assertIn("negative control", (directory / "stderr.txt").read_text())
        self.assertIn("retained failure output", (directory / "stdout.txt").read_text())

    def test_no_tests_cannot_be_a_complete_measurement(self):
        result, _ = self.run_script("pass\n")
        self.assertEqual(result["measurement"]["status"], "incomplete")
        self.assertNotEqual(result["status"], "passed")

    def test_skipped_tests_leave_measurement_incomplete(self):
        result, _ = self.run_script(
            "import unittest\n"
            "class Sample(unittest.TestCase):\n"
            "    @unittest.skip('required stage unavailable')\n"
            "    def test_missing(self):\n"
            "        pass\n"
            "unittest.main()\n")
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["measurement"]["tests"]["skipped"], 1)

    def test_deadline_keeps_logs_and_missing_metrics_explicit(self):
        result, directory = self.run_script("import time\nprint('started', flush=True)\ntime.sleep(5)\n", timeout=0.5)
        self.assertEqual(result["status"], "timeout")
        self.assertNotIn("measurement", result)
        self.assertTrue((directory / "stdout.txt").is_file())
        self.assertTrue((directory / "stderr.txt").is_file())
        self.assertEqual(json.loads((directory / "attempt.json").read_text())["status"], "timeout")

    def test_partial_metrics_never_report_success(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = root / "attempt"
            command = [sys.executable, "-c",
                       "from pathlib import Path; Path('attempt/metrics.json').write_text('{')"]
            result = profile.run_attempt(command, directory, 5, cwd=root)
            self.assertEqual(result["status"], "incomplete")
            self.assertIn("incomplete metrics", result["error"])

    def test_changed_inputs_retain_measured_success_as_unqualified(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.py"
            source.write_text("before")

            def identity(repository):
                return {"sources_sha256": {"source.py": profile.digest(source)}}

            original = identity(root)

            def change_during_attempt(command, directory, timeout, *, cwd):
                directory.mkdir()
                source.write_text("after")
                return {"status": "passed", "measurement": {"status": "passed"}}

            with mock.patch.object(profile, "input_identity", side_effect=identity), \
                    mock.patch.object(profile, "run_attempt", side_effect=change_during_attempt):
                result = profile.measure_attempt([], root / "attempt", 5, repository=root, initial_identity=original)
            self.assertEqual(result["status"], "incomplete")
            self.assertEqual(result["measurement_status"], "passed")
            self.assertEqual(result["measurement"]["status"], "passed")
            self.assertNotEqual(result["inputs_before_sha256"], result["inputs_after_sha256"])
            self.assertEqual(result["inputs_after"], identity(root))
            self.assertEqual(json.loads((root / "attempt/attempt.json").read_text())["status"], "incomplete")

    def test_missing_after_identity_cannot_qualify_measurement(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)

            def completed(command, directory, timeout, *, cwd):
                directory.mkdir()
                return {"status": "passed"}

            with mock.patch.object(profile, "input_identity", side_effect=[{"source": "before"}, FileNotFoundError("removed")]), \
                    mock.patch.object(profile, "run_attempt", side_effect=completed):
                result = profile.measure_attempt([], root / "attempt", 5, repository=root,
                                                 initial_identity={"source": "before"})
            self.assertEqual(result["status"], "incomplete")
            self.assertEqual(result["measurement_status"], "passed")
            self.assertIn("incomplete input identity", result["error"])

    def test_attempts_must_share_the_planned_identity(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)

            def completed(command, directory, timeout, *, cwd):
                directory.mkdir()
                return {"status": "passed"}

            for source, expected in (("planned", "passed"), ("later edit", "incomplete")):
                with self.subTest(source=source), \
                        mock.patch.object(profile, "input_identity", return_value={"source": source}), \
                        mock.patch.object(profile, "run_attempt", side_effect=completed):
                    result = profile.measure_attempt([], root / expected, 5, repository=root,
                                                     initial_identity={"source": "planned"})
                self.assertEqual(result["status"], expected)
                self.assertEqual(result["inputs_before_sha256"], result["inputs_after_sha256"])
                if expected == "passed":
                    self.assertNotIn("inputs_before", result)
                    self.assertNotIn("inputs_after", result)
                else:
                    self.assertEqual(result["inputs_before"], {"source": "later edit"})
                    self.assertIn("mixed identities", result["error"])


if __name__ == "__main__":
    unittest.main()
