"""Exercise IAT proofs and Windows ABI effects through the normal lift command."""
import json
from pathlib import Path
import struct
import sys
import unittest

from cli_case import Case, FIXTURES, FORGE, READOBJ
from pe_layout import Layout


class Imports(Case):
    def setUp(self):
        super().setUp()
        self.original = (FIXTURES / "last-error.exe").read_bytes()
        self.layout = Layout(self.original)
        self.output = self.dir / "lifted.ll"
        module = self.report(FIXTURES / "last-error.exe")["modules"][0]
        exports = {name: int(e["rva"], 16) for e in module["exports"] for name in e["names"]}
        self.root, self.helper = exports["last_error"], exports["last_error_set"]
        self.code = self.layout.file_offset(self.root)
        self.descriptors = self.layout.file_offset(self.layout.directory(1)[0])
        self.slots = {}
        for offset in (self.descriptors, self.descriptors + 20):
            lookup, _, _, name, iat = struct.unpack_from("<5I", self.original, offset)
            if self.original[self.layout.file_offset(name):].startswith(b"KERNEL32.dll\0"):
                self.descriptor, self.lookup, self.iat = offset, lookup, iat
                for i in range(3):
                    hint = struct.unpack_from("<Q", self.original, self.layout.file_offset(lookup) + 8*i)[0]
                    start = self.layout.file_offset(hint) + 2
                    self.slots[self.original[start:self.original.index(0, start)].decode()] = iat + 8*i

    def invoke_lift(self, data, *opts, reason=None, code=None, symbol=None, name=None, entry=None):
        image = self.dir / "guest.exe"
        image.write_bytes(data)
        args = ("--signature", "i64(i64,i64)", "--runtime") if not opts else opts
        if reason:
            self.output.write_bytes(b"previous module")
        result = self.invoke("lift", image, "--rva", hex(self.root if entry is None else entry), "--output", self.output,
                             "--diagnostics-format", "json", *args, code=int(reason is not None))
        if not reason:
            return self.output.read_text()
        self.lift_stderr = result.stderr
        diag = json.loads(result.stderr)
        self.assertIn(reason, diag["message"])
        self.assertEqual(diag["code"], code)
        self.assertEqual(self.output.read_bytes(), b"previous module")
        ctx = diag["context"]
        self.assertEqual(ctx["input"], str(image))
        if symbol:
            self.assertEqual(ctx["import_symbol"], symbol)
        if name:
            self.assertEqual(ctx["import_dll"], name)
        if "instruction_rva" in ctx:
            site = Layout(data).file_offset(int(ctx["instruction_rva"], 16))
            self.assertTrue(ctx["bytes"])
            self.assertEqual(bytes.fromhex(ctx["bytes"]), data[site:site + len(ctx["bytes"])//2])
        return ctx

    def patch(self, *instructions):
        # All test blocks end within the recorded root and use valid reachable continuations.
        data = bytearray(self.original)
        pos = self.code
        for item in instructions:
            if isinstance(item, tuple):
                prefix, target = item
                prefix = bytes.fromhex(prefix)
                next_rva = self.root + pos - self.code + len(prefix) + 4
                encoded = prefix + struct.pack("<i", target - next_rva)
            else:
                encoded = bytes.fromhex(item)
            data[pos:pos+len(encoded)] = encoded
            pos += len(encoded)
        return data

    def test_context_selection_and_calls(self):
        ir = self.invoke_lift(self.original)
        self.assertIn("define i64 @forge_lifted_with_runtime(", ir)
        self.assertNotIn("@forge_lifted_", ir.replace("@forge_lifted_with_runtime", ""))
        self.assertNotIn("@forge_lifted(", ir)
        self.assertEqual(ir.count("call i32 @forge_rt_set_last_error"), 1)
        self.assertEqual(ir.count("call i32 @forge_rt_get_last_error"), 3)
        ctx = self.invoke_lift(self.original, "--signature", "i64(i64,i64)", reason="--runtime",
                               code="LIFT_UNSUPPORTED_CONTROL_FLOW")
        raw = self.invoke("lift", FIXTURES / "last-error.exe", "--rva", hex(self.root), "--output", self.output,
                          "--diagnostics-format", "json", code=1)
        self.assertEqual(json.loads(raw.stderr)["context"]["signature"], "register-state")
        self.assertIn(b"--runtime", raw.stderr)
        self.assertEqual(ctx["opcode"], "CALL64m")
        self.assertIn("iat_slot_rva", ctx)
        for flag in ("--runtime", "--checked-memory"):
            self.invoke("lift", FIXTURES / "last-error.exe", "--rva", hex(self.root), "--output",
                        self.output, flag, code=2)
        ir = self.invoke_lift(self.patch("89c8 c3"))
        self.assertNotIn("@forge_rt_", ir)
        self.assertIn("@forge_lifted_with_runtime(", ir)

    def test_direct_iat_tail_boundaries(self):
        slot = self.slots["GetLastError"]
        unsupported = "LIFT_UNSUPPORTED_CONTROL_FLOW"
        for target in (self.root - 8, slot + 1):
            ctx = self.invoke_lift(self.patch(("ff25", target)), reason="complete validated IAT", code=unsupported)
            self.assertEqual((ctx["opcode"], ctx["iat_slot_rva"]), ("JMP64m", hex(target)))
            self.assertNotIn("branch_target", ctx)
        for raw in ("ff20", "ffe0", "ff2425 00000000"):
            ctx = self.invoke_lift(self.patch(raw), reason="unsupported control transfer", code=unsupported)
            self.assertNotIn("iat_slot_rva", ctx)
            if ctx["opcode"] == "JMP64m":
                self.assertEqual(self.parse_failure()["context"], ctx)
        ctx = self.invoke_lift(self.patch("48ff25 00000080"), reason="mapped IAT slot", code=unsupported)
        self.assertNotIn("iat_slot_rva", ctx)
        self.assertEqual(self.parse_failure()["context"], ctx)
        self.invoke_lift(self.patch(("67ff25", slot)), reason="prefix", code="LIFT_UNSUPPORTED_PREFIX")
        writable = self.patch(("48ff25", slot))
        flags = self.layout.section_header(self.root) + 36
        struct.pack_into("<I", writable, flags, self.layout.u32(flags) | 0x80000000)
        # Writable caller code is rejected when its function is admitted, before the IAT tail.
        ctx = self.invoke_lift(writable, reason="writable executable section .text", code="ENTRY_WRITABLE_CODE")
        self.assertEqual(ctx["entry_rva"], hex(self.root))

    def parse_failure(self, modified=None):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "differential"))
        from lift_diagnostics import SelectedFunction, parse_diagnostic
        sys.path.pop(0)
        directory, size = self.layout.directory(3)
        table = self.layout.file_offset(directory)
        end, = [self.layout.u32(at + 4) for at in range(table, table + size, 12)
                if self.layout.u32(at) == self.root]
        selected = SelectedFunction(self.root, end, self.code, "exe", False)
        raw = self.lift_stderr if modified is None else (json.dumps(modified) + "\n").encode()
        return parse_diagnostic(raw, self.dir / "guest.exe", selected, self.output, forge=FORGE)

    def test_direct_tail_diagnostic_evidence(self):
        for prefix, slot in (("ff25", self.root - 8), ("48ff25", self.slots["SwitchToThread"])):
            data = self.patch("90", (prefix, slot))
            ctx = self.invoke_lift(data, reason="unsupported import" if prefix == "48ff25" else "validated IAT",
                                   code="LIFT_UNSUPPORTED_CONTROL_FLOW")
            self.assertEqual(self.parse_failure()["context"], ctx)
            wrong = [dict(bytes=ctx["bytes"][:-2]), dict(iat_slot_rva=hex(slot + 1)),
                     dict(branch_target=slot), dict(import_dll="another.dll"),
                     dict(instruction_rva=hex(self.root), file_offset=self.code, bytes="90" + ctx["bytes"])]
            if prefix == "48ff25":
                wrong.append(dict(instruction_rva=hex(self.root + 2), file_offset=self.code + 2,
                                  bytes=ctx["bytes"][2:]))
            stripped = json.loads(self.lift_stderr)
            for key in ("iat_slot_rva", "import_symbol", "import_dll"):
                stripped["context"].pop(key, None)
            with self.assertRaisesRegex(ValueError, "lacks its slot"):
                self.parse_failure(stripped)
            stripped["context"]["bytes"] = ctx["bytes"][:-2]
            with self.assertRaises(ValueError):
                self.parse_failure(stripped)
            for key in ("bytes", "opcode"):
                stripped["context"].pop(key)
                with self.assertRaises(ValueError):
                    self.parse_failure(stripped)
            stripped["context"].update(instruction_rva=hex(self.root), file_offset=self.code,
                                       bytes="90" + ctx["bytes"], opcode="JMP64m")
            with self.assertRaisesRegex(ValueError, "memory JMP disagrees"):
                self.parse_failure(stripped)
            for fields in wrong:
                with self.subTest(prefix=prefix, forged=fields):
                    report = json.loads(self.lift_stderr)
                    report["context"].update(fields)
                    with self.assertRaises(ValueError):
                        self.parse_failure(report)

    def test_reachable_direct_tail_after_inline_data(self):
        slot = self.slots["SwitchToThread"]
        # The skipped MOV opcode uses the true jump prefix as part of its immediate in linear disassembly.
        data = self.patch("eb01 b8", ("48ff25", slot))
        ctx = self.invoke_lift(data, reason="unsupported import", code="LIFT_UNSUPPORTED_CONTROL_FLOW")
        self.assertEqual(ctx["instruction_rva"], hex(self.root + 3))
        self.assertEqual(self.parse_failure()["context"], ctx)

        data = self.patch("eb07", ("48ff25", slot), ("48ff25", slot))
        self.invoke_lift(data, reason="unsupported import", code="LIFT_UNSUPPORTED_CONTROL_FLOW")
        report = self.parse_failure()
        report["context"].update(instruction_rva=hex(self.root + 2), file_offset=self.code + 2,
                                 block_rva=hex(self.root), bytes=data[self.code+2:self.code+9].hex())
        with self.assertRaisesRegex(ValueError, "reachable instruction"):
            self.parse_failure(report)

    def test_direct_tail_malformed_lookup_classification(self):
        data = self.patch(("ff25", self.slots["GetLastError"]))
        struct.pack_into("<Q", data, self.layout.file_offset(self.iat), 0)
        self.invoke_lift(data, reason="disagree", code="INVALID_PE")
        record = self.parse_failure()
        record.update(stage="lifting", category="unsupported", code="LIFT_UNSUPPORTED_CONTROL_FLOW")
        with self.assertRaisesRegex(ValueError, "classification"):
            self.parse_failure(record)

    def test_import_tail_failure_order(self):
        text = self.layout.section_header(self.root)
        size = self.layout.u32(text + 8)
        thunk = self.layout.u32(text + 12) + size
        wrapper = self.layout.file_offset(self.helper)
        for relative in (False, True):
            for continuation in ("ff20", "c3", "0fa2 c3"):
                with self.subTest(relative=relative, continuation=continuation):
                    data = self.patch("4883ec28", ("e8", self.helper), continuation)
                    jump = thunk if relative else self.helper
                    prefix = bytes.fromhex("ff25" if relative else "48ff25")
                    target = self.slots["SwitchToThread"]
                    if relative:
                        struct.pack_into("<I", data, text + 8, size + 6)
                        data[wrapper:wrapper+5] = b"\xe9" + struct.pack("<i", thunk - self.helper - 5)
                    raw = prefix + struct.pack("<i", target - jump - len(prefix) - 4)
                    pos = Layout(data).file_offset(jump)
                    data[pos:pos+len(raw)] = raw
                    if continuation == "ff20":
                        ctx = self.invoke_lift(data, reason="unsupported control transfer", code="LIFT_UNSUPPORTED_CONTROL_FLOW")
                        self.assertEqual((ctx["instruction_rva"], ctx["opcode"], ctx["bytes"]),
                                         (hex(self.root + 9), "JMP64m", "ff20"))
                        self.assertTrue({"iat_slot_rva", "import_dll", "import_symbol"}.isdisjoint(ctx))
                    else:
                        ctx = self.invoke_lift(data, reason="unsupported import", code="LIFT_UNSUPPORTED_CONTROL_FLOW")
                        expected = data[wrapper:wrapper+5] if relative else raw
                        self.assertEqual((ctx["function_rva"], ctx["instruction_rva"], ctx["opcode"], ctx["bytes"],
                                          ctx["iat_slot_rva"], ctx["import_dll"], ctx["import_symbol"]),
                                         (hex(self.helper), hex(self.helper), "JMP_4" if relative else "JMP64m",
                                          expected.hex(), hex(target), "KERNEL32.dll", "SwitchToThread"))
                        self.assertEqual(ctx.get("branch_target"), thunk if relative else None)

    def test_inferred_leaf_failure_with_direct_tail_in_caller(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "differential"))
        import differential as diff
        sys.path.pop(0)
        text = self.layout.section_header(self.root)
        size = self.layout.u32(text + 8)
        leaf = self.layout.u32(text + 12) + size
        data = self.patch("4883ec28", ("e8", leaf), "4883c428", ("ff25", self.slots["GetLastError"]))
        struct.pack_into("<I", data, text + 8, size + 3)
        offset = Layout(data).file_offset(leaf)
        data[offset:offset+3] = bytes.fromhex("0fa2c3")
        pe = self.dir / "guest.exe"
        name = data.index(b"GetLastError\0")
        for service in (b"GetLastError\0", b"ExitProcess\0"):
            with self.subTest(service=service):
                data[name:name+len(service)] = service
                ctx = self.invoke_lift(data, reason="CPUID", code="LIFT_UNSUPPORTED_INSTRUCTION")
                entry = diff.analyze(FORGE, pe, "last_error", self.dir)
                parsed = diff.parse_lift_failure(self.lift_stderr, pe, entry, self.dir / "generated/lifted.ll", FORGE)
                self.assertEqual(parsed["context"], ctx)
                self.assertEqual((ctx["function_rva"], ctx["caller_rva"], ctx["call_site_rva"], ctx["opcode"]),
                                 (hex(leaf), hex(self.root), hex(self.root + 4), "CPUID"))

    def test_direct_import_thunk_proofs(self):
        # The section contains file padding after its final recorded function. Expose
        # 16 bytes before an ordinary six-byte linker thunk for independent leaf tests.
        text = self.layout.section_header(self.root)
        end = self.layout.u32(text + 12) + self.layout.u32(text + 8)
        thunk = end + 16
        slot = self.slots["GetLastError"]

        def image(*calls):
            data = self.patch("48 83 ec 28", *(("e8", callee) for callee in calls), "48 83 c4 28 c3")
            struct.pack_into("<I", data, text + 8, self.layout.u32(text + 8) + 22)
            offset = Layout(data).file_offset(thunk)
            data[offset:offset + 6] = b"\xff\x25" + struct.pack("<i", slot - thunk - 6)
            return data

        ir = self.invoke_lift(image(thunk, thunk))
        self.assertEqual(ir.count("call i32 @forge_rt_get_last_error"), 2)

        # An existing record ends immediately before the unused bytes. Extending
        # it one byte into the thunk forbids inference even when that body is uncalled.
        data = image(thunk)
        table, size = self.layout.directory(3)
        final_end = self.layout.file_offset(table + size - 12) + 4
        self.assertEqual(self.layout.u32(final_end), end)
        struct.pack_into("<I", data, final_end, thunk + 1)
        self.invoke_lift(data, reason="recorded", code="LIFT_UNSUPPORTED_CONTROL_FLOW")

        # MOV EAX, imm32 starts outside the thunk but consumes four thunk bytes.
        for calls in ((thunk - 1, thunk), (thunk, thunk - 1)):
            data = image(*calls)
            data[Layout(data).file_offset(thunk - 1)] = 0xb8
            self.invoke_lift(data, reason="overlaps a proven import thunk",
                             code="LIFT_UNSUPPORTED_CONTROL_FLOW")

        # Writable caller code is rejected when its function is admitted, before the thunk proof.
        data = image(thunk)
        struct.pack_into("<I", data, text + 36, self.layout.u32(text + 36) | 0x80000000)
        self.invoke_lift(data, reason="writable executable section .text", code="ENTRY_WRITABLE_CODE")

    def test_legacy_comparison_requires_managed_entry(self):
        slot = self.slots["GetLastError"]
        data = self.patch(("ff15", slot), "c3")
        name = self.layout.file_offset(self.layout.u32(self.descriptor + 12))
        hint = self.layout.u32(self.layout.file_offset(self.lookup) + slot - self.iat)
        start = self.layout.file_offset(hint) + 2
        data[name:name+11] = b"msvcrt.dll\0"
        for symbol, reason in (("_stricmp", "managed process artifact"), ("_stricmX", "unsupported import")):
            with self.subTest(symbol=symbol):
                data[start:start+9] = symbol.encode() + b"\0"
                ctx = self.invoke_lift(data, "--signature", "i64(i64,i64)", "--checked-memory",
                                       reason=reason, code="LIFT_UNSUPPORTED_CONTROL_FLOW",
                                       symbol=symbol, name="msvcrt.dll")
                self.assertEqual((ctx["instruction_rva"], ctx["iat_slot_rva"]), (hex(self.root), hex(slot)))

    def test_process_services_require_managed_entry(self):
        slot = self.slots["GetLastError"]
        hint = self.layout.u32(self.layout.file_offset(self.lookup) + slot - self.iat)
        start = self.layout.file_offset(hint) + 2
        for name in ("GetStdHandle", "WriteFile", "ExitProcess"):
            with self.subTest(name=name):
                data = self.patch(("ff15", slot), "c3")
                replacement = name.encode() + b"\0"
                data[start:start+len(replacement)] = replacement
                ctx = self.invoke_lift(data, "--signature", "i64(i64,i64)", "--checked-memory",
                                       reason="managed process artifact", code="LIFT_UNSUPPORTED_CONTROL_FLOW",
                                       symbol=name, name="KERNEL32.dll")
                self.assertEqual(int(ctx["iat_slot_rva"], 16), slot)
                self.assertEqual(int(ctx["instruction_rva"], 16), self.root)

    def test_partial_executable_recovery_keeps_calls_before_bad_import(self):
        data = self.patch(("e8", self.helper), ("ff15", self.slots["GetLastError"]),
                          ("ff15", self.slots["SwitchToThread"]), "c3")
        struct.pack_into("<I", data, self.layout.opt + 16, self.root)
        source = self.dir / "partial.exe"
        source.write_bytes(data)
        result = self.invoke("lift", source, "--executable", "--output", self.dir / "program",
                             "--diagnostics-format", "json", code=1)
        ctx = json.loads(result.stderr)["context"]
        self.assertFalse(ctx["recovery_complete"])
        self.assertEqual(ctx["import_symbol"], "SwitchToThread")
        self.assertIn({"dll": "kernel32.dll", "name": "GetLastError"}, ctx["imports"])
        self.assertIn({"caller_rva": hex(self.root), "instruction_rva": hex(self.root),
                       "target_rva": hex(self.helper)}, ctx["unresolved_calls"])

    def test_executable_rejects_unproved_import_register(self):
        get = self.slots["GetLastError"]
        load = ("4c8b25", get)  # mov r12, [rip + GetLastError slot]
        other = ("4c8b25", self.slots["SetLastError"])
        # Each conditional edge tests the preceding service result. In the last
        # case only the backedge carries the modified low byte back into CALL.
        cases = (
            ("bypass", "41ffd4", "7407", load, "41ffd4 c3"),
            ("partial write", "41ffd4", load, "7403 41fec4 41ffd4 c3"),
            ("different slots", "41ffd4", load, "7407", other, "41ffd4 c3"),
            ("backedge clobber", "41ffd4", load, "41ffd4 41fec4 85c0 75f6 c3"),
            # LAHF defines AH. A completed Windows call clobbers volatile R10.
            ("implicit AH write", "ffd0", ("488b05", get), "9f ffd0 c3"),
            ("volatile across call", "41ffd2", ("4c8b15", get), ("ff15", get), "41ffd2 c3"),
        )
        for label, call, *body in cases:
            with self.subTest(label=label):
                data = self.patch(("ff15", get), "85c0", *body)
                struct.pack_into("<I", data, self.layout.opt + 16, self.root)
                source = self.dir / "unproved.exe"
                source.write_bytes(data)
                self.output.write_bytes(b"previous output")
                result = self.invoke("lift", source, "--executable", "--output", self.output,
                                     "--diagnostics-format", "json", code=1)
                diagnostic = json.loads(result.stderr)
                self.assertEqual(diagnostic["code"], "LIFT_UNSUPPORTED_CONTROL_FLOW", diagnostic)
                where = diagnostic["context"]
                site = data.index(bytes.fromhex(call), self.code)
                self.assertEqual((where["instruction_rva"], where["bytes"], where["opcode"]),
                                 (hex(self.root + site - self.code), call, "CALL64r"))
                self.assertFalse(where["recovery_complete"])
                self.assertEqual(self.output.read_bytes(), b"previous output")

    def test_checked_reservation_covers_pe_headers(self):
        # The fixed guest stack occupies only the first page, before the first section.
        self.assertGreaterEqual(min(start for size, start, _, _ in self.layout.sections if size), 0x1000)
        stackful = bytearray(self.original)
        stackless = self.patch("89c8 c3")
        for data in (stackful, stackless):
            struct.pack_into("<Q", data, self.layout.opt + 24, 0x70000000)

        checked = ("--signature", "i64(i64,i64)", "--checked-memory")
        size = self.layout.u32(self.layout.opt + 56)
        reason = ("PE image overlaps the guest stack [0x70000000, 0x70001000) "
                  f"at selected image base 0x70000000 with SizeOfImage {size:#x}")
        context = self.invoke_lift(stackful, *checked, reason=reason, code="LIFT_IMAGE_MEMORY")
        self.assertEqual(int(context["entry_rva"], 16), self.root)
        self.assertIn("instruction_rva", context)
        self.assertTrue(context["bytes"])
        self.assertIn("@forge_lifted_with_runtime(", self.invoke_lift(stackful))
        self.assertIn("call i32 @forge_rt_enter(", self.invoke_lift(stackless, *checked))

    def test_bound_and_fallback(self):
        data = self.patch(("ff15", self.slots["GetLastError"]), "c3")
        desc = self.descriptor
        fallback = bytearray(data)
        struct.pack_into("<I", fallback, desc, 0)
        self.assertIn("@forge_rt_get_last_error", self.invoke_lift(fallback))
        struct.pack_into("<I", data, desc+4, 0xffffffff)
        for i in range(3):
            struct.pack_into("<Q", data, self.layout.file_offset(self.iat)+8*i, 0x7ffaa0001000+i*32)
        self.assertIn("@forge_rt_get_last_error", self.invoke_lift(data))
        missing = bytearray(data)
        struct.pack_into("<I", missing, desc, 0)
        self.invoke_lift(missing, reason="no independent", code="LIFT_UNSUPPORTED_CONTROL_FLOW", name="KERNEL32.dll")
        report = self.report(self.dir / "guest.exe")["modules"][0]
        kernel = next(d for d in report["imports"] if d["normalized_name"] == "kernel32.dll")
        self.assertEqual(kernel["symbols"], [{"unresolved": True}]*3)
        missing[self.code+1] = 0x25  # The same disp32 now belongs to a direct tail.
        ctx = self.invoke_lift(missing, reason="no independent", code="LIFT_UNSUPPORTED_CONTROL_FLOW")
        parsed = self.parse_failure()
        self.assertEqual(parsed["context"]["import_dll"], "KERNEL32.dll")
        self.assertNotIn("import_symbol", parsed["context"])
        struct.pack_into("<Q", data, self.layout.file_offset(self.lookup), 0x7ffaa0001111)
        self.invoke_lift(data, reason="hint/name RVA", code="INVALID_PE")

    def test_malformed_metadata(self):
        pristine = self.patch(("ff15", self.slots["GetLastError"]), "c3")
        last = max((start + size - 4 for size, start, _, _ in self.layout.sections))
        second = self.descriptors + (20 if self.descriptor == self.descriptors else 0)
        fields = [(self.descriptor + 16, "I", 0xfffffff8, "outside sections"),
                  (self.descriptor, "I", last, "virtual section"),
                  (self.descriptor + 16, "I", last, "virtual section"),
                  (self.layout.file_offset(self.iat), "Q", 0, "disagree"),
                  (self.layout.file_offset(self.iat), "Q", self.layout.u32(self.layout.file_offset(self.lookup)+8), "disagree")]
        for offset, fmt, value, reason in fields:
            with self.subTest(offset=offset, value=value):
                data = bytearray(pristine)
                struct.pack_into("<" + fmt, data, offset, value)
                self.invoke_lift(data, reason=reason, code="INVALID_PE")
        # A second descriptor can duplicate both valid tables. Ownership still conflicts.
        data = bytearray(pristine)
        data[second:second+20] = data[self.descriptor:self.descriptor+20]
        self.invoke_lift(data, reason="overlapping IAT", code="INVALID_PE")

    def test_loader_field_owns_iat_bytes(self):
        data = self.patch(("ff15", self.slots["GetLastError"]), "c3")
        # Append a TLS directory inside the existing raw padding of the relocation section.
        reloc, size = self.layout.directory(5)
        header = self.layout.section_header(reloc)
        struct.pack_into("<I", data, header + 8, size + 40)
        struct.pack_into("<II", data, self.layout.directories + 9*8, reloc + size, 40)
        base = struct.unpack_from("<Q", data, self.layout.opt + 24)[0]
        struct.pack_into("<Q", data, self.layout.file_offset(reloc) + size + 16,
                         base + self.slots["GetLastError"] + 4)
        ctx = self.invoke_lift(data, reason="another loader-written field", code="INVALID_PE")
        self.assertEqual(ctx["import_ownership_reason"], "overlapping_loader_field")
        # Pass the real CLI diagnostic through the differential runner and test a forged slot.
        parsed = self.parse_failure()
        self.assertEqual(parsed["context"], ctx)
        parsed["context"]["iat_slot_rva"] = hex(self.slots["GetLastError"] + 1)
        with self.assertRaisesRegex(ValueError, "IAT slot disagrees"):
            self.parse_failure(parsed)

        jump = self.patch(("48ff25", self.slots["GetLastError"]))
        data[self.code:self.code+7] = jump[self.code:self.code+7]
        ctx = self.invoke_lift(data, reason="another loader-written field", code="INVALID_PE")
        parsed = self.parse_failure()
        self.assertEqual(parsed["context"], ctx)
        parsed["context"]["import_descriptor_rva"] = hex(self.root)
        with self.assertRaisesRegex(ValueError, "ownership"):
            self.parse_failure(parsed)

        other = self.descriptors + (20 if self.descriptor == self.descriptors else 0)
        owner = self.layout.directory(1)[0] + other - self.descriptors
        struct.pack_into("<Q", data, self.layout.file_offset(reloc) + size + 16, base + owner + 16)
        ctx = self.invoke_lift(data, reason="ownership depends on loader-written", code="LIFT_UNSUPPORTED_CONTROL_FLOW")
        self.assertEqual((ctx["import_descriptor_rva"], ctx["import_ownership_reason"]),
                         (hex(owner), "loader_written_ownership"))

    def test_other_descriptor_ownership(self):
        slot = self.slots["GetLastError"]
        directory = self.layout.directory(1)[0]
        other = self.descriptors + (20 if self.descriptors == self.descriptor else 0)
        owner = directory + other - self.descriptors
        lookup = self.layout.u32(other)
        iat = self.layout.u32(other + 16)
        # Physics.DLL supplies one symbol. Its zero terminators bound its writes.
        for field, descriptor in ((owner + 16, owner), (owner, owner), (lookup + 8, owner),
                                  (iat + 8, owner), (directory + 40, directory + 40)):
            data = self.patch(("ff15", slot), "c3")
            reloc = self.layout.file_offset(self.layout.directory(5)[0])
            struct.pack_into("<I", data, self.layout.directories + 5*8+4, 12)
            struct.pack_into("<IIHH", data, reloc, field & ~4095, 12, 0x3000 | (field & 4095), 0)
            for entry, site, requested in ((self.root, self.root, slot),
                                            (self.helper, self.helper + 4, self.slots["SetLastError"])):
                with self.subTest(field=field, entry=entry):
                    ctx = self.invoke_lift(data, entry=entry, reason="ownership depends on relocated bytes",
                                           code="LIFT_UNSUPPORTED_CONTROL_FLOW")
                    self.assertEqual((ctx["import_descriptor_rva"], ctx["import_ownership_reason"],
                                      ctx["iat_slot_rva"], ctx["instruction_rva"]),
                                     (hex(descriptor), "relocated_ownership", hex(requested), hex(site)))

        # An unrelated symbol's name can be relocated without moving its descriptor's IAT.
        hint = self.layout.u32(self.layout.file_offset(lookup))
        data = self.patch(("ff15", slot), "c3")
        reloc = self.layout.file_offset(self.layout.directory(5)[0])
        struct.pack_into("<I", data, self.layout.directories + 5*8+4, 12)
        struct.pack_into("<IIHH", data, reloc, hint & ~4095, 12, 0x3000 | (hint & 4095), 0)
        self.assertIn("@forge_rt_get_last_error", self.invoke_lift(data))

    def test_import_identities_and_indirections(self):
        slot = self.slots["GetLastError"]
        data = self.patch(("ff15", slot), "c3")
        symbol_index = (slot-self.iat)//8
        ordinal = bytearray(data)
        for table in (self.lookup, self.iat):
            struct.pack_into("<Q", ordinal, self.layout.file_offset(table) + 8*symbol_index, (1 << 63) | 17)
        self.invoke_lift(ordinal, reason="unsupported import", code="LIFT_UNSUPPORTED_CONTROL_FLOW", symbol="#17")
        wrong = bytearray(data)
        name = self.layout.file_offset(self.layout.u32(self.descriptor + 12))
        wrong[name:name+8] = b"OTHERDLL"
        self.invoke_lift(wrong, reason="unsupported import", code="LIFT_UNSUPPORTED_CONTROL_FLOW", symbol="GetLastError")
        for target in (self.root, slot + 1):
            self.invoke_lift(self.patch(("ff15", target), "c3"), reason="complete validated IAT", code="LIFT_UNSUPPORTED_CONTROL_FLOW")
        self.invoke_lift(self.patch(("ff15", self.slots["SwitchToThread"]), "c3"), reason="unsupported import",
                         code="LIFT_UNSUPPORTED_CONTROL_FLOW", symbol="SwitchToThread")
        self.invoke_lift(self.patch("ff11 c3"), reason="unproven bounded table-call loop", code="LIFT_UNSUPPORTED_CONTROL_FLOW")
        # Function-wrapper mode has no process loader to provide a stable imported function address.
        self.invoke_lift(self.patch(("488b05", slot), "ffd0 c3"), reason="expected a same-block", code="LIFT_UNSUPPORTED_CONTROL_FLOW")
        self.invoke_lift(self.patch(("488b05", slot), "c3"), reason="loader-written", code="LIFT_IMAGE_MEMORY")
        store = self.patch(("48890d", slot), "89c8 c3")
        # Writable section permissions alone cannot authorize writing an IAT entry.
        flags = self.layout.section_header(slot) + 36
        struct.pack_into("<I", store, flags, self.layout.u32(flags) | 0x80000000)
        self.invoke_lift(store, reason="loader-written", code="LIFT_IMAGE_MEMORY")
        delayed = FIXTURES / "last-error-delay.exe"
        meta = self.report(delayed)["modules"][0]
        self.root = int(next(e["rva"] for e in meta["exports"] if "last_error" in e["names"]), 16)
        self.layout = Layout(delayed.read_bytes())
        self.invoke_lift(delayed.read_bytes(), reason="delay import", code="LIFT_UNSUPPORTED_CONTROL_FLOW")

    def test_relocated_identity(self):
        target = self.slots["GetLastError"]
        original = self.patch(("ff15", target), "c3")
        entry = self.lookup + target - self.iat
        hint = self.layout.u32(self.layout.file_offset(entry))
        for field in (entry, hint, self.layout.u32(self.descriptor + 12)):
            with self.subTest(field=field):
                data = self.patch(("48ff25", target)) if field == hint else bytearray(original)
                reloc = self.layout.file_offset(self.layout.directory(5)[0])
                struct.pack_into("<I", data, self.layout.directories + 5*8+4, 12)
                struct.pack_into("<IIHH", data, reloc, field & ~4095, 12, 0xa000 | (field & 4095), 0)
                self.invoke_lift(data, reason="import identity overlaps", code="LIFT_UNSUPPORTED_CONTROL_FLOW",
                                 name="KERNEL32.dll", symbol="GetLastError")

    def test_call_overwrites_partial_spill(self):
        # The spill helper's caller resumes at ADD RSP,40. Its byte is selected only
        # while the saved pointer survives the imported call.
        epilogue = bytes.fromhex("4883c428 c3")
        cont = self.original.index(epilogue, self.code)
        self.assertEqual(self.original[cont-5], 0xe8)
        backing = f"@image_{self.root + cont - self.code:x} ="
        self.assertIn(backing, self.invoke_lift(self.original))
        data = bytearray(self.original)
        for encoding in ("4c89442420", "4c8b442420"):
            # Move the store and reload from RSP+32 to RSP-4. Four bytes now
            # overlap the eight-byte return slot installed by the service CALL.
            op = bytes.fromhex(encoding)
            self.assertEqual(data.count(op), 1)
            data[data.index(op) + len(op) - 1] = 0xfc
        self.assertNotIn(backing, self.invoke_lift(data))

    def test_external_effects(self):
        get, put = (("ff15", self.slots[name]) for name in ("GetLastError", "SetLastError"))
        for seq, why, code in [
            ((get, put, "89c8 c3"), "RCX", "LIFT_UNDEFINED_REGISTER"),
            (("b801000000", put, "c3"), "undefined RAX", "LIFT_UNDEFINED_REGISTER"),
            (("b801000000", ("e8", self.helper), "c3"), "undefined RAX", "LIFT_UNDEFINED_REGISTER"),
            ((get, "4889d0 c3"), "RDX", "LIFT_UNDEFINED_REGISTER"),
            (("39d1", get, "0f92c0 c3"), "undefined condition flags", "LIFT_UNDEFINED_FLAG"),
            # One branch carries defined RAX, the other calls a void service.
            (("b801000000 39d1 7406", put, "c3"), "undefined RAX", "LIFT_UNDEFINED_REGISTER")]:
            with self.subTest(seq=seq):
                self.invoke_lift(self.patch(*seq), reason=why, code=code)
        self.assertIn("@forge_rt_get_last_error", self.invoke_lift(self.patch(get, "c3")))
        # A preserved definition and a getter definition meet at RET with all RAX bits available.
        self.invoke_lift(self.patch("b805000000 39d1 7406", get, "c3"))
        # Save an opaque incoming RBX, retain a guest input in it across the service, then restore it.
        self.invoke_lift(self.patch("53 4889cb 4883ec20", get, "4889d8 4883c420 5b c3"))


