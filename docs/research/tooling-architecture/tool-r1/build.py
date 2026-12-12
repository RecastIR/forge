"""One private Linux session. Only its owner publishes and retains the returned tuple."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from inputs import C, current
from stage import HERE, PIN, admission

sys.path.insert(0, str(C / "tools"))
import provision_ctest_junit as owner

TARGET = ("linux", "amd64")
FLAGS = ["-buildvcs=false", "-trimpath", "-mod=readonly"]


def snapshot(dirs, files):
    members = list(files)
    for folder in dirs:
        if folder.is_symlink() or not folder.is_dir():
            raise ValueError(folder)
        for path in folder.iterdir():
            if path.name != "testdata" or not path.is_dir():
                members.append(path)
    for path in members:
        if not path.is_file() or path.is_symlink():
            raise ValueError(path)
    return {str(p): owner.sha256(p) for p in sorted(members)}


def publish(parent, cache, adapter):
    start = time.monotonic_ns()
    if owner.native_target() != TARGET:
        raise ValueError("Linux amd64 linked worktree required")
    driver = owner.selected_go()
    version, dist = owner.release(*TARGET)
    owner.verify_go(driver, version, dist, *TARGET)
    verified = time.monotonic_ns()
    env = owner.go_environment(driver, *TARGET, cache=cache)
    env["GOPATH"] = os.environ["GOPATH"]
    env["GOMODCACHE"] = str(Path(env["GOPATH"]) / "pkg/mod")
    private = Path(tempfile.mkdtemp(dir=parent)).resolve()
    (private / "lock").touch(mode=0o600)
    head = Path(owner.git("rev-parse", "--absolute-git-dir")) / "HEAD"
    if head.read_text().strip() != PIN:
        raise ValueError("expected detached candidate")
    st = C.stat()
    dirs = [C / "tools/ctest-junit", HERE / "gate", HERE / "session"]
    files = [head, C / ".git", HERE / "stage.py", HERE / "build.py", HERE / "inputs.py",
             C / "tools/go.mod", C / "tests/integration/process-inventory.json",
             C / "tests/integration/lift-inventory.json", C / "tests/integration/process_inventory.py",
             *(C / f for f in owner.CROSS_LANGUAGE + owner.IMPLEMENTATION)]
    if adapter != "original":
        dirs.append(HERE / "xml/adapters")
    if adapter not in ("original", "stdlib"):
        files.extend([HERE / "xml/go.mod", HERE / "xml/go.sum"])
    before = snapshot(dirs, files)
    metadata = {}
    durations = {}
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        stage = Path(tmp) / "src"
        admission(C, stage, adapter)
        for name, source in (("launcher", HERE / "session"), ("worker", stage)):
            def go(*args):
                return subprocess.check_output([driver, *args], env=env, cwd=source).decode()

            if (source / "go.sum").exists():
                go("mod", "verify")
            closure = go("list", "-buildvcs=false", "-mod=readonly", "-deps", "-f",
                         "{{if not .Standard}}{{.ImportPath}} {{.SFiles}}{{end}}", ".").splitlines()
            if any(not s.endswith(" []") for s in closure):
                raise ValueError(("nonstandard assembly", closure))
            target = private / name
            t = time.monotonic_ns()
            go("build", *FLAGS, "-o", target, ".")
            durations[name] = time.monotonic_ns() - t
            info = go("version", "-m", target)
            package = (source / "go.mod").read_text().split()[1]
            for field in (": "+version, "\tpath\t"+package+"\n", "CGO_ENABLED=0", "GOOS=linux",
                          "GOARCH=amd64", "GOAMD64=v1", "-trimpath=true", "-compiler=gc", "-buildmode=exe"):
                if field not in info:
                    raise ValueError(info)
            if "x86-64" not in subprocess.check_output(["file", "-b", target]).decode():
                raise ValueError(target)
            digest = owner.sha256(target)
            if name == "worker":
                owner.check_selection(target, owner.sha256(C / owner.SELECTION))
            current.same(digest, owner.sha256(target))
            target.chmod(0o500)
            metadata[name] = dict(digest=digest, closure=closure, metadata=info.split("\n", 1)[1],
                                  bytes=target.stat().st_size)
        metadata["compiled"] = snapshot([stage], [])
        metadata["compiled"] = {Path(k).name: v for k, v in metadata["compiled"].items()}
    current.same(before, snapshot(dirs, files))
    record = dict(Worker=metadata["worker"]["digest"], Version=version, Target="/".join(TARGET),
                  Sources=before, Directories=list(map(str, dirs)), Files=list(map(str, files)),
                  Checkout=str(C), Device=st.st_dev, Inode=st.st_ino, Revision=PIN,
                  Provenance=dict(distribution=dist, flags=FLAGS, adapter=adapter, **metadata))
    receipt = private / "receipt"
    receipt.write_bytes(owner.encoded(record))
    receipt.chmod(0o400)
    # No discoverable "latest". Only the caller receives this exact tuple.
    result = [private / "launcher", private, owner.sha256(receipt)]
    sizes = dict(receipt=receipt.stat().st_size, **{k: metadata[k]["bytes"] for k in durations})
    return result, dict(total=time.monotonic_ns()-start, installation=verified-start, compile=durations,
                        sizes=sizes, closure=metadata["worker"]["closure"], hashes={
                            k: metadata[k]["digest"] for k in durations}, compiled=metadata["compiled"])
