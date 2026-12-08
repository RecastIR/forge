"""Name the system-module locations in retained lifecycle evidence (diagnostic only).

Usage: symbolize.py EVIDENCE CDB SYMBOL_PATH [--binaries DIR]... [--output FILE]

A location such as `ntdll.dll+0xa3ec4` is resolved only against a binary whose
identity (module_identity.py: machine, timestamp, image size, PDB GUID and age)
equals the identity recorded with the location. Version 1 lifecycle records carry
no identities, so their locations keep the status `missing-identity` and are never
resolved against whatever build the symbolizing host happens to have.

Each location reports one status:

- `resolved`: cdb loaded PDB symbols for the identical build and named the location;
- `symbols-unavailable`: the build matched but cdb had no PDB symbols or no name;
- `missing-identity`: the record has no module identity (every v1 record);
- `identity-mismatch`: candidate binaries exist, but none is the recorded build,
  or the debugger reported a different build;
- `binary-unavailable`: no candidate binary of that module was supplied;
- `unsupported-capture`: the location is not module-relative, its module is absent
  or ambiguous in the process's module table, or its identity is incomplete;
- `symbolization-failed`: cdb failed, timed out or produced incomplete output.

Stack return-address candidates are a heuristic scan of stack memory and keep the
authority `heuristic-stack-candidate`: they are hints, not an unwound stack. The
result, symbols.json (forge.reference-symbols.v2), never changes an outcome, and
the lifecycle records and dumps are only read.
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import module_identity

SCHEMA = "forge.reference-symbols.v2"
LIFECYCLE_SCHEMAS = ("forge.reference-lifecycle.v1", "forge.reference-lifecycle.v2")
AUTHORITY = {"rip": "instruction-pointer", "start": "thread-start",
             "return_candidates": "heuristic-stack-candidate"}
CDB_SECONDS = 600
OUTPUT_LIMIT = 20000
LN_RESULT = re.compile(r"^\(([0-9a-fA-F`]+)\)\s+([^\s|]+)")
LM_SYMBOLS = re.compile(r"\((private pdb symbols|pdb symbols|export symbols|no symbols|deferred)\)")
TIMESTAMP = re.compile(r"^\s*Timestamp:\s.*\(([0-9A-Fa-f]+)\)\s*$", re.M)
IMAGE_SIZE = re.compile(r"^\s*ImageSize:\s+([0-9A-Fa-f]+)\s*$", re.M)
IMAGE_NAME = re.compile(r"^\s*Image name:\s+(\S+)\s*$", re.M)


def run_cdb(executable, target, symbols, commands):
    """Run cdb once; any launch failure or timeout is returned, never raised."""
    try:
        result = subprocess.run([executable, "-z", str(target), "-y", symbols, "-c", commands + "; q"],
                                capture_output=True, text=True, errors="replace", timeout=CDB_SECONDS)
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"status": None, "output": "", "error": f"{type(error).__name__}: {error}"}
    return {"status": result.returncode, "output": result.stdout, "error": result.stderr[-4000:]}


def module_table(process):
    """Map lowercase module names to their v2 entries; v1 tables hold names only."""
    table = collections.defaultdict(list)
    for entry in process.get("modules") or []:
        if isinstance(entry, str):
            table[entry.lower()].append({"name": entry})
        elif isinstance(entry, dict) and isinstance(entry.get("name"), str):
            table[entry["name"].lower()].append(entry)
    return table


def record_locations(record):
    """Yield every thread location of a lifecycle record with its module entry."""
    for snapshot_key in ("snapshot", "late_snapshot"):
        snapshot = record.get(snapshot_key)
        if not isinstance(snapshot, dict) or not isinstance(snapshot.get("processes"), dict):
            continue
        for pid, process in sorted(snapshot["processes"].items()):
            if not isinstance(process, dict):
                continue
            table = module_table(process)
            for thread in process.get("threads") or []:
                fields = [(name, thread.get(name)) for name in ("rip", "start")]
                fields += [(f"return_candidates[{index}]", value)
                           for index, value in enumerate(thread.get("return_candidates") or [])]
                for field, value in fields:
                    if value is None:
                        continue
                    yield {"snapshot": snapshot_key, "pid": pid, "tid": thread.get("tid"), "field": field,
                           "authority": AUTHORITY[field.split("[")[0]], "location": value}, table


def classify_capture(location, table, schema):
    """Return (status, detail, identity) for a location before any binary is consulted."""
    parsed = module_identity.parse_location(location["location"])
    if parsed is None:
        return "unsupported-capture", "not a module-relative location", None
    module, _ = parsed
    entries = table.get(module, [])
    if not entries:
        return "unsupported-capture", "module absent from the process module table", None
    if len(entries) > 1:
        return "unsupported-capture", "module name is ambiguous in the process module table", None
    entry = entries[0]
    if schema == "forge.reference-lifecycle.v1" or ("identity" not in entry and "identity_error" not in entry):
        return "missing-identity", "the record carries no module identity", None
    if "identity_error" in entry:
        return "unsupported-capture", f"identity capture failed: {entry['identity_error']}", None
    if module_identity.key(entry["identity"]) is None:
        return "unsupported-capture", "identity has no CodeView record", None
    if parsed[1] >= entry["identity"]["size_of_image"]:
        return "unsupported-capture", "offset lies beyond the recorded image size", None
    return None, None, entry["identity"]


class Binaries:
    """Candidate module files, identified on first use.

    A candidate for module `name` is `DIR/name` or `DIR/<build>/name`, so one
    directory can hold several builds of the same module side by side.
    """

    def __init__(self, directories):
        self.directories = [Path(directory) for directory in directories]
        self.identities = {}

    def candidates(self, name):
        found = []
        for directory in self.directories:
            direct = directory / name
            if direct.is_file():
                found.append(direct)
            if directory.is_dir():
                found += sorted(path for path in directory.glob(f"*/{name}") if path.is_file())
        return found

    def identify(self, path):
        if path not in self.identities:
            try:
                self.identities[path] = module_identity.from_file(path)
            except (OSError, module_identity.Malformed) as error:
                self.identities[path] = {"error": f"{type(error).__name__}: {error}"}
        return self.identities[path]

    def select(self, identity):
        """Return (path, None) for the identical build, or (None, status detail)."""
        candidates = self.candidates(identity["name"].lower())
        if not candidates:
            return None, ("binary-unavailable", "no candidate binary of this module was supplied")
        wanted = module_identity.key(identity)
        for path in candidates:
            if module_identity.key(self.identify(path)) == wanted:
                return path, None
        builds = sorted({json.dumps(self.identify(path), sort_keys=True) for path in candidates})
        return None, ("identity-mismatch", f"{len(candidates)} candidate(s), none of the recorded build: {builds}")


def reported_build(output):
    """Read the (timestamp, image size) that cdb's `lmv` reported, or None."""
    timestamp = TIMESTAMP.search(output)
    size = IMAGE_SIZE.search(output)
    return (int(timestamp.group(1), 16), int(size.group(1), 16)) if timestamp and size else None


