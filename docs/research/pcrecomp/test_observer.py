"""Offline semantic regressions over the retained bounded observer capture.

Run: python3 -B docs/research/pcrecomp/test_observer.py
These are evidence mutation tests. The two execution-level negative controls
are separately retained in E2.observer-controls.log and reproduced by capture.
"""

import copy
import json
from pathlib import Path
import unittest

import observer


EVIDENCE = Path(__file__).resolve().parent / "evidence"


def encode(rows):
    return "".join(json.dumps(row) + "\n" for row in rows)


class ObserverTests(unittest.TestCase):
    def setUp(self):
        self.raw = [json.loads(line) for line in
                    (EVIDENCE / "E2.raw-observations.log").read_text().splitlines()]
        self.controls = [json.loads(line) for line in
                         (EVIDENCE / "E2.observer-controls.log").read_text().splitlines()]

    def row(self, name="comp2.sse-store", kind="target"):
        return next(row for row in self.raw if row["case"] == name and row["kind"] == kind)

    def reject_raw(self):
        with self.assertRaises(ValueError):
            observer.validate_raw(encode(self.raw))

    def reject_controls(self):
        with self.assertRaises(ValueError):
            observer.validate_controls(encode(self.controls))

    def test_retained_positive_cases_pass(self):
        result = observer.validate_raw(encode(self.raw))
        self.assertEqual((result["reference_cases"], result["target_cases"], result["complete"]),
                         (8, 8, True))

    def test_retained_execution_controls_pass(self):
        result = observer.validate_controls(encode(self.controls))
        self.assertEqual((result["reference_cases"], result["target_cases"]), (2, 2))
        for row in self.controls:
            self.assertEqual(row["semantic_failures"], ["memory"])
        self.assertTrue(all(row["differences"] == [] for row in self.controls
                            if row["kind"] == "target"))

    def test_sse_exact_independent_expected_representation(self):
        self.assertEqual(observer.sse_expected_bytes(), bytes.fromhex("00007040"))
        self.assertEqual(int.from_bytes(observer.sse_expected_bytes(), "little"), 0x40700000)
        spec = observer.raw_case_specs()[-1]
        for kind in ("reference", "target"):
            actual = observer.destination_bytes(spec, self.row(kind=kind)["observation"],
                                                0x410100, 4, kind)
            self.assertEqual(actual, bytes.fromhex("00007040"))

    def test_wrong_sse_value_rejected_even_with_honest_mismatch_record(self):
        target = self.row()
        target["observation"]["mem"][str(0x410102)] = 0x40
        target["semantic_failures"] = ["memory"]
        target["differences"] = ["mem"]
        self.reject_raw()

    def test_missing_sse_destination_delta_rejected(self):
        self.row()["observation"]["mem"] = {}
        self.reject_raw()

    def test_incomplete_sse_destination_delta_rejected(self):
        self.row()["observation"]["mem"].pop(str(0x410102))
        self.reject_raw()

    def test_sse_result_at_wrong_destination_rejected(self):
        target = self.row()
        target["observation"]["mem"] = {str(int(key) + 16): value
                                             for key, value in target["observation"]["mem"].items()}
        target["semantic_failures"] = ["memory"]
        target["differences"] = ["mem"]
        self.reject_raw()

    def test_matching_incorrect_sse_results_rejected(self):
        for kind in ("reference", "target"):
            row = self.row(kind=kind)
            row["observation"]["mem"] = {str(0x410102): 0x40, str(0x410103): 0xBF}
            row["semantic_failures"] = ["memory"]
        self.row()["differences"] = []
        self.reject_raw()

    def test_original_unrelated_register_encoding_rejected(self):
        self.row(kind="reference")["code_hex"] = "f30f1006f30f104e04f30f58c1f30f111f"
        for kind in ("reference", "target"):
            self.row(kind=kind)["observation"]["mem"] = {}
            self.row(kind=kind)["semantic_failures"] = ["memory"]
        self.reject_raw()

    def test_matching_empty_register_dictionaries_rejected(self):
        for kind in ("reference", "target"):
            self.row(kind=kind)["observation"]["regs"] = {}
        self.reject_raw()

    def test_matching_incomplete_register_dictionaries_rejected(self):
        for kind in ("reference", "target"):
            self.row(kind=kind)["observation"]["regs"].pop("esi")
        self.reject_raw()

    def test_unexpected_register_rejected(self):
        self.row()["observation"]["regs"]["eip"] = 0x400010
        self.reject_raw()

    def test_invalid_register_widths_and_types_rejected(self):
        original = copy.deepcopy(self.raw)
        for value in (-1, 0x100000000, True, 1.0, "16"):
            with self.subTest(value=value):
                self.raw = copy.deepcopy(original)
                self.row()["observation"]["regs"]["eax"] = value
                self.reject_raw()

    def test_invalid_memory_values_rejected(self):
        original = copy.deepcopy(self.raw)
        for value in (-1, 256, True, 112.0, "112"):
            with self.subTest(value=value):
                self.raw = copy.deepcopy(original)
                self.row()["observation"]["mem"][str(0x410102)] = value
                self.reject_raw()

    def test_invalid_memory_addresses_rejected(self):
        original = copy.deepcopy(self.raw)
        for address in ("04100000", "-1", "0x410102", "4194303", "4456448", "garbage"):
            with self.subTest(address=address):
                self.raw = copy.deepcopy(original)
                value = self.row()["observation"]["mem"].pop(str(0x410102))
                self.row()["observation"]["mem"][address] = value
                self.reject_raw()

    def test_unchanged_byte_cannot_be_reported_as_change(self):
        self.row()["observation"]["mem"][str(0x410100)] = 0
        self.reject_raw()

    def test_missing_required_architectural_fields_rejected(self):
        original = copy.deepcopy(self.raw)
        for field in ("regs", "eflags", "mem", "fp_depth", "st"):
            with self.subTest(field=field):
                self.raw = copy.deepcopy(original)
                for kind in ("reference", "target"):
                    self.row(kind=kind)["observation"].pop(field)
                self.reject_raw()

    def test_invalid_flags_width_or_type_rejected(self):
        original = copy.deepcopy(self.raw)
        for flags in (-1, 1 << 32, True, 514.0):
            with self.subTest(flags=flags):
                self.raw = copy.deepcopy(original)
                self.row()["observation"]["eflags"] = flags
                self.reject_raw()

    def test_flag_comparison_mask_cannot_be_weakened(self):
        self.row(kind="reference")["comparison_mask"] = 0
        self.reject_raw()

    def test_unobserved_flags_do_not_require_agreement(self):
        self.row()["observation"]["eflags"] ^= 1 << 8
        observer.validate_raw(encode(self.raw))

    def test_matching_wrong_expected_arithmetic_flag_rejected(self):
        for kind in ("reference", "target"):
            row = self.row("comp2.inc-carry", kind)
            row["observation"]["eflags"] &= ~1
            row["semantic_failures"] = ["flags"]
        self.reject_raw()

    def test_undefined_flags_cannot_hide_required_observations(self):
        self.row("comp2.inc-carry", "reference")["undefined_flags"] = ["CF"]
        self.reject_raw()

    def test_input_register_mutation_rejected(self):
        self.row(kind="reference")["initial_regs"]["eax"] = 17
        self.reject_raw()

    def test_boolean_input_value_is_not_integer(self):
        self.row(kind="reference")["initial_regs"]["edx"] = False
        self.reject_raw()

    def test_input_memory_mutation_rejected(self):
        self.row(kind="reference")["initial_memory_hex"][str(0x410000)] = "0000803f00000040"
        self.reject_raw()

    def test_floating_control_configuration_mutations_rejected(self):
        original = copy.deepcopy(self.raw)
        for field, value in (("initial_x87_cw", 0x37F), ("initial_mxcsr", 0x3F80),
                             ("initial_xmm", [1] * 8), ("initial_x87_top", 1),
                             ("reference_initial_x87_tag", 0xFFFF)):
            with self.subTest(field=field):
                self.raw = copy.deepcopy(original)
                self.row(kind="reference")[field] = value
                self.reject_raw()

    def test_x87_store_requires_complete_expected_destination(self):
        for kind in ("reference", "target"):
            row = self.row("comp2.x87-store", kind)
            row["observation"]["mem"] = {}
            row["semantic_failures"] = ["memory"]
        self.reject_raw()

    def test_x87_stack_and_depth_observations_rejected_when_contradictory(self):
        original = copy.deepcopy(self.raw)
        for field, value in (("fp_depth", 1), ("fp_depth", True), ("fp_depth", -1),
                             ("fp_depth", 9), ("st", [3.25]), ("st", {})):
            with self.subTest(field=field, value=value):
                self.raw = copy.deepcopy(original)
                self.row("comp2.x87-store")["observation"][field] = value
                self.reject_raw()

    def test_preserved_gpr_wrong_on_both_sides_rejected(self):
        for kind in ("reference", "target"):
            row = self.row("comp2.partial-al", kind)
            row["observation"]["regs"]["ebx"] = 2
            row["semantic_failures"] = ["registers"]
        self.reject_raw()

    def test_missing_duplicate_or_reordered_case_rejected(self):
        original = copy.deepcopy(self.raw)
        variants = [original[1:], original + [original[-1]],
                    [original[1], original[0]] + original[2:]]
        for rows in variants:
            with self.subTest(rows=len(rows)):
                self.raw = rows
                self.reject_raw()

    def test_missing_comparison_outcome_rejected(self):
        self.row().pop("differences")
        self.reject_raw()

    def test_false_semantic_outcome_rejected(self):
        self.row()["semantic_failures"] = ["memory"]
        self.reject_raw()

    def test_missing_execution_control_rejected(self):
        self.controls.pop()
        self.reject_controls()

    def test_execution_control_cannot_claim_correct_result(self):
        for row in self.controls:
            row["observation"]["mem"] = {str(0x410102): 0x70, str(0x410103): 0x40}
            row["semantic_failures"] = []
        self.reject_controls()

    def test_execution_control_cannot_substitute_arbitrary_wrong_result(self):
        for row in self.controls:
            row["observation"]["mem"] = {str(0x410102): 0x50, str(0x410103): 0x40}
        self.reject_controls()

    def test_duplicate_json_fields_rejected(self):
        text = encode(self.raw)
        text = text.replace('"eflags": 514', '"eflags": 514, "eflags": 514', 1)
        with self.assertRaises(ValueError):
            observer.validate_raw(text)

    def test_nonfinite_json_value_rejected(self):
        text = encode(self.raw).replace('"st": []', '"st": [NaN]', 1)
        with self.assertRaises(ValueError):
            observer.validate_raw(text)

    def test_failed_target_preserves_reference_prefix(self):
        text = encode(self.raw[:8]) + "Traceback (most recent call last):\nfailed target build\n"
        result = observer.validate_raw(text, successful=False)
        self.assertEqual((result["reference_cases"], result["target_cases"], result["complete"]),
                         (8, 0, False))
        with self.assertRaises(ValueError):
            observer.validate_raw(text, successful=True)

    def test_failed_log_cannot_hide_later_structured_observation(self):
        text = encode(self.raw[:8]) + "Traceback (most recent call last):\nfailed target build\n"
        text += encode(self.raw[8:])
        with self.assertRaises(ValueError):
            observer.validate_raw(text, successful=False)

    def test_failed_mismatch_retains_observations_without_promotion(self):
        for kind in ("reference", "target"):
            row = self.row(kind=kind)
            row["observation"]["mem"] = {}
            row["semantic_failures"] = ["memory"]
        observer.validate_raw(encode(self.raw), successful=False)
        self.reject_raw()


if __name__ == "__main__":
    unittest.main()
