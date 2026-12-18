"""PE-entry recovery and static IR checks. Never execute the generated guest."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from pe_layout import Layout


SOURCE = (Path(__file__).parents[1] / "fixtures/executable-local-call.s").read_text()
LABELS = ("entry", "accessor", "cell", "load_cell", "invoke", "resume", "nested")
# Forming the cell's address anywhere in the image keeps its call on the prefix proof.
REFERENCE = """
.text
.globl reference
reference:
    leaq cell(%rip), %r11
    retq
"""
NOTE = "; the image scan refused a guarded initial target: "
BASES = ("prefix-proof ", "guarded-initial-target ")
READ, WRITE, EXECUTE, DISCARDABLE = 0x40000000, 0x80000000, 0x20000000, 0x02000000


class LocalCall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.folder = Path(work.name)
        (cls.folder / "crt.def").write_text(
            "LIBRARY msvcrt.dll\nEXPORTS\n__iob_func\natoi\nstrlen\n_stricmp\n_onexit\nexit\nUnknown\nstrchr\n")
        (cls.folder / "kernel.def").write_text("LIBRARY KERNEL32.dll\nEXPORTS\nGetLastError\n")
        for lib in ("crt", "kernel"):
            subprocess.run([DLLTOOL, "-m", "i386:x86-64", "-d", lib + ".def", "-l", lib + ".lib"],
                           cwd=cls.folder, check=True, timeout=30)

    def image(self, *, prior="", between="", later="", outer=None, extra="", edits=(), exports=(),
              guarded=False, base=None):
        code = SOURCE.replace("# prior", prior).replace("# between", between).replace("# later", later)
        for marker in ("# prior", "# between", "# later"):
            self.assertEqual(SOURCE.count(marker), 1)
        for before, after in edits:
            self.assertEqual(code.count(before), 1)
            code = code.replace(before, after)
        if outer is not None:
            code += f"""
.text
.globl root
.seh_proc root
root:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    {outer}
    callq entry
    addq $40, %rsp
    retq
.seh_endproc
"""
        if not guarded:
            extra += REFERENCE
            exports = (*exports, "reference")
        (self.folder / "case.s").write_text(code + extra + "\n")
        subprocess.run([MC, "-triple=x86_64-pc-windows-msvc", "-filetype=obj", "case.s", "-o", "case.obj"],
                       cwd=self.folder, check=True, timeout=30)
        entry = "root" if outer is not None else "entry"
        subprocess.run([LINK, "/threads:1", "/nodefaultlib", "/timestamp:0", f"/entry:{entry}",
                        "/subsystem:console", "/out:case.exe", "case.obj", "crt.lib", "kernel.lib",
                        *(() if base is None else (f"/base:{base:#x}",)),
                        *("/export:" + label for label in (*LABELS, *exports))],
                       cwd=self.folder, check=True, timeout=30)
        return bytearray((self.folder / "case.exe").read_bytes())

    def probe(self, data, mode="inspect", reason=None, code="LIFT_UNSUPPORTED_CONTROL_FLOW"):
        pe = self.folder / "input.exe"
        pe.write_bytes(data)
        result = subprocess.run([CONTRACT, mode, pe], cwd=self.folder, text=True,
                                capture_output=True, timeout=30)
        self.assertEqual(result.returncode, int(reason is not None), result.stderr + result.stdout)
        rows = result.stdout.splitlines()
        labels = {name: int(value) for name, value in
                  (row.split()[1:] for row in rows if row.startswith("label "))}
        self.refusal = result.stderr
        if reason is not None:
            self.assertTrue(result.stderr.startswith(code + " "), result.stderr)
            self.assertIn(reason, result.stderr)
            # A refused proof says what kept the referenced cell from a guarded admission.
            if "reference" in labels and any(text in result.stderr for text in (
                    "cannot prove writable pointer cell", "unproved callback origin")):
                self.assertIn(NOTE, result.stderr)
            self.assertNotIn("register ", result.stdout, "provisional local target leaked into partial group")
            if labels:
                self.assertIn(f"failure {labels['invoke']} ", result.stdout)
        else:
            self.assertEqual(result.stderr, "")
        return labels, rows

    def recovered(self, data, mode="inspect", returns=True, guarded=False):
        labels, rows = self.probe(data, mode)
        self.assertEqual([row for row in rows if row.startswith("register ")], [
            "register " + " ".join(str(labels[name]) for name in
                                   ("entry", "invoke", "load_cell", "accessor", "resume"))])
        # Every admitted site names its cell and exactly one basis.
        basis = "guarded-initial-target" if guarded else "prefix-proof"
        self.assertEqual([row for row in rows if row.startswith(BASES)],
                         [f"{basis} {labels['invoke']} {labels['cell']}"])
        self.assertIn(f"body {labels['accessor']} {int(returns)}", rows)
        self.assertIn(f"body {labels['entry']} {int(returns)}", rows)
        self.assertFalse(any(row.startswith(f"binding {labels['invoke']} ") for row in rows))
        return labels, rows

    def import_thunk(self, data, rows, name):
        layout = Layout(data)
        slot = layout.imported_slots()["msvcrt.dll", name]
        record, = (row for row in rows if row.startswith("import ") and row.split()[2] == name)
        _, site, _, actual, thunk = record.split()
        self.assertEqual(int(actual), slot)
        offset = layout.file_offset(int(thunk))
        self.assertEqual(data[offset:offset + 2], b"\xff\x25")
        disp, = struct.unpack_from("<i", data, offset + 2)
        self.assertEqual(int(thunk) + 6 + disp, slot)
        return int(site)

    def test_recovery_and_checked_transfer(self):
        data = self.image()
        names, rows = self.recovered(data, "verify")
        self.assertIn("verified", rows)
        self.assertEqual(names["load_cell"] + 7, names["invoke"])
        self.assertEqual(names["invoke"] + 2, names["resume"])
        layout = Layout(data)
        base, = struct.unpack_from("<Q", data, layout.opt + 24)
        field, = struct.unpack_from("<Q", data, layout.file_offset(names["cell"]))
        self.assertEqual(field, base + names["accessor"])
        self.assertEqual(list(layout.dir64_fields()), [names["cell"]])
        self.assertEqual(sum(row.startswith("import ") for row in rows), 1)
        self.assertEqual(self.import_thunk(data, rows, "__iob_func"), names["nested"])
        self.probe(data, "function", "unsupported register call")
        # The production parse policy omits exports. Verify the same records without them.
        _, raw = self.probe(data, "raw")
        self.assertEqual(raw, [row for row in rows if not row.startswith("label ") and row != "verified"])

    def test_guarded_target_recovery_and_checked_transfer(self):
        data = self.image(guarded=True)
        names, rows = self.recovered(data, "verify", guarded=True)
        self.assertIn("verified", rows)
        self.assertEqual(list(Layout(data).dir64_fields()), [names["cell"]])
        _, raw = self.probe(data, "raw")
        self.assertEqual(raw, [row for row in rows if not row.startswith("label ") and row != "verified"])
        self.probe(data, "function", "unsupported register call")
        # Only the recorded basis separates this from the proved admission of the same call.
        _, proved = self.recovered(self.image(), "verify")
        def transfers(rows):
            return [row for row in rows if row.startswith(("body ", "register "))]
        self.assertEqual(transfers(rows), transfers(proved))

    def test_guarded_target_ignores_the_prefix(self):
        opaque = """.text
.seh_proc opaque
opaque:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    {body}
    addq $40, %rsp
    retq
