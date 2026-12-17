"""Trace the pinned Debug startup to main. All checks are static and conditional."""

from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a2-crt4"))
from handoff import fp, must, parents, pin, require
from options import BASE, metadata, recorded

ENTRY_RSP = 0x70000fd8
S = ENTRY_RSP - 48 - 192
# Pairs are (field RVA, initial target RVA). The public receipts supply
# fixup positions. The separate file check verifies their contents.
REFS = {
    0x1b1a8: 0x1b190, 0x1c030: 0x1d3c0, 0x1c0e0: 0x20848, 0x204e0: 0xc540,
    0x21170: 0x1c0c0, 0x21180: 0x1c100, 0x21190: 0x1b1a0,
    0x211a0: 0x21ba0, 0x211b0: 0x21ba0, 0x211d0: 0x204e0, 0x211f0: 0,
    0x21200: 0x29338, 0x21210: 0x29348, 0x21220: 0x29368, 0x21230: 0x29380,
    0x21240: 0x29390, 0x21250: 0x27e40, 0x21260: 0x27e28, 0x21270: 0x27e24,
    0x21280: 0x27e20, 0x21290: 0x27e80, 0x212a0: 0x27df0, 0x212b0: 0x27df8,
    0x212e0: 0x2a000, 0x212f0: 0x2a010, 0x21300: 0x2a018, 0x21310: 0x2a028,
    0x21320: 0x27e30, 0x21330: 0x27e00, 0x21340: 0x27e70, 0x21350: 0xcc80,
    0x21360: 0xc5e0, 0x21370: 0x27e10, 0x21380: 0x27f30,
    0x2a008: 0x1130, 0x2a020: 0x1010, 0x2a038: 0xc540, 0x2a040: 0xc510,
}
CELLS = {0x29338: "__argv", 0x29348: "__initenv", 0x29368: "_acmdln",
         0x29380: "_commode", 0x29390: "_fmode"}
THUNKS = {0x1af90: "__getmainargs", 0x1afa0: "__set_app_type", 0x1afa8: "__setusermatherr",
          0x1afb0: "_amsg_exit", 0x1afc8: "_initterm", 0x1afd8: "_onexit",
          0x1aff8: "atoi", 0x1b008: "exit", 0x1b088: "malloc", 0x1b090: "memcpy",
          0x1b0d0: "strlen"}


def sequence(rows, pc, *instructions):
    """Use the existing branch check. Spell RIP operands as @RVA with both references checked."""
    for expected in instructions:
        row = rows[pc]
        if "@" in expected:
            target = fp.rip(pc, row)
            text = re.sub(r"\[rip \+ 0x[0-9a-f]+\]", f"@{target:x}", row["assembly"].split(" #")[0])
            require(text == expected, (hex(pc), text, expected))
        else:
            pin(rows, pc, expected)
        pc += int(row["size"])
    return pc


def cfg(rows, start, end, stops=()):
    """Keep calls separate from the conditional continuation at the next instruction."""
    edges = {}
    for p, r in rows.items():
        if not start <= p < end:
            continue
        op = r["opcode"]
        after = p + int(r["size"])
        if p in stops:
            edges[p] = ()
        elif op.startswith("CALL"):
            edges[p] = (after,)
        elif op == "JMP64r":
            require(p in (0x3beb, 0x3d3a), "unresolved jump")
            edges[p] = tuple(int(t, 16) for t in r["ordered_targets"].split(","))
        else:
            edges[p] = fp.successors(r, after)
    reach = fp.walk([start], edges)
    require(reach <= edges.keys(), "outside graph")
    return {p: edges[p] for p in reach}


def effects(rows, graph):
    writes = {pc for pc in graph if "W" in rows[pc]["mc_effects"][:2]}
    calls = {pc for pc in graph if rows[pc]["opcode"].startswith("CALL")}
    return writes, calls


def incoming(rows, start, end, targets):
    """Explicit archive edges only. No inference about unknown indirect transfers."""
    return {(pc, int(t, 16)) for pc, row in rows.items() if not start <= pc < end
            for t in row["ordered_targets"].split(",") if t and int(t, 16) in targets}


