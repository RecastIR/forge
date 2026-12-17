"""Additional cut-point lemmas for the incoming Debug arguments, without any PE."""

from startup import BASE, S, require
from handoff import argv
from overlap import d, q, va, overlap_bytes


def check_limits(checks):
    # Each further parsed argument requires at least one separator and one
    # non-separator input byte. Parsing never expands that input.
    checks.script.append(f"""
(declare-const command D)
(declare-const name D)
(declare-const payload D)
(define-fun argc-limit () Bool
 (and count-ok (between one command {d(32766)}) (between one name command)
      (bvsle (bvadd name (bvshl (bvsub n one) one)) command)
      (between n payload (inc command))))
(define-fun charge () Q
 (bvadd (bvshl (bvadd bytes (wide payload)) {q(1)})
        (bvshl (wide (inc (inc n))) {q(8)})))
""")
    for first, n in ((1, 16383), (21, 16373)):
        given = f"(and argc-limit (= name {d(first)}))"
        cost = 2 * (8 * (n + 1) + 32767) + 256 * (n + 2)
        checks.prove(f"command length {first}", given, f"""(and (bvsle n {d(n)})
                     (bvule bytes {q(8*(n+1))}) (bvule charge {q(cost)}))""")
        checks.check(f"attain {n}", f"""(and {given} (= n {d(n)}) (= command {d(32766)})
                     (= payload {d(32767)}) (= charge {q(cost)}))""")
    checks.check("failed initial publication allows eight bytes",
                 "(and (= n zero) (= bytes eight) (not count-ok))")


def stores(checks):
    # An arbitrary touched byte can change the entire observed scalar. Its
    # allocation may independently have gone away, even with identical bits.
    checks.script.append(f"""
(define-fun valid () Bool (and layout separate count-ok (token v n)))
(define-fun writing () Bool (and valid write-ok))
(define-fun guard () Q {va(0x27de0)})
(define-fun unchanged () Bool (and (untouched (slot n) eight)
  (untouched saved-n four) (untouched saved-v eight)))
(define-fun first-call () Bool (and (untouched (slot n) eight)
  (untouched global-v eight) (untouched global-n four)))
(define-fun external () Bool (and off-image off-heap off-stack))
(define-fun in-frame () Bool
  (and (bvule stack dest) (bvule (bvadd dest width) {q(S)})))
(define-fun image-write ((lo Q) (hi Q)) Bool
  (and (bvule lo dest) (bvule (bvadd dest width) hi)))
""")
    for label, area in (
        ("guard", "(and (= dest guard) (= width four))"),
        ("registrations and errno", "(and external (= width four))"),
        ("environment", "(and external (= width eight))"),
    ):
        checks.prove(label, f"(and writing {area})", "(and first-call unchanged)")
    checks.prove("environment also preserves guard", "(and writing external (= width eight))",
                 "(and (untouched guard four) (token (reload-v global-v) n))")
    checks.prove("future saves can overwrite stale stack contents",
                 f"(and writing (= width eight) (= dest saved-v))",
                 "(and first-call (not (untouched saved-v eight)))")
    checks.prove("saved dword leaves padding and vector",
                 "(and writing (= width four) (= dest saved-n))",
                 "(and first-call (untouched (bvadd saved-n four) four) (untouched saved-v eight))")

    # At 139f ECX is already loaded. Only V is reloaded through the globals.
    checks.prove("late global count damage alone",
                 "(and writing (= width eight) (= dest global-n) (distinct unknown-d n))",
                 """(and (distinct (reload-n global-n) n) (token (reload-v global-v) n)
                         (untouched (slot n) eight))""")
    checks.prove("post-save globals cannot redirect the stack reload",
                 """(and writing (= width eight) (or (= dest global-n) (= dest global-v)))""",
                 "(and unchanged (token (reload-v saved-v) (reload-n saved-n)))")

    groups = (
        ("lower stack", "in-frame"),
        ("scalar options", f"(image-write {va(0x1c010)} {va(0x1c024)})"),
        ("conditional color bytes", f"(image-write {va(0x1c024)} {va(0x1c02c)})"),
        ("flags and type", f"(image-write {va(0x24040)} {va(0x2406c)})"),
        ("cursor, mode and index", f"(image-write {va(0x1c0d0)} {va(0x1c0f4)})"),
        ("optarg and reset", f"(image-write {va(0x27f30)} {va(0x27f3c)})"),
        ("interior slots", "(and (= dest (slot k)) (= width eight) (bvsle one k) (bvslt k n))"),
    )
    for label, area in groups:
        checks.prove(label, f"(and writing {area})",
                     f"""(and unchanged (untouched v eight) (untouched guard four)
                        (untouched {va(0x1c030)} eight) (untouched cell eight)
                        (token (reload-v saved-v) (reload-n saved-n)))""")

    # Wrong storage before the reload, including hits that only touch a byte.
    for label, loc, size in (("vector global", "global-v", 8), ("guard", "guard", 4),
                             ("slot n", "(slot n)", 8)):
        for skip in (-7, 0, size - 1):
            addr = f"(bvsub {loc} {q(-skip)})" if skip < 0 else f"(bvadd {loc} {q(skip)})"
            checks.check(f"139f can touch {label} at {skip}", f"""
                (and writing (= width eight) (= dest {addr}) (not (untouched {loc} {q(size)})))""")
    checks.check("one byte of vector reload", """(and writing (= width eight)
        (= dest (bvsub global-v #x0000000000000007)) (untouched global-n four)
        (not (token (reload-v global-v) n)))""")
    checks.check("valid bits, wrong owner after reuse", """(and layout separate count-ok
        private-live (= current-space space) (distinct id null) (distinct current-id null)
        (distinct id current-id) (= current-base v) (= current-size bytes)
        (= sentinel null) (not (token v n)))""")
    checks.check("new origin can supply stale count", """(and valid (= n #x00000003)
        (= unknown-d (inc n)) (not (token v unknown-d)) (not (in-vector unknown-d)))""")
    checks.check("candidate by VA alone", """(and valid (= n #x00000003)
        (= unknown-d (bvsub n one)) (in-vector unknown-d) (not (token v unknown-d)))""")


