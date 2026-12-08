"""Observe the CI.4c lifecycle fixtures on Windows (authoritative) or under pinned Wine (comparative).

This module is the single authority for the experiment's plan, observation format and comparison.
The driver uses it to run an arm; the evidence validator (docs/research/entry-lifecycle/
validate_evidence.py) loads the same module at the recorded research revision to reconstruct the
plan and re-derive every launch from its retained raw evidence.

Subcommands:
  list-inputs                      images the producer packages
  producer-identity INPUTS         write INPUTS/identity.json in the producer job (ci.yml)
  admit ZIP OUT                    verify a producer artifact against GitHub's digest and admit it
  job-built EXE ...                record the identity of the job-built MSVC/UCRT fixture (L07u)
  plan / budget                    the authoritative inventory and its conservative time bounds
  observe INPUTS OUT               run one arm into an immutable experiment directory
  fault-matrix INPUTS OUT          exercise the observer's injected failure paths (never evidence)

Each launch runs the native observer (entry-lifecycle/observe.c) under lifecycle.run, so the observer
and every process it starts stay inside CI.4's ownership boundary with bounded, confirmed cleanup.
A surviving process is an observation (outcome survived-horizon), never an ordinary completion.
docs/research/entry-lifecycle-semantics.md describes the investigation and its evidence contract.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import struct
import subprocess
import sys
import time
import zipfile

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[2]
MANIFEST_PATH = "tests/differential/reference/entry-lifecycle/manifest.json"
DRIVER_PATH = "tests/differential/reference/entry_lifecycle.py"
WORKFLOW_PATH = ".github/workflows/entry-lifecycle-research.yml"
MANIFEST = REPOSITORY / MANIFEST_PATH

MANIFEST_SCHEMA = "forge.entry-lifecycle-fixtures.v2"
PRODUCER_SCHEMA = "forge.entry-lifecycle-producer.v1"
ADMISSION_SCHEMA = "forge.entry-lifecycle-admission.v1"
JOB_BUILT_SCHEMA = "forge.entry-lifecycle-job-built.v1"
PLAN_SCHEMA = "forge.entry-lifecycle-plan.v1"
LAUNCH_SCHEMA = "forge.entry-lifecycle-launch.v1"
EXPERIMENT_SCHEMA = "forge.entry-lifecycle-experiment.v1"
REPORT_SCHEMA = "forge.entry-lifecycle-run.v2"
OBSERVATION_SCHEMA = "forge.entry-lifecycle-observation.v2"
PLAN_VERSION = 1
AUTHORITY = {"windows": "authoritative", "wine": "comparative"}

# Every source whose bytes define the experiment. A producer artifact is compatible with a research
# checkout only when all of these are identical in both.
EXPERIMENT_SOURCES = (
    MANIFEST_PATH,
    "tests/differential/reference/entry-lifecycle/observe.c",
    "tests/differential/reference/entry-lifecycle/ucrt-main.c",
    "tests/fixtures/lifecycle/lifecycle.c",
    "tests/fixtures/generate.py",
    DRIVER_PATH,
    "tests/differential/reference/lifecycle.py",
    WORKFLOW_PATH,
    ".github/actions/llvm/action.yml",
    "cmake/ci_host.py",
)
TOOLS = ("clang", "lld-link", "llvm-dlltool", "llvm-mc")

RECORD = struct.Struct("<IIQ")
TAGS = {1: "start", 2: "thread", 3: "worker", 4: "ready", 5: "seen-initial-exit", 6: "seen-process-exit",
        7: "heartbeat", 8: "worker-return", 9: "onexit", 10: "main-return", 11: "initial-terminal",
        12: "faulting", 20: "dll"}
DLL_REASONS = {0: "process-detach", 1: "process-attach", 2: "thread-attach", 3: "thread-detach"}
# lifecycle.c ends the guest with these statuses when it cannot publish a record (111) or when one
# of its own setup steps fails (112-126). Neither is a lifecycle result.
RECORD_FAILURE_STATUS = 111
GUEST_SETUP_STATUSES = range(112, 127)
STILL_ACTIVE = 259
WAIT_TIMEOUT = 258
U32 = 0xFFFFFFFF
U64 = 0xFFFFFFFFFFFFFFFF

# Observer exit statuses (observe.c).
OBSERVER_COMPLETE, OBSERVER_FAILURE, OBSERVER_UNCONFIRMED, OBSERVER_UNPUBLISHED, OBSERVER_USAGE = 0, 2, 3, 4, 64
# lifecycle.run's own margin beyond the observer's horizon: confirmed cleanup and process start.
OBSERVER_MARGIN_SECONDS = 40

# Each operation the observer can fail deliberately (fault=), with the fixture whose path reaches it.
FAULT_OPERATIONS = {
    "create-records": "L01", "create-stdout": "L01", "create-event": "L01", "create-process": "L01",
    "resume": "L01", "phase1_wait": "L01", "phase2_wait": "L01", "initial-exit-code": "L01",
    "process_probe": "L01", "phase3_wait": "L01", "process-exit-code": "L01", "final-exit-code": "L01",
    "open-records": "L04", "read-records": "L04", "open-worker": "L04", "set-proceed": "L04",
    "snapshot": "L04", "set-release": "L04", "worker-exit-code": "L04",
    "terminate-request": "L11", "cleanup-terminate": "L03", "cleanup.wait": "L03",
    "cleanup-exit-code": "L03", "publish": "L01",
}

# Launch statuses. Only "observed" can support or contradict a hypothesis.
STATUSES = ("observed", "observer-failure", "unconfirmed-cleanup", "infrastructure-failure", "invalid-observation",
            "guest-publication-failure", "guest-setup-failure", "incomplete-records", "fault-injected",
            "unavailable-required", "inapplicable")


class InputError(Exception):
    """The inputs are not the producer's, or are incompatible: nothing is launched."""


class PlanError(Exception):
    """The requested arm has no valid inventory."""


class ObservationError(Exception):
    """An observation is malformed, incomplete or contradictory: it fails closed."""


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    return sha256(Path(path).read_bytes())


def canonical(document):
    return (json.dumps(document, indent=2, sort_keys=True) + "\n").encode()


def write_json(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical(document))


# --- Manifest and plan --------------------------------------------------------------------------

def load_manifest(path=MANIFEST, text=None):
    manifest = json.loads(text if text is not None else Path(path).read_text())
    if manifest.get("schema") != MANIFEST_SCHEMA:
        raise InputError(f"{path}: unexpected manifest schema {manifest.get('schema')!r}")
    ids = [row["id"] for row in manifest["fixtures"]]
    if len(set(ids)) != len(ids):
        raise InputError(f"{path}: duplicate fixture ids")
    for name, arm in manifest["arms"].items():
        for environment in arm["environments"]:
            repeat = arm["repeat"].get(environment)
            if environment not in AUTHORITY or not isinstance(repeat, int) or repeat < 1:
                raise InputError(f"{path}: arm {name} has no valid repeat for {environment}")
    return manifest


def generated(row):
    return row.get("producer", "generate.py") == "generate.py"


def fixture(manifest, fixture_id):
    return next(row for row in manifest["fixtures"] if row["id"] == fixture_id)


def input_names(manifest):
    """The images that the producer packages: everything generate.py builds from the manifest."""
    return [manifest["observer"]["name"], manifest["dll"]["name"],
            *(row["name"] for row in manifest["fixtures"] if generated(row))]


