"""Adversarial changes to copies of recorded rows and the three proposed switches."""

from copy import copy
from dataclasses import replace
import io
import sys
import unittest

from switches import (BASES, BYTE, CMP, MEMORY, OPTION, RELOAD, SWITCHES, layout,
                      relocate, signed_entries, windows)
from audit import caller, guard_inputs, held_base, reachable, recount, sources, validate
from inventory import Image, records, reverse
from application import FIRST, SAVE, spill


def events(rows, first, second, fault=None):
    """Replay the listing's event order under synthetic values and read faults."""
    path = []
    pc = CMP
    while pc <= MEMORY:
        row = rows[pc]
        match row.op:
            case "CMP32mi8":
                path.append("cmp-read")
                if fault == "cmp-read":
                    return path
            case "JCC_4":
                path.append("ja")
                if first >= SWITCHES[MEMORY].count:
                    return path + [row.targets[0]]
            case "MOV32rm":
                path.append("reload")
                if fault == "reload":
                    return path
                index = second
            case "LEA64r":
                path.append("lea")
            case "MOVSX64rm32":
                path.append(("table-read", 4 * index))
                if fault == "table-read" or index >= SWITCHES[MEMORY].count:
                    # End the observation at the first unsupported address.
                    return path
                path.append("sign-extend")
            case "ADD64rr":
                path.append("add-flags")
            case "JMP64r":
                return path + ["dispatch64"]
            case _:
                raise ValueError(hex(pc))
        pc = row.after
    raise ValueError("missing dispatch")


