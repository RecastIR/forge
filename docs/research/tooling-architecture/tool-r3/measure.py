"""Supplemental Linux measurements. Use a disposable detached W and external output."""
from contextlib import contextmanager
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.environ["R"])
from inputs import C, bench, current

W = Path(os.environ["W"]).resolve()
WRAPPER = W / "tools/sealed-ctest.sh"
HEAD = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=W).decode().strip()
ARCHIVE = Path(os.environ["A"])
size = bench.original.size


def timed(command, cwd=W, env=None):
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        start = time.perf_counter_ns()
        with subprocess.Popen(command, cwd=cwd, env=env, stdout=out, stderr=err) as proc:
            _, code, usage = os.wait4(proc.pid, 0)
            wall = time.perf_counter_ns() - start
            proc.returncode = os.waitstatus_to_exitcode(code)
        err.seek(0)
        out.seek(0)
        log = err.read().decode()
        if proc.returncode:
            raise RuntimeError((command, proc.returncode, log))
        phases = {line.split()[1]: int(line.split()[2]) for line in log.splitlines()
                  if line.startswith("sealed ")}
        return dict(ns=wall, rss=usage.ru_maxrss * 1024, user=usage.ru_utime,
                    system=usage.ru_stime, phases=phases), out.read().decode().strip()


@contextmanager
def bootstrap():
    sample, output = timed([WRAPPER, "bootstrap", HEAD, ARCHIVE])
    root, digest = output.splitlines()
    job = Path(root)
    assert job.parent == Path("/tmp") and job.name.startswith("forge-ctest.")
    try:
        sample.update(installed=size([job / "go"]), cache=size([job / "cache"]),
                      owner=(job / "owner").stat().st_size, job=size([job]))
        yield sample, [job, digest]
    finally:
        subprocess.run(["git", "worktree", "unlock", W], cwd=W, check=True)
        shutil.rmtree(job)


def establish(job):
    sample, output = timed([WRAPPER, "establish", *job],
                           env=os.environ | {"FORGE_SEALED_TIMINGS": "1"})
    session, digest = output.split()
    root = job[0] / session
    sample.update(worker=(root / "worker").stat().st_size, receipt=(root / "receipt").stat().st_size,
                  cache=size([job[0] / "cache"]), sha=current.digest((root / "worker").read_bytes()))
    return sample, [*job, session, digest]


def retire(cap):
    return timed([WRAPPER, "retire", *cap])[0]


def build_samples(dest):
    data = dict(head=HEAD, archive_bytes=ARCHIVE.stat().st_size, rows={})
    def record(name, value):
        data["rows"].setdefault(name, []).append(value)
        dest.write_text(json.dumps(data, indent=1) + "\n")
        print(name, len(data["rows"][name]), flush=True)

    for pair in range(5):
        labels = ["v2", "r1", "r3"]
        for label in labels[pair % 3:] + labels[:pair % 3]:
            with tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                if label == "r3":
                    with bootstrap() as (boot, job):
                        record("bootstrap", boot)
                        for n in range(5):
                            sample, cap = establish(job)
                            record("r3/cold" if n == 0 else "r3/cached", sample)
                            record("retire", retire(cap))
                        start = time.perf_counter_ns()
                        with subprocess.Popen([WRAPPER, "establish", *job], cwd=W, stdout=-1) as first:
                            with subprocess.Popen([WRAPPER, "establish", *job], cwd=W, stdout=-1) as second:
                                caps = [p.communicate(timeout=90)[0].decode().split() for p in (first, second)]
                                assert first.returncode == second.returncode == 0 and caps[0][0] != caps[1][0]
                        record("concurrent_ns", time.perf_counter_ns() - start)
                        for cap in caps:
                            retire([*job, *cap])
                    continue
                for n in range(5):
                    if label == "v2":
                        sample, binary, _ = bench.original.install_trial(base / "root")
                        sample["sha"] = current.digest(binary.read_bytes())
                    else:
                        sample, raw = timed([sys.executable, Path(os.environ["R"]) / "builds.py",
                                             base, base / "cache", "original"], cwd=C)
                        report = json.loads(raw)
                        sample.update(cache=size([base / "cache"]), installation=report["installation"],
                                      sizes=report["sizes"], hashes=report["hashes"])
                    record(label + ("/cold" if n == 0 else "/cached"), sample)
    assert len({s["sha"] for key, rows in data["rows"].items() if key.startswith(("v2/", "r3/"))
                for s in rows}) == 1


if __name__ == "__main__":
    build_samples(Path(sys.argv[1]))
