"""One SDK-free managed PE and a literal, backend-aware environment oracle."""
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
IMPORTS = ("GetEnvironmentVariableW", "SetLastError", "GetLastError", "GetStdHandle", "WriteFile", "ExitProcess")
ENVIRONMENT = {"EMPTY": "", "FORGE_A2": "A=B"}
ROW = struct.Struct("<III24s")
VALUE = bytes.fromhex("41003d0042000000")
# Case, EAX, defined output, bytes left unspecified inside the Windows buffer.
CASES = (
    ("size", 4, b"", 0),
    ("short", 4, b"", 6),
    ("exact", 3, VALUE, 0),
    ("larger", 3, VALUE, 0),
    ("missing", 0, b"", 16),
    ("empty-size", 1, b"", 0),
    ("empty", 0, b"\0\0", 0),
)


def check_shape(pe):
    layout = Layout(pe.read_bytes())
    if layout.u32(layout.pe + 4) & 0xffff != 0x8664 or layout.process_exit_entry() is None:
        raise ValueError("expected an AMD64 PE with the process-exit wrapper")
    if set(layout.imported_slots()) != {("kernel32.dll", name) for name in IMPORTS}:
        raise ValueError("unexpected environment fixture imports")


def assemble(work, tools):
    sys.path.insert(0, str(TESTS / "fixtures"))
    from generate import EXIT_ENTRY, EXIT_ENTRY_SYMBOL

    definition = work / "kernel32.def"
    definition.write_text("LIBRARY KERNEL32.dll\nEXPORTS\n" + "\n".join(IMPORTS) + "\n")
    wrapper = work / "exit.s"
    wrapper.write_text(EXIT_ENTRY.format(symbol=EXIT_ENTRY_SYMBOL, entry="entry"))
    library = work / "kernel32.lib"
    subprocess.run([tools / "llvm-dlltool", "-m", "i386:x86-64", "-d", definition, "-l", library],
                   check=True, timeout=15)
    objects = []
    for source in (TESTS / "fixtures/executable-environment.s", wrapper):
        obj = work / (source.stem + ".obj")
        subprocess.run([tools / "llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj", source, "-o", obj],
                       check=True, timeout=15)
        objects.append(obj)
    pe = work / "environment.exe"
    subprocess.run([tools / "lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0",
                    "/entry:" + EXIT_ENTRY_SYMBOL, "/subsystem:console", "/out:" + str(pe), *objects, library],
                   check=True, timeout=15)
    check_shape(pe)
    return pe


def compare(raw, *, windows):
    if len(raw) != ROW.size * len(CASES):
        raise ValueError(f"expected seven complete rows, got {len(raw)} bytes")
    observations = []
    for index, (case, expected, units, unspecified) in enumerate(CASES):
        seed, result, error, data = ROW.unpack_from(raw, index * ROW.size)
        if seed != 0x53100000 + index or result != expected:
            raise ValueError(f"{case}: seed={seed:#x} EAX={result:#x}")
        if (case == "missing" and error != 203) or (not windows and case != "missing" and error != seed):
            raise ValueError(f"{case}: last error {error:#x}")
        end = 4 + (unspecified if windows else 0)
        guarded = b"\xa5" * 4 + units + b"\xa5" * (20 - len(units))
        if data[:4] != guarded[:4] or data[end:] != guarded[end:]:
            raise ValueError(f"{case}: output or guard mismatch {data.hex()}")
        observations.append(dict(case=case, seed=seed, eax=result, last_error=error, guarded_bytes=data.hex()))
    return observations


def observe(pe, forge=None, *, raw_dir=None):
    check_shape(pe)
    digest = hashlib.sha256(pe.read_bytes()).hexdigest()
    if forge is None:
        if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64"):
            raise ValueError("the reference requires Windows x64")
        sys.path.insert(0, str(TESTS / "differential/reference"))
        from crt_streams import launch
        child = launch(pe, [], None, env=ENVIRONMENT, capture_output=True, private=True)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "environment"
            subprocess.run([forge, "lift", pe, "--executable", "--output", binary], check=True, timeout=30)
            child = subprocess.run([binary], env=ENVIRONMENT, capture_output=True, timeout=10)

    backend = "windows" if forge is None else "forge"
    # Capture outside the temporary lift directory so a rejected comparison survives.
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", dir=raw_dir, delete=False,
                                     prefix=f"environment-{backend}-", suffix=".json") as raw:
        json.dump(dict(pe_sha256=digest, backend=backend, environment=ENVIRONMENT,
                       exit=child.returncode, stdout=child.stdout.hex(), stderr=child.stderr.hex()),
                  raw, indent=2)
        raw.write("\n")

    try:
        if child.returncode or child.stderr:
            raise ValueError(f"fixture exit {child.returncode}, stderr {child.stderr!r}")
        rows = compare(child.stdout, windows=forge is None)
    except ValueError as error:
        raise ValueError(f"{error}, raw result retained in {raw.name}") from error
    return dict(pe_sha256=digest, backend=backend, raw_path=raw.name, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", type=Path, metavar="LLVM_BIN")
    mode.add_argument("--windows", action="store_true")
    mode.add_argument("--forge", type=Path, metavar="FORGE")
    parser.add_argument("--raw-dir", type=Path, default=Path.cwd(), help="existing capture directory")
    parser.add_argument("pe", type=Path)
    args = parser.parse_args()
    if args.build:
        with tempfile.TemporaryDirectory() as tmp:
            data = assemble(Path(tmp), args.build).read_bytes()
        args.pe.write_bytes(data)
        print(hashlib.sha256(data).hexdigest())
    else:
        print(json.dumps(observe(args.pe.resolve(), args.forge, raw_dir=args.raw_dir), indent=2))
