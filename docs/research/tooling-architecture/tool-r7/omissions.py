"""Independent R7 omission probes on synthetic Dev jobs only. Never patch the checkout."""
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

import lab
import controls
from live_corpus import excluded, names, output, write


# Use the R6 overlay compiler and the same rendezvous hooks on both sides.
# Each change is confined to a private binary. The retry always uses the intact one.
OMISSIONS = {
    "reopened-directory": (
        "live", "a.lock, a.state, err = receive(m.link)",
        """a.lock, a.state, err = receive(m.link)
        if err == nil {
            a.lock.Close()
            a.lock, err = os.Open(a.dir)
        }""",
    ),
    "unbound-generated": (
        "live_process", "if err != nil || hash != a.record.GeneratedSHA {",
        "if err != nil || (false && hash != a.record.GeneratedSHA) {",
    ),
    "stale-configuration": (
        "live", "r.Make = m.outcome",
        """r.Make = m.outcome
        if a.live.Fixture && a.lock == nil && r.Make.status() != 0 {
            a.state.Environment = a.env
            delete(a.state.Environment, "FORGE_LIVE_HANDOFF")
            args := slices.Clone(a.execution)
            args[len(args)-1] = a.dir+"/stale-run.xml"
            err = errors.Join(err, a.invoke(ctx, o, &r.Execution, args, o.Stdout))
        }""",
    ),
    "lost-quarantine": (
        "live", "if e == nil && a.lock != nil && !r.Quarantined {",
        "if e == nil && a.lock != nil {",
    ),
    "incumbent-fallback": (
        "live", "result = o.liveOutcome(ctx, &a, &pub, start, err)",
        """result = o.liveOutcome(ctx, &a, &pub, start, err)
        if l.Fixture && result.Oracle != nil && *result.Oracle != 0 {
            python := a.state.Interpreter
            argv := []string{python,"-B","tools/native_oracles.py","--preset",p.Gate,p.dir+"/required-tests.xml"}
            process, e := os.StartProcess(python, argv, &os.ProcAttr{
                Dir:l.Source, Env:environment(a.state.Environment), Files:[]*os.File{os.Stdin,os.Stdout,os.Stderr},
            })
            if e != nil {panic(e)}
            state,e := process.Wait()
            if e != nil {panic(e)}
            result.Status = state.ExitCode()
        }""",
    ),
}


def fingerprint(build):
    return {str(p.relative_to(build)): (p.stat().st_ino, p.stat().st_size, p.stat().st_mtime_ns)
            for p in build.rglob("*")}


def contention(area, worker, intact, phase):
    probes = {}

    def compete(proc, job, work, build):
        assert (build / ".ctest-unsettled").is_file()
        before = fingerprint(build)
        held = excluded(build)
        # Independent file description, competing managed job, and ordinary
        # Make all reach this same configuration while its owner is paused.
        other = job.parent / "other"
        code, row = lab.run([intact], work, other)
        assert code and not row and not output(other) and ".ctest-unsettled" in (other / "stderr").read_text()
        ordinary = subprocess.run(["make", "configure", "PRESET=dev"], env=work[2], cwd=work[0],
                                  capture_output=True, timeout=10)
        assert ordinary.returncode and b"Managed or unsettled build" in ordinary.stderr, ordinary.stderr
        assert proc.poll() is None and fingerprint(build) == before and excluded(build) == held
        probes.update(excluded=held, competitor=code, ordinary=ordinary.returncode, unchanged=True,
                      published_at_pause=output(job))

    row = controls.observed(area, worker, phase, phase, compete)
    assert phase in row["trace"] and row["status"] == 0 and row["tests"] == 89, row
    assert row["output"] == ["debug=success", "dev_oracles=success"]
    assert not excluded(area / phase / "build µ/dev")
    return row | probes


def generated(area, worker):
    witness = {}

    def instrument(work, build):
        source = work[0] / "tests/fixtures/generate.py"
        source.write_text(controls.once(source.read_text(), 'if name == "fixtures":',
                                        '''if name == "fixtures":
        if os.environ.get("R7_CHANGED") == "1":
            (build / "observed-drift").touch()'''))

    def substitute(proc, job, work, build):
        assert excluded(build)
        path = build / "tests/CTestTestfile.cmake"
        witness["before"] = lab.digest(path)
        with path.open("a") as f:
            f.write('\nset_tests_properties(fixtures PROPERTIES ENVIRONMENT "R7_CHANGED=1")\n')
        witness["after"] = lab.digest(path)
        assert witness["before"] != witness["after"]

    row = controls.observed(area, worker, "graph", "between", substitute, change=instrument)
    assert row["inventory"] and "between" in row["trace"]
    return row | witness | dict(consumed=(area / "graph/build µ/dev/observed-drift").exists())


