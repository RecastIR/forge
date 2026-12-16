#!/usr/bin/env python3
"""Controlled Darwin helper source. Never imported or launched by offline verification."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

XML = b'<testsuite name="fixture" tests="1" failures="0" errors="0" skipped="0" time="0"><testcase name="cli" classname="cli" time="0"/></testsuite>\n'


def mark(name):
    with Path(name).open("x") as stream:
        json.dump([os.getpid(), os.getpgrp(), os.getsid(0), time.monotonic_ns()], stream)


def barrier(name, seconds=3):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if Path(name).is_file():
            return
        time.sleep(.001)
    raise SystemExit(91)


def ctest(mode, args):
    # The invocation directory is private to one occurrence. Only the
    # controlled execution writes a report. No CTest graph is run here.
    if "--show-only=json-v1" in args:
        if mode == "overflow":
            os.write(1, b"prefix\n")
            barrier("prefix-read")
            for _ in range(257):
                sys.stdout.buffer.write(b"x" * 65536)
            return 0
        names = ["cli", "extra"] if mode == "full" else ["cli"]
        data = {"kind": "ctestInfo", "version": {"major": 1, "minor": 0},
                "tests": [{"name": n} for n in names]}
        print(json.dumps(data, separators=(",", ":")), flush=True)
        if mode == "writer":
            writer()
        return 0
    if mode == "xml":
        with Path(args[args.index("--output-junit") + 1]).open("xb") as stream:
            stream.write(XML)
        print("fixture passed")
    elif mode == "diagnostic":
        print("fixture failed", file=sys.stderr)
        return 7
    elif mode in ("cancel", "acquire", "exhausted"):
        mark("ready")
        barrier("finish", 8)
    elif mode == "race":
        mark("ready")
        barrier("exit")
    else:
        raise SystemExit(92)
    return 0


def writer():
    # Same group. The outer observer never takes this child's wait.
    return subprocess.Popen([sys.executable, "-I", "-B", "-S", __file__, "writer"],
                            stdin=subprocess.DEVNULL, close_fds=True)


def main():
    signal.alarm(9)
    if Path(sys.argv[0]).name == "ctest":
        return ctest(os.environ["FIXTURE_MODE"], sys.argv[1:])
    mode, = sys.argv[1:]
    if mode == "writer":
        mark("writer-ready")
        barrier("writer-finish", 4)
        return 0
    mark("ready")
    if mode == "seven":
        return 7
    if mode == "signal":
        os.kill(os.getpid(), signal.SIGTERM)
    if mode == "continued":
        # Resume belongs to the reserving owner after a WNOWAIT stop.
        os.kill(os.getpid(), signal.SIGSTOP)
        mark("continued")
    elif mode == "delayed":
        barrier("finish")
    elif mode == "race":
        barrier("exit")
        return 7
    elif mode in ("child", "survivor", "denied-stop"):
        child = writer()
        barrier("writer-ready")
        if mode == "child":
            return child.wait(timeout=5)
    elif mode not in ("zero", "denied-observe", "missing", "reused"):
        raise SystemExit(92)
    return 0


if __name__ == "__main__":
    sys.exit(main())
