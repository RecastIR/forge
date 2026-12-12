"""Synthetic CPU.3e adapter controls; none of these records is execution evidence.

Native headers and command transcripts below are deliberately synthetic inputs to
the evidence reader. Genuine native observations are produced only by guest_process.
"""

import copy
from contextlib import nullcontext
from functools import lru_cache
import io
import json
import lzma
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

import qualification_evidence as evidence
import qualification_observations as observations

owner = evidence.managed_owner()


def command(stage, argv, stdout="", **updates):
    result = {"stage": stage, "argv": argv, "returncode": 0, "stdout": stdout, "stderr": "",
              "timed_out": False, "seconds": 0.001, "timeout_seconds": 30, "started": True,
              "inputs": {}, "inputs_after": {}, "outputs": {}}
    result.update(updates)
    return result


@lru_cache(maxsize=1)
def retained_archive():
    """Read immutable genuine artifacts; synthesized boundary records stay tests only."""
    path = evidence.ROOT / "docs/research/cpu3e-memory-events/evidence-linux.zip.xz"
    return zipfile.ZipFile(io.BytesIO(lzma.decompress(path.read_bytes())))


def retained_receipt():
    return json.loads(retained_archive().read("managed-observations.json"))


class SyntheticManagedFixture:
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.path = self.root / "synthetic-receipt.json"
        self.module = {
            "image_base_va": "0x140000000", "entry_point_rva": "0x1000",
            "exports": [{"rva": "0x1010", "names": ["load32"]}, {"rva": "0x1020", "names": ["write32"]}],
            "sections": [{"name": ".literal", "rva": "0x2000", "virtual_size": 16},
                         {"name": ".mutable", "rva": "0x4000", "virtual_size": 16}],
        }
        self.receipt = {
            "schema": owner.SCHEMA, "configuration": "dev", "host": {"system": "Darwin", "machine": "arm64"},
            "comparison_policy": owner.COMPARISON_POLICY,
            "source_files": owner.source_identities(),
            "metadata": {"image": self.module, "stack": self.module}, "tools": {},
            "linker_argv": ["/synthetic/clang++", "-stdlib=libc++"],
            "inputs": {"image": self.artifact("input.exe", b"synthetic PE bytes")},
        }
        for name in ("forge", "lift_contract", "opt", "llc", "process_harness", "abi_harness", "runtime", "linker"):
            path = "/synthetic/clang++" if name == "linker" else "/synthetic/" + name
            self.receipt["tools"][name] = {"path": path, "sha256": "a" * 64, "size": 8}
        self.selected = owner.case_groups("scalar-faults", self.receipt["metadata"])[0]
        self.raw = ('target triple = "arm64-apple-macosx11.0.0"\n'
                    '; Synthetic structural-reader control, not compiled IR.\n'
                    'declare ptr @forge_lifted_artifact()\n')
        self.record = {
            "definition": self.selected, "entry_rva": 0x1010, "image_base": 0x140000000,
            "pe_entry_rva": 0x1000, "mode": "run", "optimizer": owner.OPTIMIZER,
            "artifacts": {
                "fixture": self.artifact("selected.exe", b"synthetic PE bytes", source="/work/input.exe"),
                "unobserved_ir": self.artifact("unobserved.ll", self.raw.encode()),
                "baseline_ir": self.artifact("baseline.ll", self.raw.encode()),
                "o2_ir": self.artifact("o2.ll", (self.raw + "; synthetic optimized variant\n").encode()),
            },
            "setup_commands": [
                command("translation", ["/synthetic/lift_contract", "--emit-process", "/work/input.exe", "0x1010", "0x140000000"], self.raw),
            ], "variants": {},
        }
        self.bind(self.record["setup_commands"][0], {"fixture": self.record["artifacts"]["fixture"]["source"]})
        self.expected_lines = [case["expected"] for case in self.selected["cases"]]
        self.expected = f"entry {0x140000000} {0x1010} {0x1000}\n" + "".join(line + "\n" for line in self.expected_lines)
        for variant in ("baseline", "o2"):
            obj, exe = "/work/" + variant + ".o", "/work/" + variant + ".exe"
            args = [str(value) for case in self.selected["cases"] for value in case["inputs"]]
            self.record["variants"][variant] = {
                "commands": [command("baseline-verification", ["/synthetic/opt", "-passes=verify", "-disable-output", "/work/baseline.ll"])
                             if variant == "baseline" else command("optimization", ["/synthetic/opt", *owner.OPTIMIZER, "/work/baseline.ll", "-o", "/work/o2.ll"]),
                             command("native-object", ["/synthetic/llc", "-filetype=obj", "/work/" + variant + ".ll", "-o", obj]),
                             command("native-link", [*self.receipt["linker_argv"], "/synthetic/process_harness",
                                                     "/synthetic/abi_harness", obj, "/synthetic/runtime", "-o", exe]),
                             command("execution", [exe, "run", *args], self.expected)],
                "artifacts": {"object": self.artifact(variant + ".o", self.macho(1)),
                              "executable": self.artifact(variant + ".exe", self.macho(2))},
                "expected_lines": self.expected_lines, "expected_stdout": self.expected,
                "actual_stdout": self.expected, "matches_expected": True,
            }
            self.bind_variant(variant)

    def artifact(self, name, data, *, source=None):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        identity = {"sha256": evidence.sha256(data), "size": len(data)}
        return {"path": name, **identity, "source": {"path": source or "/work/" + name, **identity}}

    @staticmethod
    def bind(row, inputs, outputs=None):
        row.update(inputs=copy.deepcopy(inputs), inputs_after=copy.deepcopy(inputs), outputs=copy.deepcopy(outputs or {}))

    def bind_variant(self, variant):
        current = self.record["variants"][variant]
        prepare, obj, link, execution = current["commands"]
        baseline = self.record["artifacts"]["baseline_ir"]["source"]
        selected = self.record["artifacts"]["baseline_ir" if variant == "baseline" else "o2_ir"]["source"]
        self.bind(prepare, {"ir": baseline}, {} if variant == "baseline" else {"ir": selected})
        self.bind(obj, {"ir": selected}, {"object": current["artifacts"]["object"]["source"]})
        inputs = {"object": current["artifacts"]["object"]["source"]}
        for role, name in (("harness", "process_harness"), ("abi", "abi_harness"), ("runtime", "runtime")):
            inputs[role] = {key: self.receipt["tools"][name][key] for key in ("path", "sha256", "size")}
        self.bind(link, inputs, {"executable": current["artifacts"]["executable"]["source"]})
        self.bind(execution, {"executable": current["artifacts"]["executable"]["source"]})

    @staticmethod
    def macho(kind):
        return bytes.fromhex("cffaedfe") + (0x100000c).to_bytes(4, "little") + bytes(4) + kind.to_bytes(4, "little")

    def variant(self, variant="baseline"):
        return evidence.memory_variant(self.path, self.receipt, self.selected, self.record, variant)

    def validate(self, *, hosted=False):
        # These tests isolate envelope validation; producer-source contracts have
        # their own committed-identity controls below.
        with mock.patch.object(evidence, "memory_producer_contract", return_value="v2"):
            return evidence.validate_memory_receipt(self.path, hosted=hosted)


