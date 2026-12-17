"""Check Debug option metadata, prefix selection and the store gates. No guest execution."""

from collections import Counter
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys
import tarfile
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "a2-rec3"))
import getopt_footprint as fp
from getopt_footprint import require

BASE = 0x140000000
TABLE = 0x1d0c0
END = TABLE + 24 * 32
FLAGS = {15: 0x2404c, 16: 0x24050, 17: 0x24058, 18: 0x2405c, 22: 0x24064}
SHORT = "ho:r:l:s:v:m:d:t:Skci8MV"


class Option(NamedTuple):
    name: str
    needs: int
    flag: int
    value: int


def metadata():
    with fp.ARCHIVE.open("rb") as stream:
        blob = stream.read(425529)
    require(sha256(blob).hexdigest() == fp.DIGEST, "A2.1 digest")
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:xz") as archive:
        def read(member):
            with archive.extractfile("./analysis/Debug/" + member) as file:
                return file.read().decode()
        module = json.loads(read("inspect.out"))["modules"][0]
        symbols = {name: (int(addr, 16) - BASE, kind) for addr, kind, name in
                   re.findall(r"^([0-9a-f]+) ([a-z]) (\w+)$", read("symbols.txt"), re.M)}
    require(symbols["options"] == (TABLE, "r") and symbols["optstring"] == (0x1c030, "d"),
            "table and pointer symbols")

    source = (ROOT / "tests/differential/workloads/qrencode/upstream/qrenc.c").read_text()
    optstring, = re.findall(r'static char \*optstring = "([^"]+)";', source)
    require(optstring == SHORT and SHORT.index("s") == 7 and SHORT[8] == ":" and "W" not in SHORT,
            "short option input")
    lines = source.split("static const struct option options[] = {\n")[1].split("\n};")[0].splitlines()
    require(len(lines) == 24 and lines.pop().strip() == "{NULL, 0, NULL, 0}", "sentinel")
    options = []
    for line in lines:
        name, arg, flag, value = re.fullmatch(
            r"""\{"([\w-]+)"\s*,\s*(no|required)_argument\s*,\s*(NULL|&\w+),\s*(1|'.')\},""",
            line.strip()).groups()
        if flag == "NULL":
            target = 0
        else:
            target, section = symbols[flag[1:]]
            require(section == "b" and value == "1", "flag source")
        options.append(Option(name, int(arg == "required"), target, 1 if value == "1" else ord(value[1])))
    require(len({o.name for o in options}) == 23 and options[4] == Option("size", 1, 0, 115), "records")
    require({i: o.flag for i, o in enumerate(options) if o.flag} == FLAGS, "flag targets")
    return options, module


def relocations(fields):
    require(len(fields) == len(set(fields)) == 99, "missing or duplicate DIR64")
    hits = {p for p in fields if p < END and p + 8 > TABLE}
    wanted = {TABLE + i * 32 for i in range(23)} | {TABLE + i * 32 + 16 for i in FLAGS}
    require(hits == wanted, "table relocation coverage")
    require({0x1c030, 0x1c1e0, 0x21380} <= set(fields), "other pointer fixups")
    require(all(a + 8 <= b for a, b in zip(sorted(fields), sorted(fields)[1:])), "overlapping fixups")
    require(all(p + 8 <= 0x1d000 or p >= END + len(SHORT) + 1 or p in wanted for p in fields),
            "relocation overlaps a literal")


def recorded(module):
    def section(lo, size, name, permissions):
        matches = [s for s in module["sections"]
                   if int(s["rva"], 16) <= lo and lo + size <= int(s["rva"], 16) + s["virtual_size"]]
        require(len(matches) == 1 and (matches[0]["name"], matches[0]["permissions"]) ==
                (name, permissions), (name, hex(lo)))

    section(0x1d000, END + len(SHORT) + 1 - 0x1d000, ".rdata", "r--")
    section(0x1c030, 8, ".data", "rw-")
    section(0x1c1e0, 8, ".data", "rw-")
    for flag in FLAGS.values():
        section(flag, 4, ".bss", "rw-")
    entries = [e for block in module["relocations"] for e in block["entries"]]
    require(all(e["type"] in (0, 10) for e in entries), "unexpected relocation type")
    fields = [int(e["rva"], 16) for e in entries if e["type"] == 10]
    relocations(fields)
    return fields