def ordinary(edges, start, end, taken):
    """One acyclic path. Conditional edges are target first, fallthrough second."""
    pcs = {}
    while start != end:
        require(start not in pcs and edges[start], hex(start))
        dest = edges[start]
        require(start not in taken or len(dest) == 2, hex(start))
        pcs[start] = dest[0 if start in taken else -1]
        start = pcs[start]
    require(taken <= pcs.keys(), "untaken branch")
    return list(pcs)


def startup(rows, ends, imports):
    for pc, name in THUNKS.items():
        require(rows[pc]["opcode"] == "JMP64m" and rows[pc]["edge"] == "IAT" and
                imports[fp.rip(pc, rows[pc])] == ("msvcrt.dll", name), name)
    for slot, name in CELLS.items():
        require(imports[slot] == ("msvcrt.dll", name), name)
    for pc, name in ((0x11c8, "Sleep"), (0x1258, "SetUnhandledExceptionFilter"),
                     (0x1453, "GetStartupInfoA"), (0xdc20, "GetEnvironmentVariableW")):
        require(imports[fp.rip(pc, rows[pc])] == ("kernel32.dll", name), name)

    for start, mode in ((0x14d0, 0), (0x14b0, 1)):
        sequence(rows, start, "sub rsp, 0x28", "mov rax, qword ptr @21250",
                 f"mov dword ptr [rax], {mode:#x}", "call 0x1180")
    sequence(rows, 0x1180, "push r12", "push rbp", "push rdi", "push rsi", "push rbx",
             "sub rsp, 0x90", "mov ecx, 0xd", "xor eax, eax", "lea rdx, [rsp + 0x20]",
             "mov rdi, rdx", "rep stosq qword ptr es:[rdi], rax", "mov rdi, qword ptr @21250",
             "mov r9d, dword ptr [rdi]", "test r9d, r9d", "jne 0x1450",
             "mov rax, qword ptr gs:[0x30]", "mov rbx, qword ptr @212a0",
             "mov rsi, qword ptr [rax + 0x8]", "xor ebp, ebp", "mov r12, qword ptr @292f0",
             "jmp 0x11e9")
    g = cfg(rows, 0x1180, ends[0x1180], (0x140c, 0x13a9))
    require(incoming(rows, 0x1180, ends[0x1180], g) == {(0x14c1, 0x1180), (0x14e1, 0x1180)},
            "startup origin")
    writes, calls = effects(rows, g)
    require(writes == {0x1180, 0x1182, 0x1183, 0x1184, 0x1185, 0x119c, 0x11ed, 0x1214,
                       0x126c, 0x1280, 0x12e9, 0x1308, 0x1358, 0x1375, 0x137c, 0x139f,
                       0x142f, 0x143f, 0x148e}, "startup writes")
    require(calls == {0x11e6, 0x124a, 0x124c, 0x1258, 0x126f, 0x1274, 0x1287, 0x1322,
                      0x1344, 0x1350, 0x1368, 0x1383, 0x13a9, 0x140c, 0x142a, 0x1453,
                      0x1494}, "startup calls")
    pin(rows, 0x11d8, "cmp rsi, rax", "je 0x13f0", "mov ecx, 0x3e8", "call r12")
    sequence(rows, 0x13f0, "mov rsi, qword ptr @212b0", "mov ebp, 0x1",
             "mov eax, dword ptr [rsi]", "cmp eax, 0x1", "jne 0x120a",
             "mov ecx, 0x1f", "call 0x1afb0")
    sequence(rows, 0x11e9, "mov rax, rbp", "lock", "cmpxchg qword ptr [rbx], rsi",
             "test rax, rax", "jne 0x11d8", "mov rsi, qword ptr @212b0", "xor ebp, ebp",
             "mov eax, dword ptr [rsi]", "cmp eax, 0x1", "je 0x1407", "mov eax, dword ptr [rsi]",
             "test eax, eax", "je 0x1480", "mov dword ptr @2401c, 0x1",
             "mov eax, dword ptr [rsi]", "cmp eax, 0x1", "je 0x141c", "test ebp, ebp", "je 0x143d")
    sequence(rows, 0x1480, "mov rdx, qword ptr @21310", "mov rcx, qword ptr @21300",
             "mov dword ptr [rsi], 0x1", "call 0x1afc8", "jmp 0x121e")
    sequence(rows, 0x141c, "mov rdx, qword ptr @212f0", "mov rcx, qword ptr @212e0",
             "call 0x1afc8", "mov dword ptr [rsi], 0x2", "test ebp, ebp", "jne 0x1231",
             "xor eax, eax", "xchg qword ptr [rbx], rax", "jmp 0x1231")
    fresh = ordinary(g, 0x1180, 0x1231, {0x120e, 0x1223})
    reused = ordinary(g, 0x1180, 0x1231, {0x122b})
    require([p for p in fresh if p in calls] == [0x1494, 0x142a] and not calls.intersection(reused),
            "initializer order or bypass")
    initializers(rows, ends)
    must(0x1180, g, 0x13a9, 0x124c, 0x130e, 0x1322, 0x1327, 0x1375, 0x137c, 0x1383,
         0x1396, 0x139f, 0x13a2)
    return g


