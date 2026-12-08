"""Hermetic accounting controls. All evidence made here is explicitly synthetic.

These records test the validator; they are never loaded by its production CLI
and establish no Forge instruction qualification.
"""

import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

import qualification as q


CONFIGURATIONS = {
    "test-baseline": {"role": "target", "variant": "baseline"},
    "test-o2": {"role": "target", "variant": "o2"},
    "test-reference": {"role": "reference", "variant": "reference"},
    "test-supplement": {"role": "supplementary", "variant": "reference"},
}
REQUIRED = ["test-baseline", "test-o2", "test-reference"]


def outcome(status="passed", historical=None):
    return {
        "status": status,
        "historical_status": historical or ("passed" if status == "stale" else status),
        "provenance": {"synthetic": True, "fixture": "validator-test-only"},
        "source_applicability": {"status": "changed" if status == "stale" else "unchanged"},
        "reason": "Synthetic validator control; not actual instruction evidence.",
    }


def case(observations=("result", "parent-preservation")):
    return {"observations": list(observations), "comparison_policy": "synthetic-exact",
            "scope": "Synthetic complete result and parent-register observation.",
            "limitations": ["Validator testing only; no native execution."],
            "configurations": {name: outcome() for name in REQUIRED}}


def obligation(name, observation):
    return {"id": name, "description": f"Synthetic {name} obligation.", "observation": observation,
            "classification": "required", "justification": "Required synthetic contract.",
            "required_configurations": list(REQUIRED)}


def association(case_id="test/case", obligations=None, configs=None, required=True):
    return {"case": case_id, "obligations": obligations or ["result", "parent"],
            "configurations": list(REQUIRED) if configs is None else configs,
            "comparison_policy": "synthetic-exact", "scope": "Synthetic case observation boundary.",
            "limitations": ["Not actual Forge evidence."], "required": required}


def contract():
    return {"schema_version": 1, "implementation_baseline": "a" * 40,
            "provenance": {"research": "synthetic-test", "support_inventory": "synthetic-test"},
            "forms": [{
                "id": "test.form", "label": "Synthetic bounded form", "kind": "instruction",
                "identity": {"isa": "synthetic", "mode": "test", "operation": "TEST",
                             "operand_form": "register-register", "width": 8, "encoding": "test bytes",
                             "addressing": "none", "features": ["test"], "context": "validator only",
                             "preconditions": ["initialized synthetic inputs"], "restrictions": ["not actual evidence"]},
                "admission": {"status": "restricted", "basis": "Synthetic admitted test form."},
                "obligations": [obligation("result", "result"), obligation("parent", "parent-preservation")],
                "associations": [association()],
            }]}


