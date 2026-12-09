"""Rejection controls for passive managed-execution observation and trace replay."""

import copy
import re
import unittest

from execution_observation import native_returns, scenario_contract, validate_trace


FAULT = [2, 9, 0, 1, 1, 1, 2]
RETURNED = [1, 0, 42, 0, 0, 0, 0]
EXITED = [5, 0, 57, 0, 0, 0, 0]
PENDING = [0] * 7
BODIES = {1: "forge_process_entry", 2: "forge_guest_1020", 3: "forge_guest_1030"}
CHAIN = [dict(event="enter", activation=frame, parent=frame - 1, body=BODIES[frame], target=0)
         for frame in (1, 2, 3)]
CONTRACT = dict(
    schema="forge.execution-retirement-scenario.v3", root="direct",
    surviving={name: "entry" if body == 1 else "guest" for body, name in BODIES.items()},
    terminal_observation=dict(operation_body=BODIES[3], body=BODIES[3], activation=3, target=0),
    paths=dict(
        returned=CHAIN + [dict(event="return", activation=frame, body=BODIES[frame],
                               normal=2 if frame == 1 else 1,
                               result="expected" if frame == 1 else "pending") for frame in (3, 2, 1)],
        terminal=CHAIN + [dict(event="return", activation=frame, body=BODIES[frame],
                               normal=2 if frame == 1 else 0, result="expected") for frame in (3, 2, 1)]))
MODULE = """target triple = "arm64-apple-macosx11.0.0"

define internal i1 @forge_guest_1000(ptr %context, i1 %ok) {
entry:
  br i1 %ok, label %yes, label %no
yes:
  store i32 81, ptr %context
  ret i1 true
no:
  ret i1 false
}

define internal void @forge_process_entry(ptr initializes((96, 224), (352, 359)) %context) {
entry:
  %returned = call i1 @forge_guest_1000(ptr %context, i1 false)
  ret void
}
"""


def event(kind, **fields):
    if kind in ("admitted", "enter"):
        fields.setdefault("result", PENDING.copy())
    if kind == "enter":
        fields.setdefault("target", 0)
    return {"event": kind, "execution": 1, "invocation": 7, **fields}


def terminal_trace(result=FAULT, *, traced=True):
    events = [event("admitted")]
    if traced:
        events.extend(event("enter", activation=frame, parent=frame - 1, body=frame)
                      for frame in (1, 2, 3))
        pending = PENDING if result == RETURNED else result
        events.extend(event("return", activation=frame, body=frame,
                            normal=1 if result == RETURNED else 0, result=pending.copy())
                      for frame in (3, 2))
        events.append(event("return", activation=1, body=1, normal=2, result=result.copy()))
    events.append(event("boundary", result=result.copy()))
    count = 3 if traced else 0
    events.append(event("retired", result=result.copy(), entered=count, returned=count,
                        depth=count, active=0, routing=0, callback=0, stacks=0))
    return events


# Test-owned fixture roles deliberately do not import the implementation's role
# table. These small modules exercise the observer contract without an LLVM SDK.
FIXTURE_ROLES = {
    "direct": ("direct", "direct_b", "scalar_c"),
    "before_call": ("before_call", "direct_b", "scalar_c"),
    "indirect": ("indirect", "indirect_b", "scalar_c"),
    "runtime": ("runtime", "runtime_b", "runtime_c"),
    "runtime_then_fault": ("runtime_then_fault", "runtime_then_fault_b", "runtime_then_fault_c"),
    "callback": ("callback", "callback_b", "scalar_c", "later_initializer"),
    "repeat": ("repeat", "repeat_b", "repeat_c"),
    "repeat_down": ("repeat_down", "repeat_down_b", "repeat_down_c"),
    "exit_root": ("exit_root", "exit_b", "exit_c"),
}
EXPORTS = {name: 0x1000 + 0x100 * index for index, name in enumerate(sorted(
    {name for roles in FIXTURE_ROLES.values() for name in roles}))}
IMAGE_BASE = 0x140000000


def guest(symbol):
    return f"forge_guest_{EXPORTS[symbol]:x}"


