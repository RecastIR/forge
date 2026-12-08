#!/usr/bin/env python3
"""Bounded CPU.3a/CPU.3c capture using the existing pair harness and comparator."""

import argparse
import copy
import ctypes
from datetime import datetime, timezone
import itertools
import json
import math
import os
from pathlib import Path
import platform
import re
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent), str(ROOT / "tests/integration"),
               str(ROOT / "tests/differential")]
from evidence_revisions import History, MissingEvidence, sha256
from native_inputs import verified_variants
from pe_layout import Layout
from comparison import Observation, differences
from manifests import unique_keys

BASELINE = "34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f"
MASK = (1 << 64) - 1
SOURCE_SCOPE = ("compiler", "runtime", "cmake", "tests", "cli",
                "CMakeLists.txt", "CMakePresets.json", "conanfile.py", "conan.lock")
PRODUCERS = ["docs/research/guest-instruction-qualification/pilot.py",
             "docs/research/guest-instruction-qualification/pilot.s",
             "docs/research/evidence_revisions.py", "tests/integration/native_inputs.py",
             "tests/integration/pe_layout.py", "tests/differential/comparison.py",
             "tests/differential/manifests.py",
             "tests/support/native_harness.cpp", "tools/host_evidence.py"]
EDGES = [0, 1, 0x7f, 0x80, 0xff, 0x80000000, 0x8000000000000000, MASK]
FUNCTIONS = {
    "cpuq_add8": ("arithmetic-flags", 0x8d5, "result8, OF and LAHF including fixed bits"),
    "cpuq_alias8": ("partial-register", 0, "entire RAX after AH write"),
    "cpuq_alias16": ("partial-register", 0, "entire RAX after AX write"),
    "cpuq_alias32": ("partial-register", 0, "entire RAX after EAX write"),
    "cpuq_shift32": ("shift-boundaries", 0xc5, "result32, CF/PF/ZF/SF; no AF/OF claim"),
    "cpuq_sequence": ("flag-sequence", 1, "CMP carry through MOV/LEA to JB and selected RAX"),
    "cpuq_memory": ("memory-readback", 0, "all eight slot bytes after a two-byte store, through RAX"),
}

# CPU.3c's independent handoff is deliberately restricted to the seven reviewed
# original bodies. Their source and body-set fingerprints are not observation
# evidence. They establish the narrow, position-independent context relation:
# registers, private stack, and branches wholly within the selected function.
INDEPENDENT_SOURCE_SHA256 = "8e8d352da0d3e1c90ada27b956c84d7dc9b7a3fd382e82d07e42062cf667a5fe"
INDEPENDENT_BODIES_SHA256 = "91f4a35af03015b2310912eb0cac6f22073499b91b3347900818e4b7ad5aaf73"
INDEPENDENT_PRODUCERS = PRODUCERS + ["docs/research/guest-instruction-qualification/execution_evidence.py",
                                   "docs/research/guest-instruction-qualification/applicability.py"]