def initializers(rows, ends):
    pre = cfg(rows, 0x1010, ends[0x1010])
    require(effects(rows, pre) == ({0x101d, 0x102a, 0x1037, 0x1061, 0x1085, 0x1095},
                                  {0x1072, 0x1077, 0x1087, 0x1097, 0x10b5, 0x10ff}), "pre_c_init")
    sequence(rows, 0x1010, "sub rsp, 0x28", "mov rax, qword ptr @21260", "xor ecx, ecx",
             "mov dword ptr [rax], 0x1", "mov rax, qword ptr @21270", "mov dword ptr [rax], 0x1",
             "mov rax, qword ptr @21280", "mov dword ptr [rax], 0x1", "mov rax, qword ptr @211f0")
    sequence(rows, 0x105a, "mov rax, qword ptr @21250", "mov dword ptr @24020, ecx",
             "mov eax, dword ptr [rax]", "test eax, eax", "je 0x10b0", "mov ecx, 0x2",
             "call 0x1afa0", "call 0x1a920", "mov rdx, qword ptr @21340", "mov edx, dword ptr [rdx]",
             "mov dword ptr [rax], edx", "call 0x1a930", "mov rdx, qword ptr @21320",
             "mov edx, dword ptr [rdx]", "mov dword ptr [rax], edx", "call 0xc500",
             "mov rax, qword ptr @21180", "cmp dword ptr [rax], 0x1", "je 0x10f8")
    pin(rows, 0x10b0, "mov ecx, 0x1", "call 0x1afa0", "jmp 0x1077")
    sequence(rows, 0x10f8, "mov rcx, qword ptr @21360", "call 0xcc70")
    sequence(rows, 0xcc70, "mov qword ptr @27e60, rcx", "jmp 0x1afa8")
    pin(rows, 0xc500, "xor eax, eax", "ret")
    for start, field in ((0x1a920, 0x21240), (0x1a930, 0x21230)):
        sequence(rows, start, f"mov rax, qword ptr @{field:x}", "mov rax, qword ptr [rax]", "ret")
    sequence(rows, 0x1130, "sub rsp, 0x38", "mov rax, qword ptr @21370", "lea r8, @24028",
             "lea rdx, @24030", "lea rcx, @24038", "mov eax, dword ptr [rax]",
             "mov dword ptr @24018, eax", "mov rax, qword ptr @21330", "mov r9d, dword ptr [rax]",
             "lea rax, @24018", "mov qword ptr [rsp + 0x20], rax", "call 0x1af90", "nop",
             "add rsp, 0x38", "ret")


