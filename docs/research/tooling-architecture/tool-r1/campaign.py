"""Complete current gate, construction excluded. No persistent parse state."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
from inputs import C, M, bench, current, cases, results, python
from builds import VARIANTS, publish
from check import compare
from stage import admission, HERE


def save(name, data):
    (results / (name + ".json")).write_text(json.dumps(data, indent=1) + "\n")


def rotate(variants, n):
    for i in range(n):
        keys = list(variants)
        k = i % len(keys)
        yield from keys[k:] + keys[:k]


def prefix(tmp, key):
    command, record = publish(tmp, Path(os.environ["GOCACHE"]), key)
    expected = json.loads((results / "builds.json").read_bytes())[key + "/cached"][-1]
    for field in ("compiled", "hashes"):
        current.same(record[field], expected[field])
    return command


def compare_all(tmp, commands, prepared):
    data = {}
    for key, command in commands.items():
        data[key] = [compare(tmp, command, row, path) for row, path in prepared]
        current.same(len(data[key]), 54)
        print(key, "exact", flush=True)
        save("parity", data)


def gate_bench(tmp, commands, prepared):
    rows = {}
    rss = tmp / "rss"
    subprocess.run(["go", "build", "-buildvcs=false", "-o", rss, HERE / "xml/rss.go"], check=True)
    for row, path in prepared:
        preset = row["preset"]
        if row["case"] != "original" and (preset, row["case"]) != ("dev", "wrong_command"):
            continue
        label = preset if row["case"] == "original" else "reject"
        variants = {"python": python(preset, path)}
        for k, cmd in commands.items():
            args = ["admit", C, preset, path, "1"]
            variants[k] = [cmd[1] / "worker", *args]
            variants[k + "+protected"] = cmd + args
        for name in rotate(variants, 50):
            sample, out = bench.invoke(variants[name], C, expected=row["python_exit"])
            current.same(out, (b"", row["python_stderr"].encode()))
            rows.setdefault(label + "/" + name, []).append(sample)
        for name, argv in variants.items():
            rows[label + "/" + name + "/rss_KiB"] = [
                int(subprocess.check_output([rss, str(row["python_exit"]), *argv])) for _ in range(5)]
        save("gate", rows)
        print(label, "complete", flush=True)
    path = tmp / "broken.xml"
    path.write_bytes(prepared[0][1].read_bytes() + b"<")
    variants = dict(python=python("dev", path))
    for k, cmd in commands.items():
        variants[k] = [cmd[1] / "worker", "admit", C, "dev", path, "1"]
    for key in rotate(variants, 50):
        sample, (out, err) = bench.invoke(variants[key], C, expected=1 if key == "python" else 4)
        if out or not err:
            raise ValueError(key)
        rows.setdefault("malformed/" + key, []).append(sample)
    save("gate", rows)


def batches(commands, prepared):
    # Prefix sums for distinct invocations. Actual multi-request worker for Go.
    rows = {}
    row, path = prepared[0]
    current.same((row["preset"], row["case"]), ("dev", "original"))
    variants = dict(python=python("dev", path))
    for key in ("original", "xmltext"):
        variants[key] = commands[key] + ["admit", C, "dev", path]
    for key in rotate(variants, 20):
        samples = []
        if key == "python":
            for _ in range(50):
                sample, out = bench.invoke(variants[key], C)
                current.same(out, (b"", row["python_stderr"].encode()))
                samples.append(sample)
        else:
            for n in (1, 2, 5, 10, 25, 50):
                sample, out = bench.invoke([*variants[key], str(n)], C)
                current.same(out, (b"", row["python_stderr"].encode()*n))
                samples.append(sample)
        rows.setdefault(key, []).append(samples)
        save("sessions", rows)
    row, path = next((r, p) for r, p in prepared if r["preset"] == "release" and r["case"] == "original")
    sel = ["--suite", "release", "--ctest-regex"]
    variants = dict(python=([sys.executable, "-B", M / current.ORACLE, *sel], python("release", path)))
    for k, cmd in commands.items():
        variants[k] = (cmd + ["--policy", *sel], cmd + ["admit", C, "release", path, "1"])
    expected = subprocess.check_output(variants["python"][0])
    for key in rotate(variants, 20):
        first, out = bench.invoke(variants[key][0], C)
        current.same(out, (expected, b""))
        second, out = bench.invoke(variants[key][1], C)
        current.same(out, (b"", row["python_stderr"].encode()))
        rows.setdefault(key+"/pair", []).append([first, second])
    save("sessions", rows)


def allocations(tmp, prepared):
    records = {}
    for key in VARIANTS:
        source = tmp / key
        admission(C, source, key)
        for role in ("dev", "release"):
            path = next(p for r, p in prepared if r["preset"] == role and r["case"] == "original")
            command = ["go", "test", "-buildvcs=false", "-mod=readonly", "-bench=^BenchmarkAdmission$",
                       "-benchmem", "-benchtime=150ms", "-count=5", "."]
            env = os.environ | {"R1_REPORT": str(path), "R1_PRESET": role, "CGO_ENABLED": "0"}
            records[key+"/"+role] = subprocess.check_output(command, cwd=source, env=env).decode().splitlines()
            save("allocations", records)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as base:
        tmp = Path(base)
        prepared = list(cases(tmp))
        commands = {k: prefix(tmp, k) for k in VARIANTS}
        for task in sys.argv[1:] or ["check", "gate", "alloc", "sessions"]:
            if task == "check":
                compare_all(tmp, commands, prepared)
            elif task == "gate":
                gate_bench(tmp, commands, prepared)
            elif task == "alloc":
                allocations(tmp, prepared)
            elif task == "sessions":
                batches(commands, prepared)
            elif task == "trace":
                traces = {}
                for key, cmd in commands.items():
                    log = tmp / "exec.log"
                    argv = [*cmd, "admit", C, "dev", prepared[0][1], "2"]
                    proc = subprocess.run(["strace", "-f", "-qq", "-e", "trace=execve", "-o", log, *argv],
                                          cwd=C, capture_output=True, check=True)
                    current.same(proc.stderr, prepared[0][0]["python_stderr"].encode()*2)
                    lines = log.read_text().splitlines()
                    current.same(sum("execve(" in line for line in lines), 2)
                    traces[key] = lines
                save("images", traces)
            else:
                raise ValueError(task)
