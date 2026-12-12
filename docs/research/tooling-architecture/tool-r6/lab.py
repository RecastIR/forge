"""Private, one-job live controls. Never point the fixture at production outputs."""

from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import fixtures
import handoff

ROOT = Path(__file__).resolve().parents[4]
MAIN = Path(os.environ["CURRENT"]).resolve()
OUT = Path(os.environ["OUT"]).resolve()
TREE = Path(os.environ.get("W", ROOT)).resolve()
VENV = Path(sys.executable).parent
MAIN_PIN = "02fd39b6a05bc034179c6054aa9e26334de2f6ac"


def revision(tree):
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=tree, text=True).strip()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def projection(repo):
    parts = []
    for file in repo.rglob("*"):
        name = file.relative_to(repo)
        if name.parts[0] != "build" and file.is_file():
            parts.append(f"{name}\0{digest(file)}\n")
    return sha256("".join(sorted(parts)).encode()).hexdigest()


def base_env():
    keys = (
        "PATH",
        "LC_ALL",
        "LANG",
        "HOME",
        "TMPDIR",
        "CONAN_HOME",
        "LLVM_DIR",
        "LLVM_CONFIG",
        "DEVELOPER_DIR",
        "SDKROOT",
        "USER",
        "LOGNAME",
    )
    return {k: os.environ[k] for k in keys if k in os.environ} | dict(
        CMAKE_ARGS=f'-DPython3_EXECUTABLE="{VENV}/python"',
        PYTHONDONTWRITEBYTECODE="1",
        CMAKE_BUILD_PARALLEL_LEVEL="2",
        CTEST_PARALLEL_LEVEL="2",
    )


def create(area, presets, standard=False, candidate=True):
    assert revision(MAIN) == MAIN_PIN
    repo = area / "source π"
    fixtures.stage(MAIN, repo)
    if candidate:
        # Same Make recipe and transport. Preserve the exact sealed revision's Makefile.
        shutil.copyfile(TREE / "Makefile", repo / "Makefile")
        handoff.install(repo)
    root = repo / "build" if standard else area / "build µ"
    env = base_env()
    # Supply an explicit native build environment independent of either Go installation.
    cmake = Path(shutil.which("cmake")).resolve().parent
    env["PATH"] = f"{VENV}:{cmake}:{Path(env['LLVM_CONFIG']).parent}:/usr/bin:/bin:/usr/sbin:/sbin"
    assert shutil.which("go", path=env["PATH"]) is None
    if not standard:
        env["BUILD_ROOT"] = str(root)
    with (area / "provision.log").open("wb") as log:
        for preset in presets:
            subprocess.run(
                ["make", "provision", "PRESET=" + preset, "CACHE_ONLY=1"],
                cwd=repo,
                env=env,
                stdout=log,
                stderr=log,
                check=True,
            )
    return repo, root, env


def request(work, job, preset, env=None, filter_value=None):
    repo, root, initial = work
    job.mkdir(parents=True)
    events = job / "events"
    events.mkdir()
    run = "control-" + os.urandom(12).hex()
    child = (
        initial
        | dict(
            FORGE_TEST_RUN_ID=run, GITHUB_OUTPUT=str(job / "output"), GITHUB_STEP_SUMMARY=str(job / "summary")
        )
        | (env or {})
    )
    regex = filter_value or ""
    if preset == "release":
        child.setdefault("FORGE_CI_TIMING_FILE", str(job / "release.tsv"))
    if preset == "release" and filter_value is None:
        regex = subprocess.check_output(
            [sys.executable, "-B", MAIN / "tools/native_oracles.py", "--suite", "release", "--ctest-regex"],
            text=True,
        ).removesuffix("\n")
    spec = dict(Source=str(repo), SourceSHA=projection(repo), Environment=child, ReleaseFilter=regex)
    args = [
        "--live-stage",
        "--scope",
        preset,
        "--run-id",
        run,
        "--evidence",
        str(events),
        "--revision",
        revision(TREE),
    ]
    return args, spec


def read(job, preset):
    path = job / "events" / preset / "outcome.json"
    return json.loads(path.read_bytes()) if path.exists() else {}


def launch(prefix, job, args, spec, **options):
    with (job / "stdout").open("wb") as out, (job / "stderr").open("wb") as err:
        proc = subprocess.Popen(
            [*prefix, *args], stdin=subprocess.PIPE, stdout=out, stderr=err, cwd=TREE, **options
        )
        proc.stdin.write(json.dumps(spec).encode())
        proc.stdin.close()
        return proc


def run(prefix, work, job, preset="dev", env=None, adjust=None):
    args, spec = request(work, job, preset, env)
    if adjust:
        adjust(args, spec)
    proc = launch(prefix, job, args, spec)
    code = proc.wait(timeout=120)
    return code, read(job, "dev" if preset == "native" else preset)


def wait_for(check, proc, timeout=45):
    start = time.monotonic()
    while not check():
        if proc.poll() is not None or time.monotonic() - start > timeout:
            raise RuntimeError(("checkpoint unavailable", proc.pid, proc.returncode))
        time.sleep(0.005)
