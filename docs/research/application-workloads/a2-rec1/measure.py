"""Measure the unchanged A2.1 PE-entry command in fresh processes."""
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys


def measure(observer, tree, config, destination):
    data = (tree / "bin/qrencode.exe").read_bytes()
    manifest = json.loads(Path("tests/differential/workloads/qrencode/images.json").read_text())
    if manifest[config] != dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest()):
        raise ValueError("wrong PE identity")
    samples = []
    diagnostic = None
    for i in range(11):
        result = subprocess.run([observer, "lift", "bin/qrencode.exe"], cwd=tree,
                                capture_output=True, timeout=30)
        if result.returncode != 1 or result.stdout or (tree / "qr-native").exists():
            raise ValueError(f"unexpected admission outcome {result.returncode}")
        failure, profile = map(json.loads, result.stderr.splitlines())
        if diagnostic is not None and diagnostic != failure:
            raise ValueError("admission changed within a measurement")
        diagnostic = failure
        recovery, = [s for s in profile["stages"] if s["stage"] == "recovery"]
        if not recovery["complete"] or not recovery["failed"]:
            raise ValueError("expected a completed measurement of rejected recovery")
        if i:
            samples.append([round(recovery["wall_seconds"] * 1e6),
                            round(recovery["parent_cpu_seconds"] * 1e6),
                            recovery["parent_lifetime_peak_rss_end_bytes"]])
    summary = [[min(v), statistics.median(v), max(v)] for v in zip(*samples)]
    destination.mkdir(parents=True, exist_ok=True)
    (destination / f"{config}.jsonl").write_bytes(result.stderr)
    record = dict(columns=["wall_us", "parent_cpu_us", "lifetime_peak_rss_bytes"],
                  samples=samples, min_median_max=summary)
    (destination / f"{config}-cost.json").write_text(json.dumps(record, indent=2) + "\n")
    print(config, diagnostic["message"], summary)


if __name__ == "__main__":
    exe, images, out = map(Path, sys.argv[1:])
    for configuration in ("Debug", "Release"):
        measure(exe.resolve(), images / (configuration + "-1"), configuration, out)
