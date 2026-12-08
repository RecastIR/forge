"""Independent semantic expectations for the bounded IO.1b lifecycle model.

The fixture's schedules are deterministic. These predicates qualify the model,
not an operating system, production Forge, a concurrent C++ implementation, or
a particular Windows completion route.
"""

from __future__ import annotations

import copy
import itertools
import json
import sys
from pathlib import Path


SCENARIO_IDS = tuple(f"IO-M{index:02d}" for index in range(1, 22))
LEGACY_CONTRACT = "bounded-lifecycle-v1"
TRACE_CONTRACT = "bounded-lifecycle-traces-v2"


def _base(**changes):
    facts = dict.fromkeys(
        ("admission_rejections", "cancel_accepted", "cancel_requests",
         "destruction_violations", "duplicate_completions_ignored",
         "late_completions_ignored", "notifications_suppressed",
         "publication_rejections", "retirement_rejections",
         "stale_completions_ignored", "unsafe_admissions", "unsafe_publications"), 0)
    facts.update(dict.fromkeys(
        ("admitted", "guest_executions", "native_buffer_destructions",
         "native_cleanups", "native_terminals", "notifications_created",
         "notifications_delivered", "operation_destructions", "prepared",
         "publications", "resource_destructions", "semantic_cleanups",
         "settlements"), 1))
    facts.update(backing_destructions=2, committed_effects=4, data_value=41,
                 metadata_value=4, original_resource_expired=True,
                 original_data_expired=True, original_metadata_expired=True)
    facts.update(changes)
    return facts


def _start(generation=1, immediate=False):
    trace = [f"prepare:{generation}", "admit-resource:1",
             "submit-immediate" if immediate else "submit-pending"]
    return trace if immediate else trace + ["guest-call-return"]


def _terminal(outcome="success", transferred=4, resource_destroyed=False):
    return ([f"native-{outcome}:{transferred}", "native-cleanup"]
            + (["resource-destroy:1"] if resource_destroyed else [])
            + ["native-buffer-destroy"])


def _publication(notifications=1, rejected=False, suppressed=False):
    return (["publication-rejected" if rejected else "publish-result"]
            + ["notification-create"] * notifications
            + ["notification-suppress" if rejected or suppressed
               else "notification-deliver"] * notifications)


