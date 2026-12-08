#!/usr/bin/env python3
"""CPU.3c original bounded provenance and failure-independence controls."""

import contextlib
import copy
import io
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


# Embedded identity from the SHA-verified macOS ARM64 LLVM 23.1.5 archive's
# lld binary (lld-link is its symlink). This is binary-derived, not retained
# hosted stdout; the surrounding command records below are synthetic controls.
EMBEDDED_LLD_VERSION = "LLD 23.1.5 (https://github.com/llvm/llvm-project 392dfff97d29b59d77e5cac6d4b6ef2585fe7117)"
EMBEDDED_LLD_SHA256 = "f5969770a63ce52e1626bdecb0bc24c14a862a698fa52e66e35754034aa7294a"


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
    # Synthetic containers exercise the frozen v2 shape with a genuinely
    # reviewed historical producer identity, never today's v3 source hashes.
    historical = json.loads((pilot.HERE / "evidence/cpu3c-run415-inputs-a1.json").read_bytes())
    for kind in ("exe", "dll"):
        (directory / ("pilot." + kind)).write_bytes(specimen(kind))
    sources = historical["source_files"]
    (directory / "coff.s").write_bytes(b".set COFF, 1\n" + (pilot.HERE / "pilot.s").read_bytes())
    (directory / "pilot.obj").write_bytes(b"test-only object; never qualification evidence")
    common = ["/test/llvm/lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0", *["/export:" + name for name in pilot.FUNCTIONS]]
    commands = [("llvm-version", ["/test/llvm/llvm-mc", "--version"]),
                ("assemble-pe", ["/test/llvm/llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj", directory / "coff.s", "-o", directory / "pilot.obj"]),
                ("link-forge-exe", [*common, "/entry:cpuq_add8", "/subsystem:console", "/out:" + str(directory / "pilot.exe"), directory / "pilot.obj"]),
                ("link-reference-dll", [*common, "/dll", "/noentry", "/out:" + str(directory / "pilot.dll"), directory / "pilot.obj"])]
    return {"schema": "forge.cpu3a-input.v2", "status": "prepared", "profile": pilot.INDEPENDENT_PROFILE,
            "catalog": pilot.catalog(), "catalog_sha256": pilot.sha256(pilot.canonical(pilot.catalog())),
            "source_revision": historical["source_revision"], "source_files": sources,
            "producer_sha256": pilot.sha256(pilot.canonical(sources)),
            "production_source_objects": historical["production_source_objects"],
            "committed_source": True, "dirty_source_files": [], "llvm_version": "LLVM version 23.1.5",
            "tool_sha256": {"llvm-mc": "1" * 64, "lld-link": "2" * 64},
            "commands": [{"label": label, "argv": [str(value) for value in argv], "stdin": None,
                          "status": "completed", "exit_code": 0, "stdout": "LLVM version 23.1.5" if label == "llvm-version" else "", "stderr": "", "elapsed_seconds": 0.01}
                         for label, argv in commands],
            "artifact_sha256": {path.name: pilot.sha256(path.read_bytes()) for path in directory.iterdir() if path.is_file()},
            "images": {kind: pilot.independent_image((directory / ("pilot." + kind)).read_bytes(), kind) for kind in ("exe", "dll")}}


