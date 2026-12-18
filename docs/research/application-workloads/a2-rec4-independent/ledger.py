"""Read both pinned A2.1 ledgers and expose the recorded graph. Standard library only."""

import bisect
import csv
import hashlib
import io
import json
import re
import sys
import tarfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "a2-rec3"))
import getopt_footprint as footprint  # noqa: E402  The pinned archive path and digest.

require = footprint.require
BASE = 0x140000000
ARCHIVE_BYTES = 425528
MEMBER_LIMIT = 3_000_000
EXPECTED = {"Debug": (28239, 321, 99), "Release": (24556, 250, 98)}
TERMINAL = {"exit", "ExitProcess", "abort", "_exit"}
DATA_IMPORTS = {"__argv", "_acmdln", "__initenv", "_fmode", "_commode"}
WIDTHS = {"byte": 1, "word": 2, "dword": 4, "qword": 8, "xmmword": 16, "tbyte": 10}
VOLATILE = frozenset(("rax", "rcx", "rdx", "r8", "r9", "r10", "r11"))
PREFIXES = ("lock", "rep", "repe", "repne")
UNWRITTEN = ("cmp", "test", "push", "ret", "nop", "bt", "call", "comisd", "ucomisd", "fld", "fstp",
             "fninit", "fchs", "fldz")
IMPLICIT = {"cdqe": ("rax",), "cdq": ("rdx",), "cqo": ("rdx",), "cmpxchg": ("rax",),
            "stosq": ("rcx", "rdi")}


def catalogue():
    """Service names and preservation declarations, read from the pinned header."""
    text = (ROOT / "runtime/include/forge/service_signature.h").read_text()
    names = set(re.findall(r'"((?:kernel32|msvcrt)\.dll)",\s*"(\w+)"', text))
    preserving = set()
    # Only an initializer applies a declaration. The helper's own definition is skipped.
    for block in re.findall(r"=\s*withReturningEffects\((.*?)ReturningEffects::ReadOnly", text,
                            re.S):
        preserving.update(re.findall(r'"((?:kernel32|msvcrt)\.dll)",\s*"(\w+)"', block))

    require(preserving == {("msvcrt.dll", "atoi"), ("msvcrt.dll", "_stricmp")},
            f"unexpected preserving services {sorted(preserving)}")
    return names, preserving


