"""Sample process ancestry around each gate without storing command lines."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

TOOLS = set("clang clang++ c++ cc cc1 clang-tidy xcodebuild swift-frontend make ninja cmake ctest ld ld64 "
            "llc opt rustc cargo go forge clang-cl swiftc lld-link llvm-mc gcc g++ golangci-lint".split())


def sample(root):
    # macOS can truncate comm to 16 characters, including the directory.
    output = subprocess.check_output(["ps", "-Aww", "-o", "pid=,ppid=,pcpu=,comm=,args="], text=True)
    records = {}
    for line in output.splitlines():
        if line.startswith(" ") or line[:1].isdigit():
            fields = line.split(None, 4)
            if len(fields) >= 4 and fields[0].isdigit() and fields[1].isdigit():
                pid, ppid, cpu, comm, *tail = fields
                records[int(pid)] = (int(ppid), float(cpu), comm, tail[0] if tail else "")
    local, external, busy = Counter(), Counter(), []
    for pid, (parent, cpu, comm, args) in records.items():
        seen = set()
        ancestor = pid
        while ancestor in records and ancestor != root and ancestor not in seen:
            seen.add(ancestor)
            ancestor = records[ancestor][0]
        ours = ancestor == root
        if not ours and pid in (os.getpid(), os.getppid()):
            continue
        command = Path(args.split(None, 1)[0] if args else comm).name
        name = command if command in TOOLS else Path(comm).name
        if not ours and "build-1v-2" in args:
            name = "BUILD.1-V.2"
        elif not ours and "tool-r7-q1" in args:
            name = "TOOL.R7"
        elif not ours and re.search(r"(^|[ /])(benchmark\w*|bench(\.py)?|regression\.sh|"
                                    r"test_qualification\w*\.py|qualification\.py)( |$)", args):
            name = "benchmark-or-regression"
        elif name not in TOOLS:
            name = "other"
        if name != "other":
            (local if ours else external)[name] += 1
        if not ours and cpu >= 50:
            busy.append([pid, parent, cpu, name])
    row = [time.time_ns(), [round(n, 3) for n in os.getloadavg()], local, external, busy]
    print(json.dumps(row), flush=True)
    return external


if __name__ == "__main__":
    root = int(sys.argv[1])
    if len(sys.argv) == 2:
        sys.exit(int(bool(sample(root))))
    while os.getppid() == root and not Path(sys.argv[2]).exists():
        sample(root)
        time.sleep(10)
