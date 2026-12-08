"""Independent replay for the bounded FS.1 v2 lifecycle observation contract.

This module does not import the Go producer or predict a trace from its success
flags. It replays identities and ownership sets, then binds each executed action
to its required operations. Historical v1 evidence has a narrower contract and
continues through the original validator.
"""

import copy
import itertools
import json


class LifecycleError(ValueError):
    def __init__(self, layer, reason):
        self.layer = layer
        self.reason = reason
        super().__init__(f"{layer}: {reason}")


def need(value, layer, reason):
    if not value:
        raise LifecycleError(layer, reason)


def same(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def equal(a, b, layer, reason):
    need(same(a, b), layer, f"{reason}: {a!r} != {b!r}")


def integer(value, minimum=0):
    need(type(value) is int and value >= minimum, "observation-schema", "invalid integer")
    return value


P1, P2 = "process-1", "process-2"
O1, O2 = "volume-A/object-1/incarnation-1", "volume-A/object-2/incarnation-1"
OLD, NEW = "volume-A/native-17/incarnation-1", "volume-A/native-17/incarnation-2"
A1, A2, A3 = "acquisition-1", "acquisition-2", "acquisition-3"
OP1 = "operation-1"


def binding(slot, generation=1, process=P1):
    return {"process": process, "slot": slot, "generation": generation}


B1, B2, B3, BT, BN = binding(1), binding(2), binding(3), binding(2, process=P2), binding(1, 2)
SCHEDULES = {
    "duplicate-source-close-target-retirement": list(itertools.permutations(["close-source", "publish", "retire-target"])),
    "operation-completion-retirement": list(itertools.permutations(["close-binding", "complete", "retire-process"])),
    "failed-publication-effects": list(itertools.product(["create", "truncate"], ["no-slot", "retirement"])),
    "namespace-replaced-before-destructive-commit": [("resolve", "replace", "validate")],
    "storage-pin-cannot-publish": [("pin", "close", "duplicate", "unpin")],
    "independent-open-versus-duplicate-position": [("open", "open", "duplicate", "read", "read")],
    "pending-open-reserves-sharing": [("reserve-read", "try-write", "abort-read", "reserve-write", "abort-write")],
    "native-id-and-handle-slot-reuse": [("open-old", "close-old", "reuse-native-id", "reuse-slot", "lookup-stale")],
}
STATE_KEYS = {"open", "object", "size", "position", "live", "pending", "operations", "storage_pins",
              "cleanup", "native_closed", "cleanup_count", "native_close_count"}
EVENT_FIELDS = {
    "process-create": {"process", "active"},
    "object-create": {"object", "size"},
    "name-bind": {"name", "object", "previous"},
    "reserve-open": {"process", "acquisition", "access", "share", "state"},
    "reserve-rejected": {"process", "object", "access", "share", "reason", "conflict_open"},
    "reserve-duplicate": {"handle", "process", "acquisition", "state"},
    "duplicate-rejected": {"handle", "process", "reason"},
    "publication-decision": {"acquisition", "process", "target_active", "pending", "slot_available", "accepted", "reason"},
    "publish": {"acquisition", "handle", "state"},
    "abort": {"acquisition", "process", "state"},
    "settlement-rejected": {"acquisition", "reason"},
    "close-binding": {"handle", "reason", "state"},
    "close-noop": {"handle", "reason"},
    "process-retire": {"process", "from", "to"},
    "admit-operation": {"operation", "handle", "state"},
    "commit-native-write": {"operation", "state"},
    "complete-operation": {"operation", "process", "state"},
    "delivery-decision": {"operation", "process", "execution_active", "decision", "reason"},
    "commit-create": {"acquisition", "name", "state"},
    "commit-truncate": {"acquisition", "name", "state"},
    "retain-storage": {"pin", "state"},
    "release-storage": {"pin", "state"},
    "read": {"handle", "state"},
    "semantic-cleanup": {"reason", "state"},
    "native-close": {"reason", "state"},
    "name-validation": {"name", "acquisition", "pinned", "current", "matched"},
    "slot-select": {"slot"},
}


def token(value):
    need(isinstance(value, dict) and value.keys() == {"process", "slot", "generation"},
         "handle-identity", "binding requires process, slot and incarnation")
    need(isinstance(value["process"], str), "handle-identity", "invalid binding process")
    return value["process"], integer(value["slot"], 1), integer(value["generation"], 1)


def spec(kind, **fields):
    return dict(event=kind, **fields)


class Replay:
    def __init__(self):
        self.processes = {}
        self.objects = {}
        self.names = {}
        self.opens = {}
        self.acquisitions = {}
        self.handles = {}
        self.generations = {}
        self.operations = {}
        self.pins = {}
        self.next_slot = 1
        self.publications = 0
        self.rejections = 0
        self.settlements = 0
        self.deliveries = 0
        self.decision = None
        self.delivery_due = None
        self.second_settlements = []
        self.name_matches = []
        self.cleanup_with_storage = False
        self.duplicate_failures = []
        self.reserve_failures = []

    def process(self, identity):
        need(identity in self.processes, "process-identity", "unknown process occurrence")
        return self.processes[identity]

    def acquisition(self, identity, pending=True):
        need(identity in self.acquisitions, "acquisition-identity", "unknown acquisition")
        a = self.acquisitions[identity]
        if pending:
            need(a["outcome"] == "pending", "acquisition-identity", "acquisition already settled")
        return a

    def operation(self, identity, pending=True):
        need(identity in self.operations, "operation-identity", "unknown operation")
        op = self.operations[identity]
        if pending:
            need(not op["completed"], "operation-identity", "operation already completed")
        return op

    def handle(self, value):
        key = token(value)
        need(key in self.handles, "handle-identity", "binding incarnation is not live")
        return self.handles[key]

    def live(self, number):
        return sum(o == number for o in self.handles.values())

    def pending(self, number):
        return sum(a["open"] == number and a["outcome"] == "pending" for a in self.acquisitions.values())

    def ops(self, number):
        return sum(o["open"] == number and not o["completed"] for o in self.operations.values())

    def storage(self, number):
        return sum(o == number for o in self.pins.values())

    def snapshot(self, number):
        o = self.opens[number]
        return {"open": number, "object": o["object"], "size": self.objects[o["object"]],
                "position": o["position"], "live": self.live(number), "pending": self.pending(number),
                "operations": self.ops(number), "storage_pins": self.storage(number),
                "cleanup": o["cleanup"], "native_closed": o["closed"],
                "cleanup_count": int(o["cleanup"]), "native_close_count": int(o["closed"])}

    def conflicts(self, identity, access, share):
        # Both directions, expressed per category independently of Go's bit-mask expression.
        return [number for number, o in self.opens.items() if o["object"] == identity and not o["cleanup"]
                and any((access & bit and not o["share"] & bit) or (o["access"] & bit and not share & bit)
                        for bit in (1, 2, 4))]

    def add_acquisition(self, identity, number, process):
        equal(identity, f"acquisition-{len(self.acquisitions) + 1}", "acquisition-identity", "stable acquisition identity")
        self.acquisitions[identity] = {"open": number, "process": process, "outcome": "pending"}

    def apply(self, row):
        need(isinstance(row, dict), "observation-schema", "event must be an object")
        kind = row.get("event")
        need(kind in EVENT_FIELDS, "observation-schema", f"unknown transition {kind!r}")
        equal(set(row), EVENT_FIELDS[kind] | {"event"}, "observation-schema", "transition fields")
        if self.decision is not None:
            expected = "publish" if self.decision[1] else "abort"
            equal(kind, expected, "publication-admission", "publication decision must settle immediately")
            equal(row.get("acquisition"), self.decision[0], "acquisition-identity", "decision settles another acquisition")
        if self.delivery_due is not None:
            equal(kind, "delivery-decision", "delivery-admission", "completion must record its delivery decision")
            equal(row.get("operation"), self.delivery_due, "operation-identity", "delivery belongs to another operation")
        number = None
        if "state" in row:
            state = row["state"]
            need(isinstance(state, dict) and state.keys() == STATE_KEYS, "observation-schema", "open state fields")
            number = integer(state["open"], 1)
            if kind != "reserve-open":
                need(number in self.opens, "open-identity", "unknown open instance")
                need(not self.opens[number]["closed"], "native-ownership", "transition after final native destruction")
        if kind == "process-create":
            equal(row["process"], f"process-{len(self.processes) + 1}", "process-identity", "stable process identity")
            equal(row["active"], True, "process-admission", "new process admission")
            self.processes[row["process"]] = True
        elif kind == "object-create":
            identity = row["object"]
            need(isinstance(identity, str) and identity and identity not in self.objects,
                 "object-identity", "missing or reused object incarnation")
            self.objects[identity] = integer(row["size"])
            if identity == NEW:
                need(all(o["closed"] for o in self.opens.values() if o["object"] == OLD),
                     "object-identity", "native identity reused before previous lifetime ended")
        elif kind == "name-bind":
            need(row["object"] in self.objects, "object-identity", "name binds unknown object")
            equal(row["previous"], self.names.get(row["name"], ""), "namespace-identity", "previous name binding")
            self.names[row["name"]] = row["object"]
        elif kind == "reserve-open":
            need(self.process(row["process"]), "process-admission", "new acquisition after retirement")
            equal(number, len(self.opens) + 1, "open-identity", "stable open identity")
            identity = row["state"]["object"]
            need(identity in self.objects, "object-identity", "acquisition of unknown object")
            access, share = integer(row["access"], 1), integer(row["share"])
            need(access <= 7 and share <= 7, "sharing-admission", "access/share category range")
            need(not self.conflicts(identity, access, share), "sharing-admission", "bidirectional sharing conflict")
            self.opens[number] = {"object": identity, "access": access, "share": share,
                                  "position": 0, "cleanup": False, "closed": False}
            self.add_acquisition(row["acquisition"], number, row["process"])
        elif kind == "reserve-rejected":
            active = self.process(row["process"])
            need(row["object"] in self.objects, "object-identity", "rejected reserve object")
            conflicts = self.conflicts(row["object"], integer(row["access"], 1), integer(row["share"]))
            reason = "target-retired" if not active else "sharing-conflict"
            need(not active or conflicts, "sharing-admission", "rejection lacks an admission conflict")
            equal(row["reason"], reason, "sharing-admission", "reserve rejection reason")
            equal(row["conflict_open"], conflicts[0] if active else 0, "sharing-admission", "conflicting open identity")
            self.rejections += 1
            self.reserve_failures.append(row)
        elif kind in ("reserve-duplicate", "duplicate-rejected"):
            key = token(row["handle"])
            target_active = self.process(row["process"])
            reason = "stale-binding"
            if key in self.handles:
                existing = self.opens[self.handles[key]]
                reason = ("source-retired" if not self.process(key[0]) else "target-retired" if not target_active
                          else "open-cleaned" if existing["cleanup"] else "")
            if kind == "duplicate-rejected":
                need(reason, "handle-identity", "live admitted duplicate wrongly rejected")
                equal(row["reason"], reason, "handle-identity", "duplicate rejection reason")
                self.rejections += 1
                self.duplicate_failures.append(row)
            else:
                need(not reason, "handle-identity", "duplicate lacks source or target admission")
                equal(number, self.handles[key], "handle-identity", "duplicate changed open identity")
                self.add_acquisition(row["acquisition"], number, row["process"])
        elif kind == "publication-decision":
            a = self.acquisition(row["acquisition"])
            equal(row["process"], a["process"], "process-identity", "publication target")
            active = self.process(a["process"])
            equal(row["target_active"], active, "publication-admission", "publication target admission at decision")
            equal(row["pending"], True, "publication-admission", "publication requires unsettled acquisition")
            need(type(row["slot_available"]) is bool, "publication-admission", "slot admission must be boolean")
            reason = ("target-retired" if not active else "open-cleaned" if self.opens[a["open"]]["cleanup"]
                      else "no-slot" if not row["slot_available"] else "admitted")
            equal(row["reason"], reason, "publication-admission", "publication decision reason")
            equal(row["accepted"], reason == "admitted", "publication-admission", "publication admission decision")
            self.decision = row["acquisition"], reason == "admitted"
            if reason != "admitted":
                self.rejections += 1
        elif kind == "publish":
            a = self.acquisition(row["acquisition"])
            equal(self.decision, (row["acquisition"], True), "publication-admission", "publication lacks accepted decision")
            equal(number, a["open"], "acquisition-identity", "publication changed acquired open")
            wanted = binding(self.next_slot, self.generations.get(self.next_slot, 0) + 1, a["process"])
            equal(row["handle"], wanted, "handle-identity", "published binding incarnation")
            need(not any(k[1] == self.next_slot for k in self.handles), "handle-identity", "publication overwrites live slot")
            self.generations[self.next_slot] = wanted["generation"]
            self.next_slot += 1
            self.handles[token(row["handle"])] = number
            a["outcome"] = "published"
            self.decision = None
            self.publications += 1
            self.settlements += 1
        elif kind == "abort":
            a = self.acquisition(row["acquisition"])
            equal(number, a["open"], "acquisition-identity", "abort changed acquired open")
            equal(row["process"], a["process"], "process-identity", "abort target")
            a["outcome"] = "aborted"
            self.decision = None
            self.settlements += 1
        elif kind == "settlement-rejected":
            a = self.acquisition(row["acquisition"], pending=False)
            need(a["outcome"] != "pending", "acquisition-identity", "second settlement rejection lacks prior settlement")
            equal(row["reason"], "already-settled", "acquisition-identity", "second settlement reason")
            self.second_settlements.append(row["acquisition"])
        elif kind == "close-binding":
            equal(number, self.handle(row["handle"]), "handle-identity", "closure changed open")
            need(row["reason"] in ("explicit", "retirement"), "handle-identity", "unknown closure reason")
            if row["reason"] == "retirement":
                need(not self.process(row["handle"]["process"]), "retirement-causality", "retirement closure precedes cutoff")
            del self.handles[token(row["handle"])]
        elif kind == "close-noop":
            need(token(row["handle"]) not in self.handles, "handle-identity", "no-effect close omitted live binding")
            equal(row["reason"], "absent-binding", "handle-identity", "no-effect close reason")
        elif kind == "process-retire":
            need(self.process(row["process"]), "retirement-causality", "repeated process retirement")
            equal([row["from"], row["to"]], ["active", "retired"], "retirement-causality", "admission transition")
            self.processes[row["process"]] = False
        elif kind == "admit-operation":
            equal(number, self.handle(row["handle"]), "handle-identity", "operation changed open")
            need(self.process(row["handle"]["process"]) and not self.opens[number]["cleanup"],
                 "operation-admission", "operation lacks live process/open admission")
            identity = row["operation"]
            equal(identity, f"operation-{len(self.operations) + 1}", "operation-identity", "stable operation identity")
            self.operations[identity] = {"open": number, "process": row["handle"]["process"],
                                         "completed": False, "committed": False, "delivered": None}
        elif kind == "commit-native-write":
            op = self.operation(row["operation"])
            equal(number, op["open"], "operation-identity", "native write changed open")
            need(not op["committed"], "external-effect", "native write committed twice")
            self.objects[self.opens[number]["object"]] = 4
            op["committed"] = True
        elif kind == "complete-operation":
            op = self.operation(row["operation"])
            equal(number, op["open"], "operation-identity", "completion changed open")
            equal(row["process"], op["process"], "process-identity", "completion target")
            need(op["committed"], "external-effect", "modeled write must commit before completion")
            op["completed"] = True
            self.delivery_due = row["operation"]
        elif kind == "delivery-decision":
            op = self.operation(row["operation"], pending=False)
            need(op["completed"] and op["delivered"] is None, "delivery-admission", "delivery without unique native completion")
            equal(row["process"], op["process"], "process-identity", "guest delivery target")
            active = self.process(op["process"])
            equal(row["execution_active"], active, "delivery-admission", "delivery execution admission at decision")
            equal(row["decision"], "delivered" if active else "suppressed", "delivery-admission", "guest delivery cutoff")
            equal(row["reason"], "execution-active" if active else "execution-retired", "delivery-admission", "guest delivery reason")
            op["delivered"] = active
            self.deliveries += int(active)
            self.delivery_due = None
        elif kind in ("commit-create", "commit-truncate"):
            a = self.acquisition(row["acquisition"])
            equal(number, a["open"], "acquisition-identity", "external effect changed open")
            identity = self.opens[number]["object"]
            if kind == "commit-create":
                need(row["name"] not in self.names, "external-effect", "creation replaced existing name")
            else:
                equal(self.names.get(row["name"]), identity, "external-effect", "truncate name differs from pinned object")
            self.objects[identity] = 0
            self.names[row["name"]] = identity
        elif kind == "retain-storage":
            need(row["pin"] not in self.pins and not self.opens[number]["cleanup"],
                 "storage-identity", "storage retention lacks live owner or repeats identity")
            self.pins[row["pin"]] = number
        elif kind == "release-storage":
            need(row["pin"] in self.pins, "storage-identity", "unknown or released storage pin")
            equal(number, self.pins[row["pin"]], "storage-identity", "storage release changed open")
            del self.pins[row["pin"]]
        elif kind == "read":
            equal(number, self.handle(row["handle"]), "handle-identity", "read changed open")
            need(self.process(row["handle"]["process"]), "operation-admission", "read after process cutoff")
            self.opens[number]["position"] += 1
        elif kind == "semantic-cleanup":
            o = self.opens[number]
            need(not o["cleanup"] and self.live(number) == self.pending(number) == 0,
                 "semantic-ownership", "cleanup before live/pending ownership settled or repeated cleanup")
            equal(row["reason"], "no-live-or-pending-ownership", "semantic-ownership", "cleanup eligibility reason")
            o["cleanup"] = True
            if self.storage(number):
                self.cleanup_with_storage = True
        elif kind == "native-close":
            o = self.opens[number]
            need(o["cleanup"] and self.ops(number) == self.storage(number) == 0,
                 "native-ownership", "native destruction before operation/storage settlement")
            equal(row["reason"], "cleanup-and-all-retention-settled", "native-ownership", "native destruction reason")
            o["closed"] = True
        elif kind == "name-validation":
            a = self.acquisition(row["acquisition"])
            pinned = self.opens[a["open"]]["object"]
            current = self.names.get(row["name"])
            equal([row["pinned"], row["current"], row["matched"]], [pinned, current, pinned == current],
                  "namespace-identity", "name validation differs from pinned and current bindings")
            self.name_matches.append(pinned == current)
        elif kind == "slot-select":
            slot = integer(row["slot"], 1)
            need(slot in self.generations and not any(k[1] == slot for k in self.handles),
                 "handle-identity", "slot reuse before prior binding removal")
            self.next_slot = slot
        if number is not None:
            equal(row["state"], self.snapshot(number), "ownership-state", f"state after {kind}")

    def quiescent(self):
        need(self.decision is None and self.delivery_due is None, "action-causality", "unfinished action decision")
        need(all(self.processes[k[0]] for k in self.handles), "retirement-causality", "retired process retained a binding")
        for number, o in self.opens.items():
            if self.live(number) == self.pending(number) == 0:
                need(o["cleanup"], "semantic-ownership", "eligible semantic cleanup omitted")
            if o["cleanup"] and self.ops(number) == self.storage(number) == 0:
                need(o["closed"], "native-ownership", "eligible native destruction omitted")

    def close_spec(self, handle, reason="explicit"):
        if token(handle) in self.handles:
            return spec("close-binding", handle=handle, reason=reason)
        return spec("close-noop", handle=handle, reason="absent-binding")

    def retire_specs(self, process):
        rows = [spec("process-retire", process=process)]
        for key in sorted(self.handles, key=lambda k: k[1]):
            if key[0] == process:
                rows.append(spec("close-binding", handle=binding(key[1], key[2], key[0]), reason="retirement"))
        return rows

    def publication_specs(self, acquisition, handle, slot=True):
        a = self.acquisition(acquisition)
        accepted = self.process(a["process"]) and slot
        return [spec("publication-decision", acquisition=acquisition, slot_available=slot),
                spec("publish", acquisition=acquisition, handle=handle) if accepted else spec("abort", acquisition=acquisition)]


def initial_specs(name, schedule):
    rows = [spec("process-create", process=P1)]
    size = {"duplicate-source-close-target-retirement": 7, "operation-completion-retirement": 0,
            "failed-publication-effects": 8, "namespace-replaced-before-destructive-commit": 7,
            "storage-pin-cannot-publish": 2, "independent-open-versus-duplicate-position": 8,
            "pending-open-reserves-sharing": 8, "native-id-and-handle-slot-reuse": 3}[name]
    identity = OLD if name == "native-id-and-handle-slot-reuse" else O1
    if name == "duplicate-source-close-target-retirement":
        rows.append(spec("process-create", process=P2))
    rows.append(spec("object-create", object=identity, size=size))
    if name == "namespace-replaced-before-destructive-commit":
        return rows + [spec("object-create", object=O2, size=9), spec("name-bind", name="file", object=O1)]
    if name == "failed-publication-effects" and schedule[0] == "truncate":
        rows.append(spec("name-bind", name="file", object=O1))
    if name in ("duplicate-source-close-target-retirement", "operation-completion-retirement",
                "failed-publication-effects", "storage-pin-cannot-publish"):
        access = 2 if name in ("operation-completion-retirement", "failed-publication-effects") else 1
        share = 1 if name == "duplicate-source-close-target-retirement" else 7
        rows.append(spec("reserve-open", process=P1, acquisition=A1, access=access, share=share))
        if name != "failed-publication-effects":
            rows.extend([spec("publication-decision", acquisition=A1, slot_available=True),
                         spec("publish", acquisition=A1, handle=B1)])
        if name == "duplicate-source-close-target-retirement":
            rows.append(spec("reserve-duplicate", handle=B1, process=P2, acquisition=A2))
        if name == "operation-completion-retirement":
            rows.extend([spec("admit-operation", operation=OP1, handle=B1), spec("commit-native-write", operation=OP1)])
    return rows


def action_specs(replay, name, schedule, phase, action, index):
    if phase == "setup":
        return initial_specs(name, schedule)
    if phase == "check":
        return [spec("settlement-rejected", acquisition=A2 if name.startswith("duplicate-") else A1)]
    if phase == "teardown":
        handles = [B1, B2, B3] if name == "independent-open-versus-duplicate-position" else [BN]
        return [replay.close_spec(h) for h in handles]
    if name == "duplicate-source-close-target-retirement":
        if action == "close-source":
            return [replay.close_spec(B1)]
        if action == "retire-target":
            return replay.retire_specs(P2)
        return replay.publication_specs(A2, BT)
    if name == "operation-completion-retirement":
        if action == "close-binding":
            return [replay.close_spec(B1)]
        if action == "retire-process":
            return replay.retire_specs(P1)
        return [spec("complete-operation", operation=OP1, process=P1), spec("delivery-decision", operation=OP1, process=P1)]
    if name == "failed-publication-effects":
        if index == 0:
            return [spec("commit-" + action, acquisition=A1, name="file")]
        if action == "retirement":
            return replay.retire_specs(P1) + [spec("publication-decision", acquisition=A1, slot_available=True), spec("abort", acquisition=A1)]
        return replay.publication_specs(A1, B1, slot=False)
    if name == "namespace-replaced-before-destructive-commit":
        return {"resolve": [spec("reserve-open", acquisition=A1, process=P1, access=2, share=7, state={"open": 1, "object": O1})],
                "replace": [spec("name-bind", name="file", object=O2)],
                "validate": [spec("name-validation", acquisition=A1, name="file", pinned=O1, current=O2, matched=False), spec("abort", acquisition=A1)]}[action]
    if name == "storage-pin-cannot-publish":
        return {"pin": [spec("retain-storage", pin="storage-1")], "close": [replay.close_spec(B1)],
                "duplicate": [spec("duplicate-rejected", handle=B1, process=P1)],
                "unpin": [spec("release-storage", pin="storage-1")]}[action]
    if name == "independent-open-versus-duplicate-position":
        if index < 2:
            a, b = (A1, B1) if index == 0 else (A2, B2)
            return [spec("reserve-open", acquisition=a, process=P1, access=1, share=7),
                    spec("publication-decision", acquisition=a, slot_available=True), spec("publish", acquisition=a, handle=b)]
        if action == "duplicate":
            return [spec("reserve-duplicate", acquisition=A3, handle=B1, process=P1),
                    spec("publication-decision", acquisition=A3, slot_available=True), spec("publish", acquisition=A3, handle=B3)]
        return [spec("read", handle=B1 if index == 3 else B3)]
    if name == "pending-open-reserves-sharing":
        return {"reserve-read": [spec("reserve-open", acquisition=A1, process=P1, access=1, share=1)],
                "try-write": [spec("reserve-rejected", process=P1, object=O1, access=2, share=7)],
                "abort-read": [spec("abort", acquisition=A1)],
                "reserve-write": [spec("reserve-open", acquisition=A2, process=P1, access=2, share=7)],
                "abort-write": [spec("abort", acquisition=A2)]}[action]
    return {"open-old": [spec("reserve-open", acquisition=A1, process=P1, access=1, share=7),
                         spec("publication-decision", acquisition=A1, slot_available=True), spec("publish", acquisition=A1, handle=B1)],
            "close-old": [replay.close_spec(B1)],
            "reuse-native-id": [spec("object-create", object=NEW, size=6),
                                spec("reserve-open", acquisition=A2, process=P1, access=1, share=7, state={"open": 2, "object": NEW})],
            "reuse-slot": [spec("slot-select", slot=1), spec("publication-decision", acquisition=A2, slot_available=True),
                           spec("publish", acquisition=A2, handle=BN)],
            "lookup-stale": [spec("duplicate-rejected", handle=B1, process=P1)]}[action]


def expected_facts(replay, name):
    if name == "duplicate-source-close-target-retirement":
        return {"duplicate_published": replay.acquisitions[A2]["outcome"] == "published", "target_active": replay.processes[P2],
                "second_settlement_rejected": replay.second_settlements == [A2]}
    if name == "operation-completion-retirement":
        return {"committed_size": replay.objects[O1], "guest_deliveries": replay.deliveries, "process_active": replay.processes[P1]}
    if name == "failed-publication-effects":
        return {"published": replay.acquisitions[A1]["outcome"] == "published", "name_survives": replay.names.get("file") == O1,
                "size": replay.objects[O1], "second_settlement_rejected": replay.second_settlements == [A1]}
    if name == "namespace-replaced-before-destructive-commit":
        return {"identity_matches": replay.name_matches == [True], "old_size": replay.objects[O1],
                "replacement_size": replay.objects[O2], "published": bool(replay.publications)}
    if name == "storage-pin-cannot-publish":
        return {"cleanup_while_storage_retained": replay.cleanup_with_storage, "acquisition_rejected": bool(replay.duplicate_failures)}
    if name == "independent-open-versus-duplicate-position":
        a, b = replay.opens[1], replay.opens[2]
        return {"shared_position": a["position"], "independent_position": b["position"],
                "same_object": a["object"] == b["object"], "same_open": replay.acquisitions[A1]["open"] == replay.acquisitions[A2]["open"]}
    if name == "pending-open-reserves-sharing":
        return {"while_pending_rejected": bool(replay.reserve_failures), "after_abort_admitted": A2 in replay.acquisitions,
                "unchanged_size": replay.objects[O1]}
    return {"stale_rejected": bool(replay.duplicate_failures), "new_binding_correct": replay.opens[2]["object"] == NEW,
            "old_identity": replay.opens[1]["object"], "new_identity": replay.opens[2]["object"],
            "old_generation": 1, "new_generation": replay.generations[1]}


def scenario(row):
    equal(set(row), {"id", "name", "schedule", "facts", "trace", "publications", "rejections", "settlements"},
          "observation-schema", "scenario fields")
    equal(row["id"], "FS-Q07", "observation-schema", "scenario family")
    name, schedule = row["name"], row["schedule"]
    need(name in SCHEDULES and isinstance(schedule, list) and tuple(schedule) in SCHEDULES[name],
         "schedule-causality", "unknown bounded schedule")
    expected_actions = [("setup", "initialize")] + [("schedule", action) for action in schedule]
    if name in ("duplicate-source-close-target-retirement", "failed-publication-effects"):
        expected_actions.append(("check", "second-settlement"))
    if name == "independent-open-versus-duplicate-position":
        expected_actions.append(("teardown", "close-all"))
    if name == "native-id-and-handle-slot-reuse":
        expected_actions.append(("teardown", "close-new"))
    trace = row["trace"]
    need(isinstance(trace, list) and trace, "observation-schema", "missing lifecycle trace")
    replay, offset = Replay(), 0
    for step, (phase, action) in enumerate(expected_actions):
        need(offset < len(trace), "schedule-causality", "declared action was not executed")
        equal(trace[offset], {"event": "action-begin", "phase": phase, "action": action},
              "schedule-causality", "executed action order differs from declared schedule")
        offset += 1
        expected = action_specs(replay, name, schedule, phase, action, step - 1)
        primary = []
        while offset < len(trace) and trace[offset].get("event") != "action-end":
            event = trace[offset]
            replay.apply(event)
            if event["event"] not in ("semantic-cleanup", "native-close"):
                primary.append(event)
            offset += 1
        need(offset < len(trace), "schedule-causality", "action never completed")
        equal(trace[offset], {"event": "action-end"}, "observation-schema", "action end fields")
        offset += 1
        equal(len(primary), len(expected), "action-causality", f"{action} transition inventory")
        for actual, required in zip(primary, expected):
            for key, value in required.items():
                if key == "state":
                    for field, expected_value in value.items():
                        equal(actual["state"][field], expected_value, "action-causality", f"{action} requires {field}")
                else:
                    equal(actual.get(key), value, "action-causality", f"{action} must execute its required {key}")
        replay.quiescent()
    equal(offset, len(trace), "schedule-causality", "unexpected action or transition after schedule")
    for number, o in replay.opens.items():
        need(o["closed"] and replay.live(number) == replay.pending(number) == replay.ops(number) == replay.storage(number) == 0,
             "native-ownership", "final ownership obligations remain")
    equal(row["facts"], expected_facts(replay, name), "aggregate-facts", "facts differ from recorded transitions")
    equal([row[k] for k in ("publications", "rejections", "settlements")],
          [replay.publications, replay.rejections, replay.settlements], "aggregate-facts", "counters differ from transitions")


def validate(doc):
    equal(doc.get("schema"), "forge-fs-model-v2", "observation-schema", "model schema")
    equal(doc.get("platform"), "model", "observation-schema", "model platform")
    equal(doc.get("scope"), "bounded logical schedules; no native or production qualification", "observation-schema", "model scope")
    equal(doc.get("sharing_scope"), "nonempty read/write/delete categories only; metadata-only opens are not modeled",
          "observation-schema", "sharing scope")
    env = doc.get("environment")
    need(isinstance(env, dict), "observation-schema", "model environment")
    for key in ("os", "architecture", "filesystem", "compiler"):
        need(isinstance(env.get(key), str) and env[key], "observation-schema", f"missing environment {key}")
    required = [(1, 1, 1, 1), (2, 7, 1, 1), (1, 0, 2, 7), (4, 7, 1, 3),
                (1, 0, 1, 7), (2, 7, 1, 0), (3, 7, 1, 7), (4, 7, 4, 7)]
    rows = doc.get("sharing_rows")
    need(isinstance(rows, list) and len(rows) == 8, "sharing-admission", "selected sharing inventory")
    for row, values in zip(rows, required):
        equal(set(row), {"new_access", "new_share", "old_access", "old_share", "compatible"}, "observation-schema", "sharing fields")
        equal([row[k] for k in ("new_access", "new_share", "old_access", "old_share")], list(values), "sharing-admission", "sharing tuple")
        a, s, old_a, old_s = values
        expected = all(not (a & bit) or old_s & bit for bit in (1, 2, 4)) and all(not (old_a & bit) or s & bit for bit in (1, 2, 4))
        equal(row["compatible"], bool(expected), "sharing-admission", "bidirectional sharing admission")
    scenarios = doc.get("scenarios")
    need(isinstance(scenarios, list) and len(scenarios) == 21, "schedule-causality", "bounded schedule inventory")
    observed = {name: [] for name in SCHEDULES}
    for row in scenarios:
        scenario(row)
        observed[row["name"]].append(tuple(row["schedule"]))
    equal(observed, SCHEDULES, "schedule-causality", "complete deterministic schedule inventory")


def _row(doc, name, schedule=None):
    return next(row for row in doc["scenarios"] if row["name"] == name and (schedule is None or row["schedule"] == schedule))


def _event(row, kind, **fields):
    return next(event for event in row["trace"] if event["event"] == kind and all(event.get(k) == v for k, v in fields.items()))


def self_check(doc, validate_views=None):
    """Mutations coordinate raw/normalized callers; failures identify their layer."""
    validate(doc)
    controls = []

    def check(identity, description, layers, mutate):
        changed = copy.deepcopy(doc)
        mutate(changed)
        try:
            # The coordinated views clear transport equality before reaching
            # lifecycle semantics. The callback lets validate.py exercise its
            # actual raw/normalized path without a circular module import.
            raw = json.dumps(changed)
            normalized = copy.deepcopy(changed)
            if validate_views is None:
                parsed = json.loads(raw)
                equal(parsed, normalized, "observation-schema", "coordinated raw/normalized control")
                validate(parsed)
            else:
                validate_views(raw, normalized, "model")
        except LifecycleError as error:
            need(error.layer in layers, "control-isolation", f"{identity} reached {error.layer}, expected {layers}")
            controls.append({"id": identity, "corruption": description, "layer": error.layer, "reason": error.reason})
        else:
            raise LifecycleError("control-isolation", f"negative control accepted: {identity}")

    dup = "duplicate-source-close-target-retirement"
    completion = "operation-completion-retirement"

    def exchange(d, name, one, two):
        a, b = _row(d, name, one), _row(d, name, two)
        a["trace"], b["trace"] = b["trace"], a["trace"]

    check("FS-N01", "exchange valid duplication traces", {"schedule-causality"},
          lambda d: exchange(d, dup, ["close-source", "publish", "retire-target"], ["publish", "close-source", "retire-target"]))
    check("FS-N02", "exchange valid completion traces", {"schedule-causality"},
          lambda d: exchange(d, completion, ["close-binding", "complete", "retire-process"], ["complete", "close-binding", "retire-process"]))
    check("FS-N02-retirement", "exchange traces whose retirement cutoff previously was unobservable", {"schedule-causality"},
          lambda d: exchange(d, completion, ["close-binding", "retire-process", "complete"], ["retire-process", "close-binding", "complete"]))

    def publication_cutoff(d):
        r = _row(d, dup, ["close-source", "retire-target", "publish"])
        decision = _event(r, "publication-decision", acquisition=A2)
        r["trace"].remove(decision)
        r["trace"].insert(r["trace"].index(_event(r, "process-retire")), decision)
    check("FS-N03", "move rejected publication decision before target retirement", {"publication-admission"}, publication_cutoff)

    def post_terminal_delivery(d):
        r = _row(d, completion, ["retire-process", "complete", "close-binding"])
        _event(r, "delivery-decision").update(execution_active=True, decision="delivered", reason="execution-active")
        r["facts"]["guest_deliveries"] = 1
    check("FS-N04", "claim delivery after execution cutoff with coordinated aggregate", {"delivery-admission"}, post_terminal_delivery)

    def wrong_incarnation(d):
        _event(_row(d, dup), "close-binding")["handle"]["generation"] = 2
    check("FS-N05", "close another binding incarnation", {"handle-identity"}, wrong_incarnation)
    check("FS-N06-acquisition", "settle unknown acquisition", {"acquisition-identity"},
          lambda d: _event(_row(d, "failed-publication-effects"), "abort").update(acquisition=A2))
    check("FS-N06-operation", "complete unknown operation", {"operation-identity"},
          lambda d: _event(_row(d, completion), "complete-operation").update(operation="operation-2"))

    def omit_retirement(d):
        r = _row(d, dup, ["close-source", "retire-target", "publish"])
        r["trace"].remove(_event(r, "process-retire"))
    check("FS-N07", "omit process retirement while preserving executed action marker", {"action-causality"}, omit_retirement)
    check("FS-N08", "aggregate delivery contradicts actual decision", {"aggregate-facts"},
          lambda d: _row(d, completion)["facts"].update(guest_deliveries=0))

    # Relabeling exchanged envelopes cannot turn different operations into the
    # promised action. This guards against only comparing two producer labels.
    def relabel_body(d):
        r = _row(d, dup)
        close = _event(r, "action-begin", action="close-source")
        publish = _event(r, "action-begin", action="publish")
        close["action"], publish["action"] = publish["action"], close["action"]
        r["schedule"][0], r["schedule"][1] = r["schedule"][1], r["schedule"][0]
    check("FS-N01-action-body", "relabel action and schedule but retain wrong executed body", {"action-causality"}, relabel_body)

    def remove_noop(d):
        r = _row(d, completion, ["retire-process", "complete", "close-binding"])
        r["trace"].remove(_event(r, "close-noop"))
    check("FS-N07-noop", "omit no-effect close while preserving its action envelope", {"action-causality"}, remove_noop)

    # Keep ownership, retained effects and sharing regressions in the v2 scope,
    # independently of the still-retained legacy v1 controls.
    check("v2-one-way-sharing", "accept a bidirectional sharing conflict", {"sharing-admission"},
          lambda d: d["sharing_rows"][2].update(compatible=True))
    check("v2-typed-ownership", "replace integer pending count with float", {"ownership-state"},
          lambda d: _event(_row(d, dup), "reserve-open")["state"].update(pending=1.0))
    check("v2-typed-facts", "replace boolean settlement fact with integer", {"aggregate-facts"},
          lambda d: _row(d, dup)["facts"].update(second_settlement_rejected=1))

    def premature_cleanup(d):
        r = _row(d, dup)
        cleanup = copy.deepcopy(_event(r, "semantic-cleanup"))
        r["trace"].insert(r["trace"].index(_event(r, "close-binding")) + 1, cleanup)
    check("v2-cleanup-with-pending-acquisition", "clean open while duplicate acquisition remains pending",
          {"semantic-ownership"}, premature_cleanup)

    def premature_destruction(d, name):
        r = _row(d, name)
        closed = copy.deepcopy(_event(r, "native-close"))
        r["trace"].insert(r["trace"].index(_event(r, "semantic-cleanup")) + 1, closed)
    check("v2-destroy-with-operation", "destroy native owner while admitted operation remains",
          {"native-ownership"}, lambda d: premature_destruction(d, completion))
    check("v2-destroy-with-storage", "destroy native owner while storage pin remains",
          {"native-ownership"}, lambda d: premature_destruction(d, "storage-pin-cannot-publish"))

    def double_close(d):
        r = _row(d, dup)
        closed = _event(r, "native-close")
        r["trace"].insert(r["trace"].index(closed) + 1, copy.deepcopy(closed))
    check("v2-repeated-native-destruction", "destroy the same native owner twice", {"native-ownership"}, double_close)

    def rollback_effect(d):
        r = _row(d, "failed-publication-effects")
        for event in r["trace"]:
            if event["event"] in ("abort", "semantic-cleanup", "native-close"):
                event["state"]["size"] = 8
        r["facts"]["size"] = 8
    check("v2-committed-effect-rollback", "claim publication failure undoes committed native size effect",
          {"ownership-state"}, rollback_effect)
    check("v2-duplicate-position-divergence", "claim duplicate read used an independent cursor", {"ownership-state"},
          lambda d: _event(_row(d, "independent-open-versus-duplicate-position"), "read", handle=B3)["state"].update(position=1))
    return controls


def positive_check(doc):
    validate(doc)
    r = _row(doc, "operation-completion-retirement", ["retire-process", "complete", "close-binding"])
    need(any(e["event"] == "close-noop" for e in r["trace"]), "control-isolation", "positive no-effect close missing")
    return ["all-21-schedules-and-eight-sharing-tuples", "retirement-before-close-records-executed-noop",
            "native-write-commits-before-all-completion-permutations", "storage-pin-survives-semantic-cleanup"]
