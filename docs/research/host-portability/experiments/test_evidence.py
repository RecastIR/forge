#!/usr/bin/env python3
"""Corrupt retained HOST.0 mechanism evidence and check the declared predicates."""

import argparse
import copy
import json
from pathlib import Path
import shutil
import struct
import tempfile
import unittest

from validate import History, read_json, sha256, validate


class EvidenceControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.folder = Path(self.temporary.name) / "capture"
        shutil.copytree(OPTIONS.capture, self.folder)
        self.receipt = read_json((self.folder / "receipt.json").read_bytes())

    def save(self):
        (self.folder / "receipt.json").write_text(json.dumps(self.receipt, indent=2) + "\n")

    def check(self):
        return validate(self.folder, OPTIONS.producer, History(OPTIONS.history))

    def rejected(self):
        self.save()
        with self.assertRaises(ValueError):
            self.check()

    def rewrite_observation(self, mutate):
        row = self.receipt["experiments"][0]
        mutate(row["observation"])
        row["commands"][0]["stdout"] = json.dumps(row["observation"])

    def rewrite_object(self, index, mutate):
        row = self.receipt["experiments"][index]
        artifact = next(path for path in row["artifacts"] if path.endswith(".object"))
        raw = bytearray((self.folder / artifact).read_bytes())
        mutate(raw)
        (self.folder / artifact).write_bytes(raw)
        row["artifacts"][artifact] = sha256(raw)

    @staticmethod
    def macho_first_section(raw):
        # The retained specimen starts with LC_SEGMENT_64. This is fixture
        # navigation for corruption, not a second interpretation of observations.
        if struct.unpack_from("<I", raw, 32)[0] != 0x19:
            raise AssertionError("fixture no longer starts with LC_SEGMENT_64")
        return 32 + 72

    def test_untouched_record_has_two_cross_objects_and_four_not_run(self):
        report = self.check()
        self.assertEqual(len(report["cross_compiled"]), 2)
        self.assertEqual(len(report["not_run"]), 4)
        self.assertFalse(report["native_target_qualified"])
        self.assertFalse(report["forge_integration_qualified"])

    def test_missing_experiment(self):
        self.receipt["experiments"].pop()
        self.rejected()

    def test_duplicate_experiment(self):
        self.receipt["experiments"][-1] = copy.deepcopy(self.receipt["experiments"][0])
        self.rejected()

    def test_unknown_experiment(self):
        self.receipt["experiments"][-1]["id"] = "E99"
        self.rejected()

    def test_coordinated_declared_and_recorded_inventory_deletion(self):
        self.receipt["configuration"]["experiments"].pop()
        self.receipt["experiments"].pop()
        self.rejected()

    def test_missing_source(self):
        self.receipt["source_files"].pop(next(iter(self.receipt["source_files"])))
        self.rejected()

    def test_wrong_source_identity(self):
        self.receipt["source_files"][next(iter(self.receipt["source_files"]))] = "0" * 64
        self.rejected()

    def test_wrong_requested_producer(self):
        self.receipt["producer"] = self.receipt["baseline"]
        self.rejected()

    def test_missing_artifact(self):
        artifact = next(iter(self.receipt["experiments"][0]["artifacts"]))
        (self.folder / artifact).unlink()
        self.rejected()

    def test_changed_artifact(self):
        artifact = next(iter(self.receipt["experiments"][0]["artifacts"]))
        with (self.folder / artifact).open("ab") as stream:
            stream.write(b"corruption")
        self.rejected()

    def test_wrong_object_machine_with_recomputed_digest(self):
        row = self.receipt["experiments"][0]
        artifact = "windows-x64/module.object"
        raw = bytearray((self.folder / artifact).read_bytes())
        raw[:2] = b"\x4c\x01"  # COFF i386 cannot satisfy the x64 machine requirement.
        (self.folder / artifact).write_bytes(raw)
        row["artifacts"][artifact] = sha256(raw)
        self.rejected()

    def test_rehashed_coff_section_name(self):
        self.rewrite_object(0, lambda raw: raw.__setitem__(slice(20, 28), b".WRONG\0\0"))
        self.rejected()

    def test_coordinated_coff_required_section_removal(self):
        self.rewrite_object(0, lambda raw: raw.__setitem__(slice(20, 28), b".WRONG\0\0"))
        self.rewrite_observation(lambda observation: observation["object"]["sections"][0].update(name=".WRONG"))
        self.rejected()

    def test_rehashed_coff_section_size(self):
        self.rewrite_object(0, lambda raw: struct.pack_into("<I", raw, 36, 54))
        self.rejected()

    def test_rehashed_coff_symbol_name(self):
        def mutate(raw):
            offset = struct.unpack_from("<I", raw, 8)[0]
            raw[offset:offset + 8] = b".OTHER\0\0"
        self.rewrite_object(0, mutate)
        self.rejected()

    def test_rehashed_coff_auxiliary_overflow(self):
        def mutate(raw):
            offset = struct.unpack_from("<I", raw, 8)[0]
            raw[offset + 17] = 255
        self.rewrite_object(0, mutate)
        self.rejected()

    def test_rehashed_coff_relocation_type(self):
        def mutate(raw):
            offset = struct.unpack_from("<I", raw, 44)[0]
            struct.pack_into("<H", raw, offset + 8, 5)
        self.rewrite_object(0, mutate)
        self.rejected()

    def test_rehashed_coff_relocation_offset(self):
        def mutate(raw):
            offset = struct.unpack_from("<I", raw, 44)[0]
            position = struct.unpack_from("<I", raw, offset)[0]
            struct.pack_into("<I", raw, offset, position + 1)
        self.rewrite_object(0, mutate)
        self.rejected()

    def test_rehashed_coff_relocation_reference(self):
        def mutate(raw):
            offset = struct.unpack_from("<I", raw, 44)[0]
            struct.pack_into("<I", raw, offset + 4, 0xffffffff)
        self.rewrite_object(0, mutate)
        self.rejected()

    def test_rehashed_coff_string_table_overflow(self):
        def mutate(raw):
            offset, count = struct.unpack_from("<II", raw, 8)
            struct.pack_into("<I", raw, offset + 18 * count, 0xffffffff)
        self.rewrite_object(0, mutate)
        self.rejected()

    def test_rehashed_macho_section_name(self):
        def mutate(raw):
            offset = self.macho_first_section(raw)
            raw[offset:offset + 16] = b"__WRONG" + b"\0" * 9
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_rehashed_macho_section_size(self):
        def mutate(raw):
            offset = self.macho_first_section(raw)
            struct.pack_into("<Q", raw, offset + 40, 61)
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_rehashed_macho_load_command_overflow(self):
        self.rewrite_object(1, lambda raw: struct.pack_into("<I", raw, 36, 0xfffffff8))
        self.rejected()

    def test_rehashed_macho_symbol_name(self):
        def mutate(raw):
            offset = raw.index(b"_host0_sum6\0")
            raw[offset] = ord("X")
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_rehashed_macho_relocation_type(self):
        def mutate(raw):
            section = self.macho_first_section(raw)
            offset = struct.unpack_from("<I", raw, section + 56)[0]
            info = struct.unpack_from("<I", raw, offset + 4)[0]
            struct.pack_into("<I", raw, offset + 4, info ^ 0x10000000)
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_rehashed_macho_relocation_offset(self):
        def mutate(raw):
            section = self.macho_first_section(raw)
            offset = struct.unpack_from("<I", raw, section + 56)[0]
            position = struct.unpack_from("<I", raw, offset)[0]
            struct.pack_into("<I", raw, offset, position + 1)
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_rehashed_macho_relocation_reference(self):
        def mutate(raw):
            section = self.macho_first_section(raw)
            offset = struct.unpack_from("<I", raw, section + 56)[0]
            info = struct.unpack_from("<I", raw, offset + 4)[0]
            struct.pack_into("<I", raw, offset + 4, info | 0x00ffffff)
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_rehashed_macho_string_table_truncation(self):
        self.rewrite_object(1, lambda raw: raw.pop())
        self.rejected()

    def test_native_promotion(self):
        self.receipt["experiments"][-1]["status"] = "passed"
        self.rejected()

    def test_integration_promotion(self):
        self.receipt["forge_integration"] = True
        self.rejected()

    def test_failed_exit_hidden_by_success(self):
        self.receipt["experiments"][0]["commands"][0]["exit_code"] = 1
        self.rejected()

    def test_raw_and_summary_disagree(self):
        self.receipt["experiments"][0]["observation"]["llvm_version"] = "99"
        self.rejected()

    def test_coordinated_wrong_target(self):
        self.rewrite_observation(lambda observation: observation.update(triple="x86_64-unknown-linux-gnu"))
        self.rejected()

    def test_coordinated_wrong_toolchain(self):
        self.rewrite_observation(lambda observation: observation.update(llvm_version="23.1.5"))
        self.rejected()

    def test_coordinated_missing_required_symbol(self):
        self.rewrite_observation(lambda observation: observation["object"].update(symbols=[]))
        self.rejected()

    def test_coordinated_missing_relocations(self):
        def remove(observation):
            for section in observation["object"]["sections"]:
                section["relocations"] = []
        self.rewrite_observation(remove)
        self.rejected()

    def test_path_traversal(self):
        self.receipt["experiments"][0]["artifacts"]["../outside"] = "0" * 64
        self.rejected()

    def test_unrecorded_artifact(self):
        (self.folder / "unrecorded").write_text("unrecorded")
        self.rejected()

    def test_duplicate_json_keys(self):
        raw = (self.folder / "receipt.json").read_text()
        (self.folder / "receipt.json").write_text(raw.replace('"schema":', '"schema": "duplicate", "schema":', 1))
        with self.assertRaises(ValueError):
            self.check()

    def test_fabricated_decode_failure(self):
        row = self.receipt["experiments"][0]
        row.update(status="failed", failure_stage="observation-decode")
        row.pop("observation")
        self.rejected()

    def test_wrong_stream_type_on_failed_capture(self):
        row = self.receipt["experiments"][0]
        row.update(status="failed", failure_stage="cross-codegen")
        row.pop("observation")
        row["commands"][0].update(exit_code=1, stderr={"error": "not a raw stream"})
        self.rejected()

    def test_real_failed_outcome_is_retained_and_not_counted_as_success(self):
        row = self.receipt["experiments"][0]
        row.update(status="failed", failure_stage="cross-codegen")
        row.pop("observation")
        row["commands"][0].update(exit_code=1, stderr="synthetic controlled process failure\n")
        self.save()
        report = self.check()
        self.assertEqual(report["failed"], ["E1.windows-x64"])
        self.assertEqual(report["cross_compiled"], ["E1.darwin-arm64"])

    def test_real_decode_failure_is_retained_and_not_counted_as_success(self):
        row = self.receipt["experiments"][0]
        row.update(status="failed", failure_stage="observation-decode")
        row.pop("observation")
        row["commands"][0]["stdout"] = "truncated json {"
        self.save()
        report = self.check()
        self.assertEqual(report["failed"], ["E1.windows-x64"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--producer", required=True)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--history", type=Path, default=Path(__file__).resolve().parents[4])
    OPTIONS = parser.parse_args()
    unittest.main(argv=[__file__], verbosity=2)
