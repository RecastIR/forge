"""Offline cut, operand and intervening-write checks for the two Debug parser stores."""

from collections import defaultdict
import re

from options import END, FLAGS, SHORT, TABLE, fp, reject, require
import argv_proof as argv

WRAPPER, INTERNAL, PARSER, PERMUTE = 0xe030, 0xd9d0, 0xd630, 0xd4d0
SEARCH = {0xd681, 0xdb59, 0xdbba, 0xdc6c, 0xdcad}


def pin(rows, pc, *expected):
    """Match consecutive operands, including decoded branch sense and target."""
    for text in expected:
        row = rows[pc]
        asm = row["assembly"].split(" #")[0]
        if row["edge"] == "direct":
            require(int(asm.split()[1], 16) - 0x140000000 == int(row["ordered_targets"], 16), hex(pc))
            asm = asm.split()[0] + " " + row["ordered_targets"]
        require(asm == text, (hex(pc), asm, text))
        pc += int(row["size"])


def parents(edges):
    reverse = defaultdict(set)
    for src, successors in edges.items():
        for target in successors:
            reverse[target].add(src)
    return reverse


def must(fn, edges, dest, *cuts):
    require(dest in fp.walk([fn], edges), f"unreachable {dest:x}")
    for pc in cuts:
        require(dest not in fp.walk([fn], {**edges, pc: ()}), f"bypassed {pc:x} to {dest:x}")


def definitions(rows, sites, registers):
    # On these pinned paths implicit arithmetic destinations are volatile.
    # Check the explicit nonvolatiles separately from the call assumptions.
    writes = set()
    for pc in sites:
        op, _, args = rows[pc]["assembly"].partition(" ")
        if op not in ("push", "cmp", "test") and re.fullmatch(registers, args.split(",")[0]):
            writes.add(pc)
    return writes


def saves(rows, offsets, graphs):
    for fn in (PERMUTE, PARSER, INTERNAL):
        graph = graphs[fn]
        ret, = (pc for pc in graph if not graph[pc])
        push, pop = {}, {}
        for pc in graph:
            op, _, reg = rows[pc]["assembly"].partition(" ")
            if op == "push":
                push[pc] = (reg, offsets[pc] - 8)
            if op == "pop":
                pop[pc] = (reg, offsets[pc])
        require(len(push) == len(pop) == (6 if fn == PERMUTE else 8) and
                sorted(push.values()) == sorted(pop.values()), "unmatched save and restore")
        must(fn, graph, ret, *push, *pop)
    require(not definitions(rows, graphs[PERMUTE], r"r1[45][dwb]?"), "permutation clobber")


