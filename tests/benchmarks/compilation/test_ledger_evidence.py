"""Hermetic ledger controls over reconstructed retained observations; no Git or native work."""

import copy
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

import contracts
import summarize
import verify


ARCHIVES = verify.ROOT / "docs/research/compilation-scalability"


class HistoricalLedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads(verify.LEDGER.read_text())
        cls.cases = {}
        for attempt in cls.ledger["attempts"]:
            revision = attempt["source_revision"]
            if revision not in contracts.HISTORICAL_WORKFLOWS:
                continue
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                with ZipFile(verify.ROOT / attempt["retained_archive"]["path"]) as archive:
                    archive.extractall(root)
                capture = json.loads((root / "capture.json").read_text())
                manifest = json.loads((root / "manifest.json").read_text())
                results = json.loads((root / "results.json").read_text())
                contract = contracts.resolve_contract(manifest, hosted_workflow=capture["run"]["workflow"])
                summary = summarize.summarize(root, contract=contract)
                observer = (verify.observer_qualification(root, capture, results, contract)
                            if summary["validation"]["passed"] else None)
                # Preserve the real consumer results used by reconciliation,
                # without repeatedly copying the unrelated numeric group data.
                selected = {key: summary[key] for key in
                            ("experiment_inventory", "qualification", "calibration", "status_counts",
                             "native_darwin_arm64")}
                selected["validation"] = {key: summary["validation"][key] for key in ("passed", "errors")}
                original = json.loads((root / "summary.json").read_text())
                cls.cases[revision[:7]] = {
                    "capture": capture, "manifest": manifest,
                    "completion": json.loads((root / "completion.json").read_text()),
                    "summary": selected,
                    "original_summary": {"validation": {key: original["validation"][key]
                                                         for key in ("passed", "errors")}},
                    "observer": observer,
                }

    def reconcile(self, prefix="a36f45f", *, case=None, ledger=None):
        return verify.reconcile_ledger(**(case or self.cases[prefix]), ledger=ledger or self.ledger)

    def changed_ledger(self, prefix, field, value):
        ledger = copy.deepcopy(self.ledger)
        attempt = next(item for item in ledger["attempts"] if item["source_revision"].startswith(prefix))
        attempt[field] = value
        return ledger

    def test_all_four_captures_reconcile_without_changing_qualification(self):
        for prefix, case in self.cases.items():
            with self.subTest(capture=prefix):
                result = self.reconcile(prefix)
                actual = result["reconciliation"]
                self.assertEqual(actual["status"], "passed")
                self.assertEqual(actual["expected_workloads"], 42)
                self.assertEqual(actual["expected_cells"], 188)
                self.assertEqual(actual["attempted_cells"], 188)
                self.assertEqual(actual["calibration_successes"], 24)
                self.assertEqual(actual["measurement_integrity"],
                                 "passed" if prefix in {"2eeb9eb", "a36f45f"} else "failed")
                self.assertEqual(actual["used_for_canonical_resource_models"], prefix == "2eeb9eb")
                self.assertEqual(actual["reported_status_counts"], case["summary"]["status_counts"])

    def test_attempted_count_cannot_disagree_with_actual_execution(self):
        with self.assertRaisesRegex(ValueError, "benchmark_cells"):
            self.reconcile(ledger=self.changed_ledger("a36f45f", "benchmark_cells", 187))

    def test_present_expected_inventory_claims_must_reconcile(self):
        for field, value in (("expected_workloads", 41), ("expected_cells", 186), ("attempted_cells", 186)):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                self.reconcile(ledger=self.changed_ledger("a36f45f", field, value))

    def test_outcome_counts_must_match_reconstruction(self):
        counts = {"passed": 159, "timeout": 19, "unsupported": 10}
        with self.assertRaisesRegex(ValueError, "reported_status_counts"):
            self.reconcile(ledger=self.changed_ledger("a36f45f", "reported_status_counts", counts))

    def test_every_present_count_alias_must_reconcile(self):
        ledger = self.changed_ledger("a36f45f", "benchmark_status_counts", {"passed": 188})
        with self.assertRaisesRegex(ValueError, "benchmark_status_counts"):
            self.reconcile(ledger=ledger)
        ledger = self.changed_ledger("a36f45f", "successful_native_cells", 188)
        with self.assertRaisesRegex(ValueError, "successful_native_cells"):
            self.reconcile(ledger=ledger)

    def test_resource_stop_and_admission_claims_must_reconcile(self):
        for field, value in (("resource_stop_cells", 19), ("admission_failures", 9)):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                self.reconcile(ledger=self.changed_ledger("a36f45f", field, value))

    def test_calibration_counts_must_match_independent_observations(self):
        for value, field in (("23/24 native compilations passed", "successful"),
                             ("24/25 native compilations passed", "attempted")):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "calibration " + field):
                self.reconcile(ledger=self.changed_ledger("a36f45f", "calibration", value))

    def test_unrecognized_calibration_statement_is_not_guessed(self):
        with self.assertRaisesRegex(ValueError, "calibration count interpretation"):
            self.reconcile(ledger=self.changed_ledger("a36f45f", "calibration", "all calibrations were fine"))

    def test_historical_validation_counts_cannot_disagree(self):
        ledger = copy.deepcopy(self.ledger)
        ledger["build_0a_validation"]["historical_results"][-1]["calibration_successes"] = 23
        with self.assertRaisesRegex(ValueError, "BUILD.0a calibration_successes"):
            self.reconcile(ledger=ledger)
        for field, value in (("cells_accounted", 187), ("calibrations_validated", 23), ("status", "failed")):
            ledger = copy.deepcopy(self.ledger)
            ledger["attempts"][-1]["validation"][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "attempt validation " + field):
                self.reconcile(ledger=ledger)

    def test_failed_observer_capture_cannot_be_qualified_by_matching_compiler_counts(self):
        for prefix in ("177c453", "673631e"):
            case = copy.deepcopy(self.cases[prefix])
            case["summary"]["validation"].update(passed=True, errors=[])
            case["summary"]["qualification"]["measurement_integrity"] = "passed"
            # All original compilation/calibration counts are deliberately kept.
            with self.subTest(capture=prefix), self.assertRaisesRegex(ValueError, "independent measurement integrity"):
                self.reconcile(prefix, case=case)

    def test_original_observer_error_must_survive_reconstruction(self):
        for prefix in ("177c453", "673631e"):
            case = copy.deepcopy(self.cases[prefix])
            case["summary"]["validation"]["errors"] = []
            with self.subTest(capture=prefix), self.assertRaisesRegex(ValueError, "observer failure was lost"):
                self.reconcile(prefix, case=case)

    def test_failed_capture_cannot_gain_observer_qualification(self):
        case = copy.deepcopy(self.cases["177c453"])
        case["observer"] = copy.deepcopy(self.cases["a36f45f"]["observer"])
        with self.assertRaisesRegex(ValueError, "failed capture observer qualification"):
            self.reconcile("177c453", case=case)

    def test_canonical_model_use_remains_separate_from_integrity(self):
        for prefix in ("177c453", "673631e", "a36f45f"):
            with self.subTest(capture=prefix), self.assertRaisesRegex(ValueError, "canonical performance model use"):
                self.reconcile(prefix, ledger=self.changed_ledger(prefix, "used_for_resource_models", True))
        with self.assertRaisesRegex(ValueError, "canonical performance model use"):
            self.reconcile("2eeb9eb", ledger=self.changed_ledger("2eeb9eb", "used_for_resource_models", False))

    def test_native_environment_cannot_contradict_the_ledger(self):
        with self.assertRaisesRegex(ValueError, "native_environment"):
            self.reconcile(ledger=self.changed_ledger("a36f45f", "native_environment", False))

    def test_omitted_native_flag_on_failed_repeats_is_explicitly_interpreted(self):
        for prefix in ("177c453", "673631e"):
            interpretations = self.reconcile(prefix)["reconciliation"]["field_interpretations"]
            self.assertTrue(any("native_environment is absent" in item for item in interpretations))

    def test_final_observer_inner_and_outer_cleanup_intervals_are_distinct(self):
        ledger = copy.deepcopy(self.ledger)
        observer = ledger["attempts"][-1]["observer_qualification"]
        observer["outer_cleanup_wall_seconds"] = observer["cleanup_wall_seconds"]
        with self.assertRaisesRegex(ValueError, "observer outer_cleanup_wall_seconds"):
            self.reconcile(ledger=ledger)

    def test_original_summary_validation_and_producer_bindings_are_checked(self):
        ledger = copy.deepcopy(self.ledger)
        ledger["attempts"][-1]["original_producer_summary_validation"]["passed"] = False
        with self.assertRaisesRegex(ValueError, "original producer summary"):
            self.reconcile(ledger=ledger)
        ledger = copy.deepcopy(self.ledger)
        ledger["attempts"][-1]["producer_sha256"]["run.py"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "historical producer identities"):
            self.reconcile(ledger=ledger)

    def test_boolean_is_not_a_numeric_ledger_observation(self):
        with self.assertRaisesRegex(ValueError, "benchmark_cells"):
            self.reconcile(ledger=self.changed_ledger("a36f45f", "benchmark_cells", True))
        ledger = copy.deepcopy(self.ledger)
        ledger["attempts"][-1]["observer_qualification"]["nonterminal_rss_bytes"][0] = False
        with self.assertRaisesRegex(ValueError, "nonterminal_rss_bytes"):
            self.reconcile(ledger=ledger)


if __name__ == "__main__":
    unittest.main()
