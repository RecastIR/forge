"""Independent boundaries for the disposable projection and shell experiments."""
from copy import deepcopy
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from adapter import decode, invoke
from bench import BINARY, DEV, FAIL, REPORT, admission, owner, host, trial
from reports import ROOT, cpu2, read_json
import test_coverage


class Decoder(unittest.TestCase):
    @staticmethod
    def result(output=b"", exit_code=0, diagnostic=b""):
        return subprocess.CompletedProcess([], exit_code, output, diagnostic)

    def test_typed_projection(self):
        row = ["native", None, False, True, False]
        value = dict(cases=[row, row], behavior={"native": ""}, stderr={}, missing_oracles=["codegen"])
        valid = json.dumps(value).encode() + b"\n"
        self.assertEqual(decode(self.result(valid), "f"), value)
        for key, bad in (("cases", [["n", "run", 0, False, False]]), ("cases", [row, ["a", *row[1:]]]),
                         ("behavior", {"native": None}), ("stderr", []), ("extra", {}),
                         ("missing_oracles", ["native", "codegen"]), ("missing_oracles", ["cli", "cli"])):
            with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                decode(self.result(json.dumps({**value, key: bad}).encode() + b"\n"), "f")
        for raw in (b"\xff\n", b"{}\n", valid[:-1], valid + valid, valid[:20] + b"\n",
                    valid.replace(b'"native": ""', b'"native": "", "nati\\u0076e": ""')):
            with self.assertRaises(ValueError):
                decode(self.result(raw), "f")
        for code in (-15, 1, 2, 3, 4, 5, 6):
            with self.assertRaises(ValueError):
                decode(self.result(valid, code), "f")
        with self.assertRaises(ValueError):
            decode(self.result(valid, diagnostic=b"warning"), "f")

    def test_envelope(self):
        item = dict(schema_version=1, kind="xml", code="malformed_xml", byte_offset=0, path="f", message="invalid")
        with self.assertRaisesRegex(ValueError, "xml/malformed_xml exit 4"):
            decode(self.result(b"", 4, json.dumps(item).encode()), "f")
        for change in (dict(schema_version=True), dict(byte_offset=False), dict(path="wrong"),
                       dict(code="usage"), dict(kind="policy"), dict(extra=1)):
            with self.assertRaisesRegex(ValueError, "invalid diagnostic"):
                decode(self.result(b"", 4, json.dumps({**item, **change}).encode()), "f")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            decode(self.result(b"", 3, b'{"kind":"x","kind":"y"}'), "f")
        with self.assertRaises(ValueError):
            decode(self.result(b"", 5), "f")

    def test_process_failure(self):
        with self.assertRaisesRegex(ValueError, "unavailable"):
            invoke(ROOT / "no-such-tool", ROOT, "f")
        for error in (subprocess.TimeoutExpired("reader", 15, output=b"{}"), KeyboardInterrupt()):
            with patch("adapter.subprocess.run", side_effect=error) as run:
                with self.assertRaises(ValueError if isinstance(error, subprocess.TimeoutExpired) else KeyboardInterrupt):
                    invoke(BINARY, ROOT, "f")
                run.assert_called_once()