def _expected():
    create = ["resource-create:1"]
    retire = ["operation-retire", "operation-destroy"]
    close = ["handle-close:1", "resource-destroy:1"]
    start = create + _start()
    terminal = _terminal()
    publication = _publication()
    end = retire + close
    expected = {}

    def add(index, facts, trace):
        expected[f"IO-M{index:02d}"] = {"id": f"IO-M{index:02d}",
                                       "facts": facts, "trace": trace}

    add(1, _base(), start + terminal + publication + end)
    add(2, _base(), create + _start(immediate=True) + terminal
        + ["publish-result", "notification-create", "guest-call-return",
           "notification-deliver"] + end)
    add(3, _base(cancel_requests=1, cancel_accepted=1, committed_effects=0,
                 data_value=0, metadata_value=0, retained_after_cancel=True,
                 retirement_rejections=1),
        start + ["cancel-accepted", "retirement-rejected"]
        + _terminal("cancelled", 0) + publication + end)
    add(4, _base(cancel_requests=1, cancel_accepted=1),
        start + ["cancel-accepted"] + terminal + publication + end)
    add(5, _base(cancel_requests=1),
        start + ["native-success:4", "cancel-not-accepted"]
        + terminal[1:] + publication + end)
    add(6, _base(bound_to_original_resource=True, semantic_cleanups=2,
                 resource_destructions=2),
        start + ["handle-close:1", "resource-create:2", "handle-reuse"]
        + _terminal(resource_destroyed=True) + publication + retire
        + ["handle-close:2", "resource-destroy:2"])

    rejection = dict(publications=0, publication_rejections=1,
                     guest_executions=0, notifications_delivered=0,
                     notifications_suppressed=1, data_value=0, metadata_value=0)
    for index, event, changes in (
        (7, "data-remap", dict(data_value=99, backing_destructions=3)),
        (8, "metadata-remap", dict(metadata_value=88, backing_destructions=3)),
        (9, "data-protection-revoke", {}),
    ):
        add(index, _base(**(rejection | changes)), start + [event] + terminal
            + _publication(rejected=True) + end)

    add(10, _base(guest_executions=0, notifications_delivered=0,
                  notifications_suppressed=1),
        start + ["origin-retire"] + terminal + _publication(suppressed=True) + end)
    abort = ["admission-rejected", "native-buffer-destroy", "preparation-abort",
             "operation-destroy"]
    add(11, _base(**(rejection | dict(cancel_requests=1, retirement_rejections=1,
                 isolated_native_state_retained=True, prepared=2,
                 admission_rejections=1, settlements=2, operation_destructions=2,
                 native_buffer_destructions=2))),
        start + ["process-retire", "handle-close:1", "cancel-not-accepted",
                 "retirement-rejected"] + _terminal(resource_destroyed=True)
        + _publication(rejected=True) + retire + ["prepare:2"] + abort)
    add(12, _base(duplicate_completions_ignored=1, late_completions_ignored=1,
                  retirement_rejections=2),
        start + ["native-success:4", "ignore-duplicate-completion"]
        + terminal[1:] + ["publish-result", "notification-create",
                         "retirement-rejected", "notification-deliver"]
        + retire + ["ignore-retired-completion", "retirement-rejected"] + close)
    second = dict.fromkeys(("prepared", "admitted", "native_terminals",
                            "native_cleanups", "settlements", "publications",
                            "notifications_created", "notifications_delivered",
                            "guest_executions", "native_buffer_destructions",
                            "operation_destructions"), 2)
    add(13, _base(**(second | dict(committed_effects=8,
                 stale_completions_ignored=1, operation_incarnation_changed=True))),
        start + terminal + publication + retire + _start(2)
        + ["ignore-other-incarnation"] + terminal + publication + end)
    aborted = dict.fromkeys(("admitted", "native_terminals", "native_cleanups",
                             "publications", "notifications_created",
                             "notifications_delivered", "guest_executions",
                             "committed_effects", "data_value", "metadata_value"), 0)
    aborted["admission_rejections"] = 1
    add(14, _base(**aborted), create + ["process-retire"] + close
        + ["prepare:1"] + abort)
    add(15, _base(notifications_created=0, notifications_delivered=0,
                  guest_executions=0),
        start + terminal + _publication(0) + end)
    add(16, _base(notifications_created=2, notifications_delivered=2,
                  guest_executions=2),
        start + terminal + _publication(2) + end)
    add(17, _base(cancel_requests=1, cancel_accepted=1, committed_effects=2,
                  metadata_value=2),
        start + ["cancel-accepted"] + _terminal("failed", 2) + publication + end)
    add(18, _base(backing_destructions=3, unsafe_publications=1),
        start + ["data-remap"] + terminal + ["unsafe-address-publication"]
        + publication + end)
    add(19, _base(**aborted), create + ["handle-close:1", "prepare:1"] + abort
        + ["resource-destroy:1"])
    add(20, _base(unsafe_admissions=1),
        create + ["handle-close:1", "prepare:1", "unsafe-storage-admission"]
        + _start()[1:] + terminal + publication + retire + ["resource-destroy:1"])

    schedules = []
    for order in itertools.permutations("CDPTX"):
        if not order.index("T") < order.index("P") < order.index("D"):
            continue
        publication = int(order.index("P") < order.index("X"))
        delivery = int(order.index("D") < order.index("X"))
        cancellation = int(order.index("C") < order.index("T"))
        outcome = dict(publications=publication, publication_rejections=1 - publication,
                       notifications_delivered=delivery, notifications_suppressed=1 - delivery,
                       cancel_accepted=cancellation, native_terminals=1, native_cleanups=1,
                       settlements=1, resource_destructions=1, destruction_violations=0,
                       committed_effects=4)
        schedules.append("".join(order) + "".join(
            f";{name}={value}" for name, value in outcome.items()))
    add(21, dict(schedules=20, publications=10, publication_rejections=10,
                 notifications_delivered=5, notifications_suppressed=15,
                 cancel_accepted=5, native_cleanups=20, settlements=20,
                 committed_effects=80, resource_destructions=20,
                 destruction_violations=0), schedules)
    return expected


