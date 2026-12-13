"""Inspect open files while a synthetic CTest fixture is paused in the sealed session."""
from pathlib import Path
import subprocess

import lab
from controls import barrier
from live_corpus import excluded, names


def snapshot(pid, build, lock):
    listing = subprocess.check_output(["/usr/sbin/lsof", "-nP", "-a", "-p", str(pid), "-Fpfnti"],
                                      text=True, timeout=10)
    fields = []
    for line in listing.splitlines():
        if line.startswith("f"):
            current = {}
            if line[1:].isdigit():
                fields.append(current)
        elif line.startswith(("n", "t", "i")):
            current[line[0]] = line[1:]
    assert fields
    return dict(configuration=sum(f.get("n") == str(build) for f in fields),
                session=sum(f.get("n") == str(lock) for f in fields),
                sockets=sum(f.get("t", "").lower() == "unix" for f in fields))


def observe(area, prefix):
    work = lab.create(area, ["dev"])
    build = work[1] / "dev"
    lab.fixtures.variant(work[0], "block")
    barrier(work, build)
    job = area / "run"
    args, data = lab.request(work, job, "dev")
    proc = lab.launch(prefix, job, args, data)
    try:
        child = build / "child.pid"
        lab.wait_for(lambda: child.exists() and child.stat().st_size, proc)
        fixture = int(child.read_text())
        ctest = int(subprocess.check_output(["ps", "-p", str(fixture), "-o", "ppid="]))
        assert Path(subprocess.check_output(["ps", "-p", str(ctest), "-o", "comm="],
                                          text=True).strip()).name == "ctest"
        roles = dict(worker=proc.pid, ctest=ctest, fixture=fixture)
        table = {name: snapshot(pid, build, prefix[2] / prefix[4] / "lock") for name, pid in roles.items()}
        assert excluded(build) and not (build / "child-settled").exists()
        assert table["worker"]["session"] == table["worker"]["configuration"] == 1, table
        assert table["worker"]["sockets"] and not any(table["ctest"].values()) and not any(
            table["fixture"].values()), table
    finally:
        (build / "finish-child").touch()
        status = proc.wait(timeout=90)
    assert status == 0 and len(names(build)) == 89 and (build / "child-settled").exists()
    return table