def plan(manifest, environment, arm):
    """The authoritative inventory of one arm: one row per planned launch, in launch order.

    An inapplicable fixture keeps its rows, marked with the manifest's reason, so that its absence
    is explicit rather than silent. An arm with no applicable launch is an error.
    """
    spec = manifest["arms"].get(arm)
    if spec is None:
        raise PlanError(f"unknown arm {arm!r}")
    if environment not in spec["environments"]:
        raise PlanError(f"arm {arm!r} is not defined for {environment}")
    select = spec["select"]
    ids = {row["id"] for row in manifest["fixtures"]}
    if isinstance(select, list) and not set(select) <= ids:
        raise PlanError(f"arm {arm!r} selects unknown fixtures {sorted(set(select) - ids)}")
    chosen = [row for row in manifest["fixtures"]
              if select == "all" or (isinstance(select, list) and row["id"] in select) or row["class"] == select]
    rows = []
    for row in chosen:
        reason = row.get("inapplicable", {}).get(environment)
        for repetition in range(1, spec["repeat"][environment] + 1):
            planned = {"launch_id": f"{environment}/{arm}/{row['id']}/r{repetition}", "fixture": row["id"],
                       "name": row["name"], "environment": environment, "arm": arm, "repetition": repetition,
                       "horizon_ms": spec.get("horizon_ms", row["horizon_ms"]), "action": row["action"],
                       "producer": row.get("producer", "generate.py"),
                       "applicability": "inapplicable" if reason else "required"}
            if reason:
                planned["reason"] = reason
            rows.append(planned)
    if not any(row["applicability"] == "required" for row in rows):
        raise PlanError(f"arm {arm!r} has no applicable launch in {environment}")
    return rows


def plan_document(manifest, environment, arm):
    return {"schema": PLAN_SCHEMA, "plan_version": PLAN_VERSION, "environment": environment, "arm": arm,
            "load_processes": manifest["arms"][arm]["load_processes"], "partial": False,
            "launches": plan(manifest, environment, arm)}


def launch_file(planned):
    return f"launches/{planned['fixture']}-r{planned['repetition']}.json"


def arm_bound_seconds(manifest, environment, arm):
    """The worst case of one arm: every launch reaches its horizon and needs confirmed cleanup."""
    budget = manifest["budget"]
    return sum(row["horizon_ms"] / 1000 + budget["cleanup_seconds"] + budget["launch_overhead_seconds"]
               for row in plan(manifest, environment, arm) if row["applicability"] == "required")


def budget_report(manifest, workflow_text=None):
    """Conservative minutes per research job, checked against the workflow's timeouts and the budget."""
    budget = manifest["budget"]
    jobs = {}
    for environment in AUTHORITY:
        arms = [arm for arm, spec in manifest["arms"].items() if environment in spec["environments"]]
        seconds = budget["setup_seconds"][environment] + sum(arm_bound_seconds(manifest, environment, arm)
                                                              for arm in arms)
        launches = sum(len([row for row in plan(manifest, environment, arm) if row["applicability"] == "required"])
                       for arm in arms)
        jobs[environment] = {"arms": arms, "launches": launches, "bound_seconds": seconds,
                             "bound_minutes": math.ceil(seconds / 60)}
    total = budget["source_job_minutes"] + sum(job["bound_minutes"] for job in jobs.values())
    report = {"runner_minutes": budget["runner_minutes"], "source_job_minutes": budget["source_job_minutes"],
              "jobs": jobs, "bound_minutes": total, "fits": total <= budget["runner_minutes"]}
    if workflow_text is not None:
        timeouts = workflow_timeouts(workflow_text)
        report["timeouts"] = timeouts
        report["timeouts_cover_bounds"] = timeouts.get("source", 0) >= budget["source_job_minutes"] and all(
            timeouts.get(environment, 0) >= job["bound_minutes"] for environment, job in jobs.items())
        report["timeouts_fit"] = sum(timeouts.get(name, 0) for name in ("source", *AUTHORITY)) <= budget["runner_minutes"]
    return report


def workflow_timeouts(text):
    """timeout-minutes of each top-level job in the research workflow."""
    timeouts, job = {}, None
    for line in text.splitlines():
        if match := re.fullmatch(r"  ([a-z][a-z0-9-]*):\s*", line):
            job = match.group(1)
        elif job and (match := re.fullmatch(r"    timeout-minutes:\s*(\d+)\s*", line)):
            timeouts[job] = int(match.group(1))
    return timeouts


# --- Identity -----------------------------------------------------------------------------------

def source_identities(root=REPOSITORY):
    return {path: sha256_file(Path(root) / path) for path in EXPERIMENT_SOURCES}


def read_sums(path):
    listed = {}
    for line in Path(path).read_text(encoding="ascii").splitlines():
        digest, name = line.split(maxsplit=1)
        name = name.lstrip("*")
        if not re.fullmatch(r"[0-9a-f]{64}", digest) or name in listed:
            raise InputError(f"{path}: malformed or duplicate line for {name}")
        listed[name] = digest
    return listed


def cmake_tools(cache):
    """The tool paths the fixture generator was configured with (tests/CMakeLists.txt)."""
    paths = {}
    for line in Path(cache).read_text().splitlines():
        name, _, value = line.partition(":")
        if name in TOOLS and "=" in value:
            paths[name] = value.split("=", 1)[1]
    if set(paths) != set(TOOLS):
        raise InputError(f"{cache} does not name every fixture tool {TOOLS}")
    return paths


def tool_identity(path):
    """A tool's binary digest and, where it reports one, its version line. llvm-dlltool has no
    --version, so its digest alone identifies it within the pinned LLVM package."""
    banner = subprocess.run([path, "--version"], capture_output=True, text=True).stdout
    versions = [line.strip() for line in banner.splitlines() if "version" in line.lower() or line.startswith("LLD ")]
    return {"version": versions[0] if versions else None, "sha256": sha256_file(path)}


def producer_identity(inputs, cache, environ=os.environ, root=REPOSITORY, tools=None):
    """The producer's own record, packaged inside the artifact that GitHub's digest then covers."""
    manifest = load_manifest(Path(root) / MANIFEST_PATH)
    sums = Path(inputs) / "SHA256SUMS"
    listed = read_sums(sums)
    if set(listed) != set(input_names(manifest)):
        raise InputError(f"SHA256SUMS lists {sorted(listed)}, the manifest requires {sorted(input_names(manifest))}")
    for name, digest in listed.items():
        if sha256_file(Path(inputs) / name) != digest:
            raise InputError(f"{name} differs from SHA256SUMS")
    required = ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_SHA", "FORGE_PRODUCER_HEAD_SHA")
    if missing := [name for name in required if not environ.get(name)]:
        raise InputError(f"producer identity needs {missing}")
    if tools is None:
        tools = {name: tool_identity(path) for name, path in sorted(cmake_tools(cache).items())}
    return {
        "schema": PRODUCER_SCHEMA,
        "producer": {"run_id": str(environ["GITHUB_RUN_ID"]), "run_attempt": str(environ["GITHUB_RUN_ATTEMPT"]),
                     "workflow_ref": environ.get("GITHUB_WORKFLOW_REF"), "job": environ.get("GITHUB_JOB"),
                     "event": environ.get("GITHUB_EVENT_NAME"), "merge_commit": environ["GITHUB_SHA"],
                     "head_commit": environ["FORGE_PRODUCER_HEAD_SHA"],
                     "base_commit": environ.get("FORGE_PRODUCER_BASE_SHA"),
                     "runner_image": environ.get("ImageVersion"), "runner_os": environ.get("ImageOS"),
                     "fixture_directory": environ.get("FORGE_PRODUCER_FIXTURES", "build/dev/fixtures/Debug")},
        "toolchain": tools,
        "sources": source_identities(root),
        "sha256sums": sha256_file(sums),
        "files": dict(sorted(listed.items())),
    }


