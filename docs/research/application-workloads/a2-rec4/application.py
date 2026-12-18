"""Scope-limited models on the committed instruction and transfer inventory."""

from collections import Counter
import json
import re

from inventory import HERE, ROOT, Image, aliases, hexes, require, reverse, walk
from model import Graph, Location, Target, UNKNOWN, exact, service_preserves, write_effect

DEBUG_MAIN, JOIN, PARSER, LOAD, CALL = 0x3b7e, 0x4283, 0x42a3, 0x3c81, 0x3c88
# A2.REC.3b's separate settled queries. These are observations at this pin,
# not a rule granting stack storage to arbitrary frame-shaped operands.
FRAME = {0x3b89, 0x3b8c, 0x3b95, 0x3b9c, 0x3ba4, 0x3bac, 0x3bb4, 0x3c34, 0x3c47,
         0x4295, 0x42a8}


def service(image, pc):
    row = image.rows[pc]
    if row.op == "CALL64pcrel32":
        thunk = image.rows[row.targets[0]]
        slot = thunk.rip if thunk.op == "JMP64m" else None
    else:
        shape, _, slot = image.shapes[pc]
        if shape not in ("iat-adjacent", "iat-memory", "iat-before-save"):
            return None
    return image.imports.get(slot)


def cell_barrier(image, p):
    row = image.rows[p]
    if row.op.startswith("CALL"):
        # For this projection give recognized imports their declared effect on
        # successful return. No unobserved binding or guest summary is inferred.
        return service(image, p) not in (("msvcrt.dll", "_stricmp"), ("msvcrt.dll", "atoi"))
    if not row.writes or row.op == "PUSH64r":
        return False
    if image.name == "Debug" and p in FRAME:
        return False
    if row.rip is None or row.op not in ("MOV32mr", "MOV32mi"):
        return True
    owner = (image.name, "image")
    return write_effect(Location(owner, image.cell), Location(owner, row.rip, 4)) is not None


def schedule(image, backwards=False, observe_cells=False):
    """Project main only. Use one return event per guest body, not a PE-wide trace."""
    edges, pred = image.graph(DEBUG_MAIN)
    pending, leaders = [DEBUG_MAIN], {DEBUG_MAIN}
    seen, tables, waiting, returned = set(), set(), set(), set()
    branch_order = {}
    snapshots = {}

    def record(label):
        # visitPredecessors visits the sequential input first. Equal-key
        # explicit edges keep insertion order, including table duplicates.
        def parents(p):
            active = (q for q in pred[p] if q in seen and q not in tables and q not in waiting)
            return tuple(sorted(active, key=lambda q: -1 if image.rows[q].after == p
                                and not image.rows[q].op.startswith("JMP") else branch_order[q]))
        snapshots[label] = {p: parents(p) for p in seen}

    def enqueue(destinations):
        for q in destinations:
            if q not in leaders:
                pending.append(q)
                leaders.add(q)

    while pending or tables or waiting:
        if pending:
            p = pending.pop()
            while p not in seen:
                row = image.rows[p]
                seen.add(p)
                if observe_cells and image.shapes.get(p, ("",))[0] == "cell-adjacent":
                    record(p)
                if p == CALL:
                    record("attempt")
                if row.op == "JMP64r":
                    tables.add(p)
                    break
                if row.op.startswith(("JCC", "JMP_")):
                    branch_order[p] = len(branch_order)
                    enqueue(edges[p])
                    break
                if not edges[p]:
                    break
                if (row.op == "CALL64pcrel32" and row.targets[0] in image.ends
                        and row.targets[0] not in returned):
                    waiting.add(p)
                    break
                p = row.after
        elif tables:
            p = min(tables)
            tables.remove(p)
            branch_order[p] = len(branch_order)
            enqueue(reversed(edges[p]) if backwards else edges[p])
        else:
            if "attempt" in snapshots and "drained" not in snapshots:
                record("drained")
            target = min(image.rows[p].targets[0] for p in waiting)
            returned.add(target)
            for p in sorted(waiting):
                if image.rows[p].targets == (target,):
                    waiting.remove(p)
                    pending.append(image.rows[p].after)
    record("settled")
    require(all(Counter(snapshots["settled"][p]) == Counter(pred[p]) for p in pred),
            "lost settled edge")
    return snapshots


