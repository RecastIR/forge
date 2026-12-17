"""Offline, conditional Debug argv proof. No PE, recovery hooks or guest execution."""

from collections import Counter, defaultdict
from pathlib import Path
import re
import subprocess

from getopt_footprint import body, inventory, require, rip, successors, walk

CALLS = {0xdaf0, 0xddb5, 0xde32}
STATE = {
    0x1c0d8: ("a", {0xda6c, 0xdb05, 0xdd10, 0xdd6c}),
    0x1c0d4: ("b", {0xda62, 0xdaf9, 0xdd62, 0xdf2a, 0xdf35}),
    0x1c0ec: ("i", {0xd67b, 0xd912, 0xd96f, 0xd9ad, 0xdb0e, 0xdbf2, 0xdc0a, 0xdd00,
                     0xdd5c, 0xdd9a, 0xddba, 0xde10, 0xde3f, 0xde6c, 0xded0, 0xdf8e}),
    0x27f38: ("reset", {0xda80, 0xdc00}),
    0x1c0e0: ("place", {0xdab1, 0xdb9d, 0xdc94, 0xdcf9, 0xdd4b, 0xdde7, 0xde16,
                         0xde57, 0xdeaf, 0xdee8, 0xdf47, 0xdf75, 0xdfb4}),
}


class Checks:
    query = "(check-sat-using (then simplify solve-eqs qfbv))"

    def __init__(self):
        self.script = [Path(__file__).with_name("argv.smt2").read_text()]
        self.expected = []

    def prove(self, name, given, conclusion):
        # A theorem must have a witness as well as no counterexample.
        self.script.append(f"""(push)
(assert {given})
{self.query}
(assert (not {conclusion}))
{self.query}
(pop)""")
        self.expected.extend([(name, "sat"), (name, "unsat")])

    def check(self, name, formula, result="sat"):
        self.script.append(f"(push)\n(assert {formula})\n{self.query}\n(pop)")
        self.expected.append((name, result))

    def run(self):
        run = subprocess.run(["z3", "-in", "-smt2", "-T:20", "-memory:256"],
                             input="\n".join(self.script), text=True,
                             capture_output=True, timeout=25)
        require(not run.returncode and not run.stderr, (run.stderr, run.stdout[-700:]))
        answers = run.stdout.splitlines()
        for (name, wanted), actual in zip(self.expected, answers, strict=True):
            require(actual == wanted, (name, wanted, actual))
        print(f"Z3 {len(answers)} checks, {answers.count('sat')} sat, "
              f"{answers.count('unsat')} unsat")


def main_loop(rows, imports):
    """Recompute the reverse slice ending at 42a3, including loop returns."""
    pred = defaultdict(list)
    for pc, row in rows.items():
        if not 0x3b7e <= pc < 0x42b5:
            continue
        after = pc + int(row["size"])
        if row["opcode"] == "JMP64r":
            targets = [int(t, 16) for t in row["ordered_targets"].split(",")]
        elif row["opcode"].startswith("CALL"):
            targets = () if row["ordered_targets"] == "0x1b008" else (after,)
        else:
            targets = successors(row, after)
        for dest in targets:
            pred[dest].append(pc)
    require(imports[rip(0x1b008, rows[0x1b008])] == ("msvcrt.dll", "exit"), "exit")
    require(not pred[0x3b7e], "main prologue re-entry")
    cases = rows[0x3beb]["ordered_targets"].split(",")
    require(len(cases) == 119 and cases[77] == "0x417c" and pred[0x4186] == [0x417c] and
            0x4186 in pred[0x4283] and cases[1] == cases[63] == "0x4246", "main cases")
    reach = walk([0x42a3], pred)
    require((len(reach), sum(len(pred[p]) for p in reach), len(pred[0x4283])) ==
            (279, 315, 31), "main loop")
    for start, stop in ((0x3b7e, 0x3b90), (0x4283, 0x42a3)):
        while start < stop:
            dest = start + int(rows[start]["size"])
            require(pred[dest] == [start], hex(dest))
            start = dest

    saved = {}
    fixed = set()
    frames = []
    calls = Counter()
    for pc in sorted(reach):
        r = rows[pc]
        text = r["assembly"]
        if text.split(" ", 1)[-1].split(",")[0] in ("rbp", "rsp", "ebp", "esp"):
            frames.append(text)
        if r["opcode"].startswith("CALL"):
            calls[r["ordered_targets"]] += 1
            if not r["ordered_targets"]:
                load = int(r["edge"].split("@")[1], 16)
                require(imports[rip(load, rows[load])] == ("msvcrt.dll", "_stricmp"), hex(pc))
        elif "W" in r["mc_effects"][:2] and pc not in (0x3b7e, 0x3b7f):
            width = {"MOV32mr": 4, "MOV32mi": 4, "MOV64mr": 8, "MOV64mi32": 8}[r["opcode"]]
            if "[rip +" in text:
                addr = rip(pc, r)
                require(width == 4 and (0x1c010 <= addr <= 0x1c020 or 0x24040 <= addr <= 0x24068),
                        hex(pc))
                fixed.add(pc)
            else:
                reg, disp = re.search(r"\[(r[bs]p) ([+-] 0x[0-9a-f]+)\]", text).groups()
                lo = {"rbp": -24, "rsp": -120}[reg] + int(disp.replace(" ", ""), 16)
                saved[pc] = lo, lo + width
    require(frames == ["push rbp", "sub rsp, 0x68", "lea rbp, [rsp + 0x60]"], "frame")
    require(len(fixed) == 28 and len(saved) == 11, "stores")
    require(saved.pop(0x3b89) == (8, 12) and saved.pop(0x3b8c) == (16, 24), "saved pair")
    require(all(-120 <= lo < hi <= 0 for lo, hi in saved.values()), "later store")
    require(calls == {"": 14, "0x1aff8": 4, "0x1693": 2, "0xc4e0": 1, "0xe030": 1}, "calls")


