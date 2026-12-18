"""Rebuild Release predecessor sets and count conditional saved identities."""

from itertools import permutations
import json
import re
import sys

from switches import (BASES, BYTE, CMP, END, LEA, MEMORY, OPTION, START, SWITCHES,
                      layout, relocate, rip, signed_entries, windows)
from inventory import HERE, ROOT, Image, aliases, hexes, records, require, reverse, walk
from application import FIRST, SAVE, SLOT, SOURCE, derive, frame, service, spill


def caller(image):
    """No table edge yet. Include every possible ordinary resumption as a challenge."""
    rows = image.rows
    body = sorted(p for p in rows if START <= p < END)
    require(len(body) == 624 and body[0] == START and END - START <= 65536
            and [rows[p].after for p in body] == body[1:] + [END], "instruction extents")
    arrivals = [(p, q) for p, row in rows.items()
                if not START <= p < END or row.op.startswith("CALL")
                for q in row.targets if START <= q < END]
    require(arrivals == [(0x13a9, START)] and rows[0x13a9].op == "CALL64pcrel32",
            ("external entry", arrivals))
    require(not any(r.rip is not None and START <= r.rip < END for r in rows.values()),
            "unreviewed address-taken instruction")
    require({p for p in body if rows[p].op.startswith("JMP64")} == SWITCHES.keys(),
            "open local jump")
    edges = {}
    for p in body:
        row = rows[p]
        successors = () if p in SWITCHES else image.successors(p)
        if successors == (END,):
            require(p == 0x17f59 and row.op == "NOOP", "escaping path")
            successors = ()
        require(all(q in rows and START <= q < END for q in successors), ("outside", hex(p)))
        edges[p] = successors
    signature = (ROOT / "runtime/include/forge/service_signature.h").read_text()
    exit_adapter = "FORGE_SERVICE_ADAPTER(forge_rt_msvcrt_exit), Requirement::Process"
    require(not reverse(edges)[0x17f59] and service(image, 0x17f54) == ("msvcrt.dll", "exit")
            and exit_adapter + ", Control::Terminates" in signature, "exit or padding")
    return edges


def guard_inputs(rows, pred, roots=(START,)):
    """An explicit edge even to the sequential leader after JA is a second input."""
    for jump, spec in SWITCHES.items():
        p = spec.compare
        while p < jump:
            q = rows[p].after
            require(p < q <= jump and q not in roots and pred[q] == (p,),
                    ("bypass", hex(jump), hex(q)))
            p = q


def held_base(rows, edges):
    """Same nonvolatile RDI on every reaching path, including loop returns."""
    use = SWITCHES[OPTION].compare
    pred = reverse(edges)
    seen = walk([use], {**pred, LEA: ()})
    require(LEA in seen and START not in seen and len(seen) - 1 <= 1024
            and seen <= walk([LEA], edges), "unrooted or over-budget RDI")
    # The allowlist limits first-operand syntax to the forms in this slice.
    allowed = {"MOV64rm", "JMP_4", "MOV32mi", "TEST32rr", "LEA64r", "CALL64r",
               "JCC_1", "JCC_4", "CALL64pcrel32", "MOV32mr", "MOV64rr", "MOV32rr",
               "XOR32rr", "MOV64mr", "CMP32ri8", "NOOPW", "MOVSX64rm32", "ADD64rr",
               "JMP64r", "MOVZX32rm8", "SUB32ri8", "CMP8i8", "MOVZX32rr8"}
    seen.remove(LEA)
    for p in sorted(seen):
        row = rows[p]
        dest = row.text.split(" ", 1)[-1].split(",")[0]
        implicit = set(re.findall(r"=(\w+)", row.effects.lower()))
        require(pred[p] and row.op in allowed and not ({dest} | implicit) & aliases("rdi"),
                ("RDI loss", hex(p)))
    return len(seen), sum(len(pred[p]) for p in seen)


def reachable(edges):
    return {p: edges[p] for p in sorted(walk([START], edges))}


