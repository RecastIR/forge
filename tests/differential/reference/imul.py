"""Native Windows observation of the exact ordinary integer fixtures, using the existing owner.

The coverage owner reopens the raw streams and inputs. This module never imports
an asserted qualification outcome and does not replace the ordinary Wine stage.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
SUITE = ROOT / "tests/differential"
sys.path.insert(0, str(SUITE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from comparison import Observation, differences
from manifests import unique_keys
import crt_streams
import lifecycle

MEMORY_FIXTURES = tuple("memory_" + form for form in ("and32mi", "cmp32mr", "cmp32mi", "cmp64mi32", "or32rm"))
SCHEMA = "forge.imul-windows.v1"
MANIFEST = SUITE / "manifests/arithmetic_imul_immediate.json"
SOURCES = ("tests/differential/reference/imul.py", "tests/differential/reference/crt_streams.py",
           "tests/differential/reference/lifecycle.py", "tests/differential/reference/lifecycle_windows.py",
           "tests/differential/comparison.py")


def fixture_spec(fixture):
    if fixture == "imul_immediate":
        return MANIFEST, SCHEMA
    require(fixture in MEMORY_FIXTURES, "unknown scalar instruction reference fixture")
    return SUITE / ("manifests/arithmetic_" + fixture + ".json"), "forge." + fixture + "-windows.v1"


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_keys)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inputs(folder, fixture="imul_immediate", *, binary=None):
    return {name: sha(folder / name) for name in (binary or fixture + ".exe", "build.json", "SHA256SUMS")}


def capture(binaries, output, fixture="imul_immediate", *,
            manifest_path=None, binary=None, schema=None, sources=SOURCES):
    require(sys.platform == "win32" and platform.machine().lower() in {"amd64", "x86_64"},
            "Integer reference requires native Windows x64")
    output.mkdir(parents=True, exist_ok=False)
    if manifest_path is None:
        manifest_path, schema = fixture_spec(fixture)
    binary = binary or fixture + ".exe"
    manifest = read(manifest_path)
    receipt = {"schema": schema, "revision": subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "run_id": os.environ["FORGE_TEST_RUN_ID"],
        "fixture_artifact_id": os.environ["FORGE_FIXTURE_ARTIFACT_ID"],
        "host": {"system": platform.system(), "machine": platform.machine(), "version": platform.version()},
        "sources": {path: sha(ROOT / path) for path in sources},
        "manifest_sha256": sha(manifest_path), "args": manifest["args"], "configurations": {}}
    try:
        for config in ("debug", "release"):
            folder = binaries / config
            row = {"inputs": inputs(folder, fixture, binary=binary)}
            receipt["configurations"][config] = row
            try:
                result = crt_streams.launch(folder / binary, manifest["args"],
                                            None, capture_output=True)
                row.update(exit_code=result.returncode, lifecycle=result.lifecycle)
                for stream in ("stdout", "stderr"):
                    (output / f"{config}.{stream}").write_bytes(getattr(result, stream))
            except (lifecycle.LifecycleTimeout, lifecycle.ObserverFailure) as error:
                row.update(error=str(error), lifecycle=error.lifecycle)
                raise
    finally:
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")


def validate_lifecycle(record, args, actual, fixture="imul_immediate", *, binary=None):
    binary = binary or fixture + ".exe"
    require(record["schema"] == lifecycle.SCHEMA and record["platform"] == "win32"
            and record["ownership"] == {"mechanism": "job-object", "limitation": None},
            "Integer reference lacks Windows Job ownership")
    require(isinstance(record["command"], list) and record["command"][1:] == args
            and isinstance(record["command"][0], str) and Path(record["command"][0].replace("\\", "/")).name == binary,
            "Integer reference command differs")
    require(record["outcome"] == record["phase"] == "completed" and record["process_terminated"] is True
            and record["guest_status"] == actual.exit_code and not record["errors"] and not record["failure_kinds"],
            "Integer reference process did not complete")
    require(record["timeout_seconds"] == 20 and record["termination"]["deadline_expired"] is False
            and record["termination"]["ended_by"] == "guest-before-deadline",
            "Integer reference deadline or termination differs")
    require(record["cleanup"] == {"required": False, "status": "not-required",
                                  "membership": {"pids": [], "complete": True, "error": None}},
            "Integer reference retirement is unconfirmed or unexpected descendants ran")
    for name in ("stdout", "stderr"):
        stream = record["streams"][name]
        require(record["redirection"][name] == "pipe" and stream["error"] is None
                and isinstance(stream["eof_seconds"], (int, float))
                and {key: stream[key] for key in ("size", "sha256")} == lifecycle.digest(getattr(actual, name)),
                f"Integer reference {name} is incomplete")


def validate(output, binaries, revision, run_id, fixture_artifact_id, fixture="imul_immediate", *,
             manifest_path=None, binary=None, schema=None, sources=SOURCES):
    receipt = read(output / "receipt.json")
    if manifest_path is None:
        manifest_path, schema = fixture_spec(fixture)
    binary = binary or fixture + ".exe"
    manifest = read(manifest_path)
    require(receipt["schema"] == schema and receipt["revision"] == revision
            and receipt["run_id"] == run_id and receipt["fixture_artifact_id"] == fixture_artifact_id,
            "Integer reference producer identity differs")
    require(receipt["host"]["system"] == "Windows" and isinstance(receipt["host"]["machine"], str)
            and receipt["host"]["machine"].lower() in {"amd64", "x86_64"}, "Integer reference host differs")
    require(receipt["sources"] == {path: sha(ROOT / path) for path in sources}
            and receipt["manifest_sha256"] == sha(manifest_path) and receipt["args"] == manifest["args"],
            "Integer reference source, manifest or argument identity differs")
    require(isinstance(receipt["configurations"], dict) and set(receipt["configurations"]) == {"debug", "release"}, "Integer reference configurations incomplete")
    evidence = {}
    for config, row in receipt["configurations"].items():
        require(row["inputs"] == inputs(binaries / config, fixture, binary=binary), "Integer reference input bytes differ")
        actual = Observation(row["exit_code"], *(output.joinpath(f"{config}.{stream}").read_bytes()
                                               for stream in ("stdout", "stderr")))
        validate_lifecycle(row["lifecycle"], manifest["args"], actual, fixture, binary=binary)
        require(not differences(Observation.from_manifest(manifest["expected"]), actual),
                f"Integer reference defined observation mismatch: {config}")
        evidence[config] = {"receipt_sha256": sha(output / "receipt.json"), "host": receipt["host"],
                            "inputs": row["inputs"], "lifecycle": row["lifecycle"],
                            "streams": {name: lifecycle.digest(getattr(actual, name)) for name in ("stdout", "stderr")}}
    return evidence


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binaries", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fixture", choices=("imul_immediate", *MEMORY_FIXTURES), default="imul_immediate")
    args = parser.parse_args()
    capture(args.binaries.resolve(), args.output.resolve(), args.fixture)