class SavedImports(Case):
    def test_saved_import_refusals(self):
        import saved_import

        self.output = self.dir / "program"

        # The saved import and its direct-register controls must reach the
        # indicated stage at the exported CALL. An earlier refusal gives no credit.
        proof = "saved import: "
        late = "saved import lost on an incoming path: "
        rejected = {
            "direct exhausted": "unsupported register call",
            "direct split different": "every incoming path",
            "direct split resumed different": "every incoming path",
            "direct bad_slot": "no complete validated IAT slot",
            "saved bad_slot": "no complete validated IAT slot",
            "direct missing_binding": "unsupported import msvcrt.dll!_stricmX",
            "saved missing_binding": "unsupported import msvcrt.dll!_stricmX",
            "missing_binding unresolved": proof + "unresolved or guest call",
            "missing_init": proof + "missing initialization",
            "split bypass": late + "unknown returning service effects",
            "split different": late + "conflicting IAT slots",
            "split resumed different": late + "conflicting IAT slots",
            "split resumed frame_mismatch": late + "unproved stack coordinate",
            "table different": proof + "conflicting IAT slots",
            "producer_alias": proof + "source register clobbered",
            "narrow": proof + "partial or overlapping write",
            "narrow_reload": proof + "partial reload",
            "partial": proof + "partial or overlapping write",
            "overlap": proof + "partial or overlapping write",
            "implicit_store": proof + "unknown memory write",
            "locked_store": proof + "unknown memory write",
            "shifted": proof + "unproved stack coordinate",
            "pivot": proof + "unproved stack coordinate",
            "inherited": proof + "unproved stack coordinate",
            "alias": proof + "unknown write alias",
            "guest": proof + "unresolved or guest call",
            "across": proof + "unknown returning service effects",
            "output": proof + "service may write through an output argument",
            "outgoing": proof + "saved import overlaps outgoing stack arguments",
            "across shadow": proof + "saved import overlaps home area",
            "across return_slot": proof + "saved import overlaps return-address push",
            "qualified shadow": proof + "saved import overlaps home area",
            "qualified return_slot": proof + "saved import overlaps return-address push",
            "exhausted": proof + "state budget exhausted",
        }
        for mode, reason in rejected.items():
            with self.subTest(mode=mode):
                pe = saved_import.assemble(self.dir, READOBJ, mode)
                if "missing_binding" in mode:
                    saved_import.missing(pe)
                module = self.report(pe)["modules"][0]
                site, = [int(e["rva"], 16) for e in module["exports"] if "site" in e["names"]]
                layout = Layout(pe.read_bytes())
                self.assertTrue(layout.data.startswith(bytes.fromhex("ff d0"), layout.file_offset(site)))

                self.output.write_bytes(b"previous output")
                result = self.invoke("lift", pe, "--executable", "--output", self.output,
                                     "--diagnostics-format", "json", code=1)
                self.assertEqual(self.output.read_bytes(), b"previous output")
                self.assertEqual(result.stdout, b"")
                diagnostic = json.loads(result.stderr)
                self.assertEqual(diagnostic["code"], "LIFT_UNSUPPORTED_CONTROL_FLOW", diagnostic)
                ctx = diagnostic["context"]
                self.assertTrue(ctx["entry_recovered"])
                self.assertFalse(ctx["recovery_complete"])
                self.assertEqual((ctx["instruction_rva"], ctx["opcode"], ctx["bytes"]),
                                 (hex(site), "CALL64r", "ffd0"))
                self.assertIn(reason, diagnostic["message"])
                if "bad_slot" in mode:
                    slot = layout.imported_slots()["kernel32.dll", "GetLastError"]
                    self.assertEqual(ctx["iat_slot_rva"], hex(slot + 1))
                elif mode.endswith("missing_binding"):
                    slot = layout.imported_slots()["msvcrt.dll", "_stricmX"]
                    self.assertEqual((ctx["iat_slot_rva"], ctx["import_dll"], ctx["import_symbol"]),
                                     (hex(slot), "msvcrt.dll", "_stricmX"))
                elif reason.startswith(late) or "every incoming path" in reason:
                    # The diagnostic names the provisional slot that lost its proof.
                    slot = layout.imported_slots()["kernel32.dll", "GetLastError"]
                    self.assertEqual(ctx["iat_slot_rva"], hex(slot))
                else:
                    self.assertNotIn("iat_slot_rva", ctx)


if __name__ == "__main__":
    unittest.main(argv=[__file__], verbosity=2)
