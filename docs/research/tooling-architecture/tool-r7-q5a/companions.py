"""Monotone v1 supplement. Rebuild and verify the entire primary freeze first."""
from collections import Counter, defaultdict
from hashlib import sha256
import json

import behavior_cases
import import_calls
from origins import HERE, check, encode
import schedule


class Insertions:
    """Each extra lane is inside its primary driver. Keep every original edge."""
    def __init__(self, work):
        self.work = work
        self.primary = work.rows.copy()
        self.context = encode(work.context())
        self.supplement = defaultdict(list)
        self.baseline = work.index()

    def attach(self, lane, origin, kind, label, owner, **kwargs):
        check(origin in self.primary, origin)
        rid = self.work.add(lane, kind, label, owner, parent=origin, after=[origin], **kwargs)
        self.supplement[origin].append(rid)
        return rid

    def finish(self):
        w = self.work
        rows = {}
        joined = {}
        commands = Counter()
        for rid, row in self.primary.items():
            lane = row["identity"]["lane"]
            if lane in joined:
                request = row["request"]
                # Copy-on-write. The only change to an existing occurrence is
                # an additional predecessor, never a replacement or new outcome.
                row = dict(row, request=dict(request, after=[*request["after"], joined.pop(lane)]))
            rows[rid] = row
            for child in self.supplement.get(rid, []):
                extra = w.rows[child]
                check(set(extra["request"]["after"]) <= rows.keys(), ("supplement order", child))
                rows[child] = extra
                joined[lane] = child
                commands[extra["identity"]["lane"]] += int("argv" in extra["request"])
        check(not joined and rows.keys() == w.rows.keys(), "unclosed attachment")
        w.rows = rows
        w.tallies["extension"] = dict(primary=self.baseline["commitment"], inserted=len(rows)-len(self.primary),
                                      commands=dict(commands))
        w.finish()
        # Prove conservation after deriving the new slices and terminal policies.
        state = sha256(self.context + b"\n")
        for rid, row in self.primary.items():
            state.update(encode(row) + b"\n")
            expanded = w.rows[rid]
            if expanded is not row:
                edges = expanded["request"]["after"]
                original = dict(expanded, request=dict(expanded["request"], after=edges[:-1]))
                check(encode(original) == encode(row), rid)
        check(state.hexdigest() == self.baseline["commitment"], "changed primary obligations")
        return w


class Lane:
    def __init__(self, graph, preset, suite):
        self.graph = graph
        self.w = graph.work
        self.primary = preset + "/" + suite
        producer = self.w.lanes[self.primary]["producer"]
        self.lane = self.w.lane(preset, suite+"-calls", producer=producer)
        self.rows = [r for r in graph.primary.values() if r["identity"]["lane"] == self.primary]
        self.request = self.rows[0]["request"]
        self.fixture, = self.request["inputs"]["fixture"]

    def step(self, origin, kind, name, owner, *, outputs=(), **kwargs):
        index = self.w.positions[self.lane]
        files = [self.w.file(f"{self.lane}/{index}/{path}", raw) for path, raw in outputs]
        return self.graph.attach(self.lane, origin, kind, name, owner, files=files,
                                 cwd=self.request["cwd"], **kwargs)


def expand(folder, catalogue, profile):
    work = schedule.frozen(folder, catalogue, profile)
    if profile == "witness":
        return work
    extra = Insertions(work)
    behavior = behavior_cases.definitions(folder)
    for preset in ("dev", "sanitize"):
        for mode in ("codegen", "native", "differential"):
            behavior_cases.attach(Lane(extra, preset, mode), mode, behavior)
        import_calls.attach(Lane(extra, preset, "guest_imports"), folder)
    return extra.finish()


def summary(work):
    index = work.index()
    return dict(commitment=index["commitment"], occurrences=index["rows"], files=index["files"],
                bytes=index["synthetic_bytes"], lanes=index["lanes"], **work.tallies.get("extension", {}))


def frozen(folder, catalogue, profile):
    work = expand(folder, catalogue, profile)
    doc = json.loads((HERE / "supplement.json").read_bytes())
    check(encode(summary(work)) == encode(doc["profiles"][profile]), profile+" supplement")
    return work
