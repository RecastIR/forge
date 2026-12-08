#!/usr/bin/env python3
"""Focused semantic mutations of retained COMP.2 outcome observations.

These unit tests call validators after digest verification, so all mutations
exercise substantive checks rather than a stale log hash. test_probe.py covers
the same entry point with receipt/log rebinding and capture-integrity checks.
"""

import copy
import json
import os
from pathlib import Path
import unittest

import outcome_evidence as evidence

HERE = Path(__file__).resolve().parent
CAPTURE = Path(os.environ.get("COMP2_OUTCOME_TEST_EVIDENCE", HERE / "evidence"))


def read(stage):
    return (CAPTURE / (stage + ".log")).read_text()


def object_log(stage):
    return json.loads(read(stage))


class OutcomeEvidenceTests(unittest.TestCase):
    def reject_json(self, validator, value, *args):
        with self.assertRaises(ValueError):
            validator(json.dumps(value), *args)

    def test_authoritative_inventory_and_retained_corpus(self):
        self.assertEqual(len(evidence.expected_corpus()["cases"]), 419)
        evidence.validate_corpus_inventory(read("E2.corpus-inventory"))
        result = evidence.validate_differential(read("E2.libm-differential"), True)
        self.assertEqual(result, {"complete": True, "cases": 419, "matches": 419,
                                  "known_divergences": 0, "failures": 0})

    def test_corpus_inventory_input_is_not_authorized_by_stdout(self):
        value = object_log("E2.corpus-inventory")
        value["cases"][0]["code_hex"] = "90"
        self.reject_json(evidence.validate_corpus_inventory, value)

    def test_missing_corpus_case(self):
        text = read("E2.libm-differential")
        with self.assertRaises(ValueError):
            evidence.validate_differential(text.split("\n", 1)[1], True)

    def test_duplicate_corpus_case(self):
        text = read("E2.libm-differential")
        with self.assertRaises(ValueError):
            evidence.validate_differential(text.splitlines()[0] + "\n" + text, True)

    def test_contradictory_corpus_summary(self):
        text = read("E2.libm-differential").replace("419/419", "418/419")
        with self.assertRaises(ValueError):
            evidence.validate_differential(text, True)

    def test_malformed_corpus_verdict(self):
        text = read("E2.libm-differential").replace("ok   ", "PASS ", 1)
        with self.assertRaises(ValueError):
            evidence.validate_differential(text, True)

    def test_corpus_disassembly_binds_case_bytes(self):
        text = read("E2.libm-differential")
        line = text.splitlines()[0]
        text = text.replace(line, line[:line.index("[")] + "[nop]", 1)
        with self.assertRaises(ValueError):
            evidence.validate_differential(text, True)

    def test_corpus_nonzero_exit_cannot_claim_successful_summary(self):
        with self.assertRaises(ValueError):
            evidence.validate_differential(read("E2.libm-differential"), False)

    def test_corpus_summary_must_follow_cases(self):
        lines = read("E2.libm-differential").splitlines()
        summary = lines.pop()
        with self.assertRaises(ValueError):
            evidence.validate_differential(summary + "\n" + "\n".join(lines), True)

    def test_corpus_fixed_suffix_not_allowed_on_ok(self):
        lines = read("E2.libm-differential").splitlines()
        lines[0] += " -- matches now; drop the known= note"
        with self.assertRaises(ValueError):
            evidence.validate_differential("\n".join(lines), True)

    def test_original_compiler_failure_remains_incomplete(self):
        self.assertFalse(evidence.validate_differential(read("E2.original-differential"), False)["complete"])
        with self.assertRaises(ValueError):
            evidence.validate_differential(read("E2.original-differential"), True)

    def test_self_check_reconstructs_retained_rows(self):
        result = evidence.validate_self_check(read("E6.function-self-check"), True)
        self.assertEqual(result["original_matches"], 40)
        self.assertEqual(result["mutation_discrepancies"], 37)

    def test_self_check_contradictory_summary(self):
        text = read("E6.function-self-check").replace("differs on 37", "differs on 36")
        with self.assertRaises(ValueError):
            evidence.validate_self_check(text, True)

    def test_self_check_missing_comparison(self):
        text = read("E6.function-self-check").split("\n", 1)[1]
        with self.assertRaises(ValueError):
            evidence.validate_self_check(text, True)

    def test_self_check_case_order(self):
        lines = read("E6.function-self-check").splitlines()
        first = json.loads(lines[0])
        first["case"] = 1
        lines[0] = json.dumps(first)
        with self.assertRaises(ValueError):
            evidence.validate_self_check("\n".join(lines), True)

    def test_self_check_changed_verdict_with_unchanged_summary(self):
        lines = read("E6.function-self-check").splitlines()
        for index, line in enumerate(lines):
            if not line.startswith("{"):
                continue
            row = json.loads(line)
            if row["phase"] == "sin_cos_swapped" and row["differences"]:
                row["differences"] = []
                lines[index] = json.dumps(row)
                break
        with self.assertRaises(ValueError):
            evidence.validate_self_check("\n".join(lines), True)

    def test_self_check_mismatched_stops_cannot_match(self):
        lines = read("E6.function-self-check").splitlines()
        row = json.loads(lines[0])
        row.update(reference_stop=0, target_stop=1, differences=[])
        lines[0] = json.dumps(row)
        with self.assertRaises(ValueError):
            evidence.validate_self_check("\n".join(lines), True)

    def test_self_check_matching_wrong_stops_rejected(self):
        lines = read("E6.function-self-check").splitlines()
        row = json.loads(lines[0])
        row.update(reference_stop=0, target_stop=0, differences=[])
        lines[0] = json.dumps(row)
        with self.assertRaises(ValueError):
            evidence.validate_self_check("\n".join(lines), True)

    def test_self_check_fault_skip_is_not_seeded_execution(self):
        lines = read("E6.function-self-check").splitlines()
        row = json.loads(lines[0])
        row.update(reference_stop="fault", target_stop="skip", differences=[])
        lines[0] = json.dumps(row)
        with self.assertRaises(ValueError):
            evidence.validate_self_check("\n".join(lines), True)

    def test_self_check_equal_values_cannot_count_as_difference(self):
        lines = read("E6.function-self-check").splitlines()
        row = json.loads(lines[40])
        row["differences"] = [["eax", "00000000", "00000000"]]
        lines[40] = json.dumps(row)
        with self.assertRaises(ValueError):
            evidence.validate_self_check("\n".join(lines), True)

    def test_self_check_duplicate_differences_rejected(self):
        lines = read("E6.function-self-check").splitlines()
        row = json.loads(lines[40])
        row["differences"].append(row["differences"][0])
        lines[40] = json.dumps(row)
        with self.assertRaises(ValueError):
            evidence.validate_self_check("\n".join(lines), True)

    def test_self_check_partial_failure_retains_rows(self):
        lines = read("E6.function-self-check").splitlines()[:3]
        result = evidence.validate_self_check("\n".join(lines) + "\nRuntimeError: execution failed\n", False)
        self.assertFalse(result["complete"])
        self.assertEqual(result["original_matches"], 3)

    def test_failure_policy_observations(self):
        evidence.validate_failure_policies(read("E2.failure-policies"))
        mutations = {"unimplemented_marker": False, "todo_marker": True,
                     "decoded": "nop", "instruction_hex": "90", "instruction_size": 1,
                     "injected_failure_returned_entries": 0, "injected_failure_calls": 0,
                     "empty_failed_body_emitted": False,
                     "failed_body_count": 0, "returned_entries": []}
        for key, value in mutations.items():
            with self.subTest(key=key):
                observed = object_log("E2.failure-policies")
                observed[key] = value
                self.reject_json(evidence.validate_failure_policies, observed)

    def test_modified_emitted_text_with_updated_digest(self):
        observed = object_log("E2.failure-policies")
        observed["emitted_text"] += " return;"
        observed["emitted_sha256"] = evidence.sha256(observed["emitted_text"].encode())
        self.reject_json(evidence.validate_failure_policies, observed)

    def test_missing_failure_observation(self):
        observed = object_log("E2.failure-policies")
        del observed["todo_marker"]
        self.reject_json(evidence.validate_failure_policies, observed)

    def test_patch_positive_and_negative_controls(self):
        evidence.validate_patch_targets(read("E4.patch-targets"))
        for key in ("present_target_applied", "absent_target_silently_unchanged",
                    "replacement_removed_original", "replacement_present"):
            with self.subTest(key=key):
                observed = object_log("E4.patch-targets")
                observed[key] = False
                self.reject_json(evidence.validate_patch_targets, observed)

    def test_patch_source_outputs_are_observed(self):
        for key in ("present", "absent", "replaced"):
            with self.subTest(key=key):
                observed = object_log("E4.patch-targets")
                observed[key] = "unrelated source"
                self.reject_json(evidence.validate_patch_targets, observed)

    def test_comparator_control_results(self):
        evidence.validate_comparator_controls(read("E6.comparator-controls"))
        mutations = {"function_adjacent_float_word_integer_delta": [["mem", "0", "1"]],
                     "function_gpr_negative_control": [], "reference_fault_target_skip": [["stop", "skip", "fault"]],
                     "civ3_pointer_shaped_scalar_delta": [0], "civ3_small_scalar_negative_control": [],
                     "civ3_length_negative_control": []}
        for key, value in mutations.items():
            with self.subTest(key=key):
                observed = object_log("E6.comparator-controls")
                observed[key] = value
                self.reject_json(evidence.validate_comparator_controls, observed)

    def test_comparator_inputs_are_bound(self):
        observed = object_log("E6.comparator-controls")
        observed["inputs"]["float_word_integers"][1] = observed["inputs"]["float_word_integers"][0]
        self.reject_json(evidence.validate_comparator_controls, observed)

    def test_artifact_observations(self):
        observed = object_log("E3.artifact")
        identity = {"sha256": observed["sha256"], "bytes": observed["bytes"]}
        evidence.validate_artifact(json.dumps(observed), identity)
        for key, value in {"format": "PE32", "architecture": "aarch64", "machine": 183,
                           "bytes": observed["bytes"] + 1, "header_hex": "00", "sha256": "0" * 64}.items():
            with self.subTest(key=key):
                changed = copy.deepcopy(observed)
                changed[key] = value
                self.reject_json(evidence.validate_artifact, changed, identity)

    def test_artifact_cannot_be_relocatable_object(self):
        observed = object_log("E3.artifact")
        identity = {"sha256": observed["sha256"], "bytes": observed["bytes"]}
        header = bytearray.fromhex(observed["header_hex"])
        header[16:18] = (1).to_bytes(2, "little")
        observed["header_hex"] = header.hex()
        self.reject_json(evidence.validate_artifact, observed, identity)

    def test_native_execution_requires_complete_registers(self):
        expected = 42
        self.assertEqual(evidence.validate_native_execution(read("E1.execute"), expected, "E1.execute")["eax"], expected)
        for text in ("eax=43 esp=4325380 ebp=4329472\n", "eax=42\n", "eax=4294967296 esp=4325380 ebp=4329472\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                evidence.validate_native_execution(text, expected, "E1.execute")

    def test_reference_observations_typed_complete_and_expected(self):
        observed = object_log("E1.reference")
        identity = {"sha256": observed["input_sha256"]}
        evidence.validate_reference(json.dumps(observed), identity, 42)
        for key, value in {"eax": 43, "esp": "4325380", "ebp": True, "eip": 0,
                           "eflags": observed["eflags"] | 1, "input_sha256": "0" * 64}.items():
            with self.subTest(key=key):
                changed = copy.deepcopy(observed)
                changed[key] = value
                self.reject_json(evidence.validate_reference, changed, identity, 42)
        changed = copy.deepcopy(observed)
        changed["eflags"] = 0
        self.reject_json(evidence.validate_reference, changed, identity, 42)
        del observed["eflags"]
        self.reject_json(evidence.validate_reference, observed, identity, 42)

    def test_translation_inventory(self):
        text = read("E1.translate")
        evidence.validate_translation(text, 2, 2, True)
        with self.assertRaises(ValueError):
            evidence.validate_translation(text.replace("dispatch table with 2 entries", "dispatch table with 1 entries"), 2, 2, True)

    def test_catalogue_contents_and_artifact_identity(self):
        contract = json.loads((HERE / "contract.json").read_text())
        catalogue = evidence.expected_catalogue(2, contract["fixture"])
        text = json.dumps(catalogue)
        receipt = {"catalogues": {"minimal": text}, "snapshots": {"minimal": {"functions.json": {
            "sha256": evidence.sha256(text.encode()), "bytes": len(text.encode())}}}}
        evidence.validate_catalogues(receipt, contract)
        catalogue[0]["calls_to"] = []
        text = json.dumps(catalogue)
        receipt["catalogues"]["minimal"] = text
        receipt["snapshots"]["minimal"]["functions.json"] = {"sha256": evidence.sha256(text.encode()), "bytes": len(text.encode())}
        with self.assertRaises(ValueError):
            evidence.validate_catalogues(receipt, contract)

    def test_duplicate_json_observation_key(self):
        with self.assertRaises(ValueError):
            evidence.parse_json('{"eax":42,"eax":42}', "test")


if __name__ == "__main__":
    unittest.main()
