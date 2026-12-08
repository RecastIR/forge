"""Observe the CI.4c lifecycle fixtures on Windows (authoritative) or under pinned Wine (comparative).

Each launch runs the native observer (entry-lifecycle/observe.c) under lifecycle.run, so the
observer and every process it starts stay inside the existing ownership boundary with bounded,
confirmed cleanup. The observer records the initial thread's retirement through its own handle,
whether the process outlives it, and how the process ends. The guest's own records add what its
threads saw. A surviving process is an observation (outcome survived-horizon), never an ordinary
completion, and every observation is compared with the manifest's declared hypotheses.

docs/research/entry-lifecycle-semantics.md describes the investigation and its evidence.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys
import time

import lifecycle

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "entry-lifecycle/manifest.json"
RUN_SCHEMA = "forge.entry-lifecycle-run.v1"
OBSERVATION_SCHEMA = "forge.entry-lifecycle-observation.v1"
RECORD = struct.Struct("<IIQ")
TAGS = {1: "start", 2: "thread", 3: "worker", 4: "ready", 5: "seen-initial-exit", 6: "seen-process-exit",
        7: "heartbeat", 8: "worker-return", 9: "onexit", 10: "main-return", 11: "initial-terminal",
        12: "faulting", 20: "dll"}
DLL_REASONS = {0: "process-detach", 1: "process-attach", 2: "thread-attach", 3: "thread-detach"}
# The observer's own margin: its horizon, a confirmed TerminateProcess wait and process start.
OBSERVER_MARGIN_SECONDS = 40
LOAD_PROCESSES = 4
LONG_HORIZON_MS = 300000


class InputError(Exception):
    """The inputs are not the producer's: nothing is launched."""


def load_manifest(path=MANIFEST):
    manifest = json.loads(Path(path).read_text())
    if manifest.get("schema") != "forge.entry-lifecycle-fixtures.v1":
        raise InputError(f"{path}: unexpected manifest schema")
    return manifest


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def generated(fixture):
    return fixture.get("producer", "generate.py") == "generate.py"


def input_names(manifest):
    """The images that the producer packages: everything generate.py builds from the manifest."""
    return [manifest["observer"]["name"], manifest["dll"]["name"],
            *(row["name"] for row in manifest["fixtures"] if generated(row))]


def verify_inputs(directory, manifest, sums_digest):
    """Bind every input to the producer's SHA256SUMS, whose own digest the producer published.

    A fixture built in the research job itself is identified by the digest of the file found
    here; an absent one is reported as not run, never silently skipped.
    """
    sums = directory / "SHA256SUMS"
    if not sums.is_file():
        raise InputError(f"{sums} is missing")
    data = sums.read_bytes()
    if sums_digest and sha256(data) != sums_digest:
        raise InputError(f"SHA256SUMS digest {sha256(data)} differs from the producer's {sums_digest}")
    listed = {}
    for line in data.decode("ascii").splitlines():
        digest, name = line.split(maxsplit=1)
        listed[name.lstrip("*")] = digest
    required = input_names(manifest)
    if missing := [name for name in required if name not in listed]:
        raise InputError(f"SHA256SUMS does not list {missing}")
    for name in required:
        actual = sha256((directory / name).read_bytes())
        if actual != listed[name]:
            raise InputError(f"{name} has digest {actual}, SHA256SUMS lists {listed[name]}")
    identities = {name: {"sha256": listed[name], "identity": "producer-sha256sums"} for name in required}
    for row in manifest["fixtures"]:
        path = directory / row["name"]
        if not generated(row) and path.is_file():
            identities[row["name"]] = {"sha256": sha256(path.read_bytes()), "identity": "built-in-job"}
    return identities


def decode_records(data):
    """Decode the guest's fixed-size records; a torn tail is kept as an explicit fact."""
    rows = [RECORD.unpack_from(data, offset) for offset in range(0, len(data) - len(data) % RECORD.size, RECORD.size)]
    return [{"tag": TAGS.get(tag, f"unknown-{tag}"), "thread": thread, "value": value} for tag, thread, value in rows], \
        len(data) % RECORD.size


def parse_observation(text):
    """Parse the observer's key=value facts; failures may repeat and are kept as a list."""
    facts = {"observer_failure": []}
    for line in text.splitlines():
        if line:
            key, _, value = line.partition("=")
            if key == "observer_failure":
                facts[key].append(value)
            else:
                facts[key] = value
    return facts


def number(facts, key):
    return int(facts[key]) if key in facts and facts[key].isdigit() else None


