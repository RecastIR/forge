"""Native replay of R3 controls on the approved R3 and unified R4 workers.

Derived from tool-r3/controls.py, retaining the original 61 observation names.
Pass an expendable clean detached worktree with a space in its path. The
control owns it exclusively and commits a temporary failing revision there.
"""

import contextlib
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[4]
ARCHIVE, TREE, FIXTURES = (Path(arg).resolve() for arg in sys.argv[1:4])
REV = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=TREE).decode().strip()
HISTORICAL = REV == "20322692aa7d137442bea86fbe41de6f90a723e9"
SCHEMA = 1 if HISTORICAL else 2
DARWIN = sys.platform == "darwin"
WORKER_MAIN = "tools/ctest-junit/main.go"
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


def image(pid):
    if DARWIN:
        buf = ctypes.create_string_buffer(4096)
        if not ctypes.CDLL("/usr/lib/libproc.dylib").proc_pidpath(pid, buf, len(buf)):
            raise FileNotFoundError(pid)
        return Path(os.fsdecode(buf.value))
    return Path(f"/proc/{pid}/exe").resolve()


def holds(pid, path):
    if DARWIN:
        p = subprocess.run(["/usr/sbin/lsof", "-nP", "-a", "-p", str(pid), "-Fn", path],
                           capture_output=True, timeout=5)
        return p.returncode == 0 and os.fsencode("n" + str(path)) in p.stdout.splitlines()
    return any(p.resolve() == path for p in Path(f"/proc/{pid}/fd").iterdir())


def worker_wait(cmd, tree, binary, fifo):
    os.mkfifo(fifo)
    p = subprocess.Popen([*cmd, fifo], cwd=tree, stdout=-1, stderr=-1)
    try:
        wait_for(lambda: image(p.pid) == binary, p)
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


def trace_darwin(cmd, tree, env, worker, lock):
    # Two kernel rendezvous keep short-lived images observable. The owner
    # waits on its real lock. The worker blocks on its normal summary write
    # until the observer drains a prefilled stderr pipe.
    launch = ["/bin/sh", "-c", 'read -r start; exec "$@"', "trace", *cmd]
    read_fd, write_fd = os.pipe()
    with lock.open() as gate, contextlib.closing(select.kqueue()) as queue, \
            os.fdopen(read_fd, "rb") as output, os.fdopen(write_fd, "wb") as destination:
        fcntl.flock(gate, fcntl.LOCK_EX)
        os.set_blocking(write_fd, False)
        count = 0
        try:
            while True:
                count += os.write(write_fd, b"." * 512)
        except BlockingIOError:
            os.set_blocking(write_fd, True)
        proc = subprocess.Popen(launch, cwd=tree, env=env, stdin=-1, stdout=-1, stderr=destination)
        destination.close()
        try:
            mask = select.KQ_NOTE_EXEC | select.KQ_NOTE_FORK | select.KQ_NOTE_EXIT
            event = select.kevent(proc.pid, select.KQ_FILTER_PROC, select.KQ_EV_ADD | select.KQ_EV_CLEAR, mask)
            queue.control([event], 0, 0)
            proc.stdin.write(b"start\n")
            proc.stdin.flush()
            wait_for(lambda: holds(proc.pid, lock), proc)
            entry, = queue.control([], 1, 5)
            owner = image(proc.pid)
            assert owner == worker.parent.parent / "owner" and entry.fflags & select.KQ_NOTE_EXEC
            fcntl.flock(gate, fcntl.LOCK_UN)
            wait_for(lambda: image(proc.pid) == worker, proc)
            execution, = queue.control([], 1, 5)
            observe("protected admission inherits lock", not exclusive(lock))
            assert output.read(count) == b"." * count
            stdout, _ = proc.communicate(timeout=10)
            exit_event, = queue.control([], 1, 5)
            observe("Darwin admission exec trace",
                    execution.fflags == select.KQ_NOTE_EXEC and exit_event.fflags == select.KQ_NOTE_EXIT,
                    dict(images=[owner.name, worker.name], shell_events=hex(entry.fflags),
                         worker_events=hex(execution.fflags), exit_events=hex(exit_event.fflags)))
            return proc.returncode, stdout, output.read()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()