def _strict_equal(observed, expected, path):
    if type(observed) is not type(expected):
        raise ValueError(f"{path}: expected {type(expected).__name__}, "
                         f"received {type(observed).__name__}")
    if isinstance(expected, dict):
        if observed.keys() != expected.keys():
            raise ValueError(f"{path}: unexpected or missing fields")
        for key, value in expected.items():
            _strict_equal(observed[key], value, f"{path}.{key}")
    elif isinstance(expected, list):
        if len(observed) != len(expected):
            raise ValueError(f"{path}: wrong observation count")
        for index, (actual, wanted) in enumerate(zip(observed, expected)):
            _strict_equal(actual, wanted, f"{path}[{index}]")
    elif observed != expected:
        raise ValueError(f"{path}: expected {expected!r}, received {observed!r}")


def _schedule_events(order):
    """Derive this selected policy's causality from obligations, not C++ output."""
    events = ["resource-create:1"] + _start()
    terminal = False
    process_admitting = True
    published = False

    for action in order:
        events.append(f"action:{action}")
        if action == "C":
            events.append("cancel-not-accepted" if terminal else "cancel-accepted")
        elif action == "T":
            events.extend(["native-success:4", "native-cleanup"])
            terminal = True
            # Destruction needs BOTH last-handle retirement and no native borrow.
            if not process_admitting:
                events.append("resource-destroy:1")
            events.append("native-buffer-destroy")
        elif action == "P":
            published = process_admitting
            events.extend(["publish-result" if published else "publication-rejected",
                           "notification-create"])
        elif action == "D":
            events.append("notification-deliver" if published and process_admitting
                          else "notification-suppress")
        elif action == "X":
            process_admitting = False
            events.extend(["process-retire", "handle-close:1"])
            if terminal:
                events.append("resource-destroy:1")

    return events + ["operation-retire", "operation-destroy"]


def _bound_event(schedule, name):
    operation, resource, data_view, metadata_view = [19, 1], [7, 1], 1, 1
    if name in ("resource-create:1", "resource-destroy:1", "handle-close:1"):
        operation, data_view, metadata_view = [0, 0], 0, 0
    elif name == "process-retire":
        operation, resource, data_view, metadata_view = [0, 0], [0, 0], 0, 0
    elif name in ("prepare:1", "native-buffer-destroy"):
        resource, data_view, metadata_view = [0, 0], 0, 0
    return dict(world=schedule, event=name, operation=operation, resource=resource,
                data_view=data_view, metadata_view=metadata_view)


def _transition_facts(events):
    """Counters independently counted from emitted transitions, never summaries."""
    names = {
        "prepared": "prepare:1", "admitted": "admit-resource:1",
        "native_terminals": "native-success:4", "native_cleanups": "native-cleanup",
        "settlements": "operation-retire", "publications": "publish-result",
        "publication_rejections": "publication-rejected", "cancel_requests": "action:C",
        "cancel_accepted": "cancel-accepted", "notifications_created": "notification-create",
        "notifications_delivered": "notification-deliver",
        "notifications_suppressed": "notification-suppress",
        "guest_executions": "notification-deliver", "semantic_cleanups": "handle-close:1",
        "resource_destructions": "resource-destroy:1",
        "native_buffer_destructions": "native-buffer-destroy",
        "operation_destructions": "operation-destroy",
    }
    facts = {field: events.count(name) for field, name in names.items()}
    facts["committed_effects"] = sum(int(name.rsplit(":", 1)[1]) for name in events
                                   if name.startswith("native-success:"))
    # Exact causal validation rejects every premature/duplicate destruction.
    facts["destruction_violations"] = 0
    return facts


