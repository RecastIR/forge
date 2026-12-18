"""Static compiler checks for a stack-saved ordinary import and relative switches."""
from pathlib import Path
import struct

from pe_layout import Layout


SOURCE = (Path(__file__).parents[1] / "fixtures/executable-saved-import.s").read_text()
TABLES = (("option", "options", 119, 20), ("byte", "bytes_table", 42, 5),
          ("memory", "choices", 14, 12))


def chain(count):
    rows = []
    for i in range(count):
        next_label = f"setup{i + 1}" if i + 1 < count else "again"
        rows.append(f"""
setup{i}:
    leaq first(%rip), %rcx
    leaq second(%rip), %rdx
    nop
reload{i}:
    movq 56(%rsp), %rax
invoke{i}:
    callq *%rax
    testl %eax, %eax
    jne {next_label}
    jmp done""")
    return "\n".join(rows)


def switches(reverse):
    # In the second variant a new direct callee suspends the producer until
    # both later tables are resolved. A separate binding witnesses the order.
    arms, tables, exports = [], [], []
    for name, table, count, distinct in TABLES:
        targets = [f"{name}_arm{i}" for i in range(distinct)]
        exports.extend(targets + [table])
        exports.extend(f"{name}_{role}" for role in ("cmp", "ja", "index", "load", "add", "jump"))
        for index, label in enumerate(targets):
            destination = {("option", 0): "producer", ("option", 1): "byte",
                           ("option", 2): "memory_cmp", ("byte", 0): "memory_cmp",
                           ("memory", 8): "marker_path"}.get(
                               (name, index), "carry" if index == distinct - 1 else "done")
            delay = "callq delayed\n    " if reverse and destination == "producer" else ""
            arms.append(f"{label}: {delay}jmp {destination}")
        entries = [targets[i % distinct] for i in range(count)]
        if reverse:
            entries.reverse()
        tables.append(f"{table}:")
        tables.extend(f"    .long {label} - {table}" for label in entries)
    return "\n".join(arms), "\n".join(tables), exports


