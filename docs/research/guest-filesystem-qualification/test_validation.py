#!/usr/bin/env python3
"""FS.1a CLI boundaries: development checks cannot become historical gates."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
VALIDATOR = HERE / "validate.py"


class ValidationBoundaries(unittest.TestCase):
    def run_validator(self, *arguments):
        return subprocess.run([sys.executable, str(VALIDATOR), *map(str, arguments)],
                              cwd=ROOT, capture_output=True, text=True, timeout=30)

    def test_raw_and_development_receipts_do_not_supply_native_gates(self):
        raw = HERE / "evidence/model-1462b80/raw.json"
        receipt = HERE / "evidence/windows-1462b80/receipt.json"
        for arguments in (("raw", "--file", raw, "--platform", "model"),
                          ("receipt", "--file", receipt)):
            with self.subTest(command=arguments[0]):
                result = self.run_validator(*arguments)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIs(json.loads(result.stdout)["historical_qualification"], False)
                rejected = self.run_validator(*arguments, "--require-native")
                self.assertEqual(rejected.returncode, 2)
                self.assertIn("unrecognized arguments: --require-native", rejected.stderr)

    def test_historical_command_rejects_a_selected_receipt(self):
        result = self.run_validator("historical", "--evidence",
                                    HERE / "evidence/windows-1462b80/receipt.json", "--require-native")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("complete evidence directory and captures.json", result.stderr)

    def test_missing_successful_or_failed_registered_receipts_are_incomplete(self):
        for name in ("linux-1462b80", "windows-f925607-failed"):
            with self.subTest(capture=name), tempfile.TemporaryDirectory(prefix="forge-fs-inventory-") as temporary:
                directory = Path(temporary)
                shutil.copytree(HERE / "evidence", directory / "evidence")
                shutil.copyfile(HERE / "captures.json", directory / "captures.json")
                (directory / "evidence" / name / "receipt.json").unlink()
                result = self.run_validator("historical", "--evidence", directory / "evidence", "--require-native")
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("missing registered receipt", result.stderr)

    def test_failed_standalone_receipt_requires_its_recorded_raw_bytes(self):
        with tempfile.TemporaryDirectory(prefix="forge-fs-failed-receipt-") as temporary:
            path = Path(temporary) / "receipt.json"
            shutil.copyfile(HERE / "evidence/windows-f925607-failed/receipt.json", path)
            result = self.run_validator("receipt", "--file", path)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("missing recorded raw observations", result.stderr)

    def test_pre_execution_failure_cannot_adopt_an_unrecorded_raw_file(self):
        with tempfile.TemporaryDirectory(prefix="forge-fs-orphan-raw-") as temporary:
            directory = Path(temporary)
            shutil.copyfile(HERE / "evidence/darwin-default-96260ec-failed/receipt.json", directory / "receipt.json")
            (directory / "raw.json").write_text("{}\n")
            result = self.run_validator("receipt", "--file", directory / "receipt.json")
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("unexpected raw observations without a receipt identity", result.stderr)

    def test_unknown_source_scope_requires_explicit_applicability(self):
        with tempfile.TemporaryDirectory(prefix="forge-fs-source-scope-") as temporary:
            directory = Path(temporary)
            original = HERE / "evidence/linux-1462b80"
            receipt = json.loads((original / "receipt.json").read_bytes())
            receipt["identity"]["source_scope"] = "unreviewed-future-source-scope"
            identity = json.dumps(receipt["identity"], sort_keys=True) + "\n"
            for command in receipt["commands"]:
                if command["stage"] in {"source-identity", "source-identity-after"}:
                    command["stdout"] = identity
            (directory / "receipt.json").write_text(json.dumps(receipt))
            shutil.copyfile(original / "raw.json", directory / "raw.json")
            result = self.run_validator("receipt", "--file", directory / "receipt.json")
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("unreviewed producer source scope", result.stderr)

    def test_old_producer_cannot_adopt_the_new_identity_and_summary_contract(self):
        with tempfile.TemporaryDirectory(prefix="forge-fs-false-source-scope-") as temporary:
            directory = Path(temporary)
            original = HERE / "evidence/linux-1462b80"
            receipt = json.loads((original / "receipt.json").read_bytes())
            receipt["identity"]["source_scope"] = "forge-fs-producer-v2"
            identity = json.dumps(receipt["identity"], sort_keys=True) + "\n"
            for command in receipt["commands"]:
                if command["stage"] in {"source-identity", "source-identity-after"}:
                    command["stdout"] = identity
                elif command["stage"] == "semantic-validation":
                    summary = json.loads(command["stdout"])
                    summary.update(validation_layer="raw-semantic", historical_qualification=False)
                    command["stdout"] = json.dumps(summary) + "\n"
            (directory / "receipt.json").write_text(json.dumps(receipt))
            shutil.copyfile(original / "raw.json", directory / "raw.json")
            result = self.run_validator("receipt", "--file", directory / "receipt.json")
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("producer-contract/source-identity-contract", result.stderr)


if __name__ == "__main__":
    unittest.main()
