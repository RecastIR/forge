"""Opt-in CPU.3f capture using the existing pair harness and fresh reference.

Larger inputs and new test-only templates are supplemental diagnostics. Existing
qualification.py and its evidence adapters remain the only certification path.
"""

import argparse
import cProfile
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import pstats
import re
import shutil
import subprocess
import sys
import time
import zipfile

from campaigns import (ALGORITHM, COMPARISON, MAX_BATCH, ROOT, SOURCES, TIERS, TEMPLATES, canonical,
                       definition, digest, diversity, expected, mismatch_category, operands, pilot,
                       reduce_chain, require, selection, selections, source_identity, validate_definition)
from unicorn_reference import ReferenceCode, execute
from evidence_revisions import MissingEvidence


def file_identity(path):
    data = path.read_bytes()
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def unavailable(reason):
    return {"status": "unavailable", "reason": reason, "outcomes": [], "batches": []}


def setup_failed(campaign, failure):
    return {"status": "failed", "setup_failure": failure, "batches": [],
            "outcomes": [{"index": row["index"], "input_sha256": digest(row), "status": "not-attempted",
                          "reason": "recorded build/setup failure precedes this configuration's execution"}
                         for row in campaign["inputs"]]}


def setup_process_failure(capture, start, error):
    commands = capture.commands[start:]
    if any(row["status"] != "completed" for row in commands):
        return {"reason": str(error), "commands": commands}
    return None


def input_text(inputs):
    return "".join(f"{a:x} {b:x}\n" for a, b in map(operands, inputs))


def parse_batch(inputs, command, name):
    """Preserve a checked prefix without inventing which guest input crashed."""
    raw = command["stdout"]
    lines = raw.splitlines(keepends=True)
    outcomes = []
    invalid = False
    for row, line in zip(inputs, lines):
        if not re.fullmatch(r"[0-9a-f]{1,16}\n", line):
            invalid = True
            break
        actual = int(line, 16)
        a, b = operands(row)
        wanted = expected(name, a, b)
        outcomes.append({"index": row["index"], "input_sha256": digest(row), "actual": hex(actual),
                         "status": "completed", "mismatch": mismatch_category(name, actual, wanted)})
    if len(lines) > len(inputs):
        invalid = True
    complete = (not invalid and len(outcomes) == len(inputs) and command["status"] == "completed"
                and command["exit_code"] == 0 and command["stderr"] == "")
    first_missing = inputs[len(outcomes)]["index"] if len(outcomes) < len(inputs) else None
    started = command["status"] != "unavailable"
    missing = [{"index": row["index"], "input_sha256": digest(row), "status": "unresolved" if started else "not-attempted",
                "reason": "submitted batch has no complete ordered observation; guest execution not localized" if started else
                          "process could not be started; no guest input attempted"}
               for row in inputs[len(outcomes):]]
    return {"outcomes": outcomes + missing, "complete": complete, "first_missing": first_missing,
            "invalid_output": invalid, "completed": len(outcomes)}


def batches(campaign, command, run, batch_size=MAX_BATCH):
    require(type(batch_size) is int and 1 <= batch_size <= MAX_BATCH, "invalid batch size")
    inputs, outcomes, records = campaign["inputs"], [], []
    interrupted = False
    for start in range(0, len(inputs), batch_size):
        part = inputs[start:start + batch_size]
        if interrupted:
            outcomes.extend({"index": row["index"], "input_sha256": digest(row), "status": "not-attempted",
                             "reason": "earlier batch in this configuration did not complete"} for row in part)
            continue
        actual = run(f"execute/{campaign['name']}/{start}", command, input_text(part))
        parsed = parse_batch(part, actual, campaign["name"])
        outcomes.extend(parsed["outcomes"])
        records.append({"start": start, "count": len(part), "inputs_sha256": digest(part),
                        "command": actual, "first_missing": parsed["first_missing"],
                        "invalid_output": parsed["invalid_output"], "complete": parsed["complete"]})
        interrupted = not parsed["complete"]
    return {"status": "interrupted" if interrupted else "mismatch" if any(row.get("mismatch") for row in outcomes)
            else "completed", "outcomes": outcomes, "batches": records}


def reference(campaign, *, profile=False):
    code = campaign["specimen"]
    raw = bytes.fromhex(code["hex"])
    executable = ReferenceCode(0x100000, raw, len(raw), 0x100000)
    outcomes = []
    try:
        import unicorn
        require(unicorn.__version__ == "2.1.4", "fresh reference requires Unicorn 2.1.4")
    except (ImportError, ValueError) as error:
        return unavailable(str(error))
    profiler = cProfile.Profile() if profile else None
    begin = time.monotonic()
    if profiler:
        profiler.enable()
    try:
        for row in campaign["inputs"]:
            if time.monotonic() - begin > campaign["budgets"]["reference_seconds"]:
                outcomes.append({"index": row["index"], "input_sha256": digest(row), "status": "not-attempted",
                                 "reason": "reference campaign wall-time budget exhausted"})
                continue
            a, b = operands(row)
            try:
                actual = execute(executable, a, b).result
                outcomes.append({"index": row["index"], "input_sha256": digest(row), "actual": hex(actual),
                                 "status": "completed", "mismatch": mismatch_category(campaign["name"], actual,
                                                                                        expected(campaign["name"], a, b))})
            except Exception as error:
                # Fresh instances permit later independent attempts even after a
                # failed input. Keep the real error; do not turn it into agreement.
                outcomes.append({"index": row["index"], "input_sha256": digest(row), "status": "failed",
                                 "error": {"type": type(error).__name__, "message": str(error),
                                           "outcome": getattr(error, "outcome", None)}})
    finally:
        if profiler:
            profiler.disable()
    record = {"status": "failed" if any(row["status"] != "completed" for row in outcomes) else
              "mismatch" if any(row.get("mismatch") for row in outcomes) else "completed",
              "outcomes": outcomes, "batches": [], "seconds": time.monotonic() - begin,
              "identity": {"package": unicorn.__version__, "core": list(unicorn.uc_version()),
                           "model": "pinned default x86-64", "ownership": "one fresh engine per input"}}
    if profiler:
        stats = pstats.Stats(profiler)
        phases = {"creation": ("__init__",), "mapping": ("mem_map", "mem_write"),
                  "initialization": ("reg_write",), "execution": ("emu_start",),
                  "extraction": ("reg_read", "mem_read", "query"), "cleanup": ("__del__", "_release_handle")}
        record["profile"] = {phase: {"calls": sum(v[1] for k, v in stats.stats.items() if k[2] in names and "/unicorn/" in k[0]),
                                      "inclusive_seconds": sum(v[3] for k, v in stats.stats.items()
                                                               if k[2] in names and "/unicorn/" in k[0])}
                             for phase, names in phases.items()}
        record["profile"]["comparison"] = {"inclusive_seconds": sum(v[3] for k, v in stats.stats.items()
            if k[2] in {"expected", "mismatch_category"})}
        record["profile"]["note"] = "cProfile inclusive timings can overlap; cleanup binding may be outside Python profiling"
    return record


