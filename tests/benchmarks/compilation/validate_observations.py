"""Reconstruct BUILD measurements from compiler streams and observer records.

This verifier does not call the producer's qualifier. Compiler fields are read
from the retained stream; only stage sample attribution is added here. Relations
between the compiler, process lifetime, resource guards and cleanup are checked
before a normalized profile may feed the summary. Monotonic durations are not
reconstructed by subtracting wall-clock timestamps.
"""

import copy
import json
import math
from pathlib import Path
import re

from validate_lifetimes import BUILD1A, LIFETIME_SCHEMA, profile_contract, validate_lifetimes


PROFILE_SCHEMA = "forge.compilation-profile.v1"
DIAGNOSTIC_SCHEMA = "forge.compilation-diagnostic.v1"
COUNTERS = frozenset((
    "catalogue_functions", "executable_section_bytes", "recovered_functions",
    "recovered_instructions", "recovered_basic_blocks", "recovered_code_bytes",
    "call_graph_edges", "callback_target_edges", "llvm_instructions",
    "serialized_ir_bytes", "optimized_bitcode_bytes", "native_object_bytes",
    "native_object_text_bytes", "final_executable_bytes", "final_executable_text_bytes"))
STAGE_FIELDS = frozenset((
    "stage", "complete", "failed", "start_unix_ns", "end_unix_ns", "wall_seconds",
    "parent_cpu_seconds", "parent_rss_start_bytes", "parent_rss_end_bytes",
    "parent_lifetime_peak_rss_start_bytes", "parent_lifetime_peak_rss_end_bytes"))
ATTRIBUTION_FIELDS = frozenset(("process_group_sample_count", "sampled_process_group_peak_rss_bytes"))
FRONTEND = ("compilation", "input_parsing", "function_discovery", "recovery",
            "group_analysis", "ir_construction", "ir_verification", "ir_serialization")
