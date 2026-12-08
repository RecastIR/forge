#!/usr/bin/env python3
"""Reproduce IO.1b.1 false passes against the explicitly reviewed validator.

Use an isolated worktree at START. Never write retained evidence. The current
validator must reject these inputs; this diagnostic intentionally runs START.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

START = "157c745e3676e139b99261bb7104b8304ce0cf02"
PREFIX = "docs/research/guest-io-qualification"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-checkout", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.baseline_checkout.resolve()
    revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    if revision != START:
        raise ValueError("baseline checkout must be the exact reviewed revision")
    directory = root / PREFIX
    sys.path.insert(0, str(directory))
    spec = importlib.util.spec_from_file_location("reviewed_io_validator", directory / "validate.py")
    validator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validator)
    history = validator.History(root)
    ledger = validator.parse((directory / "captures.json").read_bytes())
    profiles = validator.parse((directory / "semantic-profiles.json").read_bytes())
    failures = next(entry for entry in ledger if entry["name"] == "windows-closure-predicate-failed")
    success = next(entry for entry in ledger if entry["name"] == "windows-release")
    original = validator.parse((directory / failures["receipt"]).read_bytes())
    passed = validator.parse((directory / success["receipt"]).read_bytes())
    validator.check(original, failures, history, profiles)
    validator.check(passed, success, history, profiles)

    cases = []

    def add(name, layer, mutate, receipt=original, entry=failures, mutate_entry=None):
        changed, registration = copy.deepcopy(receipt), copy.deepcopy(entry)
        mutate(changed)
        if mutate_entry:
            mutate_entry(registration)
        # Recompute the enclosing receipt digest. The original ledger is untouched.
        raw = (json.dumps(changed, indent=2, allow_nan=False) + "\n").encode()
        registration["sha256"] = hashlib.sha256(raw).hexdigest()
        assert validator.sha256(raw) == validator.digest(registration["sha256"])
        try:
            validator.check(validator.parse(raw), registration, history, profiles)
        except (ValueError, TypeError, KeyError) as error:
            outcome, reason = "rejected", str(error)
        else:
            outcome, reason = "false-pass", "reviewed validator accepted contradictory evidence"
        cases.append({"id": name, "intended_layer": layer, "outcome": outcome, "reason": reason,
                      "mutated_receipt_sha256": registration["sha256"]})

    def command(row, name):
        return next(item for item in row["commands"] if item["label"] == name)

    def closure(row, value, raw=True, normalized=True):
        observations = copy.deepcopy(row["observations"])
        next(item for item in observations if item["id"] == "IO-O06")["facts"]["packet_error"] = value
        if raw:
            output = "".join(json.dumps(item, sort_keys=True) + "\n" for item in observations)
            command(row, "execute")["stdout"] = output
            row["stdout_sha256"] = validator.sha256(output.encode())
        if normalized:
            row["observations"] = observations

    add("IO-EN01-raw", "raw/normalized equality", lambda row: closure(row, 995, normalized=False))
    add("IO-EN01-normalized", "raw/normalized equality", lambda row: closure(row, 995, raw=False))
    add("IO-EN02", "original closure observation and predicate", lambda row: closure(row, 995))
    add("IO-EN03", "raw output digest", lambda row: row.update(stdout_sha256="0" * 64))
    add("IO-EN04-system", "native host admission", lambda row: row["host"].update(system="Linux"))
    add("IO-EN04-architecture", "native architecture admission", lambda row: row["host"].update(machine="arm64"))
    add("IO-EN05-build", "historical build target",
        lambda row: command(row, "build")["argv"].__setitem__(-1, "/Fe:unrelated.exe"))
    add("IO-EN05-execute", "historical execution target",
        lambda row: command(row, "execute").update(argv=["unrelated.exe"]))
    add("IO-EN06", "completed command outcome", lambda row: command(row, "build").update(exit_code=1))
    add("IO-EN07", "failure-stage classification", lambda row: row.update(failure_stage="build"))
    add("IO-EN08", "original predicate rejection", lambda row: row.update(failure="ValueError: unrelated failure"))
    # This existing check already rejects an uncoordinated status change.
    add("IO-EN09-ledger", "ledger status", lambda row: row.update(status="passed"))
    add("IO-EN18", "exact historical timeout", lambda row: command(row, "build").update(timeout_seconds=59),
        passed, success)
    add("IO-EN19-number", "timeout boolean type", lambda row: command(row, "build").update(timed_out=0),
        passed, success)
    add("IO-EN19-string", "timeout boolean type", lambda row: command(row, "build").update(timed_out="false"),
        passed, success)
    add("IO-EN20", "finite nonnegative duration", lambda row: command(row, "build").update(elapsed_seconds=-1),
        passed, success)
    add("IO-EN21", "exact instrumentation scope",
        lambda row: row["instrumentation"].update(scope="Forge and system libraries"), passed, success)
    add("IO-EN22", "command environment policy",
        lambda row: command(row, "build").update(environment={"CXXFLAGS": "-fsanitize=thread"}), passed, success)
    add("IO-EN23", "native/model receipt scope",
        lambda row: row.update(scope="independent lifecycle model"), passed, success)
    report = {
        "starting_revision": START,
        "audited_production_baseline": validator.capture.BASELINE,
        "method": "in-memory copies; recomputed receipt and selected raw digests; retained evidence untouched",
        "cases": cases,
        "false_passes": sum(case["outcome"] == "false-pass" for case in cases),
        "existing_rejections": sum(case["outcome"] == "rejected" for case in cases),
    }
    # A changed baseline result is a failed reproduction, never silently updated evidence.
    assert report["false_passes"] == 18, report
    assert report["existing_rejections"] == 1, report
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
