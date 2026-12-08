"""Internal execution bindings for the retained CPU.3a pilot contracts.

This validates recorded relationships, not cryptographic execution attestation.
Native commands, the aggregate verified_variants record, and in-process Unicorn
observations retain their different producer contracts. Artifact payloads are
not reconstructed or assumed to remain available merely because a digest exists.
"""

import json
import math
from pathlib import PurePosixPath, PureWindowsPath
import re

from pilot import FUNCTIONS, canonical, require, sha256, stdin_for
from evidence_revisions import MissingEvidence
from manifests import unique_keys


def _duration(value, label, limit=None):
    require(type(value) in (int, float) and math.isfinite(value) and value >= 0,
            f"execution-binding: invalid elapsed time: {label}")
    if limit is not None:
        require(value <= limit, f"execution-binding: execution limit exceeded: {label}")


def _command(receipt, label, aggregate=False):
    commands = receipt.get("commands")
    require(isinstance(commands, list) and all(isinstance(row, dict) for row in commands),
            "execution-binding: invalid command records")
    matches = [row for row in commands if row.get("label") == label]
    require(matches, f"execution-binding: missing command: {label}")
    require(len(matches) == 1, f"execution-binding: duplicate command: {label}")
    row = matches[0]
    require(type(row.get("exit_code")) is int and row["exit_code"] == 0 and
            row.get("status", "completed") == "completed",
            f"execution-binding: command did not complete successfully: {label}")
    argv = row.get("argv")
    require(isinstance(argv, list) and argv and
            all(isinstance(value, str) and value for value in argv),
            f"execution-binding: invalid command arguments: {label}")
    # verified_variants uses a checked, 30-second subprocess and only records its
    # successful return. Its original aggregate record did not capture streams.
    limit = 30 if aggregate else receipt["execution_limit_seconds"]
    _duration(row.get("elapsed_seconds"), label, limit)
    require(row["elapsed_seconds"] <= receipt["elapsed_seconds"],
            f"execution-binding: command duration exceeds capture: {label}")
    if aggregate:
        require(all(row.get(key) in (None, "") for key in ("stdin", "stdout", "stderr")),
                f"execution-binding: contradictory aggregate command streams: {label}")
    else:
        require("stdin" in row and all(isinstance(row.get(key), str) for key in ("stdout", "stderr")),
                f"execution-binding: incomplete command streams: {label}")
    return row


def _arguments(row, expected, category="execution-binding"):
    require(row["argv"] == [str(value) for value in expected],
            f"{category}: command arguments differ: {row['label']}")


def _artifact(receipt, name):
    artifacts = receipt.get("artifact_sha256")
    value = artifacts.get(name) if isinstance(artifacts, dict) else None
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value),
            f"execution-binding: missing or invalid artifact identity: {name}")
    return value


def _source_path(value, suffix, windows=False):
    path = (PureWindowsPath if windows else PurePosixPath)(value)
    require(".." not in path.parts and path.parts[-len(suffix):] == tuple(suffix),
            f"execution-binding: source path differs: {'/'.join(suffix)}")
    return path


def _output_directory(value, name):
    path = PurePosixPath(value)
    require(path.is_absolute() and path.name == name and ".." not in path.parts,
            f"execution-binding: generated output path differs: {name}")
    return path.parent


def _native_observation(receipt, backend, case, expected_argv):
    label = f"{backend}/{case['name']}"
    command = _command(receipt, label)
    _arguments(command, expected_argv)
    require(command["stdin"] == stdin_for(case),
            f"execution-binding: command input differs: {label}")
    row = receipt["runs"][backend][case["name"]]
    require(all(command[key] == row.get(key) for key in ("exit_code", "stdout", "stderr")),
            f"execution-binding: command output differs: {label}")
    require(row.get("status") == "completed" and type(row.get("exit_code")) is int and
            row.get("case_sha256") == sha256(canonical(case)) and
            type(row.get("observations")) is int and row["observations"] == len(case["inputs"]),
            f"execution-binding: native case or completion evidence differs: {label}")
    _duration(row.get("elapsed_seconds"), label + " observation")
    require(row["elapsed_seconds"] <= receipt["elapsed_seconds"],
            f"execution-binding: observation duration exceeds capture: {label}")
    require(command["elapsed_seconds"] <= row["elapsed_seconds"],
            f"execution-binding: observation duration contradicts command: {label}")


def _command_sequence(receipt, expected):
    labels = [row.get("label") for row in receipt["commands"]]
    require(labels == expected, "execution-binding: unexpected command or stage order")
    for row in receipt["commands"]:
        if not row["label"].startswith(("forge-baseline/", "forge-o2/", "native-linux-x64/",
                                        "native-windows-x64/")):
            require(row.get("stdin") is None,
                    f"execution-binding: unexpected build-stage input: {row['label']}")