class Image:
    """One configuration: decoded rows, PE structure and the recorded transfer graph."""

    def __init__(self, name, archive):
        def read(member):
            info = archive.getmember(f"./analysis/{name}/{member}")
            require(info.size <= MEMBER_LIMIT, f"{member} exceeds the member bound")
            with archive.extractfile(info) as stream:
                return stream.read().decode()

        module = json.loads(read("inspect.out"))["modules"][0]
        records = csv.DictReader(read("inventory.tsv").splitlines(), delimiter="\t")
        self.name = name
        self.rows = {int(row["rva"], 16): row for row in records}
        self.order = sorted(self.rows)
        self.entry = int(module["entry_point_rva"], 16)
        self.sections = [(s["name"], int(s["rva"], 16), int(s["rva"], 16) + s["virtual_size"],
                          s["permissions"]) for s in module["sections"]]
        self.functions = sorted((int(f["begin_rva"], 16), int(f["end_rva"], 16))
                                for f in module["exceptions"]["functions"])
        self.starts = [begin for begin, _ in self.functions]
        self.relocations = sorted(int(entry["rva"], 16) for block in module["relocations"]
                                  for entry in block["entries"] if entry["type"] == 10)
        self.tls = [int(va, 16) - BASE for va in module["tls"]["callback_vas"]]

        tables = re.findall(r"ImportAddressTableRVA: (0x[0-9a-fA-F]+)", read("llvm-image.txt"))
        self.imports = {}
        for dll, table in zip(module["imports"], tables, strict=True):
            for index, symbol in enumerate(dll["symbols"]):
                slot = int(table, 16) + 8 * index
                self.imports[slot] = (dll["normalized_name"], symbol["name"])

        self.symbols = defaultdict(list)
        for line in read("symbols.txt").splitlines():
            fields = line.split()
            if len(fields) == 3 and re.fullmatch(r"[0-9a-f]{16}", fields[0]):
                self.symbols[int(fields[0], 16) - BASE].append(fields[2])

        rows, functions, relocations = EXPECTED[name]
        require(len(self.rows) == rows and len(self.functions) == functions and
                len(self.relocations) == relocations, f"{name} inventory shape")

        # The inventory decodes the one executable section linearly from its start. Bytes it
        # leaves at the end are data, and absence of a reference says nothing about them.
        (_, at, end, _), = [section for section in self.sections if "x" in section[3]]
        for pc in self.order:
            require(pc == at, f"{name} inventory gap at {at:#x}")
            at += int(self.rows[pc]["size"])

        require(at <= end, f"{name} inventory overruns its section")
        self.undecoded = range(at, end)
        self._index()

    def _index(self):
        self.owner = {}
        region = label = None
        for pc in self.order:
            at = bisect.bisect_right(self.starts, pc) - 1
            if at >= 0 and pc < self.functions[at][1]:
                self.owner[pc] = self.functions[at][0]
                region = None
                continue

            # Thunks and the unrecorded probe helper sit outside the exception directory.
            if region is None or self.rows[pc]["label"] != label:
                region, label = pc, self.rows[pc]["label"]
            self.owner[pc] = region

        self.terminal = set()
        for pc in self.order:
            if self.rows[pc]["opcode"].startswith("CALL"):
                kind, detail = self.call(pc)
                if kind == "import" and detail[1] in TERMINAL:
                    self.terminal.add(pc)

        self.preds = defaultdict(list)
        self.callers = defaultdict(list)
        self.frame_lea, self.frame_mov = set(), set()
        for pc in self.order:
            row = self.rows[pc]
            for target in self.successors(pc):
                # A split cold part jumps back into its parent's body within one activation.
                inside = target in self.owner and self.owner[target] != target
                if self.owner.get(target) == self.owner[pc] or inside:
                    self.preds[target].append(pc)

            if row["opcode"] == "CALL64pcrel32" and row["static_candidate"] == "true":
                kind, detail = self.call(pc)
                if kind == "guest":
                    self.callers[detail].append(pc)

            if row["assembly"].startswith("lea rbp, [rsp"):
                self.frame_lea.add(self.owner[pc])
            elif row["assembly"] == "mov rbp, rsp":
                self.frame_mov.add(self.owner[pc])

        # Alignment padding after an unconditional transfer has no incoming edge. A decoder
        # that follows control flow never reaches it, so it precedes nothing.
        self.padding = set()
        work = [pc for pc in self.order if not self.preds.get(pc) and self.owner[pc] != pc]
        while work:
            pc = work.pop()
            require(self.rows[pc]["opcode"].startswith("NOOP"), f"dead code at {pc:#x}")
            self.padding.add(pc)
            for target in self.successors(pc):
                if pc in self.preds.get(target, ()):
                    self.preds[target].remove(pc)
                    if not self.preds[target] and self.owner[target] != target:
                        work.append(target)

    def section(self, rva):
        for name, begin, end, permissions in self.sections:
            if begin <= rva < end:
                return name, permissions
        return "", ""

    def rip(self, pc):
        """The RIP-relative operand, checked against the disassembler's own annotation."""
        row = self.rows[pc]
        found = re.search(r"\[rip ([+-]) (0x[0-9a-f]+)\]", row["assembly"])
        if not found:
            return None

        delta = int(found[2], 16) * (1 if found[1] == "+" else -1)
        target = pc + int(row["size"]) + delta
        noted = int(row["assembly"].split("# ")[1].split()[0], 16)
        require(noted == BASE + target, f"RIP operand at {pc:#x}")
        return target

    def successors(self, pc):
        """Recorded successors inside the image. Table duplicates are kept."""
        row = self.rows[pc]
        op, after = row["opcode"], pc + int(row["size"])
        if op == "RET64" or pc in getattr(self, "terminal", ()):
            return ()
        if op.startswith("JMP_"):
            return (int(row["ordered_targets"], 16),)
        if op.startswith("JCC_"):
            return (int(row["ordered_targets"], 16), after)
        if op in ("JMP64r", "JMP64m"):
            if not row["edge"].startswith("initial-rel32"):
                return ()
            return tuple(int(target, 16) for target in row["ordered_targets"].split(","))
        return (after,) if after in self.rows else ()

    def call(self, pc):
        """Classify a CALL as a guest entry, an import identity or an indirect edge."""
        row = self.rows[pc]
        if row["opcode"] == "CALL64pcrel32":
            target = int(row["ordered_targets"], 16)
            thunk = self.rows.get(target)
            if thunk and thunk["opcode"] == "JMP64m" and thunk["edge"] == "IAT":
                return "import", self.imports[self.rip(target)]
            return "guest", target

        if row["edge"] == "IAT":
            return "import", self.imports[self.rip(pc)]
        if row["edge"].startswith("IAT-load@"):
            return "import", self.imports[self.rip(int(row["edge"].split("@")[1], 16))]
        return "indirect", row["edge"]

    def store(self, pc):
        """Describe the destination of a possible memory write, or return None."""
        row = self.rows[pc]
        if "W" not in row["mc_effects"].split()[0]:
            return None
        if row["classifier"] == "stack" or row["opcode"].startswith("CALL"):
            return None

        text = row["assembly"].split(" #")[0]
        operand = re.search(r"(\w+) ptr (?:\w+:)?\[([^\]]+)\]", text)
        require(operand is not None, f"store without a memory operand at {pc:#x}")
        width = WIDTHS[operand[1]]
        base = re.split(r"[ +*-]", operand[2])[0]
        if text.startswith("rep"):
            return "repeated", None, width
        if base == "rip":
            return "image", self.rip(pc), width
        if base == "rsp":
            return "frame", None, width
        if base == "rbp" and self.owner[pc] in self.frame_lea:
            return "frame", None, width
        if base == "rbp" and self.owner[pc] in self.frame_mov:
            return "frame-mov", None, width
        return "pointer", base, width

    def label(self, owner):
        return self.rows[owner]["label"]


