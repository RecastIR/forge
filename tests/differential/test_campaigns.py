"""CPU.3f controls; synthetic transcript records never supply qualification."""

import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import campaigns as model
import campaign_execution as execution


def reidentify(value):
    value["identity"] = model.digest({key: item for key, item in value.items() if key != "identity"})
    return value


def campaign(name="cpuq_add8", count=32, code=None):
    original = json.loads((model.RESEARCH / "evidence/linux-reference.json").read_bytes())["code"]
    if code is None:
        code = original.get(name, {"hex": "c3", "sha256": hashlib.sha256(bytes.fromhex("c3")).hexdigest()})
    associations = json.loads((model.ROOT / "tests/differential/qualification-associations.json").read_bytes())
    return model.definition(name, code, count, 0xc3f, "smoke", model.source_identity(), associations)


def synthetic_command(text, stdin, *, status="completed", code=0, stderr=""):
    return {"label": "test-only", "argv": ["synthetic-test-record"], "stdin": stdin,
            "stdout": text, "stderr": stderr, "status": status, "exit_code": code, "elapsed_seconds": 0.01}


def synthetic_runner(name):
    def run(label, command, text):
        pairs = [tuple(int(v, 16) for v in line.split()) for line in text.splitlines()]
        stdout = "".join(f"{model.expected(name, *pair):x}\n" for pair in pairs)
        return synthetic_command(stdout, text)
    return run


class Generation(unittest.TestCase):
    def test_same_seed_and_generator_produce_ordered_equal_inputs(self):
        for spec in model.selections():
            first = model.generate(spec.name, 256, 41, mode="randomized")
            self.assertEqual(first, model.generate(spec.name, 256, 41, mode="randomized"))
            self.assertNotEqual(first, model.generate(spec.name, 256, 42, mode="randomized"))
            self.assertEqual([row["index"] for row in first], list(range(256)))

    def test_hash_randomization_does_not_change_generated_inputs(self):
        script = "import campaigns;print(campaigns.digest(campaigns.generate('cpuq_shift32',32,41,mode='randomized')))"
        values = [subprocess.check_output([sys.executable, "-B", "-c", script], cwd=Path(__file__).parent,
                   env={**os.environ, "PYTHONHASHSEED": seed}, text=True).strip() for seed in ("1", "8675309")]
        self.assertEqual(values[0], values[1])

    def test_real_generator_and_reference_source_changes_require_reassessment(self):
        value = campaign()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for relative in model.SOURCES:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(model.ROOT / relative, path)
            self.assertEqual(model.source_identity(root), value["generator"]["source_sha256"])
            for relative in ("tests/differential/campaigns.py", "tests/integration/unicorn_reference.py"):
                path = root / relative
                original = path.read_bytes()
                path.write_bytes(original + b"\n# actual temporary source change\n")
                changed = model.source_identity(root)
                self.assertNotEqual(changed, value["generator"]["source_sha256"])
                with self.assertRaisesRegex(ValueError, "source reassessment"):
                    model.validate_definition(value, current_sources=changed)
                path.write_bytes(original)
                model.validate_definition(value, current_sources=model.source_identity(root))

    def test_boundary_values_are_width_appropriate(self):
        for width in (8, 16, 32, 64):
            values = model.boundaries(width)
            self.assertTrue({0, 1, (1 << width) - 1, 1 << (width - 1), (1 << (width - 1)) - 1} <= set(values))
            self.assertTrue(all(0 <= value < 1 << width for value in values))
            self.assertEqual(len(values), len(set(values)))

    def test_semantic_diversity_counts_flags_carry_alias_and_shift_classes(self):
        for name in ("cpuq_add8", "cpuq_sub8"):
            summary = model.diversity(name, model.generate(name, 256, 41))
            for flag in ("CF", "OF", "ZF", "SF", "AF", "PF"):
                self.assertEqual(summary["semantic_classes"][flag], ["0", "1"])
            self.assertEqual(summary["semantic_classes"]["result_zero"], ["0", "1"])
        shift = model.diversity("cpuq_shift32", model.generate("cpuq_shift32", 256, 41))
        self.assertEqual(shift["semantic_classes"]["count_class"], ["interior", "maximum", "one", "zero"])
        self.assertLess(shift["unique_effective_operands"], shift["unique_initial_states"])
        chain = model.diversity("cpuq_chain32", model.generate("cpuq_chain32", 256, 41))
        self.assertEqual(chain["semantic_classes"]["low_carry"], ["0", "1"])
        alias = model.diversity("cpuq_alias_consume", model.generate("cpuq_alias_consume", 256, 41))
        self.assertEqual(alias["semantic_classes"]["low_word_wrap"], ["0", "1"])

    def test_duplicates_are_not_additional_unique_states(self):
        rows = model.generate("cpuq_add8", 32, 41)
        summary = model.diversity("cpuq_add8", rows + rows)
        self.assertEqual(summary["generated_inputs"], 64)
        self.assertEqual(summary["unique_initial_states"], 32)
        self.assertEqual(summary["unique_effective_operands"], 32)

    def test_missing_reordered_duplicate_and_changed_inputs_reject_even_rehashed(self):
        value = campaign()
        mutations = (lambda rows: rows.pop(), lambda rows: rows.reverse(),
                     lambda rows: rows.append(copy.deepcopy(rows[0])),
                     lambda rows: rows[0].update(a="0x0000000000000007"))
        for mutate in mutations:
            changed = copy.deepcopy(value)
            mutate(changed["inputs"])
            changed["inputs_sha256"] = model.digest(changed["inputs"])
            reidentify(changed)
            with self.assertRaises(ValueError):
                model.validate_definition(changed)

    def test_invalid_preconditions_budgets_policy_and_configuration_reject(self):
        for field, replacement in (("initial_state", {"rflags": "0x0"}),
                                   ("required_configurations", ["unicorn"]),
                                   ("comparison_policy", "ignore-wrong-results"),
                                   ("budgets", {"batch_inputs": 1000000})):
            changed = copy.deepcopy(campaign())
            changed[field] = replacement
            with self.assertRaises(ValueError):
                model.validate_definition(reidentify(changed))
        for count, seed in ((0, 1), (model.MAX_INPUTS + 1, 1), (32, -1), (True, 1)):
            with self.assertRaises(ValueError):
                model.generate("cpuq_add8", count, seed)

    def test_five_families_remain_linked_to_authoritative_existing_cases(self):
        self.assertEqual(len({spec.family for spec in model.selections()}), 5)
        for spec in model.selections():
            value = campaign(spec.name)
            self.assertTrue(value["qualification"]["related_claims"])
            self.assertFalse(value["qualification"]["supplies_qualification_evidence"])
            self.assertIn("reassessment-required", value["qualification"]["applicability"])


