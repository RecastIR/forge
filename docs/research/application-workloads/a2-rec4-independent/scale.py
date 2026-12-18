"""Count the work of each strategy on one synthetic graph while one dimension varies.

Every position is provably clean, so all three strategies admit every demand. The comparison
is of work for the same answers. Counts are deterministic. Elapsed time and peak memory are
model observations for this script only and say nothing about compiler speed.
"""

import statistics
import sys
import time
import tracemalloc
from collections import defaultdict

LENGTH, DETOUR, TRIALS = 48, 4, 5
BASELINE = {"demands": 16, "shared": 24, "batches": 1}
SWEEP = [("demands", value) for value in (1, 4, 16, 64)] + \
        [("shared", value) for value in (1, 24, 47)] + \
        [("batches", value) for value in (0, 1, 8)]
COLUMNS = ("positions", "edges", "repeated", "retained", "invalidated", "rechecks", "admitted")


class Graph:
    """A shared chain with one loop, one private chain per demand, and late detours."""

    def __init__(self, demands, shared):
        self.preds, self.succs = defaultdict(list), defaultdict(list)
        self.count = 0
        chain = [self.node() for _ in range(shared)]
        for before, after in zip(chain, chain[1:]):
            self.edge(before, after)
        if shared > 2:
            self.edge(chain[-1], chain[len(chain) // 2])

        self.join = chain[len(chain) // 2] if shared > 1 else None
        self.sites = []
        for _ in range(demands):
            private = [chain[-1]] + [self.node() for _ in range(LENGTH - shared)]
            for before, after in zip(private, private[1:]):
                self.edge(before, after)
            self.sites.append(private[-1])
            if self.join is None:
                # Nothing but the entry is shared: a late edge lands in one private chain.
                self.join = private[len(private) // 2]

    def node(self):
        self.count += 1
        return self.count - 1

    def edge(self, before, after):
        self.preds[after].append(before)
        self.succs[before].append(after)

    def late(self):
        """A new clean path from the entry into the middle of the shared chain."""
        detour = [0] + [self.node() for _ in range(DETOUR)] + [self.join]
        for before, after in zip(detour, detour[1:]):
            self.edge(before, after)


def tally():
    return dict.fromkeys(COLUMNS, 0)


def per_site(graph, batches):
    """One whole-prefix walk per demand, repeated for each demand a late edge reaches."""
    work, visited = tally(), set()

    def walk(site):
        seen, stack = {site}, [site]
        while stack:
            for source in graph.preds[stack.pop()]:
                work["edges"] += 1
                if source not in seen:
                    seen.add(source)
                    stack.append(source)
        work["positions"] += len(seen)
        work["repeated"] += len(seen & visited)
        visited.update(seen)
        return seen

    prefixes = [walk(site) for site in graph.sites]
    for _ in range(batches):
        graph.late()
        for index, site in enumerate(graph.sites):
            if graph.join in prefixes[index]:
                # The site records nothing reusable. Its proof is lost and replayed.
                work["invalidated"] += 1
                work["rechecks"] += 1
                prefixes[index] = walk(site)
    work["admitted"] = len(prefixes)
    return work


def shared_facts(graph, batches):
    """One retained preservation fact per position, invalidated forward from a late edge."""
    work, facts, computed = tally(), {}, set()

    def prove(site):
        if site in facts:
            return facts[site]

        # Positions without a fact, predecessors first. A back edge marks the loop it closes.
        order, depth, looping = [], {site: 0}, set()
        stack = [(site, iter(graph.preds[site]))]
        while stack:
            node, sources = stack[-1]
            for source in sources:
                if source in facts:
                    continue
                if source not in depth:
                    depth[source] = len(stack)
                    stack.append((source, iter(graph.preds[source])))
                    break
                if depth[source] is not None:
                    looping.update(entry for entry, _ in stack[depth[source]:])
            else:
                depth[node] = None
                order.append(node)
                stack.pop()

        # A loop is assumed clean, then its members are confirmed once more.
        facts.update(dict.fromkeys(order, True))
        for members in (order, [node for node in order if node in looping]):
            for node in members:
                work["positions"] += 1
                work["edges"] += len(graph.preds[node])
                work["repeated"] += node in computed
                computed.add(node)
                facts[node] = all(facts[source] for source in graph.preds[node])
        return facts[site]

    admitted = sum(prove(site) for site in graph.sites)
    work["retained"] = len(facts)
    for _ in range(batches):
        graph.late()
        stack = [graph.join]
        while stack:
            node = stack.pop()
            if facts.pop(node, None) is not None:
                # Finding what a late edge invalidates is work of its own.
                work["invalidated"] += 1
                work["positions"] += 1
                work["edges"] += len(graph.succs[node])
                stack.extend(graph.succs[node])

        work["rechecks"] += len(graph.sites)
        admitted = sum(prove(site) for site in graph.sites)
        work["retained"] = max(work["retained"], len(facts))
    work["admitted"] = admitted
    return work


def finite_set(graph, batches):
    """One validated cell and one operand-shape check per demand. No prefix is walked."""
    work = tally()
    cell = {"validated": True}
    work["positions"], work["retained"] = 1, 1

    def check(site):
        # The load and its call: two positions and the edge between them.
        work["positions"] += 2
        work["edges"] += 1
        return cell["validated"]

    admitted = sum(check(site) for site in graph.sites)
    for _ in range(batches):
        graph.late()
        # A new edge cannot change the cell's storage. Each site rechecks only its own shape.
        work["rechecks"] += len(graph.sites)
        work["repeated"] += 2 * len(graph.sites)
        admitted = sum(check(site) for site in graph.sites)
    work["admitted"] = admitted
    return work


STRATEGIES = (("per-site", per_site), ("shared", shared_facts), ("finite set", finite_set))


def configurations():
    for dimension, value in SWEEP:
        yield dimension, {**BASELINE, dimension: value}


def run(strategy, setting):
    return strategy(Graph(setting["demands"], setting["shared"]), setting["batches"])


def main():
    timing = sys.argv[1:] == ["--timing"]
    if sys.argv[1:] and not timing:
        raise SystemExit("usage: scale.py [--timing]")

    extra = "\tmedian_microseconds\trange_microseconds\tpeak_kibibytes" if timing else ""
    print("varied\tdemands\tshared_positions\tlate_batches\tstrategy\t" + "\t".join(COLUMNS) +
          extra)
    for dimension, setting in configurations():
        results = {name: run(strategy, setting) for name, strategy in STRATEGIES}
        answers = {work["admitted"] for work in results.values()}
        if answers != {setting["demands"]}:
            raise SystemExit(f"strategies disagree at {setting}")

        observed = {}
        if timing:
            samples = defaultdict(list)
            for trial in range(TRIALS):
                # Alternate the order so no strategy always runs on a warm or cold heap.
                for name, strategy in STRATEGIES[::1 if trial % 2 == 0 else -1]:
                    graph = Graph(setting["demands"], setting["shared"])
                    started = time.perf_counter_ns()
                    strategy(graph, setting["batches"])
                    samples[name].append(time.perf_counter_ns() - started)
            for name, strategy in STRATEGIES:
                # The graph is the common input. Only the strategy's own allocations count.
                graph = Graph(setting["demands"], setting["shared"])
                tracemalloc.start()
                strategy(graph, setting["batches"])
                peak = tracemalloc.get_traced_memory()[1]
                tracemalloc.stop()
                observed[name] = (f"{statistics.median(samples[name]) / 1000:.0f}",
                                  f"{min(samples[name]) / 1000:.0f}-"
                                  f"{max(samples[name]) / 1000:.0f}", f"{peak / 1024:.0f}")

        for name, work in results.items():
            print(dimension, setting["demands"], setting["shared"], setting["batches"], name,
                  *(work[column] for column in COLUMNS), *observed.get(name, ()), sep="\t")


if __name__ == "__main__":
    main()
