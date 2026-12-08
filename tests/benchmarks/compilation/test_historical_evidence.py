"""Verify all retained BUILD captures against complete local Git history.

Run this separately from the hermetic CTest suite. The existing quality-linux
job supplies fetch-depth: 0; missing history fails explicitly, never skips or
substitutes current source files. No native binaries or network access are used.
"""

import json
from pathlib import Path
import shutil
import tempfile
import unittest
from zipfile import ZipFile

import contracts
from evidence_fixtures import completion, write_json
import summarize
import verify


ARCHIVES = verify.ROOT / "docs/research/compilation-scalability"
FINAL = "native-a36f45f-observer-qualification.zip"


class RetainedHistoricalEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        history = verify.History(verify.ROOT, timeout=contracts.GIT_TIMEOUT_SECONDS)
        if history.shallow:
            raise AssertionError("Historical BUILD evidence requires full local Git history; "
                                 "use actions/checkout with fetch-depth: 0 or supply a complete checkout.")

    def test_all_retained_capture_categories_keep_their_outcome(self):
        cases = (("native-2eeb9eb-evidence.zip", "passed", None),
                 ("native-177c453-validation-failure.zip", "failed", "[Errno 3] No such process"),
                 ("native-673631e-validation-failure.zip", "failed", "[Errno 1] Operation not permitted"),
                 (FINAL, "passed", None))
        for archive_name, expected, reason in cases:
            with self.subTest(archive=archive_name), tempfile.TemporaryDirectory() as temporary:
                with ZipFile(ARCHIVES / archive_name) as archive:
                    archive.extractall(temporary)
                result = verify.verify_capture(temporary)
                self.assertEqual(result["status"], expected, result["historical_integrity"].get("reason"))
                inventory = result["measurement_outcomes"]["experiment_inventory"]
                self.assertTrue(inventory["matrix_complete"])
                self.assertEqual(inventory["expected_workloads"], 42)
                self.assertEqual(inventory["expected_cells"], 188)
                self.assertEqual(inventory["attempted_cells"], 188)
                self.assertEqual(result["measurement_outcomes"]["calibration"]["cells"], 24)
                self.assertEqual(result["measurement_outcomes"]["calibration"]["successful_cells"], 24)
                if reason:
                    self.assertIn(reason, result["historical_integrity"]["reason"])
                    self.assertEqual(result["measurement_outcomes"]["qualification"]["measurement_integrity"], "failed")
                if archive_name == FINAL:
                    qualification = result["historical_integrity"]["observer_qualification"]
                    self.assertEqual(qualification["cleanup_scans"], 4)
                    self.assertEqual(qualification["nonterminal_states"], ["?<E"] * 3)
                    self.assertEqual(qualification["final_members"], [])
                    self.assertEqual(qualification["timeout_cells"], 20)

    def test_consistently_reduced_capture_cannot_replace_hosted_experiment(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with ZipFile(ARCHIVES / "native-2eeb9eb-evidence.zip") as archive:
                archive.extractall(root)
            manifest = json.loads((root / "manifest.json").read_text())
            capture = json.loads((root / "capture.json").read_text())
            rows = json.loads((root / "results.json").read_text())
            original_digests = json.loads((root / "sha256.json").read_text())
            removed = {row["workload"] for row in rows if row["workload"].startswith("independent-")}
            rows = [row for row in rows if row["workload"] not in removed]
            configuration = manifest["configuration"]
            configuration["families"] = ",".join(family for family in configuration["families"].split(",")
                                                  if family != "independent")
            for workload in removed:
                (root / f"{workload}-input.json").unlink()
                shutil.rmtree(root / "inputs" / workload, ignore_errors=True)
                for path in (root / "runs").glob(workload + "-*"):
                    shutil.rmtree(path)
            write_json(root / "manifest.json", manifest)
            write_json(root / "results.json", rows)
            original_completion = json.loads((root / "completion.json").read_text())
            write_json(root / "completion.json", completion(rows, wall_seconds=original_completion["wall_seconds"]))

            # Rehash all surviving observations and regenerate the derived
            # summary. A coherent smaller local experiment is valid; the
            # pinned hosted configuration must reject this substitution.
            (root / "summary.json").unlink()
            removed_prefixes = tuple(prefix for workload in removed
                                     for prefix in (f"inputs/{workload}/", f"runs/{workload}-"))
            removed_inputs = {f"{workload}-input.json" for workload in removed}
            # Preserve declarations for still-selected omitted products,
            # including calibration input/output identities.
            digests = {name: digest for name, digest in original_digests.items()
                       if name != "summary.json" and name not in removed_inputs
                       and not name.startswith(removed_prefixes)}
            digests.update({path.relative_to(root).as_posix(): summarize.digest(path)
                            for path in root.rglob("*") if path.is_file()
                            and path.name not in {"sha256.json", "capture.json"}})
            write_json(root / "sha256.json", digests)
            local = summarize.summarize(root)
            self.assertTrue(local["validation"]["passed"], local["validation"]["errors"])
            self.assertTrue(local["experiment_inventory"]["matrix_complete"])
            self.assertEqual(local["experiment_inventory"]["expected_workloads"], 37)
            self.assertEqual(local["experiment_inventory"]["expected_cells"], 166)
            write_json(root / "summary.json", local)
            digests["summary.json"] = summarize.digest(root / "summary.json")
            write_json(root / "sha256.json", digests)
            capture["retained_file_sha256"] = {
                path.relative_to(root).as_posix(): summarize.digest(path)
                for path in root.rglob("*") if path.is_file() and path != root / "capture.json"}
            write_json(root / "capture.json", capture)

            contract = contracts.resolve_contract(manifest, verify.History(
                                                  verify.ROOT, timeout=contracts.GIT_TIMEOUT_SECONDS),
                                                  hosted_workflow=capture["run"]["workflow"])
            hosted = summarize.summarize(root, contract=contract)
            self.assertFalse(hosted["validation"]["passed"])
            self.assertTrue(any("historical workflow" in problem
                                for problem in hosted["experiment_inventory"]["errors"]),
                            hosted["experiment_inventory"]["errors"])
            result = verify.verify_capture(root)
            self.assertEqual(result["status"], "failed")
            self.assertNotIn("digest mismatch", result["historical_integrity"]["reason"])


if __name__ == "__main__":
    unittest.main()
