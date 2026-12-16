"""One bounded offline validation. Reuse the pinned Q4a Darwin sampler."""
import ctypes
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
Q4 = ROOT / "docs/research/tooling-architecture/tool-r7-q4a"
sys.path.insert(0, str(Q4))
import validate as support

sys.path.pop(0)
MIB = 1 << 20
PY = [sys.executable, "-I", "-B", "-S"]


def require(ok, detail):
    if not ok:
        raise RuntimeError(detail)


def environment(root):
    go = support.GO
    for name in ("home", "tmp", "cache", "mod", "path"):
        (root / name).mkdir()
    return dict(PATH=str(go / "bin") + ":/usr/bin:/bin", HOME=str(root / "home"),
                LC_ALL="C", TMPDIR=str(root / "tmp"), GOTMPDIR=str(root / "tmp"),
                GOROOT=str(go), GOCACHE=str(root / "cache"), GOPATH=str(root / "path"),
                GOMODCACHE=str(root / "mod"), GOTOOLCHAIN="local", GOWORK="off",
                GOENV="off", GOPROXY="off", GOSUMDB="off", CGO_ENABLED="0",
                GOFLAGS="", GOEXPERIMENT="", GOMAXPROCS="1", GOMEMLIMIT="240MiB",
                GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
                GIT_ALLOW_PROTOCOL="", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null")


class Run:
    def __init__(self, mode):
        self.start = time.monotonic()
        require(sys.platform == "darwin" and sys.version_info[:3] == (3, 12, 16)
                and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
                and __debug__, "Darwin Python 3.12.16 -I -B -S")
        check = ctypes.CDLL(None).sandbox_check
        require(check(os.getpid(), b"network-outbound", 0) == 1, "network denial required")
        os.umask(0o077)
        self.root = Path(tempfile.mkdtemp(dir="/private/tmp", prefix="q5b-"))
        print(self.root, flush=True)
        self.env = environment(self.root)
        self.data = dict(mode=mode, complete=False, samples=0, peak_rss=0, peak_disk=0,
                         processes=0, commands=[])
        self.sample()

    def sample(self, disk=True):
        seen = set()
        rss = support.usage(os.getpid(), seen)
        d = self.data
        d["samples"] += 1
        d["peak_rss"] = max(d["peak_rss"], rss)
        d["processes"] = max(d["processes"], len(seen))
        if disk:
            d["peak_disk"] = max(d["peak_disk"], support.scratch(self.root))
        require(time.monotonic() - self.start < 1740, "wall margin")
        require(d["peak_rss"] < 768*MIB, "RSS margin")
        require(d["peak_disk"] < 448*MIB, "scratch margin")

    def run(self, label, cmd, *, cwd=ROOT, expected=0, extra=None):
        self.sample()
        row = dict(label=label)
        self.data["commands"].append(row)
        log = self.root / (label + ".log")
        before = time.monotonic()
        with log.open("xb") as output, subprocess.Popen(cmd, env=self.env | (extra or {}),
                cwd=cwd, stdout=output, stderr=subprocess.STDOUT, start_new_session=True) as child:
            try:
                tick = 0
                while child.poll() is None:
                    self.sample(tick % 10 == 0)
                    tick += 1
                    time.sleep(.025)
            except BaseException:
                if child.returncode is None:
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                raise
            row.update(exit=child.returncode, seconds=round(time.monotonic()-before, 4))
        self.sample()
        print(label, row["exit"], row["seconds"], flush=True)
        if row["exit"] != expected:
            with log.open("rb") as src:
                src.seek(max(0, log.stat().st_size-1800))
                print(src.read().decode(errors="replace"), file=sys.stderr)
            raise RuntimeError(label)
        return log

    def __enter__(self):
        return self

    def __exit__(self, kind, value, trace):
        d = self.data
        try:
            self.sample()
            d["child_high_water"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
            require(d["child_high_water"] < 768*MIB, "child RSS margin")
            d["complete"] = kind is None
        finally:
            d["seconds"] = round(time.monotonic() - self.start, 4)
            (self.root/"resources.json").write_text(json.dumps(d, sort_keys=True) + "\n")
            print(json.dumps(d, sort_keys=True), flush=True)