def _pe_metadata(receipt, label, image, forge, code, kind):
    inspect = _command(receipt, "inspect-" + label)
    analyze = _command(receipt, "analyze-" + label)
    _arguments(inspect, [forge, "inspect", image, "--format", "json"])
    _arguments(analyze, [forge, "analyze", image, "--functions", "--format", "json"])
    try:
        inspection = json.loads(inspect["stdout"], object_pairs_hook=unique_keys)
        analysis = json.loads(analyze["stdout"], object_pairs_hook=unique_keys)
        require(inspection.get("inspection", {}).get("status") == "completed" and
                len(inspection["modules"]) == 1,
                f"execution-binding: incomplete PE inspection: {label}")
        module = inspection["modules"][0]
        require(module.get("path") == str(image) and module.get("image_kind") == kind and
                module.get("machine") == "AMD64" and module.get("pe_type") == "PE32+",
                f"execution-binding: PE inspection input differs: {label}")
        exports = [(name, int(row["rva"], 16)) for row in module["exports"] for name in row["names"]]
        require(len(exports) == len(FUNCTIONS) and
                dict(exports) == {name: record["rva"] for name, record in code.items()},
                f"execution-binding: PE export association differs: {label}")
        functions = analysis["functions"]
        require(len(functions) == len(FUNCTIONS),
                f"execution-binding: PE analysis function count differs: {label}")
        for name, record in code.items():
            matches = [row for row in functions if int(row["start_rva"], 16) == record["rva"]]
            require(len(matches) == 1 and matches[0].get("liftable") is True and
                    int(matches[0]["end_rva"], 16) == record["end_rva"],
                    f"execution-binding: PE function extent differs: {label}/{name}")
    except (KeyError, TypeError, json.JSONDecodeError) as error:
        raise ValueError(f"execution-binding: malformed PE metadata: {label}") from error


def _darwin(receipt, assembly_source):
    if not isinstance(assembly_source, bytes):
        raise MissingEvidence("missing original pilot assembly for generated COFF validation")
    source_path = "docs/research/guest-instruction-qualification/pilot.s"
    require(sha256(assembly_source) == receipt["source_files"].get(source_path),
            "execution-binding: assembly source identity differs")
    require(_artifact(receipt, "coff.s") == sha256(b".set COFF, 1\n" + assembly_source),
            "execution-binding: generated COFF assembly differs from producer source")
    assemble = _command(receipt, "assemble-pe")
    require(len(assemble["argv"]) == 6, "execution-binding: command arguments differ: assemble-pe")
    output = _output_directory(assemble["argv"][-1], "pilot.obj")
    llvm_version = _command(receipt, "llvm-version")
    llvm = PurePosixPath(llvm_version["argv"][0]).parent
    _arguments(llvm_version, [llvm / "llvm-mc", "--version"])
    _arguments(assemble, [llvm / "llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj",
                          output / "coff.s", "-o", output / "pilot.obj"])
    common = [llvm / "lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0",
              *["/export:" + name for name in FUNCTIONS]]
    exe, dll = output / "pilot.exe", output / "pilot.dll"
    _arguments(_command(receipt, "link-forge-exe"),
               [*common, "/entry:cpuq_add8", "/subsystem:console", "/out:" + str(exe), output / "pilot.obj"])
    _arguments(_command(receipt, "link-reference-dll"),
               [*common, "/dll", "/noentry", "/out:" + str(dll), output / "pilot.obj"])
    for name in ("coff.s", "pilot.obj", "harness.o"):
        _artifact(receipt, name)
    require(_artifact(receipt, "pilot.exe") == receipt.get("image_sha256") and
            _artifact(receipt, "pilot.dll") == receipt.get("reference_image_sha256"),
            "execution-binding: produced PE artifact identity differs")

    forge = _command(receipt, "inspect-forge-exe")["argv"][0]
    require(PurePosixPath(forge).name == "forge", "execution-binding: wrong Forge executable")
    _pe_metadata(receipt, "forge-exe", exe, forge, receipt["code"], "exe")
    _pe_metadata(receipt, "reference-dll", dll, forge, receipt["reference_code"], "dll")
    _arguments(_command(receipt, "host-cxx-version"), ["xcrun", "clang++", "--version"])
    _arguments(_command(receipt, "host-sdk-version"), ["xcrun", "--sdk", "macosx", "--show-sdk-version"])
    harness = _command(receipt, "compile-target-harness")
    require(len(harness["argv"]) == 8,
            "execution-binding: command arguments differ: compile-target-harness")
    source = _source_path(harness["argv"][5], ("tests", "support", "native_harness.cpp"))
    _arguments(harness, ["xcrun", "clang++", "-std=c++20", "-O2", "-c", source, "-o", output / "harness.o"])

    labels = ["llvm-version", "assemble-pe", "link-forge-exe", "link-reference-dll", "inspect-forge-exe",
              "analyze-forge-exe", "inspect-reference-dll", "analyze-reference-dll", "host-cxx-version",
              "host-sdk-version", "compile-target-harness"]
    for case in receipt["catalog"]:
        name = case["name"]
        baseline, optimized = output / (name + ".ll"), output / (name + ".o2.ll")
        _arguments(_command(receipt, "lift/" + name),
                   [forge, "lift", exe, "--rva", hex(receipt["code"][name]["rva"]), "--signature",
                    "i64(i64,i64)", "--output", baseline])
        _arguments(_command(receipt, "verify-and-O2/" + name, aggregate=True),
                   [llvm / "opt", "-S", "-passes=verify,default<O2>,verify", baseline, "-o", optimized],
                   "optimization-profile")
        _artifact(receipt, baseline.name)
        _artifact(receipt, optimized.name)
        labels.extend(["lift/" + name, "verify-and-O2/" + name])
        for backend, ir in (("forge-baseline", baseline), ("forge-o2", optimized)):
            native_object, executable = output / (name + backend + ".o"), output / (name + backend)
            codegen_label, link_label = f"codegen/{backend}/{name}", f"link/{backend}/{name}"
            _arguments(_command(receipt, codegen_label), [llvm / "llc", "-filetype=obj", ir, "-o", native_object])
            _arguments(_command(receipt, link_label),
                       ["xcrun", "clang++", output / "harness.o", native_object, "-o", executable])
            _artifact(receipt, native_object.name)
            _artifact(receipt, executable.name)
            _native_observation(receipt, backend, case, [executable])
            labels.extend([codegen_label, link_label, f"{backend}/{name}"])
    _command_sequence(receipt, labels)
    return _unicorn(receipt)


