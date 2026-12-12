"""Sealed live reader vs retirement and external, independent successors."""

import ctypes
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time

from lab import MAIN, OUT, TREE, create, fixtures, launch, read, request, wait_for
from controls import barrier, once
from live_corpus import excluded, lifecycle, output, sealed, write


def owner_image(pid):
    data = ctypes.create_string_buffer(4096)
    n = ctypes.CDLL("/usr/lib/libproc.dylib").proc_pidpath(pid, data, len(data))
    return Path(os.fsdecode(data.value)) if n else None


def retirement(area, prefix):
    path = prefix[2] / prefix[4]
    work = create(area / "blocked", ["dev"])
    build = work[1] / "dev"
    fixtures.variant(work[0], "block")
    barrier(work, build)
    job = area / "reader"
    args, spec = request(work, job, "dev")
    proc = launch(prefix, job, args, spec)
    writer = None
    try:
        wait_for(lambda: (build / "child.pid").exists(), proc)
        assert excluded(build) and lifecycle.locked(path / "lock")
        writer = subprocess.Popen([prefix[0], "retire", *prefix[2:-1]], cwd=TREE)
        wait_for(lambda: owner_image(writer.pid) == prefix[2] / "owner", writer)
        time.sleep(0.15)
        assert writer.poll() is None and proc.poll() is None
        writer.terminate()
        status = writer.wait(timeout=10)
        assert status == -signal.SIGTERM and lifecycle.locked(path / "lock") and excluded(build)
        (build / "finish-child").touch()
        assert proc.wait(timeout=60) == 0 and not lifecycle.locked(path / "lock")
        assert not excluded(build) and read(job, "dev")["Status"] == 0
        denied = subprocess.run([prefix[0], "retire", *prefix[2:5], "0" * 64], cwd=TREE, capture_output=True)
        assert denied.returncode == 70 and path.exists()
        return dict(
            interrupted=status,
            blocked_with_both_locks=True,
            reader_exit=proc.returncode,
            bad_receipt=denied.returncode,
            reservation_retained=True,
        )
    finally:
        (build / "finish-child").touch(exist_ok=True)
        if proc.poll() is None:
            proc.wait(timeout=45)
        if writer and writer.poll() is None:
            writer.terminate()
            writer.wait(timeout=10)


def continuation(area, prefix):
    work = create(area / "failure", ["release"])
    fixtures.variant(work[0], "fail")
    job = area / "continue"
    args, spec = request(work, job, "release")
    # Use the real status accumulator and publisher. The three independent
    # Xcode commands and layout are inert. No application products are run.
    script = (MAIN / "tools/test-forge.sh").read_text()
    stage = script[script.index("stage() (") : script.index("run_differential_stage()")]
    body = script[script.index("    status=0\n    release_args=") : script.index("\n--references)")]
    body = once(body, 'CMAKE_ARGS="$release_args" stage release release_tests', '"$@"')
    body = once(body, 'exit "$status" ;;', 'exit "$status"')
    for config in ("Debug", "Release"):
        product = work[1] / "xcode" / config / "forge"
        product.parent.mkdir(parents=True)
        product.touch(mode=0o700)
    runner = job / "continuation.sh"
    runner.write_text(
        """set -eu
make() { test "$2" = PRESET=xcode; }
cmake() { test "$1" = --build; }
ctest() { test "$1" = --test-dir; }
check_layout() { test ! -f "$BUILD_ROOT/CMakeCache.txt"; }
"""
        + stage
        + body
        + "\n"
    )
    proc = launch(["/bin/sh", runner, *prefix], job, args, spec, env=spec["Environment"])
    status = proc.wait(timeout=120)
    row = read(job, "release")
    assert status == 1 and row["Make"]["Exit"] == 2 and row["Execution"]["Exit"] == 8
    assert row["Inspection"] is None and output(job) == [
        "release=failure",
        "xcode_debug=success",
        "xcode_release_build=success",
        "xcode_release_ctest=success",
        "layout=success",
    ]
    return dict(combined=status, release=row["Status"], output=output(job))


if __name__ == "__main__":
    area = Path(tempfile.mkdtemp(dir=OUT, prefix="boundary-"))
    log = {}
    with sealed(area, log) as prefix:
        log["retirement"] = retirement(area, prefix)
        log["continuation"] = continuation(area, prefix)
    log.pop("owner")
    write("boundaries", log)