def audit(rows, ends):
    """Pin the non-scan summaries and account for every direct state write."""
    sites = {pc for pc, r in rows.items() if "0xd4d0" in r["ordered_targets"].split(",")}
    require(sites == CALLS, "permute_args references")
    _, graph = body(0xd9d0, ends[0xd9d0], rows)
    _, parser = body(0xd630, ends[0xd630], rows)
    writes = {addr: set() for addr in STATE}
    for pc in graph.keys() | parser.keys():
        row = rows[pc]
        if "W" in row["mc_effects"][:2] and "[rip +" in row["assembly"]:
            target = rip(pc, row)
            if target in writes:
                writes[target].add(pc)
    require(all(writes[p] == STATE[p][1] for p in STATE), "state writer drift")

    # Hand-checked cut points outside the automated scan projection.
    for pc, text in {
        0x1314: "lea r12d, [rbx + 0x1]", 0x1318: "movsxd r12, r12d", 0x131b: "shl r12, 0x3",
        0x132e: "mov rbp, rax", 0x1358: "mov qword ptr [rbp + rbx], rax",
        0x1375: "mov qword ptr [rbx], 0x0", 0x139f: "mov qword ptr [rax], r8",
        0x3b7f: "push rbx",
        0x3b89: "mov dword ptr [rbp + 0x20], ecx", 0x3b8c: "mov qword ptr [rbp + 0x28], rdx",
        0x428a: "mov rdx, qword ptr [rbp + 0x28]", 0x428e: "mov eax, dword ptr [rbp + 0x20]",
        0x42a1: "mov ecx, eax", 0xe039: "mov dword ptr [rsp + 0x28], 0x1",
        0xd9e8: "mov r12d, ecx", 0xd9eb: "mov rbp, rdx",
        0xd66c: "add eax, 0x1", 0xd90a: "mov rdx, qword ptr [rax + 8*rdx]",
        0xd90e: "add r14d, 0x2", 0xd955: "sub eax, 0x1",
        0xd4e9: "idiv esi", 0xd4fc: "idiv r13d", 0xd50c: "idiv r13d",
        0xd51d: "lea r9, [rdi + 8*rdx]", 0xd552: "cmovl edx, r10d", 0xd559: "movsxd r8, edx",
        0xd563: "mov qword ptr [r8], r11", 0xd566: "mov qword ptr [r9], r10",
    }.items():
        require(rows[pc]["assembly"] == text, hex(pc))

    for pc, rva in {0x1142: 0x24030, 0x1149: 0x24038, 0x130e: 0x24038, 0x1327: 0x24030,
                    0x137c: 0x24030, 0x1396: 0x24038, 0x13a2: 0x24030}.items():
        require(rip(pc, rows[pc]) == rva, hex(pc))
    for pc, dest in {0x116e: 0x1af90, 0x1322: 0x1b088, 0x1350: 0x1b088, 0x1368: 0x1b090,
                     0x1383: 0xc4e0, 0x13a9: 0x3b7e, 0x3b90: 0xc4e0, 0x42a3: 0xe030,
                     0xe046: 0xd9d0, 0xdb7c: 0xd630, 0xdf67: 0xd630}.items():
        require(rows[pc]["ordered_targets"] == hex(dest), hex(pc))
    for pc in graph:
        asm = rows[pc]["assembly"]
        if asm.split(" ", 1)[-1].split(",")[0] in {"rbp", "ebp", "bp", "bpl", "r12", "r12d",
                                                  "r12w", "r12b"}:
            require(pc in (0xd9d6, 0xd9d8, 0xd9e8, 0xd9eb, 0xdd84, 0xdd85, 0xdf94), hex(pc))
    return graph


