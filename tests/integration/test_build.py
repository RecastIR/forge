"""Exercise the build and provisioning entry points in disposable directories."""
from contextlib import contextmanager, redirect_stderr
from functools import partial
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

MODE = sys.argv[1]
SOURCE, CMAKE, LLVM_DIR, LLVM_BIN, TMP_ROOT = map(Path, sys.argv[2:7])
WITH_CLI, TOOLCHAIN, CONFIG, GENERATOR, WITH_RUNTIME_IR, fixture_dir, BUILD_SLOTS = sys.argv[7:]


def child_concurrency(parent):
    requested = parent.get("CMAKE_BUILD_PARALLEL_LEVEL", "")
    if not requested:
        return dict(CMAKE_BUILD_PARALLEL_LEVEL=BUILD_SLOTS, CTEST_PARALLEL_LEVEL="1")
    if not requested.isascii() or not requested.isdecimal() or not requested.lstrip("0"):
        raise ValueError("CMAKE_BUILD_PARALLEL_LEVEL must be a positive decimal integer for nested builds")
    # Ignore leading zeros before comparing the small scheduler budget with the user's limit.
    requested = requested.lstrip("0")
    cap = min(requested, BUILD_SLOTS, key=lambda value: (len(value), value))
    return dict(CMAKE_BUILD_PARALLEL_LEVEL=cap, CTEST_PARALLEL_LEVEL="1")


def read_cache(build):
    lines = (build / "CMakeCache.txt").read_text().splitlines()
    return {line.split(":", 1)[0]: line.split("=", 1)[1] for line in lines
            if line and not line.startswith(("#", "//")) and "=" in line}


def runtime_snapshot(build):
    """Read only build products and logs. Never run a second configure, build or test."""
    files, executables, errors = {}, {}, {}
    cache = {}
    try:
        keys = {"BUILD_TESTING", "FORGE_RUNTIME_ONLY", "FORGE_ENABLE_SANITIZERS", "FORGE_RUNTIME_IR_TOOLS_DIR",
                "FORGE_SANITIZERS_SUPPORTED", "CMAKE_GENERATOR", "CMAKE_BUILD_TYPE", "CMAKE_C_COMPILER",
                "CMAKE_CXX_COMPILER", "CMAKE_CXX_COMPILER_LAUNCHER", "CMAKE_LINKER", "CMAKE_OSX_ARCHITECTURES",
                "CMAKE_OSX_DEPLOYMENT_TARGET", "CMAKE_OSX_SYSROOT", "CMAKE_TOOLCHAIN_FILE",
                "CMAKE_CACHE_MAJOR_VERSION", "CMAKE_CACHE_MINOR_VERSION", "CMAKE_CACHE_PATCH_VERSION"}
        cache = {k: v for k, v in read_cache(build).items() if k in keys or k.startswith("CMAKE_DISABLE_FIND_PACKAGE_")}
    except (OSError, UnicodeError) as error:
        errors["CMakeCache.txt"] = str(error)

    # Compiler detection includes linker identity. Preserve the actual generator's link rules.
    for pattern in ("compile_commands.json", "CMakeFiles/CMakeConfigureLog.yaml",
                    "CMakeFiles/*/CMake*Compiler.cmake", "build.ninja",
                    "CMakeFiles/rules.ninja", "tests/CMakeFiles/runtime_*.dir/link.txt",
                    "tests/CTestTestfile.cmake", "Testing/Temporary/*.log"):
        for path in sorted(build.glob(pattern)):
            name = str(path.relative_to(build))
            try:
                files[name] = path.read_bytes().decode(errors="surrogateescape")
            except OSError as error:
                errors[name] = str(error)

    for path in sorted(build.glob("tests/runtime_*")):
        name = str(path.relative_to(build))
        try:
            if not path.is_file():
                continue
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            executables[name] = digest.hexdigest()
        except OSError as error:
            errors[name] = str(error)
    return dict(cache=cache, files=files, executable_sha256=executables, read_errors=errors)


@contextmanager
def runtime_diagnostics(build, logs):
    commands = []
    try:
        yield commands
    except Exception as failure:
        # The outer CTest failure upload collects Testing/Temporary/*.log. These diagnostics
        # are separate from its output limit and must precede BuildCase's temporary cleanup.
        try:
            receipt = dict(run_id=os.environ.get("FORGE_TEST_RUN_ID"), build=str(build), failure=repr(failure),
                           commands=commands, **runtime_snapshot(build))
            logs.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile("w", dir=logs, prefix="runtime-only-", suffix=".log",
                                             delete=False) as log:
                json.dump(receipt, log, indent=2)
            print(f"Nested runtime diagnostics: {log.name}", file=sys.stderr)
        except (OSError, UnicodeError) as error:
            print(f"Cannot retain nested runtime diagnostics: {error}", file=sys.stderr)
        raise