INDEPENDENT_PROFILE = {
    "name": "cpu3c-original-register-stack-leaves-v1",
    "arguments": "Windows x64 RCX/RDX u64 pair; exact RAX scalar projection",
    "memory": "private stack with Win64 entry alignment, shadow space and protected return",
    "context_relation": "reviewed identical position-independent bodies; only registers, local stack and intrafunction branch",
    "dependencies": "no imports, relocations, TLS, DLL entry point or external/image-relative memory",
    "comparison": "exact-u64-and-complete-stream; no result masks",
    "scope": "selected function execution; no executable startup or full architectural snapshot",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def parity(value):
    return int((value & 255).bit_count() % 2 == 0)


def expected(name, a, b):
    if name == "cpuq_add8":
        left, right = a & 255, b & 255
        result = (left + right) & 255
        flags = (int(left + right > 255) | (parity(result) << 2) |
                 (int((left & 15) + (right & 15) > 15) << 4) |
                 (int(result == 0) << 6) | (int(result >= 128) << 7) | 2)
        overflow = int((left < 128) == (right < 128) and (result < 128) != (left < 128))
        return (result << 16) | (flags << 8) | overflow
    if name == "cpuq_alias8":
        return (a & ~(255 << 8)) | ((b & 255) << 8)
    if name == "cpuq_alias16":
        return (a & ~65535) | (b & 65535)
    if name == "cpuq_alias32":
        return b & 0xffffffff
    if name == "cpuq_shift32":
        count, value = b & 31, a & 0xffffffff
        result = value >> count
        carry = (value >> (count - 1)) & 1 if count else 0
        pf, zf, sf = (parity(result), int(result == 0), (result >> 31) & 1) if count else (1, 1, 0)
        return result | (carry << 32) | (pf << 40) | (zf << 48) | (sf << 56)
    if name == "cpuq_sequence":
        return (a + 17) & MASK if a < b else b
    if name == "cpuq_memory":
        return (a & ~(65535 << 16)) | ((b & 65535) << 16)
    raise ValueError(f"unknown probe {name}")


def catalog():
    records = []
    for name, (family, flags, observes) in FUNCTIONS.items():
        vectors = list(itertools.product(EDGES, repeat=2))
        if name == "cpuq_shift32":
            vectors = list(itertools.product(EDGES, [0, 1, 2, 31, 32, 33, 63, 64, 65, 255]))
        records.append({"name": name, "family": family, "observes": observes,
                        "architectural_flags_observed": hex(flags),
                        "comparison": "exact-u64-and-complete-stream; no result masks",
                        "inputs": [[hex(a), hex(b)] for a, b in vectors],
                        "expected": [hex(expected(name, a, b)) for a, b in vectors]})
    return records


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def raw_expected(case):
    return "".join(f"{int(value, 16):x}\n" for value in case["expected"])


def stdin_for(case):
    return "".join(f"{int(a, 16):x} {int(b, 16):x}\n" for a, b in case["inputs"])


def validate_run(case, row):
    require(row.get("status") == "completed", "incomplete or skipped execution")
    require(row.get("case_sha256") == sha256(canonical(case)), "stale input/case identity")
    observed = Observation(row["exit_code"], row["stdout"].encode(), row["stderr"].encode())
    wanted = Observation(0, raw_expected(case).encode(), b"")
    require(not differences(wanted, observed), f"semantic/stream mismatch: {differences(wanted, observed)}")
    require(row.get("observations") == len(case["inputs"]), "incomplete observation count")


def validate_receipt(receipt, check_sources=True, allow_dirty=False):
    require(receipt.get("schema") == "forge.cpu3a-pilot.v1", "wrong research receipt schema")
    require(receipt.get("status") == "completed", "capture did not complete")
    require(receipt.get("audited_baseline") == BASELINE, "wrong audited baseline")
    require(receipt.get("catalog") == catalog(), "case definitions or definedness mask changed")
    require(receipt.get("catalog_sha256") == sha256(canonical(catalog())), "stale catalog digest")
    require(receipt.get("producer_sha256") == sha256(canonical(receipt.get("source_files"))),
            "stale producer identity")
    require(receipt.get("reference_identity_sha256") == sha256(canonical(receipt.get("reference_identity"))),
            "stale reference identity")
    require(set(receipt.get("source_files", {})) == set(PRODUCERS), "incomplete source inventory")
    require(receipt.get("committed_source") is True or allow_dirty,
            "retained qualification requires committed producer sources")
    if receipt.get("committed_source"):
        require(receipt.get("dirty_source_files") == [], "committed receipt has dirty sources")
    require(set(receipt.get("production_source_objects", {})) == set(SOURCE_SCOPE),
            "incomplete production source scope")
    if check_sources:
        history = History(ROOT)
        revision = history.commit(receipt["source_revision"])
        require(history.is_ancestor(BASELINE, revision), "capture does not descend from audited baseline")
        require(all(history.object_id(revision, name) == identity
                    for name, identity in receipt["production_source_objects"].items()),
                "production source identity mismatch")
        if receipt.get("committed_source"):
            require(all(sha256(history.read(revision, name)) == digest
                        for name, digest in receipt["source_files"].items()), "source revision mismatch")
    require(set(receipt.get("code", {})) == set(FUNCTIONS), "incomplete encoded-byte identity")
    for identity in receipt["code"].values():
        data = bytes.fromhex(identity["hex"])
        require(data and identity["sha256"] == sha256(data), "instruction-byte identity mismatch")
    if "container_profile" in receipt:
        require(receipt["container_profile"] == "exe-forge-dll-reference" and
                receipt["mode"] in ("darwin", "windows-reference"), "unknown pilot container profile")
        other = "reference_image_sha256" if receipt["mode"] == "darwin" else "forge_image_sha256"
        require(all(isinstance(receipt.get(field), str) and
                    re.fullmatch(r"[0-9a-f]{64}", receipt[field])
                    for field in ("image_sha256", other)), "missing paired-container image identity")
        if receipt["mode"] == "darwin":
            reference_code = receipt.get("reference_code", {})
            require(set(reference_code) == set(FUNCTIONS), "incomplete reference DLL byte identity")
            require(all(reference_code[name]["hex"] == receipt["code"][name]["hex"] and
                        reference_code[name]["sha256"] == receipt["code"][name]["sha256"]
                        for name in FUNCTIONS), "EXE/DLL instruction-byte mismatch")
    runs = receipt.get("runs", {})
    require(receipt.get("mode") in ("linux-reference", "windows-reference", "darwin"), "unknown execution mode")
    required = {"linux-reference": ["native-linux-x64"], "windows-reference": ["native-windows-x64"],
                "darwin": ["forge-baseline", "forge-o2", "unicorn"]}[receipt["mode"]]
    require(set(runs) == set(required), "missing or extra execution configuration")
    if receipt["mode"] == "darwin":
        producer = receipt.get("forge_producer", {})
        require(producer.get("revision") == receipt["source_revision"] and
                producer.get("role") == "dev" and producer.get("llvm_version") == "23.1.5" and
                producer.get("products", {}).get("forge", {}).get("sha256") == receipt.get("forge_sha256"),
                "Forge producer binding mismatch")
        require(receipt.get("forge_producer_sha256") == sha256((json.dumps(producer, indent=2) + "\n").encode()),
                "Forge producer receipt identity mismatch")
    expected_reference = {"linux-reference": "native-linux-x64",
                          "windows-reference": "native-windows-x64",
                          "darwin": "unicorn-and-independent-formulas"}[receipt["mode"]]
    require(receipt["reference_identity"].get("backend") == expected_reference, "wrong reference backend")
    for backend in required:
        if runs[backend].get("status") == "unavailable":
            require(backend == "unicorn" and receipt["mode"] == "darwin",
                    "required execution was unavailable")
            continue
        require(set(runs[backend]) == set(FUNCTIONS), "missing or extra executed probe")
        for case in receipt["catalog"]:
            validate_run(case, runs[backend][case["name"]])


def negative_controls(receipt, allow_dirty=False):
    mutations = {
        "incorrect-arithmetic-result": lambda r: corrupt(r, "cpuq_add8", 1 << 16),
        "incorrect-defined-flag": lambda r: corrupt(r, "cpuq_add8", 1 << 8),
        "incorrect-register-preservation": lambda r: corrupt(r, "cpuq_alias8", 1 << 63),
        "incorrect-memory-readback": lambda r: corrupt(r, "cpuq_memory", 1 << 16),
        "incorrect-definedness-mask": lambda r: r["catalog"][0].update(architectural_flags_observed="0x0"),
        "incomplete-execution": lambda r: r["runs"][first_backend(r)].pop("cpuq_sequence"),
        "skipped-execution": lambda r: r["runs"][first_backend(r)]["cpuq_add8"].update(status="skipped"),
        "stale-input-evidence": lambda r: r["runs"][first_backend(r)]["cpuq_add8"].update(case_sha256="0" * 64),
        "stale-reference-evidence": lambda r: r["reference_identity"].update(version="stale-version"),
        "stale-producer-evidence": lambda r: r["source_files"].update({PRODUCERS[0]: "0" * 64}),
    }
    records = []
    for name, mutate in mutations.items():
        altered = copy.deepcopy(receipt)
        mutate(altered)
        try:
            validate_receipt(altered, check_sources=False, allow_dirty=allow_dirty)
        except ValueError as error:
            records.append({"name": name, "status": "rejected", "reason": str(error)})
        else:
            raise ValueError(f"negative control falsely passed: {name}")
    return records


def first_backend(receipt):
    return next(name for name, rows in receipt["runs"].items() if rows.get("status") != "unavailable")


def corrupt(receipt, name, bit):
    row = receipt["runs"][first_backend(receipt)][name]
    values = row["stdout"].splitlines()
    values[0] = f"{int(values[0], 16) ^ bit:x}"
    row["stdout"] = "\n".join(values) + "\n"


def capture(args):
    started = time.monotonic()
    output = args.output.resolve()
    require(not output.exists(), "capture output must be fresh")
    output.mkdir(parents=True)
    receipt = {"schema": "forge.cpu3a-pilot.v1", "audited_baseline": BASELINE,
               "mode": args.mode, "status": "incomplete", "commands": [], "runs": {},
               "started_utc": datetime.now(timezone.utc).isoformat(),
               "host": {"system": platform.system(), "release": platform.release(),
                        "version": platform.version(), "machine": platform.machine(),
                        "processor": platform.processor(), "python": platform.python_version()},
               "catalog": catalog(), "catalog_sha256": sha256(canonical(catalog())),
               "execution_limit_seconds": 45, "random_seed": None,
               "limits": "scalar return projections; no full GPR, write-set, DF, fault or transition claim",
               "commands_scope": "research capture only; existing differential and regression gate unchanged"}

    def run(label, command, input_text=None):
        begin = time.monotonic()
        argv = [str(item) for item in command]
        entry = {"label": label, "argv": argv, "stdin": input_text}
        receipt["commands"].append(entry)
        try:
            result = subprocess.run(argv, input=None if input_text is None else input_text.encode(),
                                    capture_output=True, timeout=45, check=False, cwd=ROOT)
            stdout, stderr = result.stdout.decode("utf-8"), result.stderr.decode("utf-8")
            entry.update(exit_code=result.returncode, stdout=stdout, stderr=stderr)
            require(result.returncode == 0, f"{label} failed: {stderr}")
            return stdout
        except subprocess.TimeoutExpired as error:
            entry.update(status="timeout", stdout=(error.stdout or b"").decode(errors="replace"),
                         stderr=(error.stderr or b"").decode(errors="replace"))
            raise
        finally:
            entry["elapsed_seconds"] = time.monotonic() - begin

    def observe(backend, case, command):
        begin = time.monotonic()
        text = run(f"{backend}/{case['name']}", command, stdin_for(case))
        command_row = receipt["commands"][-1]
        row = {"status": "completed", "case_sha256": sha256(canonical(case)),
               "observations": len(text.splitlines()), "exit_code": command_row["exit_code"],
               "stdout": text, "stderr": command_row["stderr"],
               "elapsed_seconds": time.monotonic() - begin}
        receipt["runs"].setdefault(backend, {})[case["name"]] = row
        validate_run(case, row)

    try:
        history = History(ROOT)
        receipt["source_revision"] = history.commit("HEAD")
        require(receipt["source_revision"] == args.expected_revision, "checkout revision mismatch")
        require(history.is_ancestor(BASELINE, args.expected_revision), "capture does not descend from baseline")
        clean = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", *SOURCE_SCOPE], cwd=ROOT, check=False)
        require(clean.returncode == 0, "production source scope differs from the recorded commit")
        receipt["production_source_objects"] = {name: history.object_id(args.expected_revision, name)
                                                for name in SOURCE_SCOPE}
        require(all(receipt["production_source_objects"].values()), "production source scope missing")
        receipt["source_files"] = {name: sha256((ROOT / name).read_bytes()) for name in PRODUCERS}
        receipt["producer_sha256"] = sha256(canonical(receipt["source_files"]))
        changed = [name for name, digest in receipt["source_files"].items()
                   if history.object_id(args.expected_revision, name) is None or
                   sha256(history.read(args.expected_revision, name)) != digest]
        receipt["committed_source"] = not changed
        receipt["dirty_source_files"] = changed
        require(not changed or args.allow_dirty, "commit probe sources before qualification")
        receipt["code"] = {}
        if args.mode == "linux-reference":
            require(platform.system() == "Linux" and platform.machine() == "x86_64", "requires Linux x64")
            receipt["reference_identity"] = {"backend": "native-linux-x64", "host": receipt["host"],
                "version": run("reference-compiler", ["g++", "--version"]),
                "cpuinfo": "\n".join(line for line in Path("/proc/cpuinfo").read_text().split("\n\n", 1)[0].splitlines()
                                     if line.split(":")[0].strip() in {"vendor_id", "model name", "cpu family", "model", "stepping", "microcode"})}
            obj = output / "pilot.o"
            run("assemble-reference", ["as", "--64", HERE / "pilot.s", "-o", obj])
            raw = output / "text.bin"
            run("reference-text", ["objcopy", "--only-section=.text", "-O", "binary", obj, raw])
            symbols = run("reference-symbols", ["nm", "--format=posix", "--print-size", obj])
            for line in symbols.splitlines():
                fields = line.split()
                if fields[0] in FUNCTIONS:
                    data = raw.read_bytes()[int(fields[2], 16):int(fields[2], 16) + int(fields[3], 16)]
                    receipt["code"][fields[0]] = {"hex": data.hex(), "sha256": sha256(data)}
            harness = output / "harness.o"
            run("compile-reference-harness", ["g++", "-std=c++20", "-O2", "-c",
                                             ROOT / "tests/support/native_harness.cpp", "-o", harness])
            for case in receipt["catalog"]:
                name = case["name"]
                bridge = output / (name + "-bridge.s")
                bridge.write_text(".text\n.globl forge_lifted\nforge_lifted:\n"
                    " movq %rdi, %rcx\n movq %rsi, %rdx\n subq $40, %rsp\n"
                    f" call {name}\n addq $40, %rsp\n retq\n.section .note.GNU-stack,\"\",@progbits\n")
                exe = output / name
                run(f"link-reference/{name}", ["g++", harness, obj, bridge, "-o", exe])
                observe("native-linux-x64", case, [exe])
            receipt["unavailable"] = {"forge-baseline": "requires pinned LLVM 23.1.5 and native Darwin ARM64",
                                       "forge-o2": "requires pinned LLVM 23.1.5 and native Darwin ARM64",
                                       "native-windows-x64": "not a Windows host", "unicorn": "not run by this reference-only mode"}
        elif args.mode == "darwin":
            require((platform.system(), platform.machine()) == ("Darwin", "arm64"), "requires native Darwin ARM64")
            require(args.llvm_bin and args.forge, "--llvm-bin and --forge required")
            llvm = args.llvm_bin.resolve()
            version = run("llvm-version", [llvm / "llvm-mc", "--version"])
            require("LLVM version 23.1.5" in version, "pilot requires pinned LLVM 23.1.5")
            receipt["forge_sha256"] = sha256(args.forge.read_bytes())
            producer_path = args.forge.resolve().parent / "producer.json"
            producer = json.loads(producer_path.read_text(), object_pairs_hook=unique_keys)
            require(producer["revision"] == args.expected_revision and producer["role"] == "dev"
                    and producer["llvm_version"] == "23.1.5"
                    and producer["products"]["forge"]["sha256"] == receipt["forge_sha256"],
                    "Forge binary differs from the tested native Dev producer")
            receipt["forge_producer"] = producer
            receipt["forge_producer_sha256"] = sha256(producer_path.read_bytes())
            receipt["tool_sha256"] = {name: sha256((llvm / name).read_bytes())
                                     for name in ("llvm-mc", "lld-link", "opt", "llc")}
            receipt["reference_identity"] = {"backend": "unicorn-and-independent-formulas", "version": None,
                                              "llvm": version, "host": receipt["host"]}
            assembly = output / "coff.s"
            assembly.write_text(".set COFF, 1\n" + (HERE / "pilot.s").read_text())
            obj, image = output / "pilot.obj", output / "pilot.exe"
            reference_image = output / "pilot.dll"
            run("assemble-pe", [llvm / "llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj", assembly, "-o", obj])
            exports_flags = ["/export:" + name for name in FUNCTIONS]
            common_link = [llvm / "lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0", *exports_flags]
            run("link-forge-exe", [*common_link, "/entry:cpuq_add8", "/subsystem:console", "/out:" + str(image), obj])
            run("link-reference-dll", [*common_link, "/dll", "/noentry", "/out:" + str(reference_image), obj])
            receipt["container_profile"] = "exe-forge-dll-reference"
            receipt["image_sha256"] = sha256(image.read_bytes())
            receipt["reference_image_sha256"] = sha256(reference_image.read_bytes())

            def image_code(selected, label):
                inspection = json.loads(run("inspect-" + label, [args.forge, "inspect", selected, "--format", "json"]))
                analysis = json.loads(run("analyze-" + label, [args.forge, "analyze", selected, "--functions", "--format", "json"]))
                exports = {name: int(entry["rva"], 16) for entry in inspection["modules"][0]["exports"] for name in entry["names"]}
                require(set(exports) == set(FUNCTIONS), "PE export set differs from the seven original probes")
                bodies = {}
                raw = selected.read_bytes()
                layout = Layout(raw)
                for name, rva in exports.items():
                    matches = [row for row in analysis["functions"] if int(row["start_rva"], 16) == rva]
                    require(len(matches) == 1 and matches[0]["liftable"] is True,
                            f"{name} lacks a structurally eligible function record in {label}")
                    end = int(matches[0]["end_rva"], 16)
                    require(end > rva, "invalid selected function extent")
                    offset = layout.file_offset(rva)
                    data = raw[offset:offset + end - rva]
                    require(len(data) == end - rva, "incomplete selected function bytes")
                    bodies[name] = {"rva": rva, "end_rva": end, "hex": data.hex(), "sha256": sha256(data)}
                return bodies

            receipt["code"] = image_code(image, "forge-exe")
            receipt["reference_code"] = image_code(reference_image, "reference-dll")
            require(all(receipt["code"][name]["hex"] == receipt["reference_code"][name]["hex"]
                        for name in FUNCTIONS), "EXE and DLL contain different instruction bodies")
            run("host-cxx-version", ["xcrun", "clang++", "--version"])
            run("host-sdk-version", ["xcrun", "--sdk", "macosx", "--show-sdk-version"])
            harness = output / "harness.o"
            run("compile-target-harness", ["xcrun", "clang++", "-std=c++20", "-O2", "-c",
                                           ROOT / "tests/support/native_harness.cpp", "-o", harness])
            for case in receipt["catalog"]:
                name = case["name"]
                rva = receipt["code"][name]["rva"]
                ir = output / (name + ".ll")
                run(f"lift/{name}", [args.forge, "lift", image, "--rva", hex(rva), "--signature", "i64(i64,i64)", "--output", ir])
                begin = time.monotonic()
                variants = verified_variants(llvm / "opt", ir)
                receipt["commands"].append({"label": "verify-and-O2/" + name, "argv": [str(llvm / "opt"), "-S", "-passes=verify,default<O2>,verify", str(ir), "-o", str(ir.with_suffix('.o2.ll'))], "elapsed_seconds": time.monotonic() - begin, "exit_code": 0})
                for variant, source in zip(("forge-baseline", "forge-o2"), variants):
                    native_obj, exe = output / (name + variant + ".o"), output / (name + variant)
                    run(f"codegen/{variant}/{name}", [llvm / "llc", "-filetype=obj", source, "-o", native_obj])
                    run(f"link/{variant}/{name}", ["xcrun", "clang++", harness, native_obj, "-o", exe])
                    observe(variant, case, [exe])
            run_unicorn(receipt, image)
            receipt["unavailable"] = {"native-windows-x64": "captured separately from the byte-identical sibling DLL"}
        else:
            require(platform.system() == "Windows" and platform.machine().lower() in ("amd64", "x86_64"), "requires Windows x64")
            require(args.image and args.input_receipt, "--image and --input-receipt required")
            source = json.loads(args.input_receipt.read_text(), object_pairs_hook=unique_keys)
            validate_receipt(source)
            require(source["mode"] == "darwin", "Windows must observe the Forge-tested PE")
            require(source["source_files"] == receipt["source_files"], "cross-platform source mismatch")
            paired = source.get("container_profile") == "exe-forge-dll-reference"
            reference_hash = source["reference_image_sha256"] if paired else source["image_sha256"]
            require(sha256(args.image.read_bytes()) == reference_hash, "stale native reference PE image")
            receipt["image_sha256"] = reference_hash
            receipt["forge_receipt_sha256"] = sha256(args.input_receipt.read_bytes())
            if paired:
                receipt["container_profile"] = source["container_profile"]
                receipt["forge_image_sha256"] = source["image_sha256"]
                receipt["code"] = source["reference_code"]
                require(all(receipt["code"][name]["hex"] == source["code"][name]["hex"]
                            for name in FUNCTIONS), "native reference bodies differ from Forge input")
            else:
                receipt["code"] = source["code"]
            for identity in receipt["code"].values():
                offset = Layout(args.image.read_bytes()).file_offset(identity["rva"])
                require(args.image.read_bytes()[offset:offset + len(bytes.fromhex(identity["hex"]))].hex() == identity["hex"], "PE byte identity mismatch")
            receipt["reference_identity"] = {"backend": "native-windows-x64", "version": platform.win32_ver(), "host": receipt["host"]}
            for case in receipt["catalog"]:
                observe("native-windows-x64", case, [sys.executable, "-B", __file__, "windows-worker", str(args.image.resolve()), case["name"]])
        receipt["reference_identity_sha256"] = sha256(canonical(receipt["reference_identity"]))
        receipt["status"] = "completed"
        validate_receipt(receipt, allow_dirty=args.allow_dirty)
        receipt["negative_controls"] = negative_controls(receipt, allow_dirty=args.allow_dirty)
    except (ValueError, OSError, subprocess.SubprocessError, MissingEvidence) as error:
        receipt["status"] = "failed"
        receipt["failure"] = str(error)
        raise
    finally:
        receipt["elapsed_seconds"] = time.monotonic() - started
        receipt["artifact_bytes_before_receipt"] = sum(path.stat().st_size for path in output.iterdir() if path.is_file())
        receipt["artifact_sha256"] = {path.name: sha256(path.read_bytes()) for path in output.iterdir() if path.is_file()}
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"status": receipt["status"], "mode": args.mode,
                      "input_vectors": sum(len(case["inputs"]) for case in catalog()),
                      "negative_controls": len(receipt["negative_controls"]), "elapsed_seconds": receipt["elapsed_seconds"]}))