def _linux(receipt):
    compiler = _command(receipt, "reference-compiler")
    _arguments(compiler, ["g++", "--version"])
    require(compiler["stdout"] == receipt["reference_identity"]["version"],
            "execution-binding: compiler version observation differs")
    assemble = _command(receipt, "assemble-reference")
    require(len(assemble["argv"]) == 5,
            "execution-binding: command arguments differ: assemble-reference")
    output = _output_directory(assemble["argv"][-1], "pilot.o")
    source = _source_path(assemble["argv"][2], ("docs", "research", "guest-instruction-qualification", "pilot.s"))
    source_root = source.parents[3]
    _arguments(assemble, ["as", "--64", source, "-o", output / "pilot.o"])
    _arguments(_command(receipt, "reference-text"),
               ["objcopy", "--only-section=.text", "-O", "binary", output / "pilot.o", output / "text.bin"])
    symbols = _command(receipt, "reference-symbols")
    _arguments(symbols, ["nm", "--format=posix", "--print-size", output / "pilot.o"])
    _linux_text(receipt, symbols["stdout"])
    harness = _command(receipt, "compile-reference-harness")
    require(len(harness["argv"]) == 7,
            "execution-binding: command arguments differ: compile-reference-harness")
    source = _source_path(harness["argv"][4], ("tests", "support", "native_harness.cpp"))
    require(source.parents[2] == source_root,
            "execution-binding: Linux assembly and harness producer paths differ")
    _arguments(harness, ["g++", "-std=c++20", "-O2", "-c", source, "-o", output / "harness.o"])
    _artifact(receipt, "pilot.o")
    _artifact(receipt, "harness.o")

    labels = ["reference-compiler", "assemble-reference", "reference-text", "reference-symbols",
              "compile-reference-harness"]
    for case in receipt["catalog"]:
        name = case["name"]
        bridge = output / (name + "-bridge.s")
        bridge_text = (".text\n.globl forge_lifted\nforge_lifted:\n"
                       " movq %rdi, %rcx\n movq %rsi, %rdx\n subq $40, %rsp\n"
                       f" call {name}\n addq $40, %rsp\n retq\n.section .note.GNU-stack,\"\",@progbits\n")
        require(_artifact(receipt, bridge.name) == sha256(bridge_text.encode()),
                f"execution-binding: Linux bridge/probe association differs: {name}")
        executable = output / name
        _arguments(_command(receipt, "link-reference/" + name),
                   ["g++", output / "harness.o", output / "pilot.o", bridge, "-o", executable])
        _artifact(receipt, executable.name)
        _native_observation(receipt, "native-linux-x64", case, [executable])
        labels.extend(["link-reference/" + name, "native-linux-x64/" + name])
    _command_sequence(receipt, labels)