def summarize(facts, records, torn, stdout):
    """Derive the comparable observation from the observer's facts and the guest's records."""
    initial = number(facts, "initial_thread_id")
    workers = [row["value"] for row in records if row["tag"] == "worker"]
    roles = {initial: "initial", **{worker: "worker" for worker in workers}}

    def first(tag):
        return next((row["value"] for row in records if row["tag"] == tag), None)

    summary = {
        "outcome": facts.get("outcome"),
        "observer_status": number(facts, "observer_status"),
        "observer_failures": facts.get("observer_failure", []),
        "ready": facts.get("ready") == "1",
        "initial_retired": facts.get("initial_retired") == "1",
        "initial_exit": number(facts, "initial_exit"),
        "initial_final_exit": number(facts, "initial_final_exit"),
        "process_alive_at_initial_retirement": (facts["process_alive_at_initial_retirement"] == "1"
                                                if "process_alive_at_initial_retirement" in facts else None),
        "threads_at_initial_retirement": number(facts, "threads_at_initial_retirement_count"),
        "threads_at_horizon": number(facts, "threads_at_horizon_count"),
        "initial_live_at_horizon": (facts["threads_at_horizon_initial_live"] == "1"
                                    if "threads_at_horizon_initial_live" in facts else None),
        "cleanup_confirmed": facts.get("cleanup_confirmed", "1" if facts.get("outcome") != "survived-horizon" else "0") == "1",
        "process_exit": number(facts, "process_exit"),
        "initial_retired_ms": number(facts, "initial_retired_ms"),
        "process_ended_ms": number(facts, "process_ended_ms"),
        "worker_exits": [number(facts, f"worker_exit.{worker}") for worker in workers],
        "seen_initial_exit": first("seen-initial-exit"),
        "seen_process_exit": first("seen-process-exit"),
        "heartbeats": sum(row["tag"] == "heartbeat" for row in records),
        "onexit": any(row["tag"] == "onexit" for row in records),
        "terminal_record": first("initial-terminal"),
        "dll": [DLL_REASONS.get(row["value"] & 0xff, f"reason-{row['value'] & 0xff}")
                + ("+reserved" if row["value"] & 0x100 else "") + ":" + roles.get(row["thread"], "other")
                for row in records if row["tag"] == "dll"],
        "records": [f"{row['tag']}:{roles.get(row['thread'], 'other') if row['thread'] else '-'}:{row['value']}"
                    for row in records],
        "torn_record_bytes": torn,
        "stdout_hex": stdout.hex(),
    }
    return summary


# Fields that only describe a process that ended on its own or by request.
EXIT_FIELDS = {"process_exit", "initial_final_exit", "worker_exits", "onexit", "stdout_hex", "dll",
               "seen_initial_exit", "seen_process_exit", "heartbeats"}


def compare(hypothesis, summary):
    """Return every declared, non-null hypothesis that the observation contradicts."""
    mismatches = []
    survived = summary["outcome"] == "survived-horizon"
    for key, expected in sorted(hypothesis.items()):
        if expected is None:
            continue
        if survived and key in EXIT_FIELDS and hypothesis.get("outcome") is None:
            # An environment-dependent case that did not end: its exit facts were not produced.
            continue
        if summary.get(key) != expected:
            mismatches.append({"field": key, "expected": expected, "observed": summary.get(key)})
    return mismatches


def guest_path(path, wine):
    return "Z:" + str(path).replace("/", "\\") if wine else str(path)


def launch(fixture, inputs, work, wine, horizon_ms, label):
    """Run the observer once for one fixture and return (observation, lifecycle record)."""
    work.mkdir(parents=True)
    observer = inputs / load_manifest()["observer"]["name"]
    prefix = f"Local\\forge-lifecycle-{os.getpid()}-{time.monotonic_ns()}"
    arguments = [guest_path(path, wine) for path in (inputs / fixture["name"], work / "records.bin", work / "stdout.bin")]
    arguments += [prefix, fixture["action"], str(horizon_ms), guest_path(work / "observation.txt", wine)]
    argv = [wine, guest_path(observer, wine), *arguments] if wine else [str(observer), *arguments]
    timeout = horizon_ms / 1000 + OBSERVER_MARGIN_SECONDS
    failure = None
    try:
        with open(os.devnull, "rb") as stdin:
            result = lifecycle.run(argv, timeout, stdin=stdin, capture_output=True, cwd=work)
        record = result.lifecycle
        status = result.returncode & 0xffffffff
    except (lifecycle.LifecycleTimeout, lifecycle.ObserverFailure) as error:
        lifecycle.retain(error.lifecycle, label)
        record, status, failure = error.lifecycle, None, f"{type(error).__name__}: {error}"

    text = (work / "observation.txt").read_text() if (work / "observation.txt").is_file() else ""
    records, torn = decode_records((work / "records.bin").read_bytes()) if (work / "records.bin").is_file() else ([], 0)
    stdout = (work / "stdout.bin").read_bytes() if (work / "stdout.bin").is_file() else b""
    summary = summarize(parse_observation(text), records, torn, stdout)
    summary["observer_exit"] = status
    summary["observer_launch_failure"] = failure
    if status != 0 or failure:
        lifecycle.retain(record, label)
    return summary, record


