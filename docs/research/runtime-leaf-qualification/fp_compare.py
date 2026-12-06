#!/usr/bin/env python3
"""Compare already captured RTP.2a FP vectors with an identified Windows UCRT."""

import argparse
import hashlib
import json
from pathlib import Path

from fp_probe import classification, numerical_equal


def load(directory):
    directory = Path(directory)
    report = json.loads((directory / "fp-results.json").read_text())
    data = {}
    for build in ("O0", "O2"):
        raw = (directory / f"fp-{build}.jsonl").read_bytes()
        if hashlib.sha256(raw).hexdigest() != report["builds"][build]["result_vector_sha256"]:
            raise ValueError(f"{directory}: vector identity mismatch")
        records = [json.loads(line) for line in raw.splitlines()]
        if records[0]["kind"] != "identity" or len(records) != 16001:
            raise ValueError("unexpected vector format/count")
        data[build] = {}
        for row in records[1:]:
            key = (row["round"], row["seed"], row["x"], row["y"], row["variant"])
            if key in data[build]:
                raise ValueError("duplicate vector entry")
            data[build][key] = row
    return report, data


def compare(reference, candidate, mxcsr=False):
    totals = dict(cases=0, exact_bits_differ=0, numerical_class_differ=0,
                  nan_class_differ=0, nan_payload_or_sign_differ=0, signed_zero_differ=0,
                  flags_differ=0, runtime_errno_differ=0)
    hardware = dict(initial_status_differ=0, added_status_differ=0,
                    invalid_added_differ=0, denormal_added_differ=0,
                    lost_status_differ=0, candidate_control_changes=0) if mxcsr else None
    examples = []
    for key, row in candidate.items():
        expected = reference[key[:4] + ("runtime",)]
        a, b = classification(row["result"]), classification(expected["result"])
        metrics = {
            "exact_bits_differ": row["result"] != expected["result"],
            "numerical_class_differ": not numerical_equal(row["result"], expected["result"]),
            "nan_class_differ": a != b and ("nan" in a or "nan" in b),
            # Exclude the quiet/signaling bit, which has its own class metric.
            "nan_payload_or_sign_differ": "nan" in a and "nan" in b and
                ((int(row["result"], 16) ^ int(expected["result"], 16)) &
                 ((1 << 63) | ((1 << 51) - 1))) != 0,
            "signed_zero_differ": a == b == "zero" and row["result"] != expected["result"],
            "flags_differ": row["flags_after"] != expected["flags_after"],
            "runtime_errno_differ": row["runtime_errno"] != expected["runtime_errno"],
        }
        totals["cases"] += 1
        for metric, mismatch in metrics.items():
            totals[metric] += mismatch
        if hardware is not None:
            before = int(row["control_before"], 16)
            after = int(row["control_after"], 16)
            reference_before = int(expected["control_before"], 16)
            reference_after = int(expected["control_after"], 16)
            added = (after & ~before) & 63
            reference_added = (reference_after & ~reference_before) & 63
            hardware["initial_status_differ"] += (before & 63) != (reference_before & 63)
            hardware["added_status_differ"] += added != reference_added
            hardware["invalid_added_differ"] += (added & 1) != (reference_added & 1)
            hardware["denormal_added_differ"] += (added & 2) != (reference_added & 2)
            hardware["lost_status_differ"] += (before & ~after & 63) != (reference_before & ~reference_after & 63)
            hardware["candidate_control_changes"] += (before & ~63) != (after & ~63)
        if any(metrics.values()) and len(examples) < 12:
            examples.append({"round": key[0], "seed": key[1], "x": key[2], "y": key[3],
                             "candidate": row["result"], "windows": expected["result"],
                             "candidate_flags": row["flags_after"], "windows_flags": expected["flags_after"],
                             "differences": [metric for metric, mismatch in metrics.items() if mismatch]})
    if totals["cases"] != 3200:
        raise ValueError("incomplete comparison")
    return {**totals, "mxcsr_status_deltas": hardware,
            "mxcsr_rule": "Compare added/lost low-six status bits against each call's baseline; initial status differences are harness setup observations, not function mismatches" if mxcsr else
                          "Not compared: candidate is not x64; portable fenv flags do not qualify missing x86 denormal/control effects",
            "examples": examples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--windows", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    windows, reference = load(args.windows)
    if "windows" not in windows or windows["windows"]["runtime"]["path"].lower().split("\\")[-1] != "ucrtbase.dll":
        raise ValueError("reference is not an identified Windows UCRT capture")
    result = {"windows_identity": windows["windows"], "input_sha256": windows["input_sha256"],
              "identity_path_rule": "Only repository-reference path separators are canonicalized from Windows backslashes to slashes; source hashes, revisions, fixture bytes and every result/state value remain exact",
              "windows_vector_sha256": {build: windows["builds"][build]["result_vector_sha256"]
                                        for build in ("O0", "O2")}, "candidates": []}
    for directory in args.candidate:
        report, vectors = load(directory)
        if report["input_sha256"] != windows["input_sha256"] or report["patterns"] != windows["patterns"]:
            raise ValueError("different input corpus")
        if report["fixture_sha256"] != windows["fixture_sha256"]:
            raise ValueError("different original fixture source")
        candidate_upstream = dict(report["upstream"])
        windows_upstream = dict(windows["upstream"])
        for upstream in [candidate_upstream, windows_upstream]:
            upstream["provenance_record"] = upstream["provenance_record"].replace("\\", "/")
        if candidate_upstream != windows_upstream:
            raise ValueError("different upstream source identity")
        candidate = {"stage": report["stage"], "platform": report["platform"], "machine": report["machine"],
                     "compiler": report["compiler"], "source_sha": report["source_sha"], "builds": {}}
        for build in ("O0", "O2"):
            candidate["builds"][build] = {
                "identity": report["builds"][build]["identity"],
                "vector_sha256": report["builds"][build]["result_vector_sha256"],
                "variants": {variant: compare(reference[build], {key: row for key, row in vectors[build].items()
                                                                  if key[-1] == variant},
                                               report["machine"].lower() in {"amd64", "x86_64"})
                             for variant in ("runtime", "musl", "ordinary-max-negative")},
            }
        result["candidates"].append(candidate)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main()
