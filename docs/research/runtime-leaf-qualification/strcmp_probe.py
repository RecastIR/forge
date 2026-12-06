#!/usr/bin/env python3
"""RTP.2a host-only strcmp qualification; explicit, pre-acquired musl input.

Linux and Darwin host execution are distinct receipt stages. This script neither
executes Forge nor treats the independent PE body as an admitted DLL provider.
No network requests, implicit dependencies, production changes or guest pointers.
"""

import argparse
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys


HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "runtime-component-sourcing"
ROOT = HERE.parents[2]
VARIANTS = ["musl_raw", "musl_normalized", "host_raw", "host_normalized", "staged_normalized"]
SENTINEL = 12345


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sign(value):
    return (value > 0) - (value < 0)


def reference_inputs():
    producer = PRIOR / "windows_reference.py"
    spec = importlib.util.spec_from_file_location("rtp1a_windows", producer)
    prior = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    reference_path = PRIOR / "windows-reference.json"
    reference = json.loads(reference_path.read_text())
    source = reference["source"]
    if reference["status"] != "passed" or source["expected_sha"] != source["checked_out_sha"]:
        raise ValueError("Windows reference capture/producer identity is incomplete")
    raw = producer.read_bytes()
    forms = {"local": hashlib.sha256(raw).hexdigest()}
    if b"\r" not in raw:
        forms["explicit_lf_to_crlf"] = hashlib.sha256(raw.replace(b"\n", b"\r\n")).hexdigest()
    if source["script_sha256"] not in forms.values():
        raise ValueError("RTP.1a producer identity mismatch")
    inputs = list(prior.corpus())
    input_digest = hashlib.sha256()
    expected_digest = hashlib.sha256()
    expected = []
    for left, right in inputs:
        for value in (left, right):
            input_digest.update(struct.pack("<I", len(value)))
            input_digest.update(value)
        value = sign(prior.unsigned_difference(left, right))
        expected.append(value)
        expected_digest.update(struct.pack("<i", value))
    captured = reference["observations"]
    if len(inputs) != prior.EXPECTED_CASES or len(inputs) != captured["cases"]:
        raise ValueError("incomplete corpus")
    if input_digest.hexdigest() != captured["input_vector_sha256"]:
        raise ValueError("input corpus identity mismatch")
    if expected_digest.hexdigest() != captured["result_vector_sha256"]:
        raise ValueError("reconstructed vector differs from captured Windows results")
    identity = {
        "receipt": str(reference_path.relative_to(ROOT)), "receipt_sha256": sha(reference_path),
        "source_commit": source["checked_out_sha"], "producer_script_forms": forms,
        "captured_script_sha256": source["script_sha256"], "cases": len(inputs),
        "input_vector_sha256": input_digest.hexdigest(),
        "result_vector_sha256": expected_digest.hexdigest(),
        "reconstruction_rule": "Sign of first unequal unsigned-byte subtraction; used only after full captured result-vector digest equality",
        "runtime": reference["runtime"],
    }
    return inputs, expected, identity


