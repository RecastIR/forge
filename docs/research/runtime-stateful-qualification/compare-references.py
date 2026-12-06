#!/usr/bin/env python3
"""Compare complete, independently captured RTP.2b reference observations.

Windows/Wine comparison retains errno, last error, stderr and exact process status.
Native comparison removes only errno/last_error from semantic result events: the
native test allocator/error environment is not the selected Windows error domain.
All callback, phase, API return and completion events remain ordered and exact.
"""

import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


RECORD = module("rtp2b_reference_record", HERE / "reference-record.py")
REFERENCE = module("rtp2b_reference", HERE / "reference.py")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def complete(row):
    return bool(row["events"] and row["events"][-1]["kind"] == "complete")


def validate_reference(receipt):
    wanted = {f"{optimization}/{route}/{case}"
              for optimization in ("O0", "O2") for route in ("ucrtbase", "api-set")
              for case in (*REFERENCE.PRIMARY, *REFERENCE.CHARACTERIZATION)}
    if receipt["cases"].keys() != wanted:
        raise ValueError("reference corpus is incomplete or contains unexpected child cases")
    if receipt["status"] not in {"observed", "observed_with_abnormal_characterizations"}:
        raise ValueError(f"reference capture did not complete: {receipt['status']}")
    for key, row in receipt["cases"].items():
        case = key.rsplit("/", 1)[1]
        expected_class = "primary" if case in REFERENCE.PRIMARY else "characterization"
        if row["classification"] != expected_class:
            raise ValueError(f"reference classification conflict: {key}")
        if expected_class == "primary" and (row["exit_code"] != 0 or not complete(row)):
            raise ValueError(f"primary reference did not complete: {key}")
        kinds = [event["kind"] for event in row["events"]]
        if kinds.count("contract") != 1 or kinds.count("function") != 4:
            raise ValueError(f"reference identity missing: {key}")


def validate_native(receipt):
    common = receipt["common_cases"]
    wanted = set(REFERENCE.PRIMARY) | (set(REFERENCE.CHARACTERIZATION) - {"terminal"})
    if common.keys() != wanted:
        raise ValueError("native corpus differs from the supported returning reference subset")
    builds = {"original-O0", "original-O2", "adapted-O0", "adapted-O2"}
    if receipt["builds"].keys() != builds:
        raise ValueError("missing original/adapted baseline/optimized native builds")
    for name, row in common.items():
        if row["observation_sha256"] != RECORD.digest(row["events"]):
            raise ValueError(f"native observation digest mismatch: {name}")
        expected_class = "primary" if name in REFERENCE.PRIMARY else "characterization"
        if row["classification"] != expected_class:
            raise ValueError(f"native classification conflict: {name}")
        if not complete(row):
            raise ValueError(f"native returning case incomplete: {name}")
        for build, configuration in receipt["builds"].items():
            if configuration["case_receipts"].keys() != wanted:
                raise ValueError(f"native build corpus incomplete: {build}")
            observed = configuration["case_receipts"][name]
            if (observed["exit_code"] != 0 or
                    observed["observation_sha256"] != row["observation_sha256"] or
                    observed["native_resources_sha256"] != RECORD.digest(row["native_resources"])):
                raise ValueError(f"native build differs from common observations: {build}/{name}")


def project(row, native=False):
    events = copy.deepcopy(RECORD.semantic(row["events"]))
    if native:
        for event in events:
            if event["kind"] == "result":
                event.pop("errno", None)
                event.pop("last_error", None)
    return events


def difference(left, right, *, native=False):
    left_events = project(left, native)
    right_events = project(right, native)
    differences = []
    for index in range(max(len(left_events), len(right_events))):
        a = left_events[index] if index < len(left_events) else None
        b = right_events[index] if index < len(right_events) else None
        if a != b:
            differences.append({"index": index, "left": a, "right": b})
    same_exit = left["exit_code"] == right["exit_code"]
    same_completion = complete(left) == complete(right)
    result = {"equal": not differences and same_exit and same_completion,
              "exit_equal": same_exit, "left_exit_code": left["exit_code"],
              "right_exit_code": right["exit_code"],
              "completion_equal": same_completion, "left_complete": complete(left),
              "right_complete": complete(right), "event_counts": [len(left_events), len(right_events)],
              "event_positional_mismatch_count": len(differences), "event_differences": differences,
              "left_projection_sha256": RECORD.digest(left_events),
              "right_projection_sha256": RECORD.digest(right_events)}
    if not native:
        result["stderr_equal"] = left["stderr"] == right["stderr"]
        result["equal"] = result["equal"] and result["stderr_equal"]
        if not result["stderr_equal"]:
            result["left_stderr"] = left["stderr"]
            result["right_stderr"] = right["stderr"]
    return result


