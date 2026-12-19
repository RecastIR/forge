"""Static PE-entry dispatch checks. Only the host compiler probe runs."""
import struct

from pe_layout import Layout


BASES = (0x140000000, 0x143210000)
ALIAS = """leaq cell-8(%rip), %rdx
    leaq second(%rip), %rax
    movq %rax, 8(%rdx)"""
TERMINAL = "subq $40, %rsp\nxorl %ecx, %ecx\ncallq exit\nhlt"
DELAY = "subq $40, %rsp\ncallq delayed\naddq $40, %rsp\nretq"
NO_SLOT = "no complete validated IAT slot"


def combined_image(case, reverse):
    return case.saved_image([
        ("done:\n    xorl %eax, %eax", "done:\n    callq *dispatch_cell(%rip)\n    xorl %eax, %eax"),
        ("    .quad entry", "    .quad entry\ndispatch_cell:\n    .quad choose"),
    ], reverse=reverse)


def procedure(name, body, *, frame=False):
    prologue = "subq $40, %rsp\n    .seh_stackalloc 40" if frame else ""
    return f"""
.text
.seh_proc {name}
{name}:
    {prologue}
    .seh_endprologue
    {body}
.seh_endproc
"""


def import_failures(case):
    for displacement in (-4, 4, 8, 12):
        # Retain descriptor ownership, including the null terminator.
        data = case.dispatch_image(transfer=f"callq *__imp_atoi{displacement:+}(%rip)")
        struct.pack_into("<II", data, Layout(data).directories + 8 * 12, 0, 0)
        yield f"partial{displacement}", data, NO_SLOT

    yield "unsupported", case.dispatch_image(transfer="callq *__imp_Unknown(%rip)"), "msvcrt.dll!Unknown"
    data = case.dispatch_image()
    layout = Layout(data)
    cell = min(layout.dir64_fields())
    struct.pack_into("<II", data, layout.directories + 8 * 12, cell + 4, 8)
    yield "aggregate", data, NO_SLOT
    malformed = data.copy()
    struct.pack_into("<II", malformed, layout.directories + 8 * 12, cell, 0)
    yield "malformed", malformed, "incomplete import address table directory"

    # The bound descriptor has an independent terminator and owns an otherwise
    # valid relocated private pointer. Failure must stay with the import.
    data = case.dispatch_image(extra=".text\ncallq atoi", alternative="0")
    layout = Layout(data)
    owner = layout.file_offset(layout.directory(1)[0])
    struct.pack_into("<II", data, owner, 0, 1)
    struct.pack_into("<I", data, owner + 16, min(layout.dir64_fields()))
    yield "bound", data, "bound IAT has no independent import lookup table"

    data = case.dispatch_image(extra=".text\ncallq atoi\ncallq GetLastError")
    layout = Layout(data)
    start = layout.file_offset(layout.directory(1)[0])
    data[start + 20:start + 40] = data[start:start + 20]
    yield "overlap", data, "overlapping IAT slot ownership"


