#!/usr/bin/env python3
"""Opt-in binary64 fmax qualification. Never downloads inputs or runs Forge."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
# Names describe the exact bits; no Python floating conversion is used.
PATTERNS = {
    "positive-zero": "0000000000000000", "negative-zero": "8000000000000000",
    "one": "3ff0000000000000", "negative-one": "bff0000000000000",
    "one-and-half": "3ff8000000000000", "three": "4008000000000000",
    "max-finite": "7fefffffffffffff", "negative-max-finite": "ffefffffffffffff",
    "positive-infinity": "7ff0000000000000", "negative-infinity": "fff0000000000000",
    "min-normal": "0010000000000000", "negative-min-normal": "8010000000000000",
    "min-subnormal": "0000000000000001", "negative-min-subnormal": "8000000000000001",
    "max-subnormal": "000fffffffffffff", "negative-max-subnormal": "800fffffffffffff",
    "positive-qnan": "7ff8000000000123", "negative-qnan": "fff8000000000456",
    "positive-snan": "7ff0000000000123", "negative-snan": "fff0000000000456",
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(command, log, *, required=True):
    result = subprocess.run([str(value) for value in command], text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
    log.append({"command": [str(value) for value in command], "returncode": result.returncode,
                "stdout": result.stdout, "stderr": result.stderr})
    if required and result.returncode:
        raise RuntimeError(f"command failed ({result.returncode}): {command}\n{result.stderr}")
    return result.stdout


def classification(bits):
    value = int(bits, 16)
    exponent, mantissa = (value >> 52) & 2047, value & ((1 << 52) - 1)
    if exponent == 2047:
        return ("qnan" if value & (1 << 51) else "snan") if mantissa else "infinity"
    if exponent == 0:
        return "subnormal" if mantissa else "zero"
    return "finite"


def numerical_equal(left, right):
    a, b = classification(left), classification(right)
    if "nan" in a or "nan" in b:
        return "nan" in a and "nan" in b
    return left == right or (a == b == "zero")


def summarize(rows, is_windows):
    expected_count = 4 * 2 * len(PATTERNS) ** 2 * 5
    if len(rows) != expected_count:
        raise ValueError(f"incomplete result vector: {len(rows)} != {expected_count}")
    grouped = {}
    for row in rows:
        key = (row["round"], row["seed"], row["x"], row["y"])
        bucket = grouped.setdefault(key, {})
        if row["variant"] in bucket:
            raise ValueError("duplicate result")
        bucket[row["variant"]] = row
        if row["flags_before"] != (2 if row["seed"] else 0):
            raise ValueError("pre-call FP sentinel was not established")
        if row["round_before"] != row["round_after"]:
            raise ValueError("operation changed rounding mode")
    calibration_errors = []
    for key, cases in grouped.items():
        if set(cases) != {"runtime", "musl", "ordinary-max-negative", "left-identity", "right-identity"}:
            raise ValueError("missing variant")
        for identity, operand in [("left-identity", "x"), ("right-identity", "y")]:
            row = cases[identity]
            if row["result"] != row[operand] or row["flags_after"] != row["flags_before"]:
                calibration_errors.append(row)
    comparisons = {}
    for name in ["musl", "ordinary-max-negative"]:
        totals = dict(cases=len(grouped), exact_bits_differ=0, numerical_class_differ=0,
                      nan_class_differ=0, signed_zero_differ=0, flags_differ=0,
                      runtime_errno_differ=0, last_error_differ=0)
        examples = []
        for key, cases in grouped.items():
            left, right = cases[name], cases["runtime"]
            a, b = classification(left["result"]), classification(right["result"])
            metrics = {
                "exact_bits_differ": left["result"] != right["result"],
                "numerical_class_differ": not numerical_equal(left["result"], right["result"]),
                "nan_class_differ": a != b and ("nan" in a or "nan" in b),
                "signed_zero_differ": a == b == "zero" and left["result"] != right["result"],
                "flags_differ": left["flags_after"] != right["flags_after"],
                "runtime_errno_differ": left["runtime_errno"] != right["runtime_errno"],
                "last_error_differ": left["last_error"] != right["last_error"],
            }
            for metric, mismatch in metrics.items():
                totals[metric] += mismatch
            if any(metrics.values()) and len(examples) < 12:
                examples.append({"round": key[0], "seed": key[1], "x": key[2], "y": key[3],
                                 "candidate": left["result"], "runtime": right["result"],
                                 "candidate_flags": left["flags_after"], "runtime_flags": right["flags_after"],
                                 "differences": [metric for metric, mismatch in metrics.items() if mismatch]})
        comparisons[name] = {**totals, "examples": examples}
    sentinels = {}
    for name in ["runtime", "musl", "ordinary-max-negative", "left-identity", "right-identity"]:
        selected = [row for row in rows if row["variant"] == name]
        sentinels[name] = {
            "runtime_errno_changes": sum(row["runtime_errno"] != 73 for row in selected),
            "harness_errno_changes": sum(row["harness_errno"] != 73 for row in selected),
            "lost_seed_flags": sum((row["flags_after"] & row["flags_before"]) != row["flags_before"] for row in selected),
            "last_error_changes": sum(row["last_error"] != 0x76543210 for row in selected) if is_windows else None,
        }
    if comparisons["ordinary-max-negative"]["exact_bits_differ"] == 0:
        raise ValueError("negative control did not discriminate against runtime")
    return {"records": len(rows), "comparisons": comparisons, "sentinels": sentinels,
            "abi_identity_control_mismatches": len(calibration_errors),
            "abi_identity_control_examples": calibration_errors[:4]}


def windows_metadata(path):
    # Reuse RTP.1a's authoritative original identity implementation.
    import ctypes
    source = ROOT / "docs/research/runtime-component-sourcing/windows_reference.py"
    spec = importlib.util.spec_from_file_location("rtp1a_windows", source)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    kernel = ctypes.WinDLL("kernel32.dll", use_last_error=True)
    directory = helper.system_directory(kernel)
    actual = Path(path).resolve(strict=True)
    if actual != (directory / "ucrtbase.dll").resolve(strict=True):
        raise ValueError("resolved fmax is not from selected System32 UCRT")
    return {"os": helper.windows_identity(directory), "runtime": {
        **helper.pe_identity(actual), "version": helper.file_version(actual, directory)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--musl", required=True, type=Path)
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--objdump")
    parser.add_argument("--cross-windows", action="store_true", help="build/inspect PE only; do not execute")
    parser.add_argument("--expected-source-sha")
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    log = []
    report = {"stage": "native-host-owned-harness", "platform": platform.platform(),
              "machine": platform.machine(), "libc": platform.libc_ver(), "patterns": PATTERNS,
              "instrumentation": {"asan_ubsan": args.sanitize,
                                  "ASAN_OPTIONS": os.getenv("ASAN_OPTIONS"),
                                  "LSAN_OPTIONS": os.getenv("LSAN_OPTIONS")},
              "source_sha": run(["git", "-C", ROOT, "rev-parse", "HEAD"], log).strip()}
    if args.expected_source_sha and args.expected_source_sha != report["source_sha"]:
        raise ValueError("unexpected source head")
    source = args.musl.resolve() / "src/math/fmax.c"
    authority = ROOT / "docs/research/runtime-provider-bootstrap/experiment-evidence.json"
    prior = json.loads(authority.read_text())
    expected_hash = prior["provenance"]["source_sha256"]["src/math/fmax.c"]
    if digest(source) != expected_hash:
        raise ValueError("musl fmax source identity mismatch")
    report["upstream"] = {"provenance_record": str(authority.relative_to(ROOT)),
                           "revision": prior["provenance"]["musl_revision"],
                           "source_sha256": expected_hash, "modification": "-Dfmax=rtp_musl_fmax only"}
    corpus = output / "corpus.txt"
    corpus.write_text("\n".join(PATTERNS.values()) + "\n", encoding="ascii", newline="\n")
    report["input_sha256"] = digest(corpus)
    report["fixture_sha256"] = {name: digest(HERE / name) for name in ["fp_harness.c", "fp_probe.py"]}
    compiler = shutil.which(args.cc) or args.cc
    report["compiler"] = run([compiler, "--version"], log)
    is_clang = "clang" in report["compiler"].lower()
    windows = sys.platform == "win32" or args.cross_windows
    common = ["-std=c11", "-fno-builtin", "-fno-fast-math"]
    common += ["-ffp-model=strict"] if is_clang else ["-frounding-math", "-ftrapping-math", "-fexcess-precision=standard"]
    if sys.platform == "darwin":
        sdk = run(["xcrun", "--sdk", "macosx", "--show-sdk-path"], log).strip()
        if not Path(sdk).is_dir():
            raise ValueError("selected macOS SDK directory does not exist")
        common += ["-isysroot", sdk]
        report["sdk"] = {"path": sdk,
                         "version": run(["xcrun", "--sdk", "macosx", "--show-sdk-version"], log).strip(),
                         "build": run(["xcrun", "--sdk", "macosx", "--show-sdk-build-version"], log).strip()}
    if args.sanitize:
        common += ["-fsanitize=address,undefined", "-fno-omit-frame-pointer"]
    report["builds"] = {}
    all_rows = {}
    try:
        for optimization in ["O0", "O2"]:
            native = output / ("fp-" + optimization + (".exe" if windows else ""))
            object_path = output / ("musl-" + optimization + ".o")
            run([compiler, *common, "-" + optimization, "-Dfmax=rtp_musl_fmax", "-c", source, "-o", object_path], log)
            libraries = ["-lkernel32"] if windows else ["-lm"] + ([] if sys.platform == "darwin" else ["-ldl"])
            run([compiler, *common, "-" + optimization, HERE / "fp_harness.c", object_path, "-o", native, *libraries], log)
            build = {"executable_sha256": digest(native), "object_sha256": digest(object_path)}
            disassembler = args.objdump or shutil.which("llvm-objdump") or shutil.which("objdump")
            if disassembler:
                assembly = run([disassembler, "--disassemble", "--no-show-raw-insn", native], log, required=False)
                assembly_path = output / ("fp-" + optimization + ".asm")
                assembly_path.write_text(assembly)
                build["disassembly_sha256"] = digest(assembly_path)
                build["call_path_inspection"] = "Disassembly retained; inspect invoke and rtp_musl_fmax separately from successful build"
            if args.cross_windows:
                build["stage"] = "PE-cross-compilation-not-executed"
            else:
                # Retain exact full vectors as artifact files; commit compact summaries separately.
                completed = subprocess.run([str(native), str(corpus)], stdout=subprocess.PIPE,
                                           stderr=subprocess.PIPE, timeout=120, check=False)
                raw_path = output / ("fp-" + optimization + ".jsonl")
                raw_path.write_bytes(completed.stdout)
                log.append({"command": [str(native), str(corpus)], "returncode": completed.returncode,
                            "stdout_file": raw_path.name, "stderr": completed.stderr.decode(errors="replace")})
                if completed.returncode:
                    raise RuntimeError(f"harness failed: {completed.returncode}: {completed.stderr!r}")
                records = [json.loads(line) for line in completed.stdout.splitlines()]
                identity, rows = records[0], records[1:]
                if identity.pop("kind") != "identity" or any(row.pop("kind") != "result" for row in rows):
                    raise ValueError("unexpected record kind")
                runtime = Path(identity["runtime_path"])
                if runtime.is_file():
                    identity["runtime_sha256"] = digest(runtime)
                else:
                    identity["runtime_sha256"] = None
                    identity["runtime_hash_limit"] = "resolved image is not a standalone readable file (Darwin dyld cache); OS build and resolved image path recorded"
                build.update(identity=identity, result_vector_sha256=digest(raw_path),
                             summary=summarize(rows, windows))
                all_rows[optimization] = rows
                if sys.platform == "win32":
                    report["windows"] = windows_metadata(identity["runtime_path"])
            report["builds"][optimization] = build
        if all_rows:
            report["optimization_record_differences"] = sum(a != b for a, b in zip(all_rows["O0"], all_rows["O2"]))
        if sys.platform == "darwin":
            report["darwin"] = {"sw_vers": run(["sw_vers"], log), "kernel": run(["uname", "-a"], log)}
    finally:
        (output / "commands.json").write_text(json.dumps(log, indent=2) + "\n")
        (output / "fp-results.json").write_text(json.dumps(report, indent=2) + "\n")
    print("RTP2A_FP_JSON=" + json.dumps(report, separators=(",", ":")))


if __name__ == "__main__":
    main()
