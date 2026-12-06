#!/usr/bin/env python3
"""Build/observe an independent musl-body EXE; never relabel or admit a DLL."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["build", "forge"])
    parser.add_argument("--musl", type=Path)
    parser.add_argument("--toolchain", type=Path)
    parser.add_argument("--windows", type=Path)
    parser.add_argument("--forge", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    commands = []

    def run(argv, required=True):
        result = subprocess.run([str(x) for x in argv], capture_output=True, text=True, timeout=180)
        commands.append({"argv": [str(x) for x in argv], "returncode": result.returncode,
                         "stdout": result.stdout, "stderr": result.stderr})
        if required and result.returncode:
            raise RuntimeError(f"command failed: {argv}: {result.stderr}")
        return result

    report = {"schema_version": 1, "platform": platform.platform(), "machine": platform.machine(),
              "source_head": run(["git", "-C", ROOT, "rev-parse", "HEAD"]).stdout.strip(),
              "scope": "Independent single-image executable containing scalar body; not DLL-provider execution",
              "fixture_sha256": digest(HERE / "strcmp_guest.c"),
              "producer_sha256": digest(Path(__file__)), "status": "incomplete", "builds": {}}
    try:
        if args.mode == "build":
            if not args.toolchain or not args.musl:
                parser.error("build requires --toolchain and --musl")
            suffix = ".exe" if sys.platform == "win32" else ""
            tools = args.toolchain.resolve() / "bin"
            compiler = tools / ("x86_64-w64-mingw32-clang" + suffix)
            report["compiler"] = run([compiler, "--version"]).stdout
            source = args.musl.resolve() / "src/string/strcmp.c"
            provenance = json.loads((HERE.parent / "runtime-component-sourcing/provenance-leaf.json").read_text())
            expected = next(row["sha256"] for row in provenance["incorporated_upstream_files"]
                            if row["source"] == "musl" and row["path"] == "src/string/strcmp.c")
            if digest(source) != expected:
                raise ValueError("source identity mismatch")
            report["musl_sha256"] = expected
            headers = output / "headers"
            headers.mkdir()
            (headers / "string.h").write_text("/* isolated scalar source */\n")
            for opt in ("O0", "O2"):
                obj = output / f"musl-{opt}.obj"
                exe = output / f"strcmp-windows-{opt}.exe"
                flags = [f"-{opt}", "-fno-builtin", "-fno-lto", "-fno-stack-protector"]
                run([compiler, *flags, "-nostdinc", "-I", headers, "-Dstrcmp=rtp_musl_strcmp", "-c", source, "-o", obj])
                run([compiler, *flags, "-nostdlib", HERE / "strcmp_guest.c", obj,
                     "-Wl,-entry,entry", "-Wl,--subsystem,console", "-Wl,--no-insert-timestamp", "-lkernel32", "-o", exe])
                inspection = run([tools / ("llvm-readobj" + suffix), "--file-headers", "--coff-imports", exe]).stdout
                assembly = run([tools / ("llvm-objdump" + suffix), "-d", exe]).stdout
                (output / f"{opt}-inspection.txt").write_text(inspection)
                (output / f"{opt}-disassembly.txt").write_text(assembly)
                row = {"binary": exe.name, "sha256": digest(exe), "object_sha256": digest(obj),
                       "flags": flags, "stage": "cross-built-and-inspected", "expected_exit": 42}
                if sys.platform == "win32":
                    observed = run([exe], required=False)
                    row.update(stage="actual-Windows-independent-EXE-execution", exit=observed.returncode)
                    if observed.returncode != 42 or observed.stdout or observed.stderr:
                        raise ValueError("independent Windows body fixture differs")
                report["builds"][opt] = row
        else:
            if not args.windows or not args.forge:
                parser.error("forge requires --windows and --forge")
            if sys.platform != "darwin" or platform.machine() != "arm64":
                raise ValueError("integrated translation observation requires Darwin ARM64")
            report["forge_sha256"] = digest(args.forge)
            reference = json.loads((args.windows / "guest-results.json").read_text())
            provenance = json.loads((HERE.parent / "runtime-component-sourcing/provenance-leaf.json").read_text())
            expected_musl = next(row["sha256"] for row in provenance["incorporated_upstream_files"]
                                 if row["source"] == "musl" and row["path"] == "src/string/strcmp.c")
            if (reference.get("status") != "completed" or set(reference.get("builds", {})) != {"O0", "O2"} or
                    reference["fixture_sha256"] != report["fixture_sha256"] or
                    reference.get("producer_sha256") != report["producer_sha256"] or
                    reference.get("musl_sha256") != expected_musl):
                raise ValueError("incomplete or mismatched Windows fixture/producer/source identity")
            report["windows_producer_head"] = reference["source_head"]
            for opt, previous in reference["builds"].items():
                pe = args.windows / previous["binary"]
                if (digest(pe) != previous["sha256"] or previous.get("exit") != 42 or
                        previous.get("stage") != "actual-Windows-independent-EXE-execution"):
                    raise ValueError("Windows reference identity/status mismatch")
                native = output / f"strcmp-native-{opt}"
                lifted = run([args.forge.resolve(), "lift", pe.resolve(), "--executable", "--output", native,
                              "--diagnostics-format", "json"], required=False)
                row = {"pe_sha256": digest(pe), "windows_exit": previous["exit"],
                       "compiler_exit": lifted.returncode, "compiler_stdout": lifted.stdout,
                       "compiler_stderr": lifted.stderr, "published": native.is_file()}
                if lifted.returncode:
                    row["stage"] = "Forge-rejected-or-build-blocked"
                    if native.exists():
                        raise ValueError("failed lift published output")
                else:
                    observed = run([native], required=False)
                    row.update(stage="translated-Darwin-execution", native_sha256=digest(native),
                               exit=observed.returncode, stdout=observed.stdout, stderr=observed.stderr,
                               matches_windows=observed.returncode == 42 and not observed.stdout and not observed.stderr)
                    if not row["matches_windows"]:
                        raise ValueError("translated independent body differs from Windows")
                report["builds"][opt] = row
        if set(report["builds"]) != {"O0", "O2"}:
            raise ValueError("both optimization stages are required")
        report["status"] = "completed"
    finally:
        (output / "commands.json").write_text(json.dumps(commands, indent=2) + "\n")
        (output / "guest-results.json").write_text(json.dumps(report, indent=2) + "\n")
    print("RTP2A_GUEST_JSON=" + json.dumps(report, separators=(",", ":")))


if __name__ == "__main__":
    main()