def prefix(pred, blocked, positions=256, edges=256, start=LOAD):
    """Mirror Prefix's interference-before-enqueue charging inside main only."""
    work, seen, count = [start], {start}, 0
    while work:
        p = work.pop()
        for q in pred[p]:
            if q in blocked:
                return len(seen), count, f"effects@{q:x}"
            count += 1
            if count > edges:
                return len(seen), count, "edges"
            if q not in seen:
                seen.add(q)
                if len(seen) > positions:
                    return len(seen), count, "positions"
                work.append(q)
    require(DEBUG_MAIN in seen, "missing origin")
    return len(seen), count, "caller-required"


def frame_repeats(image, backwards):
    # Sensitivity beyond the 11 measured store probes. 4350 has the same
    # dword interval as 3bb4. Grant that store alone in the second projection.
    row = image.rows[0x4350]
    require(row.op == "MOV32mr" and row.text == "mov dword ptr [rbp - 0x30], eax"
            and image.rows[0x3bb4].text.startswith("mov dword ptr [rbp - 0x30],"), "extra store")
    graphs = Counter()
    without = 0
    for p, pred in schedule(image, backwards, observe_cells=True).items():
        if not isinstance(p, int):
            continue
        blocked = {q for q in pred if cell_barrier(image, q)}
        without += prefix(pred, blocked, start=image.before[p])[2] == "effects@42a3"
        if prefix(pred, blocked - {0x4350}, start=image.before[p])[2] == "effects@42a3":
            graphs[frozenset((q, pred[q]) for q in walk([0x42a8], pred))] += 1
    sizes = [(len(g), sum(len(q) for _, q in g), n) for g, n in graphs.items()]
    print("reverse" if backwards else "normal", "42a8 exposure", without, "then",
          sum(graphs.values()), sizes, "fresh", sum((p+e)*n for p, e, n in sizes),
          "distinct", sum(p+e for p, e, _ in sizes))


def debug(image):
    require(image.shapes[CALL] == ("cell-adjacent", LOAD, image.cell) and
            image.tls == ["0x14000c540", "0x14000c510"], "Debug seed")
    _, final = image.graph(DEBUG_MAIN)
    live = walk([LOAD], final)
    blocked = {p for p in live if cell_barrier(image, p)}
    require(blocked == {PARSER, 0x3b90, 0x41a2, 0x41f0}, "unproved effects")
    require(len({(q, p) for p in live for q in final[p]}) == 314, "edge multiplicity")
    for backwards in (False, True):
        frame_repeats(image, backwards)
        stages = schedule(image, backwards)
        for name, pred in stages.items():
            loop = walk([PARSER], pred)
            present = walk([PARSER], final) & pred.keys()
            calls = {p for p in present if image.rows[p].op.startswith("CALL")}
            full = prefix(pred, set(), 1024, 1024)
            measured_shape = prefix(pred, blocked)
            require(measured_shape == prefix(pred, blocked, 1024, 1024) ==
                    (24, 23, "effects@42a3"), "earliest barrier")
            print("reverse" if backwards else "normal", name, len(pred), "main",
                  len(present), "present", (len(loop), sum(len(pred[p]) for p in loop)),
                  "to parser", len(pred[JOIN]), "parents", len(calls), "calls",
                  full[:2], "slice", measured_shape, "prefix")
        if not backwards:
            settled = stages["settled"]
            early = stages["attempt"]
            require(set(early[JOIN]) == {0x3bbb, 0x4277, *range(0x3e85, 0x40f6, 48)} and
                    prefix(early, set()) == (195, 209, "caller-required") and
                    len(walk([PARSER], early)) == 184 and len(early) == 359, "attempt")
            extra = (walk([PARSER], final) & early.keys()) - walk([PARSER], early)
            require(extra == {p for p in early if 0x3c50 <= p <= 0x3c70} and len(extra) == 8,
                    "pending size branch")
            require(set(final[JOIN]) - set(stages["drained"][JOIN]) == {0x4280, 0x4282},
                    "color return")
            print("pending arms", hexes(sorted(set(stages["drained"][JOIN]) - set(early[JOIN]))))
    require(prefix(final, set(), 1024, 1024) == (282, 318, "caller-required"), "final slice")
    for limits in ((256, 256), (256, 1024), (1024, 256), (1024, 1024)):
        print("structure only", limits, prefix(settled, set(), *limits))
    for supplied in (set(), {PARSER}, {PARSER, 0x41a2, 0x41f0}, blocked):
        print("hypothetical effects", hexes(sorted(supplied)),
              prefix(settled, blocked - supplied, 1024, 1024))


