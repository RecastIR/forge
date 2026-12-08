#!/usr/bin/env python3
"""Validate a selected PATCH.1 capture without executing historical producers.

The caller selects exact producer and reviewed capture commits. Their committed
objects, not current source or identities chosen by a receipt, bind the record.
This establishes retained integrity and recorded model outcomes, not execution
attestation, native qualification or semantic equivalence of current source.
"""

import argparse
import ast
import base64
import copy
import json
from pathlib import Path
import re
import stat
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from historical_history import AvailableHistory, ApplicabilityHistory  # noqa: E402
from evidence_revisions import (  # noqa: E402
    APPLICABILITY_SCOPE, MissingEvidence, Observation, compare, require_commit, sha256,
)

BASELINE = "9860bc2bac5a7536ffa863abd8b00b4685ccf24b"
PREFIX = "docs/research/binary-modification/patch1"
SHARED_SOURCES = {
    "docs/binary-transformation.md", "docs/research/evidence_revisions.py",
    "docs/research/binary-modification/historical_history.py",
    PREFIX + "/inventory-v1.json",
}
REQUIRED_SOURCES = {
    "main.go", "identity.go", "fixture.go", "plan.go", "experiments.go",
    "model_test.go", "qualification.go", "qualification_test.go",
    "verify_history.py", "test_history.py",
}
LANES = {
    "forge-original", "forge-derived", "windows-reference", "darwin-original",
    "darwin-derived", "publication-failure", "sealed-code",
}
REQUIRED_COMMANDS = {"go-test", "go-vet", "go-build", "gofmt", "model", "history-tests"}
MAX_FILE_BYTES = 16 << 20
INVENTORY_V2 = PREFIX + "/inventory-v2.json"
TRANSFORMATION_CONTRACT = "PATCH.1/model-v1"
IDENTITY_VERSION = "PATCH.1/identity-v1"
MODEL_PROFILE = "synthetic-pe32plus-amd64-mov32-v1"
MODEL_GUEST = "windows-amd64-pe32plus"
PROCESSING_VERSION = "PATCH.1a/processing-v2"
REPRODUCTION_SOURCE = "9a3a1a770b0b8c5a5fa6fd0235464c1737d0fc67"
RECONCILED_MAIN = "49405676941d95289b7e6fd7d3993eed2519ae0f"
DEFAULT_LIMITS = {
    "image_bytes": 1 << 20, "inventory_operations": 32, "target_bytes": 64,
    "total_target_bytes": 1024, "canonical_plan_bytes": 64 << 10,
    "diagnostic_bytes": 4096,
}


def report_version(source_bytes):
    # The independently selected producer tree chooses the version. A current
    # inventory or a receipt's schema cannot downgrade the selected contract.
    return 2 if INVENTORY_V2 in source_bytes else 1


def unsigned(value, label="unsigned integer"):
    if type(value) is not int or value < 0 or value >= 1 << 64:
        raise ValueError(f"invalid {label}")
    return value


def number(value):
    return unsigned(value).to_bytes(8, "big")


def blob(value):
    return number(len(value)) + value


def text(value):
    if not isinstance(value, str):
        raise ValueError("invalid canonical string")
    return blob(value.encode("utf-8"))


def boolean(value):
    if type(value) is not bool:
        raise ValueError("invalid canonical boolean")
    return bytes([value])


def optional(value):
    return b"\0" if value is None else b"\1" + number(value)


def canonical_identity(domain, payload):
    return sha256(text(IDENTITY_VERSION) + text(domain) + blob(payload))


def image_identity(raw):
    result = {
        "content": identity(raw), "module": "main-executable", "format": "PE32+",
        "machine": 0x8664, "guest": MODEL_GUEST, "interpretation_contract": MODEL_PROFILE,
    }
    payload = (text(result["content"]["sha256"]) + number(len(raw)) +
               text(result["module"]) + text(result["format"]) + number(result["machine"]) +
               text(MODEL_GUEST) + text(MODEL_PROFILE))
    result["id"] = canonical_identity("image-interpretation", payload)
    return result


def encoded_limits(limits):
    if set(limits) != set(DEFAULT_LIMITS):
        raise ValueError("incomplete resource policy")
    values = []
    for key, ceiling in DEFAULT_LIMITS.items():
        value = unsigned(limits[key], "resource policy")
        if not 0 < value <= ceiling:
            raise ValueError("unsupported resource policy")
        values.append(number(value))
    if limits["diagnostic_bytes"] < 64:
        raise ValueError("unsupported diagnostic policy")
    return b"".join(values)


def operation_identity(operation):
    locator = operation["locator"]
    prerequisites = operation["prerequisite_inventory_indices"] or []
    expected = base64.b64decode(operation["expected"], validate=True)
    replacement = base64.b64decode(operation["replacement"], validate=True)
    payload = (text(TRANSFORMATION_CONTRACT) + text(MODEL_PROFILE) + text(MODEL_GUEST) +
               text(operation["input"]["id"]) + text(operation["kind"]) +
               text(locator["domain"]) + optional(locator.get("file_offset")) +
               optional(locator.get("rva")) + text(operation["region"]) +
               number(operation["file_offset"]) + number(operation["rva"]) +
               blob(expected) + blob(replacement) + number(len(prerequisites)) +
               b"".join(number(value) for value in prerequisites))
    return canonical_identity("operation", payload)


def plan_payload(plan):
    return (text(TRANSFORMATION_CONTRACT) + text(MODEL_PROFILE) + text(MODEL_GUEST) +
            text(plan["original"]["id"]) + encoded_limits(plan["limits"]) +
            number(len(plan["selection"])) +
            b"".join(boolean(row["optional"]) + boolean(row["selected"])
                     for row in plan["selection"]) + number(len(plan["operations"])) +
            b"".join(number(row["inventory_index"]) + text(row["id"])
                     for row in plan["operations"]))


def plan_identity(plan):
    return canonical_identity("resolved-plan", plan_payload(plan))


def stage_identity(stage):
    payload = (text(TRANSFORMATION_CONTRACT) + text(stage["input"]["id"]) +
               text(stage["operation_id"]) + number(stage["order"]) +
               number(stage["inventory_index"]) + text(stage["output"]["id"]) +
               text(stage["validation"]))
    return canonical_identity("stage", payload)


def receipt_identity(receipt):
    payload = (text(receipt["contract"]) + text(receipt["profile"]) + text(receipt["guest"]) +
               text(receipt["original"]["id"]) + text(receipt["plan_id"]) +
               number(len(receipt["selection"])) +
               b"".join(boolean(row["optional"]) + boolean(row["selected"])
                        for row in receipt["selection"]) + number(len(receipt["stages"])) +
               b"".join(text(stage["id"]) for stage in receipt["stages"]) +
               text(receipt["final"]["id"]) + text(receipt["outcome"]))
    return canonical_identity("receipt", payload)