def compare_vectors(library_path, inputs, expected):
    library = ctypes.CDLL(str(library_path))
    library.rtp_initialize.restype = ctypes.c_int
    if library.rtp_initialize():
        raise ValueError("dynamic host strcmp resolution failed")
    call = library.rtp_call
    call.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
    call.restype = ctypes.c_int32
    library.rtp_host_image.restype = ctypes.c_char_p
    native_path = library.rtp_host_image().decode()
    native_identity = {"resolved_image": native_path, "dispatch": "dlsym(RTLD_DEFAULT, strcmp), indirect function-pointer call"}
    if Path(native_path).is_file():
        native_identity["sha256"] = sha(native_path)
    else:
        native_identity["file_hash_unavailable"] = "Resolved image is not an ordinary readable file (for example Darwin shared cache)"
    observations = {}
    for variant, name in enumerate(VARIANTS):
        raw_digest = hashlib.sha256()
        normalized_digest = hashlib.sha256()
        exact_mismatches = sign_mismatches = errno_changes = 0
        examples = []
        for (left, right), want in zip(inputs, expected):
            a = ctypes.create_string_buffer(left)
            b = ctypes.create_string_buffer(right)
            error = ctypes.c_int()
            actual = call(variant, a, b, ctypes.byref(error))
            exact_mismatches += actual != want
            sign_mismatches += sign(actual) != want
            errno_changes += error.value != SENTINEL
            raw_digest.update(struct.pack("<i", actual))
            normalized_digest.update(struct.pack("<i", sign(actual)))
            if actual != want and len(examples) < 4:
                examples.append({"left_hex": left.hex(), "right_hex": right.hex(),
                                 "actual": actual, "windows": want})
        if sign_mismatches or errno_changes:
            raise ValueError(f"unexpected sign/error-state difference: {name}")
        if name.endswith("normalized") and exact_mismatches:
            raise ValueError(f"normalized implementation mismatch: {name}")
        observations[name] = {
            "cases": len(inputs), "exact_mismatches_with_windows": exact_mismatches,
            "sign_mismatches_with_windows": sign_mismatches,
            "result_vector_sha256": raw_digest.hexdigest(),
            "sign_normalized_vector_sha256": normalized_digest.hexdigest(),
            "errno_sentinel": SENTINEL, "errno_changes": errno_changes,
            "exact_mismatch_examples": examples,
        }
    if observations["musl_raw"]["exact_mismatches_with_windows"] != 64797:
        raise ValueError("raw-musl negative control changed from captured RTP.1a result")
    return observations, native_identity