class BatchAccounting(unittest.TestCase):
    def test_complete_batches_bind_every_ordered_input(self):
        value = campaign(count=65)
        result = execution.batches(value, ["synthetic-test-only"], synthetic_runner(value["name"]), batch_size=32)
        self.assertEqual([row["count"] for row in result["batches"]], [32, 32, 1])
        summary = execution.validate_outcomes(value, "forge-baseline", result)
        self.assertEqual(summary, dict(submitted=65, attempted_at_least=65, completed=65, comparisons=65,
                                       mismatches=0, missing=0, unresolved_execution=0))

    def test_reordered_missing_and_duplicated_observations_reject(self):
        value = campaign()
        original = execution.batches(value, ["test-only"], synthetic_runner(value["name"]))
        for mutation in (lambda rows: rows.reverse(), lambda rows: rows.pop(),
                         lambda rows: rows.__setitem__(1, copy.deepcopy(rows[0]))):
            record = copy.deepcopy(original)
            mutation(record["outcomes"])
            with self.assertRaises(ValueError):
                execution.validate_outcomes(value, "forge-o2", record)

    def test_real_process_interruption_retains_prefix_exit_and_unattempted_suffix(self):
        value = campaign(count=10)
        with tempfile.TemporaryDirectory() as folder:
            cap = execution.Capture(Path(folder) / "capture")
            # Executed process-lifecycle control, not a semantic reference.
            command = [sys.executable, "-c", "import sys;print('0\\n0',flush=True);sys.exit(7)"]
            record = execution.batches(value, command, cap.run, batch_size=4)
        self.assertEqual(record["status"], "interrupted")
        self.assertEqual(record["batches"][0]["command"]["exit_code"], 7)
        self.assertEqual(record["batches"][0]["first_missing"], 2)
        self.assertEqual([row["status"] for row in record["outcomes"]],
                         ["completed"] * 2 + ["unresolved"] * 2 + ["not-attempted"] * 6)
        summary = execution.validate_outcomes(value, "forge-baseline", record)
        self.assertEqual(summary["completed"], 2)
        self.assertEqual(summary["missing"], 8)

    def test_truncated_extra_invalid_and_stderr_output_cannot_complete(self):
        inputs = campaign(count=2)["inputs"]
        for output, stderr in (("1\n2", ""), ("1\n2\n3\n", ""), ("1\nnot-hex\n", ""), ("1\n2\n", "error")):
            row = synthetic_command(output, execution.input_text(inputs), stderr=stderr)
            parsed = execution.parse_batch(inputs, row, "cpuq_add8")
            self.assertFalse(parsed["complete"])

    def test_mismatch_is_retained_even_when_process_completes(self):
        value = campaign(count=2)
        def wrong(label, command, text):
            return synthetic_command("0\n0\n", text)
        record = execution.batches(value, ["test-only"], wrong)
        summary = execution.validate_outcomes(value, "forge-baseline", record)
        self.assertGreater(summary["mismatches"], 0)
        record["outcomes"][0]["mismatch"] = None
        with self.assertRaisesRegex(ValueError, "mismatch was hidden"):
            execution.validate_outcomes(value, "forge-baseline", record)

    def test_missing_reference_is_missing_and_does_not_fill_target(self):
        value = campaign()
        result = execution.validate_outcomes(value, "unicorn", execution.unavailable("test-only missing engine"))
        self.assertEqual(result["comparisons"], 0)
        self.assertEqual(result["missing"], 32)

    def test_all_unattempted_configuration_cannot_assert_completion(self):
        value = campaign()
        record = {"status": "completed", "batches": [], "outcomes": [
            {"index": row["index"], "input_sha256": model.digest(row), "status": "not-attempted", "reason": "test-only missing run"}
            for row in value["inputs"]]}
        with self.assertRaisesRegex(ValueError, "status contradicts"):
            execution.validate_outcomes(value, "forge-baseline", record)

    def test_failed_baseline_build_does_not_compensate_for_independent_o2(self):
        value = campaign()
        failure = {"reason": "test-only failed compiler", "commands": [synthetic_command("", "", status="failed", code=7)]}
        baseline = execution.setup_failed(value, failure)
        optimized = execution.batches(value, ["synthetic-test-only"], synthetic_runner(value["name"]))
        self.assertEqual(execution.validate_outcomes(value, "forge-baseline", baseline)["missing"], 32)
        self.assertEqual(execution.validate_outcomes(value, "forge-o2", optimized)["completed"], 32)
        baseline["status"] = "completed"
        with self.assertRaisesRegex(ValueError, "status contradicts"):
            execution.validate_outcomes(value, "forge-baseline", baseline)

    def test_changed_artifact_rejects_after_prior_success(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            artifact = root / "observed.txt"
            artifact.write_bytes(b"1\n")
            artifacts = {artifact.name: execution.file_identity(artifact)}
            execution.validate_artifacts(root, artifacts)
            artifact.write_bytes(b"2\n")
            with self.assertRaisesRegex(ValueError, "changed evidence"):
                execution.validate_artifacts(root, artifacts)
            artifact.unlink()
            with self.assertRaisesRegex(ValueError, "missing"):
                execution.validate_artifacts(root, artifacts)


try:
    import unicorn
    HAS_UNICORN = unicorn.__version__ == "2.1.4"
except ImportError:
    HAS_UNICORN = False


@unittest.skipUnless(HAS_UNICORN, "optional execution requires pinned Unicorn 2.1.4")
class ExecutedReference(unittest.TestCase):
    def test_original_seven_specimens_match_independent_boundary_oracles(self):
        for name in model.pilot.FUNCTIONS:
            record = execution.reference(campaign(name))
            self.assertEqual(record["status"], "completed", name)
            self.assertEqual(len(record["outcomes"]), 32)

    def test_randomized_inputs_match_fresh_references(self):
        value = campaign("cpuq_shift32")
        associations = json.loads((model.ROOT / "tests/differential/qualification-associations.json").read_bytes())
        value = model.definition(value["name"], value["specimen"], 32, 71, "randomized", model.source_identity(), associations,
                                 mode="randomized")
        self.assertEqual(execution.reference(value)["status"], "completed")

    def test_changed_reference_identity_cannot_report_completed_execution(self):
        value = campaign("cpuq_add8")
        original = execution.reference(value)
        for key, replacement in (("package", "2.1.3"), ("core", [2, 1, 0]), ("ownership", "reused mutable engine")):
            changed = copy.deepcopy(original)
            changed["identity"][key] = replacement
            with self.assertRaisesRegex(ValueError, "ownership changed"):
                execution.validate_outcomes(value, "unicorn", changed)


@unittest.skipUnless(HAS_UNICORN and os.environ.get("FORGE_CPU3F_LLVM_BIN"),
                     "template execution needs explicitly selected LLVM and pinned Unicorn")
class ExecutedTemplates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        cls.capture = execution.Capture(Path(cls.scratch.name) / "templates")
        cls.bodies = cls.capture.prepare(Path(os.environ["FORGE_CPU3F_LLVM_BIN"]))

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_operand_taking_templates_match_independent_formulas(self):
        for name in ("cpuq_sub8", "cpuq_chain32", "cpuq_alias_consume"):
            record = execution.reference(campaign(name, 256, self.bodies[name]))
            self.assertEqual(record["status"], "completed", name)

    def test_executed_mutation_reproduces_and_reduces_same_category(self):
        value = campaign("cpuq_chain32", 256, self.bodies["cpuq_chain32"])
        control = execution.reduction_control(value)
        self.assertEqual(control["category"], "result/high32-carry-dependency")
        self.assertLess(sum(int(v, 16) for v in control["reduction"]["reduced"]),
                        sum(int(v, 16) for v in control["reduction"]["original"]))
        self.assertEqual(execution.replay_failure(control)["earlier_successful_inputs_replayed"], 0)
        changed = copy.deepcopy(control)
        changed["reduction"]["reduced"] = ["0x0", "0x0"]
        with self.assertRaisesRegex(ValueError, "fails differently"):
            execution.replay_failure(changed)

    def test_reduction_rejects_a_different_mismatch_category(self):
        with self.assertRaisesRegex(ValueError, "not the selected mismatch"):
            model.reduce_chain(0xffffffff, 1, lambda a, b: model.expected("cpuq_chain32", a, b) ^ 1)

    def payload_record(self):
        directory = self.capture.output
        (directory / "qualification.json").write_text('{"scope":"test-only payload binding fixture"}\n')
        return {"output_directory": str(directory), "source_root": str(model.ROOT), "toolchain": self.capture.tools,
                "commands": self.capture.commands,
                "artifacts": {path.name: execution.file_identity(path) for path in directory.iterdir() if path.is_file()},
                "campaigns": [{"definition": campaign(name, code=body),
                               "configurations": {"native-linux-x64": execution.unavailable("test-only")}}
                              for name, body in self.bodies.items()]}

    def test_required_payload_and_rehashed_specimen_substitution_reject(self):
        value = self.payload_record()
        execution.validate_payload_bindings(self.capture.output, value)
        changed = copy.deepcopy(value)
        changed["artifacts"] = {}
        with self.assertRaisesRegex(ValueError, "required recoverable"):
            execution.validate_payload_bindings(self.capture.output, changed)
        changed = copy.deepcopy(value)
        body = changed["campaigns"][0]["definition"]["specimen"]
        raw = bytes.fromhex(body["hex"])
        body["hex"] = (b"\x90" + raw[1:]).hex()
        body["sha256"] = hashlib.sha256(bytes.fromhex(body["hex"])).hexdigest()
        reidentify(changed["campaigns"][0]["definition"])
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            execution.validate_payload_bindings(self.capture.output, changed)

    def test_valid_rehashed_artifact_substitution_breaks_stage_binding(self):
        value = self.payload_record()
        obj = self.capture.output / "campaign.obj"
        original = obj.read_bytes()
        try:
            obj.write_bytes(original + b"actual temporary artifact edit")
            value["artifacts"][obj.name] = execution.file_identity(obj)
            with self.assertRaisesRegex(ValueError, "produced different artifacts"):
                execution.validate_payload_bindings(self.capture.output, value)
        finally:
            obj.write_bytes(original)

    def test_reproduction_rejects_changed_state_index_mutation_and_reduced_result(self):
        control = execution.reduction_control(campaign("cpuq_chain32", 256, self.bodies["cpuq_chain32"]))
        mutations = (lambda r: r["initial_state"].update(rflags="0x3"),
                     lambda r: r.update(original_index=r["original_index"] + 1),
                     lambda r: r["reduction"].update(final_actual="0x7"),
                     lambda r: r["generator"].update(seed="0x42"))
        for mutation in mutations:
            changed = copy.deepcopy(control)
            mutation(changed)
            with self.assertRaises(ValueError):
                execution.replay_failure(changed)


if __name__ == "__main__":
    unittest.main()