def geometry(rows, offsets, graphs, calls):
    saves(rows, offsets, graphs)
    pin(rows, 0x3b95, "mov dword ptr [rbp - 0x2c], 0xffffffff")
    pin(rows, 0x4291, "lea rcx, [rbp - 0x2c]", "mov qword ptr [rsp + 0x20], rcx",
        "lea r9, [rip + 0x18e1f]", "mov ecx, eax", "call 0xe030")
    pin(rows, 0xe030, "sub rsp, 0x38", "mov rax, qword ptr [rsp + 0x60]",
        "mov dword ptr [rsp + 0x28], 0x1", "mov qword ptr [rsp + 0x20], rax", "call 0xd9d0",
        "add rsp, 0x38", "ret")
    pin(rows, 0xd9e0, "mov r15d, dword ptr [rsp + 0xb8]", "mov r12d, ecx", "mov rbp, rdx",
        "mov r13, r8", "mov r14, r9")
    pin(rows, 0xd658, "mov r12, r8", "mov qword ptr [rsp + 0x98], rdx", "mov edx, 0x3d",
        "mov dword ptr [rsp + 0x3c], eax", "add eax, 0x1", "mov qword ptr [rsp + 0xa8], r9")
    for pc, target in ((0x4283, 0x1c030), (0x429a, TABLE), (0xd646, 0x1c0e0),
                       (0xd67b, 0x1c0ec), (0xd831, 0x27f30), (0xd919, 0x27f30),
                       (0xdce8, 0x27f30), (0xdfa1, 0x27f30), (0x3c50, 0x21380)):
        require(fp.rip(pc, rows[pc]) == target, hex(pc))

    # S-relative coordinates. argv.main_loop checks all incoming main paths.
    w = -120 - 8
    i = w + offsets[0xe046] - 8
    p = i + offsets[0xdb7c] - 8
    require((w, i, p) == (-128, -192, -336), "entry frames")
    require(w + offsets[0xe034] + 0x60 == -120 + 0x20 == -88, "outgoing pointer")
    require(w + offsets[0xe039] + 0x28 == i + offsets[0xd9e0] + 0xb8 == -144, "mode")
    require(all(p + offsets[pc] + 0xa8 == -304 for pc in (0xd66f, 0xd838, 0xd843)), "R9 home")
    g = graphs[INTERNAL]
    reverse = parents(g)
    for start, load, site in ((0xdb6b, 0xdb74, 0xdb7c), (0xdf56, 0xdf5f, 0xdf67)):
        pin(rows, start, "mov r8, r14", "mov rdx, r13", "mov rcx, rbp",
            "mov r9, qword ptr [rsp + 0xb0]", "call 0xd630", "mov ebx, eax")
        must(INTERNAL, g, site, 0xd9f1, start, load)
        require(i + offsets[site] - 8 == p and i + offsets[load] + 0xb0 ==
                w + offsets[0xe041] + 0x20 == -152, "wrapper spill")
        require(i + offsets[start] + 32 == p + offsets[0xd6b8] + 0xb0 == -296, "parser mode")
        before = fp.walk([load], reverse)
        extra = {0xdb7c, 0xdbba} if site == 0xdf67 else set()
        require(before & calls.keys() == {0xdaf0, 0xdb59, 0xdc20, 0xdc6c} | extra, "intervening calls")
        require(definitions(rows, before, r"r14[dwb]?") == {0xd9f1}, "R14 writes")
    require(definitions(rows, fp.walk([0xdb41], reverse), r"r15[dwb]?") ==
            {0xd9e0, 0xdc47, 0xdd20, 0xddc2, 0xdb41}, "mode writes")
    pin(rows, 0xdc47, "or r15d, 0x2")
    for site in (0xdd20, 0xddc2):
        pin(rows, site, "and r15d, -0x2")
    pin(rows, 0xdb81, "mov ebx, eax", "cmp eax, -0x1", "jne 0xdf6e")
    pin(rows, 0xd9b3, "mov eax, 0xffffffff", "jmp 0xd7a5")
    require(0xd9b3 not in fp.walk([0xd84b, 0xd85e], graphs[PARSER]), "fallback after store")
    require(reverse[0xdb67] == {0xdeb8, 0xdb64} and reverse[0xdf4e] == {0xdec1, 0xdf47},
            "parser mode inputs")
    pin(rows, 0xdb67, "mov dword ptr [rsp + 0x20], eax")
    pin(rows, 0xdf4e, "mov dword ptr [rsp + 0x20], 0x0")
    pin(rows, 0xdeb6, "xor eax, eax", "jmp 0xdb67")
    pin(rows, 0xdb41, "and r15d, 0x4", "je 0xde50")
    pin(rows, 0xdb53, "movsx edx, al", "mov rcx, r13", "call 0x1b0c0", "test rax, rax",
        "setne al", "movzx eax, al")
    pin(rows, 0xdc14, "xor edx, edx", "xor r8d, r8d")
    pin(rows, 0xdbb5, "mov edx, ebx", "mov rcx, r13", "call 0x1b0c0", "test rax, rax",
        "je 0xde66", "movzx edx, byte ptr [rax + 0x1]", "test r14, r14", "je 0xdbdf",
        "cmp ebx, 0x57", "jne 0xdbdf", "cmp dl, 0x3b", "je 0xdebd", "cmp dl, 0x3a", "je 0xdccd")
    must(INTERNAL, g, 0xdf67, 0xdbba, 0xdbd1, 0xdbd6, 0xdbd9)
    pin(rows, 0x3c57, "mov rax, qword ptr [rax]", "mov rcx, rax", "call 0x1aff8")
    pin(rows, 0x3c6e, "test eax, eax", "jg 0x4273")

    # Inventory all direct writes, including implicit pushes and CALL return slots.
    bases = {WRAPPER: w, INTERNAL: i, PARSER: p, PERMUTE: i + offsets[0xdaf0] - 8}
    stack, indirect, fixed = [], {}, []
    for fn, graph in graphs.items():
        for pc in graph:
            row = rows[pc]
            if pc in calls:
                kind, width, lo = "call", 8, offsets[pc] - 8
            elif "W" in row["mc_effects"][:2]:
                kind, width, lo = fp.write(pc, row, offsets[pc])
            else:
                continue
            if kind == "indirect":
                indirect[pc] = width
            elif kind == "image":
                fixed.append((int(lo, 16), width))
            elif fn in bases:
                stack.append((pc, bases[fn] + lo, width))
    require(indirect == {0xd563: 8, 0xd566: 8, 0xd84b: 4, 0xd85e: 4}, "indirect stores")
    for start, size, source in ((-68, 4, None), (-88, 8, None), (-152, 8, 0xe041),
                                (-304, 8, 0xd66f), (8, 4, None), (16, 8, None)):
        hits = {pc for pc, lo, width in stack if lo < start + size and start < lo + width}
        require(hits == ({source} if source else set()), (start, hits))
    ranges = [(0x1d000, END + len(SHORT) + 1), fp.CELL, (0x1c030, 0x1c038),
              (0x24030, 0x2403c), (0x21380, 0x21388)] + [(f, f + 4) for f in FLAGS.values()]
    require(len(fixed) == 54 and all(lo + size <= a or b <= lo
                                    for lo, size in fixed for a, b in ranges), "fixed overlap")
    print(f"{len(stack)} direct stack writes in four bodies, {len(fixed)} fixed writes in seven")