def before_copy(rows, ends):
    sequence(rows, 0x1231, "mov rax, qword ptr @211d0", "mov rax, qword ptr [rax]",
             "test rax, rax", "je 0x124c", "xor r8d, r8d", "mov edx, 0x2", "xor ecx, ecx",
             "call rax", "call 0xc8d0")
    tls = cfg(rows, 0xc540, ends[0xc540])
    sequence(rows, 0xc540, "push rsi", "push rbx", "sub rsp, 0x28",
             "mov rax, qword ptr @21170", "cmp dword ptr [rax], 0x2",
             "je 0xc558", "mov dword ptr [rax], 0x2", "cmp edx, 0x2", "je 0xc570")
    sequence(rows, 0xc570, "lea rbx, @2a058", "lea rsi, @2a058", "cmp rsi, rbx", "je 0xc562")
    for path in ({0xc550, 0xc55b, 0xc581}, {0xc55b, 0xc581}):
        writes, calls = effects(rows, ordinary(tls, 0xc540, 0xc56d, path))
        require(not calls and writes <= {0xc540, 0xc541, 0xc552}, "reason 2")

    sequence(rows, 0xc8d0, "push rbp", "push r15", "push r14", "push r13", "push r12", "push rdi",
             "push rsi", "push rbx", "sub rsp, 0x48", "lea rbp, [rsp + 0x40]",
             "mov r12d, dword ptr @27e50", "test r12d, r12d", "je 0xc908")
    sequence(rows, 0xc908, "mov dword ptr @27e50, 0x1", "call 0xd230", "cdqe",
             "lea rax, [rax + 4*rax]", "lea rax, [8*rax + 0xf]", "and rax, -0x10", "call 0xd490",
             "mov r13, qword ptr @211a0", "mov rbx, qword ptr @211b0", "mov dword ptr @27e54, 0x0",
             "sub rsp, rax", "lea rax, [rsp + 0x30]", "mov qword ptr @27e58, rax",
             "mov rax, r13", "sub rax, rbx", "cmp rax, 0x7", "jle 0xc8f1")
    sequence(rows, 0xd230, "mov rax, qword ptr @211f0", "xor ecx, ecx",
             "cmp word ptr [rax], 0x5a4d", "jne 0xd24f", "movsxd rdx, dword ptr [rax + 0x3c]",
             "add rax, rdx", "cmp dword ptr [rax], 0x4550", "je 0xd258")
    sequence(rows, 0xd258, "cmp word ptr [rax + 0x18], 0x20b", "jne 0xd24f",
             "movzx ecx, word ptr [rax + 0x6]", "mov eax, ecx", "ret")
    require(not any(p < 0xd4c2 and end > 0xd490 for p, end in ends.items()) and
            rows[0xd490]["opcode"] == "PUSH64r", "probe lacks unwind coverage and changes RSP")
    sequence(rows, 0xd490, "push rcx", "push rax", "cmp rax, 0x1000", "lea rcx, [rsp + 0x18]",
             "jb 0xd4b8", "sub rcx, 0x1000", "or qword ptr [rcx], 0x0", "sub rax, 0x1000",
             "cmp rax, 0x1000", "ja 0xd49f", "sub rcx, rax", "or qword ptr [rcx], 0x0",
             "pop rax", "pop rcx", "ret")
    sequence(rows, 0x1251, "mov rcx, qword ptr @21350", "call qword ptr @292e8",
             "mov rdx, qword ptr @21290", "lea rcx, [rip - 0x26c]", "mov qword ptr [rdx], rax",
             "call 0x1aa40", "call 0xc6e0", "mov rax, qword ptr @211f0",
             "mov qword ptr @24010, rax", "call 0x1a940")
    sequence(rows, 0x1aa40, "mov rax, rcx", "xchg qword ptr @28a20, rax", "ret")
    sequence(rows, 0x1a940, "mov rax, qword ptr @21220", "mov rax, qword ptr [rax]", "ret")
    pin(rows, 0xc6e0, "fninit", "ret")
    sequence(rows, 0x12e9, "mov qword ptr @24008, rax", "mov r8d, dword ptr [rdi]",
             "test r8d, r8d", "je 0x130e", "mov eax, 0xa", "test byte ptr [rsp + 0x5c], 0x1",
             "jne 0x13e0", "mov dword ptr @1c000, eax")


