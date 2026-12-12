"""Research-only native session controls. Run on dedicated clean detached trees."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from stages import WORKER, ROOT, args, current, materialize, env_for, compare, prepare, run

OUT = Path(os.environ["OUT"]).resolve()
ARCHIVE = Path(os.environ["GO_ARCHIVE"]).resolve()


def timed(cmd, root, env=None, payload=None):
    with tempfile.TemporaryFile() as stdin, tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        if payload:
            stdin.write(payload)
            stdin.seek(0)
        start = time.perf_counter_ns()
        with subprocess.Popen(cmd, cwd=root, env=env, stdin=stdin, stdout=stdout, stderr=stderr) as proc:
            _, status, usage = os.wait4(proc.pid, 0)
            ns = time.perf_counter_ns()-start
            proc.returncode = os.waitstatus_to_exitcode(status)
        stdout.seek(0)
        stderr.seek(0)
        return dict(wall_ns=ns, cpu_s=usage.ru_utime+usage.ru_stime, rss_bytes=usage.ru_maxrss), (
            proc.returncode, stdout.read(), stderr.read())


def checked(cmd, root):
    cost, (code, out, err) = timed(cmd, root)
    if code:
        raise RuntimeError((cmd[1], code, err[-1200:]))
    return cost, out.decode().splitlines()


@contextmanager
def job(tree, storage, log):
    rev = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=tree).decode().strip()
    log["revision"] = rev
    entry = storage/"entry"
    entry.write_bytes(subprocess.check_output(["git", "--no-replace-objects", "show",
                                               rev+":tools/sealed-ctest.sh"], cwd=tree))
    entry.chmod(0o500)
    log["bootstrap"], (directory, owner) = checked([entry, "bootstrap", rev, ARCHIVE], tree)
    directory = Path(directory)
    assert directory.parent == Path("/private/tmp") and directory.name.startswith("forge-ctest.")
    log["owner"] = owner
    try:
        yield entry, directory, owner, log
    finally:
        # Never unlock after uncertain retirement or sweep foreign entries.
        expected = {"owner", "tmp", "bootstrap.tar", "metadata", "src", "go", "cache"}
        if not {p.name for p in directory.iterdir()} <= expected or log.get("uncertain"):
            raise RuntimeError(f"inspect reserved job {directory}")
        subprocess.run(["git", "worktree", "unlock", tree], cwd=tree, check=True)
        shutil.rmtree(directory)


@contextmanager
def session(tree, setup, log, remove=False):
    entry, directory, owner, job_log = setup
    log["establish"], (cap,) = checked([entry, "establish", directory, owner], tree)
    sid, digest = cap.split()
    cmd = [entry, "run", directory, owner, sid, digest, "--"]
    path = directory/sid
    try:
        assert current.digest((path/"receipt").read_bytes()) == digest
        log["worker"] = current.digest((path/"worker").read_bytes())
        log["receipt_sha256"] = digest
        if remove:
            for name in ("go", "cache"):
                shutil.rmtree(directory/name)
            assert all(not (directory/name).exists() for name in ("go", "cache"))
            log["compiler_and_cache_removed"] = True
        yield cmd
    finally:
        try:
            log["retire"], _ = checked([entry, "retire", *cmd[2:-1]], tree)
            assert not path.exists()
        except BaseException:
            job_log["uncertain"] = True
            raise


def locked(path):
    with path.open() as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


def wait_for(predicate, proc):
    deadline = time.monotonic()+15
    while not predicate():
        if proc.poll() is not None or time.monotonic() >= deadline:
            raise RuntimeError("stage rendezvous failed")
        time.sleep(.002)


def controls(work, data, cmd):
    area = work/"controls"
    materialize(area/"capture", [data["dev"], data["sanitize"]])
    env = env_for(area, run)
    env.update(PATH="/absent", GOCACHE="/absent", FORGE_CTEST_JUNIT_GO="/absent")
    path = cmd[2]/cmd[4]
    lock = path/"lock"
    native = cmd+args("native", area, run)
    payload = json.dumps([data[k][0] for k in ("dev", "sanitize")]).encode()
    # The caller owns the controlled external stage. The worker waits for
    # its completion on stdin and may not release the tooling lock early.
    child = subprocess.Popen(["/bin/sleep", "30"], stdout=-1)
    proc = subprocess.Popen(native, cwd=WORKER, env=env, stdin=child.stdout, stderr=-1, stdout=-1)
    child.stdout.close()
    try:
        wait_for(lambda: locked(lock), proc)
        time.sleep(.15)
        assert locked(lock) and child.poll() is None
        proc.terminate()
        proc.communicate(timeout=5)
        assert proc.returncode == -signal.SIGTERM and child.poll() is None and not locked(lock)
        assert not (area/"output").exists()
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        child.terminate()
        child.wait(timeout=5)
    assert child.returncode == -signal.SIGTERM
    bad = subprocess.run([cmd[0], "retire", *cmd[2:5], "0"*64], cwd=WORKER, capture_output=True)
    assert bad.returncode == 70 and path.exists()
    refused = subprocess.run([*native, "--root", "/tmp"], cwd=WORKER, capture_output=True)
    assert refused.returncode == 70
    result = subprocess.run(native, cwd=WORKER, env=env, input=payload, capture_output=True, timeout=20)
    assert result.returncode == 0 and result.stdout == b"" and not locked(lock), result
    stages = (area/"output").read_text().splitlines()
    assert stages == ["debug=success","dev_oracles=success","sanitize=success","sanitize_oracles=success"]
    controls = dict(stages=stages, pending_worker_signal=proc.returncode, fixture_signal=child.returncode,
                    retirement_refusal=bad.returncode, override_refusal=refused.returncode)
    for label, target in (("output", "GITHUB_OUTPUT"), ("timing", "FORGE_CI_TIMING_FILE"),
                          ("summary", "GITHUB_STEP_SUMMARY"), ("workers", "CTEST_PARALLEL_LEVEL"),
                          ("stdout", None), ("stderr", None)):
        dest = work/label
        preset = "release" if label=="timing" else "dev"
        materialize(dest/"capture", [data[preset]])
        row = dict(data[preset][0], stdout="controlled output\n")
        environment = env_for(dest, run)
        if target:
            environment[target] = "01" if label=="workers" else str(dest)
        with open(os.devnull,"rb") as readonly:
            p = subprocess.run(cmd+args(preset,dest,run), cwd=WORKER, env=environment,
                               input=json.dumps([row]).encode(), stdout=readonly if label=="stdout" else -1,
                               stderr=readonly if label=="stderr" else -1, timeout=15)
        assert p.returncode == {"summary":1,"workers":2}.get(label,5), (label,p)
        controls[label] = p.returncode
    return controls


def validate(replay):
    log = {}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        data = prepare(work)
        with job(WORKER, work, log) as setup, session(WORKER, setup, log, True) as cmd:
            log["controls"] = controls(work, data, cmd)
            log["corpus"] = compare(work, data, cmd)
            if replay:
                path = OUT/"protected.json"
                subprocess.run([sys.executable, "-B", ROOT/"docs/research/tooling-architecture/tool-r4/corpus.py",
                                path, *cmd], cwd=WORKER, check=True)
                observed = json.loads(path.read_bytes())
                assert observed["results"] == json.loads((OUT/"bare.json").read_bytes())["results"]
                log["admissions"] = len(observed["results"])
                log["summary_failures"] = len(observed["summary_failures"])
    return log


if __name__ == "__main__":
    print("Starting sealed job", WORKER, flush=True)
    log = validate(True)
    (OUT/"stage-session.json").write_text(json.dumps(log, indent=1)+"\n")
    print(log["revision"], log["worker"], len(log["corpus"]))
