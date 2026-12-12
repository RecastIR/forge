"""Disposable integration controls for the opt-in reader session."""

import errno
import fcntl
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
WRAPPER = "./tools/build-ctest-junit.sh"
CANONICAL = "tools/ctest-junit/selections.json"
MAIN = "tools/ctest-junit/main.go"
GO = os.environ.get("FORGE_CTEST_JUNIT_GO") or shutil.which("go") or ""
FILES = ("Makefile", "tools/build-ctest-junit.sh", "tools/provision_ctest_junit.py",
         "tools/ctest-junit-go-distributions.json", "tools/go.mod",
         "tests/integration/ctest_selections.py", "tests/integration/lift_inventory.py",
         "tools/native_oracles.py")


def create_checkout(root):
    for name in FILES:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    shutil.copytree(ROOT / "tools/ctest-junit", root / "tools/ctest-junit")
    subprocess.run(["git", "init", "-q", root], check=True)
    subprocess.run(["git", "-C", root, "add", "."], check=True)
    subprocess.run(["git", "-C", root, "-c", "user.name=Provisioning control",
                    "-c", "user.email=control@example.invalid", "commit", "-qm", "fixture"], check=True)


def disconnected():
    # The offline control must observe denied sockets before counting a successful build.
    for family in (socket.AF_INET, socket.AF_INET6):
        try:
            probe = socket.socket(family)
        except OSError as error:
            if error.errno not in (errno.EPERM, errno.EACCES):
                raise
        else:
            probe.close()
            return False
    return True


