"""Independent Linux process and omission checks. Only modify disposable worktrees."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[4]
REV = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()
ARCHIVE = Path(sys.argv[1]).resolve()
FILTER = ["--policy", "--suite", "release", "--ctest-regex"]
outcomes = {}


def observe(name, condition, detail=True):
    if not condition:
        raise AssertionError((name, detail))
    if name in outcomes:
        raise ValueError(name)
    outcomes[name] = detail
    print(name, file=sys.stderr, flush=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def wait_for(predicate, proc):
    deadline = time.monotonic() + 30
    while True:
        try:
            if predicate():
                return
        except FileNotFoundError:
            # /proc/PID/exe can briefly disappear across a multithreaded exec.
            pass
        if time.monotonic() >= deadline or proc.poll() is not None:
            raise RuntimeError(("rendezvous failed", proc.args, proc.poll()))
        time.sleep(.003)


def check(cmd, cwd, code=0, contains=b"", env=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=180, env=env)
    if p.returncode != code or contains not in p.stderr or (code == 70 and p.stdout):
        raise RuntimeError((cmd, p.returncode, p.stdout[:200], p.stderr[-1000:]))
    return p.stdout


def worker_wait(cmd, tree, binary, fifo):
    os.mkfifo(fifo)
    p = subprocess.Popen([*cmd, fifo], cwd=tree, stdout=-1, stderr=-1)
    try:
        wait_for(lambda: Path(f"/proc/{p.pid}/exe").resolve() == binary, p)
    except BaseException:
        p.kill()
        p.wait()
        raise
    return p


def exclusive(lock):
    with lock.open() as fd:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            return False


def mutations(tree, tmp, script, job, expected):
    # Compile each omission into its own owner. Use a fresh, independently
    # retained launcher hash and a new successful publication for each.
    owner = job / "owner"
    saved = job / "original"
    owner.rename(saved)
    original = tree / "tools/internal/ctestsession/lifetime.go"
    env = os.environ | {"CGO_ENABLED": "0", "GOCACHE": str(job / "cache"), "GOTOOLCHAIN": "local",
                        "GOWORK": "off", "GOENV": "off", "GOPROXY": "off", "GOSUMDB": "off"}
    for name, before, after in [
        ("source", "!reflect.DeepEqual(live, r.Source)", "live.Root != r.Source.Root"),
        ("artifact", "hash != r.Worker.SHA256", 'hash == ""'),
        ("lifetime", "syscall.F_SETFD, 0", "syscall.F_SETFD, syscall.FD_CLOEXEC"),
    ]:
        raw = original.read_text()
        if raw.count(before) != 1:
            raise ValueError(name)
        altered, overlay = tmp / "mutant.go", tmp / "overlay.json"
        altered.write_text(raw.replace(before, after))
        overlay.write_text(json.dumps({"Replace": {str(original): str(altered)}}))
        check([job / "go/bin/go", "build", "-overlay", overlay, "-trimpath", "-buildvcs=false",
               "-mod=readonly", "-ldflags", "-X main.revision=" + REV, "-o", owner, "./ctest-session"],
              tree / "tools", env=env)
        owner.chmod(0o500)
        sha = digest(owner)
        if sha == digest(saved):
            raise RuntimeError("mutant was not built")
        cap = check([script, "establish", job, sha], tree).decode().split()
        session = job / cap[0]
        worker = session / "worker"
        cmd = [script, "run", job, sha, *cap, "--"]
        if check(cmd + FILTER, tree) != expected:
            raise RuntimeError("mutant positive prerequisite failed")
        if name == "lifetime":
            proc = worker_wait(cmd, tree, worker, tmp / "mutant.fifo")
            try:
                result = exclusive(session / "lock")
            finally:
                proc.terminate()
                proc.communicate(timeout=10)
            result = result and proc.returncode == -signal.SIGTERM
        else:
            path = worker if name == "artifact" else tree / "tools/ctest-junit/new.go"
            if name == "artifact":
                data = path.read_bytes()
                path.chmod(0o700)
                path.write_bytes(data + b"!")
                path.chmod(0o500)
            else:
                path.write_text("package main\n")
            result = check(cmd + FILTER, tree) == expected
            if name == "artifact":
                path.chmod(0o700)
                path.write_bytes(data)
                path.chmod(0o500)
            else:
                path.unlink()
        observe("compiled omission " + name, result, dict(sha256=sha, observed=True))
        check([script, "retire", job, sha, *cap], tree)
        owner.unlink()
    # Pause a separate instrumented build precisely at its publication point.
    original = original.with_name("establish.go")
    raw = original.read_text()
    marker = "return os.Rename(stage, dest)"
    assert raw.count(marker) == 1
    altered.write_text(raw.replace(marker, 'fmt.Fprintln(os.Stderr, "before rename"); time.Sleep(time.Minute); ' + marker))
    overlay.write_text(json.dumps({"Replace": {str(original): str(altered)}}))
    check([job / "go/bin/go", "build", "-overlay", overlay, "-trimpath", "-buildvcs=false",
           "-mod=readonly", "-ldflags", "-X main.revision=" + REV, "-o", owner, "./ctest-session"],
          tree / "tools", env=env)
    owner.chmod(0o500)
    before = set(job.iterdir())
    with (tmp / "progress").open("wb") as progress:
        proc = subprocess.Popen([script, "establish", job, digest(owner)], cwd=tree, stdout=-1, stderr=progress)
        try:
            wait_for(lambda: b"before rename" in (tmp / "progress").read_bytes(), proc)
        finally:
            proc.kill()
            stdout, _ = proc.communicate(timeout=10)
    stage, = set(job.iterdir()) - before
    observe("interrupted publication", stage.name.startswith(".stage-") and proc.returncode == -9
            and not stdout and (stage / "receipt").is_file() and (stage / "worker").is_file())
    owner.unlink()

    # Issue a disposable revision with a type error, discovered successfully
    # but rejected by the actual compiler. It never leaves this linked tree.
    bad = tree / "tools/ctest-junit/type_error.go"
    bad.write_text("package main\nvar _ = missingSealedSymbol\n")
    check(["git", "add", bad], tree)
    check(["git", "commit", "-qm", "Disposable compilation rejection"], tree)
    invalid = check(["git", "rev-parse", "HEAD"], tree).decode().strip()
    check([job / "go/bin/go", "build", "-trimpath", "-buildvcs=false", "-mod=readonly",
           "-ldflags", "-X main.revision=" + invalid, "-o", owner, "./ctest-session"],
          tree / "tools", env=env)
    owner.chmod(0o500)
    before = set(job.iterdir())
    check([script, "establish", job, digest(owner)], tree, 70, b"undefined: missingSealedSymbol")
    observe("failed compilation", before == set(job.iterdir()))
    check(["git", "switch", "--detach", REV], tree)
    owner.unlink()
    saved.rename(owner)


def controls(tmp, tree, script, job, sha):
    def denied(label, argv, msg=b"", cwd=tree):
        observe(label, check(argv, cwd, 70, msg) == b"")

    create = [script, "establish", job, sha]
    denied("duplicate job", [script, "bootstrap", REV, ARCHIVE], b"already owned")
    denied("invalid job owner", [script, "establish", job, "0"*64], b"owner identity")
    for rel, label in [("go/bin/go", "driver"), ("go/VERSION", "installation")]:
        path = job / rel
        raw = path.read_bytes()
        path.write_bytes(b"wrong")
        denied("modified " + label, create, b"identity")
        path.write_bytes(raw)

    def establish():
        cap = check(create, tree).decode().split()
        if len(cap) != 2 or digest(job / cap[0] / "receipt") != cap[1]:
            raise RuntimeError("bad capability")
        return cap

    cap = establish()
    base = job / cap[0]
    receipt, worker, lock = [base / name for name in ("receipt", "worker", "lock")]
    run = [script, "run", job, sha, *cap, "--"]
    retire = [script, "retire", job, sha, *cap]
    expected = check([worker, *FILTER], tree)
    observe("valid", check(run + FILTER, tree) == expected, dict(sha256=digest(worker)))
    denied("wrong checkout", run + FILTER, cwd=ROOT)
    denied("unbound root", run + ["--policy", "-root=" + str(ROOT), "--ctest-regex"])
    denied("wrong digest", [*run[:5], "0"*64, "--", *FILTER], b"receipt identity")
    denied("wrong session", [*run[:4], "0"*32, *run[5:], *FILTER])
    for rel, label in [("tools/ctest-junit/selections.json", "embed"),
                       ("tools/go.mod", "module"),
                       ("tools/ctest-junit/policy.go", "same size and mtime"),
                       ("tools/sealed-ctest.sh", "bootstrap"),
                       ("tools/internal/ctestsession/lifetime.go", "launcher source"),
                       ("tests/integration/ctest_selections.py", "cross-language input"),
                       ("tests/integration/lift-inventory.json", "inventory")]:
        path = tree / rel
        raw = path.read_bytes()
        st = path.stat()
        path.write_bytes(b"!" + raw[1:])
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
        denied("changed " + label, run + FILTER, b"inapplicable")
        path.write_bytes(raw)
    directory = tree / "tools/ctest-junit"
    for name, data in [("new.go", "package main\n"), ("new.s", ""), ("default.pgo", "profile"),
                       ("data.txt", "embed"), ("tag.go", "//go:build linux\n\npackage main\n")]:
        path = directory / name
        path.write_text(data)
        denied("added " + name, run + FILTER, b"inapplicable")
        path.unlink()
    source = directory / "policy.go"
    source.rename(tmp / "saved")
    denied("deleted source", run + FILTER)
    source.symlink_to(tmp / "saved")
    denied("source alias", run + FILTER)
    source.unlink()
    (tmp / "saved").rename(directory / "renamed.go")
    denied("renamed source", run + FILTER)
    (directory / "renamed.go").rename(source)
    admin = Path((tree / ".git").read_text().strip().removeprefix("gitdir: "))
    for name in ("HEAD", "locked", "gitdir"):
        path = admin / name
        before = path.read_bytes()
        path.write_bytes(b"ref: refs/heads/main\n")
        denied("changed " + name, run + FILTER)
        path.write_bytes(before)

    raw = receipt.read_bytes()
    record = json.loads(raw)
    receipt.chmod(0o600)
    for label, bad in [
        ("corrupt", b"{"), ("duplicate", b'{"Schema":1,' + raw[1:]),
        ("unknown", b'{"Unexpected":1,' + raw[1:]),
        ("missing", raw.replace(b'"Schema":1,', b"")),
        ("type", raw.replace(b'"Schema":1', b'"Schema":"1"')),
        ("incompatible target", raw.replace(record["Target"].encode(), b"wrong")),
        ("incorrect association", raw.replace(cap[0].encode(), b"1"*32)),
    ]:
        if bad == raw:
            raise ValueError(label)
        receipt.write_bytes(bad)
        denied("receipt " + label, [*run[:5], digest(receipt), "--", *FILTER])
    receipt.write_bytes(raw)
    receipt.chmod(0o400)
    worker.rename(job / "aside")
    denied("incomplete publication", run + FILTER)
    shutil.copy(job / "aside", worker)
    denied("substituted inode", run + FILTER, b"association")
    worker.unlink()
    (job / "aside").rename(worker)
    for path, label in [(worker, "worker"), (job / "owner", "launcher")]:
        data = path.read_bytes()
        path.chmod(0o700)
        path.write_bytes(data + b"!")
        path.chmod(0o500)
        denied("modified " + label, run + FILTER, b"identity")
        path.chmod(0o700)
        path.write_bytes(data)
        path.chmod(0o500)
    worker.chmod(0o400)
    denied("failed exec", run + FILTER, b"permission denied")
    worker.chmod(0o500)
    observe("failed exec unlock", exclusive(lock))
    extra = base / "unrelated"
    extra.write_text("keep")
    denied("foreign cleanup", retire)
    observe("foreign file retained", extra.read_text() == "keep")
    extra.unlink()

    for interrupt in (False, True):
        previous = set(job.iterdir())
        proc = subprocess.Popen(create, cwd=tree, stdout=-1, stderr=-1, start_new_session=True)
        wait_for(lambda: any(job.glob(".stage-*")), proc)
        if interrupt:
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            (directory / "added.go").write_text("package main\n")
        stdout, stderr = proc.communicate(timeout=60)
        if not interrupt:
            (directory / "added.go").unlink()
        ok = proc.returncode == -9 if interrupt else proc.returncode == 70 and b"drift" in stderr
        observe("interrupted construction" if interrupt else "observed build drift",
                ok and not stdout and all(p.name.startswith(".stage-") for p in set(job.iterdir()) - previous))
        if check(run + FILTER, tree) != expected:
            raise RuntimeError("lost prior session")

    # Model a reader queued on the old lock when an exclusive owner withdraws it.
    with lock.open() as fd:
        fcntl.flock(fd, fcntl.LOCK_EX)
        waiter = subprocess.Popen(run + FILTER, cwd=tree, stdout=-1, stderr=-1)
        descriptor_dir = Path(f"/proc/{waiter.pid}/fd")
        wait_for(lambda: any(p.resolve() == lock for p in descriptor_dir.iterdir()), waiter)
        base.rename(job / "withdrawn")
    stdout, stderr = waiter.communicate(timeout=10)
    observe("queued reader rejected", waiter.returncode == 70 and not stdout and b"retired" in stderr)
    (job / "withdrawn").rename(base)
    mutations(tree, tmp, script, job, expected)
    for name in ("go", "cache"):
        shutil.rmtree(job / name)
    env = {"PATH": "/absent", "FORGE_CTEST_JUNIT_GO": "/absent/bin/go", "GOCACHE": "/absent"}
    observe("compiler and cache removed", all(not (job / n).exists() for n in ("go", "cache"))
            and check(run + FILTER, tree, env=env) == expected)
    report = tmp / "bad.xml"
    report.write_bytes(b"<")
    for args, label in [([report], "malformed input"), (["--bad"], "bad arguments")]:
        actual, bare = [subprocess.run(cmd + args, cwd=tree, capture_output=True) for cmd in (run, [worker])]
        observe(label, bare.returncode != 0 and (actual.returncode, actual.stdout, actual.stderr) ==
                (bare.returncode, bare.stdout, bare.stderr) and exclusive(lock))
    readers = [worker_wait(run, tree, worker, tmp / f"fifo{i}") for i in range(2)]
    try:
        observe("shared through exec", not exclusive(lock))
        writer = subprocess.Popen(retire, cwd=tree, stdout=-1, stderr=-1)
        wait_for(lambda: Path(f"/proc/{writer.pid}/exe").resolve() == job / "owner", writer)
        time.sleep(.1)
        observe("retirement blocked", writer.poll() is None)
        readers[0].terminate()
        readers[0].communicate(timeout=5)
        observe("interrupted reader", readers[0].returncode == -signal.SIGTERM and writer.poll() is None)
        with (tmp / "fifo1").open("wb") as f:
            f.write(b"<testsuite/>")
        readers[1].communicate(timeout=5)
        observe("successful reader", readers[1].returncode == 0)
        writer.communicate(timeout=10)
        observe("exclusive retirement", writer.returncode == 0 and not base.exists())
    finally:
        for proc in readers:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    denied("retired capability", run + FILTER)


def main():
    with tempfile.TemporaryDirectory() as name:
        tmp = Path(name).resolve()
        tree = tmp / "linked checkout"
        check(["git", "worktree", "add", "-q", "--detach", tree, REV], ROOT)
        try:
            script = tmp / "trusted.sh"
            shutil.copy(tree / "tools/sealed-ctest.sh", script)
            observe("branch layout rejected",
                    check([script, "bootstrap", REV, ARCHIVE], ROOT, 70, b"detached") == b"")
            observe("incorrect archive", check([script, "bootstrap", REV, script], tree, 70, b"archive identity") == b"")
            root, sha = check([script, "bootstrap", REV, ARCHIVE], tree).decode().splitlines()
            job = Path(root)
            assert job.parent == tmp.parent and job.name.startswith("forge-ctest.")
            try:
                controls(tmp, tree, script, job, sha)
            finally:
                check(["git", "worktree", "unlock", tree], ROOT)
                shutil.rmtree(job)
        finally:
            check(["git", "worktree", "remove", "--force", tree], ROOT)
    print(json.dumps(dict(head=REV, observations=outcomes), indent=2))


if __name__ == "__main__":
    main()
