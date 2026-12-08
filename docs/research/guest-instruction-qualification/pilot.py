#!/usr/bin/env python3
"""Bounded CPU.3a probe capture; reuse existing pair-harness and exact comparison."""

import argparse
import copy
import ctypes
from datetime import datetime, timezone
import itertools
import json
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
    verify = sub.add_parser("verify")
    verify.add_argument("receipt", type=Path)
    verify.add_argument("--allow-dirty", action="store_true", help="development receipts only")
    verify.add_argument("--require-current-sources", action="store_true",
                        help="additional applicability check; historical integrity is independent")
    args = parser.parse_args()
    if args.action == "capture":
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