def cell_groups(image):
    """Per-body structural prefixes, retaining multiplicity and unknown frontiers."""
    for entry in sorted(set(image.owners.values())):
        members = [(p, src) for p, (kind, src, _) in image.shapes.items()
                   if image.owners[p] == entry and kind.startswith("cell")]
        if not members:
            continue
        edges, pred = image.graph(entry)
        slices = [walk([src], pred) for _, src in members]
        union = set().union(*slices)
        require(all(p in edges for p, _ in members), "missing demand")
        if image.name == "Debug":
            require(all(pred[p] == (src,) for p, src in members), "load bypass")
        yield entry, members, slices, {p: pred[p] for p in union}


def cell_graph(image, entry, members, pred):
    # A local prefix cannot certify its callers, PE entry or pre-entry TLS.
    cuts = {p: UNKNOWN for p in pred if p == entry or cell_barrier(image, p)}
    # Memory CALL reads *before* its own effects. A distinct point avoids
    # removing those effects if this call also belongs to a later prefix.
    graph = dict(pred)
    for p, src in members:
        if p == src:
            graph[-p] = pred[p]
    return Graph(graph, cuts), tuple(-p if p == src else src for p, src in members)


def cells(image):
    totals = Counter()
    for entry, members, slices, pred in cell_groups(image):
        charges = [(len(s), sum(len(pred[p]) for p in s)) for s in slices]
        positions, edges = map(sum, zip(*charges))
        unique = len(pred), sum(map(len, pred.values()))
        cell_calls = {p for p, _ in members}
        dependent = sum(bool(s & (cell_calls - {src}))
                        for (_, src), s in zip(members, slices, strict=True))
        crossed = sum(p > 256 or e > 256 for p, e in charges)
        totals.update(sites=len(slices), positions=positions, edges=edges, union_p=unique[0],
                      union_e=unique[1], beyond=crossed, earlier_cell=dependent)
        print(image.name, hex(entry), len(members), (positions, edges), unique, crossed,
              dependent, len(image.frontiers[entry]))
    print(image.name, dict(totals))


# The witness for the first call is independent of any reload. The later
# witnesses depend on their predecessors in program order, never vice versa.
FIRST, SAVE, SOURCE = 0x174dd, 0x174d8, 0x174d1
SLOT = Target("iat", 0x253b0)


