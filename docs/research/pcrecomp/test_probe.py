"""Hermetic tamper regressions for retained COMP.2 evidence.

Run: python3 docs/research/pcrecomp/test_probe.py

Every mutation affects a temporary copy. These tests require no upstream
checkout, Python analysis packages, compiler, game inputs or native execution.
They validate evidence relationships, not instruction correctness.
"""

import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True


def load_probe(path):
    spec = importlib.util.spec_from_file_location("comp2_probe_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PROBE = load_probe(HERE / "probe.py")


class RetainedEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="comp2-evidence-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.evidence = self.root / "evidence"
        shutil.copytree(HERE / "evidence", self.evidence)
        self.receipt_path = self.evidence / "capture.json"
        self.receipt = json.loads(self.receipt_path.read_text())

    def write_receipt(self):
        self.receipt_path.write_text(json.dumps(self.receipt, indent=2) + "\n")

    def stage(self, identity):
        return next(row for row in self.receipt["stages"] if row["id"] == identity)

    def replace_log(self, identity, text):
        """Rehash edited logs so relational validation must catch the conflict."""
        stage = self.stage(identity)
        path = self.evidence / stage["log"]
        path.write_text(text)
        stage["log_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.write_receipt()

    def verify(self, module=PROBE):
        with contextlib.redirect_stdout(io.StringIO()):
            module.verify(self.evidence)

    def test_retained_capture_is_accepted(self):
        self.verify()

    def test_historical_paths_survive_checkout_relocation(self):
        relocated = self.root / "another-checkout" / "research"
        relocated.mkdir(parents=True)
        for name in ("probe.py", "contract.json"):
            shutil.copy2(HERE / name, relocated / name)
        relocated_probe = load_probe(relocated / "probe.py")
        self.verify(relocated_probe)

    def test_missing_snapshot_inventory_is_rejected(self):
        self.receipt.pop("snapshots")
        self.write_receipt()
        with self.assertRaisesRegex(ValueError, "snapshot inventory"):
            self.verify()

    def test_missing_generated_unit_identity_is_rejected(self):
        del self.receipt["snapshots"]["scale_final"]["gen/recomp_0007.c"]
        self.write_receipt()
        with self.assertRaisesRegex(ValueError, "missing fixture/generated artifact"):
            self.verify()

    def test_changed_command_is_rejected(self):
        self.stage("E1.translate")["command"] = ["/bin/true"]
        self.write_receipt()
        with self.assertRaisesRegex(ValueError, "command/configuration mismatch"):
            self.verify()

    def test_changed_upstream_pin_is_rejected(self):
        self.receipt["repositories"]["pcrecomp"]["revision"] = "0" * 40
        self.write_receipt()
        with self.assertRaisesRegex(ValueError, "repository revision mismatch"):
            self.verify()

    def test_missing_stage_is_rejected(self):
        self.receipt["stages"] = [row for row in self.receipt["stages"]
                                  if row["id"] != "E1.reference"]
        self.write_receipt()
        with self.assertRaisesRegex(ValueError, "stage inventory/order mismatch"):
            self.verify()

    def test_missing_log_is_rejected(self):
        (self.evidence / "E1.reference.log").unlink()
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.verify()

    def test_unbound_log_edit_is_rejected(self):
        with (self.evidence / "E1.execute.log").open("a") as stream:
            stream.write("unexpected additional observation\n")
        with self.assertRaisesRegex(ValueError, "log digest mismatch"):
            self.verify()

    def test_artifact_observation_must_match_snapshot(self):
        artifact = json.loads((self.evidence / "E3.artifact.log").read_text())
        artifact["sha256"] = "0" * 64
        self.replace_log("E3.artifact", json.dumps(artifact) + "\n")
        with self.assertRaisesRegex(ValueError, "artifact observation mismatch"):
            self.verify()

    def test_reference_must_name_the_executed_fixture(self):
        reference = json.loads((self.evidence / "E1.reference.log").read_text())
        reference["input_sha256"] = "0" * 64
        self.replace_log("E1.reference", json.dumps(reference) + "\n")
        with self.assertRaisesRegex(ValueError, "reference fixture mismatch"):
            self.verify()

    def test_target_observations_must_match_reference(self):
        observation = (self.evidence / "E1.execute.log").read_text()
        self.assertIn("eax=42 ", observation)
        self.replace_log("E1.execute", observation.replace("eax=42 ", "eax=43 "))
        with self.assertRaisesRegex(ValueError, "reference/target observations disagree"):
            self.verify()

    def test_original_build_failure_cannot_be_relabeled_success(self):
        self.stage("E1.build-original")["exit_code"] = 0
        self.write_receipt()
        with self.assertRaisesRegex(ValueError, "failed command was relabeled"):
            self.verify()

    def test_original_differential_failure_cannot_be_relabeled_success(self):
        self.stage("E2.original-differential")["exit_code"] = 0
        self.write_receipt()
        with self.assertRaisesRegex(ValueError, "failed command was relabeled"):
            self.verify()

    def test_missing_raw_reference_case_is_rejected(self):
        path = self.evidence / "E2.raw-observations.log"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        rows = [row for row in rows if not (row["kind"] == "reference"
                and row["case"] == "comp2.add-carry")]
        self.replace_log("E2.raw-observations", "".join(json.dumps(row) + "\n" for row in rows))
        with self.assertRaisesRegex(ValueError, "raw observation inventory mismatch"):
            self.verify()

    def test_raw_register_conflict_cannot_hide_behind_empty_differences(self):
        path = self.evidence / "E2.raw-observations.log"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        target = next(row for row in rows if row["kind"] == "target"
                      and row["case"] == "comp2.add-carry")
        target["observation"]["regs"]["eax"] = 1
        target["differences"] = []
        self.replace_log("E2.raw-observations", "".join(json.dumps(row) + "\n" for row in rows))
        with self.assertRaises(ValueError):
            self.verify()


if __name__ == "__main__":
    unittest.main()
