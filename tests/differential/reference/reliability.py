"""Repeat focused reference launches and record each launch's outcome and latency.

The reproduction workflow (.github/workflows/reference-reliability.yml) runs this
driver against either the instrumented harness in this checkout or the baseline
harness of an earlier revision: `--harness` names the directory whose
crt_streams.launch() is measured. Every launch is recorded, so near misses (slow
but successful launches) are visible alongside failures. This is a measurement,
not a qualification: it never replaces or retries a required CI stage.

Each label's expected outcome comes from the observation the repository already
pins for it (reliability_expectations.py), resolved from this checkout before
any launch. An unresolved expectation exits 2 without launching. Otherwise the
driver exits nonzero unless every launch is an expected completion.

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

import reliability_expectations as expectations

SCHEMA = "forge.reference-reliability-run.v2"
SCOPE = ("Reliability measurement of repeated reference launches. An expected completion matches the "
         "repository's pinned observation for that label; this is not a semantic qualification.")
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
BACKENDS = {"windows-isolated": "windows", "windows-load": "windows", "wine-isolated": "wine"}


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


def failure_classification(error):
    """Classify a launch that raised, by the harness's own exception types."""
    if isinstance(error, subprocess.TimeoutExpired):
        return expectations.TIMEOUT, {"phase": getattr(error, "lifecycle", None) and error.lifecycle.get("phase")}
    name = type(error).__name__
    if name == "ObserverFailure":
        return expectations.OBSERVER_FAILURE, {"kind": getattr(error, "kind", None)}
    if name == "CaptureParentFailure":
        record = getattr(error, "record", None) or {}
        return expectations.LAUNCH_FAILURE, {"attribution": record.get("attribution", "unresolved"),
                                             "failure_record": (record.get("failure_record") or {}).get("state")}
    if isinstance(error, OSError):
        return expectations.LAUNCH_FAILURE, {"attribution": "unresolved"}
    return expectations.INFRASTRUCTURE_FAILURE, {}


def measure(launch, executables, entry, wine, expectation):
    label, name, args, redirection = entry
    started = time.monotonic()
    record = {"label": label}
    try:
        returncode, stdout, stderr = launch_once(launch, (executables / name).resolve(), args, redirection, wine)
    except Exception as error:  # Classified and recorded; the run still fails.
        classification, detail = failure_classification(error)
        record.update(classification=classification, error=f"{type(error).__name__}: {error}"[:2000], **detail)
        stderr = getattr(error, "redirected_stderr", None) or getattr(error, "stderr", None)
        if stderr:
            record["stderr_tail"] = stderr[-STDERR_TAIL:].decode("utf-8", "backslashreplace")
    else:
        classification, status, reasons = expectations.classify(expectation, returncode, stdout, stderr)
        record.update(classification=classification, returncode=returncode, status=status,
                      streams=digest(json.dumps([digest(stdout or b""), digest(stderr or b"")]).encode()))
        if reasons:
            record["reasons"] = reasons
        if classification != expectations.EXPECTED and stderr:
            record["stderr_tail"] = stderr[-STDERR_TAIL:].decode("utf-8", "backslashreplace")
    record["seconds"] = round(time.monotonic() - started, 6)
    return record


def quantile(values, fraction):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(fraction * len(ordered)))] if ordered else None


def summarize(records, described):
    by_label = collections.defaultdict(list)
    for record in records:
        by_label[record["label"]].append(record)
    labels = {}
    for label in sorted(by_label.keys() | described.keys()):
        rows = by_label.get(label, [])
        seconds = [row["seconds"] for row in rows]
        completed = [row for row in rows if row.get("status") is not None]
        labels[label] = {
            "expected": described.get(label),
            "launches": len(rows),
            "classifications": dict(collections.Counter(row["classification"] for row in rows)),
            "statuses": dict(collections.Counter(f"0x{row['status']:08x}" for row in completed)),
            "distinct_streams": len({row["streams"] for row in completed}),
            "seconds": {"median": statistics.median(seconds), "p99": quantile(seconds, 0.99),
                        "max": max(seconds)} if seconds else None,
            "near_misses": {str(limit): sum(value > limit for value in seconds) for limit in NEAR_MISS_SECONDS},
        }
    failures = sum(row["classification"] != expectations.EXPECTED for row in records)
    unstable = [label for label, summary in labels.items() if len(summary["statuses"]) > 1]
    unmeasured = [label for label, summary in labels.items() if not summary["launches"]]
    return {"launches": len(records), "failures": failures, "unstable_labels": unstable,
            "unmeasured_labels": unmeasured,
            "classifications": dict(collections.Counter(row["classification"] for row in records)),
            "labels": labels}


def start_load(processes):
    """Busy-loop processes that contend for the runner's CPUs during the arm."""
    return [subprocess.Popen([sys.executable, "-c", "while True: pass"]) for _ in range(processes)]


