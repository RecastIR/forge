"""One byte-range question on an immutable graph. No Forge or guest execution."""

from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True, order=True)
class Target:
    kind: str       # 'iat' and 'guest' occupy different identity spaces
    rva: int


@dataclass(frozen=True)
class Answer:
    known: frozenset
    remainder: bool = False

    def closed(self, admitted):
        return bool(self.known) and not self.remainder and self.known <= admitted


UNKNOWN = Answer(frozenset(), True)


def exact(target):
    return Answer(frozenset((target,)))


@dataclass(frozen=True)
class Location:
    owner: tuple    # image version, or invocation, activation and allocation identity
    start: int
    size: int = 8

    def end(self):
        end = self.start + self.size
        if self.start < 0 or self.size <= 0 or end >= 1 << 64:
            raise ValueError("invalid byte interval")
        return end


def write_effect(location, store, value=None, *, backing_known=True):
    """Return None for identity transfer. An uncertain alias kills the old proof."""
    if store is None or not backing_known:
        return UNKNOWN
    end, limit = store.end(), location.end()
    if end <= location.start or limit <= store.start:
        return None
    if location == store and value is not None:
        return exact(value)
    return UNKNOWN


def service_preserves(displacement, depth, nargs, *, bound, returns, callback, effects,
                      errno_separate):
    """Only for a fresh, checked frame and an unchanged RSP on resumption."""
    if not bound or not returns or callback or nargs < 0:
        return False
    if effects != "read" and not (effects == "errno" and errno_separate):
        return False
    # Windows x64 push [-8,0), four home slots, then positional arguments.
    reserved = max(nargs, 4) * 8
    return reserved <= displacement and displacement + 8 <= depth <= 4096 - 40 - 8


def may_dispatch(answer, admitted, *, iat_overlap=False, bound=None):
    """A mixed/import set cannot be turned into guest dispatch on binding failure."""
    if not answer.closed(admitted):
        return False
    kinds = {t.kind for t in answer.known}
    if iat_overlap or "iat" in kinds:
        return iat_overlap and kinds == {"iat"} and answer.known == {bound}
    return bound is None and kinds == {"guest"}


@dataclass(frozen=True)
class Graph:
    # Exactly one location and revision per graph. Each point is either an explicit
    # definition/barrier or inherits the union from *all* incoming occurrences.
    pred: dict
    cuts: dict
    scope: tuple | None = None

    def __post_init__(self):
        object.__setattr__(self, "pred", MappingProxyType({p: tuple(q) for p, q in self.pred.items()}))
        object.__setattr__(self, "cuts", MappingProxyType(dict(self.cuts)))
        self.check()

    def check(self):
        """Reject a missing origin even if another arm has a good definition."""
        users = {p: [] for p in self.pred}
        if not self.cuts.keys() <= users.keys():
            raise ValueError("unlisted definition")
        for p, parents in self.pred.items():
            for q in parents:
                if q not in users:
                    raise ValueError("missing predecessor")
                if p not in self.cuts:
                    users[q].append(p)
        reached = set(self.cuts)
        work = list(reached)
        while work:
            for p in users[work.pop()]:
                if p not in reached:
                    work.append(p)
                    reached.add(p)
        if reached != self.pred.keys():
            raise ValueError("ungrounded graph")


@dataclass
class Cost:
    positions: int = 0
    edges: int = 0
    repeated: int = 0
    repeated_edges: int = 0
    hits: int = 0
    built: int = 0
    peak: int = 0
    invalidated: int = 0
    rechecks: int = 0
    fallback: int = 0
    validated: int = 0
    replaced: int = 0
    backlinks: int = 0

    @property
    def visits(self):
        return self.positions + self.edges

    @property
    def charged(self):
        # Also debit each diagnostic witness link and a put and retirement
        # for every retained result, including evictions and final disposal.
        return self.visits + self.backlinks + 2 * self.built


@dataclass(frozen=True)
class Result:
    value: Answer
    positions: int
    edges: int
    reason: str = ""


