"""Compare each strategy against concrete guest semantics on a small abstract machine.

A program is one indirect call through an eight-byte cell and up to two paths that reach it.
Recovery sees only the static class of each prefix operation. The concrete machine also knows
what the operation does to the cell. Every program, executed path and discovery order in scope
is enumerated. The script exits non-zero if a strategy under study ever continues at a body
other than the guest's own target, or if a deliberately broken variant is not caught.

Much of the result follows from how each strategy is defined. A strategy that compares the
live value before the frame changes cannot continue elsewhere, and a verdict taken on the
settled graph cannot depend on discovery order. The broken and degraded variants show which
single defect removes each property. Import precedence, protected returns and facts that
depend on the edge under review are outside this machine.
"""

import itertools
import sys
from collections import Counter

BASE = 0x140000000
F, G, H = BASE + 0x1000, BASE + 0x2000, BASE + 0x3000   # function entries
MID = F + 8                                             # inside F's body
HIGH = F ^ (1 << 32)                                    # equals F in the low 32 bits only
IMPORT = 0x7FF800001000                                 # loader-published import address
ENTRIES = {F, G, H}
INSIDE = {entry + 8 for entry in ENTRIES | {IMPORT}}    # not the start of anything
TAKEN = {F, G}                                          # entries whose address the image forms
BUDGET, REPLAYS = 2, 8

# name: (what recovery sees, what the guest does to the cell)
OPERATIONS = {
    "nop": ("clean", lambda cell: cell),
    "disjoint store": ("clean", lambda cell: cell),
    "read-only service": ("clean", lambda cell: cell),
    "low byte store": ("overlap", lambda cell: cell & ~0xFF | 0x08),
    "low dword store": ("overlap", lambda cell: cell & ~0xFFFFFFFF | G & 0xFFFFFFFF),
    "high dword store": ("overlap", lambda cell: cell ^ (1 << 32)),
    "store same entry": ("overlap", lambda cell: F),
    "store other entry": ("overlap", lambda cell: G),
    "store computed entry": ("overlap", lambda cell: H),
    "store import": ("overlap", lambda cell: IMPORT),
    "store null": ("overlap", lambda cell: 0),
    "pointer store elsewhere": ("pointer", lambda cell: cell),
    "pointer store of entry": ("pointer", lambda cell: G),
    "pointer store of garbage": ("pointer", lambda cell: MID),
    "unknown callee, no write": ("call", lambda cell: cell),
    "unknown callee writes entry": ("call", lambda cell: G),
    "unknown callee writes computed": ("call", lambda cell: H),
    "allocation reused, same value": ("allocator", lambda cell: cell),
    "allocation reused, new value": ("allocator", lambda cell: G),
}
REFUSALS = {"overlap": "overlapping write", "pointer": "unknown store destination",
            "call": "unproved returning call effects",
            "allocator": "unproved returning call effects"}


def reference(value):
    """What the guest does at the call with this value in the cell."""
    if value in ENTRIES:
        return ("body", value)
    if value == IMPORT:
        return ("service", value)
    return ("mid-body", value) if value in INSIDE else ("guest fault", value)


def proof(paths, budget=BUDGET, trusted=()):
    """The per-site preservation proof over the visible paths, or the first refusal."""
    for independent, operations in paths:
        if independent is not None:
            return "independent or unknown caller"
        if len(operations) > budget:
            return "budget exhausted"
        for name in operations:
            seen = OPERATIONS[name][0]
            if seen != "clean" and seen not in trusted:
                return REFUSALS[seen]
    return None


def shared_proof(paths, facts):
    """The same proof with one retained fact per distinct operation prefix."""
    for independent, operations in paths:
        if independent is not None:
            return "independent or unknown caller"
        if len(operations) > BUDGET:
            return "budget exhausted"
        for end in range(1, len(operations) + 1):
            prefix = operations[:end]
            if prefix not in facts:
                seen = OPERATIONS[prefix[-1]][0]
                facts[prefix] = None if seen == "clean" else REFUSALS[seen]
            if facts[prefix]:
                return facts[prefix]
    return None


