"""Reconcile BUILD experiment cells from the recorded producer contract.

This is an evidence consumer: it neither calls the generator nor substitutes
today's CLI defaults. A workload failure accounts for its configured cells by
reference to the one retained workload record, without inventing executions.
"""

from collections import Counter
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re


INVENTORY_CONTRACT = "forge.compilation-inventory.v1"
SAFE_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}")
UNATTEMPTED = "not-run-total-experiment-budget"
OUTCOMES = {
    "passed": "successful_compilation", "unsupported": "admission_failure",
    "invalid_input": "admission_failure", "timeout": "timeout",
    "sampled-memory-budget": "memory_budget_stop",
    "input-build-failure": "input_build_failure", "measurement-error": "measurement_failure",
    "internal": "compiler_failure", "io": "compiler_failure", "tool": "compiler_failure",
    "compiler-failure": "compiler_failure", UNATTEMPTED: "unattempted",
}


def _integer(value, label, minimum=None, maximum=None):
    if (type(value) is not int or minimum is not None and value < minimum
            or maximum is not None and value > maximum):
        raise ValueError("invalid recorded configuration: " + label)
    return value


def _configuration(manifest, contract):
    if contract.get("inventory_contract") != INVENTORY_CONTRACT:
        raise ValueError("unrecognized experiment inventory producer contract")
    configuration = manifest.get("configuration")
    required = {"families", "sizes", "repetitions", "repeat_max_target", "mode", "inputs",
                "functions", "body", "fanout", "data_bytes", "timeout", "interval",
                "memory_limit_mib", "total_seconds", "driver", "llvm_bin", "runtime", "startup", "out"}
    if not isinstance(configuration, dict) or not required.issubset(configuration):
        missing = required - configuration.keys() if isinstance(configuration, dict) else required
        raise ValueError("recorded configuration omits fields: " + ", ".join(sorted(missing)))
    hosted = contract.get("hosted_matrix")
    if hosted is not None:
        # Explicit hosted selection comes from the historical verifier. A
        # manifest cannot reduce its own requested matrix and then use that
        # reduced request as the sole authority for experiment completeness.
        for origin in ("workflow_values", "producer_defaults"):
            for field, expected in hosted[origin].items():
                if configuration.get(field) != expected:
                    raise ValueError(f"historical workflow configuration differs from {origin}: {field}")
    if not isinstance(configuration["families"], str) or not isinstance(configuration["sizes"], str):
        raise ValueError("recorded families and sizes must use the producer's comma-separated form")
    families = configuration["families"].split(",")
    sizes = [int(item) for item in configuration["sizes"].split(",")]
    supported = contract.get("workload_families")
    if not supported or any(family not in supported for family in families):
        raise ValueError("unknown selected workload family under the recorded producer contract")
    if len(families) != len(set(families)) or len(sizes) != len(set(sizes)):
        raise ValueError("duplicate selected workload family or requested size")
    for target in sizes:
        _integer(target, "size", 16, 25_000_000)
    _integer(configuration["repetitions"], "repetitions", 1, 10)
    _integer(configuration["repeat_max_target"], "repeat_max_target")
    _integer(configuration["memory_limit_mib"], "memory_limit_mib", 128)
    for key, maximum in (("functions", 100_000), ("body", 25_000_000),
                         ("fanout", None), ("data_bytes", 2**30)):
        _integer(configuration[key], key, 0, maximum)
    if any(family in {"large-body", "branches", "data"} for family in families):
        if configuration["functions"] not in (0, 1):
            raise ValueError("recorded generator override contradicts single-function family")
    if "recursive" in families and configuration["functions"] == 1:
        raise ValueError("recorded recursive generator override requires at least two functions")
    if configuration["mode"] not in {"native", "object", "ir"}:
        raise ValueError("unknown recorded compilation mode")
    for key in ("timeout", "interval", "total_seconds"):
        value = configuration[key]
        if (not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value)
                or value < 0 or key != "total_seconds" and value == 0):
            raise ValueError("invalid recorded resource limit: " + key)
    for key in ("driver", "llvm_bin", "runtime", "startup", "out"):
        value = configuration[key]
        if not isinstance(value, str) or not value or not PurePosixPath(value).is_absolute():
            raise ValueError("recorded producer path is not absolute: " + key)
    return configuration, families, sizes


