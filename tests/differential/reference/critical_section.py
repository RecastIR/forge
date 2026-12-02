"""Capture immutable producer bytes on Server 2022 and replay them on pinned Wine."""
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import sys

from crt_streams import launch


def observe(pe, output, wine, expected_digest):
    digest = hashlib.sha256(pe.read_bytes()).hexdigest()
    if digest != expected_digest:
        raise ValueError("critical-section probe differs from the producer")

    child = launch(pe.resolve(), [], wine, capture_output=True)
    output.mkdir(parents=True, exist_ok=True)
    (output / "stdout.bin").write_bytes(child.stdout)
    (output / "stderr.bin").write_bytes(child.stderr)
    records = []
    for step, operation, obj, value, opaque in struct.iter_unpack("<IIII40s", child.stdout):
        records.append(dict(step=step, operation=operation, object=obj, value=value, opaque=opaque.hex()))
    report = dict(pe_sha256=digest, platform=platform.platform(), wine_image=os.getenv("FORGE_REFERENCE_IMAGE"),
                  exit_code=child.returncode, records=records)
    (output / "observations.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))

    operations = [(1, 0), (1, 1), (2, 0), (2, 0), (3, 0), (5, 0), (3, 0),
                  (5, 0), (4, 0), (1, 0), (2, 0), (3, 0), (4, 0), (4, 1)]
    expected = [(i, op, obj, {6: 2, 8: 3}.get(i, 0xdb000000 + i))
                for i, (op, obj) in enumerate(operations, 1)]
    actual = [(r["step"], r["operation"], r["object"], r["value"]) for r in records]
    if (child.returncode, child.stderr, actual) != (42, b"", expected):
        raise ValueError("critical-section reference observations differ")


if __name__ == "__main__":
    pe, output = map(Path, sys.argv[1:])
    observe(pe, output, os.environ.get("FORGE_WINE"), os.environ["CRITICAL_SECTION_SHA256"])