def frame(image, entry, edges, pred):
    """Conditional on each executed ordinary CALL actually resuming correctly.

    This whole-slice audit may see later instructions. Independently check the
    first trip with its backedges cut. Neither result witnesses a guest return.
    """
    rows = image.rows
    scope = walk([SOURCE], pred)
    first = walk([entry], {p: qs if p != SOURCE else () for p, qs in edges.items()}) & scope
    # Returning through the checked CALL establishes the floor even on
    # the first trip. SUB by itself cannot establish usable storage.
    require(SOURCE in first and SOURCE not in walk([entry], {**edges, 0x17458: ()}) and
            rows[0x17458].op == "CALL64pcrel32" and
            all(rows[p].op != "CALL64r" for p in first), "unproved stack floor")
    allowed = {"ADD64rr", "CALL64pcrel32", "CALL64r", "CMP32ri8", "CMP8i8",
               "JCC_1", "JCC_4", "JMP64r", "JMP_4", "LEA64r", "MOV32mi",
               "MOV32mr", "MOV32rr", "MOV64mr", "MOV64rm", "MOV64rr",
               "MOVSX64rm32", "MOVZX32rm8", "MOVZX32rr8", "NOOPW", "PUSH64r",
               "SUB32ri8", "SUB64ri8", "TEST32rr", "XOR32rr"}
    depth = {entry: 0}
    pending = [entry]
    while pending:
        p = pending.pop()
        r, offset = rows[p], depth[p]
        require(r.op in allowed, ("unmodeled instruction", hex(p)))
        if r.op == "PUSH64r":
            offset += 8
        elif r.op == "SUB64ri8" and r.text == "sub rsp, 0x58":
            offset += 88
        else:
            require(r.text.split(" ", 1)[-1].split(",")[0] not in aliases("rsp") and
                    not set(re.findall(r"=(\w+)", r.effects.lower())) & aliases("rsp"),
                    ("RSP clobber", hex(p)))
        for q in edges[p]:
            if q in scope:
                if q not in depth:
                    depth[q] = offset
                    pending.append(q)
                require(depth[q] == offset, ("conflicting RSP", hex(q)))
    require(depth.keys() == scope and depth[0x17458] == depth[SOURCE] == 152 and
            all(depth[p] == 152 for p in scope if rows[p].op.startswith("CALL")),
            "depth agreement")
    # Cross-check the contract at this pin. The certification of the
    # declaration and separate process backing remain explicit premises.
    signature = (ROOT / "runtime/include/forge/service_signature.h").read_text()
    declaration = signature.split("auto crtStricmp = ", 1)[1].split(";", 1)[0]
    require("withReturningEffects(" in declaration and
            "bind<Value::I32, nullableString, nullableString>" in declaration and
            '"msvcrt.dll", "_stricmp"' in declaration and "Requirement::Process" in declaration and
            "ReturningEffects::ReadOnlyInputsExceptErrno" in declaration, "catalogue drift")
    require(service_preserves(56, depth[SOURCE], 2, bound=True, returns=True,
                              callback=False, effects="errno", errno_separate=True), "save alias")
    return (len(first), sum(q in first for p in first for q in edges[p]),
            len(scope), sum(len(pred[p]) for p in scope))


def spill(rows, incoming, calls):
    """One constant-depth interval. No address, stride, service or table oracle.

    Extract a single reaching definition. Unlisted effects, other stores,
    multiple predecessors or a missing ground fail this narrow experiment.
    An external binder and returning-effect evidence are still required.
    """
    gpr = r"r(?:[abcd]x|si|di|bp|[89]|1[0-5])"
    memory = r"qword ptr \[rsp \+ (0x[0-9a-f]+)\]"

    def prior(p):
        require(len(incoming[p]) == 1, ("non-unique predecessor", hex(p)))
        return incoming[p][0]

    loads = tuple(prior(c) for c in calls)
    offsets = set()
    for q, c in zip(loads, calls, strict=True):
        row = rows[q]
        match = re.fullmatch(rf"mov ({gpr}), {memory}", row.text)
        require(match and row.op == "MOV64rm" and row.after == c and
                rows[c].op == "CALL64r" and rows[c].text == "call " + match[1], "reload")
        offsets.add(int(match[2], 16))
    require(len(offsets) == 1, "disagreeing coordinates")

    pred, seeds, crossed = {}, set(), set()
    work = list(calls)
    while work:
        p = work.pop()
        if p in pred:
            continue
        q = prior(p)
        pred[p] = (q,)
        row = rows[q]
        if row.writes:
            store = re.fullmatch(rf"mov {memory}, ({gpr})", row.text)
            require(store and row.op == "MOV64mr" and int(store[1], 16) in offsets,
                    ("unknown or partial store", hex(q)))
            src = prior(q)
            load = rows[src]
            require(load.op == "MOV64rm" and load.rip is not None and load.after == q
                    and not load.writes and load.text.startswith(f"mov {store[2]}, qword ptr [rip ")
                    and row.after == p and rows[p].op == "CALL64r"
                    and rows[p].text == "call " + store[2], "source")
            seeds.add((src, q, p, load.rip, int(store[1], 16)))
            pred[src], pred[q] = (), (src,)
            continue
        if row.op == "CALL64r":
            crossed.add(q)
        else:
            require(row.op in {"TEST32rr", "JCC_1", "JCC_4", "MOV64rm", "LEA64r"}
                    and not row.text.startswith(("mov rsp,", "lea rsp,")), hex(q))
        work.append(q)
    require(len(seeds) == 1, "no unique reaching definition")
    seed, = seeds
    require(crossed <= {seed[2], *calls}, "unknown callee")
    require(walk([seed[0]], reverse(pred)) == pred.keys(), "ungrounded demand")
    return pred, loads, seed


