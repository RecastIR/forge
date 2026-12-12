"""Shared authentication and case reconstruction, outside timed regions."""
import json
import os
from pathlib import Path
import subprocess
import sys
from stage import HERE, PIN, BASE

C = Path(os.environ["C"]).resolve()
M = Path(os.environ["M"]).resolve()
for path, pin in ((C, PIN), (M, BASE)):
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path).decode().strip() != pin:
        raise ValueError(path)
    subprocess.run(["git", "diff", "--exit-code", "HEAD"], cwd=path, check=True)
sys.path.insert(0, str(C / "docs/research/tooling-architecture/junit-integration"))
import current
import measure_boundary as bench

frozen = json.loads((current.HERE / "current.json").read_bytes())
run = frozen["producer"]["run_id"]
os.environ["FORGE_TEST_RUN_ID"] = run
os.environ.pop("GITHUB_STEP_SUMMARY", None)
results = HERE / "results"


def cases(work):
    checksum, inputs = current.archive(work)
    current.same(checksum, frozen["archive_sha256"])
    for preset, pair in inputs.items():
        for name, xml, inventory, status, shadow, _ in current.controls(preset, *pair):
            row, = [r for r in frozen["observations"] if (r["preset"], r["case"]) == (preset, name)]
            current.same((current.digest(xml), current.digest(inventory), status, shadow),
                         (row["xml_sha256"], row["inventory_sha256"], row["python_exit"], row["shadow_exit"]))
            folder = work / (preset + "-" + name)
            folder.mkdir()
            (folder / current.INVENTORY).write_bytes(inventory)
            (folder / current.REPORT).write_bytes(xml)
            yield row, folder / current.REPORT


def python(preset, path):
    return [sys.executable, "-B", M / current.ORACLE, "--preset", preset, "--suite",
            "release" if preset == "release" else "native", path]
