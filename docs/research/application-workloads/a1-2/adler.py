"""Frozen A1.2 admission. No process launching or checksum computation here."""
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SUITE = ROOT / "tests/differential"
sys.path[:0] = [str(SUITE), str(SUITE / "reference")]
import imul
import workspace
from comparison import Observation, differences
from imul import read, require, sha

BASE = "8ad875fa00ec1c9030191f0a828325993e09a683"
PREFLIGHT = read(ROOT / "docs/research/compilation-validation/ci6c3/preflight.json")
PES = PREFLIGHT["frozen_pe_sha256_from_build_receipts"]
BINARY = "a1_adler32.exe"
VARIANTS = ("baseline", "o2")
IMAGE_BASE = 0x140000000
RVA = 0x8040
CORPUS = read(workspace.CORPUS / "corpus.json")
INPUTS = workspace.a1_inputs()
CPU = HERE.parent / "a1-cpu2/evidence"
TARGET = "arm64-apple-macosx11.0.0"
LAYOUT = "e-m:o-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-n32:64-S128-Fn32"


def write(path, data):
    path.write_bytes((json.dumps(data, indent=2) + "\n").encode())


def pe_file(builds, config, number=1):
    path = builds / f"{config}-{number}" / "bin" / BINARY
    data = path.read_bytes()
    require(len(data) == {"Debug": 128017, "Release": 120037}[config] and
            sha256(data).hexdigest() == PES[config], f"{config} PE identity differs")
    offset, = struct.unpack_from("<I", data, 60)
    require(data[offset:offset + 6] == b"PE\0\0\x64\x86" and
            struct.unpack_from("<H", data, offset + 24)[0] == 0x20b, "expected PE32+ AMD64")
    return path.resolve()


def identity(run, config, role, product):
    return dict(run=run, configuration=config, pe=PES[config], corpus=workspace.CORPUS_SHA256,
                role=role, product=product, root=0x1530, workspace_rva=RVA,
                graph=sha(CPU / f"{config}-recovery.txt"), observer=sha(HERE / "capture.py"),
                adapter=sha(HERE / "adler.py"), workspace=sha(SUITE / "workspace.py"),
                owner=sha(SUITE / ("reference/lifecycle_windows.py" if role == "windows" else "native.py")))


def verify_wire(actual):
    require(actual.exit_code == 0 and actual.stderr == b"", "exit status or stderr differs")
    stream = actual.stdout
    require(len(stream) == 111950, "incomplete or excess A1V1 bytes")
    sums = []
    for index, (case, (_, initial)) in enumerate(zip(CORPUS["cases"], INPUTS, strict=True)):
        record = stream[index * 11195:(index + 1) * 11195]
        magic, number, returned, stored, checksum = struct.unpack_from("<4sIIII", record)
        require(magic == b"A1V1" and number == case["id"] == index, f"case {index}: magic/order")
        require(returned == 0, f"case {index}: return status")
        require(stored == 0, f"case {index}: stored status")
        require(checksum == case["checksum"], f"case {index}: checksum {checksum:#010x}")
        require(record[20:] == initial[8:-1], f"case {index}: guards or payload")
        require(sha256(record).hexdigest() == case["record_sha256"], f"case {index}: record hash")
        sums.append(checksum)
    require(len(sums) == 10 and sums[8] == sums[9], "long-case disagreement")
    require(sha256(stream).hexdigest() == CORPUS["stream_sha256"], "stream digest differs")


def windows(actual, receipt, expected):
    require(receipt["identity"] == expected, "Windows identity differs")
    host = receipt["host"]
    require(host["system"] == "Windows" and host["machine"].lower() in ("amd64", "x86_64")
            and host["version"], "Windows host differs")
    imul.validate_lifecycle(receipt["lifecycle"], [], actual, binary=BINARY)
    verify_wire(actual)
    return actual


def descriptor(ir, config):
    text = ir.read_text()
    require(f'target triple = "{TARGET}"' in text and f'target datalayout = "{LAYOUT}"' in text,
            "unexpected LLVM target/layout")
    extent = {"Debug": 163840, "Release": 151552}[config]
    require(f"i64 {IMAGE_BASE}, i64 {extent}, ptr @image.ranges, i64 12" in text,
            "unexpected image base, extent or descriptor")
    ranges, = [line for line in text.splitlines() if line.startswith("@image.ranges =")]
    rows = [tuple(map(int, row)) for row in re.findall(
        r"\{ i64 (\d+), i64 (\d+), ptr [^{}]+?, i32 (\d+), ptr [^{}]+? \}", ranges)]
    require(len(rows) == 12 and (IMAGE_BASE + 0x8000, 11340, 3) in rows and
            any(start == IMAGE_BASE + 0x5000 and size >= 160 and perm == 1 for start, size, perm in rows)
            and "i64 11340, ptr @image_8000, i32 3, ptr @image.backing.claim" in ranges
            and "@image_8000 = private global [11616 x i8] zeroinitializer" in text,
            "workspace or case-table backing differs")
    return rows


