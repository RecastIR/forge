"""Measure real build-once provisioning and compare verified and incumbent calls."""

import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
from statistics import median
import subprocess
import sys
import tempfile
from threading import Event, Thread
from time import perf_counter

from reports import ROOT, cpu2, digest

WRAPPER = ROOT / "tools/build-ctest-junit.sh"
TIMINGS = re.compile(r"^ctest-junit timing (\w+) ([0-9.]+)$", re.MULTILINE)


def size(paths, *, allocated=False):
    total = 0
    for root in paths:
        for path in (root.rglob("*") if root.is_dir() else (root,)):
            try:
                info = path.stat()
            except FileNotFoundError:
                continue
            total += info.st_blocks * 512 if allocated else (info.st_size if path.is_file() else 0)
    return total


def command(argv, *, env=None):
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        start = perf_counter()
        with subprocess.Popen(argv, cwd=ROOT, env=env, stdout=out, stderr=err) as proc:
            _, status, usage = os.wait4(proc.pid, 0)
            seconds = perf_counter() - start
            proc.returncode = os.waitstatus_to_exitcode(status)
            out.seek(0)
            err.seek(0)
            stdout, stderr = out.read(), err.read().decode()
            if proc.returncode:
                raise RuntimeError(f"{argv} failed ({proc.returncode}): {stderr}")
    rss_scale = 1 if platform.system() == "Darwin" else 1024
    return dict(seconds=seconds, peak_rss_bytes=usage.ru_maxrss * rss_scale,
                user_seconds=usage.ru_utime, system_seconds=usage.ru_stime,
                phases={name: float(value) for name, value in TIMINGS.findall(stderr)}), stdout


def install_trial(root):
    env = os.environ | {"BUILD_ROOT": str(root), "FORGE_CTEST_JUNIT_TIMINGS": "1"}
    state = root / "tools/ctest-junit-provisioning"
    binary = root / "tools/bin/ctest-junit"
    done = Event()
    observations = []

    def observe():
        while not done.wait(0.02):
            observations.append(size([state / "tmp", *binary.parent.glob(".ctest-junit-*"),
                                      *(state / "receipts").glob(".receipt-*")], allocated=True))

    observer = Thread(target=observe)
    observer.start()
    try:
        sample, output = command([WRAPPER], env=env)
    finally:
        done.set()
        observer.join()
    receipt = Path(os.fsdecode(output).strip())
    if not receipt.is_file() or not binary.is_file():
        raise RuntimeError("successful build did not produce an executable and receipt")
    sample["sampled_temporary_allocated_bytes"] = max(observations, default=0)
    sample["cache_file_bytes"] = size([state / "cache"])
    sample["executable_bytes"] = binary.stat().st_size
    sample["receipt_bytes"] = receipt.stat().st_size
    return sample, binary, receipt


def concurrent(root):
    with tempfile.TemporaryFile() as err_a, tempfile.TemporaryFile() as err_b:
        env = os.environ | {"BUILD_ROOT": str(root)}
        start = perf_counter()
        with subprocess.Popen([WRAPPER], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=err_a) as first:
            with subprocess.Popen([WRAPPER], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=err_b) as second:
                outputs = [process.communicate(timeout=120)[0] for process in (first, second)]
        elapsed = perf_counter() - start
        for process, err in ((first, err_a), (second, err_b)):
            if process.returncode:
                err.seek(0)
                raise RuntimeError(err.read().decode())
        receipts = [json.loads(Path(os.fsdecode(output).strip()).read_bytes()) for output in outputs]
        if len({record["session"] for record in receipts}) != 2 or receipts[0]["executable"] != receipts[1]["executable"]:
            raise ValueError("concurrent builds did not publish distinct receipts for the same bytes")
        return elapsed


def compare_calls(binary, receipt, report, count):
    pair = ["--receipt", receipt, "--executable", binary]
    go = ["--policy", "--suite", "native", "--root", ROOT, "--", report]
    go_filter = ["--policy", "--suite", "release", "--ctest-regex"]
    incumbent = [sys.executable, "-B", ROOT / "tools/native_oracles.py"]
    variants = {
        "verify": [WRAPPER, "verify", *pair],
        "bare_gate": [binary, *go],
        "verified_gate": [WRAPPER, "run", *pair, "--", *go],
        "python_gate": [*incumbent, report],
        "bare_filter": [binary, *go_filter],
        "verified_filter": [WRAPPER, "run", *pair, "--", *go_filter],
        "python_filter": [*incumbent, "--suite", "release", "--ctest-regex"],
    }
    samples = {key: [] for key in variants}
    for repeat in range(count):
        outputs = {}
        order = list(variants) if repeat % 2 == 0 else reversed(variants)
        for key in order:
            sample, outputs[key] = command(variants[key])
            samples[key].append(sample)
        for part in ("gate", "filter"):
            if len({outputs[f"{mode}_{part}"] for mode in ("bare", "verified", "python")}) != 1:
                raise ValueError(f"{part} results differ")
    return samples


def measure():
    with tempfile.TemporaryDirectory(prefix="forge-provision-bench-") as temporary:
        work = Path(temporary).resolve()
        cold = []
        for count in range(5):
            root = work / f"cold-{count}"
            sample, binary, receipt = install_trial(root)
            cold.append(sample)
            if count != 4:
                shutil.rmtree(root)
        warm = []
        for _ in range(20):
            sample, binary, receipt = install_trial(root)
            warm.append(sample)
        races = [concurrent(root) for _ in range(5)]
        retained = work / "reports"
        retained.mkdir()
        reports = list(cpu2("hosted-third", retained))
        meta, raw = next((meta, raw) for meta, raw in reports if meta["id"] == "hosted-third-dev")
        report = retained / meta["id"] / "required-tests.xml"
        use = compare_calls(binary, receipt, report, 50)
        return dict(
            host=platform.platform(), cpu_count=os.cpu_count(), python=platform.python_version(),
            report=dict(id=meta["id"], sha256=digest(raw)),
            identity={key: value for key, value in json.loads(receipt.read_bytes()).items()
                      if key in ("schema_version", "flags", "host", "target", "inputs", "toolchain", "executable")},
            cold=cold, warm=warm, concurrent_warm_pair_seconds=races, use=use,
            median_seconds={"cold": median(item["seconds"] for item in cold),
                            "warm": median(item["seconds"] for item in warm),
                            "concurrent_warm_pair": median(races),
                            **{key: median(item["seconds"] for item in samples) for key, samples in use.items()}},
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, required=True)
    args = parser.parse_args()
    args.record.write_text(json.dumps(measure(), indent=2) + "\n")
