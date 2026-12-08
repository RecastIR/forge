"""Negative controls for configured cell accounting, without compiler execution."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

import contracts
from inventory import inspect_inventory


CONTRACT = {
    "inventory_contract": "forge.compilation-inventory.v1",
    "workload_families": ["independent", "wide", "deep", "dense", "large-body", "branches", "data", "recursive"],
    "external_inputs_record": "components/inputs.json",
    "external_inputs_configuration_suffix": "build/tmp/compilation-scalability-components/inputs.json",
}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True) + "\n")


def completion(rows, wall=500):
    return {"cells": len(rows), "statuses": {status: sum(row["status"] == status for row in rows)
                                              for status in {row["status"] for row in rows}},
            "wall_seconds": wall}


def fixture(root, mode="native"):
    configuration = {"families": "wide", "sizes": "16,32", "repetitions": 2, "repeat_max_target": 16,
                     "mode": mode, "inputs": None, "functions": 0, "body": 0, "fanout": 0, "data_bytes": 0,
                     "timeout": 30, "interval": 0.02, "memory_limit_mib": 4096, "total_seconds": 1000,
                     "driver": "/repo/build/driver", "llvm_bin": "/llvm/bin", "runtime": "/repo/runtime.a",
                     "startup": "/repo/startup.a", "out": "/capture"}
    rows = []
    for target in (16, 32):
        name = f"wide-{target}"
        write_json(root / (name + "-input.json"), {
            "schema": "forge.compilation-workload.v1", "pe": {"sha256": "a" * 64},
            "parameters": {"family": "wide", "target": target, "functions": 0,
                           "body": 0, "fanout": 0, "data_bytes": 0}})
        for repetition in range(1, 3 if target == 16 else 2):
            optimizations = ("O0",) if mode == "ir" else (("O0", "O2") if repetition == 1 else ("O2", "O0"))
            for optimization in optimizations:
                rows.append(cell(name, target, optimization, repetition, configuration))
    manifest = {"configuration": configuration, "producer_sha256": {"components.py": "b" * 64}}
    return manifest, rows, completion(rows)


def cell(workload, target, optimization, repetition, configuration):
    name = f"{workload}-{optimization}-r{repetition}"
    out, tools = configuration["out"], configuration["llvm_bin"]
    return {"id": name, "workload": workload, "target": target, "optimization": optimization,
            "repetition": repetition, "mode": configuration["mode"], "status": "passed", "input_sha256": "a" * 64,
            "receipt": {"argv": [configuration["driver"], f"{out}/inputs/{workload}/input.exe",
                                  f"{out}/runs/{name}/work/program", f"{tools}/opt", f"{tools}/llc",
                                  configuration["startup"], configuration["runtime"], optimization, configuration["mode"]],
                        "sample_interval_seconds": configuration["interval"]}}


def external_fixture(root, manifest):
    records, variants = [], []
    manifest["configuration"]["inputs"] = "build/tmp/compilation-scalability-components/inputs.json"
    for optimization in ("O0", "O2"):
        records.append({"id": "musl-strcmp-source-" + optimization,
                        "path": f"/repo/build/tmp/compilation-scalability-components/{optimization}/input.exe",
                        "sha256": "a" * 64, "license": "MIT AND (Apache-2.0 WITH LLVM-exception)",
                        "source_revision": "c" * 40, "source_sha256": "d" * 64,
                        "upstream_source_url": "https://example.invalid/source.c", "source_optimization": optimization,
                        "expected_reachable_functions": 2, "expected_call_edges": 1})
        variants.append({"source_optimization": optimization, "pe": {"sha256": "a" * 64},
                         "expected_reachable_functions": 2, "expected_call_edges": 1})
    report = {"schema": "forge.compilation-components.v1", "status": "cross-built-and-inspected",
              "producer_sha256": "b" * 64, "upstream": {"revision": "c" * 40},
              "source_sha256": "d" * 64, "upstream_source_url": "https://example.invalid/source.c",
              "variants": variants}
    write_json(root / "components/components.json", report)
    report_digest = hashlib.sha256((root / "components/components.json").read_bytes()).hexdigest()
    rows = []
    for record in records:
        record["build_manifest"] = {"path": "/repo/build/tmp/compilation-scalability-components/components.json",
                                    "sha256": report_digest}
        write_json(root / (record["id"] + "-input.json"), {
            "schema": "forge.compilation-workload.v1", "provenance": record, "pe": {"sha256": "a" * 64}})
        for repetition in (1, 2):
            for optimization in (("O0", "O2") if repetition == 1 else ("O2", "O0")):
                rows.append(cell(record["id"], 0, optimization, repetition, manifest["configuration"]))
    write_json(root / "components/inputs.json", records)
    return records, rows


class ExperimentInventoryTests(unittest.TestCase):
    def inspect(self, root, manifest, rows, finished):
        return inspect_inventory(root, manifest, rows, finished, CONTRACT)

    def test_complete_matrix_contains_valid_unsuccessful_compilations(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, rows, finished = fixture(root)
            rows[0]["status"], rows[1]["status"] = "timeout", "unsupported"
            result = self.inspect(root, manifest, rows, completion(rows))
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["inventory_complete"])
        self.assertTrue(result["matrix_complete"])
        self.assertFalse(result["compilation_success"])
        self.assertEqual(result["expected_cells"], 6)
        self.assertEqual(result["outcome_counts"], {"successful_compilation": 4, "timeout": 1, "admission_failure": 1})

    def test_missing_cell_rejected_even_after_completion_totals_are_recomputed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, rows, _ = fixture(root)
            missing = rows.pop(2)["id"]
            result = self.inspect(root, manifest, rows, completion(rows))
        self.assertEqual(result["missing_cells"], [missing])
        self.assertFalse(result["inventory_complete"])
        self.assertTrue(any("missing expected experiment cell" in error for error in result["errors"]))

    def test_duplicate_unexpected_workload_and_repetition_are_rejected(self):
        for mutation in ("duplicate", "workload", "repetition"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                manifest, rows, _ = fixture(root)
                if mutation == "duplicate":
                    rows.append(copy.deepcopy(rows[0]))
                elif mutation == "workload":
                    rows[0]["id"] = "deep-16-O0-r1"
                    rows[0]["workload"] = "deep-16"
                else:
                    rows[0]["id"] = "wide-16-O0-r3"
                    rows[0]["repetition"] = 3
                result = self.inspect(root, manifest, rows, completion(rows))
                self.assertTrue(result["errors"])

    def test_configuration_and_executed_cell_must_agree(self):
        for field, value in (("optimization", "O2"), ("mode", "object"), ("target", 32),
                             ("workload", "wide-32"), ("repetition", 2), ("repetition", True)):
            with self.subTest(field=field, value=value), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                manifest, rows, finished = fixture(root)
                rows[0][field] = value
                result = self.inspect(root, manifest, rows, finished)
                self.assertTrue(any("differs from configured inventory" in error for error in result["errors"]))

    def test_command_and_sampler_configuration_cannot_be_changed_independently(self):
        for mutation in ("command", "interval"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                manifest, rows, finished = fixture(root)
                if mutation == "command":
                    rows[0]["receipt"]["argv"][-2] = "O2"
                else:
                    rows[0]["receipt"]["sample_interval_seconds"] = 0.5
                self.assertTrue(self.inspect(root, manifest, rows, finished)["errors"])

    def test_ir_mode_has_only_o0_and_repetition_threshold_is_recorded(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, rows, finished = fixture(root, mode="ir")
            result = self.inspect(root, manifest, rows, finished)
            self.assertEqual(result["errors"], [])
            self.assertEqual(result["expected_cells"], 3)
            manifest["configuration"]["repeat_max_target"] = 32
            result = self.inspect(root, manifest, rows, finished)
        self.assertEqual(result["missing_cells"], ["wide-32-O0-r2"])

    def test_generator_overrides_and_requested_parameters_are_bound(self):
        for field in ("functions", "body", "fanout", "data_bytes"):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                manifest, rows, finished = fixture(root)
                manifest["configuration"][field] = 8
                result = self.inspect(root, manifest, rows, finished)
                self.assertTrue(any("generator parameters differ" in error for error in result["errors"]))

    def test_configuration_omissions_do_not_use_current_defaults(self):
        for field in ("families", "sizes", "repetitions", "repeat_max_target", "mode", "functions", "inputs"):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                manifest, rows, finished = fixture(root)
                del manifest["configuration"][field]
                result = self.inspect(root, manifest, rows, finished)
                self.assertTrue(any("configuration omits fields" in error for error in result["errors"]))

    def test_unexplained_missing_workload_is_not_hidden_by_adjusted_totals(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, rows, _ = fixture(root)
            rows = rows[:4]
            (root / "wide-32-input.json").unlink()
            result = self.inspect(root, manifest, rows, completion(rows))
        self.assertEqual(result["missing_cells"], ["wide-32-O0-r1", "wide-32-O2-r1"])

    def test_workload_failure_accounts_cells_without_synthetic_receipts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, rows, _ = fixture(root)
            (root / "wide-16-input.json").unlink()
            rows = [{"id": "wide-16", "status": "input-build-failure", "error": "llvm-mc exited 1"}, *rows[4:]]
            result = self.inspect(root, manifest, rows, completion(rows))
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["expected_cells"], 6)
        self.assertEqual(result["accounted_cells"], 6)
        self.assertEqual(result["attempted_cells"], 2)
        self.assertEqual(result["outcome_counts"], {"input_build_failure": 4, "successful_compilation": 2})
        self.assertEqual(result["workload_outcomes"][0]["execution_receipts"], 0)
        self.assertTrue(any("exception text only" in item for item in result["limitations"]))

    def test_workload_failure_cannot_invent_expansion_or_hide_real_executions(self):
        for mutation in ("invent-expansion", "retain-input", "duplicate-cell", "no-diagnostic", "cell-failure"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                manifest, rows, _ = fixture(root)
                failure = {"id": "wide-16", "status": "input-build-failure", "error": "llvm-mc exited 1"}
                if mutation != "retain-input":
                    (root / "wide-16-input.json").unlink()
                if mutation == "invent-expansion":
                    failure["affected_cells"] = [rows[0]["id"]]
                elif mutation == "no-diagnostic":
                    del failure["error"]
                elif mutation == "cell-failure":
                    failure["id"] = rows[0]["id"]
                rows = [failure, *([rows[0]] if mutation == "duplicate-cell" else []), *rows[4:]]
                self.assertTrue(self.inspect(root, manifest, rows, completion(rows))["errors"])

    def test_accounted_budget_skips_are_valid_partial_inventory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, rows, _ = fixture(root)
            (root / "wide-32-input.json").unlink()
            rows = [*rows[:4], {"id": "wide-32", "status": "not-run-total-experiment-budget"}]
            result = self.inspect(root, manifest, rows, completion(rows, wall=1001))
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["inventory_complete"])
        self.assertFalse(result["matrix_complete"])
        self.assertEqual(result["outcome_counts"], {"successful_compilation": 4, "unattempted": 2})

    def test_partial_cannot_claim_completion_or_invent_a_budget_cutoff(self):
        for mutation in ("claims-complete", "early-cutoff", "execution-after-cutoff"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                manifest, rows, _ = fixture(root)
                if mutation == "execution-after-cutoff":
                    rows[0] = {"id": rows[0]["id"], "status": "not-run-total-experiment-budget"}
                else:
                    rows[-1] = {"id": rows[-1]["id"], "status": "not-run-total-experiment-budget"}
                finished = completion(rows, wall=500 if mutation == "early-cutoff" else 1001)
                if mutation == "claims-complete":
                    finished["matrix_complete"] = True
                result = self.inspect(root, manifest, rows, finished)
                self.assertTrue(result["errors"])
                self.assertFalse(result["matrix_complete"])

    def test_missing_completion_keeps_individually_accounted_observations_partial(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, rows, _ = fixture(root)
            result = self.inspect(root, manifest, rows, None)
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["inventory_complete"])
        self.assertFalse(result["matrix_complete"])

    def test_unattempted_classification_cannot_hide_retained_execution_records(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, rows, _ = fixture(root)
            original = rows[-1]
            write_json(root / "runs" / original["id"] / "receipt.json", original)
            rows[-1] = {"id": original["id"], "status": "not-run-total-experiment-budget"}
            result = self.inspect(root, manifest, rows, completion(rows, wall=1001))
        self.assertTrue(any("unaccounted execution records" in error for error in result["errors"]))

    def test_malformed_record_types_reject_without_validity_defaults(self):
        for mutation in ("input", "pe", "null-pe", "status", "completion-count"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                manifest, rows, finished = fixture(root)
                if mutation in {"input", "pe", "null-pe"}:
                    path = root / "wide-16-input.json"
                    item = json.loads(path.read_text())
                    if mutation == "input":
                        item = []
                    else:
                        item["pe"] = None if mutation == "null-pe" else []
                    write_json(path, item)
                elif mutation == "status":
                    rows[0]["status"] = []
                else:
                    finished["cells"] = True
                self.assertTrue(self.inspect(root, manifest, rows, finished)["errors"])

    def test_external_inputs_are_selected_independently_of_successful_rows(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest, rows, _ = fixture(root)
            records, external_rows = external_fixture(root, manifest)
            rows = external_rows + rows
            result = self.inspect(root, manifest, rows, completion(rows))
            self.assertEqual(result["errors"], [])
            self.assertEqual(result["expected_cells"], 14)
            records.pop()
            write_json(root / "components/inputs.json", records)
            rows = [row for row in rows if row["workload"] != "musl-strcmp-source-O2"]
            (root / "musl-strcmp-source-O2-input.json").unlink()
            result = self.inspect(root, manifest, rows, completion(rows))
        self.assertTrue(any("does not match the component producer variants" in error for error in result["errors"]))

    def test_missing_or_misbound_external_inventory_is_rejected(self):
        for mutation in ("missing", "mapping", "producer", "variant", "provenance"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                manifest, rows, _ = fixture(root)
                records, external_rows = external_fixture(root, manifest)
                rows = external_rows + rows
                if mutation == "missing":
                    (root / "components/inputs.json").unlink()
                elif mutation == "mapping":
                    manifest["configuration"]["inputs"] = "/unrelated/inputs.json"
                elif mutation == "producer":
                    manifest["producer_sha256"]["components.py"] = "f" * 64
                elif mutation == "variant":
                    records[0]["source_optimization"] = "O2"
                    write_json(root / "components/inputs.json", records)
                else:
                    path = root / "musl-strcmp-source-O0-input.json"
                    item = json.loads(path.read_text())
                    item["provenance"]["source_revision"] = "f" * 40
                    write_json(path, item)
                self.assertTrue(self.inspect(root, manifest, rows, completion(rows))["errors"])


class HistoricalMatrixInventoryTests(unittest.TestCase):
    """Use real configured identities, without native execution or hash guards."""

    @classmethod
    def setUpClass(cls):
        archive = contracts.ROOT / "docs/research/compilation-scalability/native-a36f45f-observer-qualification.zip"
        with ZipFile(archive) as retained:
            cls.manifest = json.loads(retained.read("manifest.json"))
            # The inventory consumes identity, command and interval fields only;
            # raw compiler/observer validation has its own retained-record tests.
            cls.rows = []
            for row in json.loads(retained.read("results.json")):
                item = {key: row[key] for key in ("id", "workload", "target", "optimization", "mode",
                                                 "repetition", "status", "input_sha256")}
                item["receipt"] = {key: row["receipt"][key] for key in ("argv", "sample_interval_seconds")}
                cls.rows.append(item)
            cls.inputs = {name: retained.read(name) for name in retained.namelist()
                          if name.endswith("-input.json") or name in
                          {"components/inputs.json", "components/components.json"}}

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.manifest = copy.deepcopy(type(self).manifest)
        self.rows = copy.deepcopy(type(self).rows)
        for name, raw in self.inputs.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)

    def inspect(self, *, hosted=True):
        contract = contracts.resolve_contract(
            self.manifest, hosted_workflow=contracts.CALIBRATION_WORKFLOW if hosted else None)
        return inspect_inventory(self.root, self.manifest, self.rows, completion(self.rows), contract)

    def assert_configuration_substitution_rejected(self, field):
        # The records deliberately reconcile with the modified manifest. Only
        # the independently selected hosted configuration establishes the gap.
        self.assertEqual(self.inspect(hosted=False)["errors"], [])
        result = self.inspect()
        self.assertFalse(result["inventory_complete"])
        self.assertIn("historical workflow configuration", "\n".join(result["errors"]))
        self.assertIn(field, "\n".join(result["errors"]))

    def remove_workloads(self, names):
        self.rows = [row for row in self.rows if row["workload"] not in names]
        for name in names:
            (self.root / (name + "-input.json")).unlink()

    def test_historical_inventory_is_derived_from_all_configured_identities(self):
        result = self.inspect()
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["matrix_complete"])
        self.assertEqual((result["expected_workloads"], result["expected_cells"], result["attempted_cells"]),
                         (42, 188, 188))

    def test_removed_family_reconciles_locally_but_contradicts_hosted_configuration(self):
        self.manifest["configuration"]["families"] = self.manifest["configuration"]["families"].replace("wide,", "")
        self.remove_workloads({row["workload"] for row in self.rows if row["workload"].startswith("wide-")})
        self.assert_configuration_substitution_rejected("families")

    def test_reduced_size_series_reconciles_locally_but_contradicts_hosted_configuration(self):
        self.manifest["configuration"]["sizes"] = "1000,3000,10000,100000"
        self.remove_workloads({row["workload"] for row in self.rows if row["target"] == 1000000})
        self.assert_configuration_substitution_rejected("sizes")

    def test_reduced_repetitions_reconcile_locally_but_contradict_hosted_configuration(self):
        self.manifest["configuration"]["repetitions"] = 2
        self.rows = [row for row in self.rows if row["repetition"] <= 2]
        self.assert_configuration_substitution_rejected("repetitions")

    def test_changed_repetition_threshold_reconciles_locally_but_contradicts_hosted_configuration(self):
        self.manifest["configuration"]["repeat_max_target"] = 3000
        self.rows = [row for row in self.rows if row["target"] <= 3000 or row["repetition"] == 1]
        self.assert_configuration_substitution_rejected("repeat_max_target")

    def test_changed_compilation_mode_reconciles_locally_but_contradicts_hosted_configuration(self):
        self.manifest["configuration"]["mode"] = "object"
        for row in self.rows:
            row["mode"] = "object"
            row["receipt"]["argv"][-1] = "object"
        self.assert_configuration_substitution_rejected("mode")

    def test_resource_configuration_is_fixed_by_its_historical_owner(self):
        for field, value in (("timeout", 45), ("memory_limit_mib", 2048),
                             ("total_seconds", 1500), ("interval", 0.05)):
            with self.subTest(field=field):
                original = self.manifest["configuration"][field]
                self.manifest["configuration"][field] = value
                if field == "interval":
                    for row in self.rows:
                        row["receipt"]["sample_interval_seconds"] = value
                self.assert_configuration_substitution_rejected(field)
                self.manifest["configuration"][field] = original

    def test_generator_overrides_cannot_replace_historical_defaults(self):
        for field in ("functions", "body", "fanout", "data_bytes"):
            with self.subTest(field=field):
                self.manifest["configuration"][field] = 2
                result = self.inspect()
                self.assertIn("historical workflow configuration differs from producer_defaults: " + field,
                              "\n".join(result["errors"]))
                self.manifest["configuration"][field] = 0

    def test_omitted_component_selection_reconciles_locally_but_contradicts_hosted_configuration(self):
        self.manifest["configuration"]["inputs"] = None
        self.remove_workloads({"musl-strcmp-source-O0", "musl-strcmp-source-O2"})
        self.assert_configuration_substitution_rejected("inputs")

    def test_removed_external_variant_cannot_rewrite_the_pinned_component_inventory(self):
        inputs_path, report_path = self.root / "components/inputs.json", self.root / "components/components.json"
        inputs, report = json.loads(inputs_path.read_text()), json.loads(report_path.read_text())
        inputs.pop()
        report["variants"].pop()
        write_json(report_path, report)
        inputs[0]["build_manifest"]["sha256"] = hashlib.sha256(report_path.read_bytes()).hexdigest()
        write_json(inputs_path, inputs)
        path = self.root / (inputs[0]["id"] + "-input.json")
        source = json.loads(path.read_text())
        source["provenance"] = inputs[0]
        write_json(path, source)
        self.remove_workloads({"musl-strcmp-source-O2"})
        result = self.inspect()
        self.assertIn("component producer variants", "\n".join(result["errors"]))

    def test_changed_external_source_cannot_rewrite_the_workflow_selection(self):
        inputs_path, report_path = self.root / "components/inputs.json", self.root / "components/components.json"
        inputs, report = json.loads(inputs_path.read_text()), json.loads(report_path.read_text())
        report["upstream"]["revision"] = "f" * 40
        write_json(report_path, report)
        for item in inputs:
            item["source_revision"] = "f" * 40
            item["build_manifest"]["sha256"] = hashlib.sha256(report_path.read_bytes()).hexdigest()
            path = self.root / (item["id"] + "-input.json")
            source = json.loads(path.read_text())
            source["provenance"] = item
            write_json(path, source)
        write_json(inputs_path, inputs)
        self.assert_configuration_substitution_rejected("external component source")

    def test_optimization_cells_cannot_be_removed_after_recounting_completion(self):
        self.rows = [row for row in self.rows if row["optimization"] == "O0"]
        result = self.inspect()
        self.assertFalse(result["matrix_complete"])
        self.assertTrue(result["missing_cells"])
        self.assertTrue(all("-O2-" in name for name in result["missing_cells"]))

    def test_unrelated_local_experiment_at_same_revision_does_not_inherit_hosted_matrix(self):
        self.manifest["run_id"] = None
        self.manifest["run_attempt"] = None
        self.manifest["configuration"]["repetitions"] = 1
        self.rows = [row for row in self.rows if row["repetition"] == 1]
        contract = contracts.resolve_contract(self.manifest)
        self.assertIsNone(contract["hosted_matrix"])
        result = self.inspect(hosted=False)
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["matrix_complete"])
        self.assertEqual(result["expected_cells"], 84)


if __name__ == "__main__":
    unittest.main()