.seh_endproc
"""
        register = "leaq entry(%rip), %rcx\ncallq _onexit"
        for name, mode, reason, fixture in [
            # The shape of the application call: an unsummarized guest body runs first.
            ("guest call", "inspect", "unproved returning call effects", dict(prior="callq accessor")),
            ("guest call", "verify", "unproved returning call effects",
             dict(prior="callq opaque", extra=opaque.format(body="xorl %eax, %eax"))),
            ("import", "inspect", "unproved returning call effects",
             dict(prior="leaq number(%rip), %rcx\ncallq strlen", extra='number: .asciz "0"')),
            ("computed store", "inspect", "unknown store destination", dict(prior="movb $1, (%rdx)")),
            ("computed store", "verify", "unknown store destination",
             dict(prior="leaq other(%rip), %rdx\nmovb $1, (%rdx)")),
            ("exchange", "inspect", "unknown write extent", dict(prior="xchgq %rax, (%rdx)")),
            ("string store", "inspect", "unknown write extent", dict(prior="rep stosq")),
            ("system call", "inspect", "unknown write extent", dict(prior="syscall")),
            ("positions", "verify", "position budget", dict(prior=".rept 300\nnop\n.endr")),
            ("edges", "verify", "edge budget", dict(prior=".rept 300\njne 1f\n1:\n.endr")),
            ("frame store", "inspect", "outside proven stack interval", dict(prior="movq %rax, 4096(%rsp)")),
            ("origin", "inspect", "unproved callback origin", dict(later=register)),
            ("origin", "inspect", "unproved returning call effects",
             dict(prior="callq opaque", extra=opaque.format(body=register))),
            ("late edges", "verify", "unproved returning call effects",
             dict(prior="again:", later="\n".join(["jne again"] * 9))),
        ]:
            with self.subTest(name=name, mode=mode):
                _, rows = self.recovered(self.image(guarded=True, **fixture), mode, guarded=True)
                self.assertEqual("verified" in rows, mode == "verify")
                self.probe(self.image(**fixture), reason=reason)

        # A loader callback runs before the entry and has no prefix to prove.
        tls = dict(extra=".quad 0, 0, 0, callbacks, 0\ncallbacks: .quad accessor, 0")
        for guarded in (True, False):
            data = self.image(guarded=guarded, **tls)
            layout = Layout(data)
            struct.pack_into("<II", data, layout.directories + 9 * 8, min(layout.dir64_fields()) + 16, 40)
            if guarded:
                self.recovered(data, guarded=True)
            else:
                self.probe(data, reason="pre-entry TLS callback effects")

    def test_guarded_target_keeps_ownership_validation_and_the_producer(self):
        def via(slot):
            return self.image(guarded=True, edits=[("movq cell(%rip)", f"movq {slot}(%rip)")])

        labels, rows = self.probe(via("__imp___iob_func"))
        self.assertIn(f"binding {labels['invoke']} __iob_func", rows)
        self.assertFalse(any(row.startswith(("register ", *BASES)) for row in rows))
        self.probe(via("__imp_Unknown"), reason="msvcrt.dll!Unknown")

        original = self.image(guarded=True)
        names, _ = self.recovered(original, guarded=True)
        layout = Layout(original)
        cell = names["cell"]
        fixup = layout.dir64_fields()[cell]
        section = layout.section_header(cell)
        base, = struct.unpack_from("<Q", original, layout.opt + 24)
        for offset, fmt, value, reason in [
            (fixup, "H", 0, "exact DIR64"),
            (section + 16, "I", 15, "invalid private"),
            (section + 36, "I", layout.u32(section + 36) | 0x10000000, "invalid private"),
            (layout.file_offset(cell), "Q", 0, "outside the image"),
            (layout.file_offset(cell), "Q", base + names["accessor"] + 1, "stable recorded guest entry"),
        ]:
            with self.subTest(reason=reason, value=value):
                data = original.copy()
                struct.pack_into("<" + fmt, data, offset, value)
                self.probe(data, reason=reason)
                self.assertNotIn(NOTE, self.refusal)

        data = self.image(guarded=True, extra=".quad 0, 0, 0, 0, 0")
        layout = Layout(data)
        tls = cell + 16
        struct.pack_into("<II", data, layout.directories + 9 * 8, tls, 40)
        struct.pack_into("<Q", data, layout.file_offset(tls) + 16, base + cell + 4)
        self.probe(data, reason="loader write overlaps writable pointer cell")

        # The settled graph must still show the one adjacent load on every edge.
        for change, reason in [
            (dict(prior="jne invoke"), "unsupported register call"),
            (dict(between="movl %eax, %eax"), "unsupported register call"),
            (dict(between="movq %rax, 56(%rsp)\nmovq 56(%rsp), %rax"), "unsupported register call"),
            (dict(later="movq cell(%rip), %rax\njmp invoke"), "edge bypasses adjacent load"),
            (dict(later="xor %eax, %eax\njmp invoke"), "edge bypasses adjacent load"),
        ]:
            with self.subTest(change=change):
                names, rows = self.probe(self.image(guarded=True, **change), reason=reason)
                self.assertIn(f"failure {names['invoke']} 0", rows)
                self.assertNotIn(NOTE, self.refusal)

    def judged(self, text, form=None, offset=0, section=".text", **fixture):
        """Place one reference where recovery never goes, behind a call that the prefix proof refuses."""
        extra = fixture.pop("extra", "") + f"\n{section}\n.globl spot\nspot:\n{text}\n"
        data = self.image(prior="callq accessor", extra=extra, exports=("spot",), guarded=True, **fixture)
        return self.verdict(data, form, offset)

    def verdict(self, data, form=None, offset=0):
        if form is None:
            return self.recovered(data, guarded=True)
        labels, rows = self.probe(data, reason="unproved returning call effects")
        self.assertIn(f"{NOTE}{form} at {labels['spot'] + offset:#x}\n", self.refusal)
        return labels, rows

    def test_cell_evidence_store_extents(self):
        stores = {1: "movb $1, {}(%rip)", 2: "movw %ax, {}(%rip)",
                  4: "movl %eax, {}(%rip)", 8: "movq %rax, {}(%rip)"}
        for width, store in stores.items():
            for start in range(-width - 2, 9):
                with self.subTest(width=width, start=start):
                    overlaps = -width < start < 8
                    # The same bytes without the operand-size prefix are a four-byte store.
                    widened = width == 2 and -4 < start <= -2
                    self.judged(store.format(f"cell{start:+}"),
                                "store" if overlaps or widened else None, int(widened))

    def test_cell_evidence_instruction_forms(self):
        unknown = "write of unknown extent"
        for text, form, offset in [
            ("addl $1, cell+4(%rip)", "store", 0),
            ("incq cell(%rip)", "store", 0),
            ("incb cell-1(%rip)", None, 0),
            # A read-modify-write that recovery does not model has no known extent.
            ("notb cell-1(%rip)", unknown, 0),
            ("xchgq %rax, cell(%rip)", unknown, 0),
            # The decoder reports the lock prefix by itself.
            ("lock cmpxchgq %rcx, cell(%rip)", unknown, 1),
            ("btsq $1, cell(%rip)", unknown, 0),
            ("setne cell+7(%rip)", unknown, 0),
            ("popq cell(%rip)", unknown, 0),
            # A push reads the cell. Its stack store is not separated from the operand.
            ("pushq cell(%rip)", unknown, 0),
            # The width of a vector store is not modeled. Any within reach refuses.
            ("movups %xmm0, cell-63(%rip)", unknown, 0),
            ("movups %xmm0, cell-16(%rip)", unknown, 0),
            ("movups %xmm0, cell-64(%rip)", None, 0),
            ("movups %xmm0, cell+8(%rip)", None, 0),
            # The displacement of a store to the next object names the cell when it is read
            # without the immediate. The whole instruction owns it.
            ("movb $5, cell+8(%rip)", None, 0),
            ("movw $5, cell+8(%rip)", None, 0),
            ("movl $5, cell+8(%rip)", None, 0),
            ("movq $5, cell+8(%rip)", None, 0),
            ("leaq cell(%rip), %rax", "address formation", 0),
            ("leaq cell+7(%rip), %rax", "address formation", 0),
            ("leaq cell+8(%rip), %rax", None, 0),
            ("leaq cell-1(%rip), %rax", None, 0),
            ("cmpq $0, cell(%rip)", None, 0),
            ("testq %rax, cell(%rip)", None, 0),
            ("movq cell(%rip), %rcx", None, 0),
            ("movl cell+4(%rip), %ecx", None, 0),
            ("addq cell(%rip), %rax", None, 0),
            ("callq *cell(%rip)", None, 0),
            ("jmpq *cell(%rip)", None, 0),
        ]:
            with self.subTest(text=text):
                self.judged(text, form, offset)

    def test_cell_evidence_relocations_and_literals(self):
        for byte in range(-1, 9):
            with self.subTest(byte=byte):
                self.judged(f".quad cell{byte:+}", "relocated pointer" if 0 <= byte < 8 else None,
                            section='.section .rdata,"dr"')
        # An immediate address carries its own fixup.
        self.judged("movabsq $cell, %rax", "relocated pointer", 2)

        # A fixup without one resolved 64-bit value leaves every cell on the proof.
        data = self.image(prior="callq accessor", guarded=True, exports=("spot",),
                          extra='\n.section .rdata,"dr"\n.globl spot\nspot: .quad accessor, accessor\n')
        labels, _ = self.recovered(data, guarded=True)
        fields = Layout(data).dir64_fields()
        first, second = (fields[labels["spot"] + 8 * index] for index in range(2))
        for at, change, form in [(first, -0x7000, "relocation of an unsupported type"),
                                 (second, -4, "conflicting relocations")]:
            with self.subTest(form=form):
                patched = data.copy()
                word, = struct.unpack_from("<H", patched, at)
                struct.pack_into("<H", patched, at, word + change)
                self.verdict(patched, form)

        literal = "address literal"
        for text, form, offset in [
            ("movl $cell@IMGREL, %eax", literal, 1),
            ("movl $cell@IMGREL+7, %eax", literal, 1),
            ("movl $cell@IMGREL+8, %eax", None, 0),
            ("movl $cell@IMGREL-1, %eax", None, 0),
            ("movq cell@IMGREL(%rdx,%rax,8), %rcx", literal, 4),
            # A table entry in code is still a value that names the cell.
            (".long cell@IMGREL", literal, 0),
        ]:
            with self.subTest(text=text):
                self.judged(text, form, offset)

        # Values that exist only after linking. No instruction decodes across the placeholder.
        filler = 0x7f7f7f7f7f7f7f7f
        for base in (None, 0x10000000, 0xffffffff80000000):
            data = self.image(prior="callq accessor", guarded=True, exports=("spot",), base=base,
                              extra=f"\n.text\n.globl spot\nint3\nspot: .quad {filler:#x}\n")
            labels, _ = self.recovered(data, guarded=True)
            layout = Layout(data)
            preferred, = struct.unpack_from("<Q", data, layout.opt + 24)
            self.assertEqual(preferred, base or 0x140000000)
            cell, spot = labels["cell"], labels["spot"]
            at = layout.file_offset(spot)
            unowned = "reference outside a decoded instruction"
            for fmt, value, form in [
                ("Q", preferred + cell, literal),
                ("Q", preferred + cell + 7, literal),
                ("Q", preferred + cell + 8, None),
                ("Q", preferred + cell - 1, None),
                # A 32-bit value is an address below 4 GiB, or in the top 2 GiB once an
                # instruction sign-extends it.
                ("I", (preferred + cell) & 0xffffffff, literal if base else None),
                # As a RIP-relative displacement followed by no immediate or a four-byte one.
                ("i", cell - (spot + 4), unowned),
                ("i", cell + 7 - (spot + 4), unowned),
                ("i", cell + 8 - (spot + 4), None),
                ("i", cell - 4 - (spot + 4), unowned),
                ("i", cell - 5 - (spot + 4), None),
            ]:
                with self.subTest(base=base, fmt=fmt, value=value):
                    patched = data.copy()
                    struct.pack_into("<" + fmt, patched, at, value)
                    self.verdict(patched, form)

    def test_cell_evidence_address_size_prefix(self):
        # With the prefix the processor keeps the low half of the address. Code more than
        # 2 GiB above the cell can then name it with a displacement that wraps.
        filler = 0x7f7f7f7f7f7f7f7f
        extra = f"""
