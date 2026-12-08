"""Hermetic tamper regressions for retained COMP.2 evidence.

Run: python3 docs/research/pcrecomp/test_probe.py

Every mutation affects a temporary copy. These tests require no upstream
checkout, Python analysis packages, compiler, game inputs or native execution.
They validate evidence relationships, not instruction correctness.
"""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import subprocess
import unittest


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True


def load_probe(path):
    spec = importlib.util.spec_from_file_location("comp2_probe_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PROBE = load_probe(HERE / "probe.py")


class RetainedEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="comp2-evidence-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.evidence = self.root / "evidence"
        shutil.copytree(HERE / "evidence", self.evidence)
        self.receipt_path = self.evidence / "capture.json"
        self.receipt = json.loads(self.receipt_path.read_text())

    def write_receipt(self):
        self.receipt_path.write_text(json.dumps(self.receipt, indent=2) + "\n")

    def stage(self, identity):
        return next(row for row in self.receipt["stages"] if row["id"] == identity)

    def replace_log(self, identity, text):
        """Rehash edited logs so relational validation must catch the conflict."""
        stage = self.stage(identity)
        path = self.evidence / stage["log"]
        path.write_text(text)
        stage["log_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.write_receipt()

    def verify(self, module=PROBE):
        with contextlib.redirect_stdout(io.StringIO()):
            module.verify(self.evidence)

    def test_retained_capture_is_accepted(self):
        self.verify()

    def test_historical_paths_survive_checkout_relocation(self):
        relocated = self.root / "another-checkout" / "research"
        relocated.mkdir(parents=True)
        for name in json.loads((HERE / "contract.json").read_text())["producer_files"]:
            shutil.copy2(HERE / name, relocated / name)
        result = subprocess.run([sys.executable, "-B", str(relocated / "probe.py"),
                                 "verify", str(self.evidence)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_missing_snapshot_inventory_is_rejected(self):
        self.receipt.pop("snapshots")
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_generated_unit_identity_is_rejected(self):
        del self.receipt["snapshots"]["scale_final"]["gen/recomp_0007.c"]
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_changed_command_is_rejected(self):
        self.stage("E1.translate")["command"] = ["/bin/true"]
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_changed_upstream_pin_is_rejected(self):
        self.receipt["repositories"]["pcrecomp"]["revision"] = "0" * 40
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_stage_is_rejected(self):
        self.receipt["stages"] = [row for row in self.receipt["stages"]
                                  if row["id"] != "E1.reference"]
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_log_is_rejected(self):
        (self.evidence / "E1.reference.log").unlink()
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.verify()

    def test_unbound_log_edit_is_rejected(self):
        with (self.evidence / "E1.execute.log").open("a") as stream:
            stream.write("unexpected additional observation\n")
        with self.assertRaises(ValueError):
            self.verify()

    def test_artifact_observation_must_match_snapshot(self):
        artifact = json.loads((self.evidence / "E3.artifact.log").read_text())
        artifact["sha256"] = "0" * 64
        self.replace_log("E3.artifact", json.dumps(artifact) + "\n")
        with self.assertRaises(ValueError):
            self.verify()

    def test_reference_must_name_the_executed_fixture(self):
        reference = json.loads((self.evidence / "E1.reference.log").read_text())
        reference["input_sha256"] = "0" * 64
        self.replace_log("E1.reference", json.dumps(reference) + "\n")
        with self.assertRaises(ValueError):
            self.verify()

    def test_target_observations_must_match_reference(self):
        observation = (self.evidence / "E1.execute.log").read_text()
        self.assertIn("eax=42 ", observation)
        self.replace_log("E1.execute", observation.replace("eax=42 ", "eax=43 "))
        with self.assertRaises(ValueError):
            self.verify()

    def test_original_build_failure_cannot_be_relabeled_success(self):
        self.stage("E1.build-original").update(status="success", exit_code=0)
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_original_differential_failure_cannot_be_relabeled_success(self):
        self.stage("E2.original-differential").update(status="success", exit_code=0)
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_raw_reference_case_is_rejected(self):
        path = self.evidence / "E2.raw-observations.log"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        rows = [row for row in rows if not (row["kind"] == "reference"
                and row["case"] == "comp2.add-carry")]
        self.replace_log("E2.raw-observations", "".join(json.dumps(row) + "\n" for row in rows))
        with self.assertRaises(ValueError):
            self.verify()

    def test_raw_register_conflict_cannot_hide_behind_empty_differences(self):
        path = self.evidence / "E2.raw-observations.log"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        target = next(row for row in rows if row["kind"] == "target"
                      and row["case"] == "comp2.add-carry")
        target["observation"]["regs"]["eax"] = 1
        target["differences"] = []
        self.replace_log("E2.raw-observations", "".join(json.dumps(row) + "\n" for row in rows))
        with self.assertRaises(ValueError):
            self.verify()

    def json_log(self, name):
        return json.loads((self.evidence / self.stage(name)["log"]).read_text())

    def replace_json(self, name, value):
        self.replace_log(name, json.dumps(value, indent=2) + "\n")

    def raw_rows(self):
        return [json.loads(line) for line in (self.evidence / "E2.raw-observations.log").read_text().splitlines()]

    def replace_raw(self, rows):
        self.replace_log("E2.raw-observations", "".join(json.dumps(row) + "\n" for row in rows))

    def test_matching_wrong_sse_results_are_rejected(self):
        rows = self.raw_rows()
        for row in rows:
            if row["case"] == "comp2.sse-store":
                row["observation"]["mem"][str(0x410102)] = 0x60
                row["semantic_failures"] = []
        self.replace_raw(rows)
        with self.assertRaises(ValueError):
            self.verify()

    def test_matching_missing_sse_destination_is_rejected(self):
        rows = self.raw_rows()
        for row in rows:
            if row["case"] == "comp2.sse-store":
                row["observation"]["mem"] = {}
        self.replace_raw(rows)
        with self.assertRaises(ValueError):
            self.verify()

    def test_matching_empty_register_inventories_are_rejected(self):
        rows = self.raw_rows()
        for row in rows:
            if row["case"] == "comp2.add-carry":
                row["observation"]["regs"] = {}
        self.replace_raw(rows)
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_corpus_case_is_rejected_after_rehash(self):
        lines = (self.evidence / "E2.libm-differential.log").read_text().splitlines()
        self.replace_log("E2.libm-differential", "\n".join(lines[1:]) + "\n")
        with self.assertRaises(ValueError):
            self.verify()

    def test_duplicate_corpus_case_is_rejected_after_rehash(self):
        text = (self.evidence / "E2.libm-differential.log").read_text()
        self.replace_log("E2.libm-differential", text.splitlines()[0] + "\n" + text)
        with self.assertRaises(ValueError):
            self.verify()

    def test_contradictory_corpus_total_is_rejected_after_rehash(self):
        text = (self.evidence / "E2.libm-differential.log").read_text()
        self.replace_log("E2.libm-differential", text.replace("419/419", "418/419"))
        with self.assertRaises(ValueError):
            self.verify()

    def test_failure_policy_change_is_rejected_after_rehash(self):
        value = self.json_log("E2.failure-policies")
        value["empty_failed_body_emitted"] = False
        self.replace_json("E2.failure-policies", value)
        with self.assertRaises(ValueError):
            self.verify()

    def test_patch_target_change_is_rejected_after_rehash(self):
        value = self.json_log("E4.patch-targets")
        value["absent_target_silently_unchanged"] = False
        self.replace_json("E4.patch-targets", value)
        with self.assertRaises(ValueError):
            self.verify()

    def test_self_check_summary_change_is_rejected_after_rehash(self):
        text = (self.evidence / "E6.function-self-check.log").read_text()
        self.replace_log("E6.function-self-check", text.replace("differs on 37", "differs on 36"))
        with self.assertRaises(ValueError):
            self.verify()

    def test_comparator_control_change_is_rejected_after_rehash(self):
        value = self.json_log("E6.comparator-controls")
        value["function_gpr_negative_control"] = []
        self.replace_json("E6.comparator-controls", value)
        with self.assertRaises(ValueError):
            self.verify()

    def test_native_artifact_size_change_is_rejected_after_rehash(self):
        value = self.json_log("E3.artifact")
        value["bytes"] += 1
        self.replace_json("E3.artifact", value)
        with self.assertRaises(ValueError):
            self.verify()

    def test_edited_execution_change_is_rejected_after_rehash(self):
        text = (self.evidence / "E5.execute-edit.log").read_text()
        self.replace_log("E5.execute-edit", text.replace("eax=105", "eax=104"))
        with self.assertRaises(ValueError):
            self.verify()

    def test_adapter_mutation_with_updated_digest_is_rejected(self):
        adapter = self.receipt["compiler_adapter"]
        adapter["content"] = adapter["content"].replace("-lm", "-lm -O2")
        adapter["sha256"] = hashlib.sha256(adapter["content"].encode()).hexdigest()
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_compiler_adapter_is_rejected(self):
        del self.receipt["compiler_adapter"]
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_changed_dependency_version_is_rejected_after_rehash(self):
        value = self.json_log("environment")
        value["packages"]["unicorn"] = "2.1.2"
        self.replace_json("environment", value)
        with self.assertRaises(ValueError):
            self.verify()

    def test_changed_dependency_metadata_is_rejected_after_rehash(self):
        value = self.json_log("environment")
        value["distribution_metadata_sha256"]["unicorn"] = "0" * 64
        self.replace_json("environment", value)
        with self.assertRaises(ValueError):
            self.verify()

    def test_changed_compiler_identity_is_rejected_after_rehash(self):
        value = self.json_log("environment")
        value["tools"]["gcc"]["sha256"] = "0" * 64
        self.replace_json("environment", value)
        with self.assertRaises(ValueError):
            self.verify()

    def test_incompatible_host_is_rejected_after_rehash(self):
        self.receipt["host"]["machine"] = "aarch64"
        value = self.json_log("environment")
        value["machine"] = "aarch64"
        self.replace_json("environment", value)
        with self.assertRaises(ValueError):
            self.verify()

    def test_profile_exclusion_cannot_be_promoted(self):
        self.stage("E3.windows").update(status="success", exit_code=0,
                                         command=["/bin/true"])
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_exclusion_requires_its_declared_reason(self):
        self.stage("E3.arm64-macos")["reason"] = "ran elsewhere"
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_required_execution_cannot_be_relabelled_blocked(self):
        stage = self.stage("E4.patch-targets")
        (self.evidence / stage["log"]).unlink()
        stage.clear()
        stage.update(id="E4.patch-targets", status="dependency_blocked",
                     blocked_by=[], reason="required stages did not succeed: ")
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_successful_dependent_stage_requires_prerequisite(self):
        self.stage("E1.translate").update(status="nonzero_exit", exit_code=1)
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_timeout_cannot_have_successful_exit(self):
        self.stage("E2.raw-observations").update(status="timeout", exit_code=0, wall_seconds=120.1)
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_substituted_build_recipe_with_updated_digest_is_rejected(self):
        recipe = self.receipt["build_recipes"]["scale"]
        recipe["content"] = recipe["content"].replace("-O0", "-O2")
        recipe["sha256"] = hashlib.sha256(recipe["content"].encode()).hexdigest()
        for name, snapshot in self.receipt["snapshots"].items():
            if name.startswith("scale"):
                snapshot["Makefile"].update(sha256=recipe["sha256"], bytes=len(recipe["content"].encode()))
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_noop_compile_contradiction_is_rejected_after_rehash(self):
        compile_line = (self.evidence / "E5.build-cold.log").read_text().splitlines()[0]
        self.replace_log("E5.build-noop", compile_line + "\n")
        with self.assertRaises(ValueError):
            self.verify()

    def test_final_execution_identity_must_match_edited_artifact(self):
        self.receipt["execution_artifacts"]["E5.execute-edit"]["native"]["sha256"] = "0" * 64
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_empty_original_build_failure_log_is_rejected_after_rehash(self):
        self.replace_log("E1.build-original", "")
        with self.assertRaises(ValueError):
            self.verify()

    def test_old_contract_is_not_silently_reinterpreted(self):
        self.receipt["schema"] = "forge.comp2.capture.v1"
        self.write_receipt()
        with self.assertRaises(ValueError):
            self.verify()

    def test_current_capture_verifies_from_git_history(self):
        history = self.root / "history"
        archived = history / "docs/research/pcrecomp"
        archived.mkdir(parents=True)
        for name in self.receipt["producers"]:
            shutil.copy2(HERE / name, archived / name)
        shutil.copytree(self.evidence, archived / "evidence")

        def git(*arguments):
            return subprocess.check_output(["git", "-C", str(history), *arguments],
                                           text=True, stderr=subprocess.PIPE).strip()

        git("init", "-q")
        git("add", "docs")
        git("-c", "user.name=COMP2 history control", "-c", "user.email=control@example.invalid",
            "-c", "commit.gpgsign=false", "-c", f"core.hooksPath={os.devnull}",
            "commit", "-qm", "Retain a bounded capture and its producer")
        result = subprocess.run([sys.executable, "-B", str(HERE / "probe.py"), "verify",
                                 "--at-revision", git("rev-parse", "HEAD"),
                                 "--history", str(history)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
