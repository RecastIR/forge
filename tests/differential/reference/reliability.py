"""Repeat focused reference launches and record each launch's outcome and latency.

The reproduction workflow (.github/workflows/reference-reliability.yml) runs this
driver against either the instrumented harness in this checkout or the baseline
harness of an earlier revision: `--harness` names the directory whose
crt_streams.launch() is measured. Every launch is recorded, so near misses (slow
but successful launches) are visible alongside failures. This is a measurement,
not a qualification: it never replaces or retries a required CI stage, and it
exits nonzero when any launch failed or produced an unexpected observation.

The record format is described in docs/research/reference-process-reliability.md.
"""
import argparse
import collections
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
import time

SCHEMA = "forge.reference-reliability-run.v1"
NEAR_MISS_SECONDS = (1.0, 5.0)
STDERR_TAIL = 2048

# (label, executable, arguments, redirection). Case numbers are crt-stream-reference
# cases; the Windows set covers the executables of incidents I1-I3, I5-I7 and the
# Wine set the cases of I4 and its earlier occurrences (04, 19).
WINDOWS_ISOLATED = [
    ("stream-11-file", "crt-stream-reference.exe", ["11"], "file"),
    ("stream-11-pipe", "crt-stream-reference.exe", ["11"], "pipe"),
    ("stream-47-file", "crt-stream-reference.exe", ["47"], "file"),
    ("stream-47-pipe", "crt-stream-reference.exe", ["47"], "pipe"),
    ("matherr-direct", "crt-matherr-direct.exe", [], "pipe"),
    ("dynamic-tls", "executable-dynamic-tls.exe", [], "pipe"),
    ("amsg-unused", "crt-amsg-exit-unused.exe", [], "pipe"),
    ("amsg-marker-control", "crt-amsg-marker-control.exe", [], "pipe"),
]
ARMS = {
    "windows-isolated": WINDOWS_ISOLATED,
    # Under synthetic load: probes built in the job from load-probes/ plus the incident
    # fixtures. Each probe pair differs only in whether the entry point returns 42 or calls
    # ExitProcess(42), so probe-msvcrt-return is the positive control that load still
    # produces the stall. Fixtures that returned from their entry point stalled on every
    # loaded launch; fixtures built with the process-exit entry must not.
    "windows-load": [
        ("probe-nocrt", "probe-nocrt.exe", [], "pipe"),
        ("probe-nocrt-return", "probe-nocrt-return.exe", [], "pipe"),
        ("probe-msvcrt", "probe-msvcrt.exe", [], "pipe"),
        ("probe-msvcrt-return", "probe-msvcrt-return.exe", [], "pipe"),
        ("probe-crt", "probe-crt.exe", [], "pipe"),
        *WINDOWS_ISOLATED,
    ],
    "wine-isolated": [
        (f"stream-{case}-{redirection}", "crt-stream-reference.exe", [case], redirection)
        for case in ("24", "04", "19") for redirection in ("pipe", "file")
    ],
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def launch_once(launch, pe, args, redirection, wine):
    if redirection == "pipe":
        run = launch(pe, args, wine, capture_output=True)
        return run.returncode, run.stdout, run.stderr
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        try:
            run = launch(pe, args, wine, stdout=output, stderr=errors)
        except Exception as error:
            # A redirected stream is invisible to the launcher; keep its tail for attribution.
            errors.seek(0)
            error.redirected_stderr = errors.read()
            raise
        output.seek(0)
        errors.seek(0)
        return run.returncode, output.read(), errors.read()


def measure(launch, executables, entry, wine):
    label, name, args, redirection = entry
    started = time.monotonic()
    record = {"label": label}
    try:
        status, stdout, stderr = launch_once(launch, (executables / name).resolve(), args, redirection, wine)
        # Stream bytes are recorded but not compared: some cases legitimately vary,
        # for example Wine's page-fault report for case 24. The status must not.
        record.update(outcome="completed", status=status & 0xffffffff,
                      streams=digest(json.dumps([digest(stdout), digest(stderr)]).encode()))
    except subprocess.TimeoutExpired as error:
        record.update(outcome="timeout", phase=getattr(error, "lifecycle", {}).get("phase"))
    except Exception as error:  # Recorded by type; the run still fails.
        record.update(outcome="error", error=f"{type(error).__name__}: {error}"[:2000])
        stderr = getattr(error, "redirected_stderr", None) or getattr(error, "stderr", None)
        if stderr:
            record["stderr_tail"] = stderr[-STDERR_TAIL:].decode("utf-8", "backslashreplace")
    record["seconds"] = round(time.monotonic() - started, 6)
    return record


def quantile(values, fraction):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(fraction * len(ordered)))] if ordered else None


