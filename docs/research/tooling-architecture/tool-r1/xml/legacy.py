"""Measure the unmodified #112 parser in a disposable copy."""
import os
from pathlib import Path
import shutil
import tempfile

from experiment import C, HERE, inputs, profile, run, sample, store


def baseline(root, reports):
    path = root / "reader112"
    shutil.copytree(C / "tools/ctest-junit", path)
    shutil.copy(C / "tools/go.mod", path)
    shutil.copy(HERE / "testdata/legacy_test.go", path)
    # The pinned reader lacks the internal ordered-stream extension.
    harness = (HERE / "testdata/profile_test.go").read_text().replace('"reflect"', '')
    (path / "profile_test.go").write_text(
        harness[:harness.index("func TestStreams")] + harness[harness.index("func cpu"):])
    run("go", "test", "-mod=readonly", "-buildvcs=false", "-c", "-o", "sample", ".", cwd=path)
    print(run("./sample", cwd=path).decode())
    store("legacy.json", {k: sample(path, k, v) for k, v in reports.items()})
    timing = run("./sample", "-test.run=^$", "-test.bench=BenchmarkReplay", "-test.benchmem",
                 "-test.benchtime=100ms", "-test.count=5", cwd=path,
                 env=dict(os.environ, REPORT=str(reports["dev"])))
    store("components.json", timing.decode().splitlines())
    store("legacy-profile.json", profile(path, "dev", reports["dev"]))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        baseline(Path(directory), inputs(Path(directory))[1])