def validate_outcomes(campaign, configuration, record):
    inputs = campaign["inputs"]
    if record["status"] == "unavailable":
        require(record["reason"] and not record["outcomes"] and not record["batches"], "contradictory unavailable outcome")
        return {"submitted": 0, "attempted_at_least": 0, "completed": 0, "comparisons": 0,
                "mismatches": 0, "missing": len(inputs), "unresolved_execution": 0}
    if configuration == "unicorn":
        require(record.get("identity") == {"package": "2.1.4", "core": [2, 1, 33621247],
                    "model": "pinned default x86-64", "ownership": "one fresh engine per input"},
                "reference version, core, model or fresh-instance ownership changed")
    outcomes = record["outcomes"]
    require(len(outcomes) == len(inputs), "incomplete observation matrix")
    counts = {"submitted": 0, "attempted_at_least": 0, "completed": 0, "comparisons": 0,
              "mismatches": 0, "missing": 0, "unresolved_execution": 0}
    for row, outcome in zip(inputs, outcomes):
        require(outcome["index"] == row["index"] and outcome["input_sha256"] == digest(row),
                "reordered or incorrectly associated observation")
        require(outcome["status"] in {"completed", "failed", "unresolved", "not-attempted"}, "invalid input outcome")
        if outcome["status"] != "not-attempted":
            counts["submitted"] += 1
        if outcome["status"] != "completed":
            counts["missing"] += 1
            if outcome["status"] == "unresolved":
                counts["unresolved_execution"] += 1
            elif outcome["status"] == "failed" and outcome.get("error", {}).get("outcome"):
                counts["attempted_at_least"] += 1
            require(outcome.get("reason") or outcome.get("error"), "missing outcome reason")
            continue
        a, b = operands(row)
        actual = int(outcome["actual"], 16)
        require(0 <= actual < 1 << 64, "observation outside scalar u64 domain")
        mismatch = mismatch_category(campaign["name"], actual, expected(campaign["name"], a, b))
        require(outcome["mismatch"] == mismatch, "semantic mismatch was hidden or changed")
        counts["completed"] += 1
        counts["attempted_at_least"] += 1
        counts["comparisons"] += 1
        counts["mismatches"] += int(mismatch is not None)
    if record.get("setup_failure"):
        failure = record["setup_failure"]
        require(failure.get("reason") and failure.get("commands"), "build failure lacks diagnostic commands")
        require(not record["batches"] and all(row["status"] == "not-attempted" for row in outcomes),
                "setup failure cannot manufacture attempted guest executions")
        require(any(row["status"] != "completed" for row in failure["commands"]), "build failure has no failed stage")
        derived = "failed"
    elif configuration != "unicorn":
        rebuilt = []
        start = 0
        for batch in record["batches"]:
            require(batch["start"] == start and 1 <= batch["count"] <= MAX_BATCH, "batch ordering changed")
            part = inputs[start:start + batch["count"]]
            require(len(part) == batch["count"] and batch["inputs_sha256"] == digest(part), "batch input identity changed")
            require(batch["command"]["stdin"] == input_text(part), "batch command consumed different inputs")
            parsed = parse_batch(part, batch["command"], campaign["name"])
            require(batch["first_missing"] == parsed["first_missing"] and batch["complete"] == parsed["complete"]
                    and batch["invalid_output"] == parsed["invalid_output"], "batch outcome changed")
            rebuilt.extend(parsed["outcomes"])
            start += len(part)
            if not parsed["complete"]:
                require(batch is record["batches"][-1], "execution continued after interrupted batch")
        require(rebuilt == outcomes[:start] and all(row["status"] == "not-attempted" for row in outcomes[start:]),
                "batch transcript differs from retained per-input outcomes")
        derived = "interrupted" if any(not batch["complete"] for batch in record["batches"]) else \
            "interrupted" if counts["missing"] else "mismatch" if counts["mismatches"] else "completed"
    else:
        derived = "failed" if counts["missing"] else "mismatch" if counts["mismatches"] else "completed"
    require(record["status"] == derived, "configuration status contradicts its actual outcomes")
    return counts


