"""Enumerate incoming Debug paths once around the loop. Keep duplicate switch indices."""

from collections import Counter, defaultdict

from startup import S, cfg, effects, fp, incoming, metadata, must, parents, pin, require, sequence
from handoff import argv

MAIN, JOIN, CALL = 0x3b7e, 0x4283, 0x42a3
FORMATS = ("png32", "png", "eps", "svg", "xpm", "ansi", "ansi256", "asciii",
           "ascii", "utf8", "ansiutf8", "ansi256utf8", "utf8i", "ansiutf8i")
COLORS = {0x41a2: (0x418b, 0x1c024, 0x427f), 0x41f0: (0x41d9, 0x1c028, 0x4282)}
INTEGERS = {
    "s": (0x3c5d, 0x1c014, "jg 0x4273"), "v": (0x3cb6, 0x24044, "jns 0x4276"),
    "m": (0x3db5, 0x1c018, "jns 0x4279"), "d": (0x3e0e, 0x1c01c, "jns 0x427c"),
}


def dispatch(rows, edges):
    sequence(rows, MAIN, "push rbp", "push rbx", "sub rsp, 0x68", "lea rbp, [rsp + 0x60]",
             "mov dword ptr [rbp + 0x20], ecx", "mov qword ptr [rbp + 0x28], rdx", "call 0xc4e0",
             "mov dword ptr [rbp - 0x2c], 0xffffffff", "mov qword ptr [rbp - 0x8], 0x0",
             "mov qword ptr [rbp - 0x10], 0x0", "mov qword ptr [rbp - 0x18], 0x0",
             "mov dword ptr [rbp - 0x30], 0x0", "jmp 0x4283")
    sequence(rows, JOIN, "mov r8, qword ptr @1c030", "mov rdx, qword ptr [rbp + 0x28]",
             "mov eax, dword ptr [rbp + 0x20]", "lea rcx, [rbp - 0x2c]",
             "mov qword ptr [rsp + 0x20], rcx", "lea r9, @1d0c0", "mov ecx, eax", "call 0xe030",
             "mov dword ptr [rbp - 0x1c], eax", "cmp dword ptr [rbp - 0x1c], -0x1", "jne 0x3bc0")
    sequence(rows, 0x3bc0, "cmp dword ptr [rbp - 0x1c], 0x76", "ja 0x4246",
             "mov eax, dword ptr [rbp - 0x1c]", "lea rdx, [4*rax]", "lea rax, @1f278",
             "mov eax, dword ptr [rdx + rax]", "cdqe", "lea rdx, @1f278", "add rax, rdx", "jmp rax")
    sequence(rows, 0x3d02, "mov rax, qword ptr @21380", "mov rax, qword ptr [rax]",
             "movzx eax, byte ptr [rax]", "movsx eax, al", "sub eax, 0x48", "cmp eax, 0x29",
             "ja 0x3d6c", "mov eax, eax", "lea rdx, [4*rax]", "lea rax, @1f454",
             "mov eax, dword ptr [rdx + rax]", "cdqe", "lea rdx, @1f454", "add rax, rdx", "jmp rax")
    must(MAIN, edges, CALL, 0x3b89, 0x3b8c, 0x3b90, JOIN, 0x428a, 0x428e, 0x42a1)
    must(0x42a8, edges, CALL, 0x42af, 0x3bc0, 0x3beb, JOIN)
    require(len(edges[0x3beb]) == 119 and len(edges[0x3d3a]) == 42, "switch bounds")
    for letter, arm in zip("orSkci8M", (0x3c2a, 0x3c3d, 0x4131, 0x4140, 0x414f,
                                         0x415e, 0x416d, 0x417c), strict=True):
        require(edges[0x3beb][ord(letter)] == arm, "local selector")
    for code, arm in zip("HLMQ", (0x3d60, 0x3d3c, 0x3d48, 0x3d54), strict=True):
        require(all(edges[0x3d3a][ord(c)-72] == arm for c in (code, code.lower())),
                "level selector")
    require(edges[0x3beb][0] == 0x4270 and edges[0x3beb][ord("l")] == 0x3d02, "flag or level")
    require(0x42a3 not in fp.walk([0x42b5, 0x4246, 0x3d6c], edges), "exit re-entry")