def selection(rows, graph, calls):
    before = fp.walk([0xd85e], parents(graph))
    require(definitions(rows, before, r"r1[25][dwb]?") ==
            {0xd658, 0xd6b5, 0xd6f1, 0xd771}, "table base or index overwrite")
    require(definitions(rows, before, r"[re]?b[xp]|bpl|b[hl]") ==
            {0xd6b0, 0xd6c5, 0xd6ed, 0xd72d, 0xd7c5, 0xd7c8, 0xd7cc, 0xd7cf}, "selector writes")
    for pc in (0xd84b, 0xd85e):
        must(PARSER, graph, pc, 0xd658, 0xd66f, 0xd681, 0xd69c, 0xd6b5, 0xd703,
             0xd7c5, 0xd7cc, 0xd838)
        # Ignoring flags permits a prefix exit with EBP still -1. Each actual
        # source of a valid index requires the name length comparison.
        require(pc in fp.walk([PARSER], {**graph, 0xd70f: ()}), "structural bypass")
        require(fp.walk([pc], parents(graph)) & calls.keys() == {0xd681, 0xd703, 0xd70f, 0xd878},
                "unexpected caller before store")
    must(PARSER, graph, 0xd72d, 0xd70f)
    must(PARSER, graph, 0xd7c0, 0xd70f)
    must(PARSER, graph, 0xd84b, 0xd843)
    must(PARSER, graph, 0xd85e, 0xd84e, 0xd852, 0xd858)
    require(0xd85e in fp.walk([PARSER], {**graph, 0xd84b: ()}), "null index still permits flag")
    # No external predecessor into a straight-line part of the selection loop.
    pred = parents(graph)
    require({pc: pred[pc] for pc in graph if 0xd69c <= pc <= 0xd777 and len(pred[pc]) > 1} == {
        0xd69c: {0xd699, 0xd885}, 0xd6fa: {0xd6ce, 0xd6f8},
        0xd6ea: {0xd6e2, 0xd726, 0xd70a, 0xd730, 0xd756},
        0xd728: {0xd721, 0xd726}, 0xd6e2: {0xd6e0, 0xd740}}, "loop joins")
    require(pred[0xd7c5] == {0xd7c0, 0xd777} and pred[0xd838] ==
            {0xd7d9, 0xd826, 0xd831, 0xd8f2, 0xd923} and pred[0xd84e] == {0xd841, 0xd84b},
            "unaccounted index or gate")
    pin(rows, 0xd681, "call 0x1b0c0", "mov r8, rax", "test rax, rax", "je 0xd870",
        "mov rsi, rax", "add r8, 0x1", "sub rsi, rdi")
    pin(rows, 0xd870, "mov rcx, rdi", "mov qword ptr [rsp + 0x28], rax", "call 0x1b0d0",
        "mov r8, qword ptr [rsp + 0x28]", "mov rsi, rax", "jmp 0xd69c")
    pin(rows, 0xd69c, "mov r14, qword ptr [r12]", "test r14, r14", "je 0xd779",
        "xor ecx, ecx", "mov qword ptr [rsp + 0x30], r8", "lea rbx, [r12 + 0x20]",
        "xor r15d, r15d", "movzx r13d, byte ptr [rsp + 0xb0]", "mov dword ptr [rsp + 0x28], ecx",
        "mov ebp, 0xffffffff", "and r13d, 0x1", "jmp 0xd6fa")
    pin(rows, 0xd6d0, "movsxd rax, ebp", "shl rax, 0x5", "add rax, r12",
        "mov edx, dword ptr [rax + 0x8]", "cmp dword ptr [rbx - 0x18], edx", "je 0xd738",
        "mov dword ptr [rsp + 0x28], 0x1", "mov r14, qword ptr [rbx]", "add rbx, 0x20",
        "add r15d, 0x1", "test r14, r14", "je 0xd760")
    pin(rows, 0xd6fa, "mov r8, rsi", "mov rdx, r14", "mov rcx, rdi", "call 0x1b0e0",
        "test eax, eax", "jne 0xd6ea", "mov rcx, r14", "call 0x1b0d0", "cmp rax, rsi",
        "je 0xd7c0", "cmp rsi, 0x1", "jne 0xd728", "test r13b, r13b", "jne 0xd6ea",
        "cmp ebp, -0x1", "jne 0xd6d0", "mov ebp, r15d", "jmp 0xd6ea")
    pin(rows, 0xd738, "mov rdx, qword ptr [rax + 0x10]", "cmp qword ptr [rbx - 0x10], rdx",
        "jne 0xd6e2", "mov eax, dword ptr [rax + 0x18]", "cmp dword ptr [rbx - 0x8], eax",
        "mov eax, 0x1", "cmove eax, dword ptr [rsp + 0x28]", "mov dword ptr [rsp + 0x28], eax",
        "jmp 0xd6ea")
    pin(rows, 0xd760, "mov ecx, dword ptr [rsp + 0x28]", "mov r8, qword ptr [rsp + 0x30]",
        "test ecx, ecx", "jne 0xd8b8", "mov r15d, ebp", "cmp ebp, -0x1", "jne 0xd7c5")
    pin(rows, 0xd7c0, "mov r8, qword ptr [rsp + 0x30]", "movsxd rbx, r15d", "shl rbx, 0x5",
        "add rbx, r12", "mov ebp, dword ptr [rbx + 0x8]", "test ebp, ebp", "jne 0xd820",
        "test r8, r8", "je 0xd838")
    pin(rows, 0xd820, "lea edx, [rbp - 0x1]", "cmp edx, 0x1", "ja 0xd838",
        "test r8, r8", "je 0xd8ef")
    pin(rows, 0xd8ef, "cmp ebp, 0x1", "jne 0xd838", "movsxd rdx, dword ptr [rsp + 0x38]",
        "mov rax, qword ptr [rsp + 0x90]", "mov r14d, dword ptr [rsp + 0x3c]",
        "mov rdx, qword ptr [rax + 8*rdx]")
    pin(rows, 0xd920, "test rdx, rdx", "jne 0xd838")
    pin(rows, 0xd838, "cmp qword ptr [rsp + 0xa8], 0x0", "je 0xd84e",
        "mov rax, qword ptr [rsp + 0xa8]", "mov dword ptr [rax], r15d",
        "mov rdx, qword ptr [rbx + 0x10]", "mov eax, dword ptr [rbx + 0x18]", "test rdx, rdx",
        "je 0xd7a5", "mov dword ptr [rdx], eax", "xor eax, eax", "jmp 0xd7a5")
    require(rows[0xd84b]["opcode"] == rows[0xd85e]["opcode"] == "MOV32mr", "write width")


