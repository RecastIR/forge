"""Opt-in observation of legacy msvcrt.dll!__argv. No native execution during build."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import struct
import subprocess
import sys
import tempfile

from pe_layout import Layout

TESTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TESTS / "differential/reference"))
import lifecycle

# Linked by LLVM 23.1.5. Both captures must use this exact input.
PE_SHA256 = "de583ce8429547ef26d2e6b93e61ea44665e326e22861b66fec80a1968c78ba1"

# Forge development expectations only. Windows evidence is still outstanding.
ROW = b"\x03\0\0\0\x01\x01\x01\x01a b\0a b\0"
EXPECTED = (42, ROW + ROW + b"\x01\0\x01\x01! b\0a b\0" + bytes(8), b"")
ARGS = ("a b", "")
ENVIRONMENT = {"FORGE": "a b"}


def check_image(data):
    layout = Layout(data)
    if layout.u32(layout.pe + 4) & 0xffff != 0x8664 or layout.directory(13) != (0, 0):
        raise ValueError("expected AMD64 with eager imports")
    slots = layout.imported_slots()
    if set(slots) != {("msvcrt.dll", "__argv"), ("msvcrt.dll", "__getmainargs"),
                      ("kernel32.dll", "GetStdHandle"), ("kernel32.dll", "WriteFile"),
                      ("kernel32.dll", "ExitProcess")}:
        raise ValueError(f"unexpected ordinary imports {slots}")
    slot = slots["msvcrt.dll", "__argv"]
    root = layout.u32(layout.opt + 16)
    start = layout.file_offset(root)
    # sub rsp,104 followed by mov rdx,[rip+disp32] through the exact data slot.
    if data[start:start+11] != bytes.fromhex("4883ec68 488b15") + struct.pack("<i", slot - root - 11):
        raise ValueError("entry does not load the __argv IAT slot")
    # Both calls pass the address of a zero DWORD as argument five. The copy
    # mutation is followed by a fresh slot -> cell -> argv[1] -> bytes load.
    code = data[start:start + layout.sections[0][2]]
    startup = bytes.fromhex("c744242c00000000 488d44242c 4889442420 ff15")
    if code.count(startup) != 2:
        raise ValueError("expected two calls with initialized startup arguments")
    for site in (code.index(startup), code.rindex(startup)):
        end = site + len(startup) + 4
        if root + end + struct.unpack_from("<i", code, end - 4)[0] != slots["msvcrt.dll", "__getmainargs"]:
            raise ValueError("call does not target __getmainargs")
    chain = code.index(bytes.fromhex("48 8b 12 48 8b 52 08 8b 02"))
    if (code[chain-14:chain-12] != bytes.fromhex("c605") or
            code[chain-8:chain] != bytes.fromhex("21 488b15") + struct.pack("<i", slot - root - chain)):
        raise ValueError("missing __argv reload after copy mutation")
    if hashlib.sha256(data).hexdigest() != PE_SHA256:
        raise ValueError("fixture differs from the pinned LLVM 23.1.5 image")
    return slot


def build(tools, pe):
    pe.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        for dll, exports in (("msvcrt", "__argv DATA\n__getmainargs"),
                             ("KERNEL32", "GetStdHandle\nWriteFile\nExitProcess")):
            definition = work / f"{dll}.def"
            definition.write_text(f"LIBRARY {dll}.dll\nEXPORTS\n{exports}\n")
            subprocess.run([tools / "llvm-dlltool", "-m", "i386:x86-64", "-d", definition,
                            "-l", work / f"{dll}.lib"], check=True, timeout=30)
        obj = work / "entry.obj"
        subprocess.run([tools / "llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj",
                        TESTS / "fixtures/crt-argv-data.s", "-o", obj], check=True, timeout=30)
        subprocess.run([tools / "lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0",
                        "/entry:entry", "/subsystem:console", "/out:" + str(pe), obj,
                        work / "msvcrt.lib", work / "KERNEL32.lib"], check=True, timeout=30)
    data = pe.read_bytes()
    print(f"{pe} sha256={hashlib.sha256(data).hexdigest()} __argv IAT RVA={check_image(data):#x}")


def capture(pe, out, forge):
    host = (platform.system(), platform.machine().lower())
    supported = {("Darwin", "arm64")} if forge else {("Windows", "amd64"), ("Windows", "x86_64")}
    if host not in supported:
        raise ValueError(f"unexpected execution host {host}")
    data = pe.read_bytes()
    slot = check_image(data)
    out.mkdir(parents=True)
    binary = pe.resolve()
    if forge:
        binary = (out / "managed").resolve()
        lift = subprocess.run([forge, "lift", pe, "--executable", "--output", binary,
                               "--diagnostics-format", "json"], capture_output=True, timeout=30)
        (out / "lift.json").write_bytes(lift.stderr)
        lift.check_returncode()
        imports = json.loads(lift.stderr)["context"]["load_imports"]
        symbols = [s for d in imports if d["dll"].lower() == "msvcrt.dll" for s in d["symbols"]]
        if {"name": "__argv", "iat_slot_rva": hex(slot), "catalogued_data_export": True,
                "catalogued_service": False} not in symbols:
            raise ValueError(f"missing managed data binding {symbols}")

    try:
        result = lifecycle.run([binary, *ARGS], 10, capture_output=True, env=ENVIRONMENT)
    except (lifecycle.LifecycleTimeout, lifecycle.ObserverFailure) as error:
        lifecycle.retain(error.lifecycle, "argv", out)
        raise
    observation = dict(platform=platform.platform(), pe_sha256=hashlib.sha256(data).hexdigest(),
                       target="forge" if forge else "windows", args=ARGS, environment=ENVIRONMENT,
                       exit=result.returncode,
                       stdout=result.stdout.hex(), stderr=result.stderr.hex())
    (out / "raw.json").write_text(json.dumps(observation, indent=2) + "\n")
    print(observation)
    if (result.returncode, result.stdout, result.stderr) != EXPECTED:
        raise SystemExit(f"differs from provisional Forge model, retained {out / 'raw.json'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    producer = commands.add_parser("build")
    producer.add_argument("tools", type=Path)
    producer.add_argument("pe", type=Path)
    observer = commands.add_parser("capture")
    observer.add_argument("pe", type=Path)
    observer.add_argument("out", type=Path)
    observer.add_argument("--forge", type=Path)
    args = parser.parse_args()
    if args.action == "build":
        build(args.tools, args.pe)
    else:
        capture(args.pe, args.out, args.forge)
