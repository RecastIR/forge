"""Run separately from adapter experiments. Use an otherwise idle host."""
import json
import os
import platform
import sys
import tempfile
from pathlib import Path
from inputs import bench, C, cases, current, python, results


def trial(tmp):
    rows = {}
    traces = {}
    data = dict(samples=rows, trace=traces, host=platform.platform(), python=sys.version,
                cpus=os.cpu_count(), reports={})

    def record():
        (results / "baseline.json").write_text(json.dumps(data, indent=1) + "\n")

    for i in range(5):
        root = tmp / str(i)
        for label in ("cold", "cached"):
            sample, binary, receipt = bench.original.install_trial(root)
            sample["sha256"] = current.digest(binary.read_bytes())
            rows.setdefault(label, []).append(sample)
            record()
    pair = ["--receipt", receipt, "--executable", binary]
    script = C / bench.SCRIPT
    protected = [script, "run", *pair, "--"]
    commands = {}
    for row, path in cases(tmp):
        preset, name = row["preset"], row["case"]
        if name != "original" and (preset, name) != ("dev", "wrong_command"):
            continue
        role = preset if name == "original" else "reject"
        data["reports"][role] = row
        args = ["--policy", "--suite", "release" if role == "release" else "native", "--root", C, "--", path]
        commands[role] = dict(bare=([binary, *args], row["shadow_exit"]),
                              protected=(protected + args, row["shadow_exit"]),
                              python=(python(preset, path), row["python_exit"]))
    args = ["--policy", "--suite", "release", "--ctest-regex"]
    commands["filter"] = dict(bare=([binary, *args], 0), protected=(protected + args, 0),
                              python=([sys.executable, "-B", C / current.ORACLE, *args[1:]], 0))
    commands["control"] = dict(python=([sys.executable, "-B", "-c", "pass"], 0),
                               launch=(["/usr/bin/true"], 0), verify=([script, "verify", *pair], 0))
    outputs = {}
    for i in range(50):
        for role, variants in commands.items():
            order = list(variants)
            for key in order[i % len(order):] + order[:i % len(order)]:
                argv, expected = variants[key]
                sample, output = bench.invoke(argv, C, expected=expected)
                if role in data["reports"]:
                    expected_err = data["reports"][role]["python_stderr"].encode() if key == "python" else b""
                    current.same(output, (b"", expected_err))
                elif role == "filter":
                    current.same(output, outputs.setdefault(role, output))
                rows.setdefault(role + "/" + key, []).append(sample)
        if i % 10 == 9:
            record()
    shell = script.read_text().replace("-B -- ", "-B ").replace(
        "exec python3 -I -B ", 'profile=$1; shift; exec python3 -I -B "$profile" ')
    for role in ("filter", "dev"):
        argv = commands[role]["protected"][0]
        for _ in range(20):
            sample, out = bench.invoke(["sh", "-c", shell, script, bench.PROFILE, *argv[1:]], C, profile=True)
            current.same(out, outputs.get(role, (b"", b"")))
            rows.setdefault(role + "/profile", []).append(sample)
    record()
    trace_only(tmp, data, receipt)


def trace_only(tmp, data, receipt):
    traces = data["trace"]
    script = C / bench.SCRIPT
    binary = Path(json.loads(receipt.read_bytes())["executable"]["path"])
    args = ["--policy", "--suite", "release", "--ctest-regex"]
    commands = {"bare": [binary,*args], "python": [sys.executable,"-B",C/current.ORACLE,*args[1:]],
                "protected": [script,"run","--receipt",receipt,"--executable",binary,"--",*args]}
    for key, argv in commands.items():
        traces[key] = bench.trace(argv, C, tmp / "log")
    for label in ("cold", "cached"):
        traces[label] = bench.trace([script], C, tmp / "log", os.environ | {"BUILD_ROOT": str(tmp / "trace")})
    (results / "baseline.json").write_text(json.dumps(data, indent=1) + "\n")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        trial(Path(directory))