class Walker:
    """Reuse within one snapshot, optionally after checking an exact extension."""

    def __init__(self, shared, count_repeat=True, limit=256, last_only=False):
        self.shared, self.last_only = shared, last_only
        self.limit = limit
        self.cost = Cost()
        self.cache = {}
        self.seen = set() if count_repeat else None

    def _extension(self, new):
        old = self.graph
        if not old.scope or old.scope != new.scope or len(old.pred) >= len(new.pred):
            return False
        for p, parents in old.pred.items():
            self.cost.positions += 1
            self.cost.edges += len(parents)
            if self.seen is not None:
                self.cost.repeated += p in self.seen
                self.seen.add(p)
                for i, q in enumerate(parents):
                    key = (p, i, q)
                    self.cost.repeated_edges += key in self.seen
                    self.seen.add(key)
            if new.pred.get(p) != parents or new.cuts.get(p) != old.cuts.get(p):
                return False
        return True

    def begin(self, graph, verify=False):
        if verify and self.cache and self._extension(graph):
            self.cost.validated += len(self.cache)
            self.graph = graph
            return
        self.cost.invalidated += len(self.cache)
        self.cache.clear()
        self.graph = graph

    def _remember(self, nodes, result):
        if not nodes:
            return
        if self.last_only:
            # Retain only the answer at the last demand, for a linear chain.
            self.cost.replaced += len(self.cache)
            self.cache.clear()
            nodes = nodes[:1]
        for p in nodes:
            if len(self.cache) >= self.limit:
                break
            self.cache[p] = result
            self.cost.built += 1
        self.cost.peak = max(self.cost.peak, len(self.cache))

    def _blocked(self, start, p, parent, result):
        # Only the chain leading to this witness is known to fail.
        # Other visited branches may be clean.
        if self.last_only:
            self._remember([start], result)
            return
        bad = [p]
        while bad[-1] != start:
            bad.append(parent[bad[-1]])
            self.cost.backlinks += 1
        self._remember(bad[::-1], result)

    def query(self, start):
        result = self._visit(start, self.shared)
        if result.reason == "estimate":
            # An overlapping cache hit may double-charge. Use the original walk,
            # paying for both attempts, before declaring exhaustion.
            self.cost.fallback += 1
            result = self._visit(start, False)
        return result

    def _visit(self, start, share):
        cost, graph = self.cost, self.graph
        pending = [start]
        seen = {start}
        sources = set()
        positions = edges = 0
        shortcut = False
        fresh, parent = [], {}
        while pending:
            p = pending.pop()
            cost.positions += 1
            if self.seen is not None:
                cost.repeated += p in self.seen
                self.seen.add(p)

            hit = self.cache.get(p) if share else None
            if hit:
                cost.hits += 1
                shortcut = True
                positions += hit.positions
                edges += hit.edges
                if hit.value.remainder:
                    result = Result(UNKNOWN, positions, edges, "open")
                    self._blocked(start, p, parent, result)
                    return result
                sources.update(hit.value.known)
            else:
                positions += 1
                if share and (not self.last_only or p == start):
                    fresh.append(p)
                if p in graph.cuts:
                    fact = graph.cuts[p]
                    if fact.remainder or not fact.known:
                        result = Result(UNKNOWN, positions, edges, "open")
                        if share:
                            self._blocked(start, p, parent, result)
                        return result
                    sources.update(fact.known)
                else:
                    for index, q in enumerate(graph.pred[p]):
                        cost.edges += 1
                        if self.seen is not None:
                            occurrence = (p, index, q)
                            cost.repeated_edges += occurrence in self.seen
                            self.seen.add(occurrence)
                        edges += 1
                        if edges > self.limit:
                            break
                        if q not in seen:
                            if share and not self.last_only:
                                parent[q] = p
                            seen.add(q)
                            pending.append(q)

            if positions > self.limit or edges > self.limit:
                return Result(UNKNOWN, positions, edges, "estimate" if shortcut else "budget")

        if not sources:
            return Result(UNKNOWN, positions, edges, "open")
        result = Result(Answer(frozenset(sources)), positions, edges)
        if share and len(sources) == 1:
            # Each reached point is grounded. Its nonempty set of reaching
            # definitions is a subset of this singleton. The full slice cost
            # upper-bounds any such subquery, including a loop re-entry.
            self._remember(fresh, result)
        return result
