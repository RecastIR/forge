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


def validate(rows):
    """Reject wrong identities, types, semantic outcomes and event order."""
    if type(rows) is not list:
        raise ValueError("model observations must be a list")
    _strict_equal(rows, list(_expected().values()), "model")


def corruption_controls(rows):
    """Coordinated row mutations to apply to raw and normalized observations."""
    validate(rows)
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
    return cases


def characterization_variations(rows):
    validate(rows)
    return []  # All schedules and outcomes in this model profile are prescribed.


if __name__ == "__main__":
    observations = [json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
    validate(observations)
    controls = corruption_controls(observations)
    for name, changed in controls:
        try:
            validate(changed)
        except ValueError:
            continue
        raise SystemExit(f"false pass: {name}")
    print(f"21 model scenarios and {len(controls)} semantic corruption controls passed")
