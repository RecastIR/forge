"""Change one decoded fact at a time in memory. The archive stays untouched."""

from arrivals import arrivals, color, dispatch, loop_graph, scalars, warnings
from sentinel import reads, writes
from startup import before_copy, constructors, copy, fp, require, startup
from options import reject


def operands(rows, check, *edits):
    for pc, old, new in edits:
        text = rows[pc]["assembly"]
        require(old in text and old != new, (hex(pc), old))
        changed = dict(rows[pc], assembly=text.replace(old, new, 1))
        reject(check, {**rows, pc: changed})
    return len(edits)


def main():
    rows, ends, imports = fp.inventory()
    graph = startup(rows, ends, imports)
    before_copy(rows, ends)
    copy(rows, graph)
    constructors(rows)
    arrivals(rows, ends, imports)
    reads(rows, ends)
    writes(rows, ends)
    edges, _, _ = loop_graph(rows, ends)

    cases = operands(rows, lambda r: startup(r, ends, imports),
                     (0x14db, "0x0", "0x1"), (0x11ed, "rbx", "rdi"),
                     (0x120e, "je ", "jne "), (0x148e, "0x1", "0x2"), (0x1223, "je ", "jne "),
                     (0x1085, "rax", "rdx"), (0x1142, "rdx", "rcx"), (0x1149, "rcx", "rdx"),
                     (0x115f, "r9d", "r8d"), (0x1169, "0x20", "0x28"))
    cases += operands(rows, lambda r: before_copy(r, ends),
                      (0x1243, "0x2", "0x1"), (0xc581, "je ", "jne "),
                      (0xc91d, "0xf", "0x7"), (0xd4bb, "rcx", "rdx"))
    cases += operands(rows, lambda r: copy(r, graph),
                      (0x1314, "0x1", "0x0"), (0x131b, "0x3", "0x2"),
                      (0x1327, "rdi", "rsi"), (0x1333, "jle ", "jl "),
                      (0x1349, "0x1", "0x0"), (0x1358, "rbp", "rdi"),
                      (0x1364, "0x8", "0x4"), (0x1370, "jne ", "je "),
                      (0x1375, "qword", "dword"), (0x137c, "rbp", "rdi"),
                      (0x1396, "ecx", "eax"), (0x139f, "rax", "r8"), (0x13a2, "rdx", "rcx"))
    cases += operands(rows, constructors, (0xc4e8, "je ", "jne "),
                      (0xc4f0, "0x1", "0x0"), (0xc4a0, "rbx", "rsi"))
    cases += operands(rows, lambda r: dispatch(r, edges),
                      (0x3b89, "0x20", "0x24"), (0x3b8c, "0x28", "0x20"),
                      (0x428a, "0x28", "0x20"), (0x428e, "0x20", "0x24"),
                      (0x4291, "0x2c", "0x30"), (0x4295, "0x20", "0x28"),
                      (0x42a1, "eax", "edx"))
    cases += operands(rows, scalars, (0x3c34, "0x8", "0x10"), (0x3c70, "jg ", "jge "),
                      (0x3e79, "jne ", "je "), (0x4371, "0x10", "0x8"))
    cases += operands(rows, lambda r: warnings(r, ends, edges),
                      (0xd816, "0x3a", "0x73"), (0xde8a, "0x3f", "0x0"),
                      (0xdd7b, "ebx", "edi"), (0xd7a5, "rsp", "eax"))
    cases += operands(rows, lambda r: color(r, ends),
                      (0x16d2, "0x28", "0x20"), (0x173b, "0x2", "0x3"),
                      (0x1745, "0x3", "0x4"), (0x17e4, "0x3", "0x4"),
                      (0x155c, "rcx", "rdx"), (0x120a1, "0x1040", "0x40"))
    cases += operands(rows, lambda r: reads(r, ends),
                      (0xdb71, "rbp", "rbx"), (0xdf5c, "rbp", "rbx"),
                      (0xd64d, "0x90", "0x98"), (0xd8f8, "0x38", "0x3c"),
                      (0xd90a, "8*rdx", "4*rdx"), (0xd923, "jne ", "je "),
                      (0xd955, "0x1", "0x2"), (0xd5cd, "rax]", "rcx]"))
    cases += operands(rows, lambda r: writes(r, ends),
                      (0xd540, "r10", "r9"), (0xd563, "r11", "r10"),
                      (0xd566, "r9", "r8"), (0xdd76, "0xffffffff", "0x0"))

    def redirect(pc, target):
        return {**rows, pc: dict(rows[pc], ordered_targets=target)}

    reject(constructors, redirect(0xc4a0, "0x1510"))
    reject(startup, redirect(0x3b90, "0x137c"), ends, imports)
    reject(loop_graph, redirect(0x124c, "0x4283"), ends)
    reject(copy, rows, {**graph, 0x1296: (0x1340,)})
    reject(before_copy, rows, {**ends, 0xd490: 0xd4c2})
    for pc, i, j in ((0x3beb, ord("o"), ord("r")), (0x3d3a, 0, 4)):
        entries = list(edges[pc])
        entries[i], entries[j] = entries[j], entries[i]
        require(entries[i] != entries[j], "unchanged switch")
        reject(dispatch, rows, {**edges, pc: tuple(entries)})
    print(cases, "rejected operand edits, seven rejected origin, range or edge changes")


if __name__ == "__main__":
    main()