class Capture:
    def __init__(self, output):
        self.output = output.resolve()
        require(not self.output.exists(), "capture needs a fresh output directory")
        self.output.mkdir(parents=True)
        self.commands = []
        self.started = time.monotonic()

    def run(self, label, argv, stdin=None):
        # Reuse the existing independent process capture owner, including its
        # bounded timeout and actual failed/timeout/unavailable process outcomes.
        scratch = {"commands": [], "schema": "forge.cpu3a-pilot.v3"}
        try:
            pilot.independent_command(scratch, label, argv, stdin)
        except ValueError:
            pass
        row = scratch["commands"][-1]
        self.commands.append(row)
        return row

    def checked(self, label, argv, *, inputs=(), outputs=()):
        before = {str(path): file_identity(path) for path in inputs}
        row = self.run(label, argv)
        row["input_artifacts"] = before
        row["output_artifacts"] = {str(path): file_identity(path) for path in outputs if path.is_file()}
        require(row["status"] == "completed", f"{label}: {row['status']}: {row['stderr']}")
        require(len(row["output_artifacts"]) == len(outputs), "successful stage has missing output artifacts")
        return row["stdout"]

    def execute_batches(self, campaign, executable):
        identity = file_identity(executable)
        result = batches(campaign, [executable], self.run)
        require(file_identity(executable) == identity, "executable changed during campaign")
        result["executable_artifact"] = {"path": str(executable.relative_to(self.output)), **identity}
        return result

    def prepare(self, llvm):
        tools = ("llvm-mc", "lld-link", "llvm-nm", "llvm-objcopy", "llvm-objdump")
        identities = {}
        for tool in tools:
            identities[tool] = {"path": str(llvm / tool), **file_identity(llvm / tool),
                                "version": self.checked(tool + "-version", [llvm / tool, "--version"])}
        require("23.1.5" in identities["llvm-mc"]["version"], "campaign assembly requires LLVM 23.1.5")
        # The original source's trailing GNU-stack section is harmless but the
        # new templates must resume .text explicitly in both object formats.
        assembly = (pilot.HERE / "pilot.s").read_text() + "\n.text\n" + TEMPLATES.read_text()
        code = self.output / "campaign.s"
        code.write_text(".set COFF, 1\n" + assembly)
        coff, exe, dll = self.output / "campaign.obj", self.output / "campaign.exe", self.output / "campaign.dll"
        self.checked("assemble-pe", [llvm / "llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj", code, "-o", coff],
                     inputs=(code,), outputs=(coff,))
        names = [row.name for row in selections()]
        common = [llvm / "lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0", "/opt:noref", "/opt:noicf",
                  *["/export:" + name for name in names]]
        self.checked("link-pe", [*common, "/entry:cpuq_add8", "/subsystem:console", "/out:" + str(exe), coff],
                     inputs=(coff,), outputs=(exe,))
        self.checked("link-dll", [*common, "/dll", "/noentry", "/out:" + str(dll), coff], inputs=(coff,), outputs=(dll,))
        # Use the existing bounded PE layout parser and explicit pdata function
        # extents, rather than inferring function sizes from the next export.
        from pe_layout import Layout
        import struct
        payload, payload_dll = exe.read_bytes(), dll.read_bytes()
        layout, other = Layout(payload), Layout(payload_dll)
        inspection = self.checked("inspect-specimens", [llvm / "llvm-objdump", "-d", exe], inputs=(exe,))
        (self.output / "instructions.txt").write_text(inspection)
        header = self.checked("symbol-inventory", [llvm / "llvm-nm", "--format=posix", "--print-size", coff], inputs=(coff,))
        # The original owner validates the seven byte identities independently;
        # new templates get explicit extent records from the COFF symbols.
        offsets = {}
        for line in header.splitlines():
            fields = line.split()
            if fields and fields[0] in names:
                offsets[fields[0]] = int(fields[2], 16)
        require(set(offsets) == set(names), "missing campaign symbol")
        text_rva = next(start for size, start, raw_size, offset in layout.sections
                        if start == 0x1000)
        pdata_rva, pdata_size = struct.unpack_from("<II", payload, layout.opt + 112 + 3 * 8)
        pdata_offset = layout.file_offset(pdata_rva)
        extents = {}
        for offset in range(pdata_offset, pdata_offset + pdata_size, 12):
            start, end, _ = struct.unpack_from("<III", payload, offset)
            extents[start] = end
        bodies = {}
        for name, offset in offsets.items():
            start = text_rva + offset
            require(start in extents, "specimen has no Windows function extent")
            end = extents[start]
            raw = payload[layout.file_offset(start):layout.file_offset(start) + end - start]
            twin = payload_dll[other.file_offset(start):other.file_offset(start) + end - start]
            require(raw and raw == twin, "EXE/DLL specimen bytes differ")
            bodies[name] = {"rva": start, "end_rva": end, "hex": raw.hex(),
                            "sha256": hashlib.sha256(raw).hexdigest()}
            block = re.search(r"(?m)^[0-9a-f]+ <" + re.escape(name) + r">:\n(.*?)(?=\n\n|\Z)", inspection, re.S)
            require(block is not None, "missing ordered instruction disassembly")
            bodies[name]["ordered_disassembly"] = block[1].strip().splitlines()
        self.assembly, self.bodies, self.llvm, self.tools = assembly, bodies, llvm, identities
        return bodies

    def linux_references(self):
        if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
            return {}, "supplemental hardware reference requires Linux x86-64"
        llvm = self.llvm
        assembly = self.output / "linux.s"
        assembly.write_text(".set COFF, 0\n" + self.assembly)
        obj, raw, harness = self.output / "linux.o", self.output / "linux.bin", self.output / "harness.o"
        self.checked("assemble-linux", [llvm / "llvm-mc", "-triple=x86_64-unknown-linux-gnu", "-filetype=obj",
                                        assembly, "-o", obj], inputs=(assembly,), outputs=(obj,))
        self.checked("linux-text", [llvm / "llvm-objcopy", "--only-section=.text", "-O", "binary", obj, raw],
                     inputs=(obj,), outputs=(raw,))
        symbols = self.checked("linux-symbols", [llvm / "llvm-nm", "--format=posix", "--print-size", obj], inputs=(obj,))
        text = raw.read_bytes()
        for line in symbols.splitlines():
            fields = line.split()
            if fields and fields[0] in self.bodies:
                offset, extent = int(fields[2], 16), int(fields[3], 16)
                require(text[offset:offset + extent].hex() == self.bodies[fields[0]]["hex"],
                        "supplemental reference differs from exact PE specimen")
        compiler = Path(shutil.which("g++") or "g++")
        self.tools["g++"] = {"path": str(compiler), **file_identity(compiler),
                             "version": self.checked("reference-compiler-version", [compiler, "--version"])}
        self.checked("compile-reference-harness", [compiler, "-std=c++20", "-O2", "-c",
                                                  ROOT / "tests/support/native_harness.cpp", "-o", harness],
                     inputs=(ROOT / "tests/support/native_harness.cpp",), outputs=(harness,))
        executables = {}
        for name in self.bodies:
            bridge = self.output / (name + "-bridge.s")
            # Exact CPU.3c bridge with one reviewed test-only symbol substitution.
            original = name if name in pilot.FUNCTIONS else "cpuq_add8"
            bridge.write_text(pilot.independent_linux_bridge(original).replace("call " + original, "call " + name))
            exe = self.output / (name + ".linux")
            self.checked("link-reference/" + name, [compiler, harness, obj, bridge, "-o", exe],
                         inputs=(harness, obj, bridge), outputs=(exe,))
            executables[name] = exe
        return executables, None

    def targets(self, forge, revision):
        """Reuse CPU.3c v3 prerequisite validators and the ordinary native path."""
        if forge is None or (platform.system(), platform.machine()) != ("Darwin", "arm64"):
            return {}, "native Darwin ARM64 and its tested CPU.3c v3 producer were not available"
        from applicability import (INDEPENDENT_LLVM_DISTRIBUTION, validate_independent_forge,
                                   validate_independent_host_compiler, validate_independent_host_sdk,
                                   validate_independent_native_producer, validate_independent_tool)
        forge, llvm = forge.resolve(), self.llvm
        producer = json.loads((forge.parent / "producer.json").read_bytes())
        validate_independent_native_producer(producer, revision)
        validate_independent_forge(producer, file_identity(forge)["sha256"])
        distribution = {**INDEPENDENT_LLVM_DISTRIBUTION, "sha256": os.environ.get("FORGE_LLVM_SHA256")}
        for name in ("opt", "llc"):
            row = self.run("target-" + name + "-version", [llvm / name, "--version"])
            validate_independent_tool(name, row, file_identity(llvm / name)["sha256"], distribution, producer)
            self.tools[name] = {"path": str(llvm / name), **file_identity(llvm / name), "version": row["stdout"]}
        validate_independent_host_compiler(producer, self.run("host-cxx-version", ["xcrun", "clang++", "--version"]))
        validate_independent_host_sdk(producer, self.run("host-sdk-version", ["xcrun", "--sdk", "macosx", "--show-sdk-version"]))
        (self.output / "producer.json").write_bytes((forge.parent / "producer.json").read_bytes())
        harness = self.output / "target-harness.o"
        self.checked("compile-target-harness", ["xcrun", "clang++", "-std=c++20", "-O2", "-c",
                                               ROOT / "tests/support/native_harness.cpp", "-o", harness],
                     inputs=(ROOT / "tests/support/native_harness.cpp",), outputs=(harness,))
        self.native = {"forge_path": str(forge), "forge_sha256": file_identity(forge)["sha256"],
                       "producer": producer, "llvm_distribution": distribution}
        executables = {}
        for name, body in self.bodies.items():
            ir = self.output / (name + ".ll")
            start = len(self.commands)
            try:
                self.checked("lift/" + name, [forge, "lift", self.output / "campaign.exe", "--rva", hex(body["rva"]),
                                              "--signature", "i64(i64,i64)", "--output", ir],
                             inputs=(self.output / "campaign.exe",), outputs=(ir,))
            except ValueError as error:
                for variant in ("forge-baseline", "forge-o2"):
                    executables[name, variant] = {"reason": str(error), "commands": self.commands[start:]}
                continue
            for variant, passes in (("forge-baseline", "verify"), ("forge-o2", "verify,default<O2>,verify")):
                source = self.output / (name + "." + variant + ".ll")
                obj, exe = source.with_suffix(".o"), source.with_suffix(".native")
                start = len(self.commands)
                try:
                    self.checked(variant + "/" + name + "/verify", [llvm / "opt", "-S", "-passes=" + passes, ir, "-o", source],
                                 inputs=(ir,), outputs=(source,))
                    self.checked(variant + "/" + name + "/codegen", [llvm / "llc", "-O=2", "-filetype=obj", source, "-o", obj],
                                 inputs=(source,), outputs=(obj,))
                    self.checked(variant + "/" + name + "/link", ["xcrun", "clang++", harness, obj, "-o", exe],
                                 inputs=(harness, obj), outputs=(exe,))
                    executables[name, variant] = exe
                except ValueError as error:
                    executables[name, variant] = {"reason": str(error), "commands": self.commands[start:]}
        return executables, None

    def historical_targets(self):
        """Measured compile-once experiment on validated, explicitly old IR.

        This never fills a current native cell. Keep the v2 producer and all its
        original guarantees and limitations; do not relabel it as a v3 capture.
        """
        require((platform.system(), platform.machine()) == ("Linux", "x86_64"),
                "historical target experiment requires supplemental Linux x64")
        root = pilot.HERE / "evidence"
        input_archive = root / "cpu3c-run415-inputs-a1.zip"
        target_archive = root / "cpu3c-run415-target-a1.zip"
        inputs, targets = self.output / "historical-inputs", self.output / "historical-targets"
        for archive_path, directory, prefix in ((input_archive, inputs, ""), (target_archive, targets, "ordinary/")):
            directory.mkdir()
            with zipfile.ZipFile(archive_path) as archive:
                for member in archive.infolist():
                    if not member.filename.startswith(prefix) or member.is_dir():
                        continue
                    name = member.filename[len(prefix):]
                    require(Path(name).name == name and name not in {"", ".", ".."}, "unexpected historical archive path")
                    require(member.file_size < 8 * 1024 * 1024, "historical payload exceeds bounded profile")
                    (directory / name).write_bytes(archive.read(member))
        provenance = json.loads((inputs / "input.json").read_bytes())
        receipt = json.loads((targets / "receipt.json").read_bytes())
        pilot.validate_input_provenance(provenance, inputs)
        pilot.validate_independent_receipt(receipt, provenance, require_complete=True, artifact_directory=targets)
        for name in pilot.FUNCTIONS:
            require(provenance["images"]["exe"]["code"][name]["hex"] == self.bodies[name]["hex"],
                    "historical target specimen differs from generated campaign")
        historical = {"source_revision": receipt["source_revision"], "contract": receipt["schema"],
                           "input_archive": file_identity(input_archive), "target_archive": file_identity(target_archive),
                           "current_applicability": "not-current; no native qualification credit",
                           "codegen_override": ["-mtriple=x86_64-unknown-linux-gnu", "-relocation-model=pic"],
                           "scope": "validated historical production IR; new supplemental execution with generated inputs"}
        if "g++" not in self.tools:
            compiler = Path(shutil.which("g++") or "g++")
            self.tools["g++"] = {"path": str(compiler), **file_identity(compiler),
                                 "version": self.checked("reference-compiler-version", [compiler, "--version"])}
        llvm = self.llvm
        for tool in ("opt", "llc"):
            self.tools[tool] = {"path": str(llvm / tool), **file_identity(llvm / tool),
                                "version": self.checked("historical-" + tool + "-version", [llvm / tool, "--version"])}
            require("23.1.5" in self.tools[tool]["version"], "historical code generation requires pinned LLVM")
        harness = self.output / "historical-harness.o"
        self.checked("compile-historical-harness", ["g++", "-std=c++20", "-O2", "-c",
                                                   ROOT / "tests/support/native_harness.cpp", "-o", harness],
                     inputs=(ROOT / "tests/support/native_harness.cpp",), outputs=(harness,))
        self.historical = historical
        executables = {}
        for name in pilot.FUNCTIONS:
            ir = targets / (name + ".ll")
            for variant, passes in (("baseline", "verify"), ("o2", "verify,default<O2>,verify")):
                stem = self.output / (name + ".historical-linux-" + variant)
                source, obj, exe = Path(str(stem) + ".ll"), Path(str(stem) + ".o"), Path(str(stem) + ".native")
                label = "historical-linux-" + variant + "/" + name
                start = len(self.commands)
                try:
                    self.checked(label + "/opt", [llvm / "opt", "-S", "-passes=" + passes, ir, "-o", source],
                                 inputs=(ir,), outputs=(source,))
                    self.checked(label + "/codegen", [llvm / "llc", "-O=2", "-mtriple=x86_64-unknown-linux-gnu",
                                                       "-relocation-model=pic", "-filetype=obj", source, "-o", obj],
                                 inputs=(source,), outputs=(obj,))
                    self.checked(label + "/link", ["g++", harness, obj, "-o", exe], inputs=(harness, obj), outputs=(exe,))
                    executables[name, "historical-linux-" + variant] = exe
                except ValueError as error:
                    executables[name, "historical-linux-" + variant] = {"reason": str(error), "commands": self.commands[start:]}
        return executables


