#!/usr/bin/env python3
"""CPU.3c original bounded provenance and failure-independence controls."""

import copy
import json
from pathlib import Path
from pathlib import PureWindowsPath
from types import SimpleNamespace
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import pilot


def specimen(kind):
    # Test-only PE construction from the unchanged historical body inventory.
    # These synthetic containers are controls, never native evidence.
    historical = json.loads((pilot.HERE / "evidence/darwin-exe.json").read_text())
    data = bytearray(0xc00)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 0x3c, 0x80)
    data[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", data, 0x84, 0x8664, 3, 0, 0, 0, 240, 0x2022 if kind == "dll" else 0x22)
    opt = 0x98
    struct.pack_into("<H", data, opt, 0x20b)
    struct.pack_into("<I", data, opt + 16, 0 if kind == "dll" else 0x1000)
    struct.pack_into("<Q", data, opt + 24, 0x180000000 if kind == "dll" else 0x140000000)
    struct.pack_into("<I", data, opt + 108, 16)
    struct.pack_into("<II", data, opt + 112, 0x2000, 0x180)
    struct.pack_into("<II", data, opt + 112 + 24, 0x3000, 84)
    for index, (name, size, rva, raw_size, offset, flags) in enumerate((
            (b".text", 137, 0x1000, 0x200, 0x400, 0x60000020),
            (b".rdata", 0x400, 0x2000, 0x400, 0x600, 0x40000040),
            (b".pdata", 84, 0x3000, 0x200, 0xa00, 0x40000040))):
        struct.pack_into("<8sIIIIIIHHI", data, 0x188 + 40 * index, name, size, rva, raw_size, offset, 0, 0, 0, 0, flags)
    struct.pack_into("<IIHHIIIIIII", data, 0x600, 0, 0, 0, 0, 0, 1, 7, 7, 0x2040, 0x2060, 0x2080)
    name_at = 0x20a0
    for index, (name, body) in enumerate(sorted(historical["code"].items())):
        begin, end = body["rva"], body["end_rva"]
        data[0x400 + begin - 0x1000:0x400 + end - 0x1000] = bytes.fromhex(body["hex"])
        struct.pack_into("<I", data, 0x640 + 4 * index, begin)
        struct.pack_into("<I", data, 0x660 + 4 * index, name_at)
        struct.pack_into("<H", data, 0x680 + 2 * index, index)
        text = name.encode() + b"\0"
        data[0x600 + name_at - 0x2000:0x600 + name_at - 0x2000 + len(text)] = text
        name_at += len(text)
        struct.pack_into("<III", data, 0xa00 + 12 * index, begin, end, 0x2200 + 8 * index)
        data[0x800 + 8 * index] = 1
    return data


def provenance(directory):
    for kind in ("exe", "dll"):
        (directory / ("pilot." + kind)).write_bytes(specimen(kind))
    sources = {name: pilot.sha256((pilot.ROOT / name).read_bytes()) for name in pilot.INDEPENDENT_PRODUCERS}
    (directory / "coff.s").write_bytes(b".set COFF, 1\n" + (pilot.HERE / "pilot.s").read_bytes())
    (directory / "pilot.obj").write_bytes(b"test-only object; never qualification evidence")
    common = ["/test/llvm/lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0", *["/export:" + name for name in pilot.FUNCTIONS]]
    commands = [("llvm-version", ["/test/llvm/llvm-mc", "--version"]),
                ("assemble-pe", ["/test/llvm/llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj", directory / "coff.s", "-o", directory / "pilot.obj"]),
                ("link-forge-exe", [*common, "/entry:cpuq_add8", "/subsystem:console", "/out:" + str(directory / "pilot.exe"), directory / "pilot.obj"]),
                ("link-reference-dll", [*common, "/dll", "/noentry", "/out:" + str(directory / "pilot.dll"), directory / "pilot.obj"])]
    return {"schema": "forge.cpu3a-input.v2", "status": "prepared", "profile": pilot.INDEPENDENT_PROFILE,
            "catalog": pilot.catalog(), "catalog_sha256": pilot.sha256(pilot.canonical(pilot.catalog())),
            "source_revision": "1" * 40, "source_files": sources, "producer_sha256": pilot.sha256(pilot.canonical(sources)),
            "production_source_objects": {name: "2" * 40 for name in pilot.SOURCE_SCOPE},
            "committed_source": True, "dirty_source_files": [], "llvm_version": "LLVM version 23.1.5",
            "tool_sha256": {"llvm-mc": "1" * 64, "lld-link": "2" * 64},
            "commands": [{"label": label, "argv": [str(value) for value in argv], "stdin": None,
                          "status": "completed", "exit_code": 0, "stdout": "LLVM version 23.1.5" if label == "llvm-version" else "", "stderr": "", "elapsed_seconds": 0.01}
                         for label, argv in commands],
            "artifact_sha256": {path.name: pilot.sha256(path.read_bytes()) for path in directory.iterdir() if path.is_file()},
            "images": {kind: pilot.independent_image((directory / ("pilot." + kind)).read_bytes(), kind) for kind in ("exe", "dll")}}


class InputProvenance(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name).resolve()
        self.provenance = provenance(self.directory)

    def check(self, value=None):
        return pilot.validate_input_provenance(value or self.provenance, self.directory, check_sources=False)

    def test_validated_inputs_need_no_target_receipt(self):
        self.assertEqual(set(self.check()), {"exe", "dll"})
        self.assertFalse((self.directory / "target-receipt.json").exists())

    def test_forged_success_does_not_validate_bad_input(self):
        value = copy.deepcopy(self.provenance)
        value["status"] = "completed"
        with self.assertRaisesRegex(ValueError, "unavailable"):
            self.check(value)

    def test_image_change_rejects_even_with_rehashed_record(self):
        data = specimen("dll")
        data[0x400] ^= 1
        (self.directory / "pilot.dll").write_bytes(data)
        self.provenance["images"]["dll"]["sha256"] = pilot.sha256(data)
        with self.assertRaisesRegex(ValueError, "reviewed position-independent"):
            self.check()

    def test_identical_bodies_with_dependencies_are_not_equivalent(self):
        for index in (1, 5, 9, 13):
            with self.subTest(directory=index):
                data = specimen("dll")
                struct.pack_into("<II", data, 0x98 + 112 + index * 8, 0x2200, 8)
                with self.assertRaisesRegex(ValueError, "forbids imports"):
                    pilot.independent_image(data, "dll")

    def test_dll_entry_cannot_execute_hidden_code(self):
        data = specimen("dll")
        struct.pack_into("<I", data, 0x98 + 16, 0x1000)
        with self.assertRaisesRegex(ValueError, "entry identity"):
            pilot.independent_image(data, "dll")

    def test_forwarded_export_rejected(self):
        data = specimen("dll")
        struct.pack_into("<I", data, 0x640, 0x2000)
        with self.assertRaisesRegex(ValueError, "forwarded"):
            pilot.independent_image(data, "dll")

    def test_wrong_extent_rejected(self):
        data = specimen("exe")
        struct.pack_into("<I", data, 0xa04, 0x1001)
        with self.assertRaisesRegex(ValueError, "reviewed position-independent"):
            pilot.independent_image(data, "exe")

    def test_wrong_memory_permission_rejected(self):
        data = specimen("exe")
        struct.pack_into("<I", data, 0x188 + 36, 0xe0000020)
        with self.assertRaisesRegex(ValueError, "not writable"):
            pilot.independent_image(data, "exe")

    def test_context_policy_mutation_rejected(self):
        value = copy.deepcopy(self.provenance)
        value["profile"]["memory"] = "arbitrary host pointers"
        with self.assertRaisesRegex(ValueError, "context differs"):
            self.check(value)

    def test_same_byte_digest_does_not_ignore_image_base(self):
        self.provenance["images"]["dll"]["image_base"] += 4096
        with self.assertRaisesRegex(ValueError, "image/context"):
            self.check()

    def test_changed_observer_source_requires_reassessment(self):
        self.provenance["source_files"][pilot.INDEPENDENT_PRODUCERS[0]] = "f" * 64
        with self.assertRaisesRegex(ValueError, "producer digest"):
            self.check()

    def test_input_vectors_and_policy_are_bound(self):
        self.provenance["catalog"] = copy.deepcopy(self.provenance["catalog"])
        self.provenance["catalog"][0]["inputs"][0][0] = "0x1"
        self.provenance["catalog_sha256"] = pilot.sha256(pilot.canonical(self.provenance["catalog"]))
        with self.assertRaisesRegex(ValueError, "input or comparison"):
            self.check()

    def test_truncated_image_rejected(self):
        with self.assertRaisesRegex(ValueError, "container"):
            pilot.independent_image(b"MZ", "exe")

    def test_sibling_containers_must_use_same_prepared_object(self):
        self.provenance["commands"][-1]["argv"][-1] = str(self.directory / "unrelated.obj")
        with self.assertRaisesRegex(ValueError, "command binding"):
            self.check()

    def test_rehashed_generated_source_does_not_change_reviewed_profile(self):
        path = self.directory / "coff.s"
        path.write_bytes(path.read_bytes() + b"\n# changed source\n")
        self.provenance["artifact_sha256"]["coff.s"] = pilot.sha256(path.read_bytes())
        with self.assertRaisesRegex(ValueError, "generated source differs"):
            self.check()

    def test_preparation_artifact_payload_must_match_record(self):
        (self.directory / "pilot.obj").write_bytes(b"changed object")
        with self.assertRaisesRegex(ValueError, "artifact payload"):
            self.check()


class FailureIndependence(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name).resolve()
        self.inputs = self.directory / "inputs"
        self.inputs.mkdir()
        self.provenance = provenance(self.inputs)
        self.output = self.directory / "target"
        self.output.mkdir()
        self.llvm = self.directory / "llvm"
        self.llvm.mkdir()
        for tool in ("opt", "llc"):
            (self.llvm / tool).write_bytes(b"test-only tool")
        self.forge = self.directory / "forge"
        self.forge.write_bytes(b"test-only forge")
        historical = json.loads((pilot.HERE / "evidence/darwin-exe.json").read_text())
        producer = historical["forge_producer"]
        producer.update(revision="1" * 40, run_id="1-1-" + "1" * 40)
        producer["products"]["forge"]["sha256"] = pilot.sha256(self.forge.read_bytes())
        self.producer = producer
        (self.directory / "producer.json").write_text(json.dumps(producer, indent=2) + "\n")

    def capture(self, injection=None, extra_failure=None, missing_producer=False):
        receipt = {"schema": "forge.cpu3a-pilot.v2", "mode": "darwin", "status": "failed", "commands": [],
                   "source_revision": "1" * 40, "source_files": self.provenance["source_files"],
                   "producer_sha256": self.provenance["producer_sha256"],
                   "production_source_objects": copy.deepcopy(self.provenance["production_source_objects"]),
                   "committed_source": True, "dirty_source_files": [],
                   "input_sha256": pilot.sha256((json.dumps(self.provenance, indent=2) + "\n").encode()),
                   "testing_control": injection, "execution_limit_seconds": 45, "elapsed_seconds": 10,
                   "host": {"system": "Darwin", "machine": "arm64"}, "source_root": str(pilot.ROOT),
                   "output_directory": str(self.output), "input_directory": str(self.inputs), "llvm_bin": str(self.llvm),
                   "python_executable": pilot.sys.executable,
                   "reference_identity": {"backend": "unicorn-and-independent-formulas", "version": "2.1.4",
                                          "unicorn_core_version": [2, 1, 33621247],
                                          "unicorn_cpu_model_policy": "Unicorn 2.1.4 x86-64 default; no explicit CPU model override"}}
        receipt["runs"] = {backend: {case["name"]: {"status": "not-run", "reason": "not attempted", "case_sha256": pilot.sha256(pilot.canonical(case))}
                                    for case in pilot.catalog()} for backend in ("forge-baseline", "forge-o2", "unicorn")}
        for case in pilot.catalog():
            receipt["runs"]["unicorn"][case["name"]] = {"status": "completed", "case_sha256": pilot.sha256(pilot.canonical(case)),
                    "observations": len(case["inputs"]), "exit_code": 0, "stdout": pilot.raw_expected(case), "stderr": "",
                    "instruction_limit": 100, "boundary_checks": "RIP=sentinel, RSP=initial+8 on every input"}
        args = SimpleNamespace(forge=self.forge, llvm_bin=self.llvm, expected_revision="1" * 40,
                               output=self.output, input_directory=self.inputs, inject_failure=injection)
        if missing_producer:
            # Exercise an actual filesystem read failure, not a forged reason
            # string or a mocked native-command error.
            (self.directory / "producer.json").unlink()

        def command(argv, **kwargs):
            label = receipt["commands"][-1]["label"]
            if "-c" in argv and "raise SystemExit(97)" in argv:
                return subprocess.CompletedProcess(argv, 97, b"", b"")
            if extra_failure == label:
                return subprocess.CompletedProcess(argv, 9, b"", b"test-only failed command")
            if label.endswith("/execute"):
                case = next(case for case in pilot.catalog() if case["name"] == label.split("/")[1])
                return subprocess.CompletedProcess(argv, 0, pilot.raw_expected(case).encode(), b"")
            text = self.producer["host"]["compiler"] if label == "host-cxx-version" else self.producer["host"]["sdk"] if label == "host-sdk-version" else ""
            return subprocess.CompletedProcess(argv, 0, text.encode(), b"")

        with patch.object(pilot.platform, "system", return_value="Darwin"), patch.object(pilot.platform, "machine", return_value="arm64"), patch.object(pilot.subprocess, "run", side_effect=command):
            pilot.independent_targets(receipt, args, self.provenance)
        receipt["artifact_sha256"] = {}
        receipt["artifact_bytes_before_receipt"] = 0
        if not missing_producer:
            receipt["artifact_sha256"]["harness.o"] = "1" * 64
            for name in pilot.FUNCTIONS:
                receipt["artifact_sha256"][name + ".ll"] = "2" * 64
                for backend in ("forge-baseline", "forge-o2"):
                    for filename in (name + "." + backend + ".ll", name + backend + ".o", name + backend):
                        receipt["artifact_sha256"][filename] = "3" * 64
        receipt["status"] = "completed" if all(row["status"] == "completed" for rows in receipt["runs"].values() for row in rows.values()) else "failed"
        pilot.validate_independent_receipt(receipt, self.provenance)
        return receipt

    def test_actual_successful_stage_inventory(self):
        pilot.validate_independent_receipt(self.capture(), self.provenance, require_complete=True)

    def test_missing_tested_producer_preserves_reference_without_native_attempt(self):
        receipt = self.capture(missing_producer=True)
        self.assertFalse(pilot.validate_independent_receipt(receipt, self.provenance))
        self.assertEqual(receipt["target_setup"]["status"], "unavailable")
        self.assertEqual(receipt["target_setup"]["error"]["errno"], 2)
        self.assertEqual(receipt["commands"], [])
        self.assertTrue(all(row["status"] == "completed" for row in receipt["runs"]["unicorn"].values()))
        self.assertTrue(all(row["status"] == "not-run" for backend in ("forge-baseline", "forge-o2")
                            for row in receipt["runs"][backend].values()))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            pilot.validate_independent_receipt(receipt, self.provenance, require_complete=True)

    def test_missing_tested_producer_cannot_satisfy_requested_injection(self):
        receipt = self.capture("forge-baseline/cpuq_alias8/codegen", missing_producer=True)
        self.assertFalse(pilot.validate_independent_receipt(receipt, self.provenance))
        with self.assertRaisesRegex(ValueError, "control lacks|control missed"):
            pilot.validate_independence_control(receipt)

    def test_unavailable_producer_rejects_native_command_attempt(self):
        receipt = self.capture(missing_producer=True)
        receipt["commands"].append({"label": "forge-baseline/cpuq_alias8/execute"})
        with self.assertRaisesRegex(ValueError, "native command attempts"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_unavailable_producer_rejects_native_artifacts(self):
        receipt = self.capture(missing_producer=True)
        receipt["artifact_sha256"] = {"cpuq_alias8forge-baseline.o": "1" * 64}
        receipt["artifact_bytes_before_receipt"] = 100
        with self.assertRaisesRegex(ValueError, "native artifacts"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_unavailable_producer_rejects_fabricated_native_completion(self):
        receipt = self.capture(missing_producer=True)
        receipt["runs"]["forge-baseline"]["cpuq_alias8"] = copy.deepcopy(receipt["runs"]["unicorn"]["cpuq_alias8"])
        with self.assertRaisesRegex(ValueError, "actual execution|native execution observations"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_unavailable_producer_still_binds_requested_path(self):
        receipt = self.capture(missing_producer=True)
        setup = receipt["target_setup"]
        setup["producer_path"] = str(self.directory / "other-producer.json")
        setup["error"]["filename"] = setup["producer_path"]
        with self.assertRaisesRegex(ValueError, "producer path differs"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_unavailable_producer_requires_structured_read_error(self):
        receipt = self.capture(missing_producer=True)
        receipt["target_setup"]["error"]["errno"] = 13
        with self.assertRaisesRegex(ValueError, "actual read error"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_unavailable_producer_cannot_include_validated_target_identity(self):
        receipt = self.capture(missing_producer=True)
        receipt["forge_producer"] = copy.deepcopy(self.producer)
        with self.assertRaisesRegex(ValueError, "contradictory target identity"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_unavailable_producer_does_not_waive_reference_profile(self):
        receipt = self.capture(missing_producer=True)
        receipt["reference_identity"]["unicorn_core_version"] = [2, 1, 0]
        with self.assertRaisesRegex(ValueError, "core/model"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_legacy_unstructured_setup_failure_is_not_reinterpreted(self):
        receipt = self.capture(missing_producer=True)
        del receipt["target_setup"]
        with self.assertRaisesRegex(ValueError, "target tool paths missing"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_target_failure_retains_reference_and_independent_o2(self):
        receipt = self.capture("forge-baseline/cpuq_alias8/codegen")
        pilot.validate_independence_control(receipt)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            pilot.validate_independent_receipt(receipt, self.provenance, require_complete=True)

    def test_lifting_failure_retains_reference_and_no_fabricated_variants(self):
        receipt = self.capture("lift/cpuq_alias8")
        self.assertEqual(receipt["runs"]["unicorn"]["cpuq_alias8"]["status"], "completed")
        for backend in ("forge-baseline", "forge-o2"):
            self.assertEqual(receipt["runs"][backend]["cpuq_alias8"]["stage"], "lift")
        self.assertFalse(any("cpuq_alias8/execute" in command["label"] for command in receipt["commands"]))

    def test_reference_failure_does_not_erase_target_failure(self):
        receipt = self.capture("forge-baseline/cpuq_alias8/codegen")
        receipt["runs"]["unicorn"]["cpuq_alias8"].update(status="failed", stage="reference", failure="test reference failure")
        self.assertFalse(pilot.validate_independent_receipt(receipt, self.provenance))
        self.assertEqual(receipt["runs"]["forge-baseline"]["cpuq_alias8"]["stage"], "codegen")

    def test_reference_wrapper_preserves_completed_mismatching_observation(self):
        receipt = self.capture("forge-baseline/cpuq_alias8/codegen")
        targets = {backend: copy.deepcopy(receipt["runs"][backend]) for backend in ("forge-baseline", "forge-o2")}
        observations = copy.deepcopy(receipt["runs"]["unicorn"])
        identity = copy.deepcopy(receipt["reference_identity"])
        receipt["runs"]["unicorn"] = {name: {"status": "not-run", "reason": "execution stage not reached",
                "case_sha256": row["case_sha256"]} for name, row in observations.items()}
        captured = {}

        def reference(scratch, image):
            case = scratch["catalog"][0]
            name = case["name"]
            row = copy.deepcopy(observations[name])
            if name == "cpuq_add8":
                first, rest = row["stdout"].split("\n", 1)
                row["stdout"] = f"{int(first, 16) ^ 1:x}\n" + rest
                captured.update(row)
            scratch["reference_identity"] = identity
            scratch["runs"]["unicorn"] = {name: row}
            # The real comparator raises after the raw row has been captured,
            # which is the boundary formerly discarded by the wrapper.
            pilot.validate_run(case, row)

        with patch.object(pilot, "run_unicorn", side_effect=reference):
            pilot.independent_unicorn(receipt, self.provenance, self.inputs)
        row = receipt["runs"]["unicorn"]["cpuq_add8"]
        self.assertEqual(row["status"], "semantic-mismatch")
        self.assertEqual(row["stage"], "reference")
        self.assertNotIn("reason", row)
        for field in ("stdout", "stderr", "exit_code", "observations", "case_sha256", "instruction_limit", "boundary_checks"):
            self.assertEqual(row[field], captured[field])
        self.assertEqual({backend: receipt["runs"][backend] for backend in targets}, targets)
        self.assertFalse(pilot.validate_independent_receipt(receipt, self.provenance))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            pilot.validate_independent_receipt(receipt, self.provenance, require_complete=True)

    def test_failed_row_without_failed_command_rejected(self):
        receipt = self.capture()
        receipt["runs"]["forge-baseline"]["cpuq_alias8"].update(status="failed", stage="codegen", failure="fabricated")
        receipt["status"] = "failed"
        with self.assertRaisesRegex(ValueError, "no unsuccessful command"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_missing_o2_is_not_inferred_from_baseline(self):
        receipt = self.capture()
        del receipt["runs"]["forge-o2"]
        with self.assertRaisesRegex(ValueError, "configuration"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_missing_baseline_is_not_inferred_from_o2(self):
        receipt = self.capture()
        del receipt["runs"]["forge-baseline"]
        with self.assertRaisesRegex(ValueError, "configuration"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_missing_reference_rejected(self):
        receipt = self.capture()
        del receipt["runs"]["unicorn"]
        with self.assertRaisesRegex(ValueError, "configuration"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_missing_production_scope_cannot_bypass_source_applicability(self):
        receipt = self.capture()
        del receipt["production_source_objects"]["compiler"]
        with self.assertRaisesRegex(ValueError, "production source scope"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_receipt_source_cleanliness_bound_to_inputs(self):
        receipt = self.capture()
        receipt["committed_source"] = False
        with self.assertRaisesRegex(ValueError, "cleanliness"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_failed_configuration_cannot_borrow_o2_observation(self):
        receipt = self.capture("forge-baseline/cpuq_alias8/codegen")
        receipt["runs"]["forge-baseline"]["cpuq_alias8"] = copy.deepcopy(receipt["runs"]["forge-o2"]["cpuq_alias8"])
        receipt["status"] = "completed"
        with self.assertRaisesRegex(ValueError, "actual execution|incomplete/failed stages"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_wrong_variant_optimization_command_rejected(self):
        receipt = self.capture()
        command = next(command for command in receipt["commands"] if command["label"] == "forge-baseline/cpuq_alias8/verify")
        command["argv"][2] = "-passes=verify,default<O2>,verify"
        with self.assertRaisesRegex(ValueError, "arguments differ"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_failed_command_arguments_still_validated(self):
        receipt = self.capture("forge-baseline/cpuq_alias8/codegen")
        command = next(command for command in receipt["commands"] if command.get("testing_control"))
        command["argv"] = ["unrelated-program"]
        with self.assertRaisesRegex(ValueError, "arguments differ"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_control_identity_cannot_be_removed(self):
        receipt = self.capture("forge-baseline/cpuq_alias8/codegen")
        receipt["testing_control"] = None
        with self.assertRaisesRegex(ValueError, "marker"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_failed_stage_cannot_claim_different_boundary(self):
        receipt = self.capture("forge-baseline/cpuq_alias8/codegen")
        receipt["runs"]["forge-baseline"]["cpuq_alias8"]["stage"] = "execution"
        with self.assertRaisesRegex(ValueError, "stage contradicts"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_success_without_compiled_artifact_identity_rejected(self):
        receipt = self.capture()
        del receipt["artifact_sha256"]["cpuq_alias8forge-o2.o"]
        with self.assertRaisesRegex(ValueError, "artifact identity"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_reference_profile_rehash_does_not_replace_reviewed_requirements(self):
        for key, value in (("backend", "unrelated-reference"), ("version", "2.1.3"),
                           ("unicorn_core_version", [2, 1, 0]), ("unicorn_cpu_model_policy", "different CPU model")):
            with self.subTest(field=key):
                receipt = self.capture()
                receipt["reference_identity"][key] = value
                with self.assertRaisesRegex(ValueError, "backend differs|version requires|core/model"):
                    pilot.validate_independent_receipt(receipt, self.provenance)

    def test_native_producer_rehash_does_not_replace_arm64_requirement(self):
        receipt = self.capture()
        receipt["forge_producer"]["products"]["forge"]["arch"] = "x86_64"
        receipt["forge_producer_sha256"] = pilot.sha256((json.dumps(receipt["forge_producer"], indent=2) + "\n").encode())
        with self.assertRaisesRegex(ValueError, "native platform differs"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_semantic_mismatch_retains_actual_streams(self):
        receipt = self.capture()
        row = receipt["runs"]["forge-baseline"]["cpuq_alias8"]
        row.update(status="semantic-mismatch", stage="comparison", failure="test-only incorrect upper bits")
        row["stdout"] = "8000000000000000\n" + row["stdout"].split("\n", 1)[1]
        command = next(command for command in receipt["commands"] if command["label"] == "forge-baseline/cpuq_alias8/execute")
        command["stdout"] = row["stdout"]
        receipt["status"] = "failed"
        self.assertFalse(pilot.validate_independent_receipt(receipt, self.provenance))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            pilot.validate_independent_receipt(receipt, self.provenance, require_complete=True)

    def test_mismatching_execution_still_binds_its_inputs(self):
        receipt = self.capture()
        row = receipt["runs"]["forge-baseline"]["cpuq_alias8"]
        row.update(status="semantic-mismatch", stage="comparison", failure="test-only mismatch", stdout="bad\n")
        command = next(command for command in receipt["commands"] if command["label"] == "forge-baseline/cpuq_alias8/execute")
        command.update(stdout="bad\n", stdin="unrelated inputs\n")
        receipt["status"] = "failed"
        with self.assertRaisesRegex(ValueError, "execution input differs"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_failed_execution_still_binds_raw_output(self):
        receipt = self.capture(extra_failure="forge-baseline/cpuq_alias8/execute")
        row = receipt["runs"]["forge-baseline"]["cpuq_alias8"]
        row.update(exit_code=444, stdout="unrelated stream")
        with self.assertRaisesRegex(ValueError, "execution observation differs"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_completed_command_cannot_exceed_declared_execution_deadline(self):
        receipt = self.capture()
        receipt["elapsed_seconds"] = 60
        command = next(command for command in receipt["commands"] if command["label"] == "forge-baseline/cpuq_alias8/execute")
        command["elapsed_seconds"] = 46
        receipt["runs"]["forge-baseline"]["cpuq_alias8"]["elapsed_seconds"] = 46
        with self.assertRaisesRegex(ValueError, "execution limit exceeded"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_windows_reference_paths_and_raw_lf_inputs_need_no_target_receipt(self):
        root = PureWindowsPath(r"D:\a\forge\forge")
        inputs = root / "cpu3c-inputs"
        python = r"C:\hostedtoolcache\windows\Python\python.exe"
        receipt = {"schema": "forge.cpu3a-pilot.v2", "mode": "windows-reference", "status": "completed",
                   "source_revision": self.provenance["source_revision"], "source_files": self.provenance["source_files"],
                   "producer_sha256": self.provenance["producer_sha256"],
                   "production_source_objects": self.provenance["production_source_objects"], "committed_source": True,
                   "dirty_source_files": [], "input_sha256": pilot.sha256((json.dumps(self.provenance, indent=2) + "\n").encode()),
                   "host": {"system": "Windows", "machine": "AMD64", "release": "2022Server", "version": "10.0.20348"},
                   "reference_identity": {"backend": "native-windows-x64", "version": ["2022Server", "10.0.20348", "", "Multiprocessor Free"]},
                   "source_root": str(root), "input_directory": str(inputs), "output_directory": str(root / "cpu3c-windows"),
                   "python_executable": python, "execution_limit_seconds": 45, "elapsed_seconds": 1,
                   "commands": [], "runs": {"native-windows-x64": {}}, "artifact_sha256": {}, "testing_control": None}
        for case in pilot.catalog():
            name = case["name"]
            command = {"label": "native-windows-x64/" + name + "/execute", "status": "completed", "exit_code": 0,
                       "argv": [python, "-B", str(root / "docs/research/guest-instruction-qualification/pilot.py"),
                                "windows-worker", str(inputs / "pilot.dll"), name],
                       "stdin": pilot.stdin_for(case), "stdout": pilot.raw_expected(case), "stderr": "", "elapsed_seconds": 0.01}
            receipt["commands"].append(command)
            receipt["runs"]["native-windows-x64"][name] = {"status": "completed", "case_sha256": pilot.sha256(pilot.canonical(case)),
                    "observations": len(case["inputs"]), **{key: command[key] for key in ("exit_code", "stdout", "stderr", "elapsed_seconds")}}
        self.assertTrue(pilot.validate_independent_receipt(receipt, self.provenance, require_complete=True))
        # Windows receipt serialization may use CRLF. Its identity of the
        # downloaded Darwin input remains the original LF byte identity.
        restored = json.loads((json.dumps(receipt, indent=2) + "\n").replace("\n", "\r\n"))
        self.assertTrue(pilot.validate_independent_receipt(restored, self.provenance, require_complete=True))


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        sys.exit(77)  # The unchanged original pilot catalog requires int.bit_count.
    unittest.main()