def stale(area, worker, intact):
    work = lab.create(area, ["dev"])
    build = work[1] / "dev"
    code, first = lab.run([intact], work, area / "first")
    assert code == 0 and first["Oracle"] == 0 and len(names(build)) == 89
    kept = ["tests/CTestTestfile.cmake", "inventory.json", "required-tests.xml"]
    before = {name: lab.digest(build / name) for name in kept}
    with (work[0] / "CMakeLists.txt").open("a") as f:
        f.write('\nmessage(FATAL_ERROR "R7 controlled configure failure")\n')
    job = area / "second"
    code, row = lab.run([worker], work, job)
    assert code and row["Make"]["Exit"] == 2 and "R7 controlled configure failure" in (job / "stderr").read_text()
    assert not row["Owner"] and not row["Registration"]["PID"] and not row["BuildNS"]
    assert row["Quarantined"] and (build / ".ctest-unsettled").is_file()
    assert before == {name: lab.digest(build / name) for name in kept}
    assert first["RunID"] != row["RunID"]
    return dict(make=row["Make"]["Exit"], status=code, prior_preserved=before, output=output(job),
                execution=row["Execution"]["Exit"], new_tests=len(names(build)) - 89,
                stale_report=(build / "stale-run.xml").is_file(),
                ran_setup=(build / "fixtures/Debug/setup").read_text() == row["RunID"])


def quarantine(area, worker, intact):
    work = lab.create(area, ["dev"])
    build = work[1] / "dev"
    lab.fixtures.variant(work[0], "reject")
    code, row = lab.run([worker], work, area / "failed")
    assert row["Execution"]["Exit"] == 0 and row["Oracle"] == code == 1 and len(names(build)) == 89
    assert not excluded(build)
    marker = (build / ".ctest-unsettled").exists()
    before = fingerprint(build)
    retry = area / "retry"
    second, again = lab.run([intact], work, retry)
    if not again:
        assert second and ".ctest-unsettled" in (retry / "stderr").read_text()
        assert before == fingerprint(build)
    else:
        assert again["Execution"]["Exit"] == 0 and again["Oracle"] == second == 1
        assert again["RunID"] != row["RunID"]
    return dict(status=code, claimed=marker, reported=row["Quarantined"], retry=second,
                retry_tests=len(names(build)) - 89, retry_output=output(retry))


def fallback(area, worker):
    # Both implementations reject this report. Count the independent observer's
    # actual summary and diagnostic writes, even when exit status is unchanged.
    row = controls.observed(area, worker, "fallback", "", variant="reject")
    assert row["child"] == row["make"] == 0 and row["oracle"] == row["status"] == 1
    assert row["parses"] == 1 and row["output"] == ["debug=success", "dev_oracles=failure"]
    job = area / "fallback/run"
    return row | dict(notes=(job / "summary").read_text().count("- Native CTest incomplete."),
                      diagnostics=(job / "stderr").read_text().count("Required CTest oracles did not pass exactly once: guest_process"))