def reduction_control(campaign):
    original = bytes.fromhex(campaign["specimen"]["hex"])
    # ADC r8d,r9d -> ADD r8d,r9d changes only carry consumption, in a copied
    # specimen. Neither production lowering nor the original specimen changes.
    before, after = bytes.fromhex("4511c8"), bytes.fromhex("4501c8")
    require(original.count(before) == 1, "mutation no longer identifies exactly one ADC")
    mutant = original.replace(before, after)
    code = ReferenceCode(0x100000, mutant, len(mutant), 0x100000)
    failing = next((row for row in campaign["inputs"] if sum(value & 0xffffffff for value in operands(row)) > 0xffffffff), None)
    require(failing is not None, "selected campaign has no carry-producing input")
    a, b = operands(failing)
    actual = execute(code, a, b).result
    wanted = expected("cpuq_chain32", a, b)
    reduced = reduce_chain(a, b, lambda left, right: execute(code, left, right).result)
    return {"schema": "forge.cpu3f-failure.v1", "kind": "executed-test-only-semantic-mutation",
            "qualification_evidence": False, "campaign_identity": campaign["identity"],
            "campaign_definition": {key: value for key, value in campaign.items() if key != "inputs"},
            "generator": campaign["generator"], "original_index": failing["index"], "input": failing,
            "original_specimen": campaign["specimen"], "mutant_specimen": {"hex": mutant.hex(),
                "sha256": hashlib.sha256(mutant).hexdigest()}, "initial_state": campaign["initial_state"],
            "expected": hex(wanted), "actual": hex(actual), "configuration": "unicorn-test-mutation",
            "category": mismatch_category("cpuq_chain32", actual, wanted), "reduction": reduced,
            "native_artifacts": "not applicable to copied x86 reference mutation; no production miscompilation hook"}


def replay_failure(record):
    require(record["schema"] == "forge.cpu3f-failure.v1", "unknown failure record")
    descriptor = record["campaign_definition"]
    require(record["generator"] == descriptor["generator"] and
            record["generator"]["source_sha256"] == source_identity(), "failure source/generator reassessment required")
    generator = record["generator"]
    from campaigns import generate
    rebuilt = {**descriptor, "inputs": generate("cpuq_chain32", generator["count"], int(generator["seed"], 16), mode=generator["mode"])}
    validate_definition(rebuilt, current_sources=source_identity())
    require(rebuilt["identity"] == record["campaign_identity"] and rebuilt["name"] == "cpuq_chain32",
            "failure belongs to another campaign")
    index = record["original_index"]
    require(type(index) is int and 0 <= index < len(rebuilt["inputs"]) and rebuilt["inputs"][index] == record["input"],
            "failure does not identify the recorded original input")
    require(record["initial_state"] == rebuilt["initial_state"] and record["original_specimen"] == rebuilt["specimen"],
            "failure architectural state/specimen changed")
    if "source_revision" in record:
        from evidence_revisions import History
        committed = History(ROOT).read_many(record["source_revision"], SOURCES)
        require({path: hashlib.sha256(data).hexdigest() for path, data in committed.items()} == source_identity(),
                "failure producer revision differs")
    body = record["mutant_specimen"]
    data = bytes.fromhex(body["hex"])
    require(hashlib.sha256(data).hexdigest() == body["sha256"], "failure specimen changed")
    original = bytes.fromhex(record["original_specimen"]["hex"])
    require(original.count(bytes.fromhex("4511c8")) == 1 and data == original.replace(bytes.fromhex("4511c8"), bytes.fromhex("4501c8")),
            "failure does not contain the declared test-only carry mutation")
    code = ReferenceCode(0x100000, data, len(data), 0x100000)
    a, b = operands(record["input"])
    actual = execute(code, a, b).result
    require(hex(actual) == record["actual"] and hex(expected("cpuq_chain32", a, b)) == record["expected"],
            "original failure no longer reproduces")
    original_category = mismatch_category("cpuq_chain32", actual, expected("cpuq_chain32", a, b))
    reduction = record["reduction"]
    require(reduction["original"] == [hex(a), hex(b)] and type(reduction["budget"]) is int
            and 1 <= reduction["budget"] <= 512 and len(reduction["attempts"]) <= reduction["budget"], "reduction budget/original changed")
    a, b = [int(value, 16) for value in record["reduction"]["reduced"]]
    reduced = execute(code, a, b).result
    category = mismatch_category("cpuq_chain32", reduced, expected("cpuq_chain32", a, b))
    require(category == original_category == record["category"] == record["reduction"]["category"] and category is not None,
            "reduced case fails differently")
    require(hex(reduced) == reduction["final_actual"] and hex(expected("cpuq_chain32", a, b)) == reduction["final_expected"],
            "retained reduced observation differs from execution")
    return {"original": record["actual"], "reduced": hex(reduced), "category": category,
            "executions": 2, "earlier_successful_inputs_replayed": 0}