def size(edges):
    return len(edges), sum(map(len, edges.values()))


def validate(rows, plain, proposals):
    """Ground without the proposed jump. Recheck under all listed later inputs."""
    cold = {p: () if rows[p].op == "CALL64r" else qs for p, qs in plain.items()}
    first = reachable(cold)
    require({OPTION, MEMORY, 0x17896, 0x178c3} <= first.keys()
            and BYTE in reachable({**cold, OPTION: proposals[OPTION]}), "cold paths")
    initial = held_base(rows, first)
    guard_inputs(rows, reverse(plain))

    # Proposed edges can defeat a proof here. None provide its initial ground.
    for order in permutations(proposals):
        challenge = dict(plain)
        for site in order:
            challenge[site] = proposals[site]
            guard_inputs(rows, reverse(challenge))
            held_base(rows, reachable(challenge))

    full = {**plain, **proposals}
    incoming = reverse(full)
    live = reachable(full)
    require(full.keys() - live.keys() == {0x17f59} and not incoming[0x17f59],
            "unexplained caller origin")
    settled = held_base(rows, full)
    require(incoming[CMP] == (0x17896, 0x178c3) and
            rows[0x17896].targets == (CMP,) and rows[0x178c3].op == "CALL64pcrel32"
            and rows[0x178c3].after == CMP, "CMP arrivals")
    return full, initial, settled


def sources(image, base, full):
    """Use the same checked frame and save conditions as REC.4 on our new graph."""
    rows = image.rows
    prior = json.loads((HERE.parent / "a2-rec2b/evidence/application.json").read_text())
    calls = tuple(p for p in full if rows[p].op == "CALL64r")
    require(calls == tuple(int(x, 16) for x in prior["release_inventory"]["rax_calls"])
            and len(calls) == 14 and calls[0] == FIRST, "fixed denominator")
    pred = reverse(full)
    require(not pred[START] and full[OPTION][116] == 0x174c0 and pred[0x174c0] == (OPTION,),
            "option origin")
    require(pred[0x178eb] == (0x174e1,) and rows[MEMORY].after == 0x178eb
            and 0x178eb not in full[MEMORY], "JMP cannot fall through")
    require(pred[FIRST] == (SAVE,) and pred[SAVE] == (SOURCE,)
            and rip(rows[SOURCE], base) == base + SLOT.rva
            and image.imports.get(rows[SOURCE].rip) == ("msvcrt.dll", "_stricmp"),
            "ordinary import")
    depth = frame(image, START, full, pred)
    require(depth == (113, 135, 237, 273), "unexpected frame inputs")
    graph, loads, seed = spill(rows, pred, calls[1:])
    require(seed == (SOURCE, SAVE, FIRST, SLOT.rva, 56), ("source", seed))
    require(all(pred[p] == graph[p] for p in graph if p != SOURCE), "missing predecessor")
    return graph, loads, depth


def recount(image, graph, loads, stop=None):
    # Opaque until a lower dependency has been discharged. A new order
    # starts with no previously proved reloads and no historical bindings.
    forward = derive(image, graph, loads, loads, stop)
    require(forward == derive(image, graph, loads, loads[::-1], stop), "order dependence")
    proofs = []
    for q in loads:
        if q not in forward:
            break
        call = image.rows[q].after
        route = walk([call], graph)
        services = {p for p in route - {call} if image.rows[p].op.startswith("CALL")}
        require(services == {FIRST, *(c for _, c, _, _ in proofs)}, ("effects", hex(call)))
        # The REC.4 value query starts at the reload and counts the source.
        # F1 starts at the CALL and grounds on the edge to the source.
        positions = len(route) - 1
        edges = sum(len(graph[p]) for p in route)
        result = forward[q]
        require(positions == result.positions <= 256 and edges == result.edges + 1 <= 256,
                ("saved budget", hex(call)))
        proofs.append((q, call, positions, edges))
    require(len(proofs) == len(forward), "ungrounded later identity")
    return tuple(proofs)


