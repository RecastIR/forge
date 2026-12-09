"""Supplemental Linux execution of existing managed-process integration tests.

Production Darwin IR and its objects are retained separately from the explicit
Linux code-generation override. This creates no native macOS qualification.
"""

import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys
import time
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent


def identity(path):
    data = Path(path).read_bytes()
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


class Capture:
    def __init__(self, args):
        self.args = args
        self.output = args.output.resolve()
        if self.output.exists():
            raise ValueError("capture output must be a fresh directory")
        self.output.mkdir(parents=True)
        self.llvm = args.llvm_bin.resolve()
        self.build = args.producer_build.resolve()
        self.records, self.exercises = [], []
        self.current = None
        self.started = time.monotonic()

    def run(self, label, argv, *, cwd=ROOT, timeout=120):
        argv = [str(value) for value in argv]
        before = time.monotonic()
        logs = self.output / "logs"
        logs.mkdir(exist_ok=True)
        stem = f"{len(self.records):04d}-{label}"
        stdout, stderr = logs / (stem + ".stdout"), logs / (stem + ".stderr")
        record = {"stage": label, "argv": argv, "cwd": str(cwd), "timeout_seconds": timeout,
                  "exit_code": None, "timed_out": False,
                  "stdout": str(stdout.relative_to(self.output)), "stderr": str(stderr.relative_to(self.output))}
        try:
            completed = subprocess.run(argv, cwd=cwd, capture_output=True, timeout=timeout)
            stdout.write_bytes(completed.stdout)
            stderr.write_bytes(completed.stderr)
            record["exit_code"] = completed.returncode
        except subprocess.TimeoutExpired as error:
            stdout.write_bytes(error.stdout or b"")
            stderr.write_bytes(error.stderr or b"")
            record["timed_out"] = True
            raise
        except OSError as error:
            stdout.write_bytes(b"")
            stderr.write_text(str(error))
            record["infrastructure_error"] = type(error).__name__
            raise
        finally:
            record["elapsed_seconds"] = time.monotonic() - before
            self.records.append(record)
        if completed.returncode:
            raise RuntimeError(f"{label} exited {completed.returncode}: {completed.stderr.decode(errors='replace')}")
        return completed.stdout.decode()

    def sources(self):
        tracked = subprocess.check_output(["git", "ls-files", "-z", "compiler", "runtime",
            "cli/src/report.cpp", "cli/src/report.h", "cli/src/tls_report.h", "tests/fixtures",
            "tests/support", "tests/integration", "tests/unit/lift.cpp", "cmake", "CMakeLists.txt",
            "tests/differential/fixtures/arithmetic/operand.h", "tests/differential/reference/amsg_exit.py",
            "tests/differential/reference/crt_streams.py", "tests/differential/reference/lifecycle.py",
            "tests/differential/fixtures/startup/amsg-exit/forge-stderr.json"], cwd=ROOT).decode().split("\0")
        paths = {path for path in tracked if path}
        paths.update(str(path.relative_to(ROOT)) for pattern in ("*.py", "*.cpp") for path in HERE.glob(pattern))
        paths.update(str(path.relative_to(ROOT)) for path in (ROOT / "tests/integration").glob("*memory*event*.py"))
        return {path: identity(ROOT / path) for path in sorted(paths)}

    def prepare(self):
        self.before = self.sources()
        self.revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        for path, expected in self.before.items():
            if path.startswith(("compiler/", "runtime/")):
                committed = subprocess.check_output(["git", "show", self.revision + ":" + path], cwd=ROOT)
                if hashlib.sha256(committed).hexdigest() != expected["sha256"]:
                    raise ValueError("production source differs from selected build baseline: " + path)
        tools = self.output / "tools"
        tools.mkdir()
        self.compiler = self.llvm / "clang++"
        rtti = self.run("llvm-rtti", [self.llvm / "llvm-config", "--has-rtti"]).strip()
        if rtti not in ("YES", "NO"):
            raise ValueError("unknown LLVM RTTI configuration")
        common = [self.compiler, "-std=c++20", "-I" + str(ROOT / "compiler/src"),
                  "-I" + str(ROOT / "runtime/include"), "-I" + str(ROOT / "cli/src"),
                  "-isystem", self.llvm.parent / "include"]
        if rtti == "NO":
            common.append("-fno-rtti")
        # Match the production core's HOST.1 native target and ABI dependencies.
        flags = shlex.split(self.run("llvm-link-flags", [self.llvm / "llvm-config", "--ldflags", "--libs",
            "debuginfodwarf", "object", "transformutils", "core", "x86disassembler", "x86desc",
            "x86info", "analysis", "irreader", "asmparser", "aarch64codegen", "aarch64desc",
            "aarch64info", "--system-libs"]))
        if self.args.xml2_library:
            if flags.count("-lxml2") != 1:
                raise ValueError("XML override requires exactly one llvm-config -lxml2 flag")
            flags = [str(self.args.xml2_library.resolve()) if item == "-lxml2" else item for item in flags]
        self.inspect, self.lift = tools / "inspect_probe", tools / "lift_contract"
        self.driver, self.adapters = tools / "process.o", tools / "abi_services.o"
        self.runtime, core = self.build / "libforge_runtime.a", self.build / "libforge_core.a"
        self.run("link-inspection-probe", [*common, HERE / "inspect_probe.cpp", ROOT / "cli/src/report.cpp",
            core, *flags, "-Wl,--strip-debug", "-o", self.inspect])
        self.run("link-existing-lift-contract", [*common, ROOT / "tests/unit/lift.cpp", core,
            *flags, "-Wl,--strip-debug", "-o", self.lift])
        for source, output in (("process.cpp", self.driver), ("abi_services.cpp", self.adapters)):
            self.run("compile-existing-harness", [*common, "-c", ROOT / "tests/support" / source, "-o", output])
        self.fixtures = self.output / "fixtures"
        self.run("prepare-fixtures", [sys.executable, "-B", ROOT / "tests/fixtures/generate.py", self.fixtures,
            "--mc", self.llvm / "llvm-mc", "--link", self.llvm / "lld-link",
            "--dlltool", self.llvm / "llvm-dlltool", "--clang", self.llvm / "clang",
            "--readobj", self.llvm / "llvm-readobj"], timeout=120)
        self.tool_identity = {}
        for name in ("clang++", "opt", "llc", "llvm-mc", "lld-link", "llvm-readobj"):
            path = self.llvm / name
            self.tool_identity[name] = {"path": str(path), **identity(path),
                "version": self.run("tool-version", [path, "--version"])}
        self.producer_identity = {name: {"path": str(path), **identity(path)} for name, path in
            (("core_archive", core), ("runtime_archive", self.runtime), ("lift_contract", self.lift),
             ("inspect_probe", self.inspect), ("process_harness", self.driver), ("abi_harness", self.adapters))}
        provenance = self.output / "producer"
        provenance.mkdir()
        for relative in ("CMakeCache.txt", "configure.log", "build.log",
                         "compiler/CMakeFiles/forge_core.dir/flags.make",
                         "runtime/CMakeFiles/forge_runtime.dir/flags.make"):
            source = self.build / relative
            if not source.is_file():
                raise ValueError("missing existing producer provenance: " + relative)
            shutil.copy2(source, provenance / relative.replace("/", "__"))

    def process_run(self, *argv):
        argv = [str(value) for value in argv]
        directory = self.output / self.current["directory"]
        if argv[0] == str(self.lift):
            text = self.run("production-translation", argv)
            if not re.search(r'target triple = "(?:arm64|aarch64)-apple-macos', text):
                raise ValueError("production target is not canonical Darwin ARM64")
            (directory / "generated.ll").write_text(text)
            shutil.copy2(argv[2], directory / "specimen.exe")
            self.current["lift_argv"] = argv
            return text
        if argv[0] == str(self.llvm / "llc"):
            source = Path(argv[2])
            variant = "o2" if source.name.endswith(".o2.ll") else "baseline"
            darwin = directory / (variant + ".darwin.o")
            self.run("darwin-arm64-codegen", [self.llvm / "llc", "-filetype=obj", source, "-o", darwin])
            header = self.run("darwin-object-inspection", [self.llvm / "llvm-readobj", "--file-headers", darwin])
            if "Mach-O arm64" not in header or "Arch: aarch64" not in header:
                raise ValueError("canonical object is not Mach-O ARM64")
            self.current["active_variant"] = variant
            output = self.run("supplemental-linux-codegen", [argv[0], "-mtriple=x86_64-unknown-linux-gnu",
                "-relocation-model=pic", *argv[1:]])
            shutil.copy2(argv[-1], directory / (variant + ".linux.o"))
            return output
        if argv[0] == str(self.compiler):
            output = self.run("supplemental-linux-link", argv)
            shutil.copy2(argv[-1], directory / (self.current["active_variant"] + ".linux.exe"))
            return output
        output = self.run("supplemental-linux-execution", argv)
        variant = self.current["active_variant"]
        (directory / (variant + ".observed.txt")).write_text(output)
        self.current.setdefault("executions", []).append({"variant": variant, "argv": argv, "stdout": output})
        return output

    def variants(self, opt, source):
        optimized = source.with_suffix(".o2.ll")
        self.run("llvm-verify-optimize", [opt, "-S", "-passes=verify,default<O2>,verify", source, "-o", optimized])
        directory = self.output / self.current["directory"]
        self.run("llvm-verify-generated", [opt, "-passes=verify", "-disable-output", directory / "generated.ll"])
        self.run("llvm-optimize-uninstrumented", [opt, "-S", "-passes=verify,default<O2>,verify",
            directory / "generated.ll", "-o", directory / "generated.o2.ll"])
        self.audit_variants(source, optimized, directory)
        return source, optimized

    def audit_variants(self, source, optimized, directory):
        for name, path in (("baseline", source), ("o2", optimized)):
            self.audit_variant(name, path, directory)

    def audit_variant(self, name, path, directory):
        shutil.copy2(path, directory / (name + ".ll"))
        text = path.read_text()
        self.current.setdefault("ir_audit", {})[name] = {
            "identity": identity(path),
            "scalar_resolver_calls": len(re.findall(r"call ptr @(?:probe_resolve_scalar|forge_rt_resolve_process_scalar)\(", text)),
            "boundary_calls": len(re.findall(r"call void @(?:probe_scalar_boundary|forge_rt_report_scalar_boundary)\(", text)),
            "inline_first_invalid_byte_searches": len(re.findall(r"call i\d+ @llvm.cttz", text)),
            "native_integer_loads": len(re.findall(r"\bload i(?:8|16|32|64), ptr", text)),
            "native_integer_stores": len(re.findall(r"\bstore i(?:8|16|32|64) ", text)),
            "volatile": " volatile " in text,
            "atomic": bool(re.search(r"\b(?:atomicrmw|cmpxchg)\b", text)),
            "faulting_trap": "llvm.trap" in text,
            "attributes": [line for line in text.splitlines() if line.startswith("attributes #")]}

    def record_owner_command(self, row):
        logs = self.output / "logs"
        stem = f"{len(self.records):04d}-owner-{row['stage']}"
        stdout, stderr = logs / (stem + ".stdout"), logs / (stem + ".stderr")
        stdout.write_text(row["stdout"])
        stderr.write_text(row["stderr"])
        self.records.append({"stage": "owner-" + row["stage"], "argv": row["argv"], "cwd": str(ROOT),
            "elapsed_seconds": row["seconds"], "exit_code": row["returncode"],
            "stdout": str(stdout.relative_to(self.output)), "stderr": str(stderr.relative_to(self.output))})

    def owner_run(self, original, owner, commands, stage, args, timeout=30):
        argv = [str(value) for value in args]
        directory = self.output / self.current["directory"] if self.current else None
        if stage == "native-object":
            source = Path(argv[2])
            variant = "o2" if source.name.endswith(".o2.ll") else "baseline"
            self.current["active_variant"] = variant
            darwin = directory / (variant + ".darwin.o")
            self.run("darwin-arm64-codegen", [self.llvm / "llc", "-filetype=obj", source, "-o", darwin])
            header = self.run("darwin-object-inspection", [self.llvm / "llvm-readobj", "--file-headers", darwin])
            if "Mach-O arm64" not in header or "Arch: aarch64" not in header:
                raise ValueError("canonical object is not Mach-O ARM64")
            argv = [argv[0], "-mtriple=x86_64-unknown-linux-gnu", "-relocation-model=pic", *argv[1:]]
        try:
            output = original(owner, commands, stage, argv, timeout)
        finally:
            self.record_owner_command(commands[-1])
        if stage == "translation":
            if not re.search(r'target triple = "(?:arm64|aarch64)-apple-macos', output):
                raise ValueError("production target is not canonical Darwin ARM64")
            (directory / "generated.ll").write_text(output)
            shutil.copy2(argv[2], directory / "specimen.exe")
            self.current["lift_argv"] = argv
        elif stage == "baseline-verification":
            self.audit_variant("baseline", Path(argv[-1]), directory)
        elif stage == "optimization":
            optimized = Path(argv[-1])
            self.audit_variant("o2", optimized, directory)
            self.run("llvm-optimize-uninstrumented", [self.llvm / "opt", "-S", "-passes=verify,default<O2>,verify",
                directory / "generated.ll", "-o", directory / "generated.o2.ll"])
        elif stage in ("native-object", "native-link"):
            suffix = ".linux.o" if stage == "native-object" else ".linux.exe"
            shutil.copy2(argv[-1], directory / (self.current["active_variant"] + suffix))
        elif stage == "execution":
            variant = self.current["active_variant"]
            (directory / (variant + ".observed.txt")).write_text(output)
            self.current.setdefault("executions", []).append({"variant": variant, "argv": argv, "stdout": output})
        return output

    def exercise_tests(self):
        sys.path.insert(0, str(ROOT / "tests/integration"))
        sys.path.insert(0, str(ROOT / "tools"))
        saved_argv = sys.argv
        sys.argv = [str(ROOT / "tests/integration/test_process.py"), str(self.inspect), str(self.fixtures),
            str(self.llvm / "opt"), str(self.llvm / "llc"), str(self.lift), str(self.driver),
            str(self.adapters), str(self.runtime), str(self.compiler), "-pthread", "-Wl,--strip-debug"]
        os.environ["FORGE_MEMORY_EVENT_EVIDENCE"] = str(self.output / "managed-observations.json")
        os.environ["FORGE_MEMORY_EVENT_CONFIGURATION"] = "supplemental-linux"
        try:
            spec = importlib.util.spec_from_file_location("cpu3e_supplemental_process_tests", ROOT / "tests/integration/test_process.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        finally:
            sys.argv = saved_argv
        capture = self
        module.run = self.process_run
        module.verified_variants = self.variants
        original_run = module.memory_events.Recorder.run

        def run_owner(owner, commands, stage, args, timeout=30):
            return capture.owner_run(original_run, owner, commands, stage, args, timeout)

        module.memory_events.Recorder.run = run_owner

        class RecordedProcessExecution(module.ProcessExecution):
            def exercise(self, image, entry, cases, **kwargs):
                index = len(capture.exercises)
                folder = Path("experiments") / f"{index:03d}-{entry or 'entry'}"
                (capture.output / folder).mkdir(parents=True)
                capture.current = {"test_method": self._testMethodName, "image": str(image), "entry": entry,
                    "inputs_and_owner_expectations": cases,
                    "options": {key: value for key, value in kwargs.items() if key not in ("recorder", "record")},
                    "directory": str(folder), "status": "incomplete"}
                capture.exercises.append(capture.current)
                result = self._outcome.result
                before = len(result.failures), len(result.errors)
                super().exercise(image, entry, cases, **kwargs)
                after = len(result.failures), len(result.errors)
                capture.current["status"] = "passed" if before == after else "failed"

        for name in self.args.tests:
            if not name.startswith("test_") or not hasattr(RecordedProcessExecution, name):
                raise ValueError("unknown selected existing test method: " + name)
        suite = unittest.TestSuite(RecordedProcessExecution(name) for name in self.args.tests)
        log = io.StringIO()
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
        (self.output / "test-results.txt").write_text(log.getvalue())
        self.test_results = {"selected_methods": self.args.tests, "run": result.testsRun,
            "failures": len(result.failures), "errors": len(result.errors), "skipped": len(result.skipped),
            "passed": result.wasSuccessful() and not result.skipped}
        return self.test_results["passed"]

    def mutation_controls(self):
        """Executed IR controls remain separate from unmodified target results."""
        self.controls = []
        prior = next((row for row in self.exercises if row["entry"] == "store_then_load"
                      and row["options"].get("observe") == "store"), None)
        specifications = [("missing-prior-write", prior, "semantic-mutation")] if prior else []
        for entry in ("repeat_to_address", "repeat_down_to_address"):
            row = next((item for item in self.exercises if item["entry"] == entry
                        and not item["options"].get("observe")), None)
            if row:
                specifications.append(("fixed-freeze-" + entry, row, "diagnostic-choice"))
        for name, original, kind in specifications:
            directory = self.output / "controls" / name
            directory.mkdir(parents=True)
            original_ir = self.output / original["directory"] / "baseline.ll"
            text = original_ir.read_text()
            if kind == "semantic-mutation":
                pattern = r"(?m)^  store i64 (%[A-Za-z0-9_.]+), ptr (%[A-Za-z0-9_.]+), align 1$"
                matched = re.search(pattern, text)
                if not matched:
                    raise ValueError("prior-store control did not find its guest data store")
                changed = text[:matched.start()] + "  store i64 0, ptr " + matched.group(2) + ", align 1" + text[matched.end():]
                change = {"original_line": matched.group(0), "replacement_value": 0, "occurrences": 1}
            else:
                count = text.count("freeze i64 poison")
                if not count:
                    raise ValueError("freeze diagnostic requires original opaque entry choices")
                changed = text.replace("freeze i64 poison", "freeze i64 0")
                change = {"original": "freeze i64 poison", "replacement": "freeze i64 0", "occurrences": count}
            baseline, optimized = directory / "baseline.ll", directory / "o2.ll"
            baseline.write_text(changed)
            self.run("control-llvm-verification", [self.llvm / "opt", "-passes=verify", "-disable-output", baseline])
            self.run("control-llvm-optimization", [self.llvm / "opt", "-S", "-passes=verify,default<O2>,verify", baseline, "-o", optimized])
            control = {"id": name, "kind": kind, "original_experiment": original["directory"],
                "original_ir": identity(original_ir), "change": change, "variants": {},
                "qualification_evidence": False}
            self.controls.append(control)
            for variant, source in (("baseline", baseline), ("o2", optimized)):
                obj, exe = directory / (variant + ".o"), directory / (variant + ".exe")
                self.run("control-linux-codegen", [self.llvm / "llc", "-mtriple=x86_64-unknown-linux-gnu",
                    "-relocation-model=pic", "-filetype=obj", source, "-o", obj])
                self.run("control-linux-link", [self.compiler, "-pthread", "-Wl,--strip-debug",
                    self.driver, self.adapters, obj, self.runtime, "-o", exe])
                invocation = next(row for row in original["executions"] if row["variant"] == variant)
                output = self.run("control-linux-execution", [exe, *invocation["argv"][1:]])
                (directory / (variant + ".stdout")).write_text(output)
                lines, original_lines = output.splitlines(), invocation["stdout"].splitlines()
                expected = [row[2] for row in original["inputs_and_owner_expectations"]]
                if not lines or lines[0] != original_lines[0] or len(lines) != len(expected) + 1:
                    raise ValueError("control changed header/observation shape instead of declared semantics")
                mismatches = [i for i, (actual, wanted) in enumerate(zip(lines[1:], expected)) if actual != wanted]
                detected = bool(mismatches) if kind == "semantic-mutation" else not mismatches
                control["variants"][variant] = {"ir": identity(source), "object": identity(obj),
                    "executable": identity(exe), "output": output, "mismatch_indices": mismatches,
                    "expected_control_observed": detected}
                if not detected:
                    raise ValueError("executed control did not establish its declared boundary: " + name)

    def finish(self, success, error=None):
        after = self.sources()
        stable = getattr(self, "before", {}) == after
        stages = {}
        for row in self.records:
            stages[row["stage"]] = stages.get(row["stage"], 0.0) + row["elapsed_seconds"]
        record = {"schema": "forge.cpu3e-supplemental-inspection.v2", "status": "passed" if success and stable else "failed",
            "qualification_evidence": False,
            "scope": "Actual production-generated managed Darwin IR, explicitly retargeted for supplemental Linux x86-64 execution; no native Darwin qualification",
            "source_revision": getattr(self, "revision", None), "source_snapshot_unchanged": stable,
            "source_identity_note": "Revision identifies the committed baseline; source-identities.json records the exact experiment inputs before and after execution.",
            "host": {"system": platform.system(), "machine": platform.machine(), "platform": platform.platform()},
            "optimizer": ["-S", "-passes=verify,default<O2>,verify"],
            "linux_codegen_override": ["-mtriple=x86_64-unknown-linux-gnu", "-relocation-model=pic"],
            "producer": getattr(self, "producer_identity", {}), "tools": getattr(self, "tool_identity", {}),
            "tests": getattr(self, "test_results", {}), "experiments": self.exercises,
            "controls": getattr(self, "controls", []), "commands": self.records,
            "stage_seconds": stages, "elapsed_seconds": time.monotonic() - self.started, "error": error,
            "limitations": ["Native Darwin ARM64 execution is not performed.",
                "This is not a CPU.3c independent v3 receipt or a hosted qualification input.",
                "Private observation does not publish general terminal flags, instruction-site diagnostics or resumption authority."]}
        (self.output / "source-identities.json").write_text(json.dumps({"before": getattr(self, "before", {}),
            "after": after}, indent=2) + "\n")
        files = {str(path.relative_to(self.output)): identity(path) for path in sorted(self.output.rglob("*"))
            if path.is_file() and path.parent != self.output / "tools"}
        record["retained_files"] = files
        record["retained_bytes"] = sum(item["bytes"] for item in files.values())
        (self.output / "report.json").write_text(json.dumps(record, indent=2) + "\n")
        if self.args.report:
            shutil.copy2(self.output / "report.json", self.args.report)
        if self.args.archive:
            with zipfile.ZipFile(self.args.archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
                for relative in sorted([*files, "report.json"]):
                    archive.write(self.output / relative, relative)
        return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--llvm-bin", type=Path, required=True)
    parser.add_argument("--producer-build", type=Path, required=True)
    parser.add_argument("--xml2-library", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--tests", nargs="+", required=True)
    args = parser.parse_args()
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        parser.error("this supplemental experiment requires Linux x86-64")
    capture = Capture(args)
    try:
        capture.prepare()
        success = capture.exercise_tests()
        capture.mutation_controls()
        record = capture.finish(success)
    except Exception as error:
        record = capture.finish(False, str(error))
    print(json.dumps({key: record[key] for key in ("status", "tests", "error", "elapsed_seconds", "retained_bytes")}, indent=2))
    return 0 if record["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