def native_wire(actual, receipt, expected, lifecycle, ranges):
    host = receipt["host"]
    require((host["system"], host["machine"]) == ("Darwin", "arm64") and host["version"],
            "native host differs")
    return workspace_wire(actual, receipt, expected, lifecycle, ranges)


def workspace_wire(actual, receipt, expected, lifecycle, ranges):
    require(actual.exit_code == 0 and actual.stderr == b"", "workspace exit status or stderr differs")
    rows = workspace.accept(actual.stdout, INPUTS, lifecycle, receipt["retirement"],
                            receipt["identity"], expected)
    events = [json.loads(line) for line in lifecycle.splitlines()]
    observed = [(e["start"], e["size"], e["permissions"]) for e in events if e["phase"] == "row"]
    require(all(event.get("status") == 0 for event in events
                if event["phase"] not in {"row", "image", "invocation"}), "missing operation status")
    require(events[3]["base"] == IMAGE_BASE and observed == ranges, "descriptor rows differ from IR")
    try:
        wire = workspace.a1_wire(rows)
    except ValueError as error:
        for case, returned, before, after in rows:
            if returned & 0xffffffff or after[:4] != bytes(4) or after[8:] != before[8:]:
                raise ValueError(f"case {case}: {error}") from error
        raise
    return Observation(actual.exit_code, wire, actual.stderr)


def compare(reference, observed):
    verify_wire(reference)
    errors = differences(reference, observed)
    if errors:
        offset = errors[0].get("offset", 0)
        raise ValueError(f"same-PE comparison failed at record {offset // 11195}: {errors}")
    verify_wire(observed)
    return [sha256(observed.stdout[i:i+11195]).hexdigest() for i in range(0, 111950, 11195)]


def inventory(out):
    return {p.relative_to(out).as_posix(): sha(p) for p in sorted(out.rglob("*"))
            if p.is_file() and "native" not in p.relative_to(out).parts and p != out / "manifest.json"}


def verify_bundle(folder, mode, run, digest):
    manifest = folder / "manifest.json"
    require(sha(manifest) == digest, f"{mode} manifest differs from producer output")
    require(read(manifest) == dict(mode=mode, run=run, files=inventory(folder)),
            f"{mode} source run or raw inventory differs")
    require({p.name for p in folder.iterdir() if p.is_dir()} == set(PES), "configuration set differs")


def completed(folder):
    row = read(folder / "receipt.json")
    elapsed_ns = row.get("elapsed_ns")
    require(row["stage"] == "completed" and "error" not in row and type(elapsed_ns) is int and elapsed_ns > 0,
            f"incomplete capture: {folder}")
    seconds = row.get("seconds")
    require(type(seconds) is float and seconds == elapsed_ns / 1_000_000_000,
            f"capture seconds differ from elapsed_ns: {folder}")
    clock = row.get("clock")
    require(isinstance(clock, dict) and clock.get("name") == "perf_counter_ns"
            and isinstance(clock.get("implementation"), str) and clock["implementation"],
            f"missing or invalid capture clock: {folder}")
    resolution = clock.get("resolution_seconds")
    require(type(resolution) is float and math.isfinite(resolution) and resolution > 0,
            f"invalid capture clock resolution: {folder}")
    return row


def streams(folder, row):
    return Observation(row["exit_code"], (folder / "stdout.bin").read_bytes(),
                         (folder / "stderr.bin").read_bytes())


def reference(root, run, config):
    folder = root / config
    row = completed(folder)
    command = row["lifecycle"]["command"]
    require(row["deadline"] == 20 and row["command"] == command and
            command[0].replace("\\", "/").endswith(f"/{config}-1/bin/{BINARY}"), "Windows command differs")
    return windows(streams(folder, row), row, identity(run, config, "windows", PES[config]))


def references(root, run):
    return {config: reference(root, run, config) for config in PES}


def reference_bundle(root, run, digest):
    verify_bundle(root, "windows", run, digest)
    return references(root, run)