def sections(output, offsets):
    """Split marker-bracketed `ln` output per offset; a missing marker yields no entry."""
    found = {}
    for offset in offsets:
        begin, end = f"FORGE-BEGIN {offset:#x}", f"FORGE-END {offset:#x}"
        lines = output.splitlines()
        if begin in lines and end in lines and lines.index(begin) < lines.index(end):
            found[offset] = lines[lines.index(begin) + 1:lines.index(end)]
    return found


def resolve_binary(cdb, path, identity, offsets, symbols):
    """Resolve offsets in one identical binary; return {offset: (status, detail, symbol)}."""
    stem = path.stem
    commands = [f"ld {stem}", f"lmv m {stem}"]
    for offset in offsets:
        commands += [f".echo FORGE-BEGIN {offset:#x}", f"ln {stem}+{offset:#x}", f".echo FORGE-END {offset:#x}"]
    result = cdb(path, symbols, "; ".join(commands))
    if result["status"] != 0:
        failure = ("symbolization-failed", f"cdb status {result['status']}: {result['error'][-500:]}", None)
        return dict.fromkeys(offsets, failure)
    build = reported_build(result["output"])
    kind = LM_SYMBOLS.search(result["output"])
    if build is None or kind is None:
        return dict.fromkeys(offsets, ("symbolization-failed", "cdb output lacks the module identity", None))
    if build != (identity["timestamp"], identity["size_of_image"]):
        detail = f"cdb loaded timestamp {build[0]:#x} size {build[1]:#x}"
        return dict.fromkeys(offsets, ("identity-mismatch", detail, None))
    if kind.group(1) not in ("pdb symbols", "private pdb symbols"):
        return dict.fromkeys(offsets, ("symbols-unavailable", f"cdb reported {kind.group(1)}", None))
    per_offset = sections(result["output"], offsets)
    resolved = {}
    for offset in offsets:
        if offset not in per_offset:
            resolved[offset] = ("symbolization-failed", "cdb output for this location is incomplete", None)
            continue
        names = [match.group(2) for match in map(LN_RESULT.match, per_offset[offset]) if match]
        if names and "!" in names[0]:
            resolved[offset] = ("resolved", None, names[0])
        else:
            resolved[offset] = ("symbols-unavailable", "cdb named no symbol for this location", None)
    return resolved


