"""Check which vector the parser reads and how a completed swap preserves its slots."""

from itertools import combinations
from math import gcd

from startup import fp, incoming, must, parents, pin, require, sequence
from handoff import INTERNAL, PARSER, PERMUTE, argv


def reads(rows, ends):
    offsets, graph = fp.body(PARSER, ends[PARSER], rows)
    internal, _ = fp.body(INTERNAL, ends[INTERNAL], rows)
    for pc in (0xdb6b, 0xdf56):
        pin(rows, pc, "mov r8, r14", "mov rdx, r13", "mov rcx, rbp",
            "mov r9, qword ptr [rsp + 0xb0]", "call 0xd630")
    require(internal[0xdb7c] == internal[0xdf67] == -136, "parser frame")
    sequence(rows, 0xd640, "mov eax, dword ptr @1c0ec", "mov rdi, qword ptr @1c0e0",
             "mov qword ptr [rsp + 0x90], rcx", "mov rcx, rdi", "mov r12, r8",
             "mov qword ptr [rsp + 0x98], rdx", "mov edx, 0x3d",
             "mov dword ptr [rsp + 0x3c], eax", "add eax, 0x1",
             "mov qword ptr [rsp + 0xa8], r9", "mov dword ptr [rsp + 0x38], eax",
             "mov dword ptr @1c0ec, eax", "call 0x1b0c0")
    sequence(rows, 0xd8ef, "cmp ebp, 0x1", "jne 0xd838", "movsxd rdx, dword ptr [rsp + 0x38]",
             "mov rax, qword ptr [rsp + 0x90]", "mov r14d, dword ptr [rsp + 0x3c]",
             "mov rdx, qword ptr [rax + 8*rdx]", "add r14d, 0x2", "mov dword ptr @1c0ec, r14d",
             "mov qword ptr @27f30, rdx", "test rdx, rdx", "jne 0xd838")
    must(PARSER, graph, 0xd90a, 0xd640, 0xd64d, 0xd668, 0xd677, 0xd67b, 0xd681,
         0xd8ef, 0xd8f8, 0xd8fd, 0xd905)
    before = fp.walk([0xd90a], parents(graph))
    calls = {p for p in before if rows[p]["opcode"].startswith("CALL")}
    require(calls == {0xd681, 0xd703, 0xd70f, 0xd878}, "unexpected call before argument read")
    stack = []
    for pc in before:
        if pc in calls:
            stack.append((pc, 8, offsets[pc] - 8))
        elif "W" in rows[pc]["mc_effects"][:2]:
            kind, width, where = fp.write(pc, rows[pc], offsets[pc])
            require(kind != "indirect", "indirect write before argument read")
            if kind != "image":
                stack.append((pc, width, where))
    for load, delta, width, slot, store in ((0xd8fd, 144, 8, 8, 0xd64d),
                                           (0xd905, 60, 4, -76, 0xd668),
                                           (0xd8f8, 56, 4, -80, 0xd677)):
        hits = [(pc, w, loc) for pc, w, loc in stack if loc < slot + width and slot < loc + w]
        require(offsets[load] + delta == slot and hits == [(store, width, slot)], hex(load))
    must(0xd929, graph, 0xd7a5, 0xd96b, 0xd96f)
    require(not fp.walk([0xd929], graph).intersection({0xd838, 0xd84b, 0xd85e}), "null success")
    sequence(rows, 0xd94a, "call 0xd5a0", "mov eax, dword ptr @1c0ec", "sub eax, 0x1",
             "mov dword ptr [rsp + 0x38], eax")
    sequence(rows, 0xd96b, "mov eax, dword ptr [rsp + 0x38]", "mov dword ptr @1c0ec, eax",
             "mov rax, qword ptr [rsp + 0x98]", "cmp byte ptr [rax], 0x3a",
             "jne 0xd7a0", "jmp 0xd816")
    sequence(rows, 0x1a950, "mov rax, qword ptr @21200", "mov rax, qword ptr [rax]", "ret")
    pin(rows, 0xd5c3, "call 0x1a950", "mov ecx, 0x2", "mov rax, qword ptr [rax]",
        "mov rdi, qword ptr [rax]", "call 0x1aa50")
    return len(before)


