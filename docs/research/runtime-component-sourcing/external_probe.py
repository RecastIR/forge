#!/usr/bin/env python3
"""Copy and inspect opt-in research artifacts; do not resolve or execute them."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--llvm-readobj", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--leaf-evidence", type=Path,
                        default=Path(__file__).with_name("leaf-evidence.json"))
    args = parser.parse_args()
    source = args.artifacts.resolve()
    inspector = args.llvm_readobj.resolve()
    output = args.output.resolve()
    if output.exists():
        parser.error("output must be a new disposable directory")
    if not inspector.is_file():
        parser.error("llvm-readobj must be an existing executable")
    names = ("musl.dll", "reactos_unsigned.dll", "musl-arm64.dll")
    evidence = json.loads(args.leaf_evidence.read_text())
    expected_digests = {
        "musl.dll": evidence["variants"]["musl"]["pe"]["sha256"],
        "reactos_unsigned.dll": evidence["variants"]["reactos_unsigned"]["pe"]["sha256"],
        "musl-arm64.dll": evidence["contradictory_artifact"]["sha256"],
    }
    for name in names:
        if not (source / name).is_file():
            parser.error(f"missing input artifact: {name}")
        if sha256(source / name) != expected_digests[name]:
            parser.error(f"artifact differs from selected leaf receipt: {name}")

    output.mkdir(parents=True)
    external = output / "external-inputs"
    external.mkdir()
    version = subprocess.run(
        [str(inspector), "--version"], check=True, text=True, capture_output=True
    ).stdout
    results = {
        "scope": "External copy and LLVM PE inspection only; no Forge admission or execution",
        "producer_sha256": sha256(Path(__file__)),
        "leaf_evidence_sha256": sha256(args.leaf_evidence),
        "required_binding_reference": "runtime/include/forge/service_signature.h::crtStrcmp",
        "required_guest_machine": "AMD64",
        "inspector": {"path": str(inspector), "sha256": sha256(inspector), "version": version},
        "artifacts": [],
        "forge_resolver": "not implemented",
        "forge_cli_inspection": "not run: no local Forge CLI/build toolchain",
    }
    for name in names:
        original = source / name
        copied = external / name
        shutil.copyfile(original, copied)
        before, after = sha256(original), sha256(copied)
        if before != after:
            raise RuntimeError(f"copied artifact digest changed: {name}")
        command = [str(inspector), "--file-headers", "--coff-imports", "--coff-exports", "--unwind", str(copied)]
        completed = subprocess.run(command, check=True, text=True, capture_output=True)
        (output / (name + ".txt")).write_text(completed.stdout)
        # Check the real inspector facts, not the fixture's filename. This validates
        # this experiment's inputs; it is not a Forge provider admission mechanism.
        machine = re.search(r"^  Machine: (IMAGE_FILE_MACHINE_\w+)", completed.stdout, re.M)
        export_blocks = re.findall(r"Export \{(.*?)\n\}", completed.stdout, re.S)
        exports = []
        for block in export_blocks:
            match = re.search(r"^  Name: (.+)$", block, re.M)
            if match:
                exports.append(match.group(1))
        if machine is None or exports != ["strcmp"]:
            raise RuntimeError(f"unexpected machine/export inspection: {name}")
        observed_machine = machine.group(1)
        if observed_machine not in ("IMAGE_FILE_MACHINE_AMD64", "IMAGE_FILE_MACHINE_ARM64"):
            raise RuntimeError(f"unexpected fixture architecture: {observed_machine}")
        results["artifacts"].append({
            "source_path": str(original),
            "external_path": str(copied),
            "sha256": after,
            "copy_matches_source": True,
            "matches_leaf_receipt": True,
            "observed_machine": observed_machine,
            "observed_exports": exports,
            "command": command,
            "exit_code": completed.returncode,
            "inspector_stdout": completed.stdout,
            "inspector_stderr": completed.stderr,
            "expected_architectural_outcome": (
                "reject for x64 requirement: wrong guest machine; not an executed resolver result"
                if observed_machine != "IMAGE_FILE_MACHINE_AMD64" else
                "structure alone insufficient: behavior, provider resolution and execution remain unqualified"
            ),
        })
    (output / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps({"inspected": len(names), "output": str(output / "results.json")}))


if __name__ == "__main__":
    main()