def admit(archive, artifact_digest, run_id, head_sha, out, root=REPOSITORY, research_commit=None):
    """Admit a producer artifact only if GitHub's digest, the producer's identity and the research
    checkout's experiment sources all agree. Raises InputError before anything is launched."""
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", artifact_digest or ""):
        raise InputError("the producer artifact has no GitHub-recorded sha256 digest")
    data = Path(archive).read_bytes()
    if f"sha256:{sha256(data)}" != artifact_digest:
        raise InputError(f"artifact digest sha256:{sha256(data)} differs from GitHub's {artifact_digest}")
    out = Path(out)
    out.mkdir(parents=True)
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.namelist():
            path = PurePosixPath(member)
            if path.is_absolute() or ".." in path.parts or len(path.parts) != 1:
                raise InputError(f"artifact member {member!r} is not a plain file name")
        bundle.extractall(out)
    if not (out / "identity.json").is_file():
        raise InputError("the producer artifact has no identity.json")
    identity = json.loads((out / "identity.json").read_text())
    if identity.get("schema") != PRODUCER_SCHEMA:
        raise InputError("identity.json has an unexpected schema")
    producer = identity["producer"]
    if str(producer["run_id"]) != str(run_id) or producer["head_commit"] != head_sha:
        raise InputError(f"identity.json names run {producer['run_id']} at {producer['head_commit']}, "
                         f"GitHub reports run {run_id} at {head_sha}")
    if sha256_file(out / "SHA256SUMS") != identity["sha256sums"]:
        raise InputError("SHA256SUMS differs from the producer's recorded digest")
    listed = read_sums(out / "SHA256SUMS")
    if listed != identity["files"]:
        raise InputError("SHA256SUMS differs from the producer's recorded file digests")
    for name, digest in listed.items():
        if not (out / name).is_file() or sha256_file(out / name) != digest:
            raise InputError(f"{name} differs from SHA256SUMS")
    if unexpected := {path.name for path in out.iterdir()} - set(listed) - {"SHA256SUMS", "identity.json"}:
        raise InputError(f"the producer artifact holds unlisted files {sorted(unexpected)}")
    manifest = load_manifest(Path(root) / MANIFEST_PATH)
    if set(listed) != set(input_names(manifest)):
        raise InputError("the producer's images differ from the research manifest's inputs")
    current = source_identities(root)
    if differing := sorted(path for path, digest in current.items() if identity["sources"].get(path) != digest):
        raise InputError(f"producer and research revisions differ in experiment sources {differing}")
    research_commit = research_commit or os.environ.get("GITHUB_SHA")
    same = research_commit in (head_sha, producer["merge_commit"])
    admission = {"schema": ADMISSION_SCHEMA, "artifact_digest": artifact_digest, "run_id": str(run_id),
                 "head_commit": head_sha, "research_commit": research_commit,
                 "compatibility": "same-revision" if same else "identical-experiment-sources",
                 "identity_sha256": sha256_file(out / "identity.json"), "sha256sums": identity["sha256sums"]}
    write_json(out / "admission.json", admission)
    return admission


def dumpbin_imports(text):
    return sorted({match.group(1).upper() for match in re.finditer(r"^\s+(\S+\.dll)\s*$", text, re.M | re.I)})


def job_built_record(exe, source, arguments, cl_banner, link_banner, imports_text, environ=os.environ,
                     root=REPOSITORY):
    def first(text):
        return next((line.strip() for line in text.splitlines() if line.strip()), "")

    return {"schema": JOB_BUILT_SCHEMA, "name": Path(exe).name, "sha256": sha256_file(exe),
            "source": {"path": source, "sha256": sha256_file(Path(root) / source)},
            "toolchain": {"cl": first(cl_banner), "link": first(link_banner),
                          "vc_tools": environ.get("VCToolsVersion"), "windows_sdk": environ.get("WindowsSDKVersion"),
                          "visual_studio": environ.get("VisualStudioVersion")},
            "arguments": arguments, "imports": dumpbin_imports(imports_text),
            "run": {"run_id": environ.get("GITHUB_RUN_ID"), "run_attempt": environ.get("GITHUB_RUN_ATTEMPT")}}


def validate_job_built(record, inputs, manifest, environ=os.environ, root=REPOSITORY):
    """The identity of the job-built fixture; raises InputError when it cannot be established."""
    row = next(row for row in manifest["fixtures"] if row.get("producer") == "msvc-in-job")
    if record is None:
        raise InputError("job-built.json is missing")
    if record.get("schema") != JOB_BUILT_SCHEMA or record.get("name") != row["name"]:
        raise InputError("job-built.json does not describe the manifest's job-built fixture")
    source = record.get("source", {})
    if source.get("path") != row["source"] or source.get("sha256") != sha256_file(Path(root) / row["source"]):
        raise InputError("job-built.json names a different source")
    path = Path(inputs) / row["name"]
    if not path.is_file() or sha256_file(path) != record.get("sha256"):
        raise InputError(f"{row['name']} differs from job-built.json")
    toolchain = record.get("toolchain", {})
    if not all(toolchain.get(key) for key in ("cl", "link", "vc_tools", "windows_sdk")) or not record.get("arguments"):
        raise InputError("job-built.json lacks a compiler, linker, SDK or argument identity")
    imports = set(record.get("imports", ()))
    crt = "UCRTBASE.DLL" in imports or any(name.startswith("API-MS-WIN-CRT-") for name in imports)
    if "VCRUNTIME140.DLL" not in imports or not crt:
        raise InputError(f"{row['name']} does not import the dynamic MSVC/UCRT runtime: {sorted(imports)}")
    run = {"run_id": environ.get("GITHUB_RUN_ID"), "run_attempt": environ.get("GITHUB_RUN_ATTEMPT")}
    if record.get("run") != run:
        raise InputError(f"job-built.json belongs to run {record.get('run')}, not {run}")
    return {"sha256": record["sha256"], "identity": "job-built"}


def verify_inputs(directory, manifest, admission):
    """Every producer image, bound to the admitted SHA256SUMS."""
    sums = Path(directory) / "SHA256SUMS"
    if sha256_file(sums) != admission["sha256sums"]:
        raise InputError("SHA256SUMS is not the admitted producer manifest")
    listed = read_sums(sums)
    identities = {}
    for name in input_names(manifest):
        if name not in listed or sha256_file(Path(directory) / name) != listed[name]:
            raise InputError(f"{name} is not the admitted producer image")
        identities[name] = {"sha256": listed[name], "identity": "producer-sha256sums"}
    return identities


# --- Observations -------------------------------------------------------------------------------

def _decimal(value):
    if not re.fullmatch(r"0|[1-9][0-9]{0,19}", value) or int(value) > U64:
        raise ObservationError(f"{value!r} is not an unsigned decimal")
    return int(value)


def _u32(value):
    number = _decimal(value)
    if number > U32:
        raise ObservationError(f"{value!r} exceeds 32 bits")
    return number


def _bool(value):
    if value not in ("0", "1"):
        raise ObservationError(f"{value!r} is not 0 or 1")
    return value == "1"


def _ids(value):
    return [_u32(part) for part in value.split(",")] if value else []


def _choice(*choices):
    def parse(value):
        if value not in choices:
            raise ObservationError(f"{value!r} is not one of {choices}")
        return value
    return parse


def _token(value):
    if not re.fullmatch(r"[a-z0-9._-]+", value):
        raise ObservationError(f"{value!r} is not an operation name")
    return value


def _failure(value):
    operation, _, error = value.rpartition(":")
    return {"operation": _token(operation), "error": _u32(error)}


