"""Local write lemmas and counterexamples. No assumption about future parser writes."""

from handoff import argv
from options import BASE, END, FLAGS, SHORT, TABLE, fp, metadata, require

S = 0x70000ee8
INDEX = S - 68
SPILLS = (S - 88, S - 152, S - 304)


def q(value):
    return f"#x{value:016x}"


def d(value):
    return f"#x{value:08x}"


def va(rva):
    return f"(bvadd image {q(rva)})"


def prove():
    rows, ends, _ = fp.inventory()
    checks = argv.Checks()
    # Start with one admissible scan state. Reuse the incoming guards and
    # rotation arithmetic only. No preservation by d84b or d85e enters them.
    print(argv.scan_checks(checks, rows, argv.audit(rows, ends)))
    argv.cycle_checks(checks)

    checks.script.append(f"""
(declare-const idx D)
(define-fun record () Q (bvadd {va(TABLE)} (bvshl (wide idx) {q(5)})))
(define-fun valid () Bool (and count-ok layout separate (token v n)))
(define-fun safe () Bool
  (and write-ok (untouched saved-n four) (untouched saved-v eight)
       (token (reload-v saved-v) (reload-n saved-n))
       (untouched (slot n) eight) (untouched cell eight)
       (untouched {va(0x1d000)} {q(END + len(SHORT) + 1 - 0x1d000)})
       (untouched {va(0x1c030)} eight) (untouched {va(0x21380)} eight)
       (untouched global-v eight) (untouched global-n four)
       (untouched {va(0x1c0d0)} {q(32)}) (untouched {va(0x27f30)} {q(12)})
       {' '.join(f'(untouched {q(s)} eight)' for s in SPILLS)}))
""")
    checks.prove("permutation before reload", """(and valid (= width eight) (= dest (slot k))
                 (bvsle one k) (bvslt k n))""", "(and safe off-stack off-image)")
    checks.prove("index on non-null path", f"(and valid (= width four) (= dest {q(INDEX)}))",
                 f"""(and safe off-image off-heap
                     (bvule stack dest) (bvule (bvadd dest four) stack-end))""")
    checks.prove("signed scaled selection and within-record reads",
                 f"(and layout (between zero idx {d(22)}))",
                 f"""(and (bvule {va(TABLE)} record) (bvult record (bvadd record {q(32)}))
                      (bvule (bvadd record {q(32)}) {va(END-32)})
                      (bvult (bvadd record {q(27)}) image-end))""")
    for index, flag in FLAGS.items():
        checks.prove(f"flag {index}", f"(and valid (= idx {d(index)}) (= width four) (= dest {va(flag)}))",
                     f"""(and safe off-heap off-stack (bvule {va(0x24000)} dest)
                          (bvule (bvadd dest four) {va(0x28a40)})
                          (= (bvadd record {q(16)}) {va(TABLE+32*index+16)}))""")

    # Without origin or index evidence, termination and a plausible-looking
    # register alone do not imply containment. Do not infer reachability.
    checks.check("negative sign extension", f"(and layout (= idx none) (= record {va(TABLE-32)}))")
    checks.check("past sentinel", f"(and layout (= idx {d(24)}) (= record {va(END)}))")
    checks.check("shifted table", f"""(and layout (= idx zero) (= unknown-q {va(TABLE+32)})
                 (distinct (bvadd unknown-q {q(16)}) (bvadd record {q(16)})))""")
    for name, ref, size in (("count", "saved-n", "four"), ("vector", "saved-v", "eight"),
                            ("sentinel", "(slot n)", "eight"), ("cell", "cell", "eight")):
        for addr in (ref, f"(bvsub {ref} {q(3)})", f"(bvsub (bvadd {ref} {size}) {q(1)})"):
            checks.check("redirect into " + name,
                         f"(and valid (= width four) (= dest {addr}) write-ok (not (untouched {ref} {size})))")
    checks.check("live VA alone cannot exclude spill clobber", f"""
        (and count-ok layout (token v n) (= n {d(4)}) (= (slot one) {q(SPILLS[1])})
             (= dest (slot one)) (= width eight) write-ok (not separate)
             (not (untouched {q(SPILLS[1])} eight)))""")
    checks.check("stale pointer despite valid allocation", f"""
        (and valid (= n {d(4)}) (= unknown-q (bvsub {q(SPILLS[1])} eight))
             (= dest (bvadd unknown-q eight)) (= width eight) write-ok
             (distinct unknown-q v) (not (untouched {q(SPILLS[1])} eight)))""")
    checks.check("sentinel can change on overshoot", """(and valid (= n #x00000003) (= i (inc n))
                 (= a one) (= b #x00000002) (= dest (slot n)) (= width eight)
                 (not (scan a b i)) (not (untouched (slot n) eight)))""")
    checks.run()


