#!/usr/bin/env python3
"""Losslessly intern repeated event sequences in an RTP.2b reference receipt.

Only event storage changes. Every child metadata field and every event is kept.
Hydration checks each sequence, each child and the complete original JSON value.
The raw-input hash identifies the file before compaction, including any explicitly
added capture-location annotation. Parsed-event hashes are not raw stdout hashes.
"""

import argparse
import copy
import hashlib
import json
from pathlib import Path

ENCODING = "rtp2b-interned-event-sequences-v1"
ENCODING_KEY = "record_encoding"
POOL_KEY = "event_sequence_pool"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def semantic(events):
    return [event for event in events if event["kind"] not in {"contract", "function"}]


def validate_observations(receipt):
    for name, case in receipt["cases"].items():
        if case["observation_sha256"] != digest(semantic(case["events"])):
            raise ValueError(f"semantic observation digest mismatch: {name}")
    if "observation_sha256" in receipt:
        projection = {name: semantic(case["events"]) for name, case in receipt["cases"].items()}
        if receipt["observation_sha256"] != digest(projection):
            raise ValueError("complete semantic observation digest mismatch")


def sequences(events):
    """Split maximal contiguous identity/semantic groups; keep their exact order."""
    groups = []
    previous = None
    for event in events:
        kind = event["kind"] if event["kind"] in {"contract", "function"} else "semantic"
        if kind != previous:
            groups.append([])
            previous = kind
        groups[-1].append(event)
    return groups


def render(receipt, style):
    if style == "indent2-trailing-newline":
        return (json.dumps(receipt, indent=2) + "\n").encode()
    if style == "compact-no-newline":
        return json.dumps(receipt, separators=(",", ":")).encode()
    if style == "compact-trailing-newline":
        return (json.dumps(receipt, separators=(",", ":")) + "\n").encode()
    raise ValueError(f"no exact byte renderer for {style}")


def compact(raw):
    receipt = json.loads(raw)
    if ENCODING_KEY in receipt or POOL_KEY in receipt:
        raise ValueError("input is already compact or uses reserved record fields")
    validate_observations(receipt)
    result = copy.deepcopy(receipt)
    pool = {}
    for name, case in result["cases"].items():
        events = case["events"]
        refs = []
        for group in sequences(events):
            key = digest(group)
            if key in pool and pool[key] != group:
                raise ValueError("conflicting sequence digest")
            pool[key] = group
            refs.append(key)
        case["events"] = {"sequence_refs": refs, "sha256": digest(events)}
    styles = ("indent2-trailing-newline", "compact-no-newline", "compact-trailing-newline")
    style = next((style for style in styles if render(receipt, style) == raw), "object-equivalent-only")
    result[ENCODING_KEY] = {
        "name": ENCODING,
        "original_file_sha256": hashlib.sha256(raw).hexdigest(),
        "original_file_bytes": len(raw),
        "original_json_sha256": digest(receipt),
        "original_rendering": style,
        "hash_encoding": "SHA-256 of UTF-8 JSON with sorted keys and separators comma/colon",
        "retained": "all original fields and ordered events; only repeated event sequences are interned",
        "stdout_note": "producer raw stdout hashes/lengths are retained when present; parsed-event hashes never replace missing raw stdout hashes",
    }
    result[POOL_KEY] = pool
    if hydrate(result) != receipt:
        raise ValueError("compaction did not preserve the original JSON value")
    return result


def hydrate(record):
    if ENCODING_KEY not in record:
        validate_observations(record)
        return copy.deepcopy(record)
    encoding = record[ENCODING_KEY]
    if encoding["name"] != ENCODING:
        raise ValueError(f"unsupported reference record encoding: {encoding['name']}")
    result = copy.deepcopy(record)
    pool = result.pop(POOL_KEY)
    result.pop(ENCODING_KEY)
    for key, group in pool.items():
        if digest(group) != key:
            raise ValueError(f"event sequence digest mismatch: {key}")
    used = set()
    for name, case in result["cases"].items():
        descriptor = case["events"]
        if not isinstance(descriptor, dict) or descriptor.keys() != {"sequence_refs", "sha256"}:
            raise ValueError(f"invalid event reference descriptor: {name}")
        events = []
        for key in descriptor["sequence_refs"]:
            if key not in pool:
                raise ValueError(f"missing event sequence {key} for {name}")
            used.add(key)
            events.extend(copy.deepcopy(pool[key]))
        if digest(events) != descriptor["sha256"]:
            raise ValueError(f"child event digest mismatch: {name}")
        case["events"] = events
    if used != pool.keys():
        raise ValueError("unreferenced event sequences in compact receipt")
    if digest(result) != encoding["original_json_sha256"]:
        raise ValueError("hydrated receipt differs from original JSON digest")
    validate_observations(result)
    if encoding["original_rendering"] != "object-equivalent-only":
        rendered = render(result, encoding["original_rendering"])
        if hashlib.sha256(rendered).hexdigest() != encoding["original_file_sha256"]:
            raise ValueError("hydrated receipt differs from original file digest")
    return result


def load(path):
    return hydrate(json.loads(Path(path).read_text()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("compact", "hydrate", "verify"))
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--captured-from", help="producing job URL, added only to the compactor wrapper")
    args = parser.parse_args()
    raw = args.input.read_bytes()
    record = json.loads(raw)
    if args.operation == "verify":
        receipt = hydrate(record)
        print(json.dumps({"status": "verified", "cases": len(receipt["cases"]),
                          "json_sha256": digest(receipt),
                          "observation_sha256": receipt.get("observation_sha256")}))
        return
    if not args.output:
        parser.error("compact and hydrate require --output")
    if args.output.exists():
        raise FileExistsError(f"refusing to replace {args.output}")
    result = compact(raw) if args.operation == "compact" else hydrate(record)
    if args.captured_from:
        if args.operation != "compact":
            parser.error("--captured-from applies only to compact")
        result[ENCODING_KEY]["capture_provenance"] = {
            "url": args.captured_from,
            "note": "producing job receipt payload retained byte-faithfully; annotation is outside original JSON",
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    style = record.get(ENCODING_KEY, {}).get("original_rendering", "object-equivalent-only")
    if args.operation == "hydrate" and style != "object-equivalent-only":
        args.output.write_bytes(render(result, style))
    else:
        args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"status": {"compact": "compacted", "hydrate": "hydrated"}[args.operation], "input_bytes": len(raw),
                      "output_bytes": args.output.stat().st_size,
                      "cases": len(result["cases"])}))


if __name__ == "__main__":
    main()
