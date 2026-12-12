"""Alternate identical worker calls. Keep R1's additional admission work separate."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

from measure import HEAD, W, WRAPPER, C, bench, bootstrap, current, establish, retire, timed
from build import publish
from inputs import cases, python


def trace(cmd, cwd, log):
    proc = subprocess.run(["strace", "-f", "-qq", "-e", "trace=execve", "-o", log, *cmd],
                          cwd=cwd, capture_output=True, check=True)
    calls, pending = [], {}
    for line in log.read_text().splitlines():
        pid, text = line.split(maxsplit=1)
        if text.startswith("execve("):
            pending[pid] = Path(text.split('"')[1]).name
        if change := re.search(r"superseded by execve in pid ([0-9]+)", text):
            pending[pid] = pending.pop(change[1])
        if re.search(r"= 0$", text) and pid in pending:
            calls.append((pid, pending.pop(pid)))
    assert calls and proc.stdout
    if cmd[1] == "establish":
        retire([*cmd[2:], *proc.stdout.decode().split()])
    return dict(images=Counter(image for _, image in calls), pids=len({pid for pid, _ in calls}))


def trial(tmp, dest):
    rows = {}
    data = dict(head=HEAD, rows=rows, traces={}, reports={})
    def save():
        dest.write_text(json.dumps(data, indent=1) + "\n")

    prepared = {r["preset"]: (r, p) for r, p in cases(tmp) if r["case"] == "original"}
    reports = {role: p for role, (_, p) in prepared.items()}

    def output(role, name):
        # R1 and the Python incumbent additionally report process observations.
        # Use the original authenticated per-role stderr for these operations.
        if name in ("python", "r1-admit"):
            return b"", prepared[role][0]["python_stderr"].encode()
        return b"", b""
    v2root = tmp / "legacy"
    _, binary, receipt = bench.original.install_trial(v2root)
    r1, record = publish(tmp, tmp / "proto-cache", "original")
    data["prototype"] = record["hashes"]
    with bootstrap() as (boot, job):
        data["bootstrap"] = boot
        sample, cap = establish(job)
        worker = job[0] / cap[2] / "worker"
        current.same(current.digest(binary.read_bytes()), sample["sha"])
        data["worker"] = sample
        # Disposable R1 launcher-only control. The original receipt and worker
        # remain intact for the distinct full-admission comparison.
        probe = tmp / "same-worker"
        probe.mkdir()
        (probe / "lock").touch()
        shutil.copy(worker, probe / "worker")
        receipt1 = json.loads((r1[1] / "receipt").read_bytes())
        receipt1.update(Worker=sample["sha"], Provenance={"launcher_only_control": sample["sha"]})
        raw = json.dumps(receipt1).encode()
        (probe / "receipt").write_bytes(raw)
        legacy = [C / bench.SCRIPT, "run", "--receipt", receipt, "--executable", binary, "--"]
        protected = [WRAPPER, "run", *cap, "--"]
        commands = {}
        for role in ["filter", "dev", "release"]:
            suite = "release" if role != "dev" else "native"
            args = ["--policy", "--suite", suite]
            args += ["--ctest-regex"] if role == "filter" else ["--", reports[role]]
            cases_by_owner = {"bare": (W, [worker, *args]), "v2": (C, legacy + args),
                              "r3": (W, protected + args)}
            if role == "filter":
                cases_by_owner["python"] = (C, [sys.executable, "-B", C / current.ORACLE, *args[1:]])
                cases_by_owner["r1-launcher"] = (C, [r1[0], probe, current.digest(raw), *args])
            else:
                path = reports[role]
                data["reports"][role] = current.digest(path.read_bytes())
                cases_by_owner["python"] = (C, python(role, path))
                cases_by_owner["r1-admit"] = (C, r1 + ["admit", C, role, path, "1"])
            commands[role] = cases_by_owner
        if "--rss" in sys.argv:
            # A large Python parent's RSS survives fork in the original
            # wait4 samples. Re-run with R1's deliberately small Go parent.
            rss = tmp / "rss"
            subprocess.run(["go", "build", "-buildvcs=false", "-o", rss,
                            Path(os.environ["R"]) / "xml/rss.go"], check=True)
            for role, group in commands.items():
                for name, (root, cmd) in group.items():
                    rows[role + "/" + name] = [
                        int(subprocess.check_output([rss, "0", *cmd], cwd=root)) for _ in range(5)]
            data["retire"] = retire(cap)
            save()
            return
        if "--trace" not in sys.argv:
            for role, group in commands.items():
                expected = None
                for i in range(50):
                    names = list(group)
                    for name in names[i % len(group):] + names[:i % len(group)]:
                        root, cmd = group[name]
                        sample, streams = bench.invoke(cmd, root)
                        if role != "filter":
                            expected = output(role, name)
                        elif expected is None:
                            expected = streams
                        current.same(streams, expected)
                        rows.setdefault(role + "/" + name, []).append(sample)
                save()
            for _ in range(20):
                sample, _ = timed(commands["filter"]["r3"][1], env=os.environ | {"FORGE_SEALED_TIMINGS": "1"})
                rows.setdefault("attribution", []).append(sample)
            for name in ("v2", "r3", "python", "bare", "r1-admit"):
                for i in range(5):
                    start = time.perf_counter_ns()
                    if name == "v2":
                        new = subprocess.check_output([C / bench.SCRIPT], cwd=C,
                                                      env=os.environ | {"BUILD_ROOT": str(v2root)}).strip()
                        assert json.loads(Path(os.fsdecode(new)).read_bytes())["executable"]["sha256"] == data["worker"]["sha"]
                    elif name == "r3":
                        active = timed([WRAPPER, "establish", *job])[1].split()
                    elif name == "r1-admit":
                        original, detail = publish(tmp, tmp / "proto-cache", "original")
                        current.same(detail["hashes"], data["prototype"])
                    setup = time.perf_counter_ns() - start
                    for role in (["dev"] * 10 if i % 2 == 0 else ["filter", "release"] + ["dev"] * 8):
                        if name == "r1-admit" and role == "filter":
                            root, cmd = C, [*original, "--policy", "--suite", "release", "--ctest-regex"]
                        else:
                            root, cmd = commands[role][name]
                        cmd = cmd.copy()
                        if name == "v2":
                            cmd[3] = new
                        elif name == "r3":
                            cmd[4:6] = active
                        elif name == "r1-admit":
                            cmd[:3] = original
                        _, streams = bench.invoke(cmd, root)
                        if role == "filter":
                            assert streams[0].startswith(b"^(") and not streams[1]
                        else:
                            current.same(streams, output(role, name))
                    end = time.perf_counter_ns()
                    if name == "r3":
                        retire([*job, *active])
                    rows.setdefault("ten/" + name, []).append(dict(setup=setup, operations=end-start-setup,
                                                                   total=time.perf_counter_ns()-start))
                save()
        # Trace a fresh job-local establishment before deleting the actual
        # installation and cache. Trace consumption again after their removal.
        data["traces"]["establish"] = trace([WRAPPER, "establish", *job], W, tmp / "trace")
        for part in ("go", "cache"):
            shutil.rmtree(job[0] / part)
        for name, (root, cmd) in commands["filter"].items():
            data["traces"][name] = trace(cmd, root, tmp / "trace")
        phases = data["traces"]["r3"]["images"]
        assert phases.get("worker") == data["traces"]["r1-launcher"]["images"].get("worker") == 1
        assert set(phases) == {"sealed-ctest.sh", "uname", "sha256sum", "owner", "worker"}
        data["retire"] = retire(cap)
        save()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        trial(Path(root), Path(sys.argv[1]))
