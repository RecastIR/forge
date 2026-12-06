#!/usr/bin/env python3
"""Require the retained RTP.2a guest PEs to execute, not just complete the probe.

guest_probe.py reports status "completed" even when Forge rejects a build. This
check reads one guest-results.json and fails unless every optimization level
matches the PE identity retained in guest-windows.json. A Windows receipt must
also show actual Windows execution with exit 42. A Darwin receipt must show
compiler exit 0, a published executable, actual native execution, exit 42 and
empty streams.
"""

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LEVELS = ("O0", "O2")


def windows_failures(builds, retained):
    failures = []
    for opt in LEVELS:
        row, expected = builds.get(opt, {}), retained[opt]
        if row.get("sha256") != expected["sha256"]:
            failures.append(f"{opt}: PE {row.get('sha256')} differs from retained {expected['sha256']}")
        if row.get("stage") != "actual-Windows-independent-EXE-execution" or row.get("exit") != 42:
            failures.append(f"{opt}: Windows stage {row.get('stage')!r} exit {row.get('exit')!r}")
    return failures


def darwin_failures(builds, retained):
    failures = []
    for opt in LEVELS:
        row, expected = builds.get(opt, {}), retained[opt]
        observed = {key: row.get(key) for key in ("pe_sha256", "windows_exit", "compiler_exit", "published",
                                                  "stage", "exit", "stdout", "stderr", "matches_windows")}
        required = {"pe_sha256": expected["sha256"], "windows_exit": 42, "compiler_exit": 0, "published": True,
                    "stage": "translated-Darwin-execution", "exit": 42, "stdout": "", "stderr": "",
                    "matches_windows": True}
        failures.extend(f"{opt}: {key} is {observed[key]!r}, expected {value!r}"
                        for key, value in required.items() if observed[key] != value)
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["windows", "darwin"])
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    retained = json.loads((HERE / "guest-windows.json").read_text())["builds"]
    report = json.loads(args.receipt.read_text())
    builds = report.get("builds", {})
    check = windows_failures if args.mode == "windows" else darwin_failures
    failures = check(builds, retained)
    if set(builds) != set(LEVELS):
        failures.append(f"expected exactly {LEVELS}, found {sorted(builds)}")

    summary = {"mode": args.mode, "receipt": str(args.receipt), "source_head": report.get("source_head"),
               "passed": not failures, "failures": failures}
    print(json.dumps(summary, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
