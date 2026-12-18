"""Read only pinned public A2.1 records. Produce structural candidates, never bindings."""

from collections import defaultdict
from dataclasses import dataclass
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tarfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a2-rec3"))
from getopt_footprint import ARCHIVE, DIGEST, require, walk

ROOT = HERE.parents[3]
IMAGES = {"Debug": (28239, 134, 0x1c1e0, 0x1aa50), "Release": (24556, 126, 0x18170, 0x16cc0)}
INDIRECT = {"CALL64r", "CALL64m"}


def reverse(edges):
    result = {p: [] for p in edges}
    for p, targets in edges.items():
        for q in targets:
            result[q].append(p)
    return {p: tuple(v) for p, v in result.items()}


def hexes(values):
    return ",".join(f"{v:x}" for v in values) or "-"


@dataclass(frozen=True)
class Row:
    after: int
    op: str
    text: str
    writes: bool
    effects: str
    edge: str
    targets: tuple
    candidate: bool
    rip: int | None


def decode(row, pc, base):
    after = pc + int(row["size"])
    text, _, comment = row["assembly"].partition(" # ")
    slot = None
    if match := re.search(r"\[rip ([+-]) (0x[0-9a-f]+)\]", text):
        slot = after + int(match[1] + match[2], 16)
        require(0 <= slot < 2**32 and int(comment.split()[0], 16) == base + slot, hex(pc))
    targets = tuple(int(t, 16) for t in row["ordered_targets"].split(",") if t)
    require(row["static_candidate"] in ("true", "false"), hex(pc))
    return Row(after, row["opcode"], text, "W" in row["mc_effects"][:2], row["mc_effects"],
               row["edge"], targets, row["static_candidate"] == "true", slot)


def aliases(reg):
    if reg[1:].isdigit():
        return {reg, reg + "d", reg + "w", reg + "b"}
    short = reg[1:]
    low = {short[0] + "l", short[0] + "h"} if short.endswith("x") else {short + "l"}
    return {reg, "e" + short, short, *low}


def records(config):
    with ARCHIVE.open("rb") as stream:
        blob = stream.read(425528 + 1)
    require(hashlib.sha256(blob).hexdigest() == DIGEST, "A2.1 receipt digest")
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:xz") as archive:
        def read(name):
            item = archive.getmember(f"./analysis/{config}/{name}")
            require(item.isfile() and 0 <= item.size <= 3_000_000, name)
            with archive.extractfile(item) as stream:
                return stream.read().decode()

        return (json.loads(read("inspect.out"))["modules"][0], read("llvm-image.txt"),
                read("inventory.tsv").splitlines())


