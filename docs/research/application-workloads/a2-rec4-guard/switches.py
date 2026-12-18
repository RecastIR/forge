"""Check the three pinned Release windows and their proposed edges as data only."""

import csv
from dataclasses import dataclass
import hashlib
import io
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "a2-rec4"))
from inventory import require

START, END = 0x17400, 0x17f5a
OPTION, BYTE, MEMORY = 0x17478, 0x175d2, 0x178e9
CMP, RELOAD, CELL = 0x178c8, 0x178d5, 0x237a4
LEA = 0x17424
BASES = (0x140000000, 0x143210000)
CSV_DIGEST = "611339108a231bb40a9a456b377afa386a7025df395130991314744923770678"


@dataclass(frozen=True)
class Switch:
    compare: int
    default: int
    base_load: int
    table: int
    count: int
    distinct: int


SWITCHES = {
    OPTION: Switch(0x17466, 0x17976, LEA, 0x1ae80, 119, 20),
    BYTE: Switch(0x175b9, 0x1799a, 0x175c1, 0x1b05c, 42, 5),
    MEMORY: Switch(CMP, 0x17d09, 0x178db, 0x1b104, 14, 12),
}


def signed_entries(stream):
    """#133's signed PE observations. Never import code from the frozen branches."""
    data = stream.read(16205 + 1)
    require(hashlib.sha256(data).hexdigest() == CSV_DIGEST, "wrong tables.csv")
    groups = {site: [] for site in SWITCHES}
    for row in csv.DictReader(io.StringIO(data.decode("ascii"))):
        if row["image"] == "Release":
            jump = int(row["jump_rva"], 16)
            require(jump in groups and int(row["table_rva"], 16) == SWITCHES[jump].table
                    and int(row["index"]) == len(groups[jump]), "table identity or order")
            groups[jump].append((int(row["signed_rel32"]), int(row["target_rva"], 16)))
    return {j: tuple(group) for j, group in groups.items()}


def layout(image, module, llvm):
    """Cross-check public PE metadata. Virtual .bss and file-backed tables differ."""
    def field(key):
        value, = re.findall(rf"^\s*{key}: (0x[\dA-Fa-f]+|\d+)$", llvm, re.M)
        return int(value, 0)

    require(module["machine"] == "AMD64" and module["pe_type"] == "PE32+"
            and field("SizeOfImage") == 475136 and field("ImageBase") == BASES[0]
            and image.base == BASES[0], "Release layout")
    require(not any(field(k + suffix) for k in ("LoadConfigTable", "DelayImportDescriptor")
                    for suffix in ("RVA", "Size")), "unbounded loader writes")
    iat, size = field("IATRVA"), field("IATSize")
    starts = [int(x, 16) for x in re.findall(r"ImportAddressTableRVA: (0x\w+)", llvm)]
    slots, ends = [], set()
    for begin, dll in zip(starts, module["imports"], strict=True):
        stop = begin + 8 * (len(dll["symbols"]) + 1)
        require(dll["load_type"] == "direct" and begin % 8 == 0
                and iat <= begin < stop <= iat + size, "ordinary IAT or terminator")
        slots.extend(range(begin, stop, 8))
        ends.add(stop - 8)
    require(len(slots) == len(set(slots)) == 76 and image.imports.keys() == set(slots) - ends
            and starts[1] + 8 * 17 == 0x253b0
            and image.imports[0x253b0] == ("msvcrt.dll", "_stricmp"), "slot ownership")
    tls = int(module["tls"]["index_va"], 16) - image.base
    fixups = []
    for block in module["relocations"]:
        for entry in block["entries"]:
            require(entry["type"] in (0, 10), "unmodeled relocation")
            if entry["type"] == 10:
                fixups.append((int(entry["rva"], 16), 8))
    require(len(fixups) == 98 and (iat, size, tls) == (0x252a0, 0x260, 0x23e0c)
            and all(x + n <= iat or x >= iat + size for x, n in [*fixups, (tls, 4)]),
            "loader or slot conflict")
    protected = [(iat, size), (tls, 4), *fixups]

    def span(lo, hi, name, rights, flags, *, writes=protected):
        section, = (s for s in module["sections"] if int(s["rva"], 16) <= lo
                    and hi <= int(s["rva"], 16) + s["virtual_size"])
        desc, = (s for s in llvm.split("  Section {") if f"Name: {name} " in s)
        require(section["name"] == name and section["permissions"] == rights
                and f"Characteristics [ (0x{flags:X})" in desc,
                ("section attributes", name))
        offset = hi - int(section["rva"], 16)
        if name == ".bss":
            require(section["raw_size"] == 0, "expected virtual data")
        else:
            require(offset <= section["raw_size"] and section["file_offset"] + offset <= 483138,
                    ("short file span", name))
        require(0 <= lo < hi <= field("SizeOfImage")
                and all(p + n <= lo or p >= hi for p, n in writes),
                ("loader overlap", hex(lo)))

    span(iat, iat + size, ".idata", "rw-", 0xc0000040, writes=fixups)
    span(START, END, ".text", "r-x", 0x60000060)
    span(CELL, CELL + 4, ".bss", "rw-", 0xc0000080)
    for s in SWITCHES.values():
        span(s.table, s.table + 4 * s.count, ".rdata", "r--", 0x40000040)
    require([(p, q) for p, q in image.ends.items() if p < END and START < q] == [(START, END)]
            and not module["exports"] and all(not START <= int(t, 16) - image.base < END
                                              for t in image.tls), "independent origin")


