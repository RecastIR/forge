"""One focused F1 observation. Invoke from the frozen checkout under the external process owner."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import sys
import time
import traceback
import unittest

REVISION = "7f8601270e6b475f408456155b251c8c3323566e"
HASHES = {
    "tests/integration/test_build.py": "c5984d320a46adf24f6ec03e054067588221675c6e11401f495a44c5b5102ce0",
    "tests/unit/runtime.cpp": "4c2d7d6f742dff0b7a08b8441006833be12796bbe1b8bd80489dd444ac9fe29c",
    "tests/CMakeLists.txt": "ef60bf1cf0ad698c74c8a6fee916626c3f8c3c9b7550661dff0ce3f17ca93bf0",
}
BASE = {"runtime_contract", "runtime_process_admission", "runtime_memory_qualification",
        "runtime_reservation", "runtime_sleep_adapter", "runtime_host_output",
        "runtime_startup_contract", "runtime_c_smoke"}
FULL = BASE | {"runtime_ir_smoke"}
SEQUENCE = ["configure", "build", "inventory", "ctest", "stdin-closed", "stderr-closed",
            "configure", "inventory", "configure", "build", "inventory", "ctest"]


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def write(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def kind(argv):
    if argv[0] == "/bin/sh":
        return {"exec \"$1\" 0<&-": "stdin-closed", "exec \"$1\" 2>&-": "stderr-closed"}[argv[2]]
    if "--test-dir" in argv:
        return "inventory" if "--show-only=json-v1" in argv else "ctest"
    return "build" if "--build" in argv else "configure"


def verify(rows, snapshots):
    require([r["kind"] for r in rows] == SEQUENCE, "unexpected command sequence")
    require(all(r["returncode"] == 0 for r in rows), "required command failed")
    require(len(snapshots) == 2, "missing CTest boundary")
    inventories = [r for r in rows if r["kind"] == "inventory"]
    for row, expected in zip(inventories, [BASE, BASE, FULL], strict=True):
        names = [item["name"] for item in json.loads(row["stdout"])["tests"]]
        require(sorted(names) == sorted(expected), f"configured inventory: {names}")
    tests = [r for r in rows if r["kind"] == "ctest"]
    for i, (row, expected, snap) in enumerate(zip(tests, [BASE, FULL], snapshots, strict=True)):
        passed = re.findall(r"^\s*\d+/\d+\s+Test\s+#\d+:\s+(\w+)\s+\.+\s+Passed\b", row["stdout"], re.M)
        require(sorted(passed) == sorted(expected), f"observed CTest passes: {passed}")
        cache, files = snap["cache"], snap["files"]
        require(cache["FORGE_RUNTIME_ONLY"] == "ON" and cache["CMAKE_BUILD_TYPE"] == "Debug"
                and cache["FORGE_ENABLE_SANITIZERS"] == ("OFF", "ON")[i], f"configuration {i}")
        require(not snap["read_errors"] and "Testing/Temporary/LastTest.log" in files, f"incomplete snapshot {i}")
        require(all("tests/" + n in snap["executable_sha256"] for n in expected), f"missing executable {i}")
        entries = json.loads(files["compile_commands.json"])
        require(entries and all(("-fsanitize=address,undefined" in e["command"]) == bool(i)
                                for e in entries), f"sanitizer mismatch {i}")
        require(any(k.endswith("/CMakeCXXCompiler.cmake") for k in files), "missing compiler identity")
        link = files.get("build.ninja", files.get("tests/CMakeFiles/runtime_contract.dir/link.txt", ""))
        require(link and ("-fsanitize=address,undefined" in link) == bool(i), f"link flags {i}")


def main(out):
    root = Path.cwd()
    temp = root / "build/tmp/f1-private"
    dev = root / "build/dev"
    logs = dev / "Testing/Temporary"
    before = set(logs.glob("runtime-only-*.log"))
    started = time.monotonic()
    case = None
    rows, snapshots, errors = [], [], []
    report = dict(scope="one isolated Dev runtime-only unittest", revision=REVISION, errors=errors,
                  run_id=os.environ.get("FORGE_TEST_RUN_ID"), tmp_root=str(temp))
    try:
        require(out.is_absolute() and out.is_dir(), "expected private output directory")
        require(sys.platform == "darwin" and platform.machine() == "arm64", "not native Darwin ARM64")
        require(not temp.is_symlink() and not (temp.exists() and any(temp.iterdir())), "dirty private root")
        digests = {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in HASHES}
        require(digests == HASHES, "unexpected tested inputs")
        llvm = Path(os.environ["LLVM_CONFIG"]).parent
        llvm_dir = Path(os.environ.get("LLVM_DIR") or llvm.parent / "lib/cmake/llvm")
        cmake = Path(shutil.which("cmake"))
        for path in (cmake, cmake.parent / "ctest", llvm / "opt", llvm / "llc", Path(os.environ["FORGE_TEST_CCACHE"])):
            require(path.is_absolute() and path.is_file() and os.access(path, os.X_OK), f"missing tool: {path}")
        require(report["run_id"] and os.environ.get("FORGE_TEST_PROVISIONING") == "1"
                and os.environ.get("CMAKE_BUILD_PARALLEL_LEVEL") == "2"
                and os.environ.get("CTEST_PARALLEL_LEVEL") == "3", "unexpected parent runtime environment")
        script = root / "tests/integration/test_build.py"
        args = list(map(str, [script, "build", root, cmake, llvm_dir, llvm, temp, "1",
                              dev / "conan/conan_toolchain.cmake", "Debug", "Unix Makefiles", "1",
                              dev / "fixtures/Debug", "2"]))
        write(out / "inputs.json", dict(revision=REVISION, files=digests, argv=[sys.executable, "-B", *args],
                                         cwd=str(root), run_id=report["run_id"], ccache=os.environ["FORGE_TEST_CCACHE"]))
        sys.path.insert(0, str(script.parent))
        sys.argv = args
        import test_build as module
        require(Path(module.__file__).resolve() == script.resolve(), "wrong BuildConfig import")
        case = module.BuildConfig("test_runtime_only_without_compiler_packages")
        report["test"] = case.id()
        original = case.invoke

        def observed(*cmd, **kwargs):
            start = time.monotonic()
            try:
                return original(*cmd, **kwargs)
            finally:
                # Observe the one original operation and original command receipt even on failure.
                try:
                    row = dict(kwargs["commands"][-1], elapsed_s=time.monotonic() - start,
                               start_s=start - started, kind=kind(cmd))
                    env = kwargs["env"]
                    row["env"] = {k: env.get(k) for k in ("CMAKE_GENERATOR", "CMAKE_BUILD_PARALLEL_LEVEL",
                                                          "CTEST_PARALLEL_LEVEL", "CMAKE_CXX_COMPILER_LAUNCHER",
                                                          "LLVM_CONFIG", "CXXFLAGS")}
                    rows.append(row)
                    write(out / f"command-{len(rows):02d}-{row['kind']}.json", row)
                    if row["kind"] == "ctest":
                        snap = module.runtime_snapshot(Path(cmd[2]))
                        snapshots.append(snap)
                        write(out / f"ctest-{len(snapshots)}.json",
                              dict(command=len(rows), build=str(cmd[2]), run_id=report["run_id"], **snap))
                except Exception:
                    errors.append(traceback.format_exc())

        case.invoke = observed
        with (out / "unittest.log").open("x", encoding="utf-8") as log:
            result = unittest.TextTestRunner(stream=log, verbosity=2).run(unittest.TestSuite([case]))
        report.update(tests_run=result.testsRun, skipped=len(result.skipped), failures=len(result.failures),
                      unittest_errors=len(result.errors), unittest_passed=result.wasSuccessful())
        require(result.testsRun == 1 and not result.skipped and result.wasSuccessful(), "unittest incomplete or failed")
        require(all(r["env"]["CTEST_PARALLEL_LEVEL"] == "1" and r["env"]["CMAKE_BUILD_PARALLEL_LEVEL"] == "2"
                    and r["env"]["CMAKE_CXX_COMPILER_LAUNCHER"] == os.environ["FORGE_TEST_CCACHE"]
                    for r in rows), "unexpected nested environment")
        verify(rows, snapshots)
    except Exception:
        errors.append(traceback.format_exc())
    except BaseException:
        errors.append(traceback.format_exc())
        raise
    finally:
        try:
            for log in sorted(set(logs.glob("runtime-only-*.log")) - before):
                shutil.copyfile(log, out / log.name)
            retired = case is not None and hasattr(case, "tmp") and not os.path.lexists(case.tmp)
            empty = temp.is_dir() and not any(temp.iterdir())
            report.update(temporary_owner_retired=retired, private_root_empty=empty)
            require(retired and empty, "unconfirmed temporary cleanup")
        except Exception:
            errors.append(traceback.format_exc())
        report.update(elapsed_s=time.monotonic() - started, commands=len(rows), snapshots=len(snapshots),
                      status="failed" if errors else "passed")
        write(out / "result.json", report)
        print(json.dumps(report), flush=True)
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