def copy(rows, graph):
    sequence(rows, 0x130e, "mov ebx, dword ptr @24038", "lea r12d, [rbx + 0x1]",
             "movsxd r12, r12d", "shl r12, 0x3", "mov rcx, r12", "call 0x1b088",
             "mov rdi, qword ptr @24030", "mov rbp, rax", "test ebx, ebx", "jle 0x149e",
             "sub r12, 0x8", "xor ebx, ebx", "nop")
    sequence(rows, 0x149e, "mov rbx, rax", "jmp 0x1375")
    sequence(rows, 0x1340, "mov rcx, qword ptr [rdi + rbx]", "call 0x1b0d0",
             "lea rsi, [rax + 0x1]", "mov rcx, rsi", "call 0x1b088", "mov r8, rsi",
             "mov qword ptr [rbp + rbx], rax", "mov rdx, qword ptr [rdi + rbx]",
             "mov rcx, rax", "add rbx, 0x8", "call 0x1b090", "cmp rbx, r12", "jne 0x1340",
             "add rbx, rbp", "mov qword ptr [rbx], 0x0", "mov qword ptr @24030, rbp",
             "call 0xc4e0", "mov rax, qword ptr @21210", "mov r8, qword ptr @24028",
             "mov ecx, dword ptr @24038", "mov rax, qword ptr [rax]", "mov qword ptr [rax], r8",
             "mov rdx, qword ptr @24030", "call 0x3b7e")
    reverse = parents(graph)
    for pc in graph:
        if 0x1314 <= pc <= 0x13a9:
            expected = {prev for prev in reverse[pc] if prev + int(rows[prev]["size"]) == pc}
            require(len(expected) == 1 and
                    reverse[pc] == expected | {0x1340: {0x1370}, 0x1375: {0x14a1}}.get(pc, set()),
                    f"side entry {pc:x}")


def constructors(rows):
    sequence(rows, 0xc4e0, "mov eax, dword ptr @27de0", "test eax, eax", "je 0xc4f0", "ret")
    sequence(rows, 0xc4f0, "mov dword ptr @27de0, 0x1", "jmp 0xc470")
    sequence(rows, 0xc470, "push rsi", "push rbx", "sub rsp, 0x28", "mov rdx, qword ptr @21190",
             "mov rax, qword ptr [rdx]", "mov ecx, eax", "cmp eax, -0x1", "je 0xc4c0",
             "test ecx, ecx", "je 0xc4ab", "mov eax, ecx", "sub ecx, 0x1", "lea rbx, [rdx + 8*rax]",
             "sub rax, rcx", "lea rsi, [rdx + 8*rax - 0x8]")
    sequence(rows, 0xc4c0, "xor eax, eax", "nop word ptr [rax + rax]", "lea r8d, [rax + 0x1]",
             "mov ecx, eax", "cmp qword ptr [rdx + 8*r8], 0x0", "mov rax, r8", "jne 0xc4c8",
             "jmp 0xc487")
    sequence(rows, 0xc4a0, "call qword ptr [rbx]", "sub rbx, 0x8", "cmp rbx, rsi", "jne 0xc4a0",
             "lea rcx, [rip - 0x82]", "add rsp, 0x28", "pop rbx", "pop rsi", "jmp 0x14f0")
    require(rows[0xc4a0]["ordered_targets"] == "0x1b190" and
            rows[0xc4a0]["edge"] == "initial-va64@0x1b1a8", "constructor origin")
    pin(rows, 0x1b190, "jmp 0x1510")
    sequence(rows, 0x1510, "lea rcx, @1520", "jmp 0x14f0")
    pin(rows, 0x14f0, "sub rsp, 0x28", "call 0x1afd8", "cmp rax, 0x1",
        "sbb eax, eax", "add rsp, 0x28", "ret")


def main():
    rows, ends, imports = fp.inventory()
    _, module = metadata()
    require(int(module["image_base_va"], 16) == BASE and int(module["entry_point_rva"], 16) == 0x14d0,
            "Debug root")
    require(REFS.keys() <= set(recorded(module)), "lost fixup")
    graph = startup(rows, ends, imports)
    before_copy(rows, ends)
    copy(rows, graph)
    constructors(rows)
    scratch = (40 * len(module["sections"]) + 15) & -16
    service = S  # The startup caller holds RSP at S + 8.
    callback = service - 48
    first_service = callback - 40 - 8
    args_service = callback - 56 - 8
    before = S - 8 * 8 - 72
    lowest = min(first_service, args_service, S - 56, before - 8 - 16)
    probe = before - scratch
    require((S, callback, args_service, lowest) ==
            (0x70000ee8, 0x70000eb8, 0x70000e78, 0x70000e48), "nested frames")
    require(before % 16 == 0 and before <= S - 32 and probe + 8 <= lowest and
            (scratch, probe) == (768, 0x70000b60), "relocator stack")
    print(len(graph), "startup positions,", len(REFS), "references, probe", hex(probe))


if __name__ == "__main__":
    main()