def writes(rows, ends):
    _, graph = fp.body(PERMUTE, ends[PERMUTE], rows)
    require(incoming(rows, PERMUTE, ends[PERMUTE], graph) ==
            {(p, PERMUTE) for p in argv.CALLS}, "other permutation origin")
    pin(rows, 0xd51d, "lea r9, [rdi + 8*rdx]", "test eax, eax", "jle 0xd580",
        "mov edx, ebx", "nop word ptr [rax + rax]", "mov r11, qword ptr [r9]",
        "xor ecx, ecx", "jmp 0xd543")
    pin(rows, 0xd540, "mov r11, r10", "mov r8d, edx", "lea r10d, [rdx + rsi]",
        "sub r8d, ebp", "cmp edx, ebx", "mov edx, r8d", "cmovl edx, r10d",
        "add ecx, 0x1", "movsxd r8, edx", "lea r8, [rdi + 8*r8]",
        "mov r10, qword ptr [r8]", "mov qword ptr [r8], r11", "mov qword ptr [r9], r10",
        "cmp eax, ecx", "jne 0xd540", "add r12d, 0x1", "add r9, 0x8",
        "cmp r12d, r13d", "je 0xd580", "mov edx, r12d", "jmp 0xd530")
    pred = parents(graph)
    require(pred[0xd530] == {0xd527, 0xd57d} and pred[0xd543] == {0xd535, 0xd540}
            and pred[0xd566] == {0xd563} and graph[0xd563] == (0xd566,), "split exchange")
    sequence(rows, 0xddba, "mov dword ptr @1c0ec, ebx", "jmp 0xdd62")
    sequence(rows, 0xde37, "mov ecx, dword ptr [rsp + 0x3c]", "sub esi, ecx", "sub ebx, esi",
             "mov dword ptr @1c0ec, ebx", "jmp 0xdd62")
    sequence(rows, 0xdd62, "mov dword ptr @1c0d4, 0xffffffff", "mov dword ptr @1c0d8, 0xffffffff",
             "mov ebx, 0xffffffff", "mov eax, ebx")


def exchange(n, a, b, c):
    # Positive synthetic identities for whole string allocations. Zero is the sentinel.
    initial = list(range(1, n + 1)) + [0]
    slots = initial.copy()
    left, right = b - a, c - b
    cycles = gcd(left, right)
    same = 0
    for anchor in range(b, b + cycles):
        k = anchor
        carry = slots[anchor]
        for _ in range((c - a) // cycles):
            require(carry == slots[anchor], "lost carry")
            k += right if k < b else -left
            require(a <= k < c, "slot outside rotation")
            old = slots[k]
            slots[k] = carry
            same += k == anchor
            require(slots[k] == slots[anchor] and (old == carry) == (k == anchor), "first store")
            slots[anchor] = old
            carry = old
        require(k == anchor, "incomplete cycle")
    require(slots == initial[:a] + initial[b:c] + initial[a:b] + initial[c:], "wrong permutation")
    return same


def main():
    rows, ends, _ = fp.inventory()
    prefix = reads(rows, ends)
    writes(rows, ends)
    cases = steps = same = 0
    for n in range(3, 33):
        for a, b, c in combinations(range(1, n + 1), 3):
            same += exchange(n, a, b, c)
            steps += c - a
            cases += 1
    for n in (16373, 16383):
        for middle in (2, (n+1)//2, n-1):
            exchange(n, 1, middle, n)
    print(prefix, "positions before or at d90a,", cases, "small rotations,",
          steps, "exchanges,", same, "same-slot pairs and six large rotations")


if __name__ == "__main__":
    main()
