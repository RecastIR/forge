"""Build and inspect the x64 strchr observer, or compare an opt-in Windows capture."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile

import crt_integers as probes

SOURCE = probes.ROOT / "tests/fixtures/crt-search.c"
IMPORTS = {"msvcrt.dll": ("strchr", "_errno"), "KERNEL32.dll": probes.IMPORTS["KERNEL32.dll"]}
ROW = struct.Struct("<IiiIiIQQ32sQ")
ABSENT = (1 << 64) - 1
# Only the byte array and signed argument reach either observer.
CASES = (
    (b"abaca", 97, 0), (b"abaca", 99, 3), (b"abaca", 65, ABSENT),
    (b"", 0, 0), (b"", 65, ABSENT), (b"ab\0b", 0, 2), (b"a\0b", 98, ABSENT),
    (b"b\x80\xffa", 128, 1), (b"b\x80\xffa", -128, 1), (b"b\x80\xffa", 255, 2),
    (b"b\x80\xffa", -1, 2), (b"b\x80\xffa", 0x180, 1), (b"abcd", 0x100, 4),
    (b"abca", -159, 0), (b"ab\xff", 2147483647, 2), (b"q", -2147483648, 1),
    (b"ho:r:l:s:v:m:d:t:Skci8MV", 115, 7), (b"size=0", 61, 4), (b"size", 61, ABSENT),
    (b"size=7=8", 61, 4), (b"x" * 31, 0, 31),
)


def check(raw):
    if len(raw) != len(CASES) * ROW.size:
        raise ValueError(f"wrong record stream length: {len(raw)}")
    for i, ((text, ch, offset), row) in enumerate(zip(CASES, ROW.iter_unpack(raw), strict=True)):
        seed, last = 71 + i, 0x43210000 + i
        expected = (i, ch, seed, last, seed, last, offset,
                    0x123456789abcdef0, text.ljust(32, b"\0"), 0x55aa55aa55aa55aa)
        if row != expected:
            raise ValueError(f"case {i}: expected {expected}, observed {row}")


def controls(raw):
    check(raw)
    for index in (0, 4, 8, 12, 16, 20, 24, 31, 32, 40, 72, None, len(raw)):
        damaged = bytearray(raw)
        if index is None:
            damaged.pop()
        elif index == len(raw):
            damaged.append(0)
        else:
            damaged[index] ^= 1
        try:
            check(damaged)
        except ValueError:
            continue
        raise ValueError(f"accepted corrupt stream at {index}")


def windows_probe(folder, tools):
    rows = []
    for text, ch, _ in CASES:
        if len(text) >= 32:
            raise ValueError("no room for terminator")
        content = ", ".join(map(str, text + b"\0"))
        rows.append(f"    {{{ch}, {{{content}}}}},\n")
    (folder / "search-inputs.inc").write_text("".join(rows), encoding="ascii")
    return probes.compile_probe(folder / "search.obj", tools, SOURCE, IMPORTS)


def managed(folder, runtime, sanitized):
    binary = folder / "managed"
    flags = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all",
             "-fno-omit-frame-pointer"] if sanitized else []
    subprocess.run(["xcrun", "clang++", "-arch", "arm64", *flags, "-x", "c", "-std=c11",
                    "-Wall", "-Wextra", "-Werror", "-I", folder, "-I", probes.ROOT / "runtime/include",
                    SOURCE, "-x", "none", runtime, "-o", binary], check=True, timeout=30)
    child = subprocess.run([binary], stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    (folder / "managed.bin").write_bytes(child.stdout)
    (folder / "managed.stderr").write_bytes(child.stderr)
    if child.returncode or child.stderr:
        raise ValueError(f"managed observer exit {child.returncode}, stderr {child.stderr!r}")
    controls(child.stdout)
    return child.stdout


def inspect(pe, tools):
    layout, slots, base, disassembly = probes.inspect_imports(pe, tools, IMPORTS)
    slot = slots["msvcrt.dll", "strchr"]
    # At -O0 the loop loads the exact slot into RAX, then calls RAX immediately.
    # Require both decoded instruction starts and verify the bytes independently.
    starts = {int(address, 16) - base for address in
              re.findall(r"^\s*([0-9a-f]+):\s+[0-9a-f]{2} ", disassembly, re.M)}
    sites = []
    for rva in sorted(starts):
        at = layout.file_offset(rva)
        if layout.data[at:at + 3] != b"\x48\x8b\x05" or rva + 7 not in starts:
            continue
        displacement, = struct.unpack_from("<i", layout.data, at + 3)
        call = layout.file_offset(rva + 7)
        if rva + 7 + displacement == slot and layout.data[call:call + 2] == b"\xff\xd0":
            sites.append(rva + 7)
    if len(sites) != 1:
        raise ValueError(f"expected one adjacent IAT load and call for strchr, found {sites}")
    print(f"msvcrt.dll!strchr call {sites[0]:#x} IAT {slot:#x}")


def build(args):
    folder, tools = args.directory, args.tools
    folder.mkdir(parents=True)
    # llvm-dlltool is the llvm-ar driver with a different argv[0] in this package.
    for tool in ("clang", "lld-link", "llvm-ar", "llvm-readobj", "llvm-objdump"):
        version = subprocess.check_output([tools / tool, "--version"], text=True, timeout=10)
        if not re.search(r"\b(?:version|LLD) 23\.1\.5\b", version):
            raise ValueError(f"select Forge LLVM 23.1.5 for {tool}")
    pe = windows_probe(folder, tools)
    with tempfile.TemporaryDirectory(dir=folder) as other:
        if pe.read_bytes() != windows_probe(Path(other), tools).read_bytes():
            raise ValueError("two independent PE builds differ")
    inspect(pe, tools)
    raw = managed(folder, args.runtime, args.sanitized)
    print(f"PE {sha256(pe.read_bytes()).hexdigest()} managed {sha256(raw).hexdigest()}")
    print(f"{len(CASES)} Forge expectations and 13 rejection controls passed")


def compare(folder, capture):
    info = json.loads((capture / "capture.json").read_text())
    raw = (capture / "windows.bin").read_bytes()
    if (info["exit"] != 0 or (capture / "stderr.bin").stat().st_size or
            info["bytes"] != len(raw) or info["stdout_sha256"] != sha256(raw).hexdigest() or
            info["machine"].lower() != "amd64" or not info["windows"] or
            len(bytes.fromhex(info["system_msvcrt_sha256"])) != 32 or
            info["pe_sha256"] != sha256((folder / "search.exe").read_bytes()).hexdigest()):
        raise ValueError("failed Windows process, changed capture or different probe")
    managed_raw = (folder / "managed.bin").read_bytes()
    controls(managed_raw)
    check(raw)
    if raw != managed_raw or (folder / "managed.stderr").stat().st_size:
        raise ValueError("observer discrepancy")
    print(f"{len(CASES)} supplied observations match the managed stream")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    local = commands.add_parser("build")
    local.add_argument("directory", type=Path)
    local.add_argument("tools", type=Path)
    local.add_argument("runtime", type=Path)
    local.add_argument("--sanitized", action="store_true")
    windows = commands.add_parser("capture")
    windows.add_argument("pe", type=Path)
    windows.add_argument("sha256")
    windows.add_argument("directory", type=Path)
    validate = commands.add_parser("compare")
    validate.add_argument("build", type=Path)
    validate.add_argument("capture", type=Path)
    args = parser.parse_args()
    if args.command == "build":
        build(args)
    elif args.command == "capture":
        probes.capture(args.pe, args.sha256, args.directory, expected_bytes=len(CASES) * ROW.size)
    else:
        compare(args.build, args.capture)


if __name__ == "__main__":
    main()