def grow(image, full, loads):
    """Cut each demand's own continuation and every later one before proving it."""
    calls = [FIRST, *(image.rows[q].after for q in loads)]
    trials = []
    for i, site in enumerate(calls):
        step = reachable({**full, **{c: () for c in calls[i:]}})
        require(site in step and not set(calls[i + 1:]) & step.keys(), ("causal order", hex(site)))
        pred = reverse(step)
        depth = frame(image, START, step, pred)
        require(depth[:2] == (113, 135), "first trip")
        if i == 0:
            require(pred[FIRST] == (SAVE,) and pred[SAVE] == (SOURCE,) and
                    depth[2:] == depth[:2], "first call")
            continue
        graph, subset, seed = spill(image.rows, pred, calls[1:i + 1])
        require(seed == (SOURCE, SAVE, FIRST, SLOT.rva, 56) and subset == loads[:i],
                "changed source")
        result = recount(image, graph, subset)
        require(len(result) == i, ("first missing effect", hex(site)))
        trials.append((*result[-1], *depth[2:]))
    return tuple(trials)


def audit(image, entries, base):
    rows = image.rows
    plain = caller(image)
    windows(rows, base)
    proposals = relocate(rows, entries, base)
    full, initial, settled = validate(rows, plain, proposals)
    graph, loads, depth = sources(image, base, full)
    growing = grow(image, full, loads)
    final = recount(image, graph, loads)
    require(final == tuple(row[:4] for row in growing), "changed identity or charge")

    # Independent structural challenge. Even with every potential return,
    # can *any* arm of the last switch flow to a saved demand or its source?
    parents = reverse(full)
    old = reachable({**full, MEMORY: ()})
    before = reverse(old)
    after = walk(full[MEMORY], full)
    affected = walk(graph, parents)
    require(after.isdisjoint(affected) and affected <= before.keys()
            and all(parents[p] == before[p] for p in affected), "new predecessor")
    live = reachable(full)
    return (initial, settled, size(old), size(live), len(after), len(affected), depth, growing)


def main():
    entries = signed_entries(sys.stdin.buffer)
    image = Image("Release")
    layout(image, *records("Release")[:2])
    first, second = [audit(image, entries, b) for b in BASES]
    require(first == second, "base drift")
    initial, settled, old, live, downstream, upstream, depth, proofs = first
    print("Release bases", *(hex(b) for b in BASES))
    unknown = [p for p, row in image.rows.items() if row.op.startswith("JMP64")
               and row.edge == "unknown"]
    stores = [p for p, row in image.rows.items()
              if START <= p < END and row.writes and row.rip == image.rows[CMP].rip]
    print("Unresolved external jumps", hexes(unknown))
    print("Direct RIP stores to index in caller", len(stores))
    print("RDI positions/inputs", initial, "then", settled)
    print("Reachable positions/edges before and after 178e9", old, live)
    print("Forward from 12 arms", downstream, "backward from saved calls", upstream, "overlap 0")
    print("Source frame inputs first and final", depth[:2], depth[2:])
    for jump, group in entries.items():
        print(f"{jump:x} slots {len(group)} destinations {len({t for _, t in group})}")
    print("\nindex  slot-RVA    rel32  target-RVA   preferred-VA    rebased-VA")
    for k, (delta, target) in enumerate(entries[MEMORY]):
        slot = SWITCHES[MEMORY].table + k * 4
        print(f"{k:5}  {slot:#8x}  {delta:7}  {target:#10x}  {BASES[0]+target:#13x}"
              f"  {BASES[1]+target:#12x}")
    print("\nreload     call  states  edges  pre-call frame positions/edges")
    for q, call, states, edges, p, e in proofs:
        print(f"{q:#x} {call:#x} {states:6} {edges:6} {p:13} {e:5}")
    print(f"\n{len(proofs)}/13 conditional identities at each base, slot {SLOT.rva:#x}")
    print("One final pass per base", sum(x[2] for x in proofs), "states,",
          sum(x[3] for x in proofs), "edges")


if __name__ == "__main__":
    main()