def paths(graph, pc=0xda8a, path=()):
    """Stop at the next test of place, option, single dash or return."""
    require(pc not in path and len(path) < 64, "scan cycle or bound")
    if pc in (0xdb14, 0xdb26, 0xdc90, 0xdd7b):
        yield path + (pc,)
        return

    require(graph[pc], f"unexpected exit {pc:x}")
    for after in graph[pc]:
        yield from paths(graph, after, path + (pc,))


def operands(pc, row):
    text = row["assembly"].split(" #")[0]
    if "[rip +" in text:
        name, _ = STATE[rip(pc, row)]
        text = re.sub(r"dword ptr \[rip \+ 0x[0-9a-f]+\]", name, text)
    op, args = text.split(" ", 1)
    dst, src = args.split(", ")
    return op, dst, src


def project(path, rows, graph):
    """Extract index predicates, register arguments and poststates from one scan."""
    values = {x: x for x in ("a", "b", "i")}
    previous = instruction = dst = src = None
    values.update({"r12d": "n", "rbp": "v", "-0x1": "none", "0xffffffff": "none",
                   "0x1": "one"})
    guards, call = [], None
    # Ignore string classification, mode, place and optarg. Keep BOTH branch
    # outcomes. None defines a live index, count or vector in the pinned slice.
    ignored = {0xda99, 0xda9c, 0xdaa1, 0xdaa4, 0xdaaa, 0xdab1, 0xdab8, 0xdabc, 0xdac2,
               0xdac6, 0xdc58, 0xdc5c, 0xdc5e, 0xdc64, 0xdc69, 0xdc71, 0xdc74, 0xdd3e,
               0xdd4b, 0xdd93, 0xdde3, 0xdde7, 0xddee, 0xddf0, 0xddf6, 0xddfa, 0xde09,
               0xde16}
    for pc, after in zip(path, path[1:]):
        row = rows[pc]
        if pc in ignored or row["opcode"].startswith("JMP_"):
            continue
        if pc in CALLS or pc == 0xdc6c:
            if pc in CALLS:
                require(call is None, "second call in one scan")
                call = (pc, values["ecx"], values["edx"], values["r8d"], values["r9"])
            # Conditional return contract. Retain saved ECX at de2e, never the register.
            for reg in ("eax", "ecx", "edx", "r8d", "r9"):
                values.pop(reg, None)
        elif row["opcode"].startswith("JCC_"):
            require(instruction == "cmp" and graph[previous] == (pc,), hex(pc))
            test = {"je": "=", "jne": "distinct", "jge": "bvsge"}[row["assembly"].split()[0]]
            condition = f"({test} {values[dst]} {values[src]})"
            guards.append(condition if after == graph[pc][0] else f"(not {condition})")
        else:
            instruction, dst, src = operands(pc, row)
            previous = pc
            require(src in values and (instruction == "mov" or dst in values),
                    f"untracked operand at {pc:x}")
            if instruction == "mov":
                values[dst] = values[src]
            elif instruction in ("add", "sub"):
                values[dst] = f"(bv{instruction} {values[dst]} {values[src]})"
            else:
                require(instruction == "cmp", hex(pc))
    return " ".join(guards), call, (values["a"], values["b"], values["i"])


