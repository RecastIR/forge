import contextlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import critical_section
import crt_puts
import crt_streams
import docker_wine
import execution_retirement
import lifecycle
from protocol import Capture, READY, STREAM_LIMIT, decode
import provider_pair
import run
import fixture_images
from termination import observe

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "integration"))
from process_inventory import SOURCES as PROCESS_SOURCES


class CaptureTests(unittest.TestCase):
    def test_critical_section_wine_exit_code(self):
        evidence = Path(__file__).with_name("critical-section-observations.json")
        records = json.loads(evidence.read_bytes())["wine"]["records"]
        stdout = b"".join(struct.pack("<IIII40s", row["step"], row["operation"], row["object"],
                                      row["value"], bytes.fromhex(row["opaque"])) for row in records)

        def wine(command, cwd=None, **kwargs):
            if command[1] == r"Z:\opt\forge\capture.exe":
                (cwd / "ready").touch()
                (cwd / "exit.bin").write_bytes(struct.pack("<I", status))
                return subprocess.CompletedProcess(command, 0, stdout, b"")
            # Direct Wine invocation exposes only the low byte through the Unix process status.
            return subprocess.CompletedProcess(command, status & 0xff, stdout, b"")

        # The capture parent runs under the lifecycle observer; direct Wine invocations do not.
        observed = patch.object(lifecycle, "run", side_effect=lambda command, timeout, **options: wine(command, **options))
        with (tempfile.TemporaryDirectory() as tmp, patch.object(subprocess, "run", side_effect=wine), observed,
              patch("platform.platform", return_value="test"), contextlib.redirect_stdout(io.StringIO())):
            pe = Path(tmp) / "oracle.exe"
            pe.write_bytes(b"test producer")
            digest = run.sha256(pe.read_bytes())
            for status in (42, 0x12a):
                with self.subTest(status=status):
                    destination = Path(tmp) / str(status)
                    expected = contextlib.nullcontext() if status == 42 else self.assertRaisesRegex(
                        ValueError, "critical-section reference observations differ")
                    with expected:
                        critical_section.observe(pe, destination, "wine64", digest)
                    report = json.loads((destination / "observations.json").read_bytes())
                    self.assertEqual(report["exit_code"], status)

    def test_full_startup_title(self):
        archives = Path(__file__).resolve().parents[1] / "fixtures/startup/termination"
        for backend, root in (("windows", "D:\\a\\forge\\forge\\inputs"), ("wine", "Z:\\inputs")):
            archive = archives / f"{backend}-raw.zip"
            with ZipFile(archive) as raw:
                capture = json.loads(raw.read("results.json"))
            title = root + "\\crt-observe-startup.exe"
            observe.verify(capture, archive, title)
            for mode in ("clear", "captured"):
                for row in capture["observations"][f"crt-observe-startup-{mode}"]["startup"]:
                    with self.subTest(backend=backend, mode=mode):
                        row["text"][2] = "C:\\Unexpected\\crt-observe-startup.exe"
                        with self.assertRaisesRegex(ValueError, "differs from launch path"):
                            observe.verify(capture, archive, title)
                        row["text"][2] = title

    def test_prepared_image_is_local_and_matches_inputs(self):
        def inspect(args, **kwargs):
            self.assertEqual(args[:3], ["docker", "image", "inspect"])
            return subprocess.CompletedProcess(args, 1, stdout="", stderr="image absent")

        with patch.object(subprocess, "run", side_effect=inspect):
            with self.assertRaisesRegex(ValueError, "make provision-fixtures"):
                fixture_images.local_image(run.SUITE, "reference")

        with tempfile.TemporaryDirectory() as tmp:
            suite = Path(tmp)
            for name in ("toolchain/Dockerfile", "reference/capture.c", "build.py", "manifests.py",
                         "reference/guest.py", "reference/protocol.py"):
                path = suite / name
                path.parent.mkdir(exist_ok=True)
                path.write_text(name)
            compiler = fixture_images.image_tag(suite, "toolchain")
            wine = fixture_images.image_tag(suite, "reference")
            (suite / "reference/capture.c").write_text("updated capture")
            self.assertNotEqual(fixture_images.image_tag(suite, "reference"), wine)
            self.assertEqual(fixture_images.image_tag(suite, "toolchain"), compiler)
            (suite / "toolchain/Dockerfile").write_text("updated toolchain")
            self.assertNotEqual(fixture_images.image_tag(suite, "toolchain"), compiler)

    def test_stream_mismatches(self):
        expected = dict(exit_code=4660, stdout="résult\n", stderr="end\n")
        observation = Capture(52, "résult\r\n".encode(), b"end\n\xff", "wine-test")
        with self.assertRaises(ValueError) as caught:
            run.compare(expected, observation)
        report = str(caught.exception)
        for detail in ("expected 4660, actual 52", "stdout mismatch at byte 7", "stderr mismatch at byte 4",
                       "expected (8 bytes)", "actual   (9 bytes)", r"\r\n", r"\xff"):
            self.assertIn(detail, report)
        with self.assertRaisesRegex(ValueError, "byte 2"):
            run.compare(dict(exit_code=0, stdout="ab\n", stderr=""), Capture(0, b"ab", b"", "wine"))

    def test_crt_crash_boundaries(self):
        fault = 0xc0000005
        records = bytes(3 * 96)
        expected = {"records": [[0] * 12] * 3}
        report = b"Unhandled exception: page fault on read access"
        notice = b"wine: Unhandled page fault on read access"
        for case in (26, 27):
            def observe(wine, tail, output):
                log = records + tail
                out, err = (log, output) if case % 2 else (output, log)
                return crt_streams.stream_observation(case, fault, out, err, expected, wine)

            tail, output = (report, notice) if case % 2 else (notice, report)
            self.assertEqual(observe(False, b"", b"")["output"], "")
            self.assertEqual(observe(True, tail, output)["output"], "wine page fault")
            for extra in (b"!", bytes(96)):
                with self.assertRaisesRegex(ValueError, "after CRT stream records"):
                    observe(False, extra, b"")
                with self.assertRaisesRegex(ValueError, "debugger boundary"):
                    observe(True, extra + tail, output)

    def test_puts_wine_fault_identity(self):
        # Compact pinned-Wine transcript with an arbitrary stack and module base.
        report = (b"Unhandled exception: page fault on read access to 0x40001008 in 64-bit code\n"
                  b"Register dump:\n rcx:40001008\nStack dump:\n0x0ff8:  123 50001048\n"
                  b"Backtrace:\n=>0 0x100 strlen(str=\"\") in msvcrt (0)\n"
                  b"  3 0x200 puts+0xe(s=\"\") in msvcrt (0)\n"
                  b"  4 0x50001048 in crt-puts-fault (+0x1048) (0)\n")
        notice = b"wine: Unhandled page fault on read access to 40001008 at address 100 (thread 0020), starting debugger...\n"
        def verify(stdout, stderr):
            crt_puts.check_observation("wine", "fault", "pipe", 0xc0000005, stdout, stderr)

        verify(report, notice)
        for stdout, stderr in (
            (report.replace(b"40001008", b"1", 1), notice.replace(b"40001008", b"1")),
            (report.replace(b"40001008", b"2"), notice.replace(b"40001008", b"2")),
            (report.replace(b"+0x1048", b"+0x1030"), notice),
            (report.replace(b"123 50001048", b"123 456"), notice),
            (report.replace(b"strlen(", b"memcpy("), notice),
        ):
            with self.subTest(stdout=stdout), self.assertRaises(ValueError):
                verify(stdout, stderr)

    def test_puts_matrix_completeness(self):
        for backend, count in (("windows", 38), ("wine", 26)):
            expected = crt_puts.expected_modes(backend)
            rows = {f"{variant}-{mode}": {} for variant, modes in expected.items() for mode in modes}
            self.assertEqual(len(rows), count)
            crt_puts.check_coverage(rows, expected)
            for key in ("hello-file", "mixed-full" if backend == "windows" else "mixed-broken"):
                incomplete = rows.copy()
                del incomplete[key]
                with self.assertRaisesRegex(ValueError, key):
                    crt_puts.check_coverage(incomplete, expected)
            with self.assertRaisesRegex(ValueError, "hello-short"):
                crt_puts.check_coverage(rows | {"hello-short": {}}, expected)
                with self.assertRaisesRegex(ValueError, "debugger boundary"):
                    observe(True, tail, extra + output)

    def test_wire_records(self):
        header = dict(exit_code=0xffffffff, stdout_size=0, stderr_size=2, wine_version="wine-test")
        def record(changes):
            return READY + json.dumps(dict(header, **changes)).encode() + b"\n\0\xff"
        self.assertEqual(decode(record({})), Capture(0xffffffff, b"", b"\0\xff", "wine-test"))
        for data in (b"", READY, record({})[:-1], record({}) + b"\0", record(dict(stdout_size=True)),
                     record(dict(stderr_size=STREAM_LIMIT + 1)), record(dict(exit_code=2**32)),
                     record(dict(wine_version=None))):
            with self.subTest(data=data), self.assertRaises(ValueError):
                decode(data)

    def supervise(self, script, startup=5, execution=5):
        with subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE) as child:
            try:
                return docker_wine.supervise(child, startup, execution)
            finally:
                child.kill()

    def test_phase_deadlines(self):
        sleeper = "import time; time.sleep(15)"
        with self.assertRaisesRegex(ValueError, "startup timeout"):
            self.supervise(sleeper, startup=0.15)
        with self.assertRaisesRegex(ValueError, "execution timeout"):
            self.supervise("print('READY', flush=True);" + sleeper, execution=0.15)

    def test_oversized_capture_and_emulator_failure(self):
        with self.assertRaisesRegex(ValueError, "output-size limit"):
            self.supervise("import sys; sys.stdout.buffer.write(b'A' * 3000000)")
        with self.assertRaisesRegex(ValueError, "Rosetta"):
            self.supervise("import sys; print('assertion failed [x86_avx_state_ptr', file=sys.stderr)")

    def test_selection(self):
        self.assertEqual(run.selection(["--all"]), (["debug", "release"], None))
        self.assertEqual(run.selection(["--fixture", "a/b", "--config", "release"]), (["release"], "a/b"))
        for args in ([], ["--fixture", "a/b", "--all"], ["--config", "debug", "--fixture", "../b"]):
            with self.subTest(args=args), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                run.selection(args)


class RetirementReferenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.fixture = b"synthetic native fixture; these controls do not execute guest code"
        repository = Path(__file__).resolve().parents[3]
        self.sources = {name: run.sha256((repository / name).read_bytes())
                        for name in (*execution_retirement.NATIVE_SOURCES, *PROCESS_SOURCES)}
        self.facts = dict(schema_version=1, references={}, fixture_sha256=run.sha256(self.fixture),
                          sources={Path(name).name: value for name, value in self.sources.items()
                                   if name.startswith("tests/fixtures/")},
                          fixture_input=dict(address=0x140003000, count=0, last_error=0, value=42))
        for root in execution_retirement.ROOTS:
            name = f"executable-execution-retirement-reference-{root}.exe"
            (self.directory / name).write_bytes(root.encode())
            self.facts["references"][root] = dict(file=name, sha256=run.sha256(root.encode()))
        (self.directory / execution_retirement.FACTS).write_text(json.dumps(self.facts))
        manifest = "".join(f"{run.sha256(path.read_bytes())}  {path.name}\n"
                           for path in sorted(self.directory.iterdir()))
        (self.directory / "SHA256SUMS").write_text(manifest)
        environment = patch.dict(os.environ, PE_MANIFEST_SHA256=run.sha256(manifest.encode()))
        environment.start()
        self.addCleanup(environment.stop)
        self.record = execution_retirement.RECORD.pack(b"EX2B1REF", 93, 81, 0x140003000, 0, 0, 42, *range(8))

    def observe(self, response):
        output = self.directory / "observations"
        environment = dict(host="test only")
        with (patch.object(execution_retirement, "launch", side_effect=response),
              patch.object(provider_pair, "environment", return_value=environment) as injected,
              contextlib.redirect_stdout(io.StringIO())):
            execution_retirement.observe(self.directory, output, "scripted-wine")
        injected.assert_called_once_with("scripted-wine")
        report = json.loads((output / "execution-retirement-wine.json").read_bytes())
        self.assertEqual(report["environment"], environment)
        return report

    def test_capture_retains_actual_values_without_claiming_comparison(self):
        def response(pe, args, wine, **kwargs):
            return subprocess.CompletedProcess([pe, *args], 0, self.record, b"")
        report = self.observe(response)
        self.assertTrue(report["complete"])
        self.assertFalse(report["comparison_performed"])
        self.assertEqual(set(report["cases"]), set(execution_retirement.ROOTS))
        for case in report["cases"].values():
            self.assertEqual(case["observation"]["return_value"], 93)
            self.assertEqual(case["observation"]["effects"], list(range(8)))
            self.assertEqual(case["stdout"]["bytes"], len(self.record))

    def test_incomplete_and_malformed_records_are_rejected(self):
        for data in (b"", self.record[:-1], self.record + b"x", b"badmagic" + self.record[8:]):
            with self.subTest(data=data), self.assertRaises(ValueError):
                execution_retirement.decode(data)
        for address, count, initial_error in ((0, 0, 0), (1, 1, 0), (1, 0, 81)):
            data = execution_retirement.RECORD.pack(b"EX2B1REF", 42, 0, address, count, initial_error, 42, *range(8))
            with self.subTest(inputs=(address, count, initial_error)), self.assertRaises(ValueError):
                execution_retirement.decode(data)

    def test_producer_changes_are_rejected_before_launch(self):
        name = self.facts["references"]["direct"]["file"]
        (self.directory / name).write_bytes(b"different producer")
        with patch.object(execution_retirement, "launch") as launch, self.assertRaisesRegex(ValueError, "PE differs"):
            execution_retirement.observe(self.directory, self.directory / "output", "wine")
        launch.assert_not_called()

    def test_failed_capture_is_retained_and_does_not_hide_other_cases(self):
        calls = []
        def response(pe, args, wine, **kwargs):
            calls.append(pe.name)
            if "-direct.exe" in pe.name:
                raise subprocess.TimeoutExpired([pe], 20, output=self.record[:12], stderr=b"timeout")
            return subprocess.CompletedProcess([pe], 0, self.record, b"")
        with self.assertRaisesRegex(ValueError, "direct"):
            self.observe(response)
        self.assertEqual(len(calls), 4)
        report = json.loads((self.directory / "observations/execution-retirement-wine.json").read_bytes())
        self.assertFalse(report["complete"])
        self.assertEqual(report["cases"]["direct"]["outcome"], "incomplete")
        self.assertEqual(report["cases"]["direct"]["stdout"]["bytes"], 12)
        self.assertEqual(report["cases"]["callback"]["outcome"], "observed")

    def paired_observations(self):
        """Synthetic complete owner receipt for integrity controls, never native evidence."""
        def response(pe, args, wine, **kwargs):
            return subprocess.CompletedProcess([pe], 0, self.record, b"")
        reference = self.observe(response)
        native = Path(tempfile.mkdtemp(prefix="native-", dir=self.directory))
        files, records = {}, []

        def retain(name, data):
            if not isinstance(data, bytes):
                data = json.dumps(data, sort_keys=True).encode()
            (native / name).write_bytes(data)
            identity = dict(path=name, sha256=run.sha256(data), bytes=len(data))
            files[name] = identity
            return identity

        producer = retain("producer.json", dict(
            schema="forge.execution-retirement-producer.v3", revision="a" * 40, tree="b" * 40,
            dirty=False, host=dict(system="Darwin", machine="arm64"), configuration="Debug",
            sanitizers_cache_value="OFF", sanitizers_requested=False, generated_objects_sanitized=False,
            sources_sha256=self.sources, cmake_cache_sha256="c" * 64,
            products_sha256={name: "d" * 64 for name in execution_retirement.NATIVE_PRODUCTS}))
        retain("fixture.exe", self.fixture)
        retain("fixture.json", {})
        for root in execution_retirement.NATIVE_ROOTS:
            for variant in execution_retirement.VARIANTS:
                prefix = f"{root}-{'baseline' if variant == 'retirement.ll' else 'optimized'}"
                selected = retain(prefix + ".selected.ll", b"synthetic selected IR\n")
                observed = retain(prefix + ".observed.ll", b"synthetic observed IR\n")
                contract = dict(schema="forge.execution-retirement-scenario.v3", root=root, synthetic=True)
                contract_identity = retain(prefix + ".contract.json", contract)
                for traced in (False, True):
                    name = prefix + ("-traced" if traced else "-raw")
                    final = dict(event="retired", execution=1, result=[1, 0, 93, 0, 0, 0, 0],
                                 effects=list(range(8)), last_error=81, stack=[[0, 0]] * 4,
                                 active=0, routing=0, callback=0, stacks=0, progress=[0, 0, 0])
                    record = dict(
                        schema="forge.execution-retirement.v3", root=root, variant=variant, traced=traced,
                        producer_sha256=producer["sha256"], configuration="Debug",
                        record_path=name + ".record.json", pe_sha256=run.sha256(self.fixture),
                        selected_ir=selected, ir_sha256=(observed if traced else selected)["sha256"],
                        object_sha256="e" * 64, executable_sha256="f" * 64,
                        contract_identity=contract_identity, contract=contract, bodies={"1": "synthetic"},
                        validated=True, raw_instrumented_match=True, native_returncode=0,
                        inputs=[dict(address=0x140003000, count=0, result="unused expectation", pending=None)],
                        events=[final], observations=[{key: final[key] for key in execution_retirement.SNAPSHOT_FIELDS}
                                                      | dict(progress=None)],
                        stdout=retain(name + ".stdout", json.dumps(final).encode() + b"\n"),
                        stderr=retain(name + ".stderr", b""))
                    records.append(record["record_path"])
                    retain(record["record_path"], record)
        manifest = dict(schema="forge.execution-retirement-manifest.v3", complete=True,
                        configuration="Debug", producer=producer, records=records,
                        files=sorted(files.values(), key=lambda row: row["path"]))
        (native / "manifest.json").write_text(json.dumps(manifest))
        return native, reference

    def replace_retained(self, native, name, data):
        """Rehash controlled changes so semantic checks, not stale digests, reject them."""
        if not isinstance(data, bytes):
            data = json.dumps(data, sort_keys=True).encode()
        (native / name).write_bytes(data)
        identity = dict(path=name, bytes=len(data), sha256=run.sha256(data))
        manifest = json.loads((native / "manifest.json").read_bytes())
        manifest["files"] = [identity if row["path"] == name else row for row in manifest["files"]]
        (native / "manifest.json").write_text(json.dumps(manifest))
        return identity

    def record_change(self, native, name, change, *, streams=False):
        record = json.loads((native / name).read_bytes())
        change(record)
        if streams:
            record["stdout"] = self.replace_retained(native, record["stdout"]["path"],
                                                     b"".join(json.dumps(row).encode() + b"\n"
                                                              for row in record["events"]))
            record["observations"] = [{key: row[key] for key in execution_retirement.SNAPSHOT_FIELDS}
                                      | dict(progress=None) for row in record["events"] if row["event"] == "retired"]
        self.replace_retained(native, name, record)

    def test_comparison_uses_actual_values_and_retains_mismatches(self):
        native, reference = self.paired_observations()
        result = execution_retirement.compare(native, reference)
        self.assertTrue(result["passed"])
        self.assertEqual(len(result["comparisons"]), 16)
        for key, value in (("result", [2, 0, 93, 0, 0, 0, 0]), ("effects", [0] * 8), ("last_error", 0)):
            changed, reference = self.paired_observations()
            for trace in ("raw", "traced"):
                self.record_change(changed, f"direct-baseline-{trace}.record.json",
                                   lambda record: record["events"][0].update({key: value}), streams=True)
            with self.subTest(key=key):
                result = execution_retirement.compare(changed, reference)
                self.assertFalse(result["passed"])
                self.assertEqual([case["differences"] for case in result["comparisons"] if case["differences"]],
                                 [[key], [key]])

    def test_comparison_rejects_missing_duplicate_or_inapplicable_native_records(self):
        for key, value in (("pe_sha256", "e" * 64), ("schema", "historical"),
                           ("inputs", [dict(address=1, count=0)]), ("events", [])):
            native, reference = self.paired_observations()
            self.record_change(native, "direct-baseline-raw.record.json", lambda record: record.update({key: value}))
            with self.subTest(key=key), self.assertRaises(ValueError):
                execution_retirement.compare(native, reference)

    def test_comparison_requires_exact_owner_completion_and_common_producer(self):
        for key, value in (("validated", False), ("validated", 1), ("raw_instrumented_match", False),
                           ("raw_instrumented_match", "true"), ("native_returncode", 42),
                           ("native_returncode", False), ("native_returncode", 0.0),
                           ("native_timeout", True), ("native_timeout", 0),
                           ("producer_sha256", "other"), ("configuration", "Other")):
            native, reference = self.paired_observations()
            self.record_change(native, "direct-baseline-raw.record.json", lambda record: record.update({key: value}))
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                execution_retirement.compare(native, reference)

    def test_comparison_requires_complete_manifest_inventory_and_exact_run_directory(self):
        changes = (
            lambda manifest: manifest.update(complete=False),
            lambda manifest: manifest.update(complete=1),
            lambda manifest: manifest["records"].pop(),
            lambda manifest: manifest["records"].append(manifest["records"][0]),
            lambda manifest: manifest["files"].pop(),
            lambda manifest: manifest["files"].append(manifest["files"][0]),
            lambda manifest: manifest["files"][0].update(bytes=0),
            lambda manifest: manifest["files"][0].update(sha256="0" * 64),
        )
        for change in changes:
            native, reference = self.paired_observations()
            manifest = json.loads((native / "manifest.json").read_bytes())
            change(manifest)
            (native / "manifest.json").write_text(json.dumps(manifest))
            with self.subTest(change=change), self.assertRaises(ValueError):
                execution_retirement.compare(native, reference)
        native, reference = self.paired_observations()
        with self.assertRaises(ValueError):
            execution_retirement.compare(native.parent, reference)
        (native / "another-run").mkdir()
        with self.assertRaises(ValueError):
            execution_retirement.compare(native, reference)

    def test_historical_schemas_cannot_supply_current_return_obligations(self):
        native, reference = self.paired_observations()
        manifest = json.loads((native / "manifest.json").read_bytes())
        manifest["schema"] = "forge.execution-retirement-manifest.v2"
        (native / "manifest.json").write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "manifest is incomplete or unsupported"):
            execution_retirement.compare(native, reference)

        native, reference = self.paired_observations()
        self.record_change(native, "direct-baseline-raw.record.json",
                           lambda record: record.update(schema="forge.execution-retirement.v2"))
        with self.assertRaisesRegex(ValueError, "declared scenario"):
            execution_retirement.compare(native, reference)

        native, reference = self.paired_observations()
        contract = dict(root="direct", synthetic=True)
        identity = self.replace_retained(native, "direct-baseline.contract.json", contract)
        for variant in ("raw", "traced"):
            self.record_change(native, f"direct-baseline-{variant}.record.json",
                               lambda record: record.update(contract=contract, contract_identity=identity))
        with self.assertRaisesRegex(ValueError, "lacks v3 return outcome obligations"):
            execution_retirement.compare(native, reference)

    def test_comparison_binds_source_revision_and_producer_configuration(self):
        for key, value in (("revision", "not-a-commit"), ("dirty", True),
                           ("schema", "forge.execution-retirement-producer.v2"),
                           ("configuration", "Release"), ("sanitizers_requested", True),
                           ("sources_sha256", self.sources | {"tests/support/process.cpp": "0" * 64})):
            native, reference = self.paired_observations()
            producer = json.loads((native / "producer.json").read_bytes())
            producer[key] = value
            identity = self.replace_retained(native, "producer.json", producer)
            manifest = json.loads((native / "manifest.json").read_bytes())
            manifest["producer"] = identity
            (native / "manifest.json").write_text(json.dumps(manifest))
            for name in manifest["records"]:
                self.record_change(native, name, lambda record: record.update(producer_sha256=identity["sha256"]))
            with self.subTest(key=key), self.assertRaises(ValueError):
                execution_retirement.compare(native, reference)
        native, reference = self.paired_observations()
        producer = json.loads((native / "producer.json").read_bytes())
        producer["revision"] = "c" * 40
        identity = self.replace_retained(native, "producer.json", producer)
        manifest = json.loads((native / "manifest.json").read_bytes())
        manifest["producer"] = identity
        (native / "manifest.json").write_text(json.dumps(manifest))
        self.record_change(native, manifest["records"][0], lambda record: record.update(producer_sha256=identity["sha256"]))
        with self.assertRaises(ValueError):
            execution_retirement.compare(native, reference)

    def test_comparison_binds_streams_events_observations_and_ir(self):
        for kind in ("stdout", "stderr", "events", "observations", "ir", "contract", "pair", "integer"):
            native, reference = self.paired_observations()
            def change(record):
                if kind in ("stdout", "stderr"):
                    record[kind] = self.replace_retained(native, record[kind]["path"], b"unexpected\n")
                elif kind == "events":
                    record["events"][0]["last_error"] = 1
                elif kind == "observations":
                    record["observations"][0]["last_error"] = 1
                elif kind == "ir":
                    record["selected_ir"]["sha256"] = "0" * 64
                elif kind == "contract":
                    record["contract"] = {}
                elif kind == "pair":
                    record["events"][0]["last_error"] = 1
                else:
                    record["events"][0]["result"][0] = True
            self.record_change(native, "direct-baseline-raw.record.json", change,
                               streams=kind in ("pair", "integer"))
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                execution_retirement.compare(native, reference)

    def test_comparison_rejects_reference_values_not_backed_by_capture(self):
        native, reference = self.paired_observations()
        reference["cases"]["direct"]["observation"]["return_value"] = 42
        with self.assertRaisesRegex(ValueError, "retained capture"):
            execution_retirement.compare(native, reference)
        reference["complete"] = False
        with self.assertRaisesRegex(ValueError, "incomplete"):
            execution_retirement.compare(native, reference)

    def test_retained_comparison_records_input_identities(self):
        native, reference = self.paired_observations()
        reference_path = self.directory / "reference.json"
        reference_path.write_text(json.dumps(reference))
        output = self.directory / "comparison"
        result = execution_retirement.compare_retained(native, reference_path, output)
        self.assertTrue(result["passed"])
        self.assertEqual(len(result["native_records"]), 36)
        self.assertEqual(result["reference_sha256"], run.sha256(reference_path.read_bytes()))
        self.assertEqual(json.loads((output / "execution-retirement-comparison.json").read_text()), result)


class PublicationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.output = self.root / "references/wine"
        self.target = self.output / "debug/a/b"
        (self.root / "fixtures").mkdir()
        (self.root / "fixtures/b.c").touch()
        manifests = self.root / "manifests/a"
        manifests.mkdir(parents=True)
        self.manifest = manifests / "b.json"
        self.manifest.write_text(json.dumps(dict(schema_version=1, id="a/b", source="fixtures/b.c",
                                  binary="b.exe", description="Example", args=[],
                                  expected=dict(stdout="", stderr="err\n", exit_code=4660))))
        self.binaries = self.root / "bins"
        config = self.binaries / "debug"
        config.mkdir(parents=True)
        self.binary = config / "b.exe"
        self.binary.write_bytes(b"test image")
        self.hash = run.sha256(self.binary.read_bytes())
        (config / "SHA256SUMS").write_text(f"{self.hash}  b.exe\n")
        image = patch.object(run, "reference_environment", return_value=dict(container_image_id="sha256:test"))
        image.start()
        self.addCleanup(image.stop)
        execution = patch.object(run, "execute", return_value=Capture(4660, b"", b"err\n", "wine-test"))
        self.execute = execution.start()
        self.addCleanup(execution.stop)

    def invoke(self, status):
        log = io.StringIO()
        with contextlib.redirect_stderr(log), contextlib.redirect_stdout(log):
            actual = run.run(["debug"], "a/b", suite=self.root, output=self.output, binaries=self.binaries)
        self.assertEqual(actual, status, log.getvalue())
        return log.getvalue()

    def test_integrity_and_failed_rerun(self):
        self.invoke(0)
        result = json.loads((self.target / "result.json").read_bytes())
        self.assertEqual(result["fixture_id"], "a/b")
        self.assertEqual(result["manifest_sha256"], run.sha256(self.manifest.read_bytes()))
        self.assertEqual(result["binary_sha256"], self.hash)
        self.assertEqual(result["execution_backend"], "wine")
        self.assertEqual(result["exit_code"], 4660)
        for name, expected in (("stdout", b""), ("stderr", b"err\n")):
            self.assertEqual((self.target / result[name + "_file"]).read_bytes(), expected)
            self.assertEqual(result[name + "_size"], len(expected))
            self.assertEqual(result[name + "_sha256"], run.sha256(expected))
        self.execute.return_value = Capture(52, b"", b"err\r\n", "wine-test")
        self.assertIn("stderr mismatch", self.invoke(1))
        self.assertFalse(self.target.exists())
        failure = self.output.parent / "failures/debug/a/b"
        self.assertEqual((failure / "stderr.bin").read_bytes(), b"err\r\n")
        detail = json.loads((failure / "failure.json").read_bytes())
        self.assertEqual((detail["observed_exit_code"], detail["binary_sha256"]), (52, self.hash))
        self.execute.return_value = Capture(4660, b"", b"err\n", "wine-test")
        self.invoke(0)
        self.assertFalse(failure.exists())

    def test_invalid_manifest_withdraws_results(self):
        self.invoke(0)
        self.manifest.write_text("{}")
        with self.assertRaisesRegex(ValueError, "invalid fixture manifest"):
            self.invoke(1)
        self.assertFalse(self.target.exists())

    def test_missing_or_changed_binary(self):
        self.binary.write_bytes(b"changed")
        self.assertIn("checksum failure", self.invoke(1))
        self.binary.unlink()
        self.assertIn("missing executable", self.invoke(1))
        self.execute.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_write_failure(self):
        self.invoke(0)
        with patch.object(Path, "write_text", side_effect=OSError("disk full")):
            self.assertIn("reference artifact write failure", self.invoke(1))
        self.assertFalse(self.target.exists())

    def test_unconfirmed_cleanup_aborts_suite(self):
        self.execute.side_effect = docker_wine.CleanupFailure("container still running")
        with self.assertRaisesRegex(docker_wine.CleanupFailure, "container still running"):
            run.run(["debug", "release"], "a/b", suite=self.root, binaries=self.binaries, output=self.output)
        self.assertEqual(self.execute.call_count, 1)
        self.assertFalse(self.target.exists())

    def test_snapshot_rejects_symlinks(self):
        self.binary.unlink()
        self.binary.symlink_to(self.manifest)
        self.assertIn("regular fixture export", self.invoke(1))
        self.execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
