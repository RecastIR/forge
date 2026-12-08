"""One bounded Darwin ARM64 baseline/candidate lifetime comparison.

Forty native compilations use the existing observer, generator and validators.
Finite synthetic programs receive separate bounded execution receipts; the dense
DAG is compilation-only. No resident-memory improvement is an acceptance gate.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import statistics
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
HARNESS = ROOT / "tests/benchmarks/compilation"
sys.path.insert(0, str(HARNESS))
sys.path.insert(0, str(HERE.parent))
import capture_contract
import contracts
from measure import measure
from run import qualify, write_json
import validate_lifetimes
import validate_observations as observation
from workloads import Workload, build


BASELINE = "7cfd438fa77baa7feff14261b03a206b8738ffe5"
WORKLOADS = (("large-body", 1000), ("wide", 3000), ("dense", 1000),
             ("deep", 3000), ("large-body", 10000))
CONFIGURATION = {"mode": "native", "build_configuration": "Release", "repetitions": 2,
                 "interval": 0.02, "timeout": 30, "memory_limit_mib": 4096,
                 "total_seconds": 900, "execution_timeout_seconds": 5}
SOURCE_SCOPE = ("compiler", "cli", "runtime", "cmake", "conan", "tests/benchmarks/compilation",
                "tests/CMakeLists.txt", "CMakeLists.txt", "CMakePresets.json", "Makefile",
                "conanfile.py", "conan.lock", "requirements-build.txt",
                ".github/actions/native-setup", ".github/actions/llvm",
                ".github/workflows/compilation-lifetimes-native.yml")
PRODUCERS = ("docs/research/compilation-backend-lifetimes/followup-validation/native_capture.py",
             "docs/research/compilation-backend-lifetimes/capture_contract.py",
             "docs/research/evidence_revisions.py",
             *("tests/benchmarks/compilation/" + name for name in
               ("measure.py", "run.py", "workloads.py", "contracts.py", "validate_observations.py",
                "validate_lifetimes.py")))
ENVIRONMENT = ("DEVELOPER_DIR", "SDKROOT", "MACOSX_DEPLOYMENT_TARGET", "CFLAGS", "CXXFLAGS",
               "CPPFLAGS", "LDFLAGS", "CCACHE_COMPILERCHECK", "CCACHE_DIR", "CCACHE_MAXSIZE")
ARTIFACT_COUNTS = {"optimized_bitcode_bytes", "native_object_bytes", "native_object_text_bytes",
                   "final_executable_bytes", "final_executable_text_bytes"}
LIMITATIONS = [
    "This is a bounded native synthetic comparison, not independent Windows-reference qualification or a general guest compatibility claim.",
    "The dense DAG is compiled but not executed because the number of dynamic calls can be exponential.",
    "Completed owner releases do not establish allocator page return. Parent high-water RSS is cumulative.",
    "Backend overlap uses non-atomic process-group samples within recorded backend intervals. It is not exact simultaneous or unique physical residency; no parent sample is subtracted from a differently timed group peak.",
    "Two alternating repetitions do not resolve small timing effects. Profile/sampler overhead is retained and not subtracted.",
    "Executable byte identities are reported without normalization or an equality requirement; Mach-O metadata may differ. Finite execution receipts check their declared exit/stdout/stderr contract separately.",
    "Source/build/tool identities are observed before and after capture, not atomically throughout each invocation. Tool executables and LLVM/SDK package contents are not copied; selected executable hashes, package declarations and SDK metadata do not independently inventory every system header or library byte.",
]
require = observation.require


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            value.update(chunk)
    return value.hexdigest()


def command(argv, timeout=30):
    argv = [str(arg) for arg in argv]
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, start_new_session=True)
    try:
        stdout, stderr = process.communicate(timeout=timeout)
        return {"argv": argv, "returncode": process.returncode, "stdout": stdout,
                "stderr": stderr, "timed_out": False}
    except subprocess.TimeoutExpired:
        # A timed-out clean build must not leave make/compiler descendants
        # competing with subsequent cells or the ordinary smoke experiment.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        stdout, stderr = process.communicate(timeout=5)
        return {"argv": argv, "returncode": process.returncode, "stdout": stdout,
                "stderr": stderr, "timed_out": True}


def succeeded(record, label):
    if record["returncode"] != 0 or record["timed_out"]:
        error = ValueError(label + " failed or timed out")
        error.command_receipt = record
        raise error
    return record["stdout"].strip()


def plan():
    cells = []
    for family, target in WORKLOADS:
        for repetition in (1, 2):
            optimizations = ("O0", "O2") if repetition == 1 else ("O2", "O0")
            roles = ("baseline", "candidate") if repetition == 1 else ("candidate", "baseline")
            for optimization in optimizations:
                for role in roles:
                    workload = f"{family}-{target}"
                    cells.append({"id": f"{role}-{workload}-{optimization}-r{repetition}",
                                  "role": role, "workload": workload, "family": family,
                                  "target": target, "optimization": optimization,
                                  "repetition": repetition, "mode": "native"})
    return cells


def expected_exit(family, target):
    """Scalar oracle for the exact default generator forms; not an ISA oracle.

    Each finite body adds seed=7 and XORs45 in alternating 32-bit operations.
    Wide entry observes its final leaf and then its own body; deep applies the
    body once per frame. Startup projects the returned guest DWORD to eight bits.
    """
    require((family, target) in WORKLOADS, "execution oracle has no selected workload")
    if family == "dense":
        return None
    repetitions = 1 if family == "large-body" else (2 if family == "wide" else target // 20)
    body = target - 3 if family == "large-body" else 13
    value = 42
    for _ in range(repetitions):
        for operation in range(body):
            value = (value + 7) & 0xffffffff if operation % 2 == 0 else value ^ 45
    return value & 0xff


def git_state(root):
    status = command(["git", "-C", root, "status", "--porcelain=v1"])
    succeeded(status, "Git status")
    require(not status["stdout"] and not status["stderr"], "clean committed source required: " + str(root))
    revision = succeeded(command(["git", "-C", root, "rev-parse", "HEAD"]), "Git revision")
    require(re.fullmatch(r"[0-9a-f]{40}", revision), "invalid source revision")
    return {"revision": revision, "git_status": status}


def source_files(root, revision):
    history = capture_contract.History(root)
    names = capture_contract.git(history, "ls-tree", "-r", "-z", "--name-only", revision, "--", *SOURCE_SCOPE)
    files = {}
    for raw_name in names.split(b"\0"):
        if not raw_name:
            continue
        name = raw_name.decode()
        capture_contract.source_path(name)
        files[name] = digest(root / name)
        require(files[name] == capture_contract.sha256(history.read(revision, name)),
                "source differs from committed revision: " + name)
    require(files and "tests/benchmarks/compilation/driver.cpp" in files, "incomplete source inventory")
    return files


def build_files(directory):
    paths = {directory / "CMakeCache.txt", directory / "compile_commands.json"}
    paths.update(path for path in (directory / "conan").rglob("*") if path.is_file())
    paths.update((directory / "CMakeFiles").glob("*/CMake*Compiler.cmake"))
    return {str(path.relative_to(directory)): digest(path) for path in sorted(paths)}


def configuration(cache, root, directory):
    require(cache.get("CMAKE_HOME_DIRECTORY") == str(root)
            and cache.get("CMAKE_CACHEFILE_DIR") == str(directory), "build tree has wrong source or output root")
    require(cache.get("CMAKE_BUILD_TYPE") == "Release" and cache.get("FORGE_ENABLE_SANITIZERS") == "OFF"
            and cache.get("BUILD_TESTING") == "ON" and cache.get("FORGE_BUILD_CLI") == "ON",
            "native comparison requires Release, tests/CLI enabled and sanitizers disabled")
    selected = capture_contract.comparable_configuration(cache)
    for key in ("CMAKE_OSX_DEPLOYMENT_TARGET", "CMAKE_C_COMPILER_LAUNCHER", "CMAKE_CXX_COMPILER_LAUNCHER"):
        selected[key] = cache.get(key, "")
    # Conan toolchain paths belong to each build tree; other configuration values
    # must match across roles, including selected compilers, SDK and flags.
    return {key: value.replace(str(directory), "<build>").replace(str(root), "<source>")
            for key, value in selected.items()}


def prepare_source(role, root, directory, out):
    record = {"role": role, "root": str(root), "build": str(directory), **git_state(root)}
    if role == "baseline":
        require(record["revision"] == BASELINE, "baseline must be the reviewed 7cfd438 revision")
    else:
        require(root == ROOT and record["revision"] != BASELINE, "candidate must be this committed producer checkout")
    record["source_sha256"] = source_files(root, record["revision"])
    cache = capture_contract.cache_values((directory / "CMakeCache.txt").read_text())
    record["configuration"] = configuration(cache, root, directory)
    record["compiler_configuration"] = {key: cache.get(key, "") for key in
        ("CMAKE_C_COMPILER", "CMAKE_CXX_COMPILER", "CMAKE_COMMAND", "LLVM_DIR",
         "CMAKE_C_COMPILER_LAUNCHER", "CMAKE_CXX_COMPILER_LAUNCHER")}
    argv = [cache["CMAKE_COMMAND"], "--build", directory, "--target", "compilation_scalability_driver",
            "forge", "forge_startup", "forge_runtime", "--clean-first", "--parallel", "2"]
    record["clean_build"] = command(argv, timeout=600)
    target = out / "preflight" / role
    target.mkdir(parents=True)
    write_json(target / "source.json", record)
    succeeded(record["clean_build"], role + " clean build")
    after_cache = capture_contract.cache_values((directory / "CMakeCache.txt").read_text())
    require(configuration(after_cache, root, directory) == record["configuration"], "build configuration changed during rebuild")
    require(source_files(root, record["revision"]) == record["source_sha256"]
            and git_state(root)["revision"] == record["revision"], "source changed during clean build")
    record["build_file_sha256"] = build_files(directory)
    for name in record["build_file_sha256"]:
        destination = target / "build" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(directory / name, destination)
    products = {"driver": directory / "tests/compilation_scalability_driver", "forge": directory / "forge",
                "startup": directory / "libforge_startup.a", "runtime": directory / "libforge_runtime.a"}
    record["products"] = {name: {"path": str(path), "sha256": digest(path), "bytes": path.stat().st_size}
                          for name, path in products.items()}
    record["observation_contract"] = contracts.resolve_observation_contract(
        record["revision"], history=capture_contract.History(root), source_sha256=record["source_sha256"])
    write_json(target / "source.json", record)
    return record


def tool_identity(path, arguments=("--version",)):
    path = Path(path)
    record = {"path": str(path), "resolved_path": str(path.resolve()), "sha256": digest(path)}
    if arguments is not None:
        record["version"] = command([path, *arguments])
        succeeded(record["version"], "tool version: " + str(path))
    return record


def prepare_tools(llvm, sources):
    tools = {name: tool_identity(llvm / name) for name in
             ("llvm-config", "clang", "clang++", "llvm-mc", "lld-link", "opt", "llc")}
    require(tools["llvm-config"]["version"]["stdout"].strip() == "23.1.5", "LLVM23.1.5 is required")
    for name, tool in tools.items():
        if name != "llvm-config":
            require(re.search(r"(?:clang version|LLVM version|LLD) 23\.1\.5(?:\s|$)",
                              tool["version"]["stdout"]), "inconsistent LLVM tool version: " + name)
    host_target = command([llvm / "llvm-config", "--host-target"])
    require(re.match(r"(?:arm64|aarch64)-apple-", succeeded(host_target, "LLVM host target")),
            "selected LLVM tools are not native Darwin ARM64")
    config = sources["candidate"]["compiler_configuration"]
    require(config["LLVM_DIR"] == str(llvm.parent / "lib/cmake/llvm"), "build uses a different LLVM installation")
    for name, key in (("c_compiler", "CMAKE_C_COMPILER"), ("cxx_compiler", "CMAKE_CXX_COMPILER"),
                      ("cmake", "CMAKE_COMMAND")):
        tools[name] = tool_identity(config[key])
    for language in ("C", "CXX"):
        launcher = config["CMAKE_" + language + "_COMPILER_LAUNCHER"]
        if launcher:
            require(";" not in launcher, "comparison requires one recorded compiler launcher executable")
            tools[language.lower() + "_compiler_launcher"] = tool_identity(launcher)
    tools["xcrun"] = tool_identity("/usr/bin/xcrun")
    selected = {name: command(["/usr/bin/xcrun", "--sdk", "macosx", "--find", name]) for name in ("clang++", "ld")}
    tools["native_clangxx"] = tool_identity(succeeded(selected["clang++"], "native C++ linker driver"))
    tools["native_ld"] = tool_identity(succeeded(selected["ld"], "native linker"), ("-version_details",))
    tools["process_observer"] = tool_identity("/bin/ps", None)
    sdk = {name: command(["/usr/bin/xcrun", "--sdk", "macosx", "--show-sdk-" + name])
           for name in ("path", "version", "build-version")}
    for name, receipt in sdk.items():
        succeeded(receipt, "macOS SDK " + name)
    sdk_path = Path(sdk["path"]["stdout"].strip())
    sdk["settings_sha256"] = {str(path): digest(path) for path in
                              (sdk_path / "SDKSettings.json", sdk_path / "SDKSettings.plist") if path.is_file()}
    archive = os.environ.get("FORGE_LLVM_SHA256")
    if archive is not None:
        capture_contract.valid_digest(archive, "workflow LLVM package archive")
    return {"tools": tools, "native_tool_selection": selected, "sdk": sdk, "llvm_host_target": host_target,
            "llvm_package_archive_sha256_declaration": archive}


def producer_identity(revision):
    history = capture_contract.History(ROOT)
    result = {name: digest(ROOT / name) for name in PRODUCERS}
    require(all(value == capture_contract.sha256(history.read(revision, name)) for name, value in result.items()),
            "measurement/validation producer differs from committed candidate")
    return result


def postcheck(manifest):
    sources = {}
    for role, source in manifest["sources"].items():
        root, directory = Path(source["root"]), Path(source["build"])
        state = git_state(root)
        require(state["revision"] == source["revision"], "source revision changed during capture")
        state["source_sha256"] = source_files(root, source["revision"])
        state["build_file_sha256"] = build_files(directory)
        state["product_sha256"] = {name: digest(product["path"]) for name, product in source["products"].items()}
        require(state["source_sha256"] == source["source_sha256"]
                and state["build_file_sha256"] == source["build_file_sha256"]
                and state["product_sha256"] == {name: product["sha256"] for name, product in source["products"].items()},
                "source, build configuration or product changed during capture: " + role)
        sources[role] = state
    tool_hashes = {name: digest(tool["path"]) for name, tool in manifest["toolchain"]["tools"].items()}
    require(tool_hashes == {name: tool["sha256"] for name, tool in manifest["toolchain"]["tools"].items()},
            "selected tool executable changed during capture")
    producers = producer_identity(manifest["sources"]["candidate"]["revision"])
    require(producers == manifest["producer_sha256"], "producer changed during capture")
    environment = {name: os.environ.get(name) for name in ENVIRONMENT}
    require(environment == manifest["environment"], "recorded build/runtime environment changed")
    sdk = manifest["toolchain"]["sdk"]
    sdk_hashes = {path: digest(path) for path in sdk["settings_sha256"]}
    require(sdk_hashes == sdk["settings_sha256"], "SDK metadata changed during capture")
    selections = {name: command(row["argv"]) for name, row in manifest["toolchain"]["native_tool_selection"].items()}
    require(selections == manifest["toolchain"]["native_tool_selection"], "native tool selection changed")
    return {"sources": sources, "tool_sha256": tool_hashes, "producer_sha256": producers,
            "sdk_settings_sha256": sdk_hashes, "native_tool_selection": selections,
            "environment": environment, "completed": True}


def metrics(profile, receipt):
    stages = {stage["stage"]: stage for stage in profile["stages"]}
    backend = [stages[name] for name in ("optimization", "code_generation", "native_linking") if name in stages]
    samples = [sample for sample in receipt["samples"] if any(
        stage["start_unix_ns"] <= sample["scan_start_unix_ns"] <= sample["scan_end_unix_ns"] <= stage["end_unix_ns"]
        for stage in backend)]
    multiple = [sample for sample in samples if sample["processes"] >= 2]
    first = backend[0]
    return {"wall_seconds": receipt["wall_seconds"],
            "parent_backend_start_rss_bytes": first["parent_rss_start_bytes"],
            "parent_lifetime_high_water_rss_bytes": max((stage["parent_lifetime_peak_rss_end_bytes"]
                for stage in profile["stages"] if stage["parent_lifetime_peak_rss_end_bytes"] is not None), default=None),
            "sampled_group_peak_rss_bytes": receipt["sampled_process_group_peak_rss_bytes"],
            "backend_interval_sampled_group_peak_rss_bytes": max((sample["rss_bytes"] for sample in samples), default=None),
            "backend_interval_multiple_process_sample_count": len(multiple),
            "backend_interval_multiple_process_peak_rss_bytes": max((sample["rss_bytes"] for sample in multiple), default=None),
            "native_linking_stage_wall_seconds": stages["native_linking"]["wall_seconds"],
            "temporary_logical_peak_bytes": receipt["sampled_work_directory_peak_logical_bytes"],
            "temporary_allocated_peak_bytes": receipt["sampled_work_directory_peak_allocated_bytes"],
            "sampler_wall_seconds": receipt["sampler_wall_seconds"],
            "executable_bytes": profile["counts"]["final_executable_bytes"]}


def validate_compilation(out, row, source, workload):
    profile, diagnostics, lifetimes = observation.read_streams(out, row, source["observation_contract"])
    receipt = row["receipt"]
    observation.validate_samples(receipt, CONFIGURATION)
    observation.validate_cleanup(receipt, True, [])
    if profile is not None:
        observation.validate_profile(profile, receipt, row)
    observation.validate_diagnostics(diagnostics, {"diagnostics": observation.parse_diagnostic_contract(
        (Path(source["root"]) / "compiler/src/diagnostics.def").read_text())})
    observation.validate_outcome(row, profile, diagnostics, CONFIGURATION, out)
    require(row["profile"] == observation.normalize(profile, receipt), "raw and attributed compiler profiles differ")
    lifetime = validate_lifetimes.validate_lifetimes(lifetimes, profile, receipt,
        contract=source["observation_contract"], execution="driver", mode="native", optimization=row["optimization"])
    if row["status"] == "passed":
        require(row["output_bytes"] == profile["counts"]["final_executable_bytes"], "executable byte counter differs")
        for actual, predicted in (("recovered_functions", "expected_reachable_functions"),
                                  ("recovered_instructions", "expected_reachable_instructions"),
                                  ("call_graph_edges", "expected_call_edges")):
            require(profile["counts"][actual] == workload[predicted], "generated input graph differs from compiler counts")
        row["metrics"] = metrics(profile, receipt)
    row["lifetime_validation"] = lifetime


def execute(out, row, executable):
    expected = expected_exit(row["family"], row["target"])
    if expected is None:
        return {"status": "not-run-compilation-only", "reason": "dense DAG dynamic execution can be exponential"}
    directory = out / "executions" / row["id"]
    receipt = measure([executable], directory, timeout=CONFIGURATION["execution_timeout_seconds"],
                      interval=CONFIGURATION["interval"], memory_limit=CONFIGURATION["memory_limit_mib"] * 1024 ** 2)
    stdout, stderr = (directory / name for name in ("stdout.txt", "stderr.txt"))
    errors = []
    try:
        observation.validate_samples(receipt, {**CONFIGURATION, "timeout": CONFIGURATION["execution_timeout_seconds"]})
        observation.validate_cleanup(receipt, True, [])
        require(receipt["sampling_errors"] == [], "finite execution observer reported sampling errors")
        require(not receipt["stop_reason"] and receipt["returncode"] == expected
                and not stdout.read_bytes() and not stderr.read_bytes(), "finite synthetic execution differs from expected observations")
    except (KeyError, TypeError, ValueError) as error:
        errors.append(str(error))
    result = {"status": "passed" if not errors else "failed", "receipt": receipt,
              "expected_exit_status": expected, "expected_stdout": "", "expected_stderr": "",
              "stdout_sha256": digest(stdout), "stderr_sha256": digest(stderr), "validation_errors": errors}
    write_json(directory / "receipt.json", result)
    shutil.rmtree(directory / "work")
    return result


def stats(values):
    available = [value for value in values if value is not None]
    return {"median": statistics.median(available) if available else None,
            "min": min(available) if available else None, "max": max(available) if available else None,
            "available": len(available), "requested": len(values)}


def compare_pair(baseline, candidate):
    result = {"baseline": baseline["id"], "candidate": candidate["id"], "status": "failed"}
    if baseline["status"] != "passed" or candidate["status"] != "passed":
        return {**result, "reason": "paired compilation did not complete successfully"}
    left, right = baseline["profile"]["counts"], candidate["profile"]["counts"]
    frontend_equal = all(left[name] == right[name] for name in observation.COUNTERS - ARTIFACT_COUNTS)
    dense = baseline["family"] == "dense"
    executed = all(row.get("execution", {}).get("status") == "passed" for row in (baseline, candidate))
    execution_equal = (baseline.get("execution", {}).get("expected_exit_status")
                       == candidate.get("execution", {}).get("expected_exit_status")) if executed else None
    result.update(status="passed" if frontend_equal and (dense or executed and execution_equal) else "failed",
                  complete_count_vectors_equal=left == right, frontend_count_vectors_equal=frontend_equal,
                  native_executable_bytes_identical=baseline["output_sha256"] == candidate["output_sha256"],
                  baseline_output_sha256=baseline["output_sha256"], candidate_output_sha256=candidate["output_sha256"],
                  finite_execution_checked=executed, finite_execution_observations_match=execution_equal,
                  compilation_only=dense,
                  candidate_minus_baseline={key: candidate["metrics"][key] - baseline["metrics"][key]
                      if baseline["metrics"][key] is not None and candidate["metrics"][key] is not None else None
                      for key in baseline["metrics"]})
    return result


def summary(rows):
    indexed = {row["id"]: row for row in rows}
    pairs, groups = [], []
    for family, target in WORKLOADS:
        workload = f"{family}-{target}"
        for optimization in ("O0", "O2"):
            group = []
            for repetition in (1, 2):
                names = [f"{role}-{workload}-{optimization}-r{repetition}" for role in ("baseline", "candidate")]
                pair = compare_pair(*(indexed[name] for name in names))
                pair.update(workload=workload, optimization=optimization, repetition=repetition)
                group.append(pair)
                pairs.append(pair)
            successful = [pair for pair in group if pair["status"] == "passed"]
            groups.append({"workload": workload, "optimization": optimization,
                           "successful_pairs": len(successful), "requested_pairs": 2,
                           "paired_candidate_minus_baseline": ({key: stats([pair["candidate_minus_baseline"][key]
                               for pair in successful]) for key in successful[0]["candidate_minus_baseline"]} if successful else {})})
    return {"schema": "forge.backend-lifetimes-native-comparison.v1", "status": "passed" if all(
                pair["status"] == "passed" for pair in pairs) else "failed", "planned_cells": 40,
            "successful_compilations": sum(row["status"] == "passed" for row in rows),
            "successful_finite_executions": sum(row.get("execution", {}).get("status") == "passed" for row in rows),
            "successful_pairs": sum(pair["status"] == "passed" for pair in pairs),
            "native_guest_qualification": False, "pairs": pairs, "groups": groups, "limitations": LIMITATIONS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline-source", "candidate-source", "baseline-build", "candidate-build", "llvm-bin", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    for name, value in vars(args).items():
        setattr(args, name, value.resolve())
    if args.out.exists():
        parser.error("use a fresh evidence directory")
    args.out.mkdir(parents=True)
    cells, rows = plan(), []
    manifest = {"schema": "forge.backend-lifetimes-native-capture.v1", "mode": "native",
                "native_guest_qualification": False, "started_utc": datetime.now(timezone.utc).isoformat(),
                "configuration": CONFIGURATION, "capture_root": str(args.out), "invocation": [sys.executable, *sys.argv],
                "platform": platform.platform(), "architecture": platform.machine(), "python": sys.version,
                "github": {name: os.environ.get(name) for name in
                    ("GITHUB_REF", "GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_WORKFLOW")},
                "environment": {name: os.environ.get(name) for name in ENVIRONMENT},
                "source_scopes": list(SOURCE_SCOPE), "sources": {}, "load_before": list(os.getloadavg())}
    write_json(args.out / "plan.json", {"schema": "forge.backend-lifetimes-native-plan.v1",
                                      "configuration": CONFIGURATION, "cells": cells})
    try:
        require(platform.system() == "Darwin" and platform.machine() == "arm64", "native comparison requires Darwin ARM64")
        for role in ("baseline", "candidate"):
            manifest["sources"][role] = prepare_source(role, getattr(args, role + "_source"), getattr(args, role + "_build"), args.out)
            write_json(args.out / "manifest.json", manifest)
        require(manifest["sources"]["baseline"]["configuration"] == manifest["sources"]["candidate"]["configuration"],
                "baseline/candidate effective build configurations differ")
        require(manifest["sources"]["baseline"]["compiler_configuration"]
                == manifest["sources"]["candidate"]["compiler_configuration"],
                "baseline/candidate selected compiler, launcher, CMake or LLVM paths differ")
        manifest["producer_sha256"] = producer_identity(manifest["sources"]["candidate"]["revision"])
        manifest["toolchain"] = prepare_tools(args.llvm_bin, manifest["sources"])
        manifest["host"] = {name: command(argv) for name, argv in {
            "uname": ["uname", "-a"], "macos": ["sw_vers"], "xcode": ["xcodebuild", "-version"],
            "hardware": ["sysctl", "hw.model", "hw.pagesize", "hw.ncpu", "hw.memsize", "machdep.cpu.brand_string"]}.items()}
        for name, receipt in manifest["host"].items():
            succeeded(receipt, name + " host inventory")
        write_json(args.out / "manifest.json", manifest)
        begun = time.monotonic()
        workloads = {}
        for family, target in WORKLOADS:
            name = f"{family}-{target}"
            input_commands = []
            def input_command(argv, **_kwargs):
                remaining = CONFIGURATION["total_seconds"] - (time.monotonic() - begun)
                require(remaining > 0, "total experiment budget exhausted during input generation")
                record = command(argv, timeout=min(120, remaining))
                input_commands.append(record)
                write_json(args.out / "inputs" / name / "build-receipts.json", input_commands)
                succeeded(record, "input generation")
            image, facts = build(Workload(family, target), args.out / "inputs" / name,
                                 args.llvm_bin / "llvm-mc", args.llvm_bin / "lld-link", run=input_command)
            write_json(image.parent / "workload.json", facts)
            write_json(image.parent / "build-receipts.json", input_commands)
            workloads[name] = (image, facts)
        (args.out / "executables").mkdir()
        for cell in cells:
            row = {**cell, "status": "not-run-total-experiment-budget"}
            if time.monotonic() - begun + CONFIGURATION["timeout"] + CONFIGURATION["execution_timeout_seconds"] > CONFIGURATION["total_seconds"]:
                rows.append(row)
                write_json(args.out / "results.json", rows)
                continue
            source = manifest["sources"][cell["role"]]
            image, facts = workloads[cell["workload"]]
            require(digest(image) == facts["pe"]["sha256"], "input changed before trial")
            directory = args.out / "runs" / cell["id"]
            output = directory / "work/program"
            products = source["products"]
            argv = [products["driver"]["path"], image, output, args.llvm_bin / "opt", args.llvm_bin / "llc",
                    products["startup"]["path"], products["runtime"]["path"], cell["optimization"], "native"]
            receipt = measure(argv, directory, timeout=CONFIGURATION["timeout"], interval=CONFIGURATION["interval"],
                              memory_limit=CONFIGURATION["memory_limit_mib"] * 1024 ** 2)
            outcome = qualify(receipt, (directory / "stderr.txt").read_text(), facts, "native", cell["optimization"],
                              contract=source["observation_contract"])
            row.update(outcome, receipt=receipt, input_sha256=facts["pe"]["sha256"])
            if output.is_file():
                row.update(output_sha256=digest(output), output_bytes=output.stat().st_size)
                retained = args.out / "executables" / (row["output_sha256"] + ".macho")
                if not retained.exists():
                    shutil.copy2(output, retained)
                row["retained_output"] = str(retained.relative_to(args.out))
            try:
                validate_compilation(args.out, row, source, facts)
                if row["status"] == "passed":
                    require(output.is_file() and digest(retained) == row["output_sha256"], "published executable is missing or changed")
            except (KeyError, TypeError, ValueError) as error:
                row["validation_errors"].append(str(error))
            if row["validation_errors"]:
                row["status"] = "measurement-error"
            write_json(directory / "receipt.json", row)
            if row["status"] == "passed":
                row["execution"] = execute(args.out, row, retained)
                require(digest(retained) == row["output_sha256"], "executed artifact changed")
                write_json(directory / "receipt.json", row)
            rows.append(row)
            write_json(args.out / "results.json", rows)
            shutil.rmtree(directory / "work")
            print(cell["id"], row["status"], row.get("execution", {}).get("status", "not-executed"), flush=True)
        manifest["post_capture"] = postcheck(manifest)
        manifest["input_sha256_after_capture"] = {name: digest(image) for name, (image, _) in workloads.items()}
        require(manifest["input_sha256_after_capture"] == {name: facts["pe"]["sha256"] for name, (_, facts) in workloads.items()},
                "immutable input changed during capture")
        manifest["load_after"] = list(os.getloadavg())
        write_json(args.out / "manifest.json", manifest)
        result = summary(rows)
        result["source_revisions"] = {role: source["revision"] for role, source in manifest["sources"].items()}
        result["producer_sha256"] = manifest["producer_sha256"]
        write_json(args.out / "comparison.json", result)
        write_json(args.out / "completion.json", {"status": result["status"], "planned_cells": len(cells),
            "observed_cells": sum("receipt" in row for row in rows), "successful_compilations": result["successful_compilations"],
            "successful_finite_executions": result["successful_finite_executions"], "successful_pairs": result["successful_pairs"],
            "post_capture_identity_checks_completed": True, "native_guest_qualification": False})
        return 0 if result["status"] == "passed" else 1
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError, capture_contract.MissingEvidence) as error:
        write_json(args.out / "manifest.json", manifest)
        write_json(args.out / "results.json", rows)
        write_json(args.out / "completion.json", {"status": "blocked" if not rows else "interrupted",
            "error": str(error), "planned_cells": len(cells), "observed_cells": sum("receipt" in row for row in rows),
            "failed_command": getattr(error, "command_receipt", None),
            "native_guest_qualification": False})
        return 2
    finally:
        files = {str(path.relative_to(args.out)): digest(path) for path in sorted(args.out.rglob("*"))
                 if path.is_file() and path.name != "files.json"}
        write_json(args.out / "files.json", files)


if __name__ == "__main__":
    raise SystemExit(main())