OUTCOMES = ("exited", "terminated-by-request", "survived-horizon", "observer-failure")
ACTIONS = ("none", "release-after-initial", "terminate-after-ready")
# Every singleton fact the observer may report, with its value parser. Facts named cleanup.* are
# produced only after the observer stopped the guest.
FACTS = {
    "schema_version": _u32, "fault": _token, "action": _choice(*ACTIONS), "horizon_ms": _u32, "error_mode": _u32,
    "process_created": _bool, "initial_thread_id": _u32, "phase1_wait": _u32, "ready": _bool,
    "workers_opened": _u32, "terminate_requested": _bool, "phase2_wait": _u32, "initial_retired": _bool,
    "initial_retired_ms": _decimal, "initial_exit": _u32, "process_probe": _u32,
    "process_alive_at_initial_retirement": _bool, "threads_at_initial_retirement_ids": _ids,
    "threads_at_initial_retirement_count": _u32, "threads_at_initial_retirement_initial_live": _bool,
    "released": _bool, "phase3_wait": _u32, "threads_at_horizon_ids": _ids, "threads_at_horizon_count": _u32,
    "threads_at_horizon_initial_live": _bool, "process_ended_ms": _decimal, "process_exit": _u32,
    "outcome": _choice(*OUTCOMES), "initial_final_exit": _u32, "cleanup.required": _bool,
    "cleanup.terminate": _bool, "cleanup.wait": _u32, "cleanup.process_exit": _u32,
    "cleanup.initial_final_exit": _u32, "cleanup_confirmed": _bool,
    "observer_status": _choice("0", "2", "3", "64"), "observer_complete": _choice("1"),
}
# The only repeated facts: one per failed observer operation, and one exit code per opened worker.
# Each failure records whether it preceded the outcome (observation) or followed it (cleanup).
REPEATED = {"observer_failure": _failure}
WORKER_EXIT = re.compile(r"(cleanup\.)?worker_exit\.(0|[1-9][0-9]{0,9})")


def parse_observation(text):
    """Strictly parse the observer's facts: every key declared, singletons once, values in range,
    and complete framing (a final observer_complete=1 line)."""
    if not text:
        raise ObservationError("the observation is empty")
    if not text.endswith("\n"):
        raise ObservationError("the observation is truncated (no final line break)")
    lines = text[:-1].split("\n")
    if lines[-1] != "observer_complete=1":
        raise ObservationError("the observation does not end with observer_complete=1")
    facts = {"observer_failure": [], "worker_exits": {}, "cleanup.worker_exits": {}}
    for line in lines:
        key, separator, value = line.partition("=")
        if not separator:
            raise ObservationError(f"malformed line {line!r}")
        if key in REPEATED:
            # A failure reported after the outcome happened while the observer cleaned up.
            facts[key].append({**REPEATED[key](value), "phase": "cleanup" if "outcome" in facts else "observation"})
        elif match := WORKER_EXIT.fullmatch(key):
            target = facts["cleanup.worker_exits" if match.group(1) else "worker_exits"]
            thread = int(match.group(2))
            if thread in target:
                raise ObservationError(f"duplicate fact {key}")
            target[thread] = _u32(value)
        elif key in FACTS:
            if key in facts:
                raise ObservationError(f"duplicate fact {key}")
            facts[key] = FACTS[key](value)
        else:
            raise ObservationError(f"unknown fact {key!r}")
    return facts


def _require(facts, keys, reason):
    if missing := [key for key in keys if key not in facts]:
        raise ObservationError(f"{reason} requires {missing}")


def _forbid(facts, keys, reason):
    if present := [key for key in keys if key in facts]:
        raise ObservationError(f"{reason} forbids {present}")


def _check_status(facts, observer_exit):
    status = int(facts.get("observer_status", "-1"))
    if status != observer_exit:
        raise ObservationError(f"observer_status {status} differs from the observer's exit status {observer_exit}")
    if status == OBSERVER_USAGE:
        raise ObservationError("the observer rejected its arguments")
    _require(facts, ("schema_version", "fault", "action", "horizon_ms", "error_mode", "process_created",
                     "outcome", "cleanup_confirmed"), "every observation")
    if facts["schema_version"] != 2:
        raise ObservationError(f"unsupported observation schema {facts['schema_version']}")
    failures, outcome = facts["observer_failure"], facts["outcome"]
    observing = [item for item in failures if item["phase"] == "observation"]
    if bool(observing) != (outcome == "observer-failure"):
        raise ObservationError("failures before the outcome and outcome=observer-failure must coincide")
    if facts["cleanup_confirmed"] != (status != OBSERVER_UNCONFIRMED):
        raise ObservationError("cleanup_confirmed disagrees with the observer's status")
    if status == OBSERVER_FAILURE and not failures:
        raise ObservationError("observer status 2 without an observer failure")
    if status == OBSERVER_COMPLETE and failures:
        raise ObservationError("a complete observation reports observer failures")


def _check_cleanup(facts):
    cleanup = [key for key in facts if key.startswith("cleanup.") and key not in ("cleanup.required",
                                                                                   "cleanup.worker_exits")]
    if facts["cleanup.worker_exits"]:
        cleanup.append("cleanup.worker_exit")
    if not facts["cleanup.required"]:
        _forbid(facts, cleanup, "a guest that ended before cleanup")
        if not facts["cleanup_confirmed"]:
            raise ObservationError("a guest that ended before cleanup must be confirmed")
        return
    _require(facts, ("cleanup.terminate", "cleanup.wait"), "a guest the observer had to stop")
    if facts["cleanup_confirmed"] != (facts["cleanup.wait"] == 0):
        raise ObservationError("cleanup_confirmed disagrees with cleanup.wait")
    _forbid(facts, ("initial_final_exit",), "a guest stopped by the observer (its codes carry cleanup.)")
    if facts["worker_exits"]:
        raise ObservationError("a guest stopped by the observer reports natural worker exits")


def _check_phases(facts):
    outcome = facts["outcome"]
    if "phase1_wait" in facts and facts["phase1_wait"] in (0, 1, 2, WAIT_TIMEOUT):
        if facts.get("ready") != (facts["phase1_wait"] == 0):
            raise ObservationError("ready disagrees with phase1_wait")
    elif "phase1_wait" in facts and outcome != "observer-failure":
        raise ObservationError(f"phase1_wait {facts['phase1_wait']:#x} without an observer failure")
    if facts.get("terminate_requested") and facts["action"] != "terminate-after-ready":
        raise ObservationError("termination requested without the terminate-after-ready action")
    if facts.get("initial_retired"):
        _require(facts, ("phase2_wait", "initial_retired_ms", "process_probe"), "a retired initial thread")
        if facts["phase2_wait"] != 0:
            raise ObservationError("initial_retired without a signalled phase-2 wait")
        if facts.get("threads_at_horizon_initial_live") or facts.get("threads_at_initial_retirement_initial_live"):
            raise ObservationError("the initial thread is live after it retired")
        if outcome != "observer-failure":
            _require(facts, ("initial_exit", "process_alive_at_initial_retirement"), "a retired initial thread")
            if facts["process_alive_at_initial_retirement"] != (facts["process_probe"] == WAIT_TIMEOUT):
                raise ObservationError("process_alive_at_initial_retirement disagrees with process_probe")
            if not facts["process_alive_at_initial_retirement"] and outcome == "survived-horizon":
                raise ObservationError("the process ended at the initial thread's retirement yet survived the horizon")
    for prefix in ("threads_at_initial_retirement", "threads_at_horizon"):
        if f"{prefix}_ids" in facts and outcome != "observer-failure":
            _require(facts, (f"{prefix}_count", f"{prefix}_initial_live"), prefix)
            ids = facts[f"{prefix}_ids"]
            if len(ids) != facts[f"{prefix}_count"] or \
                    facts[f"{prefix}_initial_live"] != (facts["initial_thread_id"] in ids):
                raise ObservationError(f"{prefix} facts disagree with each other")


