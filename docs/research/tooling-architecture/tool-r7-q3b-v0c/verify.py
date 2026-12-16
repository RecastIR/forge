"""Run the offline reader serially in fresh roots. Keep partial results on failure."""
import importlib.util
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
# Reuse the existing Darwin family sampler only. Its Go fingerprint and
# validation routines have no role in retained-data replay.
spec = importlib.util.spec_from_file_location("limits", HERE.parent/"tool-r7-q4a/validate.py")
limits = importlib.util.module_from_spec(spec)
spec.loader.exec_module(limits)
PYTHON = "92c58b6032c27880fc0d4c3dd37bf5cd89bb3a34d4e16c489bda96f686f5de8e"


def measure(worker):
    start = time.monotonic()
    root = Path(tempfile.mkdtemp(dir="/private/tmp", prefix="q3bv0c-"))
    print(root, flush=True)
    env = dict(PATH="/usr/bin:/bin", LC_ALL="C", HOME=str(root), TMPDIR=str(root),
               GIT_CONFIG_NOSYSTEM="1", GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
    command = [sys.executable, "-I", "-B", "-S", str(HERE/worker), str(root)]
    report = dict(complete=False, samples=0, max_rss=0, max_processes=0, max_scratch=0,
                  python=sys.version, python_sha256=limits.digest(limits.PY),
                  command=[*command[:4], str((HERE/worker).relative_to(ROOT)), "$OUT"], cwd="$ROOT")

    def sample():
        seen = set()
        rss = limits.usage(os.getpid(), seen)
        report["samples"] += 1
        report["max_rss"] = max(report["max_rss"], rss)
        report["max_processes"] = max(report["max_processes"], len(seen))
        report["max_scratch"] = max(report["max_scratch"], limits.scratch(root))
        limits.demand(report["max_rss"] < 768*limits.LIMIT, "memory safety margin")
        limits.demand(report["max_scratch"] < 448*limits.LIMIT, "scratch safety margin")
        limits.demand(time.monotonic()-start < 1740, "time safety margin")

    def checkout():
        def git(*args):
            return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT, env=env)
        limits.demand(not git("status", "--porcelain"), "dirty checkout")
        return git("rev-parse", "HEAD", "HEAD^{tree}").decode().split()

    try:
        sample()
        limits.demand(sys.version_info[:3] == (3, 12, 16) and report["python_sha256"] == PYTHON, "Python pin")
        limits.demand(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, "isolation")
        report["revision"], report["tree"] = checkout()
        sample()
        with (root/"commands.log").open("xb") as log, subprocess.Popen(
                command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=True) as child:
            try:
                while child.poll() is None:
                    sample()
                    time.sleep(.02)
            except BaseException:
                if child.returncode is None:
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                raise
            finally:
                report["exit"] = child.wait()
        limits.demand(report["exit"] == 0, "reader failed, see "+str(root/"commands.log"))
        limits.demand(checkout() == [report["revision"], report["tree"]], "checkout drift")
        sample()
        report["complete"] = True
        return root
    finally:
        report["seconds"] = round(time.monotonic()-start, 3)
        limits.write(root/"resources.json", report)
        print(limits.compact(report), flush=True)


if __name__ == "__main__":
    limits.demand(len(sys.argv) == 1, "no arguments expected")
    first = measure("amendment.py")
    repeat = measure("amendment.py")
    for name in ("before.json", "verdict.json", "commands.log"):
        raw = (first/name).read_bytes()
        limits.demand(raw == (repeat/name).read_bytes(), "repeat drift "+name)
        published = HERE/"evidence"/name
        if (HERE/"SHA256SUMS").exists():
            limits.demand(raw == published.read_bytes(), "publication drift "+name)
        print(name, limits.digest(first/name))