def validate_guards(rows):
    if len(rows) != 435:
        raise ValueError(f"incomplete guard corpus: {len(rows)}, expected 435")
    groups = {}
    for row in rows:
        name = row["variant"]
        group = groups.setdefault(name, {"valid_returned": 0, "invalid_returned": 0,
                                        "invalid_signals": {}, "errno_changes": 0})
        valid = row["input_domain"] == "valid_c_strings"
        if row["outcome"] == "returned":
            group["valid_returned" if valid else "invalid_returned"] += 1
            if sign(row["result"]) != sign(row["unsigned_difference"]):
                raise ValueError("unexpected guard equality")
            if name == "musl_raw" and row["result"] != row["unsigned_difference"]:
                raise ValueError("musl guard raw-value mismatch")
            if name.endswith("normalized") and row["result"] != sign(row["unsigned_difference"]):
                raise ValueError("normalized guard-value mismatch")
            group["errno_changes"] += row["errno_after"] != SENTINEL
        elif row["outcome"] == "signal":
            if valid:
                raise ValueError("valid boundary case faulted")
            key = str(row["signal"])
            group["invalid_signals"][key] = group["invalid_signals"].get(key, 0) + 1
        else:
            raise ValueError("unknown guard observation")
    for name, group in groups.items():
        if group["valid_returned"] != 83 or group["errno_changes"]:
            raise ValueError(f"incomplete or unexpected guard observations: {name}")
    negative = {}
    for case in ["difference_at_guard", "difference_before_later_guard"]:
        selected = {row["variant"]: row for row in rows if row["case"] == case}
        if selected["musl_normalized"]["outcome"] != "returned":
            raise ValueError("incremental negative-control baseline did not return")
        if selected["staged_normalized"]["outcome"] != "signal":
            raise ValueError("full-string staging did not expose its additional read")
        negative[case] = {"incremental": selected["musl_normalized"],
                          "full_string_staging": selected["staged_normalized"],
                          "scope": "Deliberately invalid C strings; demonstrates different access/fault effects, not a universal Windows obligation"}
    return groups, negative


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--musl", type=Path, required=True)
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--toolchain", type=Path)
    parser.add_argument("--objdump", type=Path, help="Explicit disassembler; failures are fatal")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    if platform.system() not in {"Linux", "Darwin"}:
        parser.error("host probe supports Linux/Darwin POSIX child isolation")
    source = args.musl.resolve() / "src/string/strcmp.c"
    provenance_path = PRIOR / "provenance-leaf.json"
    provenance = json.loads(provenance_path.read_text())
    row = next(item for item in provenance["incorporated_upstream_files"]
               if item["source"] == "musl" and item["path"] == "src/string/strcmp.c")
    if sha(source) != row["sha256"]:
        raise ValueError("musl source differs from authoritative RTP.1a pin")
    inputs, expected, reference = reference_inputs()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    headers = output / "headers"
    headers.mkdir()
    (headers / "string.h").write_text("/* Original probe declaration. */\nint strcmp(const char *, const char *);\n")
    commands = []

    def run(argv, destination=None):
        argv = list(map(str, argv))
        result = subprocess.run(argv, capture_output=True, text=True, timeout=180)
        commands.append({"argv": argv, "exit": result.returncode,
                         "stdout": result.stdout, "stderr": result.stderr})
        (output / "commands.json").write_text(json.dumps(commands, indent=2) + "\n")
        if destination:
            (output / destination).write_text(result.stdout)
        if result.returncode:
            raise RuntimeError(f"command failed ({result.returncode}): {argv!r}; see commands.json")
        return result.stdout

    compiler = run([args.cc, "--version"]).splitlines()[0]
    receipt = {
        "schema_version": 1, "probe": "RTP.2a strcmp host/source qualification", "status": "passed",
        "stage": f"{platform.system()} {platform.machine()} host-owned harness execution",
        "source_commit": run(["git", "-C", ROOT, "rev-parse", "HEAD"]).strip(),
        "environment": {"system": platform.system(), "machine": platform.machine(),
                        "release": platform.release(), "platform": platform.platform(),
                        "python": platform.python_version(), "compiler": compiler},
        "source": {"provenance_record": str(provenance_path.relative_to(ROOT)),
                   "provenance_sha256": sha(provenance_path),
                   "upstream_path": row["path"], "sha256": sha(source),
                   "implementation_edits": [],
                   "build_configuration": "Header-isolated scalar source, renamed by -Dstrcmp=rtp_musl_strcmp, -fno-builtin, no LTO"},
        "harnesses": {path.name: sha(path) for path in [Path(__file__), HERE / "strcmp_native.c", HERE / "strcmp_guest.c"]},
        "reference": reference, "builds": {},
        "limits": ["Host-owned buffers and anonymous mappings only; no guest VA/native casts",
                   "Host errno is measured, not Forge guest errno or Windows last error",
                   "Guard observations do not reveal same-page widened reads or exact instruction access ordering",
                   "Faulting nonterminated inputs are deliberate invalid-input characterization",
                   "No Forge integrated execution or DLL-provider qualification by this script",
                   "Optional PE fixture is an ordinary independent executable, not a disguised provider DLL"],
    }
    sdk_flags = []
    if platform.system() == "Darwin":
        sdk_path = run(["xcrun", "--sdk", "macosx", "--show-sdk-path"]).strip()
        if not Path(sdk_path).is_dir():
            raise ValueError("xcrun did not identify an existing macOS SDK")
        sdk_flags = ["-isysroot", sdk_path]
        receipt["sdk"] = {"path": sdk_path,
                          "version": run(["xcrun", "--sdk", "macosx", "--show-sdk-version"]).strip(),
                          "build": run(["xcrun", "--sdk", "macosx", "--show-sdk-build-version"]).strip()}
    suffix = ".dylib" if platform.system() == "Darwin" else ".so"
    link_shared = "-dynamiclib" if platform.system() == "Darwin" else "-shared"
    dl = [] if platform.system() == "Darwin" else ["-ldl"]
    inspect = shutil.which("objdump")
    if args.toolchain:
        inspect = str(args.toolchain.resolve() / "bin/llvm-objdump")
    if args.objdump:
        inspect = str(args.objdump.resolve())
    receipt["instruction_inspection_tool"] = ({"path": inspect, "version": run([inspect, "--version"])}
                                              if inspect else {"status": "not available"})
    for optimization in ["O0", "O2"]:
        obj = output / f"musl-{optimization}.o"
        shared = output / f"strcmp-{optimization}{suffix}"
        executable = output / f"strcmp-{optimization}"
        flags = [f"-{optimization}", "-fno-builtin", "-fno-lto", "-fPIC", *sdk_flags]
        run([args.cc, *flags, "-nostdinc", "-I", headers, "-Dstrcmp=rtp_musl_strcmp",
             "-c", source, "-o", obj])
        run([args.cc, *flags, "-std=c11", "-Wall", "-Wextra", "-Werror", link_shared,
             HERE / "strcmp_native.c", obj, *dl, "-o", shared])
        run([args.cc, *flags, "-std=c11", "-Wall", "-Wextra", "-Werror", "-DRTP_EXECUTABLE",
             HERE / "strcmp_native.c", obj, *dl, "-o", executable])
        vectors, native = compare_vectors(shared, inputs, expected)
        rows = [json.loads(line) for line in run([executable]).splitlines()]
        guards_path = output / f"guards-{optimization}.jsonl"
        guards_path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows))
        guards, negative = validate_guards(rows)
        inspections = {}
        if inspect:
            for label, path in [("musl", obj), ("adapter", shared)]:
                text = run([inspect, "-d", path], f"{label}-{optimization}.disassembly.txt")
                inspections[label] = {"file": f"{label}-{optimization}.disassembly.txt",
                                      "sha256": hashlib.sha256(text.encode()).hexdigest(),
                                      "scope": "Probe source object or original adapter; not host-library implementation disassembly"}
        result = {"flags": flags, "vectors": vectors, "native_symbol": native,
                  "artifacts": {path.name: sha(path) for path in [obj, shared, executable]},
                  "guard_cases": len(rows), "guards": guards, "negative_controls": negative,
                  "guard_record": {"file": guards_path.name, "sha256": sha(guards_path)},
                  "instruction_inspection": inspections}
        if args.sanitize:
            sanitized = output / f"strcmp-{optimization}-sanitized"
            sanitized_obj = output / f"musl-{optimization}-sanitized.o"
            sanitizer = ["-fsanitize=address,undefined", "-fno-omit-frame-pointer"]
            run([args.cc, *flags, *sanitizer, "-nostdinc", "-I", headers,
                 "-Dstrcmp=rtp_musl_strcmp", "-c", source, "-o", sanitized_obj])
            run([args.cc, *flags, *sanitizer, "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-DRTP_EXECUTABLE", HERE / "strcmp_native.c", sanitized_obj, *dl, "-o", sanitized])
            result["sanitizer"] = {"observations": [json.loads(line) for line in run([sanitized, "--valid"]).splitlines()],
                                   "instrumentation": "musl scalar source and original host harness; host libc not instrumented",
                                   "scope": "65,536 valid byte-pair cases per variant; no guard faults or Forge execution",
                                   "ASAN_OPTIONS": os.getenv("ASAN_OPTIONS"),
                                   "UBSAN_OPTIONS": os.getenv("UBSAN_OPTIONS"),
                                   "artifact_sha256": sha(sanitized)}
        if args.toolchain:
            tool = args.toolchain.resolve() / "bin"
            guest_object = output / f"musl-windows-{optimization}.obj"
            guest = output / f"strcmp-windows-{optimization}.exe"
            clang = tool / "x86_64-w64-mingw32-clang"
            guest_flags = [f"-{optimization}", "-fno-builtin", "-fno-lto", "-fno-stack-protector"]
            run([clang, *guest_flags, "-nostdinc", "-I", headers, "-Dstrcmp=rtp_musl_strcmp",
                 "-c", source, "-o", guest_object])
            run([clang, *guest_flags, "-nostdlib", HERE / "strcmp_guest.c", guest_object,
                 "-Wl,-entry,entry", "-Wl,--subsystem,console", "-Wl,--no-insert-timestamp",
                 "-lkernel32", "-o", guest])
            details = run([tool / "llvm-readobj", "--file-headers", "--coff-imports", "--coff-exports", guest],
                          f"windows-{optimization}-inspection.txt")
            disassembly = run([tool / "llvm-objdump", "-d", guest], f"windows-{optimization}-disassembly.txt")
            result["windows_body_fixture"] = {"file": guest.name, "sha256": sha(guest),
                "object_sha256": sha(guest_object), "producer": run([clang, "--version"]).splitlines()[0],
                "flags": guest_flags, "inspection": details, "disassembly_sha256": hashlib.sha256(disassembly.encode()).hexdigest(),
                "stage": "cross-built and inspected only", "expected_exit": 42,
                "contract": "Independent PE executable embeds exact musl scalar body and calls kernel32 ExitProcess; no provider/DLL admission"}
        receipt["builds"][optimization] = result
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print("RTP2A_STRCMP_JSON=" + json.dumps(receipt, separators=(",", ":")))


if __name__ == "__main__":
    main()