def admission(preset):
    source = FIXTURES / preset
    return ["--admit", "--preset", preset, "--run-id", (source / "run").read_text().strip(),
            "--inventory", source / "inventory.json", "--", source / "required-tests.xml"]


def after_removal(run, tree, env, worker, lock, tmp):
    for preset in ("dev", "sanitize", "release"):
        args = admission(preset)
        expected = (0, b"", (FIXTURES / preset / "stderr").read_bytes())
        if DARWIN and preset == "dev":
            observed = trace_darwin(run + args, tree, env, worker, lock)
        else:
            p = subprocess.run(run + args, cwd=tree, env=env, capture_output=True, timeout=10)
            observed = (p.returncode, p.stdout, p.stderr)
        observe("compiler-free admission " + preset, observed == expected and exclusive(lock),
                dict(report=digest(args[8]), inventory=digest(args[6]),
                     status=observed[0], stdout=observed[1].decode(), stderr=observed[2].decode()))
    for label in ("wrong run", "missing inventory"):
        args = admission("dev")
        if label == "wrong run":
            args[4] = "wrong"
        else:
            shutil.copy(args[8], tmp / "required-tests.xml")
            args[6], args[8] = tmp / "inventory.json", tmp / "required-tests.xml"
        reference = subprocess.run([sys.executable, "-B", "tools/native_oracles.py", "--preset", "dev", args[8]],
                                   cwd=tree, env=env | {"FORGE_TEST_RUN_ID": args[4]}, capture_output=True, timeout=10)
        actual = subprocess.run(run + args, cwd=tree, env=env, capture_output=True, timeout=10)
        observe("admission propagation " + label, reference.returncode == 1 and
                (actual.returncode, actual.stdout, actual.stderr) ==
                (reference.returncode, reference.stdout, reference.stderr) and exclusive(lock))


def dependency_controls(tree, job, create, run, denied, record):
    prefix = "tools/vendor/github.com/go-xml-experiment/xml/"
    contract = "docs/research/tooling-architecture/tool-r2/contract.json"
    ref = json.loads((tree / contract).read_bytes())
    policy = "5bb3ea884a6e20295ceacd4d89c17eae0299d6500446c75354186151c04b6465"
    deps = {n: h for n, h in ref["files"].items() if n.startswith("tools/vendor/")}
    actual = {n: h for n, h in record["Source"]["Sources"].items() if n.startswith("tools/vendor/") and h}
    expected = {name: [item["directory"] + "/" + path for path in item["selected"]["GoFiles"]]
                for name, item in ref["targets"][record["Target"]]["discovery"]["packages"].items()
                if name.startswith("github.com/go-xml-experiment/xml/")}
    linked = ref["module"]["path"] + "@" + ref["module"]["version"]
    compiled = record["Compilation"]["Packages"]
    local = {"ctest-junit", "internal/ctestreport", "internal/ctestinput", "internal/ctestadmission"}
    if os.getenv("R5_STAGE") == "1":
        local.update(("internal/cteststage", "internal/ctestpublish"))
    packages = set(expected) | {"github.com/RecastIR/forge/tools/" + name for name in local}
    observe("combined dependency contract",
            record["ReviewSHA"] == digest(tree / contract) == policy and record["Worker"]["LinkedModule"] == linked
            and actual == deps and record["Flags"] == ref["flags"] and record["Owner"]["LinkedModule"] == ""
            and all(compiled[n] == files for n, files in expected.items())
            and set(compiled) == packages and len(record["Bootstrap"]["Packages"]) == 2,
            {k: record[k] for k in ("ReviewSHA", "BootstrapModuleSHA", "Target", "Flags",
                                     "BootstrapFlags", "Bootstrap", "Compilation")})
    staged = job / "src/tools"
    observe("isolated bootstrap", not (staged / "vendor").exists() and not (staged / "go.sum").exists()
            and digest(staged / "go.mod") == record["BootstrapModuleSHA"])
    for name in ("go.sum", "vendor"):
        path = staged / name
        try:
            path.write_bytes(b"unexpected")
            denied("bootstrap rejects " + name, create, b"bootstrap inputs")
        finally:
            path.unlink()
    for field in ("--root", "--process-inventory", "--lift-inventory"):
        denied("admission rejects " + field, run + admission("dev") + [field, str(ROOT)], b"inapplicable")

    # R2's twelve dependency cases, plus the combined closure and process
    # inventory. Each invocation uses the actual retained capability.
    for action, name in (
        ("change", "tools/go.mod"), ("change", "tools/go.sum"), ("change", "tools/vendor/modules.txt"),
        ("change", prefix + "LICENSE"), ("change", prefix + "xmltext/decoder.go"),
        ("change", "tools/internal/ctestreport/profile.go"), ("change", "tools/ctest-junit/selections.json"),
        ("remove", WORKER_MAIN), ("add", "tools/ctest-junit/default.pgo"),
        ("add", prefix + "xmltext/extra.s"), ("add", "tools/internal/ctestreport/extra.go"),
        ("link", "tools/internal/ctestreport/alias.go"), ("change", contract),
        ("change", "tests/integration/process-inventory.json"),
        ("activate", prefix + "xmltext/kernel_simd_arm64.go"),
        ("add", prefix + "new/package.go"), ("remove", prefix + "internal/xmlopts/opts.go"),
    ):
        path = tree / name
        original = path.read_bytes() if path.exists() else None
        created = not path.parent.exists()
        try:
            if created:
                path.parent.mkdir()
            if action == "link":
                path.symlink_to("parse.go")
            elif action == "remove":
                path.unlink()
            elif action == "activate":
                data = original.replace(b"goexperiment.simd && arm64 && go1.27", b"arm64")
                assert data != original
                path.write_bytes(data)
            else:
                path.write_bytes((original or b"") + b"\n")
            denied("dependency " + action + " " + name, run + admission("dev"), b"inapplicable")
        finally:
            if original is None:
                path.unlink()
            else:
                path.write_bytes(original)
            if created:
                path.parent.rmdir()