def scalars(rows):
    for pc, offset in ((0x3c2a, 8), (0x3c3d, 16)):
        sequence(rows, pc, "mov rax, qword ptr @21380", "mov rax, qword ptr [rax]",
                 f"mov qword ptr [rbp - {offset:#x}], rax", "jmp 0x4283")
    for pc in (0x4371, 0x43a0):
        pin(rows, pc, "mov rax, qword ptr [rbp - 0x10]")
    for pc in (0x4507, 0x451f):
        pin(rows, pc, "mov rcx, qword ptr [rbp - 0x8]")
    for call, field, branch in INTEGERS.values():
        sequence(rows, call - 13, "mov rax, qword ptr @21380", "mov rax, qword ptr [rax]",
                 "mov rcx, rax", "call 0x1aff8", f"mov dword ptr @{field:x}, eax",
                 f"mov eax, dword ptr @{field:x}", "test eax, eax", branch)
    literal = 0x1f09b
    for i, label in enumerate(FORMATS):
        call = 0x3e75 + i * 48
        value = (1, 0, 2, 3, 4, 5, 6, 8, 7, 9, 10, 11, 12, 13)[i]
        sequence(rows, call - 27, "mov rax, qword ptr @21380", "mov rax, qword ptr [rax]",
                 f"lea rdx, @{literal:x}", "mov rcx, rax", "mov rax, qword ptr @293b0",
                 "call rax", "test eax, eax", f"jne {call + 21:#x}",
                 f"mov dword ptr @24068, {value:#x}", "jmp 0x4283")
        literal += len(label) + 1


def warnings(rows, ends, edges):
    # In a hypothetical returning warning, the final result assignment must
    # still execute. Check all suffixes, including both arms of punctuation tests.
    for fn, sites, reg, returns in (
        (0xd630, {0xd8ab, 0xd8e5, 0xd94a, 0xd997}, "eax", {0xd7a0: 63, 0xd816: 58}),
        (0xd9d0, {0xdea4, 0xdf06, 0xdfd5}, "ebx", {0xde8a: 63, 0xdf20: 58}),
    ):
        _, graph = fp.body(fn, ends[fn], rows)
        require({p for p in graph if rows[p]["ordered_targets"] == "0xd5a0"} == sites, "warnings")
        for pc, value in returns.items():
            pin(rows, pc, f"mov {reg}, {value:#x}")
        ret, = (pc for pc in graph if not graph[pc])
        cut = {**graph, **dict.fromkeys(returns, ())}
        require(ret not in fp.walk(sites, cut), "warning return without error code")
        for pc in returns:
            must(pc, graph, ret, 0xdd7b if reg == "ebx" else 0xd7a5)

    unwind = ("add rsp, 0x48", "pop rbx", "pop rsi", "pop rdi", "pop rbp",
              "pop r12", "pop r13", "pop r14", "pop r15", "ret")
    pin(rows, 0xd7a5, *unwind)
    pin(rows, 0xd81b, "jmp 0xd7a5")
    for p in (0xde8f, 0xdf25):
        pin(rows, p, "jmp 0xdd7b")
    pin(rows, 0xdb81, "mov ebx, eax", "cmp eax, -0x1", "jne 0xdf6e")
    sequence(rows, 0xdf6c, "mov ebx, eax", "lea rax, @20848", "mov qword ptr @1c0e0, rax", "jmp 0xdd7b")
    pin(rows, 0xdd7b, "mov eax, ebx", *unwind)
    pin(rows, 0xe046, "call 0xd9d0", "add rsp, 0x38", "ret")
    require(all(edges[0x3beb][v] == 0x4246 for v in (1, 58, 63)), "warning case")