def overlap_bytes(address, original, start, payload):
    """Return touched bytes and the little-endian reload. Touching boundaries are disjoint."""
    lo = max(address, start)
    end = min(address + len(original), start + len(payload))
    if lo >= end:
        return 0, original
    data = bytearray(original)
    data[lo-address:end-address] = payload[lo-start:end-start]
    return end-lo, bytes(data)


def controls():
    v = 0x100030000
    count = 7
    protected = {S + 8: (count, 4), S + 16: (v, 8), v + 8 * count: (0, 8),
                 BASE + fp.CELL[0]: (BASE + 0x1aa50, 8)}
    for label, value in (("d84b", 4), ("d85e", 1)):
        payload = value.to_bytes(4, "little")
        hits = changed = adjacent = 0
        for addr, (seed, size) in protected.items():
            original = seed.to_bytes(size, "little")
            for offset in range(-4, size + 1):
                n, after = overlap_bytes(addr, original, addr + offset, payload)
                if offset in (-4, size):
                    require(n == 0 and after == original, "boundary touch")
                    adjacent += 1
                else:
                    require(0 < n <= 4 and len(after) == size, "overlap missed")
                    hits += 1
                    changed += after != original
                    if not offset:
                        require(after != original and after[:4] == payload, "no change on redirect")
        require((hits, adjacent) == (40, 8) and 4 <= changed < hits, "overlap controls")
        print(label, hits, "overlaps,", changed, "changed reloads,", adjacent, "adjacent")

    # A redirected rotation writes a qword, not a dword. Exercise every
    # partial overlap and both touching boundaries at each handoff.
    for addr in SPILLS:
        for offset in range(-8, 9):
            touched, after = overlap_bytes(addr, INDEX.to_bytes(8, "little"), addr + offset, b"\x55" * 8)
            require(touched == 8 - abs(offset) and
                    (int.from_bytes(after, "little") != INDEX) == bool(touched), "spill corruption")

    # Counterfactual only: remove read-only protection as well as pointer provenance.
    options, _ = metadata()
    for index in (4, *FLAGS):
        field = BASE + TABLE + 32 * index + 16
        flag = options[index].flag
        original = (BASE + flag if flag else 0).to_bytes(8, "little")
        payload = index.to_bytes(4, "little")
        for offset in range(-3, 8):
            touched, _ = overlap_bytes(field, original, field + offset, payload)
            require(touched > 0, "partial flag overlap")
        if index == 4:
            require(overlap_bytes(field, original, field, payload)[1] == payload + bytes(4),
                    "null flag becomes non-null")
        else:
            _, after = overlap_bytes(field, original, field - 3, payload)
            require(int.from_bytes(after, "little") == BASE + 0x24000, "one-byte flag change")
            _, val = overlap_bytes(field + 8, (1).to_bytes(4, "little"), field + 8, payload)
            require(val == payload and index != 1, "value change")
    print("45 spill overlaps, 6 adjacent, 66 flag-field overlaps and changed flag/value witnesses")


if __name__ == "__main__":
    prove()
    controls()
