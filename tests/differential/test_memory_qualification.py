"""Synthetic CPU.3e adapter controls; none of these records is execution evidence.

Native headers and command transcripts below are deliberately synthetic inputs to
the evidence reader. Genuine native observations are produced only by guest_process.
"""

import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock

import qualification_evidence as evidence
import qualification_observations as observations

owner = evidence.managed_owner()


def command(stage, argv, stdout="", **updates):
    result = {"stage": stage, "argv": argv, "returncode": 0, "stdout": stdout, "stderr": "",
              "timed_out": False, "seconds": 0.001, "timeout_seconds": 30}
    result.update(updates)
    return result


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
                "fixture": self.artifact("selected.exe", b"synthetic PE bytes"),
                "unobserved_ir": self.artifact("unobserved.ll", self.raw.encode()),
                "baseline_ir": self.artifact("baseline.ll", self.raw.encode()),
                "o2_ir": self.artifact("o2.ll", (self.raw + "; synthetic optimized variant\n").encode()),
            },
            "setup_commands": [
                command("translation", ["/synthetic/lift_contract", "--emit-process", "/work/input.exe", "0x1010", "0x140000000"], self.raw),
                command("baseline-verification", ["/synthetic/opt", "-passes=verify", "-disable-output", "/work/baseline.ll"]),
                command("optimization", ["/synthetic/opt", *owner.OPTIMIZER, "/work/baseline.ll", "-o", "/work/o2.ll"]),
            ], "variants": {},
        }
        self.expected_lines = [case["expected"] for case in self.selected["cases"]]
        self.expected = f"entry {0x140000000} {0x1010} {0x1000}\n" + "".join(line + "\n" for line in self.expected_lines)
        for variant in ("baseline", "o2"):
            obj, exe = "/work/" + variant + ".o", "/work/" + variant + ".exe"
            args = [str(value) for case in self.selected["cases"] for value in case["inputs"]]
            self.record["variants"][variant] = {
                "commands": [command("native-object", ["/synthetic/llc", "-filetype=obj", "/work/" + variant + ".ll", "-o", obj]),
                             command("native-link", [*self.receipt["linker_argv"], "/synthetic/process_harness",
                                                     "/synthetic/abi_harness", obj, "/synthetic/runtime", "-o", exe]),
                             command("execution", [exe, "run", *args], self.expected)],
                "artifacts": {"object": self.artifact(variant + ".o", self.macho(1)),
                              "executable": self.artifact(variant + ".exe", self.macho(2))},
                "expected_lines": self.expected_lines, "expected_stdout": self.expected,
                "actual_stdout": self.expected, "matches_expected": True,
            }

    def artifact(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return {"path": name, "sha256": evidence.sha256(data), "size": len(data)}

    @staticmethod
    def macho(kind):
        return bytes.fromhex("cffaedfe") + (0x100000c).to_bytes(4, "little") + bytes(4) + kind.to_bytes(4, "little")

    def variant(self, variant="baseline"):
        return evidence.memory_variant(self.path, self.receipt, self.selected, self.record, variant)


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
        self.record["setup_commands"][2]["argv"][2] = "-passes=default<O3>"
        with self.assertRaisesRegex(ValueError, "LLVM commands"):
            evidence.memory_group_inputs(self.path, self.receipt, self.selected, self.record)

    def test_retargeted_canonical_ir_rejects(self):
        other = self.raw.replace("arm64-apple-macosx11.0.0", "x86_64-pc-linux-gnu")
        self.record["artifacts"]["unobserved_ir"] = self.artifact("retargeted-raw.ll", other.encode())
        self.record["artifacts"]["baseline_ir"] = self.artifact("retargeted-base.ll", other.encode())
        with self.assertRaisesRegex(ValueError, "Darwin ARM64"):
            evidence.memory_group_inputs(self.path, self.receipt, self.selected, self.record)

    def test_artifact_tamper_rejects(self):
        (self.root / "baseline.o").write_bytes(b"other bytes")
        with self.assertRaisesRegex(ValueError, "artifact identity"):
            self.variant()

    def test_wrong_native_architecture_rejects(self):
        bad = bytearray(self.macho(1))
        bad[4:8] = (0x1000007).to_bytes(4, "little")
        self.record["variants"]["baseline"]["artifacts"]["object"] = self.artifact("x86.o", bytes(bad))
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
        self.assertEqual(self.variant()[1]["kind"], "infrastructure-failure")

    def test_timeout_cannot_masquerade_as_guest_fault(self):
        execution = self.record["variants"]["baseline"]["commands"][-1]
        execution.update(returncode=None, timed_out=True)
        self.assertEqual(self.variant()[1]["kind"], "timeout")

    def test_unexpected_stderr_is_not_success(self):
        self.record["variants"]["baseline"]["commands"][-1]["stderr"] = "Sanitizer error"
        self.assertEqual(self.variant()[1]["kind"], "infrastructure-failure")

    def test_additional_link_input_rejects(self):
        self.record["variants"]["baseline"]["commands"][1]["argv"].insert(1, "/synthetic/replacement-observer.o")
        with self.assertRaisesRegex(ValueError, "link"):
            self.variant()

    def test_wrong_linker_rejects(self):
        self.record["variants"]["baseline"]["commands"][1]["argv"][0] = "/different/linker"
        with self.assertRaisesRegex(ValueError, "link"):
            self.variant()

    def test_native_platform_label_is_required(self):
        self.receipt["host"] = {"system": "Linux", "machine": "x86_64"}
        self.path.write_text(json.dumps(self.receipt))
        with self.assertRaisesRegex(ValueError, "native platform"):
            evidence.validate_memory_receipt(self.path)

    def test_supplemental_capture_cannot_supply_hosted_qualification(self):
        self.receipt["configuration"] = "supplemental-linux"
        self.path.write_text(json.dumps(self.receipt))
        with self.assertRaisesRegex(ValueError, "cannot supply hosted"):
            evidence.validate_memory_receipt(self.path, hosted=True)

    def test_changed_comparison_policy_rejects(self):
        self.receipt["comparison_policy"] = "ignore faults; compare scalar only"
        self.path.write_text(json.dumps(self.receipt))
        with self.assertRaisesRegex(ValueError, "comparison policy"):
            evidence.validate_memory_receipt(self.path)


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
        self.inventory = {"tests": [{"name": "guest_process", "command": [
            "/synthetic/python", "-B", "/synthetic/test_process.py", "/synthetic/forge", "/fixtures",
            "/synthetic/opt", "/synthetic/llc", "/synthetic/lift_contract", "/synthetic/process_harness",
            "/synthetic/abi_harness", "/synthetic/runtime", *self.receipt["linker_argv"]]}]}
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
        self.inventory["tests"][0]["command"][8] = "/synthetic/foreign-observer.o"
        with self.assertRaisesRegex(ValueError, "native CTest"):
            self.verify_producer()

    def test_different_ctest_linker_rejects(self):
        self.inventory["tests"][0]["command"][-1] = "-fsanitize=none"
        with self.assertRaisesRegex(ValueError, "linker differs"):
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