def busy_load(count):
    """Start count busy-loop processes, the synthetic load of CI.4's windows-load arm."""
    return [subprocess.Popen([sys.executable, "-c", "while True: pass"]) for _ in range(count)]


def host_identity(wine):
    identity = {"python": platform.python_version(), "platform": platform.platform(), "machine": platform.machine()}
    if wine:
        identity["wine"] = subprocess.run([wine, "--version"], capture_output=True, text=True).stdout.strip()
        identity["reference_image"] = os.environ.get("FORGE_REFERENCE_IMAGE")
    else:
        identity["windows_version"] = platform.version()
        identity["runner_image"] = os.environ.get("ImageVersion")
    return identity


def plan(manifest, arm, repeat, only):
    fixtures = [row for row in manifest["fixtures"] if not only or row["id"] in only]
    if arm == "idle":
        return [(row, row["horizon_ms"]) for row in fixtures for _ in range(repeat)]
    dependent = [row for row in fixtures if row["class"] == "environment-dependent"]
    if arm == "load":
        return [(row, row["horizon_ms"]) for row in dependent for _ in range(repeat)]
    if arm == "long":
        return [(row, LONG_HORIZON_MS) for row in dependent if row["id"] == "L10"]
    raise ValueError(f"unknown arm {arm}")


def observe(inputs, out, environment, arm, repeat, only, sums_digest):
    manifest = load_manifest()
    digests = verify_inputs(inputs, manifest, sums_digest)
    wine = os.environ.get("FORGE_WINE") if environment == "wine" else None
    if environment == "wine" and not wine:
        raise InputError("FORGE_WINE names no Wine loader")
    launches = []
    not_run = []
    load = busy_load(LOAD_PROCESSES) if arm in ("load", "long") else []
    try:
        for index, (fixture, horizon_ms) in enumerate(plan(manifest, arm, repeat, only)):
            label = f"{environment}-{arm}-{index:03d}-{fixture['id']}"
            if fixture["name"] not in digests:
                not_run.append({"label": label, "id": fixture["id"],
                                "reason": f"{fixture['producer']} input is not available in this environment"})
                continue
            summary, record = launch(fixture, inputs, out / "launches" / label, wine, horizon_ms, label)
            mismatches = compare(fixture["windows"], summary)
            launches.append({"label": label, "id": fixture["id"], "name": fixture["name"],
                             **digests[fixture["name"]], "action": fixture["action"],
                             "horizon_ms": horizon_ms, "class": fixture["class"], "observation": summary,
                             "hypothesis_mismatches": mismatches,
                             "lifecycle": {key: record.get(key) for key in ("outcome", "phase", "guest_status", "failure_kinds")}
                             if record else None})
            print(f"{label}: {summary['outcome']} process_exit={summary['process_exit']} "
                  f"initial_exit={summary['initial_exit']} mismatches={len(mismatches)}", flush=True)
    finally:
        for process in load:
            process.kill()
            process.wait(10)

    failures = [row["label"] for row in launches
                if row["observation"]["observer_exit"] != 0 or not row["observation"]["cleanup_confirmed"]]
    mismatched = [row["label"] for row in launches if row["hypothesis_mismatches"]]
    report = {"schema": RUN_SCHEMA, "observation_schema": OBSERVATION_SCHEMA, "environment": environment,
              "authority": "authoritative" if environment == "windows" else "comparative",
              "arm": arm, "load_processes": len(load), "host": host_identity(wine),
              "run": {key: os.environ.get(key) for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_SHA")},
              "observer": {"name": manifest["observer"]["name"], **digests[manifest["observer"]["name"]]},
              "inputs_sha256sums": sha256((inputs / "SHA256SUMS").read_bytes()),
              "launches": launches, "not_run": not_run, "observer_failures": failures, "hypothesis_mismatches": mismatched}
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{environment}-{arm}.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    # Wine is comparative: only its observer failures fail the arm. A Windows hypothesis mismatch
    # is a finding that the report must explain, so the arm fails and keeps its evidence.
    return 1 if failures or (environment == "windows" and mismatched) else 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--list-inputs"]:
        # The producer packages exactly these names (.github/workflows/ci.yml).
        print("\n".join(input_names(load_manifest())))
        return 0
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("inputs", type=Path, help="directory holding the producer's lifecycle inputs and SHA256SUMS")
    parser.add_argument("out", type=Path)
    parser.add_argument("--environment", choices=("windows", "wine"), required=True)
    parser.add_argument("--arm", choices=("idle", "load", "long"), default="idle")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--only", nargs="*", default=())
    parser.add_argument("--sums-digest", default=os.environ.get("LIFECYCLE_INPUTS_SHA256"))
    args = parser.parse_args(argv)
    try:
        return observe(args.inputs.resolve(), args.out.resolve(), args.environment, args.arm, args.repeat,
                       set(args.only), args.sums_digest)
    except InputError as error:
        print(f"entry-lifecycle inputs rejected: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