def run_unicorn(receipt, image):
    try:
        import unicorn as uc
        from unicorn import x86_const as x86
    except ModuleNotFoundError:
        receipt["runs"]["unicorn"] = {"status": "unavailable", "reason": "optional Unicorn package missing"}
        return
    require(uc.__version__ == "2.1.4", "Unicorn package differs from the pinned 2.1.4 reference")
    receipt["reference_identity"]["version"] = uc.__version__
    receipt["reference_identity"]["unicorn_core_version"] = list(uc.uc_version())
    receipt["reference_identity"]["unicorn_cpu_model_policy"] = "Unicorn 2.1.4 x86-64 default; no explicit CPU model override"
    pe, layout = image.read_bytes(), Layout(image.read_bytes())
    base = struct.unpack_from("<Q", pe, layout.opt + 24)[0]
    for case in receipt["catalog"]:
        start = time.monotonic()
        results = []
        for aa, bb in case["inputs"]:
            vm = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_64)
            for size, rva, raw_size, offset in layout.sections:
                vm.mem_map(base + rva, (max(size, raw_size) + 4095) & ~4095)
                vm.mem_write(base + rva, pe[offset:offset + min(size, raw_size)])
            stack, stop, rsp = 0x800000, 0x900000, 0x8007f8
            vm.mem_map(stack, 4096)
            vm.mem_map(stop, 4096)
            vm.mem_write(rsp, struct.pack("<Q", stop))
            for register in ("RAX", "RBX", "RCX", "RDX", "RDI", "RSI", "RBP", "R8", "R9", "R10", "R11", "R12", "R13", "R14", "R15"):
                vm.reg_write(getattr(x86, "UC_X86_REG_" + register), 0xdeadbeefdeadbeef)
            vm.reg_write(x86.UC_X86_REG_RSP, rsp)
            vm.reg_write(x86.UC_X86_REG_RCX, int(aa, 16))
            vm.reg_write(x86.UC_X86_REG_RDX, int(bb, 16))
            vm.reg_write(x86.UC_X86_REG_EFLAGS, 2)
            vm.emu_start(base + receipt["code"][case["name"]]["rva"], stop, count=100)
            require(vm.reg_read(x86.UC_X86_REG_RIP) == stop and vm.reg_read(x86.UC_X86_REG_RSP) == rsp + 8,
                    "Unicorn did not return with restored stack")
            results.append(f"{vm.reg_read(x86.UC_X86_REG_RAX):x}\n")
        row = {"status": "completed", "case_sha256": sha256(canonical(case)), "exit_code": 0,
               "stdout": "".join(results), "stderr": "", "observations": len(results),
               "elapsed_seconds": time.monotonic() - start, "instruction_limit": 100,
               "boundary_checks": "RIP=sentinel, RSP=initial+8 on every input"}
        receipt["runs"].setdefault("unicorn", {})[case["name"]] = row
        validate_run(case, row)


