#!/usr/bin/env python3
"""Measure one explicit CPU.3f command; never enable a default campaign workload.

Each invocation is a new Python process. Audit counts cover Python opens and
subprocess starts, not kernel disk reads or Git's internal I/O. Linux RSS values
are process-lifetime high water; child RSS is a maximum, not a live tree sum.
"""

import argparse
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import json
from pathlib import Path
import platform
import resource
import sys
import time


ROOT = Path(__file__).resolve().parents[3]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measurement", type=Path, required=True)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    parser.error("a campaign command is required") if not command else None
    args.measurement.parent.mkdir(parents=True, exist_ok=True)
    args.log.parent.mkdir(parents=True, exist_ok=True)
    reads, processes = Counter(), []
    enabled = False

    def audit(event, values):
        if not enabled:
            return
        if event == "open" and isinstance(values[0], (str, bytes)):
            path = str(values[0])
            mode = values[1]
            if mode is None or "r" in mode or "+" in mode:
                reads[path] += 1
        elif event == "subprocess.Popen":
            processes.append([str(value) for value in values[1]])

    sys.addaudithook(audit)
    sys.path.insert(0, str(ROOT / "tests/differential"))
    sys.argv = ["campaign_execution.py", *command]
    started = time.monotonic()
    with args.log.open("w") as log, redirect_stdout(log), redirect_stderr(log):
        enabled = True
        try:
            from campaign_execution import main as execute
            status = execute()
        finally:
            enabled = False
    elapsed = time.monotonic() - started
    own, child = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    record = {"schema": "forge.cpu3f-measurement.v1", "command": command, "exit_code": status,
              "host": platform.platform(), "python": platform.python_version(), "elapsed_seconds": elapsed,
              "self_peak_rss_kib": own.ru_maxrss, "largest_reaped_child_rss_kib": child.ru_maxrss,
              "self_cpu_seconds": own.ru_utime + own.ru_stime,
              "child_cpu_seconds": child.ru_utime + child.ru_stime,
              "python_read_opens": sum(reads.values()), "unique_opened_paths": len(reads),
              "read_open_counts": dict(sorted(reads.items())), "subprocess_count": len(processes),
              "subprocesses": processes, "measurement_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "log_sha256": hashlib.sha256(args.log.read_bytes()).hexdigest(),
              "note": "Independent interpreter including imports, final validation and compression; OS page cache not flushed. "
                      "Python audit instrumentation adds overhead. RSS is not a live process-tree sum."}
    args.measurement.write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps({key: value for key, value in record.items()
                      if key not in {"read_open_counts", "subprocesses"}}, indent=2))
    return status


if __name__ == "__main__":
    sys.exit(main())
