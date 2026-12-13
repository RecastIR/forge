"""Real filesystem barriers for ordinary callers. No native workloads or hosted jobs."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest


SOURCE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SOURCE / "cmake"))
from build_guard import reject_unowned


def snapshot(root):
    return {str(path.relative_to(root)): (path.lstat().st_ino, path.lstat().st_mtime_ns,
                                        path.read_bytes() if path.is_file() else None)
            for path in (root, *root.rglob("*"))}


class Quarantine(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()
        self.root = self.work / "build"
        self.dev = self.root / "dev"
        self.dev.mkdir(parents=True)
        (self.work / "cmake").mkdir()
        shutil.copy2(SOURCE / "cmake/build_guard.py", self.work / "cmake")
        for name in ("required-tests.xml", "inventory.json", "stages.tsv", "producer.json"):
            (self.dev / name).write_text("original")
        tools = self.work / "bin"
        tools.mkdir()
        for name in ("python3", "python"):
            (tools / name).symlink_to(sys.executable)
        self.env = dict(HOME=str(self.work), PATH=f"{tools}:{Path(sys.executable).parent}:/usr/bin:/bin",
                        BUILD_ROOT=str(self.root), FORGE_TEST_RUN_ID="guard-test", FORGE_XCODE_PROVISION="failure",
                        PRESET="dev", RUNNER_TEMP=str(self.work), GITHUB_OUTPUT=str(self.work / "output"))
        for name in ("make", "cmake", "ctest", "docker", "tar"):
            executable = tools / name
            executable.write_text('#!/bin/sh\ntouch "$HOME/entered"\nexit 42\n')
            executable.chmod(0o700)
        uname = tools / "uname"
        uname.write_text("#!/bin/sh\necho 'Darwin arm64'\n")
        uname.chmod(0o700)

    def blocked(self, *args, protected=None, diagnostic="Managed or unsettled build", **variables):
        protected = protected or self.root
        before = snapshot(protected)
        result = subprocess.run(args, cwd=self.work, env=self.env | variables, capture_output=True, text=True,
                                timeout=10)
        self.assertNotEqual(result.returncode, 0, args)
        self.assertIn(diagnostic, result.stderr, (args, result.stderr))
        self.assertFalse((self.work / "entered").exists(), args)
        self.assertEqual(snapshot(protected), before, args)

    def test_physical_ancestry(self):
        alias = self.work / "alias"
        alias.symlink_to(self.dev)
        for path in (alias, alias / "stages.tsv", alias / "absent/new"):
            reject_unowned(path)
        for name in (".forge-ctest-managed", ".ctest-unsettled", "guest-process.active"):
            with self.subTest(name=name):
                marker = self.dev / name
                marker.symlink_to("missing")
                for path in (alias, alias / "stages.tsv", alias / "absent/new"):
                    with self.assertRaisesRegex(ValueError, name):
                        reject_unowned(path)
                marker.unlink()

    def test_shell_and_producers(self):
        gate = SOURCE / "tools/test-forge.sh"
        for preset, mode in (("dev", "--native-dev"), ("sanitize", "--native-sanitize"),
                             ("release", "--native-presets"), ("xcode", "--native-presets")):
            build = self.root / preset
            build.mkdir(exist_ok=True)
            with self.subTest(preset=preset):
                (build / ".ctest-unsettled").touch()
                self.blocked(gate, mode, FORGE_RELEASE_PROVISION="failure" if preset == "xcode" else "success",
                             FORGE_XCODE_PROVISION="success" if preset == "xcode" else "failure")
                role = "presets" if preset in ("xcode", "release") else preset
                self.blocked(sys.executable, "-B", SOURCE / "tools/host_evidence.py", "record", role, "evidence")
                self.assertFalse((self.work / "evidence").exists())
        self.blocked(gate, "--executable-reference")
        self.blocked(gate, "--native-dev", FORGE_MACOS_TOOLCHAIN="matched")
        self.blocked("sh", SOURCE / "tools/build-shared-scalar.sh", BUILD_ROOT=str(self.dev / "nested"))

    def test_independent_summaries(self):
        # Ordinary build and input paths. Only the publication path is protected.
        protected = self.work / "other job"
        protected.mkdir()
        existing = protected / "summary"
        existing.write_text("retain")
        alias = self.work / "alias"
        alias.symlink_to(protected)
        leaf = self.work / "leaf"
        leaf.symlink_to(existing)
        report = self.dev / "required-tests.xml"
        report.write_text("<testsuite/>")
        commands = (
            (SOURCE / "tools/run-differential.sh", "--config", "debug", "--all"),
            (sys.executable, "-B", SOURCE / "tests/differential/coverage_report.py"),
            (sys.executable, "-B", SOURCE / "tools/native_oracles.py", report),
        )
        for name in (".forge-ctest-managed", ".ctest-unsettled", "guest-process.active"):
            marker = protected / name
            marker.touch()
            for dest in (existing, alias / "new", leaf):
                for cmd in commands:
                    with self.subTest(marker=name, path=dest, cmd=cmd):
                        self.blocked(*cmd, protected=protected, GITHUB_STEP_SUMMARY=str(dest))
            marker.unlink()
        (protected / ".ctest-unsettled").touch()
        hardlink = self.work / "other name"
        hardlink.hardlink_to(existing)
        for cmd in commands:
            self.blocked(*cmd, protected=protected, diagnostic="multiply linked", GITHUB_STEP_SUMMARY=str(hardlink))
        self.assertFalse((self.root / "differential").exists())

    def test_independent_evidence_and_packaging(self):
        protected = self.work / "retained"
        protected.mkdir()
        (protected / ".ctest-unsettled").touch()
        alias = self.work / "alias"
        alias.symlink_to(protected)
        target = str(alias / "publication")
        for args in ("--output-junit ../../alias/receipt.xml", f"--output-junit={target}",
                     f"--output-log={target}", f"-O {target}"):
            self.blocked(sys.executable, "-B", SOURCE / "cmake/workflow.py", "test",
                         protected=protected, CTEST_ARGS=args)
        self.blocked(sys.executable, "-B", SOURCE / "cmake/workflow.py", "lint",
                     protected=protected, FORGE_LINT_EVIDENCE=target, LINT_DATABASE="ordinary", PRESET="lint")
        self.blocked(sys.executable, "-B", SOURCE / "cmake/lint.py", "include", "tidy", "flag", "database",
                     protected=protected, FORGE_LINT_EVIDENCE=target)
        self.blocked(sys.executable, "-B", SOURCE / "tools/host_evidence.py", "record", "dev", target,
                     protected=protected)
        listing = self.work / "list"
        listing.write_text("unused.exe\n")
        for output in (target, "../alias/publication"):
            self.blocked("/bin/bash", SOURCE / ".github/actions/package-reference-inputs.sh", listing, "package",
                         protected=protected, GITHUB_OUTPUT=output)
            self.assertFalse((self.work / "package").exists())
        for key in ("GITHUB_OUTPUT", "FORGE_LIFECYCLE_EVIDENCE"):
            self.blocked(SOURCE / "tools/verify-windows-references.sh", "bin", "fixtures", "observer", "out",
                         protected=protected, PE_MANIFEST_SHA256="unused", AMSG_OBSERVER_SHA256="unused",
                         **{key: target})
        self.blocked(SOURCE / "tools/test-forge.sh", "--differential-debug", protected=protected,
                     GITHUB_OUTPUT=target)

    def test_action_publications(self):
        protected = self.work / "private"
        protected.mkdir()
        (protected / ".forge-ctest-managed").touch()
        alias = self.work / "alias"
        alias.symlink_to(protected)
        action = (SOURCE / ".github/actions/native-test/action.yml").read_text()
        for step, variable in (("Build and verify the native preset offline", "GITHUB_STEP_SUMMARY"),
                               ("Package the tested executable and contract helpers", "GITHUB_OUTPUT"),
                               ("Summarize compiler cache usage", "GITHUB_STEP_SUMMARY")):
            body = action.split("    - name: " + step, 1)[1].split("      run: |\n", 1)[1].split("\n    - ", 1)[0]
            self.blocked("/bin/bash", "-ec", textwrap.dedent(body), protected=protected,
                         **{variable: str(alias / "record")})

    def test_ordinary_diagnostic_summaries(self):
        output = self.work / "ordinary"
        output.write_text("initial\n")
        report = self.dev / "required-tests.xml"
        report.write_text("<testsuite/>")
        for script, args, note in (("tools/native_oracles.py", [report], "Native CTest incomplete"),
                                   ("tests/differential/coverage_report.py", [], "Forge differential coverage")):
            before = output.read_text()
            result = subprocess.run([sys.executable, "-B", SOURCE / script, *args], cwd=self.work,
                                    env=self.env | dict(GITHUB_STEP_SUMMARY=str(output)),
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertTrue(output.read_text().startswith(before))
            self.assertIn(note, output.read_text()[len(before):], result.stderr)

    def test_private_root(self):
        (self.root / ".forge-ctest-managed").write_text("private")
        for script in ("build-windows-fixtures.sh", "run-windows-references.sh"):
            self.blocked(SOURCE / "tools" / script, "--all")
        self.blocked(SOURCE / "tools/run-differential.sh", "--all", "--config", "debug")
        self.blocked(sys.executable, "-B", SOURCE / "tests/differential/test_native_differential.py", "--record-suite")
        self.blocked(sys.executable, "-B", SOURCE / "tests/differential/evidence.py", self.dev / "forge")
        self.blocked(sys.executable, "-B", SOURCE / "tests/differential/compare_hosts.py")

    @unittest.skipUnless(sys.platform == "darwin" and os.uname().machine == "arm64", "native trial host required")
    def test_qualification(self):
        (self.dev / "guest-process.active").touch()
        for phase in ("setup", "measure"):
            self.blocked(sys.executable, "-B", SOURCE / "tools/qualify-native-ctest.py", "dev", "--phase", phase,
                         "--workers", "1", "--round", "1", "--evidence-dir", "outside")
            self.assertFalse((self.work / "outside").exists())

    def test_native_action(self):
        (self.dev / "guest-process.active").symlink_to("unavailable")
        script = (SOURCE / ".github/actions/native-test/action.yml").read_text()
        self.assertNotIn("--show-only", script)
        for name in ("Clear previous native receipts", "Package the tested executable and contract helpers"):
            body = script.split("    - name: " + name, 1)[1].split("      run: |\n", 1)[1].split("\n    - ", 1)[0]
            self.blocked("/bin/bash", "-ec", textwrap.dedent(body))
        listing = self.work / "fixtures"
        listing.write_text("unused.exe\n")
        self.blocked("/bin/bash", SOURCE / ".github/actions/package-reference-inputs.sh", listing, "package")
        self.assertFalse((self.work / "package").exists())


if __name__ == "__main__":
    unittest.main()