def _check_outcome(facts):
    outcome = facts["outcome"]
    # A failed final exit-code read is a cleanup failure: the observation stays well-formed but
    # can never qualify, so its final codes are not required.
    final_read = not any(item["phase"] == "cleanup" for item in facts["observer_failure"])
    if outcome in ("exited", "terminated-by-request"):
        _require(facts, ("phase3_wait", "process_ended_ms", "process_exit"), outcome)
        if final_read:
            _require(facts, ("initial_final_exit",), outcome)
        if facts["phase3_wait"] != 0 or facts["cleanup.required"]:
            raise ObservationError(f"{outcome} without a signalled process before cleanup")
        if (outcome == "terminated-by-request") != bool(facts.get("terminate_requested")):
            raise ObservationError("terminated-by-request must coincide with a requested termination")
        if facts["process_exit"] == STILL_ACTIVE:
            raise ObservationError("an ended process reports STILL_ACTIVE")
        if final_read and facts.get("workers_opened", 0) != len(facts["worker_exits"]):
            raise ObservationError("an ended process lacks the exit code of an opened worker")
    elif outcome == "survived-horizon":
        _require(facts, ("phase3_wait", "threads_at_horizon_count"), outcome)
        if facts["phase3_wait"] != WAIT_TIMEOUT or not facts["cleanup.required"]:
            raise ObservationError("survived-horizon without a phase-3 timeout and observer cleanup")
        _forbid(facts, ("process_exit", "process_ended_ms"), "a process that survived the horizon")


def check_observation(facts, observer_exit):
    """Cross-field consistency of a parsed observation; raises ObservationError on any contradiction."""
    _check_status(facts, observer_exit)
    if not facts["process_created"]:
        if facts["outcome"] != "observer-failure":
            raise ObservationError("no guest process was created, yet an outcome is reported")
        _forbid(facts, ("initial_thread_id", "phase1_wait", "cleanup.required", "process_exit"), "an uncreated process")
        return
    _require(facts, ("initial_thread_id", "cleanup.required"), "a created process")
    _check_cleanup(facts)
    _check_phases(facts)
    _check_outcome(facts)


RECORD_STREAMS = {0: "initial", 1: "dll", 2: "other-thread"}


def decode_records(data):
    """Decode the guest's records; return (rows, problems). Problems make a launch incomplete.

    Each stream has one writer, so its sequence numbers must be exactly 0..n-1; the initial stream
    must come from one thread and the other-thread stream never from that thread."""
    problems = []
    if torn := len(data) % RECORD.size:
        problems.append(f"torn record: {torn} trailing bytes")
    rows, sequences, threads = [], {}, {}
    for offset in range(0, len(data) - torn, RECORD.size):
        word, thread, value = RECORD.unpack_from(data, offset)
        tag, stream, number = word & 0xFF, (word >> 8) & 0xFF, word >> 16
        if tag not in TAGS:
            problems.append(f"unknown tag {tag} at offset {offset}")
        if stream not in RECORD_STREAMS:
            problems.append(f"unknown record stream {stream} at offset {offset}")
        sequences.setdefault(stream, []).append(number)
        threads.setdefault(stream, set()).add(thread)
        rows.append({"tag": TAGS.get(tag, f"unknown-{tag}"), "module": stream, "sequence": number,
                     "thread": thread, "value": value})
    for stream, numbers in sorted(sequences.items()):
        if sorted(numbers) != list(range(len(numbers))):
            problems.append(f"stream {stream} records are not one contiguous sequence: {sorted(numbers)}")
    initial = threads.get(0, set())
    if len(initial) > 1:
        problems.append(f"initial stream written by several threads: {sorted(initial)}")
    if initial & threads.get(2, set()) - {0}:
        problems.append("other-thread stream written by the initial thread")
    return rows, problems


EXIT_FIELDS = {"process_exit", "initial_final_exit", "worker_exits", "onexit", "stdout_hex", "dll",
               "seen_initial_exit", "seen_process_exit", "heartbeats"}


def summarize(facts, rows, stdout):
    """The comparable observation. A field is None only when this outcome does not produce it."""
    workers = [row["value"] for row in rows if row["tag"] == "worker"]
    roles = {facts.get("initial_thread_id"): "initial", **{worker: "worker" for worker in workers}}
    ended = facts["outcome"] in ("exited", "terminated-by-request")

    def first(tag):
        return next((row["value"] for row in rows if row["tag"] == tag), None)

    return {
        "outcome": facts["outcome"],
        "ready": facts.get("ready"),
        "initial_retired": facts.get("initial_retired"),
        "initial_exit": facts.get("initial_exit"),
        "process_alive_at_initial_retirement": facts.get("process_alive_at_initial_retirement"),
        "threads_at_initial_retirement": facts.get("threads_at_initial_retirement_count"),
        "threads_at_horizon": facts.get("threads_at_horizon_count"),
        "initial_live_at_horizon": facts.get("threads_at_horizon_initial_live"),
        "initial_retired_ms": facts.get("initial_retired_ms"),
        "process_ended_ms": facts.get("process_ended_ms"),
        "process_exit": facts.get("process_exit"),
        "initial_final_exit": facts.get("initial_final_exit"),
        "worker_exits": [facts["worker_exits"][worker] for worker in workers] if ended else None,
        "cleanup": {"required": facts.get("cleanup.required"), "process_exit": facts.get("cleanup.process_exit"),
                    "initial_final_exit": facts.get("cleanup.initial_final_exit"),
                    "worker_exits": [facts["cleanup.worker_exits"].get(worker) for worker in workers]},
        "seen_initial_exit": first("seen-initial-exit"),
        "seen_process_exit": first("seen-process-exit"),
        "heartbeats": sum(row["tag"] == "heartbeat" for row in rows),
        "onexit": any(row["tag"] == "onexit" for row in rows) if ended else None,
        "terminal_record": first("initial-terminal"),
        "dll": [DLL_REASONS.get(row["value"] & 0xFF, f"reason-{row['value'] & 0xFF}")
                + ("+reserved" if row["value"] & 0x100 else "") + ":" + roles.get(row["thread"], "other")
                for row in sorted(rows, key=lambda row: (row["module"], row["sequence"])) if row["tag"] == "dll"],
        "records": [f"{row['tag']}:{roles.get(row['thread'], 'other') if row['thread'] else '-'}:{row['value']}"
                    for row in sorted(rows, key=lambda row: (row["module"], row["sequence"]))],
        "stdout_hex": stdout.hex() if ended else None,
    }


def compare(hypothesis, summary):
    """Recompute the comparison of one observed launch with the manifest's hypothesis."""
    mismatches, unobserved = [], []
    for key, expected in sorted(hypothesis.items()):
        if expected is None:
            continue
        observed = summary.get(key)
        if observed is None and key in EXIT_FIELDS and summary["outcome"] == "survived-horizon" \
                and hypothesis.get("outcome") is None:
            unobserved.append(key)
        elif observed != expected:
            mismatches.append({"field": key, "expected": expected, "observed": observed})
    if mismatches:
        result = "contradicts"
    elif all(value is None for value in hypothesis.values()):
        result = "not-predicted"
    else:
        result = "consistent"
    return {"result": result, "mismatches": mismatches, "unobserved": unobserved}