def color_outputs(rows, start, channels, fmt, loop, test, error):
    # The variadic arguments name four-byte locals. The final one is &consumed.
    sequence(rows, start, "lea rax, [rbp - 0x20]", "lea r8, [rax + 0x4]", "lea rcx, [rbp - 0x20]",
             "mov rax, qword ptr [rbp + 0x18]", "lea rdx, [rbp - 0xc]",
             f"mov qword ptr [rsp + {0x20 + 8*(channels-2):#x}], rdx",
             *(("lea rdx, [rbp - 0x20]", "add rdx, 0xc", "mov qword ptr [rsp + 0x28], rdx")
               if channels == 4 else ()),
             "lea rdx, [rbp - 0x20]", "add rdx, 0x8", "mov qword ptr [rsp + 0x20], rdx",
             "mov r9, r8", "mov r8, rcx", f"lea rdx, @{fmt:x}", "mov rcx, rax", "call 0x1530",
             "mov dword ptr [rbp - 0x8], eax", f"cmp dword ptr [rbp - 0x8], {channels-1:#x}",
             f"jle {error:#x}", "mov eax, dword ptr [rbp - 0xc]", f"cmp eax, {2*channels:#x}",
             f"je {loop - 9:#x}", "mov eax, 0xffffffff", "jmp 0x17f8",
             "mov dword ptr [rbp - 0x4], 0x0", f"jmp {test:#x}")
    pin(rows, loop, "mov eax, dword ptr [rbp - 0x4]", "cdqe",
        "mov ecx, dword ptr [rbp + 4*rax - 0x20]", "mov eax, dword ptr [rbp - 0x4]",
        "movsxd rdx, eax", "mov rax, qword ptr [rbp + 0x10]", "add rax, rdx", "mov edx, ecx",
        "mov byte ptr [rax], dl", "add dword ptr [rbp - 0x4], 0x1",
        f"cmp dword ptr [rbp - 0x4], {channels-1:#x}", f"jle {loop:#x}")


def color(rows, ends):
    for start, field, success in COLORS.values():
        sequence(rows, start, "mov rax, qword ptr @21380", "mov rax, qword ptr [rax]",
                 "mov rdx, rax", f"lea rax, @{field:x}", "mov rcx, rax", "call 0x1693",
                 "test eax, eax", f"je {success:#x}")
    sequence(rows, 0x1693, "push rbp", "mov rbp, rsp", "sub rsp, 0x60",
             "mov qword ptr [rbp + 0x10], rcx", "mov qword ptr [rbp + 0x18], rdx")
    graph = cfg(rows, 0x1693, ends[0x1693])
    calls = (0x16f4, 0x17a0)
    require(effects(rows, graph)[1] == {0x16aa, *calls}, "color calls")
    cut = {**graph, **dict.fromkeys(calls, ())}
    require(0x17f3 in fp.walk([0x1693], graph) and
            not {0x17f3, 0x1735, 0x1749, 0x17de} & fp.walk([0x1693], cut), "scanner bypass")
    pin(rows, 0x16a3, "mov rax, qword ptr [rbp + 0x18]", "mov rcx, rax", "call 0x1b0d0",
        "mov dword ptr [rbp - 0xc], eax", "mov eax, dword ptr [rbp - 0xc]",
        "cmp eax, 0x6", "jne 0x1751")
    color_outputs(rows, 0x16be, 3, 0x1e855, 0x171d, 0x173b, 0x170a)
    pin(rows, 0x1741, "mov rax, qword ptr [rbp + 0x10]", "add rax, 0x3",
        "mov byte ptr [rax], -0x1", "jmp 0x17f3", "mov eax, dword ptr [rbp - 0xc]",
        "cmp eax, 0x8", "jne 0x17ec")
    color_outputs(rows, 0x175d, 4, 0x1e864, 0x17c6, 0x17e4, 0x17b6)
    pin(rows, 0x17ea, "jmp 0x17f3")
    pin(rows, 0x17ec, "mov eax, 0xffffffff", "jmp 0x17f8", "mov eax, 0x0",
        "add rsp, 0x60", "pop rbp", "ret")
    pin(rows, 0x1530, "push rbp", "mov rbp, rsp", "sub rsp, 0x30",
        "mov qword ptr [rbp + 0x10], rcx", "mov qword ptr [rbp + 0x18], rdx",
        "mov qword ptr [rbp + 0x20], r8", "mov qword ptr [rbp + 0x28], r9",
        "lea rax, [rbp + 0x20]", "mov qword ptr [rbp - 0x10], rax",
        "mov rcx, qword ptr [rbp - 0x10]", "mov rdx, qword ptr [rbp + 0x18]",
        "mov rax, qword ptr [rbp + 0x10]", "mov r8, rcx", "mov rcx, rax", "call 0x120a0")
    pin(rows, 0x120a0, "push rdi", "mov eax, 0x1040", "call 0xd490", "sub rsp, rax",
        "xor eax, eax", "lea r9, [rsp + 0x20]", "mov r10, rcx", "mov ecx, 0x203",
        "mov rdi, r9", "rep stosq qword ptr es:[rdi], rax", "mov rcx, r9",
        "mov qword ptr [rsp + 0x20], r10", "mov byte ptr [rsp + 0x1028], 0x1", "call 0xe370")
    scanner_entry = S - 120 - 8 - (8 + 96) - 8 - (8 + 48) - 8
    before_probe = scanner_entry - 8
    # reserveReturn requires an aligned stack with 32 bytes below entry RSP.
    require(before_probe % 16 == 0 and before_probe > scanner_entry - 32, "shadow space")
    require((before_probe - 4096, before_probe - 0x1040, before_probe - 0x1040 - 8) ==
            (0x6ffffdb0, 0x6ffffd70, 0x6ffffd68), "scanner stack")