def fixture_module(root, *, optimized=False, survivors=None):
    entry = "forge_process_entry"
    dispatcher = f"forge_initterm_{EXPORTS['callback_b'] + 8:x}"
    if root == "callback":
        chains = [[entry, guest(root), guest("callback_b"), dispatcher, guest(symbol) + "_initializer", guest(symbol)]
                  for symbol in ("scalar_c", "later_initializer")]
    else:
        chains = [[entry, *(guest(symbol) for symbol in FIXTURE_ROLES[root])]]
    surviving = set().union(*map(set, chains))
    if survivors is not None:
        if not optimized or not set(survivors) <= surviving:
            raise ValueError("test projection must select existing fixture bodies")
        surviving = set(survivors)
    elif optimized:
        surviving = {entry}
        if root == "callback":
            surviving.add(dispatcher)
        elif root in ("repeat", "repeat_down"):
            surviving.add(guest(root + "_b"))
    chains = [[name for name in chain if name in surviving] for chain in chains]
    edges = set().union(*(set(zip(chain, chain[1:])) for chain in chains))

    def call(callee, ordinal):
        if callee == dispatcher:
            return (f"  %provider = call i32 @forge_rt_msvcrt_initterm(ptr %context, i64 1, i64 2, "
                    f"i64 3, ptr null, ptr @{dispatcher})")
        if callee.endswith("_initializer"):
            return f"  call void @{callee}(ptr %context)"
        return f"  %call{ordinal} = call i1 @{callee}(ptr %context)"

    lines = []
    for name in sorted(surviving):
        boolean = bool(re.fullmatch(r"forge_guest_[0-9a-f]+", name))
        arguments = "ptr %context, i64 %target" if name == dispatcher else "ptr %context"
        lines += [f"define internal {'i1' if boolean else 'void'} @{name}({arguments}) {{", "entry:"]
        if name == dispatcher:
            lines += ["  switch i64 %target, label %unsupported [",
                      f"    i64 {IMAGE_BASE + EXPORTS['scalar_c']}, label %first",
                      f"    i64 {IMAGE_BASE + EXPORTS['later_initializer']}, label %later", "  ]"]
            for ordinal, (label, chain) in enumerate(zip(("first", "later"), chains)):
                lines.append(label + ":")
                offset = chain.index(dispatcher) + 1
                if offset < len(chain):
                    lines.append(call(chain[offset], ordinal))
                lines.append("  ret void")
            lines += ["unsupported:", "  ret void"]
        else:
            lines += [call(callee, ordinal) for ordinal, (caller, callee) in enumerate(sorted(edges)) if caller == name]
            lines.append("  ret i1 true" if boolean else "  ret void")
        lines += ["}", ""]
    return "\n".join(lines)


def fixture_contract(root, *, optimized=False, survivors=None):
    ir = fixture_module(root, optimized=optimized, survivors=survivors)
    _, bodies = native_returns(ir)
    contract = scenario_contract(root, EXPORTS, ir, bodies, optimized=optimized, image_base=IMAGE_BASE)
    return ir, bodies, contract


def scenario_trace(bodies, contract, result, *, plan=None):
    if plan is None:
        plan = contract["paths"]["returned" if result == RETURNED else "terminal"]
    ids = {name: body for body, name in bodies.items()}
    events, depth, maximum, count = [event("admitted")], 0, 0, 0
    for record in plan:
        fields = dict(record, body=ids[record["body"]])
        kind = fields.pop("event")
        if kind == "enter":
            depth += 1
            maximum = max(maximum, depth)
            count += 1
        else:
            depth -= 1
            # Observed outcomes come from this test's fixture semantics, never
            # from the contract's result selector or return discriminator.
            boolean = bool(re.fullmatch(r"forge_guest_[0-9a-f]+", record["body"]))
            fields["normal"] = int(result == RETURNED) if boolean else 2
            fields["result"] = (PENDING if result == RETURNED and record["body"] != "forge_process_entry" else result).copy()
        events.append(event(kind, **fields))
    events += [event("boundary", result=result.copy()),
               event("retired", result=result.copy(), entered=count, returned=count, depth=maximum,
                     active=0, routing=0, callback=0, stacks=0)]
    return events