def derive(planned, raw, row):
    """Classify one launch from its retained raw evidence. The driver and the validator both call
    this, so a retained launch's derived fields are reproducible from its raw fields alone."""
    if planned["applicability"] == "inapplicable":
        if raw is not None:
            raise ObservationError(f"{planned['launch_id']}: an inapplicable launch has raw evidence")
        return {"status": "inapplicable", "detail": planned["reason"]}
    if raw is None:
        return {"status": "invalid-observation", "detail": "a required launch has no raw evidence"}
    if raw.get("unavailable"):
        return {"status": "unavailable-required", "detail": raw["unavailable"]}
    if raw.get("launch_failure") or raw.get("observer_exit") is None:
        return {"status": "infrastructure-failure", "detail": raw.get("launch_failure") or "no observer status"}
    if raw["observer_exit"] == OBSERVER_UNPUBLISHED or raw.get("observation") is None:
        return {"status": "infrastructure-failure", "detail": f"no observation (observer exit {raw['observer_exit']})"}
    try:
        facts = parse_observation(raw["observation"])
        check_observation(facts, raw["observer_exit"])
    except ObservationError as error:
        return {"status": "invalid-observation", "detail": str(error)}
    if facts["fault"] != "none" or raw.get("fault"):
        return {"status": "fault-injected", "detail": facts["fault"], "failures": facts["observer_failure"]}
    if facts["action"] != planned["action"] or facts["horizon_ms"] != planned["horizon_ms"]:
        return {"status": "invalid-observation", "detail": "the observer ran another action or horizon"}
    if raw["observer_exit"] == OBSERVER_UNCONFIRMED:
        return {"status": "unconfirmed-cleanup", "detail": "the observer could not confirm that the guest ended"}
    if raw["observer_exit"] == OBSERVER_FAILURE:
        return {"status": "observer-failure", "failures": facts["observer_failure"],
                "detail": ", ".join(f"{item['operation']}:{item['error']}" for item in facts["observer_failure"])}
    natural = facts.get("process_exit")
    if natural == RECORD_FAILURE_STATUS:
        return {"status": "guest-publication-failure", "detail": "the guest could not write a record"}
    if natural in GUEST_SETUP_STATUSES:
        return {"status": "guest-setup-failure", "detail": f"the guest failed its own setup ({natural})"}
    rows, problems = decode_records(bytes.fromhex(raw["records_hex"]))
    seen = {item["tag"] for item in rows}
    if missing := [tag for tag in row["records"] if tag not in seen]:
        problems.append(f"missing required records {missing}")
    if problems:
        return {"status": "incomplete-records", "detail": "; ".join(problems)}
    try:
        summary = summarize(facts, rows, bytes.fromhex(raw["stdout_hex"]))
    except KeyError as error:
        return {"status": "invalid-observation", "detail": f"a reported worker has no exit fact: {error}"}
    return {"status": "observed", "summary": summary, "comparison": compare(row["windows"], summary)}


def fixture_verdict(statuses, comparisons):
    """One fixture's hypothesis verdict in one experiment, from its launches' derived statuses."""
    if set(statuses) == {"inapplicable"}:
        return "inapplicable"
    if comparisons.get("contradicts"):
        return "contradicting"
    if set(statuses) == {"observed"}:
        return "consistent" if set(comparisons) <= {"consistent"} else "not-predicted"
    if statuses.get("observer-failure") or statuses.get("unconfirmed-cleanup"):
        return "observer-failure"
    if statuses.get("infrastructure-failure"):
        return "infrastructure-failure"
    return "incomplete"


def build_report(experiment, launches):
    """The experiment's derived report, recomputable from its launch documents."""
    counts = {status: 0 for status in STATUSES}
    fixtures = {}
    for document in launches:
        derived = document["derived"]
        counts[derived["status"]] += 1
        entry = fixtures.setdefault(document["planned"]["fixture"], {"statuses": {}, "comparisons": {},
                                                                     "process_exits": []})
        entry["statuses"][derived["status"]] = entry["statuses"].get(derived["status"], 0) + 1
        if derived["status"] == "observed":
            result = derived["comparison"]["result"]
            entry["comparisons"][result] = entry["comparisons"].get(result, 0) + 1
            if derived["summary"]["process_exit"] is not None:
                entry["process_exits"] = sorted(set(entry["process_exits"]) | {derived["summary"]["process_exit"]})
    for entry in fixtures.values():
        entry["verdict"] = fixture_verdict(entry["statuses"], entry["comparisons"])
    required = [document for document in launches if document["planned"]["applicability"] == "required"]
    complete = not experiment["partial"] and bool(required) and \
        all(document["derived"]["status"] == "observed" for document in required)
    return {"schema": REPORT_SCHEMA, "experiment_id": experiment["experiment_id"],
            "environment": experiment["environment"], "authority": experiment["authority"], "arm": experiment["arm"],
            "complete": complete, "launches": len(launches), "required": len(required), "statuses": counts,
            "fixtures": dict(sorted(fixtures.items()))}


EXPERIMENT_FILES = ("experiment.json", "host.json", "plan.json", "report.json", "producer/identity.json",
                    "producer/SHA256SUMS", "producer/admission.json")


