"""Wine-free tests of the reference consumer, native supervisor, and suite outcomes."""
import contextlib
import dataclasses
import errno
import fcntl
import io
import json
import os
from pathlib import Path
import re
import signal
import struct
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from retirement_fixture import portable_membership as setUpModule
from unittest.mock import patch

import differential as diff
import lift_diagnostics
import startup
import process_owner
from retirement_fixture import receipt
from artifacts import TASK3_PUBLISHER, reference
from comparison import Observation, differences
from protocol import Capture
from run import publish, runner_version, sha256


class ComparisonTests(unittest.TestCase):
    def test_matching_bytes(self):
        for data in (b"", b"\xff\0 \r\n"):
            observation = Observation(0, data, data)
            self.assertEqual(differences(observation, observation), [])

    def test_exact_fields_and_offsets(self):
        for wanted, got, offset in ((b"x\r\n", b"x\n", 1), (b"x ", b"x", 1),
                                    (b"\xff", b"\xfe", 0), (b"", b"\n", 0)):
            for field in ("stdout", "stderr"):
                with self.subTest(field=field, wanted=wanted):
                    streams = {"stdout": b"", "stderr": b""}
                    before = Observation(0, **dict(streams, **{field: wanted}))
                    after = Observation(0, **dict(streams, **{field: got}))
                    self.assertEqual(differences(before, after),
                                     [dict(field=field, offset=offset, expected=repr(wanted),
                                           actual=repr(got), expected_size=len(wanted), actual_size=len(got))])
        errors = differences(Observation(4660, b"a", b"b"), Observation(52, b"A", b"B"))
        self.assertEqual([e["field"] for e in errors], ["exit_code", "stdout", "stderr"])
        self.assertEqual(errors[0], dict(field="exit_code", expected=4660, actual=52))

    def test_decimal_pair_at_first_differing_expected_byte(self):
        args = ["0", "0", "0", "7"]
        wanted = Observation(0, b"0\n-7\n", b"")
        for stdout, operands in ((b"1\n-7\n", args[:2]), (b"0\n", args[2:]), (b"0\n-7\n0\n", None)):
            for harness in ("decimal_pairs", "calculate_pairs"):
                with self.subTest(harness=harness, stdout=stdout):
                    mismatch, = diff.native_differences(wanted, Observation(0, stdout, b""), harness, args)
                    self.assertEqual(mismatch.get("operands"), operands)


class ArtifactSetup(unittest.TestCase):
    def setUp(self):
        self.selected = diff.SelectedFunction(0x1234, 0x1239, 0, "exe", False)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.config = "debug"
        self.suite = self.root / "suite"
        (self.suite / "manifests").mkdir(parents=True)
        (self.suite / "fixtures").mkdir()
        for name, code in (("enabled", 0), ("uncovered", 4660)):
            source = f"fixtures/{name}.c"
            (self.suite / source).touch()
            diff.write_json(self.suite / "manifests" / f"{name}.json", dict(
                schema_version=1, id=f"unit/{name}", description=name, source=source,
                binary=f"{name}.exe", args=["2", "3"], expected=dict(exit_code=code, stdout="5\n", stderr="")))
        self.case = dict(fixture_id="unit/enabled", scope="function", export="sum",
                         signature="i64(i64,i64)", harness="decimal_pairs")
        diff.write_json(self.suite / "cases.json", [self.case])
        self.catalog = diff.load_catalog(self.suite)
        self.manifest = next(m for m in self.catalog if m.case["id"] == self.case["fixture_id"])
        self.forge = self.root / "selected forge"
        self.forge.write_bytes(b"unit test Forge")
        self.binaries = self.root / "binaries"
        self.references = self.root / "references"
        self.prepare_exports(self.config)
        self.image = self.binaries / self.config / self.manifest.case["binary"]
        self.digest = sha256(self.image.read_bytes())
        self.folder = self.references / self.config / self.manifest.case["id"]
        self.record = self.folder / "result.json"
        self.wanted = Observation.from_manifest(self.manifest.case["expected"])

    @staticmethod
    def lift_fixture(forge, image, case, rva, ir):
        ir.write_bytes(b"IR for " + image.read_bytes())

    @staticmethod
    def build_fixture(ir, harness, work, config, variant):
        compiler_input = ir
        if variant == "o2":
            compiler_input = work / diff.native.OPTIMIZED_IR
            compiler_input.parent.mkdir(parents=True)
            compiler_input.write_bytes(b"optimized " + ir.read_bytes())
        exe = work / "native/bin" / ("differential_" + harness)
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_bytes(b"synthetic executable")
        module = dict(machine="AMD64", image_kind="exe", relocations=[], exports=[dict(names=["sum"], rva="0x1234")],
                      sections=[dict(virtual_size=128, raw_size=128, rva="0x1234", file_offset=0, permissions="r-x")])
        diff.write_json(work.parent / "inspect.json", dict(schema_version=1, modules=[module],
                        inspection=dict(status="completed", root_module=0)))
        function = dict(start_rva="0x1234", end_rva="0x1239", liftable=True, status="valid")
        diff.write_json(work.parent / "analysis.json", dict(schema_version=1, functions=[function]))
        return exe, compiler_input

    def execute_fixture(self, exe, args, work, *, retirement=None):
        (work / "stdout.bin").write_bytes(self.wanted.stdout)
        (work / "stderr.bin").write_bytes(self.wanted.stderr)
        if retirement is not None:
            records = diff.native.current_commands.get()
            if records is not None:
                from retirement_fixture import synthetic_case
                retirement.update(synthetic_case(records, work, exe, args, self.wanted.exit_code))
            else:
                retirement.update(receipt(self.wanted.exit_code))
        return self.wanted

    def prepare_exports(self, config):
        bins = self.binaries / config
        bins.mkdir(parents=True)
        sums = []
        for manifest in self.catalog:
            case = manifest.case
            data = f"{config} {case['id']} PE".encode()
            (bins / case["binary"]).write_bytes(data)
            digest = sha256(data)
            sums.append(f"{digest}  {case['binary']}\n")
            wanted = Observation.from_manifest(case["expected"])
            capture = Capture(wanted.exit_code, wanted.stdout, wanted.stderr, "wine-test")
            publish(self.root, self.references / config / case["id"], manifest, config, capture, digest,
                    dict(runner_version=runner_version(), container_image_id="sha256:" + "a" * 64,
                         container_platform="linux/amd64", docker_host_arch="x86_64"))
        checksums = "".join(sums).encode()
        (bins / "SHA256SUMS").write_bytes(checksums)
        diff.write_json(bins / "build.json", dict(schema_version=1, build_config=config, reproducible=True,
                        toolchain_image_id="sha256:" + "b" * 64, checksums_sha256=sha256(checksums)))