def baseline(document):
    return {"schema_version": 1, "required_forms": q.contract_projection(document), "changes": []}


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.document = contract()
        self.cases = {"test/case": case()}
        self.form = self.document["forms"][0]
        self.configurations = copy.deepcopy(CONFIGURATIONS)
        self.reviewed = baseline(self.document)

    def evaluate(self, reviewed=None, previous=None):
        return q.evaluate(self.document, self.cases, self.configurations,
                          reviewed or baseline(self.document), previous)

    def status(self):
        return self.evaluate()["forms"][0]["status"]

    def test_complete_bounded_claim_qualifies(self):
        report = self.evaluate()
        self.assertEqual(report["forms"][0]["status"], "qualified")
        self.assertEqual(report["forms"][0]["historical_status"], "qualified")
        self.assertEqual(len(report["forms"][0]["obligations"][0]["configurations"]), 3)
        self.assertEqual(report["validation_failures"], [])

    def test_duplicate_form_id_rejected(self):
        self.document["forms"].append(copy.deepcopy(self.form))
        with self.assertRaisesRegex(ValueError, "duplicate form identity"):
            self.evaluate()

    def test_duplicate_architectural_identity_rejected(self):
        other = copy.deepcopy(self.form)
        other["id"] = "another.id"
        self.document["forms"].append(other)
        with self.assertRaisesRegex(ValueError, "duplicate architectural form identity"):
            self.evaluate()

    def test_duplicate_obligation_id_rejected(self):
        self.form["obligations"].append(copy.deepcopy(self.form["obligations"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate obligation identity"):
            self.evaluate()

    def test_duplicate_obligation_across_forms_rejected(self):
        other = copy.deepcopy(self.form)
        other["id"] = "another.id"
        other["identity"]["width"] = 16
        self.document["forms"].append(other)
        with self.assertRaisesRegex(ValueError, "duplicate obligation identity"):
            self.evaluate()

    def test_unknown_case_rejected(self):
        self.form["associations"][0]["case"] = "test/unknown"
        with self.assertRaisesRegex(ValueError, "unknown case reference"):
            self.evaluate()

    def test_unknown_obligation_rejected(self):
        self.form["associations"][0]["obligations"].append("absent")
        with self.assertRaisesRegex(ValueError, "unknown obligation reference"):
            self.evaluate()

    def test_missing_association_is_unqualified(self):
        self.form["associations"] = []
        self.assertEqual(self.status(), "unqualified")

    def test_missing_one_observation_is_partial(self):
        self.form["associations"][0]["obligations"].remove("parent")
        self.assertEqual(self.status(), "partial")

    def test_observation_extrapolation_rejected(self):
        self.cases["test/case"]["observations"].remove("parent-preservation")
        with self.assertRaisesRegex(ValueError, "observation outside case declared scope"):
            self.evaluate()

    def test_comparison_mask_change_rejected(self):
        self.form["associations"][0]["comparison_policy"] = "synthetic-mask-away-defined-bit"
        with self.assertRaisesRegex(ValueError, "comparison policy differs"):
            self.evaluate()

    def test_non_applicable_requires_justification(self):
        row = obligation("memory", "memory")
        row.update(classification="non-applicable", required_configurations=[], justification="")
        self.form["obligations"].append(row)
        with self.assertRaisesRegex(ValueError, "unjustified non-applicable"):
            self.evaluate()

    def test_justified_non_applicable_does_not_block(self):
        row = obligation("memory", "memory")
        row.update(classification="non-applicable", required_configurations=[],
                   justification="Synthetic register-only operation has no data-memory effects.")
        self.form["obligations"].append(row)
        self.assertEqual(self.status(), "qualified")

    def test_deferred_and_unresolved_remain_visible(self):
        for classification in ("deferred", "unresolved"):
            with self.subTest(classification=classification):
                row = obligation("flags", "flags")
                row.update(classification=classification, justification="No synthetic flag observer exists.")
                self.form["obligations"].append(row)
                self.assertEqual(self.status(), "partial")
                self.form["obligations"].pop()

    def test_failed_applicable_evidence_blocks(self):
        self.cases["test/case"]["configurations"]["test-o2"] = outcome("failed")
        self.assertEqual(self.status(), "failed")

    def test_failed_evidence_cannot_be_labelled_passing(self):
        self.cases["test/case"]["configurations"]["test-o2"] = outcome("passed", "failed")
        with self.assertRaisesRegex(ValueError, "passing historical provenance"):
            self.evaluate()

    def test_unavailable_evidence_is_not_complete(self):
        self.cases["test/case"]["configurations"]["test-reference"] = outcome("unavailable")
        self.assertEqual(self.status(), "unavailable")
        self.cases["test/case"]["configurations"]["test-reference"]["status"] = "passed"
        with self.assertRaisesRegex(ValueError, "passing historical provenance"):
            self.evaluate()

    def test_missing_baseline_o2_and_reference_rows(self):
        for config in REQUIRED:
            with self.subTest(configuration=config):
                removed = self.cases["test/case"]["configurations"].pop(config)
                self.assertEqual(self.status(), "partial")
                self.cases["test/case"]["configurations"][config] = removed

    def test_missing_required_configuration_declaration_is_incomplete(self):
        for config in REQUIRED:
            with self.subTest(configuration=config):
                self.form["obligations"][0]["required_configurations"].remove(config)
                result = self.evaluate()["forms"][0]
                self.assertEqual(result["status"], "partial")
                self.assertTrue(result["obligations"][0]["missing_dimensions"])
                self.form["obligations"][0]["required_configurations"].append(config)

    def test_missing_associated_configuration_is_incomplete(self):
        self.form["associations"][0]["configurations"].remove("test-o2")
        self.assertEqual(self.status(), "partial")

    def test_stale_current_keeps_historical_qualification(self):
        self.cases["test/case"]["configurations"]["test-o2"] = outcome("stale")
        result = self.evaluate()["forms"][0]
        self.assertEqual((result["status"], result["historical_status"]), ("stale", "qualified"))

    def test_stale_or_incompatible_applicability_cannot_pass(self):
        for applicability in ("changed", "unknown", "incompatible"):
            with self.subTest(applicability=applicability):
                row = self.cases["test/case"]["configurations"]["test-baseline"]
                row["source_applicability"]["status"] = applicability
                with self.assertRaisesRegex(ValueError, "incompatible or stale evidence"):
                    self.evaluate()

    def test_incompatible_producer_rejects_qualification(self):
        self.cases["test/case"]["configurations"]["test-baseline"] = outcome("incompatible")
        self.assertEqual(self.status(), "failed")

    def test_missing_historical_provenance_is_not_a_pass(self):
        row = self.cases["test/case"]["configurations"]["test-baseline"]
        row["provenance"] = {}
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.evaluate()
        row.update(status="missing", historical_status="missing", reason="Historical provenance not retained.")
        self.assertEqual(self.status(), "partial")

    def test_no_enabled_obligations_is_unknown_not_vacuous_success(self):
        self.form.update(obligations=[], associations=[])
        self.assertEqual(self.status(), "unknown")

    def test_unsupported_neighbor_cannot_qualify(self):
        self.form["admission"]["status"] = "unsupported"
        with self.assertRaisesRegex(ValueError, "unsupported form cannot be promoted"):
            self.evaluate()
        self.form["associations"] = []
        self.assertEqual(self.status(), "unqualified")

    def test_recognition_does_not_establish_admission(self):
        for admission in ("recognized", "unknown"):
            self.form["admission"]["status"] = admission
            self.assertEqual(self.status(), "unqualified")

    def test_manual_qualification_status_rejected(self):
        self.form["qualification_status"] = "qualified"
        with self.assertRaisesRegex(ValueError, "qualification status is derived"):
            self.evaluate()

    def test_multiple_mandatory_cases_must_all_pass(self):
        self.cases["test/extra"] = case()
        self.form["associations"].append(association("test/extra", ["parent"]))
        self.assertEqual(self.status(), "qualified")
        self.cases["test/extra"]["configurations"]["test-o2"] = outcome("unavailable")
        self.assertEqual(self.status(), "unavailable")

    def test_cases_can_cover_complementary_configurations(self):
        self.cases["test/reference"] = case()
        self.form["associations"] = [association(configs=["test-baseline", "test-o2"]),
                                     association("test/reference", configs=["test-reference"])]
        self.assertEqual(self.status(), "qualified")
        self.cases["test/reference"]["configurations"]["test-reference"] = outcome("failed")
        self.assertEqual(self.status(), "failed")

    def test_optional_success_does_not_replace_mandatory_case(self):
        self.cases["test/extra"] = case()
        self.form["associations"].append(association("test/extra", required=False))
        self.cases["test/case"]["configurations"]["test-o2"] = outcome("missing")
        self.assertEqual(self.status(), "partial")

    def test_only_optional_cases_never_qualify(self):
        self.form["associations"][0]["required"] = False
        self.assertEqual(self.status(), "unqualified")

    def test_optional_failure_remains_visible(self):
        self.cases["test/extra"] = case()
        self.form["associations"].append(association("test/extra", required=False))
        self.cases["test/extra"]["configurations"]["test-reference"] = outcome("failed")
        self.assertEqual(self.status(), "failed")

    def test_supplemental_disagreement_blocks_but_success_cannot_replace_reference(self):
        self.form["associations"][0]["configurations"].append("test-supplement")
        self.cases["test/case"]["configurations"]["test-supplement"] = outcome("failed")
        self.assertEqual(self.status(), "failed")
        self.cases["test/case"]["configurations"]["test-supplement"] = outcome()
        self.cases["test/case"]["configurations"]["test-reference"] = outcome("missing")
        self.assertEqual(self.status(), "partial")

    def test_optional_extra_configuration_failure_blocks(self):
        self.cases["test/extra"] = case()
        self.cases["test/extra"]["configurations"]["test-supplement"] = outcome("failed")
        self.form["associations"].append(association("test/extra", configs=["test-supplement"], required=False))
        self.assertEqual(self.status(), "failed")

    def test_target_configuration_cannot_count_as_independent_reference(self):
        self.configurations["test-reference"]["role"] = "target"
        with self.assertRaisesRegex(ValueError, "incompatible with configuration role"):
            self.evaluate()

    def test_unknown_or_duplicate_configurations_rejected(self):
        self.form["obligations"][0]["required_configurations"].append("unknown")
        with self.assertRaisesRegex(ValueError, "unknown required configuration"):
            self.evaluate()
        self.form["obligations"][0]["required_configurations"][-1] = "test-o2"
        with self.assertRaisesRegex(ValueError, "duplicate entry"):
            self.evaluate()

    def test_reviewed_baseline_rejects_coverage_loss(self):
        mutations = {
            "removed form": lambda: self.document["forms"].clear(),
            "removed observation": lambda: (self.form["obligations"].pop(), self.form["associations"][0]["obligations"].pop()),
            "removed configuration": lambda: self.form["obligations"][0]["required_configurations"].pop(),
            "downgraded reference": lambda: self.form["associations"][0].update(required=False),
            "changed comparison": lambda: self.form["associations"][0].update(comparison_policy="weaker"),
            "changed restriction": lambda: self.form["identity"].update(restrictions=["broader than reviewed"]),
        }
        for label, mutate in mutations.items():
            with self.subTest(change=label):
                self.document = contract()
                self.form = self.document["forms"][0]
                mutate()
                with self.assertRaisesRegex(ValueError, "reviewed qualification baseline differs"):
                    q.check_baseline(self.document, self.reviewed)

    def test_regenerating_baseline_cannot_hide_removal_from_review_base(self):
        self.form["associations"] = []
        changed = baseline(self.document)
        with self.assertRaisesRegex(ValueError, "explicit old/new contract review record"):
            self.evaluate(changed, self.reviewed)

    def test_intentional_contract_change_is_named_for_review(self):
        self.form["identity"]["restrictions"].append("New synthetic scope limit.")
        changed = baseline(self.document)
        changed["changes"] = [{"id": self.form["id"],
                               "from_sha256": self.reviewed["required_forms"][0]["contract_sha256"],
                               "to_sha256": changed["required_forms"][0]["contract_sha256"],
                               "reason": "Explicit test change requiring maintainer review."}]
        report = self.evaluate(changed, self.reviewed)
        self.assertEqual(report["contract_changes_requiring_review"], changed["changes"])

    def test_removal_requires_exact_old_digest_and_reason(self):
        self.document["forms"] = []
        changed = baseline(self.document)
        changed["changes"] = [{"id": "test.form", "from_sha256": "b" * 64, "to_sha256": None,
                               "reason": "Synthetic retirement."}]
        with self.assertRaisesRegex(ValueError, "explicit old/new"):
            self.evaluate(changed, self.reviewed)
        changed["changes"][0]["from_sha256"] = self.reviewed["required_forms"][0]["contract_sha256"]
        self.assertEqual(len(self.evaluate(changed, self.reviewed)["contract_changes_requiring_review"]), 1)

    def test_json_duplicate_keys_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate.json"
            path.write_text('{"schema_version": 1, "schema_version": 1}')
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                q.read_json(path)

    def test_report_is_deterministic_and_exposes_configuration_gaps(self):
        self.cases["test/case"]["configurations"].pop("test-o2")
        one, two = self.evaluate(), self.evaluate()
        self.assertEqual(json.dumps(one, sort_keys=True), json.dumps(two, sort_keys=True))
        text = q.text_report(one)
        self.assertIn("current: partial", text)
        self.assertIn("test-o2: missing", text)
        self.assertIn("Restrictions:", text)
        self.assertIn("test/case", text)

    def test_explicit_expansion_gate_requires_current_qualified_evidence(self):
        report = self.evaluate()
        self.assertTrue(q.require_qualified(report, ["test.form"]))
        self.cases["test/case"]["configurations"]["test-o2"] = outcome("stale")
        report = self.evaluate()
        self.assertTrue(q.require_qualified(report, []))
        self.assertFalse(q.require_qualified(report, ["test.form", "unknown.form"]))
        self.assertEqual(len(report["validation_failures"]), 2)
        self.assertIn("derived stale", report["validation_failures"][0])
        self.assertIn("unknown", report["validation_failures"][1])


class RepositoryContractTests(unittest.TestCase):
    def test_real_catalog_and_baseline_are_structurally_consistent_without_history(self):
        import qualification_evidence as evidence
        cases, metadata = evidence.load_catalog()
        result = q.evaluate(q.read_json(q.ASSOCIATIONS), cases, evidence.CONFIGURATIONS, q.read_json(q.BASELINE))
        self.assertEqual(metadata["pilot"]["status"], "not-run")
        self.assertEqual(len(result["forms"]), 10)
        self.assertFalse(any(form["status"] == "qualified" for form in result["forms"]))
        self.assertEqual(set(name for name in cases if name.startswith("cpu3a/")),
                         {"cpu3a/" + name for name in evidence.PILOT_OBSERVATIONS})

    def test_review_base_reads_committed_baseline_and_rejects_missing_history(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "tests/differential/qualification-baseline.json"
            path.parent.mkdir(parents=True)
            subprocess.run(["git", "init", "-q", directory], check=True)
            subprocess.run(["git", "-C", directory, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                            "commit", "--allow-empty", "-qm", "before"], check=True)
            before = subprocess.check_output(["git", "-C", directory, "rev-parse", "HEAD"], text=True).strip()
            reviewed = baseline(contract())
            path.write_text(json.dumps(reviewed))
            subprocess.run(["git", "-C", directory, "add", "."], check=True)
            subprocess.run(["git", "-C", directory, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                            "commit", "-qm", "baseline"], check=True)
            path.write_text("{}")
            with mock.patch.object(q, "ROOT", root), mock.patch.object(q, "BASELINE", path):
                self.assertIsNone(q.previous_baseline(before))
                self.assertEqual(q.previous_baseline("HEAD"), reviewed)
                with self.assertRaisesRegex(ValueError, "review base is unavailable"):
                    q.previous_baseline("absent")


if __name__ == "__main__":
    unittest.main()
