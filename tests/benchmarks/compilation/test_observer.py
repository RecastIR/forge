"""Live POSIX observer checks, separate from the compiler's offline test sandbox."""

from pathlib import Path
import sys
import tempfile
import unittest

import measure


class ObserverTests(unittest.TestCase):
    def test_process_tree_and_nonzero_exit(self):
        code = ("import subprocess,sys,time; "
                "child=subprocess.Popen([sys.executable,'-c','import time; a=bytearray(24000000); time.sleep(.25)']); "
                "a=bytearray(12000000); time.sleep(.2); child.wait(); sys.exit(7)")
        with tempfile.TemporaryDirectory() as temporary:
            receipt = measure.measure([sys.executable, "-c", code], Path(temporary) / "run", interval=.01)
        self.assertEqual(receipt["returncode"], 7)
        self.assertIsNone(receipt["stop_reason"])
        self.assertFalse(receipt["sampling_errors"])
        self.assertGreaterEqual(len(receipt["processes"]), 2)
        self.assertEqual(receipt["sampled_process_group_peak_rss_bytes"],
                         max(row["rss_bytes"] for row in receipt["samples"]))
        self.assertGreater(max(row["processes"] for row in receipt["samples"]), 1)

    def test_timeout_is_classified_and_group_reaped(self):
        with tempfile.TemporaryDirectory() as temporary:
            receipt = measure.measure([sys.executable, "-c", "import time; time.sleep(10)"],
                                      Path(temporary) / "run", timeout=.05, interval=.01)
        self.assertEqual(receipt["stop_reason"], "timeout")
        self.assertLess(receipt["returncode"], 0)
        self.assertFalse(receipt["sampling_errors"])
        self.assertFalse([row for row in measure.process_rows() if row["pgid"] == receipt["pid"]])

    def test_timeout_kills_external_children(self):
        code = ("import subprocess,sys,time; "
                "subprocess.Popen([sys.executable,'-c','import time; time.sleep(10)']); time.sleep(10)")
        with tempfile.TemporaryDirectory() as temporary:
            receipt = measure.measure([sys.executable, "-c", code], Path(temporary) / "run",
                                      timeout=.1, interval=.01)
        self.assertEqual(receipt["stop_reason"], "timeout")
        self.assertFalse(receipt["sampling_errors"])
        self.assertFalse([row for row in measure.process_rows() if row["pgid"] == receipt["pid"]
                          and not row["state"].startswith(("Z", "X"))])


if __name__ == "__main__":
    unittest.main()
