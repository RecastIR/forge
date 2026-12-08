"""Rejection controls for passive managed-execution observation and trace replay."""

import copy
import re
import unittest

from execution_observation import native_returns, validate_trace


FAULT = [2, 9, 0, 1, 1, 1, 2]
RETURNED = [1, 0, 42, 0, 0, 0, 0]
PENDING = [0] * 7
BODIES = {1: "forge_process_entry", 2: "forge_guest_1020", 3: "forge_guest_1030"}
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
            "unfinished function": MODULE.rstrip()[:-1],
            "unbalanced initializes": MODULE.replace("initializes((96, 224), (352, 359))", "initializes((96, 224), (352, 359)"),
        }
        for name, source in variants.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                native_returns(source)


class LifecycleTraceControls(unittest.TestCase):
    def reject(self, events, result=FAULT, *, traced=True):
        with self.assertRaises(ValueError):
            validate_trace(events, BODIES, result, traced=traced)

    def test_normal_faulted_and_uninstrumented_runs_are_accepted(self):
        for result in (FAULT, RETURNED):
            for traced in (False, True):
                with self.subTest(result=result, traced=traced):
                    events = terminal_trace(result, traced=traced)
                    self.assertIs(validate_trace(events, BODIES, result, traced=traced), events[-1])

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
        for index, field, value in ((2, "execution", 2), (4, "invocation", 8),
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

    def test_successful_sibling_invocations_remain_admissible(self):
        events = terminal_trace(RETURNED)
        events[6:6] = [event("enter", activation=4, parent=1, body=3),
                       event("return", activation=4, body=3, normal=1, result=PENDING.copy())]
        events[-1].update(entered=4, returned=4)
        self.assertIs(validate_trace(events, BODIES, RETURNED, traced=True), events[-1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