def mutations(tree, tmp, script, job, expected):
    # Compile each omission into its own owner. Use a fresh, independently
    # retained launcher hash and a new successful publication for each.
    owner = job / "owner"
    saved = job / "original"
    owner.rename(saved)
    staged = job / "src/tools"
    original = staged / "internal/ctestsession/lifetime.go"
    env = os.environ | {"CGO_ENABLED": "0", "GOCACHE": str(job / "cache"), "GOTOOLCHAIN": "local",
                        "GOWORK": "off", "GOENV": "off", "GOPROXY": "off", "GOSUMDB": "off",
                        "GOPATH": "/dev/null", "GOMODCACHE": "/dev/null", "GOFLAGS": ""}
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
               "-mod=readonly", "-pgo=off", "-ldflags", "-X main.revision=" + REV, "-o", owner, "./ctest-session"],
              staged, env=env)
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
           "-mod=readonly", "-pgo=off", "-ldflags", "-X main.revision=" + REV, "-o", owner, "./ctest-session"],
          staged, env=env)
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
    check([job / "go/bin/go", "build", "-trimpath", "-buildvcs=false", "-mod=readonly", "-pgo=off",
           "-ldflags", "-X main.revision=" + invalid, "-o", owner, "./ctest-session"],
          staged, env=env)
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
    expected = check([sys.executable, "-B", "tools/native_oracles.py", *FILTER[1:]], tree)
    observe("valid", check(run + FILTER, tree) == expected, dict(sha256=digest(worker)))
    denied("wrong checkout", run + FILTER, cwd=ROOT)
    denied("unbound root", run + ["--policy", "-root=" + str(ROOT), "--ctest-regex"])
    denied("wrong digest", [*run[:5], "0"*64, "--", *FILTER], b"receipt identity")
    denied("wrong session", [*run[:4], "0"*32, *run[5:], *FILTER])
    for rel, label in [("tools/ctest-junit/selections.json", "embed"),
                       ("tools/go.mod", "module"),
                       (WORKER_MAIN, "same size and mtime"),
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
    source = tree / WORKER_MAIN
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
    if not HISTORICAL:
        dependency_controls(tree, job, create, run, denied, record)
    schema = f'"Schema":{SCHEMA}'.encode()
    receipt.chmod(0o600)
    if not HISTORICAL:
        for label, value in [
            ("linked module", record["Worker"]["LinkedModule"]),
            ("policy", record["ReviewSHA"]),
            ("bootstrap module", record["BootstrapModuleSHA"]),
            ("worker build mode", "-mod=vendor"),
        ]:
            bad = raw.replace(value.encode(), b"wrong", 1)
            assert bad != raw
            receipt.write_bytes(bad)
            denied("receipt " + label, [*run[:5], digest(receipt), "--", *FILTER])
    for label, bad in [
        ("corrupt", b"{"), ("duplicate", b'{' + schema + b',' + raw[1:]),
        ("unknown", b'{"Unexpected":1,' + raw[1:]),
        ("missing", raw.replace(schema+b",", b"")),
        ("type", raw.replace(schema, b'"Schema":"1"')),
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
        wait_for(lambda: holds(waiter.pid, lock), waiter)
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
    if not HISTORICAL:
        after_removal(run, tree, env, worker, lock, tmp)
    report = tmp / "bad.xml"
    report.write_bytes(b"<")
    for args, label, status in [([report], "malformed input", 4), (["--bad"], "bad arguments", 2)]:
        actual, bare = [subprocess.run(cmd + args, cwd=tree, capture_output=True) for cmd in (run, [worker])]
        observe(label, bare.returncode == status and (actual.returncode, actual.stdout, actual.stderr) ==
                (bare.returncode, bare.stdout, bare.stderr) and exclusive(lock))
    readers = [worker_wait(run, tree, worker, tmp / f"fifo{i}") for i in range(2)]
    try:
        observe("shared through exec", not exclusive(lock))
        writer = subprocess.Popen(retire, cwd=tree, stdout=-1, stderr=-1)
        wait_for(lambda: image(writer.pid) == job / "owner", writer)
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
    if (TREE == ROOT or " " not in str(TREE) or not (TREE / ".git").is_file()
            or check(["git", "status", "--porcelain", "--ignored"], TREE)
            or subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], cwd=TREE).returncode != 1):
        raise ValueError("provide a distinct, clean, detached disposable linked checkout with a space")
    with tempfile.TemporaryDirectory() as name:
        tmp = Path(name).resolve()
        script = tmp / "trusted.sh"
        script.write_bytes(check(["git", "--no-replace-objects", "show", REV + ":tools/sealed-ctest.sh"], TREE))
        script.chmod(0o500)
        observe("branch layout rejected",
                check([script, "bootstrap", REV, ARCHIVE], ROOT, 70, b"detached") == b"")
        observe("incorrect archive", check([script, "bootstrap", REV, script], TREE, 70, b"archive identity") == b"")
        if DARWIN and not HISTORICAL and platform.machine() == "arm64" and os.getenv("R4_TEST_ROSETTA") == "1":
            translated = ["/usr/bin/arch", "-x86_64"]
            observe("Rosetta rejected",
                    check([*translated, "/usr/sbin/sysctl", "-in", "sysctl.proc_translated"], TREE) == b"1\n"
                    and check([*translated, "/bin/sh", script, "bootstrap", REV, ARCHIVE],
                              TREE, 70, b"Rosetta") == b"")
        root, sha = check([script, "bootstrap", REV, ARCHIVE], TREE).decode().splitlines()
        job = Path(root)
        assert job.parent == Path("/tmp").resolve() and job.name.startswith("forge-ctest.")
        try:
            controls(tmp, TREE, script, job, sha)
        finally:
            check(["git", "worktree", "unlock", TREE], ROOT)
            shutil.rmtree(job)
    required = json.loads((Path(__file__).resolve().parent.parent / "tool-r3/controls.json").read_bytes())["observations"]
    if len(required) != 61 or not required.keys() <= outcomes.keys():
        raise RuntimeError("incomplete R3 replay")
    print(json.dumps(dict(head=REV, host=platform.system() + "/" + platform.machine(), observations=outcomes), indent=2))


if __name__ == "__main__":
    main()
