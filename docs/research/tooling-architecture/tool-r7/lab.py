"""R7 local jobs. Reuse R6 observers and controlled workload, never install its workflow patch."""
import importlib.util
from hashlib import sha256
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "tool-r6"
sys.path.insert(1, str(OLD))
import fixtures

spec = importlib.util.spec_from_file_location("historical_lab", OLD / "lab.py")
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
OUT, TREE, MAIN = old.OUT, old.TREE, old.MAIN
revision, digest, read, launch, wait_for = old.revision, old.digest, old.read, old.launch, old.wait_for
keys = {}


def provision(repo, area, presets, standard, candidate=True, fixture=False):
    root = repo / "build" if standard else area / "build µ"
    env = old.base_env()
    cmake = Path(shutil.which("cmake")).resolve().parent
    env["PATH"] = f"{old.VENV}:{cmake}:{Path(env['LLVM_CONFIG']).parent}:/usr/bin:/bin:/usr/sbin:/sbin"
    assert not shutil.which("go", path=env["PATH"])
    if not standard:
        env["BUILD_ROOT"] = str(root)
    key = keys[root] = secrets.token_hex(32)
    if fixture:
        key = sha256(("fixture/" + key).encode()).hexdigest()
    action = "provision-managed" if candidate else "provision"
    with (area / "provision.log").open("wb") as log:
        for preset in presets:
            subprocess.run(["make", action, "PRESET=" + preset, "CACHE_ONLY=1"], cwd=repo,
                           env=env | {"FORGE_CTEST_REVISION": revision(TREE)}, input=(key+"\n").encode(),
                           stdout=log, stderr=log, check=True)
    return repo, root, env


def create(area, presets, standard=False, candidate=True):
    repo = area / "source π"
    fixtures.stage(MAIN, repo)
    if candidate:
        for name in ("Makefile", "cmake/workflow.py", "cmake/ctest_owner.py", "cmake/build_guard.py"):
            shutil.copyfile(TREE / name, repo / name)
    return provision(repo, area, presets, standard, candidate, fixture=True)


def request(work, job, preset, env=None, filter_value=None):
    args, data = historical_request(work, job, preset, env, filter_value)
    args[0] = "--fixture-stage"
    data["ManagedKey"] = keys[work[1]]
    return args, data


historical_request = old.request
old.request = request
run = old.run
