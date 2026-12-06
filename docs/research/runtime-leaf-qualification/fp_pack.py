#!/usr/bin/env python3
"""Losslessly pack/unpack RTP.2a FP vectors as readable outcome dictionaries."""

import argparse
import hashlib
import itertools
import json
from pathlib import Path


ROUNDS = ["nearest", "downward", "upward", "towardzero"]
SEEDS = [0, 1]
VARIANTS = ["runtime", "musl", "ordinary-max-negative", "left-identity", "right-identity"]
AXES = {"round": ROUNDS, "seed": SEEDS, "pattern_order": "receipt.patterns insertion order",
        "variant": VARIANTS, "nesting": ["round", "seed", "x", "y", "variant"]}
INPUT_FIELDS = ["kind", "variant", "round", "seed", "x", "y"]
RESULT_FIELDS = ["result", "flags_before", "flags_after", "round_before", "round_after",
                 "control_before", "control_after", "runtime_errno", "harness_errno", "last_error"]
RECORD_FIELDS = INPUT_FIELDS + RESULT_FIELDS


def sha(data):
    return hashlib.sha256(data).hexdigest()


def compact(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def newline_name(raw):
    lines = raw.splitlines(keepends=True)
    if not lines:
        raise ValueError("empty source file")
    ending = b"\r\n" if lines[0].endswith(b"\r\n") else b"\n"
    if any(not line.endswith(ending) or (ending == b"\n" and line.endswith(b"\r\n")) for line in lines):
        raise ValueError("mixed or missing line endings")
    return "CRLF" if ending == b"\r\n" else "LF"


def expected_inputs(patterns):
    for rounding, seed, left, right, variant in itertools.product(ROUNDS, SEEDS, patterns, patterns, VARIANTS):
        yield {"kind": "result", "variant": variant, "round": rounding,
               "seed": seed, "x": left, "y": right}


def restore_vector(document, optimization):
    build = document["builds"][optimization]
    if build["line_ending"] not in {"LF", "CRLF"}:
        raise ValueError("invalid vector line ending")
    if build["original_vector_sha256"] != document["receipt"]["builds"][optimization]["result_vector_sha256"]:
        raise ValueError("packed vector identity contradicts the original receipt")
    newline = "\r\n" if build["line_ending"] == "CRLF" else "\n"
    patterns = list(document["receipt"]["patterns"].values())
    if len(patterns) != 20 or len(set(patterns)) != 20:
        raise ValueError("invalid input axis")
    id_rows = document["vectors"][build["vector"]]
    if len(id_rows) != 3200 or any(len(row) != 5 for row in id_rows):
        raise ValueError("invalid vector dimensions")
    ids = list(itertools.chain.from_iterable(id_rows))
    lines = [compact(build["identity"])]
    for fields, outcome_id in zip(expected_inputs(patterns), ids):
        if type(outcome_id) is not int or not 0 <= outcome_id < len(document["outcomes"]):
            raise ValueError("invalid outcome index")
        outcome = document["outcomes"][outcome_id]
        if len(outcome) != len(RESULT_FIELDS):
            raise ValueError("invalid outcome width")
        fields.update(zip(RESULT_FIELDS, outcome))
        lines.append(compact(fields))
    raw = (newline.join(lines) + newline).encode("utf-8")
    if sha(raw) != build["original_vector_sha256"]:
        raise ValueError("lossless vector reconstruction hash mismatch")
    return raw


def render(document):
    """Keep outcome and five-variant ID rows readable without verbose indentation."""
    metadata = {key: value for key, value in document.items() if key not in {"outcomes", "vectors"}}
    prefix = json.dumps(metadata, indent=2, ensure_ascii=False)
    sections = [prefix[:-2] + ",\n  \"outcomes\": [\n",
                ",\n".join("    " + compact(row) for row in document["outcomes"]),
                "\n  ],\n  \"vectors\": {\n"]
    vector_parts = []
    for name, rows in document["vectors"].items():
        vector_parts.append("    " + json.dumps(name) + ": [\n" +
                            ",\n".join("      " + compact(row) for row in rows) + "\n    ]")
    sections.extend([",\n".join(vector_parts), "\n  }\n}\n"])
    return "".join(sections)


def pack(source, destination):
    raw_receipt = (source / "fp-results.json").read_bytes()
    receipt = json.loads(raw_receipt)
    receipt_ending = newline_name(raw_receipt)
    reconstructed_receipt = (json.dumps(receipt, indent=2) + "\n").replace(
        "\n", "\r\n" if receipt_ending == "CRLF" else "\n").encode()
    if reconstructed_receipt != raw_receipt:
        raise ValueError("receipt formatting is not the documented original JSON encoding")
    document = {"schema_version": 1,
                "format": "RTP.2a lossless text observation dictionary; outcome_id_rows have five IDs in variant order",
                "axes": AXES,
                "record_fields": RECORD_FIELDS, "outcome_fields": RESULT_FIELDS,
                "original_receipt_sha256": sha(raw_receipt), "receipt_line_ending": receipt_ending,
                "receipt": receipt, "builds": {}, "outcomes": [], "vectors": {}}
    outcomes = {}
    vectors = {}
    patterns = list(receipt["patterns"].values())
    if sha(("\n".join(patterns) + "\n").encode("ascii")) != receipt["input_sha256"]:
        raise ValueError("pattern axis does not reproduce the input corpus identity")
    for optimization in ["O0", "O2"]:
        raw = (source / f"fp-{optimization}.jsonl").read_bytes()
        if sha(raw) != receipt["builds"][optimization]["result_vector_sha256"]:
            raise ValueError("source vector differs from its receipt")
        records = [json.loads(line) for line in raw.splitlines()]
        if len(records) != 16001 or records[0].get("kind") != "identity":
            raise ValueError("unexpected vector count or identity")
        ids = []
        for row, expected in zip(records[1:], expected_inputs(patterns)):
            if list(row) != RECORD_FIELDS or any(row[key] != value for key, value in expected.items()):
                raise ValueError("unexpected row fields, input order or input value")
            outcome = tuple(row[field] for field in RESULT_FIELDS)
            if outcome not in outcomes:
                outcomes[outcome] = len(document["outcomes"])
                document["outcomes"].append(list(outcome))
            ids.append(outcomes[outcome])
        key = tuple(ids)
        if key not in vectors:
            vectors[key] = "v" + str(len(document["vectors"]))
            document["vectors"][vectors[key]] = [ids[index:index + 5] for index in range(0, len(ids), 5)]
        document["builds"][optimization] = {"vector": vectors[key], "identity": records[0],
                                            "line_ending": newline_name(raw),
                                            "original_vector_sha256": sha(raw)}
        if restore_vector(document, optimization) != raw:
            raise ValueError("non-lossless observation projection")
    rendered = render(document)
    if json.loads(rendered) != document:
        raise ValueError("packed JSON rendering changed its data")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(rendered, encoding="utf-8", newline="\n")
    print(json.dumps({"file": str(destination), "sha256": sha(destination.read_bytes()),
                      "bytes": destination.stat().st_size, "outcomes": len(outcomes),
                      "distinct_vectors": len(vectors), "raw_vectors_round_trip": True}))


def unpack(source, destination):
    document = json.loads(source.read_text())
    if (type(document["schema_version"]) is not int or document["schema_version"] != 1
            or document["record_fields"] != RECORD_FIELDS or document["outcome_fields"] != RESULT_FIELDS
            or json.dumps(document["axes"], sort_keys=True) != json.dumps(AXES, sort_keys=True)
            or document["receipt_line_ending"] not in {"LF", "CRLF"}
            or set(document["builds"]) != {"O0", "O2"}):
        raise ValueError("unexpected packed observation schema")
    raw_vectors = {optimization: restore_vector(document, optimization) for optimization in ["O0", "O2"]}
    receipt = (json.dumps(document["receipt"], indent=2) + "\n").replace(
        "\n", "\r\n" if document["receipt_line_ending"] == "CRLF" else "\n").encode()
    if sha(receipt) != document["original_receipt_sha256"]:
        raise ValueError("lossless receipt reconstruction hash mismatch")
    corpus = ("\n".join(document["receipt"]["patterns"].values()) + "\n").encode("ascii")
    if sha(corpus) != document["receipt"]["input_sha256"]:
        raise ValueError("input corpus reconstruction hash mismatch")
    destination.mkdir(parents=True, exist_ok=False)
    for optimization, raw in raw_vectors.items():
        (destination / f"fp-{optimization}.jsonl").write_bytes(raw)
    (destination / "fp-results.json").write_bytes(receipt)
    (destination / "corpus.txt").write_bytes(corpus)
    print(json.dumps({"directory": str(destination), "verified_exact_vector_and_receipt_hashes": True}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["pack", "unpack"])
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "pack":
        pack(args.input, args.output)
    else:
        unpack(args.input, args.output)


if __name__ == "__main__":
    main()
