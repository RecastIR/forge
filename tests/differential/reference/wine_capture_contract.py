"""Capture-parent failure attribution, run inside the pinned reference image.

test_wine.py starts this script in the reference container, so it exercises the
image's real /opt/forge/capture.exe under the pinned Wine. Each failure category
must leave its own `failure` record and exit status; a nonzero status without a
record therefore identifies a failure below the capture parent.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crt_streams  # noqa: E402

WINE = os.environ.get("FORGE_WINE", "/usr/lib/wine/wine64")
PARENT = r"Z:\opt\forge\capture.exe"


def run_parent(work, *arguments):
    return subprocess.run([WINE, PARENT, *arguments], cwd=work, capture_output=True, timeout=120)


class CaptureParentFailures(unittest.TestCase):
    def test_missing_program_is_a_reported_loader_failure(self):
        with self.assertRaises(crt_streams.CaptureParentFailure) as caught:
            crt_streams.launch(Path("/nonexistent/absent.exe"), [], WINE, capture_output=True)
        record = caught.exception.record
        self.assertEqual((record["parent_exit"], record["ready"], record["exit_record"]), (1, False, False))
        self.assertTrue(record["parent_failure"].startswith("category=loader "), record)
        self.assertIn("detail=create-process", record["parent_failure"])
        # The established stderr report is unchanged for provider_pair's interpretation.
        self.assertIn(b"Windows loader startup failure", caught.exception.stderr)

    def test_usage_error_has_its_own_status_and_record(self):
        with tempfile.TemporaryDirectory() as work:
            result = run_parent(work)
            self.assertEqual(result.returncode, 64, result.stderr)
            self.assertTrue((Path(work) / "failure").read_text().startswith("category=usage "))

    def test_missing_command_line_is_a_capture_failure(self):
        with tempfile.TemporaryDirectory() as work:
            result = run_parent(work, r"Z:\absent.exe", "65536", "inherit")
            self.assertEqual(result.returncode, 3, result.stderr)
            self.assertTrue((Path(work) / "failure").read_text().startswith("category=capture "))
            self.assertFalse((Path(work) / "ready").exists())


if __name__ == "__main__":
    unittest.main()