def group(rows, pool):
    summary = {}
    for classification in ("primary", "characterization"):
        selected = [(key, pool[row["comparison_ref"]]) for key, row in rows.items()
                    if row["classification"] == classification]
        mismatch_cases = sorted({key.rsplit("/", 1)[1] for key, result in selected if not result["equal"]})
        summary[classification] = {
            "child_comparisons": len(selected),
            "exact_matches": sum(result["equal"] for _, result in selected),
            "exact_mismatches": sum(not result["equal"] for _, result in selected),
            "exit_mismatches": sum(not result["exit_equal"] for _, result in selected),
            "completion_mismatches": sum(not result["completion_equal"] for _, result in selected),
            "positional_event_mismatches": sum(result["event_positional_mismatch_count"]
                                                for _, result in selected),
            "distinct_mismatching_cases": mismatch_cases,
        }
    return {"summary": summary, "children": rows}


def comparisons(windows, wine, native):
    validate_reference(windows)
    validate_reference(wine)
    validate_native(native)
    pool = {}

    def add(rows, key, classification, left, right, native_mode=False):
        result = difference(left, right, native=native_mode)
        identity = RECORD.digest(result)
        if identity in pool and pool[identity] != result:
            raise ValueError("comparison digest collision")
        pool[identity] = result
        rows[key] = {"classification": classification, "comparison_ref": identity}

    direct = {}
    for key, left in windows["cases"].items():
        add(direct, key, left["classification"], left, wine["cases"][key])
    source = {}
    excluded = {}
    for backend, receipt in (("windows", windows), ("wine", wine)):
        rows = {}
        excluded[backend] = []
        for key, left in receipt["cases"].items():
            case = key.rsplit("/", 1)[1]
            if case not in native["common_cases"]:
                excluded[backend].append({"child": key, "reason": "actual process termination has no native-source equivalent in this corpus"})
                continue
            right = dict(native["common_cases"][case], exit_code=0)
            add(rows, key, left["classification"], left, right, native_mode=True)
        source[backend] = group(rows, pool)
    return {"windows_vs_wine": group(direct, pool), "references_vs_native_source": source,
            "native_exclusions": excluded, "comparison_pool": pool}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--windows", type=Path, required=True)
    parser.add_argument("--wine", type=Path, required=True)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"refusing to replace {args.output}")
    windows = RECORD.load(args.windows)
    wine = RECORD.load(args.wine)
    native = json.loads(args.native.read_text())
    result = {"schema_version": 1, "status": "comparison_completed",
              "inputs": {name: {"file": path.name, "sha256": sha(path)}
                         for name, path in (("windows", args.windows), ("wine", args.wine), ("native", args.native))},
              "scripts": {name: sha(HERE / name)
                          for name in ("compare-references.py", "reference-record.py")},
              "projection_rules": {
                  "identity": "contract/function metadata is retained in independent receipts and excluded from semantic event comparison",
                  "windows_vs_wine": "all ordered semantic events including errno/last_error, exact exit status, completion and stderr",
                  "references_vs_native": "all ordered semantic events after removing only errno/last_error from result events, plus exact exit status and completion; native corpus has no corresponding raw stderr field",
                  "counts": "child_comparisons count optimization/request-route repetitions; distinct case names are separately reported",
                  "positional_event_mismatches": "number of unequal list positions including unmatched trailing events; not an edit-distance metric",
              },
              "native_builds": sorted(native["builds"]),
              "native_cases_per_build": len(native["common_cases"]),
              **comparisons(windows, wine, native)}
    result["limits"] = ["primary matches do not qualify reentry, opaque layout interchange, allocation failure, or Forge execution",
                        "characterization differences and abnormal exits remain evidence, not suppressed failures",
                        "native errno/last-error domains are not Windows error qualification",
                        "original/adapted native result equality is verified from every measured build/case receipt",
                        "no expectations or runtime restrictions are changed to obtain agreement"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"status": result["status"],
                      "windows_vs_wine": result["windows_vs_wine"]["summary"],
                      "references_vs_native_source": {name: group["summary"] for name, group in
                                                       result["references_vs_native_source"].items()}}, indent=2))


if __name__ == "__main__":
    main()