def check_experiment(directory, manifest, sources=None):
    """Re-derive one retained experiment from its raw evidence and the manifest at its research
    revision. Returns the problems found; an empty list means that every stored derived field,
    count, digest and inventory entry is reproduced exactly. A partial experiment may be valid but
    never complete. sources, when given, are the research revision's experiment-source digests."""
    directory = Path(directory)
    problems = []
    if missing := [name for name in EXPERIMENT_FILES if not (directory / name).is_file()]:
        return [f"missing {name}" for name in missing]
    stored = directory / "INVENTORY"
    if not stored.is_file():
        return ["missing INVENTORY"]
    if stored.read_text() != inventory(directory):
        problems.append("INVENTORY differs from the experiment's files")

    def load(name):
        return json.loads((directory / name).read_text())

    experiment, plan_doc, report = load("experiment.json"), load("plan.json"), load("report.json")
    identity, admission = load("producer/identity.json"), load("producer/admission.json")
    environment, arm, run = experiment.get("environment"), experiment.get("arm"), experiment.get("run", {})
    if experiment.get("schema") != EXPERIMENT_SCHEMA or environment not in AUTHORITY:
        return problems + ["experiment.json has an unexpected schema or environment"]
    if experiment.get("authority") != AUTHORITY[environment]:
        problems.append(f"{environment} evidence is attributed as {experiment.get('authority')}")
    if experiment.get("experiment_id") != f"{run.get('run_id')}-a{run.get('run_attempt')}-{environment}-{arm}" \
            or directory.name != experiment.get("experiment_id"):
        problems.append("the experiment id does not name its run, attempt, environment and arm")

    # The producer chain: identity, SHA256SUMS and admission must agree with experiment.json.
    producer = experiment.get("producer", {})
    if producer.get("identity_sha256") != sha256_file(directory / "producer/identity.json") or \
            admission.get("identity_sha256") != producer.get("identity_sha256"):
        problems.append("producer identity.json differs from the admitted identity")
    sums = sha256_file(directory / "producer/SHA256SUMS")
    if not sums == identity.get("sha256sums") == admission.get("sha256sums") == producer.get("sha256sums"):
        problems.append("producer SHA256SUMS differs from its identity, admission or experiment")
    try:
        listed = read_sums(directory / "producer/SHA256SUMS")
    except (InputError, ValueError) as error:
        listed = {}
        problems.append(str(error))
    if listed != identity.get("files"):
        problems.append("producer SHA256SUMS lists other files than its identity")
    if any(admission.get(key) != producer.get(key) for key in ("run_id", "head_commit", "artifact_digest",
                                                               "compatibility")):
        problems.append("experiment.json producer fields differ from admission.json")
    if str(identity.get("producer", {}).get("run_id")) != admission.get("run_id") or \
            identity.get("producer", {}).get("head_commit") != admission.get("head_commit"):
        problems.append("the admission names another producer run or head than identity.json")
    research = experiment.get("research", {}).get("sources", {})
    if sources is not None and research != sources:
        problems.append("recorded research sources differ from the research revision")
    # Admission accepted the producer only with byte-identical experiment sources; the research
    # revision's sources (checked against Git by the archive validator) therefore bind the producer's.
    if identity.get("sources") != research:
        problems.append("producer and research revisions differ in experiment sources")
    for name, path in (("plan_sha256", "plan.json"), ("host_sha256", "host.json")):
        if experiment.get(name) != sha256_file(directory / path):
            problems.append(f"experiment.json {name} differs from {path}")

    # The inventory: the stored plan must be the manifest's plan, launched exactly once each.
    try:
        expected = plan_document(manifest, environment, arm)
    except (PlanError, KeyError) as error:
        return problems + [f"no plan for {environment}/{arm}: {error}"]
    partial = bool(plan_doc.get("partial"))
    if partial != bool(experiment.get("partial")):
        problems.append("plan.json and experiment.json disagree on partiality")
    if plan_doc.get("plan_version") != PLAN_VERSION or experiment.get("plan_version") != PLAN_VERSION:
        problems.append("unexpected plan version")
    rows = plan_doc.get("launches", [])
    if not rows:
        problems.append("the plan is empty")
    if partial:
        if not all(row in expected["launches"] for row in rows):
            problems.append("a partial plan holds launches that the manifest does not plan")
    elif {key: value for key, value in plan_doc.items()} != expected:
        problems.append("plan.json differs from the manifest's plan")
    ids = [row.get("launch_id") for row in rows]
    if len(set(ids)) != len(ids):
        problems.append("the plan repeats a launch id")

    files = sorted(path.relative_to(directory).as_posix() for path in (directory / "launches").glob("*"))
    planned_files = sorted(launch_file(row) for row in rows)
    if files != planned_files:
        problems.append(f"launch files {sorted(set(files) ^ set(planned_files))} differ from the plan")
    job_built = load("job-built.json") if (directory / "job-built.json").is_file() else None
    launches = []
    for row in rows:
        path = directory / launch_file(row)
        if not path.is_file():
            continue
        document = json.loads(path.read_text())
        launches.append(document)
        label = row["launch_id"]
        if document.get("schema") != LAUNCH_SCHEMA or document.get("planned") != row:
            problems.append(f"{label}: the launch record differs from its planned row")
            continue
        if row["applicability"] == "inapplicable":
            expected_image = None
        elif row["producer"] == "msvc-in-job":
            expected_image = {"sha256": job_built["sha256"], "identity": "job-built"} if job_built and \
                job_built.get("name") == row["name"] else None
        else:
            expected_image = {"sha256": listed.get(row["name"]), "identity": "producer-sha256sums"}
        if document.get("image") != expected_image:
            problems.append(f"{label}: image identity differs from the producer or job-built record")
        raw = document.get("raw")
        if row["producer"] == "msvc-in-job" and row["applicability"] == "required" and expected_image is None \
                and not (raw or {}).get("unavailable"):
            problems.append(f"{label}: a job-built launch without a valid job-built record")
        try:
            derived = derive(row, raw, fixture(manifest, row["fixture"]))
        except (ObservationError, KeyError, TypeError, ValueError, StopIteration) as error:
            problems.append(f"{label}: raw evidence cannot be re-derived: {error}")
            continue
        if document.get("derived") != derived:
            problems.append(f"{label}: stored derived result differs from the raw evidence")
    if len(launches) == len(rows) and report != build_report(experiment, launches):
        problems.append("report.json differs from the launches")
    return problems


def inventory(directory):
    directory = Path(directory)
    names = sorted(path.relative_to(directory).as_posix() for path in directory.rglob("*")
                   if path.is_file() and path.name != "INVENTORY")
    return "".join(f"{sha256_file(directory / name)}  {name}\n" for name in names)


# --- Execution ----------------------------------------------------------------------------------

def guest_path(path, wine):
    return "Z:" + str(path).replace("/", "\\") if wine else str(path)


def launch(planned, inputs, work, wine, observer_name, fault=None):
    """Run the observer once and return the launch's raw evidence."""
    import lifecycle

    work.mkdir(parents=True)
    prefix = f"Local\\forge-lifecycle-{os.getpid()}-{time.monotonic_ns()}"
    arguments = [guest_path(path, wine) for path in (inputs / planned["name"], work / "records.bin", work / "stdout.bin")]
    arguments += [prefix, planned["action"], str(planned["horizon_ms"]), guest_path(work / "observation.txt", wine)]
    if fault:
        arguments.append(f"fault={fault}")
    observer = guest_path(inputs / observer_name, wine)
    argv = [wine, observer, *arguments] if wine else [observer, *arguments]
    failure, record, status = None, None, None
    try:
        with open(os.devnull, "rb") as stdin:
            result = lifecycle.run(argv, planned["horizon_ms"] / 1000 + OBSERVER_MARGIN_SECONDS, stdin=stdin,
                                   capture_output=True, cwd=work)
        record, status = result.lifecycle, result.returncode & 0xFFFFFFFF
    except (lifecycle.LifecycleTimeout, lifecycle.ObserverFailure) as error:
        lifecycle.retain(error.lifecycle, planned["launch_id"].replace("/", "-"))
        record, failure = error.lifecycle, f"{type(error).__name__}: {error}"

    def read(name):
        path = work / name
        return path.read_bytes() if path.is_file() else None

    observation = read("observation.txt")
    return {"observer_exit": status, "launch_failure": failure,
            "observation": observation.decode("ascii", "replace") if observation is not None else None,
            "records_hex": (read("records.bin") or b"").hex(), "stdout_hex": (read("stdout.bin") or b"").hex(),
            "fault": fault, "lifecycle": record}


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


def _job_built(manifest, inputs, rows, environ):
    """(record, None) for a valid job-built fixture, (None, reason) when it is required but invalid."""
    if not any(row["producer"] == "msvc-in-job" and row["applicability"] == "required" for row in rows):
        return None, None
    path = inputs / "job-built.json"
    record = json.loads(path.read_text()) if path.is_file() else None
    try:
        validate_job_built(record, inputs, manifest, environ)
    except InputError as error:
        return None, str(error)
    return record, None