def scan_checks(checks, rows, graph):
    visits, feasible = Counter(), Counter()
    prefix = set()
    total = impossible = 0
    for path in paths(graph):
        total += 1
        guards, call, post = project(path, rows, graph)
        given = f"(and count-ok (scan a b i) {guards})"
        name = f"scan {total} to {path[-1]:x}"
        if call:
            visits[call[0]] += 1
            prefix.update(path[:path.index(call[0]) + 1])
        # With '--', either skip marking because a is absent but find b present,
        # or inspect/mark b because a is present yet subsequently find b absent.
        if 0xde20 in path and ((0xddd6 in path) != bool(call)):
            checks.check(name, given, "unsat")
            impossible += 1
            continue

        kind = "active" if path[-1] in (0xdb26, 0xdc90) else "scan"
        new_a, new_b, new_i = post
        goal = f"({kind} {new_a} {new_b} {new_i})"
        if not call and path[-1] == 0xdb14:
            goal = f"""(and {goal} (= {new_a} (ite (= a none) i a))
                       (= {new_b} none) (= {new_i} (inc i)))"""
        if kind == "active":
            goal = f"(and {goal} (= {new_a} a) (= {new_b} mark) (= {new_i} i))"
        if call:
            pc, x, y, z, ptr = call
            feasible[pc] += 1
            if pc == 0xdaf0:
                relation = f"""(and (= {y} b) (= {z} i) (bvslt i n)
                            (= {new_a} (rewind a b i)) (= {new_b} none) (= {new_i} (inc i)))"""
            elif pc == 0xddb5:
                relation = f"""(and (= {y} b) (= {z} i) (= i n)
                            (idle {new_a} {new_b}) (= {new_i} (rewind a b i)))"""
            else:
                relation = f"""(and (= {y} mark) (= {z} (inc i)) (bvsgt {z} i)
                            (idle {new_a} {new_b}) (= {new_i} (rewind a mark (inc i))))"""
            goal = f"(and {goal} (= {ptr} v) (= {x} a) (ordered {x} {y} {z}) {relation})"
            # Same decoded guards without inductive state. No reachable-input claim.
            bad = {0xdaf0: "(and (= a one) (= b i) (= i #x00000003) (= n #x00000004))",
                   0xddb5: "(and (= a one) (= b #x00000002) (= i (inc n)) (= n #x00000003))",
                   0xde32: f"(and (= a #x00000002) (= {y} one) (= i one) (= n #x00000003))"}[pc]
            checks.check(f"{pc:x} guard alone",
                         f"(and count-ok {guards} {bad} (not (ordered {x} {y} {z})))")
        checks.prove(name, given, goal)

    incoming = {(p, q) for p, succ in graph.items() for q in succ if q in prefix and p not in prefix}
    require(len(prefix) == 70 and incoming == {(0xda80, 0xda8a)}, "alternate scan entry")
    require((total, impossible) == (28, 3), "scan path count")
    require(visits == {0xdaf0: 2, 0xddb5: 1, 0xde32: 3}, "site visits")
    require(feasible == {0xdaf0: 2, 0xddb5: 1, 0xde32: 2}, "nonvacuous calls")
    return (f"scan {total} paths, {impossible} contradictions, conditional call paths " +
            ", ".join(f"{pc:x} {feasible[pc]}/{visits[pc]}" for pc in sorted(CALLS)))


