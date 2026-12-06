#!/usr/bin/env python3
"""Opt-in RTP.2b PE inspection/admission probe. Never executes guest code.

The pinned LLVM-mingw route reuses RTP.1a's actual header/import closure. The
LLVM/shim route is a separately identified rebuild used to exercise Forge's
admission on a Darwin host; it is not the original toolchain's artifact.
Inputs must already exist. No downloads or production changes are performed.
"""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import re
import shlex
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "runtime-component-sourcing"
SOURCE = "mingw-w64-crt/misc/onexit_table.c"
REVISION = "819a6ec2ea87c19814b287e21d65e0dc7f05abba"
EXPORTS = ["_initialize_onexit_table", "_register_onexit_function", "_execute_onexit_table"]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mingw", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--toolchain", type=Path)
    mode.add_argument("--llvm-bin", type=Path)
    parser.add_argument("--forge", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        parser.error("--output must be empty")
    root = args.mingw.resolve()
    provenance = json.loads((PRIOR / "provenance-stateful.json").read_text())
    source = root / SOURCE
    commands = []

    def run(argv, *, required=True):
        argv = list(map(str, argv))
        result = subprocess.run(argv, capture_output=True, text=True, timeout=120)
        entry = dict(argv=argv, returncode=result.returncode,
                     stdout=result.stdout, stderr=result.stderr)
        commands.append(entry)
        (out / "commands.json").write_text(json.dumps(commands, indent=2) + "\n")
        if required and result.returncode:
            raise RuntimeError(f"command failed: {argv!r}\n{result.stderr}")
        return entry

    if run(["git", "-C", root, "rev-parse", "HEAD"])["stdout"].strip() != REVISION:
        raise RuntimeError("wrong upstream revision")
    if run(["git", "-C", root, "status", "--porcelain"])["stdout"].strip():
        raise RuntimeError("modified upstream checkout")
    if sha(source) != provenance["upstream_implementation"]["sha256"]:
        raise RuntimeError("wrong source digest")

    if args.toolchain:
        toolchain = args.toolchain.resolve()
        tool = toolchain / "bin"
        cc = [tool / "x86_64-w64-mingw32-clang"]
        flags = ["-D_CRTBLD", "-D__LIBMSVCRT__"]
        library = toolchain / provenance["guest_link_input"]["path"]
        if sha(library) != provenance["guest_link_input"]["sha256"]:
            raise RuntimeError("wrong import archive digest")
        for item in provenance["guest_compilation_files"]:
            if item["origin"] == "toolchain-header":
                if sha(toolchain / item["path"]) != item["sha256"]:
                    raise RuntimeError(f"wrong header digest: {item['path']}")
        build_mode = "RTP.1a-pinned-LLVM-mingw-header-and-import-closure"
        closure = {"authoritative_record": "../runtime-component-sourcing/provenance-stateful.json",
                   "included_headers_verified": True,
                   "import_archive_sha256": sha(library)}
    else:
        tool = args.llvm_bin.resolve()
        cc = [tool / "clang", "--target=x86_64-w64-windows-gnu"]
        spec = importlib.util.spec_from_file_location(
            "rtp1", HERE.parent / "runtime-provider-bootstrap/runtime_provider_probe.py")
        prior = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(prior)
        shim = out / "shim"
        shim.mkdir()
        (shim / "process.h").write_text(prior.STATE_HEADER)
        (shim / "stdlib.h").write_text(
            "typedef __SIZE_TYPE__ size_t;\n#define NULL ((void *)0)\n"
            "void *calloc(size_t, size_t);\nvoid *realloc(void *, size_t);\nvoid free(void *);\n")
        flags = ["-nostdinc", "-I", shim]
        definition = out / "msvcrt.def"
        definition.write_text("LIBRARY msvcrt.dll\nEXPORTS\n_lock\n_unlock\ncalloc\nrealloc\nfree\n")
        library = out / "msvcrt.lib"
        run([tool / "llvm-dlltool", "-m", "i386:x86-64", "-d", definition, "-l", library])
        build_mode = "LLVM-with-original-research-declarations-and-generated-import-records"
        closure = {"declaration_shim_origin": "RTP.1 original STATE_HEADER; local original allocator declarations",
                   "process_h_sha256": sha(shim / "process.h"),
                   "stdlib_h_sha256": sha(shim / "stdlib.h"),
                   "import_definition_sha256": sha(definition),
                   "import_archive_sha256": sha(library),
                   "imports_are_runtime_implementations": False,
                   "compatibility_scope": "machine artifact/admission only, no Windows layout or behavior qualification"}

    versions = {name: run([tool / name, "--version"])["stdout"]
                for name in ("clang", "lld-link", "llvm-readobj")}
    definition = out / "table.def"
    definition.write_text("LIBRARY rtp_table\nEXPORTS\n" + "\n".join(EXPORTS) + "\n")
    obj, dll = out / "onexit.obj", out / "table.dll"
    compile_flags = ["-O2", "-fno-builtin", "-funwind-tables", "-ffunction-sections", "-fdata-sections", *flags]
    dependencies = run([*cc, *compile_flags, "-M", source])["stdout"]
    if args.toolchain:
        observed_inputs = {Path(item).resolve() for item in
                           shlex.split(dependencies.replace("\\\n", " ").split(":", 1)[1])}
        expected_inputs = {source.resolve()} | {
            (toolchain / item["path"]).resolve() for item in provenance["guest_compilation_files"]
            if item["origin"] == "toolchain-header"}
        if observed_inputs != expected_inputs:
            raise RuntimeError("actual preprocessor closure differs from verified RTP.1a inputs")
        closure["actual_dependency_set_verified"] = True
    run([*cc, *compile_flags, "-c", source, "-o", obj])
    run([tool / "lld-link", "/lldmingw", "/dll", "/noentry", "/nodefaultlib", "/machine:x64",
         "/timestamp:0", "/opt:ref", "/opt:noicf", f"/def:{definition}", f"/out:{dll}", obj, library])
    details = run([tool / "llvm-readobj", "--file-headers", "--sections", "--coff-imports",
                   "--coff-exports", "--unwind", dll])["stdout"]
    (out / "pe-inspection.txt").write_text(details)
    exports = re.findall(r"Export \{.*?\n  Name: ([^\n]+).*?\n  RVA: (0x[0-9A-Fa-f]+)", details, re.S)
    imports = re.findall(r"  Symbol: ([^ ]+)", details)
    if sorted(name for name, _ in exports) != sorted(EXPORTS):
        raise RuntimeError("unexpected exports")
    if sorted(imports) != sorted(["_lock", "_unlock", "calloc", "realloc", "free"]):
        raise RuntimeError("unexpected dependency closure")
    receipt = {
        "schema_version": 1, "stage": "PE compilation and inspection",
        "host": platform.platform(), "source_revision": REVISION,
        "source_sha256": sha(source), "script_sha256": sha(__file__),
        "build_mode": build_mode, "tools": versions, "closure": closure,
        "preprocessor_dependencies": dependencies, "object_sha256": sha(obj),
        "pe": {"sha256": sha(dll), "bytes": dll.stat().st_size,
               "exports": [{"name": name, "rva": rva} for name, rva in exports],
               "imports": imports, "unwind_entries": details.count("RuntimeFunction {"),
               "entry_rva": re.search(r"AddressOfEntryPoint: (\S+)", details)[1],
               "tls_rva": re.search(r"TLSTableRVA: (\S+)", details)[1]},
        "windows_execution": "not attempted by this probe",
        "wine_execution": "not attempted by this probe",
        "forge_translation": "not run: --forge not supplied",
        "native_linkage": "not run: no admitted translation",
        "native_execution": "not run: no admitted translation"}
    if args.toolchain:
        previous = json.loads((PRIOR / "stateful-evidence.json").read_text())["variants"]["v12"]["pe"]
        receipt["matches_RTP1a_PE_digest"] = receipt["pe"]["sha256"] == previous["sha256"]
        if not receipt["matches_RTP1a_PE_digest"]:
            raise RuntimeError("pinned PE rebuild differs from RTP.1a")
    if args.forge:
        forge = args.forge.resolve()
        receipt["forge_sha256"] = sha(forge)
        receipt["forge_inspect"] = run([forge, "inspect", dll, "--format", "json"])
        attempts = []
        for name, rva in exports:
            ir = out / f"{name}.ll"
            result = run([forge, "lift", dll, "--rva", rva, "--output", ir,
                          "--diagnostics-format", "json"], required=False)
            result["export"] = name
            result["output_exists"] = ir.exists()
            result["expected_admission_block"] = (result["returncode"] != 0 and
                "ENTRY_DLL" in result["stdout"] + result["stderr"] and not ir.exists())
            attempts.append(result)
        receipt["forge_translation"] = {"attempts": attempts,
            "classification": "blocked at DLL admission" if all(a["expected_admission_block"] for a in attempts)
            else "unexpected result: inspect attempts"}
        if not all(a["expected_admission_block"] for a in attempts):
            (out / "results.json").write_text(json.dumps(receipt, indent=2) + "\n")
            raise RuntimeError("Forge admission behavior changed; do not bypass")
    receipt["commands"] = commands
    (out / "results.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print("RTP2B_PE_JSON=" + json.dumps(receipt, separators=(",", ":")))


if __name__ == "__main__":
    main()