def corridor(image):
    # Check the whole recorded interval, including all switch entries and
    # external explicit edges, before restricting the query to the saved value.
    old = json.loads((HERE.parent / "a2-rec2b/evidence/application.json").read_text())
    known = old["release_inventory"]
    start, end = int(known["begin"], 16), int(known["end_exclusive"], 16)
    rows = image.rows
    edges, pred = image.graph(start)
    entire = {p for p in rows if start <= p < end}
    require(image.ends[start] == end and len(entire) == known["instructions"] and
            not image.frontiers[start], "Release main")
    require({(p, q) for p, r in rows.items() if p not in entire
             for q in r.targets if q in entire} == {(0x13a9, start)}, "foreign origin")
    require({p: (len(edges[p]), len(set(edges[p]))) for p in edges if rows[p].op == "JMP64r"} ==
            {int(t["jump"], 16): (t["count"], t["distinct"]) for t in known["tables"]},
            "switch sizes")
    require(pred[0x174c0] == (0x17478,) and edges[0x17478][116] == 0x174c0,
            "switch origin")
    require(rows[0x13a9].op == "CALL64pcrel32" and
            frame(image, start, edges, pred) == (113, 135, 237, 273), "frame audit")
    calls = [p for p, (kind, _, _) in image.shapes.items() if kind == "frame-reload"]
    require([FIRST, *calls] == [int(x, 16) for x in known["rax_calls"]], "reload coverage")

    # Include even listed incoming edges from outside the entry-reachable subset.
    all_inputs = {p: [] for p in entire}
    for p in sorted(entire):
        for q in image.successors(p):
            if q in entire:
                all_inputs[q].append(p)
    graph, loads, seed = spill(rows, all_inputs, calls)
    require(seed == (SOURCE, SAVE, FIRST, SLOT.rva, 56), "unexpected save witness")
    require(image.shapes[FIRST] == ("iat-before-save", SOURCE, SLOT.rva)
            and service(image, FIRST) == ("msvcrt.dll", "_stricmp"), "first import")
    require(all(tuple(pred[p]) == graph[p] for p in graph if p != SOURCE),
            "input outside reachable graph")
    return graph, loads


def saved_graph(pred, missing=()):
    cuts = {SOURCE: exact(SLOT), **{p: UNKNOWN for p in missing}}
    return Graph(pred, cuts, ("Release", "same fresh invocation", "same origins",
                              "same service contract", SLOT, -96, 8))


def derive(image, pred, demands, order, stop=None):
    """Independent check on the supplied returning-effect premises in compare.py.

    Start with just the observed binding. Every other CALL is opaque until
    its own load has a proof. No future continuation can supply an identity.
    Each invocation starts over, including after a graph edit.
    """
    from model import Walker

    require(set(order) == set(demands), "incomplete order")
    missing = {image.rows[q].after for q in demands}
    if stop is not None:
        missing.add(stop)
    proofs = {}
    for _ in range(len(demands) + 1):
        changed = False
        for q in order:
            if q in proofs:
                continue
            solver = Walker(False)
            solver.begin(saved_graph(pred, missing))
            result = solver.query(q)
            if result.value == exact(SLOT):
                proofs[q] = result
                call = image.rows[q].after
                if call != stop:
                    missing.remove(call)
                changed = True
        if not changed:
            return proofs
    raise ValueError("unsettled dependencies")


def release(image):
    pred, demands = corridor(image)
    print("saved path", len(pred), "positions including final CALL")
    for stop, expected in ((FIRST, 0), (0x17901, 1), (None, 13)):
        proofs = derive(image, pred, demands, demands, stop)
        require(len(proofs) == expected and
                proofs == derive(image, pred, demands, demands[::-1], stop), "order")
        print("unknown effect", hex(stop) if stop else "-", "conditional identities",
              len(proofs), "of", len(demands))
        if stop is None:
            for q, r in proofs.items():
                print(hex(q), hex(image.rows[q].after), r.positions, r.edges, r.value == exact(SLOT))


if __name__ == "__main__":
    debug_image, release_image = Image("Debug"), Image("Release")
    debug(debug_image)
    cells(debug_image)
    cells(release_image)
    release(release_image)
