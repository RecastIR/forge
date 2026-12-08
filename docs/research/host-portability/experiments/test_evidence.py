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

from validate import History, decoded_object, read_json, sha256, validate


class EvidenceControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.folder = Path(self.temporary.name) / "capture"
        self.reset_capture()

    def reset_capture(self):
        if self.folder.exists():
            shutil.rmtree(self.folder)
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

    def rewrite_observation(self, mutate, index=0):
        row = self.receipt["experiments"][index]
        mutate(row["observation"])
        row["commands"][0]["stdout"] = json.dumps(row["observation"])

    def rewrite_text(self, index, suffix, before, after):
        row = self.receipt["experiments"][index]
        artifact = next(path for path in row["artifacts"] if path.endswith("." + suffix))
        text = (self.folder / artifact).read_text()
        self.assertEqual(text.count(before), 1, "mutation must identify exactly one fixture fragment")
        raw = text.replace(before, after, 1).encode()
        (self.folder / artifact).write_bytes(raw)
        row["artifacts"][artifact] = sha256(raw)

    def rewrite_relocations(self, index, section_name, mutate):
        def rewrite(observation):
            section = next(item for item in observation["object"]["sections"] if item["name"] == section_name)
            mutate(section["relocations"])
        self.rewrite_observation(rewrite, index)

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

    @staticmethod
    def coff_symbol(raw, index):
        # Primary table indices are pinned to this historical specimen, including
        # the auxiliary entries omitted from the original observation schema.
        return struct.unpack_from("<I", raw, 8)[0] + 18 * index

    @staticmethod
    def coff_section(raw, name):
        for index in range(struct.unpack_from("<H", raw, 2)[0]):
            offset = 20 + 40 * index
            if raw[offset:offset + 8].split(b"\0", 1)[0].decode() == name:
                return offset
        raise AssertionError("required fixture section absent")

    @classmethod
    def coff_relocation(cls, raw, section_name, position):
        section = cls.coff_section(raw, section_name)
        records = struct.unpack_from("<I", raw, section + 24)[0]
        for index in range(struct.unpack_from("<H", raw, section + 32)[0]):
            offset = records + 10 * index
            if struct.unpack_from("<I", raw, offset)[0] == position:
                return offset
        raise AssertionError("required fixture relocation absent")

    @staticmethod
    def macho_symbol(raw, index):
        cursor = 32
        for _ in range(struct.unpack_from("<I", raw, 16)[0]):
            kind, size = struct.unpack_from("<II", raw, cursor)
            if kind == 2:
                return struct.unpack_from("<I", raw, cursor + 8)[0] + 16 * index
            cursor += size
        raise AssertionError("fixture symbol command absent")

    @classmethod
    def macho_section(cls, raw, name):
        for index in range(struct.unpack_from("<I", raw, 32 + 64)[0]):
            offset = cls.macho_first_section(raw) + 80 * index
            if raw[offset:offset + 16].split(b"\0", 1)[0].decode() == name:
                return offset
        raise AssertionError("required fixture section absent")

    @classmethod
    def macho_relocation(cls, raw, section_name, position, kind):
        section = cls.macho_section(raw, section_name)
        records, count = struct.unpack_from("<II", raw, section + 56)
        for index in range(count):
            offset = records + 8 * index
            address, info = struct.unpack_from("<II", raw, offset)
            if address == position and info >> 28 == kind:
                return offset
        raise AssertionError("required fixture relocation absent")

    @classmethod
    def redirect_coff(cls, raw, section_name, position, symbol):
        offset = cls.coff_relocation(raw, section_name, position)
        struct.pack_into("<I", raw, offset + 4, symbol)

    @classmethod
    def redirect_macho(cls, raw, section_name, position, kind, symbol):
        offset = cls.macho_relocation(raw, section_name, position, kind)
        info = struct.unpack_from("<I", raw, offset + 4)[0]
        struct.pack_into("<I", raw, offset + 4, (info & 0xff000000) | symbol)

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

    def test_historical_relationship_contract_rejects_another_requested_producer(self):
        with self.assertRaises(ValueError):
            validate(self.folder, self.receipt["baseline"], History(OPTIONS.history))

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

    # These substitutions retain valid primary symbol/section indices. None of
    # the replaced identities is present in the producer's old projection.
    def test_coff_external_call_redirected_to_defined_function(self):
        self.rewrite_object(0, lambda raw: self.redirect_coff(raw, ".text", 35, 11))
        self.rejected()

    def test_coff_global_pointer_redirected_to_slot(self):
        self.rewrite_object(0, lambda raw: self.redirect_coff(raw, ".data", 8, 14))
        self.rejected()

    def test_coff_global_read_redirected_to_slot(self):
        self.rewrite_object(0, lambda raw: self.redirect_coff(raw, ".text", 30, 14))
        self.rejected()

    def test_coff_global_write_redirected_to_slot(self):
        self.rewrite_object(0, lambda raw: self.redirect_coff(raw, ".text", 45, 14))
        self.rejected()

    def test_coff_required_global_changed_to_undefined(self):
        self.rewrite_object(0, lambda raw: struct.pack_into("<h", raw, self.coff_symbol(raw, 12) + 12, 0))
        self.rejected()

    def test_coff_function_moved_to_valid_data_section(self):
        self.rewrite_object(0, lambda raw: struct.pack_into("<h", raw, self.coff_symbol(raw, 11) + 12, 2))
        self.rejected()

    def test_coff_slot_value_aliases_state_inside_data_section(self):
        self.rewrite_object(0, lambda raw: struct.pack_into("<I", raw, self.coff_symbol(raw, 14) + 8, 0))
        self.rejected()

    def test_coff_external_dependency_changed_to_definition(self):
        self.rewrite_object(0, lambda raw: struct.pack_into("<h", raw, self.coff_symbol(raw, 13) + 12, 1))
        self.rejected()

    def test_coff_function_classification_removed(self):
        self.rewrite_object(0, lambda raw: struct.pack_into("<H", raw, self.coff_symbol(raw, 11) + 14, 0))
        self.rejected()

    def test_coff_function_linkage_changed_to_static(self):
        self.rewrite_object(0, lambda raw: raw.__setitem__(self.coff_symbol(raw, 11) + 16, 3))
        self.rejected()

    def test_coordinated_coff_relocation_field_crosses_section_end(self):
        def mutate(raw):
            offset = self.coff_relocation(raw, ".data", 8)
            struct.pack_into("<I", raw, offset, 12)
        self.rewrite_object(0, mutate)
        self.rewrite_relocations(0, ".data", lambda records: records[0].update(offset=12))
        self.rejected()

    def test_coff_auxiliary_record_cannot_be_relocation_target(self):
        self.rewrite_object(0, lambda raw: self.redirect_coff(raw, ".text", 35, 1))
        self.rejected()

    def test_coff_full_width_short_name_is_independent_of_symbol_value(self):
        raw = bytearray((self.folder / "windows-x64/module.object").read_bytes())
        offset = self.coff_symbol(raw, 10)
        self.assertEqual(raw[offset:offset + 8], b"@feat.00")
        struct.pack_into("<I", raw, offset + 8, 1)
        target = self.receipt["configuration"]["experiments"][0]
        symbols = decoded_object(raw, target)["symbols"]
        self.assertEqual([symbol["name"] for symbol in symbols if symbol["name"].startswith("@feat")], ["@feat.00"])

    def test_coff_unwind_reference_redirected_to_valid_data_section(self):
        self.rewrite_object(0, lambda raw: self.redirect_coff(raw, ".pdata", 8, 2))
        self.rejected()

    def test_coordinated_coff_unwind_reference_removed(self):
        def mutate(raw):
            struct.pack_into("<H", raw, self.coff_section(raw, ".pdata") + 32, 2)
            # Reconcile the section-symbol auxiliary count too, so the object
            # remains structurally coherent while its unwind reference is gone.
            struct.pack_into("<H", raw, self.coff_symbol(raw, 8) + 18 + 4, 2)
        self.rewrite_object(0, mutate)
        self.rewrite_relocations(0, ".pdata", lambda records: records.pop())
        self.rejected()

    def test_coff_unwind_function_end_addend_changed(self):
        def mutate(raw):
            contents = struct.unpack_from("<I", raw, self.coff_section(raw, ".pdata") + 20)[0]
            struct.pack_into("<I", raw, contents + 4, 54)
        self.rewrite_object(0, mutate)
        self.rejected()

    def test_coff_global_pointer_addend_changed(self):
        def mutate(raw):
            contents = struct.unpack_from("<I", raw, self.coff_section(raw, ".data") + 20)[0]
            struct.pack_into("<Q", raw, contents + 8, 8)
        self.rewrite_object(0, mutate)
        self.rejected()

    def test_coff_global_initializer_differs_from_ir_and_assembly(self):
        def mutate(raw):
            contents = struct.unpack_from("<I", raw, self.coff_section(raw, ".data") + 20)[0]
            struct.pack_into("<Q", raw, contents, 8)
        self.rewrite_object(0, mutate)
        self.rejected()

    def test_macho_external_call_redirected_to_defined_function(self):
        self.rewrite_object(1, lambda raw: self.redirect_macho(raw, "__text", 36, 2, 6))
        self.rejected()

    def test_macho_global_pointer_redirected_to_slot(self):
        self.rewrite_object(1, lambda raw: self.redirect_macho(raw, "__data", 8, 0, 4))
        self.rejected()

    def test_macho_page_load_target_disagrees_with_page_materialization(self):
        self.rewrite_object(1, lambda raw: self.redirect_macho(raw, "__text", 28, 4, 4))
        self.rejected()

    def test_macho_page_store_target_disagrees_with_page_materialization(self):
        self.rewrite_object(1, lambda raw: self.redirect_macho(raw, "__text", 48, 4, 4))
        self.rejected()

    def test_macho_required_global_changed_to_undefined(self):
        def mutate(raw):
            offset = self.macho_symbol(raw, 5)
            struct.pack_into("<BBHQ", raw, offset + 4, 1, 0, 0, 0)
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_macho_function_moved_inside_valid_data_section(self):
        def mutate(raw):
            offset = self.macho_symbol(raw, 6)
            raw[offset + 5] = 2
            struct.pack_into("<Q", raw, offset + 8, 64)
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_macho_slot_value_aliases_state_inside_data_section(self):
        self.rewrite_object(1, lambda raw: struct.pack_into("<Q", raw, self.macho_symbol(raw, 4) + 8, 64))
        self.rejected()

    def test_macho_external_dependency_changed_to_definition(self):
        def mutate(raw):
            offset = self.macho_symbol(raw, 7)
            struct.pack_into("<BB", raw, offset + 4, 0x0f, 1)
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_macho_function_linkage_changed_to_local(self):
        self.rewrite_object(1, lambda raw: raw.__setitem__(self.macho_symbol(raw, 6) + 4, 0x0e))
        self.rejected()

    def test_macho_external_call_changed_to_valid_local_section_reference(self):
        def mutate(raw):
            offset = self.macho_relocation(raw, "__text", 36, 2)
            info = struct.unpack_from("<I", raw, offset + 4)[0]
            struct.pack_into("<I", raw, offset + 4, (info & 0xf7000000) | 1)
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_macho_call_pc_relative_bit_removed(self):
        def mutate(raw):
            offset = self.macho_relocation(raw, "__text", 36, 2)
            info = struct.unpack_from("<I", raw, offset + 4)[0]
            struct.pack_into("<I", raw, offset + 4, info & ~0x01000000)
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_macho_call_encoded_width_changed_within_section_bounds(self):
        def mutate(raw):
            offset = self.macho_relocation(raw, "__text", 36, 2)
            info = struct.unpack_from("<I", raw, offset + 4)[0]
            struct.pack_into("<I", raw, offset + 4, (info & ~0x06000000) | (3 << 25))
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_macho_local_unwind_reference_redirected_to_valid_data_section(self):
        self.rewrite_object(1, lambda raw: self.redirect_macho(raw, "__compact_unwind", 0, 0, 2))
        self.rejected()

    def test_macho_subtractor_pair_redirected_to_valid_global(self):
        self.rewrite_object(1, lambda raw: self.redirect_macho(raw, "__eh_frame", 28, 0, 5))
        self.rejected()

    def test_coordinated_macho_subtractor_pair_order_reversed(self):
        def mutate(raw):
            offset = self.macho_relocation(raw, "__eh_frame", 28, 1)
            raw[offset:offset + 16] = raw[offset + 8:offset + 16] + raw[offset:offset + 8]
        self.rewrite_object(1, mutate)
        self.rewrite_relocations(1, "__eh_frame", lambda records: records.reverse())
        self.rejected()

    def test_coordinated_macho_subtractor_pair_offsets_disagree(self):
        def mutate(raw):
            offset = self.macho_relocation(raw, "__eh_frame", 28, 0)
            struct.pack_into("<I", raw, offset, 36)
        self.rewrite_object(1, mutate)
        self.rewrite_relocations(1, "__eh_frame", lambda records: records[1].update(offset=36))
        self.rejected()

    def test_coordinated_macho_subtractor_pair_removed(self):
        self.rewrite_object(1, lambda raw: struct.pack_into("<I", raw, self.macho_section(raw, "__eh_frame") + 60, 1))
        self.rewrite_relocations(1, "__eh_frame", lambda records: records.pop())
        self.rejected()

    def test_macho_subtractor_addend_changed(self):
        def mutate(raw):
            contents = struct.unpack_from("<I", raw, self.macho_section(raw, "__eh_frame") + 48)[0]
            struct.pack_into("<q", raw, contents + 28, -24)
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_macho_cie_pointer_encoding_cannot_contradict_subtractor_pair(self):
        def mutate(raw):
            contents = struct.unpack_from("<I", raw, self.macho_section(raw, "__eh_frame") + 48)[0]
            self.assertEqual(raw[contents + 16], 0x10)
            raw[contents + 16] = 0
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_macho_global_pointer_addend_changed(self):
        def mutate(raw):
            contents = struct.unpack_from("<I", raw, self.macho_section(raw, "__data") + 48)[0]
            struct.pack_into("<Q", raw, contents + 8, 8)
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_macho_global_initializer_differs_from_ir_and_assembly(self):
        def mutate(raw):
            contents = struct.unpack_from("<I", raw, self.macho_section(raw, "__data") + 48)[0]
            struct.pack_into("<Q", raw, contents, 8)
        self.rewrite_object(1, mutate)
        self.rejected()

    def test_macho_data_section_alignment_cannot_be_weakened(self):
        def mutate(raw):
            offset = self.macho_section(raw, "__data") + 52
            self.assertEqual(struct.unpack_from("<I", raw, offset)[0], 3)
            struct.pack_into("<I", raw, offset, 0)
        self.rewrite_object(1, mutate)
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

    def assert_ir_mutation_rejected(self, before, after):
        for index in (0, 1):
            with self.subTest(target=index):
                self.reset_capture()
                self.rewrite_text(index, "ll", before, after)
                self.rejected()

    def assert_assembly_mutations_rejected(self, windows, darwin):
        for index, (before, after) in enumerate((windows, darwin)):
            with self.subTest(target=index):
                self.reset_capture()
                self.rewrite_text(index, "s", before, after)
                self.rejected()

    def test_ir_arithmetic_changed_to_subtraction(self):
        self.assert_ir_mutation_rejected("%ab = add i64 %a, %b", "%ab = sub i64 %a, %b")

    def test_ir_parameter_type_changed(self):
        self.assert_ir_mutation_rejected("i64 %e, i64 %f)", "i64 %e, i32 %f)")

    def test_ir_parameter_count_changed(self):
        self.assert_ir_mutation_rejected("i64 %e, i64 %f)", "i64 %e, i64 %f, i64 %g)")

    def test_ir_global_initializer_changed(self):
        self.assert_ir_mutation_rejected("@host0_state = global i64 7", "@host0_state = global i64 8")

    def test_ir_global_pointer_initializer_redirected(self):
        self.assert_ir_mutation_rejected("@host0_slot = global ptr @host0_state", "@host0_slot = global ptr @host0_slot")

    def test_ir_external_call_redirected_preserving_declaration(self):
        self.assert_ir_mutation_rejected("%external = call i64 @host0_external(i64 %sum)",
                                        "%external = call i64 @host0_sum6(i64 %a, i64 %b, i64 %c, i64 %d, i64 %e, i64 %f)")

    def test_ir_external_call_removed_preserving_name(self):
        self.assert_ir_mutation_rejected("%external = call i64 @host0_external(i64 %sum)",
                                        "%external = add i64 %sum, 0 ; @host0_external")

    def test_ir_mutable_global_load_redirected(self):
        self.assert_ir_mutation_rejected("%before = load i64, ptr @host0_state, align 8",
                                        "%before = load i64, ptr @host0_slot, align 8")

    def test_ir_mutable_global_store_removed(self):
        self.assert_ir_mutation_rejected("  store i64 %result, ptr @host0_state, align 8\n", "")

    def test_ir_mutable_global_store_redirected(self):
        self.assert_ir_mutation_rejected("store i64 %result, ptr @host0_state, align 8",
                                        "store i64 %result, ptr @host0_slot, align 8")

    def test_ir_return_value_changed(self):
        self.assert_ir_mutation_rejected("ret i64 %result", "ret i64 %before")

    def test_ir_function_attribute_removed(self):
        self.assert_ir_mutation_rejected("attributes #0 = { noinline nounwind uwtable }",
                                        "attributes #0 = { noinline nounwind }")

    def test_ir_source_identity_changed(self):
        self.assert_ir_mutation_rejected('source_filename = "host0-shared.ll"',
                                        'source_filename = "different-fixture.ll"')

    def test_ir_unreported_function_instruction_added(self):
        self.assert_ir_mutation_rejected("  ret i64 %result\n", "  %extra = sub i64 %result, 1\n  ret i64 %result\n")

    def test_ir_semantic_module_metadata_is_not_ignored(self):
        self.assert_ir_mutation_rejected(
            "attributes #0 = { noinline nounwind uwtable }",
            'attributes #0 = { noinline nounwind uwtable }\n!llvm.module.flags = !{!0}\n!0 = !{i32 1, !"PIC Level", i32 2}')

    def test_ir_function_body_replaced_while_required_names_remain(self):
        body = (
            "entry:\n"
            "  %ab = add i64 %a, %b\n"
            "  %cd = add i64 %c, %d\n"
            "  %ef = add i64 %e, %f\n"
            "  %abcd = add i64 %ab, %cd\n"
            "  %sum = add i64 %abcd, %ef\n"
            "  %before = load i64, ptr @host0_state, align 8\n"
            "  %external = call i64 @host0_external(i64 %sum)\n"
            "  %result = add i64 %external, %before\n"
            "  store i64 %result, ptr @host0_state, align 8\n"
            "  ret i64 %result\n"
        )
        self.assert_ir_mutation_rejected(body, "entry:\n  ret i64 7\n")

    def test_coordinated_ir_and_receipt_data_layout_changed(self):
        for index in (0, 1):
            with self.subTest(target=index):
                self.reset_capture()
                layout = self.receipt["experiments"][index]["observation"]["data_layout"]
                replacement = "e-p:32:32-i64:32-n32-S64"
                self.rewrite_text(index, "ll", 'target datalayout = "' + layout + '"',
                                  'target datalayout = "' + replacement + '"')
                self.rewrite_observation(lambda observation: observation.update(data_layout=replacement), index)
                self.rejected()

    def test_assembly_call_replaced_by_comment_retaining_symbol(self):
        self.assert_assembly_mutations_rejected(
            ("\tcallq\thost0_external\n", "\t# callq host0_external\n"),
            ("\tbl\t_host0_external\n", "\t// bl _host0_external\n"))

    def test_assembly_call_moved_to_unrelated_declaration(self):
        self.assert_assembly_mutations_rejected(
            ("\tcallq\thost0_external\n", "\t.globl\thost0_external\n"),
            ("\tbl\t_host0_external\n", "\t.globl\t_host0_external\n"))

    def test_assembly_extra_executable_instruction_is_not_ignored(self):
        self.assert_assembly_mutations_rejected(
            ("\tretq\n", "\txorq\t%rax, %rax\n\tretq\n"),
            ("\tret\n", "\tmov\tx0, #0\n\tret\n"))

    def test_assembly_required_call_cannot_be_moved_into_data_section(self):
        self.assert_assembly_mutations_rejected(
            ("\tcallq\thost0_external\n", "\t.data\n\tcallq\thost0_external\n\t.text\n"),
            ("\tbl\t_host0_external\n",
             "\t.section\t__DATA,__data\n\tbl\t_host0_external\n\t.section\t__TEXT,__text,regular,pure_instructions\n"))

    def test_assembly_stack_allocation_changed(self):
        self.assert_assembly_mutations_rejected(
            ("\tsubq\t$32, %rsp\n", "\tsubq\t$16, %rsp\n"),
            ("\tstp\tx20, x19, [sp, #-32]!\n", "\tstp\tx20, x19, [sp, #-16]!\n"))

    def test_assembly_register_preservation_removed(self):
        self.assert_assembly_mutations_rejected(
            ("\tpushq\t%rsi\n", ""),
            ("\tstp\tx29, x30, [sp, #16]\n", ""))

    def test_assembly_argument_relationship_changed(self):
        self.assert_assembly_mutations_rejected(
            ("\tmovq\t80(%rsp), %rax\n", "\tmovq\t72(%rsp), %rax\n"),
            ("\tadd\tx10, x4, x5\n", "\tadd\tx10, x3, x5\n"))

    def test_assembly_sixth_windows_argument_stack_offset_changed(self):
        self.rewrite_text(0, "s", "\taddq\t88(%rsp), %rax\n", "\taddq\t80(%rsp), %rax\n")
        self.rejected()

    def test_assembly_global_read_redirected(self):
        self.assert_assembly_mutations_rejected(
            ("\tmovq\thost0_state(%rip), %rsi\n", "\tmovq\thost0_slot(%rip), %rsi\n"),
            ("\tldr\tx20, [x19, _host0_state@PAGEOFF]\n", "\tldr\tx20, [x19, _host0_slot@PAGEOFF]\n"))

    def test_assembly_global_write_redirected(self):
        self.assert_assembly_mutations_rejected(
            ("\tmovq\t%rax, host0_state(%rip)\n", "\tmovq\t%rax, host0_slot(%rip)\n"),
            ("\tstr\tx0, [x19, _host0_state@PAGEOFF]\n", "\tstr\tx0, [x19, _host0_slot@PAGEOFF]\n"))

    def test_assembly_page_address_materialization_redirected(self):
        self.rewrite_text(1, "s", "\tadrp\tx19, _host0_state@PAGE\n", "\tadrp\tx19, _host0_slot@PAGE\n")
        self.rejected()

    def test_assembly_stack_restoration_removed(self):
        self.assert_assembly_mutations_rejected(
            ("\taddq\t$32, %rsp\n", ""),
            ("\tldp\tx20, x19, [sp], #32\n", ""))

    def test_assembly_register_restoration_removed(self):
        self.assert_assembly_mutations_rejected(
            ("\tpopq\t%rsi\n", ""),
            ("\tldp\tx29, x30, [sp, #16]\n", ""))

    def test_assembly_unwind_directive_removed(self):
        self.assert_assembly_mutations_rejected(
            ("\t.seh_stackalloc 32\n", ""),
            ("\t.cfi_offset w19, -24\n", ""))

    def test_assembly_return_replaced_with_comment(self):
        self.assert_assembly_mutations_rejected(
            ("\tretq\n", "\t# retq\n"),
            ("\tret\n", "\t// ret\n"))

    def test_assembly_global_pointer_initializer_redirected(self):
        self.assert_assembly_mutations_rejected(
            ("host0_slot:\n\t.quad\thost0_state\n", "host0_slot:\n\t.quad\thost0_slot\n"),
            ("_host0_slot:\n\t.quad\t_host0_state\n", "_host0_slot:\n\t.quad\t_host0_slot\n"))

    def test_assembly_global_initializer_changed(self):
        self.assert_assembly_mutations_rejected(
            ("host0_state:\n\t.quad\t7\n", "host0_state:\n\t.quad\t8\n"),
            ("_host0_state:\n\t.quad\t7\n", "_host0_state:\n\t.quad\t8\n"))

    def test_assembly_function_body_replaced_with_symbol_comment(self):
        for index in (0, 1):
            with self.subTest(target=index):
                self.reset_capture()
                prefix = ("windows-x64", "darwin-arm64")[index]
                source = (self.folder / prefix / "module.s").read_text()
                start = source.index(("\tpushq\t%rsi", "\tstp\tx20, x19")[index])
                end = source.index(("\t.seh_endproc", "\t.cfi_endproc")[index], start)
                replacement = ("\t# host0_external host0_state\n\tretq\n",
                               "\t// _host0_external _host0_state\n\tret\n")[index]
                self.rewrite_text(index, "s", source[start:end], replacement)
                self.rejected()

    def test_ir_comments_whitespace_and_attribute_group_renumbering_are_allowed(self):
        for index in (0, 1):
            self.rewrite_text(index, "ll", "; ModuleID = 'host0-shared.ll'",
                              "; Additional display-only comment\n; ModuleID = 'a-normalized-display-name'")
            self.rewrite_text(index, "ll", "  %ab = add i64 %a, %b",
                              "\t%ab  =  add\ti64 %a,   %b  ; the same wrapping addition")
            self.rewrite_text(index, "ll", ") #0 {", ") #7 {")
            self.rewrite_text(index, "ll", "attributes #0 = { noinline nounwind uwtable }",
                              "attributes #7 = { uwtable noinline nounwind }")
        self.save()
        self.assertEqual(len(self.check()["cross_compiled"]), 2)

    def test_ir_equivalent_inline_function_attributes_are_allowed(self):
        for index in (0, 1):
            self.rewrite_text(index, "ll", ") #0 {", ") uwtable nounwind noinline {")
            self.rewrite_text(index, "ll", "\nattributes #0 = { noinline nounwind uwtable }\n", "\n")
        self.save()
        self.assertEqual(len(self.check()["cross_compiled"]), 2)

    def test_ir_nonsemantic_identification_metadata_is_allowed(self):
        for index in (0, 1):
            self.rewrite_text(index, "ll", "attributes #0 = { noinline nounwind uwtable }",
                              'attributes #0 = { noinline nounwind uwtable }\n!llvm.ident = !{!3}\n!3 = !{!"display-only identity"}')
        self.save()
        self.assertEqual(len(self.check()["cross_compiled"]), 2)

    def test_assembly_comments_and_whitespace_do_not_change_observations(self):
        self.rewrite_text(0, "s", "\tcallq\thost0_external\n", "  callq   host0_external  # native call\n")
        self.rewrite_text(1, "s", "\tbl\t_host0_external\n", "  bl   _host0_external  // native call\n")
        self.save()
        self.assertEqual(len(self.check()["cross_compiled"]), 2)

    def test_stronger_replay_is_separate_from_original_observation_schema(self):
        original_receipt = (self.folder / "receipt.json").read_bytes()
        report = self.check()
        replay = report["replay_validation"]
        self.assertEqual(replay["schema"], "forge.host0.historical-replay.v1")
        self.assertEqual(replay["historical_observation_schema"], self.receipt["schema"])
        self.assertEqual(replay["capture_receipt_sha256"], sha256(original_receipt))
        self.assertEqual({row["experiment"] for row in replay["experiments"]},
                         {"E1.windows-x64", "E1.darwin-arm64"})
        self.assertTrue(all(row["status"] == "validated" for row in replay["experiments"]))
        self.assertEqual((self.folder / "receipt.json").read_bytes(), original_receipt)
        for row in self.receipt["experiments"][:2]:
            self.assertTrue(all(set(symbol) == {"name"} for symbol in row["observation"]["object"]["symbols"]))
            for section in row["observation"]["object"]["sections"]:
                self.assertTrue(all(set(relocation) == {"offset", "type"} for relocation in section["relocations"]))

    def test_failed_capture_has_no_strengthened_replay_observation(self):
        row = self.receipt["experiments"][0]
        row.update(status="failed", failure_stage="cross-codegen")
        row.pop("observation")
        row["commands"][0].update(exit_code=1, stderr="synthetic controlled process failure\n")
        self.save()
        report = self.check()
        self.assertEqual([item["experiment"] for item in report["replay_validation"]["experiments"]],
                         ["E1.darwin-arm64"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--producer", required=True)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--history", type=Path, default=Path(__file__).resolve().parents[4])
    OPTIONS = parser.parse_args()
    unittest.main(argv=[__file__], verbosity=2)
