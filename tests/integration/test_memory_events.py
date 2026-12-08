"""CPU.3e owner controls: exact scope, immutable observation and raw failures."""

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
        groups = {name: owner.case_groups(name, METADATA) for name in owner.FAMILIES}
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

    def test_fresh_destination_and_explicit_configuration_required(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder = self.make(directory)
            with self.assertRaises(ValueError):
                owner.Recorder(recorder.path, {}, "supplemental-linux")
            with self.assertRaises(ValueError):
                owner.Recorder(Path(directory) / "other.json", {}, "debug")


if __name__ == "__main__":
    unittest.main(verbosity=2)
