"""Verify full CLI/stage parity without touching frozen declarations."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from inputs import C, current, cases


def compare(directory, prefix, row, path):
    summary = directory / "stage"
    summary.write_bytes(b"")
    proc = subprocess.run([*prefix, "admit", C, row["preset"], path, "1"], capture_output=True,
                          env=os.environ | {"GITHUB_STEP_SUMMARY": str(summary)}, timeout=10)
    want = row["python_stderr"].encode()
    expected = row["python_exit"], b"", want, want.splitlines(keepends=True)[0]
    actual = proc.returncode, proc.stdout, proc.stderr, summary.read_bytes()
    if actual != expected:
        raise ValueError((row["preset"], row["case"], expected, actual))
    return dict(preset=row["preset"], case=row["case"], status=proc.returncode,
                stderr=current.digest(proc.stderr), note=current.digest(summary.read_bytes()))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        observations = [compare(Path(tmp), sys.argv[1:], row, path) for row, path in cases(Path(tmp))]
        print(len(observations), "exact current outcomes")
