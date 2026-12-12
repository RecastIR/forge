"""Thin adapter to the existing Python Wine owner. No qualification verdict."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SUITE = HERE.parents[1]
sys.path[:0] = [str(SUITE), str(SUITE / "reference")]
from docker_wine import execute
from fixture_images import reference_environment


def digest(data):
    return hashlib.sha256(data).hexdigest()


def capture(directory, destination):
    corpus = (HERE / "scenarios.json").read_bytes()
    profile = json.loads(corpus)
    environment = reference_environment(SUITE)
    frozen = json.loads((HERE / "images.json").read_text())
    destination.mkdir()
    for config, identity in frozen.items():
        binary = directory / (config + "-1") / "bin" / profile["program"]
        if digest(binary.read_bytes()) != identity["sha256"]:
            raise ValueError(f"{config} image identity mismatch")
        for case in profile["cases"]:
            argv = [profile["argv0"], *case["args"]]
            result = execute(environment["container_image_id"], binary, case["args"])
            record = dict(config=config, case=case["id"], pe=identity["sha256"],
                          corpus=digest(corpus), command=subprocess.list2cmdline(argv),
                          producer=environment, wine=result.wine_version, status=result.exit_code)
            prefix = destination / (config + "-" + case["id"])
            for name in ("stdout", "stderr"):
                data = getattr(result, name)
                prefix.with_suffix("." + name).write_bytes(data)
                record[name] = dict(size=len(data), sha256=digest(data))
            prefix.with_suffix(".json").write_text(json.dumps(record, indent=2) + "\n")
            print(prefix.name, result.exit_code, len(result.stdout), len(result.stderr), flush=True)
        if digest(binary.read_bytes()) != identity["sha256"]:
            raise ValueError("input changed")


if __name__ == "__main__":
    capture(Path(sys.argv[1]), Path(sys.argv[2]))