def retained_bytes(encoded, label, maximum=2048):
    if not isinstance(encoded, str) or len(encoded) > ((maximum + 2) // 3) * 4:
        raise ValueError(f"unbounded retained {label}")
    raw = base64.b64decode(encoded, validate=True)
    if len(raw) > maximum:
        raise ValueError(f"unbounded retained {label}")
    return raw


def finite_original(raw):
    # This fixed independently authored specimen is already pinned by PATCH.1's
    # v1 identity vectors. It is a capture-specific oracle, not another parser.
    if len(raw) != 2048 or sha256(raw) != "7d638dce4bc62cc9b1825a1731e596cde941fede42011f883005e8965eab7111":
        raise ValueError("F1 original differs from the reviewed finite specimen")


def changed_extents(offset, before, after):
    result, index = [], 0
    while index < len(before):
        if before[index] == after[index]:
            index += 1
            continue
        start = index
        while index < len(before) and before[index] != after[index]:
            index += 1
        result.append({"file_offset": offset + start, "length": index - start})
    return result


def validate_transformation(view):
    """Reconstruct one retained finite chain; do not execute producer source."""
    if set(view) != {"original_bytes", "derived_bytes", "derived_identity", "plan", "receipt", "provenance"}:
        raise ValueError("F1 transformation view schema differs")
    original = retained_bytes(view["original_bytes"], "original")
    derived = retained_bytes(view["derived_bytes"], "derived")
    finite_original(original)
    if len(derived) != len(original):
        raise ValueError("F1 derived extent changed")
    plan, receipt = view["plan"], view["receipt"]
    if set(plan) != {"original", "limits", "selection", "operations", "id"}:
        raise ValueError("F1 resolved plan schema differs")
    if plan["original"] != image_identity(original) or receipt["original"] != plan["original"]:
        raise ValueError("F1 original identity or receipt origin differs")
    limits = plan["limits"]
    encoded_limits(limits)
    selection, operations = plan["selection"], plan["operations"]
    if not 0 < len(selection) <= limits["inventory_operations"]:
        raise ValueError("F1 selection bound")
    selected = []
    for index, row in enumerate(selection):
        if set(row) != {"optional", "selected"}:
            raise ValueError("F1 selection schema differs")
        boolean(row["optional"])
        boolean(row["selected"])
        if not row["optional"] and not row["selected"]:
            raise ValueError("F1 required operation excluded")
        if row["selected"]:
            selected.append(index)
    if not selected or [op["inventory_index"] for op in operations] != selected:
        raise ValueError("F1 selected operation inventory differs")
    if len(receipt["stages"]) != len(operations):
        raise ValueError("F1 stage inventory differs")
    candidate, intervals, total, storage = bytearray(original), [], 0, 0
    for order, (op, stage) in enumerate(zip(operations, receipt["stages"])):
        if set(op) != {"inventory_index", "kind", "input", "output", "locator", "region", "file_offset", "rva",
                       "expected", "replacement", "prerequisite_inventory_indices", "id"}:
            raise ValueError("F1 resolved operation schema differs")
        before_image = image_identity(candidate)
        expected = retained_bytes(op["expected"], "expected bytes", limits["target_bytes"])
        replacement = retained_bytes(op["replacement"], "replacement bytes", limits["target_bytes"])
        if not expected or len(expected) != len(replacement) or expected == replacement:
            raise ValueError("F1 invalid fixed-length transformation")
        total += len(expected)
        if total > limits["total_target_bytes"] or len(original) > limits["image_bytes"]:
            raise ValueError("F1 resource policy exceeded")
        offset, rva = unsigned(op["file_offset"]), unsigned(op["rva"])
        extent = len(expected)
        if op["kind"] == "instruction":
            if (offset != 512 or rva != 4096 or extent != 5 or op["region"] != ".text"
                    or expected[0] != 0xb8 or replacement[0] != 0xb8):
                raise ValueError("F1 instruction outside the finite profile")
        elif op["kind"] == "data":
            if (offset < 1536 or offset > 2048 or extent > 2048 - offset
                    or rva != 0x3000 + offset - 1536 or op["region"] != ".data"):
                raise ValueError("F1 data target outside ordinary fixture data")
        else:
            raise ValueError("F1 unsupported transformation kind")
        locator = op["locator"]
        expected_locator = {
            "file": {"domain": "file", "file_offset": offset},
            "rva": {"domain": "rva", "rva": rva},
            "both": {"domain": "both", "file_offset": offset, "rva": rva},
        }.get(locator["domain"])
        if locator != expected_locator:
            raise ValueError("F1 locator facts disagree")
        prerequisites = op["prerequisite_inventory_indices"] or []
        storage += len(expected) + len(replacement) + 512 + 8 * len(prerequisites)
        if prerequisites != sorted(set(prerequisites)) or any(index not in selected[:order] for index in prerequisites):
            raise ValueError("F1 prerequisite facts disagree")
        if any(offset < end and start < offset + extent for start, end in intervals):
            raise ValueError("F1 overlapping targets")
        intervals.append((offset, offset + extent))
        if op["input"] != before_image or bytes(candidate[offset:offset + extent]) != expected:
            raise ValueError("F1 stage input or expected bytes disagree")
        candidate[offset:offset + extent] = replacement
        after_image = image_identity(candidate)
        if op["output"] != after_image or op["id"] != operation_identity(op):
            raise ValueError("F1 operation identity or resulting content disagrees")
        expected_stage = {
            "order": order, "inventory_index": op["inventory_index"], "operation_id": op["id"],
            "input": before_image, "output": after_image, "locator": locator, "region": op["region"],
            "file_offset": offset, "rva": rva, "expected_hex": expected.hex(), "observed_hex": expected.hex(),
            "replacement_hex": replacement.hex(), "changed_byte_extents": changed_extents(offset, expected, replacement),
            "validation": "synthetic-stage-valid",
        }
        expected_stage["id"] = stage_identity(expected_stage)
        if stage != expected_stage:
            raise ValueError("F1 receipt stage contradicts reconstructed transformation")
    if len(plan_payload(plan)) + storage > limits["canonical_plan_bytes"]:
        raise ValueError("F1 canonical plan and operation storage exceed policy")
    if bytes(candidate) != derived or plan["id"] != plan_identity(plan):
        raise ValueError("F1 derived bytes or resolved plan identity disagree")
    expected_receipt = {
        "contract": TRANSFORMATION_CONTRACT, "profile": MODEL_PROFILE, "guest": MODEL_GUEST,
        "original": plan["original"], "plan_id": plan["id"], "selection": selection,
        "stages": receipt["stages"], "final": image_identity(derived),
        "outcome": "model-transformation-complete",
    }
    expected_receipt["id"] = receipt_identity(expected_receipt)
    if receipt != expected_receipt:
        raise ValueError("F1 successful receipt identity or applicability disagrees")
    provenance = {"contract": TRANSFORMATION_CONTRACT, "original": plan["original"],
                  "derived": receipt["final"], "plan_id": plan["id"], "receipt_id": receipt["id"]}
    if view["derived_identity"] != provenance["derived"] or view["provenance"] != provenance:
        raise ValueError("F1 result provenance contradicts successful transformation")
    return provenance


OBSERVATIONS = [
    "initial-state", "gpr", "flags", "memory-base", "memory-bytes", "pc",
    "memory-reads", "memory-writes", "api-events", "resource-events", "completion", "fault",
]
GPR_FIELD = "gpr_rax_rcx_rdx_rbx_rsp_rbp_rsi_rdi_r8_to_r15"
FLAGS_FIELD = "flags_cf_pf_af_zf_sf_of_df"


def initial_state():
    registers = [0x1122334400000000 + index * 0x1020304 for index in range(16)]
    registers[0], registers[4] = 0xfedcba9876543210, 0x70002000
    return {
        GPR_FIELD: registers, FLAGS_FIELD: [True, False, True, False, True, True, False],
        "memory_base": 0x70001000,
        "memory": [0x71, 0x92, 0x13, 0xb4, 0x25, 0xd6, 0x37, 0xf8,
                   0x49, 0xaa, 0x5b, 0xcc, 0x6d, 0xee, 0x7f, 0x80],
        "pc": 0x140001000, "memory_reads": 0, "memory_writes": 0, "api_events": 0,
        "resource_events": 0, "completion": "before-instruction", "fault": "none",
    }


def expected_state(role):
    state = initial_state()
    state[GPR_FIELD][0] = 40 if role == "original-behavior" else 42
    state["pc"] += 5
    state["completion"] = "instruction-boundary"
    return state


def encoded_state(state):
    if set(state) != set(initial_state()) or len(state[GPR_FIELD]) != 16 or len(state[FLAGS_FIELD]) != 7 or len(state["memory"]) != 16:
        raise ValueError("incomplete qualification state")
    memory = state["memory"]
    if any(type(value) is not int or not 0 <= value < 256 for value in memory):
        raise ValueError("invalid qualification memory bytes")
    return (b"".join(number(value) for value in state[GPR_FIELD]) +
            b"".join(boolean(value) for value in state[FLAGS_FIELD]) +
            number(state["memory_base"]) + blob(bytes(memory)) + number(state["pc"]) +
            number(state["memory_reads"]) + number(state["memory_writes"]) +
            number(state["api_events"]) + number(state["resource_events"]) +
            text(state["completion"]) + text(state["fault"]))


def state_assessment(contract, observation):
    required, observed = contract["required_observations"], observation["observed"]
    if not isinstance(observed, list) or any(not isinstance(value, str) for value in observed):
        raise ValueError("malformed required observation inventory")
    if len(observed) > len(required) or len(observed) != len(set(observed)):
        return "rejected-observation-schema"
    if not set(required) <= set(observed):
        return "incomplete-required-observation"
    if set(required) != set(observed):
        return "rejected-observation-schema"
    encoded_state(observation["initial"])
    encoded_state(observation["final"])
    if observation["initial"] != contract["initial"]:
        return "rejected-initial-state"
    actual, wanted = observation["final"], contract["expected"]
    if actual[GPR_FIELD][0] != wanted[GPR_FIELD][0]:
        return "mismatch-intended-result"
    if actual[GPR_FIELD][1:] != wanted[GPR_FIELD][1:]:
        return "mismatch-preserved-register"
    if actual[FLAGS_FIELD] != wanted[FLAGS_FIELD]:
        return "mismatch-preserved-flags"
    if actual["memory_base"] != wanted["memory_base"] or actual["memory"] != wanted["memory"]:
        return "mismatch-preserved-memory"
    if any(actual[key] != 0 for key in ("memory_reads", "memory_writes", "api_events", "resource_events")):
        return "mismatch-unexpected-effects"
    if any(actual[key] != wanted[key] for key in ("pc", "completion", "fault")):
        return "mismatch-control-or-completion"
    return "accepted-model-observations"


def validate_legacy_qualification(contract, observation):
    role = contract["role"]
    if (contract["version"] != "PATCH.1/qualification-model-v1" or
            contract["observer"] != "PATCH.1/state-observer-model-v1" or
            contract["scope"] != "research-only-single-MOV-state-model" or
            contract["comparison"] != "exact-typed-model-state-v1" or
            role not in ("original-behavior", "modified-behavior") or
            contract["initial"] != initial_state() or contract["expected"] != expected_state(role) or
            contract["required_observations"] != OBSERVATIONS):
        raise ValueError("legacy reproduction changed qualification contract")
    configuration = canonical_identity("qualification-configuration", b"".join(text(value) for value in (
        contract["version"], contract["scope"], role, contract["input"]["id"], contract["plan_id"],
        contract["observer"], contract["comparison"],
    )))
    contract_id = canonical_identity("qualification-contract", text(configuration) +
                                    encoded_state(contract["initial"]) + encoded_state(contract["expected"]) +
                                    number(len(OBSERVATIONS)) + b"".join(text(name) for name in OBSERVATIONS))
    if (contract["configuration_id"], contract["id"]) != (configuration, contract_id):
        raise ValueError("legacy qualification identity differs")
    binding = {"contract_id": contract_id, "contract_version": contract["version"],
               "configuration_id": configuration, "input": contract["input"], "plan_id": contract["plan_id"],
               "role": role, "scope": contract["scope"], "observer": contract["observer"], "comparison": contract["comparison"]}
    if observation["binding"] != binding:
        return "rejected-qualification-applicability"
    return state_assessment(contract, observation)


def validate_legacy_f1(reproduction):
    if (reproduction["schema"] != "PATCH.1a/historical-f1-reproduction-v1" or
            reproduction["source_revision"] != REPRODUCTION_SOURCE):
        raise ValueError("F1 reproduction authority differs")
    proofs = []
    for suffix in ("a", "b"):
        plan, receipt = reproduction["plan_" + suffix], reproduction["receipt_" + suffix]
        provenance = {"contract": TRANSFORMATION_CONTRACT, "original": plan["original"],
                      "derived": receipt["final"], "plan_id": plan["id"], "receipt_id": receipt["id"]}
        proofs.append(validate_transformation({
            "original_bytes": reproduction["original_bytes"], "derived_bytes": reproduction["derived_bytes"],
            "derived_identity": receipt["final"], "plan": plan, "receipt": receipt, "provenance": provenance,
        }))
    first, second = proofs
    if (first["original"] != second["original"] or first["derived"] != second["derived"] or
            first["plan_id"] == second["plan_id"] or first["receipt_id"] == second["receipt_id"]):
        raise ValueError("F1 reproduction lacks distinct valid provenance for equal content")
    contract, observation = reproduction["required_contract"], reproduction["observed_under_a_from_b"]
    if (contract["role"] != "modified-behavior" or contract["plan_id"] != first["plan_id"] or
            contract["input"] != first["derived"] or observation["binding"]["input"] != second["derived"] or
            reproduction["actual_plan_id"] != second["plan_id"] or
            reproduction["actual_receipt_id"] != second["receipt_id"]):
        raise ValueError("F1 reproduction actual/required transformation bindings disagree")
    assessment = validate_legacy_qualification(contract, observation)
    if assessment != "accepted-model-observations" or reproduction["assessment"] != assessment:
        raise ValueError("F1 reproduction does not establish inherited-provenance acceptance")
    return first, second


def qualification_configuration(contract):
    transformation = contract["transformation"]
    payload = (text(contract["version"]) + text(contract["scope"]) + text(contract["role"]) +
               text(contract["original"]["id"]) + text(contract["input"]["id"]) +
               boolean(transformation is not None))
    if transformation is not None:
        payload += (text(transformation["contract"]) + text(transformation["original"]["id"]) +
                    text(transformation["derived"]["id"]) + text(transformation["plan_id"]) +
                    text(transformation["receipt_id"]))
    return canonical_identity("qualification-configuration", payload + text(contract["observer"]) + text(contract["comparison"]))


def qualification_contract(original, provenance=None):
    role = "original-behavior" if provenance is None else "modified-behavior"
    contract = {
        "version": "PATCH.1a/qualification-model-v2", "scope": "research-only-single-MOV-state-model",
        "role": role, "input": original if provenance is None else provenance["derived"],
        "original": original, "transformation": provenance, "observer": "PATCH.1a/state-observer-model-v2",
        "comparison": "exact-typed-model-state-v1", "initial": initial_state(), "expected": expected_state(role),
        "required_observations": OBSERVATIONS,
    }
    contract["configuration_id"] = qualification_configuration(contract)
    contract["id"] = canonical_identity("qualification-contract", text(contract["configuration_id"]) +
                                        encoded_state(contract["initial"]) + encoded_state(contract["expected"]) +
                                        number(len(OBSERVATIONS)) + b"".join(text(name) for name in OBSERVATIONS))
    return contract


def qualification_binding(contract):
    return {"contract_version": contract["version"], **{key: contract[key] for key in (
        "configuration_id", "input", "original", "transformation", "role", "scope", "observer", "comparison",
    )}}


def authority_binding(authority):
    if authority is None:
        return None
    if authority["kind"] == "original-input" and set(authority) == {"kind", "original_bytes"}:
        raw = retained_bytes(authority["original_bytes"], "original observation authority")
        finite_original(raw)
        return qualification_binding(qualification_contract(image_identity(raw)))
    if authority["kind"] == "successful-transformation" and set(authority) == {"kind", "transformation"}:
        provenance = validate_transformation(authority["transformation"])
        return qualification_binding(qualification_contract(provenance["original"], provenance))
    raise ValueError("F1 contradictory actual observation authority")


def qualification_assessment(contract, observation, proofs):
    original = proofs[0]["original"]
    transformation = contract["transformation"]
    if transformation is not None and transformation not in proofs:
        raise ValueError("F1 expected contract lacks an independently reconstructed transformation")
    if contract != qualification_contract(original, transformation):
        raise ValueError("F1 expected qualification contract or canonical identity differs")
    actual = authority_binding(observation["actual_authority"])
    if actual is None:
        return "rejected-observation-provenance"
    if observation["binding"] != actual or actual != qualification_binding(contract):
        return "rejected-qualification-applicability"
    return state_assessment(contract, observation)


def modeled_observation(original_bytes, result=None):
    raw = retained_bytes(original_bytes if result is None else result["derived_bytes"], "modeled observation")
    authority = ({"kind": "original-input", "original_bytes": original_bytes} if result is None else
                 {"kind": "successful-transformation", "transformation": result})
    state = initial_state()
    state[GPR_FIELD][0] = int.from_bytes(raw[513:517], "little")
    state["pc"] += 5
    state["completion"] = "instruction-boundary"
    return {"binding": authority_binding(authority), "initial": initial_state(), "final": state,
            "observed": OBSERVATIONS, "actual_authority": authority}


def empty_image_identity():
    return {"content": {"sha256": "", "length": 0}, "module": "", "format": "", "machine": 0,
            "guest": "", "interpretation_contract": "", "id": ""}


def validate_provenance_records(report):
    """Verify actual proof independently, then evaluate the separate requirement."""
    rows = {row["case"]: row for row in report["provenance_cases"]}
    first = rows["F1.plan-a-own-contract"]["actual_result"]
    second = rows["F1.plan-b-own-contract"]["actual_result"]
    proofs = [validate_transformation(first), validate_transformation(second)]
    if (first["original_bytes"] != second["original_bytes"] or first["derived_bytes"] != second["derived_bytes"] or
            proofs[0]["plan_id"] == proofs[1]["plan_id"] or proofs[0]["receipt_id"] == proofs[1]["receipt_id"] or
            first["plan"]["operations"][0]["locator"] != {"domain": "file", "file_offset": 512} or
            second["plan"]["operations"][0]["locator"] != {"domain": "rva", "rva": 4096}):
        raise ValueError("F1 equal-content distinct-provenance witness is absent")
    contracts = [qualification_contract(proofs[0]["original"], proof) for proof in proofs]
    original_contract = qualification_contract(proofs[0]["original"])
    observations = [modeled_observation(first["original_bytes"], view) for view in (first, second)]
    original_observation = modeled_observation(first["original_bytes"])
    expected_qualification = {
        "F1.original-independent": (original_contract, original_observation, None, None),
        "F1.plan-a-own-contract": (contracts[0], observations[0], first, second),
        "F1.plan-b-own-contract": (contracts[1], observations[1], second, first),
        "F1.plan-a-under-b": (contracts[1], observations[0], first, second),
        "F1.plan-b-under-a": (contracts[0], observations[1], second, first),
        "F1.reconstructed-result": (contracts[0], observations[0], first, first),
    }
    coordinated = copy.deepcopy(observations[1])
    coordinated["binding"] = qualification_binding(contracts[0])
    expected_qualification["F1.coordinated-observation-identifiers"] = (contracts[0], coordinated, second, first)
    missing = copy.deepcopy(observations[0])
    missing["actual_authority"] = None
    expected_qualification["F1.expected-cannot-supply-actual-provenance"] = (contracts[0], missing, None, first)
    relabeled = copy.deepcopy(original_observation)
    relabeled["binding"], relabeled["final"] = qualification_binding(contracts[0]), observations[0]["final"]
    expected_qualification["F1.original-relabeled-modified"] = (contracts[0], relabeled, None, first)
    carrying = copy.deepcopy(original_observation)
    carrying["binding"]["transformation"] = proofs[0]
    expected_qualification["F1.original-carrying-modified-provenance"] = (original_contract, carrying, None, first)
    for name, (contract, observed, actual, alternate) in expected_qualification.items():
        row = rows[name]
        if (row["boundary"] != "qualification" or row["required_contract"] != contract or row["observation"] != observed or
                row["actual_result"] != actual or row["alternate_result"] != alternate or
                row["attempted_result"] is not None or row["legacy_reproduction"] is not None):
            raise ValueError(f"F1 actual/required provenance or observation witness differs: {name}")
        if qualification_assessment(contract, observed, proofs) != row["actual_assessment"]:
            raise ValueError(f"F1 recorded qualification assessment is unsupported: {name}")
    attempts = {}
    view = copy.deepcopy(first)
    view["receipt"] = None
    attempts["F1.missing-receipt"] = ("missing-transformation-receipt", view)
    view = copy.deepcopy(first)
    view["receipt"].update(id="", final=empty_image_identity(), outcome="failed")
    view["derived_bytes"], view["derived_identity"] = None, empty_image_identity()
    attempts["F1.failed-receipt"] = ("unsuccessful-transformation-receipt", view)
    view = copy.deepcopy(first)
    view["receipt"]["id"] = "0" * 64
    attempts["F1.incorrect-receipt-identity"] = ("incorrect-receipt-identity", view)
    view = copy.deepcopy(first)
    view["receipt"] = second["receipt"]
    attempts["F1.unrelated-successful-receipt"] = ("receipt-plan-mismatch", view)
    view = copy.deepcopy(first)
    raw = bytearray(retained_bytes(view["original_bytes"], "attempted original"))
    raw[1536] += 1
    view["original_bytes"] = base64.b64encode(raw).decode()
    attempts["F1.wrong-original-input"] = ("receipt-original-mismatch", view)
    view = copy.deepcopy(first)
    raw = bytearray(retained_bytes(view["derived_bytes"], "attempted derived"))
    raw[513] = 43
    view["derived_bytes"] = base64.b64encode(raw).decode()
    attempts["F1.wrong-derived-bytes"] = ("derived-image-mismatch", view)
    view = copy.deepcopy(first)
    view["receipt"]["contract"] = "PATCH.1/unrelated-contract"
    attempts["F1.contradictory-contract-version"] = ("contradictory-transformation-contract", view)
    view = copy.deepcopy(second)
    view["provenance"] = first["provenance"]
    attempts["F1.rewritten-result-identifiers"] = ("contradictory-result-provenance", view)
    for name, (assessment, view) in attempts.items():
        row = rows[name]
        if (row["boundary"] != "transformation-result" or row["required_contract"] != contracts[0] or
                row["attempted_result"] != view or row["alternate_result"] != first or row["actual_result"] is not None or
                row["observation"] is not None or row["legacy_reproduction"] is not None or row["actual_assessment"] != assessment):
            raise ValueError(f"F1 construction rejection lacks its contradictory result: {name}")
    absent = rows["F1.modified-without-result"]
    if (absent["boundary"] != "modified-observer" or absent["required_contract"] != contracts[0] or
            absent["actual_assessment"] != "missing-transformation-provenance" or
            any(absent[key] is not None for key in ("actual_result", "alternate_result", "attempted_result", "observation", "legacy_reproduction"))):
        raise ValueError("F1 missing-result rejection invented an observation")
    legacy = rows["F1.historical-v1-observer-acceptance"]
    if (legacy["boundary"] != "legacy-v1-observer" or legacy["required_contract"] != contracts[0] or
            legacy["actual_result"] != second or legacy["alternate_result"] != first or
            legacy["observation"] is not None or legacy["attempted_result"] is not None or
            legacy["actual_assessment"] != "reproduced-v1-provenance-acceptance"):
        raise ValueError("F1 historical reproduction lacks retained actual/required facts")
    reproduction = {**legacy["legacy_reproduction"], "schema": "PATCH.1a/historical-f1-reproduction-v1",
                    "original_bytes": first["original_bytes"], "derived_bytes": first["derived_bytes"],
                    "plan_a": first["plan"], "plan_b": second["plan"], "receipt_a": first["receipt"], "receipt_b": second["receipt"]}
    validate_legacy_f1(reproduction)
    required_names = set(expected_qualification) | set(attempts) | {absent["case"], legacy["case"]}
    if set(rows) != required_names:
        raise ValueError("F1 finite witness inventory differs")
    for row in report["qualification_cases"]:
        assessment = qualification_assessment(row["contract"], row["observation"], proofs)
        if assessment != row["actual_assessment"]:
            raise ValueError(f"E6 preserved-state assessment is unsupported: {row['case']}")
    return reproduction


WORK_FIELDS = (
    "content_hashes", "content_hash_bytes", "structural_inspections", "pe_parses",
    "candidate_allocations", "candidate_copies", "candidate_copied_bytes", "target_resolutions", "plan_reconstructions",
)


def bounded_work_expectations(original):
    """Finite processing witnesses, independently derived from the admitted steps.

    Counts describe whole-image hash/copy calls, not allocator internals or a
    production cost bound. Their extent and availability are also checked.
    """
    finite_original(original)
    derived, malformed, partial = bytearray(original), bytearray(original), bytearray(original)
    derived[513], malformed[0], partial[1536] = 42, 0, original[1536] + 10
    image_ids = {"original": identity(original), "derived": identity(derived),
                 "malformed": identity(malformed), "partial": identity(partial)}
    # name: (failure, path, phase, input length, hashes, inspections, PE parses,
    #        candidate copies, target resolutions, plan reconstructions, stages, candidate)
    large = DEFAULT_LIMITS["image_bytes"] + 1
    specs = {
        "default-limit-exceeded": ("resource-limit-image", "resolve", "input-length", large, 0, 0, 0, 0, 0, 0, 0, None),
        "reduced-limit-exceeded": ("resource-limit-image", "resolve", "input-length", 2048, 0, 0, 0, 0, 0, 0, 0, None),
        "unsupported-policy": ("unsupported-resource-limits", "resolve", "request-policy", large, 0, 0, 0, 0, 0, 0, 0, None),
        "unsupported-contract": ("unsupported-contract-profile", "resolve", "request-policy", large, 0, 0, 0, 0, 0, 0, 0, None),
        "unsupported-profile": ("unsupported-contract-profile", "resolve", "request-policy", large, 0, 0, 0, 0, 0, 0, 0, None),
        "bounded-malformed": ("malformed-image", "resolve", "structural-inspection", 2048, 2, 1, 0, 0, 0, 0, 0, None),
        "valid-bounded": ("success", "execute", "complete", 2048, 9, 5, 5, 2, 1, 1, 1, "derived"),
        "after-identity-failure": ("incorrect-image-identity", "resolve", "original-identity", 2048, 2, 0, 0, 0, 0, 0, 0, None),
        "after-candidate-failure": ("unsupported-operation", "resolve", "candidate-preparation", 2048, 3, 1, 1, 1, 0, 0, 0, "original"),
        "late-resolution-failure": ("unexpected-original-bytes", "resolve", "target-resolution", 2048, 6, 4, 4, 1, 2, 0, 1, "partial"),
        "late-execution-failure": ("injected-execution-failure", "execute", "transformation-execution", 2048, 10, 6, 6, 2, 2, 1, 1, "partial"),
        "final-validation-failure": ("downstream-validation-failed", "execute", "final-validation", 2048, 8, 5, 5, 3, 1, 1, 1, "derived"),
        "execute-oversized": ("resource-limit-image", "execute", "input-length", large, 0, 0, 0, 0, 0, 0, 0, None),
        "verify-oversized": ("resource-limit-image", "verify", "input-length", large, 0, 0, 0, 0, 0, 0, 0, None),
        "oversized-plan-inventory": ("resource-limit-operations", "execute", "request-bounds", 2048, 0, 0, 0, 0, 0, 0, 0, None),
        "oversized-excluded-target": ("resource-limit-target", "resolve", "request-bounds", 2048, 0, 0, 0, 0, 0, 0, 0, None),
        "total-budget-before-preparation": ("resource-limit-target", "resolve", "request-bounds", 2048, 0, 0, 0, 0, 0, 0, 0, None),
        "plan-budget-before-preparation": ("resource-limit-plan", "resolve", "request-bounds", 2048, 0, 0, 0, 0, 0, 0, 0, None),
        "oversized-receipt-metadata": ("resource-limit-metadata", "verify", "request-bounds", 2048, 0, 0, 0, 0, 0, 0, 0, None),
        "oversized-receipt-inventory": ("resource-limit-operations", "verify", "request-bounds", 2048, 0, 0, 0, 0, 0, 0, 0, None),
        "oversized-receipt-extents": ("resource-limit-receipt", "verify", "request-bounds", 2048, 0, 0, 0, 0, 0, 0, 0, None),
    }
    expected = {}
    for name, (code, path, phase, length, hashes, inspections, pe, copies, targets, reconstructions, stages, candidate) in specs.items():
        limits = DEFAULT_LIMITS.copy()
        if name == "reduced-limit-exceeded":
            limits["image_bytes"] = 1024
        elif name == "unsupported-policy":
            limits["image_bytes"] += 1
        elif name == "total-budget-before-preparation":
            limits["total_target_bytes"] = 4
        elif name == "plan-budget-before-preparation":
            limits["canonical_plan_bytes"] = 512
        acquired = hashes > 0
        original_id = image_ids["malformed" if name == "bounded-malformed" else "original"] if acquired else None
        processing = {
            "version": PROCESSING_VERSION, "phase": phase, "observed_input_bytes": length,
            "requested_contract": "PATCH.1/unknown" if name == "unsupported-contract" else TRANSFORMATION_CONTRACT,
            "requested_profile": "unsupported-profile" if name == "unsupported-profile" else MODEL_PROFILE,
            "requested_guest": MODEL_GUEST, "requested_limits": limits,
            "applicable_limits": None if phase == "request-policy" else limits,
            "input_bound_validated": phase not in ("request-policy", "input-length"),
            "original_before": original_id, "original_after": original_id,
            "private_candidate": None if candidate is None else image_ids[candidate],
            "original_unchanged": True if acquired else None, "completed_private_stages": stages,
            "work": dict(zip(WORK_FIELDS, (hashes, hashes * length, inspections, pe, copies, copies,
                                          copies * length, targets, reconstructions))),
        }
        expected["F2." + name] = {
            "case": "F2." + name, "expected": code, "actual": code, "passed": True,
            "path": path, "processing": processing, "published": code == "success",
            "successful_receipt": code == "success", "legacy_reproduction": False,
        }
    legacy = {
        "version": "PATCH.1/processing-v1-observed", "phase": "legacy-failure-retention",
        "observed_input_bytes": large, "requested_contract": TRANSFORMATION_CONTRACT,
        "requested_profile": MODEL_PROFILE, "requested_guest": MODEL_GUEST,
        "requested_limits": DEFAULT_LIMITS, "applicable_limits": DEFAULT_LIMITS, "input_bound_validated": False,
        "original_before": None, "original_after": identity(bytes(large)), "private_candidate": identity(b""),
        "original_unchanged": None, "completed_private_stages": 0,
        "work": dict(zip(WORK_FIELDS, (2, large, 0, 0, 0, 0, 0, 0, 0))),
    }
    name = "F2.legacy-v1-oversized-rejection"
    expected[name] = {"case": name, "expected": "resource-limit-image", "actual": "resource-limit-image", "passed": True,
                      "path": "legacy-v1", "processing": legacy, "published": False, "successful_receipt": False,
                      "legacy_reproduction": True}
    return expected


def validate_bounded_work_records(report):
    first = next(row for row in report["provenance_cases"] if row["case"] == "F1.plan-a-own-contract")["actual_result"]
    expectations = bounded_work_expectations(retained_bytes(first["original_bytes"], "processing specimen"))
    actual = {row["case"]: row for row in report["bounded_work_cases"]}
    if set(actual) != set(expectations):
        raise ValueError("F2 finite processing inventory differs")
    for name, expected in expectations.items():
        row = actual[name]
        processing = row["processing"]
        for field in ("observed_input_bytes", "completed_private_stages"):
            unsigned(processing[field], "F2 processing extent")
        if set(processing["work"]) != set(WORK_FIELDS):
            raise ValueError("F2 processing work inventory differs")
        for value in processing["work"].values():
            unsigned(value, "F2 work counter")
        for key in ("published", "successful_receipt", "legacy_reproduction", "passed"):
            boolean(row[key])
        boolean(processing["input_bound_validated"])
        if processing["original_unchanged"] is not None:
            boolean(processing["original_unchanged"])
        if row != expected:
            raise ValueError(f"F2 policy, phase, extent, acquired identity, counter or no-publication witness differs: {name}")
    return actual["F2.legacy-v1-oversized-rejection"]


def validate_reproduction_transcript(raw, test):
    started, passed, packages = [], [], 0
    for line in raw.splitlines():
        event = document(line)
        if event.get("Action") in ("fail", "skip"):
            raise ValueError("historical reproduction failed or skipped")
        if event.get("Action") == "run" and event.get("Test"):
            started.append(event["Test"])
        if event.get("Action") == "pass":
            if event.get("Test"):
                passed.append(event["Test"])
            else:
                packages += 1
    if started != [test] or passed != [test] or packages != 1:
        raise ValueError("historical reproduction test selection or completion differs")


def validate_reproductions(history, producer, record, artifacts, report):
    """Bind retained old-source runs without importing or executing old code."""
    wanted = {name: {"source_revision": REPRODUCTION_SOURCE, "directory": "repro-" + name} for name in ("f1", "f2")}
    if record.get("reproductions") != wanted:
        raise ValueError("historical reproduction source or directory authority differs")
    history.present(REPRODUCTION_SOURCE, "commit")
    if not history.is_ancestor(REPRODUCTION_SOURCE, producer):
        raise ValueError("historical reproduction source is not the reviewed predecessor")
    history.present(RECONCILED_MAIN, "commit")
    if not history.is_ancestor(RECONCILED_MAIN, producer):
        raise ValueError("reconciled main is not an ancestor of the selected producer")
    source_objects = {path: oid for path, oid in files_at(history, REPRODUCTION_SOURCE, PREFIX, exclude_evidence=True).items()
                      if path.endswith(".go")}
    if {Path(path).name for path in source_objects} != {
        "main.go", "identity.go", "fixture.go", "plan.go", "experiments.go", "model_test.go", "qualification.go", "qualification_test.go",
    }:
        raise ValueError("reviewed historical reproduction source inventory differs")
    sources = {path: history.read(REPRODUCTION_SOURCE, path) for path in source_objects}
    if history.read(REPRODUCTION_SOURCE, PREFIX + "/inventory-v1.json") != history.read(producer, PREFIX + "/inventory-v1.json"):
        raise ValueError("v2 producer altered the reviewed v1 case inventory")
    hook_original = b"func contentIdentity(value []byte) ContentIdentity {\n"
    hook_replacement = hook_original + b"\tlegacyContentHashExtents = append(legacyContentHashExtents, uint64(len(value)))\n"
    reproduced = {}
    for name, test, test_path, arguments in (
        ("f1", "TestHistoricalF1ObserverMismatch", "source/reproduction_f1_test.go",
         ["test", "-count=1", "-run", "^TestHistoricalF1ObserverMismatch$", "-json", "."]),
        ("f2", "TestHistoricalF2OversizedRejectionHashesInput", "source/historical_f2_test.go",
         ["test", "-count=1", "-json", "-run", "^TestHistoricalF2OversizedRejectionHashesInput$", "."]),
    ):
        directory = "repro-" + name + "/"
        retained = {path[len(directory):]: raw for path, raw in artifacts.items() if path.startswith(directory)}
        expected_names = {"source/" + Path(path).name for path in sources} | {
            "command.json", "producer-source-identities.json", "go-test.jsonl", "go-test.stderr", "reproduction.json", test_path,
        }
        require_inventory(expected_names, retained, "historical reproduction artifacts")
        manifest = document(retained["producer-source-identities.json"])
        if manifest["source_revision"] != REPRODUCTION_SOURCE:
            raise ValueError("historical reproduction manifest selects another source")
        expected_manifest = {}
        for path, original in sources.items():
            archived = retained["source/" + Path(path).name]
            expected_archived = original
            instrumented = name == "f2" and path.endswith("/identity.go")
            if instrumented:
                if original.count(hook_original) != 1:
                    raise ValueError("historical hash hook source location differs")
                expected_archived = original.replace(hook_original, hook_replacement)
            if archived != expected_archived:
                raise ValueError(f"historical reproduction source or bounded instrumentation differs: {path}")
            if name == "f1":
                expected_manifest[path] = {**identity(original), "git_blob": source_objects[path]}
            else:
                expected_manifest[path] = {"path": path, "git_blob": source_objects[path],
                                           "original_sha256": sha256(original), "original_length": len(original),
                                           "retained_sha256": sha256(archived), "retained_length": len(archived),
                                           "instrumented": instrumented}
        if name == "f1":
            if manifest != {"source_revision": REPRODUCTION_SOURCE, "producer_files": expected_manifest}:
                raise ValueError("F1 reproduction source identities differ from reviewed Git objects")
        else:
            hook = manifest["instrumentation"]
            files = manifest["files"]
            if (manifest["schema"] != "PATCH.1a/reproduction-source-identities-v1" or
                    len(files) != len(expected_manifest) or {row["path"]: row for row in files} != expected_manifest or
                    hook["file"] != "identity.go" or hook["exact_original"] != hook_original.decode() or
                    hook["exact_replacement"] != hook_replacement.decode() or not hook["effect"]):
                raise ValueError("F2 reproduction changed source identities or widened instrumentation")
        command = document(retained["command.json"])
        environment = command["environment"]
        if (command["argv"][1:] != arguments or not isinstance(command["argv"][0], str) or
                not command["cwd"].endswith("/reproduction-" + name + "/source") or
                type(command["exit_code"]) is not int or command["exit_code"] != 0 or
                command["stdout"] != "go-test.jsonl" or command["stderr"] != "go-test.stderr" or
                any(environment.get(key) != value for key, value in {
                    "GO111MODULE": "off", "GOTOOLCHAIN": "local", "GOPROXY": "off", "GOSUMDB": "off",
                }.items())):
            raise ValueError("historical reproduction command, isolation or completion differs")
        authored = retained[test_path]
        if not re.search(rb"(?m)^func " + test.encode() + rb"\(t \*testing\.T\) \{", authored):
            raise ValueError("historical reproduction omitted its selected authored test")
        if name == "f1":
            if (command["test_source"] != identity(authored) or command["report"] != "reproduction.json" or
                    environment["F1_REPRO_REPORT"] != str(Path(command["cwd"]).parent / "reproduction.json") or
                    command["tool"]["path"] != command["argv"][0] or not command["tool"]["version"] or
                    not re.fullmatch(r"[0-9a-f]{64}", command["tool"]["sha256"])):
                raise ValueError("F1 reproduction test, tool or output identities differ")
        elif (command["schema"] != "PATCH.1a/reproduction-command-v1" or
              command["source_revision"] != REPRODUCTION_SOURCE or not command["go_version"] or
              command["authored_test"] != {"path": test_path, **identity(authored)}):
            raise ValueError("F2 reproduction test or source selection differs")
        validate_reproduction_transcript(retained["go-test.jsonl"], test)
        reproduced[name] = document(retained["reproduction.json"])
    # The frozen reproduction inside the new report must agree with the actual
    # separately retained old-source run, including the equal-content proofs.
    validate_legacy_f1(reproduced["f1"])
    if reproduced["f1"] != validate_provenance_records(report):
        raise ValueError("F1 old-source reproduction and corrected report disagree")
    legacy = validate_bounded_work_records(report)["processing"]
    f2 = reproduced["f2"]
    expected = {
        "schema": "PATCH.1a/reproduction-f2-v1", "source_revision": REPRODUCTION_SOURCE,
        "case": "F2.legacy-v1-oversized-rejection", "applicable_limits": DEFAULT_LIMITS,
        "observed_input_bytes": legacy["observed_input_bytes"], "failure": "resource-limit-image",
        "content_hash_extents": [0, legacy["observed_input_bytes"]], "content_hash_operations": 2,
        "content_hash_bytes": legacy["observed_input_bytes"], "original_after": legacy["original_after"],
        "candidate_observation": legacy["private_candidate"], "successful_receipt": False,
        "derived_published": False, "weakness_reproduced": True, "scope": f2["scope"],
    }
    for value in f2["content_hash_extents"]:
        unsigned(value, "historical F2 hash extent")
    for key in ("observed_input_bytes", "content_hash_operations", "content_hash_bytes"):
        unsigned(f2[key], "historical F2 processing count")
    for key in ("successful_receipt", "derived_published", "weakness_reproduced"):
        boolean(f2[key])
    if f2 != expected or not f2["scope"]:
        raise ValueError("F2 old-source reproduction lacks the rejected full-input hash witness")
    return {"historical_reproductions": 2}


def relative(value):
    if not isinstance(value, str) or not value or value.startswith("/") or "\\" in value:
        raise ValueError(f"invalid relative path: {value!r}")
    if any(part in ("", ".", "..") for part in value.split("/")):
        raise ValueError(f"unsafe relative path: {value!r}")
    return value


def identity(raw):
    return {"sha256": sha256(raw), "length": len(raw)}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON member: {key}")
        result[key] = value
    return result


def document(raw):
    value = json.loads(raw, object_pairs_hook=unique_object)
    if not isinstance(value, dict):
        raise ValueError("required JSON record is not an object")
    return value


def files_at(history, revision, directory, exclude_evidence=False):
    oid = history.object_id(revision, directory)
    if oid is None:
        raise MissingEvidence(f"required historical directory absent: {directory}")
    found = {}

    def walk(tree, prefix):
        history.present(tree, "tree")
        for entry in history._git("ls-tree", "-z", tree).stdout.split(b"\0"):
            if not entry:
                continue
            metadata, raw_name = entry.split(b"\t", 1)
            mode, kind, member = metadata.decode().split()
            name = relative(raw_name.decode())
            path = f"{prefix}/{name}"
            if exclude_evidence and path == f"{directory}/evidence":
                continue
            if kind == "tree":
                walk(member, path)
            elif kind == "blob" and mode in ("100644", "100755"):
                history.present(member, "blob")
                found[path] = member
            else:
                raise ValueError(f"nonregular historical member: {path}")

    walk(oid, directory)
    return found


def disk_files(root, directory):
    base = root
    for part in relative(directory).split("/"):
        base /= part
        if base.is_symlink():
            raise ValueError(f"symlink evidence path: {base}")
    if not base.is_dir():
        raise MissingEvidence(f"evidence directory absent: {base}")
    found, directories = {}, set()
    for path in base.rglob("*"):
        mode = path.lstat().st_mode
        name = path.relative_to(root).as_posix()
        if stat.S_ISDIR(mode):
            directories.add(name)
        elif stat.S_ISREG(mode):
            if path.stat().st_size > MAX_FILE_BYTES:
                raise ValueError(f"evidence file exceeds bound: {name}")
            found[name] = path
        else:
            raise ValueError(f"nonregular evidence member: {name}")
        if len(found) + len(directories) > 256:
            raise ValueError("evidence inventory exceeds bound")
    expected_directories = {str(Path(name).parent) for name in found}
    for directory_name in list(expected_directories):
        expected_directories.update(str(parent) for parent in Path(directory_name).parents)
    if directories - expected_directories:
        raise ValueError("undeclared empty evidence directory")
    return found


def require_inventory(expected, actual, label):
    if set(actual) - set(expected):
        raise ValueError(f"unexpected {label}: {sorted(set(actual) - set(expected))}")
    if set(expected) - set(actual):
        raise MissingEvidence(f"missing {label}: {sorted(set(expected) - set(actual))}")


def validate_model_records(record, artifacts, source_bytes):
    version = report_version(source_bytes)
    expected_record = "PATCH.1/evidence-v1" if version == 1 else "PATCH.1a/evidence-v2"
    if record.get("schema") != expected_record:
        raise ValueError("capture schema disagrees with selected producer version")
    commands = record["commands"]
    by_id = {command["id"]: command for command in commands}
    if len(by_id) != len(commands):
        raise ValueError("duplicate command inventory")
    if not REQUIRED_COMMANDS <= by_id.keys():
        raise MissingEvidence("required command record is absent")
    output_names = []
    for name, command in by_id.items():
        if (not command["argv"] or not all(isinstance(arg, str) for arg in command["argv"])
                or not isinstance(command["cwd"], str) or type(command["exit_code"]) is not int):
            raise ValueError(f"malformed recorded command: {name}")
        if command["stdout"] not in artifacts or command["stderr"] not in artifacts:
            raise MissingEvidence(f"recorded command output missing: {name}")
        if name in REQUIRED_COMMANDS and command["exit_code"] != 0:
            raise ValueError(f"required command did not complete successfully: {name}")
        output_names.extend((command["stdout"], command["stderr"]))
    if len(output_names) != len(set(output_names)):
        raise ValueError("recorded commands share output artifact names")
    for name, arguments in (("go-test", ["test", "-count=1", "-json", "."]), ("go-vet", ["vet", "."])):
        if by_id[name]["argv"][1:] != arguments:
            raise ValueError(f"recorded command selection mismatch: {name}")
    build, model = by_id["go-build"]["argv"], by_id["model"]["argv"]
    if len(build) != 5 or build[1:3] != ["build", "-o"] or build[4] != "." or model != [build[3]]:
        raise ValueError("recorded build/model executable relationship mismatch")
    source_names = {Path(path).name for path in source_bytes if path.endswith(".go")}
    formatting = by_id["gofmt"]["argv"][1:]
    if (not formatting or formatting[0] != "-l" or len(formatting[1:]) != len(source_names)
            or {Path(name).name for name in formatting[1:]} != source_names):
        raise ValueError("gofmt did not select every producer Go source")
    if by_id["history-tests"]["argv"][1:] != ["-B", "test_history.py"]:
        raise ValueError("history-tests command did not select the complete suite")
    directories = {by_id[name]["cwd"] for name in REQUIRED_COMMANDS}
    if len(directories) != 1 or not next(iter(directories)).endswith("/" + PREFIX):
        raise ValueError("required commands disagree on the producer package directory")
    directory = next(iter(directories))
    if any(name not in (Path(name).name, directory + "/" + Path(name).name) for name in formatting[1:]):
        raise ValueError("gofmt selected a source outside the producer package")
    if by_id["model"]["stdout"] != "report.json" or by_id["go-test"]["stdout"] != "go-test.jsonl":
        raise ValueError("model/test command output binding mismatch")
    if artifacts[by_id["gofmt"]["stdout"]].strip():
        raise ValueError("recorded gofmt check found unformatted files")
    syntax = ast.parse(source_bytes[PREFIX + "/test_history.py"])
    history_count = sum(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_")
                        for cls in syntax.body if isinstance(cls, ast.ClassDef) and cls.name == "HistoricalCaptureTests"
                        for node in cls.body)
    history_output = artifacts[by_id["history-tests"]["stdout"]] + artifacts[by_id["history-tests"]["stderr"]]
    completion = re.search(rb"(?m)^Ran (\d+) tests? in [0-9.]+s$", history_output)
    if history_count == 0 or completion is None or int(completion[1]) != history_count or not history_output.rstrip().endswith(b"\nOK"):
        raise ValueError("history-tests output lacks complete successful unittest execution")
    inventory_path = PREFIX + "/inventory-v1.json" if version == 1 else INVENTORY_V2
    inventory = document(source_bytes[inventory_path])
    inventory_schema = "PATCH.1/case-inventory-v1" if version == 1 else "PATCH.1a/case-inventory-v2"
    if inventory.get("schema") != inventory_schema:
        raise ValueError("unsupported historical case inventory")
    if version == 2:
        previous = document(source_bytes[PREFIX + "/inventory-v1.json"])
        if (previous.get("schema") != "PATCH.1/case-inventory-v1" or
                any(inventory[key] != previous[key] for key in ("core_cases", "qualification_cases"))):
            raise ValueError("v2 inventory changed or dropped original finite objectives")
    report = document(artifacts["report.json"])
    if version == 2 and any(report.get(key) != value or record.get(key) != value for key, value in {
        "correction_review": REPRODUCTION_SOURCE, "reconciled_main": RECONCILED_MAIN,
    }.items()):
        raise ValueError("v2 reviewed/main provenance differs from fixed selected anchors")
    wanted = {"schema": "PATCH.1/observations-v1" if version == 1 else "PATCH.1a/observations-v2",
              "baseline": BASELINE, "contract": TRANSFORMATION_CONTRACT, "identity_version": IDENTITY_VERSION,
              "qualification_contract": "PATCH.1/qualification-model-v1" if version == 1 else "PATCH.1a/qualification-model-v2",
              "profile": MODEL_PROFILE, "guest": MODEL_GUEST}
    if version == 2:
        wanted["processing_contract"] = PROCESSING_VERSION
    if any(report.get(key) != value for key, value in wanted.items()) or report.get("all_model_expectations_met") is not True:
        raise ValueError("model report contract or outcome mismatch")
    required_tests = set()
    case_groups = [
        ("core_cases", "TestCoreE1ThroughE5", "passed", "expected", "actual"),
        ("qualification_cases", "TestQualificationFiniteInventory", "meets_expectation", "expected_assessment", "actual_assessment"),
    ]
    if version == 2:
        case_groups.extend([
            ("provenance_cases", "TestProvenanceFiniteInventory", "meets_expectation", "expected_assessment", "actual_assessment"),
            ("bounded_work_cases", "TestBoundedWorkFiniteInventory", "passed", "expected", "actual"),
        ])
    for key, parent, passed, expected, actual in case_groups:
        rows = report[key]
        names = [row["case"] for row in rows]
        if not names or len(names) != len(set(names)):
            raise ValueError("empty or duplicate model case inventory")
        if {row["case"]: row[expected] for row in rows} != inventory[key]:
            raise ValueError("report differs from independently selected case inventory")
        for row in rows:
            if row[passed] is not True or row[expected] != row[actual]:
                raise ValueError(f"recorded model mismatch: {row['case']}")
            required_tests.add(parent + "/" + row["case"])
    started, passed_tests, package_passes = set(), set(), 0
    for line in artifacts["go-test.jsonl"].splitlines():
        event = document(line)
        action, test = event.get("Action"), event.get("Test")
        if action in ("fail", "skip"):
            raise ValueError(f"failed or skipped recorded Go test: {test}")
        if test and action == "run":
            if test in started:
                raise ValueError(f"duplicate recorded Go test: {test}")
            started.add(test)
        if action == "pass":
            if test:
                if test not in started or test in passed_tests:
                    raise ValueError(f"unstarted or duplicated Go test pass: {test}")
                passed_tests.add(test)
            else:
                package_passes += 1
    case_prefixes = tuple(parent + "/" for _, parent, *_ in case_groups)
    observed_cases = {name for name in passed_tests if name.startswith(case_prefixes)}
    expected_top = set()
    for path, raw_source in source_bytes.items():
        if path.endswith("_test.go"):
            expected_top.update(name.decode() for name in re.findall(rb"(?m)^func (Test[A-Za-z0-9_]+)\(t \*testing\.T\) \{", raw_source))
    observed_top = {name for name in passed_tests if "/" not in name}
    if package_passes != 1 or started != passed_tests or observed_cases != required_tests or not expected_top or observed_top != expected_top:
        raise ValueError("incomplete test execution or report/test case inventory disagreement")
    if version == 2:
        if any(row.get("original_observation_scope") != "independent-known-bounded-harness-fixture"
               for row in report["core_cases"]):
            raise ValueError("v2 core fixture hashes were presented without their independent harness scope")
        validate_provenance_records(report)
        validate_bounded_work_records(report)
    lanes = report["unexecuted_lanes"]
    if (record["lanes"] != lanes or len(lanes) != len(LANES)
            or {lane["id"] for lane in lanes} != LANES
            or any(lane["status"] != "not-executed" or not lane["reason"] for lane in lanes)
            or not report["limitations"] or not record["limitations"] or not record["host"]):
        raise ValueError("integration disposition or limitations were lost")
    return {"recorded_go_tests": len(passed_tests), "recorded_model_cases": len(required_tests)}


def verify(history_root, producer, capture, evidence, applicability=None):
    for name, value in (("producer", producer), ("capture", capture)):
        require_commit(value, name)
    relative(evidence)
    if not evidence.startswith(PREFIX + "/evidence/"):
        raise ValueError("capture must be below the PATCH.1 evidence directory")
    history = AvailableHistory(history_root)
    for revision in (BASELINE, producer, capture):
        history.present(revision, "commit")
    if not history.is_ancestor(BASELINE, producer) or not history.is_ancestor(producer, capture):
        raise ValueError("selected baseline, producer and capture ancestry mismatch")
    committed = files_at(history, capture, evidence)
    disk = disk_files(history.repository, evidence)
    require_inventory(committed, disk, "capture files")
    raw = {}
    for name, path in disk.items():
        data = path.read_bytes()
        if data != history.read(capture, name):
            raise ValueError(f"capture bytes differ from selected reviewed commit: {name}")
        raw[name[len(evidence) + 1:]] = data
    if "validation.json" not in raw:
        raise MissingEvidence("validation.json is absent from the selected capture")
    record = document(raw.pop("validation.json"))
    if record.get("baseline") != BASELINE or record.get("producer") != producer:
        raise ValueError("receipt disagrees with independently selected authority")
    scoped = files_at(history, producer, PREFIX, exclude_evidence=True)
    sources = {path for path in scoped if Path(path).suffix in (".go", ".py")} | SHARED_SOURCES
    if INVENTORY_V2 in scoped:
        sources.add(INVENTORY_V2)
    if not {PREFIX + "/" + name for name in REQUIRED_SOURCES} <= sources:
        raise MissingEvidence("selected producer lacks required PATCH.1 sources")
    require_inventory(sources, record["producer_files"], "producer sources")
    source_bytes = {}
    for path in sources:
        if history.object_id(producer, path) is None:
            raise MissingEvidence(f"required historical source absent: {path}")
        source_bytes[path] = history.read(producer, path)
        expected = identity(source_bytes[path])
        if record["producer_files"][path] != expected or type(record["producer_files"][path].get("length")) is not int:
            raise ValueError(f"producer identity mismatch: {path}")
    require_inventory(raw, record["artifacts"], "artifact records")
    for name, data in raw.items():
        if record["artifacts"][name] != identity(data) or type(record["artifacts"][name].get("length")) is not int:
            raise ValueError(f"artifact identity mismatch: {name}")
    outcomes = validate_model_records(record, raw, source_bytes)
    if report_version(source_bytes) == 2:
        outcomes.update(validate_reproductions(history, producer, record, raw, document(raw["report.json"])))
    observation = Observation("PATCH.1 selected historical producer", producer,
                              files={path: record["producer_files"][path]["sha256"] for path in sources})
    current = ({"status": "unknown", "reason": "No optional applicability revision selected."}
               if applicability is None else compare(ApplicabilityHistory(history.repository), observation, applicability))
    return {"status": "valid", "baseline": BASELINE, "producer": producer, "capture": capture,
            "evidence": evidence, "outcomes": outcomes,
            "applicability": {**current, "scope": APPLICABILITY_SCOPE},
            "scope": "Retained source/capture integrity and recorded model outcomes only; no historical producer execution or native qualification."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", required=True)
    parser.add_argument("--producer", required=True)
    parser.add_argument("--capture", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--applicability")
    args = parser.parse_args(argv)
    try:
        result = verify(args.history, args.producer, args.capture, args.evidence, args.applicability)
        status = 0
    except (MissingEvidence, OSError) as error:
        result, status = {"status": "incomplete", "diagnostic": str(error)}, 2
    except (ValueError, KeyError, TypeError, RecursionError, SyntaxError) as error:
        result, status = {"status": "invalid", "diagnostic": str(error)}, 1
    print(json.dumps(result, sort_keys=True))
    return status


if __name__ == "__main__":
    sys.exit(main())
