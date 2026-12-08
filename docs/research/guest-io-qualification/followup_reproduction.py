#!/usr/bin/env python3
"""Reproduce independent review findings against the first IO.1b.1 implementation."""
import argparse
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

REVIEWED = "2c4bdda56f08627b77ef40ca98346abdb5b84e4b"
PREFIX = "docs/research/guest-io-qualification"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewed-checkout", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.reviewed_checkout.resolve()
    revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    if revision != REVIEWED:
        raise ValueError("review reproduction requires the exact intermediate revision")
    directory = root / PREFIX
    sys.path.insert(0, str(directory))
    spec = importlib.util.spec_from_file_location("reviewed_validator", directory / "validate.py")
    validator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validator)
    history = validator.History(root)
    ledger = validator.parse((directory / "captures.json").read_bytes())
    profiles = validator.parse((directory / "semantic-profiles.json").read_bytes())
    cases = []

    def command(item, name):
        return next(row for row in item["commands"] if row["label"] == name)

    def exercise(name, capture_name, mutate):
        entry = copy.deepcopy(next(item for item in ledger if item["name"] == capture_name))
        receipt = validator.parse((directory / entry["receipt"]).read_bytes())
        mutate(receipt, entry)
        raw = (json.dumps(receipt, indent=2, allow_nan=False) + "\n").encode()
        entry["sha256"] = validator.sha256(raw)
        try:
            validator.checked_record(raw, entry, history, profiles)
        except (ValueError, KeyError, TypeError) as error:
            outcome, reason = "rejected", str(error)
        else:
            outcome, reason = "false-pass", "intermediate validator accepted contradictory evidence"
        cases.append({"id": name, "outcome": outcome, "reason": reason,
                      "mutated_receipt_sha256": entry["sha256"]})

    def promote(receipt, entry):
        observations = copy.deepcopy(receipt["observations"])
        observations[5]["facts"]["packet_error"] = 995
        receipt.update(validator.rewrite_observations(receipt, observations))
        receipt["status"] = entry["status"] = "passed"
        receipt.pop("failure")
        receipt.pop("failure_stage")
        entry["name"] = "renamed-closure-promotion"

    def substitute_compiler(receipt, entry):
        receipt["compiler"] = "unrelated-executable"
        for label in ("compiler", "build"):
            command(receipt, label)["argv"][0] = "unrelated-executable"

    exercise("renamed-coordinated-failed-capture-promotion",
             "windows-closure-predicate-failed", promote)
    exercise("model-compiler-probe-nonsense", "model-release",
             lambda receipt, entry: command(receipt, "compiler").update(stdout="not a compiler\n", stderr=""))
    exercise("model-unrelated-compiler-substitution", "model-release", substitute_compiler)
    exercise("darwin-sdk-probe-nonsense", "darwin-release",
             lambda receipt, entry: command(receipt, "darwin-sdk").update(stdout="not an SDK\n"))
    exercise("darwin-os-probe-nonsense", "darwin-release",
             lambda receipt, entry: command(receipt, "darwin-os").update(stdout="not an OS\n"))
    report = {"reviewed_revision": REVIEWED, "cases": cases,
              "false_passes": sum(item["outcome"] == "false-pass" for item in cases),
              "method": "isolated reviewed worktree, in-memory copies and recomputed raw/receipt digests"}
    if report["false_passes"] != 5:
        raise ValueError("independent finding reproduction changed: " + json.dumps(report))
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