def reentry_checks(checks):
    prove = checks.prove
    prove("initial or optind zero", "count-ok", "(scan none none one)")
    prove("explicit reset", "(and count-ok (between one i n))", "(scan none none i)")
    # da62/da6c must both run after dc0a. A stale pair would invert b < i.
    checks.check("lost reset", """(and count-ok (= n #x00000003) (= a one) (= b #x00000002)
                   (scan a b n) (not (scan a b one)))""")
    active = "(and count-ok (active a b i))"
    prove("cluster retains i", f"(and {active} (= b i))",
          "(and (not (scan a b i)) (scan a b (inc i)))")
    prove("consume one", active, "(and (bvsgt (inc i) i) (scan a b (inc i)))")
    prove("separate argument", f"(and {active} (bvslt (inc i) n))",
          "(and (bvsgt second (inc i)) (scan a b second) (active a b (inc i)))")
    prove("missing short argument", f"(and {active} (bvsge (inc i) n))",
          "(and (= (inc i) n) (scan a b n))")

    # d8f8-d923 tests argv[i+1]. A non-null load excludes the terminal slot.
    prove("long argument read", active, "(and (between one (inc i) n) (bvsgt second i))")
    prove("long argument present",
          f"(and {active} (=> (= (inc i) n) (= unknown-q null)) (distinct unknown-q null))",
          "(scan a b second)")
    prove("null and rollback, with or without warning", active,
          """(and (= (bvsub second one) (inc i)) (scan a b (inc i))
                  (bvsle second (inc n)))""")
    checks.check("lost sentinel or rollback",
                 f"(and {active} (= (inc i) n) (distinct unknown-q null) (bvsgt second n))")
    checks.check("unprotected warning reload",
                 f"(and {active} (= (inc i) n) (= unknown-d (inc second))"
                 " (not (scan a b (bvsub unknown-d one))))")


def allocation_checks(checks):
    prove = checks.prove
    extent = "(and count-ok layout separate)"
    prove("1322 request", "count-ok",
          """(and (bvsgt (inc n) n) (= bytes (bvadd (scale n) eight))
                  (bvule bytes #x0000000000040000) (bvuge bytes #x0000000000000010))""")
    prove("1358 copy step", f"(and {extent} (bvsle zero k) (bvslt k n))",
          """(and (in-vector k) (bvsgt (inc k) k) (bvsle (inc k) n)
                  (= (bvadd (slot k) eight) (slot (inc k)))
                  (bvule (slot (inc k)) (slot n)) (misses (slot k) cell))""")
    prove("1375 terminator", extent,
          """(and (in-vector n) (= (bvadd (slot n) eight) end)
                  (misses (slot n) cell) (misses (slot n) global-v))""")
    prove("137c and saved pair", extent,
          """(and (= (bvadd global-v eight) global-n)
                  (bvule (bvadd global-n four) image-end)
                  (bvule (bvadd saved-n four) saved-v)
                  (apart saved-n (bvadd saved-v eight) v end)
                  (apart saved-n (bvadd saved-v eight) image image-end))""")

    # The live object token comes from the allocator. Prove preservation of
    # both components of a reload, and its sentinel, across disjoint writes.
    before = f"(and {extent} (token v n) write-ok)"
    prove("139f process-owned destination",
          f"(and {before} (= width eight) off-image off-heap)",
          "(and (token (reload-v global-v) (reload-n global-n)) (untouched (slot n) eight))")
    prove("fixed main image writes", f"(and {before} (bvule image dest)"
          " (bvule (bvadd dest width) image-end))",
          "(and (token (reload-v saved-v) (reload-n saved-n)) (untouched (slot n) eight))")
    prove("saved arguments across earlier frame writes",
          f"(and {before} (bvule (bvadd dest width) saved-n) off-heap)",
          "(and (token (reload-v saved-v) (reload-n saved-n)) (untouched (slot n) eight))")
    prove("interior update and re-entry",
          f"(and {before} (= dest (slot k)) (= width eight) (bvsle one k) (bvslt k n))",
          """(and (token (reload-v saved-v) (reload-n saved-n)) (untouched (slot n) eight)
                  (untouched v eight) off-image off-stack)""")
    for loc in ("global-v", "saved-v"):
        checks.check("one-byte replacement " + loc,
                     f"""(and {before} (= width eight) (= (bvadd dest eight) (bvadd {loc} #x0000000000000001))
                         (not (token (reload-v {loc}) n)))""")
    checks.check("replaced count", f"(and {extent} (token v n) (not (token v (inc n))))")
    checks.check("VA reused", f"""(and {extent} private-live (distinct id null) (= current-space space)
                 (= current-base v) (= current-size bytes) (= sentinel null)
                 (distinct current-id null) (distinct current-id id) (not (token v n)))""")
    for reason, invalid in {
        "other space": "(distinct current-space space)",
        "short allocation": "(= current-size (scale n))",
        "released": "(not private-live)",
    }.items():
        prove(reason, f"(and {extent} {invalid})", "(not (token v n))")
    checks.check("negative non-sentinel index",
                 """(and (= a #xfffffffe) (= b one) (= i #x00000002) (= n #x00000003)
                     (distinct a none) (bvslt i n) (not (ordered a b i)) (not (scan a b i)))""")
    checks.check("end wraps", """(and count-ok layout (= v #xfffffffffffffff8)
                 (bvult end v) (not separate))""")
    checks.check("increment wraps",
                 "(and (= n #x7fffffff) (bvslt (inc n) zero) (not count-ok))")
    for shift in ("(bvsub cell #x0000000000000007)", "(bvadd cell #x0000000000000007)"):
        checks.check("one-byte image intersection", f"""(and count-ok layout (= n #x00000003)
                     (= (slot one) {shift}) (in-vector one) (not (misses (slot one) cell))
                     (not separate))""")


