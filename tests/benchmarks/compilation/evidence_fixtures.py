"""Small copied native records for offline evidence tests; never executes products."""

import copy
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = ROOT / "docs/research/compilation-scalability/native-a36f45f-observer-qualification.zip"


@lru_cache(maxsize=4)
def native_records(workload="wide-1000"):
    names = (f"{workload}-O0-r1", f"{workload}-O2-r1")
    with ZipFile(ARCHIVE) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        family, size = workload.rsplit("-", 1)
        manifest["configuration"].update(families=family, sizes=size, repetitions=1, inputs=None)
        rows = [json.loads(archive.read(f"runs/{name}/receipt.json")) for name in names]
        source = json.loads(archive.read(f"{workload}-input.json"))
        logs = {f"runs/{name}/{stream}.txt": archive.read(f"runs/{name}/{stream}.txt")
                for name in names for stream in ("stdout", "stderr")}
    return manifest, rows, source, logs


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def write_rows(root, rows):
    write_json(root / "results.json", rows)
    for row in rows:
        if "receipt" in row:
            write_json(root / "runs" / row["id"] / "receipt.json", row)


def completion(rows, *, wall_seconds=1):
    return {"cells": len(rows), "statuses": {status: sum(row["status"] == status for row in rows)
                                             for status in sorted({row["status"] for row in rows})},
            "wall_seconds": wall_seconds, "native_environment": True,
            "successful_native_cells": sum(row["status"] == "passed" for row in rows)}


def write_native_experiment(root, *, keep_output=False, workload="wide-1000"):
    manifest, rows, source, logs = copy.deepcopy(native_records(workload))
    root.mkdir(parents=True, exist_ok=True)
    write_json(root / "manifest.json", manifest)
    write_json(root / f"{workload}-input.json", source)
    for relative, content in logs.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    if keep_output:
        # These are test bytes, not native products. Size is kept coherent with
        # the recorded counter so the artifact-hash negative control is isolated.
        for row in rows:
            path = root / "runs" / row["id"] / "work/program"
            path.parent.mkdir(parents=True, exist_ok=True)
            content = b"x" * row["output_bytes"]
            path.write_bytes(content)
            row["output_sha256"] = hashlib.sha256(content).hexdigest()
    write_rows(root, rows)
    write_json(root / "completion.json", completion(rows))
    return manifest, rows, source
