"""Validate retained BUILD.0 evidence and summarize observations and explicit scenarios.

No projection is a measured memory requirement, a bound, or compatibility evidence.
Non-atomic process scans estimate summed RSS, not a unique physical working set.
"""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import sys
import tempfile

import contracts
from inventory import inspect_inventory
from validate_calibration import validate_calibrations
from validate_observations import validate_run

sys.path.insert(0, str(contracts.ROOT / "docs/research"))
from evidence_revisions import History, MissingEvidence  # noqa: E402


GIB = 1024 ** 3
SCALES = (100_000, 1_000_000, 5_000_000, 10_000_000, 25_000_000)
RAM_GIB = (8, 16, 32, 64, 96, 128)
SENSITIVITIES = (0.5, 1.0, 2.0)
BACKEND_STAGES = frozenset(("ir_construction", "ir_verification", "ir_serialization",
                            "optimization", "code_generation", "native_linking",
                            "native_publication"))


def numeric(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value >= 0)


def positive_integer(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def sha256_identity(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def distribution(values):
    """Missing observations stay visible; MAD is unscaled median absolute deviation."""
    observed = [value for value in values if value is not None]
    if any(not numeric(value) for value in observed):
        raise ValueError("distribution contains a negative or nonfinite observation")
    result = {"n": len(observed), "missing": len(values) - len(observed),
              "min": None, "median": None, "max": None, "mad": None}
    if observed:
        median = statistics.median(observed)
        result.update(min=min(observed), median=median, max=max(observed),
                      mad=statistics.median(abs(value - median) for value in observed))
    return result


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            value.update(chunk)
    return value.hexdigest()


def local_path(root, relative):
    """Receipt IDs and paths are data; do not follow them outside the evidence tree."""
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("artifact path escapes experiment directory")
    return path


def check_artifact(root, relative, expected, checks, errors):
    path = local_path(root, relative)
    relative = path.relative_to(root.resolve()).as_posix()
    row = {"path": relative, "status": "not-retained", "expected_sha256": expected}
    if not sha256_identity(expected):
        errors.append("invalid artifact SHA-256 identity: " + relative)
    if path.is_file():
        actual = digest(path)
        row.update(status="verified" if actual == expected else "mismatch", actual_sha256=actual)
        if actual != expected:
            errors.append("artifact digest mismatch: " + str(relative))
    checks.append(row)


def stage_values(profile):
    return {item["stage"]: item for item in profile.get("stages", [])}


def observations(row):
    receipt = row["receipt"]
    profile = row.get("profile") or {}
    stages = profile.get("stages", [])
    counts = profile.get("counts", {})
    parent_peaks = [stage.get("parent_lifetime_peak_rss_end_bytes") for stage in stages]
    parent_peak = max((value for value in parent_peaks if value is not None), default=None)
    scan_peak = receipt["sampled_process_group_peak_rss_bytes"]
    # Taking the maximum does not add independent process peaks. The result still
    # inherits the scan's temporal and shared-page accounting limitations.
    estimate = max(scan_peak, parent_peak or 0)
    lookup = stage_values(profile)
    global_boundary = lookup.get("group_analysis", {}).get("parent_rss_end_bytes")
    frontend_peak = lookup.get("group_analysis", {}).get("parent_lifetime_peak_rss_end_bytes")
    backend = [value for stage in stages if stage["stage"] in BACKEND_STAGES
               for value in (stage.get("sampled_process_group_peak_rss_bytes"),
                             stage.get("parent_rss_start_bytes"), stage.get("parent_rss_end_bytes"))
               if value is not None]
    backend_increment = (max(0, max(backend) - global_boundary)
                         if backend and global_boundary is not None else None)
    wait = receipt.get("wait4", {})
    cpu = (wait["user_seconds"] + wait["system_seconds"]
           if "user_seconds" in wait and "system_seconds" in wait else None)
    result = {
        "wall_seconds": receipt["wall_seconds"],
        "parent_lifetime_peak_rss_bytes": parent_peak,
        "sampled_process_group_peak_rss_bytes": scan_peak,
        "observed_end_to_end_rss_estimate_bytes": estimate,
        "frontend_parent_lifetime_peak_rss_bytes": frontend_peak,
        "global_analysis_boundary_parent_rss_bytes": global_boundary,
        "backend_increment_observation_difference_bytes": backend_increment,
        "root_wait4_reported_cpu_seconds": cpu,
        "sampler_wall_seconds": receipt.get("sampler_wall_seconds"),
        "sampled_temporary_peak_logical_bytes": receipt.get("sampled_work_directory_peak_logical_bytes"),
        "sampled_temporary_peak_allocated_bytes": receipt.get("sampled_work_directory_peak_allocated_bytes"),
        "sampler_cost_fraction_of_wall": (receipt["sampler_wall_seconds"] / receipt["wall_seconds"]
                                          if receipt.get("wall_seconds", 0) > 0 else None),
    }
    n, functions, code = (counts.get(key) for key in
                          ("recovered_instructions", "recovered_functions", "recovered_code_bytes"))
    result.update({
        "rss_estimate_bytes_per_recovered_instruction": estimate / n if n else None,
        "rss_estimate_bytes_per_recovered_function": estimate / functions if functions else None,
        "llvm_instructions_per_guest_instruction": counts.get("llvm_instructions", 0) / n
        if n and counts.get("llvm_instructions") is not None else None,
        "guest_instructions_per_second": n / receipt["wall_seconds"]
        if n and receipt["wall_seconds"] > 0 else None,
    })
    for key, output in (("serialized_ir_bytes", "serialized_ir_bytes_per_recovered_code_byte"),
                        ("native_object_bytes", "native_object_bytes_per_recovered_code_byte"),
                        ("final_executable_bytes", "final_executable_bytes_per_recovered_code_byte"),
                        ("native_object_text_bytes", "native_object_text_bytes_per_recovered_code_byte"),
                        ("final_executable_text_bytes", "final_executable_text_bytes_per_recovered_code_byte")):
        value = counts.get(key)
        result[output] = value / code if value is not None and code else None
    return result


def validate_row(root, row, inputs):
    errors, checks = [], []
    if "receipt" not in row:
        if (not str(row.get("status", "")).startswith("not-run-")
                and row.get("status") != "input-build-failure"):
            errors.append("missing receipt for attempted run")
        return errors, checks
    receipt = row["receipt"]
    errors.extend("runner qualification: " + item for item in row.get("validation_errors", []))
    errors.extend("resource sampling: " + item for item in receipt.get("sampling_errors", []))
    for key in ("wall_seconds", "sampler_wall_seconds"):
        if not numeric(receipt.get(key)) or key == "wall_seconds" and receipt[key] == 0:
            errors.append("invalid receipt measurement: " + key)
    samples = receipt.get("samples", [])
    peak = max((sample["rss_bytes"] for sample in samples), default=0)
    if receipt.get("sampled_process_group_peak_rss_bytes") != peak:
        errors.append("process-group peak does not match retained scan samples")
    for field, sample_field, final_field in (
            ("sampled_work_directory_peak_logical_bytes", "disk_bytes", "logical_bytes"),
            ("sampled_work_directory_peak_allocated_bytes", "allocated_disk_bytes", "allocated_bytes")):
        expected = max([sample[sample_field] for sample in samples]
                       + [receipt.get("final_work_directory", {}).get(final_field, 0)])
        if receipt.get(field) != expected:
            errors.append(field + " does not match retained disk samples")
    for sample in samples:
        if not numeric(sample["rss_bytes"]):
            errors.append("invalid RSS scan observation")
        begin, end = sample.get("scan_start_unix_ns"), sample.get("scan_end_unix_ns")
        if begin is not None and end is not None and begin > end:
            errors.append("scan clock moved backwards")
    profile = row.get("profile")
    if profile:
        if profile.get("schema") != "forge.compilation-profile.v1":
            errors.append("unknown or missing compiler profile schema")
        if profile.get("pid") != receipt.get("pid"):
            errors.append("profile belongs to another process")
        if profile.get("success") is not (receipt.get("returncode") == 0):
            errors.append("profile success disagrees with exit status")
        for key, value in profile.get("counts", {}).items():
            if value is not None and (
                    not isinstance(value, int) or isinstance(value, bool) or value < 0):
                errors.append("invalid compiler count: " + key)
        names = [stage.get("stage") for stage in profile.get("stages", [])]
        if len(names) != len(set(names)) or names.count("compilation") != 1:
            errors.append("stage intervals are duplicated or lack the total interval")
        for stage in profile.get("stages", []):
            if (stage.get("complete") is not True or not numeric(stage.get("wall_seconds"))
                    or not positive_integer(stage.get("start_unix_ns"))
                    or not positive_integer(stage.get("end_unix_ns"))
                    or stage["start_unix_ns"] > stage["end_unix_ns"]):
                errors.append("invalid stage duration or completion")
            for key in ("parent_cpu_seconds", "parent_rss_start_bytes", "parent_rss_end_bytes",
                        "parent_lifetime_peak_rss_start_bytes", "parent_lifetime_peak_rss_end_bytes"):
                if stage.get(key) is not None and not numeric(stage[key]):
                    errors.append("invalid stage measurement: " + key)
            matched = [sample for sample in samples
                       if stage["start_unix_ns"] <= sample.get("scan_start_unix_ns", sample["unix_ns"])
                       and sample.get("scan_end_unix_ns", sample["unix_ns"]) <= stage["end_unix_ns"]]
            expected = max((sample["rss_bytes"] for sample in matched), default=None)
            if (stage.get("process_group_sample_count") != len(matched)
                    or stage.get("sampled_process_group_peak_rss_bytes") != expected):
                errors.append("stage RSS estimate does not match retained samples: " + stage["stage"])
    if row.get("status") == "passed":
        if (not profile or profile.get("success") is not True or receipt.get("returncode") != 0
                or receipt.get("stop_reason") or row.get("validation_errors")):
            errors.append("passed row contradicts its completion evidence")
        counts = (profile or {}).get("counts", {})
        mode, optimization = row.get("mode"), row.get("optimization")
        required_stages = {"compilation", "input_parsing", "function_discovery", "recovery",
                           "group_analysis", "ir_construction", "ir_verification", "ir_serialization"}
        if mode in {"object", "native"}:
            required_stages.update(("code_generation", "native_publication"))
            if optimization == "O2":
                required_stages.add("optimization")
        if mode == "native":
            required_stages.add("native_linking")
        if (mode not in {"ir", "object", "native"} or optimization not in {"O0", "O2"}
                or mode == "ir" and optimization != "O0"):
            errors.append("passed run has an invalid mode/optimization configuration")
        actual_stages = (profile or {}).get("stages", [])
        if not required_stages.issubset({stage.get("stage") for stage in actual_stages}):
            errors.append("passed run omitted required pipeline stages")
        if any(stage.get("failed") is not False for stage in actual_stages):
            errors.append("passed run includes a failed or unclassified stage")
        for key in ("recovered_instructions", "recovered_functions", "recovered_basic_blocks",
                    "recovered_code_bytes", "llvm_instructions", "serialized_ir_bytes"):
            if not positive_integer(counts.get(key)):
                errors.append("passed row lacks positive actual count: " + key)
        if mode in {"native", "object"} and not positive_integer(counts.get("native_object_bytes")):
            errors.append("passed native/object run lacks positive object byte count")
        if mode in {"native", "object"} and optimization == "O2" and not positive_integer(counts.get("optimized_bitcode_bytes")):
            errors.append("passed O2 run lacks positive optimized bitcode byte count")
        if profile and not errors:
            calculated = observations(row)
            for key, value in row.get("amplification", {}).items():
                expected = calculated.get(key)
                if (key not in calculated or (value is None) != (expected is None)
                        or value is not None and not math.isclose(value, expected, rel_tol=1e-10, abs_tol=1e-8)):
                    errors.append("derived amplification mismatch: " + key)
        field = {"native": "final_executable_bytes", "object": "native_object_bytes", "ir": "serialized_ir_bytes"}.get(row.get("mode"))
        if (field is None or not positive_integer(counts.get(field))
                or not positive_integer(row.get("output_bytes"))
                or counts.get(field) != row.get("output_bytes")):
            errors.append("published output length disagrees with profile artifact count")
        if not sha256_identity(row.get("output_sha256")):
            errors.append("passed run lacks a valid published output SHA-256 identity")
    name = row.get("workload")
    source = inputs.get(name)
    if source is None:
        errors.append("missing workload input manifest")
    else:
        if not sha256_identity(source["pe"].get("sha256")) or not sha256_identity(row.get("input_sha256")):
            errors.append("invalid input SHA-256 identity")
        if row.get("input_sha256") != source["pe"]["sha256"]:
            errors.append("run and input identities differ")
        check_artifact(root, Path("inputs") / name / "input.exe", source["pe"]["sha256"], checks, errors)
        if source.get("assembly_sha256"):
            check_artifact(root, Path("inputs") / name / "input.s", source["assembly_sha256"], checks, errors)
        counts = (profile or {}).get("counts", {})
        for actual, wanted in (("catalogue_functions", "catalogue_functions"),
                               ("recovered_functions", "expected_reachable_functions"),
                               ("recovered_instructions", "expected_reachable_instructions"),
                               ("call_graph_edges", "expected_call_edges")):
            if source.get(wanted) is not None:
                observed = counts.get(actual)
                if row.get("status") == "passed" and (
                        not isinstance(observed, int) or isinstance(observed, bool) or observed < 0):
                    errors.append("passed run lacks expected actual counter: " + actual)
                elif observed is not None and source[wanted] != observed:
                    errors.append("source expectation differs from actual " + actual)
    if row.get("output_sha256"):
        relative = Path("runs") / row["id"] / "work" / "program"
        check_artifact(root, relative, row["output_sha256"], checks, errors)
        path = local_path(root, relative)
        if path.is_file() and path.stat().st_size != row.get("output_bytes"):
            errors.append("retained output length differs from receipt")
    return errors, checks


def aggregate(rows, source):
    passed = [row for row in rows if row["status"] == "passed"]
    result = {"workload": rows[0]["workload"], "optimization": rows[0]["optimization"],
              "mode": rows[0]["mode"], "input_sha256": rows[0]["input_sha256"],
              "parameters": source.get("parameters"), "statuses": dict(Counter(row["status"] for row in rows)),
              "attempted_runs": len(rows), "passed_runs": len(passed),
              "repetitions": [row["repetition"] for row in rows],
              "failure_details": [{"id": row["id"], "status": row["status"],
                                   "original_status": row.get("original_status", row["status"]),
                                   "validation_errors": row.get("validation_errors", []),
                                   "diagnostic_codes": [item.get("code") for item in row.get("diagnostics", [])]}
                                  for row in rows if row["status"] != "passed"],
              "input_pe_bytes": source["pe"]["file_bytes"],
              "input_executable_section_bytes": source["pe"].get("executable_section_bytes"),
              "metrics": {}, "counts": {}, "stages": {}, "processes": {}}
    if not passed:
        return result
    values = [observations(row) for row in passed]
    for key in sorted({key for value in values for key in value}):
        result["metrics"][key] = distribution([value.get(key) for value in values])
    counts = [row["profile"]["counts"] for row in passed]
    for key in sorted({key for value in counts for key in value}):
        result["counts"][key] = distribution([value.get(key) for value in counts])
    stage_maps = [stage_values(row["profile"]) for row in passed]
    stage_metrics = ("wall_seconds", "parent_cpu_seconds", "parent_rss_start_bytes", "parent_rss_end_bytes",
                     "parent_lifetime_peak_rss_start_bytes", "parent_lifetime_peak_rss_end_bytes",
                     "sampled_process_group_peak_rss_bytes", "process_group_sample_count")
    for name in sorted({name for stages in stage_maps for name in stages}):
        result["stages"][name] = {
            key: distribution([stages.get(name, {}).get(key) for stages in stage_maps])
            for key in stage_metrics}
        result["stages"][name]["sampled_rss_estimate_bytes_per_guest_instruction"] = distribution([
            stages.get(name, {}).get("sampled_process_group_peak_rss_bytes") / count["recovered_instructions"]
            if stages.get(name, {}).get("sampled_process_group_peak_rss_bytes") is not None else None
            for stages, count in zip(stage_maps, counts)])
    timed = [(name, value["wall_seconds"]["median"]) for name, value in result["stages"].items()
             if name != "compilation" and value["wall_seconds"]["median"] is not None]
    result["largest_median_timed_stage"] = max(timed, key=lambda item: item[1])[0] if timed else None
    process_runs = []
    for row in passed:
        names = defaultdict(list)
        for process in row["receipt"].get("processes", []):
            names[Path(process["command"]).name].append(process)
        process_runs.append(names)
    for name in sorted({name for mapping in process_runs for name in mapping}):
        result["processes"][name] = {
            "maximum_individual_sampled_peak_rss_bytes": distribution([
                max((item["sampled_peak_rss_bytes"] for item in mapping[name]), default=None)
                for mapping in process_runs]),
            "observed_processes": distribution([len(mapping[name]) for mapping in process_runs]),
        }
    return result


def fit_observations(points, key):
    grouped = defaultdict(list)
    for point in points:
        if point.get(key) is not None:
            grouped[point["instructions"]].append(point[key])
    pairs = sorted((n, statistics.median(values)) for n, values in grouped.items())
    result = {"observed_sizes": len(pairs), "observations": [[n, y] for n, y in pairs],
              "intercept": None, "slope_per_instruction": None, "method": "unavailable"}
    if not pairs:
        return result
    if len(pairs) < 3:
        result.update(method="per_instruction_ratio_illustration", intercept=0.0,
                      slope_per_instruction=max(y / n for n, y in pairs),
                      limitation="Fewer than three actual sizes: maximum measured average ratio, including fixed costs; no fitted scaling law or bound.")
        return result
    mean_x = statistics.mean(n for n, _ in pairs)
    mean_y = statistics.mean(y for _, y in pairs)
    raw_slope = sum((n - mean_x) * (y - mean_y) for n, y in pairs) / sum((n - mean_x) ** 2 for n, _ in pairs)
    raw_intercept = mean_y - raw_slope * mean_x
    residuals = [y - (raw_intercept + raw_slope * n) for n, y in pairs]
    total_variance = sum((y - mean_y) ** 2 for _, y in pairs)
    slope = max(0.0, raw_slope)
    # Shift the descriptive line to cover observed medians only. Scan errors and
    # unobserved inputs prevent this observed envelope from being an upper bound.
    intercept = max(0.0, max(y - slope * n for n, y in pairs))
    result.update(method="descriptive_linear_observed_median_envelope", intercept=intercept,
                  slope_per_instruction=slope, unconstrained_ols_slope=raw_slope,
                  unconstrained_ols_intercept=raw_intercept,
                  descriptive_r_squared=1 - sum(value * value for value in residuals) / total_variance
                  if total_variance else None,
                  observed_size_ratio=pairs[-1][0] / pairs[0][0],
                  limitation="A nonnegative-slope descriptive envelope over observed medians; neither asymptotic evidence nor an upper bound for other inputs.")
    return result


def project(model, instructions, sensitivity):
    if model["method"] == "unavailable":
        return None
    return model["intercept"] + model["slope_per_instruction"] * instructions * sensitivity


def scenario_models(groups, *, reserve_gib=3, reserve_fraction=0.2, unit_instructions=10_000, workers=1):
    series = defaultdict(list)
    excluded = []
    for group in groups:
        parameters = group.get("parameters")
        family = (parameters or {}).get("family")
        if family in {"independent", "data"} or not family:
            excluded.append({"workload": group["workload"], "optimization": group["optimization"],
                             "reason": "catalogue/data axis does not scale recovered instructions" if family else "external inputs do not define a homogeneous synthetic scaling family"})
            continue
        if not group["passed_runs"]:
            continue
        # Explicit controls remain part of a series identity; only target varies.
        controls = {key: value for key, value in parameters.items() if key != "target"}
        key = (json.dumps(controls, sort_keys=True), group["optimization"], group["mode"])
        point = {"workload": group["workload"],
                 "instructions": group["counts"]["recovered_instructions"]["median"],
                 "repetitions": group["passed_runs"]}
        for metric in ("observed_end_to_end_rss_estimate_bytes", "frontend_parent_lifetime_peak_rss_bytes",
                       "global_analysis_boundary_parent_rss_bytes",
                       "backend_increment_observation_difference_bytes", "wall_seconds"):
            point[metric] = group["metrics"][metric]["median"]
        series[key].append(point)
    budgets = [{"installed_gib": ram, "reserved_bytes": max(reserve_gib * GIB, ram * GIB * reserve_fraction),
                "compilation_budget_bytes": max(0, ram * GIB - max(reserve_gib * GIB, ram * GIB * reserve_fraction))}
               for ram in RAM_GIB]
    models = []
    for (controls, optimization, mode), points in sorted(series.items()):
        fitted = {name: fit_observations(points, key) for name, key in (
            ("monolithic", "observed_end_to_end_rss_estimate_bytes"),
            ("frontend_peak", "frontend_parent_lifetime_peak_rss_bytes"),
            ("global_analysis", "global_analysis_boundary_parent_rss_bytes"),
            ("unit_increment", "backend_increment_observation_difference_bytes"),
            ("wall_seconds", "wall_seconds"))}
        scenarios = []
        for n in SCALES:
            for sensitivity in SENSITIVITIES:
                monolithic = project(fitted["monolithic"], n, sensitivity)
                frontend_bytes = project(fitted["frontend_peak"], n, sensitivity)
                global_bytes = project(fitted["global_analysis"], n, sensitivity)
                unit_size = min(n, unit_instructions)
                unit_monolithic = project(fitted["monolithic"], unit_size, sensitivity)
                unit_increment = project(fitted["unit_increment"], unit_size, sensitivity)
                # Allow a whole small compilation per worker. This deliberately
                # overlaps some fixed/global costs with G(N); it does not infer a
                # backend allocation from RSS observations at different lifetimes.
                hypothetical = (max(frontend_bytes, global_bytes + workers * unit_monolithic)
                                if all(value is not None for value in
                                       (frontend_bytes, global_bytes, unit_monolithic)) else None)
                # Preserve the original subtraction scenario for sensitivity only.
                # Released/reused graph storage can cancel real backend memory in B.
                reuse_alternative = (global_bytes + workers * unit_increment
                                     if global_bytes is not None and unit_increment is not None else None)
                scenarios.append({
                    "guest_instructions": n, "memory_slope_multiplier": sensitivity,
                    "monolithic_rss_estimate_projection_bytes": monolithic,
                    "frontend_peak_projection_bytes": frontend_bytes,
                    "global_analysis_projection_bytes": global_bytes,
                    "unit_monolithic_projection_bytes": unit_monolithic,
                    "unit_increment_projection_bytes": unit_increment,
                    "hypothetical_partitioned_projection_bytes": hypothetical,
                    "cancellation_sensitive_reuse_projection_bytes": reuse_alternative,
                    "hypothetical_unit_count": math.ceil(n / unit_instructions),
                    "monolithic_wall_seconds_projection": project(fitted["wall_seconds"], n, 1),
                    "budgets": [{"installed_gib": budget["installed_gib"],
                                 "monolithic_relation": "below_budget" if monolithic <= budget["compilation_budget_bytes"] else "exceeds_budget",
                                 "hypothetical_partitioned_relation": None if hypothetical is None else (
                                     "below_budget" if hypothetical <= budget["compilation_budget_bytes"] else "exceeds_budget"),
                                 "cancellation_sensitive_reuse_relation": None if reuse_alternative is None else (
                                     "below_budget" if reuse_alternative <= budget["compilation_budget_bytes"] else "exceeds_budget")}
                                for budget in budgets]})
        models.append({"controls": json.loads(controls), "optimization": optimization, "mode": mode,
                       "points": sorted(points, key=lambda point: point["instructions"]),
                       "models": fitted, "scenarios": scenarios})
    return {"qualification": "partial_scenario_components_only_not_feasibility_or_memory_bounds",
            "installed_memory_budgets": budgets, "os_reserve_policy": {
                "minimum_gib": reserve_gib, "fraction_of_installed": reserve_fraction,
                "formula": "reserve=max(minimum_GiB, installed*fraction); budget=max(0,installed-reserve)",
                "meaning": "Illustrative configurable headroom, not measured OS requirements or free memory."},
            "partition_assumptions": {"unit_instructions": unit_instructions, "workers": workers,
                "formula": "max(F(N), G(N) + workers * M_monolithic(min(N, unit_instructions)))",
                "frontend_term": "F is the parent process-lifetime high-water RSS at the group-analysis end, before IR construction. It includes earlier frontend transients; it is not a stage-local peak.",
                "global_term": "G extrapolates parent RSS at the group-analysis boundary as a proxy for globally retained recovery/proof state in the hypothetical architecture. Current group/prepared owners instead end before external optimization/code generation; allocator RSS retention can differ from object lifetime.",
                "unit_term": "M_monolithic is the observed whole-compilation RSS-estimate model evaluated at the proposed unit size, in the same family/mode/optimization. Adding one per worker deliberately overlaps some fixed/global unit costs with G(N). This is a planning assumption, not measured simultaneous memory or an upper bound.",
                "reuse_alternative_formula": "G(N) + workers * B(min(N, unit_instructions))",
                "reuse_alternative_term": "B=max(backend-stage observation minus group-analysis boundary, 0). Released or reused frontend storage can cancel real backend memory, so this original subtraction scenario is retained only as a cancellation-sensitive reuse alternative. It omits the separate F(N) peak and is neither a lower bound nor the principal scenario.",
                "budget_relation_meaning": "below_budget compares only the displayed scenario components with illustrative available memory; it does not establish feasibility. exceeds_budget describes the chosen projection, not a measured application failure.",
                "limitations": ["No implemented partitioning, scheduler or cache.",
                                "Final linking/publication of all units is unmodelled. A small native M_monolithic(U) includes its own link but does not qualify the all-unit link at N.",
                                "Cross-unit contracts, support tables and worker overhead are unmeasured; overlapping current costs does not bound those future costs.",
                                "No evidence that exceptional functions or dependency groups fit the proposed unit budget.",
                                "Incomplete static recovery and cross-unit correctness remain unresolved contracts.",
                                "No bounded-memory guarantee for global analysis; the global term can exceed every budget.",
                                "Fixed costs, topology, optimization and scan error can dominate these small synthetic series.",
                                "0.5x/1x/2x slope sensitivity is illustrative, not a confidence interval."]},
            "excluded_instruction_scaling": excluded, "series": models}


def summarize(root, *, contract=None, **scenario_options):
    root = Path(root).resolve()
    manifest = json.loads((root / "manifest.json").read_text())
    rows = json.loads((root / "results.json").read_text())
    completion_path = root / "completion.json"
    completion = json.loads(completion_path.read_text()) if completion_path.is_file() else None
    inputs = {path.name.removesuffix("-input.json"): json.loads(path.read_text())
              for path in sorted(root.glob("*-input.json"))}
    errors, checks, retained, limitations, lifetime_observations = [], [], [], [], []
    try:
        # This selects an explicitly reviewed producer contract. verify.py also
        # checks those identities against the measurement commit before calling
        # us. A summary alone does not authenticate declared source identities.
        contract = contracts.resolve_contract(manifest) if contract is None else contract
        if contract.get("calibration") is None:
            # New captures need their workflow configuration bound to committed
            # sources. This also supports the existing live research workflow,
            # which summarizes its clean checkout before archival metadata exists.
            contract = contracts.resolve_contract(
                manifest, History(contracts.ROOT, timeout=contracts.GIT_TIMEOUT_SECONDS))
    except (ValueError, KeyError, TypeError, AttributeError, OSError, MissingEvidence) as error:
        errors.append({"run": None, "error": "producer applicability: " + str(error)})
        contract = None
    experiment = inspect_inventory(root, manifest, rows, completion, contract)
    errors.extend({"run": None, "error": problem} for problem in experiment["errors"])
    limitations.extend(experiment["limitations"])
    if contract:
        limitations.extend(contract.get("limitations", []))
    calibration = validate_calibrations(root, contract) if contract else {
        "passed": False, "errors": [], "limitations": ["Calibration has no applicable producer contract."],
        "cells": 0, "successful_cells": 0, "calibrations": []}
    errors.extend({"run": problem.get("cell"), "error": problem["calibration"] + ": " + problem["error"]}
                  for problem in calibration["errors"])
    limitations.extend(calibration["limitations"])
    if not isinstance(rows, list):
        rows = []  # inspect_inventory already records the structural failure.
    duplicate_ids = {name for name, count in Counter(row.get("id") for row in rows
                     if isinstance(row, dict) and isinstance(row.get("id"), str)).items() if count > 1}
    for row in rows:
        if (not isinstance(row, dict) or not isinstance(row.get("id"), str)
                or not isinstance(row.get("status"), str)):
            errors.append({"run": None, "error": "malformed experiment outcome record"})
            continue
        try:
            problems, verified = validate_row(root, row, inputs)
        except (ValueError, KeyError, TypeError, AttributeError, IndexError, OSError) as error:
            problems, verified = ["malformed measurement evidence: " + str(error)], []
        normalized, lifetime = None, None
        if "receipt" in row:
            if contract is None:
                problems.append("raw observations have no applicable producer contract")
            else:
                raw = validate_run(root, row, manifest, contract)
                problems.extend(raw["errors"])
                limitations.extend(raw["limitations"])
                normalized = raw["normalized_profile"]
                lifetime = raw["lifetime_observation"]
        if row["id"] in duplicate_ids:
            problems.append("duplicate run identity")
        problems = list(dict.fromkeys(problems))
        errors.extend({"run": row["id"], "error": problem} for problem in problems)
        checks.extend(verified)
        # Keep invalid attempts in denominators and failure ledgers; they never
        # contribute numeric observations or model points.
        if problems:
            retained.append(dict(row, status="evidence-invalid", original_status=row["status"],
                                 validation_errors=problems))
        elif "receipt" in row:
            retained.append(dict(row, profile=normalized))
            if lifetime is not None and lifetime["record"] is not None:
                lifetime_observations.append({"run": row["id"], **lifetime})
        else:
            retained.append(row)
    grouped = defaultdict(list)
    for row in retained:
        source = inputs.get(row.get("workload")) if isinstance(row.get("workload"), str) else None
        if ("receipt" in row and isinstance(source, dict) and isinstance(source.get("pe"), dict)
                and "file_bytes" in source["pe"] and all(isinstance(row.get(key), str)
                for key in ("workload", "optimization", "mode", "input_sha256"))
                and isinstance(row.get("diagnostics", []), list) and "repetition" in row):
            grouped[(row["workload"], row["optimization"], row["mode"], row["input_sha256"])].append(row)
    groups = [aggregate(group, inputs[key[0]]) for key, group in sorted(grouped.items())]
    statuses = dict(sorted(Counter(row["status"] for row in rows
                           if isinstance(row, dict) and isinstance(row.get("status"), str)).items()))
    if isinstance(completion, dict):
        if completion.get("cells") != len(rows) or completion.get("statuses") != statuses:
            errors.append({"run": None, "error": "completion receipt disagrees with retained result counts"})
    inventory = root / "sha256.json"
    if inventory.is_file():
        for relative, expected in json.loads(inventory.read_text()).items():
            issues = []
            check_artifact(root, relative, expected, checks, issues)
            errors.extend({"run": None, "error": issue} for issue in issues)
    # Input checks repeat across repetitions; retain one deterministic row per path.
    unique_checks = {}
    for check in checks:
        previous = unique_checks.setdefault(check["path"], check)
        if previous["expected_sha256"] != check["expected_sha256"]:
            errors.append({"run": None, "error": "conflicting artifact identities: " + check["path"]})
    eligible = not errors and experiment["matrix_complete"]
    scenarios = scenario_models(groups if eligible else [], **scenario_options)
    if errors:
        scenarios["qualification"] = "withheld_due_to_evidence_validation_errors"
    elif not experiment["matrix_complete"]:
        scenarios["qualification"] = "withheld_due_to_partial_experiment"
    return {"schema": "forge.compilation-summary.v1", "measurement_revision": manifest.get("measurement_revision"),
            "audited_baseline": manifest.get("audited_baseline"),
            "summarizer_sha256": digest(Path(__file__)),
            "validation_producer_sha256": {name: digest(Path(__file__).with_name(name)) for name in
                                           ("contracts.py", "inventory.py", "validate_observations.py",
                                            "validate_lifetimes.py", "validate_calibration.py", "summarize.py")},
            "profile_contract": contract.get("profile_contract") if contract else None,
            "lifetime_observations": lifetime_observations,
            "native_darwin_arm64": manifest.get("native_darwin_arm64", False),
            "experiment_completion": completion,
            "experiment_inventory": experiment,
            "calibration": calibration,
            "experiment_completion_note": "Every configured cell has an accounted final outcome; compilation attempts and successes are separate results." if experiment["matrix_complete"] else "Partial experiment: see missing and explicitly unattempted cells. Valid individual measurements remain visible; aggregate resource scenarios are withheld.",
            "qualification": {
                "inventory_complete": experiment["inventory_complete"],
                "matrix_complete": experiment["matrix_complete"],
                "measurement_integrity": "passed" if not errors else "failed",
                "calibration_integrity": "passed" if calibration["passed"] else "failed",
                "compilation_successes": sum(row["status"] == "passed" for row in retained),
                "native_environment": "recorded_native_darwin_arm64" if manifest.get("native_darwin_arm64") is True else "not_qualified",
                "performance_model_applicability": scenarios["qualification"],
                "interpretation": "A complete matrix may contain admission failures and resource stops. Source provenance requires historical verification; native environment observations do not establish successful guest execution or application-scale performance."},
            "requested_matrix": {key: manifest.get("configuration", {}).get(key) for key in
                                 ("families", "sizes", "repetitions", "repeat_max_target", "mode", "total_seconds")},
            "source_files_sha256": {name: digest(root / name) for name in
                                    ("manifest.json", "results.json", "completion.json") if (root / name).is_file()},
            "input_manifests_sha256": {path.name: digest(path) for path in sorted(root.glob("*-input.json"))},
            "status_counts": statuses,
            "not_run": [row for row in rows if isinstance(row, dict) and str(row.get("status")).startswith("not-run-")],
            "input_build_failures": [row for row in rows if isinstance(row, dict) and row.get("status") == "input-build-failure"],
            "runs_without_receipts": [row.get("id") for row in rows if isinstance(row, dict) and "receipt" not in row],
            "validation": {"passed": not errors, "errors": errors,
                           "producer_contract": contract.get("contract_id") if contract else None,
                           "limitations": sorted(set(limitations)),
                           "artifact_checks": [unique_checks[key] for key in sorted(unique_checks)],
                           "missing_artifacts_are_errors": False,
                           "missing_artifacts_limitation": "Hashes without retained files identify products; they do not independently verify their bytes here."},
            "accounting": {"rss": "Non-atomic process-group scan sum estimate. Shared pages may be counted repeatedly; sequential processes may be observed in one scan; short peaks may be missed. Not a unique physical working set, exact simultaneous peak, lower bound, or upper bound.",
                           "stage_attribution": "Only scans entirely contained within stage UNIX-clock intervals are included; boundary-straddling scans are excluded. Internal sequential scans and wall-clock alignment still make attribution approximate.",
                           "parent_peak": "getrusage(RUSAGE_SELF) process-lifetime high-water RSS, independently reported. It is not a stage-local peak.",
                           "cpu": "Stage CPU covers the compiler parent only. wait4 retains its platform accounting scope; it is not labeled complete process-tree CPU.",
                           "variability": "Median, range and unscaled MAD; repeated trials characterize this experiment only. No confidence intervals or asymptotic claims."},
            "groups": groups, "large_application_scenarios": scenarios}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--os-reserve-gib", type=float, default=3)
    parser.add_argument("--os-reserve-fraction", type=float, default=0.2)
    parser.add_argument("--unit-instructions", type=int, default=10_000)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if (not numeric(args.os_reserve_gib) or not numeric(args.os_reserve_fraction)
            or args.os_reserve_fraction >= 1 or args.unit_instructions < 1 or args.workers < 1):
        parser.error("reserve must be nonnegative, fraction below one, and unit/worker counts positive")
    if args.output.exists():
        try:
            existing = json.loads(args.output.read_text())
        except (OSError, UnicodeError, json.JSONDecodeError):
            parser.error("existing output is not a compilation summary; preserve raw evidence")
        if not isinstance(existing, dict) or existing.get("schema") != "forge.compilation-summary.v1":
            parser.error("existing output is not a compilation summary; preserve raw evidence")
    result = summarize(args.experiment, reserve_gib=args.os_reserve_gib,
                       reserve_fraction=args.os_reserve_fraction, unit_instructions=args.unit_instructions,
                       workers=args.workers)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.output.parent,
                                     prefix=args.output.name + ".", suffix=".tmp", delete=False) as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
        temporary.replace(args.output)
    finally:
        temporary.unlink(missing_ok=True)
    print(f'{len(result["groups"])} groups; {len(result["validation"]["errors"])} validation errors')
    return 0 if result["validation"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