def provenance_v3(directory):
    """Explicit synthetic v3 preparation, never supplemental historical evidence."""
    from applicability import INDEPENDENT_LLVM_DISTRIBUTION
    value = provenance(directory)
    value["schema"] = "forge.cpu3a-input.v3"
    sources = {name: pilot.sha256((pilot.ROOT / name).read_bytes()) for name in pilot.INDEPENDENT_PRODUCERS}
    value.update(source_revision="1" * 40, source_files=sources,
                 producer_sha256=pilot.sha256(pilot.canonical(sources)),
                 production_source_objects={name: "2" * 40 for name in pilot.SOURCE_SCOPE})
    value["llvm_distribution"] = copy.deepcopy(INDEPENDENT_LLVM_DISTRIBUTION)
    linker = copy.deepcopy(value["commands"][0])
    linker.update(label="lld-link-version", argv=["/test/llvm/lld-link", "--version"], stdout="LLD 23.1.5\n")
    value["commands"].insert(1, linker)
    return value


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
    input_provenance = staticmethod(provenance)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name).resolve()
        self.inputs = self.directory / "inputs"
        self.inputs.mkdir()
        self.provenance = self.input_provenance(self.inputs)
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
        producer.update(revision=self.provenance["source_revision"], run_id="1-1-" + self.provenance["source_revision"])
        producer["products"]["forge"]["sha256"] = pilot.sha256(self.forge.read_bytes())
        self.producer = producer
        (self.directory / "producer.json").write_text(json.dumps(producer, indent=2) + "\n")

    def capture(self, injection=None, extra_failure=None, missing_producer=False):
        receipt = {"schema": "forge.cpu3a-pilot.v2", "mode": "darwin", "status": "failed", "commands": [],
                   "source_revision": self.provenance["source_revision"], "source_files": self.provenance["source_files"],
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
        args = SimpleNamespace(forge=self.forge, llvm_bin=self.llvm, expected_revision=self.provenance["source_revision"],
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


class ToolVersionIdentity(unittest.TestCase):
    """Version-format controls never claim execution of the selected binary."""

    @staticmethod
    def command(name, stdout=None):
        return {"label": "test-only-version", "argv": ["/test/tools/" + name, "--version"],
                "stdin": None, "stdout": stdout if stdout is not None else
                ("LLD 23.1.5\n" if name == "lld-link" else "LLVM version 23.1.5\n"),
                "stderr": "", "status": "completed", "exit_code": 0, "elapsed_seconds": 0.01}

    def test_previously_supported_exact_identities_remain_valid(self):
        from applicability import independent_tool_version
        for name in ("llvm-mc", "lld-link", "opt", "llc"):
            with self.subTest(tool=name):
                self.assertEqual(independent_tool_version(name, self.command(name)), "23.1.5")
        self.assertEqual(independent_tool_version(
            "lld-link", self.command("lld-link", "LLD 23.1.5 (compatible with GNU linkers)\n")), "23.1.5")

    def test_verified_archive_embedded_lld_identity_is_valid(self):
        from applicability import INDEPENDENT_LLVM_DISTRIBUTION, independent_tool_version, validate_independent_tool
        command = self.command("lld-link", EMBEDDED_LLD_VERSION + "\n")
        self.assertEqual(independent_tool_version("lld-link", command), "23.1.5")
        validate_independent_tool("lld-link", command, EMBEDDED_LLD_SHA256, INDEPENDENT_LLVM_DISTRIBUTION)

    def test_actual_linux_queries_are_parser_evidence_only(self):
        from applicability import independent_tool_version
        investigation = json.loads((pilot.HERE / "evidence/cpu3c3-tool-version-queries.json").read_bytes())
        queries = investigation["distributions"]["linux"]["queries"]
        self.assertEqual({row["tool"] for row in queries}, {"llvm-mc", "lld-link", "opt", "llc"})
        for command in queries:
            with self.subTest(tool=command["tool"]):
                self.assertEqual((command["status"], command["exit_code"], command["stderr"]), ("completed", 0, ""))
                self.assertEqual(independent_tool_version(command["tool"], command), "23.1.5")
        lld = next(row for row in queries if row["tool"] == "lld-link")
        self.assertEqual(lld["stdout"], EMBEDDED_LLD_VERSION + "\n")

    def test_retained_run415_assembler_query_format_remains_valid(self):
        from applicability import independent_tool_version
        inputs = json.loads((pilot.HERE / "evidence/cpu3c-run415-inputs-a1.json").read_bytes())
        command = next(row for row in inputs["commands"] if row["label"] == "llvm-version")
        self.assertEqual(independent_tool_version("llvm-mc", command), "23.1.5")

    def test_unavailable_macos_queries_are_not_successful_version_evidence(self):
        from applicability import independent_tool_version
        investigation = json.loads((pilot.HERE / "evidence/cpu3c3-tool-version-queries.json").read_bytes())
        for command in investigation["distributions"]["macos"]["queries"]:
            with self.subTest(tool=command["tool"]):
                self.assertEqual(command["status"], "unavailable")
                self.assertEqual(command["error"]["errno"], 8)
                with self.assertRaisesRegex(ValueError, "identity query did not complete"):
                    independent_tool_version(command["tool"], command)

    def test_release_token_is_exact_with_or_without_repository_metadata(self):
        from applicability import independent_tool_version
        for name in ("llvm-mc", "lld-link", "opt", "llc"):
            original = self.command(name)
            for version in ("23.1.50", "23.1.4", "24.0.0"):
                command = dict(original, stdout=original["stdout"].replace("23.1.5", version, 1))
                with self.subTest(tool=name, version=version), self.assertRaisesRegex(ValueError, "version requires 23.1.5"):
                    independent_tool_version(name, command)
        for version in ("23.1.50", "23.1.4", "24.0.0"):
            with self.subTest(metadata_version=version), self.assertRaisesRegex(ValueError, "version requires 23.1.5"):
                independent_tool_version("lld-link", self.command(
                    "lld-link", EMBEDDED_LLD_VERSION.replace("23.1.5", version, 1) + "\n"))

    def test_unrelated_metadata_cannot_supply_the_release(self):
        from applicability import independent_tool_version
        for name in ("llvm-mc", "lld-link", "opt", "llc"):
            prefix = "LLD" if name == "lld-link" else "LLVM version"
            for stdout in ("Build metadata: 23.1.5\n", "source/release/23.1.5\n",
                           prefix + " 24.0.0\nBuild metadata: 23.1.5\n"):
                with self.subTest(tool=name, stdout=stdout), self.assertRaisesRegex(ValueError, "version requires 23.1.5"):
                    independent_tool_version(name, self.command(name, stdout))

    def test_missing_malformed_and_ambiguous_identity_lines_are_rejected(self):
        from applicability import independent_tool_version
        for name in ("llvm-mc", "lld-link", "opt", "llc"):
            valid = self.command(name)["stdout"]
            prefix = "LLD" if name == "lld-link" else "LLVM version"
            for stdout in ("", "Optimized build.\n", prefix + "\n", valid + valid,
                           valid + prefix + " 24.0.0\n", prefix + " 24.0.0\n" + valid,
                           valid + prefix + " 24.0.0 unrecognized metadata\n"):
                with self.subTest(tool=name, stdout=stdout), self.assertRaisesRegex(ValueError, "version requires 23.1.5"):
                    independent_tool_version(name, self.command(name, stdout))
        for stdout in (EMBEDDED_LLD_VERSION + "\nLLD 23.1.5\n",
                       "unrelated header\n" + EMBEDDED_LLD_VERSION + "\n",
                       "LLD 23.1.5 (compatible with GNU linkers) LLD 24.0.0)",
                       "LLD 23.1.5 (compatible with GNU linkers; LLD 24.0.0)",
                       EMBEDDED_LLD_VERSION.replace("https://github.com/llvm/llvm-project", "https://example.invalid/vendor")):
            with self.subTest(lld_metadata=stdout), self.assertRaisesRegex(ValueError, "version requires 23.1.5"):
                independent_tool_version("lld-link", self.command("lld-link", stdout))

    def test_successful_query_is_required_even_when_identity_text_matches(self):
        from applicability import independent_tool_version
        original = self.command("lld-link", EMBEDDED_LLD_VERSION + "\n")
        for changes in ({"status": "failed", "exit_code": 9}, {"status": "timeout", "exit_code": None},
                        {"status": "unavailable", "exit_code": None}, {"exit_code": 9},
                        {"stdin": "unexpected"}, {"stderr": "query warning"}):
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "identity query did not complete"):
                independent_tool_version("lld-link", dict(original, **changes))

    def test_supported_format_does_not_waive_archive_identity(self):
        from applicability import INDEPENDENT_LLVM_DISTRIBUTION, validate_independent_tool
        command = self.command("lld-link", EMBEDDED_LLD_VERSION + "\n")
        for field, value in (("sha256", "0" * 64), ("version", "24.0.0"), ("archive", "unrelated-archive.tar.zst")):
            distribution = dict(INDEPENDENT_LLVM_DISTRIBUTION, **{field: value})
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "provisioned LLVM distribution differs"):
                validate_independent_tool("lld-link", command, EMBEDDED_LLD_SHA256, distribution)

    def test_supported_format_does_not_waive_selected_executable(self):
        from applicability import independent_tool_version
        original = self.command("lld-link", EMBEDDED_LLD_VERSION + "\n")
        for argv in (["/test/tools/llvm-mc", "--version"], ["lld-link", "--version"],
                     ["/test/tools/lld-link", "--help"]):
            with self.subTest(argv=argv), self.assertRaisesRegex(ValueError, "version command differs"):
                independent_tool_version("lld-link", dict(original, argv=argv))