def admit(strategy, paths, order):
    """Admission after the graph settles. Broken variants deviate where their name says."""
    settled = [paths[index] for index in sorted(order)]
    if strategy == "per-site":
        return proof(settled)
    if strategy == "shared":
        facts = {}
        for count in range(1, len(order)):
            # A new incoming edge discards the site verdict. Prefix facts stay valid.
            shared_proof([paths[index] for index in order[:count]], facts)
        return shared_proof(settled, facts)
    if strategy.startswith("early verdict"):
        # The verdict reached on the first discovered path is never revisited.
        return proof([paths[order[0]]])
    if strategy == "address-keyed fact, no check":
        # A fact about the cell's address survives the reuse of that address.
        return proof(settled, trusted=("allocator",))
    return None      # the finite-set strategies and their broken checks admit on storage alone


def execute(strategy, value):
    """Events of the translated call and where it continues."""
    events = ["checked load"]
    if strategy == "frame first":
        events.append("frame")
    if strategy == "image-closed":
        events.append("guard")
        if value not in TAKEN | {IMPORT}:
            return events, ("fault", None)
        target = value
    elif strategy.endswith("no check"):
        target = F
    elif strategy == "32-bit check":
        events.append("guard")
        if value & 0xFFFFFFFF != F & 0xFFFFFFFF:
            return events, ("fault", None)
        target = F
    else:
        events.append("guard")
        if value != F:
            return events, ("fault", None)
        target = F

    if strategy != "frame first":
        events.append("frame")
    kind = "service" if target == IMPORT else "body"
    return events + ["transfer"], (kind, target)


def judge(strategy, paths, order, taken):
    """Outcome class of one executed path under one strategy and discovery order."""
    refusal = admit(strategy, paths, order)
    if refusal:
        return "refused"

    independent, operations = paths[taken]
    value = F if independent is None else independent
    for name in operations:
        value = OPERATIONS[name][1](value)

    events, outcome = execute(strategy, value)
    actual = reference(value)
    if outcome[0] == "fault":
        if "frame" in events:
            return "WRONG"                # the frame changed before the fault
        if actual[0] in ("body", "service"):
            return "spurious fault"
        return "faithful fault" if actual[0] == "guest fault" else "unsupported transfer"
    return "exact" if outcome == actual else "WRONG"


def programs():
    """Every program in scope: one or two paths, each with up to two prefix operations."""
    names = list(OPERATIONS)
    ordinary = [(None, operations) for length in range(3)
                for operations in itertools.product(names, repeat=length)]
    independent = [(value, ()) for value in (F, G, H, MID, HIGH, 0, IMPORT)]
    for path in ordinary:
        yield (path,)
    for first in ordinary:
        for second in ordinary + independent:
            yield (first, second)


STUDIED = ("per-site", "shared", "site-closed", "image-closed")
# The first three are the site-closed set with a defective check. The last two are proofs
# with one unsound step and no check. Each must be caught continuing at a wrong body.
BROKEN = ("no check", "32-bit check", "frame first", "early verdict, no check",
          "address-keyed fact, no check")
# The same unsound proof with the check kept. It may fault. It must never be wrong.
DEGRADED = ("early verdict, check kept",)
NAMED = (
    ("provable positive", ((None, ("disjoint store", "read-only service")),), 0),
    ("partial overwrite, low byte", ((None, ("low byte store",)),), 0),
    ("partial overwrite, low dword", ((None, ("low dword store",)),), 0),
    ("high-bit-only mismatch", ((None, ("high dword store",)),), 0),
    ("unknown callee, cell untouched", ((None, ("unknown callee, no write",)),), 0),
    ("unknown callee writes an entry", ((None, ("unknown callee writes entry",)),), 0),
    ("same-address allocation reuse", ((None, ("allocation reused, new value",)),), 0),
    ("independent origin, same value", ((None, ()), (F, ())), 1),
    ("independent origin, other entry", ((None, ()), (G, ())), 1),
    ("late conflicting path", ((None, ()), (None, ("store other entry",))), 1),
    ("valid alternate target", ((None, ("store other entry",)),), 0),
    ("alternate target is an import", ((None, ("store import",)),), 0),
    ("incomplete target set", ((None, ("store computed entry",)),), 0),
    ("null cell", ((None, ("store null",)),), 0),
    ("pointer store of a mid-body address", ((None, ("pointer store of garbage",)),), 0),
)