def qualification_diagnostics(rows):
    """Attach domain-extension diagnostics to an unmodified authoritative report."""
    from qualification import ASSOCIATIONS, BASELINE, evaluate, read_json
    from qualification_evidence import CONFIGURATIONS, load_catalog
    cases, metadata = load_catalog()
    report = evaluate(read_json(ASSOCIATIONS), cases, CONFIGURATIONS, read_json(BASELINE))
    report.update(mode="structural-only", evidence=metadata)
    report["supplemental_campaigns"] = [{"campaign": row["definition"]["identity"],
        "qualification": row["definition"]["qualification"], "accounting": row["accounting"]} for row in rows]
    return report


def compact_failures(row, source_revision, toolchain):
    """Keep the first established divergence per failed configuration compact.

    Every failure remains in the full outcome matrix. Process interruptions
    retain their bounded batch, without claiming a particular input caused it.
    """
    campaign = row["definition"]
    result = {}
    for config, outcome in row["configurations"].items():
        if outcome["status"] not in {"failed", "mismatch", "interrupted"}:
            continue
        failure = {"schema": "forge.cpu3f-case.v1", "source_revision": source_revision,
                   "campaign_identity": campaign["identity"], "generator": campaign["generator"],
                   "specimen": campaign["specimen"], "name": campaign["name"], "initial_state": campaign["initial_state"],
                   "configuration": config, "toolchain": toolchain, "qualification_evidence": False}
        mismatch = next((value for value in outcome["outcomes"] if value.get("mismatch")), None)
        if mismatch is not None:
            index = mismatch["index"]
            selected = campaign["inputs"][index]
            failure.update(kind="semantic-mismatch", original_index=index, input=selected,
                           expected=hex(expected(campaign["name"], *operands(selected))), actual=mismatch,
                           reference_and_target_outcomes={key: next((item for item in value["outcomes"] if item["index"] == index),
                                {"status": value["status"], "reason": value.get("reason")})
                                for key, value in row["configurations"].items()},
                           executable_artifact=outcome.get("executable_artifact"))
        else:
            batch = next((batch for batch in outcome["batches"] if not batch["complete"]), None)
            first = next((value for value in outcome["outcomes"] if value["status"] != "completed"), None)
            selected = campaign["inputs"][batch["start"]:batch["start"] + batch["count"]] if batch else \
                [campaign["inputs"][first["index"]]] if first is not None else []
            indices = {value["index"] for value in selected}
            failure.update(kind="interrupted-batch" if batch else "reference-or-setup-failure", batch=batch,
                           inputs=selected,
                           first_missing=batch["first_missing"] if batch else None,
                           actual={"status": outcome["status"], "setup_failure": outcome.get("setup_failure"),
                                   "outcomes": [value for value in outcome["outcomes"] if value["index"] in indices]},
                           attribution="No particular guest instruction is identified as the cause")
        result[f"failures/{campaign['name']}-{config}.json"] = failure
    return result


def replay_case(path, directory):
    """Replay one retained semantic divergence without earlier guest executions."""
    validate_capture(directory)
    record = json.loads((directory / "capture.json").read_bytes())
    relative = str(path.resolve().relative_to(directory.resolve()))
    require(relative in record["failure_cases"], "case is not retained by this validated capture")
    case = json.loads(path.read_bytes())
    require(case["kind"] == "semantic-mismatch", "this failure has a bounded batch/setup record, not an isolated semantic divergence")
    value = case["input"]
    if case["configuration"] == "unicorn":
        raw = bytes.fromhex(case["specimen"]["hex"])
        actual = execute(ReferenceCode(0x100000, raw, len(raw), 0x100000), *operands(value)).result
    else:
        require((platform.system(), platform.machine()) == (record["host"]["system"], record["host"]["machine"]),
                "native reproduction requires the recorded execution platform")
        executable = directory / case["executable_artifact"]["path"]
        scratch = {"schema": "forge.cpu3a-pilot.v3", "commands": []}
        pilot.independent_command(scratch, "replay-one-input", [executable], input_text([value]))
        parsed = parse_batch([value], scratch["commands"][0], case["name"])
        require(parsed["complete"], "isolated replay did not complete")
        actual = int(parsed["outcomes"][0]["actual"], 16)
    require(hex(actual) == case["actual"]["actual"] and
            mismatch_category(case["name"], actual, int(case["expected"], 16)) == case["actual"]["mismatch"],
            "isolated replay did not reproduce the original mismatch")
    controls = 2 if "failure.json" in record.get("artifacts", {}) else 0
    return {"reproduced": True, "original_index": case["original_index"], "expected": case["expected"],
            "actual": hex(actual), "configuration": case["configuration"],
            "selected_case_guest_executions": 1, "validation_control_guest_executions": controls,
            "guest_executions": 1 + controls, "earlier_successful_inputs_replayed": 0}


def validate_artifacts(directory, artifacts):
    for name, identity in artifacts.items():
        path = (directory / name).resolve()
        require(directory.resolve() in path.parents and path.is_file(), "missing or escaping evidence artifact")
        require(file_identity(path) == identity, "changed evidence artifact: " + name)


