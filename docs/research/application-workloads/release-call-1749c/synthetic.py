"""Isolate operand shape, import ownership and prefix proof on throwaway PEs."""

import os
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tests" / "integration"))
import test_local_call as fixture
from pe_layout import Layout

BASES = (0x140000000, 0x143210000)
MISSING = "no complete validated IAT slot"
# Both instruction sequences occupy nine bytes. Preserve continuation and target.
MEMORY = [("movq cell(%rip), %rax", "nop\nnop\nnop"), ("callq *%rax", "callq *cell(%rip)")]
STRIDE = [("addq %rbx, %rax", "movl %ebx, %ecx\nleaq (%rcx,%rcx,2), %rdx\n"
                             "shlq $4, %rdx\naddq %rdx, %rax")]
SECOND = """
.text
.globl alternate
.seh_proc alternate
alternate:
    .seh_endprologue
    movl $42, %eax
    retq
.seh_endproc
"""
REPLACE = "leaq alternate(%rip), %r10\nmovq %r10, cell(%rip)"


def inspect(case, data, slot, owned=False, error=None):
    names, rows = case.probe(data, reason=MISSING)
    pc = names["invoke"]
    case.assertIn(f"failure {pc} {slot}", rows)
    case.assertFalse(any(r.startswith(f"import {pc} ") for r in rows))
    for base in BASES:
        result = subprocess.run(
            [fixture.CONTRACT.with_name("observe"), case.folder / "input.exe", hex(base)],
            cwd=case.folder, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        if error:
            case.assertEqual(result.returncode, 1)
            case.assertIn(error, result.stderr)
            case.assertNotIn("candidate ", result.stdout)
            continue

        case.assertEqual(result.returncode, 0, result.stderr)
        case.assertEqual(result.stderr, "")
        lines = result.stdout.splitlines()
        report = 2 if owned else 4
        case.assertTrue(lines[report].startswith("partition "))
        case.assertTrue(lines[report+1].startswith(f"pred {pc:#x} "))
        case.assertIn(f"pred {names['entry']:#x}", lines[report+1:])
        case.assertTrue(lines[0].endswith(f"call {pc:#x} next {names['resume']:#x} base {base:#x}"))
        case.assertEqual(lines[1], f"slot {slot:#x} complete 0 overlap {int(owned)}")
        if not owned:
            target = names["accessor"]
            case.assertTrue(lines[2].endswith(
                f"initial {BASES[0] + target:#x} selected {base + target:#x}"))
            case.assertTrue(lines[3].startswith(f"candidate {target:#x} end "))
    return names


def pair(case):
    register = case.image(edits=STRIDE)
    names, rows = case.recovered(register)
    case.assertEqual(case.import_thunk(register, rows, "__iob_func"), names["nested"])
    cell, start, end = (names[key] for key in ("cell", "load_cell", "resume"))
    memory = case.image(edits=STRIDE + MEMORY)
    labels = inspect(case, memory, cell)
    case.assertEqual({**names, "invoke": start + 3}, labels)
    case.assertEqual((names["invoke"], end), (start + 7, start + 9))

    layout = Layout(memory)
    case.assertEqual(Layout(register).sections, layout.sections)
    case.assertEqual(layout.imported_slots(), Layout(register).imported_slots())
    case.assertEqual(list(layout.dir64_fields()), [cell])
    case.assertEqual(layout.dir64_fields(), Layout(register).dir64_fields())
    at = layout.file_offset(start)
    masked = memory.copy()
    masked[at:at + 9] = register[at:at + 9]
    for section in (start, cell):
        header = layout.section_header(section)
        _, _, length, offset = struct.unpack_from("<IIII", memory, header + 8)
        case.assertGreater(length, 0)
        case.assertEqual(masked[offset:offset + length], register[offset:offset + length])
    case.assertEqual(memory[at:at + 5], bytes.fromhex("909090ff15"))
    case.assertEqual(end + struct.unpack_from("<i", memory, at + 5)[0], cell)
    print(f"pair cell={cell:#x} target={names['accessor']:#x} resume={end:#x} "
          f"register={names['invoke']:#x} guest+nested-import memory={labels['invoke']:#x} "
          "missing-slot overlap=0 candidate-only both-bases")
    return memory, labels


def owners(case, data, names):
    cell, pc = names["cell"], names["invoke"]
    layout = Layout(data)
    iat = layout.imported_slots()["msvcrt.dll", "__iob_func"]

    def redirect(slot):
        image = data.copy()
        struct.pack_into("<i", image, layout.file_offset(pc) + 2, slot - names["resume"])
        return image

    _, rows = case.probe(redirect(iat))
    case.assertIn(f"import {pc} __iob_func {iat} 0", rows)
    case.assertFalse(any(r.startswith(f"body {names['accessor']} ") for r in rows))
    print(f"redirect slot={iat:#x} import=__iob_func no-wrapper")

    directory = layout.directories + 12 * 8
    for delta in (-4, 4, 8, 12):
        owned = redirect(iat + delta)
        struct.pack_into("<II", owned, directory, 0, 0)
        inspect(case, owned, iat + delta, True)
    aggregate = data.copy()
    struct.pack_into("<II", aggregate, directory, cell + 4, 8)
    inspect(case, aggregate, cell, True)
    print("descriptor-only offsets=-4,+4,+8,+12 aggregate-only=cell+4 missing-slot overlap=1")
    struct.pack_into("<II", aggregate, directory, cell, 0)
    case.probe(aggregate, "raw", "incomplete import address table directory", "INVALID_PE")
    print("incomplete directory INVALID_PE")

    unrelocated = data.copy()
    struct.pack_into("<H", unrelocated, layout.dir64_fields()[cell], 0)
    inspect(case, unrelocated, cell, error="requires an exact DIR64")
    interior = data.copy()
    struct.pack_into("<Q", interior, layout.file_offset(cell), BASES[0] + names["accessor"] + 1)
    inspect(case, interior, cell, error="expected an exact, valid, unambiguous discovered function start")
    print("unowned controls still-missing-slot probe-rejected=absent-DIR64,interior-target")


def replacement(case):
    # Change only the earlier guest body. The caller never names the cell until CALL.
    writer = f"""
.globl writer
.seh_proc writer
writer:
    .seh_endprologue
    {REPLACE}
    retq
.seh_endproc
"""
    options = dict(prior="callq writer", extra=SECOND + writer, exports=("alternate", "writer"))
    register = case.image(edits=STRIDE, **options)
    labels, _ = case.probe(register, reason="unproved returning call effects")
    memory = case.image(edits=STRIDE + MEMORY, **options)
    names = inspect(case, memory, labels["cell"])
    offset = Layout(memory).file_offset(names["writer"])
    case.assertEqual(memory[offset:offset + 3], bytes.fromhex("4c8d15"))
    case.assertEqual(memory[offset + 7:offset + 10], bytes.fromhex("4c8915"))
    case.assertEqual(memory[offset + 14], 0xc3)
    for start, destination in ((0, "alternate"), (7, "cell")):
        disp, = struct.unpack_from("<i", memory, offset + start + 3)
        case.assertEqual(names["writer"] + start + 7 + disp, names[destination])
    inert = memory.copy()
    inert[offset:offset + 14] = b"\x90" * 14
    case.assertEqual(inspect(case, inert, names["cell"]), names)

    # Check separately that B is itself a returning guest target in this layout.
    direct = case.image(edits=STRIDE + [("movq cell(%rip), %rax", "nop\nnop\nnop\nnop"),
                                       ("callq *%rax", "callq alternate")], **options)
    labels, rows = case.probe(direct)
    case.assertEqual(labels["alternate"], names["alternate"])
    case.assertNotEqual(labels["alternate"], names["accessor"])
    case.assertIn(f"body {labels['alternate']} 1", rows)
    case.assertIn(f"body {labels['writer']} 1", rows)
    print(f"earlier-guest inert-or-write initial={names['accessor']:#x} both-missing-slot "
          f"alternate={names['alternate']:#x} direct-returning register=unproved-effects")


def preservation(case):
    good = case.image(edits=STRIDE, prior="leaq number(%rip), %rcx\ncallq atoi",
                      extra='number: .asciz "0"')
    names, rows = case.recovered(good)
    case.assertLess(case.import_thunk(good, rows, "atoi"), names["load_cell"])
    print("register prefix=atoi+disjoint-store guest")
    for label, prior, reason in (
            ("other-guest", "callq alternate", "unproved returning call effects"),
            ("partial-path", "jne 1f\nmovb $1, cell+7(%rip)\n1:", "overlapping write"),
            ("unknown-alias", "movb $1, (%rdx)", "unknown store destination"),
            ("replacement", REPLACE, "overlapping write")):
        register = case.image(edits=STRIDE, prior=prior, extra=SECOND)
        case.probe(register, reason=reason)
        print(f"register prefix={label} refused={reason}")

    tls = case.image(edits=STRIDE, extra=".quad 0, 0, 0, callbacks, 0\ncallbacks: .quad accessor, 0")
    layout = Layout(tls)
    struct.pack_into("<II", tls, layout.directories + 9 * 8, min(layout.dir64_fields()) + 16, 40)
    case.probe(tls, reason="pre-entry TLS callback effects")
    print("register prefix=TLS refused=pre-entry TLS callback effects")


def main(profile):
    fixture.CONTRACT = Path(os.environ["T"]) / profile / "out" / "contract"
    tools = Path(os.environ["L"])
    fixture.MC, fixture.LINK, fixture.DLLTOOL = (
        tools / name for name in ("llvm-mc", "lld-link", "llvm-dlltool"))
    try:
        fixture.LocalCall.setUpClass()
        case = fixture.LocalCall()
        owners(case, *pair(case))
        preservation(case)
        replacement(case)
    finally:
        fixture.LocalCall.doClassCleanups()


if __name__ == "__main__":
    main(sys.argv[1])