class Challenge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = signed_entries(sys.stdin.buffer)
        cls.image = Image("Release")
        cls.rows = cls.image.rows
        windows(cls.rows, BASES[0])
        cls.plain = caller(cls.image)
        cls.tables = relocate(cls.rows, cls.entries, BASES[0])
        cls.full, _, _ = validate(cls.rows, cls.plain, cls.tables)
        cls.graph, cls.loads, _ = sources(cls.image, BASES[0], cls.full)
        cls.calls = tuple(cls.rows[q].after for q in cls.loads)

    def test_read_order(self):
        self.assertEqual(events(self.rows, 0, 0, "cmp-read"), ["cmp-read"])
        for value in (14, 0x80000000, 0xffffffff):
            self.assertEqual(events(self.rows, value, 0, "reload"), ["cmp-read", "ja", 0x17d09])
        prefix = ["cmp-read", "ja", "reload"]
        for k in range(14):
            read = prefix + ["lea", ("table-read", 4 * k)]
            self.assertEqual(events(self.rows, k, k, "reload"), prefix)
            self.assertEqual(events(self.rows, k, k, "table-read"), read)
            self.assertEqual(events(self.rows, k, k),
                             read + ["sign-extend", "add-flags", "dispatch64"])
        self.assertEqual(events(self.rows, 13, 14)[-1], ("table-read", 56))

    def test_operand_checks(self):
        for pc, changes in (
            (CMP, dict(op="CMP8mi")),
            (0x178cf, dict(text="jg 0x140017d09")),
            (0x178cf, dict(targets=(RELOAD,))),
            (RELOAD, dict(rip=0x237a5)),
            (RELOAD, dict(text="mov ax, word ptr [rip + 0xbec9]")),
            (0x178db, dict(text="lea rdx, [rip + 0x3826]")),
            (0x178e2, dict(text="movsxd rax, dword ptr [rdx + 8*rax]")),
            (0x178e6, dict(text="add eax, edx")),
            (MEMORY, dict(text="jmp rdx")),
            (0x1746f, dict(text="mov ax, ax")),
            (0x175c8, dict(text="movzx eax, ah")),
        ):
            with self.subTest(pc=hex(pc), changes=changes), self.assertRaises(ValueError):
                windows({**self.rows, pc: replace(self.rows[pc], **changes)}, BASES[0])

    def test_late_edges_and_roots(self):
        pred = reverse(self.full)
        for jump, spec in SWITCHES.items():
            # An extra backedge to the comparison rechecks the entire condition.
            start = spec.compare
            guard_inputs(self.rows, {**pred, start: pred[start] + (jump,)})
            for pc in self.full:
                if start < pc <= jump:
                    with self.assertRaisesRegex(ValueError, "bypass"):
                        guard_inputs(self.rows, pred, roots=(pc,))
                    with self.assertRaisesRegex(ValueError, "bypass"):
                        guard_inputs(self.rows, {**pred, pc: pred[pc] + (MEMORY,)})
        # A later switch can invalidate a different switch, even after local success.
        for target in (0x17469, 0x175c8, RELOAD):
            bad = {**self.tables, MEMORY: (target, *self.tables[MEMORY][1:])}
            with self.assertRaisesRegex(ValueError, "bypass"):
                validate(self.rows, self.plain, bad)
        # A late write on a byte-switch backedge breaks the first held base.
        bad = {**self.rows, 0x1776f: replace(self.rows[0x1776f], text="xor edi, edi")}
        held_base(bad, reachable({**self.full, BYTE: ()}))
        with self.assertRaisesRegex(ValueError, "RDI loss"):
            held_base(bad, self.full)

    def test_bad_ledger(self):
        with self.assertRaisesRegex(ValueError, "wrong tables"):
            signed_entries(io.BytesIO(b""))
        for jump, group in self.entries.items():
            with self.assertRaisesRegex(ValueError, "length"):
                relocate(self.rows, {**self.entries, jump: group[:-1]}, BASES[0])
            for k, (offset, target) in enumerate(group):
                bad = list(group)
                bad[k] = (offset + 1, target)
                with self.assertRaisesRegex(ValueError, "entry"):
                    relocate(self.rows, {**self.entries, jump: bad}, BASES[1])
        # Preserve the set and multiplicities while swapping two unequal destinations.
        row = self.rows[MEMORY]
        ordered = list(row.targets)
        ordered[1], ordered[2] = ordered[2], ordered[1]
        with self.assertRaisesRegex(ValueError, "entry"):
            relocate({**self.rows, MEMORY: replace(row, targets=ordered)}, self.entries, BASES[0])
        with self.assertRaisesRegex(ValueError, "function budget"):
            relocate(self.rows, {**self.entries, MEMORY: ((0, 0),) * 4097}, BASES[0])

    def test_layout(self):
        module, llvm, _ = records("Release")
        for old, new in [("0xC0000080", "0xD0000080"), ("0x40000040", "0xC0000040"),
                         ("LoadConfigTableRVA: 0x0", "LoadConfigTableRVA: 0x1")]:
            with self.assertRaisesRegex(ValueError, "attributes|unbounded"):
                layout(self.image, module, llvm.replace(old, new))
        fixup = next(e for b in module["relocations"] for e in b["entries"] if e["type"] == 10)
        for address in (CMP, 0x237a4, 0x1b139, 0x253b0):
            fixup["rva"] = hex(address)
            with self.assertRaisesRegex(ValueError, "loader"):
                layout(self.image, module, llvm)

    def test_external_origin(self):
        # Give an unresolved jump outside the caller a listed interior target.
        changed = copy(self.image)
        p = 0x8fa3
        self.assertFalse(self.rows[p].targets)
        for target in (RELOAD, self.loads[-1]):
            changed.rows = {**self.rows, p: replace(self.rows[p], targets=(target,))}
            with self.assertRaisesRegex(ValueError, "external entry"):
                caller(changed)

    def test_saved_inputs(self):
        pred = reverse(self.full)
        for pc in (*self.calls, *self.loads, SAVE, FIRST):
            with self.assertRaisesRegex(ValueError, "non-unique predecessor"):
                spill(self.rows, {**pred, pc: pred[pc] + (MEMORY,)}, self.calls)
        changed = replace(self.rows[SAVE], op="MOV32mr", text="mov dword ptr [rsp + 0x38], eax")
        with self.assertRaisesRegex(ValueError, "partial store"):
            spill({**self.rows, SAVE: changed}, pred, self.calls)
        changed = copy(self.image)
        changed.imports = {**self.image.imports, 0x253b0: ("msvcrt.dll", "atoi")}
        with self.assertRaisesRegex(ValueError, "ordinary import"):
            sources(changed, BASES[0], self.full)
        for n, effect in enumerate((FIRST, *self.calls)):
            result = recount(self.image, self.graph, self.loads, effect)
            self.assertEqual(tuple(c for _, c, _, _ in result), self.calls[:n])


if __name__ == "__main__":
    unittest.main(verbosity=2)
