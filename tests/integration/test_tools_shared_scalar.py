"""Exercise the opt-in build target and compare both shared-scalar launchers."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[2]
RESEARCH = Path("docs/research/shared-scalar-memory")
PRODUCT = Path("tools/bin/shared-scalar")
PIN = "go1.27.4"
REPORT_SHA256 = "a32411b1752b7bd6792027e56e59a1e5848f02227ad39501de6f9c6d849e3ca2"
ARCHIVES = {
    "linux-v2-llvm23.1.5.tar.gz": "3833ee364d011badef96ee21653110b4fc0d22471df6b63a6716876f05e6f5fa",
    "linux-v2-incomplete-llvm23.1.5.tar.gz": "cc55cc4f9780d1daca2bfa3585c4a1062fcc54416f972280b180b5e0b08ef018",
}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def invoke(*args, cwd=SOURCE, env=None, merged=False):
    return subprocess.run(args, cwd=cwd, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT if merged else subprocess.PIPE, timeout=240)


def build(root=SOURCE, build_root=None, **overrides):
    env = {key: value for key, value in os.environ.items()
           if key not in {"BUILD_ROOT", "MAKEFLAGS", "MFLAGS", "GNUMAKEFLAGS"}}
    env.update(overrides)
    args = ["make", "tools-shared-scalar"]
    if build_root is not None:
        args.append(f"BUILD_ROOT={build_root}")
    return invoke(*args, cwd=root, env=env)


class LocalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary_root = SOURCE / "build/tmp"
        temporary_root.mkdir(parents=True, exist_ok=True)
        scratch = tempfile.TemporaryDirectory(prefix="shared-scalar-test-", dir=temporary_root)
        cls.addClassCleanup(scratch.cleanup)
        cls.scratch = Path(scratch.name)

    def assert_succeeded(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def assert_failed(self, result, diagnostic):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(diagnostic, result.stderr)

    def assert_no_staging_files(self, product):
        self.assertEqual(list(product.parent.glob(".shared-scalar.*")), [])


class BuildTests(LocalTest):
    def test_default_build_rebuilds_changed_source_and_preserves_previous_product_on_failure(self):
        checkout = self.scratch / "disposable checkout"
        for name in ("tools/shared-scalar", "tools/internal/research"):
            shutil.copytree(SOURCE / name, checkout / name)
        for name in ("Makefile", "tools/go.mod", "tools/build-shared-scalar.sh"):
            shutil.copy2(SOURCE / name, checkout / name)
        self.assert_succeeded(invoke("git", "init", "-q", cwd=checkout))
        self.assert_succeeded(invoke("git", "add", ".", cwd=checkout))

        product = checkout / "build" / PRODUCT
        self.assert_succeeded(build(checkout))
        initial_hash = sha256(product)
        self.assert_succeeded(build(checkout))
        self.assertEqual(sha256(product), initial_hash)
        self.assert_failed(invoke(product, "validate"), b"validate requires --evidence")

        main = checkout / "tools/shared-scalar/main.go"
        source = main.read_bytes()
        main.write_bytes(source.replace(b"validate requires --evidence", b"disposable rebuild control"))
        self.assert_succeeded(build(checkout))
        rebuilt_hash = sha256(product)
        self.assertNotEqual(rebuilt_hash, initial_hash)
        self.assert_failed(invoke(product, "validate"), b"disposable rebuild control")

        main.write_bytes(source + b"\n!\n")
        self.assert_failed(build(checkout), b"syntax error")
        self.assertEqual(sha256(product), rebuilt_hash)
        self.assert_failed(invoke(product, "validate"), b"disposable rebuild control")
        chain = invoke("sh", "-c", 'make tools-shared-scalar BUILD_ROOT=build && "$1" validate',
                       "sh", product, cwd=checkout)
        self.assert_failed(chain, b"syntax error")
        self.assertNotIn(b"disposable rebuild control", chain.stderr)
        self.assert_no_staging_files(product)

    def test_concurrent_relative_and_absolute_builds_ignore_ambient_go_settings(self):
        destination = self.scratch / "custom root with spaces"
        relative = destination.relative_to(SOURCE)
        hostile_go = {
            "GOOS": "windows", "GOARCH": "386", "GOAMD64": "v4", "GOARM64": "v9.0",
            "CGO_ENABLED": "1", "GOEXPERIMENT": "unknown_experiment", "GOFLAGS": "-overlay=missing.json",
            "GOROOT": str(self.scratch / "missing-go"), "GOWORK": str(self.scratch / "bad.go.work"),
            "GOENV": str(self.scratch / "bad-go-env"), "GOTOOLCHAIN": "go1.99.0+auto",
            "GOCACHE": str(self.scratch / "ambient-cache"),
        }
        with ThreadPoolExecutor(max_workers=2) as pool:
            relative_result = pool.submit(build, build_root=relative, **hostile_go)
            absolute_result = pool.submit(build, build_root=destination)
            self.assert_succeeded(relative_result.result())
            self.assert_succeeded(absolute_result.result())
        product = destination / PRODUCT
        self.assert_failed(invoke(product, "validate"), b"validate requires --evidence")
        self.assertFalse((self.scratch / "ambient-cache").exists())
        self.assert_no_staging_files(product)

    def test_refuses_source_roots_symlinks_and_unrelated_products(self):
        alias = self.scratch / "source-alias"
        alias.symlink_to(SOURCE / "tools/internal/research", target_is_directory=True)
        for location, diagnostic in (
            (".", b"separate from the checkout"),
            (".git/tool-output", b"Git metadata"),
            ("tools/shared-scalar/generated", b"tracked source tree"),
            (alias / "uncreated" / ".." / "generated", b"tracked source tree"),
        ):
            with self.subTest(location=location):
                self.assert_failed(build(build_root=location), diagnostic)
        self.assertFalse((alias / "uncreated").exists())

        destination = self.scratch / "managed path control"
        (destination / "tools").mkdir(parents=True)
        bin_dir = destination / "tools/bin"
        bin_dir.symlink_to(SOURCE / "tools/shared-scalar", target_is_directory=True)
        self.assert_failed(build(build_root=destination), b"build-owned directory")
        bin_dir.unlink()
        bin_dir.mkdir()
        product = destination / PRODUCT
        target = self.scratch / "unrelated data"
        target.write_bytes(b"keep these bytes\n")
        product.symlink_to(target)
        self.assert_failed(build(build_root=destination), b"expected a regular shared-scalar executable")
        self.assertEqual(target.read_bytes(), b"keep these bytes\n")
        product.unlink()
        shutil.copy2(target, product)
        self.assert_failed(build(build_root=destination), b"refusing to replace an unrelated file")
        self.assertEqual(sha256(product), sha256(target))
        self.assert_no_staging_files(product)

    def test_simulated_wrong_toolchain_compiler_failure_and_bad_product(self):
        shim = self.scratch / "shim"
        shim.mkdir()
        compiler = shim / "go"
        shim_path = os.pathsep.join((str(shim), os.environ["PATH"]))
        destination = self.scratch / "simulated outputs"
        for version_probe, diagnostic in (
            ("exit 127", f"install {PIN}"),
            ("printf 'go version go1.27.3 linux/amd64\\n'", f"need local {PIN}"),
        ):
            with self.subTest(version_probe=version_probe):
                compiler.write_text(f"#!/bin/sh\n{version_probe}\n")
                compiler.chmod(0o755)
                self.assert_failed(build(build_root=destination, PATH=shim_path), diagnostic.encode())
                self.assertFalse(destination.exists())

        self.assertIsNotNone(shutil.which("go"))
        real_go = Path(shutil.which("go")).resolve()
        # Preserve the real version probe and fake only the compiler's output boundary.
        template = '''#!/bin/sh
if [ "$1" != build ]; then
    exec "$0.real" "$@"
fi
while [ "$1" != -o ]; do shift; done
printf '#!/bin/sh\\n' > "$2"
chmod +x "$2"
'''
        (shim / "go.real").symlink_to(real_go)
        for exit_command, message in (
            ("echo 'simulated compiler failure' >&2\nexit 23\n", b"simulated compiler failure"),
            ("exit 0\n", b"wrong executable format or architecture"),
        ):
            with self.subTest(exit_command=exit_command):
                compiler.write_text(template + exit_command)
                self.assert_failed(build(build_root=destination, PATH=shim_path), message)
                self.assertFalse((destination / PRODUCT).exists())
                self.assert_no_staging_files(destination / PRODUCT)


class ReplayTests(LocalTest):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        result = build()
        if result.returncode:
            raise RuntimeError(result.stdout + result.stderr)
        cls.product = SOURCE / "build" / PRODUCT
        cls.complete, cls.incomplete = cls.scratch / "complete", cls.scratch / "incomplete"
        for (name, digest), destination in zip(ARCHIVES.items(), (cls.complete, cls.incomplete), strict=True):
            archive_path = SOURCE / RESEARCH / "evidence" / name
            if sha256(archive_path) != digest:
                raise ValueError(f"unexpected archive digest for {archive_path}")
            with tarfile.open(archive_path) as archive:
                if any(not (member.isfile() or member.isdir()) for member in archive.getmembers()):
                    raise ValueError(f"unexpected archive member type in {archive_path}")
                archive.extractall(destination, filter="data")
        cls.source_paths = [Path(item["path"]) for item in cls.manifest(cls.complete)["sources"]]
        cls.env = {
            "PATH": os.environ["PATH"], "LC_ALL": "C", "GOTOOLCHAIN": "local", "GOWORK": "off",
            "GOENV": "off", "GOPROXY": "off", "GOSUMDB": "off", "GOFLAGS": "", "CGO_ENABLED": "0",
            "GOCACHE": str(cls.scratch / "incumbent-cache"),
        }
        log_path = os.environ.get("FORGE_SHARED_SCALAR_TEST_LOGS")
        cls.logs = Path(log_path).resolve() if log_path else None
        if cls.logs:
            cls.logs.mkdir(parents=True)

    @staticmethod
    def manifest(evidence):
        return json.loads((evidence / "evidence.json").read_bytes())

    def snapshot(self, root, evidence):
        sources = {path: sha256(root / path) for path in self.source_paths}
        artifacts = {path.relative_to(evidence): sha256(path) if path.is_file() else None
                     for path in evidence.rglob("*")}
        return evidence.exists(), sources, artifacts

    def record(self, name, launcher, result):
        if self.logs:
            prefix = self.logs / f"{name}.{launcher}"
            Path(f"{prefix}.stdout").write_bytes(result.stdout)
            if result.stderr is not None:
                Path(f"{prefix}.stderr").write_bytes(result.stderr)
            Path(f"{prefix}.exit").write_text(f"{result.returncode}\n")

    def compare(self, name, evidence, *, root=None, success=False, native=False, diagnostic=b""):
        if root is None:
            root = self.complete / "sources"
        cwd = SOURCE / "tools"
        args = ["validate", "--root", root, "--evidence", evidence]
        if native:
            args.append("--require-native")
        launchers = {"incumbent": ["go", "run", "./shared-scalar"], "prebuilt": [self.product]}
        before = self.snapshot(root, evidence)
        results = {}
        for launcher, command in launchers.items():
            result = invoke(*command, *args, cwd=cwd, env=self.env)
            self.record(name, launcher, result)
            self.assertEqual(self.snapshot(root, evidence), before, launcher)
            self.assertEqual(result.returncode, 0 if success else 1, result.stderr)
            results[launcher] = result
        incumbent, direct = results["incumbent"], results["prebuilt"]
        self.assertEqual(incumbent.stdout, direct.stdout)
        self.assertEqual(direct.stderr, diagnostic)
        self.assertEqual(incumbent.stderr, diagnostic + (b"" if success else b"exit status 1\n"))
        if success or native:
            self.assertEqual(hashlib.sha256(direct.stdout).hexdigest(), REPORT_SHA256)
            report = json.loads(direct.stdout)
            self.assertEqual((report["records"], report["evidence"], report["native"], report["architecture"]),
                             (500, "ACCEPTED", "BLOCKED", "CONDITIONAL"))
        else:
            self.assertEqual(direct.stdout, b"")
        if native:
            for launcher, command in launchers.items():
                merged = invoke(*command, *args, cwd=cwd, env=self.env, merged=True)
                self.record(name, f"{launcher}-merged", merged)
                self.assertEqual(merged.returncode, 1)
                self.assertEqual(merged.stdout, direct.stdout + results[launcher].stderr)
                self.assertEqual(self.snapshot(root, evidence), before, launcher)

    def test_retained_report_and_native_refusal(self):
        self.compare("retained", self.complete, success=True)
        self.compare("native-refusal", self.complete, native=True, diagnostic=(
            b"native macOS ARM64 qualification is BLOCKED: native macOS ARM64 execution unavailable; "
            b"these are supplemental host observations and cross-target lowering only\n"))
        self.compare("current-source-inapplicable", self.complete, root=SOURCE, diagnostic=(
            b"source inventory/digests differ from current experiment; historical evidence is inapplicable\n"))

    def test_adverse_corpus(self):
        missing, malformed, duplicate = (self.scratch / name for name in ("missing", "malformed", "duplicate"))
        self.compare("missing", missing, diagnostic=(
            b"open " + os.fsencode(missing / "evidence.json") + b": no such file or directory\n"))
        malformed.mkdir()
        (malformed / "evidence.json").write_bytes(b"!\n")
        self.compare("malformed", malformed, diagnostic=(
            b"malformed evidence: invalid character '!' looking for beginning of value\n"))
        duplicate.mkdir()
        (duplicate / "evidence.json").write_bytes(b'{"schema":"forge.shared-scalar.v2","schema":"contradiction"}\n')
        self.compare("duplicate", duplicate, diagnostic=b"malformed evidence: duplicate or invalid JSON key schema\n")

        changed_root = self.scratch / "changed-source"
        shutil.copytree(self.complete / "sources", changed_root)
        with (changed_root / RESEARCH / "fixtures/helpers.cpp").open("ab") as stream:
            stream.write(b"\n// Source applicability control\n")
        self.compare("changed-source", self.complete, root=changed_root, diagnostic=(
            b"source inventory/digests differ from current experiment; historical evidence is inapplicable\n"))

        changed = self.scratch / "changed-artifact"
        shutil.copytree(self.complete, changed)
        artifact = changed / self.manifest(changed)["artifacts"][0]["path"]
        with artifact.open("ab") as stream:
            stream.write(b"\nartifact changed\n")
        self.compare("changed-artifact", changed, diagnostic=(
            b"artifact inventory/digests differ; missing, changed, duplicate or unexpected artifacts\n"))
        self.compare("incomplete", self.incomplete, diagnostic=b"failed, incomplete or incompatible capture metadata\n")

        contradictory = self.scratch / "contradictory"
        shutil.copytree(self.complete, contradictory)
        manifest = self.manifest(contradictory)
        manifest["commands"][0]["exit_code"] = 1
        (contradictory / "evidence.json").write_text(json.dumps(manifest) + "\n")
        self.compare("contradictory", contradictory, diagnostic=b"missing, duplicate, failed or malformed command revision\n")


if __name__ == "__main__":
    unittest.main()