def dump_report(cdb, dump, process, symbols):
    """Check a minidump's modules against the recorded identities before printing its stacks."""
    table = module_table(process)
    recorded = {name: entries[0].get("identity") for name, entries in table.items() if len(entries) == 1}
    if not any(recorded.values()):
        return {"status": "missing-identity", "detail": "the record carries no module identity"}
    result = cdb(dump, symbols, "lmv; ~*kn 40")
    if result["status"] != 0:
        return {"status": "symbolization-failed", "detail": f"cdb status {result['status']}"}
    blocks = re.split(r"(?=^\s*Image name:)", result["output"], flags=re.M)
    reported = {}
    for block in blocks:
        name = IMAGE_NAME.search(block)
        build = reported_build(block) if name else None
        if build:
            reported[name.group(1).lower()] = build
    mismatched = sorted(name for name, identity in recorded.items() if identity and name in reported and
                        reported[name] != (identity["timestamp"], identity["size_of_image"]))
    missing = sorted(name for name, identity in recorded.items() if identity and name not in reported)
    if mismatched:
        return {"status": "identity-mismatch", "detail": f"dump modules differ from the record: {mismatched}"}
    if missing:
        return {"status": "symbolization-failed", "detail": f"cdb listed no identity for {missing}"}
    return {"status": "resolved", "authority": "debugger-unwind-diagnostic",
            "output": result["output"][-OUTPUT_LIMIT:]}


def symbolize(evidence, cdb, symbols, binaries):
    """Build the symbols report for every lifecycle record and dump under evidence."""
    report = {"schema": SCHEMA, "records": [], "summary": {}}
    pending = collections.defaultdict(set)
    entries = []
    for path in sorted(evidence.rglob("*.lifecycle.json")):
        raw = path.read_bytes()
        row = {"path": str(path.relative_to(evidence)), "sha256": hashlib.sha256(raw).hexdigest(),
               "locations": [], "dumps": []}
        report["records"].append(row)
        try:
            record = json.loads(raw)
        except ValueError as error:
            row["error"] = f"unreadable record: {error}"
            continue
        schema = record.get("schema") if isinstance(record, dict) else None
        row["schema"] = schema
        if schema not in LIFECYCLE_SCHEMAS:
            row["error"] = f"unsupported record schema {schema!r}"
            continue
        for location, table in record_locations(record):
            status, detail, identity = classify_capture(location, table, schema)
            if status is None:
                location["module_identity"] = identity
                binary, problem = binaries.select(identity)
                if problem:
                    status, detail = problem
                else:
                    pending[(binary, json.dumps(identity, sort_keys=True))].add(
                        module_identity.parse_location(location["location"])[1])
                    entries.append((location, binary, identity))
            location.update(status=status, detail=detail)
            row["locations"].append(location)
        for snapshot_key in ("snapshot", "late_snapshot"):
            processes = (record.get(snapshot_key) or {}).get("processes") or {}
            for pid, process in sorted(processes.items()):
                dump = (process or {}).get("minidump") or {}
                if dump.get("path"):
                    found = sorted(evidence.rglob(dump["path"]))
                    detail = dump_report(cdb, found[0], process, symbols) if len(found) == 1 else \
                        {"status": "unsupported-capture", "detail": f"{len(found)} files named {dump['path']}"}
                    row["dumps"].append({"pid": pid, "path": dump["path"], **detail})

    results = {}
    for (binary, identity), offsets in sorted(pending.items(), key=lambda item: (str(item[0][0]), item[0][1])):
        for offset, outcome in resolve_binary(cdb, binary, json.loads(identity), sorted(offsets), symbols).items():
            results[(binary, identity, offset)] = outcome
    for location, binary, identity in entries:
        offset = module_identity.parse_location(location["location"])[1]
        status, detail, symbol = results[(binary, json.dumps(identity, sort_keys=True), offset)]
        location.update(status=status, detail=detail, binary=str(binary))
        if symbol:
            location["symbol"] = symbol
    statuses = collections.Counter(location["status"] for row in report["records"] for location in row["locations"])
    report["summary"] = dict(sorted(statuses.items()))
    return report


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("evidence", type=Path)
    parser.add_argument("cdb")
    parser.add_argument("symbols", help="cdb symbol path, for example srv*CACHE*https://msdl.microsoft.com/...")
    parser.add_argument("--binaries", type=Path, action="append",
                        help="directory of candidate module builds (default: %%SystemRoot%%\\System32)")
    parser.add_argument("--output", type=Path, help="report path (default: EVIDENCE/symbols.json)")
    options = parser.parse_args(arguments)
    binaries = options.binaries or [Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"]

    def cdb(target, symbols, commands):
        return run_cdb(options.cdb, target, symbols, commands)

    report = symbolize(options.evidence, cdb, options.symbols, Binaries(binaries))
    output = options.output or options.evidence / "symbols.json"
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"symbolized {sum(len(row['locations']) for row in report['records'])} locations: {report['summary']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
