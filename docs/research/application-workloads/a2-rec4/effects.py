"""Does a byte-range demand avoid needing a model of the whole parser?"""

from collections import Counter
import sys

from inventory import HERE, records, require
import argv_proof
import getopt_footprint as fp

sys.path.insert(0, str(HERE.parent / "a2-crt4"))
from handoff import SEARCH


def footprint():
    rows, ends, imports = fp.inventory()
    graphs = {f: fp.body(f, ends[f], rows)[1] for f in fp.BODIES}
    calls = {p: fp.decode_call(p, rows, imports) for g in graphs.values() for p in g
             if rows[p]["opcode"].startswith("CALL")}
    ledger = {int(p, 16): (kind, width, dest) for _, p, _, kind, width, dest, _, _ in fp.ledger()}
    require({p for p, (_, _, s) in calls.items() if s.endswith("!strchr")} == SEARCH,
            "changed search sites")
    for name, extra in (("before", set()), ("current", SEARCH), ("all-return", calls.keys())):
        selected = {p: (f, "bound" if p in extra and not f else k, s)
                    for p, (f, k, s) in calls.items()}
        prefix, returning = fp.routes(graphs, selected)
        categories = Counter()
        services = Counter()
        ranges = set()
        for p in sorted(returning & ledger.keys()):
            kind, width, dest = ledger[p]
            if kind == "image":
                ranges.add((dest, width))
            if p in selected:
                f, kind, target = selected[p]
                if not f:
                    services[target.split("!")[-1]] += 1
            categories[kind] += 1
        print(name, len(prefix), len(returning), dict(categories), len(ranges), "fixed ranges",
              dict(services))
        if name == "current":
            require((len(prefix), len(returning), len(ranges)) == (663, 607, 8) and
                    categories == dict(image=54, stack=15, push=22, indirect=4, guest=6, bound=9)
                    and services == dict(strchr=5, strlen=2, strncmp=1, GetEnvironmentVariableW=1),
                    "return projections")


def spatial():
    # Test an index envelope independent of actual permutation or string values.
    # x indexes a qword. For an advancing pointer one must first prove that
    # its current value is slot(x), including the signed dword restriction.
    _, llvm, _ = records("Debug")
    require("  SizeOfImage: 565248" in llvm.splitlines() and fp.CELL == (0x1c1e0, 0x1c1e8),
            "image geometry")
    checks = argv_proof.Checks()
    checks.script.append("""
(define-fun base-ok () Bool
 (and layout separate count-ok (= (bvand v #x000000000000000f) null)
      (= (bvand image #x000000000000ffff) null)))
(define-fun addr-ok () Bool
 (and base-ok (bvult (slot k) (bvadd (slot k) eight))
      (ite (bvslt k zero) (bvult (slot k) v) (bvule v (slot k)))))
(define-fun lo () D (bvneg #x0000dbc3))
(define-fun hi () D (bvadd n #x0000383c))
(define-fun coarse () Bool (and addr-ok (between lo k hi)))
(define-fun fixed-base () Bool (= image #x0000000140000000))
""")
    checks.prove("image exclusion window", "coarse", "(misses (slot k) cell)")
    for label, bound in (("low", "(bvsub lo one)"), ("high", "(inc hi)")):
        checks.check(f"tight {label} endpoint",
                     f"(and addr-ok fixed-base (= k {bound}) (= (slot k) cell))")
    checks.check("command bound alone",
                 "(and addr-ok fixed-base (= n #x00000003) (between one k #x00003fff)"
                 " (= (slot k) cell))")
    checks.check("can replace the sentinel",
                 "(and coarse fixed-base (= k n) (= (slot k) (slot n)))")
    checks.check("can replace the next vector reload",
                 "(and coarse fixed-base (= (slot k) saved-v))")
    checks.prove("interior also protects future reloads",
                 "(and addr-ok (bvsle one k) (bvslt k n))",
                 "(and (interior k) (misses (slot k) (slot n)))")
    checks.run()


if __name__ == "__main__":
    footprint()
    spatial()
