#!/usr/bin/env python3
"""Explicit RTP.2a Windows strcmp reference; no downloads or Forge integration."""

import argparse
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PRIOR = HERE.parent / "runtime-component-sourcing"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def old_reference():
    spec = importlib.util.spec_from_file_location("rtp1a_windows", PRIOR / "windows_reference.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(command, commands, *, timeout=30, check=True):
    result = subprocess.run([str(x) for x in command], capture_output=True, text=True,
                            timeout=timeout)
    commands.append({"argv": [str(x) for x in command], "returncode": result.returncode,
                     "stdout": result.stdout, "stderr": result.stderr})
    if check and result.returncode:
        raise RuntimeError(f"command failed: {command}: {result.stderr}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--musl", type=Path, required=True)
    parser.add_argument("--cc", default="clang")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-source-sha")
    args = parser.parse_args()
    if sys.platform != "win32" or struct.calcsize("P") != 8:
        raise SystemExit("requires actual Windows x64 Python; use Wine runner separately")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    commands = []
    prior = old_reference()
    retained = json.loads((PRIOR / "windows-reference.json").read_text())
    producer = (PRIOR / "windows_reference.py").read_bytes().replace(b"\r\n", b"\n")
    producer_forms = [hashlib.sha256(producer).hexdigest(),
                      hashlib.sha256(producer.replace(b"\n", b"\r\n")).hexdigest()]
    if (retained["status"] != "passed" or
            retained["source"]["expected_sha"] != retained["source"]["checked_out_sha"] or
            retained["source"]["script_sha256"] not in producer_forms):
        raise ValueError("retained Windows producer identity mismatch")
    source_head = run(["git", "rev-parse", "HEAD"], commands).stdout.strip()
    if args.expected_source_sha and args.expected_source_sha != source_head:
        raise ValueError("unexpected source HEAD")
    musl = args.musl.resolve() / "src/string/strcmp.c"
    provenance = json.loads((PRIOR / "provenance-leaf.json").read_text())
    # Reuse the canonical provenance hash instead of a second source inventory.
    expected = [row["sha256"] for row in provenance["incorporated_upstream_files"]
                if row.get("source") == "musl" and row.get("path") == "src/string/strcmp.c"]
    if len(expected) != 1 or digest(musl) != expected[0]:
        raise ValueError("musl strcmp source identity mismatch")
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    directory = prior.system_directory(kernel32)
    runtime = ctypes.CDLL(str(directory / "msvcrt.dll"), winmode=0x800)
    actual_path = prior.module_path(kernel32, runtime._handle)
    identity = prior.pe_identity(actual_path)
    identity["file_version"] = prior.file_version(actual_path, directory)
    symbol = ctypes.cast(runtime.strcmp, ctypes.c_void_p).value
    identity["export"] = "strcmp"
    identity["resolved_rva"] = symbol - runtime._handle
    if actual_path != (directory / "msvcrt.dll").resolve() or not 0 <= identity["resolved_rva"] < identity["size_of_image"]:
        raise ValueError("strcmp resolved outside selected system module")
    corpus = list(prior.corpus())
    input_bytes = b"".join(struct.pack("<I", len(s)) + s for pair in corpus for s in pair)
    corpus_path = output / "corpus.bin"
    corpus_path.write_bytes(input_bytes)
    inputs_digest = hashlib.sha256(input_bytes).hexdigest()
    captured = retained["observations"] if "observations" in retained else retained["strcmp"]
    if inputs_digest != captured["input_vector_sha256"] or len(corpus) != prior.EXPECTED_CASES:
        raise ValueError("retained Windows corpus identity mismatch")
    expected_values = [int(a > 0) - int(a < 0)
                       for a in (prior.unsigned_difference(*pair) for pair in corpus)]
    expected_bytes = b"".join(struct.pack("<i", value) for value in expected_values)
    if hashlib.sha256(expected_bytes).hexdigest() != captured["result_vector_sha256"]:
        raise ValueError("retained Windows result-vector identity mismatch")
    shim = output / "shim"
    shim.mkdir()
    (shim / "string.h").write_text("/* Header-isolated scalar implementation, same RTP.1a route. */\n")
    receipt = {"schema_version": 1, "stage": "actual-Windows-native-reference-not-Forge",
               "source_head": source_head, "os": prior.windows_identity(directory),
               "runtime": identity, "python": sys.version, "platform": platform.platform(),
               "prior_reference_sha256": digest(PRIOR / "windows-reference.json"),
               "input_vector_sha256": inputs_digest, "cases": len(corpus),
               "source_hashes": {p.name: digest(p) for p in [Path(__file__), HERE / "windows_strcmp.c", musl]},
               "sentinels": {"errno": 173, "last_error": 0x6a09e667}, "builds": []}
    try:
        receipt["compiler"] = run([args.cc, "--version"], commands).stdout
        for opt in ["-O0", "-O2"]:
            binary = output / f"windows-strcmp-{opt[1:]}.exe"
            obj = output / f"musl-{opt[1:]}.obj"
            flags = ["-std=c11", opt, "-fno-builtin", "-fno-lto", "-fno-fast-math"]
            run([args.cc, *flags, "-I", shim, "-Dstrcmp=rtp2a_musl_strcmp", "-c", musl, "-o", obj], commands)
            run([args.cc, *flags, HERE / "windows_strcmp.c", obj, "-o", binary, "-lkernel32"], commands)
            child_identity = json.loads(run([binary, "msvcrt", "identity"], commands).stdout)
            if (Path(child_identity["path"]).resolve(strict=True) != actual_path or
                    child_identity["strcmp_rva"] != identity["resolved_rva"]):
                raise ValueError("native child resolved a different strcmp module/export")
            disassembler = Path(args.cc).with_name("llvm-objdump.exe")
            if disassembler.is_file():
                assembly = run([disassembler, "-d", binary], commands).stdout
                (output / f"windows-strcmp-{opt[1:]}.disassembly.txt").write_text(assembly)
            build = {"optimization": opt, "flags": flags, "binary_sha256": digest(binary),
                     "object_sha256": digest(obj), "child_identity": child_identity, "variants": []}
            for target in ["msvcrt", "musl", "normalized", "staged-negative"]:
                values_path = output / f"{opt[1:]}-{target}.bin"
                result = run([binary, target, "corpus", corpus_path, values_path], commands)
                summary = json.loads(result.stdout)
                values_bytes = values_path.read_bytes()
                if len(values_bytes) != len(corpus) * 4 or summary["cases"] != len(corpus):
                    raise ValueError("incomplete captured return vector")
                values = list(struct.unpack(f"<{len(corpus)}i", values_bytes))
                summary.update({"name": target, "result_vector_sha256": digest(values_path),
                                "exact_mismatches": sum(a != b for a, b in zip(values, expected_values)),
                                "sign_mismatches": sum((int(a > 0) - int(a < 0)) != b for a, b in zip(values, expected_values)),
                                "boundary": []})
                cases = [(kind, a, b) for kind in [0, 1] for a in [0, 1, 7, 31] for b in [0, 3, 15, 63]]
                cases += [(kind, 0, 0) for kind in range(2, 10)]
                for kind, left_gap, right_gap in cases:
                    result = run([binary, target, "boundary", kind, left_gap, right_gap], commands, check=False)
                    observation = {"kind": kind, "left_gap": left_gap, "right_gap": right_gap,
                                   "domain": "valid-string" if kind < 5 else "invalid-input-characterization",
                                   "returncode": result.returncode,
                                   "termination_code_hex": f"0x{result.returncode & 0xffffffff:08x}"}
                    if result.returncode == 0:
                        observation.update(json.loads(result.stdout))
                        expected_value = -254 if kind == 1 else (120 if kind == 4 else 0)
                        if kind < 5:
                            observed_sign = (observation["value"] > 0) - (observation["value"] < 0)
                            expected_sign = (expected_value > 0) - (expected_value < 0)
                            if observed_sign != expected_sign:
                                raise ValueError(f"valid boundary result differs: {observation}")
                            if target in ["normalized", "staged-negative"] and observation["value"] != expected_sign:
                                raise ValueError("normalized boundary value differs")
                            if target == "musl" and observation["value"] != expected_value:
                                raise ValueError("raw scalar boundary value differs")
                    elif kind < 5 or result.returncode & 0xffffffff != 0xc0000005:
                        raise ValueError(f"unexpected boundary process outcome: {observation}")
                    summary["boundary"].append(observation)
                build["variants"].append(summary)
            variants = {row["name"]: row for row in build["variants"]}
            if variants["musl"]["exact_mismatches"] == 0 or variants["musl"]["sign_mismatches"]:
                raise ValueError("raw/sign negative control did not distinguish the retained profile")
            if variants["normalized"]["exact_mismatches"]:
                raise ValueError("explicit normalization differs from retained profile")
            for kind in [5, 9]:
                direct = next(row for row in variants["normalized"]["boundary"] if row["kind"] == kind)
                staged = next(row for row in variants["staged-negative"]["boundary"] if row["kind"] == kind)
                if direct["returncode"] != 0 or staged["termination_code_hex"] != "0xc0000005":
                    raise ValueError("staging negative control did not expose additional reads")
            build["negative_controls"] = {"raw_vs_exact": "detected", "sign_vs_exact": "detected",
                                          "additional_staging_reads": "detected-on-two-invalid-input-cases"}
            receipt["builds"].append(build)
        if digest(actual_path) != identity["sha256"]:
            raise ValueError("system runtime changed during capture")
        receipt["limitations"] = ["Invalid strings characterize this implementation, not the C contract.",
                                    "No instruction-level access trace; guard outcomes constrain only faulting accesses.",
                                    "Host pointers are owned by the harness, not borrowed from a Forge address space."]
        (output / "windows-strcmp.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print("RTP2A_WINDOWS_STRCMP_JSON=" + json.dumps(receipt, separators=(",", ":")))
    finally:
        (output / "commands.json").write_text(json.dumps(commands, indent=2) + "\n")


if __name__ == "__main__":
    main()
