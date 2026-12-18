"""Paired work counters and isolated model timings. Use a separate invocation per suite."""

from dataclasses import astuple, dataclass, fields
import gc
from statistics import median
import sys
from time import perf_counter_ns
import tracemalloc

from application import FIRST, SLOT, cell_graph, cell_groups, corridor, derive, saved_graph
from inventory import Image, require, walk
from model import Cost, Graph, Target, Walker, exact


@dataclass(frozen=True)
class Epoch:
    graph: Graph
    queries: tuple
    extension: bool = False


def synthetic(n, common, batches):
    """64 predecessor positions per load. Change one incoming arm per revision."""
    pred, cuts = {}, {}
    target = exact(Target("guest", 0x1000))

    def path(parent, length):
        for _ in range(length):
            p = len(pred)
            pred[p] = (parent,) if parent is not None else ()
            if parent is None:
                cuts[p] = target
            parent = p
        return parent

    top = path(None, common)
    demands = tuple(path(top, 65 - common) for _ in range(n))
    epochs = [Epoch(Graph(pred, cuts), demands)]
    for _ in range(batches):
        new = path(None, 1)
        pred[demands[0]] += (new,)
        epochs.append(Epoch(Graph(pred, cuts), demands))
    return [epochs]


def application():
    for config in ("Debug", "Release"):
        image = Image(config)
        groups = []
        for entry, members, _, pred in cell_groups(image):
            graph, queries = cell_graph(image, entry, members, pred)
            groups.append([Epoch(graph, queries)])
        yield config + "-cell", groups

    pred, loads = corridor(image)
    # Freeze equal effect inputs for the cost comparison. Independently check
    # their justification from the first binding, with all later calls opaque.
    require(tuple(derive(image, pred, loads, loads)) == loads, "ungrounded effect")
    require(not derive(image, pred, loads, loads, FIRST), "missing first effect")
    settled = Epoch(saved_graph(pred), loads)
    opaque = {FIRST, *(image.rows[q].after for q in loads)}
    yield "saved-gap", [[Epoch(saved_graph(pred, opaque), loads)]]
    yield "saved-fixed", [[settled, settled]]
    growing = []
    for load in loads:
        prefix = {q: pred[q] for q in walk([load], pred)}
        growing.append(Epoch(saved_graph(prefix), (load,), True))
    yield "saved-growing", [[*growing, settled]]
    # Separate the discovery cost when partition/revalidation is never reached.
    yield "saved-discovery", [growing]


def cases(suite):
    if suite == "app":
        yield from application()
        return
    n = int(suite)
    require(n in (1, 4, 13, 37), "unexpected size")
    if n == 13:
        # A sibling cannot normally reuse a single preceding demand. Check
        # nested queries separately with a different stride and guest source.
        chain = Graph({p: (p - 1,) if p else () for p in range(65)},
                      {0: exact(Target("guest", 0x1000))})
        yield "nested", [[Epoch(chain, tuple(range(4, 65, 5)))]]
    for common in (0, 32, 64):
        for late in (0, 1, 8, 9):
            yield f"{n}/{common}/{late}", synthetic(n, common, late)


def run(groups, mode, instrument, rebuild=False, collect=True):
    total = Cost()
    answers = []
    for group in groups:
        solver = Walker(mode != "fresh", instrument, last_only=mode in ("last", "checked"))
        asked = set()
        for epoch in group:
            graph = epoch.graph
            if rebuild:
                graph = Graph(graph.pred, graph.cuts, graph.scope)
            solver.begin(graph, verify=mode == "checked" and epoch.extension)
            for q in epoch.queries:
                solver.cost.rechecks += q in asked
                answer = solver.query(q).value
                if collect:
                    answers.append(answer)
            asked.update(epoch.queries)
        for field in fields(Cost):
            key = field.name
            a, b = getattr(total, key), getattr(solver.cost, key)
            setattr(total, key, max(a, b) if key == "peak" else a + b)
    return answers, total


def measure(name, groups, modes, rebuild):
    # No I/O, archive parsing, edge inference or diagnostic repetition sets
    # in the timed region. Include creation, misses, insertion and disposal.
    elapsed = {mode: [] for mode in modes}
    repeats = 5 if name.startswith("saved") else 1
    for index in range(8):
        for mode in (modes if index % 2 == 0 else modes[::-1]):
            start = perf_counter_ns()
            for _ in range(repeats):
                run(groups, mode, False, rebuild, collect=False)
            elapsed[mode].append((perf_counter_ns() - start) / (1000 * repeats))

    for mode in modes:
        gc.collect()
        tracemalloc.start()
        try:
            run(groups, mode, False, rebuild, collect=False)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        values = elapsed[mode]
        print(name, mode, "rebuild" if rebuild else "query",
              *(f"{t:.1f}" for t in (min(values), median(values), max(values))),
              peak, sep="\t")


def compare(suite, timing):
    if timing:
        print("case", "mode", "scope", "min_us", "median_us", "max_us", "peak_python_bytes", sep="\t")
    else:
        print("case", "mode", "asks", "closed", *(f.name for f in fields(Cost)), "visits",
              "charged", "input_positions", "input_edges", sep="\t")
    for name, groups in cases(suite):
        graphs = [e.graph for g in groups for e in g]
        points = sum(len(g.pred) for g in graphs)
        edges = sum(len(v) for g in graphs for v in g.pred.values())
        modes = ("fresh", "shared", "last")
        if name in ("saved-growing", "saved-discovery"):
            modes += ("checked",)
        expected = None
        for mode in modes:
            answers, cost = run(groups, mode, True)
            if expected is None:
                expected = answers
            require(answers == expected, ("disagreement", name, mode))
            require(run(groups, mode, False, True)[0] == expected, ("rebuilt", name, mode))
            if name.endswith(("-cell", "-gap")):
                require(all(a.remainder for a in answers), name)
            else:
                target = SLOT if name.startswith("saved") else Target("guest", 0x1000)
                require(all(a == exact(target) for a in answers), name)
            if not timing:
                print(name, mode, len(answers), sum(not a.remainder for a in answers),
                      *astuple(cost), cost.visits, cost.charged, points, edges, sep="\t")
        if timing:
            measure(name, groups, modes, False)
            measure(name, groups, modes, True)


if __name__ == "__main__":
    require(len(sys.argv) == 3 and sys.argv[1] in ("work", "time"),
            "compare.py work|time app|1|4|13|37")
    compare(sys.argv[2], sys.argv[1] == "time")