class SyntheticManagedCapture(SyntheticManagedFixture, unittest.TestCase):
    def test_synthetic_complete_reader_shape(self):
        evidence.memory_group_inputs(self.path, self.receipt, self.selected, self.record)
        self.assertEqual(self.variant(), ("passed", None))
        self.assertEqual(self.variant("o2"), ("passed", None))

    def test_missing_variant_is_incomplete(self):
        del self.record["variants"]["o2"]
        self.assertEqual(self.variant("o2")[0], "missing")

    def test_wrong_access_result_is_semantic_mismatch(self):
        variant = self.record["variants"]["baseline"]
        actual = self.expected.replace("memory 1 1 2", "memory 1 2 2")
        variant["actual_stdout"] = actual
        variant["commands"][-1]["stdout"] = actual
        self.assertEqual(self.variant()[1]["kind"], "semantic-mismatch")

    def test_serialized_success_cannot_hide_missing_effect(self):
        variant = self.record["variants"]["baseline"]
        variant["commands"][-1]["stdout"] = self.expected.replace("return 2018915346", "return 0")
        variant["actual_stdout"] = variant["commands"][-1]["stdout"]
        variant["matches_expected"] = True
        self.assertEqual(self.variant()[0], "failed")

    def test_wrong_input_matrix_rejects(self):
        self.record["variants"]["baseline"]["commands"][-1]["argv"][-1] = "17"
        with self.assertRaisesRegex(ValueError, "input matrix"):
            self.variant()

    def test_wrong_guest_site_rejects(self):
        self.record["entry_rva"] += 1
        with self.assertRaisesRegex(ValueError, "attribution"):
            evidence.memory_group_inputs(self.path, self.receipt, self.selected, self.record)

    def test_changed_fixture_rejects(self):
        self.record["artifacts"]["fixture"] = self.artifact("other.exe", b"changed instruction bytes")
        with self.assertRaisesRegex(ValueError, "fixture bytes"):
            evidence.memory_group_inputs(self.path, self.receipt, self.selected, self.record)

    def test_undeclared_baseline_mutation_rejects(self):
        self.record["artifacts"]["baseline_ir"] = self.artifact("mutated.ll", (self.raw + "; mutation\n").encode())
        with self.assertRaisesRegex(ValueError, "undeclared"):
            evidence.memory_group_inputs(self.path, self.receipt, self.selected, self.record)

    def test_wrong_optimization_contract_rejects(self):
        self.record["variants"]["o2"]["commands"][0]["argv"][2] = "-passes=default<O3>"
        with self.assertRaisesRegex(ValueError, "LLVM commands"):
            self.variant("o2")

    def test_retargeted_canonical_ir_rejects(self):
        other = self.raw.replace("arm64-apple-macosx11.0.0", "x86_64-pc-linux-gnu")
        self.record["artifacts"]["unobserved_ir"] = self.artifact("retargeted-raw.ll", other.encode())
        self.record["artifacts"]["baseline_ir"] = self.artifact("retargeted-base.ll", other.encode())
        self.record["setup_commands"][0]["stdout"] = other
        with self.assertRaisesRegex(ValueError, "Darwin ARM64"):
            evidence.memory_group_inputs(self.path, self.receipt, self.selected, self.record)

    def test_artifact_tamper_rejects(self):
        (self.root / "baseline.o").write_bytes(b"other bytes")
        with self.assertRaisesRegex(ValueError, "artifact identity"):
            self.variant()

    def test_wrong_native_architecture_rejects(self):
        bad = bytearray(self.macho(1))
        bad[4:8] = (0x1000007).to_bytes(4, "little")
        self.record["variants"]["baseline"]["artifacts"]["object"] = self.artifact("x86.o", bytes(bad), source="/work/baseline.o")
        self.bind_variant("baseline")
        with self.assertRaisesRegex(ValueError, "Mach-O ARM64"):
            self.variant()

    def test_artifact_traversal_rejects(self):
        with self.assertRaisesRegex(ValueError, "escapes"):
            evidence.memory_artifact(self.path, {"path": "../other", "sha256": "a" * 64, "size": 0}, "test")

    def test_artifact_symlink_escape_rejects(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "outside"
            target.write_bytes(b"not part of capture")
            (self.root / "link").symlink_to(target)
            identity = {"path": "link", **owner.file_identity(target)}
            with self.assertRaisesRegex(ValueError, "outside"):
                evidence.memory_artifact(self.path, identity, "test")

    def test_host_crash_cannot_masquerade_as_guest_fault(self):
        execution = self.record["variants"]["baseline"]["commands"][-1]
        execution["returncode"] = -11
        execution["stdout"] = self.expected
        self.assertEqual(self.variant()[1]["kind"], "execution-failure")

    def test_timeout_cannot_masquerade_as_guest_fault(self):
        execution = self.record["variants"]["baseline"]["commands"][-1]
        execution.update(returncode=None, timed_out=True)
        self.assertEqual(self.variant()[1]["kind"], "timeout")

    def test_unexpected_stderr_is_not_success(self):
        self.record["variants"]["baseline"]["commands"][-1]["stderr"] = "Sanitizer error"
        self.assertEqual(self.variant()[1]["kind"], "execution-failure")

    def test_additional_link_input_rejects(self):
        self.record["variants"]["baseline"]["commands"][2]["argv"].insert(1, "/synthetic/replacement-observer.o")
        with self.assertRaisesRegex(ValueError, "link"):
            self.variant()

    def test_wrong_linker_rejects(self):
        self.record["variants"]["baseline"]["commands"][2]["argv"][0] = "/different/linker"
        with self.assertRaisesRegex(ValueError, "link"):
            self.variant()

    def test_native_platform_label_is_required(self):
        self.receipt["host"] = {"system": "Linux", "machine": "x86_64"}
        self.path.write_text(json.dumps(self.receipt))
        with self.assertRaisesRegex(ValueError, "native platform"):
            self.validate()

    def test_supplemental_capture_cannot_supply_hosted_qualification(self):
        self.receipt["configuration"] = "supplemental-linux"
        self.path.write_text(json.dumps(self.receipt))
        with self.assertRaisesRegex(ValueError, "cannot supply hosted"):
            self.validate(hosted=True)

    def test_changed_comparison_policy_rejects(self):
        self.receipt["comparison_policy"] = "ignore faults; compare scalar only"
        self.path.write_text(json.dumps(self.receipt))
        with self.assertRaisesRegex(ValueError, "comparison policy"):
            self.validate()


class ValidArtifactBindings(SyntheticManagedFixture, unittest.TestCase):
    """Genuine PE/IR/object/executable bytes in explicitly synthetic v2 transcripts."""

    def setUp(self):
        super().setUp()
        archive = retained_archive()
        self.receipt = retained_receipt()
        self.receipt["schema"] = owner.SCHEMA
        self.record = self.receipt["families"]["scalar-faults"]["groups"][0]
        self.selected = self.record["definition"]
        translation, verify, optimize = self.record["setup_commands"]
        self.record["setup_commands"] = [translation]
        sources = {"fixture": translation["argv"][2], "unobserved_ir": str(Path(verify["argv"][3]).with_name("unobserved.ll")),
                   "baseline_ir": verify["argv"][3], "o2_ir": optimize["argv"][-1]}
        for name, artifact in self.receipt["inputs"].items():
            source = self.receipt["setup_commands"][3 if name == "image" else 4]["argv"][2]
            self.publish_existing(artifact, source)
        for name, artifact in self.record["artifacts"].items():
            self.publish_existing(artifact, sources[name])
        self.raw = archive.read(self.record["artifacts"]["unobserved_ir"]["path"]).decode()
        self.bind(translation, {"fixture": self.record["artifacts"]["fixture"]["source"]})
        for variant, preparation in (("baseline", verify), ("o2", optimize)):
            current = self.record["variants"][variant]
            for name, index in (("object", 0), ("executable", 1)):
                self.publish_existing(current["artifacts"][name], current["commands"][index]["argv"][-1])
            current["commands"].insert(0, preparation)
            for row in current["commands"]:
                row["started"] = True
            self.bind_variant(variant)
        translation["started"] = True
        self.expected = self.record["variants"]["baseline"]["expected_stdout"]
        self.expected_lines = self.record["variants"]["baseline"]["expected_lines"]

    def publish_existing(self, artifact, source):
        path = self.root / artifact["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(retained_archive().read(artifact["path"]))
        artifact["source"] = {"path": source, **{key: artifact[key] for key in ("sha256", "size")}}

    def substitute(self, variant, name, data):
        previous = self.record["variants"][variant]["artifacts"][name]
        artifact = self.artifact("substituted-" + variant + "-" + name, data, source=previous["source"]["path"])
        self.record["variants"][variant]["artifacts"][name] = artifact
        return artifact

    def test_valid_genuine_artifacts_with_synthetic_bindings_are_readable(self):
        evidence.memory_group_inputs(self.path, self.receipt, self.selected, self.record)
        self.assertEqual(self.variant()[0], "passed")
        self.assertEqual(self.variant("o2")[0], "passed")

    def test_translation_selecting_other_valid_pe_rejects(self):
        translation = self.record["setup_commands"][0]
        other = self.receipt["inputs"]["stack"]["source"]
        translation["argv"][2] = other["path"]
        self.bind(translation, {"fixture": other})
        with self.assertRaisesRegex(ValueError, "selected PE path"):
            evidence.memory_group_inputs(self.path, self.receipt, self.selected, self.record)

    def test_translation_time_content_differs_from_selected_pe_rejects(self):
        other = copy.deepcopy(self.receipt["inputs"]["stack"]["source"])
        other["path"] = self.record["setup_commands"][0]["argv"][2]
        self.bind(self.record["setup_commands"][0], {"fixture": other})
        with self.assertRaisesRegex(ValueError, "consumed bytes"):
            evidence.memory_group_inputs(self.path, self.receipt, self.selected, self.record)

    def test_transformed_specimen_substituted_after_translation_rejects(self):
        from pe_layout import Layout

        self.selected = owner.case_groups("crossing-rejection", self.receipt["metadata"])[0]
        original = self.record["artifacts"]["fixture"]
        data = bytearray(evidence.memory_artifact(self.path, original, "original linked PE"))
        sections = {row["name"]: row for row in self.receipt["metadata"]["image"]["sections"]}
        Layout(data).abut_writable_sections(int(sections[".literal"]["rva"], 16), int(sections[".mutable"]["rva"], 16))
        self.record["artifacts"]["fixture"] = self.artifact("transformed-after-translation.exe", bytes(data),
                                                           source=original["source"]["path"])
        # The retained transformed PE has valid bytes and a recomputed digest;
        # the actual translation boundary still identifies the original PE.
        with self.assertRaisesRegex(ValueError, "translation fixture: consumed bytes"):
            evidence.memory_group_inputs(self.path, self.receipt, self.selected, self.record)

    def test_valid_baseline_ir_substituted_for_o2_rejects(self):
        baseline = evidence.memory_artifact(self.path, self.record["artifacts"]["baseline_ir"], "baseline")
        previous = self.record["artifacts"]["o2_ir"]
        self.record["artifacts"]["o2_ir"] = self.artifact("substituted-o2.ll", baseline, source=previous["source"]["path"])
        with self.assertRaisesRegex(ValueError, "publication differs from its producing stage"):
            self.variant("o2")

    def test_valid_baseline_object_substituted_for_o2_rejects(self):
        baseline = evidence.memory_artifact(self.path, self.record["variants"]["baseline"]["artifacts"]["object"], "baseline object")
        self.substitute("o2", "object", baseline)
        with self.assertRaisesRegex(ValueError, "publication differs from its producing stage"):
            self.variant("o2")

    def test_valid_darwin_objects_still_require_their_production_binding(self):
        self.receipt["configuration"] = "dev"
        for variant in ("baseline", "o2"):
            data = retained_archive().read("experiments/000-load32/" + variant + ".darwin.o")
            evidence.memory_native_artifact(self.receipt, data, "object")
            self.substitute(variant, "object", data)
            self.record["variants"][variant]["commands"][1]["argv"][1:3] = []
            self.bind_variant(variant)
        baseline = retained_archive().read("experiments/000-load32/baseline.darwin.o")
        self.substitute("o2", "object", baseline)
        with self.assertRaisesRegex(ValueError, "publication differs from its producing stage"):
            self.variant("o2")

    def test_valid_baseline_executable_substituted_for_o2_rejects(self):
        baseline = evidence.memory_artifact(self.path, self.record["variants"]["baseline"]["artifacts"]["executable"], "baseline executable")
        self.substitute("o2", "executable", baseline)
        with self.assertRaisesRegex(ValueError, "publication differs from its producing stage"):
            self.variant("o2")

    def test_rehashed_object_and_link_input_still_disagree_with_producer(self):
        baseline = evidence.memory_artifact(self.path, self.record["variants"]["baseline"]["artifacts"]["object"], "baseline object")
        replacement = self.substitute("o2", "object", baseline)["source"]
        link = self.record["variants"]["o2"]["commands"][2]
        link["inputs"]["object"] = copy.deepcopy(replacement)
        link["inputs_after"]["object"] = copy.deepcopy(replacement)
        with self.assertRaisesRegex(ValueError, "producing stage"):
            self.variant("o2")

    def test_linker_consumed_other_valid_object_at_same_path_rejects(self):
        link = self.record["variants"]["o2"]["commands"][2]
        replacement = copy.deepcopy(self.record["variants"]["baseline"]["artifacts"]["object"]["source"])
        replacement["path"] = link["inputs"]["object"]["path"]
        link["inputs"]["object"] = copy.deepcopy(replacement)
        link["inputs_after"]["object"] = copy.deepcopy(replacement)
        with self.assertRaisesRegex(ValueError, "link object: consumed bytes"):
            self.variant("o2")

    def test_executed_other_valid_binary_at_same_path_rejects(self):
        execution = self.record["variants"]["o2"]["commands"][3]
        replacement = copy.deepcopy(self.record["variants"]["baseline"]["artifacts"]["executable"]["source"])
        replacement["path"] = execution["argv"][0]
        self.bind(execution, {"executable": replacement})
        with self.assertRaisesRegex(ValueError, "executed binary: consumed bytes"):
            self.variant("o2")

    def test_link_output_cannot_replace_its_consumed_object_path(self):
        current = self.record["variants"]["o2"]
        link, execution = current["commands"][2:]
        path = link["inputs"]["object"]["path"]
        link["argv"][-1] = path
        link["outputs"]["executable"]["path"] = path
        current["artifacts"]["executable"]["source"]["path"] = path
        execution["argv"][0] = path
        execution["inputs"]["executable"]["path"] = path
        execution["inputs_after"]["executable"]["path"] = path
        # Both distinct genuine artifacts and all retained digests remain valid;
        # one stage cannot retain an unchanged input and produce different bytes
        # at that very same path under the owner's fresh-output contract.
        with self.assertRaisesRegex(ValueError, "input/output path collision"):
            self.variant("o2")

    def test_same_path_boundary_cannot_claim_two_content_identities(self):
        row = copy.deepcopy(self.record["variants"]["o2"]["commands"][2])
        path = row["inputs"]["object"]["path"]
        row["inputs"]["harness"]["path"] = path
        row["inputs_after"]["harness"]["path"] = path
        inputs = {name: item["path"] for name, item in row["inputs"].items()}
        outputs = {name: item["path"] for name, item in row["outputs"].items()}
        with self.assertRaisesRegex(ValueError, "inconsistent identities for the same path"):
            evidence.memory_command_files(row, inputs, outputs, "link")

    def test_codegen_consumed_baseline_instead_of_o2_at_same_path_rejects(self):
        obj = self.record["variants"]["o2"]["commands"][1]
        replacement = copy.deepcopy(self.record["artifacts"]["baseline_ir"]["source"])
        replacement["path"] = obj["inputs"]["ir"]["path"]
        obj["inputs"]["ir"] = copy.deepcopy(replacement)
        obj["inputs_after"]["ir"] = copy.deepcopy(replacement)
        with self.assertRaisesRegex(ValueError, "object IR: consumed bytes"):
            self.variant("o2")

    def test_baseline_execution_cannot_be_borrowed_by_o2(self):
        self.record["variants"]["o2"]["commands"][3] = copy.deepcopy(self.record["variants"]["baseline"]["commands"][3])
        with self.assertRaisesRegex(ValueError, "input matrix"):
            self.variant("o2")

    def test_missing_boundary_identity_does_not_qualify(self):
        del self.record["variants"]["o2"]["commands"][1]["inputs"]
        with self.assertRaisesRegex(ValueError, "inputs"):
            self.variant("o2")

    def test_changed_input_during_operation_rejects(self):
        self.record["variants"]["o2"]["commands"][1]["inputs_after"]["ir"]["sha256"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "changed during"):
            self.variant("o2")

    def test_independently_bound_identical_objects_and_executables_accept(self):
        for name in ("object", "executable"):
            baseline = evidence.memory_artifact(self.path, self.record["variants"]["baseline"]["artifacts"][name], name)
            self.substitute("o2", name, baseline)
        # These are separate synthetic producer and consumer snapshots. Equality
        # of bytes does not erase the independent commands or their input paths.
        self.bind_variant("o2")
        self.assertEqual(self.variant()[0], "passed")
        self.assertEqual(self.variant("o2")[0], "passed")

    def test_independently_recorded_optimization_can_produce_identical_ir(self):
        baseline = evidence.memory_artifact(self.path, self.record["artifacts"]["baseline_ir"], "baseline")
        source = self.record["artifacts"]["o2_ir"]["source"]["path"]
        self.record["artifacts"]["o2_ir"] = self.artifact("equivalent-o2.ll", baseline, source=source)
        self.bind_variant("o2")
        self.assertEqual(self.variant("o2")[0], "passed")


class IndependentVariantAccounting(SyntheticManagedFixture, unittest.TestCase):
    """Exercise the adapter orchestration with synthetic unsuccessful operations."""

    def outcomes(self, reference_status="passed"):
        self.receipt["catalog_sha256"] = owner.digest({name: owner.definition(name) for name in evidence.memory_families(self.receipt)})
        self.receipt["families"] = {"scalar-faults": {"definition_sha256": owner.digest(owner.definition("scalar-faults")),
                                                      "groups": [self.record]}}
        self.path.write_text(json.dumps(self.receipt))
        reference = (mock.patch.object(evidence, "memory_reference_result", return_value={"status": reference_status})
                     if reference_status is not None else nullcontext())
        with mock.patch.object(evidence, "memory_source_applicability", return_value={"status": "unchanged"}), \
             mock.patch.object(evidence, "memory_input_preparation", return_value=("passed", None)), \
             reference, \
             mock.patch.object(owner, "case_groups", return_value=[self.selected]):
            return evidence.current_memory_receipt(self.path, self.receipt, "HEAD", hosted=False)

    def fail(self, variant, index, *, timeout=False):
        current = self.record["variants"][variant]
        current["commands"] = current["commands"][:index + 1]
        current["commands"][-1].update(returncode=None if timeout else 1, timed_out=timeout,
                                       stdout="partial output", stderr="actual synthetic failure", outputs={})
        if index < 2:
            current["artifacts"].clear()
        if index == 0 and variant == "o2":
            del self.record["artifacts"]["o2_ir"]

    def test_optimization_failure_does_not_erase_completed_baseline(self):
        self.fail("o2", 0)
        result = self.outcomes()["outcomes"]["scalar-faults"]
        self.assertEqual(result["baseline"][0], "passed")
        self.assertEqual(result["o2"][0], "failed")
        self.assertEqual(result["o2"][1][0]["kind"], "optimization-failure")
        self.assertEqual(result["o2"][1][0]["command"]["stdout"], "partial output")

    def test_baseline_codegen_failure_does_not_erase_completed_o2(self):
        self.fail("baseline", 1)
        result = self.outcomes()["outcomes"]["scalar-faults"]
        self.assertEqual(result["baseline"][1][0]["kind"], "code-generation-failure")
        self.assertEqual(result["o2"][0], "passed")

    def test_baseline_mismatch_and_o2_success_remain_separate(self):
        current = self.record["variants"]["baseline"]
        current["actual_stdout"] = "actual synthetic mismatch\n"
        current["commands"][-1]["stdout"] = current["actual_stdout"]
        result = self.outcomes()["outcomes"]["scalar-faults"]
        self.assertEqual(result["baseline"][1][0]["kind"], "semantic-mismatch")
        self.assertEqual(result["o2"][0], "passed")

    def test_o2_timeout_retains_independent_baseline(self):
        self.fail("o2", 3, timeout=True)
        result = self.outcomes()["outcomes"]["scalar-faults"]
        self.assertEqual(result["baseline"][0], "passed")
        self.assertEqual(result["o2"][1][0]["kind"], "timeout")

    def test_shared_translation_failure_records_both_variants_unattempted(self):
        self.record["setup_commands"][0].update(returncode=1, stdout="", stderr="actual translation failure")
        for variant in self.record["variants"].values():
            variant.update(commands=[], artifacts={})
        result = self.outcomes()
        self.assertEqual(result["shared_failures"][0]["failure"]["kind"], "translation-failure")
        self.assertEqual(result["reference"]["status"], "passed")
        for status, failures in result["outcomes"]["scalar-faults"].values():
            self.assertEqual(status, "missing")
            self.assertEqual(failures[0]["kind"], "not-attempted")

    def test_shared_translation_failure_cannot_claim_downstream_execution(self):
        self.record["setup_commands"][0].update(returncode=1, stderr="actual translation failure")
        with self.assertRaisesRegex(ValueError, "executed after unsuccessful shared"):
            self.outcomes()

    def test_required_variant_absent_retains_available_outcome(self):
        del self.record["variants"]["o2"]
        result = self.outcomes()["outcomes"]["scalar-faults"]
        self.assertEqual(result["baseline"][0], "passed")
        self.assertEqual(result["o2"][0], "missing")

    def test_reference_mismatch_does_not_erase_target_results(self):
        result = self.outcomes(reference_status="failed")
        self.assertEqual(result["reference"]["status"], "failed")
        self.assertTrue(all(row[0] == "passed" for row in result["outcomes"]["scalar-faults"].values()))

    def test_completed_reference_does_not_erase_target_failure(self):
        self.fail("baseline", 1)
        result = self.outcomes()
        self.assertEqual(result["reference"]["status"], "passed")
        self.assertEqual(result["outcomes"]["scalar-faults"]["baseline"][0], "failed")

    def test_completed_checkpoint_capture_error_preserves_successful_target(self):
        import memory_event_reference

        historical = retained_receipt()
        self.receipt["reference"] = historical["reference"]
        self.receipt["reference"]["schema"] = memory_event_reference.SCHEMA
        self.receipt["reference"]["capture_error"] = {"type": "RuntimeError", "reason": "synthetic caller publication error"}
        self.receipt["source_revision"] = historical["source_revision"]
        self.receipt["source_files"] = {name: value["sha256"] for name, value in historical["reference"]["sources"].items()}
        # Delegate semantic replay here, while exercising the real adapter's
        # committed-source and caller-error boundary together with target replay.
        validated_checkpoint = {"status": "passed", "qualification_eligible": True,
                                "outcomes": {"completed-prefix": {"status": "completed"}}, "fixtures": {}}
        with mock.patch.object(memory_event_reference, "validate_capture", return_value=validated_checkpoint):
            result = self.outcomes(reference_status=None)
        self.assertEqual(result["reference"]["status"], "failed")
        self.assertFalse(result["reference"]["qualification_eligible"])
        self.assertEqual(result["reference"]["outcomes"]["completed-prefix"]["status"], "completed")
        self.assertTrue(all(row[0] == "passed" for row in result["outcomes"]["scalar-faults"].values()))

    def test_prelaunch_boundary_failure_cannot_be_execution_success(self):
        self.fail("baseline", 1)
        command = self.record["variants"]["baseline"]["commands"][-1]
        command.update(started=False, returncode=None,
                       boundary_error={"type": "ValueError", "reason": "stage output already exists"})
        result = self.outcomes()["outcomes"]["scalar-faults"]
        self.assertEqual(result["baseline"][1][0]["kind"], "boundary-failure")
        self.assertFalse(result["baseline"][1][0]["command"]["started"])
        self.assertEqual(result["o2"][0], "passed")

    def test_python_publication_failure_retains_stage_and_completed_commands(self):
        current = self.record["variants"]["baseline"]
        current["commands"] = current["commands"][:2]
        current["artifacts"] = {}
        current["capture_error"] = {"type": "ValueError", "reason": "retained artifact destination must be fresh",
                                    "stage": "object-publication"}
        result = self.outcomes()["outcomes"]["scalar-faults"]
        self.assertEqual(result["baseline"][0], "missing")
        self.assertEqual(result["baseline"][1][0]["capture_error"]["stage"], "object-publication")
        self.assertTrue(all(row["returncode"] == 0 for row in current["commands"]))
        self.assertEqual(result["o2"][0], "passed")

    def test_capture_error_does_not_erase_actual_command_failure(self):
        self.fail("o2", 0)
        current = self.record["variants"]["o2"]
        current["capture_error"] = {"type": "CalledProcessError", "reason": "optimizer exited 1", "stage": "optimization"}
        result = self.outcomes()["outcomes"]["scalar-faults"]["o2"]
        self.assertEqual(result[0], "failed")
        self.assertEqual(result[1][0]["kind"], "optimization-failure")
        self.assertEqual(result[1][0]["capture_error"], current["capture_error"])

    def test_capture_error_does_not_erase_actual_semantic_mismatch(self):
        current = self.record["variants"]["baseline"]
        current["commands"][-1]["stdout"] = current["actual_stdout"] = "actual mismatch\n"
        current["capture_error"] = {"type": "AssertionError", "reason": "actual comparison differs", "stage": "comparison"}
        result = self.outcomes()["outcomes"]["scalar-faults"]["baseline"]
        self.assertEqual(result[0], "failed")
        self.assertEqual(result[1][0]["kind"], "semantic-mismatch")

    def test_completed_commands_with_python_error_do_not_qualify(self):
        self.record["variants"]["baseline"]["capture_error"] = {
            "type": "ValueError", "reason": "comparison did not complete", "stage": "comparison"}
        result = self.outcomes()["outcomes"]["scalar-faults"]
        self.assertEqual(result["baseline"][0], "missing")
        self.assertEqual(result["o2"][0], "passed")

    def test_started_failure_requires_complete_input_snapshots(self):
        self.fail("baseline", 1)
        current = self.record["variants"]["baseline"]["commands"][-1]
        current.update(inputs={}, inputs_after={})
        with self.assertRaisesRegex(ValueError, "launched command lacks complete input"):
            self.outcomes()

    def test_missing_exit_status_without_failure_evidence_rejects(self):
        self.fail("baseline", 1)
        self.record["variants"]["baseline"]["commands"][-1]["returncode"] = None
        with self.assertRaisesRegex(ValueError, "missing exit status"):
            self.outcomes()

    def test_timeout_with_completed_exit_status_rejects(self):
        self.fail("baseline", 1)
        self.record["variants"]["baseline"]["commands"][-1].update(returncode=0, timed_out=True)
        with self.assertRaisesRegex(ValueError, "timeout contradicts"):
            self.outcomes()

    def test_missing_post_input_requires_actual_boundary_failure(self):
        self.fail("baseline", 1)
        self.record["variants"]["baseline"]["commands"][-1]["inputs_after"] = {}
        with self.assertRaisesRegex(ValueError, "post-execution input has no boundary"):
            self.outcomes()

    def test_input_deleted_by_failed_command_retains_boundary_failure(self):
        self.fail("baseline", 1)
        self.record["variants"]["baseline"]["commands"][-1].update(
            inputs_after={}, boundary_error={"type": "ValueError", "reason": "stage input changed during execution"})
        result = self.outcomes()["outcomes"]["scalar-faults"]
        self.assertEqual(result["baseline"][1][0]["kind"], "boundary-failure")
        self.assertEqual(result["o2"][0], "passed")

    def test_partial_failed_output_is_retained_without_claiming_valid_native_artifact(self):
        self.fail("baseline", 1)
        current = self.record["variants"]["baseline"]
        current["artifacts"]["object"] = self.artifact("partial-baseline.o", b"partial failed output", source="/work/baseline.o")
        current["commands"][-1]["outputs"] = {"object": copy.deepcopy(current["artifacts"]["object"]["source"])}
        result = self.outcomes()["outcomes"]["scalar-faults"]
        self.assertEqual(result["baseline"][1][0]["kind"], "code-generation-failure")
        self.assertEqual(result["o2"][0], "passed")


class ReferenceSourceBindings(unittest.TestCase):
    """Isolate adapter source/orchestration handling from reference semantic replay."""

    def setUp(self):
        import memory_event_reference

        self.reference_owner = memory_event_reference
        self.receipt = retained_receipt()
        self.receipt["schema"] = owner.SCHEMA
        self.receipt["reference"]["schema"] = self.reference_owner.PRE_MEMORY_SCHEMA
        for name, identity in self.receipt["reference"]["sources"].items():
            self.receipt["source_files"][name] = identity["sha256"]
        patch = mock.patch.object(self.reference_owner, "validate_capture", return_value={
            "status": "passed", "qualification_eligible": True,
            "families": {name: {} for name in owner.LEGACY_FAMILIES}, "outcomes": {"completed-prefix": {"status": "completed"}},
            "fixtures": {name: {key: fact[key] for key in ("sha256", "exports")}
                         for name, fact in self.receipt["reference"]["fixtures"].items()}})
        self.validate = patch.start()
        self.addCleanup(patch.stop)

    def test_reference_owner_receives_exact_committed_source_identities(self):
        result = evidence.memory_reference_result(self.receipt)
        self.assertEqual(result["status"], "passed")
        self.assertEqual(self.validate.call_args.kwargs["expected_sources"], self.receipt["reference"]["sources"])
        self.assertEqual(self.validate.call_args.kwargs["required_schema"], self.reference_owner.PRE_MEMORY_SCHEMA)

    def test_rehashed_reference_dependency_cannot_change_committed_identity(self):
        name = "tests/integration/unicorn_reference.py"
        self.receipt["reference"]["sources"][name]["sha256"] = "a" * 64
        self.receipt["source_files"][name] = "a" * 64
        with self.assertRaisesRegex(ValueError, "committed producer"):
            evidence.memory_reference_result(self.receipt)
        self.validate.assert_not_called()

    def test_missing_reference_dependency_cannot_qualify(self):
        del self.receipt["reference"]["sources"]["tests/fixtures/provider_pair.py"]
        with self.assertRaisesRegex(ValueError, "committed producer"):
            evidence.memory_reference_result(self.receipt)

    def test_managed_inventory_must_include_reference_dependency(self):
        del self.receipt["source_files"]["tests/fixtures/provider_pair.py"]
        with self.assertRaisesRegex(ValueError, "omits or contradicts"):
            evidence.memory_reference_result(self.receipt)

    def test_completed_checkpoint_with_capture_error_is_failed(self):
        error = {"type": "RuntimeError", "reason": "actual synthetic publication failure"}
        self.receipt["reference"]["capture_error"] = error
        original = copy.deepcopy(self.receipt)
        result = evidence.memory_reference_result(self.receipt)
        self.assertEqual(result["status"], "failed")
        self.assertFalse(result["qualification_eligible"])
        self.assertEqual(result["capture_error"], error)
        self.assertEqual(result["outcomes"]["completed-prefix"]["status"], "completed")
        self.assertNotIn("capture_error", self.validate.call_args.args[0])
        self.assertEqual(self.receipt, original)

    def test_capture_error_does_not_waive_contradictory_checkpoint(self):
        self.receipt["reference"]["capture_error"] = {"type": "RuntimeError", "reason": "actual error"}
        self.validate.side_effect = ValueError("contradictory aggregate status")
        with self.assertRaisesRegex(ValueError, "contradictory aggregate"):
            evidence.memory_reference_result(self.receipt)

    def test_invalid_capture_error_rejects(self):
        self.receipt["reference"]["capture_error"] = {"reason": "missing type"}
        with self.assertRaisesRegex(ValueError, "orchestration failure is malformed"):
            evidence.memory_reference_result(self.receipt)

    def test_reference_fixture_mismatch_rejects(self):
        self.validate.return_value["fixtures"]["image"]["sha256"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "fixture or instruction attribution"):
            evidence.memory_reference_result(self.receipt)


class HistoricalManagedContract(unittest.TestCase):
    def historical_receipt(self, version):
        # A source-applicability control with real committed producer identities;
        # no target or reference execution is fabricated by this empty capture.
        revision, scope = {
            "pre-host": ("ef713e1cfbe7e7e7955c39bf49c854380b83bac1", owner.PRE_HOST_SOURCE_PATHS),
            "pre-exec": ("d7a3210111ad47937a67504e2ee68472e9f31f3b", owner.PRE_EXEC_SOURCE_PATHS),
        }[version]
        history = evidence.History(evidence.ROOT)
        sources = {name: evidence.sha256(data) for name, data in
                   history.read_many(revision, scope).items()}
        return {"schema": owner.SCHEMA, "source_revision": revision,
                "source_files": sources, "source_files_after": dict(sources),
                "production_source_objects": {name: history.object_id(revision, name)
                                              for name in ("compiler", "runtime")},
                "configuration": "supplemental-linux", "comparison_policy": owner.COMPARISON_POLICY,
                "catalog_sha256": owner.digest({name: owner.definition(name) for name in owner.LEGACY_FAMILIES}),
                "metadata": {}, "inputs": {}, "setup_commands": [], "families": {}}

    def test_pre_host_v2_scope_remains_readable_without_invented_native_sources(self):
        receipt = self.historical_receipt("pre-host")
        self.assertEqual(len(receipt["source_files"]), 26)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic-empty-v2.json"
            path.write_text(json.dumps(receipt))
            # This control concerns the public reader's source-version dispatch;
            # reference execution is independently tested by the reference owner.
            with mock.patch.object(evidence, "memory_reference_result", return_value={"status": "missing"}):
                result = evidence.validate_memory_receipt(path, target=receipt["source_revision"])
        self.assertEqual(result["contract"], "v2")
        self.assertFalse(result["legacy"])
        self.assertEqual(result["receipt"]["source_files"], receipt["source_files"])
        self.assertTrue(all(value[0] == "missing" for family in result["outcomes"].values()
                            for value in family.values()))

    def test_pre_host_v2_cannot_supply_fresh_hosted_qualification(self):
        receipt = self.historical_receipt("pre-host")
        receipt.update(configuration="dev", host={"system": "Darwin", "machine": "arm64"})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic-empty-v2.json"
            path.write_text(json.dumps(receipt))
            with self.assertRaisesRegex(ValueError, "requires the current source scope"):
                evidence.validate_memory_receipt(path, hosted=True)

    def test_pre_host_v2_rejects_invented_additional_source_identities(self):
        receipt = self.historical_receipt("pre-host")
        for name in set(owner.SOURCE_PATHS) - set(owner.PRE_HOST_SOURCE_PATHS):
            receipt["source_files"][name] = evidence.sha256((evidence.ROOT / name).read_bytes())
        receipt["source_files_after"] = dict(receipt["source_files"])
        with self.assertRaisesRegex(ValueError, "source scope"):
            evidence.memory_source_applicability(receipt, receipt["source_revision"])

    def test_pre_exec_v2_scope_remains_readable_without_invented_startup_source(self):
        receipt = self.historical_receipt("pre-exec")
        self.assertEqual(len(receipt["source_files"]), 30)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic-empty-pre-exec-v2.json"
            path.write_text(json.dumps(receipt))
            with mock.patch.object(evidence, "memory_reference_result", return_value={"status": "missing"}):
                result = evidence.validate_memory_receipt(path, target=receipt["source_revision"])
        self.assertEqual(result["contract"], "v2")
        self.assertFalse(result["legacy"])
        self.assertEqual(result["receipt"]["source_files"], receipt["source_files"])
        self.assertTrue(all(value[0] == "missing" for family in result["outcomes"].values()
                            for value in family.values()))

    def test_pre_exec_v2_cannot_supply_fresh_hosted_qualification(self):
        receipt = self.historical_receipt("pre-exec")
        receipt.update(configuration="dev", host={"system": "Darwin", "machine": "arm64"})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic-empty-pre-exec-v2.json"
            path.write_text(json.dumps(receipt))
            with self.assertRaisesRegex(ValueError, "requires the current source scope"):
                evidence.validate_memory_receipt(path, hosted=True)

    def test_pre_exec_v2_rejects_invented_startup_source_identity(self):
        receipt = self.historical_receipt("pre-exec")
        name = "tests/integration/execution_observation.py"
        receipt["source_files"][name] = evidence.sha256((evidence.ROOT / name).read_bytes())
        receipt["source_files_after"] = dict(receipt["source_files"])
        with self.assertRaisesRegex(ValueError, "source scope"):
            evidence.memory_source_applicability(receipt, receipt["source_revision"])

    def test_pre_exec_v2_source_cannot_be_downgraded_to_v1(self):
        receipt = self.historical_receipt("pre-exec")
        receipt["schema"] = owner.LEGACY_SCHEMA
        with self.assertRaisesRegex(ValueError, "requires receipt schema.*v2"):
            evidence.memory_producer_contract(receipt)

    def test_new_memory_families_require_the_exact_new_producer(self):
        current = {"source_files": owner.source_identities()}
        self.assertEqual(set(evidence.memory_families(current)), set(owner.FAMILIES))
        old = retained_receipt()
        self.assertEqual(tuple(evidence.memory_families(old)), owner.LEGACY_FAMILIES)
        self.assertEqual(len(evidence.memory_families(old)), 5)
        self.assertEqual(len(evidence.memory_families(current)), 10)

    def test_current_emitter_is_explicitly_recognized(self):
        self.assertEqual(evidence.memory_producer_contract(
            {"source_files": owner.source_identities(), "schema": owner.SCHEMA}), "v2")

    def test_current_v2_requires_each_native_recipe_identity(self):
        sources = owner.source_identities()
        added = set(owner.PRE_EXEC_SOURCE_PATHS) - set(owner.PRE_HOST_SOURCE_PATHS)
        self.assertEqual(added, {"cmake/native_target.cmake", "cmake/native_target.h.in",
                                "cmake/runtime_target.cmake", "cmake/native_archive.cmake"})
        for name in added:
            with self.subTest(source=name):
                missing = {path: identity for path, identity in sources.items() if path != name}
                receipt = {"schema": owner.SCHEMA, "source_files": missing, "source_files_after": dict(missing)}
                with self.assertRaisesRegex(ValueError, "source scope"):
                    evidence.memory_source_applicability(receipt, "HEAD")

    def test_current_v2_requires_execution_observer_startup_identity(self):
        added = set(owner.PRE_SPLIT_SOURCE_PATHS) - set(owner.PRE_EXEC_SOURCE_PATHS)
        self.assertEqual(added, {"tests/integration/execution_observation.py"})
        sources = {name: value for name, value in owner.source_identities().items() if name not in added}
        receipt = {"schema": owner.SCHEMA, "source_files": sources, "source_files_after": dict(sources)}
        with self.assertRaisesRegex(ValueError, "source scope"):
            evidence.memory_source_applicability(receipt, "HEAD")

    def test_original_v1_receipt_retains_rep_failures_and_limitations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            retained_archive().extractall(root)
            result = evidence.validate_memory_receipt(root / "managed-observations.json")
        self.assertEqual(result["contract"], "v1")
        self.assertTrue(result["legacy"])
        self.assertIn("historical-unbound", result["stage_binding"])
        self.assertEqual(result["reference"]["status"], "passed")
        self.assertEqual(result["outcomes"]["rep-progress"]["baseline"][0], "failed")
        self.assertEqual(result["outcomes"]["rep-progress"]["o2"][0], "passed")
        mismatches = result["outcomes"]["rep-progress"]["baseline"][1]
        self.assertEqual(len(mismatches), 4)
        self.assertTrue(all("guard 3" in failure["actual"] for failure in mismatches))

    def test_historical_v1_cannot_supply_fresh_hosted_qualification(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "original-v1.json"
            path.write_bytes(retained_archive().read("managed-observations.json"))
            with self.assertRaisesRegex(ValueError, "requires producer contract v2"):
                evidence.validate_memory_receipt(path, hosted=True)

    def test_v1_source_cannot_be_relabelled_as_v2(self):
        receipt = retained_receipt()
        receipt["schema"] = owner.SCHEMA
        with self.assertRaisesRegex(ValueError, "requires receipt schema.*v1"):
            evidence.memory_producer_contract(receipt)

    def test_reviewed_v2_source_cannot_be_downgraded_to_v1(self):
        sources = owner.source_identities()
        pair = tuple(sources[name] for name in ("tests/integration/memory_events.py", "tests/integration/test_process.py"))
        with mock.patch.object(evidence, "_MANAGED_V2_EMITTERS", {pair}):
            with self.assertRaisesRegex(ValueError, "requires receipt schema.*v2"):
                evidence.memory_producer_contract({"source_files": sources, "schema": owner.LEGACY_SCHEMA})

    def test_unknown_rehashed_legacy_producer_requires_review(self):
        receipt = retained_receipt()
        receipt["source_files"]["tests/integration/memory_events.py"] = "a" * 64
        with self.assertRaisesRegex(evidence.MissingEvidence, "requires review"):
            evidence.memory_producer_contract(receipt)


class NativeProducerBindings(SyntheticManagedFixture, unittest.TestCase):
    """Mock only the delegated host owner, and test this adapter's exact bindings."""

    def setUp(self):
        super().setUp()
        sys.path.insert(0, str(evidence.ROOT / "tools"))
        import host_evidence
        from ci_host import PRODUCTION
        self.revision = "a" * 40
        self.run_id = "42-1-" + self.revision
        self.receipt.update(run_id=self.run_id, source_revision=self.revision)
        label, toolchain = next(iter(PRODUCTION["dev"].items()))
        self.producer = {
            "run_id": self.run_id, "host": {"label": label, "toolchain": toolchain},
            "products": {name: {"sha256": self.receipt["tools"][name]["sha256"]}
                         for name in ("forge", "lift_contract")},
            "archives": {"libforge_runtime.a": self.receipt["tools"]["runtime"]["sha256"]},
        }
        self.inventory = {"tests": [{"name": name, "command": [
            "/synthetic/python", "-B", "/synthetic/test_process.py", "--group=" + group,
            "/synthetic/forge", "/fixtures", "/synthetic/opt", "/synthetic/llc", "/synthetic/lift_contract",
            "/synthetic/process_harness", "/synthetic/abi_harness", "/synthetic/runtime", *self.receipt["linker_argv"]]}
            for name, group in (("guest_process", "process"), ("guest_process_managed", "managed"))]}
        self.path = self.root / "memory-events.json"
        self.path.write_text(json.dumps(self.receipt))
        self.producer["process_evidence"] = {self.path.name: evidence.sha256(self.path.read_bytes())}
        patch = mock.patch.object(host_evidence, "verify", return_value={"synthetic": True})
        self.host_verify = patch.start()
        self.addCleanup(patch.stop)
        env = mock.patch.dict(os.environ, {"FORGE_TEST_RUN_ID": "42-2-" + self.revision})
        env.start()
        self.addCleanup(env.stop)
        (self.root / "required-tests.xml").write_text("<synthetic-reader-control/>")

    def verify_producer(self):
        (self.root / "producer.json").write_text(json.dumps(self.producer))
        (self.root / "inventory.json").write_text(json.dumps(self.inventory))
        return evidence.memory_hosted_producer(self.path, self.receipt, self.revision)

    def test_exact_producer_delegates_to_existing_owner(self):
        result = self.verify_producer()
        self.assertEqual(result["role"], "dev")
        self.host_verify.assert_called_once()

    def test_substituted_capture_rejects(self):
        self.path.write_text("{}")
        with self.assertRaisesRegex(ValueError, "admitted native artifact"):
            self.verify_producer()

    def test_foreign_workflow_run_rejects(self):
        self.producer["run_id"] = "43-1-" + self.revision
        with self.assertRaisesRegex(ValueError, "another run"):
            self.verify_producer()

    def test_future_attempt_rejects(self):
        self.producer["run_id"] = "42-3-" + self.revision
        with self.assertRaisesRegex(ValueError, "future attempt"):
            self.verify_producer()

    def test_capture_run_differs_from_producer(self):
        self.receipt["run_id"] = "42-2-" + self.revision
        with self.assertRaisesRegex(ValueError, "differs from its native producer"):
            self.verify_producer()

    def test_capture_source_differs_from_producer(self):
        self.receipt["source_revision"] = "b" * 40
        with self.assertRaisesRegex(ValueError, "differs from its native producer"):
            self.verify_producer()

    def test_wrong_tool_digest_rejects(self):
        self.receipt["tools"]["lift_contract"]["sha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "tested native tool"):
            self.verify_producer()

    def test_wrong_runtime_digest_rejects(self):
        self.receipt["tools"]["runtime"]["sha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "native runtime"):
            self.verify_producer()

    def test_unqualified_host_profile_rejects(self):
        self.producer["host"]["label"] = "macos-unqualified"
        with self.assertRaisesRegex(ValueError, "unqualified native allocation"):
            self.verify_producer()

    def test_different_ctest_harness_rejects(self):
        self.inventory["tests"][0]["command"][9] = "/synthetic/foreign-observer.o"
        with self.assertRaisesRegex(ValueError, "native CTest"):
            self.verify_producer()

    def test_different_ctest_linker_rejects(self):
        self.inventory["tests"][0]["command"][-1] = "-fsanitize=none"
        with self.assertRaisesRegex(ValueError, "linker differs"):
            self.verify_producer()

    def test_missing_managed_command_rejects(self):
        self.inventory["tests"].pop()
        with self.assertRaisesRegex(ValueError, "guest_process_managed"):
            self.verify_producer()

    def test_cannot_downgrade_managed_layout(self):
        self.inventory["tests"][1]["command"].pop(3)
        with self.assertRaisesRegex(ValueError, "native CTest"):
            self.verify_producer()

    def test_host_owner_failure_propagates(self):
        self.host_verify.side_effect = ValueError("synthetic failed or skipped CTest owner")
        with self.assertRaisesRegex(ValueError, "failed or skipped"):
            self.verify_producer()


class SourceAndObserverControls(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def receipt(self, name):
        path = self.directory / name
        path.write_text("{}\n")
        return path

    def test_missing_source_scope_rejects(self):
        with self.assertRaisesRegex(ValueError, "source scope"):
            evidence.memory_source_applicability({"source_files": {}, "source_files_after": {}}, "HEAD")

    def test_changed_source_during_capture_rejects(self):
        source = dict.fromkeys(owner.SOURCE_PATHS, "a" * 64)
        after = dict(source)
        after[next(iter(after))] = "b" * 64
        with self.assertRaisesRegex(ValueError, "changed during"):
            evidence.memory_source_applicability({"source_files": source, "source_files_after": after}, "HEAD")

    def test_stale_observer_invalidates_matching_execution(self):
        applicable = {"status": "changed", "reason": "Synthetic observer source changed."}
        execution = {"status": "passed", "historical_status": "passed", "reason": "Synthetic output matches."}
        result = observations.applicable_outcome(execution, applicable)
        self.assertEqual(result["status"], "stale")
        self.assertEqual(result["historical_status"], "missing")

    def test_defined_cases_never_claim_execution(self):
        cases = evidence.managed_cases()
        self.assertEqual(set(cases), {"managed/" + name for name in owner.FAMILIES})
        for case in cases.values():
            self.assertTrue(all(row["status"] == "missing" for row in case["configurations"].values()))

    def test_supplemental_projection_does_not_fill_any_native_cell(self):
        validated = {"receipt": {"configuration": "supplemental-linux", "source_revision": "a" * 40},
                     "source_applicability": {"status": "unchanged"}, "sha256": "b" * 64,
                     "producer": None, "supplemental": True, "reference": {"status": "passed"},
                     "outcomes": {name: {variant: ("passed", []) for variant in ("baseline", "o2")}
                                  for name in owner.FAMILIES}}
        path = self.receipt("synthetic-only.json")
        with mock.patch.object(evidence, "validate_memory_receipt", return_value=validated) as validate:
            cases, metadata = evidence.load_memory_cases([path])
        validate.assert_called_once()
        self.assertEqual(metadata["managed_captures"][0]["configuration"], "supplemental-linux")
        for family in owner.FAMILIES:
            self.assertTrue(all(row["status"] == "missing" for row in cases["managed/" + family]["configurations"].values()))

    @staticmethod
    def validated(preset, reference_status="passed"):
        return {"receipt": {"configuration": preset, "source_revision": "a" * 40},
                "source_applicability": {"status": "unchanged"}, "sha256": "b" * 64,
                "producer": {"run_id": "synthetic"}, "supplemental": False,
                "reference": {"status": reference_status},
                "outcomes": {name: {variant: ("passed", []) for variant in ("baseline", "o2")}
                             for name in owner.FAMILIES}}

    def test_native_label_without_hosted_owner_cannot_fill_cells(self):
        path = self.receipt("synthetic.json")
        with mock.patch.object(evidence, "validate_memory_receipt", return_value=self.validated("dev")) as validate:
            cases, metadata = evidence.load_memory_cases([path])
        validate.assert_called_once()
        self.assertTrue(metadata["incomplete"])
        self.assertEqual(metadata["managed_captures"][0]["configuration"], "dev")
        for family in owner.FAMILIES:
            self.assertTrue(all(row["status"] == "missing" for row in cases["managed/" + family]["configurations"].values()))

    def test_failed_second_reference_is_not_hidden_by_unavailable_first(self):
        captures = [self.validated("dev", "unavailable"), self.validated("sanitize", "failed")]
        paths = [self.receipt("dev.json"), self.receipt("sanitize.json")]
        with mock.patch.object(evidence, "validate_memory_receipt", side_effect=captures) as validate:
            cases, metadata = evidence.load_memory_cases(paths, hosted=True)
        self.assertEqual(validate.call_count, 2)
        self.assertTrue(metadata["incomplete"])
        self.assertEqual([item["reference"]["status"] for item in metadata["managed_captures"]], ["unavailable", "failed"])
        for family in owner.FAMILIES:
            self.assertEqual(cases["managed/" + family]["configurations"]["managed-contract-reference"]["status"], "failed")

    def test_missing_receipt_remains_missing_without_owner_execution(self):
        path = self.directory / "not-produced.json"
        with mock.patch.object(evidence, "validate_memory_receipt") as validate:
            cases, metadata = evidence.load_memory_cases([path], hosted=True)
        validate.assert_not_called()
        self.assertTrue(metadata["incomplete"])
        self.assertEqual(metadata["managed_captures"][0]["status"], "missing")
        self.assertEqual(metadata["missing_native_configurations"], ["dev", "sanitize"])
        for family in owner.FAMILIES:
            self.assertTrue(all(row["status"] == "missing" for row in cases["managed/" + family]["configurations"].values()))


class FixtureMetadataBindings(unittest.TestCase):
    """A small synthetic PE layout tests metadata binding, not guest execution."""

    def setUp(self):
        self.data = bytearray(0x400)
        self.data[:2] = b"MZ"
        struct.pack_into("<I", self.data, 0x3c, 0x80)
        self.data[0x80:0x84] = b"PE\0\0"
        struct.pack_into("<HH", self.data, 0x84, 0x8664, 1)
        struct.pack_into("<H", self.data, 0x94, 0xf0)
        optional = 0x98
        struct.pack_into("<H", self.data, optional, 0x20b)
        struct.pack_into("<I", self.data, optional + 16, 0x1000)
        struct.pack_into("<Q", self.data, optional + 24, 0x140000000)
        self.header = optional + 0xf0
        self.data[self.header:self.header + 8] = b".literal"
        struct.pack_into("<IIII", self.data, self.header + 8, 16, 0x2000, 0x200, 0x200)
        struct.pack_into("<I", self.data, self.header + 36, 0x40000040)
        self.module = {"image_base_va": "0x140000000", "entry_point_rva": "0x1000",
                       "sections": [{"name": ".literal", "rva": "0x2000", "virtual_size": 16,
                                     "raw_size": 0x200, "file_offset": 0x200, "permissions": "r--"}]}

    def test_matching_metadata_binds_to_original_bytes(self):
        evidence.memory_fixture_metadata(self.module, self.data)

    def test_forged_image_or_entry_address_rejects(self):
        for field in ("image_base_va", "entry_point_rva"):
            changed = json.loads(json.dumps(self.module))
            changed[field] = hex(int(changed[field], 16) + 1)
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "image/entry address"):
                evidence.memory_fixture_metadata(changed, self.data)

    def test_forged_section_extent_or_permissions_rejects(self):
        mutations = {"name": ".mutable", "rva": "0x2001", "virtual_size": 17,
                     "raw_size": 0x201, "file_offset": 0x201, "permissions": "rw-"}
        for field, value in mutations.items():
            changed = json.loads(json.dumps(self.module))
            changed["sections"][0][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "section extent/permissions"):
                evidence.memory_fixture_metadata(changed, self.data)

    def test_omitted_section_inventory_rejects(self):
        self.module["sections"] = []
        with self.assertRaisesRegex(ValueError, "section inventory"):
            evidence.memory_fixture_metadata(self.module, self.data)

    def test_truncated_pe_is_a_validation_error(self):
        with self.assertRaisesRegex(ValueError, "invalid managed fixture metadata"):
            evidence.memory_fixture_metadata(self.module, self.data[:0x20])

    def test_invalid_section_name_encoding_is_a_validation_error(self):
        self.data[self.header] = 0xff
        with self.assertRaisesRegex(ValueError, "invalid managed fixture metadata"):
            evidence.memory_fixture_metadata(self.module, self.data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