def cycle_checks(checks):
    prove = checks.prove
    entry = "(and count-ok (ordered a b c))"
    prove("signed differences", entry,
          """(and (between one left span) (between one right span)
                  (between one span n) (= span (bvadd left right))
                  (between one (rewind a b c) c))""")
    # CDQ and positive IDIV yield 0 <= remainder < divisor. For any
    # nonzero remainder the next divisor strictly decreases.
    cycle = f"(and {entry} (between one g right))"
    prove("Euclid step", f"(and {cycle} (bvsle zero k) (bvslt k g) (distinct k zero))",
          "(and (between one k right) (bvslt k g))")
    prove("d514-d530 first anchor", cycle,
          "(and (bvsle g span) (bvslt b limit) (bvsle limit c))")
    anchors = f"(and {cycle} (bvsle b j) (bvslt j limit))"
    prove("d56d next anchor", anchors,
          """(and (bvsle a j) (bvslt j c) (bvsgt (inc j) j)
                  (or (= (inc j) limit) (bvslt (inc j) limit))
                  (= (bvadd (slot j) eight) (slot (inc j))))""")
    prove("d546/d54a intermediate widths",
          "(and count-ok (between one k n) (between one left n) (between one right n))",
          """(and (= (wide (bvadd k right)) (bvadd (wide k) (wide right)))
                  (= (wide (bvsub k left)) (bvsub (wide k) (wide left))))""")
    for arm in ("(bvslt k b)", "(bvsge k b)"):
        prove("d543-d559 signed CMOVL " + arm, f"(and {entry} (bvsle a k) (bvslt k c) {arm})",
              "(and (bvsle a next) (bvslt next c))")
    # Apply to both the anchor j and the selected next index.
    prove("d530/d560 reads and d563/d566 writes",
          "(and count-ok layout separate (bvsle one k) (bvslt k n))", "(interior k)")


def marker_checks(checks):
    # argv[1..n-2] ordinary words, then '--'. Binding strchr is unnecessary
    # for this path. No claim that larger arithmetic bounds fit a command line.
    family = "(and count-ok (bvsge n #x00000003))"
    checks.prove("first ordinary word", family,
                 "(and (scan none none one) (scan one none (inc one)) (bvslt (inc one) n))")
    checks.prove("extend the gap",
                 f"(and {family} (scan one none i) (bvslt (inc i) n))",
                 "(and (scan one none (inc i)) (bvsgt (inc i) i))")
    checks.prove("last token is the marker",
                 f"(and {family} (= a one) (= b none) (= i (bvsub n one)))",
                 "(and (scan a b i) (= mark i) (= (inc i) n) (ordered a mark (inc i)))")

    last = f"(and {family} (= a one) (= b (bvsub n one)) (= c n))"
    checks.prove("single anchor and first destination",
                 f"(and {last} (between one g right) (= k b))",
                 "(and (= right one) (= g one) (= limit c) (= span b) (= next one))")
    checks.prove("all remaining interior slots",
                 f"(and {last} (bvsle one k) (bvslt k b))",
                 "(and (= next (inc k)) (bvsgt next k) (bvsle next b))")


def main():
    rows, ends, imports = inventory()
    main_loop(rows, imports)
    graph = audit(rows, ends)
    checks = Checks()
    allocation_checks(checks)
    summary = scan_checks(checks, rows, graph)
    reentry_checks(checks)
    cycle_checks(checks)
    marker_checks(checks)
    checks.run()
    print(summary)


if __name__ == "__main__":
    main()
