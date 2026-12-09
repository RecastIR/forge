"""Mutation controls over an actual CPU.3f capture, invoked explicitly locally.

These modified records are test-only. They are never written into the retained
original capture or the qualification registry.
"""

import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import campaign
import campaign_evidence as evidence


CAPTURE = None
if "--capture" in sys.argv:
    at = sys.argv.index("--capture")
    CAPTURE = Path(sys.argv[at + 1]).resolve()
    del sys.argv[at:at + 2]


@unittest.skipUnless(CAPTURE is not None, "requires an actual --capture directory; test-only mutations are not semantic evidence")
class RetainedCampaign(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "capture"
        shutil.copytree(CAPTURE, self.root)
        self.report = json.loads((self.root / "report.json").read_bytes())

    def validate(self):
        (self.root / "report.json").write_bytes(campaign.canonical(self.report) + b"\n")
        # Each test mutates captured data, not historical committed source. The
        # separate public reader checks source applicability on the final run.
        return evidence.validate(self.root, check_sources=False)

    def test_original_capture_replays_with_native_requirements_incomplete(self):
        result = self.validate()
        self.assertTrue(result["supplemental_complete"])
        self.assertEqual(result["native_qualification"], "incomplete")

    def test_missing_each_required_or_supplemental_configuration_rejects(self):
        for name in ("unicorn", "forge-macos-baseline", "forge-macos-o2", "forge-linux-baseline", "forge-linux-o2"):
            with self.subTest(configuration=name):
                original = copy.deepcopy(self.report)
                self.report["cases"][0]["executions"].pop(name)
                with self.assertRaisesRegex(ValueError, "missing reference or target"):
                    self.validate()
                self.report = original

    def test_missing_observation_rejects(self):
        self.report["cases"][0]["executions"]["unicorn"]["rows"].pop()
        with self.assertRaisesRegex(ValueError, "incomplete observation matrix"):
            self.validate()

    def test_reordered_observation_rejects(self):
        self.report["cases"][0]["executions"]["forge-linux-baseline"]["rows"].reverse()
        with self.assertRaisesRegex(ValueError, "reordered|substituted"):
            self.validate()

    def test_wrong_batch_input_rejects_even_with_matching_counts(self):
        self.report["cases"][0]["executions"]["forge-linux-o2"]["batches"][0]["stdin"] = "0 0\n"
        with self.assertRaisesRegex(ValueError, "batch input stream"):
            self.validate()

    def test_passing_summary_cannot_hide_real_scalar_disagreement(self):
        self.report["cases"][0]["executions"]["unicorn"]["rows"][0]["actual"] ^= 1
        with self.assertRaisesRegex(ValueError, "summary"):
            self.validate()

    def test_unavailable_reference_cannot_become_an_agreement(self):
        actual = self.report["cases"][0]["executions"]["unicorn"]["rows"][0]
        actual.clear()
        actual.update(index=0, input=self.report["definitions"][0]["inputs"][0], status="unavailable")
        with self.assertRaisesRegex(ValueError, "summary"):
            self.validate()

    def test_changed_artifact_rejects(self):
        selected = self.report["cases"][0]["variants"]["O2"]["ir"]
        path = self.root / selected["path"]
        path.write_bytes(path.read_bytes() + b"\n; changed evidence\n")
        with self.assertRaisesRegex(ValueError, "changed evidence artifact"):
            self.validate()

    def test_rehashed_genuine_baseline_for_o2_substitution_rejects_at_stage_binding(self):
        case = self.report["cases"][0]
        old = copy.deepcopy(case["variants"]["O2"]["ir"])
        baseline = case["variants"]["baseline"]["ir"]
        path = self.root / old["path"]
        path.write_bytes((self.root / baseline["path"]).read_bytes())
        new = {"path": old["path"], "sha256": campaign.file_digest(path), "bytes": path.stat().st_size}
        case["variants"]["O2"]["ir"] = new
        self.report["artifacts"][old["path"]] = new
        with self.assertRaisesRegex(ValueError, "stage/artifact content binding"):
            self.validate()

    def test_rehashed_genuine_reference_bridge_substitution_rejects(self):
        first = self.report["cases"][0]["executions"]["native-linux-x64"]["bridge"]
        other = self.report["cases"][1]["executions"]["native-linux-x64"]["bridge"]
        path = self.root / first["path"]
        path.write_bytes((self.root / other["path"]).read_bytes())
        first.update(sha256=campaign.file_digest(path), bytes=path.stat().st_size)
        self.report["artifacts"][first["path"]] = dict(first)
        with self.assertRaisesRegex(ValueError, "stage/artifact content binding"):
            self.validate()

    def sequence_case(self, template):
        return next(row for row in self.report["cases"] if row["template"] == template
                    and row["name"].startswith("cpuq_sequence"))

    def stage(self, label):
        return (next(row for row in self.report["commands"] if row["label"] == label),
                next(row for row in self.report["stage_receipts"] if row["stage"] == label))

    def replace_artifact(self, destination, source):
        """Recompute every affected artifact, stage and batch content identity."""
        path = self.root / destination
        path.write_bytes((self.root / source).read_bytes())
        digest, size = campaign.file_digest(path), path.stat().st_size

        def update(value):
            if isinstance(value, dict):
                if Path(value.get("path", "")).name == destination and "sha256" in value:
                    value["sha256"] = digest
                    value["bytes" if "bytes" in value else "size"] = size
                executable = value.get("executable")
                if isinstance(executable, str) and Path(executable).name == destination:
                    for key in ("executable_before", "executable_after"):
                        value[key] = {"sha256": digest, "size": size}
                for child in value.values():
                    update(child)
            elif isinstance(value, list):
                for child in value:
                    update(child)

        update(self.report)

    def substitute_template_object(self, source_template, destination_template):
        source = self.sequence_case(source_template)["executions"]["native-linux-x64"]
        case = self.sequence_case(destination_template)
        destination = case["executions"]["native-linux-x64"]
        original_rows = copy.deepcopy(destination["rows"])
        self.assertEqual(source["rows"], original_rows)
        command, receipt = self.stage("link-reference/" + case["name"])
        _, source_link = self.stage("link-reference/" + self.sequence_case(source_template)["name"])
        destination["object"] = copy.deepcopy(source["object"])
        command["argv"][2] = receipt["argv"][2] = source_link["inputs"]["object"]["path"]
        for key in ("inputs", "inputs_after"):
            receipt[key]["object"] = copy.deepcopy(source_link[key]["object"])
        self.replace_artifact(destination["executable"]["path"], source["executable"]["path"])
        self.assertEqual(destination["rows"], original_rows)
        self.assertEqual(destination["summary"]["status"], "complete")
        # Both objects, executables and scalar outputs are genuine. All changed
        # digests and both command views agree. Only the template relationship
        # is contradictory, so hashes or scalar disagreement cannot reject it.
        evidence.stage_bindings(self.report)
        with self.assertRaisesRegex(ValueError, "linked object is not the inspected template object"):
            self.validate()

    def test_template_zero_object_cannot_supply_template_one_reference(self):
        self.substitute_template_object(0, 1)

    def test_template_one_object_cannot_supply_template_two_reference(self):
        self.substitute_template_object(1, 2)

    def test_complete_equivalent_native_chain_cannot_change_declared_template(self):
        source = self.sequence_case(0)["executions"]["native-linux-x64"]
        destination = self.sequence_case(1)["executions"]["native-linux-x64"]
        self.assertEqual(source["rows"], destination["rows"])
        for suffix in (".s", ".o", ".bin"):
            self.replace_artifact("reference-template-1" + suffix, "reference-template-0" + suffix)
        command, receipt = self.stage("reference-symbols/1")
        _, original_symbols = self.stage("reference-symbols/0")
        command["stdout"] = receipt["stdout"] = original_symbols["stdout"]
        self.replace_artifact(destination["executable"]["path"], source["executable"]["path"])
        evidence.stage_bindings(self.report)
        self.assertEqual(destination["summary"]["status"], "complete")
        with self.assertRaisesRegex(ValueError, "assembly source differs from its declared template"):
            self.validate()

    def test_rehashed_other_template_text_rejects(self):
        self.replace_artifact("reference-template-1.bin", "reference-template-2.bin")
        evidence.stage_bindings(self.report)
        with self.assertRaisesRegex(ValueError, "Linux text artifact differs"):
            self.validate()

    def test_symbol_inspection_cannot_borrow_another_template_object(self):
        command, receipt = self.stage("reference-symbols/1")
        _, other = self.stage("reference-symbols/2")
        command["argv"][-1] = receipt["argv"][-1] = other["inputs"]["input"]["path"]
        for key in ("inputs", "inputs_after"):
            receipt[key]["input"] = copy.deepcopy(other[key]["input"])
        command["stdout"] = receipt["stdout"] = other["stdout"]
        evidence.stage_bindings(self.report)
        with self.assertRaisesRegex(ValueError, "symbol inspection must consume the assembled template object"):
            self.validate()

    def test_selected_symbol_offset_and_extent_reject_after_consistent_receipt_edit(self):
        command, receipt = self.stage("reference-symbols/1")
        original = command["stdout"]
        for field in (2, 3):
            with self.subTest(field=field):
                lines = []
                for line in original.splitlines():
                    fields = line.split()
                    if fields[0] == "cpuq_sequence":
                        fields[field] = f"{int(fields[field], 16) + 1:x}"
                        line = " ".join(fields)
                    lines.append(line)
                command["stdout"] = receipt["stdout"] = "\n".join(lines) + "\n"
                evidence.stage_bindings(self.report)
                with self.assertRaisesRegex(ValueError, "Linux symbol/byte extent differs"):
                    self.validate()
        command["stdout"] = receipt["stdout"] = original

    def test_rehashed_other_template_assembly_source_rejects(self):
        self.replace_artifact("reference-template-1.s", "reference-template-0.s")
        evidence.stage_bindings(self.report)
        with self.assertRaisesRegex(ValueError, "assembly source differs from its declared template"):
            self.validate()

    def test_rehashed_other_valid_bridge_rejects_after_stage_updates(self):
        destination = self.sequence_case(1)["executions"]["native-linux-x64"]["bridge"]
        source = self.report["cases"][0]["executions"]["native-linux-x64"]["bridge"]
        self.replace_artifact(destination["path"], source["path"])
        evidence.stage_bindings(self.report)
        with self.assertRaisesRegex(ValueError, "reference bridge differs"):
            self.validate()

    def test_matching_other_template_executable_cannot_replace_link_output(self):
        destination = self.sequence_case(1)["executions"]["native-linux-x64"]
        source = self.sequence_case(2)["executions"]["native-linux-x64"]
        self.assertEqual(destination["rows"], source["rows"])
        destination["executable"] = copy.deepcopy(source["executable"])
        for batch, other in zip(destination["batches"], source["batches"]):
            for key in ("executable", "executable_before", "executable_after"):
                batch[key] = copy.deepcopy(other[key])
        evidence.stage_bindings(self.report)
        with self.assertRaisesRegex(ValueError, "stage output binding"):
            self.validate()

    def test_native_reference_command_configuration_is_checked(self):
        controls = (("assemble-reference/1", 1, "--32", "assembly/template"),
                    ("extract-reference/1", 1, "--only-section=.data", "extraction must consume"),
                    ("reference-symbols/1", 1, "--format=bsd", "symbol inspection must consume"),
                    ("compile-reference-harness", 2, "-O0", "harness compilation"))
        for label, at, replacement, message in controls:
            with self.subTest(stage=label):
                command, receipt = self.stage(label)
                original = command["argv"][at]
                command["argv"][at] = receipt["argv"][at] = replacement
                evidence.stage_bindings(self.report)
                with self.assertRaisesRegex(ValueError, message):
                    self.validate()
                command["argv"][at] = receipt["argv"][at] = original

    def test_native_reference_batch_requires_original_linked_path(self):
        reference = self.sequence_case(1)["executions"]["native-linux-x64"]
        reference["batches"][0]["executable"] = "/another/capture/" + reference["executable"]["path"]
        with self.assertRaisesRegex(ValueError, "batch did not invoke the linked executable identity"):
            self.validate()

    def test_independently_reassembled_identical_objects_are_accepted(self):
        # Same compiler/source inputs can legitimately yield identical bytes.
        # Re-run the actual bounded assembler for each template, then replay
        # the entire unchanged provenance. No inequality rule is introduced.
        for template in (0, 1, 2):
            command, _ = self.stage(f"assemble-reference/{template}")
            output = Path(self.temporary.name) / f"independent-{template}.o"
            result = subprocess.run([command["argv"][0], "--64", self.root / f"reference-template-{template}.s",
                                     "-o", output], capture_output=True, timeout=10, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(output.read_bytes(), (self.root / f"reference-template-{template}.o").read_bytes())
        self.assertTrue(self.validate()["supplemental_complete"])

    def test_independently_produced_equivalent_reference_has_complete_relationships(self):
        sys.path.insert(0, str(campaign.ROOT / "docs/research/cpu3f-scalability"))
        from capture_campaign import CampaignCommands
        output = Path(self.temporary.name) / "independent-reference"
        output.mkdir()
        report = {key: copy.deepcopy(self.report[key]) for key in ("source_revision", "sources", "tools")}
        report.update(source_directory=str(campaign.ROOT), commands=[], stage_receipts=[], artifacts={}, images={"1": self.report["images"]["1"]})
        recorder = CampaignCommands(report, output)

        def retain(path):
            record = {"path": path.name, "sha256": campaign.file_digest(path), "bytes": path.stat().st_size}
            report["artifacts"][path.name] = record
            return record

        def run(label, arguments):
            tool = CampaignCommands.command_tool(label)
            recorder.run(report["stage_receipts"], label, [report["tools"][tool]["path"], *map(str, arguments)], timeout=10)
            stage = report["stage_receipts"][-1]
            report["commands"].append({"label": label, "argv": stage["argv"], "exit_code": stage["returncode"],
                                       "stdout": stage["stdout"], "stderr": stage["stderr"]})
            for identity in stage["outputs"].values():
                retain(Path(identity["path"]))

        image = report["images"]["1"]["image"]["path"]
        shutil.copyfile(self.root / image, output / image)
        retain(output / image)
        source, obj, raw, harness = [output / name for name in
                                   ("reference-template-1.s", "reference-template-1.o", "reference-template-1.bin", "reference-harness.o")]
        source.write_text(campaign.sequence_source(1))
        retain(source)
        run("compile-reference-harness", ["-std=c++20", "-O2", "-c", campaign.ROOT / "tests/support/native_harness.cpp", "-o", harness])
        run("assemble-reference/1", ["--64", source, "-o", obj])
        run("extract-reference/1", ["--only-section=.text", "-O", "binary", obj, raw])
        run("reference-symbols/1", ["--format=posix", "--print-size", obj])
        case = copy.deepcopy(self.sequence_case(1))
        definition = next(row for row in self.report["definitions"] if row["identity"] == case["campaign_identity"])
        bridge, executable = output / (case["name"] + "-bridge.s"), output / (case["name"] + "-reference")
        bridge.write_text(campaign.pilot.independent_linux_bridge(definition["name"]))
        retain(bridge)
        run("link-reference/" + case["name"], [harness, obj, bridge, "-o", executable])
        result = evidence.execution.observe_batches(definition, executable)
        result.update(object=retain(obj), executable=retain(executable), bridge=retain(bridge))
        self.assertEqual(result["object"]["sha256"], case["executions"]["native-linux-x64"]["object"]["sha256"])
        self.assertEqual(result["executable"]["sha256"], case["executions"]["native-linux-x64"]["executable"]["sha256"])
        self.assertEqual(result["summary"]["status"], "complete")
        case["executions"]["native-linux-x64"] = result
        evidence.stage_bindings(report)
        evidence.execution.validate_batch_evidence(definition, result)
        evidence.native_reference_binding(report, output, case, definition, bytes.fromhex(case["specimen_hex"]), {})

    def test_optimizer_pipeline_change_rejects(self):
        tag = self.report["cases"][0]["name"]
        for group, key in (("commands", "label"), ("stage_receipts", "stage")):
            row = next(row for row in self.report[group] if row[key] == "optimize/" + tag)
            row["argv"][2] = "-passes=verify"
        with self.assertRaisesRegex(ValueError, "O2 pipeline"):
            self.validate()

    def test_optimizer_tool_change_in_both_receipt_views_rejects(self):
        tag = self.report["cases"][0]["name"]
        for group, key in (("commands", "label"), ("stage_receipts", "stage")):
            row = next(row for row in self.report[group] if row[key] == "optimize/" + tag)
            row["argv"][0] = "/different/opt"
        with self.assertRaisesRegex(ValueError, "stage tool identity"):
            self.validate()

    def test_macos_label_cannot_promote_supplemental_execution(self):
        case = self.report["cases"][0]
        case["executions"]["forge-macos-baseline"] = copy.deepcopy(case["executions"]["forge-linux-baseline"])
        with self.assertRaisesRegex(ValueError, "cannot populate native"):
            self.validate()

    def test_missing_source_scope_cannot_hide_changed_dependency(self):
        self.report["sources"].pop("tests/integration/unicorn_reference.py")
        with self.assertRaisesRegex(ValueError, "source scope"):
            self.validate()

    def test_executable_changed_after_link_is_rejected(self):
        self.report["cases"][0]["executions"]["forge-linux-baseline"]["batches"][0]["executable_after"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "executable content binding"):
            self.validate()

    def test_missing_producer_record_rejects(self):
        self.report.pop("producer_build")
        with self.assertRaisesRegex(ValueError, "production build provenance"):
            self.validate()

    def test_reference_cannot_borrow_matching_forge_executable(self):
        actual = self.report["cases"][0]["executions"]
        ref = actual["native-linux-x64"]
        target = actual["forge-linux-baseline"]
        ref["executable"] = copy.deepcopy(target["executable"])
        for row in ref["batches"]:
            source = target["batches"][0]
            for key in ("executable", "executable_before", "executable_after"):
                row[key] = source[key]
        with self.assertRaisesRegex(ValueError, "stage output binding"):
            self.validate()

    def test_variant_cannot_borrow_the_other_darwin_object(self):
        variants = self.report["cases"][0]["variants"]
        variants["baseline"]["darwin_object"] = copy.deepcopy(variants["O2"]["darwin_object"])
        with self.assertRaisesRegex(ValueError, "stage output binding"):
            self.validate()

    def test_missing_executed_reduction_control_rejects(self):
        self.report.pop("reduction_control")
        with self.assertRaisesRegex(ValueError, "missing executed reduction"):
            self.validate()

    def test_rehashed_reduction_with_other_category_rejects(self):
        record = self.report["reduction_control"]
        path = self.root / record["path"]
        data = json.loads(path.read_bytes())
        data["reduction"]["attempts"][-1]["actual"] ^= 1
        path.write_bytes(campaign.canonical(data))
        record.update(sha256=campaign.file_digest(path), bytes=path.stat().st_size)
        self.report["artifacts"][record["path"]] = dict(record)
        with self.assertRaisesRegex(ValueError, "fails differently"):
            self.validate()

    def write_failure(self, payload):
        path = self.root / "test-only-failure.json"
        path.write_bytes(campaign.canonical(payload))
        record = {"path": path.name, "sha256": campaign.file_digest(path), "bytes": path.stat().st_size}
        self.report["artifacts"][path.name] = dict(record)
        self.report["failures"] = [record]

    def add_test_only_reference_mismatch(self):
        case, definition = self.report["cases"][0], self.report["definitions"][0]
        reference = case["executions"]["unicorn"]
        reference["rows"][0]["actual"] ^= 1
        reference["rows"][0]["architectural_observation"]["result"] ^= 1
        reference["summary"] = campaign.validate_matrix(definition, reference["rows"])
        self.report["status"] = "incomplete-or-failed"

    def test_matrix_failure_cannot_lose_its_capsule(self):
        self.add_test_only_reference_mismatch()
        with self.assertRaisesRegex(ValueError, "missing or extra failure capsule"):
            self.validate()
        self.write_failure(evidence.failure_payloads(self.report)[0])
        result = self.validate()
        self.assertFalse(result["supplemental_complete"])
        self.assertEqual(result["failure_capsules"], 1)

    def test_rehashed_capsule_cannot_substitute_another_input(self):
        self.add_test_only_reference_mismatch()
        failure = copy.deepcopy(evidence.failure_payloads(self.report)[0])
        failure["input"][0] ^= 1
        self.write_failure(failure)
        with self.assertRaisesRegex(ValueError, "capsule differs"):
            self.validate()

    def test_process_failure_with_all_outputs_is_not_attributed_to_last_input(self):
        case, definition = self.report["cases"][0], self.report["definitions"][0]
        result = case["executions"]["forge-linux-baseline"]
        batch = result["batches"][0]
        batch.update(campaign.parse_batch(definition["inputs"], bytes.fromhex(batch["stdout_hex"]),
                                         b"test-only process failure", 7, "exited"))
        result["summary"]["status"] = "incomplete"
        self.report["status"] = "incomplete-or-failed"
        failure = evidence.failure_payloads(self.report)[0]
        self.assertIsNone(failure["original_input_index"])
        self.assertIsNone(failure["input"])
        self.assertEqual(failure["all_failed_input_indices"], [])
        self.assertIsNone(failure["interrupted_batches"][0]["first_missing_input_index"])
        self.write_failure(failure)
        self.assertFalse(self.validate()["supplemental_complete"])


if __name__ == "__main__":
    unittest.main()