def _linux_text(receipt, stdout):
    symbols = {}
    try:
        for line in stdout.splitlines():
            fields = line.split()
            if fields and fields[0] in FUNCTIONS:
                require(len(fields) == 4 and fields[1] == "T" and fields[0] not in symbols,
                        "execution-binding: invalid or duplicate Linux probe symbol")
                symbols[fields[0]] = (int(fields[2], 16), int(fields[3], 16))
        require(set(symbols) == set(FUNCTIONS), "execution-binding: incomplete Linux probe symbols")
        text = bytearray()
        for name, (offset, size) in sorted(symbols.items(), key=lambda item: item[1][0]):
            body = bytes.fromhex(receipt["code"][name]["hex"])
            require(offset == len(text) and size == len(body),
                    f"execution-binding: Linux symbol/byte extent differs: {name}")
            text.extend(body)
        require(_artifact(receipt, "text.bin") == sha256(bytes(text)),
                "execution-binding: Linux text artifact differs from probe bodies")
    except (KeyError, TypeError) as error:
        raise ValueError("execution-binding: malformed Linux symbol evidence") from error


def _windows(receipt):
    # Native Windows loads the DLL produced by the paired Darwin capture. It
    # neither compiles another native program nor retains a local DLL artifact.
    # The ledger additionally requires that exact producer receipt and DLL hash.
    require(isinstance(receipt.get("image_sha256"), str) and
            re.fullmatch(r"[0-9a-f]{64}", receipt["image_sha256"]),
            "execution-binding: missing or invalid DLL identity")
    first = _command(receipt, "native-windows-x64/" + receipt["catalog"][0]["name"])
    require(len(first["argv"]) == 6,
            f"execution-binding: command arguments differ: {first['label']}")
    interpreter, _, script, _, image, _ = first["argv"]
    require(PureWindowsPath(interpreter).is_absolute() and
            PureWindowsPath(interpreter).name.lower() == "python.exe",
            "execution-binding: Windows worker interpreter differs")
    _source_path(script, ("docs", "research", "guest-instruction-qualification", "pilot.py"), windows=True)
    dll = PureWindowsPath(image)
    require(dll.is_absolute() and dll.name == "pilot.dll" and ".." not in dll.parts,
            "execution-binding: Windows DLL input differs")
    labels = []
    for case in receipt["catalog"]:
        _native_observation(receipt, "native-windows-x64", case,
                            [interpreter, "-B", script, "windows-worker", image, case["name"]])
        labels.append("native-windows-x64/" + case["name"])
    _command_sequence(receipt, labels)


def _unicorn(receipt):
    rows = receipt["runs"]["unicorn"]
    if rows.get("status") == "unavailable":
        require(set(rows) == {"status", "reason"} and isinstance(rows["reason"], str) and rows["reason"],
                "execution-binding: invalid unavailable Unicorn evidence")
        return {"status": "unavailable", "reason": rows["reason"]}
    for case in receipt["catalog"]:
        name, row = case["name"], rows[case["name"]]
        require(type(row.get("instruction_limit")) is int and row["instruction_limit"] == 100,
                f"execution-binding: Unicorn instruction limit differs: {name}")
        require(row.get("boundary_checks") == "RIP=sentinel, RSP=initial+8 on every input",
                f"execution-binding: Unicorn completion evidence differs: {name}")
        require(row.get("status") == "completed" and row.get("case_sha256") == sha256(canonical(case)) and
                type(row.get("observations")) is int and row["observations"] == len(case["inputs"]) and
                len(row["stdout"].splitlines()) == len(case["inputs"]),
                f"execution-binding: Unicorn case or observation count differs: {name}")
        _duration(row.get("elapsed_seconds"), "unicorn/" + name)
        require(row["elapsed_seconds"] <= receipt["elapsed_seconds"],
                f"execution-binding: observation duration exceeds capture: unicorn/{name}")
    return {"status": "validated", "probes": len(rows),
            "observations": sum(row["observations"] for row in rows.values())}


