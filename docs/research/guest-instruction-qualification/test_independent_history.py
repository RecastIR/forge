"""Preserve CPU.3c run415 evidence and revalidate its original v2 records.

These are hermetic retained-record checks, including the available artifact
payloads. They do not replay Git producer sources or execute new observations.
CPU.3a's separate v1 historical-source replay remains in test_validate_evidence.
An original v2 pass does not establish newly required v3 toolchain facts.
"""

import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import pilot


EVIDENCE = Path(__file__).resolve().parent / "evidence"
# Original raw files at reviewed CPU.3c c972ba3dcb74f35a3fcce82c573ff9d62c903637.
# These constants guard retained bytes; they are not a qualification registry.
RUN415_DIGESTS = {
    "cpu3c-run415-control-a1.json": "e2454c7f30c176dc716b7d3473d233e730f1fc90e8a04de6dac1b799fbf8606a",
    "cpu3c-run415-darwin-a1.json": "f29c1b7a6c8e9c804bd355995c3c640c01aeaf303d4ea1742291b1236a87d90b",
    "cpu3c-run415-inputs-a1.json": "ab1937537587cb200ffdb857a6d2e997c938c7bf47e65261d4d058ffe952d1ce",
    "cpu3c-run415-inputs-a1.zip": "ae6d352ef12444bfd13b8e5f5e44103cbcc8224f3c8c2bb41ae84aee359839e4",
    "cpu3c-run415-ordinary-release-a1.zip": "e568d10eac5b84cb513134d7cafae71613375b9ed667cf2f39be5ff60c0b8363",
    "cpu3c-run415-preparation-a1.json": "5d9dd9544a352855a505b823b4c430df9b0d7cbbb27ab35b25bd56c9ea0e16f7",
    "cpu3c-run415-regression-a1.zip": "15927f3d6ae478ae7e477f2bb5da4f15d2b28c89b3abb512369bf5c6b3d9051b",
    "cpu3c-run415-reset-a1.json": "1df53052e66959f322c0e57adf1c2245563f43d507d40519889573eaa2d593a4",
    "cpu3c-run415-selected-references-a1.zip": "81571b70ede9127f7a335a6e4024eb789240151cc0db962092cef10aafd710c7",
    "cpu3c-run415-target-a1.zip": "1ad71d239a013f320b0ea8dc00cbba0ab0c80dd9dc4c4b3bc94ddc0cf5d0c212",
    "cpu3c-run415-timings-dev-a1.zip": "1f405b4746f0ca732f355f15bdab9e764a3546fc21938af0f7e0624f460c4bcc",
    "cpu3c-run415-windows-a1.zip": "f81874d2778c5f1c7ae03ae96a8a749de4914d70d75709b85c097160eee0d595",
    "windows-cpu3c-run415-a1.json": "bbf99dc05eb483deb2dba0aada1b330bc285c96863b2540879c3ee9c7e655959",
}


class RetainedIndependentHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = {name: (EVIDENCE / name).read_bytes() for name in RUN415_DIGESTS}
        cls.temporary = tempfile.TemporaryDirectory(prefix="forge-cpu3c-retained-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        # Extract each small execution archive once. Verify its immutable raw
        # identity before using any member name or payload from that archive.
        for stem, directory in (("inputs", "inputs"), ("target", "target"), ("windows", "windows")):
            name = f"cpu3c-run415-{stem}-a1.zip"
            if pilot.sha256(cls.raw[name]) != RUN415_DIGESTS[name]:
                raise AssertionError("original retained archive changed: " + name)
            with ZipFile(io.BytesIO(cls.raw[name])) as archive:
                archive.extractall(cls.root / directory)
        cls.inputs = cls.read(cls.root / "inputs/input.json")
        cls.nominal = cls.read(cls.root / "target/ordinary/receipt.json")
        cls.control = cls.read(cls.root / "target/control/receipt.json")
        cls.windows = cls.read(cls.root / "windows/receipt.json")

    @staticmethod
    def read(path):
        return json.loads(path.read_bytes(), object_pairs_hook=pilot.unique_keys)

    @staticmethod
    def observations(receipt, backend):
        return sum(row.get("observations", 0) for row in receipt["runs"][backend].values()
                   if row["status"] == "completed")

    def validate_inputs(self):
        # The source inventory/digests remain bound inside these original
        # records. Their Git objects are deliberately not replayed by this
        # inexpensive test; reviewed producer-contract fingerprints still
        # apply, and original v1 source replay has a separate owner.
        pilot.validate_input_provenance(self.inputs, self.root / "inputs", check_sources=False)

    def test_all_original_run415_raw_files_are_preserved(self):
        self.assertEqual(len(RUN415_DIGESTS), 13)
        for name, expected in RUN415_DIGESTS.items():
            with self.subTest(file=name):
                self.assertEqual(pilot.sha256(self.raw[name]), expected)

    def test_readable_records_are_exact_archive_member_bytes(self):
        copies = {
            "cpu3c-run415-inputs-a1.json": "inputs/input.json",
            "cpu3c-run415-preparation-a1.json": "inputs/receipt.json",
            "cpu3c-run415-darwin-a1.json": "target/ordinary/receipt.json",
            "cpu3c-run415-control-a1.json": "target/control/receipt.json",
            "cpu3c-run415-reset-a1.json": "target/reset-measurements.json",
            "windows-cpu3c-run415-a1.json": "windows/receipt.json",
        }
        for name, member in copies.items():
            with self.subTest(file=name):
                self.assertEqual(self.raw[name], (self.root / member).read_bytes())
        self.assertIn(b"\r\n", self.raw["windows-cpu3c-run415-a1.json"])

    def test_original_v2_nominal_cohort_revalidates_available_payloads(self):
        self.validate_inputs()
        self.assertEqual(self.inputs["schema"], "forge.cpu3a-input.v2")
        for receipt, directory in ((self.nominal, "target/ordinary"), (self.windows, "windows")):
            with self.subTest(mode=receipt["mode"]):
                self.assertEqual(receipt["schema"], "forge.cpu3a-pilot.v2")
                self.assertTrue(pilot.validate_independent_receipt(
                    receipt, self.inputs, require_complete=True, artifact_directory=self.root / directory))
        totals = {backend: self.observations(self.nominal, backend)
                  for backend in ("forge-baseline", "forge-o2", "unicorn")}
        totals["native-windows-x64"] = self.observations(self.windows, "native-windows-x64")
        self.assertEqual(totals, {backend: 464 for backend in totals})
        self.assertEqual(sum(totals.values()), 1856)

    def test_reviewed_v2_record_validation_needs_no_ephemeral_merge_history(self):
        from applicability import independent_producer_contract
        # This directory contains extracted artifacts, not a Git repository.
        # Explicit record-only validation still applies the real resolver.
        with patch.object(pilot, "ROOT", self.root):
            self.assertEqual(independent_producer_contract(self.inputs), "v2")
            self.validate_inputs()
            for receipt, directory in ((self.nominal, "target/ordinary"), (self.windows, "windows")):
                with self.subTest(mode=receipt["mode"]):
                    self.assertTrue(pilot.validate_independent_receipt(
                        receipt, self.inputs, require_complete=True, artifact_directory=self.root / directory))

    def test_retained_v2_sources_cannot_be_relabelled_as_v3(self):
        inputs = copy.deepcopy(self.inputs)
        inputs["schema"] = "forge.cpu3a-input.v3"
        inputs["producer_sha256"] = pilot.sha256(pilot.canonical(inputs["source_files"]))
        with self.assertRaisesRegex(ValueError, "producer contract v2"):
            pilot.validate_input_provenance(inputs, self.root / "inputs", check_sources=False)
        for original, directory in ((self.nominal, "target/ordinary"), (self.windows, "windows")):
            receipt = copy.deepcopy(original)
            receipt["schema"] = "forge.cpu3a-pilot.v3"
            receipt["producer_sha256"] = pilot.sha256(pilot.canonical(receipt["source_files"]))
            receipt["input_sha256"] = pilot.sha256((json.dumps(inputs, indent=2) + "\n").encode())
            with self.subTest(mode=receipt["mode"]), self.assertRaisesRegex(ValueError, "producer contract v2"):
                pilot.validate_independent_receipt(receipt, inputs, require_complete=True,
                                                   artifact_directory=self.root / directory)

    def test_original_control_keeps_failure_and_one_shared_windows_capture(self):
        self.validate_inputs()
        self.assertEqual(self.control["schema"], "forge.cpu3a-pilot.v2")
        self.assertFalse(pilot.validate_independent_receipt(
            self.control, self.inputs, artifact_directory=self.root / "target/control"))
        pilot.validate_independence_control(self.control)
        with self.assertRaisesRegex(ValueError, "incomplete independent qualification"):
            pilot.validate_independent_receipt(self.control, self.inputs, require_complete=True,
                                               artifact_directory=self.root / "target/control")
        failure = self.control["runs"]["forge-baseline"]["cpuq_alias8"]
        self.assertEqual((failure["status"], failure["stage"]), ("failed", "codegen"))
        commands = [row for row in self.control["commands"]
                    if row["label"] == "forge-baseline/cpuq_alias8/codegen"]
        self.assertEqual(len(commands), 1)
        self.assertEqual((commands[0]["status"], commands[0]["exit_code"]), ("failed", 97))
        self.assertEqual(commands[0]["testing_control"], "deliberate-target-stage-failure")
        self.assertEqual({backend: self.observations(self.control, backend)
                          for backend in ("forge-baseline", "forge-o2", "unicorn")},
                         {"forge-baseline": 400, "forge-o2": 464, "unicorn": 464})
        self.assertTrue(pilot.validate_independent_receipt(
            self.windows, self.inputs, require_complete=True, artifact_directory=self.root / "windows"))
        self.assertEqual(self.observations(self.windows, "native-windows-x64"), 464)
        self.assertEqual(self.windows["input_sha256"], self.nominal["input_sha256"])
        self.assertEqual(self.windows["input_sha256"], self.control["input_sha256"])
        with ZipFile(io.BytesIO(self.raw["cpu3c-run415-windows-a1.zip"])) as archive:
            self.assertEqual(archive.namelist(), ["receipt.json"])
        # This is the same original Windows capture used by the nominal cohort;
        # checking its relationship to the control is not another execution.


if __name__ == "__main__":
    unittest.main()
