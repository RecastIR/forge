"""Run archived controls outside the reviewed trees. Only host mechanics change on Darwin."""
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[4]
D = Path("docs/research/tooling-architecture")


def substitute(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise ValueError((path, old))
    path.write_text(text.replace(old, new))


def prototype(tmp, out):
    work = tmp / "r1"
    shutil.copytree(ROOT / D / "tool-r1", work)
    if platform.system() == "Darwin":
        if platform.machine() != "arm64":
            raise ValueError("this replay adapter targets native arm64")
        for old, new in (
            ('"linux", "amd64"', '"darwin", "arm64"'),
            ('"GOOS=linux"', '"GOOS=darwin"'),
            ('"GOARCH=amd64"', '"GOARCH=arm64"'),
            ('"GOAMD64=v1"', '"GOARM64=v8.0"'),
            ('"x86-64"', '"arm64"'),
            ('str(Path(env["GOPATH"]) / "pkg/mod")', 'os.environ["GOMODCACHE"]'),
        ):
            substitute(work / "build.py", old, new)
        substitute(work / "session/main.go", "st.Dev != r.Device", "uint64(st.Dev) != r.Device")
        substitute(work / "controls.py", "def lifecycle(tmp, original):", """def executable(pid):
    import ctypes
    path = ctypes.create_string_buffer(4096)
    if ctypes.CDLL('/usr/lib/libproc.dylib').proc_pidpath(pid, path, len(path)) <= 0:
        return None
    return Path(os.fsdecode(path.value)).resolve()


def lifecycle(tmp, original):""")
        substitute(work / "controls.py", 'Path(f"/proc/{proc.pid}/exe").resolve()', 'executable(proc.pid)')
    subprocess.run([sys.executable, "-B", "controls.py"], cwd=work, check=True)
    shutil.copy(work / "results/controls.json", out / "r1.json")


def reader(tmp, out):
    sys.path.insert(0, str(Path(os.environ["R2"]) / D / "tool-r2"))
    import lab
    lab.save = lambda name, data: (out / (name + ".json")).write_text(json.dumps(data, indent=1) + "\n")
    import historical
    import inputs_test
    import omissions
    for name, check in (("historical", historical.replay), ("inputs", inputs_test.verify), ("omissions", omissions.run)):
        path = tmp / name
        path.mkdir()
        check(path)
        print(name, "passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        {"prototype": prototype, "reader": reader}[sys.argv[1]](Path(directory).resolve(), Path(sys.argv[2]).resolve())
