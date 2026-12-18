"""Synthetic contracts, a forward oracle and counterfactual edits of public rows."""

from copy import copy
from dataclasses import replace
from itertools import product
import unittest

from application import FIRST, SAVE, SLOT, SOURCE, corridor, derive, spill
from inventory import Image, ROOT, Row
from model import (Answer, Graph, Location, Target, UNKNOWN, Walker, exact, may_dispatch,
                   service_preserves, write_effect)

A, B = Target("guest", 0x1000), Target("guest", 0x1200)
LEGAL = {A, B}  # Two synthetic, immutable, compatible and independently admitted entries.


def solve(graph, point, shared=True):
    solver = Walker(shared)
    solver.begin(graph)
    return solver.query(point)


def forward(pred, roots):
    """Independent powerset least fixed point, including a marker for unknown."""
    facts = {p: set() for p in pred}
    for p, value in roots.items():
        facts[p].add(value)
    for _ in range(len(pred)):
        for p, parents in pred.items():
            for q in parents:
                facts[p].update(facts[q])
    return {p: UNKNOWN if None in s else Answer(frozenset(s)) for p, s in facts.items() if s}


def events(live, allowed, *, table=None, slot=None, faults=(), terminal=False):
    """Symbolic event order. Stops at the first failing obligation."""
    steps = []
    if table is not None:
        steps.append(("extent", table))
    steps.append(("load64", True))
    if slot is not None:
        steps.append(("expected64", True))
        allowed = {slot}
    steps += [("guard64", live in allowed), ("frame", True), ("push", True), ("callee", True)]
    if not terminal:
        steps += [(stage, True) for stage in ("rsp", "return-mark-and-va", "pop", "nonvolatile",
                                               "resume")]
    seen = []
    for stage, ok in steps:
        seen.append(stage)
        if not ok or stage in faults:
            break
    return tuple(seen)


def settle(attempts):
    """Distinct candidate after each loss. A retry discards the whole attempt."""
    blocked = set()
    for site, before, after in attempts:
        if site in blocked or len(blocked) >= 8:
            return "refused", len(blocked)
        initial = solve(before, 1).value
        if not may_dispatch(initial, {A}):
            return "open", len(blocked)
        if solve(after, 1).value == initial:
            return "settled", len(blocked)
        blocked.add(site)
    return "retry", len(blocked)


