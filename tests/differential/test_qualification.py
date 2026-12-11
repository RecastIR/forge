"""Hermetic accounting controls. All evidence made here is explicitly synthetic.

These records test the validator; they are never loaded by its production CLI
and establish no Forge instruction qualification.
"""

import copy
import json
from pathlib import Path
import shutil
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
    result = {"schema_version": 1, "required_forms": q.contract_projection(document), "changes": []}
    if document["schema_version"] == 2:
        result.update(schema_version=2, observation_contracts=q.observation_projection(document), observation_changes=[])
    return result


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
        self.assertEqual(len(result["forms"]), 32)
        self.assertFalse(any(form["status"] == "qualified" for form in result["forms"]))
        self.assertEqual(set(name for name in cases if name.startswith("cpu3a/")),
                         {"cpu3a/" + name for name in evidence.PILOT_OBSERVATIONS})

    def test_cpu3c_keeps_original_required_backends_and_unresolved_full_state(self):
        document = q.read_json(q.ASSOCIATIONS)
        original = {"forge-baseline", "forge-o2", "unicorn", "native-windows-x64"}
        for form in document["forms"]:
            if form["kind"] != "instruction" or form["admission"]["status"] == "unsupported" or form["id"] in {"x86-64.imul.r32-r32-imm32", *{"x86-64.and.m32-imm32", "x86-64.cmp.m32-r32", "x86-64.cmp.m32-imm32",
                     "x86-64.cmp.m64-imm32", "x86-64.or.r32-m32"}}:
                continue
            for obligation in form["obligations"]:
                if obligation["classification"] == "non-applicable" or obligation["id"].endswith((".source-register", ".initialized-r8", ".preserved-arithmetic-flags")):
                    continue
                self.assertTrue(original <= set(obligation["required_configurations"]), obligation["id"])
            self.assertTrue(any(row["classification"] in {"unresolved", "deferred"} for row in form["obligations"]))
        shr = next(form for form in document["forms"] if form["id"] == "x86-64.shr.r32-cl.leaf")
        for name in ("shr32.af", "shr32.of"):
            self.assertEqual(next(row for row in shr["obligations"] if row["id"] == name)["classification"], "unresolved")

    def test_imul_claim_requires_both_builds_and_native_windows(self):
        document = q.read_json(q.ASSOCIATIONS)
        form = next(row for row in document["forms"] if row["id"] == "x86-64.imul.r32-r32-imm32")
        self.assertEqual(form["kind"], "instruction")
        expected = {f"differential-{build}-{variant}" for build in ("debug", "release")
                    for variant in ("baseline", "o2", "wine", "windows")}
        required = [row for row in form["obligations"] if row["classification"] == "required"]
        self.assertEqual(len(required), 6)
        for obligation in required:
            self.assertEqual(set(obligation["required_configurations"]), expected)
        self.assertEqual(set(form["associations"][0]["configurations"]), expected)
        self.assertEqual(form["associations"][0]["case"], "differential/arithmetic/imul_immediate")

    def test_exact_memory_claims_require_independent_scalar_and_memory_evidence(self):
        selected = {"x86-64.and.m32-imm32", "x86-64.cmp.m32-r32", "x86-64.cmp.m32-imm32",
                     "x86-64.cmp.m64-imm32", "x86-64.or.r32-m32"}
        document = q.read_json(q.ASSOCIATIONS)
        ordinary = {f"differential-{build}-{variant}" for build in ("debug", "release")
                    for variant in ("baseline", "o2", "wine", "windows")}
        managed = {f"managed-{build}-{variant}" for build in ("dev", "sanitize")
                   for variant in ("baseline", "o2")} | {"managed-contract-reference"}
        forms = [row for row in document["forms"] if row["id"] in selected]
        self.assertEqual(len(forms), 5)
        for form in forms:
            with self.subTest(form=form["id"]):
                self.assertEqual(form["kind"], "instruction")
                required = [row for row in form["obligations"] if row["classification"] == "required"]
                self.assertEqual(len(required), 10)
                for obligation in required[:6]:
                    self.assertEqual(set(obligation["required_configurations"]), ordinary)
                for obligation in required[6:]:
                    self.assertEqual(set(obligation["required_configurations"]), managed)
                self.assertEqual(len(form["associations"]), 2)
                self.assertTrue(form["associations"][0]["case"].startswith("differential/arithmetic/memory_"))
                self.assertTrue(form["associations"][1]["case"].startswith("managed/memory-"))

    def test_sequence_claims_keep_every_required_target_and_reference_configuration(self):
        document = q.read_json(q.ASSOCIATIONS)
        sequences = [form for form in document["forms"]
                     if form["id"].startswith("x86-64.sequence.differential-sequence-")]
        self.assertEqual(len(sequences), 6)
        required = {f"differential-{build}-{variant}" for build in ("debug", "release")
                    for variant in ("baseline", "o2", "wine")}
        for form in sequences:
            with self.subTest(form=form["id"]):
                self.assertEqual(form["kind"], "sequence")
                effects = [row for row in form["obligations"] if row["classification"] == "required"]
                self.assertEqual(len(effects), 4)
                self.assertTrue(all(set(row["required_configurations"]) == required for row in effects))
                self.assertTrue(all(row["required"] and set(row["configurations"]) == required
                                    for row in form["associations"]))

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


