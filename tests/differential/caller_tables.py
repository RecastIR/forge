"""Verify bounded table edges in the disassembly used to check a reported leaf call."""
from bisect import bisect_right
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
import re
import struct
import subprocess
import sys

from build import CONDITIONS, FALLTHROUGH, direct_target, iat_call_slot, reachable_instructions, register_call_targets, split_rex

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integration"))
from pe_layout import Layout
sys.path.pop(0)


DWORD = dict(zip("rax rbx rcx rdx rsi rdi rsp rbp".split(), "eax ebx ecx edx esi edi esp ebp".split()))
DWORD.update({f"r{i}": f"r{i}d" for i in range(8, 16)})


def recovery_contract(forge):
    binary_dir = Path(forge).resolve().parent
    helper = binary_dir / "tests/recovery_contract"
    if helper.is_file():
        return helper
    return binary_dir.parent / "tests" / binary_dir.name / "recovery_contract"


def direct_tail_slot(instruction, encoded):
    body = encoded.removeprefix(b"\x48")
    if len(body) != 6 or body[:2] != b"\xff\x25":
        return None
    return instruction + len(encoded) + int.from_bytes(body[2:], "little", signed=True)


@dataclass(frozen=True)
class ForwardCall:
    first: int
    last: int
    load: int
    guarded: bool


def forward_call(graph, decode, base, site, reg, predecessors):
    """Read the contiguous forward loop from reachable instructions in the PE snapshot."""
    before = []
    cursor = site
    while len(before) < 8:
        previous = [a for a in predecessors.get(cursor, ()) if decode(a)[1] == cursor]
        if len(previous) != 1:
            break
        cursor, = previous
        before.append(cursor)

    def asm(addr):
        return decode(addr)[0].partition("#")[0].strip()

    def reject():
        raise ValueError(f"unproven register call at {site:x}")

    store = bool(before and re.fullmatch(r"mov qword ptr \[.+\], .+", asm(before[0])))
    prefix = before[1:] if store else before
    if len(prefix) < 7:
        reject()
    skip, test, load, empty, compare, end_def, begin_def = prefix[:7]
    bound = r"lea (\w+), \[rip(?: ([+-]) (0x[0-9a-f]+|\d+))?\]"
    first, last = (re.fullmatch(bound, asm(a)) for a in (begin_def, end_def))
    if not first or not last:
        reject()
    cursor, limit = first[1], last[1]
    saved = {"rbx", "rbp", "rsi", "rdi", "r12", "r13", "r14", "r15"}
    compares = {f"cmp {cursor}, {limit}", f"cmp {limit}, {cursor}"}
    if (cursor not in saved or limit not in saved or cursor == limit or reg in {cursor, limit, "rsp"}
            or asm(compare) not in compares or not asm(empty).startswith("je ")
            or asm(load) != f"mov {reg}, qword ptr [{cursor}]" or asm(test) != f"test {reg}, {reg}"
            or not asm(skip).startswith("je ") or graph[skip][0] != decode(site)[1]):
        reject()
    increment = decode(site)[1]
    latch = decode(increment)[1] if increment in graph else None
    back = decode(latch)[1] if latch in graph else None
    if (back not in graph or asm(increment) not in (f"add {cursor}, 8", f"add {cursor}, 0x8")
            or asm(latch) not in compares or not asm(back).startswith("jne ")
            or graph[back][0] != load or begin_def <= graph[empty][0] < decode(back)[1]):
        reject()

    # A failed range or bypass can still have genuine bound definitions. Require
    # dominance when the caller uses this proof to establish an incoming call edge.
    guarded = not (begin_def < next(iter(graph)) < decode(back)[1])
    protected = [a for a in before if a > begin_def] + [site, increment, latch, back]
    for dest in protected:
        for src in predecessors.get(dest, ()):
            if (src, dest) in ((back, load), (skip, increment)):
                continue
            op = asm(src).partition(" ")[0]
            if decode(src)[1] != dest or op == "jmp" or (op in CONDITIONS and graph[src][0] == dest):
                guarded = False

    def endpoint(addr, lea):
        disp = int(lea[3] or "0", 0) * (-1 if lea[2] == "-" else 1)
        return decode(addr)[1] - base + disp

    return ForwardCall(endpoint(begin_def, first), endpoint(end_def, last), load - base, guarded)


