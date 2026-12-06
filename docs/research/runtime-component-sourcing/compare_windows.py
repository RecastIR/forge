#!/usr/bin/env python3
"""Compare existing hash-verified Linux leaf artifacts with the Windows receipt.

No Windows DLL or guest provider is executed here. The captured Windows vector
digest must first match an independently generated normalized unsigned-byte
sequence for the identical ordered input corpus. Only then is that sequence
used for exact per-case comparison. Normalization is an experimental result
adapter, not a production change or a new Windows execution.
"""

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import platform
import struct
import sys

from windows_reference import EXPECTED_CASES, corpus, observe, unsigned_difference


def digest(data):
    return hashlib.sha256(data).hexdigest()


def normalize(value):
    return (value > 0) - (value < 0)


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--windows-reference", dest="windows", type=Path,
                        default=here / "windows-reference.json")
    parser.add_argument("--leaf-evidence", type=Path, default=here / "leaf-evidence.json")
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        parser.error("the existing native ELF artifacts require Linux x86_64")
    if args.output.exists():
        parser.error("choose a new output receipt; existing evidence is not overwritten")

    reference = json.loads(args.windows.read_text())
    leaf_evidence = json.loads(args.leaf_evidence.read_text())
    if reference["status"] != "passed" or reference["observations"]["cases"] != EXPECTED_CASES:
        raise ValueError("reference is not a complete successful capture")
    source = reference["source"]
    if source["expected_sha"] != source["checked_out_sha"]:
        raise ValueError("reference checkout did not match its requested commit")
    local_script = (here / "windows_reference.py").read_bytes()
    source_hashes = {"local_bytes": digest(local_script)}
    if b"\r" not in local_script:
        source_hashes["crlf_checkout_of_local_lf_source"] = digest(local_script.replace(b"\n", b"\r\n"))
    matching_forms = [name for name, value in source_hashes.items() if value == source["script_sha256"]]
    if not matching_forms:
        raise ValueError("Windows producer script differs from local source, including declared CRLF checkout form")

    expected = []
    input_hash = hashlib.sha256()
    output_hash = hashlib.sha256()
    for left, right in corpus():
        for value in (left, right):
            input_hash.update(struct.pack("<I", len(value)))
            input_hash.update(value)
        value = normalize(unsigned_difference(left, right))
        expected.append(value)
        output_hash.update(struct.pack("<i", value))
    if len(expected) != EXPECTED_CASES:
        raise ValueError("local comparison corpus has the wrong case count")
    captured = reference["observations"]
    if input_hash.hexdigest() != captured["input_vector_sha256"]:
        raise ValueError("local and Windows input corpus/order differ")
    if output_hash.hexdigest() != captured["result_vector_sha256"]:
        raise ValueError("Windows return vector is not the reconstructed sign-normalized sequence")

    artifacts = args.artifacts.resolve()
    verified = {}
    for name in ["musl", "reactos_unsigned", "reactos_signed"]:
        path = artifacts / f"{name}.so"
        actual_hash = digest(path.read_bytes())
        if actual_hash != leaf_evidence["variants"][name]["native_elf_sha256"]:
            raise ValueError(f"native artifact identity mismatch: {name}")
        verified[name] = {"path": str(path), "sha256": actual_hash}

    # No native artifact is loaded until every source/reference/artifact check passes.
    variants = {}
    for name, identity in verified.items():
        library = ctypes.CDLL(identity["path"])
        compare = library.rtp_compare
        compare.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        compare.restype = ctypes.c_int32
        index = raw_mismatches = normalized_mismatches = 0

        def measure(left, right):
            nonlocal index, raw_mismatches, normalized_mismatches
            actual = compare(left, right)
            if index < EXPECTED_CASES:
                raw_mismatches += actual != expected[index]
                normalized_mismatches += normalize(actual) != expected[index]
            index += 1
            return actual

        raw = observe(measure)
        normalized = observe(lambda left, right: normalize(compare(left, right)))
        if raw["input_vector_sha256"] != captured["input_vector_sha256"]:
            raise ValueError("observer input sequence differs from verified reference")
        if index != EXPECTED_CASES + len(raw["representative_values"]):
            raise ValueError("unexpected comparator invocation count")
        variants[name] = {
            "artifact": identity,
            "raw": raw,
            "sign_normalized": normalized,
            "raw_exact_mismatches_with_windows": raw_mismatches,
            "normalized_exact_mismatches_with_windows": normalized_mismatches,
            "raw_vector_matches_windows": raw["result_vector_sha256"] == captured["result_vector_sha256"],
            "normalized_vector_matches_windows": normalized["result_vector_sha256"] == captured["result_vector_sha256"],
        }

    receipt = {
        "schema_version": 1, "probe": "RTP.1a source-to-Windows vector comparison", "status": "passed",
        "producer": {"script": str(Path(__file__).resolve()), "script_sha256": digest(Path(__file__).read_bytes()),
                     "command": [sys.executable, *sys.argv], "python": platform.python_version(),
                     "platform": platform.platform()},
        "reference": {"path": str(args.windows.resolve()), "sha256": digest(args.windows.read_bytes()),
                      "run_id": reference["workflow"]["run_id"], "source_commit": source["checked_out_sha"],
                      "script_byte_forms": source_hashes, "matched_script_byte_forms": matching_forms,
                      "line_ending_rule": "Exact bytes or the explicitly recorded LF-to-CRLF checkout representation; original receipt preserved"},
        "leaf_evidence": {"path": str(args.leaf_evidence.resolve()), "sha256": digest(args.leaf_evidence.read_bytes())},
        "reference_reconstruction": {"cases": len(expected), "input_vector_sha256": input_hash.hexdigest(),
                                     "result_vector_sha256": output_hash.hexdigest(),
                                     "rule": "sign of first unequal unsigned-byte difference",
                                     "captured_windows_vector_digest_matches": True},
        "variants": variants,
        "limits": ["Native ELF functions executed on Linux host buffers only",
                   "No provider DLL executed on Windows or through Forge",
                   "Per-case Windows sequence reconstructed only after exact captured-vector digest equality",
                   "Normalization is a tested result adapter, not a committed production replacement",
                   "Return-value corpus only; no guest faults, errno, last error, Darwin or concurrent-memory qualification"],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        stream.write(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({name: {key: value for key, value in row.items()
                            if key.endswith("with_windows") or key.endswith("matches_windows")}
                      for name, row in variants.items()}, indent=2))


if __name__ == "__main__":
    main()
