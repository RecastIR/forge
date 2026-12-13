"""Synthetic F1 witnesses. Use only the unmodified reviewed Q1 publication."""
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

revision = "478aa9966a6b72d4386ff12b324983ebaa7403b6"
assert subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip() == revision
assert not subprocess.check_output(["git", "status", "--porcelain"])
sys.path[:0] = ["tools", "tests/integration"]
import trial_sampling as live
import trial_evidence as reader
from test_qualify_native_ctest import QualificationEvidence, qualification as runner

ps = """42 1 42 100 S Sun Dec 13 10:00:00 2026 root
43 42 43 20 S Sun Dec 13 10:00:00 2026 child"""
token = (43, 123, 456)


def readback():
    fixture = QualificationEvidence()
    try:
        fixture.setUp()
        fixture.write_trial(1, 1, samples=1)
        trial = runner.trial_dir(fixture.evidence, 1, 1)
        data = runner.read_json(trial / "resources.json")
        receipt = runner.read_json(trial / "retirement.json")
        key = receipt["binding"]
        result = {}
        for label, parent in (("foreign", 1), ("detached", 42)):
            peak = data["peak_rss"]
            peak["processes"] = [dict(pid=42, parent=1, group=42, rss_kib=100),
                                 dict(pid=43, parent=parent, group=43, rss_kib=20)]
            peak["rss_kib"] = 120
            with gzip.open(trial / "processes.jsonl.gz", "wt") as stream:
                stream.write(json.dumps(peak) + "\n")
            for clear, errors in ((False, []), (True, []), (True, ["detached or reused process identity still present"])):
                data.update(family_clear=clear, sample_errors=errors)
                runner.write_json(trial / "resources.json", data)
                row = runner.read_trial(trial, runner.configured_commands(
                    runner.read_json(fixture.evidence / "setup/inventory.json")["tests"], "dev"), "dev", key)
                result[f"{label} clear={clear} errors={bool(errors)}"] = dict(
                    complete=row["complete"], errors=row["errors"], peak=peak)
        return result
    finally:
        fixture.doCleanups()


class Probe:
    def __init__(self, command):
        self.command = command

    def poll(self):
        if self.command != live.PS and mode == "memory_failure":
            raise ValueError("memory failed")
        return dict(exit=0, stdout=ps if self.command == live.PS else "ok", stderr="")

    def close(self):
        pass


def sample(mode, final):
    observations = []
    def lookup(pid):
        observations.append(pid)
        if mode == "identity_failure" or len(observations) > 1 and final == "error":
            raise PermissionError("lookup")
        if len(observations) == 1 or final == "present":
            return token
        return (43, 123, 457) if final == "changed" else None

    with tempfile.TemporaryDirectory() as folder, patch.object(live, "Probe", Probe), \
            patch.object(live, "identity", lookup), patch.object(live.time, "monotonic_ns", return_value=10):
        path = Path(folder) / "trace.gz"
        sampler = live.Sampler(path)
        sampler.start(42, 0)
        sampler.tick()
        if mode in ("committed", "memory_failure"):
            sampler.tick()
            if mode == "committed":
                sampler.tick()
        sampler.stop()
        return dict(lookups=observations, outside=sampler.outside, family_clear=sampler.data["family_clear"],
                    errors=sampler.errors, trace=[json.loads(line) for line in gzip.open(path, "rt")])


samples = {}
for mode in ("committed", "identity_failure", "memory_failure", "discarded"):
    for final in ("absent", "present", "changed", "error"):
        samples[mode + " " + final] = sample(mode, final)
table = live.process_table(ps.replace("43 42", "43 1") + "\n44 43 44 5 S Sun Dec 13 10:00:00 2026 grandchild")
with patch.object(live, "identity", return_value=token):
    attributed = [r["pid"] for r in live.process_family(42, table, {43: token})]
print(json.dumps(dict(revision=revision, reader=readback(), sampler=samples, retained_parent=attributed),
                 sort_keys=True, indent=2))
