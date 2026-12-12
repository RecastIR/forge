"""Extend the TOOL.2b applicability check with dynamically discovered inputs."""

import argparse
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
READER = HERE.parent / "junit-reader"
sys.path.insert(0, str(READER))
# The differential regression suite has a different module called applicability.
prior = runpy.run_path(str(READER / "applicability.py"))
from differential import native as native_runner
from validate import REPLAY, assert_equal

ROOT = REPLAY.CHECKOUT


def verify(base, tracked, paths):
    actual = sorted({p.relative_to(ROOT).as_posix() for p in paths if p.is_file()})
    assert_equal(actual, sorted(tracked))
    return {p: prior["verify_path"](base, p) for p in actual}


def dynamic_inputs(base, *, candidate_action_changes=None):
    candidate_action_changes = candidate_action_changes or {}
    tracked = set(prior["git"]("ls-tree", "-r", "--name-only", "-z", base).decode().split("\0"))
    manifest = "docs/research/block-recovery/fixtures/manifest-v2.json"
    fixtures = json.loads(prior["base_file"](base, manifest))["fixtures"]
    specimens = [item["specimen"]["path"] for item in fixtures if item.get("specimen")]
    dynamic = {}
    for tool, extra in [("compilation-units", ["docs/research/compilation-units/*.ll"]),
                        ("block-recovery", [manifest, *specimens])]:
        patterns = ["tools/go.mod", f"tools/{tool}/*.go", "tools/internal/research/*.go", *extra]
        expected = {p for p in tracked if p and any(Path(p).parent == Path(q).parent and Path(p).match(q)
                                                   for q in patterns)}
        dynamic[tool] = verify(base, expected, [p for q in patterns for p in ROOT.glob(q)])
    cmake = {"CMakeLists.txt", "compiler/CMakeLists.txt", "runtime/CMakeLists.txt", "tests/CMakeLists.txt"}
    native = {p for p in tracked if p in cmake or p.startswith(("runtime/src/", "runtime/include/", "tests/support/"))
              or (p.startswith("tests/differential/fixtures/") and p.endswith(".h"))
              or (Path(p).parent == Path("cmake") and p.endswith(".cmake"))}
    dynamic["native_differential"] = verify(base, native, native_runner.shared_sources())
    for prefix in ("docs/research/tooling-architecture/junit-reader/",
                   "docs/research/tooling-architecture/junit-corpus/",
                   "docs/research/application-workloads/a1-cpu2/evidence/", ".github/"):
        for path in sorted(p for p in tracked if p.startswith(prefix)):
            if path in candidate_action_changes:
                expected = candidate_action_changes[path]
                assert_equal(REPLAY.digest(prior["base_file"](base, path)), expected["base_sha256"])
                assert_equal(REPLAY.digest((ROOT / path).read_bytes()), expected["tool2d2b_sha256"])
            else:
                prior["verify_path"](base, path)
    return {k: {"count": len(v), "paths_and_sha256_digest": REPLAY.digest(
        json.dumps(v, sort_keys=True, separators=(",", ":")).encode())} for k, v in dynamic.items()}


def inspect(base):
    result = prior["inspect"](base)
    result["dynamic_inputs"] = dynamic_inputs(base)
    result["candidate_sources"] = {p.relative_to(ROOT).as_posix(): REPLAY.digest(p.read_bytes())
                                   for p in sorted((ROOT / "tools/ctest-junit").glob("*.go"))}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--record", type=Path)
    args = parser.parse_args()
    result = inspect(args.base)
    if args.record:
        args.record.write_text(json.dumps(result, indent=2) + "\n")
    print({k: len(result[k]) for k in ("selected", "active_source_sha256", "form_digests", "shared_scalar_inputs")})
    print({k: v["count"] for k, v in result["dynamic_inputs"].items()})