class ArtifactTests(ArtifactSetup):
    @staticmethod
    def emit_compiler_record(stderr, args, stage, category, code):
        context = dict(input=str(args[2]), output=str(args[args.index("--output") + 1]))
        if code == "EXECUTABLE_READY":
            context.update(entry_recovered=True, recovery_complete=True, unresolved_calls=[])
        record = dict(schema_version=1, stage=stage, category=category, code=code, message="fixture",
                      context=context)
        stderr.write((json.dumps(record) + "\n").encode())

    def test_startup_requires_recovered_entry_and_standalone_file(self):
        executable = self.root / "translated"
        executable.symlink_to(sys.executable)
        with self.assertRaisesRegex(ValueError, "regular executable"):
            startup.verify_executable(executable)
        context = dict(input=str(self.image), output=str(executable), entry_recovered=True,
                       recovery_complete=True, unresolved_calls=[])
        for missing in ("entry_recovered", "recovery_complete", "unresolved_calls"):
            with self.subTest(missing=missing):
                incomplete = context.copy()
                del incomplete[missing]
                record = dict(schema_version=1, stage="publication", category="success", code="EXECUTABLE_READY",
                              message="fixture", context=incomplete)
                with self.assertRaisesRegex(ValueError, "complete entry recovery"):
                    startup.compiler_diagnostic((json.dumps(record) + "\n").encode(), 0, self.image, executable)

    def test_startup_classifies_compiler_outcomes(self):
        cases = ((("lifting", "unsupported", "LIFT_IMAGE_MEMORY"), 1, "translation", "failed"),
                 (("target", "unsupported", "NATIVE_TARGET_UNSUPPORTED"), 1, "translation", "failed"),
                 (("linking", "tool", "NATIVE_LINK_FAILED"), 1, "native_build", "passed"),
                 (("linking", "invalid_input", "NATIVE_ARTIFACT_INCOMPATIBLE"), 1, "native_build", "passed"),
                 (("publication", "invalid_input", "OUTPUT_ALIAS"), 1, "publication", "unknown"),
                 (("publication", "success", "EXECUTABLE_READY"), 0, "artifact", "passed"),
                 (b"", 1, "compiler", "unknown"), (b"not JSON\n", 1, "compiler", "unknown"),
                 (("lifting", "unsupported", "LIFT_IMAGE_MEMORY"), -9, "compiler", "unknown"))
        for record, status, failed, translated in cases:
            def invoke(args, stdout, stderr):
                if isinstance(record, bytes):
                    stderr.write(record)
                else:
                    self.emit_compiler_record(stderr, args, *record)
                return status

            with self.subTest(record=record, status=status), tempfile.TemporaryDirectory(dir=self.root) as work, \
                    patch.object(startup, "BINARIES", self.binaries), \
                    patch.object(startup, "REFERENCES", self.references), \
                    patch.object(startup.native, "command_status", side_effect=invoke):
                report = startup.run_case(self.forge, self.manifest, self.config, Path(work))
                self.assertEqual((report["status"], report["failure_stage"]), ("failed", failed))
                if failed != "compiler":
                    detail = report["compiler_diagnostic"]
                    self.assertEqual((detail["stage"], detail["category"], detail["code"]), record)
                    self.assertEqual(detail["context"]["output"], str(Path(work) / "translated"))
                self.assertEqual(report["stages"]["reference"], "passed")
                self.assertEqual(report["stages"]["translation"], translated)
                self.assertEqual(report["stages"][failed], "failed")
                self.assertEqual(report["stages"]["comparison"], "not_run")
                self.assertEqual(report["stages"]["execution"], "not_run")

    def test_startup_compares_real_process_observations(self):
        for status, payload, matches in ((0, "5", True), (42, "5", False), (0, "wrong", False)):
            with self.subTest(status=status, payload=payload), tempfile.TemporaryDirectory(dir=self.root) as work:
                def translation(args, stdout, stderr):
                    records = diff.native.current_commands.get()
                    from retirement_fixture import emit
                    from invocation import content
                    emit(records, "startup-translate", args, inputs=dict(pe=content(args[2])))
                    pe = args[2]
                    self.assertEqual(pe.read_bytes(), self.image.read_bytes())
                    executable = args[args.index("--output") + 1]
                    executable.write_text(f"#!/bin/sh\n[ \"$1:$2\" = 2:3 ] || exit 99\n"
                                          f"echo '{payload}'\nexit {status}\n")
                    executable.chmod(0o700)
                    for role, tool, option in (("arch", "lipo", "-archs"), ("header", "otool", "-hv"),
                                               ("links", "otool", "-L")):
                        emit(records, "startup-" + role, ["/usr/bin/" + tool, option, executable],
                             inputs=dict(executable=content(executable)))
                    self.emit_compiler_record(stderr, args, "publication", "success", "EXECUTABLE_READY")
                    return 0

                with patch.object(startup, "BINARIES", self.binaries), \
                        patch.object(startup, "REFERENCES", self.references), \
                        patch.object(startup.native, "command_status", side_effect=translation), \
                        patch.object(startup, "verify_executable"), diff.native.invocation(Path(work)):
                    report = startup.run_case(self.forge, self.manifest, self.config, Path(work))
                self.assertEqual(report["native_exit_code"], status)
                self.assertEqual(report["stages"]["recovery"], "passed")
                self.assertEqual(report["stages"]["execution"], "passed")
                self.assertEqual(report["stages"]["comparison"], "passed" if matches else "failed")
                self.assertEqual(report["status"], "passed" if matches else "failed")

    def test_checked_memory_case_contract(self):
        path = self.suite / "cases.json"
        valid = dict(self.case, harness="runtime_pairs", checked_memory=True)
        diff.write_json(path, [valid])
        self.assertTrue(diff.case_definitions(self.catalog, path)["unit/enabled", "debug"]["checked_memory"])
        for changes in ({"checked_memory": "true"}, {"checked_memory": 1}, {"harness": "decimal_pairs"}):
            diff.write_json(path, [dict(valid, **changes)])
            with self.assertRaisesRegex(ValueError, "checked-memory contract"):
                diff.case_definitions(self.catalog, path)

    def reference(self):
        return reference(self.references, self.manifest, self.config, self.digest)

    def test_reference_identity(self):
        # Fingerprint recorded in preserved references from before the Conan migration.
        previous = "1+sha256.9ed4d6519816d3404fc547c0310f8e8aeeb422b8742d54101f39b6b89d10200b"
        for version in (runner_version(), TASK3_PUBLISHER, previous):
            meta = diff.read_json(self.record)
            diff.write_json(self.record, dict(meta, runner_version=version))
            observed, identity = self.reference()
            self.assertEqual(observed, self.wanted)
            self.assertEqual(identity["runner_version"], version)
            self.assertEqual(identity["result_sha256"], sha256(self.record.read_bytes()))

        (self.folder / "stdout.bin").write_bytes(b"changed legacy stream")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            self.reference()

    def test_invalid_metadata(self):
        meta = diff.read_json(self.record)
        for field, value in (("schema_version", True), ("status", "failed"), ("build_config", "release"),
                             ("fixture_id", "other/case"), ("manifest_file", "moved"),
                             ("manifest_sha256", "0" * 64), ("binary_sha256", "0" * 64),
                             ("execution_backend", "other"), ("container_platform", "linux/arm64"),
                             ("runner_version", "1+sha256." + "1" * 64), ("container_image_id", "latest"),
                             ("docker_host_arch", ""), ("wine_version", ""), ("exit_code", 1 << 32),
                             ("exit_code", 1), ("stdout_size", True), ("stderr_size", 4),
                             ("stdout_file", "../stdout.bin"), ("stderr_sha256", "1" * 64)):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                diff.write_json(self.record, dict(meta, **{field: value}))
                self.reference()
        self.record.write_text('{"status":"passed","status":"failed"}')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.reference()
        self.record.unlink()
        with self.assertRaises(FileNotFoundError):
            self.reference()

    def test_substituted_payload(self):
        path = self.folder / "stdout.bin"
        path.write_bytes(b"substituted")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.reference()
        diff.write_json(self.record, dict(diff.read_json(self.record), stdout_sha256=sha256(path.read_bytes()),
                                          stdout_size=path.stat().st_size))
        with self.assertRaisesRegex(ValueError, "stdout mismatch"):
            self.reference()
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            self.reference()
        path.symlink_to(self.image)
        with self.assertRaises(OSError):
            self.reference()
        parent = self.folder.parent
        parent.rename(parent.with_name("moved"))
        parent.symlink_to(parent.with_name("moved"), target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            self.reference()

    def test_directory_record_releases_descriptor(self):
        self.record.unlink()
        self.record.mkdir()
        for _ in range(8):
            fd = os.open(self.record, os.O_RDONLY)
            with patch("artifacts.os.open", return_value=fd), self.assertRaisesRegex(ValueError, "artifact type"):
                self.reference()
            with self.assertRaises(OSError) as closed:
                os.fstat(fd)
            self.assertEqual(closed.exception.errno, errno.EBADF)

    def invoke(self, selection=None, *, forge=None, jobs=1):
        output = self.root / "output"
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            status = diff.run(self.config, selection, binaries=self.binaries, references=self.references,
                              output=output, forge=self.forge if forge is None else forge, suite=self.suite, jobs=jobs)
        return status, diff.read_json(output / self.config / "suite.json")

    def test_standalone_summary_is_checked_before_withdrawing_results(self):
        output = self.root / "output"
        note = self.root / "summary"
        note.write_text("prior\n")
        args = dict(binaries=self.binaries, references=self.references, output=output,
                    forge=self.forge, suite=self.suite, step_summary=note)
        with patch.object(diff, "analyze", return_value=self.selected), \
                patch.object(diff, "lift", side_effect=self.lift_fixture), \
                patch.object(diff.native, "build", side_effect=self.build_fixture), \
                patch.object(diff.native, "execute", self.execute_fixture), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(diff.run(self.config, **args), 0)
            self.assertTrue(note.read_text().startswith("prior\n- Differential debug:"))
            report = output / self.config / "suite.json"
            original = report.read_bytes()
            other = self.root / "other"
            other.mkdir()
            (other / "guest-process.active").touch()
            note.unlink()
            note.symlink_to(other / "absent")
            with self.assertRaisesRegex(ValueError, "Managed or unsettled build"):
                diff.run(self.config, **args)
            self.assertEqual(report.read_bytes(), original)
            # Single-fixture runs never publish a step summary.
            self.assertEqual(diff.run(self.config, self.case["fixture_id"], **args), 0)
            self.assertFalse(note.exists())

    def test_statuses_and_stale_pass_rejection(self):
        name = self.manifest.case["id"]
        report = self.root / "output" / self.config / name / "result.json"
        with patch.object(diff, "analyze", return_value=self.selected) as analyze, patch.object(diff, "lift", side_effect=self.lift_fixture) as lift, \
                patch.object(diff.native, "build", side_effect=self.build_fixture) as build, patch.object(diff.native, "execute") as execute:
            def observed(*args, **kwargs):
                self.execute_fixture(*args, **kwargs)
                return execute.return_value
            execute.side_effect = observed
            execute.return_value = self.wanted
            status, suite = self.invoke()
            self.assertEqual((status, suite["executed"], suite["uncovered"]), (0, 1, 1))
            self.assertEqual((lift.call_count, build.call_count, execute.call_count), (1, 2, 2))
            self.assertEqual([call.args[-1] for call in build.call_args_list], list(diff.VARIANTS))
            passed = diff.read_json(report)
            self.assertEqual(passed["scope"], "function")
            self.assertEqual(passed["forge_sha256"], sha256(self.forge.read_bytes()))
            self.assertEqual(analyze.call_args.args[0], self.forge)
            self.assertEqual(lift.call_args.args[0], self.forge)
            self.assertEqual(execute.call_args.args[1], self.manifest.case["args"])
            execute.return_value = Observation(0, b"divergent", b"")
            status, suite = self.invoke(name)
            self.assertEqual((status, suite["executed"]), (1, 1))
            self.assertEqual(diff.read_json(report)["failure_categories"], ["stdout_mismatch"])
            for mock, error, category in (
                    (execute, ValueError("harness failed"), "native_execution_failure"),
                    (build, ValueError("compiler failed"), "native_compilation_failure"),
                    (analyze, ValueError("ambiguous export"), "analysis_failure"),
                    (lift, ValueError("write failed"), "lifting_failure"),
                    (lift, diff.Unsupported("unsupported opcode"), "unsupported_lifting_capability")):
                previous = mock.side_effect
                mock.side_effect = error
                status, suite = self.invoke(name)
                result = diff.read_json(report)
                self.assertEqual((status, suite["executed"], result["stages"]["comparison"]), (1, 0, "not_run"))
                self.assertEqual(result["failure_categories"], [category])
                self.assertEqual(result["status"], "infrastructure_failure")
                mock.side_effect = previous
        self.image.write_bytes(b"stale")
        status, suite = self.invoke(name)
        self.assertEqual((status, suite["passed"]), (1, 0))
        self.assertEqual(diff.read_json(report)["failure_categories"], ["reference_validation_failure"])
        self.assertFalse((report.parent / "generated").exists())

    def test_parallel_failure_keeps_catalog_order_and_other_results(self):
        last = threading.Event()
        completion = []

        def run_case(manifest, *args):
            name = manifest.case["id"]
            if name == "unit/enabled":
                self.assertTrue(last.wait(5))
                completion.append(name)
                return dict(status="infrastructure_failure", scope="function")
            completion.append(name)
            last.set()
            return dict(status="uncovered", scope=None)

        with patch.object(diff, "run_case", side_effect=run_case):
            status, suite = self.invoke(jobs=2)
        self.assertEqual(status, 1)
        self.assertEqual(completion, ["unit/uncovered", "unit/enabled"])
        self.assertEqual([row["fixture_id"] for row in suite["cases"]], list(reversed(completion)))
        self.assertEqual(suite["uncovered"], 1)
        for name in completion:
            self.assertTrue((self.root / "output/debug" / name / "result.json").is_file())

    def test_invalid_worker_count_keeps_previous_evidence(self):
        _, suite = self.invoke()
        with self.assertRaisesRegex(ValueError, "jobs"):
            self.invoke(jobs=0)
        self.assertEqual(suite, diff.read_json(self.root / "output/debug/suite.json"))

    def test_zero_coverage(self):
        status, suite = self.invoke("unit/uncovered")
        self.assertEqual((status, suite["executed"], suite["uncovered"]), (1, 0, 1))
        self.assertIn("zero differential cases", suite["diagnostic"])
        path = self.root / "empty.json"
        diff.write_json(path, [])
        self.assertEqual(diff.case_definitions(self.catalog, path), {})
        diff.write_json(path, [self.case, self.case])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            diff.case_definitions(self.catalog, path)

    def test_capability_diagnostic_fails_enabled_case(self):
        def reject(args, output, errors):
            diagnostic = dict(schema_version=1, stage="lifting", category="unsupported",
                              code="LIFT_UNSUPPORTED_CONTROL_FLOW", message="changed wording",
                              context=dict(input=str(args[2]), entry_rva=args[args.index("--rva") + 1]))
            errors.write((json.dumps(diagnostic) + "\n").encode())
            return 1

        with patch.object(diff, "analyze", return_value=self.selected), \
                patch.object(diff.native, "command_status", side_effect=reject):
            status, suite = self.invoke(self.case["fixture_id"])
        self.assertEqual((status, suite["blocked"], suite["executed"]), (1, 0, 0))
        result = diff.read_json(self.root / "output/debug/unit/enabled/result.json")
        self.assertEqual(result["status"], "infrastructure_failure")
        self.assertEqual(result["failure_categories"], ["unsupported_lifting_capability"])
        self.assertEqual(result["stages"]["lifting"], "failed")

    def test_compound_execution_reaches_case_and_suite(self):
        execute = diff.native.execute
        killpg = os.killpg

        def deny_probe(pid, sig):
            if sig == 0:
                raise PermissionError("injected absence probe denial")
            return killpg(pid, sig)

        sleeper = "import time; time.sleep(30)"
        for code, options, outcome, original in (
                ("pass", {}, "completed", 0),
                ("raise SystemExit(7)", {}, "harness_error", 7),
                ("raise SystemExit(42)", {"require_zero": False}, "nonzero_exit", 42),
                ("import os; os.kill(os.getpid(), 15)", {}, "signaled", -signal.SIGTERM),
                (sleeper, {"timeout": 0}, "timeout", None),
                ("import os; os.write(1, b'xx'); " + sleeper, {"limit": 1}, "output_limit", None)):
            def observe(exe, args, work, **capture):
                return execute(sys.executable, ["-c", code], work, **options, **capture)

            with self.subTest(outcome=outcome), patch.object(os, "killpg", side_effect=deny_probe), \
                    patch.object(diff, "analyze", return_value=self.selected), \
                    patch.object(diff, "lift", self.lift_fixture), patch.object(diff.native, "build", self.build_fixture), \
                    patch.object(diff.native, "execute", observe):
                self.root = self.root / outcome
                self.root.mkdir()
                status, suite = self.invoke(self.case["fixture_id"])
                self.assertEqual((status, suite["status"]), (1, "failed"))
                case = diff.read_json(self.root / "output/debug/unit/enabled/result.json")
                self.assertEqual(list(case["variants"]), ["baseline"])
                for row in case["variants"].values():
                    self.assertEqual(row["status"], "infrastructure_failure")
                    self.assertEqual((row["execution_outcome"], row["native_process_status"]), (outcome, original))
                    cleanup = row["cleanup"]
                    self.assertEqual(cleanup["status"], "unconfirmed")
                    self.assertTrue(cleanup["direct_reaped"])
                    self.assertFalse(cleanup["group_empty"])
                    self.assertIn("injected absence probe denial", str(cleanup["errors"]))
                    self.assertEqual(cleanup["returncode"], -signal.SIGKILL if original is None else original)

    def test_compound_observer_interrupt_and_build_reports(self):
        killpg = os.killpg

        def probe(pid, sig):
            if not sig:
                raise PermissionError("injected retirement denial")
            return killpg(pid, sig)

        def build(ir, harness, work, config, variant):
            diff.native.phase("configuration", [sys.executable, "-c", "raise SystemExit(6)"],
                              work / "compilation.log")

        for mode in ("build", "observer", "interrupt"):
            def observe(exe, args, work, **capture):
                with diff.native.supervised([sys.executable, "-c", "import time; time.sleep(30)"]):
                    if mode == "interrupt":
                        raise KeyboardInterrupt("injected user stop")
                    raise RuntimeError("injected observer exception")

            with self.subTest(mode=mode), patch.object(os, "killpg", side_effect=probe), \
                    patch.object(diff, "analyze", return_value=self.selected), patch.object(diff, "lift", self.lift_fixture), \
                    patch.object(diff.native, "build", build if mode == "build" else self.build_fixture), \
                    patch.object(diff.native, "execute", observe):
                self.root = self.root / mode
                self.root.mkdir()
                if mode == "interrupt":
                    with self.assertRaisesRegex(KeyboardInterrupt, "injected user stop"):
                        self.invoke(self.case["fixture_id"])
                else:
                    self.assertEqual(self.invoke(self.case["fixture_id"])[0], 1)
                folder = self.root / "output/debug"
                suite = diff.read_json(folder / "suite.json")
                case = diff.read_json(folder / suite["cases"][0]["report"])
                row = case["variants"]["baseline"]
                self.assertEqual((suite["status"], row["status"]), ("failed", "infrastructure_failure"))
                self.assertEqual(row["cleanup"]["status"], "unconfirmed")
                self.assertTrue(row["cleanup"]["direct_reaped"])
                expected = {"build": ("nonzero_exit", 6, "ExecutionFailure"),
                            "interrupt": ("interrupted", None, "KeyboardInterrupt"),
                            "observer": ("observer_failure", None, "RuntimeError")}
                self.assertEqual((row["execution_outcome"], row["native_process_status"], row["error_type"]),
                                 expected[mode])
                self.assertIn(row["original_diagnostic"], row["diagnostic"])

    def test_preflight_errors_do_not_launch_lift(self):
        missing_rows = dict(schema_version=1, functions=[])
        inspection = dict(schema_version=1, inspection=dict(status="completed", root_module=0),
                          modules=[dict(machine="AMD64", image_kind="exe", exports=[dict(names=["sum"], rva="0x10")])])
        for name, preflight in (
                ("enabled", lambda *args: diff.resolve_export(inspection, missing_rows, "sum")),
                ("uncovered", lambda *args: self.selected)):
            with self.subTest(name=name), patch.object(diff, "analyze", side_effect=preflight), patch.object(diff, "lift") as lift:
                fixture_id = "unit/" + name
                diff.write_json(self.suite / "cases.json", [dict(self.case, fixture_id=fixture_id)])
                status, _ = self.invoke(fixture_id)
                result = diff.read_json(self.root / "output/debug" / fixture_id / "result.json")
                stage = "analysis" if name == "enabled" else "lifting"
                self.assertEqual((status, result["failure_categories"]), (1, [stage + "_failure"]))
                self.assertEqual(result["stages"][stage], "failed")
                self.assertEqual(result["stages"]["native_compilation"], "not_run")
                lift.assert_not_called()

    def test_input_root_cannot_be_used_as_output(self):
        original = self.record.read_bytes()
        with self.assertRaisesRegex(ValueError, "overlaps input"):
            diff.run(self.config, binaries=self.binaries, references=self.references,
                     output=self.references, suite=self.suite)
        self.assertEqual(self.record.read_bytes(), original)

    def test_overlap_through_case_alias_preserves_inputs_and_report(self):
        if not (self.root / "SUITE").exists() or not (self.root / "SUITE").samefile(self.suite):
            self.skipTest("requires a case-insensitive volume")
        for kind in ("binaries", "references"):
            for input_inside_output in (True, False):
                with self.subTest(kind=kind, input_inside_output=input_inside_output):
                    base = self.root / f"{kind}-{input_inside_output}"
                    (base / "debug").mkdir(parents=True)
                    nested = base / "DEBUG" / "nested"
                    source, output = (nested, base) if input_inside_output else (base, nested)
                    inputs = dict(binaries=self.binaries, references=self.references)
                    inputs[kind] = source
                    if kind == "references" and input_inside_output:
                        nested.mkdir()
                        downloads = self.root / "downloads"
                        downloads.symlink_to(nested, target_is_directory=True)
                        source = nested / "wine"
                        inputs[kind] = downloads / "wine"
                    marker = source / "debug/input.bin"
                    summary = output / "debug/suite.json"
                    for path, data in ((marker, b"input"), (summary, b"previous report")):
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(data)
                    with self.assertRaisesRegex(ValueError, "overlaps input"):
                        diff.run("debug", output=output, suite=self.suite, **inputs)
                    self.assertEqual(marker.read_bytes(), b"input")
                    self.assertEqual(summary.read_bytes(), b"previous report")

    def test_cli_selects_forge(self):
        args = ["--all", "--config", self.config]
        with patch.object(diff, "run", return_value=0) as run:
            self.assertEqual(diff.main(args), 0)
            self.assertEqual(run.call_args.kwargs["forge"], diff.DEFAULT_FORGE)
            relative = os.path.relpath(self.forge)
            self.assertEqual(diff.main([*args, "--forge", relative]), 0)
            self.assertEqual(run.call_args.kwargs["forge"], self.forge)
        absent = self.root / "missing forge"
        status, _ = self.invoke(self.case["fixture_id"], forge=absent)
        report = diff.read_json(self.root / "output/debug/unit/enabled/result.json")
        self.assertEqual(status, 1)
        self.assertEqual(report["failure_categories"], ["analysis_failure"])
        self.assertIn(str(absent), report["diagnostic"])
        self.assertEqual(report["stages"]["lifting"], "not_run")

    def test_cleanup_preserves_selected_forge(self):
        output = self.root / "output"
        folder = output / self.config
        folder.mkdir(parents=True)
        selected = folder / "custom-forge"
        selected.write_bytes(b"selected executable")
        with self.assertRaisesRegex(ValueError, "overlaps selected Forge"):
            self.invoke(forge=selected)
        self.assertEqual(selected.read_bytes(), b"selected executable")

    def test_successful_commands_without_product_fail_compilation(self):
        def configure_only(args, log, *, timeout):
            if "-B" in args:
                directory = args[args.index("-B") + 1] / "tests"
                directory.mkdir()
                (directory / "native-inputs-Debug.txt").write_text(str(self.forge) + "\n")

        with patch.object(diff, "analyze", return_value=self.selected), patch.object(diff, "lift", side_effect=self.lift_fixture), \
                patch.object(diff.native, "command", configure_only), patch.object(diff.platform, "system", return_value="Darwin"), \
                patch.object(diff.platform, "machine", return_value="arm64"):
            status, _ = self.invoke(self.case["fixture_id"])
        report = diff.read_json(self.root / "output/debug/unit/enabled/result.json")
        self.assertEqual(status, 1)
        self.assertEqual(report["failure_categories"], ["native_compilation_failure"])
        self.assertIn("executable harness", report["diagnostic"])
        self.assertEqual(report["stages"]["native_execution"], "not_run")
        self.assertEqual(report["stages"]["comparison"], "not_run")


class LiftDiagnosticTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.ir = self.work / diff.CANONICAL_IR
        self.ir.parent.mkdir()
        self.image = self.work / "source.exe"
        self.image.write_bytes(b"MZ\x90\x55\xc3\xcc\xcc")
        self.selected = diff.SelectedFunction(0x10, 0x15, 2, "exe", False)
        self.rva = "0x10"
        self.forge = self.work / "forge"
        self.diagnostic = dict(schema_version=1, stage="lifting", category="unsupported",
                               code="LIFT_UNSUPPORTED_INSTRUCTION", message="explanation",
                               context=dict(input=str(self.image), entry_rva=self.rva, end_rva="0x15",
                                            instruction_rva="0x11", opcode="PUSH64r", bytes="55",
                                            signature="i64(i64,i64)", block_rva="0x10"))
        self.raw = self.encode(self.diagnostic)

    @staticmethod
    def encode(record):
        return (json.dumps(record) + "\n").encode("utf-8")

    def lift(self, status, stderr, *, stdout=b"", produce=False):
        self.forge.write_text(
            f"#!{sys.executable}\n"
            "import os, sys\nfrom pathlib import Path\n"
            "assert sys.argv[-2:] == ['--diagnostics-format', 'json']\n"
            f"if {produce}: Path(sys.argv[sys.argv.index('--output')+1]).write_bytes(b'IR')\n"
            f"os.write(1, {stdout!r})\nos.write(2, {stderr!r})\n"
            f"if {status} < 0: os.kill(os.getpid(), {-status})\n"
            f"sys.exit({status})\n")
        self.forge.chmod(0o755)
        diff.lift(self.forge, self.image, {"signature": "i64(i64,i64)"}, self.selected, self.ir)

    def test_full_diagnostic_and_prose_independence(self):
        for category, stage, code, kind in (
                ("unsupported", "lifting", "LIFT_UNSUPPORTED_INSTRUCTION", diff.Unsupported),
                ("internal", "verification", "IR_VERIFICATION_FAILED", ValueError),
                ("invalid_input", "pe", "INVALID_PE", ValueError),
                ("io", "publication", "OUTPUT_WRITE", ValueError)):
            with self.subTest(code=code):
                context = dict(input=str(self.image), entry_rva=self.rva)
                if stage == "publication":
                    context["output"] = str(self.ir)
                diagnostic = dict(self.diagnostic, category=category, stage=stage, code=code, context=context,
                                  message="m" * 5000 + ": unsupported instruction or operand width")
                raw = self.encode(diagnostic)
                with self.assertRaises(ValueError) as error:
                    self.lift(1, raw)
                self.assertIs(type(error.exception), kind)
                self.assertIn(code, str(error.exception))
                self.assertEqual((self.work / "lifting.log").read_bytes(), raw)

    def test_target_failure_is_not_guest_capability_evidence(self):
        for category, codes in (("invalid_input", ("GUEST_CONFIGURATION_INVALID", "NATIVE_TARGET_INVALID")),
                                ("unsupported", ("NATIVE_TARGET_UNSUPPORTED", "NATIVE_ABI_INCOMPATIBLE"))):
            for code in codes:
                with self.subTest(code=code):
                    context = dict(input=str(self.image), entry_rva=self.rva, architecture="AMD64")
                    record = dict(self.diagnostic, stage="target", category=category, code=code, context=context)
                    with self.assertRaises(ValueError) as error:
                        self.lift(1, self.encode(record))
                    self.assertIs(type(error.exception), ValueError)
                    self.assertIn(code, str(error.exception))
                    context["architecture"] = "ARM64"
                    with self.assertRaisesRegex(ValueError, "guest architecture"):
                        lift_diagnostics.parse_diagnostic(self.encode(record), self.image, self.selected, self.ir)

    def test_invalid_diagnostic(self):
        def changed(**values):
            return self.encode(dict(self.diagnostic, **values))

        def context(**values):
            return changed(context=dict(self.diagnostic["context"], **values))

        for raw in (
                b"", b"\xff\n", b"not json\n", b"{}\n", self.raw[:-1], self.raw[:-7] + b"\n",
                self.raw + b"\n", self.raw + self.raw, b"forge: " + self.raw, self.raw + b"trailing",
                self.raw.replace(b'"code":', b'"code":"duplicate","code":'),
                self.raw.replace(b'"input":', b'"input":"duplicate","input":'),
                changed(schema_version=True), changed(schema_version=2), changed(extra=True),
                changed(stage=[]), changed(category="unknown"), changed(code="UNKNOWN"),
                changed(category="internal"), changed(stage="analysis"), changed(code=None),
                changed(context=None), changed(message=""), changed(message=1), changed(message=chr(0xd800)),
                changed(stage="pe", category="invalid_input", code="NOT_DLL"),
                changed(stage="publication", category="invalid_input", code="OUTPUT_ALIAS"),
                changed(stage="publication", category="io", code="OUTPUT_CLOSE"),
                context(input="another.exe"), context(output="other.ll"), context(entry_rva="0x11"),
                context(instruction_rva="0x15"), context(end_rva="0x10"), context(end_rva=0x14),
                context(instruction_rva="0x100000000"), context(opcode=3), context(architecture=""),
                context(bytes="xyz"), context(file_offset=True), context(file_offset=-1),
                context(signature="register-state"), context(block_rva="0x12"),
                context(block_rva="0xf"), context(branch_target=15), context(unknown="field")):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                lift_diagnostics.parse_diagnostic(raw, self.image, self.selected, self.ir)

    def test_control_flow_diagnostic_target(self):
        self.image.write_bytes(b"MZ\xeb\x80")
        context = dict(self.diagnostic["context"], instruction_rva=self.rva, opcode="JMP_1",
                       bytes="eb80", branch_target=-110)
        record = dict(self.diagnostic, code="LIFT_UNSUPPORTED_CONTROL_FLOW", context=context)
        self.assertEqual(lift_diagnostics.parse_diagnostic(self.encode(record), self.image,
                         self.selected, self.ir)["context"]["branch_target"], -110)
        for target in (True, "0xffffffff", -(1 << 32), 1 << 33):
            with self.subTest(target=target), self.assertRaises(ValueError):
                invalid = dict(record, context=dict(context, branch_target=target))
                lift_diagnostics.parse_diagnostic(self.encode(invalid), self.image, self.selected, self.ir)

    def test_writable_code_entry_diagnostic(self):
        request = dict(input=str(self.image), entry_rva=self.rva, end_rva="0x15", file_offset=2)
        record = dict(self.diagnostic, stage="entry", code="ENTRY_WRITABLE_CODE", context=request)
        writable = dataclasses.replace(self.selected, writable_code=True)
        self.assertEqual(lift_diagnostics.parse_diagnostic(self.encode(record), self.image, writable,
                                                           self.ir)["code"], "ENTRY_WRITABLE_CODE")
        # Immutable inspected code cannot produce the restriction, and writable code cannot be
        # reported as an ordinary instruction failure.
        with self.assertRaises(ValueError):
            lift_diagnostics.parse_diagnostic(self.encode(record), self.image, self.selected, self.ir)
        with self.assertRaises(ValueError):
            lift_diagnostics.parse_diagnostic(self.raw, self.image, writable, self.ir)

    def test_context_agrees_with_code_and_source(self):
        request = dict(input=str(self.image), entry_rva=self.rva)
        location = dict(self.diagnostic["context"], file_offset=3)

        def parse(stage, category, code, context):
            record = dict(self.diagnostic, stage=stage, category=category, code=code, context=context)
            return lift_diagnostics.parse_diagnostic(self.encode(record), self.image, self.selected, self.ir)

        parse("lifting", "unsupported", "LIFT_IMAGE_MEMORY", location)
        parse("lifting", "unsupported", "LIFT_UNSUPPORTED_INSTRUCTION", location)
        parse("lifting", "unsupported", "LIFT_UNSUPPORTED_INSTRUCTION", self.diagnostic["context"])
        for stage, category, code, context in (
                ("pe", "unsupported", "UNSUPPORTED_ARCHITECTURE", dict(request, architecture="i386")),
                ("entry", "unsupported", "ENTRY_DLL", request),
                ("entry", "unsupported", "ENTRY_UNWIND_VERSION", request),
                ("entry", "unsupported", "ENTRY_CHAINED_FRAGMENT", request),
                ("entry", "unsupported", "ENTRY_RELOCATION_OVERLAP", request),
                ("entry", "unsupported", "ENTRY_WRITABLE_CODE", request),
                ("lifting", "unsupported", "LIFT_FUNCTION_SIZE", request),
                ("lifting", "unsupported", "LIFT_UNSUPPORTED_INSTRUCTION", dict(location, end_rva="0x2000")),
                ("lifting", "unsupported", "LIFT_UNSUPPORTED_INSTRUCTION", dict(location, bytes="4d5a", file_offset=0)),
                ("lifting", "unsupported", "LIFT_UNSUPPORTED_INSTRUCTION", dict(request, instruction_rva="0x15")),
                ("lifting", "unsupported", "LIFT_UNSUPPORTED_INSTRUCTION", dict(request, instruction_rva="0x10", bytes="4d5a")),
                ("lifting", "unsupported", "LIFT_UNSUPPORTED_INSTRUCTION", dict(location, bytes="90")),
                ("lifting", "unsupported", "LIFT_UNSUPPORTED_INSTRUCTION", dict(location, file_offset=5)),
                ("lifting", "unsupported", "LIFT_UNSUPPORTED_INSTRUCTION", dict(request, instruction_rva="0x11", file_offset=5)),
                ("lifting", "unsupported", "LIFT_UNSUPPORTED_INSTRUCTION", dict(location, bytes="55555555")),
                ("lifting", "unsupported", "LIFT_UNSUPPORTED_INSTRUCTION", dict(location, output=str(self.ir))),
                ("lifting", "unsupported", "LIFT_FUNCTION_SIZE", location),
                ("lifting", "invalid_input", "LIFT_INVALID_ENCODING", location),
                ("publication", "io", "OUTPUT_WRITE", dict(location, output=str(self.ir))),
                ("entry", "unsupported", "ENTRY_DLL", location),
                ("pe", "unsupported", "UNSUPPORTED_ARCHITECTURE", request),
                ("pe", "unsupported", "UNSUPPORTED_ARCHITECTURE", dict(request, architecture="amd64")),
                ("pe", "invalid_input", "INVALID_PE", dict(request, architecture="arm64"))):
            with self.subTest(code=code, context=context), self.assertRaises(ValueError):
                parse(stage, category, code, context)

    def test_short_relative_jump_diagnostic(self):
        for raw, valid in (("eb80", True), ("40eb80", True), ("90eb80", False), ("4048eb80", False)):
            with self.subTest(raw=raw):
                encoded = bytes.fromhex(raw)
                self.image.write_bytes(b"MZ" + encoded)
                ctx = dict(self.diagnostic["context"], instruction_rva=self.rva, bytes=raw,
                           opcode="JMP_1", branch_target=0x10 + len(encoded) - 128)
                report = dict(self.diagnostic, category="invalid_input", code="LIFT_INVALID_BRANCH_TARGET", context=ctx)
                if valid:
                    self.assertEqual(lift_diagnostics.parse_diagnostic(self.encode(report), self.image,
                                     self.selected, self.ir), report)
                else:
                    with self.assertRaisesRegex(ValueError, "relative JMP encoding"):
                        lift_diagnostics.parse_diagnostic(self.encode(report), self.image, self.selected, self.ir)

    def test_invalid_table_target_requires_register_jump_bytes(self):
        for encoded, valid in [(b"\xff\xe0", True), (b"\x41\xff\xe1", True),
                               (b"\xff\x20", False), (b"\xe8\x00", False)]:
            with self.subTest(encoded=encoded.hex()):
                self.image.write_bytes(b"MZ" + encoded)
                context = dict(self.diagnostic["context"], instruction_rva=self.rva, opcode="JMP64r",
                               bytes=encoded.hex(), branch_target=-10)
                record = dict(self.diagnostic, category="invalid_input", code="LIFT_INVALID_BRANCH_TARGET",
                              context=context)
                if valid:
                    self.assertEqual(lift_diagnostics.parse_diagnostic(self.encode(record), self.image,
                                     self.selected, self.ir), record)
                else:
                    with self.assertRaisesRegex(ValueError, "register jump encoding"):
                        lift_diagnostics.parse_diagnostic(self.encode(record), self.image, self.selected, self.ir)

    def test_pe_failure_at_dispatch_verifies_source_location(self):
        self.image.write_bytes(b"MZ\xff\xe0")
        context = dict(self.diagnostic["context"], instruction_rva=self.rva, file_offset=2,
                       opcode="JMP64r", bytes="ffe0")
        record = dict(self.diagnostic, stage="pe", category="invalid_input", code="INVALID_PE",
                      context=context)
        self.assertEqual(lift_diagnostics.parse_diagnostic(self.encode(record), self.image,
                         self.selected, self.ir), record)
        for changed in (dict(file_offset=3), dict(bytes="ffe1"), dict(opcode="JMP64m")):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                lift_diagnostics.parse_diagnostic(self.encode(dict(record, context=dict(context, **changed))),
                                                  self.image, self.selected, self.ir)

    def test_iat_pe_diagnostic_requires_a_matching_slot(self):
        for prefix in ("", "48", "d500"):
            with self.subTest(prefix=prefix):
                raw = bytes.fromhex(prefix + "ff15f8ffffff")
                self.image.write_bytes(b"MZ" + raw)
                selected = diff.SelectedFunction(0x10, 0x10 + len(raw), 2, "exe", False)
                context = dict(self.diagnostic["context"], instruction_rva="0x10", end_rva=hex(selected.end),
                               file_offset=2, opcode="CALL64m", bytes=raw.hex(), iat_slot_rva=hex(selected.end - 8))
                record = dict(self.diagnostic, stage="pe", category="invalid_input", code="INVALID_PE", context=context)
                self.assertEqual(lift_diagnostics.parse_diagnostic(self.encode(record), self.image, selected, self.ir), record)
                for key in ("iat_slot_rva", "bytes"):
                    missing = {k: v for k, v in context.items() if k != key}
                    with self.assertRaises(ValueError):
                        lift_diagnostics.parse_diagnostic(self.encode(dict(record, context=missing)), self.image,
                                                          selected, self.ir)

    def test_rejected_call_prefix_requires_matching_instruction_bytes(self):
        for encoded, reported, valid in [("f3ffd0", "f3ffd0", True), ("f3ffd0", "f3ffd1", False),
                                          ("f3ff10", "f3ff10", False), ("41ffd0", "41ffd0", False),
                                          ("40d500ffd0", "40d500ffd0", False), ("f0ffd0", "f0ffd0", False),
                                          ("f3f0ffd0", "f3f0ffd0", False)]:
            with self.subTest(encoded=encoded, reported=reported):
                self.image.write_bytes(b"MZ" + bytes.fromhex(encoded))
                context = dict(self.diagnostic["context"], instruction_rva=self.rva, opcode="CALL64r", bytes=reported)
                record = dict(self.diagnostic, code="LIFT_UNSUPPORTED_PREFIX", context=context)
                if valid:
                    self.assertEqual(lift_diagnostics.parse_diagnostic(self.encode(record), self.image,
                                     self.selected, self.ir), record)
                else:
                    with self.assertRaises(ValueError):
                        lift_diagnostics.parse_diagnostic(self.encode(record), self.image, self.selected, self.ir)

    def test_invalid_call_target_verifies_displacement(self):
        self.image.write_bytes(b"MZ\xe8\x00\x00\x00\x80")
        context = dict(self.diagnostic["context"], instruction_rva="0x10", opcode="CALL64pcrel32",
                       bytes="e800000080", branch_target=0x15 - (1 << 31))
        record = dict(self.diagnostic, category="invalid_input", code="LIFT_INVALID_CALL_TARGET",
                      context=context)
        self.assertEqual(lift_diagnostics.parse_diagnostic(self.encode(record), self.image,
                         self.selected, self.ir), record)
        for bad in (dict(branch_target=0x15 + (1 << 31)), dict(opcode="CALL64r")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                changed = dict(record, context=dict(context, **bad))
                lift_diagnostics.parse_diagnostic(self.encode(changed), self.image, self.selected, self.ir)

    def test_callee_location_uses_independent_reports(self):
        self.image.write_bytes(self.image.read_bytes() + b"\x0f\x0b")
        module = dict(sections=[dict(rva="0x8", virtual_size=2, raw_size=2, permissions="r-x",
                                     file_offset=7)], image_kind="exe", relocations=[])
        (self.work / "inspect.json").write_text(json.dumps(dict(modules=[module])))
        row = dict(start_rva="0x8", end_rva="0xa", liftable=True, status="valid")
        (self.work / "analysis.json").write_text(json.dumps(dict(functions=[row])))
        context = dict(self.diagnostic["context"], function_rva="0x8", block_rva="0x8",
                       instruction_rva="0x8", file_offset=7, opcode="TRAP", bytes="0f0b")

        with self.assertRaises(diff.Unsupported):
            self.lift(1, self.encode(dict(self.diagnostic, context=context)))

        for bad in (dict(function_rva="0x9"), dict(block_rva="0x7"), dict(file_offset=0),
                    dict(instruction_rva="0xa"), dict(bytes="0f90"), dict(end_rva="0xa")):
            with self.subTest(bad=bad), self.assertRaises(ValueError) as error:
                self.lift(1, self.encode(dict(self.diagnostic, context=dict(context, **bad))))
            self.assertNotIsInstance(error.exception, diff.Unsupported)

    def test_unrecorded_callee_requires_linked_call_evidence(self):
        self.image.write_bytes(b"MZ\xe8\x0b\x00\x00\x00\xc3\x0f\x0b")
        self.selected = diff.SelectedFunction(0x10, 0x16, 2, "exe", False)
        module = dict(sections=[dict(rva="0x10", virtual_size=6, raw_size=6, permissions="r-x", file_offset=2),
                                dict(rva="0x20", virtual_size=2, raw_size=2, permissions="r-x", file_offset=8)],
                      image_kind="exe", image_base_va="0x1000", relocations=[])
        (self.work / "inspect.json").write_text(json.dumps(dict(modules=[module])))
        row = dict(start_rva="0x10", end_rva="0x16", liftable=True, status="valid")
        (self.work / "analysis.json").write_text(json.dumps(dict(functions=[row])))
        context = dict(self.diagnostic["context"], function_rva="0x20", block_rva="0x20", end_rva="0x16",
                       instruction_rva="0x20", file_offset=8, opcode="TRAP", bytes="0f0b",
                       caller_rva="0x10", call_site_rva="0x10")

        def lift(**changes):
            listing = {0x1010: ("call 0x1020", 0x1015), 0x1015: ("ret", 0x1016)}
            with patch.object(diff, "caller_decoder", return_value=listing.__getitem__):
                self.lift(1, self.encode(dict(self.diagnostic, context=dict(context, **changes))))

        with self.assertRaises(diff.Unsupported):
            lift()
        for changes in (dict(caller_rva="0x20"), dict(call_site_rva="0x11"),
                        dict(function_rva="0x21"), dict(instruction_rva="0x22"), dict(bytes="ffff")):
            with self.subTest(changes=changes), self.assertRaises(ValueError) as error:
                lift(**changes)
            self.assertNotIsInstance(error.exception, diff.Unsupported)

    def test_size_limit_uses_discovered_extent(self):
        context = dict(input=str(self.image), entry_rva=self.rva)
        diagnostic = dict(self.diagnostic, code="LIFT_FUNCTION_SIZE", context=context)
        for size in (5, 65536, 65537):
            selected = diff.SelectedFunction(0x10, 0x10 + size, 2, "exe", False)
            raw = self.encode(diagnostic)
            if size <= 65536:
                with self.assertRaisesRegex(ValueError, "contradicts"):
                    lift_diagnostics.parse_diagnostic(raw, self.image, selected, self.ir)
            else:
                self.assertEqual(lift_diagnostics.parse_diagnostic(raw, self.image, selected, self.ir), diagnostic)

    def test_command_status_and_artifact_must_agree(self):
        for status, stderr, stdout, produce in (
                (0, self.raw, b"", True), (0, b"", b"", False), (0, b"", b"prose", True),
                (1, self.raw, b"", True), (1, b"", self.raw, False), (1, b"", b"", False),
                (1, b"forge: " + self.raw, b"", False), (2, self.raw, b"", False),
                (-signal.SIGTERM, self.raw, b"", False)):
            with self.subTest(status=status, stderr=stderr, stdout=stdout, produce=produce):
                self.ir.unlink(missing_ok=True)
                with self.assertRaises(ValueError) as error:
                    self.lift(status, stderr, stdout=stdout, produce=produce)
                self.assertNotIsInstance(error.exception, diff.Unsupported)
                self.assertEqual((self.work / "lifting.log").read_bytes(), stderr)
                self.assertEqual((self.work / "lifting.stdout").read_bytes(), stdout)
        self.lift(0, b"", produce=True)
        with self.assertRaisesRegex(ValueError, "fresh output"):
            self.lift(0, b"")

    def test_recognized_function_lift_codes_match_forge(self):
        catalog = (diff.SUITE.parents[1] / "compiler/src/diagnostics.def").read_text()
        expected = set()
        row = r'FORGE_FAILURE\(\w+,\s*"(\w+)",\s*"(\w+)",\s*"(\w+)",\s*"\w+"\)'
        for line in catalog.splitlines():
            if not line.strip() or line.lstrip().startswith("//"):
                continue
            match = re.fullmatch(row, line.strip())
            self.assertIsNotNone(match, line)
            code, stage, category = match.groups()
            expected.add((stage, category, code))
        actual = {(stage, category, code) for (stage, category), codes in lift_diagnostics.FAILURE_KINDS.items()
                  for code in codes}
        # The differential runner requests function IR. It must reject a diagnostic
        # produced by another command or output mode, even when the code is genuine.
        native_codes = {row for row in expected if row[0] in ("optimization", "codegen", "linking")}
        self.assertEqual(startup.EXECUTABLE_FAILURES, native_codes | {
            ("entry", "unsupported", "EXECUTABLE_UNSUPPORTED_STARTUP"),
            ("publication", "invalid_input", "OUTPUT_ALIAS"),
        })
        other = startup.EXECUTABLE_FAILURES | {("pe", "invalid_input", "NOT_DLL")}
        self.assertTrue(actual.isdisjoint(other))
        self.assertEqual(actual | other, expected)


class WritableTargetDiagnosticTests(unittest.TestCase):
    """Source-bound controls; real compiler records are exercised by WritableCode."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.image = self.work / "target.exe"
        self.ir = self.work / "generated/lifted.ll"
        self.ir.parent.mkdir()
        self.forge = self.work / "forge"

    def fixture(self, mode="direct", *, recorded=True, writable=True, relocated=False):
        base, root, target = 0x140000000, 0x1000, 0x2000
        if mode == "direct":
            body = b"\xe8" + struct.pack("<i", target - root - 5) + b"\xc3"
            listing = {root: (f"call {base + target:#x}", root + 5), root + 5: ("ret", root + 6)}
            site, opcode, size = root, "CALL64pcrel32", 5
        elif mode == "lea":
            body = b"\x48\x8d\x05" + struct.pack("<i", target - root - 7) + b"\xff\xd0\xc3"
            listing = {root: (f"lea rax, [rip + {target - root - 7:#x}]", root + 7),
                       root + 7: ("call rax", root + 9), root + 9: ("ret", root + 10)}
            site, opcode, size = root + 7, "CALL64r", 2
        elif mode == "cell":
            body = b"\x48\x8b\x05" + struct.pack("<i", 0x3000 - root - 7) + bytes.fromhex("488b004885c07402ffd0c3")
            listing = {root: (f"mov rax, qword ptr [rip + {0x3000 - root - 7:#x}]", root + 7),
                       root + 7: ("mov rax, qword ptr [rax]", root + 10),
                       root + 10: ("test rax, rax", root + 13),
                       root + 13: (f"je {base + root + 17:#x}", root + 15),
                       root + 15: ("call rax", root + 17), root + 17: ("ret", root + 18)}
            site, opcode, size = root + 15, "CALL64r", 2
        elif mode == "tail":
            body = b"\xe9" + struct.pack("<i", target - root - 5)
            listing = {root: (f"jmp {base + target:#x}", root + 5)}
            site, opcode, size = root, "JMP_4", 5
        else:
            raise AssertionError(mode)
        self.listing = {base + address: (text, base + end) for address, (text, end) in listing.items()}
        data = bytearray(0xa00)
        data[:2] = b"MZ"
        struct.pack_into("<I", data, 0x3c, 0x80)
        data[0x80:0x84] = b"PE\0\0"
        struct.pack_into("<H", data, 0x86, 3)
        struct.pack_into("<H", data, 0x94, 0xf0)
        opt = 0x98
        struct.pack_into("<Q", data, opt + 24, base)
        struct.pack_into("<I", data, opt + 56, 0x4000)
        sections = []
        for index, (name, rva, offset, extent, flags) in enumerate((
                (".text", root, 0x400, len(body), 0x60000020),
                (".wcode", target, 0x600, 16, 0xe0000020 if writable else 0x60000020),
                (".rdata", 0x3000, 0x800, 16, 0x40000040))):
            struct.pack_into("<8sIIIIIIHHI", data, opt + 0xf0 + 40 * index, name.encode(), extent, rva,
                             0x200, offset, 0, 0, 0, 0, flags)
            permissions = "".join(letter if flags & mask else "-" for letter, mask in
                                  (("r", 0x40000000), ("w", 0x80000000), ("x", 0x20000000)))
            sections.append(dict(name=name, rva=hex(rva), virtual_size=extent, raw_size=0x200,
                                 file_offset=offset, permissions=permissions, discardable=False))
        data[0x400:0x400 + len(body)] = body
        data[0x600:0x606] = bytes.fromhex("b82d000000c3")
        struct.pack_into("<QQ", data, 0x800, base + 0x3008, base + target)
        self.image.write_bytes(data)
        self.module = dict(sections=sections, image_base_va=hex(base), image_kind="exe",
                           relocations=[dict(entries=[dict(rva=hex(target), type=10)])] if relocated else [])
        rows = [dict(start_rva=hex(root), end_rva=hex(root + len(body)), liftable=True, status="valid")]
        if recorded:
            rows.append(dict(start_rva=hex(target), end_rva=hex(target + 6), liftable=True, status="valid"))
        self.analysis = dict(functions=rows)
        self.save_reports()
        self.selected = diff.resolve_function(self.module, self.analysis, root, "root")
        self.target_kind = "recorded" if recorded else "inferred_leaf"
        self.record = dict(schema_version=1, stage="lifting", category="unsupported",
                           code="LIFT_UNSUPPORTED_CONTROL_FLOW", message="prose is not evidence",
                           context=dict(input=str(self.image), entry_rva=hex(root), end_rva=hex(root + len(body)),
                                        instruction_rva=hex(site), block_rva=hex(root), opcode=opcode,
                                        bytes=body[site - root:site - root + size].hex(), branch_target=target))
        return site

    def save_reports(self):
        (self.work / "inspect.json").write_text(json.dumps(dict(modules=[self.module])))
        (self.work / "analysis.json").write_text(json.dumps(self.analysis))

    def validate(self, record=None, *, kind=None):
        raw = (json.dumps(record or self.record) + "\n").encode()
        # Unit controls isolate caller reconstruction. The integration counterpart
        # runs the actual recovery_contract PE/fixup checks and LLVM disassembler.
        with patch.object(diff, "caller_decoder", return_value=self.listing.__getitem__), \
                patch("native.capture", return_value=subprocess.CompletedProcess([], 0, "", "")):
            return diff.validate_writable_target_failure(raw, self.image, self.selected, self.ir, self.forge,
                                                         target_rva=0x2000, target_kind=kind or self.target_kind)

    def test_recorded_and_inferred_writable_targets(self):
        for mode, recorded in (("direct", True), ("direct", False), ("lea", True), ("lea", False),
                               ("cell", True), ("cell", False), ("tail", True)):
            with self.subTest(mode=mode, recorded=recorded):
                self.fixture(mode, recorded=recorded)
                observed = self.validate()
                self.assertTrue(observed.writable_code)
                self.assertEqual(observed.recorded, recorded)
                self.assertEqual((observed.section.name, observed.section.permissions), (".wcode", "rwx"))

    def test_generic_unsupported_does_not_establish_writable_reason(self):
        self.fixture(writable=False)
        raw = (json.dumps(self.record) + "\n").encode()
        with patch.object(diff, "caller_decoder", return_value=self.listing.__getitem__):
            self.assertEqual(diff.parse_lift_failure(raw, self.image, self.selected, self.ir, self.forge), self.record)
        with self.assertRaisesRegex(ValueError, "does not independently establish"):
            self.validate()

    def test_target_owner_and_evidence_sensitivity(self):
        self.fixture()
        for updates in (dict(branch_target=0x2001), dict(function_rva="0x2000"),
                        dict(instruction_rva="0x1001"), dict(opcode="JMP_4")):
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                self.validate(dict(self.record, context=dict(self.record["context"], **updates)))
        for missing in ("branch_target", "instruction_rva", "bytes", "opcode"):
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                self.validate(dict(self.record, context={k: v for k, v in self.record["context"].items() if k != missing}))
        with self.assertRaisesRegex(ValueError, "recovery class"):
            self.validate(kind="inferred_leaf")
        entry = dict(input=str(self.image), entry_rva="0x1000", end_rva=hex(self.selected.end))
        with self.assertRaises(ValueError):
            self.validate(dict(self.record, stage="entry", code="ENTRY_WRITABLE_CODE", context=entry))

    def test_permission_observation_is_bound_to_snapshot(self):
        self.fixture(writable=False)
        self.module["sections"][1]["permissions"] = "rwx"
        self.save_reports()
        with self.assertRaisesRegex(ValueError, "contradicts the PE snapshot"):
            self.validate()
        self.fixture()
        self.module["sections"][1]["permissions"] = "r-x"
        self.save_reports()
        with self.assertRaisesRegex(ValueError, "contradicts the PE snapshot"):
            self.validate()

    def test_path_specific_relocation_precedence(self):
        self.fixture(relocated=True)
        with self.assertRaisesRegex(ValueError, "relocation rejection precedes"):
            self.validate()
        for mode, recorded in (("direct", False), ("tail", True)):
            with self.subTest(mode=mode, recorded=recorded):
                self.fixture(mode, recorded=recorded, relocated=True)
                self.assertTrue(self.validate().relocation_overlap)

    def test_missing_or_ineligible_caller_and_target(self):
        self.fixture()
        self.analysis["functions"] = self.analysis["functions"][1:]
        self.save_reports()
        with self.assertRaisesRegex(ValueError, "no discovered function"):
            self.validate()
        self.fixture()
        self.analysis["functions"][1]["liftable"] = False
        self.analysis["functions"][1]["unwind_version"] = 2
        self.save_reports()
        with self.assertRaisesRegex(ValueError, "ineligible"):
            self.validate()
        self.fixture()
        self.module["sections"] = self.module["sections"][:1]
        self.save_reports()
        with self.assertRaisesRegex(ValueError, "executable file-backed"):
            self.validate()

    def test_inferred_window_retains_writability_and_bounds(self):
        for writable in (False, True):
            with self.subTest(writable=writable):
                site = self.fixture(recorded=False, writable=writable)
                with patch.object(diff, "caller_decoder", return_value=self.listing.__getitem__):
                    leaf = diff.resolve_leaf_window(self.module, self.analysis, self.image,
                                                   0x2000, 0x1000, site, self.forge)
                self.assertFalse(leaf.recorded)
                self.assertEqual((leaf.start, leaf.end, leaf.file_offset), (0x2000, 0x2010, 0x600))
                self.assertEqual(leaf.writable_code, writable)
                self.assertEqual(leaf.entry_restriction(), "ENTRY_WRITABLE_CODE" if writable else None)

    def test_guarded_cell_needs_dominating_guard_and_immutable_pointers(self):
        self.fixture("cell")
        changed = dict(self.listing)
        changed[0x14000100d] = ("je 0x14000100f", 0x14000100f)
        self.listing = changed
        with self.assertRaises(ValueError):
            self.validate()
        self.fixture("cell")
        data = bytearray(self.image.read_bytes())
        struct.pack_into("<I", data, 0x98 + 0xf0 + 2 * 40 + 36, 0xc0000040)
        self.image.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "immutable non-executable"):
            self.validate()


class AnalysisTests(unittest.TestCase):
    def test_range_and_export_identity(self):
        item = dict(names=["sum"], rva="0x10")
        row = dict(start_rva="0x10", end_rva="0x14", status="valid", liftable=True)
        section = dict(rva="0xc", virtual_size=8, raw_size=12, file_offset=16, permissions="r-x")
        def resolve(exports, rows, image_kind="exe", relocations=(), permissions="r-x"):
            module = dict(exports=exports, sections=[dict(section, permissions=permissions)], machine="AMD64",
                          image_kind=image_kind,
                          relocations=[dict(entries=list(relocations))])
            inspection = dict(schema_version=1, inspection=dict(status="completed", root_module=0), modules=[module])
            return diff.resolve_export(inspection, dict(schema_version=1, functions=rows), "sum")
        selected = resolve([item], [row])
        self.assertEqual(dataclasses.replace(selected, section=None), diff.SelectedFunction(0x10, 0x14, 20, "exe", False))
        self.assertEqual((selected.section.index, selected.section.start, selected.section.end,
                          selected.section.permissions), (0, 12, 20, "r-x"))
        before = dict(rva="0xf", type=3)
        for kind, relocs, expected in (("exe", [before], "ENTRY_RELOCATION_OVERLAP"),
                                       ("exe", [dict(rva="0xc", type=3), dict(rva="0x10", type=0)], None),
                                       ("dll", [before], "ENTRY_DLL")):
            self.assertEqual(resolve([item], [row], kind, relocs).entry_restriction(), expected)
        # Writable code is restricted after DLL and relocation evidence, before function size.
        for permissions, kind, relocs, expected in (("rwx", "exe", (), "ENTRY_WRITABLE_CODE"),
                                                    ("-wx", "exe", (), "ENTRY_WRITABLE_CODE"),
                                                    ("rwx", "exe", [before], "ENTRY_RELOCATION_OVERLAP"),
                                                    ("rwx", "dll", (), "ENTRY_DLL"),
                                                    ("--x", "exe", (), None)):
            with self.subTest(permissions=permissions, kind=kind):
                selected = resolve([item], [row], kind, relocs, permissions)
                self.assertEqual(selected.entry_restriction(), expected)
        for exports, rows in (([], [row]), ([item, item], [row]), ([dict(item, forwarder="other")], [row]),
                              ([item], [row, row]), ([item], [dict(row, status="invalid")])):
            with self.assertRaises(ValueError) as failure:
                resolve(exports, rows)
            self.assertNotIsInstance(failure.exception, diff.Unsupported)
        for rows in ([], [dict(row, liftable=False, status="unsupported")]):
            with self.assertRaises(ValueError) as failure:
                resolve([item], rows)
            self.assertNotIsInstance(failure.exception, diff.Unsupported)


class NativeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()

    def python(self, code, **options):
        return diff.native.execute(sys.executable, ["-c", code], self.work, **options)

    def test_command_stops_descendants_before_returning(self):
        # The child holds a lock until exit. Opening the gate after command returns
        # would let a surviving writer modify the next build's output.
        child = """
import fcntl, os, signal, sys, time
from pathlib import Path
work = Path(sys.argv[1])
with (work / 'ready').open('w') as locked:
    fcntl.flock(locked, fcntl.LOCK_EX)
    print('ready', flush=True)
    if sys.argv[2] == 'interrupt':
        os.kill(int(sys.argv[3]), signal.SIGUSR1)
    for _ in range(500):
        if (work / 'gate').exists():
            (work / 'late').touch()
            break
        time.sleep(0.01)
"""
        parent = "import subprocess, sys; subprocess.run([sys.executable, '-c', *sys.argv[1:]], check=True)"
        previous = signal.signal(signal.SIGUSR1, diff.interrupt)
        self.addCleanup(signal.signal, signal.SIGUSR1, previous)
        for mode, error in (("timeout", subprocess.TimeoutExpired), ("interrupt", KeyboardInterrupt)):
            with self.subTest(mode=mode):
                work = self.work / mode
                work.mkdir()
                log = work / "build.log"
                args = [sys.executable, "-c", parent, child, str(work), mode, str(os.getpid())]
                with self.assertRaises(error):
                    diff.native.command(args, log, timeout=1 if mode == "timeout" else 5)
                self.assertIn("ready", log.read_text())
                (work / "gate").touch()
                with (work / "ready").open() as lock:
                    fcntl.flock(lock, fcntl.LOCK_SH)
                    self.assertFalse((work / "late").exists())

    def test_shared_graph_rejects_other_inputs_before_building(self):
        tree = self.work / "cmake-workers/1"
        case = self.work / "unit/name"
        work = case / "baseline"
        work.mkdir(parents=True)
        ir = case / diff.CANONICAL_IR
        harness = "decimal_pairs"
        worker = diff.native.SuiteBuild(tree, "debug", self.work, [dict(fixture_id="unit/name", harness=harness)],
                                        diff.native.ActiveProcesses(), {})
        for args in ((ir, harness, work, "release", "baseline"),
                     (ir, "other_harness", work, "debug", "baseline"),
                     (ir, harness, work, "debug", "o2"),
                     (self.work / "different.ll", harness, work, "debug", "baseline")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                worker.build(*args)
        self.assertFalse(tree.exists())

    def test_build_timeout_removes_previous_executable_and_phase_marker(self):
        native = diff.native
        work = self.work / "o2"
        objects = work / "native/tests"
        objects.mkdir(parents=True)
        executable = work / "native/bin/differential_decimal_pairs"
        executable.parent.mkdir()
        for fail_link in (False, True):
            ready = objects / "objects.ready"
            ready.touch()
            executable.touch()

            def timeout_build(args, stdout, stderr, *, timeout, check=False):
                self.assertEqual(timeout, 360)
                self.assertFalse(executable.exists())
                self.assertFalse(ready.exists())
                if fail_link:
                    ready.touch()
                executable.write_bytes(b"partial product")
                raise subprocess.TimeoutExpired(args, timeout)

            expected = "linking" if fail_link else "object compilation"
            with patch.object(native, "command_status", timeout_build), \
                    self.assertRaisesRegex(ValueError, f"native {expected} failed: .* timed out after 360 seconds"):
                native.build_targets(self.work, "target", self.work / "lifted.ll", "decimal_pairs", work, "debug", "o2")
            self.assertFalse(executable.exists())

    def test_link_failure_seals_new_shared_objects(self):
        native = diff.native
        folder = self.work / "outputs"
        work = folder / "unit/entry/baseline"
        work.mkdir(parents=True)
        tree = self.work / "cmake"
        tree.mkdir()
        harness = tree / "harness.o"
        project = native.SuiteBuild(tree, "debug", folder, [dict(fixture_id="unit/entry", harness="decimal_pairs")],
                                    None, None)
        project.configured = True
        project.identities = {harness: None}
        ir = work.parent / "generated/lifted.ll"

        ir.parent.mkdir()
        ir.write_bytes(b"synthetic IR")

        def fail_link(*args):
            harness.write_bytes(b"compiled harness")
            marker = work / "native/tests/objects.ready"
            marker.parent.mkdir(parents=True)
            marker.touch()
            raise ValueError("injected link failure")

        with patch.object(native, "build_targets", fail_link), self.assertRaisesRegex(ValueError, "link failure"):
            project.build(ir, "decimal_pairs", work, "debug", "baseline")
        self.assertIsNone(project.changed_input())
        harness.write_bytes(b"another harness")
        self.assertEqual(project.changed_input(), harness)

    def test_missing_optimized_ir_withholds_executable(self):
        native = diff.native
        ir = self.work / "source.ll"
        ir.write_bytes(b"IR")
        executable = self.work / "native/bin/differential_decimal_pairs"

        def incomplete(args, log, *, timeout):
            objects = self.work / "native/tests"
            objects.mkdir(parents=True)
            (objects / "objects.ready").touch()
            (objects / "lifted.o").touch()
            executable.parent.mkdir()
            executable.touch(mode=0o700)

        with patch.object(native, "command", incomplete), self.assertRaisesRegex(ValueError, "optimized.ll"):
            native.build_targets(self.work, "target", ir, "decimal_pairs", self.work, "debug", "o2")
        self.assertFalse(executable.exists())

    def test_project_reuse_tracks_inputs_and_keeps_variant_outputs_private(self):
        native = diff.native
        projects = native.HarnessProjects(self.work / "shared")
        tool = self.work / "compiler"
        tool.write_text("first compiler")
        calls = []

        def build(project, source, harness, slot, config, variant, *, evidence):
            calls.append(project)
            project.configured = True
            project.identities[tool] = native.file_identity(tool)
            self.assertEqual(source.read_bytes(), ir.read_bytes())
            self.assertFalse((slot / "native/tests/lifted.o").exists())
            self.assertFalse((slot / "native/bin/differential_decimal_pairs").exists())
            for name in ("tests/lifted.o", "bin/differential_decimal_pairs"):
                product = slot / "native" / name
                product.parent.mkdir(parents=True, exist_ok=True)
                product.write_bytes(source.read_bytes())
            if variant == "o2":
                (slot / native.OPTIMIZED_IR).write_bytes(b"optimized " + source.read_bytes())

        ir = self.work / "lifted.ll"
        with patch.object(native.SuiteBuild, "build", build):
            for i, variant in enumerate(("baseline", "o2", "baseline", "baseline")):
                work = self.work / str(i)
                work.mkdir()
                ir.write_text(str(i))
                if i == 2:
                    saved = tool.stat()
                    tool.write_text("other compiler")
                    os.utime(tool, ns=(saved.st_atime_ns, saved.st_mtime_ns))
                with patch.dict(os.environ, CXXFLAGS="-fsanitize=undefined" if i == 3 else ""):
                    executable, compiled = projects.build(ir, "decimal_pairs", work, "debug", variant)
                self.assertEqual(executable.read_text(), str(i))
                self.assertEqual(compiled.read_text(), "optimized 1" if variant == "o2" else str(i))
        self.assertIs(calls[0], calls[1])
        self.assertIsNot(calls[1], calls[2])
        self.assertIsNot(calls[2], calls[3])
        self.assertEqual((self.work / "0/native/bin/differential_decimal_pairs").read_bytes(), b"0")

    def test_negative_projects_retry_configuration_and_reuse_after_link_failure(self):
        native = diff.native
        logs = self.work / "logs"
        projects = native.HarnessProjects(self.work / "shared", logs)
        ir = self.work / "lifted.ll"
        ir.touch()
        configurations = []
        builds = []

        def configure_status(args, stdout, stderr, *, timeout, check=False):
            self.assertEqual(timeout, 180)
            tree = args[args.index("-B") + 1]
            config = next(arg.partition("=")[2] for arg in map(str, args) if arg.startswith("-DCMAKE_BUILD_TYPE="))
            configurations.append(tree)
            if len(configurations) == 1:
                stderr.write(b"transient configuration failure\n")
                stderr.flush()
                raise native.ExecutionFailure("nonzero_exit", "cmake exited 1", 1)
            (tree / "tests").mkdir()
            (tree / "tests" / f"native-inputs-{config}.txt").touch()
            return 0

        def build(tree, target, source, harness, work, config, variant, timings, parallel, log):
            builds.append(tree)
            objects = work / "native/tests"
            objects.mkdir(parents=True, exist_ok=True)
            (objects / "objects.ready").touch()
            (objects / "lifted.o").write_bytes(b"compiled object")
            if config == "release" and variant == "baseline":
                raise ValueError("native linking failed")
            if variant == "o2":
                (work / native.OPTIMIZED_IR).touch()
            executable = work / "native/bin/differential_decimal_pairs"
            executable.parent.mkdir(parents=True, exist_ok=True)
            executable.touch(mode=0o700)
            return executable, source

        with patch.object(native.platform, "system", return_value="Darwin"), \
                patch.object(native.platform, "machine", return_value="arm64"), \
                patch.object(native, "command_status", configure_status), \
                patch.object(native, "build_targets", build):
            for label, config, variant, diagnostic in (
                    ("configure-failure", "debug", "baseline", "transient configuration failure"),
                    ("retry", "debug", "o2", None),
                    ("reuse", "debug", "baseline", None),
                    ("link-failure", "release", "baseline", "native linking failed"),
                    ("reuse-after-link-failure", "release", "o2", None)):
                with self.subTest(label=label):
                    work = self.work / label
                    work.mkdir()
                    if diagnostic:
                        with self.assertRaisesRegex(ValueError, diagnostic):
                            projects.build(ir, "decimal_pairs", work, config, variant)
                        self.assertFalse((work / "native/bin/differential_decimal_pairs").exists())
                    else:
                        executable, _ = projects.build(ir, "decimal_pairs", work, config, variant)
                        self.assertTrue(executable.is_file())

        self.assertEqual(len(configurations), 3)
        self.assertNotEqual(configurations[0], configurations[1])
        self.assertEqual(builds, [configurations[1], configurations[1], configurations[2], configurations[2]])
        self.assertIn("transient configuration failure", (logs / "1/configuration.log").read_text())
        self.assertEqual((self.work / "link-failure/native/tests/lifted.o").read_bytes(), b"compiled object")

    def test_cancelled_workers_reap_active_and_racing_launches(self):
        processes = diff.native.ActiveProcesses()
        worker = diff.native.SuiteBuild(self.work, "debug", self.work, [], processes, {})
        token = diff.native.current_worker.set(worker)
        self.addCleanup(diff.native.current_worker.reset, token)
        with diff.native.supervised([sys.executable, "-c", "import time; time.sleep(60)"]) as active:
            processes.cancel()
            with self.assertRaises(KeyboardInterrupt):
                active.wait(timeout=5)
            self.assertEqual(active.cleanup["returncode"], -signal.SIGKILL)
            self.assertFalse(active.cleanup["exit_observed"])
        with self.assertRaises(KeyboardInterrupt), diff.native.supervised(
                [sys.executable, "-c", "import time; time.sleep(60)"]):
            self.fail("a cancelled worker launched a new command")
        self.assertFalse(processes.processes)

    def test_normal_exit_stops_descendant_writers(self):
        parent = """
import fcntl, os, sys, time
from pathlib import Path
work = Path(sys.argv[1])
ready, notify = os.pipe()
if os.fork():
    os.close(notify)
    assert os.read(ready, 1) == b'1'
    os._exit(int(sys.argv[2]))
os.close(ready)
with (work / 'lock').open('w') as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    os.write(notify, b'1')
    for _ in range(500):
        if (work / 'gate').exists():
            os.write(1, b'late output')
            os.write(2, b'late diagnostic')
            break
        time.sleep(0.01)
"""
        for status in (0, 1):
            with self.subTest(status=status):
                work = self.work / str(status)
                work.mkdir()
                log, stdout = work / "lifting.log", work / "lifting.stdout"
                with log.open("wb") as errors, stdout.open("wb") as output:
                    actual = diff.native.command_status([sys.executable, "-c", parent, work, str(status)],
                                                        output, errors, timeout=5)
                self.assertEqual(actual, status)
                (work / "gate").touch()
                with (work / "lock").open() as lock:
                    fcntl.flock(lock, fcntl.LOCK_SH)
                self.assertEqual((log.read_bytes(), stdout.read_bytes()), (b"", b""))

    def test_streams_and_execution_failures(self):
        actual = self.python(r'import sys; print(len(sys.stdin.buffer.read())); sys.stderr.buffer.write(b"\xff\0")')
        self.assertEqual(actual, Observation(0, b"0\n", b"\xff\0"))
        self.assertEqual(self.python("raise SystemExit(42)", require_zero=False), Observation(42, b"", b""))
        for code, message in (("raise SystemExit(7)", "exited 7"), ("import os; os.kill(os.getpid(), 15)", "signal")):
            with self.assertRaisesRegex(ValueError, message):
                self.python(code)
        with self.assertRaises(FileNotFoundError):
            diff.native.execute(self.work / "absent", [], self.work)

    def test_output_limits_and_timeout(self):
        for fd, name in ((1, "stdout"), (2, "stderr")):
            self.python(f"import os; os.write({fd}, b'x' * 32)", limit=32)
            with self.assertRaisesRegex(ValueError, name + " output-size limit"):
                self.python(f"import os; os.write({fd}, b'x' * 33)", limit=32)
            self.assertEqual((self.work / (name + ".bin")).read_bytes(), b"x" * 32)
        # The original process exits while its sleeping child retains the pipes.
        code = "import subprocess,sys; subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(20)'])"
        with self.assertRaisesRegex(ValueError, "timeout"):
            self.python(code, timeout=0.3)

    def test_output_limit_survives_macos_group_cleanup(self):
        def signal_group(pid, sig):
            if killpg.call_count == 1:
                self.assertEqual(sig, signal.SIGKILL)
                raise PermissionError(errno.EPERM, "group leader exiting")
            # Only a nondestructive absence probe may follow reaping.
            self.assertEqual(sig, 0)
            with self.assertRaises(ChildProcessError):
                os.waitpid(pid, os.WNOHANG)
            raise ProcessLookupError(errno.ESRCH, "group has disappeared")

        with patch.object(diff.native.platform, "system", return_value="Darwin"), \
                patch.object(os, "killpg", side_effect=signal_group) as killpg:
            with self.assertRaises(diff.native.ExecutionFailure) as failure:
                self.python("import os,time; os.write(2, b'x' * 33); time.sleep(3)", limit=32)
        self.assertEqual(killpg.call_count, 2)
        self.assertEqual(failure.exception.cleanup["status"], "unconfirmed")
        self.assertIn("group leader exiting", str(failure.exception.cleanup["errors"]))
        self.assertEqual(failure.exception.outcome, "output_limit")
        self.assertEqual((self.work / "stderr.bin").read_bytes(), b"x" * 32)

    def test_persistent_group_permission_error(self):
        denied = PermissionError(errno.EPERM, "cannot signal group")
        with patch.object(diff.native.platform, "system", return_value="Darwin"), \
                patch.object(process_owner, "_darwin_group_members", side_effect=lambda pid: (pid, pid + 1)), \
                patch.object(process_owner, "linux_members", side_effect=lambda pid: (pid, pid + 1)), \
                patch.object(os, "killpg", side_effect=denied) as killpg:
            with self.assertRaises(diff.native.CleanupFailure) as failure:
                self.python("pass")
        self.assertIn("cannot signal group", str(failure.exception))
        self.assertEqual(killpg.call_count, 2)

    def test_signal_precedes_reap_on_success_and_failure(self):
        real_killpg, real_wait = os.killpg, os.waitpid
        events = []

        def group(pid, sig):
            events.append(("group", sig))
            return real_killpg(pid, sig)

        def wait(pid, flags):
            result = real_wait(pid, flags)
            if result[0]:
                events.append(("reap", pid))
            return result

        for status in (0, 7):
            events.clear()
            with patch.object(os, "killpg", side_effect=group), patch.object(os, "waitpid", wait):
                with diff.native.supervised([sys.executable, "-c", f"raise SystemExit({status})"]) as owner:
                    self.assertEqual(owner.wait(timeout=5), status)
                    self.assertIs(owner.close(), owner.close())
                    owner.terminate_group()  # Late cancellation must do nothing.
            reaps = [i for i, event in enumerate(events) if event[0] == "reap"]
            self.assertEqual(len(reaps), 1)
            self.assertTrue(all(i < reaps[0] for i, e in enumerate(events)
                                if e == ("group", signal.SIGKILL)))
            self.assertEqual(owner.cleanup["status"], "confirmed")

    def test_exception_retires_child_and_preserves_primary(self):
        primary = RuntimeError("observer failed")
        with self.assertRaises(RuntimeError) as failure:
            with diff.native.supervised([sys.executable, "-c", "import time; time.sleep(60)"]) as owner:
                raise primary
        self.assertIs(failure.exception, primary)
        self.assertEqual(owner.cleanup["status"], "confirmed")
        self.assertTrue(owner.cleanup["direct_reaped"])

    def test_registration_release_error_does_not_bypass_retirement(self):
        stop = diff.native.ActiveProcesses()
        token = diff.native.current_worker.set(SimpleNamespace(stop=stop))
        self.addCleanup(diff.native.current_worker.reset, token)
        primary = RuntimeError("original observer failure")
        with patch.object(stop, "remove", side_effect=RuntimeError("release failed")), \
                self.assertRaises(RuntimeError) as failure:
            with diff.native.supervised([sys.executable, "-c", "import time; time.sleep(60)"]) as owner:
                raise primary
        self.assertIs(failure.exception, primary)
        self.assertTrue(owner.cleanup["direct_reaped"] and owner.cleanup["group_empty"])
        self.assertEqual(primary.cleanup["status"], "unconfirmed")
        self.assertIn("release failed", str(primary.cleanup["errors"]))
        stop.processes.clear()

    def test_darwin_exited_leader_query_and_denied_membership(self):
        for denied in (False, True):
            owner = process_owner.ProcessOwner([sys.executable, "-c", "pass"])
            self.addCleanup(owner.close)
            self.assertTrue(owner._observe(5))
            query = PermissionError("membership denied") if denied else None
            real_killpg = os.killpg
            with patch.object(process_owner.sys, "platform", "darwin"), \
                    patch.object(process_owner, "_darwin_group_members", return_value=(owner.pid,), side_effect=query), \
                    patch.object(os, "killpg", wraps=real_killpg) as group:
                result = owner.close()
            self.assertEqual(result["status"], "unconfirmed" if denied else "confirmed")
            if not denied:
                self.assertTrue(all(call.args[1] == 0 for call in group.call_args_list))
            else:
                self.assertIn("membership denied", str(result["errors"]))

    def test_darwin_descendants_settle_before_leader_reap(self):
        owner = process_owner.ProcessOwner([sys.executable, "-c", "pass"])
        self.addCleanup(owner.close)
        self.assertTrue(owner._observe(5))
        events = []

        def members(pid):
            events.append("members")
            return (pid,) if events.count("members") == 3 else (pid, pid + 1)

        def signal_group(pid, sig):
            events.append("signal" if sig else "absence")
            if not sig:
                self.assertIsNotNone(owner.returncode)
                raise ProcessLookupError()

        with patch.object(process_owner.sys, "platform", "darwin"), \
                patch.object(process_owner, "_darwin_group_members", side_effect=members), \
                patch.object(os, "killpg", side_effect=signal_group):
            cleanup = owner.close()
            owner.terminate_group()
        self.assertEqual(events, ["members", "members", "signal", "members", "absence"])
        self.assertEqual(cleanup["status"], "confirmed")

    def test_unconfirmed_probe_cannot_publish_success(self):
        real_killpg = os.killpg

        def probe(pid, sig):
            if sig == 0:
                raise PermissionError("probe denied")
            return real_killpg(pid, sig)

        with patch.object(os, "killpg", side_effect=probe), self.assertRaises(diff.native.CleanupFailure) as failure:
            self.python("pass")
        self.assertIn("probe denied", str(failure.exception))
        self.assertTrue(failure.exception.cleanup["direct_reaped"])
        self.assertEqual(failure.exception.cleanup["returncode"], 0)

    def test_darwin_exit_observation_does_not_reap(self):
        owner = process_owner.ProcessOwner([sys.executable, "-c", "raise SystemExit(19)"])
        self.addCleanup(owner.close)
        self.assertTrue(owner._observe(5))
        self.assertEqual(owner.sample(), 19)
        self.assertIsNone(owner.returncode)
        self.assertEqual(owner.wait(), 19)

    def test_constructor_exception_after_spawn_retires_resources(self):
        original = subprocess.Popen.__init__
        children = []
        primary = RuntimeError("after spawn")

        def fail(process, *args, **options):
            original(process, *args, **options)
            children.append(process)
            raise primary

        with patch.object(subprocess.Popen, "__init__", fail), self.assertRaises(RuntimeError) as failure:
            process_owner.ProcessOwner([sys.executable, "-c", "import time; time.sleep(60)"],
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertIs(failure.exception, primary)
        self.assertEqual(primary.cleanup["status"], "confirmed")
        self.assertEqual(len(children), 1)
        self.assertEqual(children[0].returncode, -signal.SIGKILL)
        self.assertTrue(children[0].stdout.closed and children[0].stderr.closed)

    def test_detected_lost_identity_is_never_signalled(self):
        owner = process_owner.ProcessOwner([sys.executable, "-c", "pass"])
        # Deliberately violate the exclusive-reaping precondition on our child.
        os.waitpid(owner.pid, 0)
        real_group = os.killpg

        def group(pid, sig):
            self.assertEqual(sig, 0)
            return real_group(pid, sig)

        with patch.object(process_owner.sys, "platform", "linux"), \
                patch.object(os, "waitid", side_effect=ChildProcessError(), create=True), \
                patch.object(os, "WNOWAIT", 0, create=True), \
                patch.object(os, "WEXITED", 0, create=True), \
                patch.object(os, "P_PID", 1, create=True), \
                patch.object(os, "killpg", side_effect=group), patch.object(os, "kill") as kill:
            with self.assertRaises(ChildProcessError):
                owner.wait(0)
            result = owner.close()
            kill.assert_not_called()
        self.assertEqual(result["status"], "unconfirmed")

    def test_cancellation_racing_reap_cannot_signal_released_group(self):
        owner = process_owner.ProcessOwner([sys.executable, "-c", "pass"])
        self.addCleanup(owner.close)
        entered, requested = threading.Event(), threading.Event()
        events = []
        real_wait, real_group = os.waitpid, os.killpg

        def cancel():
            if entered.wait(5):
                requested.set()
                owner.terminate_group()

        def wait(process, *args, **options):
            entered.set()
            self.assertTrue(requested.wait(5))
            result = real_wait(process, *args, **options)
            events.append("reaped")
            return result

        def group(pid, sig):
            if sig:
                self.assertNotIn("reaped", events)
            return real_group(pid, sig)

        thread = threading.Thread(target=cancel)
        thread.start()
        try:
            with patch.object(os, "waitpid", wait), patch.object(os, "killpg", side_effect=group):
                self.assertEqual(owner.wait(5), 0)
                thread.join(5)
                self.assertFalse(thread.is_alive())
        finally:
            entered.set()
            thread.join(5)
        self.assertEqual(owner.cleanup["status"], "confirmed")


from test_retirement import Retirement, WorkerBoundary


if __name__ == "__main__":
    unittest.main()