class NativeObservationEdits(unittest.TestCase):
    def test_only_hooks_conversions_and_reviewed_summary_are_changed(self):
        observed, bodies = native_returns(MODULE)
        self.assertEqual(set(bodies.values()), {"forge_guest_1000", "forge_process_entry"})
        self.assertEqual(observed.count("call void @probe_native_enter"), 2)
        self.assertEqual(observed.count("call void @probe_native_return"), 3)
        stripped = "\n".join(line for line in observed.splitlines()
                             if not re.search(r"(?:call|declare) void @probe_native_", line))
        expected = MODULE.replace("initializes((96, 224), (352, 359)) ", "")
        # Attribute removal may leave horizontal whitespace, but instructions stay byte-identical.
        self.assertEqual(stripped.replace("ptr  %", "ptr %").strip(), expected.strip())

    def test_ssa_return_is_observed_without_replacing_the_return(self):
        source = MODULE.replace("ret i1 true", "ret i1 %ok")
        observed, _ = native_returns(source)
        self.assertIn("zext i1 %ok to i32", observed)
        self.assertIn("  ret i1 %ok\n", observed)
        self.assertEqual(observed.count("  br i1 %ok, label %yes, label %no"), 1)

    def test_inlined_module_observes_only_surviving_functions(self):
        source = """define internal void @forge_process_entry(ptr %context) {
entry:
  store i32 42, ptr %context
  ret void
}
"""
        observed, bodies = native_returns(source)
        self.assertEqual(list(bodies.values()), ["forge_process_entry"])
        self.assertNotIn("forge_guest_", observed)

    def test_initializer_dispatcher_and_thunk_are_observed(self):
        source = MODULE + """
define internal void @forge_guest_1200_initializer(ptr %context) {
entry:
  ret void
}
define internal void @forge_initterm_1040(ptr %context, i64 %target) {
entry:
  call void @forge_guest_1200_initializer(ptr %context)
  ret void
}
"""
        _, bodies = native_returns(source)
        self.assertIn("forge_guest_1200_initializer", bodies.values())
        self.assertIn("forge_initterm_1040", bodies.values())

    def test_dispatcher_admission_reads_its_actual_target_argument(self):
        source = MODULE + """
define internal void @forge_initterm_1040(ptr %context, i64 %callback_target) {
entry:
  ret void
}
"""
        observed, bodies = native_returns(source)
        body = next(body for body, name in bodies.items() if name == "forge_initterm_1040")
        self.assertIn(f"call void @probe_native_enter(ptr %context, i64 {body}, i64 %callback_target)", observed)
        self.assertIn("declare void @probe_native_enter(ptr, i64, i64)", observed)
        self.assertEqual(observed.count("i64 %callback_target)"), 2)
        for declaration in ("ptr %context", "ptr %context, i32 %callback_target", "ptr %context, i64 noundef %callback_target"):
            with self.subTest(declaration=declaration), self.assertRaises(ValueError):
                native_returns(source.replace("ptr %context, i64 %callback_target", declaration))

    def test_unsupported_edits_fail_closed(self):
        variants = {
            "existing observer": MODULE + "declare void @probe_native_enter(ptr, i64)\n",
            "musttail": MODULE.replace("  %returned = call", "  %returned = musttail call"),
            "attribute group": MODULE.replace("ptr %context, i1 %ok) {", "ptr %context, i1 %ok) #0 {"),
            "inline function summary": MODULE.replace("ptr %context, i1 %ok) {", "ptr %context, i1 %ok) nosync nounwind {"),
            "parameter attribute": MODULE.replace("ptr %context, i1 %ok", "ptr readonly %context, i1 %ok"),
            "reserved SSA namespace": MODULE.replace("%returned", "%exec.retirement.0"),
            "missing root": MODULE.replace("forge_process_entry", "ordinary_entry"),
            "missing return": MODULE.replace("  ret void", "  unreachable"),
            "unknown return": MODULE.replace("  ret i1 false", "  ret i1 poison"),
            "void guest body": MODULE.replace("i1 @forge_guest_1000", "void @forge_guest_1000"),
            "boolean managed entry": MODULE.replace("void @forge_process_entry", "i1 @forge_process_entry"),
            "unselected return type": MODULE.replace("i1 @forge_guest_1000", "i32 @forge_guest_1000"),
            "optimizer body clone": MODULE.replace("forge_guest_1000", "forge_guest_1000.1"),
            "unfinished function": MODULE.rstrip()[:-1],
            "unbalanced initializes": MODULE.replace("initializes((96, 224), (352, 359))", "initializes((96, 224), (352, 359)"),
        }
        for name, source in variants.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                native_returns(source)