def validate_payload_bindings(directory, record):
    """Verify required recoverable payloads and their actual stage relationships."""
    import struct
    from pe_layout import Layout
    artifacts = record["artifacts"]
    required = {"campaign.s", "campaign.obj", "campaign.exe", "campaign.dll", "instructions.txt", "qualification.json"}
    require(required <= artifacts.keys(), "missing required recoverable campaign artifacts")
    saved = Path(record["output_directory"])
    source_root = Path(record["source_root"])
    tools = record["toolchain"]

    def captured_path(name):
        return str(saved / name)

    def stage(label, argv, inputs, outputs):
        matches = [row for row in record["commands"] if row["label"] == label]
        require(len(matches) == 1, "missing or duplicate production stage: " + label)
        row = matches[0]
        require(row["status"] == "completed" and row["exit_code"] == 0 and row["argv"] == argv,
                "production stage invocation differs: " + label)
        identities = {}
        for name in inputs:
            if name == "@harness-source":
                identities[str(source_root / "tests/support/native_harness.cpp")] = file_identity(ROOT / "tests/support/native_harness.cpp")
            else:
                require(name in artifacts, "missing stage input payload: " + name)
                identities[captured_path(name)] = artifacts[name]
        require(row.get("input_artifacts") == identities, "stage consumed different artifacts: " + label)
        require(set(outputs) <= artifacts.keys(), "missing stage output payload: " + label)
        require(row.get("output_artifacts") == {captured_path(name): artifacts[name] for name in outputs},
                "stage produced different artifacts: " + label)
        return row

    source = ".set COFF, 1\n" + (pilot.HERE / "pilot.s").read_text() + "\n.text\n" + TEMPLATES.read_text()
    require((directory / "campaign.s").read_text() == source, "prepared specimen source differs from committed owners")
    mc, linker = tools["llvm-mc"]["path"], tools["lld-link"]["path"]
    stage("assemble-pe", [mc, "-triple=x86_64-pc-windows-msvc", "-filetype=obj", captured_path("campaign.s"), "-o",
                          captured_path("campaign.obj")], ("campaign.s",), ("campaign.obj",))
    common = [linker, "/threads:1", "/nodefaultlib", "/timestamp:0", "/opt:noref", "/opt:noicf",
              *["/export:" + spec.name for spec in selections()]]
    stage("link-pe", [*common, "/entry:cpuq_add8", "/subsystem:console", "/out:" + captured_path("campaign.exe"),
                      captured_path("campaign.obj")], ("campaign.obj",), ("campaign.exe",))
    stage("link-dll", [*common, "/dll", "/noentry", "/out:" + captured_path("campaign.dll"), captured_path("campaign.obj")],
          ("campaign.obj",), ("campaign.dll",))
    disassembly = stage("inspect-specimens", [tools["llvm-objdump"]["path"], "-d", captured_path("campaign.exe")],
                        ("campaign.exe",), ())["stdout"]
    require((directory / "instructions.txt").read_text() == disassembly, "retained instruction order differs")
    for row in record["campaigns"]:
        campaign = row["definition"]
        name, body = campaign["name"], campaign["specimen"]
        start, end = body["rva"], body["end_rva"]
        for filename in ("campaign.exe", "campaign.dll"):
            payload = (directory / filename).read_bytes()
            layout = Layout(payload)
            rva, size = struct.unpack_from("<II", payload, layout.opt + 112 + 24)
            offset = layout.file_offset(rva)
            extents = [struct.unpack_from("<III", payload, at)[:2] for at in range(offset, offset + size, 12)]
            require(extents.count((start, end)) == 1, "specimen does not match one retained PE extent")
            raw = payload[layout.file_offset(start):layout.file_offset(start) + end - start]
            require(raw.hex() == body["hex"], "specimen bytes differ from retained PE")
        block = re.search(r"(?m)^[0-9a-f]+ <" + re.escape(name) + r">:\n(.*?)(?=\n\n|\Z)", disassembly, re.S)
        require(block is not None and block[1].strip().splitlines() == body["ordered_disassembly"],
                "specimen ordered instructions differ")
        for config, outcome in row["configurations"].items():
            if config == "unicorn" or not outcome["batches"]:
                continue
            executable = outcome.get("executable_artifact", {})
            relative = executable.get("path")
            require(relative in artifacts and {k: v for k, v in executable.items() if k != "path"} == artifacts[relative],
                    "missing or changed retained execution artifact")
            require(all(batch["command"]["argv"] == [captured_path(relative)] for batch in outcome["batches"]),
                    "execution command differs from retained executable")
            require(all(batch["command"] in record["commands"] for batch in outcome["batches"]),
                    "batch not found in actual process capture")
            if config == "native-linux-x64":
                require(relative == name + ".linux", "supplemental executable belongs to another specimen")
                bridge = name + "-bridge.s"
                original = name if name in pilot.FUNCTIONS else "cpuq_add8"
                require((directory / bridge).read_text() == pilot.independent_linux_bridge(original).replace("call " + original, "call " + name),
                        "supplemental bridge selected another specimen")
                stage("link-reference/" + name, [tools["g++"]["path"], captured_path("harness.o"), captured_path("linux.o"),
                      captured_path(bridge), "-o", captured_path(relative)], ("harness.o", "linux.o", bridge), (relative,))
            elif config in {"forge-baseline", "forge-o2", "historical-linux-baseline", "historical-linux-o2"}:
                historical = config.startswith("historical-")
                original_ir = ("historical-targets/" if historical else "") + name + ".ll"
                ir, obj = name + "." + config + ".ll", name + "." + config + ".o"
                require(relative == name + "." + config + ".native", "target variant belongs to another specimen")
                passes = "verify,default<O2>,verify" if config.endswith("o2") else "verify"
                label = config + "/" + name
                stage(label + ("/opt" if historical else "/verify"), [tools["opt"]["path"], "-S", "-passes=" + passes,
                      captured_path(original_ir), "-o", captured_path(ir)], (original_ir,), (ir,))
                override = ["-mtriple=x86_64-unknown-linux-gnu", "-relocation-model=pic"] if historical else []
                stage(label + "/codegen", [tools["llc"]["path"], "-O=2", *override, "-filetype=obj", captured_path(ir), "-o",
                      captured_path(obj)], (ir,), (obj,))
                harness = "historical-harness.o" if historical else "target-harness.o"
                compiler = ["g++"] if historical else ["xcrun", "clang++"]
                stage(label + "/link", [*compiler, captured_path(harness), captured_path(obj), "-o", captured_path(relative)],
                      (harness, obj), (relative,))
                if not historical:
                    native = record["native_target_provenance"]
                    stage("lift/" + name, [native["forge_path"], "lift", captured_path("campaign.exe"), "--rva", hex(start),
                          "--signature", "i64(i64,i64)", "--output", captured_path(original_ir)], ("campaign.exe",), (original_ir,))
            else:
                raise ValueError("no implemented campaign producer for " + config)
    if any(row["configurations"]["native-linux-x64"]["batches"] for row in record["campaigns"]):
        require((directory / "linux.s").read_text() == source.replace(".set COFF, 1\n", ".set COFF, 0\n", 1),
                "supplemental assembly differs from guest specimen source")
        stage("assemble-linux", [mc, "-triple=x86_64-unknown-linux-gnu", "-filetype=obj", captured_path("linux.s"), "-o",
                                captured_path("linux.o")], ("linux.s",), ("linux.o",))
        stage("linux-text", [tools["llvm-objcopy"]["path"], "--only-section=.text", "-O", "binary", captured_path("linux.o"),
                            captured_path("linux.bin")], ("linux.o",), ("linux.bin",))
        symbols = stage("linux-symbols", [tools["llvm-nm"]["path"], "--format=posix", "--print-size", captured_path("linux.o")],
                        ("linux.o",), ())["stdout"]
        text = (directory / "linux.bin").read_bytes()
        bodies = {row["definition"]["name"]: row["definition"]["specimen"] for row in record["campaigns"]}
        found = set()
        for line in symbols.splitlines():
            fields = line.split()
            if fields and fields[0] in bodies:
                offset, size = int(fields[2], 16), int(fields[3], 16)
                require(text[offset:offset + size].hex() == bodies[fields[0]]["hex"], "retained ELF/PE specimen bodies differ")
                require(fields[0] not in found, "duplicate supplemental ELF symbol")
                found.add(fields[0])
        require(found == set(bodies), "missing supplemental ELF specimen")
        stage("compile-reference-harness", [tools["g++"]["path"], "-std=c++20", "-O2", "-c",
              str(source_root / "tests/support/native_harness.cpp"), "-o", captured_path("harness.o")], ("@harness-source",), ("harness.o",))
    historical_executed = any(outcome["batches"] for row in record["campaigns"] for config, outcome in row["configurations"].items()
                              if config.startswith("historical-linux-"))
    require(not historical_executed or record.get("historical_target_provenance"), "missing historical target producer provenance")
    if record.get("historical_target_provenance"):
        inputs, targets = directory / "historical-inputs", directory / "historical-targets"
        provenance = json.loads((inputs / "input.json").read_bytes())
        receipt = json.loads((targets / "receipt.json").read_bytes())
        pilot.validate_input_provenance(provenance, inputs)
        pilot.validate_independent_receipt(receipt, provenance, require_complete=True, artifact_directory=targets)
        require(record["historical_target_provenance"]["source_revision"] == receipt["source_revision"],
                "historical target relabeled as another revision")
        for row in record["campaigns"]:
            name = row["definition"]["name"]
            if name in pilot.FUNCTIONS:
                require(row["definition"]["specimen"]["hex"] == provenance["images"]["exe"]["code"][name]["hex"],
                        "historical producer translated different specimen bytes")
        stage("compile-historical-harness", ["g++", "-std=c++20", "-O2", "-c", str(source_root / "tests/support/native_harness.cpp"),
              "-o", captured_path("historical-harness.o")], ("@harness-source",), ("historical-harness.o",))
    native_executed = any(outcome["batches"] for row in record["campaigns"] for config, outcome in row["configurations"].items()
                         if config in {"forge-baseline", "forge-o2"})
    require(not native_executed or record.get("native_target_provenance"), "missing native target producer provenance")
    if record.get("native_target_provenance"):
        from applicability import (validate_independent_forge, validate_independent_native_producer,
                                   validate_independent_host_compiler, validate_independent_host_sdk,
                                   validate_independent_tool)
        require("producer.json" in artifacts and record["host"]["system"] == "Darwin" and record["host"]["machine"] == "arm64",
                "native target requires its actual platform and retained producer")
        native = record["native_target_provenance"]
        producer = json.loads((directory / "producer.json").read_bytes())
        require(producer == native["producer"], "native producer differs from retained payload")
        validate_independent_native_producer(producer, record["source_revision"])
        validate_independent_forge(producer, native["forge_sha256"])
        for label, validate in (("host-cxx-version", validate_independent_host_compiler),
                                ("host-sdk-version", validate_independent_host_sdk)):
            rows = [row for row in record["commands"] if row["label"] == label]
            require(len(rows) == 1, "missing native prerequisite")
            validate(producer, rows[0])
        for name in ("opt", "llc"):
            rows = [row for row in record["commands"] if row["label"] == "target-" + name + "-version"]
            require(len(rows) == 1, "missing native tool prerequisite")
            validate_independent_tool(name, rows[0], tools[name]["sha256"], native["llvm_distribution"], producer)
        stage("compile-target-harness", ["xcrun", "clang++", "-std=c++20", "-O2", "-c",
              str(source_root / "tests/support/native_harness.cpp"), "-o", captured_path("target-harness.o")],
              ("@harness-source",), ("target-harness.o",))