def canonical(name):
    """The 64-bit register containing a named general register, or None."""
    for pattern, form in ((r"r(\d+)[dwb]?", "r{}"), (r"[re]?([abcd])x", "r{}x"),
                          (r"([abcd])[lh]", "r{}x"), (r"[re]?(si|di|bp|sp)l?", "r{}")):
        found = re.fullmatch(pattern, name)
        if found:
            return form.format(found[1])
    return None


def operand(text):
    """Width, base register and constant displacement of a plain base+displacement operand."""
    found = re.search(r"(\w+) ptr \[(r\w+)(?: ([+-]) (0x[0-9a-f]+))?\]", text)
    if not found:
        return None
    delta = int(found[4], 16) * (-1 if found[3] == "-" else 1) if found[4] else 0
    return WIDTHS[found[1]], found[2], delta


def writes_register(image, pc, register):
    """Whether one instruction may change a general register.

    A returning call is charged with the volatile registers only. Preservation of the others by
    the callee is the Windows x64 convention, not a fact these ledgers establish.
    """
    row = image.rows[pc]
    if row["opcode"].startswith("CALL"):
        return register in VOLATILE

    words = row["assembly"].split(" #")[0].split(" ")
    while words[0] in PREFIXES:
        if len(words) == 1:
            # The disassembler lists a lone prefix as its own row.
            return False
        words = words[1:]
    mnemonic, operands = words[0], " ".join(words[1:]).split(", ")
    if register in IMPLICIT.get(mnemonic, ()):
        return True
    if mnemonic in ("mul", "div", "idiv") or (mnemonic == "imul" and len(operands) == 1):
        return register in ("rax", "rdx")
    if mnemonic in UNWRITTEN or mnemonic.startswith("j"):
        return False
    if mnemonic == "xchg" and canonical(operands[1]) == register:
        return True
    return canonical(operands[0]) == register


def reaching(image, start, defines):
    """Definitions that reach one instruction along recorded paths inside its function.

    Returns the defining positions, the positions crossed without a definition, and whether some
    path arrives from the function entry. Every other position without a recorded predecessor in
    these ledgers is alignment padding after an unconditional transfer.
    """
    found, crossed, seen, work, opened = set(), set(), set(), [start], False
    while work:
        pc = work.pop()
        sources = image.preds.get(pc, ())
        if pc == image.owner[pc]:
            opened = True
        elif not sources:
            require(image.rows[pc]["assembly"].startswith("nop"), f"orphan code at {pc:#x}")

        for source in sources:
            if source in seen:
                continue
            seen.add(source)
            if defines(source):
                found.add(source)
            else:
                crossed.add(source)
                work.append(source)
    return found, crossed, opened


def load():
    """Both images from the committed archive, after checking its digest."""
    with footprint.ARCHIVE.open("rb") as stream:
        blob = stream.read(ARCHIVE_BYTES + 1)
    require(hashlib.sha256(blob).hexdigest() == footprint.DIGEST, "unexpected A2.1 receipts")

    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:xz") as archive:
        return {name: Image(name, archive) for name in EXPECTED}


def reverse_closure(image, start, edges=None):
    """Positions and predecessor visits walking back from one instruction in its function."""
    seen, work, visits = {start}, [start], 0
    while work:
        pc = work.pop()
        for source in image.preds.get(pc, ()):
            visits += 1
            if edges is not None:
                edges.add((source, pc))
            if source not in seen:
                seen.add(source)
                work.append(source)
    return seen, visits