def independent_image(data, kind):
    """Validate only the reviewed original leaf containers, without Forge admission."""
    require(kind in ("exe", "dll") and 256 <= len(data) <= 1024 * 1024,
            "invalid independent PE container")
    try:
        layout = Layout(data)
        require(data[:2] == b"MZ" and data[layout.pe:layout.pe + 4] == b"PE\0\0",
                "invalid independent PE signature")
        machine, = struct.unpack_from("<H", data, layout.pe + 4)
        characteristics, = struct.unpack_from("<H", data, layout.pe + 22)
        magic, = struct.unpack_from("<H", data, layout.opt)
        require(machine == 0x8664 and magic == 0x20b, "independent input is not x64 PE32+")
        require(bool(characteristics & 0x2000) == (kind == "dll"), "wrong independent container kind")
        require(layout.u32(layout.opt + 108) == 16, "unexpected PE directory inventory")
        require(1 <= len(layout.sections) <= 8, "unexpected independent section inventory")
        require(all(layout.directory(index) == (0, 0) for index in range(16) if index not in (0, 3)),
                "independent profile forbids imports, relocations, TLS and other directories")
        for size, rva, raw_size, offset in layout.sections:
            require(size > 0 and rva > 0 and offset + raw_size <= len(data), "invalid independent section extent")
        spans = sorted((rva, rva + max(size, raw_size)) for size, rva, raw_size, _ in layout.sections)
        require(all(left[1] <= right[0] for left, right in zip(spans, spans[1:])), "overlapping independent sections")

        def at(rva, size):
            offset = layout.file_offset(rva)
            section = next(row for row in layout.sections if row[1] <= rva < row[1] + min(row[0], row[2]))
            require(0 < size <= min(section[0], section[2]) - (rva - section[1]), "independent PE span crosses its section")
            return data[offset:offset + size]

        export_rva, export_size = layout.directory(0)
        exports = struct.unpack("<IIHHIIIIIII", at(export_rva, 40))
        count, named, functions, names, ordinals = exports[6:]
        require(count == named == len(FUNCTIONS), "independent export set differs")
        function_rvas = struct.unpack("<" + "I" * count, at(functions, 4 * count))
        name_rvas = struct.unpack("<" + "I" * named, at(names, 4 * named))
        ordinal_values = struct.unpack("<" + "H" * named, at(ordinals, 2 * named))
        selected = {}
        for name_rva, ordinal in zip(name_rvas, ordinal_values):
            text = bytearray()
            for index in range(256):
                value = at(name_rva + index, 1)[0]
                if not value:
                    break
                text.append(value)
            else:
                raise ValueError("unterminated independent export name")
            name = text.decode("ascii")
            require(name in FUNCTIONS and name not in selected and ordinal < count, "invalid independent export association")
            rva = function_rvas[ordinal]
            require(not export_rva <= rva < export_rva + export_size, "forwarded independent export")
            selected[name] = rva
        require(set(selected) == set(FUNCTIONS), "incomplete independent export inventory")
        pdata_rva, pdata_size = layout.directory(3)
        require(pdata_size == 12 * len(FUNCTIONS), "independent function extent inventory differs")
        extents = {}
        for index in range(len(FUNCTIONS)):
            begin, end, unwind = struct.unpack("<III", at(pdata_rva + 12 * index, 12))
            require(begin < end and begin not in extents, "invalid independent function extent")
            require(at(unwind, 4) == b"\x01\0\0\0", "independent unwind context differs")
            extents[begin] = end
        require(set(extents) == set(selected.values()), "independent export/unwind association differs")
        code = {}
        for name, rva in selected.items():
            end = extents[rva]
            header = layout.section_header(rva)
            require(layout.u32(header + 36) & 0xe0000000 == 0x60000000,
                    "independent body must be readable executable and not writable")
            body = at(rva, end - rva)
            code[name] = {"rva": rva, "end_rva": end, "hex": body.hex(), "sha256": sha256(body)}
        require(sha256(canonical({name: body["hex"] for name, body in code.items()})) == INDEPENDENT_BODIES_SHA256,
                "instruction bodies differ from the reviewed position-independent profile")
        entry = layout.u32(layout.opt + 16)
        require(entry == (0 if kind == "dll" else selected["cpuq_add8"]), "independent entry identity differs")
        return {"sha256": sha256(data), "kind": kind, "image_base": struct.unpack_from("<Q", data, layout.opt + 24)[0],
                "entry_rva": entry, "code": code,
                "sections": [list(row) + [layout.u32(layout.section_table + 40 * index + 36)]
                             for index, row in enumerate(layout.sections)]}
    except (struct.error, UnicodeError, StopIteration, IndexError) as error:
        raise ValueError("malformed independent PE provenance") from error


def independent_sources(revision, allow_dirty=False):
    history = History(ROOT)
    require(history.commit("HEAD") == revision, "independent checkout revision differs")
    require(history.is_ancestor(BASELINE, revision), "independent producer is outside the audited lineage")
    sources = {name: sha256((ROOT / name).read_bytes()) for name in INDEPENDENT_PRODUCERS}
    require(sources["docs/research/guest-instruction-qualification/pilot.s"] == INDEPENDENT_SOURCE_SHA256,
            "independent context profile needs source reassessment")
    dirty = [name for name, digest in sources.items()
             if history.object_id(revision, name) is None or sha256(history.read(revision, name)) != digest]
    require(not dirty or allow_dirty, "commit independent producer sources before capture")
    if not allow_dirty:
        clean = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "--", *SOURCE_SCOPE],
                               cwd=ROOT, capture_output=True, check=False)
        require(clean.returncode == 0 and not clean.stdout, "independent production sources differ from committed revision")
    return {"source_revision": revision, "source_files": sources, "producer_sha256": sha256(canonical(sources)),
            "committed_source": not dirty, "dirty_source_files": dirty,
            "production_source_objects": {name: history.object_id(revision, name) for name in SOURCE_SCOPE}}