LIMITATIONS = (
    "Compiler counters, steady-clock durations and parent resource readings remain direct "
    "producer observations; retained evidence cannot independently count unretained IR/artifact bytes "
    "or reconstruct steady-clock boundaries.",
    "Process scans retain per-scan sums and per-process maxima, not every process row in every scan; "
    "the sums cannot be independently rebuilt from maxima. Non-atomic scans can miss short-lived "
    "processes and count shared pages repeatedly. Root wait4 CPU is not complete process-tree CPU.",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(value):
    return (type(value) is int and value >= 0
            or type(value) is float and math.isfinite(value) and value >= 0)


def integer(value, *, positive=False):
    return type(value) is int and value >= (1 if positive else 0)


def parse_diagnostic_contract(text):
    """Read the authoritative wire-code mapping from a pinned diagnostics.def."""
    if isinstance(text, bytes):
        text = text.decode()
    pattern = r'FORGE_FAILURE\(\w+,\s*"([^"]+)",\s*"([^"]+)",\s*"([^"]+)",'
    rows = re.findall(pattern, text)
    require(rows and len({row[0] for row in rows}) == len(rows), "invalid diagnostic source contract")
    return {code: {"stage": stage, "category": category} for code, stage, category in rows}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate raw compiler JSON field: " + key)
        result[key] = value
    return result


def compiler_records(text, contract=None):
    selected = profile_contract(contract)
    records = []
    for line in text.splitlines():
        try:
            value = json.loads(line, object_pairs_hook=unique_object)
        except json.JSONDecodeError:
            require("forge.compilation-" not in line, "malformed raw compiler observation")
            continue
        if isinstance(value, dict) and str(value.get("schema", "")).startswith("forge.compilation-"):
            require(value["schema"] != LIFETIME_SCHEMA or selected == BUILD1A,
                    "historical producer emitted unexpected lifetime record")
            require(value["schema"] in {PROFILE_SCHEMA, DIAGNOSTIC_SCHEMA, LIFETIME_SCHEMA},
                    "unknown raw compiler observation schema")
            records.append(value)
    profiles = [record for record in records if record["schema"] == PROFILE_SCHEMA]
    require(len(profiles) <= 1, "multiple raw compiler profiles")
    require(sum(record["schema"] == LIFETIME_SCHEMA for record in records) <= 1, "duplicate lifetime record")
    if profiles:
        require(records[-1] is profiles[0], "compiler observation follows completed profile")
    return records


def read_streams(directory, row, contract=None):
    root = Path(directory).resolve()
    run = (root / "runs" / row["id"]).resolve()
    require(run.is_relative_to(root), "run path escapes evidence directory")
    receipt = row["receipt"]
    require(receipt.get("stdout") == "stdout.txt" and receipt.get("stderr") == "stderr.txt",
            "unexpected compiler stream identity")
    stdout = compiler_records((run / "stdout.txt").read_text(errors="replace"), contract)
    require(not stdout, "compiler observations appeared on the wrong stream")
    stderr = compiler_records((run / "stderr.txt").read_text(errors="replace"), contract)
    profiles = [item for item in stderr if item["schema"] == PROFILE_SCHEMA]
    diagnostics = [item for item in stderr if item["schema"] == DIAGNOSTIC_SCHEMA]
    lifetimes = [item for item in stderr if item["schema"] == LIFETIME_SCHEMA]
    require(len(profiles) <= 1, "multiple raw compiler profiles")
    require(len(diagnostics) <= 1, "multiple compiler diagnostics from one driver invocation")
    if profiles:
        require(stderr[-1] is profiles[0], "compiler diagnostic follows completed profile")
    return profiles[0] if profiles else None, diagnostics, lifetimes


def validate_samples(receipt, configuration):
    require(integer(receipt.get("pid"), positive=True), "invalid measured PID")
    require(type(receipt.get("returncode")) is int, "missing or invalid process exit status")
    begin, end = receipt.get("started_unix_ns"), receipt.get("completion_detected_unix_ns")
    require(integer(begin, positive=True) and integer(end, positive=True) and begin <= end,
            "invalid measured process interval")
    for key in ("wall_seconds", "sampler_wall_seconds", "cleanup_wall_seconds"):
        require(number(receipt.get(key)), "invalid observer duration: " + key)
    require(receipt["wall_seconds"] > 0, "measured process duration must be positive")
    require(receipt["sampler_wall_seconds"] <= receipt["wall_seconds"] + 1e-7,
            "sampler duration includes time outside compilation")
    require(receipt.get("sample_interval_seconds") == configuration.get("interval"),
            "sampling interval contradicts recorded configuration")
    samples = receipt.get("samples")
    require(isinstance(samples, list), "missing resource samples")
    previous = begin
    epochs = set()
    for sample in samples:
        start, finish = sample.get("scan_start_unix_ns"), sample.get("scan_end_unix_ns")
        require(integer(start, positive=True) and integer(finish, positive=True)
                and previous <= start <= finish <= end and sample.get("unix_ns") == finish,
                "resource scan lies outside process interval or ordering")
        previous = finish
        epochs.add(finish)
        for key in ("rss_bytes", "processes", "disk_bytes", "allocated_disk_bytes"):
            require(integer(sample.get(key)), "invalid resource scan field: " + key)
        require(sample["processes"] != 0 or sample["rss_bytes"] == 0,
                "empty process scan reports resident bytes")
    peak = max((sample["rss_bytes"] for sample in samples), default=0)
    require(receipt.get("sampled_process_group_peak_rss_bytes") == peak,
            "process-group peak differs from raw scan observations")
    final = receipt.get("final_work_directory", {})
    for field, sample_field, final_field in (
            ("sampled_work_directory_peak_logical_bytes", "disk_bytes", "logical_bytes"),
            ("sampled_work_directory_peak_allocated_bytes", "allocated_disk_bytes", "allocated_bytes")):
        require(integer(final.get(final_field)), "invalid final working-directory observation")
        expected = max([sample[sample_field] for sample in samples] + [final[final_field]])
        require(receipt.get(field) == expected, "disk peak differs from retained observations: " + field)
    processes = receipt.get("processes")
    require(isinstance(processes, list), "missing observed process records")
    identities = set()
    for process in processes:
        validate_process(process, receipt["pid"])
        identity = (process["pid"], process["identity"])
        require(identity not in identities, "duplicate observed process identity")
        identities.add(identity)
        require(process.get("first_unix_ns") in epochs and process.get("last_unix_ns") in epochs
                and process["first_unix_ns"] <= process["last_unix_ns"],
                "process observations are not compilation resource scans")
        require(integer(process.get("sampled_peak_rss_bytes"))
                and process["rss_bytes"] <= process["sampled_peak_rss_bytes"] <= peak,
                "per-process peak contradicts process-group observations")
    wait = receipt.get("wait4", {})
    for field in ("user_seconds", "system_seconds", "maxrss_raw"):
        require(number(wait.get(field)), "invalid parent wait4 observation: " + field)
    require(wait.get("maxrss_raw_unit") in {"bytes", "KiB"}, "unknown parent wait4 RSS unit")
    require(isinstance(receipt.get("sampling_errors"), list)
            and all(isinstance(error, str) and error for error in receipt["sampling_errors"]),
            "invalid observer error record")


def validate_process(process, pid):
    require(isinstance(process, dict), "invalid process observation")
    require(integer(process.get("pid"), positive=True) and integer(process.get("ppid"))
            and process.get("pgid") == pid, "process observation belongs to another group")
    for key in ("command", "identity", "state"):
        require(isinstance(process.get(key), str) and process[key], "invalid process identity/state")
    require(integer(process.get("rss_bytes")) and number(process.get("cpu_seconds")),
            "invalid observed process resources")


def pipeline(row):
    mode, optimization = row.get("mode"), row.get("optimization")
    require(mode in {"ir", "object", "native"} and optimization in {"O0", "O2"}
            and (mode != "ir" or optimization == "O0"), "invalid compilation mode/optimization")
    result = list(FRONTEND)
    if mode != "ir":
        if optimization == "O2":
            result.append("optimization")
        result.append("code_generation")
        if mode == "native":
            result.append("native_linking")
        result.append("native_publication")
    return result


def validate_profile(profile, receipt, row, *, allow_unsampled=False, allow_unmeasured=False):
    """Check raw profile semantics and all available independent measurements.

    Only the supplemental historical subprocess IR comparison may explicitly
    omit observer PID/timing/resource fields. It still supplies the actual exit
    status and retained output identity; internal stage/count checks stay intact.
    """
    require(set(profile) == {"schema", "pid", "success", "counts", "stages"}
            and profile["schema"] == PROFILE_SCHEMA, "invalid raw compiler profile schema")
    require(integer(profile["pid"], positive=True)
            and (allow_unmeasured and "pid" not in receipt or profile["pid"] == receipt.get("pid")),
            "raw profile belongs to another measured process")
    require(type(profile["success"]) is bool
            and profile["success"] is (receipt["returncode"] == 0),
            "raw profile success contradicts process exit")
    counts, stages = profile["counts"], profile["stages"]
    require(isinstance(counts, dict) and set(counts) == COUNTERS, "raw compiler counter schema differs")
    require(all(value is None or integer(value) and value <= 2**64 - 1 for value in counts.values()),
            "invalid raw compiler count")
    require(isinstance(stages, list) and stages, "missing total compiler interval")
    names = [stage.get("stage") for stage in stages]
    expected = pipeline(row)
    require(names == expected[:len(names)], "compiler stage order or optimization contradicts pipeline")
    require(not profile["success"] or names == expected, "successful compiler omitted pipeline stages")
    total = stages[0]
    require(names[0] == "compilation", "missing unique total compilation interval")
    previous_end = total["start_unix_ns"]
    highwater = []
    for index, stage in enumerate(stages):
        require(set(stage) == STAGE_FIELDS, "raw stage contains harness fields or missing compiler fields")
        require(stage["complete"] is True and type(stage["failed"]) is bool,
                "incomplete or unclassified raw compiler stage")
        require(number(stage["wall_seconds"]), "invalid raw monotonic stage duration")
        start, end = stage["start_unix_ns"], stage["end_unix_ns"]
        require(integer(start, positive=True) and integer(end, positive=True) and start <= end,
                "invalid compiler stage interval")
        if not allow_unmeasured or "started_unix_ns" in receipt or "completion_detected_unix_ns" in receipt:
            require(integer(receipt.get("started_unix_ns"), positive=True)
                    and integer(receipt.get("completion_detected_unix_ns"), positive=True)
                    and receipt["started_unix_ns"] <= start <= end <= receipt["completion_detected_unix_ns"],
                    "stage lies outside measured process lifetime")
        require(total["start_unix_ns"] <= start <= end <= total["end_unix_ns"],
                "stage is not contained in total compilation interval")
        if index:
            require(previous_end <= start, "compiler sibling stages overlap or are reordered")
            previous_end = end
            require(not stage["failed"] or index == len(stages) - 1,
                    "compiler continued to a later stage after stage failure")
        for key in STAGE_FIELDS - {"stage", "complete", "failed", "start_unix_ns", "end_unix_ns", "wall_seconds"}:
            valid = integer(stage[key]) if key.endswith("_bytes") else number(stage[key])
            require(stage[key] is None or valid, "invalid parent resource observation: " + key)
        for edge in ("start", "end"):
            value = stage["parent_lifetime_peak_rss_" + edge + "_bytes"]
            if value is not None:
                require(integer(value), "nonintegral parent high-water observation")
                highwater.append((stage[edge + "_unix_ns"], value))
    require(total["failed"] is not profile["success"], "total stage failure contradicts profile outcome")
    require(not profile["success"] or not any(stage["failed"] for stage in stages),
            "successful compiler contains failed stage")
    require(sum(stage["wall_seconds"] for stage in stages[1:]) <= total["wall_seconds"] + 1e-8,
            "sum of serial stage durations exceeds total compilation duration")
    if not allow_unmeasured or "wall_seconds" in receipt:
        require(number(receipt.get("wall_seconds")) and total["wall_seconds"] <= receipt["wall_seconds"] + 1e-7,
                "compiler duration exceeds measured process duration")
    peaks = [value for _, value in sorted(highwater)]
    require(peaks == sorted(peaks), "parent lifetime high-water observation decreased")
    if total["parent_cpu_seconds"] is not None:
        require(sum(stage["parent_cpu_seconds"] or 0 for stage in stages[1:])
                <= total["parent_cpu_seconds"] + 1e-6, "serial stage CPU exceeds total parent CPU")
    validate_artifact_counts(counts, stages, row)
    if allow_unmeasured and "wait4" not in receipt and "cpu" not in receipt:
        return
    if allow_unsampled:
        # Only the calibration consumer opts into its recorded unsampled
        # contract. RUSAGE_CHILDREN deltas retain CPU, not a root RSS maximum.
        require("wait4" not in receipt and isinstance(receipt.get("cpu"), dict),
                "unsampled calibration requires its distinct CPU accounting record")
        accounting = receipt["cpu"]
        accounting_scope = "unsampled RUSAGE_CHILDREN accounting"
    else:
        require(isinstance(receipt.get("wait4"), dict), "profile requires parent wait4 observations")
        accounting = receipt["wait4"]
        require(number(accounting.get("maxrss_raw")) and accounting.get("maxrss_raw_unit") in {"bytes", "KiB"},
                "invalid parent wait4 maximum or unit")
        wait_peak = accounting["maxrss_raw"] * (1024 if accounting["maxrss_raw_unit"] == "KiB" else 1)
        require(not peaks or max(peaks) <= wait_peak,
                "parent wait4 lifetime peak is below completed profile high-water observation")
        accounting_scope = "completed root wait4 accounting"
    require(number(accounting.get("user_seconds")) and number(accounting.get("system_seconds")),
            "invalid " + accounting_scope)
    if total["parent_cpu_seconds"] is not None:
        require(total["parent_cpu_seconds"] <= accounting["user_seconds"] + accounting["system_seconds"] + 1e-6,
                "profile parent CPU exceeds " + accounting_scope)


def validate_artifact_counts(counts, stages, row):
    completed = {stage["stage"] for stage in stages if not stage["failed"]}
    gates = (("function_discovery", ("catalogue_functions", "executable_section_bytes")),
             ("recovery", ("recovered_functions", "recovered_instructions", "recovered_basic_blocks",
                           "recovered_code_bytes", "call_graph_edges", "callback_target_edges")),
             ("ir_construction", ("llvm_instructions",)),
             ("ir_serialization", ("serialized_ir_bytes",)),
             ("optimization", ("optimized_bitcode_bytes",)),
             ("code_generation", ("native_object_bytes", "native_object_text_bytes")),
             ("native_linking", ("final_executable_bytes", "final_executable_text_bytes")))
    for stage, fields in gates:
        # A failed stage can have obtained an artifact before a later operation
        # in that same stage throws. Its existence is not successful publication.
        started = any(item["stage"] == stage for item in stages)
        if not started:
            require(all(counts[field] is None for field in fields),
                    "artifact/counter observed before its producing stage: " + stage)
        if row["status"] == "passed" and stage in completed:
            require(all(counts[field] is not None for field in fields),
                    "successful compilation omitted stage counters: " + stage)
    for total, text in (("native_object_bytes", "native_object_text_bytes"),
                        ("final_executable_bytes", "final_executable_text_bytes")):
        if counts[text] is not None:
            require(counts[total] is not None and counts[text] <= counts[total],
                    "artifact instruction sections exceed file bytes")
    if row["status"] == "passed":
        field = {"ir": "serialized_ir_bytes", "object": "native_object_bytes", "native": "final_executable_bytes"}[row["mode"]]
        require(integer(counts[field], positive=True) and row.get("output_bytes") == counts[field],
                "published output length contradicts raw compiler artifact count")
        require(isinstance(row.get("output_sha256"), str)
                and re.fullmatch(r"[0-9a-f]{64}", row["output_sha256"]), "invalid published output identity")


def normalize(profile, receipt):
    if profile is None:
        return None
    result = copy.deepcopy(profile)
    # The historical producer returns before stage attribution for resource stops.
    if not receipt.get("stop_reason"):
        for stage in result["stages"]:
            samples = [sample for sample in receipt["samples"]
                       if stage["start_unix_ns"] <= sample["scan_start_unix_ns"]
                       and sample["scan_end_unix_ns"] <= stage["end_unix_ns"]]
            stage["process_group_sample_count"] = len(samples)
            stage["sampled_process_group_peak_rss_bytes"] = max((sample["rss_bytes"] for sample in samples), default=None)
    return result


def validate_diagnostics(diagnostics, contract):
    require(isinstance(contract.get("diagnostics"), dict), "missing applicable diagnostic source contract")
    for diagnostic in diagnostics:
        require(set(diagnostic) == {"schema", "code", "stage", "category", "message"},
                "invalid raw compiler diagnostic schema")
        expected = contract["diagnostics"].get(diagnostic["code"])
        require(expected is not None and diagnostic["stage"] == expected["stage"]
                and diagnostic["category"] == expected["category"],
                "diagnostic classification contradicts historical compiler code")
        require(isinstance(diagnostic["message"], str) and diagnostic["message"],
                "empty raw compiler diagnostic")


def validate_outcome(row, profile, diagnostics, configuration, directory):
    receipt, status = row["receipt"], row["status"]
    stop, code = receipt.get("stop_reason"), receipt["returncode"]
    require(isinstance(row.get("validation_errors"), list), "missing producer validation result")
    if stop:
        require(stop in {"timeout", "sampled-memory-budget"}, "unknown resource stop observation")
        require(status == stop or status == "measurement-error" and row["validation_errors"],
                "outcome classification contradicts resource stop observation")
        if stop == "timeout":
            require(number(configuration.get("timeout")) and configuration["timeout"] > 0
                    and receipt["wall_seconds"] > configuration["timeout"],
                    "timeout lacks elapsed resource-control observation")
        else:
            budget = configuration.get("memory_limit_mib")
            require(number(budget) and budget > 0
                    and receipt["sampled_process_group_peak_rss_bytes"] > budget * 1024 ** 2,
                    "memory-budget termination lacks recorded budget exceedance")
        require(profile is not None or code == -9,
                "profile-free resource stop contradicts the producer's SIGKILL exit")
    else:
        require(status not in {"timeout", "sampled-memory-budget"}, "resource-stop classification lacks stop observation")
        require(profile is not None, "missing completed compiler profile invalidates measurement")
        if code == 0:
            require(status == "passed" and not diagnostics, "successful exit contradicts classified compiler outcome")
        else:
            require(code == 1 and len(diagnostics) == 1,
                    "compiler rejection lacks driver exit and diagnostic evidence")
            require(status == diagnostics[0]["category"], "admission/failure classification contradicts raw diagnostics")
    if code != 0:
        require("output_bytes" not in row and "output_sha256" not in row,
                "unsuccessful process exit contradicts published output observation")
        root = Path(directory).resolve()
        output = (root / "runs" / row["id"] / "work/program").resolve()
        require(output.is_relative_to(root), "published output path escapes retained capture")
        require(not output.exists(), "unsuccessful process retained an unreported published output")
    if status != "passed":
        require(not row.get("amplification"), "unsuccessful outcome has success-only amplification metrics")
    require(not row["validation_errors"], "producer qualification failed: " + str(row["validation_errors"]))


def validate_amplification(row, normalized):
    if row["status"] != "passed":
        return
    counts, receipt = normalized["counts"], row["receipt"]
    n, functions, code = (counts[key] for key in ("recovered_instructions", "recovered_functions", "recovered_code_bytes"))
    require(all(integer(value, positive=True) for value in (n, functions, code)),
            "amplification denominator lacks a positive raw compiler observation")
    peak = max([receipt["sampled_process_group_peak_rss_bytes"]]
               + [stage["parent_lifetime_peak_rss_end_bytes"] for stage in normalized["stages"]
                  if stage["parent_lifetime_peak_rss_end_bytes"] is not None])
    expected = {"observed_end_to_end_rss_estimate_bytes": peak,
                "rss_estimate_bytes_per_recovered_instruction": peak / n,
                "rss_estimate_bytes_per_recovered_function": peak / functions,
                "llvm_instructions_per_guest_instruction": counts["llvm_instructions"] / n,
                "serialized_ir_bytes_per_recovered_code_byte": counts["serialized_ir_bytes"] / code,
                "guest_instructions_per_second": n / receipt["wall_seconds"]}
    for field in ("native_object_bytes", "native_object_text_bytes", "final_executable_bytes"):
        expected[field + "_per_recovered_code_byte"] = counts[field] / code if counts[field] is not None else None
    actual = row.get("amplification")
    require(isinstance(actual, dict) and set(actual) == set(expected), "derived amplification fields are incomplete")
    for key, value in expected.items():
        require(actual[key] is None if value is None else number(actual[key])
                and math.isclose(actual[key], value, rel_tol=1e-10, abs_tol=1e-8),
                "derived amplification contradicts raw observations: " + key)


def validate_cleanup(receipt, required, limitations):
    cleanup = receipt.get("cleanup")
    if cleanup is None:
        require(not required, "applicable observer contract requires structured cleanup evidence")
        limitations.append("Historical observer did not retain cleanup state scans or accepted-signal flags; "
                           "absence of sampling errors is not an independently reconstructed teardown trace.")
        return
    require(isinstance(cleanup, dict), "invalid structured cleanup evidence")
    sent = cleanup.get("group_kill_sent")
    require(type(sent) is bool, "missing accepted group-signal observation")
    require(cleanup.get("drain_timeout_seconds") == (2.0 if sent else None),
            "cleanup deadline contradicts accepted-signal state")
    require(not sent or receipt.get("stop_reason") in {"timeout", "sampled-memory-budget"},
            "accepted resource-control signal lacks a corresponding stop")
    require(number(cleanup.get("wall_seconds")) and cleanup["wall_seconds"] <= receipt["cleanup_wall_seconds"] + 1e-7,
            "cleanup duration contradicts separate cleanup accounting")
    require(isinstance(cleanup.get("errors"), list) and not cleanup["errors"],
            "observer cleanup failed: " + str(cleanup.get("errors")))
    scans = cleanup.get("observations")
    require(isinstance(scans, list) and scans, "missing cleanup process-state observations")
    previous = receipt["completion_detected_unix_ns"]
    final_live = []
    for index, scan in enumerate(scans):
        start, end = scan.get("scan_start_unix_ns"), scan.get("scan_end_unix_ns")
        require(integer(start, positive=True) and integer(end, positive=True) and previous <= start <= end,
                "cleanup state scans overlap compilation measurements or are reordered")
        previous = end
        require("error" not in scan and isinstance(scan.get("members"), list),
                "cleanup process observation failed")
        identities = set()
        for member in scan["members"]:
            validate_process(member, receipt["pid"])
            require(member["pid"] not in identities, "duplicate process in cleanup scan")
            identities.add(member["pid"])
        final_live = [member for member in scan["members"] if not member["state"].startswith(("Z", "X"))]
        require(index == len(scans) - 1 or final_live,
                "cleanup continued after observed process completion")
        require(sent or len(scans) == 1, "unsignaled cleanup unexpectedly entered a drain loop")
    status = cleanup.get("status")
    if status == "no-nonterminal-members":
        require(not final_live, "cleanup completion contradicts observed nonterminal members")
    elif status == "gone-before-cleanup-signal":
        require(not sent and final_live, "cleanup signal-race outcome contradicts state sequence")
        limitations.append("Cleanup signal-race status is a producer observation of ESRCH; "
                           "the historical receipt has no independent syscall trace.")
    else:
        raise ValueError("cleanup did not establish completion: " + str(status))
    limitations.append("Accepted group signaling and no-resend behavior are bound to the pinned observer "
                       "contract and its accepted-signal flag; no independent syscall event log was retained.")


def validate_run(directory, row, manifest, contract):
    """Return errors, explicit reconstruction limits and the raw-derived profile.

    The caller resolves and verifies the historical producer contract. No caller
    may choose the legacy cleanup path based merely on missing receipt fields.
    """
    result = {"errors": [], "limitations": list(LIMITATIONS), "normalized_profile": None,
              "lifetime_observation": None}
    if "receipt" not in row:
        return result
    receipt = row["receipt"]
    configuration = manifest.get("configuration", {})
    failures = (ValueError, KeyError, TypeError, AttributeError, OSError, OverflowError, ZeroDivisionError)
    try:
        require(type(contract.get("cleanup_required")) is bool, "missing applicable observer contract")
        profile, diagnostics, lifetimes = read_streams(directory, row, contract)
    except failures as error:
        result["errors"].append(str(error))
        return result
    operations = [lambda: validate_samples(receipt, configuration),
                  lambda: validate_diagnostics(diagnostics, contract),
                  lambda: validate_outcome(row, profile, diagnostics, configuration, directory),
                  lambda: validate_cleanup(receipt, contract["cleanup_required"], result["limitations"])]
    if profile is not None:
        operations.append(lambda: validate_profile(profile, receipt, row))
    for operation in operations:
        try:
            operation()
        except failures as error:
            result["errors"].append(str(error))
    try:
        lifetime = validate_lifetimes(lifetimes, profile, receipt, contract=contract, execution="driver",
                                      mode=row["mode"], optimization=row["optimization"])
        result["lifetime_observation"] = lifetime
        result["limitations"].extend(lifetime["limitations"])
        if profile_contract(contract) == BUILD1A:
            require(row.get("lifetimes") == lifetime["record"], "derived lifetime record disagrees with raw compiler stream")
    except failures as error:
        result["errors"].append(str(error))
    if isinstance(receipt.get("sampling_errors"), list):
        for error in receipt["sampling_errors"]:
            result["errors"].append("resource sampling: " + str(error))
    try:
        normalized = normalize(profile, receipt)
        require(row.get("diagnostics") == diagnostics, "derived diagnostics disagree with raw compiler stream")
        require(row.get("profile") == normalized, "derived profile disagrees with raw compiler observations or sample attribution")
        validate_amplification(row, normalized)
        result["normalized_profile"] = normalized
    except failures as error:
        result["errors"].append(str(error))
    return result