def bytes_at_handoff():
    # Distinguish overlap, changed bits and actual damage to the two values
    # passed in registers. A write is applied in little-endian order.
    v, n = 0x100030000, 7
    fields = [(BASE + 0x24030, v, 8), (BASE + 0x24038, n, 4), (BASE + 0x27de0, 1, 4),
              (v + n*8, 0, 8), (S+8, n, 4), (S+16, v, 8)]
    hits = touches = 0
    for address, value, size in fields:
        original = value.to_bytes(size, "little")
        for offset in range(-8, size+1):
            touched, result = overlap_bytes(address, original, address+offset, bytes([0x55])*8)
            if offset in (-8, size):
                require(not touched and result == original, "adjacent store")
                touches += 1
            else:
                require(touched > 0 and result != original, "partial store")
                hits += 1
    require((hits, touches) == (78, 12), "overlap coverage")
    # 139f can land on future stack saves, which do not yet carry the pair.
    # Counterexamples use writes to model storage only, never the input PE.
    stream = v.to_bytes(8, "little") + n.to_bytes(4, "little")
    for offset, vector_changes, count_changes in ((-7, True, False), (7, True, True), (8, False, True)):
        _, new = overlap_bytes(BASE + 0x24030, stream, BASE + 0x24030 + offset, b"\x55"*8)
        require((new[:8] != stream[:8], new[8:] != stream[8:]) == (vector_changes, count_changes),
                "mixed snapshot")
    print(hits, "qword overlaps,", touches, "adjacent controls and three mixed reloads")


if __name__ == "__main__":
    suite = argv.Checks()
    check_limits(suite)
    stores(suite)
    suite.run()
    bytes_at_handoff()
