"""Increment relative to the parent. All layout coordinates below are synthetic."""
import ast
from collections import Counter
import signal
import struct

from obligations import fixture_bytes, logical, result
from origins import INT, check, encode

JUMP = "jump:" + INT + "test_jump.py"
ROOT = 0x1400
TABLE = 0x8000
FIXUP = 0x9000
START = 0x800
WORD = 0x3000
ENTRY = 0x1000
HEADER = 0x200
DIRECTORIES = 0x108
DENIAL = "LIFT_UNSUPPORTED_CONTROL_FLOW"


def fixture(w, preset):
    w.add(preset + "/fixtures", "regenerated", "jump.exe", "jump:tests/fixtures/jump.s",
          want=logical({"exports_added": ["byte_switch", "byte_edges"], "table_bytes_added": 1036}))


def i32(value):
    return struct.pack("<i", value)


def edits(node):
    loops = [n for n in node.body if isinstance(n, ast.For)]
    if node.name == "test_total_entry_budget_counts_duplicate_edges":
        # The 51st refusal extends an existing method. It is not a byte_switch root.
        fourth = TABLE + 3*4096
        fifth = ROOT + 4*25
        code = (bytes.fromhex("3c ff 77 15 48 8d 15") + i32(fourth+4096-fifth-11)
                + bytes.fromhex("0f b6 c0 48 63 04 82 48 01 d0 ff e0"))
        yield 121, [(WORD+3*4096, i32(fifth-fourth)), (START+100, code)], (
            "function jump-table recovery budget exceeded"), None, DENIAL
    elif node.name == "test_byte_switch_refusals":
        first, second = loops
        for offset, patch in ast.literal_eval(first.iter):
            yield 48, [(START+offset, bytes.fromhex(patch))], "unrecognized", None, DENIAL
        yield 48, [(START+33, b"%"), (START+44, b"\x84"), (START+47, b"\xe0")], "unrecognized", None, DENIAL
        for comparison, between, extend, load in ast.literal_eval(second.iter):
            prefix = bytes.fromhex(comparison)
            prefix += bytes((0x77, 114 - (23 + len(prefix) + 2))) + bytes.fromhex(between)
            prefix += bytes.fromhex("48 8d 15") + i32(TABLE - (ROOT+23+len(prefix)+7))
            patch = prefix + bytes.fromhex(extend + load + "48 01 d0 ff e0")
            check(len(patch) <= 27, comparison)
            yield 23+len(patch)-2, [(START+23, patch)], "unrecognized", None, DENIAL
        cell = TABLE + 32
        patch = (b"\x83\x3d" + i32(cell-ROOT-30) + b"\x0d\x77\x52\x8b\x05" + i32(cell-ROOT-38)
                 + b"\x48\x8d\x15" + i32(TABLE-ROOT-45) + bytes.fromhex("48 63 04 82 48 01 d0 ff e0"))
        yield 52, [(START+11, b"\x0b"), (START+23, patch)], "unproven", None, DENIAL
    else:
        offsets, flags, displaced, destinations = loops
        for offset in ast.literal_eval(offsets.iter):
            for edit in [(START+6, bytes([offset-7])), (WORD+42*4, i32(ROOT+offset-TABLE))]:
                yield 48, [edit], "bypasses proof", ROOT+offset, DENIAL
        for flag in ast.literal_eval(flags.iter):
            yield 48, [(HEADER+36, struct.pack("<I", 0x40000040 | flag))], "stable, read-only", None, DENIAL
        yield 48, [(DIRECTORIES+12*8, struct.pack("<II", TABLE+4, 4))], "entry 1: loader-written", None, DENIAL
        for base, pair in zip([FIXUP, TABLE+215*4], displaced.iter.elts, strict=True):
            changed = [(START+34, i32(base-ROOT-38))]
            if base != FIXUP:
                changed.append((WORD+215*4, i32(ROOT+96-base)*41))
            yield 48, changed, ast.literal_eval(pair.elts[1]), None, DENIAL
        for dest, item in zip([ROOT+22, ROOT+42, TABLE, ENTRY], destinations.iter.elts, strict=True):
            yield 48, [(WORD, i32(dest-TABLE))], ast.literal_eval(item.elts[1]), dest, ast.literal_eval(item.elts[2])


def refusals(w, lane, method, node):
    build = "/build/" + lane.split("/")[0]
    for index, (jump, changes, reason, target, code) in enumerate(edits(node)):
        changes = [[at, data.hex()] for at, data in changes]
        parent = method
        if node.name == "test_byte_switch_refusals":
            loops = [c for c in node.body if isinstance(c, ast.For)]
            entries = [(loop, item) for loop in loops for item in ast.literal_eval(loop.iter)]
            if index < 21 or 22 <= index < 28:
                loop, item = entries[index - int(index >= 22)]
                values = dict(zip([k.id for k in loop.target.elts], item, strict=True))
                parent = w.add(lane, "subtest", node.name, JUMP, parent=method,
                               inputs=dict(line=loop.body[0].lineno, parameters=values))
        if reason == "bypasses proof":
            parent = w.add(lane, "subtest", node.name, JUMP, parent=method,
                           inputs=dict(line=312, parameters=dict(offset=target-ROOT, position=changes[0][0])))
        path = f"{lane}/{node.name}/{index}.edits"
        opcode = bytearray.fromhex("ffe0")
        for start, patch in changes:
            raw = bytes.fromhex(patch)
            for i in (0, 1):
                pos = START + jump + i - start
                if 0 <= pos < len(raw):
                    opcode[i] = raw[pos]
        context = dict(entry_rva=hex(ROOT), instruction_rva=hex(ROOT+jump), opcode="JMP64r",
                       bytes=opcode.hex(), file_offset=START+jump, branch_target=target)
        diagnostic = dict(code=code, message=reason, context=context)
        w.add(lane, "byte-refusal", reason, JUMP, parent=parent, inputs=dict(edits=changes, original="jump.exe",
              entry="table_budget" if "budget" in node.name else "byte_switch"),
              argv=[build + "/forge", "lift", "edited.exe", "--rva", hex(ROOT), "--signature", "i64(i64,i64)",
                    "--diagnostics-format", "json", "--output", "prior.ll"], seconds=10,
              want=result(1, err=encode(diagnostic), effects={"prior.ll": "sentinel", "published": False}),
              files=[w.file(path, encode(changes))])


