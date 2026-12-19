"""Reduce exactly one settled notifying attempt. No filesystem or workload access."""
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "a2-rec5-release"))
from events import require, rows, settled


@dataclass(frozen=True)
class Point:
    caller: int
    pc: int
    cell: int
    target: int
    next_pc: int


def complete_return(events, target):
    # An unresolved nested call can resume discovery for diagnostics.
    # Count a normal path only with a clean scan of the whole recorded
    # dependency set. An inferred or as yet unscanned body stays unknown.
    complete = {rva: bool(returns) for rva, returns, valid in rows(events, "complete") if valid}
    children = defaultdict(set)
    for caller, callee in rows(events, "dependency"):
        children[caller].add(callee)
    seen, work = set(), [target]
    while work:
        current = work.pop()
        if current in seen:
            continue
        if current not in complete:
            return None
        seen.add(current)
        work.extend(children[current])
    return complete[target]


def checkpoint(group, events, point):
    p = point
    expected = (p.caller, p.pc, p.cell, p.target)

    def match(tag):
        sites = [r for r in rows(events, tag, p.caller) if r[1] == p.pc]
        require(sites in ([], [expected]), (tag, "unexpected caller, field, or candidate"))
        return bool(sites)

    candidate = match("candidate")
    checked = match("revalidated")
    published = [tuple(map(int, r[1:])) for r in group if r[0] == "checked"
                 and (int(r[1]), int(r[2])) == expected[:2]]
    require(len(published) <= 1 and bool(published) <= checked <= candidate, "site order")
    if checked:
        require((p.caller, p.pc, p.target) in rows(events, "admit"), "missing input edge")
    body = any(r[0] == "body" and int(r[1]) == p.target and int(r[2]) > 0 for r in group)
    complete = complete_return(events, p.target)
    require(complete is None or body, "body completion without partition")
    successor, normal = False, None
    if published:
        record, = published
        require(record[:6] == (*expected, p.next_pc, p.next_pc), "wrong continuation or target")
        fallthrough, decoded = record[6:]
        successor = bool(fallthrough and decoded)
        if complete is not None:
            require(bool(fallthrough) == complete and (not complete or successor),
                    "return evidence disagrees with continuation")
            normal = complete
    return dict(candidate=candidate, revalidated=checked, published=bool(published),
                nonempty_body=body, dependencies_complete=complete is not None,
                decoded_fallthrough=successor, normal_continuation=normal)


def saved(group, events, bindings, caller, sites, slot):
    def subset(tag):
        records = [r for r in rows(events, tag, caller) if r[1] in sites]
        selected = {r[1] for r in records}
        require(len(selected) == len(records) and all(r[2] == slot for r in records),
                "duplicate or wrong saved import " + tag)
        return selected

    bound, final = subset("bound"), subset("final")
    identity = ["msvcrt.dll", "_stricmp", "forge_rt_msvcrt_stricmp", "ReadOnlyInputsExceptErrno"]
    observed = [r for r in bindings if int(r[0]) == caller and int(r[1]) in sites]
    require(len(observed) == len(bound) and all(r[3:] == identity for r in observed),
            "wrong saved binding identity")

    published = set()
    for r in group:
        if r[0] != "resolved" or int(r[2]) != caller or int(r[3]) not in sites:
            continue
        pc = int(r[3])
        require(r[1] == "0" and int(r[4]) == slot and r[5:] == identity
                and pc not in published, "wrong import identity")
        published.add(pc)
    registers = [int(r[2]) for r in group if r[0] == "register" and int(r[1]) == caller
                 and int(r[2]) in sites and int(r[4]) == int(r[5]) == int(r[2]) + 2]
    require(sorted(registers) == sorted(published) and published <= final <= bound and
            final <= subset("proved"), "stale saved call")
    return [len(bound), len(final), len(published)]


def switches(group, events, caller, expected):
    staged = rows(events, "table", caller)
    published = [tuple(map(int, r[1:])) for r in group if r[0] == "switch" and int(r[1]) == caller]
    guards = rows(events, "guards", caller)
    partition = rows(events, "partition", caller)
    require(len(set(staged)) == len(staged) and set(staged) <= set(expected),
            "changed guard, default or ordered switch targets")
    require(guards in ([], [(caller, len(staged))]), "guard count")
    if partition or published:
        require(guards and len(partition) == 1 and sorted(staged) == sorted(published),
                "unchecked partition")
    return {hex(r[1]): dict(staged=r in staged, validated=bool(guards) and r in staged,
                            partitioned=r in published) for r in expected}


def summarize(report, trace, point, sites, slot, expected):
    attempts, events = settled(trace, report)
    # The plain report is just a byte-for-byte instrumentation control.
    # Derive every observation from the same logged replay.
    final = trace.split(b"@attempt 1\n")[-1]
    before, marker, after = final.partition(b"@settled 1\n")
    require(marker and after, "no settled report")
    bindings = [s.split() for s in before.decode("ascii").splitlines() if s[:1].isdigit()]
    group = [s.split() for s in after.decode("ascii").splitlines()]
    failures = [r[1:] for r in group if r[0] == "failure"]
    require(len(failures) < 2 and len([r for r in group if r[0] == "group"]) == 1, "observer group")
    return dict(attempt=attempts, refusal=failures[0] if failures else None,
                site=checkpoint(group, events, point),
                saved=saved(group, events, bindings, point.caller, sites, slot),
                switches=switches(group, events, point.caller, expected))