def validate_execution(receipt, assembly_source=None):
    """Validate a completed v1 receipt after its original semantic/source checks.

    No artifact is regenerated, no reference command is executed, and no
    subprocess evidence is invented for in-process Unicorn. Darwin requires the
    original producer's pilot.s bytes to check its generated COFF assembly; the
    supplied bytes must match the receipt's recorded source identity. The
    returned scope makes the retained aggregate evidence limits explicit.
    """
    require(type(receipt.get("execution_limit_seconds")) is int and receipt["execution_limit_seconds"] == 45,
            "execution-binding: native execution limit differs")
    _duration(receipt.get("elapsed_seconds"), "capture")
    validators = {"darwin": lambda value: _darwin(value, assembly_source),
                  "linux-reference": _linux, "windows-reference": _windows}
    require(receipt.get("mode") in validators, "execution-binding: unknown execution mode")
    unicorn = validators[receipt["mode"]](receipt)
    backends = {name: {"status": "validated", "probes": len(rows),
                       "observations": sum(row["observations"] for row in rows.values())}
                for name, rows in receipt["runs"].items() if name != "unicorn"}
    limits = ["Generated binary payloads are not retained here; their recorded identities and stage relationships "
              "are checked without claiming an independent payload rehash or execution attestation."]
    if receipt["mode"] == "darwin":
        backends["unicorn"] = unicorn
        limits.extend(["verify-and-O2 records successful checked-subprocess completion and its 30-second deadline; "
                       "that historical aggregate record contains no stdout/stderr.",
                       "Unicorn records the per-probe assertion of per-input RIP/RSP completion checks; individual "
                       "RIP/RSP readings were not retained."])
    elif receipt["mode"] == "windows-reference":
        limits.append("The worker loads an external DLL. The capture ledger must bind its image identity to the "
                      "exact completed Darwin receipt and DLL build; Windows has no local compilation stage.")
    return {"status": "incomplete" if unicorn and unicorn["status"] == "unavailable" else "validated",
            "scope": "Recorded stage, input, artifact identity and observation relationships",
            "backends": backends, "limitations": limits}


def _independent_unicorn(receipt):
    """Validate the reference's own profile without requiring a target producer."""
    from applicability import UNICORN_CORE_VERSION, UNICORN_MODEL_POLICY, UNICORN_VERSION
    reference = receipt.get("reference_identity", {})
    require(reference.get("backend") == "unicorn-and-independent-formulas", "independent Unicorn backend differs")
    rows = receipt["runs"]["unicorn"]
    if all(row["status"] == "unavailable" for row in rows.values()):
        require(reference.get("version") is None and "unicorn_core_version" not in reference and
                "unicorn_cpu_model_policy" not in reference, "unavailable independent Unicorn has contradictory profile")
    else:
        require(reference.get("version") == UNICORN_VERSION, "applicability: Unicorn version requires 2.1.4")
        core = reference.get("unicorn_core_version")
        require(isinstance(core, list) and all(type(value) is int for value in core) and
                core == UNICORN_CORE_VERSION and reference.get("unicorn_cpu_model_policy") == UNICORN_MODEL_POLICY,
                "applicability: Unicorn core/model policy differs")
    for row in rows.values():
        if row["status"] == "completed":
            require(row.get("instruction_limit") == 100 and
                    row.get("boundary_checks") == "RIP=sentinel, RSP=initial+8 on every input",
                    "independent Unicorn execution contract differs")
        else:
            require(row["status"] == "unavailable" or row.get("stage") == "reference", "independent Unicorn failure boundary differs")


def _independent_target_setup(receipt):
    setup = receipt.get("target_setup")
    require(isinstance(setup, dict) and setup.get("stage") == "tested-native-producer" and
            setup.get("expected_revision") == receipt["source_revision"] and setup.get("expected_role") == "dev",
            "independent target setup identity differs")
    require(isinstance(setup.get("forge_path"), str) and isinstance(setup.get("producer_path"), str),
            "independent target setup paths missing")
    forge, producer = PurePosixPath(setup["forge_path"]), PurePosixPath(setup["producer_path"])
    require(forge.is_absolute() and ".." not in forge.parts and producer == forge.parent / "producer.json",
            "independent target setup producer path differs")
    return setup