.bss
.space 0x80000000
.section .zcode,"xr"
.globl spot
int3
spot: .quad {filler:#x}
.quad {filler:#x}
"""
        data = self.image(prior="callq accessor", guarded=True, exports=("spot",), extra=extra)
        labels, _ = self.recovered(data, guarded=True)
        cell, spot = labels["cell"], labels["spot"]
        self.assertGreater(spot - cell, 1 << 31)
        at = Layout(data).file_offset(spot)
        wrapped = cell + (1 << 32)
        for code, form, offset in [
            (struct.pack("<i", wrapped - (spot + 4)), "reference outside a decoded instruction", 0),
            (struct.pack("<i", wrapped + 8 - (spot + 4)), None, 0),
            # addr32 movb $1, cell+7(%eip). The same bytes without the prefix own the field.
            (b"\x67\xc6\x05" + struct.pack("<i", wrapped + 7 - (spot + 8)) + b"\x01", "store", 1),
            (b"\x67\xc6\x05" + struct.pack("<i", wrapped + 8 - (spot + 8)) + b"\x01", None, 0),
            # addr32 movq cell(%eip), %rax
            (b"\x67\x48\x8b\x05" + struct.pack("<i", wrapped - (spot + 8)), None, 0),
            # addr32 leaq cell(%eip), %rax
            (b"\x67\x48\x8d\x05" + struct.pack("<i", wrapped - (spot + 8)), "address formation", 1),
        ]:
            with self.subTest(code=code.hex()):
                patched = data.copy()
                patched[at:at + len(code)] = code
                self.verdict(patched, form, offset)

    def test_cell_evidence_covers_every_executable_section(self):
        # Code above the cell names it with a negative displacement.
        high = '.section .zcode,"xr"'
        labels, _ = self.judged("movb $1, cell+7(%rip)", "store", section=high)
        self.assertGreater(labels["spot"], labels["cell"])
        self.judged("leaq cell+8(%rip), %rax", section=high)

        data = self.image(prior="callq accessor", guarded=True)
        names, _ = self.recovered(data, guarded=True)
        for flags, form in [
            (READ | EXECUTE, None),
            (READ | WRITE, None),
            (READ | WRITE | EXECUTE, "writable or discardable code"),
            (READ | EXECUTE | DISCARDABLE, "writable or discardable code"),
        ]:
            with self.subTest(flags=flags):
                patched = data.copy()
                layout = Layout(patched)
                added = layout.u32(layout.opt + 56)
                # A section with no file bytes is all zero. It can be very large.
                layout.add_unused_section(1 << 30, flags)
                if form is None:
                    self.recovered(patched, guarded=True)
                else:
                    self.probe(patched, reason="unproved returning call effects")
                    self.assertIn(f"{NOTE}{form} at {added:#x}\n", self.refusal)

        # The loader zero-fills the tail of the code section. Nothing in it reaches the cell.
        patched = data.copy()
        layout = Layout(patched)
        text = layout.section_header(names["entry"])
        self.assertLess(layout.u32(text + 8), 4096)
        struct.pack_into("<I", patched, text + 8, 4096)
        self.recovered(patched, guarded=True)

    def test_cell_evidence_is_independent_of_discovery(self):
        writer = """.text
.globl spot
.seh_proc writer
writer:
    .seh_endprologue
spot:
    movb $1, cell+7(%rip)
    retq
.seh_endproc
"""
        first = [(".seh_proc entry\nentry:", writer.replace(".text\n", "") + ".seh_proc entry\nentry:")]
        for name, place in [("after", dict(extra=writer)), ("before", dict(edits=first))]:
            with self.subTest(order=name):
                options = dict(guarded=True, exports=("spot",), **place)
                # Recovery never decodes the store, and its position does not matter.
                labels, _ = self.recovered(self.image(**options))
                self.assertEqual(labels["spot"] < labels["entry"], name == "before")
                # The first attempt already knows what a late edge will reach.
                late = self.image(later="callq writer\njmp load_cell", **options)
                labels, rows = self.probe(late, reason="unproved returning call effects")
                self.assertIn(f"{NOTE}store at {labels['spot']:#x}\n", self.refusal)
                self.assertIn(f"failure {labels['invoke']} 0", rows)

    def readiness(self, data, code="EXECUTABLE_READY"):
        """Both renderers of what executable generation leaves behind, complete or partial."""
        pe = self.folder / "input.exe"
        pe.write_bytes(data)
        result = subprocess.run([CONTRACT, "readiness", pe], cwd=self.folder, text=True,
                                capture_output=True, timeout=30)
        self.assertEqual((result.returncode, result.stderr), (0, ""), result.stdout)
        head, _, rest = result.stdout.partition("text\n")
        text, _, encoded = rest.partition("json\n")
        labels = {name: int(value) for name, value in (row.split()[1:] for row in head.splitlines())}
        document = json.loads(encoded)
        self.assertEqual(document["code"], code, document["message"])
        return labels, text.splitlines(), document["context"]

    def check_basis(self, labels, text, context, sites):
        """Each named call site carries (basis, cell, load). No other row carries a basis."""
        found = 0
        for group, resolved in (("calls", True), ("unresolved_calls", False)):
            for row in context[group]:
                site = next((name for name in sites if hex(labels[name]) == row["instruction_rva"]), None)
                if site is None:
                    # An unrelated record keeps the fields it had before.
                    self.assertLessEqual(set(row), {"caller_rva", "instruction_rva", "target_rva"})
                    continue
                basis, cell, load = sites[site]
                found += 1
                proved = basis == "prefix-proof"
                self.assertEqual(row["target_rva"], hex(labels["accessor"]))
                self.assertEqual(row["writable_cell"], {
                    "cell_rva": hex(labels[cell]), "producer_rva": hex(labels[load]),
                    "admission": basis, "cell_value_proved": proved,
                    # What the emitted comparison expects and raises. Never an observed fault.
                    "guard": {"evidence": "static", "expected_target_rva": hex(labels["accessor"]),
                              "mismatch_fault": "FORGE_RT_FAULT_CONTROL"}})
                call = (f"  {row['caller_rva']} calls {row['target_rva']} at {row['instruction_rva']}"
                        if resolved else
                        f"  unresolved call at {row['instruction_rva']} in {row['caller_rva']} to {row['target_rva']}")
                detail = ("prefix proof, cell value proved" if proved else
                          "guarded initial target, cell value not proved")
                self.assertEqual(text[text.index(call) + 1],
                                 f"    through writable cell {labels[cell]:#x} loaded at {labels[load]:#x}: {detail}; "
                                 f"static guard expects {labels['accessor']:#x}, any other value raises "
                                 "FORGE_RT_FAULT_CONTROL" + ("" if proved else " where Windows would call it"))
        self.assertEqual(found, len(sites))
        self.assertEqual(sum("writable cell" in line for line in text), len(sites))
        self.assertNotIn("writable_cell", json.dumps({key: value for key, value in context.items()
                                                      if key not in ("calls", "unresolved_calls")}))

    FIRST = {"invoke": ("guarded-initial-target", "cell", "load_cell")}
    PROVED = {"invoke": ("prefix-proof", "cell", "load_cell")}

    def test_admission_basis_reaches_both_renderers(self):
        for guarded, sites in ((True, self.FIRST), (False, self.PROVED)):
            with self.subTest(guarded=guarded):
                labels, text, context = self.readiness(self.image(guarded=guarded))
                self.assertTrue(context["recovery_complete"])
                self.check_basis(labels, text, context, sites)
                self.assertEqual(len(context["calls"]), 1)
                self.assertEqual(context["unresolved_calls"], [])
                # The raw group reports the same basis for the same site and cell.
                basis = sites["invoke"][0]
                _, rows = self.probe(self.image(guarded=guarded))
                self.assertIn(f"{basis} {labels['invoke']} {labels['cell']}", rows)

    def test_admission_basis_leaves_other_calls_unchanged(self):
        walker = """
.text
.globl walker, walk_load, walk_site, tabled, slots
.seh_proc walker
walker:
    pushq %rsi
    .seh_pushreg %rsi
    pushq %rbx
    .seh_pushreg %rbx
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    leaq slots(%rip), %rbx
    leaq slots+8(%rip), %rsi
    cmpq %rbx, %rsi
    je 2f
walk_load:
    movq (%rbx), %rax
    testq %rax, %rax
    je 1f
walk_site:
    callq *%rax
1:
    addq $8, %rbx
    cmpq %rbx, %rsi
    jne walk_load
2:
    movl $1, %eax
    addq $40, %rsp
    popq %rbx
    popq %rsi
    retq
.seh_endproc
.seh_proc tabled
tabled:
    .seh_endprologue
    xorl %eax, %eax
    retq
.seh_endproc
.data
.p2align 3
slots: .quad tabled
"""
        # A direct call, a bounded table call and an imported service beside the cell call.
        data = self.image(guarded=True, later=".globl direct\ndirect: callq walker", extra=walker,
                          exports=("direct", "walker", "walk_load", "walk_site", "tabled", "slots"))
        labels, text, context = self.readiness(data)
        self.check_basis(labels, text, context, self.FIRST)

        def row(caller, site, target):
            return {"caller_rva": hex(labels[caller]), "instruction_rva": hex(labels[site]),
                    "target_rva": hex(labels[target])}
        self.assertEqual(context["calls"][1:], [row("entry", "direct", "walker"),
                                                row("walker", "walk_site", "tabled")])
        self.assertEqual(context["bounded_calls"], [{
            "caller_rva": hex(labels["walker"]), "instruction_rva": hex(labels["walk_site"]),
            "first_rva": hex(labels["slots"]), "last_rva": hex(labels["slots"] + 8),
            "initial_target_rvas": [hex(labels["tabled"])], "pointer_load_rva": hex(labels["walk_load"])}])
        self.assertEqual(context["imports"], [{"dll": "msvcrt.dll", "name": "__iob_func"}])
        self.assertIn(f"  {labels['entry']:#x} calls {labels['walker']:#x} at {labels['direct']:#x}", text)
        self.assertIn(f"  {labels['walker']:#x} calls {labels['tabled']:#x} at {labels['walk_site']:#x}", text)

        # A register loaded from an import slot stays a service call and has no basis.
        data = self.image(guarded=True, edits=[("movq cell(%rip)", "movq __imp___iob_func(%rip)")])
        labels, text, context = self.readiness(data)
        self.check_basis(labels, text, context, {})
        self.assertEqual(context["calls"], [])

    def test_admission_basis_survives_a_later_failure(self):
        broken = """.text
.seh_proc broken
broken:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    callq Unknown
    addq $40, %rsp
    retq
.seh_endproc
"""
        tls = dict(extra=".quad 0, 0, 0, callbacks, 0\ncallbacks: .quad accessor, 0")
        for name, code, complete, unresolved, fixture in [
            # Recovery stops in another body after the call was admitted and published.
            ("another body", "LIFT_UNSUPPORTED_CONTROL_FLOW", False, False,
             dict(later="callq broken", extra=broken)),
            # The admitted target itself has no recovered body.
            ("target body", "LIFT_INVALID_ENCODING", False, True,
             dict(edits=[("movl %ecx, %ebx", ".byte 0x06")])),
            ("target body", "LIFT_UNSUPPORTED_CONTROL_FLOW", False, True,
             dict(edits=[("callq __iob_func", "callq *%rcx")])),
            # Recovery completes. Startup admission or IR generation refuses afterwards.
            ("startup", "EXECUTABLE_UNSUPPORTED_STARTUP", True, False, tls),
            ("generation", "LIFT_UNSUPPORTED_INSTRUCTION", True, False,
             dict(edits=[("movl %ecx, %ebx", "ud2")])),
        ]:
            for guarded, sites in ((True, self.FIRST), (False, self.PROVED)):
                with self.subTest(name=name, code=code, guarded=guarded):
                    data = self.image(guarded=guarded, **fixture)
                    if fixture is tls:
                        layout = Layout(data)
                        struct.pack_into("<II", data, layout.directories + 9 * 8,
                                         min(layout.dir64_fields()) + 16, 40)
                        if not guarded:
                            # The prefix proof refuses pre-entry callbacks before startup does.
                            _, text, context = self.readiness(data, "LIFT_UNSUPPORTED_CONTROL_FLOW")
                            self.check_basis({}, text, context, {})
                            continue
                    labels, text, context = self.readiness(data, code)
                    self.assertEqual(context["recovery_complete"], complete)
                    self.check_basis(labels, text, context, sites)
                    admitted = "unresolved_calls" if unresolved else "calls"
                    self.assertTrue(any("writable_cell" in row for row in context[admitted]))

    def test_admission_basis_excludes_abandoned_and_refused_sites(self):
        callback = "leaq entry(%rip), %rcx\ncallq _onexit"
        for guarded, later, reason in [
            # Staged on the first attempt, lost when the settled graph shows a second producer.
            (True, "movq cell(%rip), %rax\njmp invoke", "edge bypasses adjacent load"),
            (True, "xor %eax, %eax\njmp invoke", "edge bypasses adjacent load"),
            (False, "movq cell(%rip), %rax\njmp invoke", "edge bypasses adjacent load"),
            (False, "jmp load_cell", "unproved returning call effects"),
            # Published by an attempt that a new callback origin then discards.
            (False, callback, "unproved callback origin"),
        ]:
            with self.subTest(guarded=guarded, later=later):
                data = self.image(guarded=guarded, later=later)
                labels, _ = self.probe(data, reason=reason)
                _, text, context = self.readiness(data, "LIFT_UNSUPPORTED_CONTROL_FLOW")
                self.assertFalse(context["recovery_complete"])
                self.check_basis(labels, text, context, {})
                self.assertEqual(context["calls"], [])
                self.assertEqual(context["unresolved_calls"], [
                    {"caller_rva": hex(labels["entry"]), "instruction_rva": hex(labels["invoke"])}])

        # The same callback leaves a guarded site admitted. It records no origins.
        labels, text, context = self.readiness(self.image(guarded=True, later=callback))
        self.check_basis(labels, text, context, self.FIRST)

        # A refused second site leaves the first admission and gains no basis of its own.
        second = ".globl load_two, invoke_two\nload_two: movq twin(%rip), %rax\ninvoke_two: callq *%rax"
        twin = ".data\n.globl twin\ntwin: .quad accessor\n.text\nleaq twin(%rip), %r11\n"
        data = self.image(guarded=True, later=second, extra=twin, exports=("load_two", "invoke_two", "twin"))
        labels, text, context = self.readiness(data, "LIFT_UNSUPPORTED_CONTROL_FLOW")
        self.check_basis(labels, text, context, self.FIRST)
        # The first target has no published body yet, so its admitted call is listed as unresolved.
        self.assertEqual(context["calls"], [])
        self.assertEqual(context["unresolved_calls"][0],
                         {"caller_rva": hex(labels["entry"]), "instruction_rva": hex(labels["invoke_two"])})
        self.assertEqual(len(context["unresolved_calls"]), 2)

    def test_admission_basis_for_two_sites_sharing_a_target(self):
        second = ".globl load_two, invoke_two\nload_two: movq {}(%rip), %rax\ninvoke_two: callq *%rax"
        twin = ".data\n.globl twin\ntwin: .quad accessor\n"
        for name, guarded, cell, extra, exports in [
            # One cell and one scan serve both sites.
            ("one cell", True, "cell", "", ()),
            # Two cells with the same initial target. Only the first is referenced.
            ("two cells", False, "twin", twin, ("twin",)),
        ]:
            with self.subTest(name=name):
                data = self.image(guarded=guarded, later=second.format(cell), extra=extra,
                                  exports=("load_two", "invoke_two", *exports))
                # Recovery completes. IR generation then refuses the second use of ECX.
                labels, text, context = self.readiness(data, "LIFT_UNDEFINED_REGISTER")
                self.assertTrue(context["recovery_complete"])
                first = self.FIRST if guarded else self.PROVED
                sites = {**first, "invoke_two": ("guarded-initial-target", cell, "load_two")}
                self.check_basis(labels, text, context, sites)
                self.assertEqual([row["target_rva"] for row in context["calls"]],
                                 [hex(labels["accessor"])] * 2)
                _, rows = self.probe(data)
                self.assertEqual([row for row in rows if row.startswith(BASES)], [
                    f"{sites[site][0]} {labels[site]} {labels[sites[site][1]]}"
                    for site in ("invoke", "invoke_two")])

    def test_other_register_and_stack_reload(self):
        self.recovered(self.image(edits=[("movq cell(%rip), %rax", "movq cell(%rip), %r12"),
                                         ("callq *%rax", "callq *%r12")]))
        self.probe(self.image(between="movq %rax, 56(%rsp)\nmovq 56(%rsp), %rax"),
                   reason="unsupported register call")

    def test_nonreturning_body_does_not_resume(self):
        data = self.image(edits=[("callq __iob_func", "callq exit")], later="hlt")
        self.recovered(data, returns=False)

    def test_producer(self):
        for change, reason in [
            (dict(prior="jne invoke"), "unsupported register call"),
            (dict(between="movb $0, %ah"), "unsupported register call"),
            (dict(between="movl %eax, %eax"), "unsupported register call"),
            (dict(between="nop"), "no complete validated IAT slot"),
            (dict(edits=[("movq cell(%rip), %rax", "movl cell(%rip), %eax")]), "unsupported register call"),
            (dict(edits=[("callq *%rax", "callq *%rcx")]), "unsupported register call"),
            (dict(edits=[("callq *%rax", "callq *cell(%rip)")]), "no complete validated IAT slot"),
            (dict(edits=[("callq *%rax", "jmp *%rax")]), "jump"),
        ]:
            with self.subTest(change=change):
                self.probe(self.image(**change), reason=reason)

    def test_interference(self):
        for before, reason in [
            ("movb $1, cell+7(%rip)", "overlapping write"),
            ("movw $1, cell-1(%rip)", "overlapping write"),
            ("addl $1, cell+4(%rip)", "overlapping write"),
            ("movq %rax, cell(%rip)", "overlapping write"),
            ("movb $1, (%rdx)", "unknown store destination"),
            ("leaq cell(%rip), %rdx\nmovb $1, (%rdx)", "unknown store destination"),
            ("xchgq %rax, (%rdx)", "unknown write extent"),
            ("rep stosq", "unknown write extent"),
            ("syscall", "unknown write extent"),
            ("lock cmpxchgq %rcx, cell(%rip)", "unknown write extent"),
            ("leaq cell(%rip), %rsp\nmovq %rax, (%rsp)", "unproved stack frame"),
            ("callq accessor", "unproved returning call effects"),
            ("je 1f\nmovb $1, cell(%rip)\n1:", "overlapping write"),
        ]:
            with self.subTest(before=before):
                self.probe(self.image(prior=before), reason=reason)

        self.recovered(self.image(prior="movq %rcx, cell-8(%rip)\nmovb $1, cell+8(%rip)"))
        self.recovered(self.image(prior="1: decl %edx\njne 1b"))
        self.recovered(self.image(prior="callq _stricmp"))
        self.recovered(self.image(prior="pushq %rax\npopq %rax"))
        self.recovered(self.image(prior="movq %rax, (%rsp)"))
        self.recovered(self.image(later="movq $0, cell(%rip)"))
        outer = self.image(outer="movb $1, other(%rip)")
        self.recovered(outer)
        self.probe(outer, "other", "no complete validated IAT slot")
        self.probe(self.image(outer="movb $1, cell(%rip)"), reason="overlapping write")

    def string_call(self, service, destination="other", later=""):
        return self.image(prior=f"leaq number(%rip), %rcx\ncallq {service}", later=later,
                          extra='number: .asciz "0"',
                          edits=[("movl $7, other", f"movl %eax, {destination}")])

    def test_atoi_before_disjoint_store(self):
        data = self.string_call("atoi")
        labels, rows = self.recovered(data)
        self.assertEqual(sum(row.startswith("import ") for row in rows), 2)
        self.assertLess(self.import_thunk(data, rows, "atoi"), labels["load_cell"])
        self.assertEqual(self.import_thunk(data, rows, "__iob_func"), labels["nested"])
        self.assertEqual(labels["invoke"] + 2, labels["resume"])

    def test_borrowed_search_result(self):
        # Use a direct import thunk like the parser. RAX + 1 must reach atoi intact.
        search = """leaq option(%rip), %rcx
    movl $61, %edx
    callq strchr"""
        consume = """
    testq %rax, %rax
    je 1f
    leaq 1(%rax), %rcx
    callq atoi
1:"""
        text = '.section .rdata,"dr"\n.globl option\noption: .asciz "size=0"'
        data = self.image(later=search + consume, extra=text, exports=("option",))
        names, rows = self.recovered(data, "search")
        self.assertIn("verified", rows)
        offset = Layout(data).file_offset(names["option"])
        self.assertEqual(data[offset:offset + 7], b"size=0\0")
        site = self.import_thunk(data, rows, "strchr")
        self.assertGreater(site, names["resume"])
        self.assertLess(site, self.import_thunk(data, rows, "atoi"))

        # A successful binding still cannot preserve the writable call target.
        earlier = self.image(prior=search, extra=text)
        labels, partial = self.probe(earlier, reason="unproved returning call effects")
        site = self.import_thunk(earlier, partial, "strchr")
        self.assertLess(site, labels["load_cell"])

        wrong = earlier.copy()
        at = wrong.index(b"strchr\0")
        wrong[at:at + 6] = b"strchR"
        _, refused = self.probe(wrong, "raw", "msvcrt.dll!strchR")
        self.assertFalse(any(line.startswith(f"import {site} ") for line in refused))
        self.assertIn(f"failure {site} {Layout(wrong).imported_slots()['msvcrt.dll', 'strchR']}", refused)

    def frame_image(self, prior, *, extra="", later="", outer=None, edits=()):
        prologue = """pushq %rbp
    .seh_pushreg %rbp
    pushq %rbx
    .seh_pushreg %rbx
    subq $104, %rsp
    .seh_stackalloc 104
    leaq 96(%rsp), %rbp
    .seh_setframe %rbp, 96"""
        return self.image(prior=prior, extra=extra, later=later, outer=outer, edits=[
            ("subq $40, %rsp\n    .seh_stackalloc 40", prologue),
            ("addq $40, %rsp", "addq $104, %rsp\n    popq %rbx\n    popq %rbp"),
            *edits,
        ])

    def test_frame_loop_after_return(self):
        loop = """again:
    leaq number(%rip), %rcx
    callq {callee}
    movl %eax, -28(%rbp)
    cmpl $0, -28(%rbp)
    jne again"""
        number = 'number: .asciz "0"\n'
        data = self.frame_image(loop.format(callee="atoi"), extra=number)
        labels, rows = self.recovered(data, "frame")
        self.assertIn("verified", rows)
        self.assertLess(self.import_thunk(data, rows, "atoi"), labels["load_cell"])
        self.assertEqual(self.import_thunk(data, rows, "__iob_func"), labels["nested"])
        self.assertEqual(labels["invoke"] + 2, labels["resume"])

        # The checked return restores RBP, but supplies no image-effect summary.
        helper = """.text
.seh_proc helper
helper:
    pushq %rbp
    .seh_pushreg %rbp
    .seh_endprologue
    xorl %ebp, %ebp
    xorl %eax, %eax
    popq %rbp
    retq
.seh_endproc"""
        data = self.frame_image(loop.format(callee="helper"), extra=number + helper)
        names, rows = self.probe(data, reason="unproved returning call effects at 0x1012")
        self.assertIn(f"failure {names['invoke']} 0", rows)
        self.assertFalse(any(row.startswith(("binding ", "import ", f"body {names['accessor']} "))
                             for row in rows))

    def refused_frame(self, prior, reason, **options):
        labels, rows = self.probe(self.frame_image(prior, **options), reason=reason)
        self.assertIn(f"failure {labels['invoke']} 0", rows)
        self.assertFalse(any(row.startswith((f"body {labels['accessor']} ", "binding ")) or
                             "__iob_func" in row for row in rows))

    def test_frame_width_and_bounds(self):
        # RBP = S - 24, RSP = S - 120. The outer S is 4056 bytes above the bottom.
        self.recovered(self.frame_image("""movb %al, 23(%rbp)
    movw %ax, 22(%rbp)
    movl %eax, 20(%rbp)
    movq %rax, 16(%rbp)
    movq $0, 32(%rbp)
    movq %rax, 56(%rbp)
    movl $0, -4032(%rbp)
    movq %rdx, -3936(%rsp)
    movb $0, 159(%rsp)"""))
        for store in ("movw %ax, 23(%rbp)", "movq %rax, 20(%rbp)", "movb $0, 24(%rbp)",
                      "movq %rax, 31(%rbp)", "movq $1, 57(%rbp)", "movw %ax, 159(%rsp)",
                      "movl %eax, -4033(%rbp)", "movb $0, -3937(%rsp)",
                      "movq %rax, 2147483647(%rbp)", "movq %rax, -2147483648(%rsp)"):
            with self.subTest(store=store):
                self.refused_frame(store, "outside proven stack interval")

    def test_frame_checked_depth(self):
        # A nested S has ordinary home space. Only the two checked PUSHes
        # establish the lower bound before the first CALL, not the SUB.
        self.recovered(self.frame_image("movl %ecx, 32(%rbp)\nmovq %rdx, 40(%rbp)", outer=""))
        self.refused_frame("movq %rax, 32(%rsp)", "outside proven stack interval", outer="")
        call = "leaq input(%rip), %rcx\ncallq atoi\n"
        options = dict(extra='input: .asciz "0"', outer="")
        self.recovered(self.frame_image(call + """movl %eax, -28(%rbp)
    movq %rcx, 32(%rsp)
    movq %rax, -8(%rsp)
    subq $16, %rsp
    movq %rax, 8(%rsp)
    addq $16, %rsp""", **options))
        for before in ("", call, "jne skip\n" + call + "skip:\n"):
            with self.subTest(before=before):
                offset = -9 if before == call else 0
                self.refused_frame(before + f"movq %rax, {offset}(%rsp)",
                                   "outside proven stack interval", **options)

    def test_frame_register_changes(self):
        store = "\nmovl %eax, -28(%rbp)"
        for clobber in ("movb $0, %bpl", "movw %ax, %bp", "movl %ebp, %ebp",
                        "movq %rax, %rbp", "leaq cell(%rip), %rbp", "popq %rbp",
                        "cmoveq %rax, %rbp", "leaq (%rsp,%rax), %rbp"):
            with self.subTest(clobber=clobber):
                self.refused_frame(clobber + store, "unproved frame pointer")
        for pivot in ("movb $0, %spl", "movw %ax, %sp", "movl %esp, %esp", "popq %rsp",
                      "movq %rax, %rsp", "andq $-16, %rsp", "leave",
                      "subq $4096, %rsp", "addq $128, %rsp", "subq $-2147483648, %rsp"):
            with self.subTest(pivot=pivot):
                self.refused_frame(pivot + store, "unproved stack frame")
        for alias in ("movl %eax, -28(%rbp,%rcx)", "movq %rax, 32(%rsp,%rdx,8)",
                      "addl $1, -28(%rbp)"):
            self.refused_frame(alias, "unknown store destination")
        self.refused_frame("movw $1, cell+7(%rip)" + store, "overlapping write")
        self.recovered(self.frame_image("movb $0, %bpl\nleaq 96(%rsp), %rbp" + store))

    def test_frame_joins_and_loops(self):
        store = "write_frame: movl %eax, -28(%rbp)"
        self.recovered(self.frame_image("jne write_frame\nsubq $8, %rsp\naddq $8, %rsp\n" + store))
        self.refused_frame("jne write_frame\nsubq $8, %rsp\n" + store, "unproved stack frame")
        self.refused_frame("jne write_frame\nleaq 88(%rsp), %rbp\n" + store, "unproved frame pointer")
        self.refused_frame("jne write_frame\nleaq 96(%rsp), %rbp\n" + store, "unproved frame pointer")
        self.refused_frame("jne entry\n" + store, "unproved stack frame")
        self.refused_frame(store + "\nmovb $1, %bpl\njne write_frame", "unproved frame pointer")
        self.refused_frame(store + "\nsubq $8, %rsp\njne write_frame", "unproved stack frame")
        # The default path first stages a local call. A later arm kills its frame.
        self.refused_frame("jne late\n" + store, "unproved frame pointer",
                           later="jmp done\nlate: movb $1, %bpl\njmp write_frame\ndone:")
        # A resumed provisional local CALL cannot witness its own preservation.
        self.refused_frame(store, "unproved stack frame", later="jmp write_frame")

    def test_frame_return_evidence(self):
        prior = "callq wrapper\nmovl %eax, -28(%rbp)"
        nested = """.text
.seh_proc wrapper
wrapper:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    callq inner
    addq $40, %rsp
    retq
.seh_endproc
.seh_proc inner
inner:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    {path}
    addq $40, %rsp
    retq
.seh_endproc"""
        # A deferred binding error may expose a RET solely for diagnostic order.
        for path in ("callq Unknown", "callq Unknown\ncallq wrapper",
                     "jne 1f\ncallq Unknown\n1: callq wrapper", "ud2", "syscall"):
            with self.subTest(path=path):
                self.refused_frame(prior, "unproved stack frame", extra=nested.format(path=path))
        # A closed recursive cycle never resumes, even for diagnostics.
        cycle = nested.format(path="callq wrapper\ncallq Unknown")
        labels, rows = self.probe(self.frame_image(prior, extra=cycle))
        self.assertIn(f"body {labels['entry']} 0", rows)
        self.assertEqual(sum(row.startswith("body ") and row.endswith(" 0") for row in rows), 3)
        self.assertFalse(any(row.startswith(("register ", "binding ", "import ",
                                             f"body {labels['accessor']} ")) for row in rows))

        for path in ("xorl %eax, %eax", "je 1f\ncallq Unknown\n1:", "callq strlen"):
            self.refused_frame(prior, "unproved returning call effects", extra=nested.format(path=path))
        # A direct tail jump can pass a pivoted RSP into the next body.
        extra = """.text
.seh_proc tail
tail:
    .seh_endprologue
    leaq cell(%rip), %rsp
    jmp entry
.seh_endproc"""
        self.refused_frame("movl $1, (%rsp)", "unproved stack frame", extra=extra,
                           outer="callq tail")

    def test_frame_table_edges(self):
        dispatch = """cmpl $1, %ecx
    ja write_frame
    movl %ecx, %eax
    leaq jt(%rip), %r8
    movslq (%r8,%rax,4), %rax
    addq %r8, %rax
    jmp *%rax
dirty:
    movl %ebp, %ebp
write_frame:
    movq %rax, -8(%rbp)"""
        table = '.section .rdata,"dr"\njt: .long write_frame-jt, {}-jt'
        nested = [("callq __iob_func", "movq __imp___iob_func(%rip), %rax\ncallq *%rax")]
        _, rows = self.recovered(self.frame_image(dispatch, extra=table.format("write_frame"), edits=nested))
        self.assertEqual(sum(row.startswith("binding ") for row in rows), 1)
        self.refused_frame(dispatch, "unproved frame pointer", extra=table.format("dirty"), edits=nested)

    def test_frame_budgets(self):
        # A single solved slice covers earlier stores on the same walk.
        self.recovered(self.image(prior=".rept 180\nmovq %rax, (%rsp)\n.endr"))
        # At exactly 1024 frame positions the independent 256-position walk still refuses.
        for size, reason in [(1022, "predecessor position budget"), (1023, "frame analysis position budget")]:
            self.probe(self.image(prior=f".rept {size}\nnop\n.endr\nmovq %rax, (%rsp)"), reason=reason)
        # Count duplicate table edges during collection and propagation.
        dispatch = """cmpq $1023, %rcx
    ja {default}
    leaq {table}(%rip), %r8
    movslq (%r8,%rcx,4), %rax
    addq %r8, %rax
    jmp *%rax
"""
        first = dispatch.format(default="second", table="jt1")
        second = dispatch.format(default="done", table="jt2")
        prior = first + "second:\n" + second + "write_frame: movq %rax, (%rsp)"
        tables = """.section .rdata,"dr"
jt1:
    .rept 1024
    .long second-jt1
    .endr
jt2:
    .rept 1024
    .long write_frame-jt2
    .endr"""
        self.refused_frame(prior, "frame analysis edge budget", extra=tables, later="done:")

    def check_refused_prefix(self, data, service, reason):
        labels, rows = self.probe(data, reason=reason)
        self.assertEqual(sum(row.startswith("import ") for row in rows), 1)
        self.assertLess(self.import_thunk(data, rows, service), labels["load_cell"])
        self.assertIn(f"failure {labels['invoke']} 0", rows)
        self.assertFalse(any(row.startswith(("binding ", f"body {labels['accessor']} "))
                             for row in rows))

    def test_unknown_import_before_disjoint_store(self):
        # A resolved, input-only import with no returning-effect declaration.
        self.check_refused_prefix(self.string_call("strlen"), "strlen",
                                  "unproved returning call effects")

    def test_atoi_does_not_hide_writes(self):
        self.check_refused_prefix(self.string_call("atoi", "cell+4"), "atoi", "overlapping write")
        late = self.string_call("atoi", later="movb $1, cell(%rip)\njmp load_cell")
        self.check_refused_prefix(late, "atoi", "overlapping write")

    def test_late_edges(self):
        for later, reason in [
            ("movq cell(%rip), %rax\njmp invoke", "edge bypasses adjacent load"),
            ("movb $1, cell(%rip)\njmp load_cell", "overlapping write"),
            ("jmp load_cell", "unproved returning call effects"),
            ("xor %eax, %eax\njmp invoke", "edge bypasses adjacent load"),
            ("leaq entry(%rip), %rcx\ncallq _onexit", "unproved callback origin"),
        ]:
            with self.subTest(later=later):
                labels, rows = self.probe(self.image(later=later), reason=reason)
                self.assertIn(f"failure {labels['invoke']} 0", rows)
        # Returning to a second caller reveals a previously absent incoming path.
        self.probe(self.image(outer="callq entry\nmovb $1, cell(%rip)"), reason="overlapping write")

    def test_callback_and_replay(self):
        # The newly admitted callback adds an ordinary caller of the already scanned root.
        callback = """
.text
.seh_proc callback
callback:
    .seh_endprologue
    jmp entry
.seh_endproc
"""
        self.probe(self.image(later="leaq callback(%rip), %rcx\ncallq _onexit", extra=callback),
                   reason="unproved callback origin")
        # A register import inside a discarded body must not reach either observer.
        nested = [("callq __iob_func", "movq __imp___iob_func(%rip), %rax\ncallq *%rax")]
        _, good = self.recovered(self.image(edits=nested))
        self.assertEqual(sum(row.startswith("binding ") for row in good), 1)
        labels, rows = self.probe(self.image(edits=nested, later="jmp load_cell"),
                                  reason="unproved returning call effects")
        self.assertFalse(any(row.startswith(("binding ", "import ", f"body {labels['accessor']} "))
                             for row in rows))

    def test_table_edges(self):
        # The default first discovers a good load. The table can add a second path later.
        dispatch = """cmpl $1, %ecx
    ja load_cell
    movl %ecx, %eax
    leaq jt(%rip), %r8
    movslq (%r8,%rax,4), %rax
    addq %r8, %rax
    jmp *%rax
dirty:
    movb $1, cell(%rip)"""
        def via(label):
            return self.image(prior=dispatch, extra=f'.section .rdata,"dr"\njt: .long load_cell-jt, {label}-jt')
        self.recovered(via("load_cell"))
        self.probe(via("invoke"), reason="edge bypasses adjacent load")
        self.probe(via("dirty"), reason="overlapping write")

    def test_caller_proof_replay(self):
        condition = "cmpl $2, %edx\nje load_cell\nmovb $1, cell(%rip)"
        self.recovered(self.image(prior=condition, outer="movl $2, %edx"))
        late = "movl $2, %edx\ncallq entry\nmovl $1, %edx"
        self.probe(self.image(prior=condition, outer=late), reason="unproved returning call effects")

    def test_budget(self):
        self.recovered(self.image(prior=".rept 252\nnop\n.endr"))
        self.probe(self.image(prior=".rept 253\nnop\n.endr"), reason="position budget")
        self.probe(self.image(prior=".rept 127\njne 1f\n1:\n.endr"), reason="edge budget")

    def test_malformed_fields(self):
        original = self.image()
        names, _ = self.recovered(original)
        layout = Layout(original)
        cell = names["cell"]
        fixup = layout.dir64_fields()[cell]
        section = layout.section_header(cell)
        flags = layout.u32(section + 36)
        word, = struct.unpack_from("<H", original, fixup)
        base, = struct.unpack_from("<Q", original, layout.opt + 24)
        for offset, fmt, value, reason, code in [
            (fixup, "H", 0, "exact DIR64", "LIFT_UNSUPPORTED_CONTROL_FLOW"),
            (fixup, "H", word - 0x7000, "excluded writable pointer cell", "LIFT_UNSUPPORTED_CONTROL_FLOW"),
            (fixup, "H", word + 1, "exact DIR64", "LIFT_UNSUPPORTED_CONTROL_FLOW"),
            (fixup + 2, "H", word, "overlapping base relocations", "INVALID_PE"),
            (section + 8, "I", 15, "outside a single mapped section", "INVALID_PE"),
            (section + 16, "I", 15, "invalid private", "LIFT_UNSUPPORTED_CONTROL_FLOW"),
            (layout.file_offset(cell), "Q", 0, "outside the image", "LIFT_UNSUPPORTED_CONTROL_FLOW"),
            (layout.file_offset(cell), "Q", base + cell, "outside executable image sections", "LIFT_INVALID_CALL_TARGET"),
            (layout.file_offset(cell), "Q", base + names["accessor"] + 1, "stable recorded guest entry", "LIFT_UNSUPPORTED_CONTROL_FLOW"),
        ]:
            with self.subTest(offset=offset, value=value):
                data = original.copy()
                struct.pack_into("<" + fmt, data, offset, value)
                self.probe(data, reason=reason, code=code)

        misaligned = self.image(edits=[("cell:\n    .quad accessor", ".byte 0\ncell:\n    .quad accessor")])
        self.probe(misaligned, reason="invalid private")

        for mask in (0x40000000, 0x80000000, 0x20000000, 0x10000000, 0x04000000, 0x02000000):
            with self.subTest(mask=mask):
                data = original.copy()
                struct.pack_into("<I", data, section + 36, flags ^ mask)
                self.probe(data, reason="invalid private")

    def test_loader_and_metadata(self):
        data = self.image(extra=".quad 0, 0, 0, callbacks, 0\ncallbacks: .quad accessor, 0")
        layout = Layout(data)
        # The TLS directory follows the 24 bytes of ordinary data in the fixture.
        cell = min(layout.dir64_fields())
        tls = cell + 16
        struct.pack_into("<II", data, layout.directories + 9 * 8, tls, 40)
        self.probe(data, reason="pre-entry TLS callback effects")
        base, = struct.unpack_from("<Q", data, layout.opt + 24)
        struct.pack_into("<QQ", data, layout.file_offset(tls) + 16, base + cell + 4, 0)
        self.probe(data, reason="loader write overlaps writable pointer cell")

        data = self.image()
        layout = Layout(data)
        header = layout.section_header(layout.directory(3)[0])
        struct.pack_into("<I", data, header + 36, layout.u32(header + 36) | 0x80000000)
        self.probe(data, reason="stable recorded guest entry")

    def test_iat_ownership(self):
        def via(slot):
            return self.image(edits=[("movq cell(%rip)", f"movq {slot}(%rip)")])

        data = via("__imp___iob_func")
        labels, rows = self.probe(data)
        self.assertIn(f"binding {labels['invoke']} __iob_func", rows)
        self.assertFalse(any(row.startswith("register ") for row in rows))
        self.probe(via("__imp_Unknown"), reason="msvcrt.dll!Unknown")
        for delta in (-4, 4, 8, 12):
            with self.subTest(delta=delta):
                data = via(f"__imp___iob_func{delta:+}")
                layout = Layout(data)
                iat = layout.imported_slots()["msvcrt.dll", "__iob_func"]
                # Only descriptor ownership remains, including its null terminator.
                struct.pack_into("<II", data, layout.directories + 8 * 12, 0, 0)
                names, rows = self.probe(data, reason="no complete validated IAT slot")
                self.assertIn(f"failure {names['invoke']} {iat + delta}", rows)

        data = self.image()
        layout = Layout(data)
        cell, = layout.dir64_fields()
        struct.pack_into("<II", data, layout.directories + 8 * 12, cell + 4, 8)
        self.probe(data, reason="no complete validated IAT slot")
        struct.pack_into("<II", data, layout.directories + 8 * 12, cell, 0)
        self.probe(data, "raw", "incomplete import address table directory", "INVALID_PE")

    def test_bound_import_owns_the_writable_cell(self):
        # Even a valid function VA with a DIR64 relocation cannot rescue a failed import.
        data = self.image()
        layout = Layout(data)
        cell, = layout.dir64_fields()
        owner = layout.file_offset(layout.directory(1)[0])
        struct.pack_into("<II", data, owner, 0, 1)  # bound, no independent lookup
        struct.pack_into("<I", data, owner + 16, cell)
        names, rows = self.probe(data, reason="bound IAT has no independent import lookup table")
        self.assertIn(f"failure {names['invoke']} {cell}", rows)

    def test_unrelated_invalid_ownership_precedes_local_proof(self):
        original = self.image(extra=".text\ncallq GetLastError")
        layout = Layout(original)
        cell, = layout.dir64_fields()
        start = layout.file_offset(layout.directory(1)[0])
        for reason in ("overlapping IAT slot ownership", "lookup and address table disagree"):
            with self.subTest(reason=reason):
                data = original.copy()
                if "overlapping" in reason:
                    data[start + 20:start + 40] = data[start:start + 20]
                else:
                    struct.pack_into("<Q", data, layout.file_offset(layout.u32(start + 16)), 0)
                _, rows = self.probe(data, "raw", reason, "INVALID_PE")
                refusal, = (row for row in rows if row.startswith("failure "))
                self.assertEqual(int(refusal.split()[2]), cell)


if __name__ == "__main__":
    CONTRACT, MC, LINK, DLLTOOL = sys.argv[1:5]
    unittest.main(argv=[sys.argv[0], *sys.argv[5:]])
