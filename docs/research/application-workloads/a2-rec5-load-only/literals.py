"""List decoded values that equal an address inside a relocated call cell.

A2.REC.5 keeps a cell on the prefix proof when four bytes of code equal its RVA, whether an
instruction uses them as an immediate or as a displacement. The archive holds no instruction
bytes. This reads the values the disassembler printed, so a window that straddles two
instructions and the bytes that were never decoded stay unexamined.
"""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a2-rec4-independent"))
import census  # noqa: E402
import ledger  # noqa: E402

NUMBER = re.compile(r"(?<![\w.])(?:0x[0-9a-f]+|\d+)\b")
DISPLACEMENT = re.compile(r"\[rip ([+-]) (0x[0-9a-f]+)\]")


def matches(image, cell):
    """Each decoded instruction that carries a value naming one of the cell's eight bytes."""
    inside = range(cell, cell + 8)
    for pc in image.order:
        assembly = image.rows[pc]["assembly"].split(" #")[0]
        rest = assembly
        found = DISPLACEMENT.search(assembly)
        if found:
            # The encoded field is the distance from the next instruction, in 32 bits.
            field = (int(found[2], 16) * (1 if found[1] == "+" else -1)) & 0xFFFFFFFF
            if field in inside:
                yield pc, "rip-displacement", field, assembly
            rest = assembly.replace(found[0], "")

        for number in sorted({int(text, 0) for text in NUMBER.findall(rest)}):
            if number in inside or number - ledger.BASE in inside:
                yield pc, "other-value", number, assembly


def main():
    ledger.require(not sys.argv[1:], "usage: literals.py")
    print("image\tcell\tcall_sites\tinstruction\tkind\tvalue\tassembly")
    for name, image in ledger.load().items():
        sites = [int(site["field"], 16) for site in census.census(image)
                 if site["shape"].startswith("cell-")]
        for cell in sorted(set(sites) & set(image.relocations)):
            found = list(matches(image, cell))
            for pc, kind, value, assembly in found:
                print(name, f"{cell:#x}", sites.count(cell), f"{pc:#x}", kind, f"{value:#x}",
                      assembly, sep="\t")
            if not found:
                print(name, f"{cell:#x}", sites.count(cell), "-", "none", "-", "-", sep="\t")


if __name__ == "__main__":
    main()