def _read(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError("inventory record escapes the retained capture")
    return json.loads(path.read_text())


def _external_inputs(root, configuration, contract, manifest):
    requested = configuration["inputs"]
    if requested is None:
        return []
    if not isinstance(requested, str) or not requested:
        raise ValueError("invalid recorded external input manifest path")
    relative = contract.get("external_inputs_record")
    expected_suffix = contract.get("external_inputs_configuration_suffix")
    suffix_parts = PurePosixPath(expected_suffix).parts if isinstance(expected_suffix, str) else ()
    if not relative or not suffix_parts or PurePosixPath(requested).parts[-len(suffix_parts):] != suffix_parts:
        raise ValueError("external input manifest has no retained mapping under this producer contract")
    records = _read(root, relative)
    if not isinstance(records, list):
        raise ValueError("retained external input inventory is not a list")
    for item in records:
        if not isinstance(item, dict) or any(not item.get(key) for key in
                ("id", "path", "sha256", "license", "source_revision")):
            raise ValueError("external input inventory omits required identity/provenance")
        if (not isinstance(item["id"], str) or not SAFE_ID.fullmatch(item["id"])
                or not isinstance(item["sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])):
            raise ValueError("invalid external workload identity")
    # The retained mapping is the native workflow's pinned component producer,
    # not an arbitrary list inferred from whichever compilations succeeded.
    report_path = root / "components/components.json"
    report = _read(root, "components/components.json")
    if (not isinstance(report, dict) or report.get("schema") != "forge.compilation-components.v1"
            or report.get("status") != "cross-built-and-inspected"
            or report.get("producer_sha256") != manifest["producer_sha256"]["components.py"]):
        raise ValueError("external component build report does not establish its producer/outcome")
    variants = report.get("variants", [])
    if (not isinstance(variants, list) or any(not isinstance(item, dict) for item in variants)
            or [item.get("source_optimization") for item in variants] != ["O0", "O2"]
            or len(records) != len(variants)):
        raise ValueError("external workload inventory does not match the component producer variants")
    hosted = contract.get("hosted_matrix")
    if hosted is not None:
        if [item["id"] for item in records] != hosted["external_workloads"]:
            raise ValueError("external workload selection differs from historical workflow configuration")
        if report.get("upstream", {}).get("revision") != hosted["external_source_revision"]:
            raise ValueError("external component source differs from historical workflow configuration")
    report_digest = hashlib.sha256(report_path.read_bytes()).hexdigest()
    for item, variant in zip(records, variants):
        optimization = variant["source_optimization"]
        if (item["id"] != "musl-strcmp-source-" + optimization
                or item.get("source_optimization") != optimization
                or item["sha256"] != variant.get("pe", {}).get("sha256")
                or item["source_revision"] != report.get("upstream", {}).get("revision")
                or item.get("source_sha256") != report.get("source_sha256")
                or item.get("upstream_source_url") != report.get("upstream_source_url")
                or item.get("build_manifest", {}).get("sha256") != report_digest):
            raise ValueError("external input does not bind its retained component build: " + item["id"])
        for field in ("expected_reachable_functions", "expected_call_edges"):
            if item.get(field) != variant.get(field):
                raise ValueError("external input expectations differ from its component build: " + item["id"])
    return records


def _expected(configuration, families, sizes, external):
    workloads = [{"id": item["id"], "target": 0, "external": item} for item in external]
    for target in sizes:
        for family in families:
            parameters = {key: configuration[key] for key in ("functions", "body", "fanout", "data_bytes")}
            workloads.append({"id": f"{family}-{target}", "target": target,
                              "parameters": {"family": family, "target": target, **parameters}})
    names = [item["id"] for item in workloads]
    if len(names) != len(set(names)):
        raise ValueError("duplicate external/generated workload identity")
    cells = {}
    for workload in workloads:
        target = workload["target"]
        repetitions = configuration["repetitions"] if target <= configuration["repeat_max_target"] else 1
        workload["cells"] = []
        for repetition in range(1, repetitions + 1):
            optimizations = ("O0",) if configuration["mode"] == "ir" else (
                ("O0", "O2") if repetition % 2 else ("O2", "O0"))
            for optimization in optimizations:
                name = f"{workload['id']}-{optimization}-r{repetition}"
                workload["cells"].append(name)
                cells[name] = {"workload": workload["id"], "target": target,
                               "mode": configuration["mode"], "optimization": optimization,
                               "repetition": repetition}
    return {item["id"]: item for item in workloads}, cells


def _validate_input(name, workload, item, errors):
    if not isinstance(item, dict) or item.get("schema") != "forge.compilation-workload.v1":
        errors.append("invalid workload input record: " + name)
        return
    pe = item.get("pe")
    if not isinstance(pe, dict):
        errors.append("invalid workload PE identity record: " + name)
        return
    if "parameters" in workload and item.get("parameters") != workload["parameters"]:
        errors.append("workload generator parameters differ from recorded configuration: " + name)
    if "external" in workload:
        external = workload["external"]
        if item.get("provenance") != external:
            errors.append("workload provenance differs from selected external input: " + name)
        if pe.get("sha256") != external["sha256"]:
            errors.append("workload bytes differ from selected external input identity: " + name)
    if not re.fullmatch(r"[0-9a-f]{64}", str(pe.get("sha256", ""))):
        errors.append("workload input record lacks a valid PE identity: " + name)


def _validate_cell(row, expected, configuration, inputs, errors):
    name = row["id"]
    for field, value in expected.items():
        if row.get(field) != value or isinstance(row.get(field), bool):
            errors.append(f"cell {field} differs from configured inventory: {name}")
    source = inputs.get(expected["workload"])
    if not isinstance(source, dict) or not isinstance(source.get("pe"), dict):
        errors.append("attempted cell lacks its selected workload input record: " + name)
    elif row.get("input_sha256") != source.get("pe", {}).get("sha256"):
        errors.append("cell input identity differs from its workload: " + name)
    receipt = row.get("receipt")
    if not isinstance(receipt, dict):
        errors.append("attempted cell lacks an execution receipt: " + name)
        return
    out = PurePosixPath(configuration["out"])
    tools = PurePosixPath(configuration["llvm_bin"])
    argv = [configuration["driver"], str(out / "inputs" / expected["workload"] / "input.exe"),
            str(out / "runs" / name / "work/program"), str(tools / "opt"), str(tools / "llc"),
            configuration["startup"], configuration["runtime"], expected["optimization"], expected["mode"]]
    if receipt.get("argv") != argv:
        errors.append("execution command differs from configured cell: " + name)
    if receipt.get("sample_interval_seconds") != configuration["interval"]:
        errors.append("sampling interval differs from recorded configuration: " + name)


def inspect_inventory(directory, manifest, results, completion, contract=None):
    """Return matrix accounting independently of native/performance qualification.

    ``inventory_complete`` means every selected cell has exactly one accounted
    outcome; ``matrix_complete`` additionally requires a completion receipt and
    no deliberately unattempted cells. Input-build failures account for all
    affected cells but are never counted as compiler executions or successes.
    Errors invalidate inventory qualification, not the raw observations of an
    otherwise individually valid attempt in a partial capture.
    """
    result = {"schema": INVENTORY_CONTRACT, "errors": [], "limitations": [],
              "expected_workloads": 0, "expected_cells": 0, "accounted_cells": 0,
              "attempted_cells": 0, "missing_cells": [], "unattempted_cells": [],
              "outcome_counts": {}, "inventory_complete": False, "matrix_complete": False,
              "compilation_success": False, "workload_outcomes": []}
    errors, limitations = result["errors"], result["limitations"]
    root = Path(directory).resolve()
    try:
        if contract is None:
            from contracts import resolve_contract
            contract = resolve_contract(manifest)
        configuration, families, sizes = _configuration(manifest, contract)
        external = _external_inputs(root, configuration, contract, manifest)
        workloads, cells = _expected(configuration, families, sizes, external)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
        errors.append("experiment inventory: " + str(error))
        return result
    result.update(expected_workloads=len(workloads), expected_cells=len(cells))
    if not isinstance(results, list) or any(not isinstance(row, dict) for row in results):
        errors.append("experiment results must be a list of outcome records")
        return result
    inputs = {}
    for path in sorted(root.glob("*-input.json")):
        name = path.name.removesuffix("-input.json")
        if name not in workloads:
            errors.append("unexpected workload input record: " + name)
            continue
        try:
            inputs[name] = _read(root, path.name)
            _validate_input(name, workloads[name], inputs[name], errors)
        except (ValueError, TypeError, AttributeError, OSError) as error:
            errors.append(f"invalid workload input record {name}: {error}")
    covered, seen = {}, set()
    positions = {name: index for index, name in enumerate(cells)}
    previous_position = -1
    budget_reached = False
    attempted = 0
    for row in results:
        name, status = row.get("id"), row.get("status")
        if not isinstance(name, str) or name in seen:
            errors.append("invalid or duplicate outcome identity: " + str(name))
            continue
        seen.add(name)
        if not isinstance(status, str) or status not in OUTCOMES:
            errors.append("unknown experiment outcome classification: " + name)
            continue
        if name in workloads:
            if status not in {UNATTEMPTED, "input-build-failure"}:
                errors.append("workload-level outcome cannot represent compiler executions: " + name)
                continue
            allowed = {"id", "status", "error"} if status == "input-build-failure" else {"id", "status"}
            if row.keys() - allowed or name in inputs:
                errors.append("workload-level failure/skip contradicts retained execution or successful input: " + name)
            if status == "input-build-failure":
                if not isinstance(row.get("error"), str) or not row["error"].strip():
                    errors.append("input-build failure lacks a retained diagnostic: " + name)
                limitations.append("Input-build failure for " + name + " retains the producer exception text only; "
                                   "this producer did not retain independent build exit/log observations.")
            affected = workloads[name]["cells"]
            result["workload_outcomes"].append({"record": name, "outcome": OUTCOMES[status],
                                               "affected_cells": list(affected), "execution_receipts": 0})
        elif name in cells:
            affected = [name]
            if status == "input-build-failure":
                errors.append("input-build failure must account at workload level: " + name)
            elif status == UNATTEMPTED:
                if row.keys() != {"id", "status"}:
                    errors.append("unattempted cell contains contradictory execution evidence: " + name)
                if cells[name]["workload"] not in inputs:
                    errors.append("cell-level budget skip lacks a successfully built workload: " + name)
            else:
                _validate_cell(row, cells[name], configuration, inputs, errors)
                attempted += 1
        else:
            errors.append("unexpected workload or experiment cell: " + name)
            continue
        if budget_reached and status != UNATTEMPTED:
            errors.append("work starts after the total experiment budget was exhausted: " + name)
        budget_reached |= status == UNATTEMPTED
        if min(positions[cell] for cell in affected) <= previous_position:
            errors.append("outcome order contradicts the recorded producer schedule: " + name)
        previous_position = max(positions[cell] for cell in affected)
        for cell in affected:
            if cell in covered:
                errors.append("contradictory workload/cell outcome accounting: " + cell)
            else:
                covered[cell] = OUTCOMES[status]
    missing = [name for name in cells if name not in covered]
    errors.extend("missing expected experiment cell: " + name for name in missing)
    unattempted = [name for name in cells if covered.get(name) == "unattempted"]
    counts = Counter(covered.values())
    if missing:
        counts["missing"] = len(missing)
    receipt_ids = {row["id"] for row in results if isinstance(row.get("id"), str)
                   and isinstance(row.get("receipt"), dict)}
    for path in sorted((root / "runs").glob("*")):
        if path.is_dir() and path.name not in receipt_ids and any(item.is_file() for item in path.iterdir()):
            errors.append("unaccounted execution records contradict result inventory: " + path.name)
    if completion is None:
        limitations.append("No completion receipt: inventory coverage does not establish a completed experiment.")
    elif not isinstance(completion, dict):
        errors.append("invalid experiment completion record")
    else:
        statuses = dict(Counter(row.get("status") for row in results if isinstance(row.get("status"), str)))
        declared_statuses = completion.get("statuses")
        if (type(completion.get("cells")) is not int or completion["cells"] != len(results)
                or not isinstance(declared_statuses, dict)
                or any(type(value) is not int for value in declared_statuses.values())
                or declared_statuses != statuses):
            errors.append("completion record disagrees with outcome record counts")
        wall = completion.get("wall_seconds")
        if not isinstance(wall, (int, float)) or isinstance(wall, bool) or not math.isfinite(wall) or wall < 0:
            errors.append("invalid total experiment elapsed time")
        elif unattempted and wall < configuration["total_seconds"]:
            errors.append("unattempted budget outcome precedes the recorded experiment cutoff")
        claims = {"expected_cells": len(cells), "accounted_cells": len(covered),
                  "attempted_cells": attempted,
                  "inventory_complete": not missing and not errors,
                  "matrix_complete": not missing and not unattempted and not errors}
        for field, expected in claims.items():
            if field in completion and (type(completion[field]) is not type(expected) or completion[field] != expected):
                errors.append("completion claim contradicts reconstructed " + field)
    if unattempted:
        limitations.append("The producer records cutoff classifications and total elapsed time, but no per-skip "
                           "monotonic timestamp; each individual budget check cannot be reconstructed.")
    complete = not errors and len(covered) == len(cells)
    matrix_complete = complete and isinstance(completion, dict) and not unattempted
    result.update(accounted_cells=len(covered), attempted_cells=attempted,
                  missing_cells=missing, unattempted_cells=unattempted,
                  outcome_counts=dict(sorted(counts.items())), inventory_complete=complete,
                  matrix_complete=matrix_complete,
                  compilation_success=matrix_complete and counts["successful_compilation"] == len(cells))
    return result