def validate_input_provenance(provenance, directory, check_sources=True, allow_dirty=False):
    require(provenance.get("schema") in ("forge.cpu3a-input.v2", "forge.cpu3a-input.v3") and provenance.get("status") == "prepared",
            "independent input provenance is unavailable")
    require(provenance.get("catalog") == catalog() and provenance.get("catalog_sha256") == sha256(canonical(catalog())),
            "independent input or comparison policy differs")
    require(provenance.get("profile") == INDEPENDENT_PROFILE, "independent execution context differs")
    require(set(provenance.get("source_files", {})) == set(INDEPENDENT_PRODUCERS), "independent producer inventory differs")
    require(provenance["source_files"].get("docs/research/guest-instruction-qualification/pilot.s") == INDEPENDENT_SOURCE_SHA256,
            "independent source profile differs")
    require(provenance.get("producer_sha256") == sha256(canonical(provenance["source_files"])), "independent producer digest differs")
    require(provenance.get("committed_source") is True or allow_dirty, "uncommitted independent producer")
    require(not provenance.get("committed_source") or provenance.get("dirty_source_files") == [], "contradictory independent source cleanliness")
    require("LLVM version 23.1.5" in provenance.get("llvm_version", "") and
            set(provenance.get("tool_sha256", {})) == {"llvm-mc", "lld-link"} and
            all(re.fullmatch(r"[0-9a-f]{64}", value) for value in provenance["tool_sha256"].values()),
            "independent preparation tool identity differs")
    if check_sources:
        history = History(ROOT)
        revision = history.commit(provenance["source_revision"])
        require(history.is_ancestor(BASELINE, revision), "independent producer lineage differs")
        if provenance.get("committed_source"):
            require(all(sha256(history.read(revision, name)) == digest for name, digest in provenance["source_files"].items()),
                    "independent committed source differs")
        require(set(provenance.get("production_source_objects", {})) == set(SOURCE_SCOPE) and
                all(history.object_id(revision, name) == value for name, value in provenance["production_source_objects"].items()),
                "independent production source identity differs")
    from applicability import validate_independent_contract
    v3 = validate_independent_contract(provenance) == "v3"
    images = {kind: independent_image((Path(directory) / ("pilot." + kind)).read_bytes(), kind) for kind in ("exe", "dll")}
    require(provenance.get("images") == images, "independent image/context identity differs")
    require(all(images["exe"]["code"][name]["hex"] == images["dll"]["code"][name]["hex"] for name in FUNCTIONS),
            "independent sibling bodies differ")
    from pathlib import PurePosixPath, PureWindowsPath
    commands = provenance.get("commands", [])
    require(isinstance(commands, list) and all(isinstance(row, dict) and isinstance(row.get("argv"), list) and
            row["argv"] and all(isinstance(value, str) and value for value in row["argv"]) for row in commands),
            "invalid independent preparation commands")
    labels = ["llvm-version", *(["lld-link-version"] if v3 else []), "assemble-pe", "link-forge-exe", "link-reference-dll"]
    require([row.get("label") for row in commands] == labels,
            "independent preparation command inventory differs")
    path_type = PureWindowsPath if ":" in commands[0]["argv"][0] else PurePosixPath
    llvm = path_type(commands[0]["argv"][0]).parent
    prepared = path_type(commands[2 if v3 else 1]["argv"][-1]).parent
    require(llvm.is_absolute() and prepared.is_absolute() and ".." not in prepared.parts, "independent preparation path differs")
    common = [llvm / "lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0", *["/export:" + name for name in FUNCTIONS]]
    expected = [[llvm / "llvm-mc", "--version"], *([[llvm / "lld-link", "--version"]] if v3 else []),
                [llvm / "llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj", prepared / "coff.s", "-o", prepared / "pilot.obj"],
                [*common, "/entry:cpuq_add8", "/subsystem:console", "/out:" + str(prepared / "pilot.exe"), prepared / "pilot.obj"],
                [*common, "/dll", "/noentry", "/out:" + str(prepared / "pilot.dll"), prepared / "pilot.obj"]]
    for row, argv in zip(commands, expected):
        require(row.get("argv") == [str(value) for value in argv] and row.get("status") == "completed" and
                type(row.get("exit_code")) is int and row["exit_code"] == 0 and row.get("stdin") is None and
                all(isinstance(row.get(field), str) for field in ("stdout", "stderr")) and
                type(row.get("elapsed_seconds")) in (int, float) and math.isfinite(row["elapsed_seconds"]) and row["elapsed_seconds"] >= 0,
                "independent preparation command binding differs")
    require(commands[0]["stdout"] == provenance["llvm_version"], "independent preparation version command differs")
    if v3:
        from applicability import validate_independent_preparation
        validate_independent_preparation(provenance)
    artifacts = provenance.get("artifact_sha256", {})
    require(all(name in artifacts for name in ("coff.s", "pilot.obj", "pilot.exe", "pilot.dll")), "independent preparation artifact inventory differs")
    for name, digest in artifacts.items():
        artifact = Path(directory) / name
        require(Path(name).name == name and artifact.is_file() and not artifact.is_symlink() and
                sha256(artifact.read_bytes()) == digest, "independent preparation artifact payload differs")
    source = (Path(directory) / "coff.s").read_bytes()
    require(source.startswith(b".set COFF, 1\n") and sha256(source[len(b".set COFF, 1\n"):]) == INDEPENDENT_SOURCE_SHA256,
            "independent generated source differs from the reviewed original")
    return images


def independent_command(receipt, label, command, input_text=None):
    """Capture unsuccessful commands too; callers retain their own stage outcome."""
    begin = time.monotonic()
    row = {"label": label, "argv": [str(value) for value in command], "stdin": input_text}
    receipt["commands"].append(row)
    if receipt.get("testing_control") == label:
        row["testing_control"] = "deliberate-target-stage-failure"
    try:
        result = subprocess.run(row["argv"], input=None if input_text is None else input_text.encode(),
                                capture_output=True, timeout=45, check=False, cwd=ROOT)
        row.update(status="completed" if result.returncode == 0 else "failed", exit_code=result.returncode,
                   stdout=result.stdout.decode(errors="replace"), stderr=result.stderr.decode(errors="replace"))
    except subprocess.TimeoutExpired as error:
        row.update(status="timeout", exit_code=None, stdout=(error.stdout or b"").decode(errors="replace"),
                   stderr=(error.stderr or b"").decode(errors="replace"))
        if receipt.get("schema") == "forge.cpu3a-pilot.v3":
            row["error"] = {"type": "TimeoutExpired", "timeout_seconds": error.timeout}
    except OSError as error:
        row.update(status="unavailable", exit_code=None, stdout="", stderr=str(error))
        if receipt.get("schema") == "forge.cpu3a-pilot.v3":
            row["error"] = {"type": type(error).__name__, "errno": error.errno,
                            "filename": error.filename, "message": str(error)}
    finally:
        row["elapsed_seconds"] = time.monotonic() - begin
    require(row["status"] == "completed", f"{label}: {row['status']}: {row['stderr']}")
    return row


def prepare_independent(args, receipt):
    require(args.llvm_bin, "independent preparation requires --llvm-bin")
    llvm, output = args.llvm_bin.resolve(), args.output.resolve()
    v3 = receipt.get("schema") == "forge.cpu3a-pilot.v3"
    if v3:
        from applicability import INDEPENDENT_LLVM_DISTRIBUTION, validate_independent_tool
        distribution = {**INDEPENDENT_LLVM_DISTRIBUTION, "sha256": os.environ.get("FORGE_LLVM_SHA256")}
        # Preserve observed tool identities even when a query or policy check
        # prevents validated input publication. These are diagnostic facts,
        # not prepared-input evidence.
        receipt["llvm_distribution"] = distribution
        receipt["tool_paths"] = {name: str(llvm / name) for name in ("llvm-mc", "lld-link")}
        receipt["tool_sha256"] = {}
        for name, path in receipt["tool_paths"].items():
            receipt["tool_sha256"][name] = sha256(Path(path).read_bytes())
    version = independent_command(receipt, "llvm-version", [llvm / "llvm-mc", "--version"])
    if v3:
        linker = independent_command(receipt, "lld-link-version", [llvm / "lld-link", "--version"])
        for name, command in (("llvm-mc", version), ("lld-link", linker)):
            validate_independent_tool(name, command, receipt["tool_sha256"][name], distribution)
    else:
        require("LLVM version 23.1.5" in version["stdout"], "independent preparation requires pinned LLVM 23.1.5")
    assembly = output / "coff.s"
    assembly.write_text(".set COFF, 1\n" + (HERE / "pilot.s").read_text())
    obj = output / "pilot.obj"
    independent_command(receipt, "assemble-pe", [llvm / "llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj", assembly, "-o", obj])
    common = [llvm / "lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0", *["/export:" + name for name in FUNCTIONS]]
    independent_command(receipt, "link-forge-exe", [*common, "/entry:cpuq_add8", "/subsystem:console", "/out:" + str(output / "pilot.exe"), obj])
    independent_command(receipt, "link-reference-dll", [*common, "/dll", "/noentry", "/out:" + str(output / "pilot.dll"), obj])
    provenance = {"schema": "forge.cpu3a-input.v3" if v3 else "forge.cpu3a-input.v2", "status": "prepared", "profile": INDEPENDENT_PROFILE,
                  "catalog": catalog(), "catalog_sha256": sha256(canonical(catalog())),
                  "images": {kind: independent_image((output / ("pilot." + kind)).read_bytes(), kind) for kind in ("exe", "dll")},
                  "tool_sha256": receipt["tool_sha256"] if v3 else
                                 {name: sha256((llvm / name).read_bytes()) for name in ("llvm-mc", "lld-link")},
                  "artifact_sha256": {path.name: sha256(path.read_bytes()) for path in output.iterdir() if path.is_file()},
                  "llvm_version": version["stdout"], "commands": receipt["commands"], **independent_sources(args.expected_revision, args.allow_dirty)}
    if v3:
        provenance["llvm_distribution"] = distribution
    validate_input_provenance(provenance, output, allow_dirty=args.allow_dirty)
    (output / "input.json").write_text(json.dumps(provenance, indent=2) + "\n")
    receipt["input_sha256"] = sha256((output / "input.json").read_bytes())
    receipt["status"] = "prepared"


def independent_observe(receipt, backend, case, command):
    row = {"status": "not-run", "case_sha256": sha256(canonical(case))}
    receipt["runs"].setdefault(backend, {})[case["name"]] = row
    try:
        observed = independent_command(receipt, backend + "/" + case["name"] + "/execute", command, stdin_for(case))
        row.update(status="completed", exit_code=observed["exit_code"], stdout=observed["stdout"], stderr=observed["stderr"],
                   observations=len(observed["stdout"].splitlines()), elapsed_seconds=observed["elapsed_seconds"])
        try:
            validate_run(case, row)
        except ValueError as error:
            row.update(status="semantic-mismatch", stage="comparison", failure=str(error))
    except ValueError as error:
        observed = receipt["commands"][-1]
        row.update(status=observed["status"], stage="execution", failure=str(error),
                   exit_code=observed["exit_code"], stdout=observed["stdout"], stderr=observed["stderr"],
                   elapsed_seconds=observed["elapsed_seconds"])
    return row


