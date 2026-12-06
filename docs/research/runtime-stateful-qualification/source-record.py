#!/usr/bin/env python3
"""Compact native-probe results without changing measured observations.

Usage: python3 source-record.py OUTPUT_DIR [--replay SECOND_OUTPUT_DIR]
Writes JSON to stdout. Full commands/results remain in disposable output.
Repeated observations become digest-checked references to common_observations.
"""

import argparse
import copy
import hashlib
import json
from pathlib import Path


def observation_digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    original = json.loads((args.output / "results.json").read_text())
    result = copy.deepcopy(original)
    common = result["variants"]["v12-original"]["builds"]["O0"]["observations"]
    result["common_observations"] = common
    result["common_observations_sha256"] = observation_digest(common)
    for variant in result["variants"].values():
        for build in variant["builds"].values():
            observation = build.pop("observations")
            assert observation == common
            build["observations_sha256"] = observation_digest(observation)
            build["observation_count"] = len(observation)
    for sanitizer in result["sanitizers"].values():
        if "observations" in sanitizer:
            observation = sanitizer.pop("observations")
            sanitizer["observations_sha256"] = observation_digest(observation)
            sanitizer["observation_count"] = len(observation)
            sanitizer["matches_common_observations"] = observation == common
        if "stdout" in sanitizer:
            sanitizer["stdout_sha256"] = hashlib.sha256(sanitizer.pop("stdout").encode()).hexdigest()
    for check in result["function_type_checks"].values():
        if "stdout" in check:
            check["stdout_sha256"] = hashlib.sha256(check.pop("stdout").encode()).hexdigest()
    commands = json.loads((args.output / "commands.json").read_text())
    result["failed_command_receipts"] = [command for command in commands if command["returncode"]]
    for command in result["failed_command_receipts"]:
        command["stdout_sha256"] = hashlib.sha256(command.pop("stdout").encode()).hexdigest()
    if args.replay:
        replay = json.loads((args.replay / "results.json").read_text())
        assert replay["producer_sources"] == original["producer_sources"]
        observations_equal = True
        objects_equal = True
        executables_equal = True
        for name, variant in original["variants"].items():
            for optimization, build in variant["builds"].items():
                other = replay["variants"][name]["builds"][optimization]
                observations_equal &= build["observations"] == other["observations"]
                objects_equal &= build["object_sha256"] == other["object_sha256"]
                executables_equal &= build["executable_sha256"] == other["executable_sha256"]
        assert observations_equal
        result["clean_replay"] = {
            "same_producers": True, "all_normal_observations_equal": observations_equal,
            "all_normal_objects_identical": objects_equal,
            "all_normal_executables_identical": executables_equal,
            "sanitizer_statuses_equal": {k: v["status"] for k, v in original["sanitizers"].items()}
            == {k: v["status"] for k, v in replay["sanitizers"].items()},
            "negative_controls_detected": all(v["detected"] for v in replay["negative_controls"].values())}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
