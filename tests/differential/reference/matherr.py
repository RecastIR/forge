"""Capture the legacy setter and its independently resolved math producer in one fresh child."""
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import struct
import subprocess
import sys

from crt_streams import launch


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def observe(pe, directory, wine):
    if digest(pe) != os.environ["MATHERR_PE_SHA256"]:
        raise ValueError("unexpected math oracle PE digest")
    directory.mkdir(parents=True, exist_ok=True)
    child = launch(pe.resolve(), [], wine, capture_output=True)
    raw = dict(status=child.returncode, stdout=child.stdout.hex(), stderr=child.stderr.hex(),
               probe=digest(pe), run=os.getenv("GITHUB_RUN_ID"), commit=os.getenv("GITHUB_SHA"),
               host=platform.platform(), image=os.getenv("FORGE_REFERENCE_IMAGE") or os.getenv("ImageVersion"))
    (directory / "raw.json").write_text(json.dumps(raw, indent=2) + "\n")
    if child.returncode != 42 or len(child.stdout) != 540 + 5 * 56:
        raise ValueError(f"incomplete math oracle capture, exit={child.returncode}")
    ms, ls, setter, producer, errno = struct.unpack_from("<5I", child.stdout)
    path = PureWindowsPath(child.stdout[20:540].decode("utf-16-le").split("\0", 1)[0])
    root = PureWindowsPath(r"C:\windows") if wine else PureWindowsPath(os.environ["SystemRoot"])
    if path != root / "system32" / "msvcrt.dll":
        raise ValueError(f"unexpected loaded legacy DLL: {path}")
    dll = (Path(os.environ["WINEPREFIX"]) / "drive_c/windows/system32/msvcrt.dll" if wine else Path(path))
    raw.update(dll=str(path), dll_sha256=digest(dll), version=[ms >> 16, ms & 65535, ls >> 16, ls & 65535],
               export_rvas=dict(__setusermatherr=setter, sqrt=producer, _errno=errno))
    if wine:
        raw["wine"] = subprocess.check_output([wine, "--version"], text=True).strip()
    names = ("phase", "last_error", "errno", "setter_a", "setter_b", "producer_a", "producer_b",
             "producer_errno", "type", "padding", "arg_bits", "result_bits")
    raw["phases"] = [dict(zip(names, row)) for row in struct.iter_unpack("<10I2Q", child.stdout[540:])]
    (directory / "raw.json").write_text(json.dumps(raw, indent=2) + "\n")
    print(json.dumps({key: value for key, value in raw.items() if key != "stdout"}, indent=2))


if __name__ == "__main__":
    observe(Path(sys.argv[1]), Path(sys.argv[2]), os.environ.get("FORGE_WINE"))