class NativePrerequisites(unittest.TestCase):
    """Hermetic v3 operations and commands; synthetic streams are controls only."""

    input_provenance = staticmethod(provenance_v3)

    def setUp(self):
        FailureIndependence.setUp(self)

    def capture(self, injection=None, missing_producer=False, command_failure=None,
                command_timeout=None, command_unavailable=None, command_outputs=None,
                distribution=None, validate=True):
        from applicability import LLVM_ARCHIVE_SHA256
        for path in self.output.iterdir():
            path.unlink()
        if missing_producer:
            (self.directory / "producer.json").unlink()
        receipt = {"schema": "forge.cpu3a-pilot.v3", "mode": "darwin", "status": "failed", "commands": [],
                   "source_revision": self.provenance["source_revision"], "source_files": self.provenance["source_files"],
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
        receipt["runs"] = {backend: {case["name"]: {"status": "not-run", "reason": "not attempted",
                                  "case_sha256": pilot.sha256(pilot.canonical(case))} for case in pilot.catalog()}
                           for backend in ("forge-baseline", "forge-o2", "unicorn")}
        for case in pilot.catalog():
            receipt["runs"]["unicorn"][case["name"]] = {"status": "completed", "case_sha256": pilot.sha256(pilot.canonical(case)),
                    "observations": len(case["inputs"]), "exit_code": 0, "stdout": pilot.raw_expected(case), "stderr": "",
                    "instruction_limit": 100, "boundary_checks": "RIP=sentinel, RSP=initial+8 on every input"}
        args = SimpleNamespace(forge=self.forge, llvm_bin=self.llvm, expected_revision=self.provenance["source_revision"],
                               output=self.output, input_directory=self.inputs, inject_failure=injection)

        def command(argv, **kwargs):
            label = receipt["commands"][-1]["label"]
            if command_timeout == label:
                raise subprocess.TimeoutExpired(argv, 45, output=b"test-only partial output", stderr=b"test-only timeout")
            if command_unavailable == label:
                raise FileNotFoundError(2, "test-only unavailable command", argv[0])
            if command_failure == label or label == injection:
                return subprocess.CompletedProcess(argv, 97 if label == injection else 9, b"", b"test-only failed command")
            if label.endswith("/execute"):
                case = next(case for case in pilot.catalog() if case["name"] == label.split("/")[1])
                return subprocess.CompletedProcess(argv, 0, pilot.raw_expected(case).encode(), b"")
            text = "LLVM version 23.1.5\n" if label in ("target-opt-version", "target-llc-version") else \
                   self.producer["host"]["compiler"] if label == "host-cxx-version" else \
                   self.producer["host"]["sdk"] if label == "host-sdk-version" else ""
            text = (command_outputs or {}).get(label, text)
            if "-o" in argv:
                Path(argv[argv.index("-o") + 1]).write_bytes(("test-only generated " + label).encode())
            elif "--output" in argv:
                Path(argv[argv.index("--output") + 1]).write_bytes(("test-only generated " + label).encode())
            return subprocess.CompletedProcess(argv, 0, text.encode(), b"")

        with patch.object(pilot.platform, "system", return_value="Darwin"), \
             patch.object(pilot.platform, "machine", return_value="arm64"), \
             patch.dict(pilot.os.environ, {"FORGE_LLVM_SHA256": distribution or LLVM_ARCHIVE_SHA256}), \
             patch.object(pilot.subprocess, "run", side_effect=command):
            pilot.independent_targets(receipt, args, self.provenance)
        receipt["artifact_sha256"] = {path.name: pilot.sha256(path.read_bytes()) for path in self.output.iterdir()}
        receipt["artifact_bytes_before_receipt"] = sum(path.stat().st_size for path in self.output.iterdir())
        receipt["status"] = "completed" if all(row["status"] == "completed" for rows in receipt["runs"].values() for row in rows.values()) else "failed"
        if validate:
            pilot.validate_independent_receipt(receipt, self.provenance, artifact_directory=self.output)
        return receipt

    def check_incomplete(self, receipt, stage, status):
        self.assertFalse(pilot.validate_independent_receipt(receipt, self.provenance, artifact_directory=self.output))
        self.assertEqual((receipt["target_setup"]["stage"], receipt["target_setup"]["status"]), (stage, status))
        self.assertEqual(sum(row["observations"] for row in receipt["runs"]["unicorn"].values()), 464)
        self.assertTrue(all(row["status"] == "not-run" for backend in ("forge-baseline", "forge-o2") for row in receipt["runs"][backend].values()))
        with self.assertRaisesRegex(ValueError, "incomplete independent"):
            pilot.validate_independent_receipt(receipt, self.provenance, require_complete=True)

    def test_v3_preparation_binds_independent_linker_version(self):
        pilot.validate_input_provenance(self.provenance, self.inputs, check_sources=False)
        for version in ("LLD 23.1.50", "LLD 22.1.5", "LLVM version 23.1.5"):
            value = copy.deepcopy(self.provenance)
            value["commands"][1]["stdout"] = version
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, "lld-link version requires"):
                pilot.validate_input_provenance(value, self.inputs, check_sources=False)

    def test_preparation_accepts_verified_archive_embedded_lld_identity(self):
        value = copy.deepcopy(self.provenance)
        value["commands"][1]["stdout"] = EMBEDDED_LLD_VERSION + "\n"
        value["tool_sha256"]["lld-link"] = EMBEDDED_LLD_SHA256
        pilot.validate_input_provenance(value, self.inputs, check_sources=False)

    def test_actual_linux_version_formats_do_not_qualify_a_darwin_toolchain(self):
        investigation = json.loads((pilot.HERE / "evidence/cpu3c3-tool-version-queries.json").read_bytes())
        linux = investigation["distributions"]["linux"]
        outputs = {"target-" + row["tool"] + "-version": row["stdout"] for row in linux["queries"]
                   if row["tool"] in ("opt", "llc")}
        receipt = self.capture(command_outputs=outputs, distribution=linux["archive_inventory"]["archive_sha256"])
        self.check_incomplete(receipt, "opt-identity", "incompatible")
        self.assertIn("provisioned LLVM distribution differs", receipt["target_setup"]["failure"])

    def test_v3_preparation_requires_observed_distribution(self):
        value = copy.deepcopy(self.provenance)
        value["llvm_distribution"]["sha256"] = "9" * 64
        with self.assertRaisesRegex(ValueError, "provisioned LLVM distribution"):
            pilot.validate_input_provenance(value, self.inputs, check_sources=False)

    def test_relabeling_v2_cannot_invent_v3_queries(self):
        value = provenance(self.inputs)
        value["schema"] = "forge.cpu3a-input.v3"
        with self.assertRaisesRegex(ValueError, "producer contract v2"):
            pilot.validate_input_provenance(value, self.inputs, check_sources=False)

    def test_complete_native_prerequisites_and_different_installation_paths(self):
        receipt = self.capture()
        self.assertTrue(pilot.validate_independent_receipt(receipt, self.provenance, require_complete=True, artifact_directory=self.output))
        self.assertNotEqual(Path(self.provenance["commands"][0]["argv"][0]).parent, self.llvm)
        self.assertEqual(receipt["target_setup"]["status"], "completed")
        self.assertTrue(all(receipt["runs"][backend]["cpuq_alias8"]["status"] == "completed"
                            for backend in ("forge-baseline", "forge-o2", "unicorn")))

    def test_missing_native_files_preserve_reference(self):
        for name, path in (("producer", self.directory / "producer.json"), ("forge", self.forge),
                           ("opt", self.llvm / "opt"), ("llc", self.llvm / "llc")):
            raw = path.read_bytes()
            try:
                path.unlink()
                with self.subTest(file=name):
                    receipt = self.capture()
                    self.check_incomplete(receipt, name + "-read", "unavailable")
                    self.assertEqual(receipt["target_setup"]["steps"][-1]["error"]["type"], "FileNotFoundError")
            finally:
                path.write_bytes(raw)

    def test_malformed_producer_is_revalidated_from_actual_bytes(self):
        path = self.directory / "producer.json"
        for data, stage in ((b"{not JSON", "producer-parse"), (b"\xff", "producer-parse"),
                            (b'{"role":"dev","role":"sanitize"}', "producer-parse"), (b"[]", "producer-identity")):
            path.write_bytes(data)
            with self.subTest(data=data):
                self.check_incomplete(self.capture(), stage, "incompatible")

    def test_incompatible_producer_keeps_reference(self):
        producer = copy.deepcopy(self.producer)
        producer["role"] = "sanitize"
        (self.directory / "producer.json").write_text(json.dumps(producer))
        self.check_incomplete(self.capture(), "producer-identity", "incompatible")

    def test_forge_mismatch_keeps_reference(self):
        self.forge.write_bytes(b"untested replacement Forge")
        self.check_incomplete(self.capture(), "forge-identity", "incompatible")

    def test_incompatible_actual_target_versions_keep_reference(self):
        for name in ("opt", "llc"):
            with self.subTest(tool=name):
                self.check_incomplete(self.capture(command_outputs={"target-" + name + "-version": "LLVM version 22.1.5\n"}),
                                      name + "-identity", "incompatible")

    def test_rehashed_wrong_target_version_cannot_validate_native_success(self):
        for name in ("opt", "llc"):
            receipt = self.capture()
            next(row for row in receipt["commands"] if row["label"] == "target-" + name + "-version")["stdout"] = "LLVM version 23.1.50\n"
            receipt["tool_sha256"][name] = "f" * 64
            next(row for row in receipt["target_setup"]["steps"] if row["name"] == name + "-read")["sha256"] = "f" * 64
            with self.subTest(tool=name), self.assertRaisesRegex(ValueError, "identity failure differs"):
                pilot.validate_independent_receipt(receipt, self.provenance)

    def test_missing_tool_identity_rejects_native_success(self):
        receipt = self.capture()
        del receipt["tool_sha256"]["opt"]
        with self.assertRaisesRegex(ValueError, "identities differ from actual prerequisites"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_command_failures_preserve_actual_prerequisite_and_reference(self):
        for label in ("target-opt-version", "target-llc-version", "host-cxx-version", "host-sdk-version", "compile-target-harness"):
            with self.subTest(command=label):
                self.check_incomplete(self.capture(command_failure=label), label, "failed")

    def test_identity_query_timeout_and_launch_error_keep_reference(self):
        self.check_incomplete(self.capture(command_timeout="target-opt-version"), "target-opt-version", "timeout")
        self.check_incomplete(self.capture(command_unavailable="target-llc-version"), "target-llc-version", "unavailable")

    def test_harness_timeout_keeps_reference_and_no_native_cases(self):
        self.check_incomplete(self.capture(command_timeout="compile-target-harness"), "compile-target-harness", "timeout")

    def test_compiler_and_sdk_incompatibilities_keep_reference(self):
        for label, output, stage in (("host-cxx-version", "incompatible compiler", "host-cxx-identity"),
                                     ("host-sdk-version", "99.1", "host-sdk-identity")):
            with self.subTest(identity=label):
                self.check_incomplete(self.capture(command_outputs={label: output}), stage, "incompatible")

    def test_target_distribution_mismatch_keeps_reference(self):
        self.check_incomplete(self.capture(distribution="f" * 64), "opt-identity", "incompatible")

    def test_failed_setup_rejects_native_execution_claim(self):
        receipt = self.capture(command_failure="host-cxx-version")
        receipt["runs"]["forge-baseline"]["cpuq_alias8"] = copy.deepcopy(receipt["runs"]["unicorn"]["cpuq_alias8"])
        with self.assertRaises(ValueError):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_failed_setup_rejects_downstream_command(self):
        receipt = self.capture(command_failure="host-sdk-version")
        receipt["commands"].append({"label": "lift/cpuq_add8"})
        with self.assertRaisesRegex(ValueError, "commands bypassed"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_failed_harness_partial_artifact_requires_a_valid_digest(self):
        receipt = self.capture(command_failure="compile-target-harness")
        receipt["artifact_sha256"]["harness.o"] = "not-a-digest"
        receipt["artifact_bytes_before_receipt"] = 4
        with self.assertRaisesRegex(ValueError, "invalid artifact identity"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_failed_setup_requires_operation_evidence(self):
        receipt = self.capture(missing_producer=True)
        del receipt["target_setup"]["steps"][0]["error"]
        with self.assertRaisesRegex(ValueError, "failed native read lacks"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_failed_setup_does_not_waive_reference_profile(self):
        receipt = self.capture(command_failure="compile-target-harness")
        receipt["reference_identity"]["unicorn_core_version"] = [9, 9, 9]
        with self.assertRaisesRegex(ValueError, "Unicorn core/model"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_failed_setup_requires_previous_successful_identities(self):
        receipt = self.capture(command_failure="compile-target-harness")
        next(row for row in receipt["commands"] if row["label"] == "target-opt-version")["stdout"] = "LLVM version 22.1.5\n"
        with self.assertRaisesRegex(ValueError, "identity failure differs"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_claimed_parse_failure_must_reproduce_from_retained_bytes(self):
        path = self.directory / "producer.json"
        original = path.read_bytes()
        path.write_bytes(b"{not JSON")
        receipt = self.capture()
        read = receipt["target_setup"]["steps"][0]
        read.update(content_hex=original.hex(), sha256=pilot.sha256(original), size_bytes=len(original))
        with self.assertRaisesRegex(ValueError, "failed native identity contradicts"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_claimed_identity_failure_must_reproduce_from_actual_query(self):
        receipt = self.capture(command_outputs={"target-opt-version": "LLVM version 22.1.5\n"})
        receipt["commands"][-1]["stdout"] = "LLVM version 23.1.5\n"
        with self.assertRaisesRegex(ValueError, "failed native identity contradicts"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_failed_query_requires_timeout_or_launch_exception_evidence(self):
        for keyword in ("command_timeout", "command_unavailable"):
            receipt = self.capture(**{keyword: "host-cxx-version"})
            del receipt["commands"][-1]["error"]
            with self.subTest(failure=keyword), self.assertRaises(ValueError):
                pilot.validate_independent_receipt(receipt, self.provenance)

    def test_unbound_target_executable_is_rejected(self):
        for suffix in ("/verify", "/codegen"):
            receipt = self.capture()
            next(row for row in receipt["commands"] if row["label"].endswith(suffix))["argv"][0] = "/unbound/tool"
            with self.subTest(stage=suffix), self.assertRaisesRegex(ValueError, "command arguments differ"):
                pilot.validate_independent_receipt(receipt, self.provenance)

    def test_tool_version_query_must_name_the_consumed_tool(self):
        receipt = self.capture()
        next(row for row in receipt["commands"] if row["label"] == "target-opt-version")["argv"][0] = "/unbound/opt"
        with self.assertRaisesRegex(ValueError, "command arguments differ"):
            pilot.validate_independent_receipt(receipt, self.provenance)

    def test_baseline_and_o2_pipeline_substitution_is_rejected(self):
        for stage, replacement in (("/verify", "-passes=verify,default<O2>,verify"), ("/optimize", "-passes=verify")):
            receipt = self.capture()
            next(row for row in receipt["commands"] if row["label"].endswith(stage))["argv"][2] = replacement
            with self.subTest(stage=stage), self.assertRaisesRegex(ValueError, "command arguments differ"):
                pilot.validate_independent_receipt(receipt, self.provenance)

    def test_deliberate_native_failure_preserves_o2_and_reference(self):
        receipt = self.capture(injection="forge-baseline/cpuq_alias8/codegen")
        pilot.validate_independence_control(receipt)
        self.assertEqual(receipt["runs"]["forge-baseline"]["cpuq_alias8"]["status"], "failed")
        self.assertEqual(receipt["runs"]["forge-o2"]["cpuq_alias8"]["status"], "completed")
        with self.assertRaisesRegex(ValueError, "incomplete independent"):
            pilot.validate_independent_receipt(receipt, self.provenance, require_complete=True)

    def test_unreached_injection_cannot_satisfy_control(self):
        receipt = self.capture(injection="forge-baseline/cpuq_alias8/codegen", command_failure="host-cxx-version")
        self.check_incomplete(receipt, "host-cxx-version", "failed")
        with self.assertRaisesRegex(ValueError, "independent control lacks"):
            pilot.validate_independence_control(receipt)


class ProducerContractApplicability(unittest.TestCase):
    """Real committed source identities with synthetic native execution only."""

    def setUp(self):
        self.native = NativePrerequisites("test_complete_native_prerequisites_and_different_installation_paths")
        self.native.setUp()
        self.addCleanup(self.native.doCleanups)
        self.repository = self.native.directory / "producer-sources"
        self.repository.mkdir()
        for name in pilot.INDEPENDENT_PRODUCERS:
            path = self.repository / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((pilot.ROOT / name).read_bytes())
        for name in pilot.SOURCE_SCOPE:
            path = self.repository / name
            if path.exists():
                continue
            if "." in path.name:
                path.write_text("Synthetic producer-contract source scope; never a build.\n")
            else:
                path.mkdir(parents=True)
                (path / "scope.txt").write_text("Synthetic source identity for this control.\n")
        self.git("init", "--quiet")
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Synthetic committed producer sources")
        baseline = self.git("rev-parse", "HEAD")
        # Route the existing History owner to real test Git objects. Resolver,
        # source verification and public validation verdicts are never mocked.
        for name, value in (("ROOT", self.repository), ("BASELINE", baseline)):
            patched = patch.object(pilot, name, value)
            patched.start()
            self.addCleanup(patched.stop)
        self.bind_revision()

    def git(self, *arguments):
        return subprocess.check_output(
            ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
             "-c", "user.name=Producer contract control", "-c", "user.email=control@example.invalid", *arguments],
            cwd=self.repository, stderr=subprocess.PIPE, text=True).strip()

    def bind_revision(self):
        history = pilot.History(self.repository)
        revision = history.commit("HEAD")
        sources = {name: pilot.sha256(history.read(revision, name)) for name in pilot.INDEPENDENT_PRODUCERS}
        self.native.provenance.update(
            source_revision=revision, source_files=sources, producer_sha256=pilot.sha256(pilot.canonical(sources)),
            production_source_objects={name: history.object_id(revision, name) for name in pilot.SOURCE_SCOPE})
        self.native.producer.update(revision=revision, run_id="1-1-" + revision)
        (self.native.directory / "producer.json").write_text(json.dumps(self.native.producer, indent=2) + "\n")

    def capture(self):
        pilot.validate_input_provenance(self.native.provenance, self.native.inputs)
        return self.native.capture()

    @staticmethod
    def rehash(inputs, receipt):
        inputs["producer_sha256"] = pilot.sha256(pilot.canonical(inputs["source_files"]))
        receipt["producer_sha256"] = pilot.sha256(pilot.canonical(receipt["source_files"]))
        receipt["input_sha256"] = pilot.sha256((json.dumps(inputs, indent=2) + "\n").encode())
        receipt["forge_producer_sha256"] = pilot.sha256((json.dumps(receipt["forge_producer"], indent=2) + "\n").encode())

    @classmethod
    def downgrade(cls, inputs, receipt):
        inputs, receipt = copy.deepcopy(inputs), copy.deepcopy(receipt)
        inputs["schema"] = "forge.cpu3a-input.v2"
        inputs.pop("llvm_distribution")
        inputs["commands"] = [row for row in inputs["commands"] if row["label"] != "lld-link-version"]
        receipt["schema"] = "forge.cpu3a-pilot.v2"
        receipt.pop("target_setup")
        receipt.pop("llvm_distribution")
        receipt["commands"] = [row for row in receipt["commands"]
                               if row["label"] not in ("target-opt-version", "target-llc-version")]
        cls.rehash(inputs, receipt)
        return inputs, receipt

    def assert_public_downgrade_rejected(self, inputs, receipt):
        from execution_evidence import validate_independent_execution
        for check_sources in (False, True):
            with self.subTest(source_check=check_sources), self.assertRaisesRegex(ValueError, "producer contract v3"):
                pilot.validate_input_provenance(inputs, self.native.inputs, check_sources=check_sources)
        with self.assertRaisesRegex(ValueError, "producer contract v3"):
            pilot.validate_independent_receipt(receipt, inputs, require_complete=True, artifact_directory=self.native.output)
        with self.assertRaisesRegex(ValueError, "producer contract v3"):
            validate_independent_execution(receipt, inputs)

    def test_current_producer_rejects_each_schema_downgrade(self):
        original = self.capture()
        for input_version, receipt_version in (("v2", "v3"), ("v3", "v2"), ("v2", "v2")):
            with self.subTest(inputs=input_version, receipt=receipt_version):
                inputs, receipt = copy.deepcopy(self.native.provenance), copy.deepcopy(original)
                inputs["schema"] = "forge.cpu3a-input." + input_version
                receipt["schema"] = "forge.cpu3a-pilot." + receipt_version
                self.rehash(inputs, receipt)
                with self.assertRaisesRegex(ValueError, "producer contract v3"):
                    pilot.validate_independent_receipt(receipt, inputs, artifact_directory=self.native.output)

    def test_stripped_rehashed_downgrade_passes_legacy_but_public_owner_rejects(self):
        from execution_evidence import _validate_independent_execution_v2
        original = self.capture()
        inputs, receipt = self.downgrade(self.native.provenance, original)
        for field in ("source_revision", "source_files", "production_source_objects"):
            self.assertEqual(inputs[field], self.native.provenance[field])
            self.assertEqual(receipt[field], original[field])
        self.assertEqual(receipt["runs"], original["runs"])
        self.assertEqual(receipt["artifact_sha256"], original["artifact_sha256"])
        self.assertNotEqual(receipt["input_sha256"], original["input_sha256"])
        for name, digest in receipt["artifact_sha256"].items():
            self.assertEqual(pilot.sha256((self.native.output / name).read_bytes()), digest)
        # The isolated old structural owner accepts this exact command and
        # artifact history. The public boundary must reject its producer's
        # attempt to select that weaker contract, before version dispatch.
        _validate_independent_execution_v2(receipt, inputs)
        self.assert_public_downgrade_rejected(inputs, receipt)

    def test_incompatible_actual_optimizer_cannot_use_the_historical_path(self):
        from execution_evidence import _validate_independent_execution_v2
        receipt = self.capture()
        tool = self.native.llvm / "opt"
        tool.write_bytes(b"test-only incompatible LLVM 24 optimizer; never execution evidence")
        receipt["tool_sha256"]["opt"] = pilot.sha256(tool.read_bytes())
        read = next(row for row in receipt["target_setup"]["steps"] if row["name"] == "opt-read")
        read.update(sha256=receipt["tool_sha256"]["opt"], size_bytes=tool.stat().st_size)
        query = next(row for row in receipt["commands"] if row["label"] == "target-opt-version")
        query["stdout"] = "LLVM version 24.0.0\n"
        with self.assertRaisesRegex(ValueError, "native identity failure differs"):
            pilot.validate_independent_receipt(receipt, self.native.provenance, artifact_directory=self.native.output)
        inputs, downgraded = self.downgrade(self.native.provenance, receipt)
        self.assertEqual(downgraded["tool_sha256"]["opt"], pilot.sha256(tool.read_bytes()))
        _validate_independent_execution_v2(downgraded, inputs)
        self.assert_public_downgrade_rejected(inputs, downgraded)

    def test_later_revision_with_unchanged_contract_sources_is_eligible(self):
        from applicability import independent_producer_contract
        self.capture()
        original = copy.deepcopy(self.native.provenance)
        self.git("commit", "--quiet", "--allow-empty", "-m", "Later revision with unchanged producer sources")
        self.bind_revision()
        self.assertNotEqual(self.native.provenance["source_revision"], original["source_revision"])
        self.assertEqual(self.native.provenance["source_files"], original["source_files"])
        self.assertEqual(independent_producer_contract(self.native.provenance), "v3")
        receipt = self.capture()
        self.assertTrue(pilot.validate_independent_receipt(receipt, self.native.provenance, require_complete=True,
                                                         artifact_directory=self.native.output))

    def test_unknown_committed_producer_is_not_a_legacy_fallback(self):
        from applicability import independent_producer_contract
        self.capture()
        path = self.repository / "docs/research/guest-instruction-qualification/pilot.py"
        path.write_bytes(path.read_bytes() + b"\n# Unreviewed test-only producer change.\n")
        self.git("add", str(path.relative_to(self.repository)))
        self.git("commit", "--quiet", "-m", "Unrecognized producer control")
        self.bind_revision()
        for version in ("v2", "v3"):
            inputs = copy.deepcopy(self.native.provenance)
            inputs["schema"] = "forge.cpu3a-input." + version
            with self.subTest(version=version), self.assertRaisesRegex(pilot.MissingEvidence, "producer contract"):
                independent_producer_contract(inputs)
            with self.subTest(public_version=version), self.assertRaisesRegex(pilot.MissingEvidence, "producer contract"):
                pilot.validate_input_provenance(inputs, self.native.inputs)

    def test_historical_pilot_hash_cannot_replace_the_complete_v2_producer_identity(self):
        from applicability import independent_producer_contract
        historical = json.loads((pilot.HERE / "evidence/cpu3c-run415-inputs-a1.json").read_bytes())
        inputs = copy.deepcopy(self.native.provenance)
        name = "docs/research/guest-instruction-qualification/pilot.py"
        inputs["schema"] = "forge.cpu3a-input.v2"
        inputs["source_files"][name] = historical["source_files"][name]
        inputs["producer_sha256"] = pilot.sha256(pilot.canonical(inputs["source_files"]))
        with self.assertRaisesRegex(pilot.MissingEvidence, "producer contract"):
            independent_producer_contract(inputs)
        with self.assertRaisesRegex(pilot.MissingEvidence, "producer contract"):
            pilot.validate_input_provenance(inputs, self.native.inputs, check_sources=False)


class FailedPreparationDiagnostics(unittest.TestCase):
    """Actual capture publication boundaries with synthetic version processes."""

    def setUp(self):
        self.sources = ProducerContractApplicability("test_later_revision_with_unchanged_contract_sources_is_eligible")
        self.sources.setUp()
        self.addCleanup(self.sources.doCleanups)
        self.directory = self.sources.native.directory
        self.llvm = self.directory / "preparation-tools"
        self.llvm.mkdir()
        for name in ("llvm-mc", "lld-link"):
            (self.llvm / name).write_bytes(("test-only selected " + name + "; never a native producer").encode())
        self.capture_count = 0

    def capture(self, versions=None, failed_query=None, archive=None):
        from applicability import LLVM_ARCHIVE_SHA256
        self.capture_count += 1
        output = self.directory / ("failed-preparation-" + str(self.capture_count))
        args = SimpleNamespace(mode="prepare", output=output, input_directory=None, forge=None, llvm_bin=self.llvm,
                               expected_revision=self.sources.native.provenance["source_revision"],
                               allow_dirty=False, inject_failure=None)
        real_run = subprocess.run
        streams = {"llvm-mc": "LLVM version 23.1.5\n", "lld-link": EMBEDDED_LLD_VERSION + "\n", **(versions or {})}

        def command(argv, **kwargs):
            # Source verification uses the real temporary committed Git tree;
            # only these selected version processes are simulated.
            if argv[0] == "git":
                return real_run(argv, **kwargs)
            name = Path(argv[0]).name
            self.assertIn(name, streams)
            self.assertEqual(argv, [str(self.llvm / name), "--version"])
            failed = name == failed_query
            return subprocess.CompletedProcess(argv, 9 if failed else 0, streams[name].encode(),
                                               b"test-only failed version query" if failed else b"")

        with patch.dict(pilot.os.environ, {"FORGE_LLVM_SHA256": archive or LLVM_ARCHIVE_SHA256}), \
                patch.object(pilot.subprocess, "run", side_effect=command), contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(pilot.independent_capture(args))
        receipt = json.loads((output / "receipt.json").read_bytes())
        self.assertEqual((receipt["schema"], receipt["mode"], receipt["status"]),
                         ("forge.cpu3a-pilot.v3", "prepare", "failed"))
        self.assertEqual(receipt["runs"], {})
        self.assertNotIn("input_sha256", receipt)
        self.assertEqual(sorted(path.name for path in output.iterdir()), ["receipt.json"])
        self.assertEqual(receipt["artifact_sha256"], {})
        self.assertEqual(receipt["artifact_bytes_before_receipt"], 0)
        self.assertEqual(receipt["tool_paths"], {name: str(self.llvm / name) for name in ("llvm-mc", "lld-link")})
        for name, digest in receipt["tool_sha256"].items():
            self.assertEqual(digest, pilot.sha256((self.llvm / name).read_bytes()))
        for row in receipt["commands"]:
            name = Path(row["argv"][0]).name
            self.assertEqual(row["argv"], [str(self.llvm / name), "--version"])
            self.assertEqual(row["stdin"], None)
            self.assertEqual(row["stdout"], streams[name])
            self.assertGreaterEqual(row["elapsed_seconds"], 0)
        with self.assertRaisesRegex(ValueError, "input provenance is unavailable"):
            pilot.validate_input_provenance(receipt, output)
        return receipt

    def test_invalid_release_retains_both_successful_queries_without_publishing_inputs(self):
        for name, output in (("llvm-mc", "LLVM version 23.1.4\n"),
                             ("lld-link", EMBEDDED_LLD_VERSION.replace("23.1.5", "24.0.0", 1) + "\n")):
            with self.subTest(tool=name):
                receipt = self.capture(versions={name: output})
                self.assertEqual([row["label"] for row in receipt["commands"]], ["llvm-version", "lld-link-version"])
                self.assertEqual({(row["status"], row["exit_code"], row["stderr"]) for row in receipt["commands"]},
                                 {("completed", 0, "")})
                self.assertEqual(set(receipt["tool_sha256"]), {"llvm-mc", "lld-link"})
                self.assertIn(name + " version requires 23.1.5", receipt["failure"])

    def test_failed_query_retains_only_the_actual_attempted_prefix(self):
        for name, labels in (("llvm-mc", ["llvm-version"]), ("lld-link", ["llvm-version", "lld-link-version"])):
            with self.subTest(tool=name):
                receipt = self.capture(failed_query=name)
                self.assertEqual([row["label"] for row in receipt["commands"]], labels)
                failed = receipt["commands"][-1]
                self.assertEqual((failed["status"], failed["exit_code"], failed["stderr"]),
                                 ("failed", 9, "test-only failed version query"))
                self.assertEqual(set(receipt["tool_sha256"]), {"llvm-mc", "lld-link"})

    def test_unavailable_linker_keeps_the_already_observed_assembler_identity(self):
        (self.llvm / "lld-link").unlink()
        receipt = self.capture()
        self.assertEqual(set(receipt["tool_sha256"]), {"llvm-mc"})
        self.assertEqual(receipt["commands"], [])
        self.assertIn(str(self.llvm / "lld-link"), receipt["failure"])

    def test_wrong_archive_is_retained_as_diagnostics_without_prepared_inputs(self):
        receipt = self.capture(archive="f" * 64)
        self.assertEqual(receipt["llvm_distribution"]["sha256"], "f" * 64)
        self.assertEqual([row["label"] for row in receipt["commands"]], ["llvm-version", "lld-link-version"])
        self.assertIn("provisioned LLVM distribution differs", receipt["failure"])


def load_tests(loader, standard_tests, pattern):
    import test_independent_history
    import test_independent_linux
    standard_tests.addTests(loader.loadTestsFromModule(test_independent_history))
    standard_tests.addTests(loader.loadTestsFromModule(test_independent_linux))
    return standard_tests


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        sys.exit(77)  # The unchanged original pilot catalog requires int.bit_count.
    unittest.main()
