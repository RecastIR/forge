"""Synthetic children only, no fixture executions or real watchdog expirations."""
from collections import Counter
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from trials import ORDER, OWNER, diff, gated, native, successful


class DiagnosticControls(unittest.TestCase):
    def exercise(self, missing=False, child="print(42)"):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            ir = folder / "toy"
            ir.write_bytes(b"synthetic")
            tool = folder / "missing" if missing else sys.executable
            journal = io.StringIO()
            rows = []
            with patch.object(native, "build", return_value=(tool, ir)), gated(rows, journal):
                for variant in diff.VARIANTS:
                    diff.run_variant(ir, "decimal_pairs", ["-B", "-c", child],
                                     native.Observation(0, b"42\n", b""), folder / variant,
                                     {"build_config": "release"}, variant, Counter())
            self.assertEqual(diff.VARIANTS, ORDER)
            self.assertIsNone(sys.monitoring.get_tool(sys.monitoring.PROFILER_ID))
            self.assertEqual(rows, [json.loads(line) for line in journal.getvalue().splitlines()])
            return rows

    def test_exact_streams_and_order(self):
        rows = self.exercise()
        self.assertEqual([r["variant"] for r in rows], list(ORDER))
        for row in rows:
            self.assertTrue(successful(row["report"]))
            names = [e[1] for e in row["events"]]
            wanted = ("launch launched registered deadline select read wait kqueue observed cleanup terminate "
                      "reap reaped absent settled publish published").split()
            self.assertEqual(list(dict.fromkeys(names)), wanted)
            self.assertCountEqual([e[2:] for e in row["events"] if e[1] == "read"],
                                  [["stdout", 3], ["stdout", 0], ["stderr", 0]])

    def test_launch_failure(self):
        row, = self.exercise(missing=True)
        self.assertEqual(row["report"]["execution_outcome"], "unavailable")
        self.assertNotIn("launched", [e[1] for e in row["events"]])

    def test_stop_after_wait_timeout_or_observer_failure(self):
        for error, outcome in ((subprocess.TimeoutExpired("toy", 10), "timeout"),
                               (OSError("test observation"), "observer_failure")):
            # Keep our leader alive after EOF. A real exit racing the artificial
            # wait exception can legitimately produce an unconfirmed cleanup.
            with patch.object(OWNER, "wait", side_effect=error):
                row, = self.exercise(child="import os,time; os.write(1,b'42\\n'); "
                                            "os.close(1); os.close(2); time.sleep(30)")
            self.assertEqual(row["variant"], "baseline")
            self.assertEqual(row["report"]["execution_outcome"], outcome)
            self.assertEqual(row["report"]["cleanup"]["status"], "confirmed")
            self.assertEqual(row["report"]["cleanup"]["returncode"], -9)
            self.assertFalse(row["report"]["cleanup"]["exit_observed"])
            self.assertEqual(row["report"]["stages"]["comparison"], "not_run")
            self.assertIn("stdout.bin", row["files"])

    def test_unconfirmed_cleanup_stops(self):
        class Worker:
            stop = native.ActiveProcesses()

        token = native.current_worker.set(Worker())
        try:
            with patch.object(Worker.stop, "remove", side_effect=ValueError("test release")):
                row, = self.exercise()
            self.assertEqual(row["report"]["cleanup"]["status"], "unconfirmed")
            self.assertTrue(row["report"]["cleanup"]["direct_reaped"])
        finally:
            native.current_worker.reset(token)


if __name__ == "__main__":
    unittest.main(verbosity=2)
