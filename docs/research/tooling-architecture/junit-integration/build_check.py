"""Check whether the TOOL.1 mechanics transfer, only in a disposable checkout."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[4]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(repo):
    subprocess.run(["git", "init", "-q", repo], check=True)
    shutil.copytree(ROOT / "tools/ctest-junit", repo / "tools/ctest-junit")
    module = repo / "tools/go.mod"
    shutil.copyfile(ROOT / "tools/go.mod", module)
    original = (ROOT / "tools/build-shared-scalar.sh").read_text()
    script = repo / "tools/build-ctest-junit.sh"
    script.write_text(original.replace("shared-scalar", "ctest-junit"))
    subprocess.run(["git", "add", "tools"], cwd=repo, check=True)
    output = repo / "relative root"
    binary = output / "tools/bin/ctest-junit"

    def build(folder, success=True):
        env = dict(os.environ, BUILD_ROOT=str(folder), GOFLAGS="-x -badflag", GOWORK="bad-work-file",
                   GOOS="bad", GOARCH="bad", GOTOOLCHAIN="bad")
        result = subprocess.run(["sh", script], cwd=repo, env=env, capture_output=True, timeout=120)
        if (result.returncode == 0) != success:
            raise ValueError(result.stderr)
        return result.returncode

    results = dict(relative_spaces_hostile_env=build(output.name))
    expected = sha(ROOT / "build/tools/bin/ctest-junit")
    if sha(binary) != expected:
        raise ValueError("wrong initial executable")
    results["binary_sha256"] = expected
    with ThreadPoolExecutor(max_workers=2) as pool:
        results["absolute_concurrent"] = list(pool.map(build, [output, output]))
    if sha(binary) != expected:
        raise ValueError("concurrent publication changed bytes")
    change = repo / "tools/ctest-junit/main.go"
    before = change.read_text()
    change.write_text(before + "\ninvalid build control\n")
    results["failed_rebuild"] = build(output, False)
    if sha(binary) != expected:
        raise ValueError("replaced on failure")
    results["old_preserved"] = True
    change.write_text(before.replace("usage: ctest-junit", "example: ctest-junit"))
    results["source_change"] = build(output)
    if sha(binary) == expected:
        raise ValueError("stale executable")
    results["changed_sha256"] = sha(binary)
    binary.write_text("other")
    results["unrelated_destination"] = build(output, False)
    if binary.read_text() != "other":
        raise ValueError("unrelated file overwritten")
    results["tracked_root"] = build("tools/output", False)
    module.write_text(module.read_text().replace("go1.27.4", "go1.27.5"))
    results["pin_mismatch"] = build(output, False)
    if list(binary.parent.glob(".ctest-junit.*")):
        raise ValueError("incomplete cleanup")
    return results


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT / "build", prefix="probe space ") as work:
        print(json.dumps(inspect(Path(work)), indent=2))
