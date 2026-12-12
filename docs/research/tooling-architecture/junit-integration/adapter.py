"""Test-only decoder for the existing native projection. No active admission caller."""
from pathlib import Path
import subprocess
import sys

from reports import ROOT, read_json

sys.path.insert(0, str(ROOT / "tools"))
from native_oracles import BEHAVIOR_TESTS, REQUIRED


def require(condition, message):
    if not condition:
        raise ValueError(message)


def projection(raw):
    data = read_json(raw.decode("utf8"))
    require(type(data) is dict and set(data) == {"cases", "behavior", "stderr", "missing_oracles"},
            "unexpected projection fields")
    rows = data["cases"]
    require(type(rows) is list, "invalid rows")
    previous = ""
    for row in rows:
        require(type(row) is list and len(row) == 5 and type(row[0]) is str and row[0] >= previous
                and (row[1] is None or type(row[1]) is str) and all(type(v) is bool for v in row[2:]),
                "invalid or unordered row")
        previous = row[0]
    for field in ("behavior", "stderr"):
        streams = data[field]
        require(type(streams) is dict and all(k in BEHAVIOR_TESTS and type(v) is str for k, v in streams.items()),
                "invalid deterministic streams")
    missing = data["missing_oracles"]
    require(type(missing) is list and missing == [name for name in REQUIRED if name in missing],
            "unexpected or unordered missing list")
    return data


CODES = {1: ("policy", ("missing_name", "truncated")), 2: ("invocation", ("usage",)),
         3: ("input_access", ("read_report", "lift_inventory")),
         4: ("xml", ("malformed_xml", "unsupported_encoding", "unsupported_version", "unsupported_dtd"))}


def decode(result, path):
    status = result.returncode
    if status == 0:
        require(not result.stderr and result.stdout.endswith(b"\n"), "incomplete or noisy projection")
        return projection(result.stdout)
    require(status in CODES and not result.stdout, f"unusable process result (exit {status})")
    obj = read_json(result.stderr.decode("utf8"))
    kind, codes = CODES[status]
    fields = {"schema_version", "kind", "code", "message"}
    if status != 2:
        fields.add("path")
    if status == 4:
        fields.add("byte_offset")
    require(type(obj) is dict and set(obj) == fields and type(obj["schema_version"]) is int
            and obj["schema_version"] == 1 and obj["kind"] == kind and obj["code"] in codes
            and type(obj["message"]) is str and obj["message"]
            and (status == 2 or obj["path"] == str(path))
            and (status != 4 or (type(obj["byte_offset"]) is int and obj["byte_offset"] >= 0)),
            "invalid diagnostic")
    raise ValueError(f'{kind}/{obj["code"]} exit {status} {result.stderr.decode().strip()}')


def invoke(binary, root, path):
    require(Path(binary).is_absolute() and Path(root).is_absolute(), "absolute tool and checkout required")
    try:
        result = subprocess.run([binary, "--evidence", "--root", root, "--", path],
                                capture_output=True, timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(f"projection unavailable ({error})") from error
    return decode(result, path)