def descriptors(area, worker):
    # Keep a real CTest and its fixture child alive while checking numeric
    # descriptors. Exclude cwd and memory mappings from the directory test.
    work = lab.create(area, ["dev"])
    build = work[1] / "dev"
    lab.fixtures.variant(work[0], "block")
    controls.barrier(work, build)
    job = area / "run"
    args, data = lab.request(work, job, "dev")
    proc = lab.launch([worker], job, args, data, env=os.environ | dict(PROBE_DIR=str(job)))
    try:
        child = build / "child.pid"
        lab.wait_for(lambda: child.exists() and child.stat().st_size, proc)
        pids = dict(worker=proc.pid, workflow=int((job / "owner").read_text()),
                    ctest=int((job / "ctest").read_text()), fixture=int(child.read_text()))
        listing = subprocess.check_output(["/usr/sbin/lsof", "-nP", "-a", "-p", ",".join(map(str, pids.values())),
                                           "-Fpfnti"], text=True, timeout=10)
        tables = {}
        for line in listing.splitlines():
            if line.startswith("p"):
                table = tables[int(line[1:])] = []
            elif line.startswith("f"):
                entry = {}
                if line[1:].isdigit():
                    table.append(entry)
            elif line.startswith(("n", "t", "i")):
                entry[line[0]] = line[1:]
        counts = {}
        for role, pid in pids.items():
            records = tables[pid]
            assert records and any(d.get("t") for d in records), (role, records)
            dirs = sum(d.get("t") == "DIR" and
                       (d.get("n") == str(build) or d.get("i") == str(build.stat().st_ino)) for d in records)
            sockets = sum(d.get("t", "").lower() == "unix" for d in records)
            counts[role] = dict(directory=dirs, unix_sockets=sockets)
            assert dirs == int(role in ("workflow", "worker")), (role, counts)
            assert (sockets > 0) == (role in ("workflow", "worker")), (role, counts)
        assert excluded(build) and not (build / "child-settled").exists()
    finally:
        (build / "finish-child").touch()
        status = proc.wait(timeout=90)
    assert status == 0 and len(names(build)) == 89 and (build / "child-settled").exists()
    return counts


def exercise(area, name, worker, intact):
    area.mkdir(parents=True)
    if name == "reopened-directory":
        return contention(area, worker, intact, "after-make")
    if name == "unbound-generated":
        return generated(area, worker)
    if name == "stale-configuration":
        return stale(area, worker, intact)
    if name == "lost-quarantine":
        return quarantine(area, worker, intact)
    assert name == "incumbent-fallback"
    return fallback(area, worker)


def detected(name, good, bad):
    if name == "reopened-directory":
        return good["excluded"] and not bad["excluded"]
    if name == "unbound-generated":
        return (good["failure"] == "changed generated CTest registration" and good["quarantined"]
                and good["tests"] == 0 and not good["consumed"] and bad["tests"] == 89
                and bad["consumed"] and bad["status"] == 0)
    if name == "stale-configuration":
        return (good["new_tests"] == 0 and good["execution"] is None and not good["stale_report"]
                and not good["ran_setup"] and bad["new_tests"] == 89 and bad["execution"] == 0
                and bad["stale_report"] and bad["ran_setup"])
    if name == "lost-quarantine":
        return good["claimed"] and good["retry_tests"] == 0 and not bad["claimed"] and bad["retry_tests"] == 89
    return good["notes"] == good["diagnostics"] == 1 and bad["notes"] == bad["diagnostics"] == 2


def campaign(area):
    bins = area / "bins"
    bins.mkdir()
    intact = controls.compile_probe(bins, "intact")
    ledger = dict(tested=lab.revision(lab.TREE), instrumented=lab.digest(intact), omissions={}, contention={})

    def save(label):
        write("r7-omissions", ledger)
        print(label, flush=True)

    for name, change in OMISSIONS.items():
        with patch.dict(controls.MUTANTS, {name: change}):
            mutant = controls.compile_probe(bins, name)
        assert lab.digest(mutant) != ledger["instrumented"]
        good = exercise(area / name / "original", name, intact, intact)
        bad = exercise(area / name / "mutant", name, mutant, intact)
        ledger["omissions"][name] = dict(original=good, changed=bad, binary=lab.digest(mutant),
                                         detected=detected(name, good, bad))
        save(name)
        assert ledger["omissions"][name]["detected"], (name, good, bad)
    for phase in ("before-ack", "admission", "publication"):
        row = contention(area / "holds", intact, intact, phase)
        ledger["contention"][phase] = row
        save(phase)
        assert row["excluded"], row
    ledger["descriptors"] = descriptors(area / "descriptors", intact)
    save("descriptors")


if __name__ == "__main__":
    assert __debug__ and lab.revision(lab.TREE) == os.environ["WORKER_REV"]
    assert lab.revision(lab.MAIN) == "c2d0bf92e0e98f3f2ac95ba9e53e7fa93e548fc6"
    folder = Path(tempfile.mkdtemp(prefix="omission-r7-", dir=lab.OUT))
    print(folder, flush=True)
    campaign(folder)
