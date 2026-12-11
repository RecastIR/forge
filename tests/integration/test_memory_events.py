"""CPU.3e owner controls: exact scope, immutable observation and raw failures."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import memory_events as owner


METADATA = {
    "image": {"image_base_va": "0x140000000", "sections": [
        {"name": ".literal", "rva": "0x4000", "virtual_size": 16},
        {"name": ".mutable", "rva": "0x6000", "virtual_size": 16}]},
    "stack": {"image_base_va": "0x140000000", "sections": []},
}


class CaseContract(unittest.TestCase):
    def test_complete_bounded_matrix(self):
        groups = {name: owner.case_groups(name, METADATA) for name in owner.LEGACY_FAMILIES}
        self.assertEqual({name: sum(len(group["cases"]) for group in rows) for name, rows in groups.items()},
                         {"scalar-faults": 7, "exact-width": 8, "prior-store": 10,
                          "rep-progress": 8, "crossing-rejection": 5})
        self.assertEqual(len({(family, group["id"], case["id"])
                              for family, rows in groups.items() for group in rows for case in group["cases"]}), 38)
        for family, rows in groups.items():
            with self.subTest(family=family):
                self.assertEqual(owner.definition(family)["id"], family)
                self.assertEqual(len({row["id"] for row in rows}), len(rows))
                self.assertTrue(all(row["cases"] for row in rows))

    def test_exact_memory_operand_matrix_preserves_fault_and_cleanup(self):
        for form in owner.MEMORY_FORMS:
            observed, public, crossing = owner.case_groups("memory-" + form, METADATA)
            with self.subTest(form=form):
                self.assertEqual([len(row["cases"]) for row in (observed, public, crossing)], [10, 2, 1])
                self.assertEqual(crossing["cases"][0]["expected"], "unsupported")
                access = 3 if form == "and32mi" else 1
                rows = {row["id"]: row for row in observed["cases"]}
                self.assertTrue(rows["unmapped"]["expected"].endswith(f"memory 1 {access} 2"))
                self.assertIn("retired invocation 0 routing 0 stacks 0", rows["unmapped"]["expected"])
                self.assertNotIn("return ", rows["unmapped"]["expected"])
                self.assertIn("211223344/ffffffffffffffff 0/0", rows["unmapped"]["expected"])
                self.assertIn("return ", rows["stack"]["expected"])
                self.assertEqual("return " in rows["readonly"]["expected"], form != "and32mi")
                self.assertIn("200003344/ffffffffffffffff" if form == "and32mi" else "211223344/ffffffffffffffff",
                              rows["stack"]["expected"])
                self.assertEqual(public["cases"][1]["expected"], f"memory 1 {access} 2")

    def test_logical_identity_does_not_depend_on_placement(self):
        before = {name: owner.digest(owner.definition(name)) for name in owner.FAMILIES}
        relocated = json.loads(json.dumps(METADATA))
        relocated["image"]["image_base_va"] = "0x180000000"
        self.assertNotEqual(owner.case_groups("scalar-faults", METADATA), owner.case_groups("scalar-faults", relocated))
        self.assertEqual(before, {name: owner.digest(owner.definition(name)) for name in owner.FAMILIES})

    def test_byte_extent_and_marks(self):
        fresh = owner.stack_window().split()[1:]
        self.assertEqual(fresh, ["0/0", "4652474552455401/fefefefefefefefe", "0/0", "0/0"])
        cases = owner.case_groups("exact-width", METADATA)
        for group, width in zip(cases, (1, 2, 4, 8)):
            for case, offset in zip(group["cases"], (0, 1)):
                with self.subTest(width=width, offset=offset):
                    tokens = case["expected"].split()
                    at = tokens.index("stack")
                    slots = tokens[at + 1:at + 5]
                    self.assertEqual(slots[:2], fresh[:2])
                    raw = b"".join(int(slot.split("/")[0], 16).to_bytes(8, "little") for slot in slots[2:])
                    marks = b"".join(int(slot.split("/")[1], 16).to_bytes(8, "little") for slot in slots[2:])
                    expected = bytearray(16)
                    expected[offset:offset + width] = owner.VALUE.to_bytes(8, "little")[:width]
                    self.assertEqual(raw, expected)
                    self.assertEqual(marks, bytes([255 if offset <= i < offset + width else 0 for i in range(16)]))
                    # A realistic widened store changes marks even where value bytes are zero.
                    if width < 8:
                        widened = owner.stack_window([(owner.ENTRY_RSP + 8 + offset, width * 2, owner.VALUE)])
                        self.assertNotIn(widened, case["expected"])

    def test_prior_effect_is_distinct_from_sentinel(self):
        observed, public = owner.case_groups("prior-store", METADATA)
        successful = observed["cases"][4]["expected"]
        failed = observed["cases"][5]["expected"]
        self.assertIn("211223344/ffffffffffffffff 211223344/ffffffffffffffff", successful)
        self.assertIn("211223344/ffffffffffffffff 0/0", failed)
        self.assertIn("memory 1 1 2", failed)
        self.assertEqual(public["cases"][1]["expected"], "memory 1 1 2")
        self.assertNotIn("return", failed)

    def test_rep_progress_and_zero_count_are_different_obligations(self):
        rows = owner.case_groups("rep-progress", METADATA)
        self.assertIn(f"rcx 2 rdi {owner.ENTRY_RSP} df 0", rows[0]["cases"][0]["expected"])
        self.assertIn(f"rcx 1 rdi {owner.ENTRY_RSP} df 1", rows[2]["cases"][0]["expected"])
        for row in rows:
            zero = row["cases"][1]
            self.assertEqual(zero["inputs"], [1, 0])
            self.assertNotIn("memory", zero["expected"])
            self.assertTrue(zero["expected"].endswith(f"return {owner.PATTERN}"))

    def test_crossing_success_is_not_claimed(self):
        load, store = owner.case_groups("crossing-rejection", METADATA)
        self.assertEqual(load["cases"][2]["expected"], "unsupported")
        self.assertEqual(store["cases"][0]["expected"], "unsupported")
        self.assertTrue(load["cases"][3]["expected"].startswith("memory "))

    def test_unknown_family_and_outside_window_reject(self):
        with self.assertRaises(ValueError):
            owner.case_groups("retry", METADATA)
        with self.assertRaises(ValueError):
            owner.stack_window([(owner.ENTRY_RSP + 24, 8, 1)])


class ObservationContract(unittest.TestCase):
    def source(self):
        return (owner.ENTRY + "  call void @forge_rt_report_scalar_boundary(ptr %0, i64 1, i32 8, i32 1, i32 0)\n"
                "  %p = call ptr @forge_rt_resolve_process_scalar(ptr %0, i64 1, i32 8, i32 1)\n  ret void\n}\n"
                "declare void @forge_rt_report_scalar_boundary(ptr, i64, i32, i32, i32)\n"
                "declare ptr @forge_rt_resolve_process_scalar(ptr, i64, i32, i32)\n")

    def test_only_existing_observation_calls_are_inserted(self):
        source = self.source()
        observed = owner.observe_ir(source)
        self.assertEqual(observed.count("call void @probe_process_view(ptr %0)"), 1)
        self.assertNotIn("@forge_rt_report_scalar_boundary(", observed)
        self.assertNotIn("@forge_rt_resolve_process_scalar(", observed)
        reconstructed = observed.replace("@probe_scalar_boundary(", "@forge_rt_report_scalar_boundary(")
        reconstructed = reconstructed.replace("@probe_resolve_scalar(", "@forge_rt_resolve_process_scalar(")
        reconstructed = reconstructed.replace("  call void @probe_process_view(ptr %0)\n", "")
        reconstructed = reconstructed.removesuffix("\ndeclare void @probe_process_view(ptr)\n")
        self.assertEqual(reconstructed, source)

    def test_stale_or_duplicate_observer_refuses(self):
        source = self.source()
        for invalid in (source.replace(owner.ENTRY, ""), source + owner.ENTRY,
                        source.replace("@forge_rt_resolve_process_scalar(", "@changed_scalar("),
                        owner.observe_ir(source)):
            with self.subTest(invalid=invalid[:50]), self.assertRaises(ValueError):
                owner.observe_ir(invalid)


class RawEvidence(unittest.TestCase):
    def make(self, directory):
        # Recorder behavior is independent from the test's deliberately tiny source map.
        with mock.patch.object(owner, "source_identities", return_value={"test-source": "a" * 64}):
            return owner.Recorder(Path(directory) / "receipt.json", {}, "supplemental-linux")

    def test_actual_failed_process_is_retained(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder = self.make(directory)
            with self.assertRaises(subprocess.CalledProcessError):
                recorder.run(recorder.data["setup_commands"], "failure-control",
                             [sys.executable, "-c", "import sys; print('original-output'); sys.stderr.write('original-error'); sys.exit(7)"])
            stored = json.loads(recorder.path.read_text())["setup_commands"][0]
            self.assertEqual((stored["returncode"], stored["stdout"], stored["stderr"], stored["timed_out"]),
                             (7, "original-output\n", "original-error", False))

    def test_timeout_is_not_a_guest_fault(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder = self.make(directory)
            with self.assertRaises(subprocess.TimeoutExpired):
                recorder.run(recorder.data["setup_commands"], "timeout-control",
                             [sys.executable, "-c", "import time; time.sleep(10)"], timeout=0.02)
            stored = json.loads(recorder.path.read_text())["setup_commands"][0]
            self.assertIsNone(stored["returncode"])
            self.assertTrue(stored["timed_out"])
            self.assertNotIn("guest_fault", stored)

    def test_infrastructure_failure_is_retained(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder = self.make(directory)
            with self.assertRaises(FileNotFoundError):
                recorder.run(recorder.data["setup_commands"], "missing-tool", [str(Path(directory) / "missing")])
            stored = json.loads(recorder.path.read_text())["setup_commands"][0]
            self.assertEqual(stored["infrastructure_error"], "FileNotFoundError")
            self.assertIsNone(stored["returncode"])

    def test_artifact_identity_is_relative_and_exact(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder = self.make(directory)
            source = Path(directory) / "original"
            source.write_bytes(b"actual executable bytes\x00")
            identity = recorder.artifact(source, "group/baseline.o")
            self.assertFalse(Path(identity["path"]).is_absolute())
            self.assertEqual(owner.file_identity(recorder.path.parent / identity["path"]),
                             {key: identity[key] for key in ("size", "sha256")})
            self.assertEqual(identity["source"], {"path": str(source), **owner.file_identity(source)})

    def test_actual_command_boundaries_and_publication_are_bound(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder = self.make(directory)
            source, output = Path(directory) / "input.ll", Path(directory) / "output.ll"
            source.write_text("original module\n")
            commands = recorder.data["setup_commands"]
            script = "import pathlib,sys; pathlib.Path(sys.argv[3]).write_bytes(pathlib.Path(sys.argv[1]).read_bytes())"
            recorder.run(commands, "optimization", [sys.executable, "-c", script, source, "-o", output])
            command = commands[0]
            self.assertTrue(command["started"])
            self.assertEqual(command["inputs"], command["inputs_after"])
            self.assertEqual(command["inputs"]["ir"], {"path": str(source), **owner.file_identity(source)})
            retained = recorder.artifact(output, "result.ll")
            self.assertEqual(retained["source"], command["outputs"]["ir"])
            self.assertEqual(retained["sha256"], command["inputs"]["ir"]["sha256"])
            self.assertNotEqual(retained["path"], retained["source"]["path"])

    def test_input_mutation_during_actual_command_cannot_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder = self.make(directory)
            source, output = Path(directory) / "input.ll", Path(directory) / "output.ll"
            source.write_text("original module\n")
            script = ("import pathlib,sys; pathlib.Path(sys.argv[3]).write_text('output'); "
                      "pathlib.Path(sys.argv[1]).write_text('changed input')")
            with self.assertRaisesRegex(ValueError, "input changed"):
                recorder.run(recorder.data["setup_commands"], "optimization",
                             [sys.executable, "-c", script, source, "-o", output])
            command = json.loads(recorder.path.read_text())["setup_commands"][0]
            self.assertEqual(command["returncode"], 0)
            self.assertNotEqual(command["inputs"], command["inputs_after"])
            self.assertIn("boundary_error", command)
            self.assertEqual(command["outputs"]["ir"]["sha256"], owner.file_identity(output)["sha256"])

    def test_stale_output_is_rejected_before_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder = self.make(directory)
            source, output = Path(directory) / "input.ll", Path(directory) / "output.ll"
            source.write_text("input")
            output.write_text("stale result")
            with self.assertRaisesRegex(ValueError, "must not preexist"):
                recorder.run(recorder.data["setup_commands"], "optimization",
                             [sys.executable, "-c", "raise AssertionError('must not run')", source, "-o", output])
            command = recorder.data["setup_commands"][0]
            self.assertFalse(command["started"])
            self.assertIsNone(command["returncode"])
            self.assertEqual(command["outputs"], {})
            self.assertEqual(output.read_text(), "stale result")

    def test_successful_no_output_process_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder = self.make(directory)
            source, output = Path(directory) / "input.ll", Path(directory) / "output.ll"
            source.write_text("input")
            with self.assertRaisesRegex(ValueError, "did not produce"):
                recorder.run(recorder.data["setup_commands"], "optimization",
                             [sys.executable, "-c", "print('actual stdout')", source, "-o", output])
            command = recorder.data["setup_commands"][0]
            self.assertEqual((command["returncode"], command["stdout"]), (0, "actual stdout\n"))
            self.assertEqual(command["outputs"], {})

    def test_changed_publication_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder = self.make(directory)
            source = Path(directory) / "source"
            source.write_bytes(b"original")
            copyfile = owner.shutil.copyfile

            def changed_copy(source, target):
                copyfile(source, target)
                Path(source).write_bytes(b"changed")

            with mock.patch.object(owner.shutil, "copyfile", side_effect=changed_copy):
                with self.assertRaisesRegex(ValueError, "changed during evidence publication"):
                    recorder.artifact(source, "retained")

    def test_unattempted_variants_have_no_fabricated_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder = self.make(directory)
            selected = owner.case_groups("scalar-faults", METADATA)[0]
            record = recorder.begin("scalar-faults", selected)
            self.assertEqual(set(record["variants"]), {"baseline", "o2"})
            for variant in record["variants"].values():
                self.assertEqual(variant["commands"], [])
                self.assertEqual(variant["artifacts"], {})
                self.assertEqual(variant["expected_lines"], [case["expected"] for case in selected["cases"]])

    def test_supplemental_runner_preserves_actual_failure_and_timeout(self):
        path = owner.ROOT / "docs/research/cpu3e-memory-events/capture_linux.py"
        spec = importlib.util.spec_from_file_location("memory_supplemental_failure_control", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            capture = module.Capture(mock.Mock(output=root / "capture", llvm_bin=root, producer_build=root))
            with self.assertRaisesRegex(RuntimeError, "exited 7"):
                capture.run("failed-control", [sys.executable, "-c",
                            "import sys; print('failed stdout'); sys.stderr.write('failed stderr'); sys.exit(7)"])
            with self.assertRaises(subprocess.TimeoutExpired):
                capture.run("timeout-control", [sys.executable, "-c",
                            "import time; print('timeout stdout', flush=True); time.sleep(10)"], timeout=0.2)
            failed, timed_out = capture.records
            self.assertEqual((failed["exit_code"], failed["timed_out"]), (7, False))
            self.assertEqual((capture.output / failed["stdout"]).read_text(), "failed stdout\n")
            self.assertEqual((capture.output / failed["stderr"]).read_text(), "failed stderr")
            self.assertEqual((timed_out["exit_code"], timed_out["timed_out"]), (None, True))
            self.assertEqual((capture.output / timed_out["stdout"]).read_text(), "timeout stdout\n")
            self.assertGreaterEqual(timed_out["elapsed_seconds"], timed_out["timeout_seconds"])

    def test_fresh_destination_and_explicit_configuration_required(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder = self.make(directory)
            with self.assertRaises(ValueError):
                owner.Recorder(recorder.path, {}, "supplemental-linux")
            with self.assertRaises(ValueError):
                owner.Recorder(Path(directory) / "other.json", {}, "debug")


if __name__ == "__main__":
    unittest.main(verbosity=2)
