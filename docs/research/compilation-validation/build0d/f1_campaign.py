"""Run the three authorized observations once on an admitted Dev host."""
import datetime
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import runpy
import signal
import subprocess
import sys
import time
import traceback

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
PRIVATE = ROOT / "build/tmp/f1-private"
FROZEN = "7f8601270e6b475f408456155b251c8c3323566e"
TREE = "187d50137faeee692ed60fca2baea4aae47e30c1"
OWNER = ROOT / "tests/benchmarks/compilation/profile_ownership.py"
sys.path.insert(0, str(OWNER.parent))


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def read(path):
    return json.loads(path.read_text())


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def plan():
    job, = read(HERE / "initial-jobs.json")["jobs"]
    check(job.get("runner_id") and job["head_sha"] == os.environ["GITHUB_SHA"], "unconfirmed job")
    check(os.environ["GITHUB_RUN_ATTEMPT"] == "1", "not eligible")
    start = int(datetime.datetime.fromisoformat(job["started_at"].replace("Z", "+00:00")).timestamp())
    rows = ["trial-1", "trial-2", "trial-3"]
    write(HERE / "plan.json", dict(rows=rows, seconds=1200, reserve=150, minimum_admission_seconds=240,
          runner=job["runner_id"], job=job["id"], dispatch=job["head_sha"], source=FROZEN,
          tree=TREE, start=min(start, int(os.environ["FORGE_FIRST_STEP"])),
          run_id=os.environ["FORGE_TEST_RUN_ID"], owner_sha256=hashlib.sha256(OWNER.read_bytes()).hexdigest()))


def output(*args):
    return subprocess.check_output(args, text=True, timeout=10).strip()


def admit():
    expected = read(HERE / "f1_environment.json")
    actual = dict(host=read(HERE / "forge-host.json"), llvm=os.environ["FORGE_LLVM_SHA256"],
                  llvm_version=output(os.environ["LLVM_CONFIG"], "--version"),
                  build_tools=dict(python=platform.python_version(), conan=version("conan"),
                                   ninja=version("ninja"), unicorn=version("unicorn")),
                  ccache=output(os.environ["FORGE_TEST_CCACHE"], "--version").splitlines()[0].split()[-1])
    write(HERE / "observed.json", actual)
    check(actual == expected, "toolchain or host drift")
    check(output("git", "rev-parse", "HEAD", "HEAD^{tree}").splitlines() == [FROZEN, TREE], "source drift")
    check(not output("git", "status", "--porcelain", "--untracked-files=no"), "modified tracked source")
    check(not PRIVATE.exists(), "unexpected private path")


def worker(folder):
    import profile_ownership as ownership
    guard = ownership.install_worker()
    sys.argv = [str(HERE / "f1_worker.py"), str(folder)]
    try:
        with guard:
            runpy.run_path(sys.argv[0], run_name="__main__")
    finally:
        write(folder / "children.json", guard.cleanup_result)


def trial(folder, limit):
    import profile_ownership as ownership
    folder.mkdir()
    start = time.monotonic()
    row = dict(start=time.time(), name=folder.name, status="incomplete", budget=limit)
    try:
        with (folder / "stdout.log").open("xb") as stdout, (folder / "stderr.log").open("xb") as stderr:
            parent = ownership.AttemptOwner([sys.executable, "-B", __file__, "worker", str(folder)],
                                            cwd=ROOT, stdout=stdout, stderr=stderr)
            try:
                row["eof"] = parent.observe(max(0, limit - (time.monotonic() - start)))
                if not row["eof"]:
                    # While its leader is reserved, let CMake/Ninja interrupt their native work.
                    os.killpg(parent.context.group, signal.SIGINT)
                    row["interrupted_eof"] = parent.observe(15)
            finally:
                close = row["cleanup"] = parent.close()
                row["exit"] = parent.process.returncode
        check(row["eof"] and row["exit"] == 0, "failed or interrupted observation")
        check(close["status"] == "confirmed" and close["group_empty"] and close["direct_reaped"],
              "worker cleanup not confirmed")
        children = read(folder / "children.json")
        check(children["status"] == "confirmed" and children["owner_id"] == close["owner_id"]
              and children["group"] == close["group"] and children["tracked"] == children["reaped"]
              and children["tracked"] >= 12, "direct child retirement not confirmed")
        result = read(folder / "result.json")
        check(result["status"] == "passed" and result["commands"] == 12 and result["snapshots"] == 2
              and result["temporary_owner_retired"] and result["private_root_empty"]
              and result["revision"] == FROZEN and result["run_id"] == os.environ["FORGE_TEST_RUN_ID"],
              "incomplete result")
        PRIVATE.rmdir()
        row.update(status="passed", private_root_retired=True)
    except BaseException as exc:
        row.update(error=traceback.format_exc(), launch_cleanup=getattr(exc, "cleanup", None))
        raise
    finally:
        row["seconds"] = time.monotonic() - start
        write(folder / "trial.json", row)
        print(json.dumps(row), flush=True)


def run():
    setup = read(HERE / "plan.json")
    deadline = time.monotonic() + setup["start"] + setup["seconds"] - setup["reserve"] - time.time()
    for name in setup["rows"]:
        admit()
        remaining = deadline - time.monotonic()
        check(remaining >= setup["minimum_admission_seconds"], "insufficient time for complete row")
        print("Starting " + name, flush=True)
        trial(HERE / name, remaining)
    admit()
    write(HERE / "complete.json", dict(rows=setup["rows"], completed=time.time()))


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        worker(Path(sys.argv[2]))
    elif sys.argv[1] == "plan":
        plan()
    elif sys.argv[1] == "run":
        run()
    else:
        raise SystemExit("invalid mode")
