"""Read the preserved producers. No harness launch or output mutation."""
import hashlib
import json
from pathlib import Path
import re
import tarfile
import zipfile

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "follow-up/differential"
ROOT = HERE.parents[4]
TMP = ROOT / "build/tmp"
STOP = TMP / "rec2b1a"
FIXTURE = "arithmetic/memory_or32rm"
SUITE = Path("differential/windows-x64/release")
BINARY = Path("fixtures/windows-x64/release/memory_or32rm.exe")
REFERENCE = Path("differential/reference/windows-x64/wine/release") / FIXTURE
ARTIFACT = "16685765070"
ZIP = TMP / f"rec2b1/history/a2-crt1/evidence/archives/{ARTIFACT}.zip"
ARCHIVE = STOP / "stopped/evidence.tar"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def manifest(path):
    return {name: key for key, name in (line.split("  ", 1) for line in path.read_text().splitlines())}


def inputs():
    original = read(OLD / "windows-x64/release" / FIXTURE / "result.json")
    check(digest(ZIP) == "c9442120fbb9581c5266fa654f625fa32e7be4e3d96b4b0a406d03e84aa4877e", "ZIP drift")
    paths = [BINARY, BINARY.with_name("SHA256SUMS"),
             *(REFERENCE / name for name in ("result.json", "stdout.bin", "stderr.bin"))]
    with zipfile.ZipFile(ZIP) as archive:
        data = {str(path): archive.read(str(path)) for path in paths}
    for path, content in data.items():
        check(content == (STOP / "focus" / path).read_bytes(), path)
    source = ROOT / "tests/differential" / original["reference"]["manifest_file"]
    check(digest(source) == original["reference"]["manifest_sha256"], source)
    check(digest(STOP / "focus" / BINARY) == original["binary_sha256"], BINARY)
    check(digest(STOP / "focus" / REFERENCE / "result.json") == original["reference"]["result_sha256"], REFERENCE)
    return data


def windows(root):
    # File modification times include bookends. No inferred guest or launch timestamps.
    rows = []
    for path in root.glob("*/*/*/compilation.log"):
        out = path.with_name("stdout.bin")
        if not out.exists():
            continue
        worker = re.search(r"cmake-workers/(\d+)/", path.read_text())[1]
        rows.append([path.stat().st_mtime_ns, out.stat().st_mtime_ns, int(worker),
                     str(path.parent.relative_to(root))])
    return sorted(rows)


def main():
    check(digest(ARCHIVE) == manifest(OLD / "archive.sha256")[ARCHIVE.name], "archive changed")
    files = STOP / "stopped/files.sha256"
    with tarfile.open(ARCHIVE) as archive:
        check(archive.extractfile("stopped/files.sha256").read() == files.read_bytes(), "manifest")
    expected = manifest(files)
    for name, key in manifest(OLD / "retained.sha256").items():
        check(expected[name] == key, name)
    for name, key in expected.items():
        check(digest(STOP / name) == key, name)

    root = STOP / "focus" / SUITE
    prior = TMP / "rec2b1/final" / SUITE
    old = read(HERE.parent / "differential.json")["release"]
    check(digest(prior / "suite.json") == old["suite_sha256"], "prior suite")
    inputs()
    source = ROOT / "tests/differential/fixtures/arithmetic"
    paths = [source / x for x in ("memory_operands.S", "memory_vectors.json", "integer_driver.c",
                                  "decimal_pairs.h", "operand.h", "../streams.h")]
    paths.extend(ROOT / x for x in ("tests/support/decimal_pairs.cpp", "tests/CMakeLists.txt",
                                   "tests/differential/differential.py", "tests/differential/native.py",
                                   "tests/differential/process_owner.py", "tests/differential/cases.json",
                                   "tests/differential/reference/docker_wine.py",
                                   "tests/benchmarks/compilation/profile_ownership.py"))
    record = dict(archive=digest(ARCHIVE), manifest=digest(files), files_checked=len(expected),
                  source={str(p.resolve().relative_to(ROOT)): digest(p) for p in paths},
                  zip=digest(ZIP), artifact=ARTIFACT)
    worker = root / "cmake-workers/2"
    pick = ["CMakeCache.txt", "configuration.log", "tests/CMakeFiles/decimal_pairs.dir/flags.make",
            "tests/CMakeFiles/decimal_pairs.dir/support/decimal_pairs.cpp.o"]
    for variant in ["baseline", "o2"]:
        prefix = "tests/CMakeFiles/diff-arithmetic-memory_or32rm-" + variant
        pick.extend([prefix + ".dir/link.txt", prefix + "_objects.dir/build.make"])
    record["worker2"] = {name: digest(worker / name) for name in pick}
    argv = read(ROOT / "tests/differential/manifests/arithmetic_memory_or32rm.json")["args"]
    record["argv_after_program"] = dict(count=len(argv), nul_terminated_sha256=hashlib.sha256(
        b"".join(arg.encode() + b"\0" for arg in argv)).hexdigest())
    record["window_columns"] = ["compilation_log_mtime_ns", "stdout_bin_mtime_ns", "worker", "variant_path"]
    for key, folder in (("earlier", prior), ("stopped", root)):
        case = folder / FIXTURE
        suite = read(folder / "suite.json")
        result = read(case / "result.json")
        check(suite["run_id"] == result["run_id"] and suite["fixture_artifact_id"] == ARTIFACT, key)
        check(result["forge_sha256"] == suite["native_tools"]["forge"], key)
        hashes = {str(p.relative_to(case)): digest(p) for p in sorted(case.rglob("*")) if p.is_file()}
        rows = windows(folder)
        check(len(rows) == 164, "incomplete window inventory")
        record[key] = dict(run_id=result["run_id"], status=result["status"], suite=digest(folder / "suite.json"),
                           tools=suite["native_tools"], reference=result["reference"], files=hashes, windows=rows)
    check(record["earlier"]["reference"] == record["stopped"]["reference"], "reference drift")
    record["different_files"] = [name for name, value in record["earlier"]["files"].items()
                                 if record["stopped"]["files"].get(name) != value]
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
