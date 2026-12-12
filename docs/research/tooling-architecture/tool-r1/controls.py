"""Independent executable, lifetime and omission controls on disposable copies."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from xml.etree import ElementTree as ET
from inputs import C, cases, python, current, results
from build import publish, owner, snapshot
from stage import admission, replace
from check import compare


def lifecycle(tmp, original):
    launched, _ = publish(tmp, Path(os.environ["GOCACHE"]), "xmltext")
    launcher, session, wanted = launched
    args = ["--policy", "--suite", "release", "--ctest-regex"]
    expected = subprocess.check_output([session / "worker", *args])
    record = session / "receipt"
    data = record.read_bytes()
    out = {}

    def run(label, status, digest=wanted):
        result = subprocess.run([launcher, session, digest, *args], capture_output=True, timeout=10,
                                env={"PATH": "/absent", "FORGE_CTEST_JUNIT_GO": "/absent/go"})
        current.same((result.returncode, result.stdout), (status, expected if status == 0 else b""))
        out[label] = [status, result.stderr.decode().strip()]

    run("no tools on PATH", 0)
    run("incorrect expected digest", 70, "0"*64)
    record.chmod(0o600)
    record.write_bytes(b"{")
    run("incomplete publication", 70)
    run("malformed trusted receipt", 70, owner.sha256(record))
    record.write_bytes(data)
    worker = session / "worker"
    saved = session / "saved"
    worker.rename(saved)
    run("missing artifact", 70)
    worker.write_bytes(saved.read_bytes()+b"!")
    worker.chmod(0o500)
    run("substituted executable", 70)
    saved.replace(worker)
    # Supplement a legitimate test receipt with an owned, disposable source
    # directory, exercising the real scanner without changing either worktree.
    field = json.loads(data)
    extra = tmp / "inputs"
    extra.mkdir()
    src = extra / "policy.go"
    src.write_text("before")
    field["Directories"].append(str(extra))
    field["Sources"].update(snapshot([extra], []))
    record.write_bytes(owner.encoded(field))
    digest = owner.sha256(record)
    run("additional source baseline", 0, digest)
    src.write_text("change")
    run("same size source changed", 70, digest)
    src.write_text("before")
    (extra / "probe.s").touch()
    run("new assembly", 70, digest)
    (extra / "probe.s").unlink()
    src.unlink()
    run("deleted source", 70, digest)
    src.symlink_to(worker)
    run("alias", 70, digest)
    src.unlink()
    src.write_text("before")
    for name in ("Inode", "Target", "Version"):
        value = field[name]
        field[name] = 0 if name == "Inode" else "different"
        record.write_bytes(owner.encoded(field))
        run("changed "+name, 70, owner.sha256(record))
        field[name] = value
    head, = [k for k in field["Sources"] if k.endswith("/HEAD")]
    field["Sources"][head] = hashlib.sha256(b"other revision\n").hexdigest()
    record.write_bytes(owner.encoded(field))
    run("changed revision", 70, owner.sha256(record))
    record.write_bytes(data)
    # A FIFO blocks the real worker after exec. Verify a writer cannot
    # acquire while the worker is blocked, then terminate and reacquire.
    fifo = tmp / "waiting.xml"
    os.mkfifo(fifo)
    with (session / "lock").open() as lock:
        with subprocess.Popen([*launched, "admit", C, "dev", fifo, "1"]) as proc:
            try:
                deadline = time.monotonic()+5
                while Path(f"/proc/{proc.pid}/exe").resolve() != worker:
                    if time.monotonic() > deadline or proc.poll() is not None:
                        raise RuntimeError("worker did not take ownership")
                    time.sleep(.005)
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    out["writer excluded through exec"] = True
                else:
                    raise RuntimeError("lost lock")
            finally:
                proc.kill()
                proc.wait(timeout=5)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        out["writer reacquired after interruption"] = True
    compare(tmp, launched, *original)
    return out


def extra_cases(tmp, original):
    row, path = original
    for name in ("method", "terminal", "lift", "fixture", "artifact"):
        doc = ET.parse(path)
        stream = current.testcase(doc, "guest_process").find("system-out")
        inventory = json.loads(path.with_name("inventory.json").read_bytes())
        if name in ("method", "terminal"):
            target = "passed" if name == "method" else "complete"
            lines = stream.text.splitlines(keepends=True)
            for i, line in enumerate(lines):
                if line.startswith("process record "):
                    fields = json.loads(line.removeprefix("process record "))
                    if fields[0] == target:
                        fields[0] = "omitted"
                        lines[i] = "process record " + json.dumps(fields) + "\n"
                        break
            else:
                raise ValueError(target)
            stream.text = "".join(lines)
        if name == "lift":
            current.testcase(doc, "lift_general").find("system-out").text = ""
        if name == "fixture":
            next(r for r in inventory["tests"] if r["name"] == "fixtures")["command"][4] = "--unknown"
        if name == "artifact":
            current.edit_receipt(current.testcase(doc, "guest_process"), artifact="bad")
        folder = tmp / name
        folder.mkdir()
        changed = folder / path.name
        doc.write(changed)
        (folder / "inventory.json").write_text(json.dumps(inventory))
        result = subprocess.run(python("dev", changed), capture_output=True)
        current.same((name, result.returncode, result.stdout), (name, 1, b""))
        yield (row | dict(case=name, python_exit=1, python_stderr=result.stderr.decode(),
                          xml_sha256=owner.sha256(changed), inventory_sha256=owner.sha256(folder / "inventory.json"))), changed


# Each source mutation has an independent witness. Compile one omission at
# a time and require the unmodified gate to reject the exact same bytes.
MUTANTS = [
 ("process", "len(t.Out) != 1", "len(t.Out) < 1", "second_stdout"),
 ("process", "len(t.Err) > 1", "false", "second_stderr"),
 ("process", '!strings.HasSuffix(t.Out[0], "\\n")', "false", "receipt_tail"),
 ("process", "seconds > watchdog[i]", "false", "managed_watchdog"),
 ("process", "(a.End <= b.Start || b.End <= a.Start)", "true", "overlap"),
 ("process", "r.End <= r.Start", "false", "interval"),
 ("process", "if fingerprint(rows[j+1])", "if false && fingerprint(rows[j+1])", "method"),
 ("process", "fingerprint(last[:3]) !=", "false && fingerprint(last[:3]) !=", "terminal"),
 ("process", "!digestPattern.MatchString(r.Artifact)", "false", "artifact"),
 ("config", '!singleton(p["RESOURCE_LOCK"], "guest_process")', "false", "configured_lock"),
 ("config", "!slices.Equal(setup[4:], tools)", "false && !slices.Equal(setup[4:], tools)", "fixture"),
 ("admit", "r.Command != commands[name]", "false && r.Command != commands[name]", "wrong_command"),
 ("admit", 'strings.Join(chunks, "")', 'strings.Join(chunks, "|")', "split_truncation"),
 ("admit", 'if t.executionProblem() != ""', 'if false && t.executionProblem() != ""', "nonmandatory_failure"),
 ("admit", "if len(cases) != len(expected) || !complete", "if false && (len(cases) != len(expected) || !complete)", "nonmandatory_duplicate"),
 ("policy", "t.SystemOut == nil || validateLift(name, inventory[name], *t.SystemOut) != nil",
  "false && (t.SystemOut == nil || validateLift(name, inventory[name], *t.SystemOut) != nil)", "lift"),
]


def mutants(tmp, prepared):
    src = tmp / "mutant"
    admission(C, src, "xmltext")
    binary = tmp / "testworker"

    def compile_one():
        subprocess.run(["go", "build", "-mod=readonly", "-buildvcs=false", "-o", binary, "."],
                       cwd=src, check=True, env=os.environ | {"CGO_ENABLED": "0"})

    compile_one()
    inputs = {r["case"]: (r, p) for r, p in prepared if r["preset"] == "dev"}
    inputs.update({r["case"]: (r, p) for r, p in extra_cases(tmp, prepared[0])})
    for _, _, _, name in MUTANTS:
        compare(tmp, [binary], *inputs[name])
    observed = {}
    for file, before, after, name in MUTANTS:
        path = src / (file+".go")
        saved = path.read_bytes()
        replace(path, before, after)
        compile_one()
        path.write_bytes(saved)
        row, report = inputs[name]
        proc = subprocess.run([binary, "admit", C, "dev", report, "1"], capture_output=True, timeout=10)
        current.same((name, proc.returncode, proc.stdout), (name, 0, b""))
        observed[name] = dict(original=1, mutant=0, binary=owner.sha256(binary),
                              xml=row["xml_sha256"], inventory=row["inventory_sha256"])
    return observed


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as base:
        tmp = Path(base)
        prepared = list(cases(tmp))
        record = dict(lifecycle=lifecycle(tmp, prepared[0]), omissions=mutants(tmp, prepared))
        (results / "controls.json").write_text(json.dumps(record, indent=1)+"\n")
        print(len(record["lifecycle"]), "lifetime controls,", len(record["omissions"]), "compiled omissions")