def independent_targets(receipt, args, provenance):
    if receipt.get("schema") == "forge.cpu3a-pilot.v3":
        return independent_targets_v3(receipt, args, provenance)
    require((platform.system(), platform.machine()) == ("Darwin", "arm64"), "independent target requires native Darwin ARM64")
    require(args.forge and args.llvm_bin, "independent target requires --forge and --llvm-bin")
    output, llvm = args.output.resolve(), args.llvm_bin.resolve()
    producer_path = args.forge.resolve().parent / "producer.json"
    setup = {"status": "pending", "stage": "tested-native-producer", "forge_path": str(args.forge.resolve()),
             "producer_path": str(producer_path), "expected_revision": args.expected_revision, "expected_role": "dev"}
    receipt["target_setup"] = setup
    try:
        producer_bytes = producer_path.read_bytes()
    except FileNotFoundError as error:
        # The independent references already have validated inputs. Absence of
        # the tested Dev producer prohibits every native attempt, not the
        # retention/validation of those separate reference observations.
        setup.update(status="unavailable", operation="read_bytes", error={"type": type(error).__name__,
                     "errno": error.errno, "filename": error.filename, "message": str(error)})
        receipt["failure"] = str(error)
        for backend in ("forge-baseline", "forge-o2"):
            for row in receipt["runs"][backend].values():
                row.update(status="not-run", stage="target-setup",
                           reason="Required tested native Dev producer is unavailable; no native stage was attempted.")
        return
    producer = json.loads(producer_bytes, object_pairs_hook=unique_keys)
    require(producer.get("revision") == args.expected_revision and producer.get("role") == "dev" and
            producer.get("llvm_version") == "23.1.5" and producer.get("products", {}).get("forge", {}).get("sha256") == sha256(args.forge.read_bytes()),
            "independent target differs from tested native Dev producer")
    receipt["forge_producer"] = producer
    receipt["forge_producer_sha256"] = sha256(producer_bytes)
    setup["status"] = "completed"
    receipt["forge_sha256"] = sha256(args.forge.read_bytes())
    receipt["forge_path"] = str(args.forge.resolve())
    receipt["tool_sha256"] = {name: sha256((llvm / name).read_bytes()) for name in ("opt", "llc")}
    receipt["configuration"] = {"forge-baseline": "opt -passes=verify; llc -O=2; harness -O2",
                                "forge-o2": "opt -passes=verify,default<O2>,verify; llc -O=2; harness -O2"}
    harness = output / "harness.o"
    independent_command(receipt, "host-cxx-version", ["xcrun", "clang++", "--version"])
    independent_command(receipt, "host-sdk-version", ["xcrun", "--sdk", "macosx", "--show-sdk-version"])
    independent_command(receipt, "compile-target-harness", ["xcrun", "clang++", "-std=c++20", "-O2", "-c", ROOT / "tests/support/native_harness.cpp", "-o", harness])
    for case in catalog():
        name = case["name"]
        ir = output / (name + ".ll")
        try:
            if args.inject_failure == "lift/" + name:
                independent_command(receipt, "lift/" + name, [sys.executable, "-c", "raise SystemExit(97)"])
            else:
                independent_command(receipt, "lift/" + name, [args.forge, "lift", args.input_directory / "pilot.exe", "--rva",
                                    hex(provenance["images"]["exe"]["code"][name]["rva"]), "--signature", "i64(i64,i64)", "--output", ir])
        except ValueError as error:
            for backend in ("forge-baseline", "forge-o2"):
                receipt["runs"][backend][name].update(status="failed", stage="lift", failure=str(error))
            continue
        for backend, passes in (("forge-baseline", "verify"), ("forge-o2", "verify,default<O2>,verify")):
            source = output / (name + "." + backend + ".ll")
            obj, exe = output / (name + backend + ".o"), output / (name + backend)
            stage = "verify" if backend == "forge-baseline" else "optimize"
            try:
                commands = [(stage, [llvm / "opt", "-S", "-passes=" + passes, ir, "-o", source]),
                            ("codegen", [llvm / "llc", "-O=2", "-filetype=obj", source, "-o", obj]),
                            ("link", ["xcrun", "clang++", harness, obj, "-o", exe])]
                for stage, command in commands:
                    label = backend + "/" + name + "/" + stage
                    if args.inject_failure == label:
                        command = [sys.executable, "-c", "raise SystemExit(97)"]
                    independent_command(receipt, label, command)
                independent_observe(receipt, backend, case, [exe])
            except ValueError as error:
                receipt["runs"][backend][name].update(status="failed", stage=stage, failure=str(error))


class _NativePrerequisiteFailure(Exception):
    """Stop this bounded native preparation without discarding its references."""


def _native_setup_read(receipt, name, path, retain=False):
    row = {"name": name, "operation": "read_bytes", "path": str(path), "status": "pending"}
    receipt["target_setup"]["steps"].append(row)
    begin = time.monotonic()
    try:
        data = path.read_bytes()
        row.update(status="completed", sha256=sha256(data), size_bytes=len(data))
        if retain:
            row["content_hex"] = data.hex()
        return data
    except OSError as error:
        row.update(status="unavailable", error={"type": type(error).__name__, "errno": error.errno,
                   "filename": error.filename, "message": str(error)})
        raise _NativePrerequisiteFailure(str(error)) from error
    finally:
        row["elapsed_seconds"] = time.monotonic() - begin


def _native_setup_check(receipt, name, operation, check):
    row = {"name": name, "operation": operation, "status": "pending"}
    receipt["target_setup"]["steps"].append(row)
    begin = time.monotonic()
    try:
        result = check()
        row["status"] = "completed"
        return result
    except (ValueError, TypeError, UnicodeError, RecursionError) as error:
        row.update(status="incompatible", error={"type": type(error).__name__, "message": str(error)})
        raise _NativePrerequisiteFailure(str(error)) from error
    finally:
        row["elapsed_seconds"] = time.monotonic() - begin


def _native_setup_command(receipt, name, argv):
    row = {"name": name, "operation": "command", "command": name, "status": "pending"}
    receipt["target_setup"]["steps"].append(row)
    begin = time.monotonic()
    try:
        result = independent_command(receipt, name, argv)
        row["status"] = "completed"
        return result
    except ValueError as error:
        row["status"] = receipt["commands"][-1]["status"]
        raise _NativePrerequisiteFailure(str(error)) from error
    finally:
        row["elapsed_seconds"] = time.monotonic() - begin


def independent_targets_v3(receipt, args, provenance):
    """The fixed CPU.3c.1 prerequisites precede every native case attempt."""
    from applicability import (INDEPENDENT_LLVM_DISTRIBUTION, validate_independent_forge,
                               validate_independent_host_compiler, validate_independent_host_sdk,
                               validate_independent_native_producer, validate_independent_tool)
    require((platform.system(), platform.machine()) == ("Darwin", "arm64"), "independent target requires native Darwin ARM64")
    require(args.forge and args.llvm_bin, "independent target requires --forge and --llvm-bin")
    output, llvm, forge = args.output.resolve(), args.llvm_bin.resolve(), args.forge.resolve()
    producer_path = forge.parent / "producer.json"
    distribution = {**INDEPENDENT_LLVM_DISTRIBUTION, "sha256": os.environ.get("FORGE_LLVM_SHA256")}
    setup = {"status": "pending", "steps": [], "forge_path": str(forge), "producer_path": str(producer_path),
             "llvm_bin": str(llvm), "expected_revision": args.expected_revision, "expected_role": "dev",
             "llvm_distribution": distribution}
    receipt["target_setup"] = setup
    try:
        producer_bytes = _native_setup_read(receipt, "producer-read", producer_path, retain=True)
        producer = _native_setup_check(receipt, "producer-parse", "parse_json",
                                       lambda: json.loads(producer_bytes, object_pairs_hook=unique_keys))
        _native_setup_check(receipt, "producer-identity", "identity",
                            lambda: validate_independent_native_producer(producer, args.expected_revision))
        forge_digest = sha256(_native_setup_read(receipt, "forge-read", forge))
        _native_setup_check(receipt, "forge-identity", "identity", lambda: validate_independent_forge(producer, forge_digest))
        tools = {}
        for name in ("opt", "llc"):
            tools[name] = sha256(_native_setup_read(receipt, name + "-read", llvm / name))
            command = _native_setup_command(receipt, "target-" + name + "-version", [llvm / name, "--version"])
            _native_setup_check(receipt, name + "-identity", "identity",
                                lambda: validate_independent_tool(name, command, tools[name], distribution, producer))
        compiler = _native_setup_command(receipt, "host-cxx-version", ["xcrun", "clang++", "--version"])
        _native_setup_check(receipt, "host-cxx-identity", "identity", lambda: validate_independent_host_compiler(producer, compiler))
        sdk = _native_setup_command(receipt, "host-sdk-version", ["xcrun", "--sdk", "macosx", "--show-sdk-version"])
        _native_setup_check(receipt, "host-sdk-identity", "identity", lambda: validate_independent_host_sdk(producer, sdk))
        _native_setup_command(receipt, "compile-target-harness",
                              ["xcrun", "clang++", "-std=c++20", "-O2", "-c", ROOT / "tests/support/native_harness.cpp",
                               "-o", output / "harness.o"])
    except _NativePrerequisiteFailure as error:
        failed = setup["steps"][-1]
        setup.update(status=failed["status"], stage=failed["name"], failure=str(error))
        receipt["failure"] = str(error)
        for backend in ("forge-baseline", "forge-o2"):
            for row in receipt["runs"][backend].values():
                row.update(status="not-run", stage="target-setup",
                           reason=f"Native prerequisite {failed['name']} is {failed['status']}; no native case was attempted.")
        return
    setup.update(status="completed", stage="compile-target-harness")
    receipt.update(forge_producer=producer, forge_producer_sha256=sha256(producer_bytes), forge_sha256=forge_digest,
                   forge_path=str(forge), tool_sha256=tools, llvm_distribution=distribution,
                   configuration={"forge-baseline": "opt -passes=verify; llc -O=2; harness -O2",
                                  "forge-o2": "opt -passes=verify,default<O2>,verify; llc -O=2; harness -O2"})
    for case in catalog():
        name = case["name"]
        ir = output / (name + ".ll")
        try:
            command = [forge, "lift", args.input_directory / "pilot.exe", "--rva",
                       hex(provenance["images"]["exe"]["code"][name]["rva"]), "--signature", "i64(i64,i64)", "--output", ir]
            if args.inject_failure == "lift/" + name:
                command = [sys.executable, "-c", "raise SystemExit(97)"]
            independent_command(receipt, "lift/" + name, command)
        except ValueError as error:
            for backend in ("forge-baseline", "forge-o2"):
                receipt["runs"][backend][name].update(status="failed", stage="lift", failure=str(error))
            continue
        for backend, passes in (("forge-baseline", "verify"), ("forge-o2", "verify,default<O2>,verify")):
            source = output / (name + "." + backend + ".ll")
            obj, exe = output / (name + backend + ".o"), output / (name + backend)
            stage = "verify" if backend == "forge-baseline" else "optimize"
            try:
                commands = [(stage, [llvm / "opt", "-S", "-passes=" + passes, ir, "-o", source]),
                            ("codegen", [llvm / "llc", "-O=2", "-filetype=obj", source, "-o", obj]),
                            ("link", ["xcrun", "clang++", output / "harness.o", obj, "-o", exe])]
                for stage, command in commands:
                    label = backend + "/" + name + "/" + stage
                    if args.inject_failure == label:
                        command = [sys.executable, "-c", "raise SystemExit(97)"]
                    independent_command(receipt, label, command)
                independent_observe(receipt, backend, case, [exe])
            except ValueError as error:
                receipt["runs"][backend][name].update(status="failed", stage=stage, failure=str(error))


