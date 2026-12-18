"""Bit-vector checks on the decoded two-read window. No guest or codegen."""

from switches import BASES, CELL, CMP, MEMORY, RELOAD, SWITCHES, windows
from inventory import Image
from argv_proof import Checks


def va(x):
    return f"#x{x:016x}"


def main():
    rows = Image("Release").rows
    for base in BASES:
        windows(rows, base)
    table = SWITCHES[MEMORY]
    checks = Checks()
    # Reuse only the bounded solver driver. No inherited argv axioms.
    checks.query = "(check-sat)"
    checks.script = [f"""
(set-logic QF_AUFBV)
(define-sort VA () (_ BitVec 64))
(define-sort D () (_ BitVec 32))
(define-sort Bytes () (Array VA (_ BitVec 8)))
(declare-const base VA)
(declare-const m0 Bytes)
(declare-const m1 Bytes)
(declare-const w VA)
(declare-const byte (_ BitVec 8))
(assert (or (= base {va(BASES[0])}) (= base {va(BASES[1])})))
(define-fun read32 ((m Bytes) (a VA)) D
 (concat (select m (bvadd a {va(3)}))
  (concat (select m (bvadd a {va(2)}))
   (concat (select m (bvadd a {va(1)})) (select m a)))))
(define-fun p () VA (bvadd (bvadd base {va(rows[CMP].after)}) {va(0xbed5)}))
(define-fun q () VA (bvadd (bvadd base {va(rows[RELOAD].after)}) {va(0xbec9)}))
(define-fun first () D (read32 m0 p))
(define-fun second () D (read32 m1 q))
(define-fun limit () D #x0000000d)
(define-fun cf () Bool (bvult first limit))
(define-fun zf () Bool (= first limit))
(define-fun fall () Bool (or cf zf))
(define-fun stable () Bool (= m1 m0))
(define-fun idx () VA ((_ zero_extend 32) second))
(define-fun t () VA (bvadd base {va(table.table)}))
(define-fun slot () VA (bvadd t (bvshl idx {va(2)})))
(define-fun inside () Bool
 (and (bvule t slot) (bvule (bvadd slot {va(4)}) (bvadd t {va(4 * table.count)}))
      (bvult slot (bvadd slot {va(4)}))))
"""]
    checks.prove("same effective address", "true",
                 f"(and (= p q) (= q (bvadd base {va(CELL)})))")
    checks.prove("both successful reads, JA fallthrough", "(and stable fall)",
                 f"(and (= first second) (bvule idx {va(table.count - 1)}) inside)")
    checks.prove("default", "(not fall)", "(bvugt first limit)")
    checks.prove("even a disjoint byte write preserves the value",
                 f"""(and (= m1 (store m0 w byte))
                      (or (bvult w p) (bvuge w (bvadd p {va(4)}))))""", "(= second first)")
    checks.check("one changed byte crosses the end", """
 (and (= first limit) fall (= m1 (store m0 p #x0e))
      (= second #x0000000e) (not inside))""")
    checks.check("independent entry or skipped JA", """
 (and stable (= first #x0000000e) (not inside))""")
    checks.check("signed branch admits negative", """
 (and stable (= first #xffffffff) (bvsle first limit) (not fall) (not inside))""")
    checks.check("stale high half without EAX write", """
 (and stable fall (= second #x00000000)
      (bvugt (concat #x00000001 second) #x000000000000000d))""")
    checks.check("different allocation at the same VA", """
 (and fall (= first #x00000000) (= second #xffffffff) (not inside))""")
    for index in range(table.count):
        checks.check(f"feasible index {index}", f"(and stable fall (= idx {va(index)}))")
    checks.run()


if __name__ == "__main__":
    main()
