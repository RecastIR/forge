"""Build and inspect the Windows fixtures inside the pinned Linux container."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

from manifests import SUITE, load_cases


def compile_suite(tree, config):
    subprocess.run(["cmake", "-S", SUITE / "fixtures", "-B", tree, "-G", "Ninja",
                    f"-DCMAKE_TOOLCHAIN_FILE={SUITE}/toolchain/windows-x64.cmake",
                    f"-DCMAKE_BUILD_TYPE={config.capitalize()}"], check=True)
    subprocess.run(["cmake", "--build", tree], check=True)
    return tree / "bin"


def inspect_image(path):
    report = subprocess.check_output(["x86_64-w64-mingw32-objdump", "-p", path], text=True)
    characteristics = re.search(r"^Characteristics\s+(0x[0-9a-fA-F]+)$", report, re.MULTILINE)
    flags = int(characteristics[1], 16) if characteristics else 0
    if (not re.search(r"file format pei-x86-64$", report, re.MULTILINE)
            or not re.search(r"^Magic\s+020b\s+\(PE32\+\)", report, re.MULTILINE)
            or not flags & 0x0002 or flags & 0x2000):
        raise ValueError(f"{path}: expected an AMD64 PE32+ executable image")
    return report


def inspect_pe(path, fixture_id):
    report = inspect_image(path)
    if not re.search(r"^Time/Date\s+Thu Jan\s+1 00:00:00 1970$", report, re.MULTILINE):
        raise ValueError(f"{path}: expected a zero COFF timestamp")

    tables = re.split(r"^\s*DLL Name: (\S+)\s*$", report, flags=re.MULTILINE)
    imports = {dll.lower(): table for dll, table in zip(tables[1::2], tables[2::2])}
    for dll in imports:
        if dll.startswith(("libgcc_s_", "libstdc++-", "libwinpthread-")):
            raise ValueError(f"{path}: unexpected MinGW runtime dependency {dll}")
    if fixture_id == "imports/kernel32":
        for name in ("GetCurrentProcessId", "GetModuleHandleW", "SetLastError", "GetLastError"):
            if not re.search(rf"^\s*[0-9a-f]+\s+\d+\s+{name}$",
                             imports.get("kernel32.dll", ""), re.MULTILINE):
                raise ValueError(f"{path}: missing KERNEL32.dll import {name}")
    return report


# Instruction-specific contracts are checked on the linked, callable leaf in
# each configuration. Operand spelling matters for byte aliases and widths.
INTEGER_WITNESSES = {
    "flag_add": ("add cl,dl", "seto al", "lahf"),
    "observe_add_byte": ("mov r11,rdx", "mov rdx,0x0", "cmp r9,r10", "mov rcx,rax", "add cl,dl", "mov r9,rcx",
                         "seto al", "lahf", "movzx eax,ax", "mov r10,rax"),
    "observe_mov_ah": ("mov r11,rdx", "mov rdx,0x0", "cmp r9,r10", "mov ah,dl", "mov r9,rax",
                       "seto al", "lahf", "movzx eax,ax", "mov r10,rax"),
    "observe_mov_ax": ("mov r11,rdx", "mov rdx,0x0", "cmp r9,r10", "mov ax,dx", "mov r9,rax",
                       "seto al", "lahf", "movzx eax,ax", "mov r10,rax"),
    "observe_mov_eax": ("mov r11,rdx", "mov rdx,0x0", "cmp r9,r10", "mov eax,edx", "mov r9,rax",
                        "seto al", "lahf", "movzx eax,ax", "mov r10,rax"),
    "observe_shr_dword": ("mov r11,rdx", "mov rdx,0x0", "cmp r9,r10", "shr eax,cl", "mov rdx,rcx",
                          "setb r9b", "setp r10b", "sete cl", "sets ch", "movzx r9d,r9b",
                          "movzx r10d,r10b", "movzx ecx,cx", "shl r10d,0x8", "shl ecx,0x10",
                          "or r10d,ecx", "or r10d,r9d", "mov r9,rax"),
    "flag_sub": ("sub cx,dx", "lahf"),
    "flag_adc": ("cmp rcx,rdx", "adc cl,dl", "lahf"),
    "flag_sbb": ("cmp r9,r9", "sete r9b", "cmp rcx,rdx", "sbb r8,r8", "sbb cl,dl", "lahf"),
    "carry_chain": ("add rax,rdx", "inc ax", "not rax", "adc rax,", "dec ah", "sbb rax,"),
    "neg_flags": ("shl rcx,", "neg rcx", "lahf"),
    "mixed_widths": ("mov ah,dl", "xor dh,ch", "add ax,dx"),
    "extensions": ("movsx eax,ch", "movsxd rax,eax", "movzx r8w,dl", "movsx rdx,dx", "xor rax,r8"),
    "multiply_flags": ("imul cx,dx", "setb al", "seto ah"),
    "logic_flags": ("or rcx,rdx", "and rcx,", "test rcx,rcx", "sete al", "setp ah"),
    "predicates": ("movabs rcx,0x8000000000000000", "movabs rcx,0x7fffffffffffffff") + tuple("set" + cc + " " for cc in
                        ("o", "no", "b", "ae", "e", "ne", "be", "a", "s", "ns", "p", "np", "l", "ge", "le", "g")),
    "conditional_moves": ("cmovl ax,dx", "cmovb eax,edx", "cmovp rax,rdx"),
    "shift_flags": ("cmp rdx,rcx", "sar dl,cl", "setp al", "setb ah"),
    "shift_widths": ("shr ax,cl", "shl dh,cl", "shr rdx,cl"),
    "shift_dword": ("cmp rcx,rdx", "shr edx,cl", "setb al", "setp ah", "sete r8b", "sets r9b"),
    "shift_one": ("shl dl,1", "seto al", "setb ah", "shr cx,1"),
    "joined_flags": ("cmp rcx,rdx", "jbe ", "sub rdx,rcx", "jmp ", "add rdx,rcx", "lahf"),
    "stack_roundtrip": ("mov QWORD PTR [rsp+0x8],rcx", "mov rax,QWORD PTR [rsp+0x8]"),
    "stack_widths": ("mov QWORD PTR [rsp+0x8],", "movsx r10,BYTE PTR", "movsx r8,WORD PTR",
                     "movsxd rdx,DWORD PTR", "mov eax,DWORD PTR"),
    "stack_overlap": ("mov QWORD PTR [rsp+0x9],rcx", "mov WORD PTR [rsp+0xb],dx", "mov eax,DWORD PTR [rsp+0xa]"),
    "stack_indexed": ("push rbp", "mov DWORD PTR [rsp+0x10],0x11223344", "mov DWORD PTR [rsp+0x14],0x80000001",
                      "mov DWORD PTR [rsp+0x18],edx", "mov DWORD PTR [rsp+0x1c],0xfedcba98",
                      "lea rbp,[rsp+0x20]", "and ecx,0x3", "mov rax,0xffffffffffffffff",
                      "movsxd eax,DWORD PTR [rbp+rcx*4-0x10]", "pop rbp"),
    "stack_branch": ("jg ", "mov QWORD PTR [rsp+0x8],rdx", "jmp ", "mov QWORD PTR [rsp+0x8],rcx", "adc rax,r10"),
    "stack_loop": ("mov rax,QWORD PTR [rsp+0x10]", "mov QWORD PTR [rsp+0x10],rax", "jne ", "mov rax,QWORD PTR [rsp+0x10]"),
    "integer_mix": ("shl ", "xor ", "imul "),
    "global_rmw": ("add BYTE PTR [rip", "seto ", "inc WORD PTR [rip", "dec BYTE PTR [rip", "setb ",
                   "sub DWORD PTR [rip", "setb ", "mov r8,QWORD PTR [rip"),
}


# CPU.3d's dependencies and their projections are checked as contiguous linked
# instructions. A mnemonic occurring elsewhere cannot witness the sequence.
SEQUENCE_WITNESSES = {
    "sequence_alias": ("cmp r9,r10", "mov ah,dl", "add ax,0x1", "mov r8,rax", "mov r9,r8",
                       "mov eax,edx", "mov r8,rax", "seto al", "lahf", "movzx eax,ax", "mov r10,rax"),
    "sequence_carry_borrow": ("mov r9,rax", "mov r10,rdx", "add rax,rcx", "adc rdx,r8",
                              "sub r9,rcx", "sbb r10,r8"),
    "sequence_flag_preserve": ("cmp r9,r10", "mov rcx,rax", "cmp rcx,rdx", "mov rax,rcx",
                               "lea r8,[rax+0x8]", "cmovb r8,rdx", "setb al", "jb ",
                               "movabs r9,0x1020304050607080", "jmp ", "movabs r9,0xfedcba9876543210"),
    "sequence_shift": ("cmp r9,r10", "shr eax,cl", "mov r9,rax", "cmove rax,r8", "setb r10b",
                       "setp ch", "sete dl", "sets dh", "movzx r10d,r10b", "movzx ecx,ch",
                       "movzx edx,dx", "mov r8,0x0", "adc r8,r9", "shl ecx,0x8", "shl edx,0x10",
                       "or r10d,ecx", "or r10d,edx"),
    "sequence_join": ("cmp r9,r10", "mov rcx,rax", "cmp rcx,rdx", "jb ", "mov rax,rdx",
                      "cmp rax,rax", "jmp ", "mov ah,dl", "mov r9,rax", "mov r8,0x0",
                      "adc r8,rax", "mov rcx,r8", "seto al", "lahf", "movzx eax,ax", "mov r10,rax"),
    "sequence_stack": ("cmp r9,r10", "mov QWORD PTR [rsp+0x28],rax", "mov QWORD PTR [rsp+0x30],rdx",
                       "mov WORD PTR [rsp+0x2a],dx", "mov BYTE PTR [rsp+0x2f],0x5a", "cmp rax,rdx",
                       "mov rcx,QWORD PTR [rsp+0x28]", "call ", "mov r9,rax", "mov rdx,QWORD PTR [rsp+0x30]",
                       "mov r8,0x0", "adc r8,r9", "mov rcx,r8", "seto al", "lahf", "movzx eax,ax",
                       "mov r10,rax", "lea rsp,[rsp+0x38]"),
}
SEQUENCE_PROJECTIONS = {
    "sequence_alias": ("r9", "rdx", "r8", "r10"),
    "sequence_carry_borrow": ("rax", "rdx", "r9", "r10"),
    "sequence_flag_preserve": ("rax", "rdx", "r8", "r9"),
    "sequence_shift": ("r9", "rax", "r8", "r10"),
    "sequence_join": ("r9", "rcx", "rdx", "r10"),
    "sequence_stack": ("r9", "rdx", "rcx", "r10"),
}


def leaf_instructions(output, symbol):
    heading = re.search(rf"^([0-9a-f]+) <{re.escape(symbol)}>:$", output, re.MULTILINE)
    if heading is None:
        raise ValueError(f"missing disassembly for {symbol}")
    # PE objdump can include adjacent symbols even with --disassemble=<symbol>.
    body = re.split(r"^(?:[0-9a-f]+ <[^>]+>:|Disassembly of section )", output[heading.end():],
                    maxsplit=1, flags=re.MULTILINE)[0]
    instructions = {}
    for address, text in re.findall(r"^[ \t]*([0-9a-f]+):[ \t]*([^\n]+)", body, re.MULTILINE):
        address = int(address, 16)
        if instructions and address <= next(reversed(instructions)):
            raise ValueError("duplicate or unordered instruction address")
        instructions[address] = " ".join(text.split())
    if not instructions or next(iter(instructions)) != int(heading[1], 16):
        raise ValueError("missing leaf entry instruction")
    return instructions


CONDITIONS = {"jo", "jno", "jb", "jae", "je", "jne", "jbe", "ja", "js", "jns",
              "jp", "jnp", "jl", "jge", "jle", "jg"}
FALLTHROUGH = {"mov", "movabs", "movzx", "movsx", "movsxd", "lea", "add", "sub", "xor",
               "and", "or", "test", "cmp", "shl", "shr", "sar", "inc", "dec", "not", "neg", "imul",
               "push", "pop", "cwde", "cdqe", "nop", "seto", "setb"}


def direct_target(operands):
    target = re.fullmatch(r"(?:0x)?([0-9a-f]+)(?: <[^>]+>)?", operands)
    return int(target[1], 16) if target else None


# Architectural names in independently decoded evidence, not Forge's modeled
# register set. An unsupported APX call still needs a verified diagnostic target.
GPRS = set("rax rbx rcx rdx rsi rdi rsp rbp".split()) | {f"r{i}" for i in range(8, 32)}


def split_rex(raw):
    """Return extension bits and opcode bytes for the primary opcode map."""
    rex = 0
    if raw and 0x40 <= raw[0] <= 0x4f:
        rex, raw = raw[0] & 0x0f, raw[1:]
    if len(raw) >= 2 and raw[0] == 0xd5 and raw[1] < 0x80:
        return raw[1], raw[2:]
    return rex, raw


def iat_call_slot(raw, address):
    _, body = split_rex(raw)
    if len(body) == 6 and body[:2] == b"\xff\x15":
        return address + len(raw) + int.from_bytes(body[2:], "little", signed=True)
    return None


def register_call_encoding(raw, *, rejected_prefix=False):
    _, body = split_rex(raw)
    if rejected_prefix:
        # An accepted extension prefix cannot justify a prefix failure.
        if len(body) == 2:
            return False
        # LLVM decodes a leading LOCK and the acquire/release LOCK sequences
        # as separate instructions. They cannot be part of the reported CALL.
        if raw.startswith(b"\xf0") or b"\xf2\xf0" in raw or b"\xf3\xf0" in raw:
            return False
        legacy = {0xf0, 0xf2, 0xf3, 0x2e, 0x36, 0x3e, 0x26, 0x64, 0x65, 0x66, 0x67}
        while raw and (raw[0] in legacy or 0x40 <= raw[0] <= 0x4f):
            raw = raw[1:]
        _, body = split_rex(raw)
    return len(body) == 2 and body[0] == 0xff and body[1] & 0xf8 == 0xd0


def call_padding(asm, raw):
    if asm == "nop":
        return raw is None or raw == b"\x90"
    if not re.fullmatch(r"nop[wl]? (?:word|dword) ptr \[.+\]", asm.lower()):
        return False
    if raw is None:
        return True
    body = raw.removeprefix(b"\x66")
    if body and 0x40 <= body[0] <= 0x47:
        body = body[1:]
    # A memory-form 0F 1F /0, as Forge admits it. Objdump also prints reserved /1-/7 hints
    # as NOP. docs/lifting.md#multibyte-nop-admission
    return len(body) >= 3 and body.startswith(b"\x0f\x1f") and body[2] < 0xc0 and not body[2] & 0x38


def register_call_targets(graph, decode, *, encoding=None, forward_call=None):
    """Independently recover RIP-relative targets from reachable linked disassembly."""
    preds = {}
    for address, edges in graph.items():
        for successor in edges:
            preds.setdefault(successor, []).append(address)
    targets = {}
    for address in graph:
        text, continuation = decode(address)
        op, _, reg = text.partition(" ")
        if op != "call" or reg not in GPRS:
            continue
        if encoding:
            raw = encoding(address, continuation)
            if not register_call_encoding(raw):
                raise ValueError(f"unsupported register call encoding at {address:x}")
        cursor = address
        while cursor != next(iter(graph)):
            incoming = preds.get(cursor, [])
            if len(incoming) != 1:
                break
            parent = incoming[0]
            instr, end = decode(parent)
            if end != cursor:
                break
            # A branch or previous call is never a producer or a transparent instruction.
            asm = instr.partition("#")[0].strip()
            raw = encoding(parent, end) if encoding else None
            if call_padding(asm, raw):
                cursor = parent
                continue
            lea = re.fullmatch(r"lea " + reg + r",\s*\[rip(?:\s*([+-])\s*(0x[0-9a-f]+|\d+))?\]", asm)
            if lea:
                disp = int(lea[2] or "0", 0) * (-1 if lea[1] == "-" else 1)
                # GNU objdump sometimes prints a negative disp32 as an unsigned hex word.
                disp = ((disp + (1 << 31)) % (1 << 32)) - (1 << 31)
                if raw is not None:
                    rex, body = split_rex(raw)
                    if (not rex & 8 or len(body) != 6 or body[0] != 0x8d or body[1] & 0xc7 != 5
                            or int.from_bytes(body[2:], "little", signed=True) != disp):
                        break
                targets[address] = end + disp
            break
        if address not in targets:
            if forward_call is None:
                raise ValueError(f"unproven register call at {address:x}")
            targets[address] = forward_call(address, reg, preds)
    return targets


def reachable_instructions(entry, decode, in_body, allow_call, ordinary, *, end=None, indirect=None,
                           register_calls=False, iat_call=None, terminals=("ret",)):
    # Follow numeric disassembly addresses from the entry, including both conditional edges.
    graph = {}
    pending = [entry]
    while pending:
        address = pending.pop()
        if address in graph:
            continue
        text, following = decode(address)
        opcode, _, operands = text.partition(" ")
        successors = []
        if opcode in terminals and not operands:
            graph[address] = successors
            continue
        if opcode == "jmp" or opcode in CONDITIONS:
            target = direct_target(operands)
            if target is None and opcode == "jmp" and indirect is not None:
                successors = indirect(address, operands, graph)
            elif target is None or not in_body(target):
                raise ValueError(f"invalid direct target at {address:x}: {text}")
            else:
                successors.append(target)
        elif opcode == "call":
            target = direct_target(operands)
            if target is not None:
                accepted = allow_call(target)
            else:
                accepted = ((register_calls and operands in GPRS) or
                            (iat_call is not None and iat_call(address, following)))
            if not accepted:
                raise ValueError(f"unexpected direct call target at {address:x}: {text}")
        elif opcode not in ordinary:
            raise ValueError(f"unsupported instruction or transfer at {address:x}: {text}")
        if opcode != "jmp":
            if following is None or (following == end and opcode in CONDITIONS):
                raise ValueError(f"fallthrough outside leaf at {address:x}")
            if following != end:
                successors.append(following)
        graph[address] = successors
        pending.extend(successors)
    return graph


def reachable_leaf(instructions, *, call_entries=(), register_calls=False):
    addresses = list(instructions)
    following = dict(zip(addresses, addresses[1:]))
    return reachable_instructions(addresses[0], lambda a: (instructions[a], following.get(a)),
                                  instructions.__contains__, call_entries.__contains__,
                                  FALLTHROUGH | ({"adc", "lahf", "sete"} if call_entries else set()),
                                  register_calls=register_calls)


def natural_loops(graph):
    entry = next(iter(graph))
    predecessors = {address: set() for address in graph}
    for source, targets in graph.items():
        for target in targets:
            predecessors[target].add(source)
    dominators = {address: set(graph) for address in graph}
    dominators[entry] = {entry}
    changed = True
    while changed:
        changed = False
        for address in graph:
            if address == entry:
                continue
            incoming = set.intersection(*(dominators[p] for p in predecessors[address])) | {address}
            if incoming != dominators[address]:
                dominators[address] = incoming
                changed = True

    loops = {}
    for source, targets in graph.items():
        for header in targets:
            if header not in dominators[source]:
                continue
            body = {header, source}
            pending = [source] if source != header else []
            while pending:
                for predecessor in predecessors[pending.pop()]:
                    if predecessor not in body:
                        body.add(predecessor)
                        pending.append(predecessor)
            # Multiple latches with the same header still form one loop.
            loops.setdefault(header, set()).update(body)
    return loops, predecessors


def check_nested_exits(instructions):
    graph = reachable_leaf(instructions)
    returns = {address for address, targets in graph.items() if not targets}
    if len(returns) < 2:
        raise ValueError("expected at least two reachable returns")
    loops, predecessors = natural_loops(graph)
    for outer in loops.values():
        # Find exit destinations that can reach a return without reentering the outer loop.
        returning = returns - outer
        pending = list(returning)
        while pending:
            for predecessor in predecessors[pending.pop()] - outer - returning:
                returning.add(predecessor)
                pending.append(predecessor)
        for inner in loops.values():
            if not inner < outer:
                continue
            enclosing = outer - inner
            inner_targets = {target for source in inner for target in graph[source]}
            inner_exits = inner_targets & returning
            # A peeled inner iteration may branch to the same early return; it cannot
            # witness an outer early exit. Require distinct outer decisions and exits.
            outer_exits = [(source, target) for source in enclosing for target in graph[source]
                           if target in returning and target not in inner_exits]
            if (inner_targets & enclosing and inner_exits and
                    len({source for source, _ in outer_exits}) >= 2 and
                    len({target for _, target in outer_exits}) >= 2):
                return
    raise ValueError("expected nested natural loops with inner continuation and early exits at both levels")


FRAME_LOCALS = {
    "calculate": ("mov QWORD PTR [rbp-0x20]", "mov QWORD PTR [rbp-0x18]", "mov QWORD PTR [rbp-0x10]", "imul "),
    "branch_locals": ("mov BYTE PTR [rbp-", "mov WORD PTR [rbp-", "mov DWORD PTR [rbp-", "cdqe"),
    "count_locals": ("mov QWORD PTR [rbp-", "add DWORD PTR [rbp-", "cmp eax,DWORD PTR [rbp-"),
}


def frame_slots(body, opcode, width, base, *, store=False):
    """Collect displacements of direct frame operands in the linked Intel listing."""
    slots = set()
    for text in body:
        mnemonic, _, operands = text.partition(" ")
        if mnemonic != opcode:
            continue
        dest, _, src = operands.partition(",")
        operand = dest if store else src
        match = re.fullmatch(rf"{width} PTR \[{base}([+-]0x[0-9a-f]+)?\]", operand)
        if match:
            slots.add(int(match[1] or "0", 16))
    return slots


def check_frame(name, instructions, config):
    graph = reachable_leaf(instructions)
    body = [instructions[address] for address in sorted(graph)]
    if config == "debug":
        if body[:2] != ["push rbp", "mov rbp,rsp"] or not body[2].startswith("sub rsp,"):
            raise ValueError("missing unoptimized RBP frame")
        witnesses = (*FRAME_LOCALS[name], "add rsp,", "pop rbp", "ret")
        if body.count("ret") != 1:
            raise ValueError("expected a shared frame epilogue")
    else:
        witnesses = ("sub rsp,", "mov ", "add rsp,", "ret")
    for witness in witnesses:
        if not any(text.startswith(witness) for text in body):
            raise ValueError(f"missing reachable {witness!r}")
    if name == "calculate" and config == "release":
        stores = frame_slots(body, "mov", "QWORD", "rsp", store=True)
        loads = frame_slots(body, "mov", "QWORD", "rsp")
        if not {0, 8, 16} <= stores & loads or not any(text.startswith("imul ") for text in body):
            raise ValueError("expected stores and reloads of three array slots and a multiply")
    if name == "branch_locals" and config == "release":
        if body.count("ret") != 2:
            raise ValueError("expected two reachable returns")
        for width, opcode in (("BYTE", "movzx"), ("WORD", "movsx"), ("DWORD", "movsxd")):
            stores = frame_slots(body, "mov", width, "rsp", store=True)
            if not stores & frame_slots(body, opcode, width, "rsp"):
                raise ValueError(f"missing {opcode} reload of a stored {width} local")
    if name == "count_locals":
        loops, _ = natural_loops(graph)
        base = "rbp" if config == "debug" else "rsp"
        for loop in loops.values():
            loop_body = [instructions[a] for a in loop]
            loads = frame_slots(loop_body, "mov", "QWORD", base)
            if loads & frame_slots(loop_body, "mov", "QWORD", base, store=True):
                return
        raise ValueError("missing loop with stack-resident accumulator")
    if name == "branch_locals" and config == "debug":
        _, predecessors = natural_loops(graph)
        epilogue = next(a for a in graph if instructions[a].startswith("add rsp,"))
        if len(predecessors[epilogue]) < 3:
            raise ValueError("missing three return paths into the shared epilogue")


IMAGE_LEAVES = {"lookup", "image_direct", "image_spill", "image_loop", "image_widths", "image_target_join"}
GLOBAL_SYMBOLS = {"global_array": ("words",), "global_counters": ("warm", "cold"),
                  "global_static": ("_ZZ13global_staticE5total", "_ZL7weights"),
                  "global_pointer": ("_ZL7current", "_ZL7counter"), "global_rmw": (".cells",),
                  "global_retarget": (".initial", ".other", ".ptrslot")}


def indexed_lookup(instructions, graph, loads):
    # The pinned compiler emits the LEA and read in one basic block. Release
    # masks the index between them; Debug scales it before taking the base.
    incoming = {addr: 0 for addr in graph}
    for edges in graph.values():
        for target in edges:
            incoming[target] += 1
    for addr in graph:
        match = re.match(r"lea (r\w+),\[rip", instructions[addr])
        if not match:
            continue
        base = match[1]
        mask = None
        while len(graph[addr]) == 1:
            addr = graph[addr][0]
            if incoming[addr] != 1:
                break
            line = instructions[addr]
            if line in loads and "DWORD PTR [" in line:
                address = line.partition("[")[2].partition("]")[0]
                terms = [term.removesuffix("*1") for term in address.split("+")]
                if len(terms) == 2 and base in terms:
                    index = terms[1 - terms.index(base)].removesuffix("*4")
                    if (index != base and re.fullmatch(r"r(?:[abcd]x|[sb]p|[sd]i|[89]|1[0-5])", index)
                            and mask in (None, index, "e" + index[1:], index + "d")):
                        return True
            change = re.fullmatch(r"and (\w+),0x7", line)
            if not change or mask is not None:
                break
            mask = change[1]
    return False


def section_rows(sections):
    return [(int(start, 16), int(size, 16), int(offset or "0", 16), flags)
            for size, start, offset, flags in re.findall(
                r"^\s*\d+\s+\S+\s+([0-9a-f]+)\s+([0-9a-f]+)\s+[0-9a-f]+(?:\s+([0-9a-f]+))?[^\n]*\n\s+([^\n]+)",
                sections, re.MULTILINE)]


def follow_assembly_path(instructions, graph, start, *expected):
    # Walk consecutive CFG edges in the hand-assembled leaf. Resolve RIP operands
    # by their linked VA; branch destinations come from the disassembly graph.
    edges = [start]
    for wanted in expected:
        if len(edges) != 1:
            raise ValueError(f"expected a single path to {wanted!r}")
        addr = edges[0]
        code, _, target = instructions[addr].partition(" # ")
        if target:
            va = int(target.split()[0], 16)
            code = re.sub(r"\[rip[^]]*\]", f"[{va:x}]", code)
        if code.startswith(("je ", "jmp ")):
            code = code.split()[0]
        if code != wanted:
            raise ValueError(f"expected {wanted!r} at {addr:x}, found {instructions[addr]!r}")
        edges = graph[addr]
    return edges


def check_target_join(instructions, graph, sections):
    narrow, wide = follow_assembly_path(instructions, graph, min(graph), "test rcx,rcx", "je")
    first, second = (sections.get(instructions[addr]) for addr in (narrow, wide))
    if first is None or second is None or first[0] == second[0]:
        raise ValueError("expected a branch selecting two distinct immutable sections")
    join = follow_assembly_path(instructions, graph, narrow, f"lea r8,[{first[1]:x}]", "xor r10d,r10d", "sub r11d,r11d")
    other = follow_assembly_path(instructions, graph, wide, f"lea r8,[{second[1]:x}]", "xor r10,r10", "sub r11,r11", "jmp")
    if other != join:
        raise ValueError("offset arithmetic must begin at the shared join")
    follow_assembly_path(instructions, graph, join[0], "sub r10d,0x1", "mov eax,0xffffffff", "sub r10,rax",
                         "add eax,0x4", "mov r9,r8", "add r9,r10", "add r9,r11", "add r9,rax",
                         "mov QWORD PTR [rsp+0x8],r9", "mov r10,QWORD PTR [rsp+0x8]", "movzx eax,WORD PTR [r10+0x1]",
                         "add rax,rdx", "ret")


def check_image_leaf(name, instructions, sections, config):
    graph = reachable_leaf(instructions)
    body = [instructions[address] for address in sorted(graph)]
    # Verify resolved VAs against the linked PE's section table, independently of Forge.
    sections = section_rows(sections)
    references = [line for line in body if "[rip" in line]
    if not references:
        raise ValueError("missing reachable RIP-relative data reference")
    target_sections = {}
    for line in references:
        target = re.search(r"#\s*(?:0x)?([0-9a-f]+)", line)
        section = next((start for start, size, _, flags in sections if target
                        and start <= int(target[1], 16) < start + size and "READONLY" in flags
                        and ("CODE" in flags) == (name == "image_widths")), None)
        if section is None:
            raise ValueError(f"missing immutable section target for {line}")
        target_sections[line] = (section, int(target[1], 16))
    loads = [line for line in body if re.match(r"mov(?:sx|sxd|zx)? \w+,(?:BYTE|WORD|DWORD|QWORD) PTR \[", line)
             and not re.search(r"\[(rsp|rbp)", line)]
    if not loads:
        raise ValueError("missing reachable image load")
    if name == "lookup" and not indexed_lookup(instructions, graph, loads):
        raise ValueError("missing indexed doubleword lookup through the live table base")
    if name == "image_direct" and config == "release" and not any(line in loads for line in references):
        raise ValueError("missing direct RIP-relative load")
    if name == "image_loop" and not any(instructions[a] in loads for loop in natural_loops(graph)[0].values() for a in loop):
        raise ValueError("missing image load inside loop")
    if name == "image_target_join":
        check_target_join(instructions, graph, target_sections)
    if name == "image_spill":
        if len(references) < 2 or not any(len(edges) == 2 for edges in graph.values()):
            raise ValueError("missing branch-selected data addresses")
        base = "rbp" if config == "debug" else "rsp"
        spilled = set()
        for address, edges in graph.items():
            line = instructions[address]
            if line in references and line.startswith("lea ") and len(edges) == 1:
                register = line.split()[1].split(",")[0]
                store = instructions[edges[0]]
                if store.endswith("," + register):
                    spilled.update(frame_slots([store], "mov", "QWORD", base, store=True))
        if not spilled.intersection(frame_slots(body, "mov", "QWORD", base)):
            raise ValueError("missing stack spill and reload of the table base")


def written_operand(line):
    # reachable_leaf checks the opcode set. These instructions only read their explicit operands.
    opcode, _, operands = line.partition(" #")[0].partition(" ")
    if (opcode.startswith("j") or opcode in {"cmp", "test", "nop", "push", "ret", "cwde", "cdqe"} or
            (opcode == "imul" and "," not in operands)):
        return ""
    return operands.partition(",")[0]


def check_static_lookup(instructions, graph, config):
    loops, predecessors = natural_loops(graph)
    entry = next(iter(graph))
    for loop in loops.values():
        if not any(instructions[a].startswith("mov DWORD PTR [rip") and
                   instructions[a].endswith("<_ZZ13global_staticE5total>") for a in loop):
            continue
        if config == "debug":
            # The unoptimized loop reloads the weights base immediately before using it.
            for address in loop:
                if instructions[address] == "mov edx,DWORD PTR [rdx+rax*1]" and len(predecessors[address]) == 1:
                    source, = predecessors[address]
                    if (source in loop and instructions[source].startswith("lea rax,[rip") and
                            instructions[source].endswith("<_ZL7weights>")):
                        return
        else:
            # Release hoists the LEA to the entry and keeps R8 live across every iteration.
            if (instructions[entry].startswith("lea r8,[rip") and instructions[entry].endswith("<_ZL7weights>") and
                    not any(written_operand(instructions[a]) in {"r8", "r8d", "r8w", "r8b"} for a in graph if a != entry) and
                    any(instructions[a] == "add eax,DWORD PTR [r8+rdx*4]" for a in loop)):
                return
    raise ValueError("missing loop lookup through the weights base and static local update")


def check_pointer_spill(body):
    # The pinned leaves are straight-line. Between the spill and the final read the
    # only stores are through the reloaded pointer and directly to the same counter.
    if any(line.startswith("j") for line in body):
        raise ValueError("expected a straight-line pointer spill and reload")
    load = next((i for i, line in enumerate(body)
                 if line.startswith("mov rax,QWORD PTR [rip") and line.endswith("<_ZL7current>")), None)
    spill = (re.fullmatch(r"mov QWORD PTR (\[(r[bs]p)[+-]0x[0-9a-f]+\]),rax", body[load+1])
             if load is not None and load+1 < len(body) else None)
    if not spill:
        raise ValueError("missing spill of the relocated pointer")
    reload = "mov rax,QWORD PTR " + spill[1]
    uses = [i+1 for i in range(load+2, len(body)-1) if body[i] == reload]
    if (len(uses) != 3 or not re.fullmatch(r"mov \w+,QWORD PTR \[rax\]", body[uses[0]]) or
            not re.fullmatch(r"mov QWORD PTR \[rax\],\w+", body[uses[1]]) or
            body[uses[2]] != "mov rax,QWORD PTR [rax]"):
        raise ValueError("missing ordered stack-reloaded pointer read or write")

    counter_writes = [i for i in range(uses[1]+1, uses[2])
                      if body[i].startswith("mov QWORD PTR [rip") and body[i].endswith("<_ZL7counter>")]
    if len(counter_writes) != 1:
        raise ValueError("missing direct counter update before the final pointer read")
    frame = {"rsp", "esp", "sp", "spl"} if spill[2] == "rsp" else {"rbp", "ebp", "bp", "bpl"}
    for i in range(load+2, uses[2]):
        if i in (uses[1], counter_writes[0]):
            continue
        dest = written_operand(body[i])
        if ("[" in dest or dest in frame or body[i].startswith("push ") or
                (spill[2] == "rsp" and body[i].startswith("pop "))):
            raise ValueError("pointer spill or its frame may be overwritten before reload")


def check_global_leaf(path, instructions, sections, pe_report, config):
    name = path.stem
    graph = reachable_leaf(instructions)
    body = [instructions[a] for a in sorted(graph)]
    references = {}
    for line in body:
        if "[rip" not in line:
            continue
        match = re.search(r"#\s*([0-9a-f]+)\s+<([^>]+)>", line)
        if not match:
            raise ValueError(f"missing linked target for {line}")
        address = int(match[1], 16)
        row = next((r for r in sections if r[0] <= address < r[0] + r[1]), None)
        if row is None or "ALLOC" not in row[3] or "CODE" in row[3]:
            raise ValueError(f"missing mapped data section for {line}")
        references[match[2]] = (address, row)

    for symbol in GLOBAL_SYMBOLS[name]:
        if symbol not in references:
            raise ValueError(f"missing reachable reference to {symbol}")
        flags = references[symbol][1][3]
        if ("READONLY" in flags) != (symbol == "_ZL7weights") or ("CONTENTS" in flags) == (symbol == "cold"):
            raise ValueError(f"unexpected section permissions or initialization for {symbol}")

    memory_write = r"mov DWORD PTR \[rip[^]]*\],\w+"
    if name == "global_counters":
        if not any(len(edges) == 2 for edges in graph.values()) or any(
                not any(re.match(memory_write, line) and line.endswith(f"<{symbol}>") for line in body)
                for symbol in ("warm", "cold")):
            raise ValueError("missing branch or counter writes")
    elif name == "global_static":
        check_static_lookup(instructions, graph, config)
    elif name == "global_array":
        if (not any(re.fullmatch(r"mov BYTE PTR \[r\w+\],\w+", line) for line in body)
                or not any(re.fullmatch(r"mov \w+,DWORD PTR \[r\w+\+r\w+\*[14]\]", line) for line in body)):
            raise ValueError("missing narrow array store or indexed wide read")
    elif name in ("global_pointer", "global_retarget"):
        pointer, initial = (("_ZL7current", "_ZL7counter") if name == "global_pointer" else (".ptrslot", ".initial"))
        slot, (start, size, offset, _) = references[pointer]
        base = re.search(r"^ImageBase\s+([0-9a-f]+)$", pe_report, re.MULTILINE)
        dir64 = [int(rva, 16) for rva in re.findall(r"\[([0-9a-f]+)\] DIR64\b", pe_report)]
        if not base or dir64.count(slot - int(base[1], 16)) != 1:
            raise ValueError("expected one DIR64 on the loaded pointer field")
        if (slot + 8 > start + size or struct.unpack_from("<Q", path.read_bytes(), offset + slot - start)[0]
                != references[initial][0]):
            raise ValueError("pointer initializer must point to the initial counter")
        if name == "global_pointer":
            check_pointer_spill(body)
        else:
            if references[".other"][1][0] == references[initial][1][0]:
                raise ValueError("retargeting must cross writable sections")
            reload, switch = follow_assembly_path(instructions, graph, min(graph), "test rcx,rcx", "je")
            store, reset = follow_assembly_path(instructions, graph, switch, f"lea r9,[{references['.other'][0]:x}]",
                                                "cmp rcx,0x1", "je")
            if follow_assembly_path(instructions, graph, reset, f"lea r9,[{references[initial][0]:x}]") != [store]:
                raise ValueError("both retargeting paths must reach the same pointer store")
            if follow_assembly_path(instructions, graph, store, f"mov QWORD PTR [{slot:x}],r9") != [reload]:
                raise ValueError("retained and updated pointers must reach the same slot reload")
            follow_assembly_path(instructions, graph, reload, f"mov r8,QWORD PTR [{slot:x}]", "lea r9,[r8+0x2]",
                                 "add WORD PTR [r9],dx", "mov rax,QWORD PTR [r8]", "ret")


def check_padding(path):
    # BFD's -h shows virtual size even for an invalid nonzero SizeOfRawData
    # with a null file offset. Check the linked section header itself.
    data = path.read_bytes()
    pe, = struct.unpack_from("<I", data, 60)
    count, = struct.unpack_from("<H", data, pe + 6)
    optional_size, = struct.unpack_from("<H", data, pe + 20)
    table = pe + 24 + optional_size
    expected = {b".frpad": (33 * 1024 * 1024, 0, 0, 0x40000080)}
    if path.stem == "image_target_join":
        expected[b".wrpad"] = (257 * 1024 * 1024, 0, 0, 0xc0000080)
    for pos in range(table, table + 40 * count, 40):
        name = data[pos:pos+8].rstrip(b"\0")
        if name in expected:
            extent, _, raw, offset = struct.unpack_from("<4I", data, pos + 8)
            flags, = struct.unpack_from("<I", data, pos + 36)
            if (extent, raw, offset, flags) == expected[name]:
                del expected[name]
    if expected:
        raise ValueError(f"missing required virtual-only section layout for {list(expected)}")


# Numeric CALL targets must identify the linked helper entry even if the
# disassembler's printed symbol happens to look right.
CALL_GRAPHS = {
    "sequence_stack": {"sequence_stack": ["sequence_stack_reload"], "sequence_stack_reload": []},
    "call_continuations": {"call_continuations": ["read_continuation"] * 9 + ["return_continuation"],
                           "read_continuation": [], "return_continuation": []},
    "call_recursive": {"call_recursive": ["descend"], "descend": ["descend", "combine"], "combine": []},
    "call_mutual": {"call_mutual": ["even_step"], "even_step": ["odd_step"], "odd_step": ["even_step"]},
    "call_sequence": {"call_sequence": ["pair", "increment", "pair"], "pair": ["increment", "increment"],
                      "increment": []},
    "call_leaves": {"call_leaves": ["leaf_add", "leaf_add", "leaf_abs", "leaf_count", "leaf_store"],
                    "leaf_add": [], "leaf_abs": [], "leaf_count": [], "leaf_store": []},
    "call_indirect": {"call_indirect": ["indirect_preserve"] * 3 + ["indirect_leaf", "indirect_recurse"],
                      "indirect_preserve": [], "indirect_leaf": [], "indirect_recurse": ["indirect_recurse"]},
    "call_flags": {"call_flags": ["add_carry", "inspect_return", "compare_caller", "test_caller"],
                   "add_carry": [], "inspect_return": [], "compare_caller": ["shared_flags"],
                   "test_caller": ["shared_flags"], "shared_flags": []},
}


def check_call_group(name, listing, pe_report, config):
    expected = CALL_GRAPHS[name]
    bodies = {symbol: leaf_instructions(listing, symbol) for symbol in expected}
    entries = {next(iter(body)): symbol for symbol, body in bodies.items()}
    ranges = [(int(start, 16), int(end, 16)) for start, end in re.findall(
        r"^ [0-9a-f]+:[ \t]+([0-9a-f]+) ([0-9a-f]+) [0-9a-f]+$", pe_report, re.MULTILINE)]
    for symbol, body in bodies.items():
        start = next(iter(body))
        graph = reachable_leaf(body, call_entries=entries, register_calls=name == "call_indirect")
        containing = [(a, b) for a, b in ranges if a <= start < b]
        if (name == "call_leaves" and symbol != name) or symbol == "indirect_leaf":
            # Objdump addresses include each linked instruction's exact start. RET is one byte.
            after = dict(zip(body, list(body)[1:]))
            for address in graph:
                end = address + 1 if body[address] == "ret" else after[address]
                if any(a < end and address < b for a, b in ranges):
                    raise ValueError(f"{symbol} overlaps a linked unwind range")
            if symbol == "leaf_abs" and sum(body[a] == "ret" for a in graph) != 2:
                raise ValueError("leaf_abs needs two reachable returns")
            if symbol == "leaf_count" and not natural_loops(graph)[0]:
                raise ValueError("leaf_count needs a reachable loop")
            if symbol == "leaf_store" and "add QWORD PTR [rcx],0x7" not in (body[a] for a in graph):
                raise ValueError("leaf_store must update the caller's memory")
        else:
            if len(containing) != 1 or containing[0][0] != start:
                raise ValueError(f"{symbol} needs a unique linked unwind entry")
            if max(graph) >= containing[0][1]:
                raise ValueError(f"{symbol} has reachable code outside its unwind range")
        following = dict(zip(body, list(body)[1:]))
        registers = register_call_targets(graph, lambda a: (body[a], following.get(a)))
        if any(addr not in entries for addr in registers.values()):
            raise ValueError("register call misses the linked function entry")
        calls = {a: entries[registers[a] if a in registers else direct_target(body[a][5:])]
                 for a in graph if body[a].startswith("call ")}
        if name == "call_indirect":
            indirect = [calls[a] for a in sorted(registers)]
            required = {"call_indirect": ["indirect_preserve"] * 2 + ["indirect_leaf", "indirect_recurse"],
                        "indirect_recurse": ["indirect_recurse"]}
            if indirect != required.get(symbol, []):
                raise ValueError(f"{symbol} lost a required register call")
        if sorted(calls.values()) != sorted(expected[symbol]):
            raise ValueError(f"{symbol} expected calls to {expected[symbol]}, found {list(calls.values())}")
        live = [body[a] for a in sorted(graph)]
        if name == "call_continuations" and any("[rip" in text for text in live):
            raise ValueError("continuation bytes must be selected without a RIP-relative address")
        if symbol == "call_continuations":
            # R9D's MOV imm32 has a two-byte opcode followed by the site-specific bytes.
            after = dict(zip(body, list(body)[1:]))
            markers = {body[after[a]] for a, target in calls.items() if target == "read_continuation"}
            if markers != {f"mov r9d,{0x1200 + i:#x}" for i in range(9)}:
                raise ValueError("all nine continuation immediates must be distinguishable")
        if symbol == "read_continuation" and (live[0] != "mov r8,QWORD PTR [rsp]" or
                not {"movzx eax,BYTE PTR [r8+0x2]", "movzx eax,WORD PTR [r8+0x2]"} <= set(live)):
            raise ValueError("helper must dereference its saved return VA at both widths")
        if symbol == "return_continuation" and live != ["mov rax,QWORD PTR [rsp]", "ret"]:
            raise ValueError("helper must return its saved continuation VA in RAX")
        if symbol == "call_sequence":
            loops, _ = natural_loops(graph)
            if not any(target == "increment" and any(a in loop for loop in loops.values())
                       for a, target in calls.items()):
                raise ValueError("increment must be called from inside a reachable loop")
        if symbol == "add_carry" and live != ["push rbx", "mov rbx,rdx", "mov rax,rcx", "adc rax,rbx",
                                              "pop rbx", "ret"]:
            raise ValueError("helper must consume carry and save and restore its incoming RBX")
        if symbol == "sequence_stack_reload" and live != ["mov rax,rcx", "ret"]:
            raise ValueError("sequence stack helper must preserve flags and return the reloaded value")
        if symbol == "inspect_return":
            parent = bodies["call_flags"]
            site, = (a for a, text in parent.items() if text.startswith("call ")
                     and int(text.split()[1], 16) == start)
            resume = min(a for a in parent if a > site)
            if (len(live) != 5 or live[0] != "mov rax,QWORD PTR [rsp]"
                    or not re.fullmatch(rf"lea rdx,\[rip[^]]*\] # {resume:x}(?: <[^>]+>)?", live[1])
                    or live[2:] != ["sub rax,rdx", "add rax,rcx", "ret"]):
                raise ValueError("nested return slot must be compared with the caller's actual continuation")
        if symbol == "combine":
            base, slots = ("rbp", {0x30, 0x38}) if config == "debug" else ("rsp", {0x28, 0x30})
            if not slots <= frame_slots(live, "mov", "DWORD", base):
                raise ValueError("combine must read the fifth and sixth incoming arguments")
        if symbol == "descend" and not {0x20, 0x28} <= frame_slots(live, "mov", "DWORD", "rsp", store=True):
            raise ValueError("descend must write both outgoing stack arguments")


def check_sequence_leaf(name, instructions):
    addresses, texts = list(instructions), list(instructions.values())
    entry = (["sub rsp,0x38"] if name == "sequence_stack" else []) + ["mov r11,rdx", "mov rdx,0x0"]
    if texts[:len(entry)] != entry or texts.count("cmp r11,0x0") != 1:
        raise ValueError("sequence selector initialization or observation boundary changed")
    selection = texts.index("cmp r11,0x0")
    if any(re.search(r"\br11(?:b|w|d)?\b", text) for text in texts[len(entry):selection]):
        raise ValueError("sequence state depends on its projection selector")

    core = SEQUENCE_WITNESSES[name]
    starts = [index for index, text in enumerate(texts[:selection]) if text == core[0]]
    if len(starts) != 1 or starts[0] + len(core) != selection:
        raise ValueError("sequence dependency boundary or capture was changed")
    boundary = starts[0]
    for actual, expected in zip(texts[boundary:selection], core):
        if actual != expected and not (expected.endswith(" ") and actual.startswith(expected)):
            raise ValueError(f"sequence dependency instruction changed: expected {expected!r}, got {actual!r}")

    # Branches must select their own predecessor value and converge at the
    # declared consumer, independently of objdump's non-authoritative comments.
    edges = {"sequence_flag_preserve": ((7, 10), (9, len(core))),
             "sequence_join": ((3, 7), (6, 8))}.get(name, ())
    for source, target in edges:
        if direct_target(texts[boundary + source].split(" ", 1)[1]) != addresses[boundary + target]:
            raise ValueError("sequence branch selects the wrong predecessor or consumer")

    first, second, third, fourth = SEQUENCE_PROJECTIONS[name]
    tail = ["cmp r11,0x0", "je ", "cmp r11,0x1", "je ", "cmp r11,0x2", "je ",
            f"mov rax,{fourth}", "jmp ", f"mov rax,{first}", "jmp ", f"mov rax,{second}",
            "jmp ", f"mov rax,{third}", "ret"]
    if len(texts) < selection + len(tail):
        raise ValueError("sequence has an incomplete full-width projection")
    for actual, expected in zip(texts[selection:selection + len(tail)], tail):
        if actual != expected and not (expected.endswith(" ") and actual.startswith(expected)):
            raise ValueError("sequence full-width projection was changed")
    for source, target in ((1, 8), (3, 10), (5, 12), (7, 13), (9, 13), (11, 13)):
        if direct_target(texts[selection + source].split(" ", 1)[1]) != addresses[selection + target]:
            raise ValueError("sequence selects the wrong full-width projection")

    following = dict(zip(addresses, addresses[1:]))
    graph = reachable_instructions(addresses[0], lambda a: (instructions[a], following.get(a)),
                                   instructions.__contains__, lambda _: name == "sequence_stack",
                                   FALLTHROUGH | {"adc", "sbb", "lahf", "cmovb", "cmove", "setp", "sete", "sets"})
    if not set(addresses[boundary:selection + len(tail)]) <= set(graph):
        raise ValueError("sequence dependency or projection is unreachable")
    pending, visited = [addresses[0]], set()
    protected = set(addresses[boundary + 1:selection + len(tail)])
    while pending:
        address = pending.pop()
        if address == addresses[boundary] or address in visited:
            continue
        visited.add(address)
        if address in protected or instructions[address] == "ret":
            raise ValueError("sequence path bypasses the declared dependency boundary")
        pending.extend(graph[address])


def check_leaf(path, config="debug", pe_report=""):
    if path.stem in SEQUENCE_WITNESSES:
        listing = subprocess.check_output(["x86_64-w64-mingw32-objdump", "-d", "--no-show-raw-insn",
                                           "-Mintel", path], text=True)
        try:
            check_sequence_leaf(path.stem, leaf_instructions(listing, path.stem))
            if path.stem == "sequence_stack":
                check_call_group(path.stem, listing, pe_report, config)
        except ValueError as error:
            raise ValueError(f"{path}: {path.stem} instruction contract: {error}") from error
        return
    if path.stem in CALL_GRAPHS:
        listing = subprocess.check_output(["x86_64-w64-mingw32-objdump", "-d", "--no-show-raw-insn",
                                           "-Mintel", path], text=True)
        try:
            check_call_group(path.stem, listing, pe_report, config)
        except ValueError as error:
            raise ValueError(f"{path}: {path.stem} instruction contract: {error}") from error
        return
    witnesses = INTEGER_WITNESSES.get(path.stem)
    if (witnesses is None and path.stem not in ("cfg_nested_exits", "cfg_switch", "cfg_jump_table")
            and path.stem not in FRAME_LOCALS and path.stem not in IMAGE_LEAVES and path.stem not in GLOBAL_SYMBOLS):
        return
    output = subprocess.check_output(["x86_64-w64-mingw32-objdump", "-d", "--no-show-raw-insn",
                                      "-Mintel", "--disassemble=" + path.stem, path], text=True)
    try:
        instructions = leaf_instructions(output, path.stem)
        if path.stem in IMAGE_LEAVES or path.stem in GLOBAL_SYMBOLS:
            sections = subprocess.check_output(["x86_64-w64-mingw32-objdump", "-h", path], text=True)
            if path.stem in IMAGE_LEAVES:
                check_image_leaf(path.stem, instructions, sections, config)
            else:
                check_global_leaf(path, instructions, section_rows(sections), pe_report, config)
        if path.stem in ("branch_locals", "count_locals", "image_target_join"):
            check_padding(path)
        if path.stem in FRAME_LOCALS:
            check_frame(path.stem, instructions, config)
        if path.stem in ("cfg_switch", "cfg_jump_table"):
            # These are the first reachable instructions, starting at the exported entry.
            body = list(instructions.values())
            if path.stem == "cfg_jump_table":
                if body[0] != "mov rax,rdx":
                    raise ValueError("missing jump table accumulator")
                body = body[1:]
            target, limit = ("rax", 6) if path.stem == "cfg_switch" else ("r9", 4)
            if (len(body) < 6 or body[0] != f"cmp rcx,0x{limit:x}"
                    or not body[1].startswith("ja ") or direct_target(body[1][3:]) not in instructions
                    or not body[2].startswith("lea r8,[rip")
                    or body[3:6] != [f"movsxd {target},DWORD PTR [r8+rcx*4]",
                                     f"add {target},r8", f"jmp {target}"]):
                raise ValueError("expected an in-function unsigned guard and signed relative jump table")
        if path.stem == "cfg_nested_exits":
            check_nested_exits(instructions)
        if witnesses is not None:
            texts = list(instructions.values())
            body = iter(texts[:texts.index("ret")])
            for witness in witnesses:
                if not any(inst.startswith(witness) for inst in body):
                    raise ValueError(f"missing {witness!r}")
            if path.stem.startswith("observe_"):
                boundary = texts.index("cmp r9,r10")
                if (texts[:2] != ["mov r11,rdx", "mov rdx,0x0"] or texts.count("cmp r9,r10") != 1
                        or texts[boundary:boundary + len(witnesses) - 2] != list(witnesses[2:])):
                    raise ValueError("architectural observation boundary or capture was changed")
                for projection in ("mov rax,r10", "mov rax,r9", "mov rax,rdx", "mov rax,r8"):
                    if texts.count(projection) != 1:
                        raise ValueError(f"missing unique full-width projection {projection!r}")
    except ValueError as error:
        raise ValueError(f"{path}: {path.stem} instruction contract: {error}\n{output}") from error


def publish(staged, target):
    # Both renames are on the export filesystem. Serialize writers and recover a
    # previous export if an interrupted invocation stopped between the renames.
    parent = os.open(target.parent, os.O_RDONLY)
    try:
        fcntl.flock(parent, fcntl.LOCK_EX)
        previous = target.with_name("." + target.name + ".previous")
        if previous.exists():
            if target.exists():
                shutil.rmtree(previous)
            else:
                previous.rename(target)
        if target.exists():
            target.rename(previous)
        try:
            staged.rename(target)
        except OSError:
            if previous.exists():
                previous.rename(target)
            raise
        if previous.exists():
            shutil.rmtree(previous)
    finally:
        os.close(parent)


def build(config, cases, output):
    expected = {case["binary"]: case["id"] for case in cases}
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory(dir=output) as staging:
        first = compile_suite(Path(tmp) / "first", config)
        second = compile_suite(Path(tmp) / "second", config)
        for directory in (first, second):
            names = {p.name for p in directory.iterdir()}
            if names != expected.keys():
                raise ValueError(f"{directory}: missing {sorted(expected.keys() - names)}, "
                                 f"unexpected {sorted(names - expected.keys())}")

        staged = Path(staging) / config
        staged.mkdir()
        checksums = []
        for binary, fixture_id in sorted(expected.items()):
            path = first / binary
            data = path.read_bytes()
            if data != (second / binary).read_bytes():
                other = hashlib.sha256((second / binary).read_bytes()).hexdigest()
                raise ValueError(f"{config}/{binary}: clean builds differ: {hashlib.sha256(data).hexdigest()} vs {other}")
            pe_report = inspect_pe(path, fixture_id)
            check_leaf(path, config, pe_report)
            checksums.append(f"{hashlib.sha256(data).hexdigest()}  {binary}\n")
            shutil.copy2(path, staged / binary)
        (staged / "SHA256SUMS").write_text("".join(checksums), encoding="ascii")
        provenance = dict(schema_version=1, build_config=config, toolchain_image_id=os.environ["FORGE_TOOLCHAIN_ID"],
                          reproducible=True, checksums_sha256=hashlib.sha256((staged / "SHA256SUMS").read_bytes()).hexdigest())
        (staged / "build.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="ascii")
        publish(staged, output / config)
        print(f"{config}: inspected {len(cases)} byte-reproducible PE executables.", flush=True)


if __name__ == "__main__":
    try:
        cases = load_cases()
        for config in sys.argv[1:]:
            build(config, cases, Path("/output"))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
