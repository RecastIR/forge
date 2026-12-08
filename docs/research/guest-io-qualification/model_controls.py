#!/usr/bin/env python3
"""Run the v2 model's semantic controls without claiming receipt qualification."""
import argparse
import json
from pathlib import Path

import capture
import model_semantics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = capture.parse(args.receipt.read_bytes())
    capture.require(receipt["status"] == "passed" and receipt["kind"] == "model",
                    "successful model capture required")
    execution = next(command for command in receipt["commands"] if command["label"] == "execute")
    capture.require(capture.sha256(execution["stdout"].encode()) == receipt["stdout_sha256"],
                    "raw model output digest mismatch")
    rows = capture.rows(execution["stdout"])
    capture.require(capture.same(rows, receipt["observations"]), "raw/normalized model mismatch")
    model_semantics.validate(rows)
    controls = []
    for name, changed in model_semantics.corruption_controls(rows):
        # Exercise decoded raw rows too, preserving typed raw/normalized equality.
        raw = "".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n" for row in changed)
        observed = capture.rows(raw)
        capture.require(capture.same(observed, changed), "control normalization mismatch")
        try:
            model_semantics.validate(observed)
        except ValueError as error:
            controls.append({"id": name, "intended_layer": "independent model semantics",
                             "outcome": "rejected", "reason": str(error),
                             "mutated_stdout_sha256": capture.sha256(raw.encode())})
        else:
            raise ValueError("semantic false pass: " + name)
    report = {"producer_revision": receipt["source_revision"], "profile": receipt["profile"],
              "evidence_contract": model_semantics.TRACE_CONTRACT,
              "scenarios": len(rows), "schedules": len(rows[-1]["schedules"]),
              "aggregate": rows[-1]["facts"], "rejected_controls": len(controls),
              "controls": controls,
              "scope": "Standalone model semantic controls; ledger/provenance qualification is separate"}
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