class LifecycleTraceControls(unittest.TestCase):
    def reject(self, events, result=FAULT, *, traced=True):
        with self.assertRaises(ValueError):
            validate_trace(events, BODIES, result, traced=traced, contract=CONTRACT)

    def test_normal_faulted_and_uninstrumented_runs_are_accepted(self):
        for result in (FAULT, RETURNED):
            for traced in (False, True):
                with self.subTest(result=result, traced=traced):
                    events = terminal_trace(result, traced=traced)
                    self.assertIs(validate_trace(events, BODIES, result, traced=traced, contract=CONTRACT), events[-1])

    def test_terminal_admission_is_rejected_before_any_return(self):
        for index in (0, 1, 2, 3):
            with self.subTest(index=index):
                events = terminal_trace()
                events[index]["result"] = FAULT.copy()
                self.assertFalse(any(item["event"] == "return" for item in events[:index]))
                with self.assertRaisesRegex(ValueError, "admitted with a nonpending"):
                    validate_trace(events, BODIES, FAULT, traced=True, contract=CONTRACT)

    def test_missing_malformed_or_dirty_pending_admission_outcomes_are_rejected(self):
        malformed = (None, "pending", tuple(PENDING), [0] * 6, [0] * 8,
                     [False, 0, 0, 0, 0, 0, 0], [0, 0.0, 0, 0, 0, 0, 0],
                     [0, -1, 0, 0, 0, 0, 0], [0, 2**32, 0, 0, 0, 0, 0],
                     [0, 0, 0, 0, 2**64, 0, 0], [0, 0, 0, 0, 1, 0, 0])
        for index in (0, 1, 2, 3):
            events = terminal_trace()
            del events[index]["result"]
            self.reject(events)
            for result in malformed:
                with self.subTest(index=index, result=result):
                    events = terminal_trace()
                    events[index]["result"] = result
                    self.reject(events)

    def test_admission_identity_and_target_fields_require_unsigned_integers(self):
        for field in ("execution", "invocation", "activation", "parent", "body", "target"):
            for value in (None, "1", True, 1.0, -1, 2**64):
                with self.subTest(field=field, value=value):
                    events = terminal_trace()
                    events[2][field] = value
                    self.reject(events)
            events = terminal_trace()
            del events[2][field]
            self.reject(events)

    def test_missing_duplicate_and_out_of_order_events_are_rejected(self):
        original = terminal_trace()
        variants = {
            "missing child return": original[:4] + original[5:],
            "duplicate return": original[:5] + [copy.deepcopy(original[4])] + original[5:],
            "out of order": original[:4] + [original[5], original[4]] + original[6:],
            "missing boundary": original[:-2] + original[-1:],
            "missing admission": original[1:],
            "missing retirement": original[:-1],
            "duplicate boundary": original[:-1] + [copy.deepcopy(original[-2])] + original[-1:],
        }
        for name, events in variants.items():
            with self.subTest(name=name):
                self.reject(events)

    def test_identity_parent_and_body_substitution_are_rejected(self):
        for index, field, value in ((2, "execution", 2), (2, "invocation", 8), (4, "invocation", 8),
                                    (-1, "invocation", 8), (2, "parent", 0),
                                    (2, "body", 999), (4, "body", 2),
                                    (2, "activation", 1), (0, "invocation", 0)):
            with self.subTest(index=index, field=field):
                events = terminal_trace()
                events[index][field] = value
                self.reject(events)

    def test_nonpositive_activation_identity_is_rejected(self):
        for bad in (0, -1):
            events = terminal_trace()
            events[3]["activation"] = bad
            events[4]["activation"] = bad
            self.reject(events)

    def test_late_admission_or_admission_after_boundary_is_rejected(self):
        for index in (5, -1):
            events = terminal_trace()
            events.insert(index, event("enter", activation=4, parent=2, body=3))
            self.reject(events)

    def test_each_original_outcome_field_is_preserved(self):
        for field in range(len(FAULT)):
            with self.subTest(field=field):
                events = terminal_trace()
                events[5]["result"][field] += 1
                self.reject(events)

    def test_terminal_outcome_cannot_disappear_at_a_void_boundary(self):
        events = terminal_trace()
        events[6]["result"] = PENDING.copy()
        self.reject(events)

    def test_return_classification_must_agree_with_the_outcome(self):
        for normal, result in ((1, FAULT), (0, PENDING), (3, FAULT), (2, FAULT), (2, PENDING)):
            events = terminal_trace()
            events[4]["normal"] = normal
            events[4]["result"] = result.copy()
            self.reject(events)

        events = terminal_trace()
        events[6]["normal"] = 0
        self.reject(events)

    def test_native_root_must_enclose_the_entire_trace(self):
        events = terminal_trace()
        # Retain an internally consistent child-only trace: aggregate counters cannot
        # establish that the selected managed entry was observed.
        events = [events[0], events[3], events[4], events[7], events[8]]
        events[1]["parent"] = 0
        events[-1].update(entered=1, returned=1, depth=1)
        self.reject(events)

    def test_retirement_authorities_and_counts_cannot_be_fabricated(self):
        for field in ("active", "routing", "callback", "stacks", "entered", "returned", "depth"):
            with self.subTest(field=field):
                events = terminal_trace()
                events[-1][field] += 1
                self.reject(events)

    def test_uninstrumented_trace_cannot_claim_frame_observations(self):
        self.reject(terminal_trace(), traced=False)

    def test_unexpected_successful_sibling_is_rejected_despite_consistent_counts(self):
        events = terminal_trace(RETURNED)
        events[6:6] = [event("enter", activation=4, parent=1, body=3),
                       event("return", activation=4, body=3, normal=1, result=PENDING.copy())]
        events[-1].update(entered=4, returned=4)
        with self.assertRaisesRegex(ValueError, "selected fixture scenario"):
            validate_trace(events, BODIES, RETURNED, traced=True, contract=CONTRACT)


