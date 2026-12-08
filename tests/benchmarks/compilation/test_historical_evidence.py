"""Verify all retained BUILD captures against complete local Git history.

Run this separately from the hermetic CTest suite. The existing quality-linux
job supplies fetch-depth: 0; missing history fails explicitly, never skips or
substitutes current source files. No native binaries or network access are used.
"""

import tempfile
import unittest
from zipfile import ZipFile

import verify


ARCHIVES = verify.ROOT / "docs/research/compilation-scalability"
FINAL = "native-a36f45f-observer-qualification.zip"


class RetainedHistoricalEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        history = verify.History(verify.ROOT)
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
                self.assertTrue(result["measurement_outcomes"]["experiment_inventory"]["matrix_complete"])
                if reason:
                    self.assertIn(reason, result["historical_integrity"]["reason"])
                    self.assertEqual(result["measurement_outcomes"]["qualification"]["measurement_integrity"], "failed")
                if archive_name == FINAL:
                    qualification = result["historical_integrity"]["observer_qualification"]
                    self.assertEqual(qualification["cleanup_scans"], 4)
                    self.assertEqual(qualification["nonterminal_states"], ["?<E"] * 3)
                    self.assertEqual(qualification["final_members"], [])
                    self.assertEqual(qualification["timeout_cells"], 20)


if __name__ == "__main__":
    unittest.main()
