"""PE-entry recovery and static IR checks. Never execute the generated guest."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from checked_call import CheckedCalls
from pe_layout import Layout
from saved_import import SavedImports


SOURCE = (Path(__file__).parents[1] / "fixtures/executable-local-call.s").read_text()
LABELS = ("entry", "accessor", "cell", "load_cell", "invoke", "resume", "nested")


class LocalCall(CheckedCalls, SavedImports, unittest.TestCase):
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

    def image(self, *, prior="", between="", later="", outer=None, extra="", edits=(), exports=()):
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
        entry = "root" if outer is not None else "entry"
        return self.assemble(code + extra, entry, (*LABELS, *exports))

    def assemble(self, code, entry, exports):
        (self.folder / "case.s").write_text(code + "\n")
        subprocess.run([MC, "-triple=x86_64-pc-windows-msvc", "-filetype=obj", "case.s", "-o", "case.obj"],
                       cwd=self.folder, check=True, timeout=30)
        subprocess.run([LINK, "/threads:1", "/nodefaultlib", "/timestamp:0", f"/entry:{entry}",
                        "/subsystem:console", "/out:case.exe", "case.obj", "crt.lib", "kernel.lib",
                        *("/export:" + label for label in exports)],
                       cwd=self.folder, check=True, timeout=30)
        return bytearray((self.folder / "case.exe").read_bytes())

    def run_probe(self, data, mode):
        pe = self.folder / "input.exe"
        pe.write_bytes(data)
        return subprocess.run([CONTRACT, mode, pe], cwd=self.folder, text=True,
                              capture_output=True, timeout=30)

    def probe(self, data, mode="inspect", reason=None, code="LIFT_UNSUPPORTED_CONTROL_FLOW"):
        result = self.run_probe(data, mode)
        self.assertEqual(result.returncode, int(reason is not None), result.stderr + result.stdout)
        rows = result.stdout.splitlines()
        labels = {name: int(value) for name, value in
                  (row.split()[1:] for row in rows if row.startswith("label "))}
        if reason is not None:
            self.assertTrue(result.stderr.startswith(code + " "), result.stderr)
            self.assertIn(reason, result.stderr)
            self.assertNotIn("register ", result.stdout, "provisional local target leaked into partial group")
            if labels:
                self.assertIn(f"failure {labels['invoke']} ", result.stdout)
        else:
            self.assertEqual(result.stderr, "")
        return labels, rows

    def recovered(self, data, mode="inspect", returns=True):
        labels, rows = self.probe(data, mode)
        self.assertEqual([row for row in rows if row.startswith("register ")], [
            "register " + " ".join(str(labels[name]) for name in
                                   ("entry", "invoke", "load_cell", "accessor", "resume"))])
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