def observe(inputs, out, environment, arm, only=(), host_record=None, environ=os.environ):
    """Run one arm into OUT/<experiment-id>/ and return 0 when it is complete, 1 otherwise."""
    manifest = load_manifest()
    inputs, out = Path(inputs), Path(out)
    admission_path = inputs / "admission.json"
    admission = json.loads(admission_path.read_text()) if admission_path.is_file() else None
    if not admission or admission.get("schema") != ADMISSION_SCHEMA:
        raise InputError("the inputs were not admitted (admission.json is missing)")
    digests = verify_inputs(inputs, manifest, admission)
    wine = environ.get("FORGE_WINE") if environment == "wine" else None
    if environment == "wine" and not wine:
        raise InputError("FORGE_WINE names no Wine loader")
    rows = plan(manifest, environment, arm)
    if only:
        rows = [row for row in rows if row["fixture"] in only]
    job_built, unavailable = _job_built(manifest, inputs, rows, environ)
    if job_built:
        digests[job_built["name"]] = {"sha256": job_built["sha256"], "identity": "job-built"}

    run = {"run_id": str(environ.get("GITHUB_RUN_ID", "local")),
           "run_attempt": str(environ.get("GITHUB_RUN_ATTEMPT", "0"))}
    experiment_id = f"{run['run_id']}-a{run['run_attempt']}-{environment}-{arm}"
    directory = out / experiment_id
    (directory / "producer").mkdir(parents=True)
    for name in ("identity.json", "SHA256SUMS", "admission.json"):
        shutil.copyfile(inputs / name, directory / "producer" / name)
    if job_built:
        write_json(directory / "job-built.json", job_built)
    host = {"driver": host_identity(wine)}
    if host_record:
        host["runner"] = json.loads(Path(host_record).read_text())
    write_json(directory / "host.json", host)
    document = plan_document(manifest, environment, arm)
    document["launches"], document["partial"] = rows, bool(only)
    write_json(directory / "plan.json", document)

    launches = []
    work = out / ".work" / experiment_id
    load = busy_load(manifest["arms"][arm]["load_processes"])
    try:
        for planned in rows:
            if planned["applicability"] == "inapplicable":
                raw = None
            elif planned["producer"] == "msvc-in-job" and unavailable:
                raw = {"unavailable": unavailable}
            else:
                raw = launch(planned, inputs, work / planned["launch_id"].replace("/", "-"), wine,
                             manifest["observer"]["name"])
            derived = derive(planned, raw, fixture(manifest, planned["fixture"]))
            image = digests.get(planned["name"]) if planned["applicability"] == "required" else None
            launch_document = {"schema": LAUNCH_SCHEMA, "planned": planned, "image": image, "raw": raw,
                               "derived": derived}
            write_json(directory / launch_file(planned), launch_document)
            launches.append(launch_document)
            print(f"{planned['launch_id']}: {derived['status']} {derived.get('comparison', {}).get('result', '')}",
                  flush=True)
    finally:
        for process in load:
            process.kill()
            process.wait(10)

    experiment = {
        "schema": EXPERIMENT_SCHEMA, "experiment_id": experiment_id, "environment": environment,
        "authority": AUTHORITY[environment], "arm": arm, "partial": bool(only), "run": run,
        "research": {"commit": environ.get("GITHUB_SHA"), "workflow_ref": environ.get("GITHUB_WORKFLOW_REF"),
                     "sources": source_identities()},
        "producer": {key: admission[key] for key in ("identity_sha256", "run_id", "head_commit", "sha256sums",
                                                     "artifact_digest", "compatibility")},
        "plan_version": PLAN_VERSION, "plan_sha256": sha256_file(directory / "plan.json"),
        "host_sha256": sha256_file(directory / "host.json"),
    }
    write_json(directory / "experiment.json", experiment)
    report = build_report(experiment, launches)
    write_json(directory / "report.json", report)
    (directory / "INVENTORY").write_text(inventory(directory))
    shutil.rmtree(out / ".work", ignore_errors=True)
    print(f"{experiment_id}: complete={report['complete']} statuses="
          + json.dumps({key: value for key, value in report["statuses"].items() if value}))
    return 0 if report["complete"] else 1


def outlived_observer(raw, operation):
    """Whether a faulted cleanup left a guest that only lifecycle.run could end. The guest still
    holds the observer's inherited output, so the launch is an infrastructure failure. That is
    acceptable only if the observer itself reported the fault and unconfirmed cleanup, and
    lifecycle.run confirms that it terminated the process tree."""
    try:
        facts = parse_observation(raw.get("observation") or "")
        check_observation(facts, OBSERVER_UNCONFIRMED)
    except ObservationError:
        return False
    named = [item["operation"] for item in facts["observer_failure"]]
    return operation in named and not facts["cleanup_confirmed"] and \
        bool((raw.get("lifecycle") or {}).get("process_terminated"))


def fault_matrix(inputs, out, environment, environ=os.environ):
    """Fail each observer operation once; every result must be a well-formed fault-injected
    observation naming that operation (publish: no observation and exit 4). Never evidence."""
    manifest = load_manifest()
    wine = environ.get("FORGE_WINE") if environment == "wine" else None
    results, problems = [], []
    for operation, fixture_id in FAULT_OPERATIONS.items():
        row = fixture(manifest, fixture_id)
        planned = {"launch_id": f"fault/{operation}", "fixture": fixture_id, "name": row["name"],
                   "horizon_ms": min(row["horizon_ms"], 5000), "action": row["action"], "applicability": "required"}
        raw = launch(planned, Path(inputs), Path(out) / operation, wine, manifest["observer"]["name"], fault=operation)
        derived = derive(planned, raw, row)
        named = [item["operation"] for item in derived.get("failures", [])]
        if operation == "publish":
            ok = raw["observer_exit"] == OBSERVER_UNPUBLISHED and derived["status"] == "infrastructure-failure"
        elif derived["status"] == "infrastructure-failure":
            ok = outlived_observer(raw, operation)
        else:
            ok = derived["status"] == "fault-injected" and operation in named
        results.append({"operation": operation, "fixture": fixture_id, "observer_exit": raw["observer_exit"],
                        "status": derived["status"], "failures": named, "ok": ok})
        if not ok:
            problems.append(operation)
    write_json(Path(out) / "fault-matrix.json", {"environment": environment, "results": results, "problems": problems})
    print(json.dumps({"operations": len(results), "problems": problems}))
    return 1 if problems else 0


# --- Command line -------------------------------------------------------------------------------

def parser():
    root = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("list-inputs")
    command = commands.add_parser("producer-identity")
    command.add_argument("inputs", type=Path)
    command.add_argument("--cmake-cache", type=Path, required=True)
    command = commands.add_parser("admit")
    command.add_argument("archive", type=Path)
    command.add_argument("out", type=Path)
    for name in ("--artifact-digest", "--run-id", "--head-sha"):
        command.add_argument(name, required=True)
    command = commands.add_parser("job-built")
    command.add_argument("exe", type=Path)
    command.add_argument("--source", required=True)
    command.add_argument("--arguments", required=True)
    for name in ("--cl-banner", "--link-banner", "--imports", "--output"):
        command.add_argument(name, type=Path, required=True)
    command = commands.add_parser("plan")
    command.add_argument("--environment", choices=tuple(AUTHORITY), required=True)
    command.add_argument("--arm", required=True)
    commands.add_parser("budget")
    command = commands.add_parser("observe")
    command.add_argument("inputs", type=Path)
    command.add_argument("out", type=Path)
    command.add_argument("--environment", choices=tuple(AUTHORITY), required=True)
    command.add_argument("--arm", required=True)
    command.add_argument("--only", nargs="*", default=(), help="diagnostic subset; the experiment is marked partial")
    command.add_argument("--host-record", type=Path)
    command = commands.add_parser("fault-matrix")
    command.add_argument("inputs", type=Path)
    command.add_argument("out", type=Path)
    command.add_argument("--environment", choices=tuple(AUTHORITY), required=True)
    return root


def main(argv=None):
    args = parser().parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if args.command == "list-inputs":
            # The producer packages exactly these names (.github/workflows/ci.yml).
            print("\n".join(input_names(load_manifest())))
        elif args.command == "producer-identity":
            write_json(args.inputs / "identity.json", producer_identity(args.inputs, args.cmake_cache))
        elif args.command == "admit":
            admission = admit(args.archive, args.artifact_digest, args.run_id, args.head_sha, args.out)
            print(f"sha256sums={admission['sha256sums']} compatibility={admission['compatibility']}")
        elif args.command == "job-built":
            write_json(args.output, job_built_record(args.exe, args.source, args.arguments, args.cl_banner.read_text(),
                                                     args.link_banner.read_text(), args.imports.read_text()))
        elif args.command == "plan":
            print(json.dumps(plan_document(load_manifest(), args.environment, args.arm), indent=2))
        elif args.command == "budget":
            report = budget_report(load_manifest(), (REPOSITORY / WORKFLOW_PATH).read_text())
            print(json.dumps(report, indent=2))
            return 0 if report["fits"] and report["timeouts_cover_bounds"] and report["timeouts_fit"] else 1
        elif args.command == "observe":
            return observe(args.inputs.resolve(), args.out.resolve(), args.environment, args.arm, set(args.only),
                           args.host_record)
        elif args.command == "fault-matrix":
            return fault_matrix(args.inputs.resolve(), args.out.resolve(), args.environment)
    except (InputError, PlanError) as error:
        print(f"entry-lifecycle inputs rejected: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
