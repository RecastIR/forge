#!/usr/bin/env python3
"""RTP.1a table probe. Uses existing pinned inputs; performs no downloads.

Only Linux host harnesses execute. Windows PEs are compiled and inspected,
never executed. All generated source, objects and binaries stay in --output.
"""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

sys.dont_write_bytecode = True


SOURCE = "mingw-w64-crt/misc/onexit_table.c"
BASE_REV = "819a6ec2ea87c19814b287e21d65e0dc7f05abba"
UPDATE_REV = "de62c283f3383bd825c98518cb0a42ba071d4ac2"
HEADERS_REV = "7c9cfe6708cafc83c14a2654308b2db62b126eae"
EXPORTS = ["_initialize_onexit_table", "_register_onexit_function", "_execute_onexit_table"]
STDLIB_SHIM = """#ifndef RTP_STDLIB_H
#define RTP_STDLIB_H
typedef __SIZE_TYPE__ size_t;
#define NULL ((void *)0)
void *calloc(size_t, size_t);
void *realloc(void *, size_t);
void free(void *);
#endif
"""


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mingw", type=Path, required=True)
    parser.add_argument("--update-mingw", type=Path, required=True)
    parser.add_argument("--toolchain", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--asan-disable-leak-detection", action="store_true",
                        help="Explicitly disable LSan when the host cannot run it; ASan and UBSan remain enabled")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        parser.error("--output must be empty; use a fresh disposable directory")
    args.mingw = args.mingw.resolve()
    args.update_mingw = args.update_mingw.resolve()
    args.toolchain = args.toolchain.resolve()
    commands = []

    def run(argv, *, filename=None, env=None):
        argv = list(map(str, argv))
        result = subprocess.run(argv, text=True, capture_output=True, check=False, env={**os.environ, **(env or {})})
        commands.append({"argv": argv, "returncode": result.returncode,
                         "stdout": result.stdout, "stderr": result.stderr, "environment_overrides": env or {}})
        (out / "commands.json").write_text(json.dumps(commands, indent=2) + "\n")
        if filename:
            (out / filename).write_text(result.stdout + result.stderr)
        if result.returncode:
            raise RuntimeError(f"command failed: {argv!r}\n{result.stderr}")
        return result.stdout

    for root, expected in [(args.mingw, BASE_REV), (args.update_mingw, UPDATE_REV)]:
        if run(["git", "-C", root, "rev-parse", "HEAD"]).strip() != expected:
            raise RuntimeError(f"unexpected source revision: {root}")
        if run(["git", "-C", root, "status", "--porcelain"]).strip():
            raise RuntimeError(f"source checkout is modified: {root}")

    baseline_path = Path(__file__).resolve().parent.parent / "runtime-provider-bootstrap/runtime_provider_probe.py"
    spec = importlib.util.spec_from_file_location("rtp1_baseline", baseline_path)
    baseline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(baseline)
    shim = out / "shim"
    shim.mkdir()
    (shim / "process.h").write_text(baseline.STATE_HEADER)
    (shim / "stdlib.h").write_text(STDLIB_SHIM)
    # Harnesses use host libc; only the provider object sees the closed shim directory.
    native = out / "native"
    native.mkdir()
    (native / "process.h").write_text(baseline.STATE_HEADER)
    (native / "baseline.c").write_text(baseline.STATE_HARNESS)
    (native / "lifecycle.c").write_text((Path(__file__).parent / "stateful-lifecycle.c").read_text())
    tool = args.toolchain / "bin"
    cc = tool / "x86_64-w64-mingw32-clang"
    results = {"schema_version": 1, "candidate_id": "mingw-onexit",
               "platform": platform.platform(), "libc": platform.libc_ver(),
               "python": platform.python_version(),
               "gcc": run(["gcc", "--version"]), "clang": run([cc, "--version"]),
               "ld": run([tool / "lld-link", "--version"]),
               "llvm_readobj": run([tool / "llvm-readobj", "--version"]),
               "source_revisions": {"baseline": BASE_REV, "update": UPDATE_REV,
                                    "toolchain_headers": HEADERS_REV},
               "source_patches": [], "variants": {},
               "producer_sources": {"stateful_probe.py": sha(Path(__file__)),
                   "stateful-lifecycle.c": sha(Path(__file__).parent / "stateful-lifecycle.c"),
                   "rtp1_runtime_provider_probe.py": sha(baseline_path)}}
    for name, root in [("v12", args.mingw), ("v13", args.update_mingw)]:
        obj = native / f"{name}.o"
        source = root / SOURCE
        native_flags = ["-O2", "-fno-builtin", "-nostdinc", "-I", shim,
                        "-Dcalloc=rtp_calloc", "-Drealloc=rtp_realloc", "-Dfree=rtp_free"]
        deps = run(["gcc", *native_flags, "-M", source])
        run(["gcc", *native_flags, "-c", source, "-o", obj])
        observations = {}
        for harness in ["baseline", "lifecycle"]:
            executable = native / f"{name}-{harness}"
            run(["gcc", "-O2", "-fno-builtin", "-I", native,
                 native / f"{harness}.c", obj, "-pthread", "-o", executable])
            observations[harness] = json.loads(run([executable]))
        guest = out / name
        guest.mkdir()
        guest_flags = ["-O2", "-fno-builtin", "-funwind-tables", "-ffunction-sections",
                       "-fdata-sections", "-D_CRTBLD", "-D__LIBMSVCRT__"]
        deptext = run([cc, *guest_flags, "-M", source])
        dependencies = deptext.replace("\\\n", " ").split(":", 1)[1].split()
        run([cc, *guest_flags, "-c", source, "-o", guest / "onexit.obj"])
        undefined = run([tool / "llvm-nm", "--undefined-only", guest / "onexit.obj"])
        definition = guest / "table.def"
        definition.write_text("LIBRARY rtp_table\nEXPORTS\n" + "\n".join(EXPORTS) + "\n")
        library = args.toolchain / "x86_64-w64-mingw32/lib/libmsvcrt-os.a"
        dll = guest / "table.dll"
        run([tool / "lld-link", "/lldmingw", "/dll", "/noentry", "/nodefaultlib", "/machine:x64",
             "/timestamp:0", "/opt:ref", "/opt:noicf", "/verbose",
             f"/map:{guest / 'table.map'}", f"/def:{definition}", f"/out:{dll}",
             guest / "onexit.obj", library], filename=f"{name}-link.txt")
        details = run([tool / "llvm-readobj", "--file-headers", "--sections", "--coff-imports",
                       "--coff-exports", "--unwind", dll], filename=f"{name}-pe.txt")
        sections = re.findall(r"Section \{(.*?)\n  \}", details, re.S)
        text_section = next(s for s in sections if "Name: .text " in s)
        records = []
        for item in dependencies:
            path = Path(item)
            if path == source:
                location = SOURCE
                origin = "implementation"
            else:
                location = str(path.relative_to(args.toolchain))
                origin = "toolchain-header"
            records.append({"path": location, "origin": origin, "sha256": sha(path)})
        native_undefined = run(["nm", "--undefined-only", obj]).splitlines()
        results["variants"][name] = {
            "source_sha256": sha(source), "native_provider_object_sha256": sha(obj),
            "native_provider_preprocessor_dependencies": deps, "native_provider_undefined": native_undefined,
            "observations": observations, "guest_source_closure": records,
            "guest_object_sha256": sha(guest / "onexit.obj"),
            "guest_undefined": undefined.splitlines(),
            "import_library_sha256": sha(library),
            "pe": {"sha256": sha(dll), "file_bytes": dll.stat().st_size,
                   "text_virtual_bytes": int(re.search(r"VirtualSize: (0x[0-9A-Fa-f]+)", text_section)[1], 16),
                   "exports": re.findall(r"Export \{.*?\n  Name: ([^\n]+)", details, re.S),
                   "imports": re.findall(r"  Symbol: ([^ ]+)", details),
                   "unwind_entries": details.count("RuntimeFunction {"),
                   "entry_rva": re.search(r"AddressOfEntryPoint: (\S+)", details)[1],
                   "tls_rva": re.search(r"TLSTableRVA: (\S+)", details)[1]}}
    sanitizer_flags = ["-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
    sanitized = native / "sanitized.o"
    run(["gcc", *sanitizer_flags, "-fno-builtin", "-nostdinc", "-I", shim,
         "-Dcalloc=rtp_calloc", "-Drealloc=rtp_realloc", "-Dfree=rtp_free",
         "-c", args.mingw / SOURCE, "-o", sanitized])
    results["sanitized_v12_observations"] = {}
    for harness in ["baseline", "lifecycle"]:
        executable = native / f"sanitized-{harness}"
        run(["gcc", *sanitizer_flags, "-I", native, native / f"{harness}.c",
             sanitized, "-pthread", "-o", executable])
        results["sanitized_v12_observations"][harness] = json.loads(run(
            [executable], env={"ASAN_OPTIONS": "detect_leaks=0"} if args.asan_disable_leak_detection else None))
    results["sanitizer_leak_detection_enabled"] = not args.asan_disable_leak_detection
    inspected_update_paths = [SOURCE, "mingw-w64-headers/crt/corecrt_startup.h",
                              "mingw-w64-headers/crt/process.h", "mingw-w64-crt/crt/crtdll.c",
                              "COPYING", "DISCLAIMER.PD"]
    results["update_file_comparison"] = [
        {"path": path, "baseline_sha256": sha(args.mingw / path),
         "update_sha256": sha(args.update_mingw / path),
         "identical": (args.mingw / path).read_bytes() == (args.update_mingw / path).read_bytes()}
        for path in inspected_update_paths]
    results["update_source_identical"] = results["variants"]["v12"]["source_sha256"] == results["variants"]["v13"]["source_sha256"]
    results["update_guest_dll_identical"] = results["variants"]["v12"]["pe"]["sha256"] == results["variants"]["v13"]["pe"]["sha256"]
    results["native_provider_closure"] = [
        {"path": "shim/process.h", "sha256": sha(shim / "process.h"), "origin": "Forge RTP.1 original declaration shim"},
        {"path": "shim/stdlib.h", "sha256": sha(shim / "stdlib.h"), "origin": "Forge RTP.1a original declaration shim"}]
    results["stages"] = {
        "source_inspection": "passed", "linux_provider_compilation": "passed",
        "linux_host_harness_execution": "passed", "gcc_asan_ubsan_host_execution": "passed", "windows_x64_component_build": "passed",
        "pe_inspection": "passed", "windows_reference_execution": "not run: Windows host unavailable",
        "wine_reference_execution": "not run: pinned Wine host unavailable",
        "forge_translation": "blocked: no built Forge CLI; source-confirmed ENTRY_DLL admission gate",
        "macos_arm64_native_execution": "not run: Darwin host unavailable"}
    (out / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps({"stages": results["stages"], "observations": results["variants"]["v12"]["observations"],
                      "pe": results["variants"]["v12"]["pe"], "update_source_identical": results["update_source_identical"]}, indent=2))


if __name__ == "__main__":
    main()