def prefix(previous, ambiguous, index, options):
    # d728..d752. Only a difference in has_arg, flag or val adds ambiguity.
    if previous == -1:
        return index, ambiguous
    return previous, ambiguous or options[previous][1:] != options[index][1:]


def select(options, text, mode):
    first, ambiguous = -1, False
    for i, item in enumerate(options):
        if not item.name.startswith(text):
            continue
        if len(item.name) == len(text):
            return i
        if len(text) != 1 or not mode & 1:
            first, ambiguous = prefix(first, ambiguous, i, options)
    return None if ambiguous or first == -1 else first


def stores(options, index, attached, following, pointer):
    # d7cf..d923. An empty suffix is attached. A null next slot is missing.
    if index is None:
        return None, None
    option = options[index]
    if (not option.needs and attached) or (option.needs and not attached and not following):
        return None, None
    return index if pointer else None, (option.flag, option.value) if option.flag else None


def choices(options):
    # Include every exact/prefix cut plus mismatches, suffix independent of name.
    words = {o.name[:i] for o in options for i in range(len(o.name) + 1)}
    words |= {w + "!" for w in words}
    words |= {"Size", "SIZE", "x", "\xff"}
    counts = Counter()
    for mode in (0, 1):
        for word in sorted(words):
            exact = [i for i, o in enumerate(options) if o.name == word]
            matches = [i for i, o in enumerate(options) if o.name[:len(word)] == word]
            if exact:
                want, kind = exact[0], "exact"
            elif not matches or (mode and len(word) == 1):
                want, kind = None, "miss"
            elif len({options[i][1:] for i in matches}) > 1:
                want, kind = None, "ambiguous"
            else:
                want, kind = matches[0], "prefix"
            got = select(options, word, mode)
            require(got == want, (word, mode))
            counts[kind] += 1
            for attached in (False, True):
                for next_slot in (False, True):
                    for pointer in (False, True):
                        index, flag = stores(options, got, attached, next_slot, pointer)
                        valid = want is not None and (bool(options[want].needs)
                                                      if attached else next_slot or not options[want].needs)
                        require(index == (want if valid and pointer else None), "index gate")
                        require(flag == ((FLAGS[want], 1) if valid and want in FLAGS else None), "flag gate")
    require(select(options, "s", 0) is None and select(options, "si", 0) == 4 and
            select(options, "size", 1) == 4 and select(options, "r", 0) is None, "size and ambiguity")
    # Counterfactuals discriminate sticky ambiguity, exact precedence, the low
    # mode bit and retaining the first of two equivalent short descriptions.
    same = [Option("abc", 0, 0, 88), Option("abd", 0, 0, 88)]
    require(select(same, "ab", 0) == 0 and select(same, "a", 2) == 0 and
            select(same, "a", 3) is None, "equivalence or mode")
    for different in (Option("abe", 1, 0, 88), Option("abe", 0, 4, 88), Option("abe", 0, 0, 89)):
        variants = [same[0], different, same[1]]
        require(select(variants, "ab", 0) is None, "sticky ambiguity")
        require(select(variants + [Option("ab", 0, 0, 89)], "ab", 0) == 3, "later exact")

    # Even adversarial comparison results cannot select the terminator. Overapproximate
    # all possible non-exact iterations by skip or prefix, then allow exact at each i.
    states = {(-1, False)}
    for i in range(23):
        require(all(-1 <= first < i for first, _ in states), "index invariant")
        states |= {prefix(first, amb, i, options) for first, amb in states}
    require({i for i, amb in states if not amb} == set(range(-1, 23)), "prefix bound")
    print(f"{len(words)} spellings x 2 modes, {16*len(words)} gate cases, {len(states)} terminal states",
          dict(counts))


def reject(check, *args):
    try:
        check(*args)
    except ValueError:
        return
    raise ValueError(f"control escaped {check.__name__}")


def main():
    options, module = metadata()
    fields = recorded(module)
    choices(options)
    for wrong in (TABLE - 1, TABLE + 1, TABLE + 16, END - 32, END - 1, TABLE):
        reject(relocations, [wrong if x == TABLE + 32 else x for x in fields])
    reject(relocations, [x for x in fields if x != TABLE + 32 * 15 + 16])
    print("23 names, 18 null flags, five flag symbols, seven rejected relocation edits")


if __name__ == "__main__":
    main()