def _validate_schedule(row, schedule):
    path = f"model.IO-M21.schedules.{schedule}"
    if type(row) is not dict or row.keys() != {"id", "facts", "trace"}:
        raise ValueError(f"{path}: unexpected or missing schedule fields")
    _strict_equal(row["id"], schedule, f"{path}.id")
    trace = row["trace"]
    if type(trace) is not list or any(type(event) is not dict for event in trace):
        raise ValueError(f"{path}: bound transition trace must be an object list")
    actions = [event.get("event", "")[7:] for event in trace
               if type(event.get("event")) is str
               and event["event"].startswith("action:")]
    _strict_equal(actions, list(schedule), f"{path}.actual-actions")
    events = _schedule_events(schedule)
    _strict_equal(trace, [_bound_event(schedule, event) for event in events],
                  f"{path}.causal-transitions")

    publication = int(schedule.index("P") < schedule.index("X"))
    delivery = int(schedule.index("D") < schedule.index("X"))
    cancellation = int(schedule.index("C") < schedule.index("T"))
    expected = _base(
        cancel_requests=1, cancel_accepted=cancellation, publications=publication,
        publication_rejections=1 - publication, notifications_delivered=delivery,
        notifications_suppressed=1 - delivery, guest_executions=delivery,
        data_value=41 if publication else 0, metadata_value=4 if publication else 0)
    _strict_equal(row["facts"], expected, f"{path}.independent-outcomes")
    derived = _transition_facts([event["event"] for event in trace])
    _strict_equal({name: row["facts"][name] for name in derived}, derived,
                  f"{path}.transition-counters")
    return derived


def validate(rows, evidence_contract=TRACE_CONTRACT):
    """The caller must explicitly admit a retained v1 producer's narrower scope."""
    if type(rows) is not list:
        raise ValueError("model observations must be a list")
    if evidence_contract not in (LEGACY_CONTRACT, TRACE_CONTRACT):
        raise ValueError(f"unknown model evidence contract: {evidence_contract!r}")
    expected = list(_expected().values())
    if evidence_contract == LEGACY_CONTRACT:
        _strict_equal(rows, expected, "model.v1")
        return
    if len(rows) != 21:
        raise ValueError("model.v2: requires exactly 21 scenario families")
    _strict_equal(rows[:20], expected[:20], "model.v2.ordinary")
    aggregate = rows[20]
    fields = {"id", "facts", "trace", "evidence_contract", "schedules"}
    if type(aggregate) is not dict or aggregate.keys() != fields:
        raise ValueError("model.v2.IO-M21: missing trace contract or schedule inventory")
    _strict_equal(aggregate["evidence_contract"], TRACE_CONTRACT,
                  "model.v2.IO-M21.evidence_contract")
    _strict_equal({name: aggregate[name] for name in ("id", "facts", "trace")},
                  expected[20], "model.v2.IO-M21.independent-outcomes")
    schedules = ["".join(order) for order in itertools.permutations("CDPTX")
                 if order.index("T") < order.index("P") < order.index("D")]
    if type(aggregate["schedules"]) is not list or len(aggregate["schedules"]) != 20:
        raise ValueError("model.v2.IO-M21: requires 20 actual schedule traces")
    totals = dict.fromkeys(aggregate["facts"], 0)
    for row, schedule in zip(aggregate["schedules"], schedules):
        derived = _validate_schedule(row, schedule)
        totals["schedules"] += 1
        for name in totals.keys() - {"schedules"}:
            totals[name] += derived[name]
        # The historical summary is an independently derived expectation; the
        # trace and facts must also agree with it for this individual schedule.
        index = schedules.index(schedule)
        summary = aggregate["trace"][index].split(";")[1:]
        projected = {key: int(value) for key, value in
                     (part.split("=", 1) for part in summary)}
        _strict_equal({name: derived[name] for name in projected}, projected,
                      f"model.IO-M21.{schedule}.summary-transition-agreement")
    _strict_equal(totals, aggregate["facts"], "model.IO-M21.trace-aggregate-agreement")


