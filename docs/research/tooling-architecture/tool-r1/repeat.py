"""Direct build-through-admission sessions and an interleaved repeat of warm policy."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from builds import VARIANTS
from campaign import save, rotate
from build import publish
from inputs import C, bench, cases, current, results
from stage import admission


def costs(tmp, prepared):
    row, path = prepared[0]
    record = {"build_to_gate": [], "warm": {}}
    for i in range(5):
        for phase in ("cold", "cached"):
            start = time.monotonic_ns()
            cmd, sample = publish(tmp, tmp / f"empty-{i}", "xmltext")
            call, output = bench.invoke(cmd + ["admit", C, "dev", path, "1"], C)
            total = time.monotonic_ns()-start
            current.same(output, (b"", row["python_stderr"].encode()))
            current.same(sample["hashes"], json.loads((results/"builds.json").read_bytes())["xmltext/cold"][0]["hashes"])
            record["build_to_gate"].append(dict(phase=phase, total=total, publish=sample["total"], gate=call))
            save("repeat", record)
            print(phase,total/1e9,flush=True)
    env = os.environ | {"GOMAXPROCS":"2", "CGO_ENABLED":"0", "R1_REPORT":str(path), "R1_PRESET":"dev"}
    for key in VARIANTS:
        src = tmp / key
        admission(C, src, key)
        subprocess.run(["go", "test", "-buildvcs=false", "-mod=readonly", "-c", "-o", "measure", "."],
                       cwd=src, env=env, check=True)
    for key in rotate(VARIANTS, 7):
        lines = subprocess.check_output(["./measure", "-test.run=^$", "-test.bench=^BenchmarkAdmission$",
                                         "-test.benchmem", "-test.benchtime=250ms"], cwd=tmp/key, env=env)
        record["warm"].setdefault(key, []).append(lines.decode().splitlines())
        save("repeat", record)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        costs(tmp, list(cases(tmp)))