def resolve_arm(options, backend, executables):
    """Resolve every expectation, or record why not and launch nothing."""
    if BACKENDS[options.arm] != backend:
        error = f"arm {options.arm} measures {BACKENDS[options.arm]}, but this launcher is {backend}"
    else:
        try:
            return expectations.resolve(ARMS[options.arm], backend, executables)
        except expectations.ExpectationError as failure:
            error = str(failure)
    options.output.mkdir(parents=True, exist_ok=True)
    (options.output / "expectation-error.json").write_text(json.dumps(
        {"schema": SCHEMA, "arm": options.arm, "backend": backend, "error": error}, indent=2) + "\n")
    print(f"expectation unresolved, no launch: {error}", file=sys.stderr)
    return None


def run(options):
    wine = os.environ.get("FORGE_WINE")
    # Resolved from this checkout before the measured harness is importable.
    resolved = resolve_arm(options, "wine" if wine else "windows", options.executables)
    if resolved is None:
        return 2
    sys.path.insert(0, str(options.harness.resolve()))
    launch = importlib.import_module("crt_streams").launch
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
                    record = measure(launch, options.executables, entry, wine, resolved[entry[0]])
                    records.append(record)
                    log.write(json.dumps(record, sort_keys=True) + "\n")
                    if record["classification"] != expectations.EXPECTED or record["seconds"] > NEAR_MISS_SECONDS[0]:
                        print(json.dumps(record, sort_keys=True), flush=True)
    finally:
        for process in load:
            process.kill()
            process.wait()
    described = {label: expectation.describe() for label, expectation in resolved.items()}
    return publish(options, records, described, {"harness": str(options.harness), "load_processes": options.load,
                                                  "budget_seconds": options.seconds, "rounds": rounds})


def read_round(directory, arm):
    """One fresh-container round: its records, its expectations, or why it is incomplete."""
    labels = [entry[0] for entry in ARMS[arm]]
    try:
        lines = (directory / "launches.jsonl").read_text(encoding="utf-8").splitlines()
        records = [json.loads(line) for line in lines]
        summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return [], None, f"unreadable round evidence: {type(error).__name__}"
    if any(not isinstance(row, dict) or row.get("classification") not in expectations.CLASSIFICATIONS
           for row in records):
        return [], None, "a launch record has no valid classification"
    if [row["label"] for row in records] != labels:
        return records, None, f"{len(records)} of {len(labels)} launches recorded"
    described = {label: row.get("expected") for label, row in summary.get("labels", {}).items()}
    return records, described, None


def container_failure(directory, records):
    """The container status unless it is exactly what the round's own records explain."""
    try:
        text = (directory / "container-status").read_text().strip()
    except OSError:
        return "container status missing"
    if text not in ("0", "1"):
        return f"container status {text!r}"
    failed = any(row["classification"] != expectations.EXPECTED for row in records)
    if (text == "1") != failed:
        return f"container status {text} contradicts the round's launch records"
    return None


def combine(options):
    """Summarize rounds that each ran in their own container (the fresh-container arm).

    A round counts only when it recorded every launch of the arm against the same
    expectations and its container status is the one those records imply (0 when
    every launch was expected, 1 otherwise). Anything else is an incomplete round or
    a container failure, never a guest observation.
    """
    rounds = sorted((path for path in options.rounds_root.iterdir() if path.is_dir()), key=lambda path: path.name)
    records, container_failures, incomplete, described = [], [], [], None
    for directory in rounds:
        round_records, round_described, problem = read_round(directory, options.arm)
        if problem is None and described is not None and round_described != described:
            problem = "expectations differ from earlier rounds"
        if problem is not None:
            incomplete.append({"round": directory.name, "reason": problem})
            continue
        described = round_described
        failure = container_failure(directory, round_records)
        if failure is not None:
            container_failures.append({"round": directory.name, "reason": failure})
            continue
        records.extend(round_records)
    return publish(options, records, described or {},
                   {"rounds": len(rounds), "container_failures": container_failures, "incomplete_rounds": incomplete})


def publish(options, records, described, detail):
    options.output.mkdir(parents=True, exist_ok=True)
    summary = {"schema": SCHEMA, "scope": SCOPE, "arm": options.arm, "variant": options.label, **detail,
               "host": {"system": platform.system(), "release": platform.release(), "version": platform.version(),
                        "machine": platform.machine(), "image": os.environ.get("ImageVersion")},
               "run": {key: os.environ.get(key) for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_SHA")},
               **summarize(records, described)}
    (options.output / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: summary[key] for key in ("arm", "variant", "launches", "failures", "unstable_labels")}))
    failed = (summary["failures"] or summary["unstable_labels"] or summary["unmeasured_labels"] or not records
              or not described or detail.get("container_failures") or detail.get("incomplete_rounds"))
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