def corruption_controls(rows, evidence_contract=TRACE_CONTRACT):
    """Coordinated row mutations to apply to raw and normalized observations."""
    validate(rows, evidence_contract=evidence_contract)
    cases = []

    def mutate(name, index, facts=None, trace=None):
        changed = copy.deepcopy(rows)
        if facts:
            changed[index - 1]["facts"].update(facts)
        if trace is not None:
            changed[index - 1]["trace"] = trace
        cases.append((name, changed))

    mutate("model-boolean-is-not-integer", 1, {"native_terminals": True})
    mutate("model-float-is-not-integer", 1, {"settlements": 1.0})
    mutate("model-retention-is-not-cancellation", 3,
           {"retained_after_cancel": False, "retirement_rejections": 0},
           [event for event in rows[2]["trace"] if event != "retirement-rejected"])
    mutate("model-original-resource-identity", 6,
           {"bound_to_original_resource": False},
           [event.replace("admit-resource:1", "admit-resource:2")
            for event in rows[5]["trace"]])
    replacement_publication = dict(publications=1, publication_rejections=0,
                                   data_value=41, metadata_value=4,
                                   notifications_delivered=1,
                                   notifications_suppressed=0, guest_executions=1)
    mutate("model-reused-address-publication", 7, replacement_publication,
           [event.replace("publication-rejected", "publish-result")
            .replace("notification-suppress", "notification-deliver")
            for event in rows[6]["trace"]])
    mutate("model-replaced-scalar-output-binding", 8, replacement_publication,
           [event.replace("publication-rejected", "publish-result")
            .replace("notification-suppress", "notification-deliver")
            for event in rows[7]["trace"]])
    mutate("model-retained-backing-is-not-write-authority", 9, replacement_publication,
           [event.replace("publication-rejected", "publish-result")
            .replace("notification-suppress", "notification-deliver")
            for event in rows[8]["trace"]])
    mutate("model-retired-process-delivery", 11, replacement_publication,
           [event.replace("publication-rejected", "publish-result")
            .replace("notification-suppress", "notification-deliver")
            for event in rows[10]["trace"]])
    mutate("model-duplicate-terminal-settlement", 12,
           {"settlements": 2, "native_cleanups": 2},
           rows[11]["trace"] + ["native-cleanup", "operation-retire"])
    mutate("model-reused-operation-identity", 13,
           {"stale_completions_ignored": 0, "operation_incarnation_changed": False},
           [event for event in rows[12]["trace"] if event != "ignore-other-incarnation"])
    mutate("model-notification-cardinality", 16,
           {"notifications_created": 1, "notifications_delivered": 1,
            "guest_executions": 1}, rows[0]["trace"])
    mutate("model-committed-effects-are-not-rollback", 17,
           {"committed_effects": 0, "data_value": 0, "metadata_value": 0},
           [event.replace("native-failed:2", "native-failed:0")
            for event in rows[16]["trace"]])
    mutate("model-negative-address-control-must-fail", 18,
           {"unsafe_publications": 0},
           [event for event in rows[17]["trace"] if event != "unsafe-address-publication"])
    mutate("model-negative-admission-control-must-fail", 20,
           {"unsafe_admissions": 0},
           [event for event in rows[19]["trace"] if event != "unsafe-storage-admission"])
    mutate("model-bounded-schedule-inventory", 21, {"schedules": 19},
           rows[20]["trace"][:-1])
    # Keep all totals and schedule identifiers unchanged, but reassign the
    # successful CTPDX outcome to CXTPD, where process retirement precedes
    # publication and delivery. Receipt integrity and aggregates still agree.
    exchanged = copy.deepcopy(rows[20]["trace"])
    before = next(index for index, row in enumerate(exchanged) if row.startswith("CTPDX;"))
    after = next(index for index, row in enumerate(exchanged) if row.startswith("CXTPD;"))
    before_id, before_result = exchanged[before].split(";", 1)
    after_id, after_result = exchanged[after].split(";", 1)
    exchanged[before] = before_id + ";" + after_result
    exchanged[after] = after_id + ";" + before_result
    mutate("model-swapped-schedule-outcomes-preserve-totals", 21, trace=exchanged)
    premature = copy.deepcopy(rows[0]["trace"])
    premature.remove("native-cleanup")
    premature.insert(premature.index("native-success:4"), "native-cleanup")
    mutate("model-cleanup-before-terminal", 1, trace=premature)
    cases.append(("model-missing-scenario", copy.deepcopy(rows[:-1])))
    cases.append(("model-duplicate-scenario", copy.deepcopy(rows + [rows[0]])))
    if evidence_contract == TRACE_CONTRACT:
        cases.extend(_trace_corruption_controls(rows))
    return cases


