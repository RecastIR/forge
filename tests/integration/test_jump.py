"""Run the guarded dispatches and reject contradictory evidence from a linked fixture."""
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys
import unittest

from image_scaling import image_stats
from pe_layout import Layout
from test_stack import FORGE, IMAGE, GuestExecution, run

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "differential"))
import differential as diff


class JumpTables(GuestExecution):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.original = Path(IMAGE).read_bytes()
        cls.layout = Layout(cls.original)
        section_headers = cls.layout.opt + struct.unpack_from("<H", cls.original, cls.layout.pe + 20)[0]
        cls.headers = {cls.original[p:p+8].rstrip(b"\0").decode(): p for p in
                       range(section_headers, section_headers + 40 * len(cls.layout.sections), 40)}

    def test_rebased_and_original_flags(self):
        entry = self.exports["entry"]
        ir = self.work / "rebased.ll"
        for base in (self.image_base, self.image_base + 0x3210000):
            ir.write_bytes(run(os.environ["FORGE_TEST_LIFT_CONTRACT"], "--emit-rebased", IMAGE,
                               hex(entry), hex(base)))
            self.assertEqual(image_stats(IMAGE, base, ir)["budgeted_initialized_bytes"], 12)
            for exe in self.compile_variants(ir):
                # ADD of the signed offset to the table VA supplies carry to ADC.
                for index, result in [(0, 43), (1, base+entry+31), (2, 43), (3, -91), (-1, -91),
                                      (0x4000000000000002, 43)]:
                    self.expect(exe, index, 42, result)

    def check_switch(self, name, cases):
        root = self.exports[name]
        ir = self.work / f"{name}.ll"
        for base in (self.image_base, self.image_base + 0x3210000):
            ir.write_bytes(run(os.environ["FORGE_TEST_LIFT_CONTRACT"], "--emit-rebased", IMAGE,
                               hex(root), hex(base)))
            for exe in self.compile_variants(ir):
                for index, expected in cases:
                    self.expect(exe, index, 42, expected)

    def test_frame_switch(self):
        # Negative displacements set carry on ADD. The case consumes that flag.
        self.check_switch("frame_switch", [(0, 38), (1, 61), (2, 38), (3, 95),
                                           (-1, 95), (0x100000001, 61)])

    def test_frame_switch_refusals(self):
        root = self.exports["frame_switch"]
        start = self.layout.file_offset(root)
        jump = root + 55
        self.assertEqual(self.original[start+16:start+25], bytes.fromhex("83 7d f8 02 77 35 8b 45 f8"))
        for offset, patch, reason in [
                (5, "48 8d 6b 20 90", "frame-relative"),  # Not RSP-derived.
                (13, "83 7d f8 02 77 38 89 55 f8", "unrecognized"),  # Store after JA.
                (19, "ff", "budget"),
                (20, "7f", "unrecognized"),
                (24, "fc", "frame-relative"),  # Different dword.
                (28, "45", "unrecognized"),  # Scale two.
                (42, "42", "unrecognized"),  # Extra scale on the load.
                (43, "90 90", "unrecognized"),  # No CDQE.
                (48, "00", "bases differ"),
                (54, "c8", "unrecognized"),
                (57, "31 ed eb d3", "address definition lost")]:  # Late EBP write and backedge.
            with self.subTest(offset=offset):
                self.rejects(root, jump, [(start+offset, bytes.fromhex(patch))], reason)

        table = self.layout.u32(self.headers[".jtframe"] + 12)
        for dest, reason, code in [(root+22, "bypasses proof", "LIFT_UNSUPPORTED_CONTROL_FLOW"),
                                   (root+41, "enters an instruction", "LIFT_INVALID_BRANCH_TARGET"),
                                   (self.exports["entry"], "outside validated function",
                                    "LIFT_UNSUPPORTED_CONTROL_FLOW")]:
            edits = [(self.layout.file_offset(table), struct.pack("<i", dest-table))]
            self.rejects(root, jump, edits, reason, target=dest, code=code)

    def test_held_switch(self):
        self.check_switch("held_switch", [(0, 74), (1, 17), (2, 74), (3, 17),
                                          (4, 81), (-1, 81), (-2, 81), (0x100000003, 17)])

    def test_held_switch_bad_return(self):
        start = self.layout.file_offset(self.exports["held_switch"])
        data = bytearray(self.original)
        # The loop's second call is resumed only after its body is discovered.
        helper = start + 43 + struct.unpack_from("<i", data, start+39)[0]
        self.assertEqual(data[helper:helper+3], b"\x90\x90\xc3")
        data[helper:helper+2] = b"\x31\xff"  # XOR EDI, EDI.
        image = self.work / "bad-return.exe"
        image.write_bytes(data)
        for exe in self.variants("held_switch", image=image):
            self.expect(exe, 1, 0, 17)
            self.trap(exe, [(3, 0)])

    def test_held_switch_refusals(self):
        root = self.exports["held_switch"]
        start = self.layout.file_offset(root)
        jump = root + 36
        self.assertEqual(self.original[start+27:start+38], bytes.fromhex("89 c0 48 63 04 87 48 01 f8 ff e0"))
        for offset, patch, reason in [
                (5, "bf 00 00 00 00 90 90", "unproven reaching"),  # Narrow producer.
                (21, "05", "bypasses proof"),  # JE to the self-copy.
                (23, "f9", "unrecognized"),  # Compare another register.
                (25, "7f", "unrecognized"),  # Signed guard.
                (27, "90 90", "unrecognized"),
                (27, "89 c8", "unrecognized"),
                (29, "48 8b 04 87", "unrecognized"),  # Pointer instead of rel32.
                (32, "47", "unrecognized"),  # Wrong scale.
                (35, "f0", "unrecognized"),  # Different ADD base.
                (43, "48 8d 3d 00 00 00 00", "address definition lost"),  # Conflicting LEA.
                (43, "40 b7 01", "address definition lost"),  # Partial DIL write.
                (43, "f3 48 ab", "address definition lost"),  # Implicit RDI update by REP STOSQ.
                (43, "31 ff", "address definition lost"),  # EDI clobber after resumed call.
                (43, "eb 25", "address definition lost")]:  # Overlong predecessor path.
            with self.subTest(offset=offset, patch=patch):
                self.rejects(root, jump, [(start+offset, bytes.fromhex(patch))], reason)

        # A volatile RDX cannot carry the same definition through CALL.
        self.rejects(root, jump, [(start+7, b"\x15"), (start+32, b"\x82"),
                                 (start+35, b"\xd0")], "unrecognized")
        header = self.headers[".jtheld"]
        table = self.layout.u32(header+12)
        self.rejects(root, jump, [(header+36, struct.pack("<I", self.layout.u32(header+36) | 0x80000000))],
                     "stable, read-only")
        self.rejects(root, jump, [(self.layout.directories+12*8, struct.pack("<II", table, 4))],
                     "loader-written")
        self.rejects(root, jump, [(self.layout.file_offset(table), struct.pack("<i", root+29-table))],
                     "bypasses proof", target=root+29)

    def test_register_switch(self):
        root = self.exports["register_switch"]
        table = self.layout.u32(self.headers[".jtreg"] + 12)
        words = struct.unpack_from("<4i", self.original, self.layout.file_offset(table))
        self.assertTrue(all(word < 0 for word in words))
        self.assertEqual(words[0], words[3])
        # Slot 2 and the unsigned guard share the default block.
        self.assertEqual(table + words[2], root + 60)
        ir = self.work / "register.ll"
        for base in (self.image_base, self.image_base + 0x3210000):
            ir.write_bytes(run(os.environ["FORGE_TEST_LIFT_CONTRACT"], "--emit-rebased", IMAGE,
                               hex(root), hex(base)))
            self.assertEqual(image_stats(IMAGE, base, ir)["budgeted_initialized_bytes"], 16)
            for exe in self.compile_variants(ir):
                for path in (0, 1):
                    for index, expected in [(0, 27), (1, base + root + 59), (2, 81), (3, 27),
                                            (4, 81), (-1, 81), (0x80000000, 81),
                                            (0x100000003, 27), (0x100000004, 81)]:
                        self.expect(exe, index, path, expected)

    def test_register_switch_refusals(self):
        root = self.exports["register_switch"]
        start = self.layout.file_offset(root)
        jump = root + 47
        self.assertEqual(self.original[start+10:start+17], bytes.fromhex("83 f8 03 77 2d 89 c0"))
        self.assertEqual(self.original[start+47:start+49], bytes.fromhex("ff e0"))
        for offset, patch, reason in [
                (7, "07", "bypasses proof"),  # Dirty path enters at the copy.
                (10, "80 f8 03", "unrecognized"),  # Compare AL.
                (10, "83 38 03", "unrecognized"),  # Memory CMP followed by a self-copy.
                (10, "83 f9 03 77 2d 89 c9", "unrecognized"),  # Guard ECX but scale RAX.
                (11, "f9", "unrecognized"),  # Compare ECX.
                (12, "ff", "budget"),  # Sign-extended -1, not a 255 upper bound.
                (13, "7f", "unrecognized"),  # Signed JG.
                (15, "90 90", "unrecognized"),
                (15, "88 c0", "unrecognized"),  # MOV AL, AL leaves high bits dirty.
                (15, "89 c8", "unrecognized"),  # Copy a different dword into EAX.
                (15, "89 c1", "unrecognized"),  # Copy EAX into ECX.
                (15, "8b 01", "unrecognized"),  # Reload memory after a register CMP.
                (20, "45", "unrecognized"),  # Scale two.
                (20, "8d", "unrecognized"),  # Scale RCX.
                (21, "04", "unrecognized"),  # Biased index.
                (34, "42", "unrecognized"),  # Extra load scale.
                (35, "90 90", "unrecognized"),  # Missing sign extension.
                (40, "00", "bases differ"),
                (46, "c8", "unrecognized"),  # Different ADD base.
                (49, "eb de", "bypasses proof")]:  # Case discovered late jumps to the scale.
            with self.subTest(offset=offset, patch=patch):
                self.rejects(root, jump, [(start+offset, bytes.fromhex(patch))], reason)

        header = self.headers[".jtreg"]
        table = self.layout.u32(header + 12)
        self.rejects(root, jump, [(header+36, struct.pack("<I", self.layout.u32(header+36) | 0x80000000))],
                     "stable, read-only")
        self.rejects(root, jump, [(self.layout.directories + 12*8, struct.pack("<II", table+4, 4))],
                     "loader-written")
        for dest, reason, code in [(root+13, "bypasses proof", "LIFT_UNSUPPORTED_CONTROL_FLOW"),
                                   (root+32, "bypasses proof", "LIFT_UNSUPPORTED_CONTROL_FLOW"),
                                   (jump, "bypasses proof", "LIFT_UNSUPPORTED_CONTROL_FLOW"),
                                   (root+33, "enters an instruction", "LIFT_INVALID_BRANCH_TARGET"),
                                   (table, "outside executable", "LIFT_INVALID_BRANCH_TARGET"),
                                   (self.exports["entry"], "outside validated function",
                                    "LIFT_UNSUPPORTED_CONTROL_FLOW")]:
            with self.subTest(dest=dest):
                edits = [(self.layout.file_offset(table), struct.pack("<i", dest-table))]
                self.rejects(root, jump, edits, reason, target=dest, code=code)

    def corrupt_first_entry(self, name, section, size):
        ir = self.work / "mismatch.ll"
        run(FORGE, "lift", IMAGE, "--rva", hex(self.exports[name]),
            "--signature", "i64(i64,i64)", "--output", ir)
        # Entry 0 now points at the table VA. Its duplicate still names the original target.
        table = self.layout.u32(self.headers[section] + 12)
        start = self.layout.file_offset(table)
        prefix = f'@image_{table:x} = private constant [{size} x i8] c"'
        # LLVM prints ordinary ASCII bytes literally in a constant string.
        word = "".join(chr(byte) if 32 <= byte < 127 and byte not in b'"\\' else f"\\{byte:02X}"
                       for byte in self.original[start:start+4])
        source = ir.read_text()
        self.assertEqual(source.count(prefix + word), 1)
        ir.write_text(source.replace(prefix + word, prefix + r"\00" * 4))
        return self.compile_variants(ir)

    def test_unexpected_runtime_target_traps(self):
        for exe in self.corrupt_first_entry("entry", ".jtab", 12):
            self.trap(exe, [(0, 2)])
            self.expect(exe, 2, 42, 43)
            self.expect(exe, 3, 2, -91)

        for exe in self.corrupt_first_entry("register_switch", ".jtreg", 16):
            self.trap(exe, [(0, 1)])
            self.expect(exe, 3, 1, 27)
            self.expect(exe, 4, 1, 81)

    def diagnostic(self, root, edits):
        data = bytearray(self.original)
        for pos, patch in edits:
            data[pos:pos+len(patch)] = patch
        image = self.work / "edited.exe"
        image.write_bytes(data)
        output = self.work / "prior.ll"
        output.write_bytes(b"sentinel")
        command = [FORGE, "lift", image, "--rva", hex(root), "--signature", "i64(i64,i64)",
                   "--diagnostics-format", "json", "--output", output]
        proc = subprocess.run(command, capture_output=True, timeout=10)
        self.assertEqual((proc.returncode, proc.stdout), (1, b""))
        self.assertEqual(output.read_bytes(), b"sentinel")
        return json.loads(proc.stderr)

    def rejects(self, root, jump, edits, reason, *, target=None, code="LIFT_UNSUPPORTED_CONTROL_FLOW"):
        report = self.diagnostic(root, edits)
        self.assertEqual(report["code"], code)
        self.assertIn(reason, report["message"])
        where = report["context"]
        self.assertEqual((where["entry_rva"], where["instruction_rva"], where["opcode"]),
                         (hex(root), hex(jump), "JMP64r"))
        pos = self.layout.file_offset(jump)
        encoded = bytes.fromhex(where["bytes"])
        self.assertEqual((where["file_offset"], encoded),
                         (pos, (self.work / "edited.exe").read_bytes()[pos:pos+len(encoded)]))
        if target is not None:
            self.assertEqual(where["branch_target"], target)
        return report

    def test_index_width_on_both_incoming_paths(self):
        root = self.exports["width_paths"]
        for exe in self.variants("width_paths"):
            for path in (0, 1):
                self.expect(exe, 0x100000001, path, 22)
                self.expect(exe, 0x100000002, path, 33)

        # Both paths bound ECX. The redirected path reaches LEA with RCX still 0x100000001.
        branch = self.layout.file_offset(root + 10)
        self.assertEqual(self.original[branch:branch+2], b"\xeb\x00")
        edits = [(branch + 1, b"\x07")]
        report = self.rejects(root, root + 33, edits, "bypasses proof", target=root + 19)
        self.assertEqual(self.diagnostic(root, edits), report)

    def test_called_table_requires_recorded_extent(self):
        root, leaf = self.exports["table_caller"], self.exports["entry"]
        for exe in self.variants("table_caller"):
            self.expect(exe, 0, 42, 43)

        # Withdraw only the leaf's runtime-function record. Its code and table stay identical.
        pdata, size = self.layout.directory(3)
        first = self.layout.file_offset(pdata)
        self.assertEqual(self.layout.u32(first), leaf)
        edits = [(first, self.original[first+12:first+size]),
                 (self.layout.directories + 3*8 + 4, struct.pack("<I", size - 12))]
        report = self.diagnostic(root, edits)
        self.assertEqual(report["code"], "LIFT_UNSUPPORTED_CONTROL_FLOW")
        self.assertIn("indirect jump recovery requires a validated unwind-backed function extent", report["message"])
        self.assertIn(f"{hex(leaf + 21)}: JMP64r [ffe0]", report["message"])
        site = root + 4
        where = report["context"]
        pos = self.layout.file_offset(site)
        self.assertEqual((where["entry_rva"], where["instruction_rva"], where["opcode"],
                          where["file_offset"], where["bytes"], where["branch_target"]),
                         (hex(root), hex(site), "CALL64pcrel32", pos, self.original[pos:pos+5].hex(), leaf))

    def test_conflicting_fixups_retain_dispatch_evidence(self):
        root = self.exports["entry"]
        table = self.layout.u32(self.headers[".jtab"] + 12)
        reloc, size = self.layout.directory(5)
        self.assertEqual(size, 12)
        field = 0xa000 | ((table + 4) & 0xfff)
        block = struct.pack("<IIHH", table & ~0xfff, size, field, field)
        report = self.rejects(root, root + 21, [(self.layout.file_offset(reloc), block)],
                              f"at RVA {hex(table)} indices 0..2, entry 1: overlapping base relocations",
                              code="INVALID_PE")
        self.assertEqual((report["stage"], report["category"]), ("pe", "invalid_input"))

    def test_dynamic_relocations_block_only_table_recovery(self):
        image = Path(IMAGE).with_name("jump-dvrt.exe")
        data = image.read_bytes()
        layout = Layout(data)
        config = layout.file_offset(layout.directory(10)[0])
        offset, section = struct.unpack_from("<IH", data, config + 224)
        self.assertEqual(offset, 0)
        _, dvrt, _, disk = layout.sections[section - 1]
        self.assertEqual(struct.unpack_from("<IIQ", data, disk), (1, 24, 5))
        module = json.loads(run(FORGE, "inspect", image, "--format", "json"))["modules"][0]
        exports = {name: row["rva"] for row in module["exports"] for name in row["names"]}
        jump = int(exports["entry"], 16) + 20
        self.assertEqual(layout.u32(disk + 20) + struct.unpack_from("<H", data, disk + 28)[0], jump)

        # Both the section/offset and legacy preferred-VA advertisement are sufficient.
        legacy = bytearray(data)
        struct.pack_into("<IH", legacy, config + 224, 0, 0)
        struct.pack_into("<Q", legacy, config + 192, int(module["image_base_va"], 16) + dvrt)
        old = self.work / "dvrt-va.exe"
        old.write_bytes(legacy)
        for fixture in (image, old):
            ir = self.work / "dvrt.ll"
            ir.write_bytes(b"sentinel")
            args = [FORGE, "lift", fixture, "--signature", "i64(i64,i64)", "--output", ir]
            failure = subprocess.run([*args, "--rva", exports["entry"], "--diagnostics-format", "json"],
                                     capture_output=True, timeout=10)
            self.assertEqual((failure.returncode, ir.read_bytes()), (1, b"sentinel"))
            report = json.loads(failure.stderr)
            self.assertEqual((report["code"], report["context"]["instruction_rva"]),
                             ("LIFT_UNSUPPORTED_CONTROL_FLOW", hex(jump)))
            self.assertIn("dynamic relocation", report["message"])
            run(*args, "--rva", exports["direct_only"])

    def test_initialization_failure_reaches_differential_parser(self):
        table = self.layout.u32(self.headers[".jtab"] + 12)
        reloc, size = self.layout.directory(5)
        block = struct.pack("<IIHH", table & ~0xfff, size, 0xa000 | ((table+8) & 0xfff), 0)
        edits = [(self.layout.file_offset(reloc), block)]
        jump = self.exports["entry"] + 21
        ir = self.work / "generated" / "case.ll"
        ir.parent.mkdir(exist_ok=True)
        for name in ("entry", "table_caller"):
            report = self.diagnostic(self.exports[name], edits)
            where = report["context"]
            self.assertEqual((where["instruction_rva"], where["bytes"], where["file_offset"]),
                             (hex(jump), "ffe0", self.layout.file_offset(jump)))
            self.assertEqual(where.get("function_rva"), hex(self.exports["entry"]) if name == "table_caller" else None)
            self.assertIn(f"at RVA {hex(table)} indices 0..2", report["message"])
            image = self.work / "edited.exe"
            selected = diff.analyze(FORGE, image, name, self.work)
            with self.assertRaisesRegex(ValueError, "^pe/INVALID_PE: .*relocation target outside"):
                diff.lift(FORGE, image, {"signature": "i64(i64,i64)"}, selected, ir)

    def test_table_decode_crosses_default_leader(self):
        root = self.exports["entry"]
        table = self.layout.u32(self.headers[".jtab"] + 12)
        # Entries 0 and 1 now reach the same instruction, spanning the known JA target.
        edits = [(self.layout.file_offset(table), struct.pack("<i", root+31-table)),
                 (self.layout.file_offset(root+31), b"\xb8")]
        # Alternatively, entry 2 branches to the preceding NOP. Its direct successor
        # falls through the table target before crossing the same default leader.
        via_direct = [(self.layout.file_offset(root+23), b"\xeb\x05"),
                      (self.layout.file_offset(root+30), b"\x90")]
        for patch in (edits, edits + via_direct):
            report = self.rejects(root, root+21, patch, "entry 0: branch enters an instruction",
                                  code="LIFT_INVALID_BRANCH_TARGET", target=root+31)
            self.assertIn(f"at {hex(root+32)} (instruction begins at {hex(root+31)})", report["message"])
            self.assertEqual(self.diagnostic(root, patch), report)

    def test_inferred_leaf_call_via_table(self):
        image = self.work / "case-caller.exe"
        image.write_bytes(self.original)
        ir = self.work / "generated" / "case.ll"
        ir.parent.mkdir(exist_ok=True)
        selected = diff.analyze(FORGE, image, "case_caller", self.work)
        with self.assertRaisesRegex(diff.Unsupported, "LIFT_UNDEFINED_REGISTER"):
            diff.lift(FORGE, image, {"signature": "i64(i64,i64)"}, selected, ir)
        raw = (self.work / "lifting.log").read_bytes()
        module = diff.read_json(self.work / "inspect.json")["modules"][0]
        analysis = diff.read_json(self.work / "analysis.json")

        def verify():
            return diff.parse_diagnostic(raw, image, selected, ir, lambda leaf, caller, site:
                                         diff.resolve_leaf_window(module, analysis, image, leaf, caller, site, FORGE))

        self.assertEqual(verify()["context"]["opcode"], "ADD64rr")
        table = self.layout.file_offset(self.layout.u32(self.headers[".jtcall"] + 12))
        changed = bytearray(self.original)
        changed[table:table+4] = changed[table+4:table+8]
        image.write_bytes(changed)
        with self.assertRaisesRegex(ValueError, "reachable direct CALL"):
            verify()

        start = self.layout.file_offset(selected.start)
        for pos, replacement, reason in [
                (start+8, b"\x00", "bypasses the dispatch guard"),  # Both JA edges enter the MOV.
                (start+9, b"\x89\xd0", "unproven caller dispatch bound"),  # Copy unchecked EDX.
                (self.layout.directories + 12*8,
                 struct.pack("<II", self.layout.u32(self.headers[".jtcall"] + 12), 4),
                 "loader-written")]:
            with self.subTest(reason=reason):
                changed = bytearray(self.original)
                changed[pos:pos+len(replacement)] = replacement
                image.write_bytes(changed)
                with self.assertRaisesRegex(ValueError, reason):
                    verify()

        # An equivalent full-width guard reads RCX directly, with no register copy.
        changed = bytearray(self.original)
        changed[start+4:start+11] = b"\x90\x48\x83\xf9\x01\x77" + bytes([self.original[start+8] - 2])
        changed[start+21] = 0x88  # MOVSXD index RCX, formerly RAX.
        image.write_bytes(changed)
        self.assertEqual(verify()["context"]["opcode"], "ADD64rr")

    def test_bounds_and_encoding(self):
        root = self.exports["entry"]
        start = self.layout.file_offset(root)
        for offset, patch, reason in [
                (0, "85 c9 90", "unproven"),       # No comparison with an immediate.
                (2, "ff", "4294967295 exceeds recovery budget"),
                (3, "7f", "unproven"),             # Signed greater-than.
                (5, "90 90", "unproven"),          # High index bits unconstrained.
                (5, "89 d0", "unproven"),          # MOV from the unchecked register.
                (5, "ff c1", "unproven"),          # Index changed after JA.
                (7, "4c 8d 81", "unresolved"),     # Non-RIP base.
                (14, "49 8b 04 80", "unrecognized"),  # Full pointer, not signed dword.
                (14, "49 63 04 40", "unrecognized"),  # Wrong stride.
                (21, "ff e2", "unrecognized"),     # Jump via a different register.
                (4, "02", "bypasses proof"),       # Taken edge skips the extension.
                (32, "eb e3", "bypasses proof")]: # Default jumps back to the MOV.
            with self.subTest(offset=offset, patch=patch):
                self.rejects(root, root + 21, [(start+offset, bytes.fromhex(patch))], reason)
        root = self.exports["cfg_jump_table"]
        pos = self.layout.file_offset(root)
        # Replace MOV + imm8 CMP with a single CMP RCX, 1024.
        self.rejects(root, root+23, [(pos, bytes.fromhex("48 81 f9 00 04 00 00"))], "budget")

    def test_table_bytes_and_destinations(self):
        root = self.exports["entry"]
        table = self.layout.u32(self.headers[".jtab"] + 12)
        start = self.layout.file_offset(root)
        word = self.layout.file_offset(table)
        for dest, reason, invalid in [(table, "outside executable", True),
                                      (-1, "outside executable", True),
                                      (root+33, "enters an instruction", True),
                                      (root+40, "invalid or truncated", True),
                                      (self.exports["cfg_jump_table"], "outside validated function", False),
                                      (root+5, "bypasses proof", False)]:
            with self.subTest(dest=dest):
                self.rejects(root, root+21, [(word+8, struct.pack("<i", dest-table))],
                             reason, code="LIFT_INVALID_BRANCH_TARGET" if invalid else "LIFT_UNSUPPORTED_CONTROL_FLOW",
                             target=dest)
        perm = self.headers[".jtab"] + 36
        self.rejects(root, root+21, [(perm, struct.pack("<I", self.layout.u32(perm) | 0x80000000))],
                     "stable, read-only")
        self.rejects(root, root+21, [(self.layout.directories + 12*8, struct.pack("<II", table+4, 4))],
                     "entry 1: loader-written")
        self.rejects(root, root+21, [(self.layout.directories + 12*8, struct.pack("<II", root+3, 2))],
                     "dispatch function bytes are not stable")
        fixup = self.layout.u32(self.headers[".jtfix"] + 12)
        for base, reason in [(table+1, "entry 2: unmapped or truncated"),
                             (table+4, "entry 2: unmapped or truncated"),
                             (fixup, "entry 0: loader-written or relocated")]:
            with self.subTest(table=base):
                # Set every complete shifted word to a valid target, up to the short final entry.
                edits = [(start+10, struct.pack("<i", base-(root+14)))]
                if base != fixup:
                    edits.append((self.layout.file_offset(base), struct.pack("<ii", root+23-base, root+23-base)))
                self.rejects(root, root+21, edits, reason)

    def test_total_entry_budget_counts_duplicate_edges(self):
        root = self.exports["table_budget"]
        for exe in self.variants("table_budget"):
            self.expect(exe, 1023, 0, 53)
        first = self.layout.u32(self.headers[".jtmax"]+12)
        fourth = first + 3*4096
        # Recover the first four stage addresses from their linked tables. All
        # five dispatch sequences have the same encoding and a short default JA.
        stride = first + struct.unpack_from("<i", self.original, self.layout.file_offset(first))[0] - root
        fifth = root + 4*stride
        jump = fifth + stride - 2
        self.rejects(root, jump, [(self.layout.file_offset(fourth), struct.pack("<i", fifth-fourth))],
                     "function jump-table recovery budget exceeded")

    def test_dynamic_relocations_prevent_register_call_proof(self):
        image = Path(IMAGE).with_name("jump-dvrt.exe")
        data = bytearray(image.read_bytes())
        module = json.loads(run(FORGE, "inspect", image, "--format", "json"))["modules"][0]
        exports = {name: int(row["rva"], 16) for row in module["exports"] for name in row["names"]}
        root, target = exports["entry"], exports["direct_only"]
        offset = Layout(data).file_offset(root)
        body = b"\x48\x8d\x05" + struct.pack("<i", target - root - 7) + b"\xff\xd0\xc3"
        data[offset:offset+len(body)] = body
        edited = self.work / "register-call-dvrt.exe"
        edited.write_bytes(data)
        result = subprocess.run([FORGE, "lift", edited, "--rva", hex(root), "--diagnostics-format", "json",
                                 "--output", self.work / "dvrt.ll"], capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 1)
        error = json.loads(result.stderr)
        where = error["context"]
        self.assertEqual((error["code"], where["instruction_rva"], where["opcode"], where["bytes"],
                          where["branch_target"]), ("LIFT_UNSUPPORTED_CONTROL_FLOW", hex(root+7),
                                                    "CALL64r", "ffd0", target))

    def test_dynamic_relocations_prevent_tail_jump_proof(self):
        pe = Path(IMAGE).with_name("jump-dvrt.exe")
        data = bytearray(pe.read_bytes())
        module = json.loads(run(FORGE, "inspect", pe, "--format", "json"))["modules"][0]
        exports = {name: int(row["rva"], 16) for row in module["exports"] for name in row["names"]}
        source, target = exports["entry"], exports["direct_only"]
        offset = Layout(data).file_offset(source)
        jump = bytes.fromhex("e9") + struct.pack("<i", target - source - 5)
        data[offset:offset + len(jump)] = jump
        edited = self.work / "tail-jump-dvrt.exe"
        edited.write_bytes(data)
        result = subprocess.run([FORGE, "lift", edited, "--rva", hex(source), "--diagnostics-format", "json",
                                 "--output", self.work / "dvrt.ll"], capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 1)
        error = json.loads(result.stderr)
        where = error["context"]
        self.assertEqual((error["code"], where["instruction_rva"], where["bytes"], where["branch_target"]),
                         ("LIFT_UNSUPPORTED_CONTROL_FLOW", hex(source), jump.hex(), target))
        self.assertIn("dynamically relocated", error["message"])

    def test_second_table_can_invalidate_first_guard(self):
        for exe in self.variants("two_tables"):
            self.expect(exe, 0, 0, 77)
            self.expect(exe, 0, 1, -19)
            self.expect(exe, 1, 0, -19)
        root = self.exports["two_tables"]
        second = self.layout.u32(self.headers[".jtnest"]+12) + 8
        self.rejects(root, root+20, [(self.layout.file_offset(second), struct.pack("<i", root+6-second))],
                     "bypasses proof", target=root+6)


if __name__ == "__main__":
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        sys.exit(77)
    unittest.main(argv=[sys.argv[0]])
