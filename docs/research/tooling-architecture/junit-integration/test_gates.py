"""Exercise candidate shell sessions with a real, disposable offline Go build."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from bench import DEV, REPORT, host, owner
from reports import ROOT, cpu2

sys.path.insert(0, str(ROOT / "tests/integration"))
from test_ctest_junit_provisioning import create_checkout


def script(path, body):
    path.write_text("#!/bin/sh\nset -eu\n" + body + "\n")
    path.chmod(0o755)


class Gates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix="forge gates ")
        cls.addClassCleanup(temp.cleanup)
        work = Path(temp.name).resolve()
        cls.repo = work / "source tree"
        create_checkout(cls.repo)
        for name in ("tools/test-forge.sh", "tests/integration/lift-inventory.json"):
            shutil.copy2(ROOT / name, cls.repo / name)
        for prefix in ("hosted-third", "hosted"):
            list(cpu2(prefix, work))
        cls.good = work / DEV / REPORT
        cls.failed = work / "hosted-dev" / REPORT
        cls.build = cls.repo / "build root"
        cls.reader = cls.build / "tools/bin/ctest-junit"
        cls.trace = work / "calls"
        cls.outcomes = work / "stages"
        cls.timing = work / "timing"
        cls.fixture = work / "input.xml"
        stubs = work / "test tools"
        stubs.mkdir()
        cls.env = dict(os.environ, BUILD_ROOT=cls.build.name, GITHUB_ACTIONS="false",
                       PATH=str(stubs) + os.pathsep + os.environ["PATH"], TRACE=str(cls.trace),
                       GITHUB_OUTPUT=str(cls.outcomes), GITHUB_STEP_SUMMARY="", CTEST_PARALLEL_LEVEL="2",
                       FORGE_CI_TIMING_FILE=str(cls.timing), FORGE_TEST_RUN_ID="portable",
                       INPUT=str(cls.fixture), FORGE_RELEASE_PROVISION="success", FORGE_XCODE_PROVISION="success")
        for variable in ("FORGE_CTEST_JUNIT_RECEIPT", "FORGE_CTEST_JUNIT_EXECUTABLE"):
            cls.env.pop(variable, None)
        receipt = subprocess.check_output(["make", "--no-print-directory", "tools-ctest-junit"],
                                          cwd=cls.repo, env=cls.env, text=True).strip()
        cls.pair = dict(FORGE_CTEST_JUNIT_RECEIPT=receipt, FORGE_CTEST_JUNIT_EXECUTABLE=str(cls.reader))
        script(stubs / "uname", "echo 'Darwin arm64'")
        script(stubs / "git", 'test "$1" = status')
        script(stubs / "cmake", ":")
        script(stubs / "docker", 'echo references >> "$TRACE"; exit 1')
        script(stubs / "python3", '''echo "python $*" >> "$TRACE"
case "$*" in
    *coverage_report.py*) exit 1 ;;
    *native_oracles.py*) test "$*" = "-B tools/native_oracles.py --suite release --ctest-regex" || exit 91 ;;
esac
exec ''' + shlex.quote(sys.executable) + ' "$@"')
        script(stubs / "make", '''echo "make $*" >> "$TRACE"
case "$1" in
    --no-print-directory) exec ''' + shlex.quote(shutil.which("make")) + ''' "$@" ;;
    format-check|lint) exit 0 ;;
esac
case "$2" in
    PRESET=xcode) exit 0 ;;
    PRESET=*) target="$BUILD_ROOT/${2#PRESET=}/required-tests.xml" ;;
esac
test ! -e "$target" || exit 43
test "${FAIL_BUILD:-}" != yes || exit 42
exec ctest "$target"''')
        script(stubs / "ctest", '''echo "ctest $*" >> "$TRACE"
test "$1" != --test-dir || exit 0
if test "${OMIT:-}" != yes; then cp "$INPUT" "$1"; fi
test "${FAIL_TEST:-}" != yes || exit 41''')
        for config in ("Debug", "Release"):
            binary = cls.build / "xcode" / config / "forge"
            binary.parent.mkdir(parents=True)
            binary.touch(mode=0o755)

    def launch(self, mode, *, data=None, pair=True, stderr=subprocess.PIPE, **env):
        self.fixture.write_bytes(self.good.read_bytes() if data is None else data)
        for path in (self.trace, self.outcomes, self.timing):
            path.write_text("")
        result = subprocess.run([self.repo / "tools/test-forge.sh", "--" + mode], cwd=self.repo.parent,
                                env=self.env | (self.pair if pair else {}) | env, timeout=120,
                                stdout=subprocess.PIPE, stderr=stderr)
        self.calls = self.trace.read_text().splitlines()
        self.runs = [line for line in self.calls if "provision_ctest_junit.py run " in line]
        self.builds = self.calls.count("make --no-print-directory tools-ctest-junit")
        self.assertFalse(any("provision_ctest_junit.py verify" in c for c in self.calls))
        self.assertEqual([c for c in self.calls if "native_oracles.py" in c],
                         ["python -B tools/native_oracles.py --suite release --ctest-regex"]
                         if mode == "native-presets" else [])
        self.assertEqual(result.stdout, b"")
        return result

    def check_stage(self, role, status, data):
        folder = self.build / role
        report = folder / REPORT
        self.assertEqual(report.read_bytes() if report.exists() else None, data)
        release = role == "release"
        stage = role if release else role + "_oracles"
        timing = self.timing if release else folder / "stages.tsv"
        lines = [row.split("\t")[2] for row in timing.read_text().splitlines() if row.startswith(stage + "\t")]
        self.assertEqual(lines, [str(status)])
        stages = self.outcomes.read_text().splitlines()
        self.assertIn(stage + ("=failure" if status else "=success"), stages)
        if release:
            self.assertEqual(stages[1:], ["xcode_debug=success", "xcode_release_build=success",
                                          "xcode_release_ctest=success", "layout=success"])

    def test_sessions(self):
        for mode, supplied, builds, reads in (("native", False, 1, 2), ("all", False, 1, 2),
                                             ("all", True, 0, 2), ("native-dev", True, 0, 1),
                                             ("native-sanitize", True, 0, 1), ("native-presets", True, 0, 1)):
            with self.subTest(mode=mode, supplied=supplied):
                result = self.launch(mode, pair=supplied, GITHUB_ACTIONS=str(supplied).lower(),
                                     FORGE_MACOS_TOOLCHAIN="matched")
                self.assertEqual(result.returncode, int(mode == "all"), result.stderr)
                self.assertEqual((self.builds, len(self.runs)), (builds, reads))
                if supplied:
                    for line in self.runs:
                        self.assertIn("--receipt " + self.pair["FORGE_CTEST_JUNIT_RECEIPT"] +
                                      " --executable " + str(self.reader) + " -- --policy --root " + str(self.repo), line)
                self.assertEqual(len({line.split(" -- --policy")[0] for line in self.runs}), 1)
                if mode == "all":
                    self.assertIn("references", self.calls)
                    self.assertIn(" --local-jobs success failure skipped", self.calls[-1])
                else:
                    self.assertEqual(result.stderr, b"")
                for line in self.calls:
                    if line.startswith(("make test PRESET=dev", "make test PRESET=sanitize")):
                        self.assertIn("--test-output-size-passed 1048576 --test-output-size-failed 1048576", line)
                        self.assertIn("--timeout 900", line)
                        self.assertNotIn(" -R ", line)
                for role in (("dev", "sanitize") if reads == 2 else
                             ("release" if mode == "native-presets" else mode[7:],)):
                    self.check_stage(role, 0, self.fixture.read_bytes())

    def test_earlier_failure(self):
        for mode, role in (("native-dev", "dev"), ("native-sanitize", "sanitize"), ("native-presets", "release")):
            for variable, code in (("FAIL_BUILD", 42), ("FAIL_TEST", 41)):
                report = self.build / role / REPORT
                report.parent.mkdir(exist_ok=True)
                report.write_bytes(b"obsolete")
                result = self.launch(mode, pair=False, **{variable: "yes"})
                self.assertEqual(result.returncode, 1 if role == "release" else code)
                self.assertEqual((self.builds, self.runs), (0, []))
                data = self.fixture.read_bytes() if code == 41 else None
                if role == "release":
                    self.check_stage(role, code, data)
                else:
                    self.assertEqual(report.read_bytes() if report.exists() else None, data)
                    self.assertEqual(self.outcomes.read_text(), ("debug" if role == "dev" else role) + "=failure\n")
                    self.assertEqual((report.parent / "stages.tsv").read_text().splitlines()[-1].split("\t")[-1], str(code))
        self.assertEqual(self.launch("native", pair=False, CTEST_PARALLEL_LEVEL="01").returncode, 2)
        self.assertEqual(self.calls, [])

    def test_unavailable(self):
        for mode in ("native-dev", "native-presets"):
            role = "release" if mode == "native-presets" else "dev"
            for values in ({"GITHUB_ACTIONS": "true"}, {"FORGE_CTEST_JUNIT_RECEIPT": ""},
                           {"FORGE_CTEST_JUNIT_EXECUTABLE": str(self.reader)},
                           dict(self.pair, FORGE_CTEST_JUNIT_RECEIPT="relative")):
                result = self.launch(mode, pair=False, **values)
                self.assertEqual(result.returncode, 1)
                self.assertIn(b"expected absolute", result.stderr)
                self.assertEqual((self.builds, self.runs), (0, []))
                self.check_stage(role, 1, self.fixture.read_bytes())
        for mode in ("native", "native-presets"):
            result = self.launch(mode, pair=False, FORGE_CTEST_JUNIT_GO="/missing/go")
            self.assertIn(b"tools-ctest-junit [", result.stderr)
            self.assertEqual((self.builds, self.runs), (1, []))
            self.check_stage("release" if mode == "native-presets" else "dev", 2, self.fixture.read_bytes())
            self.assertEqual(result.returncode, 1 if mode == "native-presets" else 2)
        result = self.launch("native", pair=False, FORGE_CTEST_JUNIT_GO="/missing/go", FAIL_TEST="yes")
        self.assertEqual(result.returncode, 41)
        self.assertEqual(self.outcomes.read_text().splitlines()[-1], "debug=failure")

    def test_invalid_sessions(self):
        receipt = Path(self.pair["FORGE_CTEST_JUNIT_RECEIPT"])
        selection = self.repo / "tools/ctest-junit/selections.json"
        source = self.repo / "tools/ctest-junit/main.go"
        for path, replacement, code in (
                (receipt, None, "missing_receipt"), (receipt, b"{}", "invalid_receipt"),
                (self.reader, None, "stale_executable"), (self.reader, b"changed", "stale_executable"),
                (selection, selection.read_bytes() + b" ", "selection_drift"),
                (source, source.read_bytes() + b"\n", "stale_inputs")):
            with self.subTest(path=path, code=code):
                original, mode = path.read_bytes(), path.stat().st_mode
                try:
                    if replacement is None:
                        path.unlink()
                    else:
                        path.write_bytes(replacement)
                    result = self.launch("native-dev")
                    self.assertIn(f"tools-ctest-junit [{code}]".encode(), result.stderr)
                    self.assertEqual((result.returncode, self.builds, len(self.runs)), (1, 0, 1))
                    self.check_stage("dev", 1, self.fixture.read_bytes())
                finally:
                    path.write_bytes(original)
                    path.chmod(mode)
        other = self.repo.parent / "other checkout"
        create_checkout(other)
        shutil.copy2(self.repo / "tools/test-forge.sh", other / "tools")
        with patch.object(self, "repo", other):
            result = self.launch("native-presets", BUILD_ROOT=str(self.build))
            self.assertIn(b"[incompatible_session]", result.stderr)
            self.assertEqual((result.returncode, self.builds, len(self.runs)), (1, 0, 1))
            self.check_stage("release", 1, self.fixture.read_bytes())

    def test_reports(self):
        for mode, role in (("native-dev", "dev"), ("native-presets", "release")):
            for mutation, code, message in (
                    ("missing", 1, "guest_process"), ("duplicate", 1, "guest_process"),
                    ("failure", 1, "guest_process"), ("skipped", 1, "guest_process"),
                    ("system-out", 1, "truncated CTest system-out"), ("system-err", 1, "truncated CTest system-err"),
                    ("anonymous", 1, "missing_name"), ("absent", 3, "read_report"),
                    ("broken", 4, "malformed_xml"), ("encoding", 4, "unsupported_encoding")):
                with self.subTest(mode=mode, mutation=mutation):
                    suite = ET.parse(self.good).getroot()
                    case = suite.find(".//testcase[@name='guest_process']")
                    parent = next(node for node in suite.iter() if case in node)
                    if mutation == "missing":
                        parent.remove(case)
                    elif mutation == "duplicate":
                        parent.append(deepcopy(case))
                    elif mutation in ("failure", "skipped"):
                        ET.SubElement(case, mutation)
                    elif mutation.startswith("system-"):
                        stream = case.find(mutation)
                        if stream is None:
                            stream = ET.SubElement(case, mutation)
                        stream.text = "[This part of the test output was removed since it exceeds the threshold of 42 bytes.]"
                    elif mutation == "anonymous":
                        del case.attrib["name"]
                    data = {"broken": b"<testsuite>", "encoding": b'<?xml version="1.0" encoding="latin1"?><s/>'}.get(
                        mutation, ET.tostring(suite))
                    result = self.launch(mode, data=data, OMIT="yes" if mutation == "absent" else "no")
                    self.assertEqual(result.returncode, 1 if role == "release" else code, result.stderr)
                    self.assertEqual((self.builds, len(self.runs)), (0, 1))
                    self.assertIn(message.encode(), result.stderr)
                    if mutation == "anonymous" or code > 1:
                        self.assertEqual(json.loads(result.stderr.splitlines()[0])["code"], message)
                    self.check_stage(role, code, None if mutation == "absent" else data)
        inventory = self.repo / "tests/integration/lift-inventory.json"
        original = inventory.read_bytes()
        self.addCleanup(inventory.write_bytes, original)
        inventory.write_bytes(b"{}")
        result = self.launch("native-sanitize")
        self.assertEqual(result.returncode, 3)
        self.assertEqual(json.loads(result.stderr)["code"], "lift_inventory")
        self.check_stage("sanitize", 3, self.fixture.read_bytes())

    def test_preset_steps_after_reader_failure(self):
        import yaml

        action = ROOT / ".github/actions/presets-quality/action.yml"
        steps = {step.get("id"): step for step in yaml.safe_load(action.read_text())["runs"]["steps"]}
        runner = self.repo.parent / "runner"
        runner.mkdir()
        sandbox = runner / "sandbox-exec"
        script(sandbox, 'test "$1" = -p; shift 2; exec "$@"')
        env = dict(self.env, GITHUB_ACTIONS="true", RUNNER_TEMP=str(runner), FORGE_PRESET_CCACHE="",
                   FORGE_CTEST_JUNIT_RECEIPT="", FORGE_CTEST_JUNIT_EXECUTABLE="")
        for pair, data, diagnostic in (({}, self.good.read_bytes(), b"expected absolute"),
                                       (self.pair, b"<broken>", b"malformed_xml")):
            self.fixture.write_bytes(data)
            self.trace.write_text("")
            self.outcomes.write_text("")
            for name in ("verify", "lint"):
                # Execute the actual step bodies, replacing only Darwin's sandbox command.
                body = steps[name]["run"].replace("/usr/bin/sandbox-exec", shlex.quote(str(sandbox)))
                result = subprocess.run(["bash", "-eo", "pipefail", "-c", body], cwd=self.repo,
                                        env=env | pair, capture_output=True)
                self.assertEqual(result.returncode, int(name == "verify"), result.stderr)
                if name == "verify":
                    self.assertIn(diagnostic, result.stderr)
            self.assertIn("make lint", self.trace.read_text().splitlines())
            self.assertEqual(self.outcomes.read_text().splitlines(), [
                "release=failure", "xcode_debug=success", "xcode_release_build=success",
                "xcode_release_ctest=success", "layout=success"])
            self.assertEqual((self.build / "release" / REPORT).read_bytes(), data)

    def test_reader_usage(self):
        result = subprocess.run(["./tools/build-ctest-junit.sh", "run", "--receipt",
                                 self.pair["FORGE_CTEST_JUNIT_RECEIPT"], "--executable", self.reader,
                                 "--", "--policy"], cwd=self.repo, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stderr)["code"], "usage")

    @unittest.skipUnless(Path("/dev/full").exists(), "requires a failing output device")
    def test_output_failure(self):
        for mode, role in (("native-dev", "dev"), ("native-presets", "release")):
            with open("/dev/full", "wb") as full:
                result = self.launch(mode, data=b"<testsuite/>", stderr=full)
            self.assertEqual(result.returncode, 1 if role == "release" else 5)
            self.assertEqual(len(self.runs), 1)
            self.check_stage(role, 5, b"<testsuite/>")

    def test_independent_producer(self):
        result = self.launch("native-dev", data=self.failed.read_bytes())
        self.assertEqual((result.returncode, result.stderr), (0, b""))
        with self.assertRaisesRegex(ValueError, "Missing, skipped, failed"):
            host.native_tests(self.failed.parent)
        folder = self.repo.parent / "producer"
        folder.mkdir()
        shutil.copy2(self.good.parent / "inventory.json", folder)
        shutil.copy2(self.good, folder)
        host.native_tests(folder)
        for mutation in ("missing", "duplicate", "failure", "skipped", "unexpected"):
            tree = ET.parse(self.good)
            case = next(c for c in tree.iter("testcase") if c.get("name") not in owner.REQUIRED)
            parent = next(node for node in tree.iter() if case in node)
            if mutation == "missing":
                parent.remove(case)
            elif mutation == "duplicate":
                parent.append(deepcopy(case))
            elif mutation == "unexpected":
                ET.SubElement(parent, "testcase", name="unexpected", status="run")
            else:
                ET.SubElement(case, mutation)
            tree.write(folder / REPORT)
            result = self.launch("native-dev", data=(folder / REPORT).read_bytes())
            self.assertEqual((result.returncode, result.stderr), (0, b""))
            with self.assertRaisesRegex(ValueError, "Missing, skipped, failed"):
                host.native_tests(folder)


class Workflow(unittest.TestCase):
    def test_job_scope_and_outcomes(self):
        import yaml

        actions = ROOT / ".github/actions"
        workflows = ROOT / ".github/workflows"
        consumers = ("native-test", "presets-quality")
        for path in workflows.glob("*.yml"):
            jobs = yaml.safe_load(path.read_text())["jobs"]
            calls = []
            for job in jobs.values():
                for step in job.get("steps", []):
                    action = step.get("uses", "")
                    self.assertNotIn("ctest-junit-provision", action)
                    if action in ["./.github/actions/" + name for name in consumers]:
                        self.assertEqual(step["with"]["provision-ctest-junit"], "true")
                        calls.append(step["with"].get("preset", "presets"))
            self.assertCountEqual(calls, {"ci.yml": ["dev", "sanitize", "presets"],
                                         "bench-native.yml": ["presets", "${{ matrix.role }}"]}.get(path.name, []))
        for name in consumers:
            steps = yaml.safe_load((actions / name / "action.yml").read_text())["runs"]["steps"]
            by_id = {step.get("id"): step for step in steps}
            reader, verify = by_id["reader"], by_id["verify"]
            self.assertEqual([step for step in steps if "ctest-junit-provision" in step.get("uses", "")], [reader])
            self.assertLess(steps.index(reader), steps.index(verify))
            self.assertTrue(reader["continue-on-error"])
            self.assertFalse(verify.get("continue-on-error"))
            for field in ("receipt", "executable"):
                self.assertEqual(verify["env"]["FORGE_CTEST_JUNIT_" + field.upper()],
                                 "${{ steps.reader.outcome == 'success' && steps.reader.outputs." + field + " || '' }}")
            self.assertIn("/usr/bin/sandbox-exec", verify["run"])
            self.assertIn("./tools/test-forge.sh", verify["run"])
            if name == "presets-quality":
                self.assertIn("steps.setup.outputs.release == 'success'", reader["if"])
                self.assertEqual(by_id["lint"]["if"], "${{ !cancelled() && steps.setup.outcome == 'success' "
                                 "&& steps.setup.outputs.lint == 'success' }}")
                self.assertIn("make lint", by_id["lint"]["run"])
                self.assertIn("!cancelled()", verify["if"])
            else:
                record, = [step for step in steps if "host_evidence.py record" in step.get("run", "")]
                self.assertLess(steps.index(verify), steps.index(record))
                self.assertNotIn("if", record)
                self.assertNotIn("if", by_id["package"])
                self.assertIn("ctest-junit-receipt.json", by_id["timing"]["with"]["path"])
                self.assertIn("steps.verify.outcome == 'failure'", next(
                    step["if"] for step in steps if "--show-only=json-v1" in step.get("run", "")))


if __name__ == "__main__":
    unittest.main()
