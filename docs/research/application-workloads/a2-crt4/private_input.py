"""Read only a pinned qrencode input. Never execute or modify a workload."""

import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PINS = Path("tests/differential/workloads/qrencode/images.json")
MANIFEST = json.loads((ROOT / PINS).read_bytes())
MARKERS = (".forge-ctest-managed", "guest-process.active", ".ctest-unsettled", ".forge-ctest-active")
sys.path.insert(0, str(ROOT / "tests/integration"))
from pe_layout import Layout as Layout  # Re-export the existing PE reader to both private checks.


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def identity(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_mode, st.st_nlink


def checked(image):
    pin = MANIFEST[image]
    path = Path(os.environ["Q"], image + "-1", "bin/qrencode.exe")
    require(path.is_absolute() and ".." not in path.parts, "use an absolute input root")
    for parent in path.parents:
        require(stat.S_ISDIR(parent.lstat().st_mode), "indirect or missing ancestor")
        require(not any(os.path.lexists(parent / name) for name in MARKERS), "reserved input")
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size == pin["bytes"], "file identity")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        require(identity(os.fstat(stream.fileno())) == identity(st), "input changed on open")
        data = stream.read(pin["bytes"] + 1)
        require(identity(os.fstat(stream.fileno())) == identity(st), "input changed during read")
    require(hashlib.sha256(data).hexdigest() == pin["sha256"], "PE digest")
    return path, identity(st), data


def inspect(image, tool, *args):
    require(tool in ("readobj", "objdump"), "unexpected inspection tool")
    path, before, _ = checked(image)
    try:
        child = subprocess.run([Path(os.environ["L"], "llvm-" + tool), *args, path],
                               stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        require(child.returncode == 0 and not child.stderr, "LLVM inspection failed")
        return child.stdout.decode()
    finally:
        require(checked(image)[1] == before, "PE changed during inspection")