class CheckedCalls:
    def dispatch_image(self, *, reverse=False, before="", after="addl $7, %eax", extra="",
                       transfer="callq *cell(%rip)", first="movl $101, %eax\n    retq",
                       second="movl $202, %eax\n    retq", initial="first", alternative="second",
                       exports=(), late_code=False, suffix="addq $40, %rsp\n    retq"):
        names = ("entry", "invoke", "resume", "first", "second", "cell", "alternate", *exports)
        source = ".globl " + ", ".join(names) + "\n"
        source += procedure("entry", f"""{before}
invoke:
    {transfer}
resume:
    {after}
    {suffix}""", frame=True)
        if late_code:
            source = source.replace(".text", '.section .zcode,"xr"')
        functions = [procedure("first", first), procedure("second", second)]
        source += "".join(reversed(functions) if reverse else functions)
        source += f"""
.data
.p2align 3
    .quad 0
cell:
    .quad {initial}
alternate:
    .quad {alternative}
    .quad 0
{extra}"""
        return self.assemble(source, "entry", names)

    def dispatch(self, data, mode, base, error=None):
        mode = "checked-" + mode + ("-rebased" if base == BASES[1] else "")
        result = self.run_probe(data, mode)
        self.assertEqual(result.returncode, int(error is not None), result.stderr)
        if error is not None:
            self.assertIn(error, result.stderr)
            self.assertEqual(result.stdout, "")
        else:
            self.assertEqual(result.stderr, "")
        return result

    def check_linked_bytes(self, data, names, alias):
        # Use the linked instructions, relocation directory and export RVAs,
        # independently of both the recovered call record and LLVM emission.
        layout = Layout(data)
        self.assertEqual(set(layout.dir64_fields()), {names["cell"], names["alternate"]})
        self.assertEqual(struct.unpack_from("<Q", data, layout.opt + 24)[0], BASES[0])
        for field, target, value in [("cell", "first", 101), ("alternate", "second", 202)]:
            va, = struct.unpack_from("<Q", data, layout.file_offset(names[field]))
            self.assertEqual(va, BASES[0] + names[target])
            start = layout.file_offset(names[target])
            self.assertEqual(data[start:start + 6], b"\xb8" + struct.pack("<I", value) + b"\xc3")

        def relative(pc, opcode, target):
            start = layout.file_offset(pc)
            self.assertEqual(data[start:start + len(opcode)], opcode)
            disp, = struct.unpack_from("<i", data, start + len(opcode))
            self.assertEqual(pc + len(opcode) + 4 + disp, target)

        pc = names["invoke"]
        relative(pc, b"\xff\x15", names["cell"])
        self.assertEqual(names["resume"], pc + 6)
        start = layout.file_offset(pc)
        self.assertEqual(data[start + 6:start + 9], bytes.fromhex("83 c0 07"))
        if alias:
            relative(pc - 18, bytes.fromhex("48 8d 15"), names["cell"] - 8)
            relative(pc - 11, bytes.fromhex("48 8d 05"), names["second"])
            self.assertEqual(data[start - 4:start], bytes.fromhex("48 89 42 08"))

    def test_checked_choices(self):
        for reverse in (False, True):
            for before in ("", ALIAS):
                data = self.dispatch_image(reverse=reverse, before=before)
                names, _ = self.saved_probe(data, failure=NO_SLOT)
                self.assertEqual(names["second"] < names["first"], reverse)
                self.check_linked_bytes(data, names, bool(before))
                for base in BASES:
                    self.dispatch(data, "off", base, NO_SLOT)
                    for pair in (False, True):
                        with self.subTest(reverse=reverse, alias=bool(before), base=base, pair=pair):
                            mode = ("pair" if pair else "one") + ("-alias" if before else "-oracle")
                            rows = self.dispatch(data, mode, base).stdout.splitlines()
                            targets = ["first", "second"] if pair else ["first"]
                            fields = ["entry", "invoke", "cell", "resume", *targets]
                            site = "cell " + " ".join(str(names[n]) for n in fields)
                            self.assertCountEqual(rows, [
                                site, *(f"body {names[n]} 1" for n in ["entry", *targets])])

    def test_checked_ir_negative_controls(self):
        data = self.dispatch_image(before=ALIAS)
        for change, error in [("alias", "wrong scalar access, RSP setup or transfer count"),
                              ("body", "missing selected body"),
                              ("early", "mutation before coverage"),
                              ("upper", "wrong set before frame mutation"),
                              ("return", "wrong protected return push")]:
            with self.subTest(change=change):
                result = self.run_probe(data, "checked-pair-break-" + change)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stderr.strip(), error)

    def test_checked_eligibility(self):
        data = self.dispatch_image()
        for mode in ("function", "other"):
            self.dispatch(data, mode, BASES[0], "requires the managed PE entry")
        for transfer, refusal in [("callq *(%rdx)", "unproven bounded table-call loop"),
                                  ("callq *%fs:cell(%rip)", "unsupported instruction prefix"),
                                  ("jmpq *cell(%rip)", NO_SLOT)]:
            with self.subTest(transfer=transfer):
                image = self.dispatch_image(transfer=transfer)
                self.assertEqual(self.dispatch(image, "one", BASES[0], refusal).stderr,
                                 self.dispatch(image, "off", BASES[0], refusal).stderr)
        bad = self.dispatch_image(transfer="callq *cell+1(%rip)")
        self.dispatch(bad, "one", BASES[0], "invalid private writable pointer cell")
        duplicate = self.dispatch_image(alternative="first")
        self.assertEqual(self.dispatch(duplicate, "pair", BASES[0]).stdout,
                         self.dispatch(duplicate, "one", BASES[0]).stdout)

        layout = Layout(data)
        for cell, fixup in layout.dir64_fields().items():
            offset = layout.file_offset(cell)
            initial, = struct.unpack_from("<Q", data, offset)
            for at, fmt, value, reason in [
                (offset, "<Q", 0, "outside the image"),
                (offset, "<Q", initial + 1, "stable recorded guest entry"),
                (offset, "<Q", initial ^ (1 << 32), "outside the image"),
                (fixup, "<H", 0, "exact DIR64"),
            ]:
                with self.subTest(field=cell, at=at, value=value):
                    copy = data.copy()
                    struct.pack_into(fmt, copy, at, value)
                    self.dispatch(copy, "pair", BASES[1], reason)
                    if cell == max(layout.dir64_fields()):
                        self.dispatch(copy, "one", BASES[1])

    def test_checked_entry_and_return_effects(self):
        for reverse in (False, True):
            reads = dict(second="movl %ecx, %eax\nretq", reverse=reverse)
            missing = self.dispatch_image(**reads)
            prepared = self.dispatch_image(**reads, before="movl $42, %ecx")
            partial = self.dispatch_image(second="retq", reverse=reverse)
            absent = self.dispatch_image(after="", suffix="", reverse=reverse)
            for base in BASES:
                with self.subTest(base=base, reverse=reverse):
                    self.dispatch(missing, "one", base)
                    self.dispatch(missing, "pair", base, "undefined incoming RCX")
                    self.dispatch(prepared, "pair", base)
                    self.dispatch(partial, "pair", base, "undefined incoming RAX")
                    self.dispatch(absent, "pair", base, "no in-function continuation")

    def test_checked_late_return(self):
        for reverse in (False, True):
            args = dict(reverse=reverse, first=TERMINAL, second=DELAY,
                        extra=procedure("delayed", "movl $212, %eax\nretq"))
            delayed = self.dispatch_image(**args)
            trap = self.dispatch_image(**args, after="hlt")
            done = self.dispatch_image(reverse=reverse, first=TERMINAL, second=TERMINAL,
                                       after="hlt", suffix="")
            names, _ = self.saved_probe(delayed, failure=NO_SLOT)
            for base in BASES:
                with self.subTest(base=base, reverse=reverse):
                    rows = self.dispatch(done, "pair-terminal", base).stdout.splitlines()
                    self.assertEqual([r.split()[2] for r in rows if r.startswith("body ")], ["0"] * 3)
                    self.assertNotIn("add i32 ", self.dispatch(done, "pair-dump", base).stdout)
                    self.dispatch(trap, "one", base)
                    self.dispatch(trap, "pair", base, "HLT")
                    rows = self.dispatch(delayed, "pair-late", base).stdout.splitlines()
                    self.assertIn(f"body {names['entry']} 1", rows)
                    self.assertIn(f"body {names['first']} 0", rows)
                    self.assertIn(f"body {names['second']} 1", rows)

    def test_checked_stale_input(self):
        # A is initially reachable only with EDX=2. Its first RET exposes
        # a second caller with EDX=1. Restore the alternate edge before lift.
        first = "cmpl $2, %edx\nje 1f\nmovl $111, %eax\nretq\n1: movl $101, %eax\nretq"
        for reverse in (False, True):
            args = dict(before="movl $2, %edx", reverse=reverse, second=TERMINAL)
            agree = self.dispatch_image(**args, first=first, after="movl $2, %edx\ncallq first")
            args["after"] = "movl $1, %edx\ncallq first"
            conflict = self.dispatch_image(**args, first=first)
            poison = self.dispatch_image(**args, first=first.replace("retq\n1:", "hlt\nretq\n1:"))
            names, _ = self.saved_probe(conflict, failure=NO_SLOT)
            for base in BASES:
                with self.subTest(base=base, reverse=reverse):
                    self.assertNotIn("revoked ", self.dispatch(agree, "pair", base).stdout)
                    self.assertIn(f"revoked {names['first'] + 3} conflicting incoming register value",
                                  self.dispatch(conflict, "pair", base).stdout.splitlines())
                    self.assertIn("store i64 111,", self.dispatch(conflict, "pair-dump", base).stdout)
                    self.dispatch(poison, "pair", base, "HLT")

    def test_checked_with_saved_imports(self):
        for reverse in (False, True):
            data = combined_image(self, reverse)
            names, _ = self.saved_probe(data, failure=NO_SLOT)
            slot = Layout(data).imported_slots()["msvcrt.dll", "_stricmp"]
            for base in BASES:
                with self.subTest(base=base, reverse=reverse):
                    self.dispatch(data, "off", base, NO_SLOT)
                    rows = self.dispatch(data, "one", base).stdout.splitlines()
                    self.check_switches(data, names, rows, base)
                    sites = [names["seed"], *(names[f"invoke{i}"] for i in range(13))]
                    self.assertEqual([row for row in rows if row.startswith("import ") and "_stricmp" in row],
                                     [f"import {site} _stricmp {slot} 0" for site in sites])
                    self.assertEqual(sum(row.startswith(f"cell {names['sample']} {names['done']} ")
                                         for row in rows), 1)

    def test_checked_import_precedence(self):
        for name, data, reason in import_failures(self):
            for base in BASES:
                with self.subTest(name=name, base=base):
                    off = self.dispatch(data, "off", base, reason)
                    self.assertEqual(self.dispatch(data, "one", base, reason).stderr, off.stderr)

        data = self.dispatch_image(transfer="callq *__imp_atoi(%rip)", before="leaq cell(%rip), %rcx")
        for base in BASES:
            ordinary = self.dispatch(data, "off", base)
            self.assertIn("@forge_rt_msvcrt_atoi", ordinary.stdout)
            self.assertNotIn("forge_observe_uncovered_call", ordinary.stdout)
            rows = self.dispatch(data, "pair", base).stdout
            self.assertIn(" atoi ", rows)
            self.assertNotIn("cell ", rows)

    def test_checked_loader_and_metadata(self):
        # TLS AddressOfIndex writes across the high dword of the pointer.
        data = self.dispatch_image(extra=".quad 0, 0, 0, 0, 0")
        layout = Layout(data)
        cell = min(layout.dir64_fields())
        tls = cell + 24
        struct.pack_into("<II", data, layout.directories + 9 * 8, tls, 40)
        struct.pack_into("<Q", data, layout.file_offset(tls) + 16, BASES[0] + cell + 4)
        self.dispatch(data, "one", BASES[0], "loader write overlaps writable pointer cell")

        for metadata in (True, False):
            data = self.dispatch_image()
            layout = Layout(data)
            target = layout.directory(3)[0] if metadata else layout.u32(layout.opt + 16)
            header = layout.section_header(target)
            struct.pack_into("<I", data, header + 36, layout.u32(header + 36) | 0x80000000)
            reason = "stable recorded guest entry" if metadata else "writable executable section"
            self.dispatch(data, "one", BASES[0], reason)

    def test_checked_address_restart(self):
        # Suspend the resumed caller at a later direct call, in the same
        # block. The helper must see the late return address as well.
        for reverse in (False, True):
            data = self.dispatch_image(
                reverse=reverse, first="leaq left(%rip), %rax\nretq",
                second="leaq right(%rip), %rax\nretq", after="movq %rax, %rcx\ncallq read",
                extra=procedure("read", "movl (%rcx), %eax\nretq") + """
.section .left,"dr"
left: .long 101
.section .right,"dr"
right: .long 202
""", exports=("left", "right"))
            names, _ = self.saved_probe(data, failure=NO_SLOT)
            for base in BASES:
                for mode in ("one", "pair"):
                    with self.subTest(base=base, mode=mode, reverse=reverse):
                        ir = self.dispatch(data, mode + "-dump", base).stdout
                        rows, = (line for line in ir.splitlines() if line.startswith("@image.ranges ="))
                        self.assertIn(f"i64 {base + names['left']}, i64 4,", rows)
                        right = f"i64 {base + names['right']}, i64 4,"
                        self.assertEqual(right in rows, mode == "pair")

    def test_checked_signed_displacement(self):
        # Place the caller after .data so the decoded disp32 is negative.
        data = self.dispatch_image(late_code=True, before=ALIAS)
        names, _ = self.saved_probe(data, failure=NO_SLOT)
        self.assertLess(names["cell"], names["resume"])
        self.check_linked_bytes(data, names, True)
        for base in BASES:
            self.dispatch(data, "pair-alias", base)

    def test_checked_hit_grants_no_preservation(self):
        # The subsequent register call still needs the full local proof.
        data = self.dispatch_image(after="movq cell(%rip), %rax\ncallq *%rax")
        for mode in ("one", "pair"):
            self.dispatch(data, mode, BASES[0], "unproved returning call effects")

    def test_checked_nonvolatile_union(self):
        for reverse in (False, True):
            # B violates the Windows nonvolatile convention. Its normal RET
            # still has to pass the caller's RBX bits and origin checks.
            data = self.dispatch_image(reverse=reverse, second="movl $505, %ebx\nmovl $202, %eax\nretq")
            for base in BASES:
                with self.subTest(reverse=reverse, base=base):
                    self.dispatch(data, "pair-nonvolatile", base)
                    self.dispatch(data, "one-oracle", base)