def independent_unicorn(receipt, provenance, directory):
    for case in catalog():
        scratch = {"catalog": [case], "code": provenance["images"]["exe"]["code"], "runs": {}, "reference_identity": {}}
        try:
            run_unicorn(scratch, directory / "pilot.exe")
            rows = scratch["runs"]["unicorn"]
            row = rows.get(case["name"], rows)
            row["case_sha256"] = sha256(canonical(case))
            receipt["runs"]["unicorn"][case["name"]] = row
            receipt["reference_identity"] = {"backend": "unicorn-and-independent-formulas", **scratch["reference_identity"]}
        except Exception as error:
            # UcError is an optional dependency type. A failed reference is an
            # independent outcome and must not prevent the target attempts.
            captured = scratch["runs"].get("unicorn", {}).get(case["name"])
            row = dict(captured) if captured is not None else receipt["runs"]["unicorn"][case["name"]]
            row.pop("reason", None)
            row.update(status="failed", stage="reference", failure=str(error))
            if captured is not None:
                observed = Observation(row["exit_code"], row["stdout"].encode(), row["stderr"].encode())
                wanted = Observation(0, raw_expected(case).encode(), b"")
                if differences(wanted, observed):
                    row["status"] = "semantic-mismatch"
            receipt["runs"]["unicorn"][case["name"]] = row
        finally:
            receipt["reference_identity"] = {"backend": "unicorn-and-independent-formulas",
                                              "version": None, **scratch["reference_identity"]}


def independent_linux_bridge(name):
    """The bounded System V to Windows x64 bridge, unchanged from CPU.3c."""
    require(name in FUNCTIONS, "unknown independent Linux bridge probe")
    return (".text\n.globl forge_lifted\nforge_lifted:\n movq %rdi, %rcx\n movq %rsi, %rdx\n subq $40, %rsp\n"
            f" call {name}\n addq $40, %rsp\n retq\n.section .note.GNU-stack,\"\",@progbits\n")


def independent_linux(receipt, args, provenance):
    require((platform.system(), platform.machine()) == ("Linux", "x86_64"), "independent Linux reference requires Linux x64")
    output = args.output.resolve()
    receipt["reference_identity"] = {"backend": "native-linux-x64", "compiler": independent_command(receipt, "reference-compiler", ["g++", "--version"])["stdout"]}
    obj, raw, harness = output / "pilot.o", output / "text.bin", output / "harness.o"
    independent_command(receipt, "assemble-reference", ["as", "--64", HERE / "pilot.s", "-o", obj])
    independent_command(receipt, "reference-text", ["objcopy", "--only-section=.text", "-O", "binary", obj, raw])
    if receipt.get("schema") == "forge.cpu3a-pilot.v3":
        receipt["linux_text_hex"] = raw.read_bytes().hex()
    symbols = independent_command(receipt, "reference-symbols", ["nm", "--format=posix", "--print-size", obj])["stdout"]
    if receipt.get("schema") == "forge.cpu3a-pilot.v3":
        from execution_evidence import _linux_text
        _linux_text({"code": provenance["images"]["exe"]["code"],
                     "artifact_sha256": {"text.bin": sha256(bytes.fromhex(receipt["linux_text_hex"]))}}, symbols)
    else:
        # Preserve the original v2 capture and its narrower historical contract.
        bodies = {}
        for line in symbols.splitlines():
            fields = line.split()
            if fields[0] in FUNCTIONS:
                bodies[fields[0]] = raw.read_bytes()[int(fields[2], 16):int(fields[2], 16) + int(fields[3], 16)].hex()
        require(bodies == {name: body["hex"] for name, body in provenance["images"]["exe"]["code"].items()},
                "independent Linux bytes differ from validated guest inputs")
    independent_command(receipt, "compile-reference-harness", ["g++", "-std=c++20", "-O2", "-c", ROOT / "tests/support/native_harness.cpp", "-o", harness])
    for case in catalog():
        name = case["name"]
        bridge, exe = output / (name + "-bridge.s"), output / name
        bridge.write_text(independent_linux_bridge(name))
        try:
            independent_command(receipt, "link-reference/" + name, ["g++", harness, obj, bridge, "-o", exe])
            independent_observe(receipt, "native-linux-x64", case, [exe])
        except ValueError as error:
            receipt["runs"]["native-linux-x64"][name].update(status="failed", stage="reference-build", failure=str(error))


def validate_independent_receipt(receipt, provenance, require_complete=False, artifact_directory=None):
    """Validate actual independent outcomes; failure is evidence, never qualification."""
    require(receipt.get("schema") in ("forge.cpu3a-pilot.v2", "forge.cpu3a-pilot.v3"), "wrong independent receipt schema")
    from applicability import validate_independent_contract
    validate_independent_contract(provenance, receipt)
    require(receipt.get("input_sha256") == sha256((json.dumps(provenance, indent=2) + "\n").encode()),
            "independent receipt input binding differs")
    require(receipt.get("source_files") == provenance["source_files"] and receipt.get("source_revision") == provenance["source_revision"],
            "independent reference producer differs from prepared inputs")
    require(receipt.get("producer_sha256") == provenance.get("producer_sha256") == sha256(canonical(receipt["source_files"])),
            "independent receipt producer digest differs")
    require(set(provenance.get("production_source_objects", {})) == set(SOURCE_SCOPE) and
            receipt.get("production_source_objects") == provenance["production_source_objects"],
            "independent receipt production source scope differs")
    require(receipt.get("committed_source") == provenance.get("committed_source") and
            receipt.get("dirty_source_files") == provenance.get("dirty_source_files") and
            (not receipt.get("committed_source") or receipt.get("dirty_source_files") == []),
            "independent receipt source cleanliness differs")
    modes = {"darwin": ("forge-baseline", "forge-o2", "unicorn"), "windows-reference": ("native-windows-x64",),
             "linux-reference": ("native-linux-x64",)}
    require(receipt.get("mode") in modes, "unknown independent execution mode")
    require(set(receipt.get("runs", {})) == set(modes[receipt["mode"]]), "missing independent execution configuration")
    complete = True
    for backend, rows in receipt["runs"].items():
        require(set(rows) == set(FUNCTIONS), "missing independent case outcome")
        for case in catalog():
            row = rows[case["name"]]
            require(row.get("case_sha256") == sha256(canonical(case)), "independent case binding differs")
            require(row.get("status") in ("completed", "failed", "semantic-mismatch", "unavailable", "timeout", "not-run"),
                    "unknown independent outcome")
            if row["status"] == "completed":
                validate_run(case, row)
                if backend != "unicorn":
                    matches = [command for command in receipt.get("commands", []) if command.get("label") == backend + "/" + case["name"] + "/execute"]
                    require(len(matches) == 1 and matches[0].get("status") == "completed" and
                            matches[0].get("stdin") == stdin_for(case) and
                            all(matches[0].get(field) == row.get(field) for field in ("exit_code", "stdout", "stderr")),
                            "independent observation differs from actual execution")
            else:
                complete = False
                require(isinstance(row.get("failure", row.get("reason")), str), "independent failure lacks a reason")
                if row["status"] == "semantic-mismatch":
                    candidate = dict(row, status="completed")
                    try:
                        validate_run(case, candidate)
                    except ValueError:
                        pass
                    else:
                        raise ValueError("independent mismatch contradicts actual observations")
    require(receipt.get("status") == ("completed" if complete else "failed"), "independent aggregate outcome differs")
    from execution_evidence import validate_independent_execution
    validate_independent_execution(receipt, provenance)
    if artifact_directory is not None:
        directory = Path(artifact_directory)
        for name, digest in receipt.get("artifact_sha256", {}).items():
            require(Path(name).name == name and name not in (".", "..", "receipt.json"), "invalid independent artifact filename")
            artifact = directory / name
            require(artifact.is_file() and not artifact.is_symlink() and sha256(artifact.read_bytes()) == digest,
                    f"independent artifact payload differs: {name}")
    if require_complete:
        require(complete and not receipt.get("testing_control"), "incomplete independent qualification or deliberate failure control")
    return complete