class FixtureScenarioControls(unittest.TestCase):
    def reject_plan(self, root, plan, result, *, optimized=False, same_counts=False):
        _, bodies, contract = fixture_contract(root, optimized=optimized)
        events = scenario_trace(bodies, contract, result, plan=plan)
        if same_counts:
            expected = scenario_trace(bodies, contract, result)
            for key in ("entered", "returned", "depth"):
                self.assertEqual(events[-1][key], expected[-1][key])
        with self.assertRaisesRegex(ValueError, "selected fixture scenario"):
            validate_trace(events, bodies, result, traced=True, contract=contract)

    def test_all_baseline_scenarios_require_their_named_bodies_and_exact_parents(self):
        for root, symbols in FIXTURE_ROLES.items():
            _, bodies, contract = fixture_contract(root)
            for path in ("returned", "terminal"):
                with self.subTest(root=root, path=path):
                    plan = contract["paths"][path]
                    if root == "exit_root" and path == "returned":
                        self.assertIsNone(plan)
                        continue
                    entries = [record for record in plan if record["event"] == "enter"]
                    if root == "callback":
                        dispatcher = f"forge_initterm_{EXPORTS['callback_b'] + 8:x}"
                        expected = ["forge_process_entry", guest(root), guest("callback_b"), dispatcher,
                                    guest("scalar_c") + "_initializer", guest("scalar_c")]
                        parents, targets = [0, 1, 2, 3, 4, 5], [0, 0, 0, IMAGE_BASE + EXPORTS["scalar_c"], 0, 0]
                        if path == "returned":
                            expected += [dispatcher, guest("later_initializer") + "_initializer", guest("later_initializer")]
                            parents += [3, 7, 8]
                            targets += [IMAGE_BASE + EXPORTS["later_initializer"], 0, 0]
                        self.assertEqual(contract["surviving"][dispatcher], "dispatcher")
                        self.assertEqual(contract["surviving"][guest("scalar_c") + "_initializer"], "initializer")
                    else:
                        roles = symbols[:1] if root == "before_call" and path == "terminal" else symbols
                        expected = ["forge_process_entry", *(guest(symbol) for symbol in roles)]
                        parents, targets = list(range(len(expected))), [0] * len(expected)
                    self.assertEqual([record["body"] for record in entries], expected)
                    self.assertEqual([record["parent"] for record in entries], parents)
                    self.assertEqual([record["target"] for record in entries], targets)
                    result = RETURNED if path == "returned" else [5, 0, 57, 0, 0, 0, 0] if root == "exit_root" else FAULT
                    events = scenario_trace(bodies, contract, result)
                    self.assertIs(validate_trace(events, bodies, result, traced=True, contract=contract), events[-1])

    def test_optimized_contracts_require_actual_survivors_and_callback_target_order(self):
        for root in FIXTURE_ROLES:
            _, bodies, contract = fixture_contract(root, optimized=True)
            for path in ("returned", "terminal"):
                if contract["paths"][path] is None:
                    continue
                with self.subTest(root=root, path=path):
                    entries = [record for record in contract["paths"][path] if record["event"] == "enter"]
                    expected = ["forge_process_entry"]
                    targets = [0]
                    if root == "callback":
                        dispatcher = f"forge_initterm_{EXPORTS['callback_b'] + 8:x}"
                        expected += [dispatcher] * (2 if path == "returned" else 1)
                        targets += [IMAGE_BASE + EXPORTS["scalar_c"]]
                        if path == "returned":
                            targets += [IMAGE_BASE + EXPORTS["later_initializer"]]
                    elif root in ("repeat", "repeat_down"):
                        expected += [guest(root + "_b")]
                        targets += [0]
                    self.assertEqual([record["body"] for record in entries], expected)
                    self.assertEqual([record["parent"] for record in entries], [0] + [1] * (len(expected) - 1))
                    self.assertEqual([record["target"] for record in entries], targets)
                    result = RETURNED if path == "returned" else [5, 0, 57, 0, 0, 0, 0] if root == "exit_root" else FAULT
                    events = scenario_trace(bodies, contract, result)
                    self.assertIs(validate_trace(events, bodies, result, traced=True, contract=contract), events[-1])

    def test_consistent_wrong_body_and_duplicate_body_substitutions_are_rejected(self):
        _, _, contract = fixture_contract("direct")
        for substitutions in ({guest("direct_b"): guest("scalar_c"), guest("scalar_c"): guest("direct_b")},
                              {guest("direct_b"): guest("direct")}):
            plan = copy.deepcopy(contract["paths"]["terminal"])
            for record in plan:
                record["body"] = substitutions.get(record["body"], record["body"])
            self.reject_plan("direct", plan, FAULT, same_counts=True)

    def test_missing_body_and_extra_invocation_are_rejected_with_consistent_replay(self):
        _, _, contract = fixture_contract("direct")
        plan = [record for record in copy.deepcopy(contract["paths"]["terminal"]) if record["body"] != guest("direct_b")]
        next(record for record in plan if record["event"] == "enter" and record["body"] == guest("scalar_c"))["parent"] = 2
        self.reject_plan("direct", plan, FAULT)
        plan = copy.deepcopy(contract["paths"]["returned"])
        plan[5:5] = [dict(event="enter", body=guest("scalar_c"), activation=5, parent=3, target=0),
                     dict(event="return", body=guest("scalar_c"), activation=5)]
        self.reject_plan("direct", plan, RETURNED)

    def test_callback_wrong_parent_relationship_keeps_depth_and_counts_but_is_rejected(self):
        _, _, contract = fixture_contract("callback")
        original = copy.deepcopy(contract["paths"]["returned"])
        first_return = next(record for record in original if record["event"] == "return" and record["activation"] == 4)
        second_enter = next(record for record in original if record["event"] == "enter" and record["activation"] == 7)
        second_return = next(record for record in original if record["event"] == "return" and record["activation"] == 7)
        plan = [record for record in original if record not in (first_return, second_enter, second_return)]
        next(record for record in plan if record["event"] == "enter" and record["activation"] == 8)["parent"] = 4
        position = next(index for index, record in enumerate(plan) if record["event"] == "return" and record["activation"] == 3)
        plan[position:position] = [first_return, second_enter, second_return]
        self.reject_plan("callback", plan, RETURNED, same_counts=True)

    def test_forbidden_later_initializer_cannot_replace_the_faulting_initializer(self):
        _, _, contract = fixture_contract("callback")
        plan = copy.deepcopy(contract["paths"]["terminal"])
        for record in plan:
            record["body"] = record["body"].replace(guest("scalar_c"), guest("later_initializer"))
            if record["event"] == "enter" and record["target"]:
                record["target"] = IMAGE_BASE + EXPORTS["later_initializer"]
        self.reject_plan("callback", plan, FAULT, same_counts=True)

    def test_success_and_before_call_terminal_paths_cannot_be_substituted(self):
        _, _, contract = fixture_contract("before_call")
        self.reject_plan("before_call", contract["paths"]["returned"], FAULT)
        self.reject_plan("before_call", contract["paths"]["terminal"], RETURNED)

    def test_optimized_callback_wrong_target_order_and_forbidden_target_are_rejected(self):
        _, _, contract = fixture_contract("callback", optimized=True)
        for path, result in (("returned", RETURNED), ("terminal", FAULT)):
            plan = copy.deepcopy(contract["paths"][path])
            for record in plan:
                if record["event"] == "enter" and record["target"]:
                    record["target"] = (IMAGE_BASE + EXPORTS["scalar_c"] + IMAGE_BASE + EXPORTS["later_initializer"]
                                        - record["target"])
            self.reject_plan("callback", plan, result, optimized=True, same_counts=True)

    def test_missing_optimized_body_or_dispatcher_invocation_is_rejected(self):
        for root in ("repeat", "repeat_down", "callback"):
            _, _, contract = fixture_contract(root, optimized=True)
            plan = copy.deepcopy(contract["paths"]["returned"])
            omitted = 3 if root == "callback" else 2
            plan = [record for record in plan if record["activation"] != omitted]
            self.reject_plan(root, plan, RETURNED, optimized=True)

    def test_module_contracts_fail_closed_for_unreviewed_inventory_edges_and_dispatch(self):
        ir, bodies, _ = fixture_contract("direct")
        wrong_edge = ir.replace(f"call i1 @{guest('direct_b')}", f"call i1 @{guest('scalar_c')}")
        for module, exports in ((wrong_edge, EXPORTS), (ir, dict(EXPORTS, direct_b=0)),
                                (ir, dict(EXPORTS, direct_b=EXPORTS["scalar_c"]))):
            with self.subTest(module=module, exports=exports), self.assertRaises(ValueError):
                scenario_contract("direct", exports, module, bodies, optimized=False, image_base=IMAGE_BASE)
        optimized = fixture_module("direct", optimized=True)
        _, optimized_bodies = native_returns(optimized)
        with self.assertRaisesRegex(ValueError, "inventory"):
            scenario_contract("direct", EXPORTS, optimized, optimized_bodies, optimized=False, image_base=IMAGE_BASE)
        callback, callback_bodies, _ = fixture_contract("callback", optimized=True)
        for module in (callback.replace(f"i64 {IMAGE_BASE + EXPORTS['scalar_c']}, label", "i64 1, label"),
                       callback.replace("switch i64 %target", "switch i64 %other"),
                       callback.replace("ptr @forge_initterm_", "ptr @forge_initterm_0")):
            with self.subTest(module=module), self.assertRaises(ValueError):
                scenario_contract("callback", EXPORTS, module, callback_bodies, optimized=True, image_base=IMAGE_BASE)
        repeat, repeat_bodies, _ = fixture_contract("repeat", optimized=True)
        missing_call = "\n".join(line for line in repeat.splitlines() if "call i1 @" not in line)
        with self.assertRaisesRegex(ValueError, "native calls"):
            scenario_contract("repeat", EXPORTS, missing_call, repeat_bodies, optimized=True, image_base=IMAGE_BASE)


