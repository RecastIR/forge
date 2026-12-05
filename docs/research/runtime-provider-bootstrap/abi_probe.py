#!/usr/bin/env python3
"""Compile source-layout evidence only; never execute or retarget guest IR."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clang", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    compiler = args.clang.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    source = Path(__file__).with_name("abi-probe.c")
    shutil.copyfile(source, output / "probe.c")
    banner = subprocess.check_output([str(compiler), "--version"], text=True)
    result = {
        "tool": banner.splitlines()[0],
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "field_order": ["long_bytes", "wchar_bytes", "pointer_bytes",
                        "long_double_bytes", "pointer_field_offset",
                        "record_bytes", "va_list_bytes"],
        "targets": [],
    }
    targets = [("win-gnu", "x86_64-w64-windows-gnu"),
               ("win-msvc", "x86_64-pc-windows-msvc"),
               ("darwin-arm64", "arm64-apple-macosx11.0.0")]
    for name, triple in targets:
        flags = ["--target=" + triple, "-O1", "-S", "-emit-llvm",
                 "-ffreestanding", "-fno-builtin", "probe.c", "-o", name + ".ll"]
        command = [str(compiler), *flags]
        execution = subprocess.run(command, cwd=output, text=True, capture_output=True)
        item = {"name": name, "triple": triple, "flags": flags,
                "exit": execution.returncode, "stderr": execution.stderr}
        if execution.returncode:
            raise RuntimeError(f"{triple}: {execution.stderr}")
        ir = (output / (name + ".ll")).read_text()
        item["data_layout"] = re.search(r'target datalayout = "(.*)"', ir)[1]
        layout = next(line for line in ir.splitlines() if line.startswith("@layout ="))
        item["layout_fields"] = [int(value) for value in re.findall(r"i64 (\d+)", layout)]
        item["ir_sha256"] = hashlib.sha256(ir.encode()).hexdigest()
        result["targets"].append(item)
    encoded = json.dumps(result, indent=2) + "\n"
    (output / "abi-results.json").write_text(encoded)
    print(encoded, end="")


if __name__ == "__main__":
    main()