class BuildCase(unittest.TestCase):
    def setUp(self):
        TMP_ROOT.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=TMP_ROOT, prefix="build checks ")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.env = dict(os.environ, CMAKE_GENERATOR="Unix Makefiles", **child_concurrency(os.environ))
        for key in ("MAKEFLAGS", "MFLAGS", "MAKEOVERRIDES", "LLVM_DIR", "LLVM_CONFIG", "CMAKE_ARGS", "CONFIG",
                    "BUILD_TESTING", "SANITIZE", "BUILD_DIR", "BUILD_ROOT", "FORGE_PRESET",
                    "FORGE_BUILD_ROOT", "PRESET", "WITH_CLI", "CACHE_ONLY", "CMAKE_TOOLCHAIN_FILE",
                    "CMAKE_GENERATOR_PLATFORM", "CMAKE_GENERATOR_TOOLSET", "CMAKE_CXX_COMPILER_LAUNCHER",
                    "CMAKE_C_COMPILER_LAUNCHER"):
            self.env.pop(key, None)
        self.env["PATH"] = str(CMAKE.parent) + os.pathsep + self.env["PATH"]

    def build_environment(self, *, unmanaged=False, stable_debug_directory=False):
        env = self.env.copy()
        if launcher := env.get("FORGE_TEST_CCACHE"):
            env["CMAKE_CXX_COMPILER_LAUNCHER"] = launcher
            if stable_debug_directory:
                # These builds compile source files by absolute path. Keep the
                # debug compilation directory meaningful across disposable trees.
                flag = shlex.quote(f"-fdebug-compilation-dir={SOURCE}")
                env["CXXFLAGS"] = (env.get("CXXFLAGS", "") + f" {flag}").strip()
        if unmanaged and shutil.which("ninja", path=env["PATH"]):
            env["CMAKE_GENERATOR"] = "Ninja"
        return env

    def invoke(self, *command, cwd=SOURCE, env=None, success=True, commands=None):
        if commands is None:
            p = subprocess.run(command, cwd=cwd, env=env or self.env, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            output = p.stdout
        else:
            entry = dict(argv=list(map(str, command)), cwd=str(cwd), returncode=None)
            commands.append(entry)
            p = subprocess.run(command, cwd=cwd, env=env or self.env, capture_output=True)
            entry.update(returncode=p.returncode, stdout=p.stdout.decode(errors="surrogateescape"),
                         stderr=p.stderr.decode(errors="surrogateescape"))
            output = entry["stdout"] + entry["stderr"]
        self.assertEqual(p.returncode == 0, success, f"{command}\n{output}")
        return output

    def copy_build_files(self, dest):
        dest.mkdir()
        for name in ("CMakeLists.txt", "CMakePresets.json", "Makefile"):
            shutil.copyfile(SOURCE / name, dest / name)
        shutil.copytree(SOURCE / "cmake", dest / "cmake")

    def configured_inventory(self, build, env=None, commands=None):
        result = self.invoke(CMAKE.parent / "ctest", "--test-dir", build, "--show-only=json-v1",
                             env=env, commands=commands)
        return {test["name"]: test for test in json.loads(result)["tests"]}

    def configured_tests(self, build, env=None, commands=None):
        return set(self.configured_inventory(build, env, commands))


class BuildConfig(BuildCase):
    def test_native_gate_worker_validation(self):
        bin_dir = self.tmp / "test tools"
        bin_dir.mkdir()
        for command, script in (
                ("uname", "echo 'Darwin arm64'"),
                ("make", "printf '%s\\n' \"$CTEST_PARALLEL_LEVEL\" > \"$FORGE_WORKER_PROBE\"\nexit 42")):
            tool = bin_dir / command
            tool.write_text(f"#!/bin/sh\n{script}\n")
            tool.chmod(0o755)
        probe = self.tmp / "workers"
        build_root = self.tmp / "build"
        env = dict(self.env, PATH=str(bin_dir) + os.pathsep + self.env["PATH"],
                   BUILD_ROOT=str(build_root), FORGE_TEST_RUN_ID="worker-validation", FORGE_WORKER_PROBE=str(probe))
        for key in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"):
            env.pop(key, None)
        gate = SOURCE / "tools/test-forge.sh"
        for workers in ("0", "00", "000", "01", "003", "-1", "+1", "1.5", " ", "\t", "1 ", " 1", "1\n",
                        "a", "1x", "１", "2147483648", "4294967296", "9" * 50):
            for mode in ("--native", "--native-dev", "--native-sanitize", "--native-presets", "--all"):
                with self.subTest(workers=workers, mode=mode):
                    process = subprocess.run([gate, mode], env=dict(env, CTEST_PARALLEL_LEVEL=workers),
                                             capture_output=True, text=True)
                    self.assertEqual(process.returncode, 2, process.stderr)
                    self.assertIn("CTEST_PARALLEL_LEVEL", process.stderr)
                    self.assertFalse(probe.exists())
                    self.assertFalse(build_root.exists())
        for workers in (None, "", "1", "2", "3", "4", "2147483647"):
            with self.subTest(workers=workers):
                if workers is None:
                    env.pop("CTEST_PARALLEL_LEVEL", None)
                else:
                    env["CTEST_PARALLEL_LEVEL"] = workers
                process = subprocess.run([gate, "--native-dev"], env=env, capture_output=True, text=True)
                self.assertEqual(process.returncode, 42, process.stderr)
                self.assertEqual(probe.read_text().strip(), workers or "1")
                probe.unlink()

    def test_nested_worker_environment(self):
        for key, value in child_concurrency(os.environ).items():
            self.assertEqual(self.env[key], value)
        probe = self.tmp / "probe"
        probe.write_text('#!/bin/sh\nprintf "%s %s\\n" "$CMAKE_BUILD_PARALLEL_LEVEL" "$CTEST_PARALLEL_LEVEL"\n')
        probe.chmod(0o755)
        (self.tmp / "Makefile").write_text("check:\n\t@./probe\n")
        for requested, expected in (("", BUILD_SLOTS), ("1", "1"), ("3", BUILD_SLOTS), ("04", BUILD_SLOTS)):
            with self.subTest(requested=requested):
                parent = dict(self.env, CMAKE_BUILD_PARALLEL_LEVEL=requested, CTEST_PARALLEL_LEVEL="3")
                env = parent | child_concurrency(parent)
                self.assertEqual(self.invoke(probe, env=env).strip(), f"{expected} 1")
                self.assertEqual(self.invoke("make", "check", cwd=self.tmp, env=env).strip(), f"{expected} 1")

    def test_fixture_metadata_isolation(self):
        from unittest.mock import patch
        from native_inputs import FixtureMetadata
        fixture = self.tmp / "input.exe"
        fixture.write_bytes(b"original")
        metadata = FixtureMetadata(self.tmp, "producer")
        report = json.dumps({"modules": [{"sections": [{"name": ".text"}]}]}).encode()
        with patch("native_inputs.subprocess.check_output", return_value=report) as inspect:
            data, header = metadata.read(fixture)
            header["sections"].clear()
            self.assertEqual(data, b"original")
            self.assertEqual(metadata.read(fixture)[1]["sections"], [{"name": ".text"}])
            self.assertEqual(inspect.call_count, 1)
            fixture.write_bytes(b"changed!")
            inspect.side_effect = subprocess.CalledProcessError(1, "inspect")
            with self.assertRaises(subprocess.CalledProcessError):
                metadata.read(fixture)
            inspect.side_effect = None
            self.assertEqual(metadata.read(fixture)[0], b"changed!")
            scratch = self.tmp / "private" / fixture.name
            scratch.parent.mkdir()
            scratch.write_bytes(data)
            metadata.read(scratch)
            metadata.read(scratch)
            self.assertEqual(inspect.call_count, 5)

    @unittest.skipUnless(sys.platform == "darwin" and os.environ.get("FORGE_TEST_CCACHE"), "requires parent ccache")
    def test_nested_compiler_cache_inputs(self):
        cache = self.build_environment()["CMAKE_CXX_COMPILER_LAUNCHER"]
        env = {key: value for key, value in self.env.items() if not key.startswith("CCACHE_")}
        config = self.tmp / "ccache.conf"
        config.touch()
        env.update(CCACHE_DIR=str(self.tmp / "cache"), CCACHE_CONFIGPATH=str(config), CCACHE_COMPILERCHECK="content")
        compiler = self.invoke("xcrun", "--find", "clang++").strip()
        source, header, obj = (self.tmp / name for name in ("probe.cpp", "value.h", "probe.o"))
        source.write_text('#include "value.h"\nint probe(int* p) { return *p + value; }\n')
        header.write_text("constexpr int value = 1;\n")
        command = (cache, compiler, "-g", f"-fdebug-compilation-dir={self.tmp}", "-c", source, "-o", obj)
        self.invoke(*command, env=env)
        original = obj.read_bytes()
        obj.unlink()
        second_tree = self.tmp / "second tree"
        second_tree.mkdir()
        self.invoke(*command, cwd=second_tree, env=env)
        self.assertEqual(obj.read_bytes(), original)
        dwarf = self.invoke("xcrun", "dwarfdump", "--debug-info", obj)
        self.assertRegex(dwarf, rf'DW_AT_comp_dir\s+\("{re.escape(str(self.tmp))}"\)')
        stats = dict(line.split() for line in self.invoke(cache, "--print-stats", env=env).splitlines())
        self.assertGreater(int(stats["direct_cache_hit"]) + int(stats["preprocessed_cache_hit"]), 0)
        header.write_text('#error "modified header"\n')
        self.assertIn("modified header", self.invoke(*command, env=env, success=False))
        header.write_text("constexpr int value = 2;\n")
        self.invoke(*command, env=env)
        self.assertNotEqual(obj.read_bytes(), original)
        self.assertNotIn("___asan_init", self.invoke("nm", "-u", obj))
        self.invoke(*command, "-fsanitize=address,undefined", env=env)
        self.assertIn("___asan_init", self.invoke("nm", "-u", obj))

        source.write_text('int probe(int* p) { return *p + 42; }\n')
        for minimum in ("11.0", "12.0"):
            self.invoke(*command, "-arch", "arm64", f"-mmacosx-version-min={minimum}", env=env)
            self.assertRegex(self.invoke("xcrun", "vtool", "-show-build", obj), rf"\bminos\s+{re.escape(minimum)}\b")

        source.write_text('#include <forge_cache_probe.h>\nint probe(int* p) { return *p + sdkValue; }\n')
        objects = []
        for value in (1, 2):
            sysroot = self.tmp / f"sdk{value}"
            include = sysroot / "usr/include"
            include.mkdir(parents=True)
            (include / "forge_cache_probe.h").write_text(f"constexpr int sdkValue = {value};\n")
            self.invoke(*command, "-isysroot", sysroot, env=env)
            objects.append(obj.read_bytes())
        self.assertNotEqual(objects[0], objects[1])
        source.write_text('#include <forge_cache_probe.h>\nint probe(int* p) { return *p + sdkValue + 1; }\n')
        self.invoke(*command, "-isysroot", sysroot, env=env)
        self.assertNotEqual(obj.read_bytes(), objects[-1])

    def test_native_qualification_evidence(self):
        self.invoke(sys.executable, "-B", SOURCE / "tests/integration/test_qualify_native_ctest.py")
        self.invoke(sys.executable, "-B", SOURCE / "tests/integration/test_process_inventory.py")

    @unittest.skipUnless(sys.platform == "darwin" and platform.machine() == "arm64", "requires native Apple Silicon")
    def test_runtime_benchmark_and_sleep_adapter_with_unity_and_ipo(self):
        self.env = self.build_environment(unmanaged=True)
        build = self.tmp / "unity"
        self.invoke(CMAKE, "-S", SOURCE, "-B", build, "-DFORGE_RUNTIME_ONLY=ON",
                    "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_OSX_ARCHITECTURES=arm64",
                    "-DCMAKE_UNITY_BUILD=ON", "-DCMAKE_INTERPROCEDURAL_OPTIMIZATION_RELEASE=ON")
        self.invoke(CMAKE, "--build", build, "--target", "runtime_benchmark", "runtime_sleep_adapter")
        self.invoke(CMAKE.parent / "ctest", "--test-dir", build, "--output-on-failure", "--no-tests=error",
                    "-R", "^runtime_sleep_adapter$")
        benchmark = build / "tests/runtime_benchmark"
        self.invoke(benchmark)
        disassembly = self.invoke("xcrun", "otool", "-tvV", benchmark)
        for symbol in (r"__Z\d+directSet\w*", r"__Z\d+directGet\w*",
                       "_forge_rt_set_last_error", "_forge_rt_get_last_error"):
            self.assertRegex(disassembly, rf"\bbl[ \t]+{symbol}\b")

    def test_runtime_only_without_compiler_packages(self):
        build = self.tmp / "standalone runtime"
        env = dict(self.build_environment(unmanaged=True, stable_debug_directory=sys.platform == "darwin"),
                   LLVM_CONFIG=str(self.tmp / "missing llvm-config"))
        # fixture_dir is <outer binary directory>/fixtures/$<CONFIG>.
        outer = Path(fixture_dir).parents[1 if CONFIG else 0]
        with runtime_diagnostics(build, outer / "Testing/Temporary") as commands:
            self.check_runtime_only(build, env, commands)

    def check_runtime_only(self, build, env, commands):
        invoke = partial(self.invoke, env=env, commands=commands)
        configured_tests = partial(self.configured_tests, build, env, commands)
        invoke(CMAKE, "-S", SOURCE, "-B", build, "-DFORGE_RUNTIME_ONLY=ON",
               "-DCMAKE_DISABLE_FIND_PACKAGE_LLVM=TRUE", "-DCMAKE_DISABLE_FIND_PACKAGE_CLI11=TRUE",
               "-DCMAKE_DISABLE_FIND_PACKAGE_Python3=TRUE", "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON",
               "-DBUILD_TESTING=ON", f"-DCMAKE_BUILD_TYPE={CONFIG}")
        # No managed toolchain or installed compiler package may leak into the public interface.
        self.assertNotIn("CMAKE_TOOLCHAIN_FILE", read_cache(build))
        entries = json.loads((build / "compile_commands.json").read_text())
        for entry in entries:
            self.assertNotIn(str(SOURCE / "compiler"), entry["command"])
            self.assertNotIn(str(SOURCE / "cli"), entry["command"])
            self.assertNotIn(str(LLVM_BIN.parent / "include"), entry["command"])

        ctest = CMAKE.parent / "ctest"
        invoke(CMAKE, "--build", build)
        self.assertTrue((build / "libforge_runtime.a").is_file())
        native_tests = {"runtime_contract", "runtime_process_admission", "runtime_memory_qualification",
                        "runtime_reservation", "runtime_sleep_adapter", "runtime_host_output",
                        "runtime_startup_contract", "runtime_c_smoke"}
        self.assertEqual(configured_tests(), native_tests)
        invoke(ctest, "--test-dir", build, "--output-on-failure", "--no-tests=error")

        if sys.platform == "darwin":
            invoke("/bin/sh", "-c", 'exec "$1" 0<&-', "sh", build / "tests/runtime_contract")
            invoke("/bin/sh", "-c", 'exec "$1" 2>&-', "sh", build / "tests/runtime_contract")

        if sys.platform == "darwin" and platform.machine() == "arm64":
            # Supply just the two optional tools while LLVM package discovery remains disabled.
            bin_dir = self.tmp / "ir tools"
            bin_dir.mkdir()
            (bin_dir / "opt").symlink_to(LLVM_BIN / "opt")
            partial_output = invoke(CMAKE, "-S", SOURCE, "-B", build, f"-DFORGE_RUNTIME_IR_TOOLS_DIR={bin_dir}")
            self.assertIn("Omitting optional ARM64 tests", partial_output)
            self.assertEqual(configured_tests(), native_tests)

            expected = native_tests
            if WITH_RUNTIME_IR == "1":
                (bin_dir / "llc").symlink_to(LLVM_BIN / "llc")
                expected = native_tests | {"runtime_ir_smoke"}
            invoke(CMAKE, "-S", SOURCE, "-B", build, "-DFORGE_ENABLE_SANITIZERS=ON")
            invoke(CMAKE, "--build", build)
            self.assertEqual(configured_tests(), expected)
            invoke(ctest, "--test-dir", build, "--output-on-failure", "--no-tests=error")
            entries = json.loads((build / "compile_commands.json").read_text())
            for entry in entries:
                self.assertIn("-fsanitize=address,undefined", entry["command"])

    def test_runtime_only_failure_log(self):
        logs = self.tmp / "outer/Testing/Temporary"
        with tempfile.TemporaryDirectory(dir=self.tmp) as root:
            build = Path(root)
            (build / "CMakeCache.txt").write_text("FORGE_ENABLE_SANITIZERS:BOOL=ON\nUNRELATED:STRING=private\n")
            (build / "compile_commands.json").write_text("[]")
            (build / "tests").mkdir()
            probe = build / "tests/runtime_contract"
            probe.write_text('#!/bin/sh\necho failed-predicate >&2\nexit 17\n')
            probe.chmod(0o755)
            digest = hashlib.sha256(probe.read_bytes()).hexdigest()
            (build / "CTestTestfile.cmake").write_text(f'add_test(runtime_contract "{probe}")\n')
            with redirect_stderr(StringIO()), self.assertRaisesRegex(AssertionError, "failed-predicate"):
                with runtime_diagnostics(build, logs) as commands:
                    self.assertEqual(self.configured_tests(build, commands=commands), {"runtime_contract"})
                    self.invoke(CMAKE.parent / "ctest", "--test-dir", build, "--output-on-failure", "--no-tests=error",
                                commands=commands)
            original = (build / "Testing/Temporary/LastTest.log").read_bytes()

        self.assertFalse(build.exists())
        log, = logs.glob("runtime-only-*.log")
        receipt = json.loads(log.read_text())
        inventory, result = receipt["commands"]
        self.assertEqual(json.loads(inventory["stdout"])["tests"][0]["command"], [str(probe)])
        self.assertNotEqual(result["returncode"], 0)
        self.assertIn("failed-predicate", result["stdout"] + result["stderr"])
        self.assertEqual(receipt["files"]["Testing/Temporary/LastTest.log"].encode(), original)
        self.assertEqual(receipt["files"]["compile_commands.json"], "[]")
        self.assertEqual(receipt["cache"], {"FORGE_ENABLE_SANITIZERS": "ON"})
        self.assertEqual(receipt["executable_sha256"], {"tests/runtime_contract": digest})

    def test_runtime_only_incomplete_diagnostics(self):
        logs = self.tmp / "logs"
        build = self.tmp / "incomplete"
        with runtime_diagnostics(build, logs):
            pass
        self.assertFalse(logs.exists())
        (build / "compile_commands.json").mkdir(parents=True)
        (build / "Testing/Temporary").mkdir(parents=True)
        (build / "Testing/Temporary/LastTest.log").write_bytes(b"partial\xff")
        with redirect_stderr(StringIO()), self.assertRaises(FileNotFoundError):
            with runtime_diagnostics(build, logs) as commands:
                self.invoke(build / "ctest", commands=commands)
        log, = logs.glob("runtime-only-*.log")
        receipt = json.loads(log.read_text())
        self.assertEqual(set(receipt["read_errors"]), {"CMakeCache.txt", "compile_commands.json"})
        self.assertEqual(receipt["files"]["Testing/Temporary/LastTest.log"].encode(errors="surrogateescape"),
                         b"partial\xff")
        self.assertIsNone(receipt["commands"][0]["returncode"])
        self.assertNotIn("stdout", receipt["commands"][0])
        with redirect_stderr(StringIO()) as stderr, self.assertRaisesRegex(AssertionError, "original failure"):
            with runtime_diagnostics(build, log):
                self.fail("original failure")
        self.assertIn("Cannot retain", stderr.getvalue())

    def test_in_source_configure_preserves_makefile(self):
        for name, command in [("make", ["make", "configure", "BUILD_DIR=."]),
                              ("cmake", [CMAKE, "-S", ".", "-B", "."])]:
            with self.subTest(command=name):
                src = self.tmp / name
                self.copy_build_files(src)
                output = self.invoke(*command, cwd=src, success=False)
                self.assertRegex(output.lower(), r"out.of.source|source (directory|tree|or output root)")
                self.assertEqual((src / "Makefile").read_bytes(), (SOURCE / "Makefile").read_bytes())

    def test_container_directory_is_rejected(self):
        src = self.tmp / "source"
        self.copy_build_files(src)
        output = self.invoke(CMAKE, "-S", src, "-B", src / "build", success=False)
        self.assertIn("build", output)
        self.assertRegex(output.lower(), r"container|reserved|preset")

    def test_unprovisioned_cli_ignores_global_package(self):
        decoy = self.tmp / "global package"
        decoy.mkdir()
        (decoy / "CLI11Config.cmake").write_text('message(FATAL_ERROR "Global CLI11 loaded")\n')
        output = self.invoke(CMAKE, "-S", SOURCE, "-B", self.tmp / "cli", f"-DLLVM_DIR={LLVM_DIR}",
                             "-DBUILD_TESTING=OFF", f"-DCLI11_DIR={decoy}", success=False)
        self.assertIn("provision", output.lower())
        self.assertNotIn("Global CLI11 loaded", output)

    def run_configure(self, *options, env=None):
        return subprocess.run([CMAKE, "-S", SOURCE, "-B", self.tmp / "configure", "-DFORGE_BUILD_CLI=OFF", *options],
                              env=env or self.env, capture_output=True, text=True)

    def test_config_selector_and_invalid_explicit_package(self):
        selected = self.run_configure("-DBUILD_TESTING=OFF", f"-DLLVM_CONFIG={LLVM_BIN / 'llvm-config'}")
        self.assertEqual(selected.returncode, 0, selected.stderr)
        self.assertIn(f"at {LLVM_DIR}", selected.stdout)
        failed = self.run_configure(f"-DLLVM_DIR={self.tmp / 'absent'}")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("Invalid LLVM_DIR", " ".join(failed.stderr.split()))

    def test_core_and_harness_without_cli(self):
        self.env = self.build_environment()
        build = self.tmp / "core"
        self.invoke(CMAKE, "-S", SOURCE, "-B", build, f"-DLLVM_DIR={LLVM_DIR}", "-DBUILD_TESTING=ON",
                    "-DFORGE_BUILD_CLI=OFF", "-DCMAKE_DISABLE_FIND_PACKAGE_CLI11=TRUE")
        targets = self.invoke(CMAKE, "--build", build, "--target", "help").split()
        self.assertNotIn("forge", targets)
        self.assertIn("forge_core", targets)
        self.invoke(CMAKE, "--build", build, "--target", "forge_native_harness", "lift_command",
                    "executable_contract", "target_contract")
        self.assertFalse((build / "libforge_runtime.a").exists())
        self.invoke(CMAKE.parent / "ctest", "--test-dir", build, "-R",
                    "^(lift_command|executable_contract|executable_object|target_contract|native_archive_contract)$",
                    "--output-on-failure", "--no-tests=error")
        names = self.configured_tests(build)
        self.assertTrue({"fixtures", "input_lifetime", "recovery_contract", "lift_contract",
                         "lift_command", "build_config", "executable_contract", "target_contract",
                         "native_archive_contract", "runtime_host_output", "runtime_startup_contract"} <= names)
        if WITH_CLI == "1":
            self.assertIn("executable_object", names)
        self.assertFalse({"cli", "codegen", "native", "differential", "build_provisioning",
                          "executable_readiness", "native_executable", "native_console"} & names)

    @unittest.skipUnless(WITH_CLI == "1", "requires a CLI-enabled parent toolchain")
    def test_cli_selection_follows_the_toolchain(self):
        conflicts = (("-DFORGE_BUILD_CLI=OFF", "with_cli"),
                     ("-DFORGE_RUNTIME_ONLY=ON", "FORGE_RUNTIME_ONLY requires a separate build directory"))
        for index, (option, reason) in enumerate(conflicts):
            with self.subTest(option=option):
                output = self.invoke(CMAKE, "-S", SOURCE, "-B", self.tmp / f"conflict {index}", "-G", GENERATOR,
                                     f"-DCMAKE_TOOLCHAIN_FILE={TOOLCHAIN}", f"-DCMAKE_BUILD_TYPE={CONFIG}",
                                     f"-DLLVM_DIR={LLVM_DIR}", option, success=False)
                self.assertIn(reason, " ".join(output.split()))

    def test_runtime_only_rejects_named_preset_before_provisioning(self):
        build = self.tmp / "not provisioned"
        output = self.invoke(CMAKE, "--preset", "dev", "-B", build, "-DFORGE_RUNTIME_ONLY=ON", success=False)
        self.assertIn("FORGE_RUNTIME_ONLY", output)
        self.assertEqual(read_cache(build)["FORGE_RUNTIME_ONLY"], "OFF")

    def test_rejects_unsupported_package(self):
        package = self.tmp / "old"
        package.mkdir()
        (package / "LLVMConfig.cmake").write_text('set(LLVM_PACKAGE_VERSION "17.0.6")\n')
        failed = self.run_configure(f"-DLLVM_DIR={package}")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("requires stable LLVM 23.x", failed.stderr)
        self.assertIn("17.0.6", failed.stderr)

    def test_conflicting_selectors(self):
        other = self.tmp / "other"
        other.mkdir()
        (other / "LLVMConfig.cmake").touch()
        env = dict(self.env, LLVM_CONFIG=str(LLVM_BIN / "llvm-config"))
        for command in ([CMAKE, "-S", SOURCE, "-B", self.tmp / "configure", "-DFORGE_BUILD_CLI=OFF", f"-DLLVM_DIR={other}"],
                        ["make", "format-check", f"LLVM_DIR={other}"]):
            with self.subTest(command=command[0]):
                failed = subprocess.run(command, env=env, cwd=SOURCE, capture_output=True, text=True)
                self.assertNotEqual(failed.returncode, 0)
                self.assertIn("Conflicting LLVM_DIR", " ".join(failed.stderr.split()))

    def test_rejects_unrelated_explicit_tool(self):
        decoy = self.tmp / "llvm-mc"
        decoy.write_text("#!/bin/sh\nexit 0\n")
        decoy.chmod(0o755)
        failed = self.run_configure(f"-DLLVM_DIR={LLVM_DIR}", f"-Dllvm-mc:FILEPATH={decoy}")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("Conflicting llvm-mc", " ".join(failed.stderr.split()))

    def llvm_package_with_tools(self, *names):
        # Wrap the real package so it advertises only the selected tools.
        package = self.tmp / "package"
        package.mkdir()
        tools = self.tmp / "bin"
        tools.mkdir()
        (package / "LLVMConfig.cmake").write_text(
            f"include([[{LLVM_DIR}/LLVMConfig.cmake]])\nset(LLVM_TOOLS_BINARY_DIR [[{tools}]])\n")
        config = tools / "llvm-config"
        config.write_text(f'#!/bin/sh\nif [ "$1" = --bindir ]; then dirname "$0"; '
                          f'else exec "{LLVM_BIN / "llvm-config"}" "$@"; fi\n')
        config.chmod(0o755)
        for name in names:
            (tools / name).symlink_to(LLVM_BIN / name)
        return package, tools

    def test_core_abi_observation_requires_only_selected_clang(self):
        package, tools = self.llvm_package_with_tools("clang")
        env = dict(self.env, PATH=str(LLVM_BIN) + os.pathsep + self.env["PATH"])
        configured = self.run_configure(f"-DLLVM_DIR={package}", "-DBUILD_TESTING=OFF", env=env)
        self.assertEqual(configured.returncode, 0, configured.stdout + configured.stderr)
        cache = read_cache(self.tmp / "configure")
        self.assertEqual(Path(cache["clang"]), tools / "clang")
        observation = self.tmp / "configure/compiler/native-abi.ll"
        self.assertIn("@forge_native_layout_forge_rt_artifact", observation.read_text())
        # These consumers are disabled. Their missing selected-package tools
        # must not turn into new compiler-core requirements or PATH selections.
        for tool in ("opt", "llc", "llvm-ar", "llvm-mc", "lld-link", "llvm-dlltool"):
            self.assertFalse((tools / tool).exists())
            self.assertNotIn(tool, cache)

    def test_missing_abi_clang_ignores_path(self):
        package, tools = self.llvm_package_with_tools()
        env = dict(self.env, PATH=str(LLVM_BIN) + os.pathsep + self.env["PATH"])
        self.assertEqual(Path(shutil.which("clang", path=env["PATH"])), LLVM_BIN / "clang")
        failed = self.run_configure(f"-DLLVM_DIR={package}", "-DBUILD_TESTING=OFF", env=env)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("Missing required LLVM tool 'clang'", " ".join(failed.stderr.split()))
        self.assertFalse((tools / "clang").exists())
        self.assertFalse((self.tmp / "configure/compiler/native-abi.ll").exists())

    def test_rejects_unrelated_explicit_abi_clang(self):
        package, _ = self.llvm_package_with_tools("clang")
        other = self.tmp / "other clang"
        other.write_text(f'#!/bin/sh\nexec {shlex.quote(str(LLVM_BIN / "clang"))} "$@"\n')
        other.chmod(0o755)
        self.assertIn("clang version", self.invoke(other, "--version"))
        failed = self.run_configure(f"-DLLVM_DIR={package}", "-DBUILD_TESTING=OFF", f"-Dclang:FILEPATH={other}")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("Conflicting clang", " ".join(failed.stderr.split()))
        self.assertFalse((self.tmp / "configure/compiler/native-abi.ll").exists())

    def test_selected_clang_must_produce_target_abi_observation(self):
        package, tools = self.llvm_package_with_tools()
        clang = tools / "clang"
        # Run the actual selected compiler with an unavailable target. A real
        # compilation failure must retain the ABI-observation diagnostic.
        clang.write_text(f'#!/bin/sh\nexec {shlex.quote(str(LLVM_BIN / "clang"))} "$@" '
                         '--target=unknown-unknown-unknown\n')
        clang.chmod(0o755)
        self.assertIn("clang version", self.invoke(clang, "--version"))
        failed = self.run_configure(f"-DLLVM_DIR={package}", "-DBUILD_TESTING=OFF")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("Cannot independently observe the selected target's native ABI", " ".join(failed.stderr.split()))
        # The native observer supplies its resolved CPU. LLVM 23 rejects that
        # option for the unavailable target before diagnosing its triple.
        self.assertIn("unsupported option '-mcpu=' for target 'unknown-unknown-unknown'", failed.stderr)
        self.assertFalse((self.tmp / "configure/compiler/native-abi.ll").exists())

    def test_missing_differential_tool_ignores_path(self):
        if sys.platform != "darwin":
            self.skipTest("the differential harness configures on macOS")
        package, _ = self.llvm_package_with_tools("clang")
        env = dict(self.env, PATH=str(LLVM_BIN) + os.pathsep + self.env["PATH"])
        failed = self.run_configure(f"-DLLVM_DIR={package}", "-DBUILD_TESTING=OFF",
                                    f"-DFORGE_DIFFERENTIAL_IR={self.tmp / 'lift.ll'}", env=env)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("Missing required LLVM tool 'opt'", " ".join(failed.stderr.split()))

    def test_missing_archive_tool_ignores_path(self):
        package, _ = self.llvm_package_with_tools("llvm-mc", "lld-link", "llvm-dlltool", "clang")
        env = dict(self.env, PATH=str(LLVM_BIN) + os.pathsep + self.env["PATH"])
        failed = self.run_configure(f"-DLLVM_DIR={package}", "-DBUILD_TESTING=ON", env=env)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("Missing required LLVM tool 'llvm-ar'", " ".join(failed.stderr.split()))

    def test_core_runtime_ir_uses_optional_tools_from_selected_package(self):
        self.env = self.build_environment(unmanaged=True)
        package, tools = self.llvm_package_with_tools("llvm-mc", "lld-link", "llvm-dlltool", "clang", "llvm-ar")
        build = self.tmp / "core"
        env = dict(self.env, PATH=str(LLVM_BIN) + os.pathsep + self.env["PATH"])
        configure = (CMAKE, "-S", SOURCE, "-B", build, f"-DLLVM_DIR={package}",
                     "-DFORGE_BUILD_CLI=OFF", "-DBUILD_TESTING=ON")
        # This is a valid launcher chain, including a last executable named ccache.
        # Its arguments must never become separate environment entries in nested CTest.
        launcher = self.tmp / "ccache"
        launcher.symlink_to(shutil.which("env"))
        env["CMAKE_CXX_COMPILER_LAUNCHER"] = f"{shutil.which('env')};{launcher}"
        env["FORGE_TEST_CCACHE"] = str(self.tmp / "ambient launcher")
        self.invoke(*configure, env=env)
        inventory = self.configured_inventory(build, env)
        properties = {item["name"]: item["value"] for item in inventory["build_config"]["properties"]}
        self.assertEqual(properties["ENVIRONMENT"], ["FORGE_TEST_CCACHE="])
        partial = set(inventory)
        self.assertTrue({"lift_contract", "runtime_contract", "runtime_host_output", "runtime_startup_contract",
                         "runtime_c_smoke", "executable_contract", "target_contract", "native_archive_contract"} <= partial)
        self.assertFalse({"runtime_ir_smoke", "executable_object", "executable_readiness",
                          "native_executable", "native_console"} & partial)

        if WITH_RUNTIME_IR == "1":
            for name in ("opt", "llc"):
                (tools / name).symlink_to(LLVM_BIN / name)
            self.invoke(*configure, env=env)
            self.assertEqual(self.configured_tests(build, env), partial | {"runtime_ir_smoke"})
            self.invoke(CMAKE, "--build", build, "--target", "runtime_ir_smoke", env=env)
            self.invoke(CMAKE.parent / "ctest", "--test-dir", build, "-R", "^runtime_ir_smoke$",
                        "--output-on-failure", "--no-tests=error", env=env)

    def check_custom_output_locations(self, build):
        suffix = CONFIG if GENERATOR == "Xcode" else ""
        config = CONFIG.upper()
        archives = self.tmp / 'custom "archives"'
        archive_setting = str(archives)
        core_archives = archives
        if GENERATOR == "Xcode":
            # Xcode removes literal quotes from CMake's linker argument for libforge_core.
            # Exercise the quoted runtime archives that Forge itself consumes.
            core_archives = self.tmp / "core archives"
            archive_setting = f"$<IF:$<STREQUAL:$<TARGET_PROPERTY:NAME>,forge_core>,{core_archives},{archives}>/$<CONFIG>"
        cases = [
            (["-DCMAKE_RUNTIME_OUTPUT_DIRECTORY=bin", f"-DCMAKE_ARCHIVE_OUTPUT_DIRECTORY={archive_setting}"],
             build / "bin" / suffix, archives / suffix),
            ([f"-DCMAKE_RUNTIME_OUTPUT_DIRECTORY_{config}=config-bin",
              f"-DCMAKE_ARCHIVE_OUTPUT_DIRECTORY_{config}=config-lib"],
             build / "config-bin", build / "config-lib"),
            ([f"-DCMAKE_RUNTIME_OUTPUT_DIRECTORY_{config}=$<LOWER_CASE:$<CONFIG>>",
              f"-DCMAKE_ARCHIVE_OUTPUT_DIRECTORY_{config}=libraries/$<CONFIG>"],
             build / "cli" / CONFIG.lower(), build / "libraries" / CONFIG),
            (["-UCMAKE_RUNTIME_OUTPUT_DIRECTORY*", "-UCMAKE_ARCHIVE_OUTPUT_DIRECTORY*",
              "-DEXECUTABLE_OUTPUT_PATH=legacy/bin/$<CONFIG>", "-DLIBRARY_OUTPUT_PATH=legacy/lib/$<CONFIG>"],
             build / "legacy/bin/$<CONFIG>" / suffix, build / "legacy/lib/$<CONFIG>" / suffix),
        ]
        for options, bin_dir, lib_dir in cases:
            with self.subTest(output_options=options):
                self.invoke(CMAKE, "-S", SOURCE, "-B", build, *options)
                self.invoke(CMAKE, "--build", build, "--config", CONFIG, "--target", "forge")
                core_dir = core_archives / suffix if lib_dir == archives / suffix else lib_dir
                for product in (bin_dir / "forge", core_dir / "libforge_core.a",
                                lib_dir / "libforge_startup.a", lib_dir / "libforge_runtime.a"):
                    self.assertTrue(product.is_file(), product)
                if sys.platform == "darwin" and platform.machine() == "arm64":
                    program = self.tmp / "translated"
                    compile_guest = (bin_dir / "forge", "lift", Path(fixture_dir) / "executable-return.exe",
                                     "--executable", "--output", program)
                    self.invoke(*compile_guest)
                    result = subprocess.run([program], capture_output=True)
                    self.assertEqual((result.returncode, result.stdout, result.stderr), (42, b"", b""))
                    # A stale CLI could have linked the archive from a previous configuration.
                    for archive in (lib_dir / "libforge_runtime.a", lib_dir / "libforge_startup.a"):
                        archive.unlink()
                        self.assertIn(str(archive), self.invoke(*compile_guest, success=False))

    @unittest.skipUnless(WITH_CLI == "1", "requires a provisioned CLI")
    def test_fresh_cli_and_external_database(self):
        self.env = self.build_environment(stable_debug_directory=True)
        if self.env.get("CMAKE_CXX_COMPILER_LAUNCHER"):
            # Always preprocess the decoy header search.
            self.env["CCACHE_NODIRECT"] = "1"
        # Model an LLVM installation that exports a shared include root containing another CLI11.
        package = self.tmp / "llvm package"
        headers = package / "include" / "CLI"
        headers.mkdir(parents=True)
        (headers / "CLI.hpp").write_text('#error "Global CLI11 header loaded"\n')
        (package / "LLVMConfig.cmake").write_text(
            f"include([[{LLVM_DIR}/LLVMConfig.cmake]])\nlist(APPEND LLVM_INCLUDE_DIRS [[{headers.parent}]])\n")
        options = [f"-DLLVM_DIR={package}", f"-DCMAKE_TOOLCHAIN_FILE={TOOLCHAIN}", "-DBUILD_TESTING=OFF"]
        if GENERATOR == "Xcode":
            # Xcode does not export compile_commands.json. Its lint workflow uses the lint preset.
            build = self.tmp / "ide build"
            self.invoke(CMAKE, "-G", GENERATOR, "-S", SOURCE, "-B", build, *options)
            self.invoke(CMAKE, "--build", build, "--config", CONFIG, "--target", "forge")
            self.assertTrue((build / CONFIG / "forge").is_file())
            self.assertTrue((build / CONFIG / "libforge_core.a").is_file())
            self.check_custom_output_locations(build)
            return
        build = self.tmp / "analysis build"
        self.invoke(CMAKE, "-S", SOURCE, "-B", build, *options, f"-DCMAKE_BUILD_TYPE={CONFIG}",
                    "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON")
        database = build / "compile_commands.json"
        contents = database.read_bytes()
        entries = json.loads(contents)
        harness = SOURCE / "tests/support/native_harness.cpp"
        self.assertIn(str(harness), [e["file"] for e in entries])
        self.assertIn(str(SOURCE / "tests/support/register_state.cpp"), [e["file"] for e in entries])
        self.assertIn(str(SOURCE / "tests/unit/integer.cpp"), [e["file"] for e in entries])
        self.invoke(CMAKE, "--build", build)
        self.assertTrue((build / "forge").is_file())
        self.assertTrue((build / "libforge_core.a").is_file())
        self.assertFalse((build / "tests/integer_semantics").exists())
        self.assertFalse(list(build.rglob("register_state.cpp.o")))
        if read_cache(build)["FORGE_CONAN_PRESET"] == "sanitize":
            parsing = next(e for e in entries if e["file"] == str(SOURCE / "cli/src/parsing.cpp"))
            self.assertIn("-fsanitize=address,undefined", parsing["command"])
            self.assertIn("-fsanitize=address,undefined", (build / "cli/CMakeFiles/forge.dir/link.txt").read_text())
            failed = self.invoke(CMAKE, "-S", SOURCE, "-B", self.tmp / "unsanitized", *options,
                                 f"-DCMAKE_BUILD_TYPE={CONFIG}", "-DFORGE_ENABLE_SANITIZERS=OFF", success=False)
            self.assertIn("FORGE_ENABLE_SANITIZERS conflicts", failed)

        # Exercise the wrapper even on machines without clang-tidy.
        config = self.tmp / "llvm-config"
        config.write_text(f'#!/bin/sh\nif [ "$1" = --bindir ]; then dirname "$0"; '
                          f'else exec "{LLVM_BIN / "llvm-config"}" "$@"; fi\n')
        config.chmod(0o755)
        tidy = self.tmp / "clang-tidy"
        tidy.write_text('#!/bin/sh\ncase "$1" in\n'
                        '  --version) echo "LLVM version 23.1.5" ;;\n'
                        '  *) for arg do case "$arg" in --checks=-readability-*) '
                        'printf "%s\\n" "$@" ;; esac; done ;;\n'
                        'esac\n')
        tidy.chmod(0o755)
        command = ["make", "lint", f"LLVM_CONFIG={config}", f"LINT_DATABASE={database}"]
        env = dict(self.env, FORGE_STYLE_BASE="HEAD", FORGE_LINT_JOBS="1")
        completed = subprocess.run(command, cwd=SOURCE, env=env, check=True, capture_output=True, text=True)
        args = completed.stdout.splitlines()
        self.assertEqual(args.count("-p"), args.count(str(build)))
        expected = self.invoke(sys.executable, "-B", "cmake/style.py", "native-sources").splitlines()
        self.assertEqual(args.count("-p"), len(expected))
        self.assertTrue(any(arg.startswith("--vfsoverlay=") for arg in args))
        self.assertCountEqual([arg for arg in args if arg.endswith((".cpp", ".c"))], expected)
        self.assertEqual(database.read_bytes(), contents)

        for missing in (harness, SOURCE / "cli/src/parsing.cpp", SOURCE / "compiler/src/pe/pe.cpp",
                        SOURCE / "runtime/src/core/runtime.cpp", SOURCE / "tests/integration/runtime_smoke.c",
                        SOURCE / "tests/unit/integer.cpp"):
            with self.subTest(missing=missing):
                database.write_text(json.dumps([e for e in entries if e["file"] != str(missing)]))
                failed = subprocess.run(command, cwd=SOURCE, env=self.env, capture_output=True, text=True)
                self.assertNotEqual(failed.returncode, 0)
                self.assertIn("Missing first-party compile commands", failed.stderr)
                self.assertIn(str(missing), failed.stderr)

        self.check_custom_output_locations(build)


class Provisioning(BuildCase):
    def test_cache_only_rejects_missing_package(self):
        # An empty, private cache leaves existing packages and configured remotes untouched.
        env = dict(self.env, CONAN_HOME=str(self.tmp / "empty cache"))
        args = ("make", "provision", "CACHE_ONLY=1", "PRESET=dev", f"BUILD_DIR={self.tmp / 'cold build'}")
        output = self.invoke(*args, env=env, success=False)
        self.assertIn("cli11/", output.lower())
        self.assertRegex(output.lower(), r"not (found|in cache)|missing|unable to find")
        self.assertNotIn("connecting to remote", output.lower())
        # Restore only the locked recipe; a build-allowed install could now manufacture a binary.
        revision = next(ref.split("%")[0] for ref in json.loads((SOURCE / "conan.lock").read_text())["requires"]
                        if ref.startswith("cli11/"))
        archive = self.tmp / "recipe.tgz"
        self.invoke("conan", "cache", "save", revision, "--file", archive)
        self.invoke("conan", "cache", "restore", archive, env=env)
        output = self.invoke(*args, env=env, success=False)
        self.assertIn("missing binary", output.lower())
        self.assertNotIn("connecting to remote", output.lower())

    def test_empty_cache_can_provision_core(self):
        root = self.tmp / "custom output root"
        env = dict(self.env, CONAN_HOME=str(self.tmp / "core cache"))
        self.invoke("make", "provision", f"BUILD_ROOT={root}", "PRESET=dev", "WITH_CLI=OFF", "CACHE_ONLY=1", env=env)
        self.invoke("make", "configure", f"BUILD_ROOT={root}", f"LLVM_DIR={LLVM_DIR}", env=env)
        directory = root / "dev"
        self.assertFalse((directory / "conan/CLI11Config.cmake").exists())
        self.assertFalse((root / "CMakeCache.txt").exists())
        self.assertNotIn("forge", self.invoke(CMAKE, "--build", directory, "--target", "help", env=env).split())
        output = self.invoke("make", "configure", f"BUILD_ROOT={root}", "WITH_CLI=ON", env=env, success=False)
        self.assertIn("WITH_CLI", output)

    def test_provision_repairs_first_configure_and_respects_exact_directory(self):
        tree = self.tmp / "new ASan tree"
        exact = f"BUILD_DIR={tree}"
        output = self.invoke(CMAKE, "--preset", "sanitize", "-B", tree, success=False)
        self.assertIn("make provision PRESET=sanitize", " ".join(output.split()))
        (tree / "conan").mkdir()
        foreign_config = tree / "conan/CLI11Config.cmake"
        foreign_config.write_text("existing local configuration")
        output = self.invoke("make", "provision", exact, "CACHE_ONLY=1", success=False)
        self.assertIn(str(foreign_config.parent), output)
        self.assertEqual(foreign_config.read_text(), "existing local configuration")
        self.assertEqual(list(foreign_config.parent.iterdir()), [foreign_config])
        foreign_config.unlink()
        self.invoke("make", "provision", exact, "CACHE_ONLY=1")
        self.invoke("make", "configure", exact, f"LLVM_DIR={LLVM_DIR}")
        self.assertEqual(read_cache(tree)["FORGE_CONFIGURED_PRESET"], "sanitize")

        original = (tree / "CMakeCache.txt").read_bytes()
        other = self.tmp / "another directory"
        for option in ("CONFIG=Debug", "PRESET=dev", f'CMAKE_ARGS=-B "{other}"',
                       "CMAKE_ARGS=-DFORGE_BUILD_CLI=OFF", "CMAKE_ARGS=-D FORGE_BUILD_CLI:BOOL=OFF",
                       "CMAKE_ARGS=-DFORGE_ENABLE_SANITIZERS:BOOL=OFF", "CMAKE_ARGS=-D FORGE_ENABLE_SANITIZERS=OFF",
                       "CMAKE_ARGS=-DFORGE_RUNTIME_ONLY=ON", "CMAKE_ARGS=-D FORGE_RUNTIME_ONLY:BOOL=ON"):
            with self.subTest(option=option):
                self.invoke("make", "configure", exact, option, success=False)
                self.assertEqual(original, (tree / "CMakeCache.txt").read_bytes())
        self.assertFalse(other.exists())
        expected_tests = self.configured_tests(tree)
        self.assertIn("cli", expected_tests)
        failure = self.invoke(CMAKE, "-S", SOURCE, "-B", tree, "-DFORGE_RUNTIME_ONLY=ON", success=False)
        self.assertIn("FORGE_RUNTIME_ONLY", failure)
        self.assertEqual(read_cache(tree)["FORGE_RUNTIME_ONLY"], "OFF")
        self.invoke(CMAKE, "-S", SOURCE, "-B", tree)
        self.assertEqual(self.configured_tests(tree), expected_tests)
        self.invoke("make", "configure", exact)

        note = tree / "conan" / "local-note.txt"
        note.write_text("retained")
        (tree / "conan/conan_toolchain.cmake").unlink()
        self.invoke("make", "provision", exact, "CACHE_ONLY=1")
        self.assertEqual(note.read_text(), "retained")
        self.invoke("make", "clean", f"BUILD_DIR={other}")
        self.assertFalse(other.exists())

    def test_cached_llvm_and_build_type(self):
        root = self.tmp / "external output"
        build = root / "dev"
        self.invoke("make", "provision", f"BUILD_DIR={build}", "PRESET=release", "CACHE_ONLY=1")
        for action in ("provision", "configure", "clean"):
            with self.subTest(action=action):
                output = self.invoke("make", action, f"BUILD_ROOT={root}", "CACHE_ONLY=1", success=False)
                self.assertIn("PRESET=release", output)
                self.assertFalse((build / "CMakeCache.txt").exists())
        package = self.tmp / "llvm package"
        package.mkdir()
        (package / "LLVMConfig.cmake").write_text(f"include([[{LLVM_DIR}/LLVMConfig.cmake]])\n")

        def configure(*options):
            self.invoke("make", "configure", f"BUILD_DIR={build}", *options)
            return read_cache(build)

        cache = configure(f"LLVM_DIR={package}")
        self.assertEqual(cache["FORGE_CONFIGURED_PRESET"], "release")
        readobj = cache["llvm-readobj"]
        pinned = self.tmp / "pinned-readobj"
        pinned.symlink_to(readobj)
        cache = configure(f'CMAKE_ARGS="-Dllvm-readobj:FILEPATH={pinned}"')
        self.assertEqual(cache["LLVM_DIR"], str(package))
        self.assertEqual(cache["CMAKE_BUILD_TYPE"], "Release")
        self.assertEqual(cache["llvm-readobj"], str(pinned))
        cache = configure(f"LLVM_DIR={LLVM_DIR}", f"LLVM_CONFIG={LLVM_BIN / 'llvm-config'}")
        self.assertEqual(cache["LLVM_DIR"], str(LLVM_DIR))
        self.assertEqual(cache["llvm-readobj"], readobj)
        for action in ("configure", "sanitize"):
            with self.subTest(action=action):
                args = ["PRESET=dev"] if action == "configure" else []
                self.invoke("make", action, f"BUILD_DIR={build}", *args, success=False)
                self.assertEqual(read_cache(build)["FORGE_CONFIGURED_PRESET"], "release")

        # Direct CMake configuration can leave a conflicting cache even when it fails.
        self.invoke(CMAKE, "--preset", "release", "-B", build, "-DFORGE_BUILD_CLI=OFF", success=False)
        cache_file = build / "CMakeCache.txt"
        toolchain = build / "conan/conan_toolchain.cmake"
        poisoned = cache_file.read_bytes()
        before = toolchain.stat().st_mtime_ns
        for action in ("provision", "configure", "clean"):
            output = self.invoke("make", action, f"BUILD_DIR={build}", "CACHE_ONLY=1", success=False)
            self.assertIn("FORGE_BUILD_CLI", output)
            self.assertEqual(cache_file.read_bytes(), poisoned)
            self.assertEqual(toolchain.stat().st_mtime_ns, before)

    def test_named_configurations_in_clean_checkout(self):
        src = self.tmp / "clean checkout"
        self.copy_build_files(src)
        for name in ("cli", "compiler", "runtime", "tests", "conan"):
            shutil.copytree(SOURCE / name, src / name)
        for name in ("conanfile.py", "conan.lock", "requirements-build.txt", ".gitignore"):
            shutil.copyfile(SOURCE / name, src / name)
        self.invoke("git", "init", "-q", cwd=src)
        self.invoke("git", "add", ".", cwd=src)
        presets = self.invoke(CMAKE, "--list-presets", cwd=src)
        configurations = ("dev", "release", "sanitize", "lint", "xcode")
        for name in configurations:
            self.assertIn(f'"{name}"', presets)
        build = src / "build"
        self.assertFalse(build.exists())
        user_presets = src / "CMakeUserPresets.json"
        contents = b'{"version":2,"configurePresets":[]}\n'
        user_presets.write_bytes(contents)

        for name in configurations:
            with self.subTest(preset=name):
                if name == "xcode" and (not shutil.which("xcodebuild") or
                        subprocess.run(["xcodebuild", "-version"], capture_output=True).returncode):
                    self.skipTest("the Xcode preset requires a selected Xcode installation")
                self.invoke("make", "provision", f"PRESET={name}", "CACHE_ONLY=1",
                            f"LLVM_CONFIG={LLVM_BIN / 'llvm-config'}", cwd=src)
                self.invoke("make", "configure", f"PRESET={name}", f"LLVM_DIR={LLVM_DIR}", cwd=src)
                self.assertEqual(user_presets.read_bytes(), contents)
                cache = read_cache(build / name)
                self.assertEqual(cache["FORGE_CONFIGURED_PRESET"], name)
                self.assertEqual((build / name / cache["CMAKE_TOOLCHAIN_FILE"]).resolve(),
                                 build / name / "conan/conan_toolchain.cmake")
                if name == "xcode":
                    self.assertEqual(cache["CMAKE_GENERATOR"], "Xcode")
                    # CMakeDeps loads per-configuration data with a glob. All other configs still exist.
                    generators = build / name / "conan"
                    release_data, = generators.glob("CLI11-release-*-data.cmake")
                    release_data.unlink()
                    failed = self.invoke(CMAKE, "--preset", name, cwd=src, success=False)
                    self.assertIn("Missing CLI11 integration for Release", " ".join(failed.split()))
                    self.assertIn("make provision PRESET=xcode", " ".join(failed.split()))
                else:
                    self.assertEqual(cache["CMAKE_BUILD_TYPE"], "Release" if name == "release" else "Debug")
                self.assertEqual(cache["FORGE_ENABLE_SANITIZERS"] in ("ON", "TRUE", "1"), name == "sanitize")
                if name == "lint":
                    self.assertTrue((build / name / "compile_commands.json").is_file())
                    self.assertFalse((build / name / "forge").exists())
        self.assertFalse((build / "CMakeCache.txt").exists())
        self.assertFalse(list(src.glob("build-*")))

        ctest = (CMAKE.parent / "ctest", "--preset", "dev", "-R", "^build_provisioning$", "--output-on-failure")
        bin_dir = self.tmp / "test tools"
        bin_dir.mkdir()
        sentinel = bin_dir / "conan"
        sentinel.write_text('#!/bin/sh\necho called >> "$0.calls"\nexit 1\n')
        sentinel.chmod(0o755)
        env = dict(self.env, PATH=str(bin_dir) + os.pathsep + self.env["PATH"])
        env.pop("FORGE_TEST_PROVISIONING", None)
        self.assertIn("Skipped", self.invoke(*ctest, cwd=src, env=env))
        self.assertFalse((bin_dir / "conan.calls").exists())

        sentinel.unlink()
        env.update(FORGE_TEST_PROVISIONING="1", PATH=str(bin_dir))
        output = self.invoke(*ctest, cwd=src, env=env, success=False)
        self.assertIn("require Conan on PATH", output)

        legacy = build / "CMakeCache.txt"
        legacy.write_text("old developer build, keep until deliberately retired\n")
        output = self.invoke("make", "configure", f"LLVM_DIR={LLVM_DIR}", cwd=src)
        self.assertIn("legacy cache", output)
        self.assertTrue((build / "dev" / "CMakeCache.txt").is_file())
        self.assertEqual(legacy.read_text(), "old developer build, keep until deliberately retired\n")

        # Clean a compiled product through the normal wrapper and verify the other configurations survive.
        self.invoke(CMAKE, "--build", build / "dev", "--target", "forge_native_harness", cwd=src)
        self.invoke(CMAKE, "--build", build / "release", "--target", "forge_native_harness", cwd=src)
        object_pattern = "**/native_harness.cpp.o"
        self.assertTrue(list((build / "dev").glob(object_pattern)))
        release_objects = list((build / "release").glob(object_pattern))
        self.assertTrue(release_objects)
        copied = self.tmp / "copied dev"
        shutil.copytree(build / "dev", copied, symlinks=True)
        output = self.invoke("make", "clean", f"BUILD_DIR={copied}", cwd=src, success=False)
        self.assertIn("CMAKE_CACHEFILE_DIR", output)
        self.assertTrue(list((build / "dev").glob(object_pattern)))
        self.assertTrue(list(copied.glob(object_pattern)))
        self.invoke("make", "clean", "PRESET=dev", cwd=src)
        self.assertFalse(list((build / "dev").glob(object_pattern)))
        self.assertTrue(all(path.is_file() for path in release_objects))
        self.assertEqual(self.invoke("git", "diff", "--name-only", cwd=src), "")
        self.assertEqual(self.invoke("git", "ls-files", "--others", "--exclude-standard", cwd=src), "")


if __name__ == "__main__":
    if MODE == "provisioning":
        if os.environ.get("FORGE_TEST_PROVISIONING") != "1":
            print("Set FORGE_TEST_PROVISIONING=1 to run the cache-only provisioning checks.")
            sys.exit(77)
        if not shutil.which("conan"):
            sys.exit("The cache-only provisioning checks require Conan on PATH. Activate the pinned build environment.")
    unittest.main(argv=[sys.argv[0], {"build": "BuildConfig", "provisioning": "Provisioning"}[MODE]])
