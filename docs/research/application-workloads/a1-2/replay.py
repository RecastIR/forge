"""Reopen an externally pinned pair of A1.2 producer bundles. Never synthesize missing rows."""
import argparse
import json
from pathlib import Path
import re
import sys

import adler as a
import capture
import native
from adler import (CPU, PES, VARIANTS, completed, identity, pe_file, read, reference, require, sha,
                   streams, verify_bundle, workspace)

sys.path.insert(0, str(a.ROOT / "cmake"))
import ci_host


def check_product(folder, run, config, variant, profile):
    row = completed(folder)
    settings = row["build_environment"]
    require(settings["CMAKE_GENERATOR"] == "Ninja", "wrong generator")
    if config == "Debug":
        deployment = ci_host.TOOLCHAINS["baseline"].debug_differential_deployment
        require(settings["MACOSX_DEPLOYMENT_TARGET"] == deployment and settings["CXXFLAGS"] == "-O0 -g -DDEBUG=1"
                and all(settings[k] for k in ("CC", "CXX", "SDKROOT")), "Debug build profile differs")
    else:
        require(settings == {"CMAKE_GENERATOR": "Ninja"}, "Release inherited Debug overrides")
    product = capture.native_inputs(folder, config, variant)
    require(row["llvm_verified"] is True and row["realization"] == product and row["role"] == variant and row["run"] == run
            and row["configuration"] == config and row["pe"] == PES[config], "realization identity differs")
    require(row["host"]["runner_image"] == profile["image_version"], "native runner differs")
    require(row["deadline"] == native.EXECUTION_TIMEOUT and row["stream_limit"] == native.STREAM_LIMIT
            and native.confirmed_cleanup(row["retirement"], row["exit_code"]), "native retirement or limits differ")
    exe, rva, source, life = row["command"]
    require(rva == str(a.RVA) and exe.endswith(f"/{config}/{variant}/native/bin/differential_workspace")
            and Path(source) == Path(exe).parents[2] / "input.bin"
            and Path(life) == Path(exe).parents[2] / "lifecycle.jsonl", "workspace command differs")
    require((folder / "input.bin").read_bytes() == workspace.request(a.INPUTS), "stale request")
    ir = folder.parent / "generated/lifted.ll"
    observed = a.native_wire(streams(folder, row), row, identity(run, config, variant, product["product"]),
                             (folder / "lifecycle.jsonl").read_bytes(), a.descriptor(ir, config))
    require(observed.stdout == (folder / "a1v1.bin").read_bytes(), "retained adapter output differs")
    return observed


def replay(args):
    require(re.fullmatch(r"[1-9]\d*-1-" + capture.git("rev-parse", "HEAD"), args.run)
            and not capture.git("status", "--porcelain"),
            "replay from the captured producer revision")
    windows, mac = args.evidence / "windows", args.evidence / "mac"
    verify_bundle(windows, "windows", args.run, args.windows_digest)
    verify_bundle(mac, "mac", args.run, args.mac_digest)
    tools = read(mac / "tools.json")
    ci_host.validate_host(tools["profile"], "macos-26", "baseline")
    require(tools["native_build_timeout"] == native.NATIVE_BUILD_TIMEOUT and
            all(re.fullmatch("[0-9a-f]{64}", tools[name]["sha256"]) for name in ("llc", "opt", "clang++", "ld")),
            "incomplete toolchain")
    matrix = {}
    for config in PES:
        pe_file(args.builds, config)
        ref = reference(windows, args.run, config)
        folder = mac / config
        lift = completed(folder)
        require(lift["config"] == config and lift["run"] == args.run and lift["pe"] == PES[config]
                and lift["forge"] == tools["forge"] and lift["observer"] == tools["observer"]
                and sha(folder / "recovery.txt") == sha(CPU / f"{config}-recovery.txt"), "lift identity differs")
        require({p.name for p in folder.iterdir() if p.is_dir()} == {"generated", *VARIANTS},
                "native variants differ")
        for variant in VARIANTS:
            observed = check_product(folder / variant, args.run, config, variant, tools["profile"])
            matrix[f"{config}/{variant}"] = a.compare(ref, observed)
    require(sum(map(len, matrix.values())) == 40, "incomplete comparison matrix")
    return dict(run=args.run, windows=args.windows_digest, mac=args.mac_digest, matched_records=matrix)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("builds", type=Path)
    parser.add_argument("evidence", type=Path)
    for name in ("run", "windows-digest", "mac-digest"):
        parser.add_argument("--" + name, required=True)
    print(json.dumps(replay(parser.parse_args()), indent=2))