class Image:
    def __init__(self, config):
        self.name = config
        size, calls, self.cell, self.initial = IMAGES[config]
        module, llvm, lines = records(config)
        self.tls = module["tls"]["callback_vas"]
        self.base = int(module["image_base_va"], 16)
        require(self.base == 0x140000000 and int(module["entry_point_rva"], 16) == 0x14d0,
                "image identity")
        self.rows = {int(row["rva"], 16): decode(row, int(row["rva"], 16), self.base)
                     for row in csv.DictReader(lines, delimiter="\t")}
        require(len(self.rows) == len(lines) - 1 == size, "duplicate or missing RVA")
        self.before = {r.after: p for p, r in self.rows.items()}
        require(len(self.before) == size, "duplicate instruction end")
        self.ends = {int(f["begin_rva"], 16): int(f["end_rva"], 16)
                     for f in module["exceptions"]["functions"]}
        self.sites = [p for p, r in self.rows.items() if r.op in INDIRECT]
        require(len(self.sites) == calls and self.initial in self.ends, "inventory changed")
        fields = [int(e["rva"], 16) for b in module["relocations"] for e in b["entries"]
                  if e["type"] == 10]
        data, = (s for s in module["sections"] if s["name"] == ".data")
        offset = self.cell - int(data["rva"], 16)
        require(data["permissions"] == "rw-" and self.cell % 8 == 0 and
                0 <= offset <= min(data["raw_size"], data["virtual_size"]) - 8 and
                [p for p in fields if abs(p - self.cell) < 8] == [self.cell], "cell layout")
        tables = re.findall(r"ImportAddressTableRVA: (0x[0-9a-fA-F]+)", llvm)
        self.imports = {}
        for dll, table in zip(module["imports"], tables, strict=True):
            for index, symbol in enumerate(dll["symbols"]):
                slot = int(table, 16) + index * 8
                self.imports[slot] = (dll["normalized_name"], symbol["name"])
        iat, length = [int(re.search(rf"\b{key}: (0x[0-9a-fA-F]+)", llvm)[1], 16)
                       for key in ("IATRVA", "IATSize")]
        require(len(self.imports) == 74 and all(iat <= s <= iat + length - 8 for s in self.imports)
                and (self.cell + 8 <= iat or self.cell >= iat + length), "IAT overlap")
        self.bodies = {}
        self.frontiers = defaultdict(set)
        self.owners = {}
        for pc in self.sites:
            entry, = (a for a, b in self.ends.items() if a <= pc < b)
            self.owners[pc] = entry
        self.shapes = {p: self.classify(p) for p in self.sites}

    def successors(self, p):
        """Allow both arms and possible returning calls, cutting a known exit thunk."""
        r = self.rows[p]
        if r.op in ("RET64", "JMP64m") or (r.op == "JMP64r" and not r.targets):
            return ()
        if r.op.startswith("JMP"):
            require(r.targets, ("unlisted jump", hex(p)))
            return r.targets
        if r.op.startswith("JCC"):
            return (*r.targets, r.after)
        if r.op == "CALL64pcrel32":
            dest, = r.targets
            thunk = self.rows[dest]
            if thunk.op == "JMP64m" and self.imports.get(thunk.rip) == ("msvcrt.dll", "exit"):
                return ()
        return (r.after,)

    def graph(self, entry):
        if entry not in self.bodies:
            end = self.ends[entry]
            edges = {}
            pending = [entry]
            while pending:
                p = pending.pop()
                if p in edges:
                    continue
                successors = self.successors(p)
                if not successors and self.rows[p].op in ("JMP64m", "JMP64r"):
                    self.frontiers[entry].add((p, None))
                # Neither an escaping branch nor a fall-off justifies an implicit return.
                for q in successors:
                    if not entry <= q < end:
                        self.frontiers[entry].add((p, q))
                edges[p] = tuple(q for q in successors if entry <= q < end)
                pending.extend(edges[p])
            self.bodies[entry] = edges, reverse(edges)
        return self.bodies[entry]

    def held(self, p, reg):
        """Only a structural hint. Stop at a written register or a volatile call."""
        entry = self.owners[p]
        _, pred = self.graph(entry)
        todo = [p]
        seen, sources = set(), set()
        while todo:
            q = todo.pop()
            if q in seen:
                continue
            if q == entry or not pred.get(q):
                return None
            seen.add(q)
            for src in pred[q]:
                s = self.rows[src]
                if s.op == "MOV64rm" and s.text.startswith(f"mov {reg}, "):
                    if s.rip is None:
                        return None
                    sources.add(src)
                elif s.op.startswith("CALL"):
                    if reg not in ("rbx", "rsi", "rdi", "rbp", "r12", "r13", "r14", "r15"):
                        return None
                    todo.append(src)
                elif (set(re.findall(r"=(\w+)", s.effects.lower())) & aliases(reg) or
                      (s.text.split(" ", 1)[-1].split(",")[0] in aliases(reg)
                       and not s.op.startswith(("CMP", "TEST", "PUSH")))):
                    return None
                else:
                    todo.append(src)
        return next(iter(sources)) if len(sources) == 1 else None

    def classify(self, p):
        row = self.rows[p]
        if row.edge.startswith("initial-va64@"):
            return "table-" + row.op[-1], None, int(row.edge.split("@")[1], 16)
        if row.op == "CALL64m":
            if row.rip in self.imports:
                require(row.edge == "IAT", hex(p))
                return "iat-memory", p, row.rip
            require(row.rip == self.cell and row.targets == (self.initial,), hex(p))
            return "cell-memory", p, row.rip

        reg = row.text.split()[1]
        q = self.before[p]
        prev = self.rows[q]
        if prev.op == "MOV64rm" and prev.text.startswith(f"mov {reg}, "):
            if prev.rip == self.cell:
                require(row.edge == "initial-iob" and row.targets == (self.initial,), hex(p))
                return "cell-adjacent", q, prev.rip
            if prev.rip in self.imports:
                require(row.edge == f"IAT-load@{q:#x}", hex(p))
                return "iat-adjacent", q, prev.rip
            if re.search(r"\[r[bs]p\b", prev.text):
                return "frame-reload", q, None
        require(row.edge == "unknown", hex(p))
        src = self.held(p, reg)
        if src is not None:
            slot = self.rows[src].rip
            if slot == self.cell:
                return "cell-held", src, slot
            if slot in self.imports:
                saved = (prev.op == "MOV64mr" and prev.text.endswith("], " + reg)
                         and "[rsp" in prev.text and self.rows[src].after == q)
                return "iat-before-save" if saved else "iat-held", src, slot
        return "other-register", None, None


def census(image):
    groups = defaultdict(list)
    for p, (shape, src, slot) in image.shapes.items():
        groups[shape].append(p)
    for shape, sites in sorted(groups.items()):
        candidates = sum(image.rows[p].candidate for p in sites)
        unknown = sum(image.rows[p].edge == "unknown" for p in sites)
        unresolved = sum(image.rows[p].edge == "unknown" and image.rows[p].candidate for p in sites)
        origins = {image.shapes[p][1] for p in sites} - {None}
        storage = {image.shapes[p][2] for p in sites} - {None}
        print(image.name, shape, len(sites), candidates, unknown, unresolved,
              len(origins), hexes(sorted(storage)), hex(min(sites)), hexes(sites), sep="\t")


if __name__ == "__main__":
    print("image", "shape", "calls", "candidate", "A2.1-unknown", "candidate-unknown",
          "source_pcs", "storage_rvas", "first", "call_rvas", sep="\t")
    for config in IMAGES:
        census(Image(config))