def summarize(records):
    by_label = collections.defaultdict(list)
    for record in records:
        by_label[record["label"]].append(record)
    labels = {}
    for label, rows in sorted(by_label.items()):
        seconds = [row["seconds"] for row in rows]
        completed = [row for row in rows if row["outcome"] == "completed"]
        labels[label] = {
            "launches": len(rows),
            "outcomes": dict(collections.Counter(row["outcome"] for row in rows)),
            "statuses": dict(collections.Counter(f"0x{row['status']:08x}" for row in completed)),
            "distinct_streams": len({row["streams"] for row in completed}),
            "seconds": {"median": statistics.median(seconds), "p99": quantile(seconds, 0.99), "max": max(seconds)},
            "near_misses": {str(limit): sum(value > limit for value in seconds) for limit in NEAR_MISS_SECONDS},
        }
    failures = sum(row["outcome"] != "completed" for row in records)
    unstable = [label for label, summary in labels.items() if len(summary["statuses"]) > 1]
    return {"launches": len(records), "failures": failures, "unstable_labels": unstable, "labels": labels}


def start_load(processes):
    """Busy-loop processes that contend for the runner's CPUs during the arm."""
    return [subprocess.Popen([sys.executable, "-c", "while True: pass"]) for _ in range(processes)]


def run(options):
    sys.path.insert(0, str(options.harness.resolve()))
    launch = importlib.import_module("crt_streams").launch
    wine = os.environ.get("FORGE_WINE")
    options.output.mkdir(parents=True, exist_ok=True)
    records = []
    load = start_load(options.load)
    deadline = time.monotonic() + (options.seconds or 0)
    rounds = 0

    def another_round():
        if options.rounds is not None:
            return rounds < options.rounds
        return time.monotonic() < deadline

    try:
        with (options.output / "launches.jsonl").open("w", encoding="utf-8") as log:
            while another_round():
                rounds += 1
                for entry in ARMS[options.arm]:
                    record = measure(launch, options.executables, entry, wine)
                    records.append(record)
                    log.write(json.dumps(record, sort_keys=True) + "\n")
                    if record["outcome"] != "completed" or record["seconds"] > NEAR_MISS_SECONDS[0]:
                        print(json.dumps(record, sort_keys=True), flush=True)
    finally:
        for process in load:
            process.kill()
            process.wait()
    return publish(options, records, {"harness": str(options.harness), "load_processes": options.load,
                                      "budget_seconds": options.seconds, "rounds": rounds})


def combine(options):
    """Summarize rounds that each ran in their own container (the fresh-container arm)."""
    rounds = sorted(path for path in options.rounds_root.iterdir() if path.is_dir())
    records, container_failures = [], []
    for directory in rounds:
        log = directory / "launches.jsonl"
        round_records = []
        if log.is_file():
            round_records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        records.extend(round_records)
        # A round's own launch failure also fails its container; only an unexplained
        # nonzero container status (or a missing one) is a separate container failure.
        status = directory / "container-status"
        explained = any(row["outcome"] != "completed" for row in round_records)
        if not status.is_file() or (status.read_text().strip() != "0" and not explained):
            container_failures.append(directory.name)
    return publish(options, records, {"rounds": len(rounds), "container_failures": container_failures})


def publish(options, records, detail):
    options.output.mkdir(parents=True, exist_ok=True)
    summary = {"schema": SCHEMA, "arm": options.arm, "variant": options.label, **detail,
               "host": {"system": platform.system(), "release": platform.release(), "version": platform.version(),
                        "machine": platform.machine(), "image": os.environ.get("ImageVersion")},
               "run": {key: os.environ.get(key) for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_SHA")},
               **summarize(records)}
    (options.output / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: summary[key] for key in ("arm", "variant", "launches", "failures", "unstable_labels")}))
    failed = summary["failures"] or summary["unstable_labels"] or detail.get("container_failures") or not records
    return 1 if failed else 0


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    measure_parser = commands.add_parser("run", help="repeat one arm's launches")
    measure_parser.add_argument("--harness", type=Path, required=True, help="directory providing crt_streams.launch")
    measure_parser.add_argument("--executables", type=Path, required=True)
    budget = measure_parser.add_mutually_exclusive_group(required=True)
    budget.add_argument("--seconds", type=float, help="wall-clock budget; whole rounds start until it expires")
    budget.add_argument("--rounds", type=int, help="number of passes over the arm's launches")
    measure_parser.add_argument("--load", type=int, default=0, help="number of busy-loop background processes")
    combine_parser = commands.add_parser("combine", help="summarize per-container rounds")
    combine_parser.add_argument("rounds_root", type=Path)
    for command in (measure_parser, combine_parser):
        command.add_argument("--arm", choices=ARMS, required=True)
        command.add_argument("--output", type=Path, required=True)
        command.add_argument("--label", default="", help="free-form arm variant recorded in the summary")
    options = parser.parse_args(arguments)
    return run(options) if options.command == "run" else combine(options)

if __name__ == "__main__":
    sys.exit(main())
