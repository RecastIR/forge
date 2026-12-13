"""Selection, interrupted owner and admission controls. All products are disposable."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
import venv
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import native_oracles as native
import process_execution as owner
import process_inventory as policy
from process_evidence_fixtures import configured, add_stream


def suite(preset="dev"):
    names = native.RELEASE_REQUIRED if preset == "release" else native.NATIVE_TESTS
    return [configured(name, preset) for name in names]


def results(preset="dev"):
    cases = []
    for name in policy.GROUPS:
        if preset == "release" and name == "guest_process_managed":
            continue
        case = ElementTree.Element("testcase", name=name, status="run")
        add_stream(case, preset)
        cases.append(case)
    return cases


class Admission(unittest.TestCase):
    def test_suites(self):
        for preset in ("dev", "sanitize", "release"):
            tests = suite(preset)
            release = preset == "release"
            self.assertEqual(len(tests), 7 if release else 89)
            commands = native.configured_commands(tests, preset)
            cases = results(preset)
            seconds, _ = policy.results(cases, release=release, commands=commands, run="synthetic", preset=preset)
            self.assertEqual(set(seconds), set(commands))
            self.assertEqual(len(seconds), 1 if release else 2)
        self.assertEqual(sum(m["occurrences"] for group in policy.inventory().values() for m in group.values()), 630)

    def test_scheduling_and_command(self):
        for name in policy.GROUPS:
            for field in ("DEPENDS", "RESOURCE_LOCK", "FIXTURES_REQUIRED", "TIMEOUT", "SKIP_RETURN_CODE",
                          "WORKING_DIRECTORY", *range(18)):
                with self.subTest(name=name, field=field):
                    tests = suite()
                    row = next(t for t in tests if t["name"] == name)
                    if isinstance(field, int):
                        row["command"][field] += "wrong"
                    else:
                        next(p for p in row["properties"] if p["name"] == field)["value"] = 120
                    with self.assertRaises(ValueError):
                        native.configured_commands(tests, "dev")

    def test_duplicate_or_unexpected_owner(self):
        for name in ("guest_process", "unexpected"):
            tests = suite()
            extra = configured("guest_process")
            extra["name"] = name
            with self.assertRaises(ValueError):
                policy.validate_configuration(tests + [extra], "dev")
        with self.assertRaises(ValueError):
            native.configured_commands(suite("dev"), "sanitize")

    def test_budgets(self):
        policy.check_budget({"process": 95, "managed": 65})
        with self.assertRaisesRegex(ValueError, "cumulative"):
            policy.check_budget({"process": 95, "managed": 65.1})
        for i, limit in enumerate((95, 65)):
            for value in ("nan", "inf", "-1", "0", str(limit + 0.01), None):
                cases = results()
                if value is None:
                    del cases[i].attrib["time"]
                else:
                    cases[i].set("time", value)
                with self.assertRaises(ValueError):
                    policy.results(cases)

    def test_unsuccessful_sibling(self):
        for i in (0, 1):
            for tag in ("failure", "error", "skipped", "notrun", "missing", "duplicate", "unexpected"):
                cases = results()
                if tag == "missing":
                    del cases[i]
                elif tag == "duplicate":
                    cases.append(cases[i])
                elif tag == "unexpected":
                    cases.append(ElementTree.Element("testcase", name="guest_process_extra"))
                elif tag == "notrun":
                    cases[i].set("status", tag)
                else:
                    ElementTree.SubElement(cases[i], tag)
                with self.assertRaises(ValueError):
                    policy.results(cases)

    def test_terminal_inventory(self):
        commands = native.configured_commands(suite(), "dev")
        for i in (0, 1):
            for fault in ("selection", "missing", "duplicate", "reordered", "counts", "digest", "partial",
                          "terminal", "run", "command", "preset", "artifact", "interval"):
                with self.subTest(i=i, fault=fault):
                    cases = results()
                    stream = cases[i].find("system-out")
                    rows = [json.loads(line[len(policy.PREFIX):]) for line in stream.text.splitlines()]
                    if fault == "selection":
                        rows[0][2][0] = "wrong_method"
                    elif fault == "missing":
                        rows.pop(1)
                    elif fault == "duplicate":
                        rows.insert(1, rows[1])
                    elif fault == "reordered":
                        rows[1], rows[2] = rows[2], rows[1]
                    elif fault == "counts":
                        rows[1][2]["occurrences"] += 1
                    elif fault == "digest":
                        rows[1][2]["sha256"] = "1" * 64
                    elif fault == "terminal":
                        rows.pop()
                    elif fault == "interval":
                        rows[-1][3]["start_ns"] = 1 if i else 2_500_000_000
                    elif fault != "partial":
                        rows[-1][3][fault] = "wrong"
                    stream.text = "".join(policy.PREFIX + json.dumps(row) + "\n" for row in rows)
                    if fault == "partial":
                        stream.text = stream.text[:-1]
                    with self.assertRaises(ValueError):
                        policy.results(cases, commands=commands, run="synthetic", preset="dev")

    def test_truncated_stream(self):
        for case in results():
            for key in ("system-out", "system-err"):
                node = case.find(key)
                if node is None:
                    node = ElementTree.SubElement(case, key)
                node.text = "[This part of the test output was removed since it exceeds the threshold of 1048576 bytes]"
                with self.assertRaises(ValueError):
                    native.oracle_streams([case], key)

    def test_required_order_and_negative_status(self):
        calls = [["guest", "process.exe", None, 30, 2, 0], ["inspect", "forge", "stack.exe", 10, 0, 1]]
        expected = policy.method_summary([], [], calls, [])
        self.assertNotEqual(expected, policy.method_summary([], [], calls[::-1], []))
        calls[1][-1] = 0
        self.assertNotEqual(expected, policy.method_summary([], [], calls, []))


def invocation_inventory():
    summary = policy.method_summary([], [], [], [])
    return {"process": {"test_ordinary": summary}, "managed": {"test_managed": summary}}


def invocation_fixture():
    group = sys.argv[1].split("=", 1)[1]
    build = Path(sys.argv[2]).parent

    class Example(unittest.TestCase):
        def test_ordinary(self):
            artifact = build / f"{group}.txt"
            artifact.write_text(group)
            self.observer.publication(artifact)

        test_managed = test_ordinary

    print("invocation " + json.dumps([sys.executable, sys.orig_argv, sys.argv]), flush=True)
    with mock.patch.object(policy, "inventory", invocation_inventory):
        return owner.execute(Example, group, build)


class CommandInvocation(unittest.TestCase):
    def configure(self, root, preset, interpreter):
        build = root / "build"
        (build / "tests").mkdir(parents=True)
        (build / "CMakeCache.txt").write_text(f"FORGE_PRESET:STRING={preset}\n")
        generator = root / "tests/fixtures/generate.py"
        generator.parent.mkdir(parents=True)
        generator.write_text("# Disposable CTest fixture setup.\n")
        script = root / "tests/integration/test_process.py"
        script.parent.mkdir()
        script.write_text(
            "import sys\n"
            f"sys.path.insert(0, {str(Path(__file__).resolve().parent)!r})\n"
            "from test_process_inventory import invocation_fixture\n"
            "sys.exit(invocation_fixture())\n"
        )

        def relocate(word):
            if word.startswith(("/build/", "/tests/", "/llvm/")):
                return str(root / word[1:])
            return str(interpreter) if word == "python" else word

        names = ["fixtures", "native_executable", "guest_process"]
        if preset != "release":
            names.extend(("native", "guest_process_managed"))
        lines = []
        for name in names:
            row = configured(name, preset)
            command = list(map(relocate, row["command"]))
            command[0] = str(interpreter)
            argv = " ".join(json.dumps(word, ensure_ascii=False) for word in command)
            lines.append(f"add_test({name} {argv})")
            for prop in row.get("properties", []):
                value = prop["value"]
                if isinstance(value, list):
                    value = ";".join(value)
                encoded = json.dumps(relocate(str(value)), ensure_ascii=False)
                lines.append(f"set_tests_properties({name} PROPERTIES {prop['name']} {encoded})")
        (build / "CTestTestfile.cmake").write_text("\n".join(lines) + "\n")
        return build

    def test_ctest_producer_and_consumer(self):
        with tempfile.TemporaryDirectory(prefix="forge command ") as directory:
            root = Path(directory).resolve()
            environment = root / "python environment π"
            venv.EnvBuilder(with_pip=False, symlinks=True).create(environment)
            for preset, python in (("dev", environment / "bin/python"),
                                   ("sanitize", sys.executable),
                                   ("release", environment / "bin/python")):
                with self.subTest(preset=preset, interpreter=python):
                    build = self.configure(root / preset, preset, python)
                    config = "Release" if preset == "release" else "Debug"
                    run = f"ctest-invocation-{preset}"
                    ctest = ["ctest", "--test-dir", build, "-C", config, "-R", "^guest_process(_managed)?$"]
                    # Get the entire configured inventory before applying the execution filter.
                    inventory = subprocess.check_output([*ctest[:-2], "--show-only=json-v1"], timeout=20)
                    commands = policy.validate_configuration(json.loads(inventory)["tests"], preset)
                    report = build / "process.xml"
                    result = subprocess.run(
                        [*ctest, "--output-junit", report, "--output-on-failure",
                         "--test-output-size-passed", "1048576", "--test-output-size-failed", "1048576"], timeout=25,
                        env=os.environ | {"FORGE_TEST_RUN_ID": run, "FORGE_MEMORY_EVENT_CONFIGURATION": preset,
                                          "FORGE_MEMORY_EVENT_EVIDENCE": str(build / "managed.txt")},
                        capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    cases = ElementTree.parse(report).findall(".//testcase")
                    with mock.patch.object(policy, "inventory", invocation_inventory):
                        _, receipts = policy.results(cases, release=preset == "release", commands=commands,
                                                     run=run, preset=preset)
                        for case in cases:
                            if case.get("name") not in policy.GROUPS:
                                continue
                            group = policy.GROUPS[case.get("name")]
                            command = commands[group]
                            line, = [line for line in case.findtext("system-out").splitlines()
                                     if line.startswith("invocation ")]
                            executable, original, argv = json.loads(line.removeprefix("invocation "))
                            self.assertEqual(executable, command[0])
                            self.assertEqual(original[1:], command[1:])
                            self.assertEqual(argv, command[2:])
                            self.assertEqual(receipts[group]["artifact"],
                                             hashlib.sha256((build / f"{group}.txt").read_bytes()).hexdigest())
                            self.reject_changed_command(case, group, command, run, preset)

    def reject_changed_command(self, case, group, command, run, preset):
        for index in range(len(command)):
            with self.subTest(changed_token=index), self.assertRaisesRegex(ValueError, "wrong process producer"):
                changed = command.copy()
                changed[index] += ".wrong"
                policy.validate_output(case, group, command=changed, run=run, preset=preset)
        reordered = [*command[:6], command[7], command[6], *command[8:]]
        for changed in (command[:-1], [*command, "extra"], reordered):
            with self.assertRaisesRegex(ValueError, "wrong process producer"):
                policy.validate_output(case, group, command=changed, run=run, preset=preset)
        for wrong_run, wrong_preset in (("wrong-run", preset), (run, "wrong-preset")):
            with self.assertRaisesRegex(ValueError, "wrong process producer"):
                policy.validate_output(case, group, command=command, run=wrong_run, preset=wrong_preset)

    def test_registration_probe(self):
        probe = Path(__file__).with_name("probe_process_interpreter.py")
        expected = b"sys.executable=" + sys.executable.encode("utf-8")
        self.assertEqual(subprocess.check_output([sys.executable, "-B", probe], timeout=10), expected)
        changed = subprocess.run([sys.executable, "-B", probe, "extra"], timeout=10, capture_output=True)
        self.assertNotEqual(changed.returncode, 0)
        self.assertIn(b"different Python command", changed.stderr)

    @contextlib.contextmanager
    def framework_launcher(self, arguments):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            version = f"{sys.version_info.major}.{sys.version_info.minor}"
            framework = root / "Python.framework/Versions" / version
            base = framework / "bin" / f"python{version}"
            app = framework / "Resources/Python.app/Contents/MacOS/Python"
            for path in (base, app):
                path.parent.mkdir(parents=True)
                path.touch()
            launcher = root / "python"
            launcher.symlink_to(base)
            with (mock.patch.object(sys, "platform", "darwin"),
                  mock.patch.object(sys, "executable", str(launcher)),
                  mock.patch.object(sys, "_base_executable", str(base)),
                  mock.patch.object(sys, "orig_argv", [str(app), *arguments]),
                  mock.patch.dict(os.environ, {"PYTHONEXECUTABLE": ""})):
                yield launcher, base, app

    def test_framework_alias_receipt(self):
        name = "guest_process"
        command = configured(name, "sanitize")["command"]
        with self.framework_launcher(command[1:]) as (launcher, base, _):
            self.assertTrue(launcher.samefile(base))
            command[0] = str(base)
            case = ElementTree.Element("testcase", name=name)
            add_stream(case, "sanitize")
            stream = case.find("system-out")
            lines = stream.text.splitlines()
            terminal = json.loads(lines[-1].removeprefix(policy.PREFIX))
            terminal[3]["command"] = owner.command_digest()
            lines[-1] = policy.PREFIX + json.dumps(terminal)
            stream.text = "\n".join(lines) + "\n"

            visible = [str(launcher), *command[1:]]
            policy.validate_output(case, "process", command=visible, run="synthetic", preset="sanitize")
            with self.assertRaisesRegex(ValueError, "wrong process producer"):
                policy.validate_output(case, "process", command=command, run="synthetic", preset="sanitize")

    def test_framework_launcher_checks(self):
        arguments = ["-B", "/repo/test_process.py", "--group=process"]
        with self.framework_launcher(arguments) as (launcher, _, app):
            self.assertEqual(owner.command_digest(), policy.digest([str(launcher), *arguments]))
            with (mock.patch.object(sys, "orig_argv", [str(app) + ".other", *arguments]),
                  self.assertRaisesRegex(ValueError, "unexpected process Python launcher")):
                owner.command_digest()
            with (mock.patch.object(sys, "_base_executable", str(app)),
                  self.assertRaisesRegex(ValueError, "unexpected process Python launcher")):
                owner.command_digest()
            with (mock.patch.dict(os.environ, {"PYTHONEXECUTABLE": str(launcher)}),
                  self.assertRaisesRegex(ValueError, "unexpected process Python launcher")):
                owner.command_digest()


class Interrupted(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.build = Path(directory.name)
        self.path = self.build / "process-progress" / policy.digest("first") / "process/progress.jsonl"
        self.command = [sys.executable, "-B", str(Path(__file__).resolve()), "--control", str(self.build)]

    def test_timeout_keeps_actual_prefix_and_blocks_sibling(self):
        lines = []
        for name, mode, timeout in (("interrupted", "hold", 1), ("sibling", "next", 10)):
            argv = " ".join(json.dumps(word, ensure_ascii=False) for word in [*self.command, mode])
            lines += [f"add_test({name} {argv})",
                      f"set_tests_properties({name} PROPERTIES RESOURCE_LOCK guest_process TIMEOUT {timeout})"]
        (self.build / "CTestTestfile.cmake").write_text("\n".join(lines) + "\n")
        result = subprocess.run(["ctest", "--test-dir", self.build, "-j2", "-V", "--output-junit", "control.xml"],
                                timeout=20, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Timeout", result.stdout)
        self.assertIn("unsettled build rejected", result.stdout)
        self.assertNotIn(policy.PREFIX, result.stdout)
        self.assertIn("launch", result.stdout)
        self.assertTrue((self.build / "guest-process.active").is_file())
        self.assertEqual(owner.diagnose(self.path)["last_operation"]["observed"], None)

    @unittest.skipUnless(os.name == "posix", "requires POSIX process cancellation")
    def test_cancel_with_late_writer_and_truncated_tail(self):
        # The writer is independently owned by the test, so we can join it
        # even when the interrupted owner has gone away.
        with subprocess.Popen([*self.command, "hold"], stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
            try:
                deadline = time.monotonic() + 5
                while not (self.build / "ready").exists() and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertTrue((self.build / "ready").exists())
                writer = ("import sys; f = open(sys.argv[1], 'ab'); print('ready', flush=True); "
                          "sys.stdin.read(); f.write(b'process progress [4'); f.close()")
                with subprocess.Popen([sys.executable, "-B", "-c", writer, self.path],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE) as late:
                    self.assertEqual(late.stdout.readline(), b"ready\n")
                    process.terminate()
                    output, _ = process.communicate(timeout=5)
                    self.assertLess(process.returncode, 0)
                    self.assertNotIn(policy.PREFIX.encode(), output)
                    with self.assertRaises(FileExistsError), owner.claim(self.build, "managed", "new"):
                        self.fail("admitted while a writer could still affect diagnostics")
                    late.communicate(timeout=5)
                    self.assertEqual(late.returncode, 0)
            finally:
                if process.poll() is None:
                    process.kill()
        state = owner.diagnose(self.path)
        self.assertTrue(state["truncated_tail"])
        self.assertEqual(state["method"], "interrupted")
        self.assertEqual(state["cases"], [[1, {"mode": "baseline"}]])
        with self.assertRaises(FileExistsError), owner.claim(self.build, "managed", "another"):
            self.fail("admitted after cancellation")
        self.assertTrue((self.build / "guest-process.active").is_file())

    def test_fixed_progress_limit_and_no_repeat(self):
        with contextlib.redirect_stdout(io.StringIO()), owner.claim(self.build, "process", "first") as result:
            with self.assertRaises(ValueError):
                result.progress("oversized", "x" * owner.LIMIT)
        self.assertEqual(self.path.stat().st_size, 0)
        with self.assertRaises(FileExistsError), owner.claim(self.build, "process", "first"):
            self.fail("repeated a group")

    def test_unsettled_operation_prevents_further_calls(self):
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "quarantine"):
            with owner.claim(self.build, "process", "first") as result:
                result.begin("interrupted")
                error = subprocess.TimeoutExpired("opt", 30, output=b"actual\x00", stderr=b"partial")
                with mock.patch.object(subprocess, "run", side_effect=error) as child:
                    with result.commands():
                        with self.assertRaises(subprocess.TimeoutExpired):
                            subprocess.run(["opt"], timeout=30)
                        with self.assertRaises(RuntimeError):
                            subprocess.run(["opt"], timeout=30)
                    child.assert_called_once()
        self.assertEqual(owner.diagnose(self.path)["last_operation"]["observed"][2], "TimeoutExpired")
        self.assertEqual(self.path.with_name("operation-1.stdout").read_bytes(), b"actual\x00")
        self.assertEqual(self.path.with_name("operation-1.stderr").read_bytes(), b"partial")

    def test_actual_unittest_outcome_and_cleanup(self):
        class Example(unittest.TestCase):
            def test_case(self):
                self.addCleanup(self.observer.publication, self.cache)
                if self.mode == "skip":
                    self.skipTest("deliberate")
                if self.mode == "fail":
                    self.fail("deliberate")
                if self.mode == "changed":
                    self.observer.subtests.append({"extra": True})

        Example.cache = self.build / "CMakeCache.txt"
        Example.cache.write_text("FORGE_PRESET:STRING=dev\n")
        reviewed = {"process": {"test_case": policy.method_summary([], [], [], [])}}
        for mode in ("fail", "skip", "changed", "pass"):
            Example.mode = mode
            output = io.StringIO()
            with (mock.patch.object(policy, "inventory", return_value=reviewed),
                  mock.patch.dict(os.environ, {"FORGE_TEST_RUN_ID": mode}),
                  contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO())):
                if mode == "changed":
                    with self.assertRaises(ValueError):
                        owner.execute(Example, "process", self.build)
                else:
                    status = owner.execute(Example, "process", self.build)
                    self.assertEqual(status, int(mode != "pass"))
            self.assertEqual(policy.PREFIX + '["complete"' in output.getvalue(), mode == "pass")
            if mode == "pass":
                self.assertLess(output.getvalue().index("published"), output.getvalue().index("complete"))
            if mode == "changed":
                self.assertFalse((self.build / "guest-process.active").exists())


def control(build, mode):
    if mode == "next":
        try:
            with owner.claim(build, "managed", "first"):
                raise AssertionError("admitted after timeout")
        except FileExistsError:
            print("unsettled build rejected")
        return
    with owner.claim(build, "process", "first") as result:
        result.begin("interrupted")
        result.progress("enter", 1, {"mode": "baseline"})
        result.progress("launch", 1, "guest", "control.exe", None, 30, 1)
        (build / "ready").touch()
        time.sleep(25)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--control"]:
        control(Path(sys.argv[2]), sys.argv[3])
    else:
        unittest.main()