def validate_capture(directory, *, current_sources=False):
    from manifests import unique_keys
    from evidence_revisions import History
    record = json.loads((directory / "capture.json").read_bytes(), object_pairs_hook=unique_keys)
    require(record["schema"] == "forge.cpu3f-capture.v1" and record["qualification_evidence"] is False,
            "invalid campaign capture")
    require(record["identity"] == digest({k: v for k, v in record.items() if k != "identity"}), "capture identity changed")
    validate_artifacts(directory, record["artifacts"])
    validate_payload_bindings(directory, record)
    require(record["campaigns"] and len(record["campaigns"]) == len(selections()), "incomplete campaign specimen matrix")
    require({row["definition"]["name"] for row in record["campaigns"]} == {spec.name for spec in selections()},
            "missing or duplicate campaign specimen")
    history = History(ROOT)
    committed = history.read_many(record["source_revision"], SOURCES)
    require({path: hashlib.sha256(data).hexdigest() for path, data in committed.items()} == record["source_sha256"],
            "recorded producer source identity differs from committed source")
    # Never interpret historical captures with a silently changed oracle. Replay
    # from the producing source checkout is the intentionally bounded policy.
    require(record["source_sha256"] == source_identity(), "historical replay requires its exact producing source checkout")
    sources = source_identity() if current_sources else None
    summaries = []
    for row in record["campaigns"]:
        campaign = row["definition"]
        require(campaign["generator"]["source_sha256"] == record["source_sha256"], "campaign producer identity differs")
        validate_definition(campaign, current_sources=sources)
        require(set(row["configurations"]) == set(campaign["required_configurations"] + campaign["supplemental_configurations"]),
                "missing required reference, baseline or O2 configuration")
        accounting = {config: validate_outcomes(campaign, config, outcome)
                      for config, outcome in row["configurations"].items()}
        require(accounting == row["accounting"], "summary not derived from underlying observations")
        require(row["diversity"] == diversity(campaign["name"], campaign["inputs"]), "incorrect unique input accounting")
        summaries.append(accounting)
    failures = {}
    for row in record["campaigns"]:
        failures.update(compact_failures(row, record["source_revision"], record["toolchain"]))
    require(record["failure_cases"] == sorted(failures), "compact failure inventory differs from observed outcomes")
    for name, expected_failure in failures.items():
        require(name in record["artifacts"] and json.loads((directory / name).read_bytes()) == expected_failure,
                "compact failure omitted or changed actual input/outcomes")
    if "failure.json" in record["artifacts"]:
        failure = json.loads((directory / "failure.json").read_bytes())
        require(failure.get("source_revision") == record["source_revision"], "failure producer revision is missing or different")
        require(failure["campaign_identity"] in {row["definition"]["identity"] for row in record["campaigns"]},
                "retained failure belongs to another campaign")
        replay_failure(failure)
    required = [(outcome, row["accounting"][config]) for row in record["campaigns"]
                for config, outcome in row["configurations"].items()
                if config in row["definition"]["required_configurations"]]
    unsuccessful = any(outcome["status"] in {"failed", "interrupted", "mismatch"}
                       for row in record["campaigns"] for outcome in row["configurations"].values())
    return {"campaigns": len(summaries), "inputs": sum(len(row["definition"]["inputs"]) for row in record["campaigns"]),
            "execution_failures": unsuccessful,
            "required_execution_incomplete": any(row["status"] != "completed" or counts["missing"] for row, counts in required),
            "native_qualification": "incomplete; supplemental domains do not discharge reviewed obligations",
            "accounting": summaries}