class ScenarioOutcomeControls(unittest.TestCase):
    def reject_outcome(self, bodies, contract, result, original, changed):
        self.assertIs(validate_trace(original, bodies, result, traced=True, contract=contract), original[-1])

        def structure(events):
            return [{key: value for key, value in record.items()
                     if record["event"] != "return" or key not in ("normal", "result")}
                    for record in events]

        # These controls retain every identity, admission, parent, target, count,
        # event order and final outcome. Only return observations are corrupted.
        self.assertEqual(structure(changed), structure(original))
        self.assertEqual(changed[-1], original[-1])
        with self.assertRaisesRegex(ValueError, "scenario-specific outcome obligation"):
            validate_trace(changed, bodies, result, traced=True, contract=contract)

    def test_baseline_and_optimized_terminal_boundaries_follow_fixture_operations(self):
        operations = {
            "direct": "scalar_c", "before_call": "before_call", "indirect": "scalar_c",
            "runtime": "runtime_c", "runtime_then_fault": "runtime_then_fault_c",
            "callback": "scalar_c", "repeat": "repeat_c", "repeat_down": "repeat_down_c",
            "exit_root": "exit_c",
        }
        for root, operation in operations.items():
            for optimized in (False, True):
                with self.subTest(root=root, optimized=optimized):
                    _, bodies, contract = fixture_contract(root, optimized=optimized)
                    self.assertEqual(contract["schema"], "forge.execution-retirement-scenario.v3")
                    body, activation, target = guest(operation), 4, 0
                    if root == "before_call":
                        activation = 2
                    elif root == "callback":
                        activation = 6
                    if optimized:
                        body, activation = "forge_process_entry", 1
                        if root in ("repeat", "repeat_down"):
                            body, activation = guest(root + "_b"), 2
                        elif root == "callback":
                            body, activation = f"forge_initterm_{EXPORTS['callback_b'] + 8:x}", 2
                            target = IMAGE_BASE + EXPORTS["scalar_c"]
                    self.assertEqual(contract["terminal_observation"], dict(
                        operation_body=guest(operation), body=body, activation=activation, target=target))
                    for path, result in (("terminal", EXITED if root == "exit_root" else FAULT),
                                         ("returned", RETURNED)):
                        if root == "exit_root" and path == "returned":
                            self.assertIsNone(contract["paths"][path])
                            continue
                        returns = [record for record in contract["paths"][path] if record["event"] == "return"]
                        for record in returns:
                            is_guest = record["body"] in {guest(symbol) for symbol in FIXTURE_ROLES[root]}
                            normal = int(path == "returned") if is_guest else 2
                            outcome = "expected" if path == "terminal" or record["body"] == "forge_process_entry" else "pending"
                            self.assertEqual((record["normal"], record["result"]), (normal, outcome))
                        events = scenario_trace(bodies, contract, result)
                        self.assertIs(validate_trace(events, bodies, result, traced=True, contract=contract), events[-1])

    def test_successful_callback_bodies_thunks_and_dispatchers_remain_pending(self):
        _, bodies, contract = fixture_contract("callback")
        dispatcher = f"forge_initterm_{EXPORTS['callback_b'] + 8:x}"
        returns = [(record["body"], record["activation"], record["normal"], record["result"])
                   for record in contract["paths"]["returned"] if record["event"] == "return"]
        self.assertEqual(returns, [
            (guest("scalar_c"), 6, 1, "pending"),
            (guest("scalar_c") + "_initializer", 5, 2, "pending"),
            (dispatcher, 4, 2, "pending"),
            (guest("later_initializer"), 9, 1, "pending"),
            (guest("later_initializer") + "_initializer", 8, 2, "pending"),
            (dispatcher, 7, 2, "pending"),
            (guest("callback_b"), 3, 1, "pending"),
            (guest("callback"), 2, 1, "pending"),
            ("forge_process_entry", 1, 2, "expected"),
        ])
        events = scenario_trace(bodies, contract, RETURNED)
        self.assertIs(validate_trace(events, bodies, RETURNED, traced=True, contract=contract), events[-1])

    def test_terminal_observation_cannot_shift_from_the_faulting_activation_to_its_caller(self):
        for root in FIXTURE_ROLES:
            with self.subTest(root=root):
                _, bodies, contract = fixture_contract(root)
                result = EXITED if root == "exit_root" else FAULT
                original = scenario_trace(bodies, contract, result)
                changed = copy.deepcopy(original)
                first = next(record for record in changed if record["event"] == "return")
                first.update(normal=1, result=PENDING.copy())
                self.reject_outcome(bodies, contract, result, original, changed)

    def test_terminal_observation_cannot_shift_across_multiple_enclosing_activations(self):
        _, bodies, contract = fixture_contract("direct")
        original = scenario_trace(bodies, contract, FAULT)
        for count in (2, 3):
            with self.subTest(successful_return_count=count):
                changed = copy.deepcopy(original)
                returns = [record for record in changed if record["event"] == "return"]
                for record in returns[:count]:
                    record.update(normal=1, result=PENDING.copy())
                self.reject_outcome(bodies, contract, FAULT, original, changed)

    def test_success_discriminator_cannot_replace_the_required_failed_guest_return(self):
        _, bodies, contract = fixture_contract("direct")
        original = scenario_trace(bodies, contract, FAULT)
        changed = copy.deepcopy(original)
        next(record for record in changed if record["event"] == "return")["normal"] = 1
        self.reject_outcome(bodies, contract, FAULT, original, changed)

    def test_premature_success_completion_at_callback_void_boundaries_is_rejected(self):
        # No terminal fixture admits a successful selected sibling before its
        # fault. Use the actual successful callback path: the last thunk or
        # dispatcher must still be pending, even when enclosing false returns
        # and the final successful outcome satisfy the old general rules.
        for optimized, activation in ((False, 8), (False, 7), (True, 3)):
            with self.subTest(optimized=optimized, premature_activation=activation):
                _, bodies, contract = fixture_contract("callback", optimized=optimized)
                original = scenario_trace(bodies, contract, RETURNED)
                changed = copy.deepcopy(original)
                position = next(index for index, record in enumerate(changed)
                                if record["event"] == "return" and record["activation"] == activation)
                for record in changed[position:]:
                    if record["event"] == "return":
                        record["result"] = RETURNED.copy()
                        name = bodies[record["body"]]
                        record["normal"] = 0 if name in (guest("callback"), guest("callback_b")) else 2
                self.reject_outcome(bodies, contract, RETURNED, original, changed)

    def test_callback_thunk_and_dispatcher_must_preserve_the_terminal_outcome(self):
        for activation in (5, 4):
            with self.subTest(activation=activation):
                _, bodies, contract = fixture_contract("callback")
                original = scenario_trace(bodies, contract, FAULT)
                changed = copy.deepcopy(original)
                record = next(record for record in changed
                              if record["event"] == "return" and record["activation"] == activation)
                self.assertEqual(record["normal"], 2)
                record["result"] = PENDING.copy()
                self.reject_outcome(bodies, contract, FAULT, original, changed)

    def test_inlined_terminal_observation_cannot_be_delayed(self):
        for root in FIXTURE_ROLES:
            with self.subTest(root=root):
                _, bodies, contract = fixture_contract(root, optimized=True)
                result = EXITED if root == "exit_root" else FAULT
                original = scenario_trace(bodies, contract, result)
                changed = copy.deepcopy(original)
                record = next(record for record in changed if record["event"] == "return")
                record["normal"] = 1 if root in ("repeat", "repeat_down") else 2
                record["result"] = PENDING.copy()
                self.reject_outcome(bodies, contract, result, original, changed)

    def test_partial_inlining_preserves_the_original_operation_and_nearest_survivor(self):
        entry = "forge_process_entry"
        dispatcher = f"forge_initterm_{EXPORTS['callback_b'] + 8:x}"
        thunk = guest("scalar_c") + "_initializer"
        cases = (
            ("direct", {entry, guest("direct"), guest("direct_b")}, guest("direct_b"), 3, 0),
            ("direct", {entry, guest("direct")}, guest("direct"), 2, 0),
            ("callback", {entry, dispatcher, thunk}, thunk, 3, 0),
            ("callback", {entry, dispatcher}, dispatcher, 2, IMAGE_BASE + EXPORTS["scalar_c"]),
        )
        for root, survivors, boundary, activation, target in cases:
            with self.subTest(root=root, survivors=sorted(survivors)):
                _, bodies, contract = fixture_contract(root, optimized=True, survivors=survivors)
                self.assertEqual(contract["terminal_observation"], dict(
                    operation_body=guest("scalar_c"), body=boundary, activation=activation, target=target))
                for result in (FAULT, RETURNED):
                    original = scenario_trace(bodies, contract, result)
                    self.assertIs(validate_trace(original, bodies, result, traced=True, contract=contract), original[-1])
                original = scenario_trace(bodies, contract, FAULT)
                changed = copy.deepcopy(original)
                record = next(record for record in changed if record["event"] == "return")
                record.update(normal=2 if root == "callback" else 1, result=PENDING.copy())
                self.reject_outcome(bodies, contract, FAULT, original, changed)

    def test_explicit_exit_is_preserved_without_fault_or_success_reclassification(self):
        for optimized in (False, True):
            _, bodies, contract = fixture_contract("exit_root", optimized=optimized)
            original = scenario_trace(bodies, contract, EXITED)
            for replacement in (FAULT, RETURNED, PENDING, [5, 0, 0, 0, 0, 0, 0]):
                with self.subTest(optimized=optimized, replacement=replacement):
                    changed = copy.deepcopy(original)
                    record = next(record for record in changed if record["event"] == "return")
                    record["result"] = replacement.copy()
                    self.reject_outcome(bodies, contract, EXITED, original, changed)

    def test_every_terminal_result_field_survives_each_enclosing_retirement(self):
        for root in ("direct", "callback"):
            _, bodies, contract = fixture_contract(root)
            original = scenario_trace(bodies, contract, FAULT)
            indexes = [index for index, record in enumerate(original) if record["event"] == "return"]
            for index in indexes[1:]:
                for field in range(len(FAULT)):
                    with self.subTest(root=root, return_index=index, field=field):
                        changed = copy.deepcopy(original)
                        changed[index]["result"][field] += 1
                        self.reject_outcome(bodies, contract, FAULT, original, changed)
                changed = copy.deepcopy(original)
                changed[index]["result"] = PENDING.copy()
                self.reject_outcome(bodies, contract, FAULT, original, changed)

    def test_managed_return_requires_final_success_even_after_pending_guest_returns(self):
        for optimized in (False, True):
            with self.subTest(optimized=optimized):
                _, bodies, contract = fixture_contract("direct", optimized=optimized)
                original = scenario_trace(bodies, contract, RETURNED)
                changed = copy.deepcopy(original)
                next(record for record in changed
                     if record["event"] == "return" and record["activation"] == 1)["result"] = PENDING.copy()
                self.reject_outcome(bodies, contract, RETURNED, original, changed)

    def test_historical_scenario_contracts_cannot_establish_strengthened_outcomes(self):
        _, bodies, contract = fixture_contract("direct")
        original = scenario_trace(bodies, contract, FAULT)
        for schema in (None, "forge.execution-retirement-scenario.v2"):
            with self.subTest(schema=schema):
                historical = copy.deepcopy(contract)
                if schema is None:
                    del historical["schema"]
                else:
                    historical["schema"] = schema
                with self.assertRaises(ValueError):
                    validate_trace(original, bodies, FAULT, traced=True, contract=historical)


if __name__ == "__main__":
    unittest.main(verbosity=2)