class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(dir=ROOT / "build")
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.receipt = Path(subprocess.check_output(
            ["make", "--no-print-directory", "tools-ctest-junit", "BUILD_ROOT=build"], cwd=ROOT, text=True).strip())
        for prefix in ("hosted", "hosted-second", "hosted-third"):
            list(cpu2(prefix, cls.work))

    def test_admission(self):
        for label in (DEV, "hosted-third-sanitize", "hosted-dev", FAIL):
            folder = self.work / label
            value = invoke(BINARY, ROOT, folder / REPORT)
            self.assertEqual(value, owner.junit_evidence(folder / REPORT))
            if label in (DEV, "hosted-third-sanitize"):
                host.native_tests(folder)
                self.assertEqual(admission(folder, lambda _: value), value)
            else:
                self.assertEqual(value["missing_oracles"], [] if label == "hosted-dev" else ["guest_process"])
                with self.assertRaises(ValueError):
                    host.native_tests(folder)
                with self.assertRaises(ValueError):
                    admission(folder, lambda _: value)

    def test_incomplete_admission(self):
        folder = self.work / DEV
        data = invoke(BINARY, ROOT, folder / REPORT)
        for change in ("empty", "missing", "extra", "failed", "duplicate-config", "lock"):
            altered = deepcopy(data)
            config = host.read(folder / "inventory.json")
            if change == "empty":
                altered["behavior"]["native"] = ""
            elif change == "missing":
                del altered["behavior"]["native"]
            elif change == "extra":
                altered["cases"].append(["zz", "run", False, False, False])
            elif change == "failed":
                altered["cases"][0][2] = True
            elif change == "duplicate-config":
                config["tests"].append(config["tests"][0])
            else:
                group = next(t for t in config["tests"] if t["name"] == "lift_general")
                group["properties"] = [p for p in group["properties"] if p["name"] != "RESOURCE_LOCK"]
            with patch.object(host, "read", return_value=config), self.assertRaises(ValueError):
                admission(folder, lambda _: altered)

    def test_independent_reread(self):
        source = self.work / DEV / REPORT
        folder = self.work / "reread"
        folder.mkdir()
        value = invoke(BINARY, ROOT, source)
        trial.write_json(folder / "behavior.json", value)
        for name in ("resources", "fixtures", "build-identity"):
            trial.write_json(folder / (name + ".json"), {})
        (folder / "ctest.log").write_text("control")
        (folder / "sanitizer.log").write_text("")
        (folder / REPORT).write_bytes((self.work / FAIL / REPORT).read_bytes())
        with patch.object(trial, "junit_evidence", lambda path: invoke(BINARY, ROOT, path)):
            self.assertIn("disagree", trial.read_trial(folder)["errors"][0])

    def test_filter_transport(self):
        names = [test["name"] for test in host.read(self.work / DEV / "inventory.json")["tests"]]
        fake = self.work / "configured names"
        fake.mkdir()
        (fake / "CTestTestfile.cmake").write_text("".join(
            f'add_test("{name}" "/bin/true")\n' for name in names + ["cli_late", "other_cli"]))
        for suite, required in (("release", owner.RELEASE_REQUIRED), ("native", owner.REQUIRED)):
            raw = subprocess.check_output([BINARY, "--policy", "--suite", suite, "--ctest-regex"])
            self.assertEqual(raw, ("^(" + "|".join(required) + ")$\n").encode())
            # Use Make's actual export and the wrapper's word splitting.
            exported = subprocess.check_output(["make", "-s", "-f", "Makefile", "-f", "-", "probe",
                                                'CTEST_ARGS=-R "' + raw.decode().rstrip("\n") + '$"'],
                                               input=b"probe:\n\t@printenv CTEST_ARGS\n", cwd=ROOT)
            args = shlex.split(exported.decode())
            self.assertEqual(args, ["-R", raw.decode().rstrip("\n")])
            out = subprocess.check_output(["ctest", "--test-dir", fake, "--show-only=json-v1", *args])
            self.assertCountEqual([t["name"] for t in read_json(out)["tests"]], required)

    def test_real_rejections(self):
        path = self.work / "broken report.xml"
        for raw, status, code in ((None, 3, "read_report"), (b"<testsuite>", 4, "malformed_xml"),
                                  (b"<testsuite><testcase/></testsuite>", 1, "missing_name")):
            if raw is not None:
                path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, f"/{code} exit {status}"):
                invoke(BINARY, ROOT, path)
        misuse = subprocess.run([BINARY, "--evidence"], capture_output=True, timeout=15)
        with self.assertRaisesRegex(ValueError, "invocation/usage exit 2"):
            decode(misuse, path)

    @unittest.skipUnless(Path("/dev/full").exists(), "needs a failing output device")
    def test_write_failure(self):
        path = self.work / DEV / REPORT
        with open("/dev/full", "wb") as full:
            result = subprocess.run([BINARY, "--evidence", "--root", ROOT, "--", path],
                                    stdout=full, stderr=subprocess.PIPE, timeout=15)
            self.assertEqual(result.returncode, 5)
            self.assertEqual(read_json(result.stderr)["code"], "write_output")
            failure = subprocess.run([BINARY, "--evidence"], stdout=subprocess.PIPE, stderr=full, timeout=15)
            self.assertEqual((failure.returncode, failure.stdout), (5, b""))

    def protected_fixture(self):
        fixture = test_coverage.StageOrchestrationTests()
        self.addCleanup(fixture.doCleanups)
        repo, script, env = fixture.preset_environment()
        # The verifier resolves its own physical checkout for receipt validation.
        tools = repo / "tools"
        shutil.copy2(ROOT / "tools/build-ctest-junit.sh", tools)
        (tools / "provision_ctest_junit.py").symlink_to(ROOT / "tools/provision_ctest_junit.py")
        shutil.copy2(ROOT / "tests/integration/lift-inventory.json", repo / "tests/integration")
        env.update(FORGE_CTEST_JUNIT_RECEIPT=str(self.receipt), FORGE_CTEST_JUNIT_EXECUTABLE=str(BINARY))
        return repo, script, env

    def test_native_shell_copy(self):
        repo, script, env = self.protected_fixture()
        (repo / "tools/make").write_text("""#!/bin/sh
set -eu
test ! -e "$REPORT" || exit 43
test "$MAKE_EXIT" = 0 || exit "$MAKE_EXIT"
cp "$JUNIT_FIXTURE" "$REPORT"
""")
        for role, label, make_exit, status in (("dev", DEV, 0, 0), ("sanitize", FAIL, 0, 1),
                                               ("dev", DEV, 42, 42)):
            folder = repo / "build" / role
            folder.mkdir(exist_ok=True)
            target = folder / REPORT
            target.write_bytes(b"stale")
            source = self.work / label / REPORT
            result = subprocess.run([script, "--native-" + role], cwd=repo, capture_output=True, timeout=15,
                                    env=dict(env, REPORT=str(target), JUNIT_FIXTURE=str(source),
                                             MAKE_EXIT=str(make_exit)))
            self.assertEqual(result.returncode, status, result.stderr)
            rows = (folder / "stages.tsv").read_text().splitlines()[1:]
            self.assertEqual(len(rows), 1 if make_exit else 2)
            self.assertEqual(rows[-1].split("\t")[-1], str(status))
            if make_exit:
                self.assertFalse(target.exists())
            else:
                self.assertEqual(target.read_bytes(), source.read_bytes())
                self.assertEqual(rows[-1].split("\t")[0], role + "_oracles")
                if status:
                    self.assertIn(b"guest_process", result.stderr)
                else:
                    self.assertEqual((result.stdout, result.stderr), (b"", b""))

    def test_release_shell(self):
        repo, script, env = self.protected_fixture()
        fixture_xml = Path(env["JUNIT_FIXTURE"])
        valid = fixture_xml.read_bytes()
        target = repo / "build/release" / REPORT
        target.parent.mkdir()
        for kind, expected in (("ok", 0), ("missing", 3), ("xml", 4), ("make", 42)):
            target.write_bytes(valid)
            fixture_xml.write_bytes(b"invalid" if kind == "xml" else valid)
            Path(env["GITHUB_OUTPUT"]).write_text("")
            timing = repo / "timings.tsv"
            timing.write_text("")
            env["FORGE_CI_TIMING_FILE"] = str(timing)
            result = subprocess.run([script, "--native-presets"], cwd=repo, capture_output=True, env=dict(
                env, FAIL_RELEASE="yes" if kind == "make" else "no",
                OMIT_RELEASE_REPORT="yes" if kind == "missing" else "no"), timeout=15)
            self.assertEqual(result.returncode, int(expected != 0))
            self.assertEqual(timing.read_text().splitlines()[0].split("\t")[::2], ["release", str(expected)])
            outcomes = Path(env["GITHUB_OUTPUT"]).read_text().splitlines()
            self.assertEqual(outcomes, ["release=" + ("failure" if expected else "success"),
                                        "xcode_debug=success", "xcode_release_build=success",
                                        "xcode_release_ctest=success", "layout=success"])
            self.assertEqual(target.exists(), kind not in ("missing", "make"))
            if expected in (3, 4):
                raw, context = result.stderr.splitlines()
                self.assertEqual(read_json(raw)["kind"], "input_access" if expected == 3 else "xml")
                self.assertNotIn(b"CTest", raw)
                self.assertEqual(context, f"Could not read Release CTest report: {target}".encode())
            if kind == "xml":
                self.assertEqual(target.read_bytes(), b"invalid")


if __name__ == "__main__":
    unittest.main()