def _trace_corruption_controls(rows):
    """Keep counters and summaries intact; challenge the recorded transitions."""
    cases = []

    def changed_trace(schedule):
        changed = copy.deepcopy(rows)
        row = next(item for item in changed[20]["schedules"] if item["id"] == schedule)
        return changed, row["trace"]

    def move(trace, name, anchor, after=False):
        source = next(index for index, entry in enumerate(trace) if entry["event"] == name)
        entry = trace.pop(source)
        target = next(index for index, item in enumerate(trace) if item["event"] == anchor)
        trace.insert(target + int(after), entry)

    changed = copy.deepcopy(rows)
    before = next(item for item in changed[20]["schedules"] if item["id"] == "CTPDX")
    after = next(item for item in changed[20]["schedules"] if item["id"] == "CXTPD")
    before["trace"], after["trace"] = after["trace"], before["trace"]
    # Preserve valid enclosing world labels so rejection reaches actual-action
    # and causal predicates instead of failing only the identity wrapper.
    for row in (before, after):
        for event in row["trace"]:
            event["world"] = row["id"]
    cases.append(("IO-EN10-exchanged-actual-traces-preserve-counters", changed))

    changed, trace = changed_trace("CTPDX")
    move(trace, "cancel-accepted", "native-success:4", after=True)
    cases.append(("IO-EN11-cancellation-accepted-after-terminal", changed))
    changed, trace = changed_trace("CTPDX")
    move(trace, "native-cleanup", "native-success:4")
    cases.append(("IO-EN12-cleanup-before-terminal", changed))
    changed, trace = changed_trace("CTPXD")
    move(trace, "publish-result", "process-retire", after=True)
    cases.append(("IO-EN13-publication-across-process-cutoff", changed))
    changed, trace = changed_trace("CTPDX")
    move(trace, "notification-deliver", "process-retire", after=True)
    cases.append(("IO-EN14-delivery-after-cutoff-preserve-totals", changed))
    changed, trace = changed_trace("CTPDX")
    move(trace, "operation-retire", "notification-deliver")
    cases.append(("IO-EN15-retirement-before-notification-settlement", changed))
    changed, trace = changed_trace("CTPDX")
    trace[:] = [event for event in trace if event["event"] != "action:C"]
    cases.append(("IO-EN16-missing-actual-action-preserve-summary", changed))
    changed, trace = changed_trace("CTPDX")
    retirement = next(event for event in trace if event["event"] == "operation-retire")
    trace.append(copy.deepcopy(retirement))
    cases.append(("IO-EN17-duplicate-terminal-settlement", changed))
    changed, trace = changed_trace("CTPDX")
    move(trace, "native-buffer-destroy", "native-success:4")
    cases.append(("IO-EN17-premature-native-buffer-destruction", changed))
    changed, trace = changed_trace("CTPDX")
    move(trace, "resource-destroy:1", "handle-close:1")
    cases.append(("model-resource-destroyed-before-last-handle", changed))
    changed, trace = changed_trace("CTPDX")
    next(event for event in trace if event["event"] == "native-cleanup")["operation"] = [19, 2]
    cases.append(("model-unrelated-operation-transition", changed))
    changed, trace = changed_trace("CTPDX")
    next(event for event in trace if event["event"] == "publish-result")["data_view"] = 2
    cases.append(("model-unrelated-publication-binding", changed))
    changed = copy.deepcopy(rows)
    changed[20]["schedules"][-1] = copy.deepcopy(changed[20]["schedules"][0])
    cases.append(("model-duplicate-actual-schedule-preserve-totals", changed))
    changed = copy.deepcopy(rows)
    del changed[20]["schedules"]
    del changed[20]["evidence_contract"]
    cases.append(("model-v1-observations-cannot-satisfy-v2", changed))
    return cases


def characterization_variations(rows, evidence_contract=TRACE_CONTRACT):
    validate(rows, evidence_contract=evidence_contract)
    return []  # All schedules and outcomes in this model profile are prescribed.


if __name__ == "__main__":
    observations = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
    validate(observations)
    controls = corruption_controls(observations)
    for name, changed in controls:
        try:
            validate(changed)
        except ValueError as error:
            print(f"{name}: rejected by semantic validation: {error}")
            continue
        raise SystemExit(f"false pass: {name}")
    print(f"21 model scenarios and {len(controls)} semantic corruption controls passed")