def _independent_unavailable_target(receipt):
    """An absent tested producer permits no target commands or target observations."""
    setup = _independent_target_setup(receipt)
    require(set(setup) == {"status", "stage", "forge_path", "producer_path", "expected_revision", "expected_role", "operation", "error"} and
            setup.get("status") == "unavailable" and setup.get("operation") == "read_bytes",
            "independent unavailable target setup contract differs")
    error = setup.get("error")
    require(isinstance(error, dict) and set(error) == {"type", "errno", "filename", "message"} and
            error.get("type") == "FileNotFoundError" and type(error.get("errno")) is int and error["errno"] == 2 and
            error.get("filename") == setup["producer_path"] and isinstance(error.get("message"), str) and error["message"] and
            receipt.get("failure") == error["message"], "independent unavailable producer lacks its actual read error")
    require(receipt.get("commands") == [], "unavailable tested producer cannot have native command attempts")
    require(receipt.get("artifact_sha256") == {} and receipt.get("artifact_bytes_before_receipt") == 0,
            "unavailable tested producer cannot have native artifacts")
    require(not any(key in receipt for key in ("forge_path", "forge_sha256", "forge_producer", "forge_producer_sha256", "tool_sha256", "configuration")),
            "unavailable tested producer has contradictory target identity")
    for backend in ("forge-baseline", "forge-o2"):
        for row in receipt["runs"][backend].values():
            require(set(row) == {"status", "stage", "reason", "case_sha256"} and
                    row.get("status") == "not-run" and row.get("stage") == "target-setup" and
                    row.get("reason") == "Required tested native Dev producer is unavailable; no native stage was attempted.",
                    "unavailable tested producer cannot have native execution observations")
    injection = receipt.get("testing_control")
    permitted = {"lift/" + name for name in FUNCTIONS}
    permitted.update(backend + "/" + name + "/" + stage for backend, stages in
                     (("forge-baseline", ("verify", "codegen", "link")), ("forge-o2", ("optimize", "codegen", "link")))
                     for name in FUNCTIONS for stage in stages)
    require(injection is None or injection in permitted, "unrecognized independent failure control request")
    # A requested injection is not an applied injection. --require-control still
    # rejects all of these captures because its selected target never ran.