class ObservationContractTests(unittest.TestCase):
    """Mutate real case-owned files in isolation, with test-only fresh successes."""

    FLAG = "x86-64.observation.differential-flag-add"
    SHIFT = "x86-64.observation.differential-shift-dword"
    ASSEMBLY = "tests/differential/fixtures/arithmetic/integer_cases.S"

    def setUp(self):
        import differential
        import qualification_observations as observations

        self.observations = observations
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.document = q.read_json(q.ASSOCIATIONS)
        shutil.copytree(q.HERE, self.root / "tests/differential", ignore=shutil.ignore_patterns("__pycache__"))
        for contract in self.document["observation_contracts"]:
            for path in contract["sources"]:
                target = self.root / path
                if not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(q.ROOT / path, target)
        # One fixture setup owns one snapshot. Do not reload the entire catalog
        # for every retained historical contract; later mutations refresh again.
        self.refresh_many(self.document["observation_contracts"])
        self.reviewed = baseline(self.document)
        for patch in (mock.patch.object(observations, "ROOT", self.root),
                      mock.patch.object(differential, "SUITE", self.root / "tests/differential")):
            patch.start()
            self.addCleanup(patch.stop)

    def refresh(self, contract):
        self.refresh_many([contract])

    def refresh_many(self, contracts):
        snapshots = self.observations.owner_identities_many(contracts, self.root)
        for contract, current in zip(contracts, snapshots):
            contract["sources"] = current["sources"]
            contract["manifest"] = current["manifest"]
            contract["definition"]["configurations"] = current["definitions"]
            contract["inputs_sha256"] = current["inputs_sha256"]

    def fresh_cases(self):
        import qualification_evidence as evidence

        cases, _ = evidence.load_catalog()
        for name, row in cases.items():
            if not name.startswith("differential/"):
                continue
            for result in row["configurations"].values():
                result.update(status="passed", historical_status="passed",
                              source_applicability={"status": "unchanged"},
                              reason="Synthetic fresh success for observation-contract control only.")
                result["provenance"]["synthetic"] = True
        return cases, evidence.CONFIGURATIONS

    def evaluate(self, reviewed=None, previous=None):
        cases, configurations = self.fresh_cases()
        return q.evaluate(self.document, cases, configurations,
                          reviewed or self.reviewed, previous)

    def form(self, report, name=FLAG):
        return next(row for row in report["forms"] if row["id"] == name)

    def mutate(self, path, before, after):
        target = self.root / path
        text = target.read_text()
        self.assertIn(before, text)
        target.write_text(text.replace(before, after, 1))

    def edit_json(self, path, edit):
        target = self.root / path
        value = json.loads(target.read_bytes())
        edit(value)
        target.write_text(json.dumps(value, indent=2) + "\n")

    def changed(self, report):
        return {item["identity"] for row in report["observation_contracts"] for item in row["changed_identities"]}

    def active_index(self, case="differential/arithmetic/flag_add"):
        """Position of the case's active contract; retained earlier versions precede their successors."""
        active = {row["observation_contract"] for form in self.document["forms"] for row in form["associations"]
                  if "observation_contract" in row}
        (index,) = [index for index, row in enumerate(self.document["observation_contracts"])
                    if row["case"] == case and row["id"] in active]
        return index

    def replace_contract(self):
        old = self.document["observation_contracts"][self.active_index()]
        new = copy.deepcopy(old)
        new["id"] = old["id"] + ".reviewed-replacement"
        self.refresh(new)
        self.document["observation_contracts"].append(new)
        for form in self.document["forms"]:
            for association in form["associations"]:
                if association.get("observation_contract") == old["id"]:
                    association["observation_contract"] = new["id"]
        result = baseline(self.document)
        previous = {row["id"]: row["contract_sha256"] for row in self.reviewed["required_forms"]}
        result["changes"] = [{"id": row["id"], "from_sha256": previous[row["id"]],
                              "to_sha256": row["contract_sha256"], "reason": "Synthetic explicit semantic reassessment."}
                             for row in result["required_forms"] if row["contract_sha256"] != previous[row["id"]]]
        result["observation_changes"] = [{"case": old["case"], "from_id": old["id"],
                                         "from_sha256": q.digest(old), "to_id": new["id"],
                                         "to_sha256": q.digest(new),
                                         "reason": "Synthetic review preserves the observation after this source change."}]
        return result

    def test_unchanged_contract_accepts_applicable_fresh_evidence(self):
        report = self.evaluate()
        self.assertEqual(self.form(report)["status"], "qualified")
        self.assertEqual(self.form(report, self.SHIFT)["status"], "qualified")
        self.assertTrue(all(row["status"] == "unchanged" for row in report["observation_contracts"]))

    def test_removed_flag_and_updated_expectations_cannot_retain_qualification(self):
        self.mutate(self.ASSEMBLY, "    seto %al\n    lahf", "    movb $0, %al\n    lahf")

        def remove_overflow(manifest):
            manifest["expected"]["stdout"] = "".join(str(int(value) & ~1) + "\n"
                                                       for value in manifest["expected"]["stdout"].splitlines())

        self.edit_json("tests/differential/manifests/arithmetic_flag_add.json", remove_overflow)
        report = self.evaluate()
        self.assertEqual(self.form(report)["status"], "stale")
        self.assertIn("manifest", self.changed(report))
        self.assertIn("source:" + self.ASSEMBLY, self.changed(report))
        evidence = self.form(report)["associations"][0]["outcomes"]
        self.assertTrue(all(row["execution_status"] == "passed" for row in evidence.values()))
        self.assertTrue(all(row["historical_status"] == "missing" for row in evidence.values()))
        self.assertFalse(q.require_qualified(report, [self.FLAG]))

    def test_changed_initialization_requires_reassessment(self):
        self.mutate(self.ASSEMBLY, "leaf shift_dword\n    cmpq %rdx, %rcx",
                    "leaf shift_dword\n    cmpq %rcx, %rcx")
        self.assertEqual(self.form(self.evaluate(), self.SHIFT)["status"], "stale")

    def test_shared_projection_helper_change_is_bound(self):
        self.mutate(self.ASSEMBLY, ".macro snapshot\n", ".macro snapshot\n    nop\n")
        report = self.evaluate()
        self.assertEqual(self.form(report)["status"], "stale")
        self.assertIn("source:" + self.ASSEMBLY, self.changed(report))

    def test_sequence_projection_change_is_stale_even_with_fresh_matching_results(self):
        source = "tests/differential/fixtures/arithmetic/sequence_observations.S"
        self.mutate(source, ".macro sequence_six_flags\n    seto %al",
                    ".macro sequence_six_flags\n    movb $0, %al")
        report = self.evaluate()
        sequences = [row for row in report["forms"]
                     if row["id"].startswith("x86-64.sequence.differential-sequence-")]
        self.assertEqual(len(sequences), 6)
        for form in sequences:
            self.assertEqual(form["status"], "stale")
            outcomes = form["associations"][0]["outcomes"].values()
            self.assertTrue(all(row["execution_status"] == "passed" for row in outcomes))
        self.assertIn("source:" + source, self.changed(report))
        self.assertEqual(self.form(report)["status"], "qualified")

    def test_case_manifest_and_input_changes_are_named(self):
        self.edit_json("tests/differential/manifests/arithmetic_flag_add.json",
                       lambda row: row["args"].__setitem__(0, "2"))
        report = self.evaluate()
        self.assertEqual(self.form(report)["status"], "stale")
        self.assertTrue({"manifest", "inputs"} <= self.changed(report))
        self.assertEqual(self.form(report, self.SHIFT)["status"], "qualified")

    def test_configuration_specific_case_definition_change_is_named(self):
        def edit(rows):
            index = next(i for i, row in enumerate(rows) if row["fixture_id"] == "arithmetic/flag_add")
            original = rows.pop(index)
            rows.extend([{**original, "configs": ["debug"]},
                         {**original, "configs": ["release"], "harness": "calculate_pairs"}])

        self.edit_json("tests/differential/cases.json", edit)
        report = self.evaluate()
        self.assertEqual(self.form(report)["status"], "stale")
        self.assertIn("definition:release", self.changed(report))

    def test_substituted_implementation_keeps_id_but_loses_applicability(self):
        self.mutate(self.ASSEMBLY, "leaf flag_add\n    addb %dl, %cl", "leaf flag_add\n    subb %dl, %cl")
        self.assertEqual(self.form(self.evaluate())["status"], "stale")

    def test_changed_comparison_behavior_requires_reassessment(self):
        self.mutate("tests/differential/comparison.py", "    return errors\n", "    return []\n")
        report = self.evaluate()
        self.assertEqual(self.form(report)["status"], "stale")
        self.assertIn("source:tests/differential/comparison.py", self.changed(report))

    def test_transitive_input_helper_change_requires_reassessment(self):
        self.mutate("tests/differential/fixtures/arithmetic/operand.h", "#pragma once", "#pragma once\n// Changed parser.")
        report = self.evaluate()
        self.assertEqual(self.form(report)["status"], "stale")
        self.assertIn("source:tests/differential/fixtures/arithmetic/operand.h", self.changed(report))

    def test_native_observer_change_requires_reassessment(self):
        self.mutate("tests/support/decimal_pairs.cpp", "forge_lifted(left, right)", "forge_lifted(right, left)")
        self.assertEqual(self.form(self.evaluate())["status"], "stale")

    def test_reference_capture_change_cannot_self_approve_with_fresh_execution(self):
        self.mutate("tests/differential/reference/guest.py",
                    '    status, = struct.unpack("<I", Path("exit.bin").read_bytes())',
                    '    status, = struct.unpack("<I", Path("exit.bin").read_bytes())\n    status &= 255')
        report = self.evaluate()
        self.assertEqual(self.form(report)["status"], "stale")
        self.assertIn("source:tests/differential/reference/guest.py", self.changed(report))
        self.assertTrue(all(row["execution_status"] == "passed"
                            for row in self.form(report)["associations"][0]["outcomes"].values()))

    def test_reviewed_scope_includes_reference_capture_and_native_build_dependencies(self):
        required = {"CMakeLists.txt", "cmake/dependencies.cmake", "cmake/llvm.cmake",
                    "tests/differential/reference/docker_wine.py", "tests/differential/reference/guest.py",
                    "tests/differential/reference/capture.c", "tests/differential/fixture_images.py",
                    "tests/differential/toolchain/Dockerfile", "tests/differential/reference/protocol.py",
                    "tests/differential/fixtures/arithmetic/operand.h", "tests/differential/fixtures/streams.h"}
        for record in self.document["observation_contracts"]:
            if record["case"].startswith("managed/"):
                managed = {"CMakeLists.txt", "tests/CMakeLists.txt", "cmake/llvm.cmake",
                           "tests/integration/memory_events.py", "tests/integration/memory_event_reference.py",
                           "tests/integration/test_process.py", "tests/support/process.cpp",
                           "tests/fixtures/generate.py", ".github/actions/native-test/action.yml"}
                self.assertTrue(managed <= record["sources"].keys())
            else:
                self.assertTrue(required <= record["sources"].keys())

    def test_associated_configuration_needs_a_reviewed_case_definition_identity(self):
        self.document["observation_contracts"][self.active_index()]["definition"]["configurations"].pop("release")
        with self.assertRaisesRegex(ValueError, "does not bind all associated build configurations"):
            self.evaluate(baseline(self.document))

    def test_missing_shared_helper_is_reassessment_not_semantic_mismatch(self):
        (self.root / "tests/differential/fixtures/arithmetic/operand.h").unlink()
        report = self.evaluate()
        self.assertEqual(self.form(report)["status"], "stale")
        self.assertIn("not an instruction correctness finding", q.text_report(report))

    def test_refreshing_current_digests_without_review_cannot_hide_change(self):
        self.mutate(self.ASSEMBLY, ".macro snapshot", "# Refactored helper\n.macro snapshot")
        self.refresh_many(self.document["observation_contracts"])
        with self.assertRaisesRegex(ValueError, "reviewed observation baseline differs"):
            self.evaluate()
        with self.assertRaisesRegex(ValueError, "previous reviewed observation contract must be retained unchanged"):
            self.evaluate(baseline(self.document), self.reviewed)

    def test_replacement_needs_observation_transition_even_with_form_transitions(self):
        self.mutate(self.ASSEMBLY, ".macro snapshot", "# Reviewed helper refactor\n.macro snapshot")
        changed = self.replace_contract()
        changed["observation_changes"] = []
        with self.assertRaisesRegex(ValueError, "observation contract changed without one explicit old/new"):
            self.evaluate(changed, self.reviewed)

    def test_reviewed_replacement_accepts_fresh_execution_and_retains_old_contract(self):
        self.mutate(self.ASSEMBLY, ".macro snapshot", "# Reviewed helper refactor\n.macro snapshot")
        index = self.active_index()
        original = copy.deepcopy(self.document["observation_contracts"][index])
        changed = self.replace_contract()
        report = self.evaluate(changed, self.reviewed)
        self.assertEqual(self.form(report)["status"], "qualified")
        self.assertEqual(self.document["observation_contracts"][index], original)
        self.assertIn(changed["observation_changes"][0], report["contract_changes_requiring_review"])
        self.assertEqual(self.form(report, self.SHIFT)["status"], "stale")

    def test_replacement_transition_requires_exact_old_new_identities(self):
        self.mutate(self.ASSEMBLY, ".macro snapshot", "# Changed helper\n.macro snapshot")
        changed = self.replace_contract()
        for key in ("from_sha256", "to_sha256"):
            bad = copy.deepcopy(changed)
            bad["observation_changes"][0][key] = "f" * 64
            with self.subTest(identity=key), self.assertRaisesRegex(ValueError, "explicit old/new"):
                self.evaluate(bad, self.reviewed)

    def test_replacement_does_not_allow_deleting_previous_contract(self):
        index = self.active_index()
        changed = self.replace_contract()
        self.document["observation_contracts"].pop(index)
        changed["observation_contracts"] = q.observation_projection(self.document)
        with self.assertRaisesRegex(ValueError, "previous reviewed observation contract must be retained unchanged"):
            self.evaluate(changed, self.reviewed)

    def test_multiple_forms_reuse_one_reviewed_case_contract(self):
        references = [row["observation_contract"] for form in self.document["forms"] for row in form["associations"]
                      if row["case"] == "differential/arithmetic/flag_add"]
        self.assertEqual(len(references), 2)
        self.assertEqual(len(set(references)), 1)
        report = self.evaluate()
        self.assertEqual(sum(row["case"] == "differential/arithmetic/flag_add"
                             for row in report["observation_contracts"]), 1)

    def test_unrelated_case_definition_change_needs_no_duplicate_definition(self):
        def edit(rows):
            row = next(row for row in rows if row["fixture_id"] == "arithmetic/flag_sub")
            row["export"] = "flag_adc"

        self.edit_json("tests/differential/cases.json", edit)
        report = self.evaluate()
        self.assertEqual(self.form(report)["status"], "qualified")
        self.assertEqual(self.form(report, self.SHIFT)["status"], "qualified")
        for record in self.document["observation_contracts"]:
            self.assertNotIn("expected", record)
            self.assertNotIn("args", record)
            self.assertNotIn("result", record)

    def test_fresh_execution_mismatch_remains_failed_when_contract_is_outdated(self):
        self.mutate(self.ASSEMBLY, ".macro snapshot", "# Changed helper\n.macro snapshot")
        cases, configurations = self.fresh_cases()
        cases["differential/arithmetic/flag_add"]["configurations"]["differential-debug-o2"] = outcome("failed")
        report = q.evaluate(self.document, cases, configurations, self.reviewed)
        self.assertEqual(self.form(report)["status"], "failed")

    def test_new_architectural_observer_change_invalidates_every_dependent_claim(self):
        self.mutate("tests/differential/fixtures/arithmetic/architectural_observations.S",
                    "    movabsq $\\witness, %r8", "    movq $0, %r8")
        report = self.evaluate()
        fresh = [row for row in report["forms"] if row["id"].startswith("x86-64.observation.differential-observe-")]
        self.assertEqual(len(fresh), 5)
        self.assertTrue(all(row["status"] == "stale" for row in fresh))
        self.assertEqual(self.form(report)["status"], "qualified")
        self.assertEqual(self.form(report, self.SHIFT)["status"], "qualified")

    def test_new_claims_require_reference_baseline_and_o2_separately(self):
        cases, configurations = self.fresh_cases()
        selected = [name for name in cases if name.startswith("differential/arithmetic/observe_")]
        self.assertEqual(len(selected), 5)
        for name in selected:
            claim = "x86-64.observation.differential-" + name.rsplit("/", 1)[-1].replace("_", "-")
            for config in list(cases[name]["configurations"]):
                with self.subTest(case=name, configuration=config):
                    saved = cases[name]["configurations"].pop(config)
                    report = q.evaluate(self.document, cases, configurations, self.reviewed)
                    self.assertNotEqual(self.form(report, claim)["status"], "qualified")
                    self.assertFalse(q.require_qualified(report, [claim]))
                    cases[name]["configurations"][config] = saved

    def test_new_claim_target_failure_is_not_repaired_by_a_passing_reference(self):
        cases, configurations = self.fresh_cases()
        cases["differential/arithmetic/observe_mov_ah"]["configurations"]["differential-debug-baseline"] = outcome("failed")
        report = q.evaluate(self.document, cases, configurations, self.reviewed)
        form = self.form(report, "x86-64.observation.differential-observe-mov-ah")
        self.assertEqual(form["status"], "failed")
        self.assertEqual(form["associations"][0]["outcomes"]["differential-debug-wine"]["status"], "passed")

    def test_broad_owner_failure_does_not_fabricate_variant_failure(self):
        cases, configurations = self.fresh_cases()
        ordinary = cases["differential/arithmetic/flag_add"]
        for config in ordinary["configurations"]:
            ordinary["configurations"][config] = outcome("unavailable")
        ordinary["owner_outcomes"] = [{"status": "failed", "scope": "fixture-build",
                                        "configurations": ["differential-debug-baseline", "differential-debug-o2"],
                                        "reason": "Synthetic validated failure without variant attribution."}]
        report = q.evaluate(self.document, cases, configurations, self.reviewed)
        form = self.form(report)
        self.assertEqual(form["status"], "failed")
        self.assertTrue(all(row["status"] == "unavailable" for row in form["associations"][0]["outcomes"].values()))
        self.assertEqual(form["associations"][0]["owner_outcomes"], ordinary["owner_outcomes"])

    def test_initial_binding_migration_requires_explicit_review_record(self):
        previous_document = copy.deepcopy(self.document)
        previous_document.pop("observation_contracts")
        previous_document["schema_version"] = 1
        for form in previous_document["forms"]:
            for row in form["associations"]:
                row.pop("observation_contract", None)
        previous = baseline(previous_document)
        current = baseline(self.document)
        with self.assertRaisesRegex(ValueError, "observation contract changed without one explicit old/new"):
            q.check_baseline(self.document, current, previous)
        # A main revision predating CPU.3b's baseline is the existing initial
        # adoption boundary; it must not impersonate a prior reviewed contract.
        self.assertEqual(q.check_baseline(self.document, current, None), [])


if __name__ == "__main__":
    unittest.main()
