"""Reproduction-driver contracts: every launch is recorded and any failure fails the arm."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reliability  # noqa: E402

HARNESS = '''
import subprocess

def launch(pe, args, wine, **streams):
    if args == ["47"]:
        raise subprocess.TimeoutExpired([pe], 20)
    if args == ["11"] and "stdout" in streams:
        streams["stdout"].write(b"file")
    return subprocess.CompletedProcess([pe], 42, b"out", b"")
'''


class Driver(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "harness").mkdir()
        (self.root / "harness/crt_streams.py").write_text(textwrap.dedent(HARNESS))
        self.addCleanup(sys.modules.pop, "crt_streams", None)

    def run_arm(self, *arguments):
        with contextlib.redirect_stdout(io.StringIO()):
            return reliability.main(["run", "--arm", "windows-isolated", "--harness", str(self.root / "harness"),
                                     "--executables", str(self.root), *arguments])

    def test_rounds_record_every_launch_and_timeouts_fail_the_arm(self):
        status = self.run_arm("--rounds", "2", "--output", str(self.root / "out"))
        summary = json.loads((self.root / "out/summary.json").read_text())
        launches = (self.root / "out/launches.jsonl").read_text().splitlines()
        arm = reliability.ARMS["windows-isolated"]
        self.assertEqual((status, summary["rounds"], summary["launches"], len(launches)),
                         (1, 2, 2 * len(arm), 2 * len(arm)))
        self.assertEqual(summary["failures"], 4)
        self.assertEqual(summary["labels"]["stream-47-pipe"]["outcomes"], {"timeout": 2})
        self.assertEqual(summary["labels"]["stream-11-file"]["outcomes"], {"completed": 2})
        self.assertEqual(summary["labels"]["stream-11-file"]["distinct_observations"], 1)
        self.assertNotEqual(json.loads(launches[0])["observation"], json.loads(launches[1])["observation"])

    def test_summary_flags_unstable_observations(self):
        records = [{"label": "a", "outcome": "completed", "observation": name, "seconds": 0.1} for name in "xy"]
        summary = reliability.summarize(records)
        self.assertEqual((summary["failures"], summary["unstable_labels"]), (0, ["a"]))

    def test_near_misses_count_slow_successes(self):
        records = [{"label": "a", "outcome": "completed", "observation": "x", "seconds": seconds}
                   for seconds in (0.1, 1.5, 6.0)]
        self.assertEqual(reliability.summarize(records)["labels"]["a"]["near_misses"], {"1.0": 2, "5.0": 1})

    def test_combine_counts_container_failures_without_records(self):
        rounds = self.root / "rounds"
        for name, status, records in (("1", "0", [{"label": "a", "outcome": "completed", "observation": "x",
                                                    "seconds": 0.1}]), ("2", "125", [])):
            (rounds / name).mkdir(parents=True)
            (rounds / name / "container-status").write_text(status + "\n")
            (rounds / name / "launches.jsonl").write_text("".join(json.dumps(row) + "\n" for row in records))
        (rounds / "3").mkdir()
        with contextlib.redirect_stdout(io.StringIO()):
            status = reliability.main(["combine", str(rounds), "--arm", "wine-isolated",
                                       "--output", str(self.root / "out")])
        summary = json.loads((self.root / "out/summary.json").read_text())
        self.assertEqual((status, summary["rounds"], summary["container_failures"], summary["failures"]),
                         (1, 3, ["2", "3"], 0))

    def test_an_empty_measurement_is_not_a_pass(self):
        with contextlib.redirect_stdout(io.StringIO()):
            status = reliability.publish(
                type("Options", (), {"output": self.root / "out", "arm": "wine-isolated", "label": ""})(), [], {})
        self.assertEqual(status, 1)

    def test_errors_are_recorded_by_type(self):
        def broken(pe, args, wine, **streams):
            raise subprocess.CalledProcessError(1, [pe])

        record = reliability.measure(broken, self.root, ("x", "x.exe", [], "pipe"), None)
        self.assertEqual(record["outcome"], "error")
        self.assertTrue(record["error"].startswith("CalledProcessError: "))


if __name__ == "__main__":
    unittest.main()