def capture(args):
    cap = Capture(args.output)
    sources = source_identity()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    working = subprocess.check_output(["git", "status", "--porcelain=v1", "--untracked-files=normal"], cwd=ROOT, text=True)
    from evidence_revisions import History
    history = History(ROOT)
    committed = history.read_many(revision, SOURCES)
    require({path: hashlib.sha256(data).hexdigest() for path, data in committed.items()} == sources,
            "commit campaign and reference sources before retaining capture evidence")
    associations = json.loads((ROOT / "tests/differential/qualification-associations.json").read_bytes())
    try:
        bodies = cap.prepare(args.llvm_bin.resolve())
    except (ValueError, OSError, MissingEvidence) as error:
        diagnostic = {"schema": "forge.cpu3f-preparation-failure.v1", "qualification_evidence": False,
                      "source_revision": revision, "source_sha256": sources, "working_tree": working,
                      "error": {"type": type(error).__name__, "message": str(error)},
                      "commands": cap.commands, "guest_inputs_attempted": 0}
        (cap.output / "preparation-failure.json").write_text(json.dumps(diagnostic, indent=2) + "\n")
        raise
    record = {"schema": "forge.cpu3f-capture.v1", "qualification_evidence": False, "source_revision": revision,
              "source_sha256": sources, "working_tree": working, "source_root": str(ROOT), "output_directory": str(cap.output),
              "host": {"system": platform.system(), "machine": platform.machine(), "platform": platform.platform(),
                       "python": platform.python_version()}, "campaigns": [], "commands": cap.commands,
              "toolchain": cap.tools, "limitations": ["No whole-ISA coverage claim", "Generated domains require reassessment",
                  "Original CPU.3e four baseline REP failures and native/hosted requirements are unchanged"]}
    def checkpoint():
        (cap.output / "progress.json").write_text(json.dumps({**record, "status": "diagnostic-incomplete"}, separators=(",", ":")) + "\n")
    count = TIERS[args.tier] if args.count is None else args.count
    mode = "randomized" if args.tier == "randomized" else "boundary"
    # References finish independently before optional target setup.
    for spec in selections():
        campaign = definition(spec.name, bodies[spec.name], count, args.seed, args.tier, sources, associations, mode=mode)
        row = {"definition": campaign, "diversity": diversity(spec.name, campaign["inputs"]), "configurations": {}}
        row["configurations"]["unicorn"] = reference(campaign)
        record["campaigns"].append(row)
        checkpoint()
    linux_failure, target_failure, historical_failure = None, None, None
    start = len(cap.commands)
    try:
        linux, linux_reason = cap.linux_references() if args.linux_reference else ({}, "not requested")
    except (ValueError, OSError, MissingEvidence) as error:
        linux, linux_reason = {}, str(error)
        linux_failure = setup_process_failure(cap, start, error)
    start = len(cap.commands)
    try:
        targets, target_reason = cap.targets(args.forge, revision)
    except (ValueError, OSError, MissingEvidence) as error:
        targets, target_reason = {}, str(error)
        target_failure = setup_process_failure(cap, start, error)
    record["native_target_provenance"] = getattr(cap, "native", None)
    start = len(cap.commands)
    try:
        historical = cap.historical_targets() if args.historical_linux_targets else {}
        historical_reason = "not requested" if not args.historical_linux_targets else "no matching historical template"
        record["historical_target_provenance"] = getattr(cap, "historical", None)
    except (ValueError, OSError, MissingEvidence) as error:
        historical, historical_reason = {}, str(error)
        historical_failure = setup_process_failure(cap, start, error)
    for row in record["campaigns"]:
        campaign, runs = row["definition"], row["configurations"]
        name = campaign["name"]
        runs["native-linux-x64"] = cap.execute_batches(campaign, linux[name]) if name in linux else \
            setup_failed(campaign, linux_failure) if linux_failure else unavailable(linux_reason)
        for variant in ("forge-baseline", "forge-o2"):
            exe = targets.get((name, variant))
            runs[variant] = cap.execute_batches(campaign, exe) if isinstance(exe, Path) else \
                setup_failed(campaign, exe) if isinstance(exe, dict) else \
                setup_failed(campaign, target_failure) if target_failure else unavailable(exe or target_reason)
        for variant in ("historical-linux-baseline", "historical-linux-o2"):
            exe = historical.get((name, variant))
            runs[variant] = cap.execute_batches(campaign, exe) if isinstance(exe, Path) else \
                setup_failed(campaign, exe) if isinstance(exe, dict) else \
                setup_failed(campaign, historical_failure) if historical_failure and name in pilot.FUNCTIONS else \
                unavailable(exe or historical_reason)
        # CPU.3c's Windows worker is intentionally scoped to its seven original
        # bodies. A new native Windows campaign producer is not invented here.
        runs["native-windows-x64"] = unavailable("existing Windows producer has not captured this generated input domain")
        row["accounting"] = {config: validate_outcomes(campaign, config, outcome) for config, outcome in runs.items()}
        checkpoint()
    if args.reduction_control:
        chain = next(row["definition"] for row in record["campaigns"] if row["definition"]["name"] == "cpuq_chain32")
        failure = reduction_control(chain)
        failure["source_revision"] = revision
        failure["toolchain"] = cap.tools
        failure["replay"] = replay_failure(failure)
        (cap.output / "failure.json").write_text(json.dumps(failure, indent=2) + "\n")
    # A small profiled sample is separate from throughput measurements.
    if args.profile_reference:
        original = record["campaigns"][0]["definition"]
        profiled = definition(original["name"], original["specimen"], min(128, count), args.seed,
                              "smoke", sources, associations)
        record["reference_profile"] = reference(profiled, profile=True)
    require(source_identity() == sources, "campaign sources changed during capture")
    failures = {}
    for row in record["campaigns"]:
        failures.update(compact_failures(row, revision, cap.tools))
    for name, failure in failures.items():
        path = cap.output / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(failure, indent=2) + "\n")
    record["failure_cases"] = sorted(failures)
    (cap.output / "qualification.json").write_text(json.dumps(qualification_diagnostics(record["campaigns"]), indent=2) + "\n")
    record["elapsed_seconds"] = time.monotonic() - cap.started
    record["process_count"] = len(cap.commands)
    record["artifacts"] = {str(path.relative_to(cap.output)): file_identity(path) for path in sorted(cap.output.rglob("*"))
                           if path.is_file() and path.name != "progress.json"}
    record["identity"] = digest(record)
    payload = (json.dumps(record, separators=(",", ":")) + "\n").encode()
    require(len(payload) + sum(row["bytes"] for row in record["artifacts"].values()) < 64 * 1024 * 1024,
            "combined artifact/observation storage budget exceeded")
    (cap.output / "capture.json").write_bytes(payload)
    validated = validate_capture(cap.output, current_sources=True)
    (cap.output / "progress.json").unlink()
    begin = time.monotonic()
    compressed = gzip.compress(payload, mtime=0)
    storage = {"capture_bytes": len(payload), "gzip_bytes": len(compressed),
               "compression_seconds": time.monotonic() - begin,
               "shared_artifact_bytes": sum(row["bytes"] for row in record["artifacts"].values())}
    begin = time.monotonic()
    require(gzip.decompress(compressed) == payload, "lossless evidence roundtrip failed")
    storage["decompression_seconds"] = time.monotonic() - begin
    storage["semantic_identity_sha256"] = hashlib.sha256(payload).hexdigest()
    (cap.output / "storage.json").write_text(json.dumps(storage, indent=2) + "\n")
    if args.archive:
        args.archive.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(args.archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in sorted(cap.output.rglob("*")):
                if path.is_file():
                    archive.write(path, str(path.relative_to(cap.output)))
        storage["archive_bytes"] = args.archive.stat().st_size
    return {"validation": validated, "storage": storage, "seconds": record["elapsed_seconds"],
            "process_count": record["process_count"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    run = sub.add_parser("capture")
    run.add_argument("--output", type=Path, required=True)
    run.add_argument("--llvm-bin", type=Path, required=True)
    run.add_argument("--tier", choices=tuple(TIERS), default="smoke")
    run.add_argument("--count", type=int)
    run.add_argument("--seed", type=lambda value: int(value, 0), default=0xc3f)
    run.add_argument("--linux-reference", action="store_true")
    run.add_argument("--historical-linux-targets", action="store_true")
    run.add_argument("--forge", type=Path)
    run.add_argument("--archive", type=Path)
    run.add_argument("--reduction-control", action="store_true")
    run.add_argument("--profile-reference", action="store_true")
    verify = sub.add_parser("verify")
    verify.add_argument("directory", type=Path)
    verify.add_argument("--current-sources", action="store_true")
    replay = sub.add_parser("replay-failure")
    replay.add_argument("failure", type=Path)
    single = sub.add_parser("replay-case")
    single.add_argument("case", type=Path)
    single.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == "capture":
            result = capture(args)
        elif args.action == "verify":
            result = validate_capture(args.directory, current_sources=args.current_sources)
        elif args.action == "replay-case":
            result = replay_case(args.case, args.directory)
        else:
            failure = json.loads(args.failure.read_bytes())
            require(failure.get("source_revision"), "retained failure requires a producer revision")
            result = replay_failure(failure)
    except (ValueError, OSError, KeyError, MissingEvidence) as error:
        print(json.dumps({"status": "failed", "error": str(error)}))
        return 1
    print(json.dumps(result, indent=2))
    if args.action == "capture":
        if result["validation"]["execution_failures"]:
            return 1
        if result["validation"]["required_execution_incomplete"]:
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
