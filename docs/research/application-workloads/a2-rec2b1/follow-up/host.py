"""Sample host load and heavy workers, without retaining unrelated commands."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

TOOLS = {"clang", "clang++", "cc1", "clang-tidy", "xcodebuild", "swift-frontend", "make",
         "ninja", "cmake", "ctest", "ld", "llc", "opt", "rustc", "cargo", "go", "forge"}


def sample():
    rows = subprocess.check_output(["ps", "-Ao", "pid=,ppid=,pcpu=,comm=,args="], text=True)
    heavy = {}
    busy = []
    for line in rows.splitlines():
        pid, parent, cpu, name, *args = line.split()
        tool = Path(name).name
        if tool in TOOLS or ("build-1v-2" in line and tool.lower().startswith("python")):
            key = "BUILD.1-V.2" if "build-1v-2" in line else tool
            heavy[key] = heavy.get(key, 0) + 1
        if float(cpu) >= 50:
            busy.append([int(pid), int(parent), float(cpu), tool if tool in TOOLS else "other"])
    print(json.dumps([time.time_ns(), [round(v, 3) for v in os.getloadavg()], heavy, busy]), flush=True)
    return heavy


if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.exit(int(bool(sample())))
    while os.getppid() == int(sys.argv[1]) and not Path(sys.argv[2]).exists():
        sample()
        time.sleep(10)
