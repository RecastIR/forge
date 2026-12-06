#!/usr/bin/env python3
"""RTP.1a configured strcmp source probe; never loads or executes a guest PE.

Inputs are acquired explicitly outside this script. Every incorporated source
file is hash checked against provenance-leaf.json. Original minimal headers are
written beneath a new output directory; no upstream implementation is edited.
Only host-owned buffers enter the native ELF functions. A guard-page child tests
valid NUL-terminated strings; this is not Forge guest-memory qualification.
"""

import argparse
import ctypes
import hashlib
import json
import mmap
from pathlib import Path
import platform
import re
import subprocess
import sys


STRING_HEADER = """/* Original RTP.1a experimental declaration; no SDK content. */
#ifndef RTP_STRING_H
#define RTP_STRING_H
int strcmp(const char *, const char *);
#endif
"""
TCHAR_HEADER = """/* Original RTP.1a narrow-character configuration. */
#ifndef RTP_TCHAR_H
#define RTP_TCHAR_H
typedef char _TCHAR;
#define _tcscmp strcmp
#endif
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_comparator(path):
    library = ctypes.CDLL(str(path))
    function = library.rtp_compare
    function.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    function.restype = ctypes.c_int
    return library, function


def sign(value):
    return (value > 0) - (value < 0)


def expected_difference(left, right):
    for a, b in zip(left, right):
        if a != b or a == 0:
            return a - b
    raise ValueError("probe inputs must contain a terminating NUL")


def host_observations(path):
    library, compare = load_comparator(path)
    counts = {"cases": 0, "sign_mismatches": 0, "exact_mismatches": 0}
    examples = []

    def check(left, right):
        # ctypes owns both buffers through the synchronous native call.
        a = ctypes.create_string_buffer(left)
        b = ctypes.create_string_buffer(right)
        actual = compare(a, b)
        expected = expected_difference(left, right)
        counts["cases"] += 1
        counts["sign_mismatches"] += sign(actual) != sign(expected)
        counts["exact_mismatches"] += actual != expected
        if actual != expected and len(examples) < 3:
            examples.append({"left_hex": left.hex(), "right_hex": right.hex(),
                             "actual": actual, "unsigned_difference": expected})

    for a in range(256):
        for b in range(256):
            check(bytes([a, 0]), bytes([b, 0]))

    counts["single_byte_cases"] = counts["cases"]
    counts["single_byte_sign_mismatches"] = counts["sign_mismatches"]
    counts["single_byte_exact_mismatches"] = counts["exact_mismatches"]
    for length in [0, 1, 2, 7, 15, 31, 63, 127, 255]:
        prefix = bytes((index % 255) + 1 for index in range(length))
        check(prefix + b"\0", prefix + b"\0")
        for a, b in [(1, 127), (127, 128), (128, 255), (255, 1)]:
            check(prefix + bytes([a, 0]), prefix + bytes([b, 0]))
        check(prefix + b"\0ignored", prefix + b"\0different")

    counts["mismatch_examples"] = examples
    counts["a_z_result"] = compare(ctypes.create_string_buffer(b"a"),
                                   ctypes.create_string_buffer(b"z"))
    return counts


def guard_observations(path):
    library, compare = load_comparator(path)
    page = mmap.PAGESIZE
    memory = mmap.mmap(-1, page * 4, prot=mmap.PROT_READ | mmap.PROT_WRITE)
    first = ctypes.c_char.from_buffer(memory)
    address = ctypes.addressof(first)
    libc = ctypes.CDLL(None, use_errno=True)
    libc.mprotect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
    libc.mprotect.restype = ctypes.c_int
    for offset in (page, 3 * page):
        if libc.mprotect(address + offset, page, 0):
            raise OSError(ctypes.get_errno(), "mprotect failed")

    cases = 0
    for length in [0, 1, 2, 7, 15, 31, 63, 127, 255]:
        left = address + page - length - 1
        right = address + 3 * page - length - 1
        value = b"A" * length + b"\0"
        ctypes.memmove(left, value, len(value))
        ctypes.memmove(right, value, len(value))
        assert compare(left, right) == 0
        cases += 1
        if length:
            ctypes.memmove(right, b"B", 1)
            assert compare(left, right) < 0
            cases += 1

    del first
    memory.close()
    return {"valid_strings_at_guard_page": cases, "passed": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reactos", type=Path)
    parser.add_argument("--musl", type=Path)
    parser.add_argument("--toolchain", type=Path)
    parser.add_argument("--native-cc", default="gcc")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--guard-check", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not __debug__:
        parser.error("run without Python optimization; probe assertions are required")
    if args.guard_check:
        print(json.dumps(guard_observations(args.guard_check.resolve())))
        return
    if not all([args.reactos, args.musl, args.toolchain, args.output]):
        parser.error("--reactos, --musl, --toolchain and --output are required")
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        parser.error("this host harness requires Linux x86_64")

    manifest = json.loads(Path(__file__).with_name("provenance-leaf.json").read_text())
    roots = {"reactos": args.reactos.resolve(), "musl": args.musl.resolve()}
    for item in manifest["incorporated_upstream_files"]:
        path = roots[item["source"]] / item["path"]
        if digest(path) != item["sha256"]:
            raise ValueError(f"source digest mismatch: {path}")

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    headers = output / "headers"
    headers.mkdir()
    (headers / "string.h").write_text(STRING_HEADER)
    (headers / "tchar.h").write_text(TCHAR_HEADER)
    commands = []

    def run(argv, filename=None):
        argv = list(map(str, argv))
        result = subprocess.run(argv, text=True, capture_output=True, check=False)
        commands.append({"argv": argv, "returncode": result.returncode,
                         "stdout": result.stdout, "stderr": result.stderr})
        (output / "commands.json").write_text(json.dumps(commands, indent=2) + "\n")
        if filename:
            (output / filename).write_text(result.stdout)
        if result.returncode:
            raise RuntimeError(f"command failed: {argv!r}; see commands.json")
        return result.stdout

    tool = args.toolchain.resolve() / "bin"
    native_linker = run([args.native_cc, "-print-prog-name=ld"]).strip()
    results = {
        "schema_version": 1,
        "probe": "RTP.1a-A",
        "host": {"platform": platform.platform(), "libc": platform.libc_ver(),
                 "python": platform.python_version()},
        "tools": {"native_cc": run([args.native_cc, "--version"]).splitlines()[0],
                  "native_linker": run([native_linker, "--version"]).splitlines()[0],
                  "clang": run([tool / "clang", "--version"]).splitlines()[0],
                  "linker": run([tool / "lld-link", "--version"]).strip(),
                  "readobj": run([tool / "llvm-readobj", "--version"]).strip()},
        "generated_headers": {p.name: digest(p) for p in headers.iterdir()},
        "sources": [{"source": item["source"], "path": item["path"],
                     "sha256": item["sha256"]}
                    for item in manifest["incorporated_upstream_files"]],
        "variants": {},
        "stages": {"source_inspection": "passed", "host_compilation": "passed",
                   "host_execution": "passed", "windows_pe_compilation": "passed",
                   "pe_inspection": "passed", "darwin_object_compilation": "passed",
                   "windows_reference_execution": "not_run",
                   "wine_reference_execution": "not_run",
                   "forge_translation": "blocked",
                   "darwin_link_and_execution": "not_run"},
    }
    source_configurations = [
        ("reactos_signed", roots["reactos"] / "sdk/lib/crt/string/strcmp.c", "-fsigned-char"),
        ("reactos_unsigned", roots["reactos"] / "sdk/lib/crt/string/strcmp.c", "-funsigned-char"),
        ("musl", roots["musl"] / "src/string/strcmp.c", "-fsigned-char"),
    ]
    flags = ["-O2", "-fno-builtin", "-fno-stack-protector", "-nostdinc", "-I", headers]
    for name, source, char_flag in source_configurations:
        native = output / f"{name}.so"
        run([args.native_cc, *flags, char_flag, "-Dstrcmp=rtp_compare", "-fPIC",
             "-shared", "-nostdlib", "-Wl,--build-id=none", source, "-o", native])
        native_details = run([tool / "llvm-readobj", "--needed-libs", native],
                             f"{name}-elf.txt")
        native_dependencies = re.findall(r"^  (.+\.so.*)$", native_details, re.M)
        assert not native_dependencies
        undefined = run([tool / "llvm-nm", "--undefined-only", native],
                        f"{name}-undefined.txt")
        assert not undefined.strip()
        dependencies = run([args.native_cc, *flags, char_flag, "-Dstrcmp=rtp_compare",
                            "-M", source], f"{name}-includes.txt")
        host = host_observations(native)
        guard = json.loads(run([sys.executable, Path(__file__).resolve(),
                                "--guard-check", native]))

        obj = output / f"{name}.obj"
        run([tool / "clang", "--target=x86_64-w64-windows-gnu", *flags, char_flag,
             "-funwind-tables", "-ffunction-sections", "-fdata-sections",
             "-c", source, "-o", obj])
        windows_dependencies = run([tool / "clang", "--target=x86_64-w64-windows-gnu",
                                    *flags, char_flag, "-M", source],
                                   f"{name}-windows-includes.txt")
        dll = output / f"{name}.dll"
        run([tool / "lld-link", "/lldmingw", "/dll", "/noentry", "/nodefaultlib",
             "/timestamp:0", "/opt:ref", "/machine:x64", "/export:strcmp",
             f"/out:{dll}", obj])
        details = run([tool / "llvm-readobj", "--file-headers", "--sections",
                       "--coff-imports", "--coff-exports", "--coff-tls-directory",
                       "--unwind", dll], f"{name}-pe.txt")
        exports = re.findall(r"^  Name: (.+)$", details, re.M)
        assert exports == ["strcmp"]
        assert "AddressOfEntryPoint: 0x0" in details
        assert not re.findall(r"^Import ", details, re.M)

        darwin = output / f"{name}-darwin.o"
        run([tool / "clang", "--target=arm64-apple-macosx11.0.0", *flags,
             char_flag, "-c", source, "-o", darwin])
        darwin_dependencies = run([tool / "clang", "--target=arm64-apple-macosx11.0.0",
                                   *flags, char_flag, "-M", source],
                                  f"{name}-darwin-includes.txt")
        run([tool / "llvm-readobj", "--file-headers", darwin], f"{name}-darwin.txt")
        results["variants"][name] = {
            "character_flag": char_flag,
            "host_observations": host,
            "host_guard_observations": guard,
            "host_needed_libraries": native_dependencies,
            "host_undefined_symbols": [],
            "preprocessor_dependencies": {"linux": dependencies,
                                          "windows": windows_dependencies,
                                          "darwin": darwin_dependencies},
            "pe": {"sha256": digest(dll), "bytes": dll.stat().st_size,
                   "exports": exports, "import_count": 0, "entry_rva": 0,
                   "unwind_entries": len(re.findall(r"^  RuntimeFunction ", details, re.M)),
                   "text_virtual_bytes": int(re.search(r"Name: .text.*?VirtualSize: (0x[\da-fA-F]+)",
                                                         details, re.S).group(1), 16)},
            "native_elf_sha256": digest(native),
            "darwin_object_sha256": digest(darwin),
        }

    # A real contradictory artifact for the external-provider walkthrough.
    arm_object = output / "musl-arm64.obj"
    run([tool / "clang", "--target=aarch64-w64-windows-gnu", *flags,
         "-fsigned-char", "-c", roots["musl"] / "src/string/strcmp.c", "-o", arm_object])
    arm_dll = output / "musl-arm64.dll"
    run([tool / "lld-link", "/dll", "/noentry", "/nodefaultlib", "/timestamp:0",
         "/machine:arm64", "/export:strcmp", f"/out:{arm_dll}", arm_object])
    details = run([tool / "llvm-readobj", "--file-headers", "--coff-imports",
                   "--coff-exports", arm_dll], "musl-arm64-pe.txt")
    assert "IMAGE_FILE_MACHINE_ARM64" in details
    results["contradictory_artifact"] = {
        "filename": arm_dll.name, "machine": "IMAGE_FILE_MACHINE_ARM64",
        "sha256": digest(arm_dll), "bytes": arm_dll.stat().st_size,
        "expected_resolution": "reject: requested guest contract is Windows x64",
        "resolver_execution": "not_run: no provider resolver exists",
    }
    # Semantic differences are observations, not probe infrastructure failures.
    for name in ("musl", "reactos_unsigned"):
        assert results["variants"][name]["host_observations"]["sign_mismatches"] == 0
        assert results["variants"][name]["host_observations"]["exact_mismatches"] == 0
    (output / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