class Proofs(unittest.TestCase):
    def test_forward_oracle(self):
        # All 256 predecessor combinations into two joins, including cycles.
        count = 0
        for a, b in product(range(16), repeat=2):
            pred = {0: (), 1: ()}
            for p, mask in enumerate((a, b), 2):
                pred[p] = tuple(q for q in range(4) if mask & (1 << q))
            for other in (A, B, None):
                expected = forward(pred, {0: A, 1: other})
                cuts = {0: exact(A), 1: exact(other) if other else UNKNOWN}
                if len(expected) < len(pred):
                    with self.assertRaises(ValueError):
                        Graph(pred, cuts)
                    continue
                graph = Graph(pred, cuts)
                count += 1
                for shared, last in ((False, False), (True, False), (True, True)):
                    for order in ((2, 3, 0, 1), (3, 2, 1, 0)):
                        engine = Walker(shared, last_only=last)
                        engine.begin(graph)
                        for p in order * 2:
                            self.assertEqual(engine.query(p).value, expected[p], (pred, p))
        self.assertEqual(count, 576)

    def test_recursion_and_origins(self):
        # A return edge must already have independent support to appear here.
        with self.assertRaisesRegex(ValueError, "ungrounded"):
            Graph({1: (2,), 2: (1,)}, {})
        with self.assertRaisesRegex(ValueError, "missing predecessor"):
            Graph({1: (0,)}, {})
        pred = {0: (), 1: (2, 0), 2: (1,)}
        self.assertEqual(solve(Graph(pred, {0: exact(A)}), 2).value, exact(A))
        graph = Graph({**pred, 1: (2, 0, 3), 3: ()}, {0: exact(A), 3: UNKNOWN})
        self.assertEqual(solve(graph, 2).value, UNKNOWN)

    def test_bytes_and_aliases(self):
        loc = Location(("invocation", 7), 128)
        self.assertEqual(write_effect(loc, loc, A), exact(A))
        self.assertEqual(write_effect(loc, loc, B), exact(B))
        self.assertEqual(write_effect(loc, None), UNKNOWN)
        self.assertEqual(write_effect(loc, replace(loc, owner=("invocation", 8)), A), UNKNOWN)
        self.assertEqual(write_effect(loc, replace(loc, start=0), backing_known=False), UNKNOWN)
        for n in (1, 2, 4, 8, 16):
            for delta in range(-n, 9):
                other = replace(loc, start=128 + delta, size=n)
                effect = write_effect(loc, other)
                self.assertEqual(effect, None if delta in (-n, 8) else UNKNOWN)
        for start in (-1, 2**64 - 7):
            with self.assertRaises(ValueError):
                write_effect(loc, replace(loc, start=start))

    def test_service(self):
        base = dict(displacement=56, depth=152, nargs=2, bound=True, returns=True,
                    callback=False, effects="errno", errno_separate=True)
        self.assertTrue(service_preserves(**base))
        self.assertTrue(service_preserves(**{**base, "displacement": 32, "nargs": 1}))
        for bad in (dict(displacement=-8), dict(displacement=31), dict(displacement=145),
                    dict(nargs=8), dict(bound=False), dict(returns=False), dict(callback=True),
                    dict(effects="unknown"), dict(errno_separate=False)):
            self.assertFalse(service_preserves(**{**base, **bad}), bad)

    def test_complete_set_and_ownership(self):
        level = {0: (), 1: (), 2: (0, 1)}
        pair = solve(Graph(level, {0: exact(A), 1: exact(B)}), 2).value
        self.assertTrue(may_dispatch(pair, LEGAL))
        self.assertFalse(may_dispatch(pair, {A}))
        self.assertFalse(may_dispatch(Answer(pair.known, True), LEGAL))
        self.assertFalse(may_dispatch(Answer(frozenset()), LEGAL))
        for base in (0x140000000, 0x143210000):
            va = base + B.rva
            self.assertEqual(events(va, {base + t.rva for t in LEGAL})[-1], "resume")
            self.assertEqual(events(va, {base + A.rva}), ("load64", "guard64"))
        self.assertFalse(may_dispatch(exact(A), LEGAL, iat_overlap=True))
        self.assertFalse(may_dispatch(exact(SLOT), {SLOT}, iat_overlap=True))
        self.assertFalse(may_dispatch(exact(SLOT), {SLOT}, iat_overlap=True,
                                      bound=Target("iat", SLOT.rva + 8)))
        self.assertTrue(may_dispatch(exact(SLOT), {SLOT}, iat_overlap=True, bound=SLOT))
        mixed = Answer(frozenset((SLOT, A)))
        self.assertFalse(may_dispatch(mixed, mixed.known, iat_overlap=True, bound=SLOT))

    def test_order(self):
        target = 0x140001000
        high = target ^ (1 << 32)
        self.assertEqual(events(high, {target}, table=False, faults={"load64"}), ("extent",))
        self.assertEqual(events(high, {target}, slot=target, faults={"load64"}), ("load64",))
        self.assertEqual(events(high, {}, slot=target, faults={"expected64"}),
                         ("load64", "expected64"))
        self.assertEqual(events(high, {}, slot=target, faults={"frame"}),
                         ("load64", "expected64", "guard64"))
        self.assertEqual(events(target, {target}, faults={"frame"})[-1], "frame")
        for failure in ("callee", "rsp", "return-mark-and-va", "nonvolatile"):
            self.assertEqual(events(target, {target}, faults={failure})[-1], failure)
        self.assertEqual(events(target, {}, slot=target, terminal=True)[-1], "callee")
        self.assertEqual(events(target, {}, slot=target)[-1], "resume")
        # Couple the model to the actual ordering at the pin, without compiling.
        lift = (ROOT / "compiler/src/lift/lift.cpp").read_text().split(
            "void Translator::lowerCall(", 1)[1]
        for token in ("checkedTableTarget(s", "memory.load(slotAddress, 64",
                      "ir.CreateICmpEQ(target, expected)", "ir.getInt64(guestBase + call.guest().rva)",
                      "memory.pushReturn(", "write(stackPointer", "lowerService(s", "emitTerminalReturn()",
                      "memory.popReturn(", "checkNonvolatiles("):
            self.assertIn(token, lift)
            lift = lift.split(token, 1)[1]

    def test_import_first(self):
        # Synthetic ordinary slot, its terminator and an aggregate-only tail.
        area = Location(("image",), 0x2000, 32)
        for rva in (0x1ff9, 0x2000, 0x2008, 0x2010, 0x201f, 0x2020):
            field = Location(area.owner, rva)
            overlap = write_effect(area, field) is not None
            self.assertEqual(may_dispatch(exact(A), LEGAL, iat_overlap=overlap), rva == 0x2020)
        source = (ROOT / "compiler/src/lift/recovery.cpp").read_text()
        flow = source.split("GroupDiscovery::localFlow(", 1)[1].split(
            "GroupDiscovery::validateAttempt(", 1)[0]
        for token in ("bindingsFor(call, slot).overlapsIat(field)", "return {};",
                      "adjacentPointerLoad(", "refusals.retries >=", "proveCell(",
                      "stageGuestTarget("):
            self.assertIn(token, flow)
            flow = flow.split(token, 1)[1]
        header = (ROOT / "compiler/src/lift/call_inputs.h").read_text()
        self.assertIn("unsigned maxRetries = 8;", header)

    def test_budget(self):
        for n in (255, 256, 257):
            chain = {p: (p-1,) if p else () for p in range(n)}
            fan = {0: (), 1: (0,) * n}
            for pred in (chain, fan):
                engine = Walker(True)
                engine.begin(Graph(pred, {0: exact(A)}))
                engine.query(max(pred) - 1)
                answer = engine.query(max(pred))
                self.assertEqual(answer.value, exact(A) if n <= 256 else UNKNOWN)
                self.assertEqual(answer.reason, "" if n <= 256 else "budget")
                self.assertLessEqual(engine.cost.peak, 256)
        engine = Walker(True, limit=3)
        engine.begin(Graph({0: (), 1: (0,), 2: (0, 1)}, {0: exact(A)}))
        engine.query(1)
        self.assertEqual(engine.query(2).value, exact(A))
        self.assertEqual(engine.cost.fallback, 1)

    def test_late_paths(self):
        scope = ("image", 1, "allocation", 7)
        graph = Graph({0: (), 1: (0,)}, {0: exact(A)}, scope)
        extension = Graph({**graph.pred, 2: (1,)}, graph.cuts, scope)
        late = Graph({0: (), 1: (0, 3), 2: (1,), 3: ()}, {0: exact(A), 3: UNKNOWN}, scope)
        for variant, expected in ((extension, exact(A)), (late, UNKNOWN),
                                  (replace(extension, cuts={0: exact(B)}), exact(B)),
                                  (replace(extension, scope=("image", 1, "allocation", 8)), exact(A)),
                                  (replace(graph, cuts={0: UNKNOWN}), UNKNOWN)):
            engine = Walker(True)
            engine.begin(graph)
            engine.query(1)
            engine.begin(variant, verify=True)
            self.assertEqual(engine.cost.invalidated, 0 if variant is extension else 2)
            self.assertEqual(engine.query(2 if 2 in variant.pred else 1).value, expected)
        losses = [(s, graph, late) for s in range(8)]
        self.assertEqual(settle(losses[:7] + [(8, graph, extension)]), ("settled", 7))
        self.assertEqual(settle(losses + [(8, graph, extension)]), ("refused", 8))
        self.assertEqual(settle(losses[:1] + [(0, graph, extension)]), ("refused", 1))
        self.assertEqual(settle([(0, late, graph)]), ("open", 0))
        self.assertEqual(settle([(0, graph, late)]), ("retry", 1))

    def test_recorded_edits(self):
        image = Image("Release")
        pred, loads = corridor(image)
        self.assertFalse(derive(image, pred, loads, loads[::-1], FIRST))
        for index, q in enumerate(loads):
            stop = image.rows[q].after
            proofs = derive(image, pred, loads, loads[::-1], stop)
            self.assertEqual(set(proofs), set(loads[:index + 1]))
        for p, edit in ((SAVE, dict(text="mov dword ptr [rsp + 0x38], eax")),
                        (SOURCE, dict(writes=True)), (0x178f2, dict(writes=True)),
                        (0x1740c, dict(text="sub rsp, 0x50")),
                        (0x13a9, dict(targets=(loads[0],))),
                        (0x174e1, dict(targets=(loads[1],)))):
            mutant = copy(image)
            mutant.rows = {**image.rows, p: replace(image.rows[p], **edit)}
            mutant.bodies = {}
            with self.subTest(p=hex(p)), self.assertRaises(ValueError):
                corridor(mutant)

    def test_different_spill(self):
        # Synthetic position IDs. These are decoded operands, never bytes to execute.
        def row(p, op, text, slot=None):
            return Row(p + 1, op, text, op == "MOV64mr", "", "", (), True, slot)

        rows = {
            0: row(0, "MOV64rm", "mov r10, qword ptr [rip + 0x3fff]", 0x4000),
            1: row(1, "MOV64mr", "mov qword ptr [rsp + 0x30], r10"),
            2: row(2, "CALL64r", "call r10"),
            3: row(3, "MOV64rm", "mov r11, qword ptr [rsp + 0x30]"),
            4: row(4, "CALL64r", "call r11"),
            5: row(5, "TEST32rr", "test eax, eax"),
            6: row(6, "MOV64rm", "mov rdx, qword ptr [rsp + 0x30]"),
            7: row(7, "CALL64r", "call rdx"),
        }
        pred = {p: (p - 1,) if p else () for p in rows}
        graph, loads, seed = spill(rows, pred, (7, 4))
        self.assertEqual((loads, seed), ((6, 3), (0, 1, 2, 0x4000, 48)))
        target = exact(Target("iat", seed[3]))
        self.assertEqual(solve(Graph(graph, {0: target, 4: UNKNOWN}), 6).value, UNKNOWN)
        self.assertEqual(solve(Graph(graph, {0: target}), 6).value, target)
        for change in (row(5, "CALL64r", "call r10"),
                       row(5, "MOV64mr", "mov qword ptr [r9], r10"),
                       row(5, "LEA64r", "lea rsp, [rsp + 0x8]")):
            with self.assertRaises(ValueError):
                spill({**rows, 5: change}, pred, (4, 7))
        with self.assertRaises(ValueError):
            spill(rows, {**pred, 6: (5, 0)}, (4, 7))


if __name__ == "__main__":
    unittest.main()
