"""Focused reliability controls for the validator measurement tool."""

import ctypes
import json
import math
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import profile_ownership as ownership
import profile_validation as profile


PASSING_SUITE = (
    "import unittest\n"
    "class Sample(unittest.TestCase):\n"
    "    def test_complete(self):\n"
    "        pass\n"
    "unittest.main()\n"
)


class WorkerPipes:
    """Bounded readiness and retirement observations for one deliberately blocked worker."""

    def __init__(self, case, root):
        self.ready_path, self.control_path = root / "ready", root / "control"
        os.mkfifo(self.ready_path)
        os.mkfifo(self.control_path)
        self.ready = os.open(self.ready_path, os.O_RDONLY | os.O_NONBLOCK)
        self.anchor = os.open(self.ready_path, os.O_WRONLY | os.O_NONBLOCK)
        self.control = os.open(self.control_path, os.O_RDWR | os.O_NONBLOCK)
        self.record = None
        self.retired = False
        case.addCleanup(self.close)

    def source(self):
        return (
            "import json, os, select\n"
            "import profile_ownership as ownership\n"
            + f"ready = os.open({str(self.ready_path)!r}, os.O_WRONLY | os.O_NONBLOCK)\n"
            + f"control = os.open({str(self.control_path)!r}, os.O_RDONLY | os.O_NONBLOCK)\n"
            + "context = ownership.current_context()\n"
            + "os.write(ready, (json.dumps({'pid': os.getpid(), 'group': os.getpgrp(), "
              "'owner_id': context.owner_id}) + '\\n').encode())\n"
            + "if select.select([control], [], [], 5)[0]:\n"
            + "    os.read(control, 1)\n"
            # Keep the ready writer open until process exit. EOF, not a PID
            # existence guess or process listing, establishes fixture retirement.
        )

    def accept(self, record):
        self.record = record
        if self.anchor is not None:
            os.close(self.anchor)
            self.anchor = None
        return record

    def await_ready(self):
        if not select.select([self.ready], [], [], 5)[0]:
            raise AssertionError("worker did not reach its readiness handshake")
        return self.accept(json.loads(os.read(self.ready, 4096)))

    def await_retired(self):
        # This fixture owns one worker. Darwin clears named-FIFO EOF readiness
        # after the first read, so retain the observed proof for later cleanup.
        if self.retired:
            return
        if not select.select([self.ready], [], [], 2)[0]:
            raise AssertionError("worker remained active after owner cleanup")
        if os.read(self.ready, 4096):
            raise AssertionError("unexpected bytes after the readiness message")
        self.retired = True

    def close(self):
        # A failed assertion also releases the fixture. The helper only reads
        # this pipe, and has a finite fallback deadline if observation fails.
        if self.ready is None:
            return
        if self.control is not None:
            os.write(self.control, b"q")
        try:
            if self.record is not None:
                self.await_retired()
        finally:
            for name in ("anchor", "control", "ready"):
                descriptor = getattr(self, name)
                if descriptor is not None:
                    os.close(descriptor)
                    setattr(self, name, None)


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

    def test_inventory_includes_inherited_source_contracts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            files = self.write_inventory_repository(root)
            contracts = root / "tests/benchmarks/compilation/contracts.py"
            contracts.write_text(contracts.read_text() +
                "BASELINE_SOURCE_CONTRACT = {**SOURCE_CONTRACT, 'cli/input.h': 'baseline'}\n"
                "BUILD1A_SOURCE_CONTRACT = {**BASELINE_SOURCE_CONTRACT, 'compiler/current.cpp': 'current'}\n")
            for name in ("cli/input.h", "compiler/current.cpp"):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text("// fixture\n")
            before = profile.inventory(root)
            self.assertEqual(set(before["sources_sha256"]), set(files) | {"cli/input.h", "compiler/current.cpp"})
            for name in ("cli/input.h", "compiler/current.cpp"):
                (root / name).write_text("// changed\n")
                self.assertNotEqual(profile.inventory(root)["sources_sha256"][name], before["sources_sha256"][name])

    def test_inventory_rejects_unresolved_or_escaping_derived_contracts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.write_inventory_repository(root)
            contracts = root / "tests/benchmarks/compilation/contracts.py"
            baseline = contracts.read_text()
            for declaration, error in (
                    ("{**UNDECLARED_SOURCE_CONTRACT}", "preceding source contract"),
                    ("{**dict(SOURCE_CONTRACT)}", "preceding source contract"),
                    ("{**SOURCE_CONTRACT, '../outside.cpp': 'recorded'}", "escapes the repository")):
                with self.subTest(declaration=declaration):
                    contracts.write_text(baseline + "BUILD1A_SOURCE_CONTRACT = " + declaration + "\n")
                    with self.assertRaisesRegex(ValueError, error):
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

    def temporary_root(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        return Path(temporary.name)

    def test_worker_pipe_cleanup_keeps_consumed_eof_evidence(self):
        pipes = WorkerPipes(self, self.temporary_root())
        with os.fdopen(os.open(pipes.ready_path, os.O_WRONLY | os.O_NONBLOCK), "wb", buffering=0) as writer:
            writer.write(b'{"fixture": true}\n')
            pipes.await_ready()
        descriptors = (pipes.ready, pipes.control)
        # Darwin clears named-FIFO EOF readiness after its first read. The
        # first observation still reads a real EOF from this retired writer.
        with mock.patch.object(select, "select", side_effect=[([pipes.ready], [], []), ([], [], [])]) as ready:
            pipes.await_retired()
            pipes.close()
            pipes.close()
        ready.assert_called_once_with([descriptors[0]], [], [], 2)
        for name in ("anchor", "control", "ready"):
            self.assertIsNone(getattr(pipes, name))
        for descriptor in descriptors:
            with self.assertRaises(OSError):
                os.fstat(descriptor)

    def test_worker_pipe_retirement_requires_first_eof(self):
        pipes = WorkerPipes(self, self.temporary_root())
        with os.fdopen(os.open(pipes.ready_path, os.O_WRONLY | os.O_NONBLOCK), "wb", buffering=0) as writer:
            writer.write(b'{"fixture": true}\n')
            pipes.await_ready()
            select_ready = select.select
            with mock.patch.object(select, "select", side_effect=lambda r, w, x, timeout: select_ready(r, w, x, 0)):
                with self.assertRaisesRegex(AssertionError, "worker remained active"):
                    pipes.await_retired()
            self.assertFalse(pipes.retired)
        pipes.await_retired()
        self.assertTrue(pipes.retired)

    def test_worker_pipe_retirement_rejects_bytes_and_read_errors(self):
        pipes = WorkerPipes(self, self.temporary_root())
        with os.fdopen(os.open(pipes.ready_path, os.O_WRONLY | os.O_NONBLOCK), "wb", buffering=0) as writer:
            writer.write(b'{"fixture": true}\n')
            pipes.await_ready()
            writer.write(b"unexpected")
            with self.assertRaisesRegex(AssertionError, "unexpected bytes"):
                pipes.await_retired()
            self.assertFalse(pipes.retired)
            writer.write(b"unread")
            with mock.patch.object(os, "read", side_effect=OSError("injected FIFO read failure")):
                with self.assertRaisesRegex(OSError, "injected FIFO read failure"):
                    pipes.await_retired()
            self.assertFalse(pipes.retired)
            self.assertEqual(os.read(pipes.ready, 4096), b"unread")
        pipes.await_retired()
        self.assertTrue(pipes.retired)

    def test_worker_pipe_cleanup_releases_descriptors_after_retirement_failure(self):
        pipes = WorkerPipes(self, self.temporary_root())
        with os.fdopen(os.open(pipes.ready_path, os.O_WRONLY | os.O_NONBLOCK), "wb", buffering=0) as writer:
            writer.write(b'{"fixture": true}\n')
            pipes.await_ready()
            descriptors = (pipes.ready, pipes.control)
            with mock.patch.object(select, "select", return_value=([], [], [])):
                with self.assertRaisesRegex(AssertionError, "worker remained active"):
                    pipes.close()
            self.assertFalse(pipes.retired)
        for name in ("anchor", "control", "ready"):
            self.assertIsNone(getattr(pipes, name))
        for descriptor in descriptors:
            with self.assertRaises(OSError):
                os.fstat(descriptor)

    def run_script(self, text, *, timeout=5, root=None):
        root = self.temporary_root() if root is None else root
        script = root / "suite.py"
        script.write_text(text)
        directory = root / "attempt"
        command = [sys.executable, "-B", str(Path(profile.__file__).resolve()), "--worker-script", str(script),
                   "--output", str(directory / "metrics.json")]
        owners = []
        create = profile.AttemptOwner

        def capture(*args, **kwargs):
            owner = create(*args, **kwargs)
            owners.append(owner)
            return owner

        try:
            with mock.patch.object(profile, "AttemptOwner", side_effect=capture):
                return profile.run_attempt(command, directory, timeout, cwd=root), directory
        finally:
            # Assertions and injected observer failures must not depend on the
            # implementation under test to release the fixture's direct child.
            for owner in owners:
                process = owner.process
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=2)

    def assert_measured_success(self, result):
        self.assertEqual(result["measurement_status"], "passed", result)
        self.assertEqual(result["measurement"]["status"], "passed", result)
        self.assertEqual(result["execution"]["status"], "completed", result)
        if ownership.current_context() is None:
            self.assertEqual(result["status"], "passed", result)
            self.assertEqual(result["cleanup"]["status"], "confirmed", result)
            self.assertFalse(result["cleanup"]["delegated"])
        else:
            self.assertEqual(result["status"], "incomplete", result)
            self.assertEqual(result["cleanup"]["status"], "unconfirmed", result)
            self.assertTrue(result["cleanup"]["delegated"])
            self.assertEqual(result["cleanup"]["owner_id"], ownership.current_context().owner_id)

    def observe_after_ready(self, pipes):
        observe = ownership.AttemptOwner.observe
        ready = False

        def synchronized(owner, timeout):
            nonlocal ready
            if not ready:
                pipes.await_ready()
                ready = True
            return observe(owner, timeout)

        return mock.patch.object(ownership.AttemptOwner, "observe", new=synchronized)

    def test_worker_counts_actual_tests_and_subprocesses(self):
        result, directory = self.run_script(
            "import subprocess, sys, unittest\n"
            "class Sample(unittest.TestCase):\n"
            "    def test_process(self):\n"
            "        subprocess.run([sys.executable, '-c', 'pass'], check=True)\n"
            "unittest.main()\n")
        self.assert_measured_success(result)
        measurement = result["measurement"]
        self.assertEqual(measurement["tests"]["loaded"], 1)
        self.assertEqual(measurement["tests"]["run"], 1)
        self.assertEqual(measurement["subprocesses"]["subprocess_launch_attempts"], 1)
        observations = measurement["test_observations"]
        self.assertEqual(observations["loaded_ids"], ["__main__.Sample.test_process"])
        self.assertEqual(observations["executed_ids"], observations["loaded_ids"])
        self.assertEqual(len(observations["collection"]), 1)
        self.assertEqual([phase["phase"] for phase in observations["tests"][0]["phases"]],
                         ["setup", "body", "teardown", "cleanup"])
        self.assertTrue((directory / "stderr.txt").read_text().endswith("OK\n"))

    def test_worker_timings_preserve_fixture_and_custom_case_order(self):
        result, _ = self.run_script(
            "import unittest\n"
            "events = []\n"
            "class Sample(unittest.TestCase):\n"
            "    @classmethod\n"
            "    def setUpClass(cls):\n"
            "        events.append('class setup ' + cls.__name__)\n"
            "        cls.addClassCleanup(events.append, 'class cleanup ' + cls.__name__)\n"
            "    @classmethod\n"
            "    def tearDownClass(cls):\n"
            "        events.append('class teardown ' + cls.__name__)\n"
            "    def setUp(self):\n"
            "        events.append('setup ' + self._testMethodName)\n"
            "        self.addCleanup(events.append, 'cleanup ' + self._testMethodName)\n"
            "    def tearDown(self):\n"
            "        events.append('teardown ' + self._testMethodName)\n"
            "    def test_z(self):\n"
            "        events.append('body test_z')\n"
            "        unittest.FunctionTestCase(lambda: events.append('nested body')).run(unittest.TestResult())\n"
            "    def test_a(self):\n"
            "        events.append('body test_a')\n"
            "class Derived(Sample):\n"
            "    pass\n"
            "suite = unittest.TestSuite([Sample('test_z'), Sample('test_a'), Derived('test_a')])\n"
            "result = unittest.TextTestRunner().run(suite)\n"
            "expected = []\n"
            "for cls, tests in (('Sample', ('test_z', 'test_a')), ('Derived', ('test_a',))):\n"
            "    expected.append('class setup ' + cls)\n"
            "    for test in tests:\n"
            "        expected.extend(phase + ' ' + test for phase in ('setup', 'body', 'teardown', 'cleanup'))\n"
            "    expected.extend(('class teardown ' + cls, 'class cleanup ' + cls))\n"
            "expected.insert(expected.index('body test_z') + 1, 'nested body')\n"
            "assert events == expected, events\n"
            "raise SystemExit(not result.wasSuccessful())\n")
        self.assert_measured_success(result)
        observed = result["measurement"]["test_observations"]
        expected = ["__main__.Sample.test_z", "__main__.Sample.test_a", "__main__.Derived.test_a"]
        self.assertEqual(observed["loaded_ids"], expected)
        self.assertEqual(observed["executed_ids"], expected)
        self.assertEqual([item["id"] for item in observed["tests"]], expected)
        self.assertEqual([item["phase"] for item in observed["class_fixtures"]],
                         ["setUpClass", "tearDownClass", "doClassCleanups"] * 2)
        self.assertEqual([item["class_id"] for item in observed["class_fixtures"]],
                         ["__main__.Sample"] * 3 + ["__main__.Derived"] * 3)
        samples = [*observed["tests"], *observed["class_fixtures"]]
        for item in observed["tests"]:
            self.assertEqual([phase["phase"] for phase in item["phases"]],
                             ["setup", "body", "teardown", "cleanup"])
            samples.extend(item["phases"])
        for sample in samples:
            for name in ("wall_seconds", "self_cpu_seconds", "children_cpu_seconds"):
                self.assertTrue(math.isfinite(sample[name]) and sample[name] >= 0, (name, sample))

    def test_failed_class_fixture_keeps_inventory_failure_and_cleanup_observations(self):
        result, directory = self.run_script(
            "import unittest\n"
            "class Sample(unittest.TestCase):\n"
            "    @classmethod\n"
            "    def setUpClass(cls):\n"
            "        cls.addClassCleanup(print, 'retained class cleanup')\n"
            "        raise RuntimeError('fixture construction failure')\n"
            "    def test_unreached(self):\n"
            "        raise AssertionError('must not execute after failed class setup')\n"
            "unittest.main()\n")
        self.assertNotEqual(result["status"], "passed")
        self.assertEqual(result["measurement"]["tests"]["loaded"], 1)
        self.assertEqual(result["measurement"]["tests"]["run"], 0)
        self.assertEqual(result["measurement"]["tests"]["errors"], 1)
        observed = result["measurement"]["test_observations"]
        self.assertEqual(observed["loaded_ids"], ["__main__.Sample.test_unreached"])
        self.assertEqual(observed["executed_ids"], [])
        self.assertEqual(observed["tests"], [])
        self.assertEqual([item["phase"] for item in observed["class_fixtures"]],
                         ["setUpClass", "doClassCleanups"])
        self.assertIn("fixture construction failure", (directory / "stderr.txt").read_text())
        self.assertIn("retained class cleanup", (directory / "stdout.txt").read_text())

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

    def test_deadline_keeps_logs_and_incomplete_metrics_explicit(self):
        root = self.temporary_root()
        pipes = WorkerPipes(self, root)
        with self.observe_after_ready(pipes):
            result, directory = self.run_script(pipes.source(), timeout=0.02, root=root)
        self.assertEqual(result["status"], "timeout")
        self.assertEqual(result["execution"]["status"], "timeout")
        self.assertEqual(result["measurement_status"], "incomplete", result)
        pipes.await_retired()
        self.assertTrue((directory / "stdout.txt").is_file())
        self.assertTrue((directory / "stderr.txt").is_file())
        self.assertEqual(json.loads((directory / "attempt.json").read_text())["status"], "timeout")

    def test_missing_metrics_remain_explicit_after_abrupt_worker_exit(self):
        result, _ = self.run_script("import os\nos._exit(0)\n")
        self.assertEqual(result["execution"]["status"], "completed")
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["metrics_error"], "missing metrics")
        self.assertNotIn("measurement", result)

    def test_partial_metrics_never_report_success(self):
        result, _ = self.run_script("import os\nfrom pathlib import Path\n"
                                    "Path('attempt/metrics.json').write_text('{')\nos._exit(0)\n")
        self.assertEqual(result["status"], "incomplete")
        self.assertIn("incomplete metrics", result["error"])

    def test_outer_timeout_retires_an_active_nested_worker(self):
        root = self.temporary_root()
        pipes = WorkerPipes(self, root)
        nested = root / "nested.py"
        nested.write_text(pipes.source())
        command = [sys.executable, "-B", str(Path(profile.__file__).resolve()), "--worker-script", str(nested),
                   "--output", str(root / "nested-attempt/metrics.json")]
        text = (
            "from pathlib import Path\n"
            "import profile_validation as profile\n"
            f"profile.run_attempt({command!r}, Path({str(root / 'nested-attempt')!r}), 5, "
            f"cwd=Path({str(root)!r}))\n"
        )
        with self.observe_after_ready(pipes):
            result, _ = self.run_script(text, timeout=0.02, root=root)
        self.assertEqual(result["status"], "timeout", result)
        self.assertEqual(result["execution"]["status"], "timeout", result)
        self.assertTrue(result["cleanup"]["direct_reaped"], result)
        self.assertEqual(pipes.record["group"], result["cleanup"]["group"])
        self.assertEqual(pipes.record["owner_id"], result["cleanup"]["owner_id"])
        pipes.await_retired()

    def test_nested_timeout_keeps_its_failure_and_settles_its_worker(self):
        root = self.temporary_root()
        pipes = WorkerPipes(self, root)
        nested = root / "nested.py"
        nested.write_text(pipes.source())
        receipt = root / "nested-ready.json"
        nested_directory = root / "nested-attempt"
        command = [sys.executable, "-B", str(Path(profile.__file__).resolve()), "--worker-script", str(nested),
                   "--output", str(nested_directory / "metrics.json")]
        text = (
            "import json, os, select, unittest\n"
            "from pathlib import Path\n"
            "from unittest import mock\n"
            "import profile_ownership as ownership\n"
            "import profile_validation as profile\n"
            "observe = ownership.AttemptOwner.observe\n"
            "ready = False\n"
            "def synchronized(owner, timeout):\n"
            "    global ready\n"
            "    if not ready:\n"
            f"        descriptor = os.open({str(pipes.ready_path)!r}, os.O_RDONLY | os.O_NONBLOCK)\n"
            "        try:\n"
            "            if not select.select([descriptor], [], [], 5)[0]:\n"
            "                raise AssertionError('nested worker did not become ready')\n"
            "            record = json.loads(os.read(descriptor, 4096))\n"
            f"            Path({str(receipt)!r}).write_text(json.dumps(record))\n"
            "        finally:\n"
            "            os.close(descriptor)\n"
            "        ready = True\n"
            "    return observe(owner, timeout)\n"
            "class Sample(unittest.TestCase):\n"
            "    def test_nested_deadline(self):\n"
            "        with mock.patch.object(ownership.AttemptOwner, 'observe', new=synchronized):\n"
            f"            result = profile.run_attempt({command!r}, Path({str(nested_directory)!r}), "
            f"0.02, cwd=Path({str(root)!r}))\n"
            "        self.assertEqual(result['execution']['status'], 'timeout', result)\n"
            "        self.assertEqual(result['status'], 'timeout', result)\n"
            "        self.assertTrue(result['cleanup']['direct_reaped'], result)\n"
            "        self.assertTrue(result['cleanup']['delegated'], result)\n"
            "unittest.main()\n"
        )
        result, _ = self.run_script(text, root=root)
        self.assert_measured_success(result)
        pipes.accept(json.loads(receipt.read_text()))
        pipes.await_retired()
        nested_result = json.loads((nested_directory / "attempt.json").read_text())
        self.assertEqual(nested_result["execution"]["status"], "timeout")
        self.assertEqual(nested_result["status"], "timeout")
        self.assertTrue(nested_result["cleanup"]["direct_reaped"])

    def test_worker_completion_retires_an_active_managed_child(self):
        result, _ = self.run_script(
            "import select, subprocess, sys, unittest\n"
            "class Sample(unittest.TestCase):\n"
            "    def test_leave_child_for_owner(self):\n"
            "        child = subprocess.Popen([sys.executable, '-c', "
            "\"import os; os.write(1, b'ready\\\\n'); os.read(0, 1)\"], "
            "stdin=subprocess.PIPE, stdout=subprocess.PIPE)\n"
            "        self.assertTrue(select.select([child.stdout], [], [], 2)[0], 'child did not become ready')\n"
            "        self.assertEqual(child.stdout.readline(), b'ready\\n')\n"
            "        self.assertIsNone(child.poll())\n"
            "unittest.main()\n")
        self.assert_measured_success(result)
        cleanup = result["measurement"]["cleanup"]
        self.assertEqual(cleanup["status"], "confirmed")
        self.assertEqual(cleanup["scope"], "direct_children")
        self.assertEqual((cleanup["tracked"], cleanup["reaped"]), (1, 1))

    def test_observer_exception_after_spawn_still_reaps_worker(self):
        processes = []

        def interrupted(owner, timeout):
            processes.append(owner.process)
            raise RuntimeError("injected observer interruption")

        with mock.patch.object(ownership.AttemptOwner, "observe", new=interrupted):
            result, _ = self.run_script(PASSING_SUITE)
        self.assertEqual(result["execution"]["status"], "observer_error", result)
        self.assertIn("injected observer interruption", result["execution"]["error"])
        self.assertNotEqual(result["status"], "passed")
        self.assertTrue(result["cleanup"]["direct_reaped"], result)
        self.assertTrue(processes)
        self.assertTrue(all(process.returncode is not None for process in processes))

    def test_constructor_exception_after_spawn_retains_and_reaps_worker(self):
        processes = []
        popen = ownership.subprocess.Popen

        class InterruptedPopen(popen):
            def __init__(process, *args, **kwargs):
                super().__init__(*args, **kwargs)
                processes.append(process)
                raise RuntimeError("injected interruption after child creation")

        try:
            with mock.patch.object(ownership.subprocess, "Popen", InterruptedPopen):
                result, _ = self.run_script(PASSING_SUITE)
            self.assertEqual(result["execution"]["status"], "launch_error", result)
            self.assertIn("interruption after child creation", result["execution"]["error"])
            self.assertEqual(result["status"], "incomplete", result)
            self.assertTrue(result["cleanup"]["direct_reaped"], result)
            self.assertEqual(len(processes), 1)
            self.assertIsNotNone(processes[0].returncode)
        finally:
            # If constructor cleanup regresses, the fixture still owns these
            # exact waitable children. Bypass only the tested reaping guard.
            for process in processes:
                if ownership._POPEN.poll(process) is None:
                    os.kill(process.pid, signal.SIGKILL)
                    ownership._POPEN.wait(process, timeout=2)

    def test_unsupported_worker_commands_are_rejected_before_spawn(self):
        root = self.temporary_root()
        script = root / "suite.py"
        script.write_text(PASSING_SUITE)
        entry = str(Path(profile.__file__).resolve())
        for label in ("raw-command", "wrong-entry", "wrong-output", "extra-option", "missing-no-bytecode"):
            directory = root / label
            command = [sys.executable, "-B", entry, "--worker-script", str(script),
                       "--output", str(directory / "metrics.json")]
            if label == "raw-command":
                command = [sys.executable, "-c", "pass"]
            elif label == "wrong-entry":
                command[2] = str(script)
            elif label == "wrong-output":
                command[-1] = str(root / "foreign-metrics.json")
            elif label == "extra-option":
                command += ["--suite", "summary"]
            else:
                command.remove("-B")
            with self.subTest(command=label), mock.patch.object(profile, "AttemptOwner") as create:
                result = profile.run_attempt(command, directory, 5, cwd=root)
                create.assert_not_called()
                self.assertEqual(result["execution"]["status"], "launch_error", result)
                self.assertEqual(result["status"], "incomplete", result)

    def test_cleanup_failure_cannot_qualify_valid_metrics(self):
        close = ownership.AttemptOwner.close

        def interrupted(owner):
            close(owner)
            raise OSError("injected cleanup operation failure")

        with mock.patch.object(ownership.AttemptOwner, "close", new=interrupted):
            result, _ = self.run_script(PASSING_SUITE)
        self.assertEqual(result["measurement_status"], "passed", result)
        self.assertEqual(result["measurement"]["status"], "passed", result)
        self.assertEqual(result["execution"]["status"], "completed", result)
        self.assertEqual(result["cleanup"]["status"], "failed", result)
        self.assertEqual(result["status"], "incomplete", result)

    def test_timeout_and_cleanup_failure_remain_separate(self):
        root = self.temporary_root()
        pipes = WorkerPipes(self, root)
        close = ownership.AttemptOwner.close

        def interrupted(owner):
            close(owner)
            raise OSError("injected cleanup operation failure")

        with self.observe_after_ready(pipes), mock.patch.object(ownership.AttemptOwner, "close", new=interrupted):
            result, _ = self.run_script(pipes.source(), timeout=0.02, root=root)
        self.assertEqual(result["execution"]["status"], "timeout", result)
        self.assertEqual(result["status"], "timeout", result)
        self.assertEqual(result["cleanup"]["status"], "failed", result)
        pipes.await_retired()

    def test_process_listing_is_not_required_for_observed_cleanup(self):
        with mock.patch.object(profile.subprocess, "run", side_effect=PermissionError("process listing denied")):
            result, _ = self.run_script(PASSING_SUITE)
        self.assert_measured_success(result)

    def root_owner_after_eof(self):
        # Every signal targeting this synthetic identity is mocked. The real
        # pipe only exercises descriptor release.
        owner = object.__new__(ownership.AttemptOwner)
        owner.is_root = True
        owner.context = ownership.Context("fixture-owner", 987654321)
        owner.process = mock.Mock(pid=987654321, returncode=None)
        owner._reader, writer = os.pipe()
        os.close(writer)
        owner._eof = True
        owner._cleanup = None

        def waited(timeout):
            owner.process.returncode = 0
            return 0

        def release_pipe():
            if owner._reader is not None:
                os.close(owner._reader)
                owner._reader = None

        owner.process.wait.side_effect = waited
        self.addCleanup(release_pipe)
        return owner

    def test_abrupt_worker_exit_with_occupied_group_cannot_confirm_cleanup(self):
        owner = self.root_owner_after_eof()
        observations = []

        def signal_group(group, signum):
            observations.append((signum, owner.process.returncode))

        with mock.patch.object(ownership.os, "killpg", side_effect=signal_group), \
                mock.patch.object(ownership.os, "kill"), mock.patch.object(ownership, "CLEANUP_SECONDS", 0):
            result = owner.close()
        self.assertEqual(result["status"], "unconfirmed")
        self.assertFalse(result["group_empty"])
        self.assertTrue(result["direct_reaped"])
        self.assertEqual(observations, [(signal.SIGKILL, None), (0, 0)])

    def test_darwin_exited_leader_alone_needs_no_group_signal(self):
        owner = self.root_owner_after_eof()
        observations = []

        def signal_group(group, signum):
            observations.append((signum, owner.process.returncode))
            if signum:
                raise PermissionError("Darwin excludes the zombie-only group")
            raise ProcessLookupError("reaping removed the last member")

        with mock.patch.object(ownership.sys, "platform", "darwin"), \
                mock.patch.object(ownership, "_darwin_group_members", return_value=(owner.process.pid,)), \
                mock.patch.object(ownership.os, "killpg", side_effect=signal_group), \
                mock.patch.object(ownership.os, "kill"):
            result = owner.close()
        self.assertEqual(result["status"], "confirmed", result)
        self.assertEqual(observations, [(0, 0)])
        self.assertEqual(result["operations"][0]["result"], "sole exited leader")

    def test_darwin_unknown_or_additional_members_still_require_group_signal(self):
        for membership in ((987654321, 987654322), (987654322,), PermissionError("query denied")):
            with self.subTest(membership=membership):
                owner = self.root_owner_after_eof()
                observations = []

                def signal_group(group, signum):
                    observations.append((signum, owner.process.returncode))
                    if signum:
                        raise PermissionError("actual group termination denial")
                    raise ProcessLookupError("group later became empty")

                query = mock.Mock(side_effect=membership) if isinstance(membership, Exception) \
                    else mock.Mock(return_value=membership)
                with mock.patch.object(ownership.sys, "platform", "darwin"), \
                        mock.patch.object(ownership, "_darwin_group_members", query), \
                        mock.patch.object(ownership.os, "killpg", side_effect=signal_group), \
                        mock.patch.object(ownership.os, "kill"):
                    result = owner.close()
                self.assertEqual(result["status"], "failed", result)
                self.assertEqual(observations, [(signal.SIGKILL, None), (0, 0)])
                self.assertTrue(any("termination denial" in error for error in result["errors"]))

    def test_darwin_membership_query_is_bounded_and_includes_only_reported_slots(self):
        library = mock.Mock()

        def query(group, members, size):
            self.assertEqual(group, 123)
            self.assertEqual(size, 2 * ctypes.sizeof(ctypes.c_int))
            members[0] = 123
            return 1

        library.proc_listpgrppids.side_effect = query
        with mock.patch.object(ownership.ctypes, "CDLL", return_value=library):
            self.assertEqual(ownership._darwin_group_members(123), (123,))
            for count in (0, -1, 3):
                library.proc_listpgrppids.side_effect = None
                library.proc_listpgrppids.return_value = count
                with self.subTest(count=count), self.assertRaises(OSError):
                    ownership._darwin_group_members(123)

    def test_darwin_live_worker_never_uses_membership_to_skip_termination(self):
        owner = self.root_owner_after_eof()
        owner._eof = False
        owner.observe = mock.Mock(return_value=False)
        observations = []

        def signal_group(group, signum):
            observations.append((signum, owner.process.returncode))
            if not signum:
                raise ProcessLookupError("group is empty after cleanup")

        with mock.patch.object(ownership.sys, "platform", "darwin"), \
                mock.patch.object(ownership, "_darwin_group_members",
                                  side_effect=AssertionError("live group must be signalled")), \
                mock.patch.object(ownership.os, "killpg", side_effect=signal_group), \
                mock.patch.object(ownership.os, "kill"):
            result = owner.close()
        self.assertEqual(result["status"], "confirmed", result)
        self.assertEqual(observations, [(signal.SIGKILL, None), (0, 0)])

    def test_failed_group_signal_is_not_erased_by_a_later_empty_probe(self):
        owner = self.root_owner_after_eof()

        def signal_group(group, signum):
            if signum:
                raise PermissionError("injected group termination denial")
            raise ProcessLookupError("the fixture group is now empty")

        with mock.patch.object(ownership.os, "killpg", side_effect=signal_group), \
                mock.patch.object(ownership.os, "kill"):
            result = owner.close()
        self.assertEqual(result["status"], "failed")
        self.assertTrue(result["group_empty"])
        self.assertTrue(result["direct_reaped"])
        self.assertTrue(any("termination denial" in error for error in result["errors"]))

    def test_unavailable_kernel_probe_does_not_claim_an_empty_group(self):
        owner = self.root_owner_after_eof()

        def signal_group(group, signum):
            if not signum:
                raise PermissionError("injected boundary observation denial")

        with mock.patch.object(ownership.os, "killpg", side_effect=signal_group), \
                mock.patch.object(ownership.os, "kill"), \
                mock.patch.object(ownership.subprocess, "run", side_effect=AssertionError("ps must not run")):
            result = owner.close()
        self.assertEqual(result["status"], "unconfirmed")
        self.assertIsNone(result["group_empty"])
        self.assertTrue(any("observation denial" in error for error in result["errors"]))

    def test_reaped_group_leader_is_never_signalled_by_numeric_identity(self):
        owner = self.root_owner_after_eof()
        owner.process.returncode = 0

        def signal_group(group, signum):
            self.assertEqual(signum, 0, "an already released group identity received a destructive signal")
            raise ProcessLookupError("the fixture group is empty")

        with mock.patch.object(ownership.os, "killpg", side_effect=signal_group), \
                mock.patch.object(ownership.os, "kill", side_effect=AssertionError("released PID was signalled")):
            result = owner.close()
        self.assertEqual(result["status"], "failed")
        self.assertTrue(any("reaped before" in error for error in result["errors"]))

    def test_unconfirmed_cleanup_cannot_qualify_valid_metrics(self):
        close = ownership.AttemptOwner.close

        def unknown(owner):
            result = dict(close(owner))
            result.update(status="unconfirmed", group_empty=None)
            result.setdefault("errors", []).append("injected unavailable boundary observation")
            return result

        with mock.patch.object(ownership.AttemptOwner, "close", new=unknown):
            result, _ = self.run_script(PASSING_SUITE)
        self.assertEqual(result["measurement_status"], "passed", result)
        self.assertEqual(result["measurement"]["status"], "passed", result)
        self.assertEqual(result["cleanup"]["status"], "unconfirmed", result)
        self.assertEqual(result["status"], "incomplete", result)

    def test_repeated_cleanup_does_not_signal_released_identity(self):
        owners = []
        observe = ownership.AttemptOwner.observe

        def capture(owner, timeout):
            if owner not in owners:
                owners.append(owner)
                if owner.is_root:
                    with self.assertRaises(ownership.OwnershipError):
                        owner.process.poll()
                    with self.assertRaises(ownership.OwnershipError):
                        owner.process.wait(timeout=0)
            return observe(owner, timeout)

        with mock.patch.object(ownership.AttemptOwner, "observe", new=capture):
            result, _ = self.run_script(PASSING_SUITE)
        self.assert_measured_success(result)
        self.assertEqual(len(owners), 1)
        with mock.patch.object(ownership.os, "kill", side_effect=AssertionError("released PID was signalled")), \
                mock.patch.object(ownership.os, "killpg", side_effect=AssertionError("released group was signalled")):
            self.assertEqual(owners[0].close(), result["cleanup"])
            self.assertEqual(owners[0].close(), result["cleanup"])

    def test_legacy_metrics_remain_readable_but_cannot_qualify_cleanup(self):
        legacy = {"schema": "forge.validation-attempt.v1", "status": "passed", "exit_code": 0,
                  "tests": {"loaded": 1, "run": 1}}
        text = (
            "import os\nfrom pathlib import Path\n"
            f"Path('attempt/metrics.json').write_text({json.dumps(legacy)!r})\n"
            "os._exit(0)\n"
        )
        result, _ = self.run_script(text)
        self.assertEqual(result["measurement"], legacy)
        self.assertEqual(result["measurement_status"], "passed")
        self.assertEqual(result["status"], "incomplete")

    def test_worker_cleanup_failure_or_uncertainty_cannot_qualify_valid_tests(self):
        for cleanup in ("failed", "unconfirmed"):
            measurement = {"schema": "forge.validation-attempt.v2", "status": "passed", "exit_code": 0,
                           "tests": {"loaded": 1, "run": 1}, "cleanup": {"status": cleanup}}
            text = (
                "import os\nfrom pathlib import Path\n"
                f"Path('attempt/metrics.json').write_text({json.dumps(measurement)!r})\n"
                "os._exit(0)\n"
            )
            with self.subTest(worker_cleanup=cleanup):
                result, _ = self.run_script(text)
                self.assertEqual(result["measurement_status"], "passed")
                self.assertEqual(result["measurement"], measurement)
                self.assertEqual(result["status"], "incomplete")

    def test_worker_shutdown_preserves_the_process_creation_guard(self):
        root = self.temporary_root()
        receipt = root / "shutdown.json"
        text = (
            "import atexit, json, subprocess, sys\n"
            "from pathlib import Path\n"
            "import profile_ownership as ownership\n"
            "def shutdown():\n"
            "    child = None\n"
            "    blocked = False\n"
            "    try:\n"
            "        child = subprocess.Popen([sys.executable, '-c', 'pass'], start_new_session=True)\n"
            "    except ownership.OwnershipError:\n"
            "        blocked = True\n"
            "    finally:\n"
            "        if child is not None:\n"
            "            try:\n"
            "                child.wait(timeout=1)\n"
            "            except subprocess.TimeoutExpired:\n"
            "                child.kill()\n"
            "                child.wait(timeout=1)\n"
            f"        Path({str(receipt)!r}).write_text(json.dumps({{'blocked': blocked, "
            "'child_reaped': child is None or child.returncode is not None}))\n"
            "atexit.register(shutdown)\n"
            + PASSING_SUITE
        )
        result, _ = self.run_script(text, root=root)
        self.assert_measured_success(result)
        observed = json.loads(receipt.read_text())
        self.assertTrue(observed["child_reaped"], observed)
        self.assertTrue(observed["blocked"], observed)

    def test_worker_rejects_process_creation_that_escapes_the_supported_contract(self):
        result, _ = self.run_script(
            "import os, signal, subprocess, sys, threading, unittest\n"
            "import profile_ownership as ownership\n"
            "def launch(**options):\n"
            "    process = subprocess.Popen([sys.executable, '-c', 'pass'], **options)\n"
            "    try:\n"
            "        process.wait(timeout=1)\n"
            "    finally:\n"
            "        if process.poll() is None:\n"
            "            process.kill()\n"
            "            process.wait(timeout=1)\n"
            "class Sample(unittest.TestCase):\n"
            "    def test_contract(self):\n"
            "        operations = {\n"
            "            'setsid': os.setsid,\n"
            "            'setpgid': lambda: os.setpgid(0, 0),\n"
            "            'new-session': lambda: launch(start_new_session=True),\n"
            "            'new-group': lambda: launch(process_group=0),\n"
            "            'preexec': lambda: launch(preexec_fn=lambda: None),\n"
            "            'shell': lambda: launch(shell=True),\n"
            "            'open-descriptors': lambda: launch(close_fds=False),\n"
            "            'foreign-descriptor': lambda: launch(pass_fds=(1,)),\n"
            "            'removed-owner': lambda: launch(env={}),\n"
            "            'replace-stop': lambda: signal.signal(signal.SIGTERM, signal.SIG_IGN),\n"
            "            'automatic-reaping': lambda: signal.signal(signal.SIGCHLD, signal.SIG_IGN),\n"
            "        }\n"
            "        for name, operation in operations.items():\n"
            "            with self.subTest(operation=name), self.assertRaises(ownership.OwnershipError):\n"
            "                operation()\n"
            "        for event in ('os.fork', 'os.forkpty', 'os.posix_spawn', 'os.exec', 'os.system'):\n"
            "            with self.subTest(audit=event), self.assertRaises(ownership.OwnershipError):\n"
            "                sys.audit(event)\n"
            "        child = subprocess.Popen([sys.executable, '-c', 'import os; os.read(0, 1)'], "
            "stdin=subprocess.PIPE)\n"
            "        try:\n"
            "            operations = {'spawn': launch, 'poll': child.poll, 'wait': lambda: child.wait(timeout=0),\n"
            "                          'signal': lambda: child.send_signal(0)}\n"
            "            for name, operation in operations.items():\n"
            "                errors = []\n"
            "                def from_thread():\n"
            "                    try:\n"
            "                        operation()\n"
            "                    except Exception as error:\n"
            "                        errors.append(error)\n"
            "                with self.subTest(thread_operation=name):\n"
            "                    thread = threading.Thread(target=from_thread)\n"
            "                    thread.start()\n"
            "                    thread.join(timeout=2)\n"
            "                    self.assertFalse(thread.is_alive())\n"
            "                    self.assertEqual(len(errors), 1)\n"
            "                    self.assertIsInstance(errors[0], ownership.OwnershipError)\n"
            "        finally:\n"
            "            child.terminate()\n"
            "            child.wait(timeout=1)\n"
            "            child.stdin.close()\n"
            "unittest.main()\n")
        self.assert_measured_success(result)
        self.assertEqual(result["measurement"]["subprocesses"]["subprocess_launch_attempts"], 1)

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

    def test_equal_input_identities_cannot_qualify_delegated_cleanup(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            identity = {"source": "unchanged"}

            def completed(command, directory, timeout, *, cwd):
                directory.mkdir()
                return {"status": "incomplete", "measurement_status": "passed",
                        "measurement": {"status": "passed"},
                        "cleanup": {"status": "unconfirmed", "delegated": True}}

            with mock.patch.object(profile, "input_identity", return_value=identity), \
                    mock.patch.object(profile, "run_attempt", side_effect=completed):
                result = profile.measure_attempt([], root / "attempt", 5, repository=root,
                                                 initial_identity=identity)
            self.assertEqual(result["inputs_before_sha256"], result["inputs_after_sha256"])
            self.assertEqual(result["measurement_status"], "passed")
            self.assertEqual(result["status"], "incomplete")
            self.assertEqual(result["cleanup"], {"status": "unconfirmed", "delegated": True})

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