class CallerTables:
    def __init__(self, image, base, caller, decode):
        self.image = image
        self.base = base
        self.caller = caller
        self.decode = decode
        self.proofs = []
        self.spans = set()
        self.entries = 0
        self.call_slots = set()
        self.tail_slots = set()
        self.cell_calls = set()
        self.pointer_cells = set()
        self.tail_targets = {}

    @cached_property
    def layout(self):
        return Layout(self.image.read_bytes())

    def reachable(self, encoding, *, diagnostic_site=None, tail_site=None):
        begin, end = self.base + self.caller.start, self.base + self.caller.end
        ordinary = FALLTHROUGH | {"adc", "sbb", "leave", "lahf", "sal"} | {
            prefix + jump[1:] for prefix in ("cmov", "set") for jump in CONDITIONS}
        def iat_call(first, last):
            slot = iat_call_slot(encoding(first, last), first - self.base)
            if last >= end or slot is None or not 0 <= slot <= 0xffffffff:
                return False
            self.call_slots.add(slot)
            return True

        def jump(first, operand, graph):
            _, last = self.decode(first)
            slot = direct_tail_slot(first - self.base, encoding(first, last))
            if slot is None:
                return self.targets(first, operand, graph)
            # At the diagnostic site the binding itself may be absent or malformed.
            if first != diagnostic_site:
                self.tail_slots.add(slot)
            return []

        def decode(address):
            text, following = self.decode(address)
            op, _, operand = text.partition(" ")
            target = direct_target(operand)
            if address == tail_site and op == "jmp" and target is not None and not begin <= target < end:
                raw = encoding(address, following)
                _, body = split_rex(raw)
                size = {0xeb: 1, 0xe9: 4}.get(body[0]) if body else None
                if size is None or len(body) != size + 1 or following + int.from_bytes(body[1:], "little", signed=True) != target:
                    raise ValueError("tail target disagrees with the signed JMP displacement")
                self.tail_targets[address] = target
                # A proven outgoing tail ends this caller's path; it does not make
                # the target part of the caller or admit that target for recovery.
                return "ret", following
            return text, following

        graph = reachable_instructions(begin, decode, lambda a: begin <= a < end,
                                       lambda _: True, ordinary, end=end, indirect=jump,
                                       register_calls=True, iat_call=iat_call, terminals=("ret", "ud2"))
        addresses = sorted(graph)
        if any(self.decode(a)[1] > b for a, b in zip(addresses, addresses[1:])):
            raise ValueError("overlapping reachable instructions in the caller")
        return graph

    def register_targets(self, graph, encoding, *, unguarded_site=None):
        def table_call(address, reg, predecessors):
            target = self.guarded_cell_target(address, reg, predecessors, encoding)
            if target is not None:
                self.cell_calls.add(address)
                return self.base + target
            proof = forward_call(graph, self.decode, self.base, address, reg, predecessors)
            # Only the diagnostic about this loop may describe a bypassed guard.
            if not proof.guarded and address != unguarded_site:
                raise ValueError("caller edge bypasses forward pointer load or guard")
            return proof

        return register_call_targets(graph, self.decode, encoding=encoding, forward_call=table_call)

    def guarded_cell_target(self, site, reg, predecessors, encoding):
        """Observe the bounded load/load/null-guard chain without consuming recovery results."""
        cursor = site

        def previous():
            nonlocal cursor
            incoming = predecessors.get(cursor, ())
            if len(incoming) != 1 or self.decode(incoming[0])[1] != cursor:
                return None
            cursor = incoming[0]
            return self.decode(cursor)[0].partition("#")[0].strip()

        guard = previous()
        # The production profile admits up to four argument writes between JE and CALL.
        arguments = {"ecx", "edx", "r8d", "r9d"}
        aliases = {"rcx": "ecx", "rdx": "edx", "r8": "r8d", "r9": "r9d"}
        for _ in range(4):
            setup = re.fullmatch(r"(mov|xor) (\w+), (\w+|0x[0-9a-f]+|\d+)", guard or "")
            if not setup or setup[2] not in arguments or setup[2] == aliases.get(reg):
                break
            immediate = re.fullmatch(r"0x[0-9a-f]+|\d+", setup[3])
            if setup[3] not in DWORD.values() and not (setup[1] == "mov" and immediate):
                return None
            guard = previous()
        if not guard or not guard.startswith("je ") or direct_target(guard[3:]) != self.decode(site)[1]:
            return None
        if previous() != f"test {reg}, {reg}" or previous() != f"mov {reg}, qword ptr [{reg}]":
            return None
        producer = previous()
        load = re.fullmatch(r"mov " + reg + r", qword ptr \[rip(?: ([+-]) (0x[0-9a-f]+|\d+))?\]", producer or "")
        if not load:
            return None
        displacement = int(load[2] or "0", 0) * (-1 if load[1] == "-" else 1)
        rex, body = split_rex(encoding(cursor, self.decode(cursor)[1]))
        if (not rex & 8 or len(body) != 6 or body[0] != 0x8b or body[1] & 0xc7 != 5
                or int.from_bytes(body[2:], "little", signed=True) != displacement):
            raise ValueError("guarded-cell producer disagrees with its instruction bytes")
        slot = self.decode(cursor)[1] - self.base + displacement
        cell = self.immutable_pointer(slot)
        return self.immutable_pointer(cell)

    def immutable_pointer(self, slot):
        """Read a full pointer from the snapshot; validate loader/fixup facts separately."""
        layout = self.layout
        start, last = layout.file_offset(slot), layout.file_offset(slot + 7)
        header = layout.section_header(slot)
        flags = layout.u32(header + 36)
        if (last != start + 7 or layout.section_header(slot + 7) != header
                or not flags & 0x40000000 or flags & (0x80000000 | 0x20000000 | 0x02000000)):
            raise ValueError("guarded-cell pointer requires immutable non-executable backing")
        value, = struct.unpack_from("<Q", layout.data, start)
        target = value - self.base
        if not 0 <= target < layout.u32(layout.opt + 56):
            raise ValueError("guarded-cell pointer is outside the image")
        self.pointer_cells.add((slot, slot + 8, target))
        return target

    def targets(self, site, target, graph):
        cursor = site

        def previous():
            nonlocal cursor
            # A complete x86 instruction has at most 15 bytes. Only walk decoded,
            # reachable instructions with an unambiguous end at the current cursor.
            starts = [a for a in range(cursor - 15, cursor) if a in graph and self.decode(a)[1] == cursor]
            if len(starts) != 1:
                raise ValueError("incomplete or overlapping caller dispatch")
            cursor = starts[0]
            return self.decode(cursor)[0].partition("#")[0].strip()

        add = re.fullmatch(r"add (\w+), (\w+)", previous())
        load = re.fullmatch(r"movsxd (\w+), dword ptr \[(\w+) \+ 4\*(\w+)\]", previous())
        lea = re.fullmatch(r"lea (\w+), \[rip(?: ([+-]) (0x[0-9a-f]+|\d+))?\]", previous())
        if not (add and load and lea):
            raise ValueError("unrecognized caller dispatch")
        base, index = lea[1], load[3]
        if (not all(reg in DWORD for reg in (target, base, index)) or base in (target, index)
                or add.groups() != (target, base) or load.groups()[:2] != (target, base)):
            raise ValueError("caller dispatch register mismatch")
        disp = int(lea[3] or "0", 0) * (-1 if lea[2] == "-" else 1)
        table = self.decode(cursor)[1] + disp - self.base

        guard = previous()
        copy = re.fullmatch(r"mov (\w+), (\w+)", guard)
        checked = index
        if copy:
            if copy[1] != DWORD[index] or copy[2] not in DWORD.values():
                raise ValueError("invalid caller dispatch index extension")
            checked = copy[2]
            guard = previous()
        cmp = re.fullmatch(r"cmp (\w+), (0x[0-9a-f]+|\d+)", previous())
        if not guard.startswith("ja ") or not cmp or cmp[1] != checked:
            raise ValueError("unproven caller dispatch bound")
        count = int(cmp[2], 0) + 1
        self.entries += count
        if count > 1024 or self.entries > 4096:
            raise ValueError("caller dispatch exceeds recovery budget")
        self.proofs.append((cursor, site))
        self.spans.add((table, table + 4 * count))

        header = self.layout.section_header(table)
        size, start, raw_size, offset = struct.unpack_from("<IIII", self.layout.data, header + 8)
        delta = table - start
        read_only = (self.layout.u32(header + 36) & 0xe0000000) == 0x40000000
        raw = self.layout.data[offset + delta:offset + delta + 4 * count]
        if not read_only or delta + 4 * count > min(size, raw_size) or len(raw) != 4 * count:
            raise ValueError("caller dispatch requires a complete read-only table")
        targets = [table + offset for offset, in struct.iter_unpack("<i", raw)]
        if any(not self.caller.start <= dest < self.caller.end for dest in targets):
            raise ValueError("caller dispatch target outside its recorded function")
        return [self.base + dest for dest in targets]

    def validate(self, graph, forge, *, register_calls=False, forward_target=()):
        if not self.proofs and not register_calls and not self.call_slots and not self.tail_slots and not self.pointer_cells:
            return
        explicit = {self.base + self.caller.start}
        for addr, edges in graph.items():
            op = self.decode(addr)[0].partition(" ")[0]
            if op == "jmp":
                explicit.update(edges)
            elif op in CONDITIONS:
                explicit.add(edges[0])
        destinations = sorted(explicit)
        for compare, site in self.proofs:
            first = bisect_right(destinations, compare)
            if first < len(destinations) and destinations[first] <= site:
                raise ValueError("caller edge bypasses the dispatch guard")

        # Use the PE layer solely for loader-written fields, permissions and fixups.
        # The disassembly, index bounds and signed table words above establish the edges.
        ranges = [(self.caller.start, self.caller.end), *sorted(self.spans)]
        args = [hex(rva) for pair in ranges for rva in pair]
        slot_args = []
        if self.call_slots or self.tail_slots:
            slot_args.extend(["--iat-slots", *map(hex, sorted(self.call_slots))])
            slot_args.extend(f"tail:{slot:#x}" for slot in sorted(self.tail_slots - self.call_slots))
        try:
            for pointer in [forward_target, *sorted(self.pointer_cells)]:
                proof = ["--forward-target", *map(hex, pointer)] if pointer else []
                from native import capture
                from invocation import content
                result = capture([recovery_contract(forge), "--check-dispatch-spans", self.image,
                                         *args, *proof, *slot_args], role="dispatch", inputs=dict(pe=content(self.image)), text=True, timeout=30)
                if result.returncode:
                    raise ValueError(f"unstable caller dispatch: {result.stderr.strip()}")
        except (OSError, subprocess.SubprocessError) as error:
            raise ValueError(f"cannot verify caller PE evidence: {error}") from error
