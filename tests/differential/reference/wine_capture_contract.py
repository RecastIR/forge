"""Capture-parent failure attribution, run inside the pinned reference image.

test_wine.py starts this script in the reference container, so it exercises the
image's real /opt/forge/capture.exe under the pinned Wine. Each failure category
must leave its own complete `failure` record and exit status, and a record that
cannot be published must be reported on stderr. A nonzero status without either
remains unattributed: it does not by itself identify a failure below the parent.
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
        self.assertEqual((record["failure_record"]["state"], record["attribution"]), ("valid", "capture-parent"))
        self.assertIn("detail=create-process", record["parent_failure"])
        # The established stderr report is unchanged for provider_pair's interpretation.
        self.assertIn(b"Windows loader startup failure", caught.exception.stderr)

    def test_usage_error_has_its_own_status_and_record(self):
        with tempfile.TemporaryDirectory() as work:
            result = run_parent(work)
            self.assertEqual(result.returncode, 64, result.stderr)
            self.assertTrue((Path(work) / "failure").read_text().startswith("category=usage "))

    def test_unpublishable_record_is_reported_on_stderr(self):
        with tempfile.TemporaryDirectory() as work:
            os.chmod(work, 0o555)
            try:
                result = run_parent(work)
            finally:
                os.chmod(work, 0o755)
            self.assertEqual(result.returncode, 64, result.stderr)
            self.assertFalse((Path(work) / "failure").exists())
            state, attribution = crt_streams.classify_failure_record(result.returncode, None, False, result.stderr)
            self.assertEqual((state["state"], state["step"], attribution), ("publication-failed", "create",
                                                                             "capture-parent"))

    def test_missing_command_line_is_a_capture_failure(self):
        with tempfile.TemporaryDirectory() as work:
            result = run_parent(work, r"Z:\absent.exe", "65536", "inherit")
            self.assertEqual(result.returncode, 3, result.stderr)
            self.assertTrue((Path(work) / "failure").read_text().startswith("category=capture "))
            self.assertFalse((Path(work) / "failure.tmp").exists())
            self.assertFalse((Path(work) / "ready").exists())


if __name__ == "__main__":
    unittest.main()
