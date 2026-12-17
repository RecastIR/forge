"""Local paired measurements only. Use a separate reviewed 2b checkout."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

import measure_provisioning as original
from reports import ROOT, cpu2, digest

HERE = Path(__file__).resolve().parent
SCRIPT = "tools/build-ctest-junit.sh"
PROFILE = HERE / "profile_use.py"
ROLES = {"dev": "hosted-third-dev", "rejected": "hosted-second-sanitize", "release": "hosted-third-release"}
NS = time.monotonic_ns


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def invoke(argv, cwd, *, expected=0, profile=False):
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        start = NS()
        env = os.environ | {"PROFILE_START": str(start)} if profile else None
        with subprocess.Popen(argv, cwd=cwd, env=env, stdout=out, stderr=err) as proc:
            _, status, usage = os.wait4(proc.pid, 0)
            elapsed = NS() - start
            proc.returncode = os.waitstatus_to_exitcode(status)
        out.seek(0)
        err.seek(0)
        stdout, stderr = out.read(), err.read()
    check(proc.returncode == expected, (argv, proc.returncode, stderr))
    sample = dict(ns=elapsed, user=usage.ru_utime, system=usage.ru_stime,
                  rss=usage.ru_maxrss * (1 if sys.platform == "darwin" else 1024))
    if profile:
        raw, stderr = stderr.split(b"\n", 1)
        phases = json.loads(raw)
        pre_exec = phases.pop("pre_exec")
        phases["remaining_validation"] = pre_exec - sum(phases.values())
        phases["exec_to_wait"] = elapsed - pre_exec
        sample["exclusive_ns"] = phases
    return sample, (stdout, stderr)


def trace(argv, root, log, env=None, expected=0):
    result = subprocess.run(["strace", "-f", "-qq", "-e", "trace=execve", "-o", log, *argv],
                            cwd=root, env=env, capture_output=True)
    check(result.returncode == expected, result.stderr)
    calls = []
    pending = {}
    for line in log.read_text().splitlines():
        pid, rest = line.split(maxsplit=1)
        if rest.startswith("execve("):
            pending[pid] = rest
        if rest.endswith("= 0"):
            calls.append((pid, Path(pending.pop(pid).split('"')[1]).name))
    check(calls, log)
    return dict(processes=len({pid for pid, _ in calls}), images=dict(Counter(name for _, name in calls)))


def interleave(roots, n):
    for i in range(n):
        for label in (list(roots) if i % 2 == 0 else reversed(roots)):
            root = roots[label]
            original.ROOT = root
            original.WRAPPER = root / SCRIPT
            yield i, label, root


def commands(roots, pairs, reports):
    cases = {}
    for role in (*ROLES, "filter"):
        suite = "release" if role in ("filter", "release") else "native"
        common = ["--suite", suite]
        for label, root in roots.items():
            binary, receipt = pairs[label]
            args = ["--policy", *common]
            args += ["--ctest-regex"] if role == "filter" else ["--root", root, "--", reports[role]]
            pair = ["--receipt", receipt, "--executable", binary]
            cases[label, role] = (root, [root / SCRIPT, "run", *pair, "--", *args])
        # The last paired checkout is the candidate. Use its executable and Python incumbent.
        cases["bare", role] = (root, [binary, *args])
        incumbent = [sys.executable, "-B", root / "tools/native_oracles.py", *common]
        cases["python", role] = (root, incumbent + (["--ctest-regex"] if role == "filter" else [reports[role]]))
    return cases


def session_trials(roots, pairs, cases, data):
    """Time complete cached sessions and overlapping reader/writer starts."""
    for i, label, root in interleave(roots, 5):
        binary, _ = pairs[label]
        env = os.environ | {"BUILD_ROOT": str(binary.parents[2])}
        samples = data["samples"][label].setdefault("sessions", [])
        start = NS()
        receipt = subprocess.check_output([root / SCRIPT], cwd=root, env=env).strip().decode()
        path = subprocess.check_output([sys.executable, "-I", "-B", "-c",
                                        'import json, sys; print(json.load(open(sys.argv[1]))["executable"]["path"])',
                                        receipt]).strip().decode()
        check(path == str(binary), path)
        elapsed = {"established_ns": NS() - start}
        roles = ["dev"] if i % 2 == 0 else ["filter", "release"]
        for number, role in enumerate(roles + ["dev"] * (10 - len(roles)), 1):
            argv = cases[label, role][1].copy()
            argv[3] = receipt
            _, output = invoke(argv, root)
            check([0, *map(digest, output)] == data["outputs"][role], role)
            if number in (len(roles), 10):
                elapsed["+".join(roles) + "_ns" if number != 10 else "ten_ns"] = NS() - start
        start = NS()
        with subprocess.Popen([root / SCRIPT], cwd=root, env=env, stdout=subprocess.PIPE) as writer:
            readers = [subprocess.Popen(argv, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                       for _ in range(2)]
            for reader in readers:
                output = reader.communicate(timeout=60)
                check([reader.returncode, *map(digest, output)] == data["outputs"]["dev"], output)
            result = writer.communicate(timeout=120)[0]
            check(writer.returncode == 0 and Path(result.strip().decode()).is_file(), result)
        elapsed["writer_two_readers_ns"] = NS() - start
        samples.append(elapsed)


def measure(work, roots, record, tracing):
    samples = {k: {} for k in (*roots, "bare", "python")}
    data = dict(host=platform.platform(), cpus=os.cpu_count(), python=platform.python_version(),
                samples=samples, reports={}, outputs={})
    reports = {}
    for prefix in ("hosted-second", "hosted-third"):
        for meta, raw in cpu2(prefix, work):
            for role, name in ROLES.items():
                if meta["id"] == name:
                    reports[role] = work / name / "required-tests.xml"
                    data["reports"][role] = meta
                    check(digest(raw) == meta["member_sha256"], name)
    pairs = {}
    builds = {}
    for phase, count in (("cold", 5), ("warm", 20), ("writers", 5)):
        for i, label, root in interleave(roots, count if not tracing else 1):
            rows = samples[label].setdefault(phase, [])
            if phase == "cold":
                builds[label] = work / f"{label}-{i}"
            build = builds[label]
            if tracing:
                if phase != "writers":
                    rows.append(trace([root / SCRIPT], root, work / "trace", os.environ | {"BUILD_ROOT": str(build)}))
                    pairs[label] = build / "tools/bin/ctest-junit", next((build / "tools/ctest-junit-provisioning/receipts").glob("*.json"))
            elif phase == "writers":
                rows.append(original.concurrent(build))
            else:
                row, binary, receipt = original.install_trial(build)
                pairs[label] = binary, receipt
                lookup = [sys.executable, "-I", "-B", "-c",
                          'import json, sys; print(json.load(open(sys.argv[1]))["executable"]["path"])', receipt]
                row["pair_lookup"], output = invoke(lookup, root)
                check(output == (os.fsencode(binary) + b"\n", b""), output)
                row["binary_sha256"] = digest(binary.read_bytes())
                row["marker_bytes"] = (receipt.parents[1] / "checkout.json").stat().st_size
                rows.append(row)
        record.write_text(json.dumps(data, indent=2) + "\n")
        print(phase, flush=True)
    cases = commands(roots, pairs, reports)
    check(len({digest(b.read_bytes()) for b, _ in pairs.values()}) == 1, "reader binaries differ")
    for i in range(1 if tracing else 50):
        for (label, role), (root, argv) in (list(cases.items()) if i % 2 == 0 else reversed(cases.items())):
            expected = int(role == "rejected")
            if tracing:
                samples[label][role] = trace(argv, root, work / "trace", expected=expected)
                continue
            sample, output = invoke(argv, root, expected=expected)
            outcome = [expected, *map(digest, output)]
            check(data["outputs"].setdefault(role, outcome) == outcome, (argv, output))
            samples[label].setdefault(role, []).append(sample)
    record.write_text(json.dumps(data, indent=2) + "\n")
    for i, label, root in interleave(roots, 1 if tracing else 20):
        binary, receipt = pairs[label]
        argv = [root / SCRIPT, "verify", "--receipt", receipt, "--executable", binary]
        if tracing:
            samples[label]["verify"] = trace(argv, root, work / "trace")
            continue
        sample, output = invoke(argv, root)
        check(output == (os.fsencode(binary) + b"\n", b""), output)
        samples[label].setdefault("verify", []).append(sample)
        _, run = cases[label, "filter"]
        shell = (root / SCRIPT).read_text().replace("-B -- ", "-B ").replace(
            "exec python3 -I -B ", 'profile=$1; shift; exec python3 -I -B "$profile" ')
        sample, output = invoke(["sh", "-c", shell, run[0], PROFILE, *run[1:]], root, profile=True)
        check([0, *map(digest, output)] == data["outputs"]["filter"], output)
        samples[label].setdefault("profile", []).append(sample)
        saved = binary.with_suffix(".saved")
        binary.rename(saved)
        try:
            binary.write_bytes(saved.read_bytes() + b"x")
            binary.chmod(0o700)
            sample, (out, err) = invoke(run, root, expected=1)
            check(not out and b"[stale_executable]" in err, (out, err))
            samples[label].setdefault("stale", []).append(sample)
        finally:
            saved.replace(binary)
    if not tracing:
        record.write_text(json.dumps(data, indent=2) + "\n")
        session_trials(roots, pairs, cases, data)
    record.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reviewed", type=Path)
    parser.add_argument("record", type=Path)
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="forge-boundary-") as temp:
        measure(Path(temp).resolve(), {"reviewed": args.reviewed.resolve(), "candidate": ROOT}, args.record, args.trace)