class Provisioning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="forge provision controls ")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.repo = Path(cls.temp.name).resolve() / "checkout"
        create_checkout(cls.repo)
        cls.build = cls.repo / "build"
        cls.binary = cls.build / "tools/bin/ctest-junit"
        cls.state = cls.build / "tools/ctest-junit-provisioning"
        cls.env = os.environ | {"FORGE_CTEST_JUNIT_GO": GO, "BUILD_ROOT": ""}
        result = subprocess.run(["make", "--no-print-directory", "tools-ctest-junit"],
                                cwd=cls.repo, env=cls.env, capture_output=True, text=True, check=True)
        cls.receipt = Path(result.stdout.strip())
        if not cls.receipt.is_absolute() or not cls.receipt.is_file():
            raise AssertionError(f"initial build did not publish a receipt: {result}")
        cls.initial = json.loads(cls.receipt.read_bytes())

    def invoke(self, *args, env=None, cwd=None):
        return subprocess.run(args or (WRAPPER,), cwd=cwd or self.repo, env=self.env | (env or {}),
                              capture_output=True, text=True, timeout=90)

    def verify(self, receipt=None, binary=None, *, cwd=None):
        return self.invoke(WRAPPER, "verify", "--receipt", receipt or self.receipt,
                           "--executable", binary or self.binary, cwd=cwd)

    def assert_failure(self, result, reason):
        self.assertNotEqual(result.returncode, 0, result)
        self.assertEqual(result.stdout, "", result)
        self.assertIn(f"[{reason}]", result.stderr)

    def assert_valid(self, receipt=None):
        result = self.verify(receipt)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), str(self.binary))

    def assert_no_staging(self):
        self.assertEqual(list(self.binary.parent.glob(".ctest-junit-*")), [])
        self.assertEqual(list((self.state / "receipts").glob(".receipt-*")), [])
        self.assertEqual(list((self.state / "tmp").iterdir()), [])

    def edit(self, name, update):
        path = self.repo / name
        original = path.read_bytes()
        path.write_bytes(update(original))
        self.addCleanup(path.write_bytes, original)

    def harness(self, code):
        return self.invoke(sys.executable, "-I", "-B", "-c", """
import os
from pathlib import Path
import runpy
namespace = runpy.run_path("tools/provision_ctest_junit.py")
g = namespace["main"].__globals__
""" + code + "\nraise SystemExit(g['main']())")

    def test_valid_repeated_use_without_build(self):
        before = self.binary.stat()
        for _ in range(3):
            self.assert_valid()
            output = self.invoke(WRAPPER, "run", "--receipt", self.receipt, "--executable",
                                 self.binary, "--", "--policy", "--suite", "release", "--ctest-regex")
            self.assertEqual(output.returncode, 0, output.stderr)
            self.assertTrue(output.stdout.startswith("^("), output)
        self.assertEqual(self.binary.stat().st_ino, before.st_ino)
        self.assertEqual(self.binary.stat().st_mtime_ns, before.st_mtime_ns)

    def test_verified_distribution_and_native_target(self):
        self.assertEqual(self.initial["toolchain"]["version"], "go1.27.4")
        self.assertEqual(self.initial["host"], self.initial["target"])
        self.assertRegex(self.initial["toolchain"]["distribution"]["archive_sha256"], r"^[0-9a-f]{64}$")
        wrong_target = self.harness("""
g['platform'].machine = lambda: 'sparc'
""")
        self.assert_failure(wrong_target, "unsupported_host")

    def test_missing_incorrect_and_unverified_toolchain(self):
        self.assert_failure(self.invoke(env={"FORGE_CTEST_JUNIT_GO": "/nonexistent/go"}), "missing_toolchain")
        fake = Path(self.temp.name) / "go"
        fake.write_text("#!/bin/sh\necho 'go version go1.27.3 linux/amd64'\n")
        fake.chmod(0o700)
        self.assert_failure(self.invoke(env={"FORGE_CTEST_JUNIT_GO": str(fake)}), "incorrect_toolchain")
        arch = self.initial["host"]["arch"]
        os_name = self.initial["host"]["os"]
        fake.write_text(f"#!/bin/sh\necho 'go version go1.27.4 {os_name}/{arch}'\n")
        self.assert_failure(self.invoke(env={"FORGE_CTEST_JUNIT_GO": str(fake)}), "unverified_distribution")
        incomplete = Path(self.temp.name) / "incomplete official distribution/bin/go"
        incomplete.parent.mkdir(parents=True)
        shutil.copy2(GO, incomplete)
        self.assert_failure(self.invoke(env={"FORGE_CTEST_JUNIT_GO": str(incomplete)}), "unverified_distribution")

    def test_ambient_environment_and_build_root_aliases(self):
        relative = "relative root with spaces"
        alias = self.repo / relative
        alias.symlink_to(self.build, target_is_directory=True)
        self.addCleanup(alias.unlink)
        for root in (relative, str(alias)):
            result = self.invoke(env={"BUILD_ROOT": root, "GOFLAGS": "-overlay=/no/such/file -tags=wrong",
                                      "GOROOT": "/nonexistent", "GOARCH": "386", "GOOS": "plan9",
                                      "GOEXPERIMENT": "bad", "GOWORK": "/nonexistent",
                                      "GOENV": "/nonexistent", "GOTOOLCHAIN": "go1.99.9",
                                      "GOPROXY": "https://invalid.example", "GOCACHE": "/nonexistent"})
            self.assertEqual(result.returncode, 0, result.stderr)
            receipt = Path(result.stdout.strip())
            self.assertEqual(receipt.parent, self.receipt.parent)
            self.assertEqual(json.loads(receipt.read_bytes())["executable"], self.initial["executable"])
            self.assert_valid(receipt)

    def test_offline_build_and_separate_absolute_space_root(self):
        self.assertTrue(disconnected(), "run this control under a network-denied environment")
        build = Path(self.temp.name).resolve() / "absolute root with spaces"
        result = self.invoke(WRAPPER, env={"BUILD_ROOT": str(build)})
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = Path(result.stdout.strip())
        binary = build / "tools/bin/ctest-junit"
        self.assertEqual(self.verify(receipt, binary).returncode, 0)
        self.assertTrue(binary.is_file())

    def test_protected_paths_and_unrelated_destinations(self):
        source_alias = self.repo / "tools alias"
        source_alias.symlink_to(self.repo / "tools", target_is_directory=True)
        self.addCleanup(source_alias.unlink)
        for root in (".", "..", ".git/new", "tools/build", str(source_alias / "nested")):
            with self.subTest(root=root):
                self.assert_failure(self.invoke(env={"BUILD_ROOT": root}), "invalid_build_root")
        unrelated = self.repo / "unrelated/tools/bin/ctest-junit"
        unrelated.parent.mkdir(parents=True)
        unrelated.write_bytes(b"unrelated")
        self.assert_failure(self.invoke(env={"BUILD_ROOT": "unrelated"}), "invalid_build_root")
        self.assertEqual(unrelated.read_bytes(), b"unrelated")
        link = self.repo / "tool-link"
        link.mkdir()
        (link / "tools").symlink_to(unrelated.parent.parent, target_is_directory=True)
        self.assert_failure(self.invoke(env={"BUILD_ROOT": "tool-link"}), "invalid_build_root")

    def test_non_build_change_and_added_go_file(self):
        self.edit("tools/ctest-junit/parse_test.go", lambda raw: raw + b"\n// test-only change\n")
        self.assert_valid()
        added = self.repo / "tools/ctest-junit/provisioned_input.go"
        added.write_text("package main\n")
        self.addCleanup(added.unlink)
        self.assert_failure(self.verify(), "stale_inputs")

    def test_changed_production_module_and_cross_language_inputs(self):
        for name in (MAIN, "tools/go.mod", "tests/integration/ctest_selections.py"):
            with self.subTest(name=name):
                path = self.repo / name
                old = path.read_bytes()
                try:
                    path.write_bytes(old + (b"\n# control\n" if name.endswith(".py") else b"\n// control\n"))
                    self.assert_failure(self.verify(), "stale_inputs")
                finally:
                    path.write_bytes(old)

    def test_unexpected_module_dependency(self):
        self.edit("tools/go.mod", lambda raw: raw + b"\nrequire example.invalid/unknown v1.0.0\n")
        self.assert_failure(self.invoke(), "unexpected_dependency")

    def test_selection_change_missing_invalid_and_mismatch(self):
        self.edit(CANONICAL, lambda raw: raw + b"\n")
        self.assert_failure(self.verify(), "selection_drift")
        path = self.repo / CANONICAL
        path.unlink()
        self.assert_failure(self.invoke(), "invalid_selection")
        path.write_text("{}\n")
        self.assert_failure(self.invoke(), "invalid_selection")
        path.write_bytes((ROOT / CANONICAL).read_bytes())
        # Compile a probe that deliberately reports the wrong digest.
        self.edit(MAIN, lambda raw: raw.replace(b"sha256.Sum256(embeddedSelections)", b"sha256.Sum256(nil)"))
        self.assert_failure(self.invoke(), "invalid_selection")
        self.assert_no_staging()

    def test_failed_compilation_preserves_existing_executable(self):
        previous = self.binary.read_bytes()
        self.edit(MAIN, lambda raw: raw + b"\nfunc failCompile() { undefinedValue() }\n")
        self.assert_failure(self.invoke(), "compilation")
        self.assertEqual(self.binary.read_bytes(), previous)
        self.assert_failure(self.verify(), "stale_inputs")
        self.assert_no_staging()

    def test_source_drift_during_real_compilation(self):
        previous = self.binary.read_bytes()
        self.edit(MAIN, lambda raw: raw)
        result = self.harness("""
real_go = g['go']
def change_during_build(driver, env, args, code, **kw):
    if args[0] != "build":
        return real_go(driver, env, args, code, **kw)
    with g['subprocess'].Popen([driver, *args], cwd="tools", env=env, stdout=g['sys'].stderr) as compile:
        for _ in range(1000):
            if compile.poll() is not None:
                raise AssertionError("compiler exited before drift was injected")
            if any(Path(env['GOTMPDIR']).glob('go-build*')):
                with Path('tools/ctest-junit/main.go').open('ab') as source:
                    source.write(b"\\n// concurrent source change\\n")
                break
            g['time'].sleep(0.001)
        else:
            raise AssertionError("did not observe a compiler work directory")
        if compile.wait(timeout=60):
            raise AssertionError("the real compiler did not complete successfully")
g['go'] = change_during_build
""")
        self.assert_failure(result, "source_drift")
        self.assertEqual(self.binary.read_bytes(), previous)
        self.assert_no_staging()

    def test_wrong_binary_format_and_target(self):
        result = self.harness("""
real_go = g['go']
def wrong_target(driver, env, args, code, **kw):
    if args[0] == "build":
        arch = 'arm64' if env['GOARCH'] == 'amd64' else 'amd64'
        env = env | {'GOARCH': arch}
    return real_go(driver, env, args, code, **kw)
g['go'] = wrong_target
""")
        self.assert_failure(result, "invalid_executable")
        self.assert_no_staging()

    def test_missing_modified_executable_and_receipt(self):
        self.assert_failure(self.verify(self.receipt.with_name("f" * 32 + ".json")), "missing_receipt")
        original = self.binary.with_name("previous-product")
        self.binary.rename(original)
        self.addCleanup(original.rename, self.binary)
        self.assert_failure(self.verify(), "stale_executable")
        self.binary.write_bytes(original.read_bytes() + b"\0")
        self.binary.chmod(0o700)
        self.assert_failure(self.verify(), "stale_executable")
        self.assert_failure(self.verify(binary=original), "incompatible_session")

    def test_invalid_receipts_and_substituted_identities(self):
        original = self.receipt.read_bytes()
        self.addCleanup(self.receipt.write_bytes, original)
        self.receipt.write_bytes(b'{"schema_version":1,' + original.lstrip()[1:])
        self.assert_failure(self.verify(), "invalid_receipt")
        for key, value, reason in (
            ("schema_version", True, "invalid_receipt"),
            ("target", {"os": "plan9", "arch": "386"}, "incompatible_session"),
            ("toolchain", self.initial["toolchain"] | {"version": "go1.27.3"}, "incompatible_session"),
            ("executable", self.initial["executable"] | {"path": "/unrelated/ctest-junit"}, "incompatible_session"),
            ("checkout", self.initial["checkout"] | {"inode": self.initial["checkout"]["inode"] + 1}, "incompatible_session"),
        ):
            with self.subTest(key=key):
                record = self.initial | {key: value}
                self.receipt.write_text(json.dumps(record))
                self.assert_failure(self.verify(), reason)

    def test_simultaneous_same_inputs_and_incompatible_checkout(self):
        with subprocess.Popen([WRAPPER], cwd=self.repo, env=self.env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as first:
            second = self.invoke()
            first_out, first_err = first.communicate(timeout=90)
        self.assertEqual(first.returncode, 0, first_err)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertNotEqual(first_out, second.stdout)
        for result in (first_out, second.stdout):
            self.assert_valid(Path(result.strip()))
        foreign = Path(self.temp.name).resolve() / "foreign checkout"
        create_checkout(foreign)
        (foreign / CANONICAL).write_bytes((foreign / CANONICAL).read_bytes() + b"\n")
        with subprocess.Popen([WRAPPER], cwd=self.repo, env=self.env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as good:
            incompatible = self.invoke(cwd=foreign, env={"BUILD_ROOT": str(self.build)})
            out, stderr = good.communicate(timeout=90)
        self.assert_failure(incompatible, "incompatible_session")
        self.assertEqual(good.returncode, 0, stderr)
        self.assert_valid(Path(out.strip()))
        self.assert_failure(self.verify(cwd=foreign), "incompatible_session")
        self.assert_no_staging()

    def test_run_retains_shared_lock_until_reader_exits(self):
        report = self.repo / "waiting report"
        os.mkfifo(report)
        self.addCleanup(report.unlink)
        args = [WRAPPER, "run", "--receipt", self.receipt, "--executable", self.binary, "--", "--", report]
        with subprocess.Popen(args, cwd=self.repo, env=self.env, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True) as child:
            writer = None
            try:
                for _ in range(500):
                    try:
                        writer = os.open(report, os.O_WRONLY | os.O_NONBLOCK)
                        break
                    except OSError as error:
                        if error.errno != errno.ENXIO or child.poll() is not None:
                            raise
                        time.sleep(0.01)
                self.assertIsNotNone(writer, "reader never opened the report")
                with (self.state / "lock").open("rb") as lock:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                os.write(writer, b"<testsuite></testsuite>")
            finally:
                if writer is not None:
                    os.close(writer)
                else:
                    child.kill()
            out, stderr = child.communicate(timeout=10)
        self.assertEqual(child.returncode, 0, stderr)
        self.assertEqual(json.loads(out)["cases"], [])
        self.assert_valid()

    def test_failed_executable_and_receipt_renames(self):
        previous = self.binary.read_bytes()
        for match, diagnostic in (("dst.name == 'ctest-junit'", "executable_publication"),
                                  ("dst.parent.name == 'receipts'", "receipt_publication")):
            with self.subTest(diagnostic=diagnostic):
                result = self.harness(f"""
rename = os.replace
def deny_publication(src, dst):
    if {match}:
        parent = dst.parent
        mode = parent.stat().st_mode & 0o777
        parent.chmod(mode & ~0o200)
        try:
            return rename(src, dst)
        finally:
            parent.chmod(mode)
    return rename(src, dst)
os.replace = deny_publication
""")
                self.assert_failure(result, diagnostic)
                self.assertEqual(self.binary.read_bytes(), previous)
                self.assert_valid()
                self.assert_no_staging()

    def test_failed_concurrent_publication_preserves_successful_pair(self):
        with subprocess.Popen([WRAPPER], cwd=self.repo, env=self.env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as good:
            failed = self.harness("""
rename = os.replace
def fail_receipt(src, dst):
    if dst.parent.name == 'receipts':
        raise OSError('disposable receipt rename fault')
    return rename(src, dst)
os.replace = fail_receipt
""")
            output, stderr = good.communicate(timeout=90)
        self.assert_failure(failed, "receipt_publication")
        self.assertEqual(good.returncode, 0, stderr)
        self.assert_valid(Path(output.strip()))
        self.assert_no_staging()

    def test_interrupted_publication_and_stale_after_replacement(self):
        old_binary = self.binary.read_bytes()
        self.addCleanup(self.binary.write_bytes, old_binary)
        self.edit(CANONICAL, lambda raw: raw + b"\n")
        receipts_before = set(self.receipt.parent.iterdir())
        result = self.harness("""
rename = os.replace
def interrupt_after_executable(src, dst):
    rename(src, dst)
    if dst.name == 'ctest-junit':
        os._exit(87)
os.replace = interrupt_after_executable
""")
        self.assertEqual(result.returncode, 87, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotEqual(self.binary.read_bytes(), old_binary)
        self.assertEqual(set(self.receipt.parent.iterdir()), receipts_before)
        self.assert_failure(self.verify(), "stale_executable")
        built = self.invoke()
        self.assertEqual(built.returncode, 0, built.stderr)
        self.assert_valid(Path(built.stdout.strip()))
        self.assert_failure(self.verify(), "stale_executable")
        self.assert_no_staging()


if __name__ == "__main__":
    unittest.main()