def projection(graphs, calls):
    mapped = {pc for pc, (_, _, label) in calls.items() if label.endswith("!strchr")}
    require(mapped == SEARCH and all(calls[p][1:] ==
            ("unsupported", "0x1b0c0 -> 0x29490 msvcrt.dll!strchr") for p in mapped), "ledger sites")
    changed = {pc: (target, "bound" if pc in mapped else status, name)
               for pc, (target, status, name) in calls.items()}
    for inputs, size in ((calls, (369, 287)), (changed, (663, 607))):
        reach, returns = fp.routes(graphs, inputs)
        require((len(reach), len(returns)) == size, size)
        require(({0xd84b, 0xd85e} & returns) == (set() if inputs is calls else {0xd84b, 0xd85e}),
                "projection")
        print("Offline reachable / on return routes", *size)


def main():
    rows, ends, imports = fp.inventory()
    argv.main_loop(rows, imports)
    argv.audit(rows, ends)
    graphs, offsets, calls = {}, {}, {}
    for fn in fp.BODIES:
        rsp, graphs[fn] = fp.body(fn, ends[fn], rows)
        offsets.update(rsp)
        for pc in rsp:
            if rows[pc]["opcode"].startswith("CALL"):
                calls[pc] = fp.decode_call(pc, rows, imports)
    geometry(rows, offsets, graphs, calls)
    selection(rows, graphs[PARSER], calls)
    projection(graphs, calls)
    # Alter one fact at a time in memory. Keep the inventory and both images intact.
    for pc, old, new in ((0x4291, "0x2c", "0x28"), (0xe034, "0x60", "0x58"),
                         (0xd7b1, "r14", "r13"), (0xdc47, "0x2", "0x4"),
                         (0xdb74, "0xb0", "0xa8"), (0xdf5f, "r9", "r8"), (0xd66f, "r9", "rcx")):
        altered = {**rows, pc: dict(rows[pc], assembly=rows[pc]["assembly"].replace(old, new))}
        reject(geometry, altered, offsets, graphs, calls)
    for pc, old, new in ((0xd6f1, "0x1", "0x2"), (0xd717, "je", "jne"), (0xd74d, "cmove", "cmovne"),
                         (0xd7c5, "movsxd", "mov"), (0xd7c8, "0x5", "0x4"), (0xd841, "je", "jne"),
                         (0xd84b, "r15d", "r14d"), (0xd84e, "0x10", "0x8"), (0xd858, "je", "jne"),
                         (0xd85e, "[rdx]", "[rax]")):
        altered = {**rows, pc: dict(rows[pc], assembly=rows[pc]["assembly"].replace(old, new))}
        reject(selection, altered, graphs[PARSER], calls)
    for target in (0xd84b, 0xd85e, 0xd7c5):
        reject(selection, rows, {**graphs[PARSER], PARSER: (0xd632, target)}, calls)
    print("20 rejected operand and predecessor edits")


if __name__ == "__main__":
    main()