class SavedImports:
    def saved_image(self, edits=(), *, reverse=False, count=13):
        arms, tables, names = switches(reverse)
        source = SOURCE.replace("# chain", chain(count)).replace("# arms", arms).replace("# tables", tables)
        names += ["entry", "sample", "seed", "save", "selector", "done", "memory_base", "byte_base",
                  "setup0", "marker"]
        names += [f"{prefix}{i}" for i in range(count) for prefix in ("invoke", "reload")]
        for before, after in edits:
            self.assertEqual(source.count(before), 1, before)
            source = source.replace(before, after)
        return self.assemble(".globl " + ", ".join(names) + "\n" + source, "entry", names)

    def saved_probe(self, data, mode="inspect", failure=None):
        result = self.run_probe(data, mode)
        rows = result.stdout.splitlines()
        labels = {name: int(value) for name, value in
                  (row.split()[1:] for row in rows if row.startswith("label "))}
        self.assertEqual(result.returncode, int(failure is not None), result.stderr)
        if failure is None:
            self.assertEqual(result.stderr, "")
        else:
            self.assertIn(failure, result.stderr)
        return labels, rows

    def test_saved_switches(self):
        for reverse in (False, True):
            data = self.saved_image(reverse=reverse)
            layout = Layout(data)
            slot = layout.imported_slots()["msvcrt.dll", "_stricmp"]
            for mode, base in (("saved", 0x140000000), ("saved-rebased", 0x143210000)):
                with self.subTest(reverse=reverse, mode=mode):
                    names, rows = self.saved_probe(data, mode)
                    self.assertIn(f"verified {base}", rows)
                    sites = [names["seed"], *(names[f"invoke{i}"] for i in range(13))]
                    expected = [names["marker"], *sites] if reverse else [*sites, names["marker"]]
                    self.assertEqual([int(r.split()[1]) for r in rows if r.startswith("binding ")], expected)
                    self.assertEqual([r for r in rows if r.startswith("import ") and "_stricmp" in r],
                                     [f"import {site} _stricmp {slot} 0" for site in sites])
                    self.assertEqual(names["memory_jump"] + 2, names["setup0"])
                    self.check_switches(data, names, rows, base)

    def test_saved_ir_requires_both_stores(self):
        for reverse in (False, True):
            data = self.saved_image(reverse=reverse)
            for mode in ("omit-data", "omit-marks", "omit-data-rebased", "omit-marks-rebased"):
                with self.subTest(reverse=reverse, mode=mode):
                    result = self.run_probe(data, mode)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertEqual(result.stderr.strip(), "missing saved pointer or marks")

    def check_switches(self, data, names, rows, base):
        layout = Layout(data)
        switches_seen = [list(map(int, r.split()[1:])) for r in rows if r.startswith("switch ")]
        self.assertEqual(len(switches_seen), 3)
        for (name, table, count, distinct), actual in zip(TABLES, switches_seen, strict=True):
            expected = [names[f"{name}_{role}"] for role in ("jump", "cmp", "ja", "load")]
            self.assertEqual(actual[:6], [*expected, names[table], names["done"]])
            words = struct.unpack_from(f"<{count}i", data, layout.file_offset(names[table]))
            self.assertEqual([base + rva for rva in actual[6:]],
                             [base + names[table] + offset for offset in words])
            self.assertEqual(set(actual[6:]), {names[f"{name}_arm{i}"] for i in range(distinct)})

    def refused(self, data, reason, label, mode="inspect", provisional=None):
        names, rows = self.saved_probe(data, mode, reason)
        self.assertTrue(any(r.startswith(f"failure {names[label]} ") for r in rows), rows[-8:])
        self.assertFalse(any(r.startswith(("import ", "switch ")) for r in rows), rows[-8:])
        if provisional is not None:
            calls = [int(r.split()[1]) for r in rows if r.startswith("binding ") and "_stricmp" in r]
            self.assertEqual(calls, [names[name] for name in provisional])

    def test_saved_effects(self):
        data = self.saved_image()
        reason = "unproved returning effects"
        self.refused(data, reason, "invoke0", "unknown", ["seed"])
        self.refused(data, reason, "invoke0", "ambiguous", ["seed"])
        # Keep the saved source but bind an independently preserving seed.
        # The first saved import may bind without using its own return effect.
        seed = ("seed:", "movq __imp_atoi(%rip), %rax\nseed:")
        data = self.saved_image([seed])
        self.refused(data, reason, "invoke1", "unknown", ["invoke0"])
        self.saved_probe(self.saved_image([seed], count=1), "unknown")

        for displacement in (24, 31, 32, 39, 40):
            with self.subTest(displacement=displacement):
                adjustments = [(f"{op}56(%rsp)", f"{op}{displacement}(%rsp)")
                               for op in ("movq %rax, ", "movq ")]
                data = self.saved_image(adjustments, count=1)
                if displacement < 32:
                    self.refused(data, reason, "invoke0")
                else:
                    self.saved_probe(data)
                if displacement < 40:
                    self.refused(data, reason, "invoke0", "stack-arguments")
                else:
                    self.saved_probe(data, "stack-arguments")

    def test_saved_bytes(self):
        for text, reason in [
            ("movb $1, 63(%rsp)", "overlapping write"),
            ("movw $1, 55(%rsp)", "overlapping write"),
            ("movl $0, 60(%rsp)", "overlapping write"),
            ("movq %rdx, 57(%rsp)", "overlapping write"),
            ("movq %rdx, 56(%rsp)", "clobbered import register"),
            ("leaq 56(%rsp), %rdx\nmovb $0, (%rdx)", "unknown stack address"),
            ("movq %rax, (%rsp,%rdx,2)", "unknown stack address"),
            ("xchgq %rdx, 56(%rsp)", "unknown write"),
            ("rep stosq", "unknown write"),
            ("addq $80, %rsp\nsubq $80, %rsp", "stack movement"),
            ("movb $0, %spl", "stack movement"),
            ("pushq %rcx\npopq %rcx", "stack movement"),
            ("callq choose", "unproved returning effects"),
            ("callq strlen", "unproved returning effects"),
            ("callq _onexit", "unproved returning effects"),
        ]:
            with self.subTest(text=text):
                data = self.saved_image([("setup0:", "setup0:\n" + text)], count=1)
                self.refused(data, reason, "invoke0")
        self.saved_probe(self.saved_image([("setup0:", "setup0:\nmovb $1, 55(%rsp)\nmovq %rdx, 64(%rsp)")]))

    def test_saved_frame(self):
        # Nested SUB does not prove a floor. A tested return or a checked push can.
        edits = [("callq choose", "movl $1, %eax"), ("jne again", "jne done")]
        self.refused(self.saved_image(edits, count=1), "outside active frame", "invoke0")
        # Even a bound register call cannot fund the frame of another saved
        # call. Its return can carry existing RSP facts through a loop.
        register = "movq __imp_atoi(%rip), %rax\ncallq *%rax"
        edits = [("callq choose", register), ("jne again", "jne done")]
        self.refused(self.saved_image(edits, count=1), "outside active frame", "invoke0")
        self.saved_probe(self.saved_image([("producer:", "producer:\n" + register)]))
        for offset in (145, 152, 160):
            edits = [("movq %rax, 56(%rsp)", f"movq %rax, {offset}(%rsp)"),
                     ("movq 56(%rsp)", f"movq {offset}(%rsp)")]
            self.refused(self.saved_image(edits, count=1), "outside active frame", "invoke0")
        # Late path to the same instruction with a conflicting depth.
        edits = [("memory_arm0: jmp done", "memory_arm0: subq $16, %rsp\njmp producer")]
        self.refused(self.saved_image(edits), "unproved stack frame", "invoke0")

    def test_saved_sources_and_aliases(self):
        # A direct thunk isolates the saved register from the seed's own proof.
        seed = ("seed:\n    callq *%rax", "seed:\n    callq _stricmp")
        for edit, reason in [
            (("save:", "movb $1, %ah\nsave:"), "clobbered import register"),
            (("save:", "movl %eax, %eax\nsave:"), "clobbered import register"),
            (("invoke0:", "movb $1, %al\ninvoke0:"), "unsupported register call"),
            (("invoke0:", "addq $80, %rsp\ninvoke0:"), "instruction after saved import reload"),
            (("movq 56(%rsp), %rax", "movl 56(%rsp), %eax"), "unsupported register call"),
            (("movq %rax, 56(%rsp)", "movl %eax, 56(%rsp)"), "overlapping write"),
        ]:
            with self.subTest(edit=edit):
                self.refused(self.saved_image([seed, edit], count=1), reason, "invoke0")
        self.refused(self.saved_image(), "unsupported register call", "seed", mode="function")
        data = self.saved_image([seed, ("__imp__stricmp(%rip)", "selector(%rip)")], count=1)
        names, rows = self.saved_probe(data, failure="no complete validated IAT slot")
        self.assertIn(f"failure {names['invoke0']} {names['selector']}", rows)
        self.assertFalse(any(r.startswith(f"import {names['invoke0']} ") for r in rows))

    def test_saved_binding_failure_order(self):
        # The first saved CALL binds the slot. A dead thunk adds a second descriptor
        # for the overlap case without requesting a binding on the executed path.
        edits = [("seed:\n    callq *%rax", "seed:\n    xorl %eax, %eax"),
                 ("marker_path:", "callq GetLastError\nmarker_path:")]
        original = self.saved_image(edits, count=2)
        names, _ = self.saved_probe(original)
        layout = Layout(original)
        slot = layout.imported_slots()["msvcrt.dll", "_stricmp"]
        start = layout.file_offset(layout.directory(1)[0])
        branch = layout.file_offset(names["invoke0"]) + 4
        self.assertEqual(original[branch], 0x75)
        for second in (False, True):
            # Retarget JNE to its fallthrough. Keep both CALL RVAs fixed.
            data = original.copy()
            if not second:
                data[branch + 1] = 0
            _, rows = self.saved_probe(data, "raw")
            self.assertEqual(sum("_stricmp" in r for r in rows if r.startswith("import ")),
                             1 + second)

            for reason in ("overlapping IAT slot ownership", "lookup and address table disagree"):
                with self.subTest(reason=reason, second=second):
                    bad = data.copy()
                    if reason.startswith("overlapping"):
                        bad[start + 20:start + 40] = data[start:start + 20]
                    else:
                        struct.pack_into("<Q", bad, layout.file_offset(slot), 0)
                    failure = self.run_probe(bad, "raw")
                    self.assertEqual(failure.returncode, 1, failure.stderr)
                    self.assertTrue(failure.stderr.startswith("INVALID_PE "), failure.stderr)
                    self.assertIn(reason, failure.stderr)
                    self.assertIn(f"failure {names['invoke0']} {slot}", failure.stdout.splitlines())
                    self.assertFalse(any(r.startswith("import ") for r in failure.stdout.splitlines()))

    def test_saved_unknown_import_order(self):
        # A valid direct thunk must survive the later refusal in the partial group.
        edits = [("seed:\n    callq *%rax", "seed:\n    callq _stricmp"),
                 ("__imp__stricmp(%rip)", "__imp_Unknown(%rip)")]
        # Also place the dependent site first in address order.
        first, second = chain(2).split("setup1:")
        backward = [(chain(2), "setup1:" + second + first)]
        for count, extra in ((1, []), (2, []), (3, []), (2, backward)):
            with self.subTest(count=count, backward=bool(extra)):
                data = self.saved_image(edits + extra, count=count)
                names, rows = self.saved_probe(data, failure="unsupported import msvcrt.dll!Unknown")
                slot = Layout(data).imported_slots()["msvcrt.dll", "Unknown"]
                self.assertIn(f"failure {names['invoke0']} {slot}", rows)
                self.assertIn("failed-import msvcrt.dll Unknown", rows)
                if extra:
                    self.assertLess(names["invoke1"], names["invoke0"])
                self.assertEqual([r.split()[1:3] for r in rows if r.startswith("import ")],
                                 [[str(names["seed"]), "_stricmp"]])

    def test_saved_late_paths(self):
        for suffix in ("", "callq delayed\n"):
            for producer in ("__imp__stricmp", "__imp_atoi"):
                code = f"{suffix}movq {producer}(%rip), %r10\nmovq %r10, 56(%rsp)\njmp setup0"
                data = self.saved_image([("memory_arm0: jmp done", "memory_arm0: " + code)])
                if producer == "__imp__stricmp":
                    self.saved_probe(data)
                else:
                    self.refused(data, "conflicting import load", "invoke0", provisional=["seed"])

        # Re-enter the first reload after the same or a later CALL. Neither
        # service can supply the evidence for resolving its own dependency.
        for i in (0, 1):
            data = self.saved_image([(f"jne setup{i + 1}", "jne setup0")], count=3)
            self.refused(data, "unproved returning effects", "invoke0", provisional=["seed"])

    def test_saved_budgets(self):
        # Nine states/edges include the target and the final edge to the RIP load.
        # Each immediately reconverging conditional contributes two parallel edges.
        for branches, padding, reason in [
            (0, 247, None), (0, 248, "state budget"),
            (123, 1, None), (123, 2, "predecessor budget"),
        ]:
            with self.subTest(branches=branches, padding=padding):
                code = "\nje 1f\n1:" * branches + "\nnop" * padding
                data = self.saved_image([("setup0:", "setup0:" + code)], count=1)
                if reason:
                    self.refused(data, reason, "invoke0")
                else:
                    self.saved_probe(data)
        data = self.saved_image([("producer:", "producer:\n.rept 1024\nnop\n.endr")], count=1)
        self.refused(data, "frame position budget", "invoke0")

    def test_saved_guard_operands(self):
        for edit in [
            ("cmpb $41, %al", "cmpb $41, %ah"),
            ("byte_ja:\n    ja", "byte_ja:\n    jg"),
            ("movzbl %al, %eax", "movzbl %ah, %eax"),
            ("movzbl %al, %eax", "movzbl %cl, %eax"),
            ("movzbl %al, %eax", "movsbl %al, %eax"),
            ("movzbl %al, %eax", "movzbl %al, %ecx"),
            ("movzbl %al, %eax", "movl %eax, %eax"),
            ("byte_index:", "movb $42, %al\nbyte_index:"),
            ("byte_load:\n    movslq (%rdx,%rax,4)", "byte_load:\n    movslq (%rdx,%rax,8)"),
            ("leaq bytes_table(%rip), %rdx", "leaq bytes_table(%rip), %rax"),
        ]:
            with self.subTest(edit=edit):
                data = self.saved_image([edit])
                self.refused(data, "unrecognized relative", "byte_jump")

        for edit, reason in [
            (("memory_ja:\n    ja", "memory_ja:\n    jg"), "unproven jump-table"),
            (("movl selector(%rip), %eax", "movl selector+1(%rip), %eax"), "unproven live"),
            (("movl selector(%rip), %eax", "movl selector(%rip), %ecx"), "unproven jump-table"),
            (("memory_index:", "movb $14, selector(%rip)\nmemory_index:"), "unproven jump-table"),
            (("memory_index:", "callq choose\nmemory_index:"), "unproven jump-table"),
            (("cmpl $13, selector", "cmpl $-1, selector"), "exceeds recovery budget"),
            (("selector:\n    .space 8", "selector:\n    .space 3"), "unproven live"),
        ]:
            with self.subTest(edit=edit):
                self.refused(self.saved_image([edit]), reason, "memory_jump")

        # The byte immediate is unsigned even when MC reports a negative value.
        for bound in (128, 255):
            suffix = f".rept {bound + 1 - 42}\n.long byte_arm1 - bytes_table\n.endr\n"
            edits = [("cmpb $41, %al", f"cmpb ${bound}, %al"), ("choices:", suffix + "choices:")]
            names, rows = self.saved_probe(self.saved_image(edits))
            match, = (r.split() for r in rows if r.startswith(f"switch {names['byte_jump']} "))
            self.assertEqual(len(match[7:]), bound + 1)
            self.assertEqual(int(match[-1]), names["byte_arm1"])

        # Avoid every register CALL. A function-only analysis cannot borrow
        # the single managed execution guarantee for two mutable reads.
        edits = [("option_arm0: jmp producer", "option_arm0: jmp done"),
                 ("memory_arm8: jmp marker_path", "memory_arm8: jmp done")]
        data = self.saved_image(edits)
        self.saved_probe(data)
        self.refused(data, "unproven jump-table", "memory_jump", mode="function")

    def test_saved_guard_entries(self):
        # Each independent entry is revealed by a later table or by its own arm.
        for name, _, _, _ in TABLES:
            roles = ["ja", "index", "load", "add", "jump"]
            if name != "option":
                roles.append("base")
            for role in roles:
                with self.subTest(name=name, role=role):
                    target = f"{name}_{role}"
                    data = self.saved_image([("memory_arm0: jmp done", f"memory_arm0: jmp {target}")])
                    self.refused(data, "edge bypasses proof", f"{name}_jump")
        self.saved_probe(self.saved_image([("memory_arm0: jmp done", "memory_arm0: jmp memory_cmp")]))
        data = self.saved_image([("memory_arm0: jmp done", "memory_arm0: movb $1, %dil\njmp option_cmp")])
        self.refused(data, "address definition lost on an incoming path", "option_jump")

    def test_saved_restored_and_resumed(self):
        for target, reason, site in [
            ("memory_cmp", None, None),
            ("byte_index", "edge bypasses proof", "byte_jump"),
            ("memory_index", "edge bypasses proof", "memory_jump"),
            ("setup0", "unproved returning effects", "invoke0"),
        ]:
            direct = [("memory_arm0: jmp done", f"memory_arm0: callq delayed\njmp {target}")]
            guard = f"movl $1, %ecx\nretest: cmpl $1, %ecx\njle 1f\njmp {target}\n1:"
            restored = [("again:", f"again: {guard}"),
                        ("memory_arm0: jmp done", "memory_arm0: jmp retest")]
            for edits in (direct, restored):
                with self.subTest(target=target, restored=edits is restored):
                    data = self.saved_image(edits)
                    if reason:
                        self.refused(data, reason, site)
                    else:
                        self.saved_probe(data)

    def test_saved_layout(self):
        original = self.saved_image()
        names, _ = self.saved_probe(original)
        layout = Layout(original)
        with self.assertRaises(ValueError):
            layout.file_offset(names["selector"])  # The live dword has no initial file bytes.
        for flags in (0x10000000, 0x04000000, 0x02000000, 0x20000000):
            with self.subTest(flags=flags):
                data = original.copy()
                field = layout.section_header(names["selector"]) + 36
                struct.pack_into("<I", data, field, layout.u32(field) | flags)
                self.refused(data, "unproven live", "memory_jump")
        data = original.copy()
        field = layout.section_header(names["options"]) + 36
        struct.pack_into("<I", data, field, layout.u32(field) | 0x80000000)
        self.refused(data, "stable, read-only", "option_jump")

        # Move the fixture's one relocation, without changing its initial bytes.
        fixup, = layout.dir64_fields().values()
        for label, reason, site in [
            ("bytes_table", "relocated table entry", "byte_jump"),
            ("choices", "relocated table entry", "memory_jump"),
            ("selector", "unproven live", "memory_jump"),
        ]:
            data = original.copy()
            rva = names[label]
            struct.pack_into("<I", data, fixup - 8, rva & ~4095)
            struct.pack_into("<H", data, fixup, 0xa000 | (rva & 4095))
            self.refused(data, reason, site)

        # LEA points at just two remaining mapped bytes of immutable data.
        data = original.copy()
        section = layout.section_header(names["choices"])
        end = layout.u32(section + 12) + min(layout.u32(section + 8), layout.u32(section + 16))
        lea = names["memory_base"]
        struct.pack_into("<i", data, layout.file_offset(lea) + 3, end - 2 - (lea + 7))
        self.refused(data, "truncated table entry", "memory_jump")

        for table, index, target, message, site in [
            ("choices", 13, names["selector"], "outside executable image", "memory_jump"),
            ("bytes_table", 41, names["byte_load"] + 1, "enters an instruction", "byte_jump"),
            ("options", 118, names["entry"], "outside validated function", "option_jump"),
        ]:
            with self.subTest(table=table):
                data = original.copy()
                offset = layout.file_offset(names[table]) + 4 * index
                struct.pack_into("<i", data, offset, target - names[table])
                self.refused(data, message, site)

    def test_saved_activation_replay(self):
        # Admitting the callback makes this body an independent origin after
        # ordinary discovery. The final notification pass must not leak its calls.
        edit = ("done:\n", "done:\n    leaq sample(%rip), %rcx\n    callq _onexit\n")
        self.refused(self.saved_image([edit]), "late origin", "invoke0", provisional=["seed"])

    def test_saved_caller_input_replay(self):
        # Another direct caller becomes visible only after the original body
        # can return. Its EDX disagrees, restoring an edge into a proven range.
        for target, reason, site in [("memory_index", "unproven jump-table index bounds", "memory_jump"),
                                     ("setup0", "stack movement across saved import", "invoke0")]:
            branch = f"cmpl $2, %edx\nje 1f\njmp {target}\n1: leaq options"
            prefix = ("leaq options", branch)
            first = "movl $2, %edx\ncallq sample"
            self.saved_probe(self.saved_image([prefix, ("callq sample", first)]))
            late = first + "\nmovl $1, %edx\ncallq sample"
            self.refused(self.saved_image([prefix, ("callq sample", late)]), reason, site,
                         provisional=[])