def rip(row, base):
    disp, = re.findall(r"\[rip \+ (0x[0-9a-f]+)\]", row.text)
    delta = int(disp, 16)
    address = base + row.after + delta
    require(delta < 2**31 and row.rip is not None and address == base + row.rip < 2**64,
            ("RIP arithmetic", row.text))
    return address


def windows(rows, base):
    """Exact forms in the committed listing. Each JA must consume this CMP."""
    require((rows[LEA].op, rows[LEA].text) == ("LEA64r", "lea rdi, [rip + 0x3a55]"),
            "held producer")
    for jump, spec in SWITCHES.items():
        register = "rdi" if jump == OPTION else "rdx"
        cmp_op, compared, flags = {
            OPTION: ("CMP32ri8", "eax", "-- =EFLAGS"),
            BYTE: ("CMP8i8", "al", "-- +AL =EFLAGS"),
            MEMORY: ("CMP32mi8", "dword ptr [rip + 0xbed5]", "R- =EFLAGS"),
        }[jump]
        middle = {
            OPTION: [("MOV32rr", "mov eax, eax", "--")],
            BYTE: [("LEA64r", "lea rdx, [rip + 0x3a94]", "--"),
                   ("MOVZX32rr8", "movzx eax, al", "--")],
            MEMORY: [("MOV32rm", "mov eax, dword ptr [rip + 0xbec9]", "R-"),
                     ("LEA64r", "lea rdx, [rip + 0x3822]", "--")],
        }[jump]
        seq = [
            (cmp_op, f"cmp {compared}, {spec.count - 1:#x}", flags),
            ("JCC_4", f"ja {BASES[0] + spec.default:#x}", "-- +EFLAGS"),
            *middle,
            ("MOVSX64rm32", f"movsxd rax, dword ptr [{register} + 4*rax]", "R-"),
            ("ADD64rr", f"add rax, {register}", "-- =EFLAGS"),
            ("JMP64r", "jmp rax", "--"),
        ]
        pc = spec.compare
        for op, text, effect in seq:
            row = rows[pc]
            require((row.op, row.text.partition(" <")[0], row.effects) == (op, text, effect)
                    and not row.writes, ("window", hex(pc)))
            if op == "JCC_4":
                require(row.targets == (spec.default,) and row.edge == "direct", "JA default")
            elif op == "JMP64r":
                require(pc == jump and row.edge == f"initial-rel32@{spec.table:#x}", "JMP")
            else:
                require(not row.edge and not row.targets, ("unexpected transfer", hex(pc)))
            pc = row.after
        require(rip(rows[spec.base_load], base) == base + spec.table, "LEA mismatch")

    # This equality concerns addresses only. The managed no-writer premise
    # plus the JA-only fallthrough and all-entry check are separate obligations.
    require(rows[rows[CMP].after].after == RELOAD and
            rip(rows[CMP], base) == rip(rows[RELOAD], base) == base + CELL, "read addresses")


def relocate(rows, groups, base):
    """Construct proposals. Cross-check the two independently recorded orders."""
    require(set(groups) == set(SWITCHES) and sum(map(len, groups.values())) <= 4096,
            "table coverage or function budget")
    proposals = {}
    for jump, spec in SWITCHES.items():
        targets = []
        require(len(groups[jump]) == len(rows[jump].targets) == spec.count <= 1024,
                ("table length", hex(jump)))
        for index, (delta, target) in enumerate(groups[jump]):
            slot = base + spec.table + 4 * index
            require(base + spec.table <= slot < slot + 4 <= base + spec.table + 4 * spec.count
                    and -(2**31) <= delta < 2**31, ("field", hex(jump), index))
            # The CSV holds signed dwords. Independently replay sign extension
            # and 64-bit ADD, then compare the entire live candidate VA.
            raw = delta & 0xffffffff
            signed = raw - ((raw >> 31) << 32)
            address = (rip(rows[spec.base_load], base) + signed) % (1 << 64)
            require(address == base + target == base + rows[jump].targets[index]
                    and START <= target < END and target in rows, ("entry", hex(jump), index))
            targets.append(target)
        require(len(set(targets)) == spec.distinct, ("distinct count", hex(jump)))
        proposals[jump] = tuple(targets)
    return proposals
