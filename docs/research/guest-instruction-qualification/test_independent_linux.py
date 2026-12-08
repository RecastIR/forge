#!/usr/bin/env python3
"""Hermetic Linux receipt controls; mocked execution is never native evidence."""

import copy
import json
from pathlib import Path
from types import SimpleNamespace
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import pilot
from test_independent_reference import provenance, provenance_v3


class IndependentLinuxEvidence(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name).resolve()
        self.inputs, self.output = self.directory / "inputs", self.directory / "linux"
        self.inputs.mkdir()
        self.output.mkdir()
        self.provenance = provenance_v3(self.inputs)

    def capture(self, inputs=None, failure=None):
        inputs = inputs or self.provenance
        schema = "forge.cpu3a-pilot.v3" if inputs["schema"].endswith(".v3") else "forge.cpu3a-pilot.v2"
        receipt = {"schema": schema, "mode": "linux-reference", "status": "failed", "commands": [],
                   "source_revision": inputs["source_revision"], "source_files": inputs["source_files"],
                   "producer_sha256": inputs["producer_sha256"],
                   "production_source_objects": copy.deepcopy(inputs["production_source_objects"]),
                   "committed_source": True, "dirty_source_files": [],
                   "input_sha256": pilot.sha256((json.dumps(inputs, indent=2) + "\n").encode()),
                   "testing_control": None, "execution_limit_seconds": 45, "elapsed_seconds": 10,
                   "host": {"system": "Linux", "machine": "x86_64"}, "source_root": str(pilot.ROOT),
                   "output_directory": str(self.output), "input_directory": str(self.inputs),
                   "python_executable": pilot.sys.executable}
        receipt["runs"] = {"native-linux-x64": {
            case["name"]: {"status": "not-run", "reason": "execution stage not reached",
                           "case_sha256": pilot.sha256(pilot.canonical(case))} for case in pilot.catalog()}}
        text, symbols = bytearray(), []
        for name, body in sorted(inputs["images"]["exe"]["code"].items(), key=lambda item: item[1]["rva"]):
            raw = bytes.fromhex(body["hex"])
            symbols.append(f"{name} T {len(text):x} {len(raw):x}\n")
            text.extend(raw)

        def command(argv, **kwargs):
            label = receipt["commands"][-1]["label"]
            if failure == label:
                return subprocess.CompletedProcess(argv, 13, b"", b"test-only failed command")
            stdout = b""
            if label == "reference-compiler":
                stdout = b"g++ test-only identity; no native execution\n"
            elif label == "reference-text":
                Path(argv[-1]).write_bytes(text)
            elif label == "reference-symbols":
                stdout = "".join(symbols).encode()
            elif label.endswith("/execute"):
                case = next(case for case in pilot.catalog() if case["name"] == label.split("/")[1])
                stdout = pilot.raw_expected(case).encode()
            else:
                Path(argv[-1]).write_bytes(b"test-only object/executable; never qualification evidence")
            return subprocess.CompletedProcess(argv, 0, stdout, b"")

        args = SimpleNamespace(output=self.output)
        with patch.object(pilot.platform, "system", return_value="Linux"), \
                patch.object(pilot.platform, "machine", return_value="x86_64"), \
                patch.object(pilot.subprocess, "run", side_effect=command):
            try:
                pilot.independent_linux(receipt, args, inputs)
            except ValueError as error:
                receipt["failure"] = str(error)
        receipt["artifact_sha256"] = {path.name: pilot.sha256(path.read_bytes()) for path in self.output.iterdir()}
        receipt["artifact_bytes_before_receipt"] = sum(path.stat().st_size for path in self.output.iterdir())
        receipt["status"] = "completed" if all(row["status"] == "completed" for row in receipt["runs"]["native-linux-x64"].values()) else "failed"
        return receipt

    def validate(self, receipt, payloads=False, inputs=None, complete=True):
        return pilot.validate_independent_receipt(receipt, inputs or self.provenance, require_complete=complete,
                                                  artifact_directory=self.output if payloads else None)

    @staticmethod
    def command(receipt, label):
        return next(row for row in receipt["commands"] if row["label"] == label)

    def replace_artifact(self, receipt, name, content):
        (self.output / name).write_bytes(content)
        receipt["artifact_sha256"][name] = pilot.sha256(content)

    def test_linux_capture_has_no_target_success_prerequisite(self):
        receipt = self.capture()
        self.assertTrue(self.validate(receipt, payloads=True))
        self.assertEqual(set(receipt["runs"]), {"native-linux-x64"})
        self.assertNotIn("forge_producer", receipt)
        self.assertNotIn("target_setup", receipt)
        self.assertEqual(bytes.fromhex(receipt["linux_text_hex"]), (self.output / "text.bin").read_bytes())
        self.assertEqual(len(bytes.fromhex(receipt["linux_text_hex"])), 137)
        self.assertEqual(sum(row["observations"] for row in receipt["runs"]["native-linux-x64"].values()), 464)

    def test_bridge_bytes_match_original_historical_bridge_identities(self):
        historical = json.loads((pilot.HERE / "evidence/linux-reference.json").read_text())
        for name in pilot.FUNCTIONS:
            with self.subTest(probe=name):
                self.assertEqual(pilot.sha256(pilot.independent_linux_bridge(name).encode()),
                                 historical["artifact_sha256"][name + "-bridge.s"])
        with self.assertRaisesRegex(ValueError, "unknown independent Linux bridge probe"):
            pilot.independent_linux_bridge("unreviewed_probe")

    def test_substituted_body_with_consistent_text_identity_is_rejected(self):
        receipt = self.capture()
        text = bytearray.fromhex(receipt["linux_text_hex"])
        text[0] ^= 1
        receipt["linux_text_hex"] = text.hex()
        self.replace_artifact(receipt, "text.bin", text)
        with self.assertRaisesRegex(ValueError, "Linux text artifact differs from probe bodies"):
            self.validate(receipt, payloads=True)

    def test_incorrect_symbol_extent_or_offset_is_rejected(self):
        receipt = self.capture()
        for column, value in ((2, "1"), (3, "1")):
            with self.subTest(column=column):
                changed = copy.deepcopy(receipt)
                command = self.command(changed, "reference-symbols")
                lines = command["stdout"].splitlines()
                fields = lines[0].split()
                fields[column] = value
                command["stdout"] = " ".join(fields) + "\n" + "\n".join(lines[1:]) + "\n"
                with self.assertRaisesRegex(ValueError, "Linux symbol/byte extent differs"):
                    self.validate(changed)

    def test_malformed_duplicate_or_missing_symbols_are_rejected_cleanly(self):
        receipt = self.capture()
        symbols = self.command(receipt, "reference-symbols")["stdout"]
        lines = symbols.splitlines()
        name = lines[0].split()[0]
        mutations = {"duplicate": symbols + lines[0] + "\n", "missing": "\n".join(lines[1:]),
                     "missing-fields": f"{name} T\n" + "\n".join(lines[1:]),
                     "bad-offset": f"{name} T malformed 10\n" + "\n".join(lines[1:]),
                     "wrong-section": symbols.replace(" T ", " D ", 1)}
        for label, stdout in mutations.items():
            with self.subTest(mutation=label):
                changed = copy.deepcopy(receipt)
                self.command(changed, "reference-symbols")["stdout"] = stdout
                with self.assertRaises(ValueError):
                    self.validate(changed)

    def test_missing_malformed_or_truncated_retained_text_is_rejected(self):
        receipt = self.capture()
        mutations = (None, {}, "", receipt["linux_text_hex"][:-2], receipt["linux_text_hex"] + "00",
                     "g" * len(receipt["linux_text_hex"]), receipt["linux_text_hex"].upper())
        for value in mutations:
            with self.subTest(value_type=type(value).__name__, length=len(value) if hasattr(value, "__len__") else None):
                changed = copy.deepcopy(receipt)
                changed["linux_text_hex"] = value
                with self.assertRaisesRegex(ValueError, "retained text"):
                    self.validate(changed)
        del receipt["linux_text_hex"]
        with self.assertRaisesRegex(ValueError, "retained text"):
            self.validate(receipt)

    def test_retained_text_must_match_extracted_artifact_identity(self):
        receipt = self.capture()
        receipt["artifact_sha256"]["text.bin"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "retained text differs from text.bin identity"):
            self.validate(receipt)

    def test_wrong_probe_mapping_or_stack_with_consistent_bridge_digest_is_rejected(self):
        receipt = self.capture()
        name = "cpuq_add8-bridge.s"
        original = (self.output / name).read_text()
        mutations = (("call cpuq_add8", "call cpuq_alias8"), ("movq %rdi, %rcx", "movq %rdi, %rdx"),
                     ("movq %rsi, %rdx", "movq %rsi, %rcx"), ("subq $40", "subq $32"), ("addq $40", "addq $32"))
        for old, new in mutations:
            with self.subTest(mutation=new):
                changed = copy.deepcopy(receipt)
                self.replace_artifact(changed, name, original.replace(old, new).encode())
                with self.assertRaisesRegex(ValueError, "Linux bridge differs from the selected probe and ABI"):
                    self.validate(changed, payloads=True)

    def test_link_and_observation_are_bound_to_the_selected_probe(self):
        receipt = self.capture()
        for label, argument in (("link-reference/cpuq_add8", 3), ("native-linux-x64/cpuq_add8/execute", 0)):
            with self.subTest(stage=label):
                changed = copy.deepcopy(receipt)
                command = self.command(changed, label)
                command["argv"][argument] = command["argv"][argument].replace("cpuq_add8", "cpuq_alias8")
                with self.assertRaisesRegex(ValueError, "command arguments differ"):
                    self.validate(changed)

    def test_missing_required_artifact_identity_is_rejected(self):
        receipt = self.capture()
        for name in ("pilot.o", "text.bin", "harness.o", "cpuq_add8-bridge.s", "cpuq_add8"):
            with self.subTest(artifact=name):
                changed = copy.deepcopy(receipt)
                del changed["artifact_sha256"][name]
                with self.assertRaisesRegex(ValueError, "missing or invalid artifact identity"):
                    self.validate(changed)

    def test_available_payloads_are_rehashed_by_the_receipt_owner(self):
        receipt = self.capture()
        for name in ("pilot.o", "text.bin", "harness.o", "cpuq_add8-bridge.s", "cpuq_add8"):
            with self.subTest(artifact=name):
                path = self.output / name
                original = path.read_bytes()
                path.write_bytes(original + b"test-only mutation")
                with self.assertRaisesRegex(ValueError, "independent artifact payload differs: " + name):
                    self.validate(receipt, payloads=True)
                path.write_bytes(original)

    def test_failed_probe_link_remains_failed_and_requires_its_actual_bridge(self):
        receipt = self.capture(failure="link-reference/cpuq_add8")
        self.assertFalse(self.validate(receipt, payloads=True, complete=False))
        self.assertEqual(receipt["runs"]["native-linux-x64"]["cpuq_add8"]["stage"], "reference-build")
        self.assertNotIn("native-linux-x64/cpuq_add8/execute", {row["label"] for row in receipt["commands"]})
        self.assertEqual(sum(row["status"] == "completed" for row in receipt["runs"]["native-linux-x64"].values()), 6)
        with self.assertRaisesRegex(ValueError, "incomplete independent qualification"):
            self.validate(receipt)
        receipt["artifact_sha256"]["cpuq_add8-bridge.s"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Linux bridge differs from the selected probe and ABI"):
            self.validate(receipt, complete=False)

    def test_symbol_query_failure_retains_text_without_fabricating_execution(self):
        receipt = self.capture(failure="reference-symbols")
        self.assertFalse(self.validate(receipt, payloads=True, complete=False))
        self.assertIn("linux_text_hex", receipt)
        self.assertEqual({row["status"] for row in receipt["runs"]["native-linux-x64"].values()}, {"not-run"})

    def test_failed_extraction_cannot_claim_retained_text(self):
        receipt = self.capture(failure="reference-text")
        self.assertFalse(self.validate(receipt, payloads=True, complete=False))
        self.assertNotIn("linux_text_hex", receipt)
        receipt["linux_text_hex"] = "00"
        with self.assertRaisesRegex(ValueError, "retained text lacks a successful extraction"):
            self.validate(receipt, complete=False)

    def test_v2_retains_its_narrower_historical_contract(self):
        inputs = provenance(self.inputs)
        receipt = self.capture(inputs=inputs)
        self.assertNotIn("linux_text_hex", receipt)
        # This preserves v2's prior interpretation; it does not establish v3's
        # retained-text and exact per-probe bridge validation.
        self.assertTrue(self.validate(receipt, inputs=inputs, payloads=True))
