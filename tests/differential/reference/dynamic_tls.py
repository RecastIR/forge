"""Capture the same producer-hashed AMD64 TLS oracle on Windows and Wine."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import struct

from crt_streams import launch


ROW = struct.Struct("<IIQII")
FIELDS = ("operation", "index", "result", "last_error", "seed")
OUT_OF_INDEXES = 0xffffffff
INDEX_LIMIT = 1088
EXIT_STATUS = 0x71a2902a
FIRST_VALUE = 0xfedcba9876543210
SECOND_VALUE = 0x12345678abcdef05
REPLACEMENT = 0x8040201008040201
SCENARIOS = {"lifecycle": "l", "exhaustion": "e", "threads": "t", "validation": "v"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def operations(rows, sequence):
    require([row["operation"] for row in rows] == list(sequence), "bad operation sequence")
    for row in rows:
        require(row["seed"] == 0xdba50000 + row["operation"], "bad LastError seed")


def successful_reads(rows, values):
    by_operation = {row["operation"]: row for row in rows}
    for op, value in values.items():
        row = by_operation[op]
        require((row["result"], row["last_error"]) == (value, 0), f"unexpected successful read: {row}")


def canonical_lifecycle(rows):
    operations(rows, range(1, 23))
    a, b, c = (rows[index]["result"] for index in (0, 1, 17))
    require(all(0 <= index < INDEX_LIMIT for index in (a, b, c)) and a != b and a != c,
            "lifecycle requires separate live indices")
    by_slot = {"a": (a, (3, 5, 7, 9, 10, 11, 12, 20, 22)),
               "b": (b, (4, 6, 8, 13, 14, 15, 16, 17)), "c": (c, (19, 21))}
    for label, (index, uses) in by_slot.items():
        for op in uses:
            require(rows[op - 1]["index"] == index, f"bad index for operation {op}")
            rows[op - 1]["index"] = label

    for op, label in ((1, "a"), (2, "b"), (18, "c")):
        rows[op - 1]["result"] = label

    successful_reads(rows, {3: 0, 4: 0, 7: FIRST_VALUE, 8: SECOND_VALUE, 10: REPLACEMENT,
                            12: 0, 19: 0, 20: 0})
    return rows


def canonical_exhaustion(rows):
    allocations = [row for row in rows if row["operation"] == 31]
    operations(rows, [31] * len(allocations) + list(range(32, 50)))
    require(len(allocations) >= 3, "missing exhaustion allocations")
    live = {row["result"] for row in allocations[:-1]}
    require(len(live) == len(allocations) - 1 and all(index < INDEX_LIMIT for index in live),
            "duplicate or invalid allocation before exhaustion")
    require({63, 64, INDEX_LIMIT - 1} <= live, "probe did not own the boundary indices")
    require(allocations[-1]["result"] == rows[-1]["result"] == OUT_OF_INDEXES, "expected exhaustion")
    require(rows[-5]["result"] == rows[-4]["index"] == 64, "sole available index was not reused")
    successful_reads(rows, {32: 0, 33: 0, 36: FIRST_VALUE, 37: SECOND_VALUE,
                            39: REPLACEMENT, 46: 0, 47: FIRST_VALUE, 48: REPLACEMENT})
    # The count can vary with native reservations. Check every successful call first.
    require(all(row["last_error"] == row["seed"] for row in allocations[:-1]),
            "successful allocation changed LastError before exhaustion")
    errors = sorted({row["last_error"] for row in allocations[:-1]})
    summary = dict(allocations="distinct indices", last_errors=errors)
    return [summary, *rows[len(allocations) - 1:]]


def canonical_threads(rows):
    operations(rows, range(61, 68))
    index = rows[0]["result"]
    require(index < INDEX_LIMIT and all(row["index"] == index for row in rows[1:]),
            "worker did not use the caller's allocated index")
    successful_reads(rows, {63: 0, 65: SECOND_VALUE, 66: FIRST_VALUE})
    rows[0]["result"] = "shared"
    for row in rows[1:]:
        row["index"] = "shared"
    return rows


def canonical_validation(rows):
    operations(rows, range(71, 86))
    return rows


CANONICAL = {"lifecycle": canonical_lifecycle, "exhaustion": canonical_exhaustion,
             "threads": canonical_threads, "validation": canonical_validation}


def expected_contract(backend):
    expected = json.loads(Path(__file__).with_name("dynamic-tls-windows.json").read_text())
    if backend == "wine":
        # Wine reports ERROR_NO_MORE_ITEMS on both exhausted allocation attempts.
        attempts = {row["operation"]: row for row in expected["exhaustion"]["rows"] if "operation" in row}
        for operation in (31, 49):
            attempts[operation]["last_error"] = 259
    return expected


def observe(pe, directory, wine, expected_digest, capture_only):
    digest = hashlib.sha256(pe.read_bytes()).hexdigest()
    require(digest == expected_digest, "TLS oracle differs from producer")
    backend = "wine" if wine else "windows"
    directory.mkdir(parents=True, exist_ok=True)
    provenance = dict(pe_sha256=digest, backend=backend, host=platform.platform(),
                      image=os.getenv("FORGE_REFERENCE_IMAGE") or os.getenv("ImageVersion"),
                      run=os.getenv("GITHUB_RUN_ID"), commit=os.getenv("GITHUB_SHA"))
    canonical = {}
    for name, argument in SCENARIOS.items():
        child = launch(pe.resolve(), [argument], wine, capture_output=True)
        (directory / f"{name}.stdout.bin").write_bytes(child.stdout)
        (directory / f"{name}.stderr.bin").write_bytes(child.stderr)
        outcome = dict(exit_code=child.returncode, stderr=child.stderr.hex())
        rows = [dict(zip(FIELDS, values)) for values in ROW.iter_unpack(child.stdout)]
        report = dict(provenance, **outcome, rows=rows)
        (directory / f"{name}.json").write_text(json.dumps(report, indent=2) + "\n")
        require((child.returncode, child.stderr) == (EXIT_STATUS, b""), f"incomplete {name} capture")
        canonical[name] = dict(outcome, rows=CANONICAL[name]([row.copy() for row in rows]))

    serialized = json.dumps(canonical, indent=2) + "\n"
    (directory / "contract.json").write_text(serialized)
    print(serialized, end="")
    if not capture_only:
        require(canonical == expected_contract(backend),
                f"{backend} TLS observations differ from the checked-in contract")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pe", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--capture", action="store_true", help="capture the initial baseline")
    args = parser.parse_args()
    observe(args.pe, args.output, os.environ.get("FORGE_WINE"), os.environ["DYNAMIC_TLS_SHA256"], args.capture)
