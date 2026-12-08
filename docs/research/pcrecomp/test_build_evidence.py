#!/usr/bin/env python3
"""Mutations of the retained COMP.2a build evidence, with fresh log digests."""

import copy
import hashlib
import json
from pathlib import Path
import unittest

import build_evidence
import probe


HERE = Path(__file__).resolve().parent


class BuildEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = json.loads((HERE / "evidence/capture.json").read_text())
        cls.contract = json.loads((HERE / "contract.json").read_text())
        cls.base_logs = {stage["id"]: (HERE / "evidence" / stage["log"]).read_text()
                         for stage in cls.base["stages"] if "log" in stage}

    def setUp(self):
        self.receipt = copy.deepcopy(self.base)
        self.logs = dict(self.base_logs)

    def verify(self):
        return build_evidence.verify_builds(self.receipt, self.logs, self.contract,
                                           probe.pe_fixture, probe.HARNESS)

    def rewrite_log(self, name, text):
        self.logs[name] = text
        stage = next(stage for stage in self.receipt["stages"] if stage["id"] == name)
        stage["log_sha256"] = hashlib.sha256(text.encode()).hexdigest()

    def reject(self):
        with self.assertRaises(ValueError):
            self.verify()

    def test_retained_capture_and_derived_activity(self):
        summary = self.verify()
        activity = summary["activity"]
        for name in ("E5.build-cold", "E5.build-identical", "E5.build-edit"):
            self.assertEqual(len(activity[name]["compiled_sources"]), 10)
            self.assertEqual(len(activity[name]["produced_objects"]), 10)
            self.assertEqual(activity[name]["link_invocations"], 1)
        self.assertEqual(activity["E5.build-noop"]["compiled_sources"], [])
        self.assertEqual(activity["E1.build-original"]["produced_objects"], [])
        self.assertEqual(summary["snapshot_deltas"]["identical_regeneration"]["content_changed"], [])
        self.assertEqual(summary["snapshot_deltas"]["edited_regeneration"]["content_changed"],
                         ["gen/recomp_0007.c", "input.exe"])

    def test_missing_snapshot(self):
        del self.receipt["snapshots"]["scale_noop"]
        self.reject()

    def test_missing_compilation_unit(self):
        del self.receipt["snapshots"]["scale_cold"]["gen/recomp_0006.c"]
        self.reject()

    def test_unexpected_compilation_unit(self):
        self.receipt["snapshots"]["scale_cold"]["gen/recomp_0008.c"] = copy.deepcopy(
            self.receipt["snapshots"]["scale_cold"]["gen/recomp_0007.c"])
        self.reject()

    def test_unexplained_additional_artifact(self):
        self.receipt["snapshots"]["scale_cold"]["build.stamp"] = copy.deepcopy(
            self.receipt["snapshots"]["scale_cold"]["input.exe"])
        self.reject()

    def test_initial_clean_build_cannot_reuse_object(self):
        self.receipt["snapshots"]["scale_generated"]["harness.o"] = copy.deepcopy(
            self.receipt["snapshots"]["scale_cold"]["harness.o"])
        self.reject()

    def test_identical_regeneration_content_changed(self):
        self.receipt["snapshots"]["scale_identical_before_build"]["gen/recomp_0000.c"]["sha256"] = "1" * 64
        self.reject()

    def test_identical_regeneration_size_changed(self):
        self.receipt["snapshots"]["scale_identical_before_build"]["gen/recomp_funcs.h"]["bytes"] += 1
        self.reject()

    def test_identical_regeneration_timestamp_did_not_advance(self):
        before = self.receipt["snapshots"]["scale_noop"]["gen/recomp_funcs.h"]
        self.receipt["snapshots"]["scale_identical_before_build"]["gen/recomp_funcs.h"]["mtime_ns"] = before["mtime_ns"]
        self.reject()

    def test_identical_regeneration_touched_native_object(self):
        self.receipt["snapshots"]["scale_identical_before_build"]["harness.o"]["mtime_ns"] += 1
        self.reject()

    def test_wrong_changed_body_unit_after_edit(self):
        before = self.receipt["snapshots"]["scale_identical_after_build"]
        after = self.receipt["snapshots"]["scale_edit_before_build"]
        after["gen/recomp_0007.c"]["sha256"] = before["gen/recomp_0007.c"]["sha256"]
        after["gen/recomp_0006.c"]["sha256"] = "2" * 64
        self.reject()

    def test_edit_cannot_change_declaration_header(self):
        self.receipt["snapshots"]["scale_edit_before_build"]["gen/recomp_funcs.h"]["sha256"] = "3" * 64
        self.reject()

    def test_edit_cannot_change_catalogue(self):
        self.receipt["snapshots"]["scale_edit_before_build"]["functions.json"]["sha256"] = "4" * 64
        self.reject()

    def test_edited_fixture_identity(self):
        self.receipt["snapshots"]["scale_final"]["input.exe"]["sha256"] = (
            self.receipt["snapshots"]["scale_cold"]["input.exe"]["sha256"])
        self.reject()

    def test_missing_object_compilation_with_updated_log_digest(self):
        name = "E5.build-identical"
        lines = self.logs[name].splitlines(keepends=True)
        self.rewrite_log(name, "".join(line for line in lines if "-c gen/recomp_0004.c " not in line))
        self.reject()

    def test_duplicate_object_compilation_with_updated_log_digest(self):
        name = "E5.build-cold"
        self.rewrite_log(name, self.logs[name].splitlines(keepends=True)[0] + self.logs[name])
        self.reject()

    def test_unexpected_compilation_command_with_updated_log_digest(self):
        name = "E5.build-edit"
        self.rewrite_log(name, self.logs[name].replace("-c gen/recomp_0000.c ", "-c gen/recomp_0008.c ", 1))
        self.reject()

    def test_contradictory_noop_build_log_with_updated_digest(self):
        self.rewrite_log("E5.build-noop", self.logs["E5.build-cold"].splitlines(keepends=True)[0])
        self.reject()

    def test_unrecognized_command_cannot_hide_in_noop_log(self):
        self.rewrite_log("E5.build-noop", "env " + self.logs["E5.build-cold"].splitlines(keepends=True)[0])
        self.reject()

    def test_noop_snapshot_changed(self):
        self.receipt["snapshots"]["scale_noop"]["harness.o"]["mtime_ns"] += 1
        self.reject()

    def test_missing_link_invocation_with_updated_digest(self):
        name = "E5.build-edit"
        self.rewrite_log(name, "".join(line for line in self.logs[name].splitlines(keepends=True)
                                      if "-o native-probe " not in line))
        self.reject()

    def test_link_changed_object_inventory_with_updated_digest(self):
        name = "E5.build-edit"
        lines = [line.replace(" gen/recomp_0007.o", "") if "-o native-probe " in line else line
                 for line in self.logs[name].splitlines(keepends=True)]
        self.rewrite_log(name, "".join(lines))
        self.reject()

    def test_object_predates_generated_header(self):
        after = self.receipt["snapshots"]["scale_final"]
        after["harness.o"]["mtime_ns"] = after["gen/recomp_funcs.h"]["mtime_ns"] - 1
        self.reject()

    def test_linked_executable_predates_object(self):
        after = self.receipt["snapshots"]["scale_final"]
        after["native-probe"]["mtime_ns"] = min(after[name]["mtime_ns"] for name in after if name.endswith(".o")) - 1
        self.reject()

    def test_compilation_log_requires_new_object_observation(self):
        self.receipt["snapshots"]["scale_final"]["harness.o"] = copy.deepcopy(
            self.receipt["snapshots"]["scale_edit_before_build"]["harness.o"])
        self.reject()

    def test_final_executable_must_change_after_immediate_edit(self):
        before = self.receipt["snapshots"]["scale_edit_before_build"]["native-probe"]
        after = self.receipt["snapshots"]["scale_final"]["native-probe"]
        after.update(sha256=before["sha256"], bytes=before["bytes"])
        self.reject()

    def test_final_artifact_must_match_execution_identity(self):
        self.receipt["execution_artifacts"]["E5.execute-edit"]["native"]["sha256"] = "5" * 64
        self.reject()

    def test_edited_execution_requires_correct_return_with_updated_digest(self):
        self.rewrite_log("E5.execute-edit", self.logs["E5.execute-edit"].replace("eax=105", "eax=104"))
        self.reject()

    def test_edited_execution_requires_stack_observation_with_updated_digest(self):
        self.rewrite_log("E5.execute-edit", "eax=105\n")
        self.reject()

    def test_changed_recipe_and_updated_digest_is_rejected(self):
        recipe = self.receipt["build_recipes"]["scale"]
        recipe["content"] = recipe["content"].replace("-O0", "-O2")
        recipe["sha256"] = hashlib.sha256(recipe["content"].encode()).hexdigest()
        for name, snapshot in self.receipt["snapshots"].items():
            if name.startswith("scale"):
                snapshot["Makefile"].update(sha256=recipe["sha256"], bytes=len(recipe["content"].encode()))
        self.reject()

    def test_missing_recipe(self):
        del self.receipt["build_recipes"]["scale"]
        self.reject()

    def test_substituted_makefile_identity(self):
        self.receipt["snapshots"]["scale_cold"]["Makefile"]["sha256"] = "6" * 64
        self.reject()

    def test_build_flags_changed_in_log_with_updated_digest(self):
        name = "E5.build-cold"
        self.rewrite_log(name, self.logs[name].replace("-O0", "-O2", 1))
        self.reject()

    def test_invalid_artifact_widths_and_types(self):
        for key, value in (("bytes", True), ("bytes", 0), ("mtime_ns", -1), ("sha256", "none")):
            with self.subTest(key=key, value=value):
                self.receipt = copy.deepcopy(self.base)
                self.receipt["snapshots"]["scale_final"]["native-probe"][key] = value
                self.reject()

    def test_historical_paths_need_not_exist(self):
        old_root = self.receipt["paths"]["upstream"]
        historical_root = "/not-mounted/comp2a-historical-upstream"
        self.receipt["paths"]["upstream"] = historical_root
        recipe_text = build_evidence.makefile_text(historical_root + "/pcrecomp", self.contract)
        recipe = {"content": recipe_text, "sha256": hashlib.sha256(recipe_text.encode()).hexdigest()}
        self.receipt["build_recipes"] = {name: dict(recipe) for name in ("minimal", "scale")}
        for snapshot in self.receipt["snapshots"].values():
            snapshot["Makefile"].update(sha256=recipe["sha256"], bytes=len(recipe_text.encode()))
        for stage, log in list(self.logs.items()):
            self.rewrite_log(stage, log.replace(old_root, historical_root))
        self.verify()


if __name__ == "__main__":
    unittest.main()