def positive(w, lane, method, node):
    driver = w.rows[lane + "#0"]["request"]
    _, _, _, _, image, opt, llc, harness, _, *linker = driver["argv"]
    contract = driver["env"][0].split("=", 1)[1]
    loops = [q for q in ast.walk(node) if isinstance(q, ast.For)]
    bounds = ast.literal_eval(next(q.iter.args[0] for q in loops if isinstance(q.target, ast.Tuple)))
    high_bits, lows = [ast.literal_eval(q.iter) for q in loops if ast.unparse(q.target) in ("high", "low")]
    for base in (0x140000000, 0x143210000):
        pairs = []
        values = []
        for path, bound in enumerate(bounds):
            for high in high_bits:
                for low in lows:
                    values.append(81 if low > bound else base+ROOT+106 if low == 1 else
                                  27 if low in (0, 2, 41, 128, 255) else 63)
                    pairs.append(f"{high | low:x} {path:x}\n")
        check(len(pairs) == len(values) == 104, "jump vectors")
        # Retain actual little-endian slot edits in the source representation.
        slot = "".join(chr(b) if 32 <= b < 127 and b not in b'"\\' else f"\\{b:02X}"
                       for b in i32(ROOT + 96 - TABLE))
        prefix = f'@image_{TABLE:x} = private constant [1024 x i8] c"'
        ir = (f"; simulated {base:#x}\n" + prefix + slot + "\\00"*1020 + '"\n').encode()
        lift = w.add(lane, "byte-lift", hex(base), JUMP, parent=method, seconds=30,
                     argv=[contract, "--emit-rebased", image, hex(ROOT), hex(base)], want=result(out=ir))
        w.add(lane, "byte-query", hex(base), JUMP, parent=method, seconds=30, inputs={"lift": lift},
              argv=[contract, "--image-stats", image, hex(base), "byte.ll"],
              want=result(out=encode({"budgeted_initialized_bytes": 1024})))
        for corrupt in (False, True):
            key = hex(base) + ("/corrupt" if corrupt else "/clean")
            path = lane + "/" + key
            raw = ir.replace((prefix + slot).encode(), (prefix + "\\00"*4).encode()) if corrupt else ir
            check((raw != ir) == corrupt, "slot mutation")
            owner = w.add(lane, "byte-opt", key, JUMP, parent=method, seconds=30,
                          inputs={"lift": lift, "slot_zero_overwritten": corrupt},
                          argv=[opt, "-S", "-passes=verify,default<O2>,verify", "byte.ll", "-o", "byte.o2.ll"],
                          files=[w.file(path + "/byte.ll", raw), w.file(path + "/byte.o2.ll", b"O2 " + raw)])
            for variant, stem in (("baseline", "byte"), ("o2", "byte.o2")):
                obj, exe = stem + ".o", stem + ".exe"
                inputs = dict(source=owner, base=hex(base), corrupt=corrupt)
                gen = w.add(lane, "byte-object", key, JUMP, parent=method, variant=variant, inputs=inputs,
                            argv=[llc, "-filetype=obj", stem + ".ll", "-o", obj], seconds=30)
                link = w.add(lane, "byte-link", key, JUMP, parent=method, variant=variant, inputs={"object": gen},
                             argv=[*linker, harness, obj, "-o", exe], seconds=30,
                             files=[w.file(path + "/" + exe, fixture_bytes("binary", key, stem))])
                if corrupt:
                    w.add(lane, "byte-trap", key, JUMP, parent=method, variant=variant,
                          inputs=dict(executable=link, stdin="0 0\n"), argv=[exe], seconds=15,
                          want=result(-int(signal.SIGTRAP), outcome="signal"))
                    stdin, out = "29 0\n2a 0\n", b"1b\n51\n"
                else:
                    stdin, out = "".join(pairs), "".join(f"{v:x}\n" for v in values).encode()
                w.add(lane, "byte-return", key, JUMP, parent=method, variant=variant, seconds=30,
                      inputs=dict(executable=link, stdin=stdin), argv=[exe], want=result(out=out))


def reconcile(w, lane):
    rows = [w.rows[rid] for rid in w.commands[lane] if w.rows[rid]["identity"]["kind"].startswith("byte-")]
    counts = Counter(row["identity"]["kind"] for row in rows)
    check(counts == {"byte-refusal": 51, "byte-lift": 2, "byte-query": 2, "byte-opt": 4, "byte-object": 8,
                     "byte-link": 8, "byte-return": 8, "byte-trap": 4} and len(rows) == 87, counts)
    returns = sum(len(bytes.fromhex(r["expect"]["stdout"]).splitlines()) for r in rows
                  if r["identity"]["kind"] == "byte-return")
    check(returns == 424, "byte returns")
    w.tallies[lane + "/delta"] = dict(calls=len(rows), kinds=dict(counts), returns=returns)