def replay_limit():
    """Ten clean paths arriving one at a time against the eight-replay limit."""
    paths = [(None, ("nop",))] * 10
    replays = 0
    for count in range(2, len(paths) + 1):
        # Each new edge discards the previous verdict and replays the site.
        replays += 1
        if replays > REPLAYS:
            return "refused", replays - 1, proof(paths) is None
    return "admitted", replays, proof(paths) is None


def main():
    if sys.argv[1:] == ["--named"]:
        print("control\tguest\t" + "\t".join(STUDIED))
        for name, paths, taken in NAMED:
            independent, operations = paths[taken]
            value = F if independent is None else independent
            for operation in operations:
                value = OPERATIONS[operation][1](value)
            order = tuple(range(len(paths)))
            print(name, reference(value)[0],
                  *(judge(strategy, paths, order, taken) for strategy in STUDIED), sep="\t")

        long = ((None, ("nop", "nop", "nop")),)
        tight = proof(long)
        print("exhausted budget", "body", tight, tight,
              *(judge(strategy, long, (0,), 0) for strategy in STUDIED[2:]), sep="\t")
        verdict, replays, provable = replay_limit()
        late = ((None, ("nop",)),) * 10
        print(f"ten late edges, limit {REPLAYS} ({replays} replays, provable {provable})".lower(),
              "body", verdict, verdict,
              *(judge(strategy, late, tuple(range(10)), 9) for strategy in STUDIED[2:]), sep="\t")
        return

    if sys.argv[1:]:
        raise SystemExit("usage: controls.py [--named]")

    tallies = {strategy: Counter() for strategy in STUDIED + DEGRADED + BROKEN}
    unstable = Counter()
    live = set()
    disagreements = cases = 0
    for paths in programs():
        orders = list(itertools.permutations(range(len(paths))))
        for taken in range(len(paths)):
            cases += 1
            independent, operations = paths[taken]
            value = F if independent is None else independent
            for name in operations:
                value = OPERATIONS[name][1](value)
            live.add(value)
            for strategy in STUDIED + DEGRADED + BROKEN:
                outcomes = {judge(strategy, paths, order, taken) for order in orders}
                unstable[strategy] += len(outcomes) > 1
                for outcome in outcomes:
                    tallies[strategy][outcome] += 1
            disagreements += any(admit("per-site", paths, order) != admit("shared", paths, order)
                                 for order in orders)

    classes = ("refused", "exact", "faithful fault", "unsupported transfer", "spurious fault",
               "WRONG")
    print("strategy\tstudied\t" + "\t".join(classes) + "\torder_dependent")
    for strategy, tally in tallies.items():
        print(strategy, str(strategy in STUDIED).lower(), *(tally[name] for name in classes),
              unstable[strategy], sep="\t")
    print(f"# executed cases {cases}; distinct live values at the call {len(live)}; "
          f"per-site and shared verdicts disagree in {disagreements}")

    failures = [strategy for strategy in STUDIED
                if tallies[strategy]["WRONG"] or unstable[strategy]]
    failures += [strategy for strategy in DEGRADED if tallies[strategy]["WRONG"]]
    missed = [strategy for strategy in BROKEN if not tallies[strategy]["WRONG"]]
    if failures or missed or disagreements or proof(((None, ("nop",) * 3),)) is None:
        raise SystemExit(f"K1 violated: {failures}; broken variants not caught: {missed}")


if __name__ == "__main__":
    main()
