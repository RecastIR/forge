"""Sister process of the diagnostic driver. Never inspect a child's descriptors or wait status."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "follow-up/differential"))
import isolate


def sample(root):
    start = time.time_ns()
    lines = subprocess.check_output(["/usr/bin/top", "-l", "2", "-s", "1", "-n", "0", "-F"],
                                    text=True).splitlines()
    pressure = subprocess.check_output(["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level"],
                                       text=True)
    stream = io.StringIO()
    with redirect_stdout(stream):
        isolate.sample(root)
    print(json.dumps(dict(start_ns=start, end_ns=time.time_ns(), activity=json.loads(stream.getvalue()),
                          pressure=int(pressure), cpu=[s for s in lines if s.startswith("CPU usage:")][-1],
                          memory=[s for s in lines if s.startswith("PhysMem:")][-1])), flush=True)


if __name__ == "__main__":
    root = os.getppid()
    while os.getppid() == root and not Path(sys.argv[1]).exists():
        sample(root)