def paths(edges, live, pc, prefix=(), code=None, level=None):
    require(pc not in prefix and len(prefix) < 256, "cycle or trace bound")
    if pc == JOIN:
        yield prefix, code, level
        return
    for i, dest in enumerate(edges[pc]):
        if dest in live:
            yield from paths(edges, live, dest, prefix + (pc,),
                             i if pc == 0x3beb else code, i + 72 if pc == 0x3d3a else level)


def classify(rows, path, code, level):
    calls = tuple(p for p in path if rows[p]["opcode"].startswith("CALL"))
    if code is None:
        require(calls == (0x3b90,), "initialization")
        return "first", "__main", calls
    if code == ord("t"):
        require(0 < len(calls) <= len(FORMATS) and
                calls == tuple(range(0x3e75, 0x3e75 + 48 * len(calls), 48)), "type chain")
        return "t/" + FORMATS[len(calls)-1], "_stricmp", calls
    if chr(code) in INTEGERS:
        require(calls == (INTEGERS[chr(code)][0],), "integer")
        return chr(code), "atoi", calls
    if code in b"fb":
        require(calls == ((0x41a2,) if code == ord("f") else (0x41f0,)), "color")
        return chr(code), "color_set", calls
    require(not calls and (code == 0 or code in b"or8MScikl"), "unexpected arm")
    if code == ord("l"):
        require(level in b"HLMQhlmq", "level")
        return "l/" + chr(level), "local", calls
    return chr(code) if code else "0", "local", calls


def loop_graph(rows, ends):
    exits = {p for p, r in rows.items() if r["ordered_targets"] == "0x1b008"}
    edges = cfg(rows, MAIN, ends[MAIN], exits)
    pred = parents(edges)
    live = fp.walk([CALL], pred)
    require(len(live) == 279 and sum(t in live for p in live for t in edges[p]) == 315,
            "full reverse slice")
    require(incoming(rows, MAIN, ends[MAIN], live) == {(0x13a9, MAIN)} and not pred[MAIN],
            "independent origin")
    return edges, live, pred[JOIN]


def arrivals(rows, ends, imports):
    argv.main_loop(rows, imports)
    edges, live, sources = loop_graph(rows, ends)
    dispatch(rows, edges)
    scalars(rows)
    warnings(rows, ends, edges)
    color(rows, ends)

    routes = defaultdict(list)
    for start in (MAIN, 0x42a8):
        for path, code, level in paths(edges, live, start):
            routes[path[-1]].append(classify(rows, path, code, level))
    require(routes.keys() == sources and len(routes) == 31, "lost arrival")
    require(Counter(len(v) for v in routes.values()) == {1: 30, 8: 1}, "paths")
    require({label for label, _, _ in routes[0x3da3]} == {"l/" + c for c in "HLMQhlmq"}, "levels")
    require(Counter(v[0][1] for v in routes.values()) ==
            {"__main": 1, "local": 10, "atoi": 4, "_stricmp": 14, "color_set": 2}, "arm counts")
    options, _ = metadata()
    available = {0 if o.flag else o.value for o in options}
    require({i for i, target in enumerate(edges[0x3beb]) if target in live} ==
            available - {ord("h"), ord("V")}, "option set")
    return routes


def main():
    routes = arrivals(*fp.inventory())
    print("predecessor\tchoice\tadditional_call\tsites")
    for src, records in sorted(routes.items()):
        choice = ",".join(sorted(label for label, _, _ in records))
        _, kind, calls = records[0]
        print(hex(src), choice, kind, ",".join(map(hex, calls)) or "-", sep="\t")


if __name__ == "__main__":
    main()