def validate_independence_control(receipt):
    """The retained control must fail exactly one baseline build and keep O2/reference results."""
    require(receipt.get("testing_control") == "forge-baseline/cpuq_alias8/codegen",
            "wrong deliberate independence control")
    require(receipt.get("status") == "failed", "injected target failure was hidden")
    for backend, rows in receipt["runs"].items():
        for name, row in rows.items():
            if (backend, name) == ("forge-baseline", "cpuq_alias8"):
                require(row.get("status") == "failed" and row.get("stage") == "codegen", "control missed its intended target stage")
            else:
                require(row.get("status") == "completed", f"independent control lacks {backend}/{name}")


def independent_capture(args):
    started = time.monotonic()
    output = args.output.resolve()
    require(not output.exists(), "independent capture output must be fresh")
    output.mkdir(parents=True)
    if args.forge:
        args.forge = args.forge.resolve()
    if args.llvm_bin:
        args.llvm_bin = args.llvm_bin.resolve()
    receipt = {"schema": "forge.cpu3a-pilot.v3", "mode": args.mode, "status": "failed", "commands": [], "runs": {},
               "started_utc": datetime.now(timezone.utc).isoformat(), "execution_limit_seconds": 45,
               "host": {"system": platform.system(), "machine": platform.machine(), "release": platform.release(),
                        "version": platform.version(), "python": platform.python_version()},
               "testing_control": args.inject_failure, "source_root": str(ROOT), "output_directory": str(output),
               "input_directory": str(args.input_directory.resolve()) if args.input_directory else None,
               "llvm_bin": str(args.llvm_bin) if args.llvm_bin else None, "python_executable": sys.executable,
               **independent_sources(args.expected_revision, args.allow_dirty)}
    backends = {"darwin": ("forge-baseline", "forge-o2", "unicorn"), "windows-reference": ("native-windows-x64",),
                "linux-reference": ("native-linux-x64",)}
    try:
        if args.mode == "prepare":
            require(not args.inject_failure, "input preparation cannot inject target failure")
            prepare_independent(args, receipt)
        else:
            require(args.input_directory, "independent execution requires --input-directory")
            args.input_directory = args.input_directory.resolve()
            raw = (args.input_directory / "input.json").read_bytes()
            provenance = json.loads(raw, object_pairs_hook=unique_keys)
            validate_input_provenance(provenance, args.input_directory, allow_dirty=args.allow_dirty)
            require(provenance["source_files"] == receipt["source_files"] and provenance["source_revision"] == receipt["source_revision"],
                    "independent current producer differs from prepared inputs")
            receipt["input_sha256"] = sha256(raw)
            receipt["runs"] = {backend: {case["name"]: {"status": "not-run", "case_sha256": sha256(canonical(case)),
                               "reason": "execution stage not reached"} for case in catalog()} for backend in backends[args.mode]}
            if args.mode == "darwin":
                # The reference completes before target setup; target failure never erases it.
                independent_unicorn(receipt, provenance, args.input_directory)
                independent_targets(receipt, args, provenance)
            elif args.mode == "windows-reference":
                require(not args.inject_failure, "target failure injection is only valid for Darwin")
                require(platform.system() == "Windows" and platform.machine().lower() in ("amd64", "x86_64"), "requires Windows x64")
                receipt["reference_identity"] = {"backend": "native-windows-x64", "version": list(platform.win32_ver())}
                for case in catalog():
                    independent_observe(receipt, "native-windows-x64", case,
                                        [sys.executable, "-B", __file__, "windows-worker", args.input_directory / "pilot.dll", case["name"]])
            else:
                require(not args.inject_failure, "target failure injection is only valid for Darwin")
                independent_linux(receipt, args, provenance)
            receipt["status"] = "completed" if all(row["status"] == "completed" for rows in receipt["runs"].values() for row in rows.values()) else "failed"
    except (ValueError, OSError, subprocess.SubprocessError, MissingEvidence) as error:
        receipt["failure"] = str(error)
        receipt["status"] = "failed"
        if receipt.get("target_setup", {}).get("status") == "pending":
            receipt["target_setup"].update(status="failed", failure=str(error))
    finally:
        receipt["elapsed_seconds"] = time.monotonic() - started
        receipt["artifact_sha256"] = {path.name: sha256(path.read_bytes()) for path in output.iterdir() if path.is_file()}
        receipt["artifact_bytes_before_receipt"] = sum(path.stat().st_size for path in output.iterdir() if path.is_file())
        if args.mode != "prepare" and "input_sha256" in receipt:
            try:
                validate_independent_receipt(receipt, provenance)
            except (ValueError, MissingEvidence) as error:
                receipt["status"] = "failed"
                receipt["validation_failure"] = str(error)
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"mode": args.mode, "status": receipt["status"], "failure": receipt.get("failure"), "elapsed_seconds": receipt["elapsed_seconds"]}))
    return receipt["status"] in ("prepared", "completed")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "windows-worker":
        image, name = sys.argv[2:]
        require(name in FUNCTIONS, "unknown worker probe")
        library = ctypes.WinDLL(image)
        function = getattr(library, name)
        function.argtypes, function.restype = [ctypes.c_uint64, ctypes.c_uint64], ctypes.c_uint64
        for line in sys.stdin:
            a, b = (int(value, 16) for value in line.split())
            sys.stdout.buffer.write(f"{function(a, b):x}\n".encode("ascii"))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    capture_parser = sub.add_parser("capture")
    capture_parser.add_argument("--mode", choices=("linux-reference", "darwin", "windows-reference"), required=True)
    capture_parser.add_argument("--expected-revision", required=True)
    capture_parser.add_argument("--output", type=Path, required=True)
    capture_parser.add_argument("--forge", type=Path)
    capture_parser.add_argument("--llvm-bin", type=Path)
    capture_parser.add_argument("--image", type=Path)
    capture_parser.add_argument("--input-receipt", type=Path)
    capture_parser.add_argument("--allow-dirty", action="store_true")
    independent = sub.add_parser("independent", help="CPU.3c input preparation and independent execution")
    independent.add_argument("--mode", choices=("prepare", "darwin", "windows-reference", "linux-reference"), required=True)
    independent.add_argument("--expected-revision", required=True)
    independent.add_argument("--output", type=Path, required=True)
    independent.add_argument("--input-directory", type=Path)
    independent.add_argument("--llvm-bin", type=Path)
    independent.add_argument("--forge", type=Path)
    independent.add_argument("--allow-dirty", action="store_true")
    independent.add_argument("--inject-failure", choices=tuple("lift/" + name for name in FUNCTIONS) +
                             tuple(backend + "/" + name + "/" + stage for backend in ("forge-baseline", "forge-o2")
                                   for name in FUNCTIONS for stage in ("verify", "optimize", "codegen", "link")))
    independent_verify = sub.add_parser("verify-independent", help="validate actual CPU.3c outcomes without assuming success")
    independent_verify.add_argument("--input-directory", type=Path, required=True)
    independent_verify.add_argument("--receipt", type=Path, action="append", required=True)
    independent_verify.add_argument("--require-complete", action="store_true")
    independent_verify.add_argument("--require-control", action="store_true")
    independent_verify.add_argument("--require-contract", choices=("v3",),
                                    help="require the current producer contract for fresh hosted evidence")
    verify = sub.add_parser("verify")
    verify.add_argument("receipt", type=Path)
    verify.add_argument("--allow-dirty", action="store_true", help="development receipts only")
    verify.add_argument("--require-current-sources", action="store_true",
                        help="additional applicability check; historical integrity is independent")
    args = parser.parse_args()
    if args.action == "independent":
        if not independent_capture(args):
            sys.exit(1)
    elif args.action == "verify-independent":
        provenance = json.loads((args.input_directory / "input.json").read_text(), object_pairs_hook=unique_keys)
        validate_input_provenance(provenance, args.input_directory)
        from applicability import validate_independent_contract
        validate_independent_contract(provenance, required=args.require_contract)
        for path in args.receipt:
            receipt = json.loads(path.read_text(), object_pairs_hook=unique_keys)
            validate_independent_receipt(receipt, provenance, require_complete=args.require_complete, artifact_directory=path.parent)
            if args.require_control:
                validate_independence_control(receipt)
        print(f"validated {len(args.receipt)} independent receipts")
    elif args.action == "capture":
        capture(args)
    else:
        receipt = json.loads(args.receipt.read_text(), object_pairs_hook=unique_keys)
        validate_receipt(receipt, allow_dirty=args.allow_dirty)
        if args.require_current_sources:
            require(all(sha256((ROOT / name).read_bytes()) == digest
                        for name, digest in receipt["source_files"].items()), "current producer sources differ")
            history = History(ROOT)
            clean = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", *SOURCE_SCOPE], cwd=ROOT, check=False)
            require(clean.returncode == 0, "working production sources differ from committed HEAD")
            require(all(history.object_id("HEAD", name) == identity
                        for name, identity in receipt["production_source_objects"].items()),
                    "current production source scope differs")
        controls = negative_controls(receipt, allow_dirty=args.allow_dirty)
        require(receipt.get("negative_controls") == controls, "negative-control record mismatch")
        print(f"validated {args.receipt}: {len(controls)} negative controls rejected")


if __name__ == "__main__":
    try:
        main()
    except MissingEvidence as error:
        print(f"incomplete evidence: {error}", file=sys.stderr)
        sys.exit(2)
