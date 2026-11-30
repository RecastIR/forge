"""Capture the legacy setter and its independently resolved math producer in one fresh child.

The capture is compared with the checked-in record for its backend. Phase rows, exit status,
stderr and the loaded DLL path are compared exactly on both backends. The pinned Wine image
also fixes its DLL bytes, version and export RVAs. A hosted Windows runner can update its
system DLL, so those identity fields are recorded as provenance there and not compared.
"""
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import struct
import subprocess
import sys

from crt_streams import launch

HERE = Path(__file__).resolve().parent
HEADER = 540
ROW = struct.Struct("<10I2Q")
PHASES = 5
ROW_NAMES = ("phase", "last_error", "errno", "setter_a", "setter_b", "producer_a", "producer_b",
             "producer_errno", "type", "padding", "arg_bits", "result_bits")
# The producer may name only these DLLs. Any CRT code therefore comes from the
# msvcrt.dll the probe itself loads from System32.
PRODUCER_IMPORTS = {"kernel32.dll", "version.dll"}
PINNED = {"windows": ("status", "stderr", "dll", "phases"),
          "wine": ("status", "stderr", "dll", "dll_sha256", "version", "export_rvas", "wine", "phases")}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def imported_dlls(pe):
    """Return ordinary import names and require an empty delay-import directory."""
    data = pe.read_bytes()
    header, = struct.unpack_from("<I", data, 0x3c)
    if data[header:header + 4] != b"PE\0\0":
        raise ValueError("math oracle is not a PE image")

    machine, sections = struct.unpack_from("<HH", data, header + 4)
    optional_size, = struct.unpack_from("<H", data, header + 20)
    optional = header + 24
    if machine != 0x8664 or struct.unpack_from("<H", data, optional)[0] != 0x20b:
        raise ValueError("math oracle must be an AMD64 PE32+ image")

    table = optional + optional_size
    rows = [struct.unpack_from("<8sIIII", data, table + 40 * index) for index in range(sections)]

    def offset(rva):
        for _, size, start, raw_size, raw in rows:
            if start <= rva < start + min(size, raw_size):
                return raw + rva - start
        raise ValueError(f"unmapped import RVA {rva:#x}")

    imports, _ = struct.unpack_from("<II", data, optional + 112 + 8)
    _, delayed = struct.unpack_from("<II", data, optional + 112 + 13 * 8)
    if delayed:
        raise ValueError("math oracle must not delay-load a DLL")

    names, cursor = [], offset(imports)
    while any(struct.unpack_from("<5I", data, cursor)):
        name = offset(struct.unpack_from("<I", data, cursor + 12)[0])
        names.append(data[name:data.index(b"\0", name)].decode("ascii"))
        cursor += 20
    return names


def decode(stdout, wine):
    if len(stdout) != HEADER + PHASES * ROW.size:
        raise ValueError(f"incomplete math oracle capture, {len(stdout)} bytes")

    ms, ls, setter, producer, errno = struct.unpack_from("<5I", stdout)
    path = PureWindowsPath(stdout[20:HEADER].decode("utf-16-le").split("\0", 1)[0])
    root = PureWindowsPath(r"C:\windows") if wine else PureWindowsPath(os.environ["SystemRoot"])
    if path != root / "system32" / "msvcrt.dll":
        raise ValueError(f"unexpected loaded legacy DLL: {path}")

    dll = (Path(os.environ["WINEPREFIX"]) / "drive_c/windows/system32/msvcrt.dll" if wine else Path(path))
    phases = [dict(zip(ROW_NAMES, row)) for row in ROW.iter_unpack(stdout[HEADER:])]
    return dict(dll=str(path), dll_sha256=digest(dll),
                version=[ms >> 16, ms & 65535, ls >> 16, ls & 65535],
                export_rvas=dict(__setusermatherr=setter, sqrt=producer, _errno=errno), phases=phases)


def observe(pe, directory, wine):
    if digest(pe) != os.environ["MATHERR_PE_SHA256"]:
        raise ValueError("unexpected math oracle PE digest")

    names = imported_dlls(pe)
    if {name.lower() for name in names} != PRODUCER_IMPORTS or len(names) != len(PRODUCER_IMPORTS):
        raise ValueError(f"math oracle imports {names}, expected only KERNEL32 and VERSION")

    directory.mkdir(parents=True, exist_ok=True)
    child = launch(pe.resolve(), [], wine, capture_output=True)
    raw = dict(status=child.returncode, stdout=child.stdout.hex(), stderr=child.stderr.hex(),
               probe=digest(pe), imports=names, run=os.getenv("GITHUB_RUN_ID"),
               commit=os.getenv("GITHUB_SHA"), host=platform.platform(),
               image=os.getenv("FORGE_REFERENCE_IMAGE") or os.getenv("ImageVersion"))
    (directory / "raw.json").write_text(json.dumps(raw, indent=2) + "\n")
    if child.returncode != 42:
        raise ValueError(f"incomplete math oracle capture, exit={child.returncode}")

    raw.update(decode(child.stdout, wine))
    if wine:
        raw["wine"] = subprocess.check_output([wine, "--version"], text=True).strip()
    (directory / "raw.json").write_text(json.dumps(raw, indent=2) + "\n")
    print(json.dumps({key: value for key, value in raw.items() if key != "stdout"}, indent=2))

    backend = "wine" if wine else "windows"
    expected = json.loads((HERE / f"matherr-{backend}.json").read_text())
    observed = dict(raw, stderr=child.stderr.decode("latin-1"))
    mismatches = [key for key in PINNED[backend] if observed.get(key) != expected[key]]
    if mismatches:
        raise ValueError(f"{backend} math oracle differs from its reference in {mismatches}")


if __name__ == "__main__":
    observe(Path(sys.argv[1]), Path(sys.argv[2]), os.environ.get("FORGE_WINE"))