def validate_independent_execution(receipt, provenance):
    """CPU.3c's v2 branch: check successful and failed attempts against their stages.

    The v1 replay above remains unchanged. This branch binds the bounded original
    pilot's independently prepared inputs, commands and artifacts; it is not a
    general evidence format or a replacement qualification evaluator.
    """
    require(receipt.get("execution_limit_seconds") == 45, "independent execution deadline differs")
    _duration(receipt.get("elapsed_seconds"), "independent capture")
    windows = receipt["mode"] == "windows-reference"
    path_type = PureWindowsPath if windows else PurePosixPath
    paths = {}
    for key in ("source_root", "output_directory", "input_directory", "python_executable"):
        require(isinstance(receipt.get(key), str), f"independent missing path: {key}")
        paths[key] = path_type(receipt[key])
        require(paths[key].is_absolute() and ".." not in paths[key].parts, f"invalid independent path: {key}")
    root, output, inputs, python = (paths[key] for key in ("source_root", "output_directory", "input_directory", "python_executable"))
    pilot = root / "docs/research/guest-instruction-qualification/pilot.py"
    harness_source = root / "tests/support/native_harness.cpp"
    expected = {}
    prerequisites = {}
    artifacts = {}
    mode = receipt["mode"]
    if mode == "darwin":
        require(receipt.get("host", {}).get("system") == "Darwin" and receipt["host"].get("machine") == "arm64",
                "independent target host differs")
        _independent_unicorn(receipt)
        require("target_setup" not in receipt or isinstance(receipt["target_setup"], dict), "invalid independent target setup record")
        if receipt.get("target_setup", {}).get("status") == "unavailable":
            _independent_unavailable_target(receipt)
            return
        llvm, forge = path_type(receipt.get("llvm_bin", "")), path_type(receipt.get("forge_path", ""))
        require(llvm.is_absolute() and forge.is_absolute(), "independent target tool paths missing")
        if "target_setup" in receipt:
            setup = _independent_target_setup(receipt)
            require(set(setup) == {"status", "stage", "forge_path", "producer_path", "expected_revision", "expected_role"} and
                    setup.get("status") == "completed" and setup["forge_path"] == str(forge),
                    "independent native commands require completed target setup")
        producer = receipt.get("forge_producer", {})
        require(producer.get("revision") == receipt["source_revision"] and producer.get("role") == "dev" and
                producer.get("llvm_version") == "23.1.5" and
                re.fullmatch(r"[0-9a-f]{64}", producer.get("products", {}).get("forge", {}).get("sha256", "")),
                "independent native producer differs")
        require(receipt.get("forge_producer_sha256") == sha256((json.dumps(producer, indent=2) + "\n").encode()),
                "independent native producer digest differs")
        require(set(receipt.get("tool_sha256", {})) == {"opt", "llc"} and
                all(re.fullmatch(r"[0-9a-f]{64}", value) for value in receipt["tool_sha256"].values()),
                "independent target tool identity missing")
        require(receipt.get("configuration") == {
            "forge-baseline": "opt -passes=verify; llc -O=2; harness -O2",
            "forge-o2": "opt -passes=verify,default<O2>,verify; llc -O=2; harness -O2"}, "independent optimizer configuration differs")
        expected.update({"host-cxx-version": ["xcrun", "clang++", "--version"],
                         "host-sdk-version": ["xcrun", "--sdk", "macosx", "--show-sdk-version"],
                         "compile-target-harness": ["xcrun", "clang++", "-std=c++20", "-O2", "-c", harness_source, "-o", output / "harness.o"]})
        common = ["host-cxx-version", "host-sdk-version", "compile-target-harness"]
        for name in FUNCTIONS:
            ir = output / (name + ".ll")
            expected["lift/" + name] = [forge, "lift", inputs / "pilot.exe", "--rva", hex(provenance["images"]["exe"]["code"][name]["rva"]),
                                        "--signature", "i64(i64,i64)", "--output", ir]
            for backend, passes in (("forge-baseline", "verify"), ("forge-o2", "verify,default<O2>,verify")):
                prefix = backend + "/" + name + "/"
                source = output / (name + "." + backend + ".ll")
                obj, exe = output / (name + backend + ".o"), output / (name + backend)
                stage = "verify" if backend == "forge-baseline" else "optimize"
                expected[prefix + stage] = [llvm / "opt", "-S", "-passes=" + passes, ir, "-o", source]
                expected[prefix + "codegen"] = [llvm / "llc", "-O=2", "-filetype=obj", source, "-o", obj]
                expected[prefix + "link"] = ["xcrun", "clang++", output / "harness.o", obj, "-o", exe]
                expected[prefix + "execute"] = [exe]
                prerequisites[(backend, name)] = common + ["lift/" + name, prefix + stage, prefix + "codegen", prefix + "link", prefix + "execute"]
                artifacts[(backend, name)] = ["harness.o", ir.name, source.name, obj.name, exe.name]
    elif mode == "windows-reference":
        require(receipt.get("host", {}).get("system") == "Windows" and receipt["host"].get("machine", "").lower() in ("amd64", "x86_64"),
                "independent Windows reference host differs")
        require(receipt.get("reference_identity", {}).get("backend") == "native-windows-x64", "independent Windows backend differs")
        version = receipt["reference_identity"].get("version")
        require(isinstance(version, list) and len(version) == 4 and all(isinstance(value, str) for value in version) and
                version[:2] == [receipt["host"].get("release"), receipt["host"].get("version")],
                "independent Windows reference version differs")
        for name in FUNCTIONS:
            label = "native-windows-x64/" + name + "/execute"
            expected[label] = [python, "-B", pilot, "windows-worker", inputs / "pilot.dll", name]
            prerequisites[("native-windows-x64", name)] = [label]
            artifacts[("native-windows-x64", name)] = []
    else:
        require(receipt.get("host", {}).get("system") == "Linux" and receipt["host"].get("machine") == "x86_64",
                "independent Linux reference host differs")
        require(receipt.get("reference_identity", {}).get("backend") == "native-linux-x64", "independent Linux backend differs")
        expected.update({"reference-compiler": ["g++", "--version"],
                         "assemble-reference": ["as", "--64", root / "docs/research/guest-instruction-qualification/pilot.s", "-o", output / "pilot.o"],
                         "reference-text": ["objcopy", "--only-section=.text", "-O", "binary", output / "pilot.o", output / "text.bin"],
                         "reference-symbols": ["nm", "--format=posix", "--print-size", output / "pilot.o"],
                         "compile-reference-harness": ["g++", "-std=c++20", "-O2", "-c", harness_source, "-o", output / "harness.o"]})
        common = list(expected)
        for name in FUNCTIONS:
            bridge, exe = output / (name + "-bridge.s"), output / name
            expected["link-reference/" + name] = ["g++", output / "harness.o", output / "pilot.o", bridge, "-o", exe]
            label = "native-linux-x64/" + name + "/execute"
            expected[label] = [exe]
            prerequisites[("native-linux-x64", name)] = common + ["link-reference/" + name, label]
            artifacts[("native-linux-x64", name)] = ["pilot.o", "text.bin", "harness.o", bridge.name, exe.name]
    injection = receipt.get("testing_control")
    require(injection is None or mode == "darwin" and injection in expected and
            (injection.startswith("lift/") or injection.endswith(("/verify", "/optimize", "/codegen", "/link"))),
            "unrecognized independent failure control")
    commands = receipt.get("commands", [])
    require(isinstance(commands, list) and all(isinstance(row, dict) for row in commands), "independent command inventory missing")
    by_label = {}
    for command in commands:
        label = command.get("label")
        require(label in expected and label not in by_label, "unknown or duplicate independent command")
        by_label[label] = command
        wanted = expected[label]
        if label == injection:
            wanted = [python, "-c", "raise SystemExit(97)"]
            require(command.get("testing_control") == "deliberate-target-stage-failure" and command.get("exit_code") == 97,
                    "injected command lost its testing-control identity")
        else:
            require("testing_control" not in command, "unexpected injected-command marker")
        _arguments(command, wanted, "independent execution-binding")
        _duration(command.get("elapsed_seconds"), label, 45 if command.get("status") == "completed" else None)
        require(command["elapsed_seconds"] <= receipt["elapsed_seconds"], "independent command exceeds capture duration")
        require(all(isinstance(command.get(field), str) for field in ("stdout", "stderr")), "independent command streams missing")
        status, code = command.get("status"), command.get("exit_code")
        require(status in ("completed", "failed", "unavailable", "timeout"), "unknown independent command outcome")
        require((status == "completed" and type(code) is int and code == 0) or
                (status == "failed" and type(code) is int and code != 0) or
                (status in ("timeout", "unavailable") and code is None), "independent command exit contradicts outcome")
        if not label.endswith("/execute"):
            require(command.get("stdin") is None, "unexpected independent build input")
        else:
            case = next(case for case in provenance["catalog"] if case["name"] == label.split("/")[1])
            require(command.get("stdin") == stdin_for(case), "independent execution input differs from selected case")
    if injection:
        require(injection in by_label, "requested independent failure injection never executed")
    order = {command["label"]: index for index, command in enumerate(commands)}
    if mode == "linux-reference":
        require("reference-compiler" in by_label and by_label["reference-compiler"].get("status") == "completed" and
                receipt["reference_identity"].get("compiler") == by_label["reference-compiler"]["stdout"],
                "independent Linux compiler identity differs")
    for (backend, name), needed in prerequisites.items():
        row = receipt["runs"][backend][name]
        existing = [label for label in needed if label in by_label]
        require(existing == needed[:len(existing)], "independent downstream stage bypassed a missing prerequisite")
        require([order[label] for label in existing] == sorted(order[label] for label in existing), "independent stage order differs")
        failures = [label for label in existing if by_label[label]["status"] != "completed"]
        if failures:
            require(len(failures) == 1 and existing[-1] == failures[0], "independent stage continued after its prerequisite failed")
        status = row["status"]
        if needed[-1] in by_label:
            command = by_label[needed[-1]]
            require(all(command.get(field) == row.get(field) for field in ("exit_code", "stdout", "stderr", "elapsed_seconds")),
                    "independent execution observation differs from raw command")
        if status in ("completed", "semantic-mismatch"):
            require(existing == needed and not failures, "independent successful observation has incomplete/failed stages")
            command = by_label[needed[-1]]
            require(all(command.get(field) == row.get(field) for field in ("exit_code", "stdout", "stderr")), "independent observation differs from raw command")
            for artifact in artifacts[(backend, name)]:
                _artifact(receipt, artifact)
        elif status != "not-run":
            require(failures, "independent failure has no unsuccessful command")
            failure = failures[0]
            actual_stage = "lift" if failure.startswith("lift/") else "reference-build" if failure.startswith("link-reference/") else failure.rsplit("/", 1)[-1]
            actual_stage = "execution" if actual_stage == "execute" else actual_stage
            require(row.get("stage") == actual_stage, "independent failure stage contradicts command")
            require(row.get("status") == (by_label[failure]["status"] if actual_stage == "execution" else "failed"), "independent failure outcome contradicts command")
        else:
            require(receipt.get("failure") and (failures or not existing), "independent unattempted case lacks an established setup failure")
    if mode == "darwin":
        # Reuse the reviewed native producer and emulator profile. Preparation
        # owns llvm-mc/lld-link and their version query; target capture owns
        # opt/llc and its independent native compiler/SDK queries.
        from applicability import validate_darwin
        profile = dict(receipt)
        profile["commands"] = [row for row in provenance.get("commands", []) if row.get("label") == "llvm-version"] + commands
        profile["tool_sha256"] = {**provenance["tool_sha256"], **receipt["tool_sha256"]}
        profile["reference_identity"] = {**receipt.get("reference_identity", {}), "llvm": provenance["llvm_version"]}
        require(profile["reference_identity"].get("backend") == "unicorn-and-independent-formulas",
                "independent Unicorn backend differs")
        if all(row["status"] == "unavailable" for row in receipt["runs"]["unicorn"].values()):
            profile["runs"] = {**receipt["runs"], "unicorn": {"status": "unavailable", "reason": "optional Unicorn package unavailable"}}
        validate_darwin(profile)
