"""Build and inspect the SDK-free x64 PE, record managed results, compare raw observations."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import struct
import subprocess
import sys
import tempfile
from typing import NamedTuple, Optional

from pe_layout import Layout

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "tests/fixtures/crt-integers.c"
CONVERSIONS = ("atoi", "strtol", "strtoul")
IMPORTS = {"msvcrt.dll": (*CONVERSIONS, "_errno"),
           "KERNEL32.dll": ("GetStdHandle", "WriteFile", "SetLastError", "GetLastError", "ExitProcess")}
ROW = struct.Struct("<IIiIiIQ64sQQQ")
FIELDS = ("index", "result", "initial errno", "initial LastError", "errno", "LastError",
          "front guard", "input", "left guard", "end offset", "right guard")
UNTOUCHED = 0xffffffffffffffff


class Case(NamedTuple):
    function: str
    text: bytes
    base: int
    store: bool
    value: int
    end: int = UNTOUCHED
    error: Optional[int] = None


# Literal Forge expectations, not observations of the system DLL. Only the first four
# fields go into the generated initializer. No reference parser or host CRT is used.
CASES = [
    Case("atoi", b"0", 10, False, 0),
    Case("atoi", b"1", 10, False, 1),
    Case("atoi", b"-1", 10, False, -1),
    Case("atoi", b"", 10, False, 0),
    Case("atoi", b"\t\n\v\f\r ", 10, False, 0),
    Case("atoi", b"\t-", 10, False, 0),
    Case("atoi", b"++1", 10, False, 0),
    Case("atoi", b"\xff9", 10, False, 0),
    Case("atoi", b"\t +00042px", 10, False, 42),
    Case("atoi", b"010", 10, False, 10),
    Case("atoi", b"-0x2a", 10, False, 0),
    Case("atoi", b"2147483647", 10, False, 2147483647),
    Case("atoi", b"-2147483648", 10, False, -2147483648),
    Case("atoi", b"2147483648!", 10, False, 2147483647, error=34),
    Case("atoi", b"-2147483649", 10, False, -2147483648, error=34),
    Case("atoi", b"9" * 60 + b"x", 10, False, 2147483647, error=34),
    Case("strtol", b"  -0x2a!", 0, True, -42, 7),
    Case("strtol", b" +42", 10, False, 42),
    Case("strtol", b"+2147483647/", 10, True, 2147483647, 11),
    Case("strtol", b"-2147483648!", 10, True, -2147483648, 11),
    Case("strtol", b"2147483648!", 10, True, 2147483647, 10, 34),
    Case("strtol", b"-2147483649!", 10, True, -2147483648, 11, 34),
    Case("strtol", b"-0X80000000?", 16, True, -2147483648, 11),
    Case("strtol", b"80000000-", 16, True, 2147483647, 8, 34),
    Case("strtol", b"-" + b"9" * 60 + b"!", 10, True, -2147483648, 61, 34),
    Case("strtoul", b"4294967295x", 10, True, 0xffffffff, 10),
    Case("strtoul", b"4294967296x", 10, True, 0xffffffff, 10, 34),
    Case("strtoul", b"0Xffffffff!", 0, True, 0xffffffff, 10),
    Case("strtoul", b"-1!", 10, True, 0xffffffff, 2),
    Case("strtoul", b"-4294967295x", 10, True, 1, 11),
    Case("strtoul", b"-4294967296x", 10, True, 0xffffffff, 11, 34),
    Case("strtoul", b"-0x80000000", 0, True, 0x80000000, 11),
    Case("strtoul", b"100000000", 16, False, 0xffffffff, error=34),
    Case("strtoul", b"1" * 60 + b"2", 2, True, 0xffffffff, 60, 34),
]
for name in ("strtol", "strtoul"):
    CASES.extend([
        Case(name, b"", 0, True, 0, 0),
        Case(name, b" \t\n", 0, True, 0, 0),
        Case(name, b"\t-", 10, True, 0, 0),
        Case(name, b"+ 1", 10, True, 0, 0),
        Case(name, b"2", 2, True, 0, 0),
        Case(name, b"\xff9", 0, True, 0, 0),
        Case(name, b"\t\n\v\f\r +13!", 10, True, 13, 9),
        Case(name, b"0778", 0, True, 63, 3),
        Case(name, b"09", 0, True, 0, 1),
        Case(name, b"0b10", 0, True, 0, 1),
        Case(name, b"0x", 0, True, 0, 1),
        Case(name, b" -0Xg", 16, True, 0, 3),
        Case(name, b"0x10", 10, True, 0, 1),
        Case(name, b"0x", 36, True, 33, 2),
        Case(name, b"Zz!", 36, True, 1295, 2),
        Case(name, b"12\x0034", 0, True, 12, 2),
        Case(name, b"0" * 60 + b"17!", 10, True, 17, 62),
    ])
    CASES.extend(Case(name, b"10!", base, True, base, 2) for base in range(2, 37))

# Keep invalid-parameter cases last so any non-returning Windows behavior is visible.
for name in ("strtol", "strtoul"):
    CASES.extend(Case(name, b"42", base, True, 0, 0, 22) for base in (-1, 1, 37))


def inputs(directory):
    names = {"atoi": "Decimal", "strtol": "SignedLong", "strtoul": "UnsignedLong"}
    rows = []
    for case in CASES:
        if len(case.text) >= 64:
            raise ValueError("unterminated fixture input")
        literal = "".join(f"\\x{byte:02x}" for byte in case.text)
        rows.append(f'    {{{names[case.function]}, {case.base}, {int(case.store)}, "{literal}"}},\n')
    (directory / "integer-inputs.inc").write_bytes("".join(rows).encode("ascii"))


def expected(index, test):
    seed = 71 + index
    last = 0x43210000 + index
    return (index, test.value & 0xffffffff, seed, last, seed if test.error is None else test.error,
            last, 0x123456789abcdef0, test.text.ljust(64, b"\0"), 0x5a5a5a5a5a5a5a5a,
            test.end, 0xa5a5a5a5a5a5a5a5)


def compare(raw, reference=None):
    size = len(CASES) * ROW.size
    if len(raw) != size or (reference is not None and len(reference) != size):
        raise ValueError(f"expected {len(CASES)} complete records ({size} bytes)")
    for index, test in enumerate(CASES):
        offset = index * ROW.size
        observed = ROW.unpack_from(raw, offset)
        wanted = expected(index, test) if reference is None else ROW.unpack_from(reference, offset)
        if not len(observed) == len(wanted) == len(FIELDS):
            raise ValueError("observation schema mismatch")
        for field, actual, target in zip(FIELDS, observed, wanted):
            if actual != target:
                raise ValueError(f"{index} {test.function}({test.text!r}, base {test.base}) "
                                 f"{field} observed {actual!r}, expected {target!r}")


def controls(raw):
    compare(raw)
    index = next(i for i, case in enumerate(CASES) if case.text == b"  -0x2a!")
    for field, offset in (("result", 7), ("end offset", ROW.size - 16), ("errno", 16),
                          ("LastError", 20), ("input", 32), ("right guard", ROW.size - 1)):
        changed = bytearray(raw)
        changed[index * ROW.size + offset] ^= 0x80
        try:
            compare(changed, raw)
        except ValueError as error:
            if field not in str(error):
                raise
        else:
            raise ValueError(f"accepted wrong {field}")
    for damaged in (raw[:-1], raw + b"x"):
        try:
            compare(damaged)
        except ValueError:
            continue
        raise ValueError("accepted incomplete or extra data")


def managed(directory, runtime, linker):
    inputs(directory)
    binary = directory / "managed"
    subprocess.run([*linker, "-x", "c", "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", directory,
                    "-I", ROOT / "runtime/include", SOURCE, "-x", "none", runtime, "-o", binary],
                   check=True, timeout=30)
    child = subprocess.run([binary], capture_output=True, timeout=30)
    (directory / "managed.bin").write_bytes(child.stdout)
    if child.returncode or child.stderr:
        raise ValueError(f"managed observer exit {child.returncode}, stderr {child.stderr!r}")
    controls(child.stdout)
    return child.stdout


def link_pe(obj, tools, imports):
    directory = obj.parent
    libraries = []
    for dll, symbols in imports.items():
        definition = directory / (dll + ".def")
        definition.write_text(f"LIBRARY {dll}\nEXPORTS\n" + "\n".join(symbols) + "\n")
        library = directory / (dll + ".lib")
        subprocess.run([tools / "llvm-dlltool", "-m", "i386:x86-64", "-d", definition, "-l", library],
                       check=True, timeout=30)
        libraries.append(library)
    pe = obj.with_suffix(".exe")
    subprocess.run([tools / "lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0", "/entry:entry",
                    "/subsystem:console", "/out:" + str(pe), obj, *libraries], check=True, timeout=30)
    return pe


def build_pe(directory, tools):
    inputs(directory)
    return compile_probe(directory / "integers.obj", tools, SOURCE, IMPORTS)


def compile_probe(obj, tools, source, imports):
    """Build a freestanding observer with direct DLL imports, without host builtins."""
    subprocess.run([tools / "clang", "--target=x86_64-pc-windows-msvc", "-std=c11", "-O0", "-ffreestanding",
                    "-fno-builtin", "-fno-stack-protector", "-funwind-tables", "-Wall", "-Wextra", "-Werror",
                    "-I", obj.parent, "-c", source, "-o", obj], check=True, timeout=30)
    return link_pe(obj, tools, imports)


def build_caller(directory, tools):
    """Separate, minimal managed-entry fixture for the lifted ABI test."""
    obj = directory / "caller.obj"
    source = SOURCE.with_name("executable-crt-integers.s")
    subprocess.run([tools / "llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj", source, "-o", obj],
                   check=True, timeout=30)
    imports = {"msvcrt.dll": CONVERSIONS}
    pe = link_pe(obj, tools, imports)
    inspect(pe, tools, imports)
    return pe


def inspect_imports(pe, tools, imports):
    data = pe.read_bytes()
    layout = Layout(data)
    headers = subprocess.check_output([tools / "llvm-readobj", "--file-headers", "--coff-imports", pe],
                                      text=True, timeout=30)
    disassembly = subprocess.check_output([tools / "llvm-objdump", "-d", pe], text=True, timeout=30)
    (pe.parent / "imports.txt").write_text(headers)
    (pe.parent / "calls.txt").write_text(disassembly)
    required = {(dll.lower(), name) for dll, names in imports.items() for name in names}
    slots = layout.imported_slots()
    if ("IMAGE_FILE_MACHINE_AMD64" not in headers or set(slots) != required
            or headers.count("Symbol:") != len(required)
            or any(f"Name: {dll}\n" not in headers for dll in imports)):
        raise ValueError(f"unexpected PE imports {slots}")
    base, = struct.unpack_from("<Q", data, layout.opt + 24)
    return layout, slots, base, disassembly


def inspect(pe, tools, imports=IMPORTS):
    layout, slots, base, disassembly = inspect_imports(pe, tools, imports)
    calls = {}
    for site in re.findall(r"^\s*([0-9a-f]+):\s+ff 15(?: [0-9a-f]{2}){4}\s+callq?\s", disassembly, re.M):
        rva = int(site, 16) - base
        displacement, = struct.unpack_from("<i", layout.data, layout.file_offset(rva) + 2)
        calls.setdefault(rva + 6 + displacement, []).append(rva)
    for name in CONVERSIONS:
        slot = slots["msvcrt.dll", name]
        sites = calls.get(slot, [])
        if len(sites) != 1:
            raise ValueError(f"expected one direct IAT call for {name}, found {sites}")
        print(f"msvcrt.dll!{name} call {sites[0]:#x} IAT {slot:#x}")


def capture(pe, digest, directory, *, expected_bytes=len(CASES) * ROW.size):
    """Keep a raw Windows run, including partial records on a non-returning call."""
    if sys.platform != "win32" or platform.machine().lower() != "amd64" or struct.calcsize("P") != 8:
        raise ValueError("capture requires native x64 Windows and a 64-bit Python")
    pe = pe.resolve(strict=True)
    if sha256(pe.read_bytes()).hexdigest() != digest.lower():
        raise ValueError("probe SHA-256 mismatch")
    system_dll = Path(os.environ["SystemRoot"]) / "System32/msvcrt.dll"
    info = dict(windows=platform.version(), machine=platform.machine(), pe_sha256=digest.lower(),
                system_msvcrt_sha256=sha256(system_dll.read_bytes()).hexdigest())
    directory.mkdir(parents=True)
    raw, errors = directory / "windows.bin", directory / "stderr.bin"
    with raw.open("xb") as out, errors.open("xb") as err:
        try:
            child = subprocess.run([pe], stdin=subprocess.DEVNULL, stdout=out, stderr=err, timeout=30)
            info["exit"] = child.returncode
        except subprocess.TimeoutExpired:
            info["exit"] = "timeout"
    info["bytes"] = raw.stat().st_size
    info["stdout_sha256"] = sha256(raw.read_bytes()).hexdigest()
    (directory / "capture.json").write_text(json.dumps(info, indent=2) + "\n")
    if info["exit"] != 0 or errors.stat().st_size or info["bytes"] != expected_bytes:
        raise ValueError(f"Windows execution incomplete or failed, see {directory}")
    print(f"Saved {info['bytes']} raw bytes to {raw}")


def compare_capture(build, capture_dir):
    managed_raw = (build / "managed.bin").read_bytes()
    controls(managed_raw)
    info = json.loads((capture_dir / "capture.json").read_text())
    raw = (capture_dir / "windows.bin").read_bytes()
    if (info["exit"] != 0 or (capture_dir / "stderr.bin").stat().st_size
            or info["bytes"] != len(raw) or info["stdout_sha256"] != sha256(raw).hexdigest()
            or info["pe_sha256"] != sha256((build / "integers.exe").read_bytes()).hexdigest()):
        raise ValueError("failed Windows process, changed capture or different probe")
    compare(raw, managed_raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build")
    build.add_argument("directory", type=Path)
    build.add_argument("tools", type=Path)
    build.add_argument("runtime", type=Path)
    windows = commands.add_parser("capture")
    windows.add_argument("pe", type=Path)
    windows.add_argument("sha256")
    windows.add_argument("directory", type=Path)
    check = commands.add_parser("compare")
    check.add_argument("build_directory", type=Path)
    check.add_argument("capture_directory", type=Path)
    args = parser.parse_args()
    if args.command == "build":
        args.directory.mkdir(parents=True)
        clang = subprocess.check_output([args.tools / "clang", "--version"], text=True, timeout=10)
        lld = subprocess.check_output([args.tools / "lld-link", "--version"], text=True, timeout=10)
        if "version 23.1.5 " not in clang or not lld.startswith("LLD 23.1.5 "):
            raise ValueError("select Forge LLVM 23.1.5")
        pe = build_pe(args.directory, args.tools)
        with tempfile.TemporaryDirectory(dir=args.directory) as other:
            if pe.read_bytes() != build_pe(Path(other), args.tools).read_bytes():
                raise ValueError("two independent PE builds differ")
        print("Windows observer")
        inspect(pe, args.tools)
        print("Managed entry fixture (static inspection)")
        caller = args.directory / "caller"
        caller.mkdir()
        build_caller(caller, args.tools)
        raw = managed(args.directory, args.runtime, ["xcrun", "clang++", "-arch", "arm64"])
        print(f"PE {sha256(pe.read_bytes()).hexdigest()} managed {sha256(raw).hexdigest()}")
        print(f"{len(CASES)} Forge expectations and 8 rejection controls passed")
    elif args.command == "capture":
        capture(args.pe, args.sha256, args.directory)
    else:
        compare_capture(args.build_directory, args.capture_directory)
        print(f"{len(CASES)} supplied observations match the managed stream")


if __name__ == "__main__":
    main()
