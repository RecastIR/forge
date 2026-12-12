"""Compile private probes and one omission at a time. Never edit the sealed tree."""

from contextlib import closing
import json
import os
from pathlib import Path
import select
import shutil
import signal
import subprocess
import sys
import tempfile

from lab import OUT, TREE, create, digest, fixtures, launch, read, request, run, wait_for
from live_corpus import excluded, names, output, write

# Inert in the unmodified worker. Rendezvous before or inside the named phase.
PROBE = r"""
func checkpoint(label string) {
    dir:=os.Getenv("PROBE_DIR")
    if dir==""{return}
    f,err:=os.OpenFile(dir+"/trace",os.O_APPEND|os.O_WRONLY|os.O_CREATE,0600)
    if err!=nil{panic(err)}
    fmt.Fprintln(f,label)
    f.Close()
    if label!=os.Getenv("STOP_AT"){return}
    for i:=0;i<45000;i++ {
        if _,err:=os.Stat(dir+"/go");err==nil{return}
        time.Sleep(time.Millisecond)
    }
    panic("rendezvous timeout")
}
"""

MUTANTS = {
    "skip-preflight": ("live", "err = a.preflight(child, o)", "err = nil"),
    "execute-invalid": ("live", "if err == nil {\n\t\t\terr = a.execute", "if true {\n\t\t\terr = a.execute"),
    "postflight": (
        "live_process",
        "return a.inventory.verify()",
        """
        if a.record.Execution.Exit!=nil{
            a.inventory,_=bindFile(a.dir+"/inventory.json",ctestadmission.MaxConfiguredBytes)
            a.record.PreflightSHA=a.inventory.digest
        }
        return a.inventory.verify()""",
    ),
    "old-report": (
        "live_process",
        'if err := prepare(a.dir+"/"+file, archive); err != nil {',
        'if file=="required-tests.xml" {continue}; if err := prepare(a.dir+"/"+file, archive); err != nil {',
    ),
    "lose-status": ("live", "status = *r.Execution.Exit", "status = 0"),
    "bypass-admission": (
        "run",
        "out := o.Selection.AdmitBound(ctx, req, binding)",
        '_,_=req,binding; out:=ctestadmission.Outcome{Note:"omitted"}',
    ),
    "early-success": (
        "live",
        "err := a.run(ctx, o)",
        "pub.record(nameForProbe(p.Gate),start,0); err := a.run(ctx, o)",
    ),
    "unlock": (
        "live_process",
        "return proc.wait(cmd)",
        """
        if proc==&a.record.Execution {syscall.Flock(int(a.lock.Fd()),syscall.LOCK_UN)}
        return proc.wait(cmd)""",
    ),
}


def once(src, before, after):
    assert src.count(before) == 1, before
    return src.replace(before, after)


def compile_probe(area, label):
    folder = area / label
    folder.mkdir()
    stage = TREE / "tools/internal/cteststage"
    sources = {s: (stage / (s + ".go")).read_text() for s in ("live", "live_process", "run")}
    if label != "intact":
        name, before, after = MUTANTS[label]
        sources[name] = once(sources[name], before, after)
    if label == "skip-preflight":
        # Omit both acquisition and the dependent evidence prerequisite so the
        # mutant actually launches, then observe the missing registration.
        sources["live_process"] = once(
            sources["live_process"],
            "if err := a.check(); err != nil {\n\t\treturn err\n\t}\n\tpath :=",
            "if false {return nil}\n\tpath :=",
        )
    if label == "old-report":
        sources["live_process"] = once(
            sources["live_process"],
            "if err := absent(path); err != nil {",
            "if err := absent(path); false && err != nil {",
        )
    if label == "early-success":
        sources["live"] += '\nfunc nameForProbe(s string)string{if s=="dev"{return "debug"};return s}\n'
    sources["live"] += PROBE
    sources["live"] = once(
        sources["live"],
        "r.Owner = a.state.PID",
        """r.Owner=a.state.PID
        if os.Getenv("PROBE_DIR")!="" {os.WriteFile(os.Getenv("PROBE_DIR")+"/owner",[]byte(fmt.Sprint(r.Owner)),0600)}
        checkpoint("before")""",
    )
    sources["live"] = once(
        sources["live"],
        "_, ack := fmt.Fprintln",
        """checkpoint("before-ack")
    _, ack := fmt.Fprintln""",
    )
    sources["live"] = once(
        sources["live"], "r.Make = m.outcome", 'r.Make=m.outcome; checkpoint("after-make")'
    )
    src = sources["live_process"]
    for before, after in (
        (
            "if len(p) > ctestadmission.MaxConfiguredBytes",
            'checkpoint("inventory"); if len(p) > ctestadmission.MaxConfiguredBytes',
        ),
        (
            "_, err = o.Selection.ValidateConfigured",
            'checkpoint("validate"); _, err = o.Selection.ValidateConfigured',
        ),
        (
            "return proc.wait(cmd)",
            'if proc==&a.record.Execution && os.Getenv("PROBE_DIR")!="" {os.WriteFile(os.Getenv("PROBE_DIR")+"/ctest",[]byte(fmt.Sprint(proc.PID)),0600);checkpoint("executing")}; return proc.wait(cmd)',
        ),
        ("var readErr error", 'checkpoint("producer-done");var readErr error'),
        (
            "func (a *operation) execute(ctx context.Context, o Owner) error {",
            'func (a *operation) execute(ctx context.Context, o Owner) error {checkpoint("between")',
        ),
    ):
        src = once(src, before, after)
    sources["live_process"] = src
    sources["run"] = once(
        sources["run"],
        "status := ctestpublish.Publish",
        'checkpoint("publishing"); status := ctestpublish.Publish',
    )
    files = {stage / (name + ".go"): text for name, text in sources.items()}
    reader = stage.parent / "ctestreport/admission.go"
    text = once(reader.read_text(), '"fmt"', '"fmt";"os";"time"')
    files[reader] = (
        once(text, "if len(data) > MaxReportBytes", 'checkpoint("admission"); if len(data) > MaxReportBytes')
        + PROBE
    )
    publisher = stage.parent / "ctestpublish/publish.go"
    text = once(publisher.read_text(), '"fmt"', '"fmt";"time"')
    files[publisher] = once(text, "if out.Kind != ", 'checkpoint("publication");if out.Kind != ') + PROBE
    entry = TREE / "tools/ctest-junit/stage.go"
    files[entry] = once(
        entry.read_text(),
        "return owner.RunLive(ctx, job)",
        """
        go func(){<-ctx.Done(); if os.Getenv("PROBE_DIR")==""{return}; os.WriteFile(os.Getenv("PROBE_DIR")+"/cancel",[]byte("ok"),0600)}()
        return owner.RunLive(ctx, job)""",
    )
    overlay = {}
    for path, text in files.items():
        dest = folder / path.name
        dest.write_text(text)
        overlay[str(path)] = str(dest)
    spec = folder / "overlay.json"
    spec.write_text(json.dumps({"Replace": overlay}))
    binary = folder / "worker"
    subprocess.run(
        [
            "go",
            "build",
            "-trimpath",
            "-buildvcs=false",
            "-mod=vendor",
            "-overlay",
            spec,
            "-o",
            binary,
            "./ctest-junit",
        ],
        cwd=TREE / "tools",
        check=True,
    )
    return binary


def trace(job):
    return (job / "trace").read_text().splitlines() if (job / "trace").exists() else []


def observed(area, binary, label, phase, action=None, variant="ok", preset="dev", change=None):
    place = area / label
    work = create(place, [preset])
    repo, root, env = work
    if variant != "ok":
        fixtures.variant(repo, variant)
    job = place / "run"
    build = root / preset
    if change:
        change(work, build)
    args, spec = request(work, job, preset)
    proc = launch([binary], job, args, spec, env=os.environ | dict(PROBE_DIR=str(job), STOP_AT=phase))
    try:
        if phase:
            wait_for(lambda: phase in trace(job), proc)
            if phase not in (
                "before",
                "before-ack",
                "after-make",
                "between",
                "inventory",
                "producer-done",
                "admission",
                "publication",
                "publishing",
            ):
                raise AssertionError(phase)
            if action:
                action(proc, job, work, build)
            (job / "go").touch()
        code = proc.wait(timeout=60)
    finally:
        if proc.poll() is None:
            (job / "go").touch(exist_ok=True)
            proc.terminate()
            proc.wait(timeout=20)
    row = read(job, preset)
    assert row, (label, code, (job / "stderr").read_text()[-1000:])
    events = trace(job)
    return dict(
        status=code,
        trace=list(dict.fromkeys(events)),
        parses=events.count("admission"),
        tests=len(names(build)),
        output=output(job),
        inspection=row["Inspection"],
        oracle=row["Oracle"],
        make=row["Make"]["Exit"],
        child=row["Execution"]["Exit"],
        failure=row["Failure"],
        quarantined=row["Quarantined"],
        registered=row["Registration"]["PID"] > 0,
        fresh=row["ReportSHA"],
        inventory=row["PreflightSHA"],
    )


def signal_owner(proc, job, work, build):
    assert excluded(build)
    proc.send_signal(signal.SIGTERM)
    wait_for(lambda: (job / "cancel").exists(), proc)


def wait_exit(queue):
    events = queue.control(None, 1, 25)
    assert len(events) == 1 and events[0].fflags & select.KQ_NOTE_EXIT, events


def follow(pid):
    queue = select.kqueue()
    queue.control(
        [
            select.kevent(
                pid,
                filter=select.KQ_FILTER_PROC,
                flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT,
                fflags=select.KQ_NOTE_EXIT,
            )
        ],
        0,
        0,
    )
    return queue


def barrier(work, build):
    file = work[0] / "tests/fixtures/generate.py"
    file.write_text(
        once(
            file.read_text(),
            "time.sleep(60)",
            """deadline=time.monotonic()+30
            while not (build/"finish-child").exists() and time.monotonic()<deadline:
                time.sleep(.01)
            (build/"child-settled").touch()""",
        )
    )


def interrupted(area, prefix, label, lose="signal"):
    work = create(area / label, ["dev"])
    repo, root, _ = work
    build = root / "dev"
    fixtures.variant(repo, "block")
    barrier(work, build)
    job = area / label / "job"
    args, spec = request(work, job, "dev")
    proc = launch(prefix, job, args, spec, env=os.environ | dict(PROBE_DIR=str(job)))
    try:
        wait_for(lambda: (build / "child.pid").exists() and (build / "child.pid").stat().st_size, proc)
        pid = int((build / "child.pid").read_text())
        locked = excluded(build)
        with closing(follow(pid)) as queue:
            if lose == "unlock":
                (build / "finish-child").touch()
                wait_exit(queue)
                code = proc.wait(timeout=30)
                return dict(excluded=locked, child_waited=True, status=code)
            assert locked
            contender, _ = run(prefix, work, area / label / "contender")
            assert contender != 0 and excluded(build)
            if lose == "python":
                os.kill(int((job / "owner").read_text()), signal.SIGKILL)
            elif lose == "worker":
                ctest_queue = follow(int((job / "ctest").read_text()))
                proc.kill()
            elif lose == "ctest":
                os.kill(int((job / "ctest").read_text()), signal.SIGKILL)
            else:
                proc.terminate()
            code = proc.wait(timeout=15)
            assert code != 0 and not (build / "child-settled").exists()
            assert not queue.control(None, 1, 0)
            retry, _ = run(prefix, work, area / label / "retry")
            assert retry != 0 and (build / ".ctest-unsettled").exists()
            assert not any(line.endswith("=success") for line in output(job))
            (build / "finish-child").touch()
            wait_exit(queue)
            if lose == "worker":
                wait_exit(ctest_queue)
                ctest_queue.close()
            assert (build / "child-settled").exists()
            return dict(
                excluded=locked,
                status=code,
                contender=contender,
                retry=retry,
                descendant_alive_after_owner=True,
                observed_descendant_exit=True,
                quarantined=(build / ".ctest-unsettled").exists(),
                output=output(job),
            )
    finally:
        (build / "finish-child").touch(exist_ok=True)
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=15)


def late(proc, job, work, build):
    assert excluded(build)
    assert not output(job) or output(job) == ["debug=success"]
    pid = int((job / "owner").read_text())
    with closing(follow(pid)) as queue:
        os.kill(pid, signal.SIGKILL)
        wait_exit(queue)


def postflight(proc, job, work, build):
    assert excluded(build)
    temp = build / "late"
    result = subprocess.check_output(
        [
            "ctest",
            "--test-dir",
            build,
            "--output-on-failure",
            "--no-tests=error",
            "-C",
            "Debug",
            "--show-only=json-v1",
        ],
        cwd=work[0],
        env=work[2],
    )
    temp.write_bytes(result)
    temp.replace(build / "inventory.json")


def drift(which):
    def change(proc, job, work, build):
        assert excluded(build)
        xml = build / "required-tests.xml"
        capture = build / "inventory.json"
        if which == "missing":
            capture.rename(build / "removed")
        elif which == "inventory":
            with capture.open("ab") as f:
                f.write(b" ")
        elif which == "xml":
            tmp = build / "same-bytes"
            tmp.write_bytes(xml.read_bytes())
            tmp.replace(xml)
        elif which == "graph":
            with (build / "tests/CTestTestfile.cmake").open("a") as f:
                f.write("\n# changed after capture\n")
        elif which == "root":
            build.rename(build.with_name("displaced"))
            build.mkdir()
        elif which == "timing":
            timing = job / "events/dev/stages.tsv"
            timing.rename(job / "timing-prefix")
            timing.mkdir()
        elif which == "summary":
            (job / "summary").rename(job / "summary-prefix")
            (job / "summary").mkdir()

    return change


def shim(mode):
    # A separate test-only process invokes real CTest then models a producer
    # returning unsuccessful exit after a good, incomplete or absent write.
    def change(work, build):
        bin_dir = build / "control"
        bin_dir.mkdir()
        exe = shutil.which("ctest", path=work[2]["PATH"])
        wrapper = bin_dir / "ctest"
        wrapper.write_text(
            f"#!{sys.executable}\nimport sys, subprocess, pathlib\n"
            f"mode={mode!r}\nprogram={exe!r}\n"
            + r"""
args=sys.argv[1:]
if "--show-only=json-v1" in args:
    sys.exit(subprocess.call([program,*args]))
index=args.index("--output-junit")+1
report=pathlib.Path(args[index])
if mode in ("missing","stale"):
    args[index]=str(report.with_name("elsewhere.xml"))
code=subprocess.call([program,*args])
if code: sys.exit(code)
if mode=="incomplete":
    report.write_text("<testsuite>")
sys.exit(0 if mode=="stale" else 8)
"""
        )
        wrapper.chmod(0o700)
        work[2]["PATH"] = str(bin_dir) + ":" + work[2]["PATH"]

    return change


def stale(area, binary, label):
    place = area / label
    work = create(place, ["dev"])
    b = work[1] / "dev"
    first = place / "original"
    args, spec = request(work, first, "dev")
    proc = launch([binary], first, args, spec, env=os.environ | dict(PROBE_DIR=str(first)))
    assert proc.wait(timeout=60) == 0
    digest1 = digest(b / "required-tests.xml")
    shim("stale")(work, b)
    job = place / "new"
    args, spec = request(work, job, "dev", dict(FORGE_TEST_RUN_ID=args[4]))
    args[4] = spec["Environment"]["FORGE_TEST_RUN_ID"]
    proc = launch([binary], job, args, spec, env=os.environ | dict(PROBE_DIR=str(job)))
    status = proc.wait(timeout=60)
    row = read(job, "dev")
    assert (b / "elsewhere.xml").exists() and row["Execution"]["Exit"] == 0
    return dict(
        original=digest1,
        observed=row["ReportSHA"],
        status=status,
        tests=len(names(b)),
        trace=list(dict.fromkeys(trace(job))),
    )


def exercise(area, label, binary):
    if label == "old-report":
        return stale(area, binary, label)
    if label == "unlock":
        return interrupted(area, [binary], label, "unlock")
    phase, action, variant = {
        "skip-preflight": ("", None, "ok"),
        "execute-invalid": ("", None, "watchdog"),
        "postflight": ("after-make", postflight, "ok"),
        "lose-status": ("", None, "fail"),
        "bypass-admission": ("", None, "reject"),
        "early-success": ("before-ack", late, "ok"),
    }[label]
    return observed(area, binary, label, phase, action, variant)


def is_detected(label, good, bad):
    if label == "skip-preflight":
        return good["registered"] and not bad["registered"] and bad["tests"] == 89
    if label == "execute-invalid":
        return (
            "validate" in good["trace"]
            and "validate" in bad["trace"]
            and good["tests"] == 0
            and bad["tests"] == 89
        )
    if label == "postflight":
        return good["status"] == 3 and bad["status"] == 0 and "after-make" in bad["trace"]
    if label == "old-report":
        return (
            good["status"] == 3
            and not good["observed"]
            and bad["status"] == 0
            and bad["observed"] == bad["original"]
            and bad["tests"] == 178
        )
    if label == "lose-status":
        return good["child"] == bad["child"] == 8 and good["make"] == 2 and bad["make"] == 0
    if label == "bypass-admission":
        return (
            good["child"] == bad["child"] == 0
            and good["parses"] == 1
            and bad["parses"] == 0
            and bad["status"] == 0
        )
    if label == "early-success":
        return (
            good["make"] == bad["make"] == 2
            and good["child"] == bad["child"] == 0
            and good["output"] == ["debug=failure"]
            and bad["output"] == ["debug=success", "debug=failure"]
        )
    return good["excluded"] and not bad["excluded"] and bad["child_waited"]


def campaign(area):
    bins = area / "bins"
    bins.mkdir()
    intact = compile_probe(bins, "intact")
    results = {
        "tested": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=TREE, text=True).strip(),
        "instrumented": digest(intact),
        "cases": {},
        "omissions": {},
    }

    def save(label, row, section="cases"):
        results[section][label] = row
        write("controls", results)
        print(label, flush=True)

    for label in MUTANTS:
        changed = compile_probe(bins, label)
        assert digest(changed) != digest(intact)
        good = exercise(area / "original", label, intact)
        bad = exercise(area / "mutant", label, changed)
        assert is_detected(label, good, bad), (label, good, bad)
        save(label, dict(original=good, changed=bad, binary=digest(changed)), "omissions")
    for phase in ("before", "inventory", "between", "after-make", "admission", "publication"):
        row = observed(area, intact, phase, phase, signal_owner)
        assert row["status"] == 130 and row["quarantined"] and "dev_oracles=success" not in row["output"], row
        if phase in ("before", "inventory", "between"):
            assert row["tests"] == 0
        save("cancel-" + phase, row)
    for label in ("signal", "python", "worker", "ctest"):
        save("interruption-" + label, interrupted(area, [intact], "interrupt-" + label, label))
    for label in ("inventory", "graph", "missing", "xml", "root", "timing", "summary"):
        phase = {
            "inventory": "between",
            "graph": "between",
            "timing": "after-make",
            "summary": "after-make",
        }.get(label, "after-make")
        row = observed(area, intact, "drift-" + label, phase, drift(label))
        assert row["status"] != 0, row
        if phase == "between":
            assert not row["tests"] and row["quarantined"]
        if label in ("missing", "xml"):
            assert row["child"] == 0 and row["status"] == 3 and not row["parses"]
        if label in ("timing", "summary"):
            assert row["status"] == (5 if label == "timing" else 1)
        save("changed-" + label, row)
    for label, inspection in (("valid", 0), ("missing", 3), ("incomplete", 4)):
        row = observed(area, intact, "failed-" + label, "", change=shim(label))
        assert row["child"] == 8 and row["make"] == row["status"] == 2 and row["inspection"] == inspection, (
            row
        )
        assert row["output"] == ["debug=failure"]
        save("failed-" + label, row)
    row = observed(area, intact, "late-release", "before-ack", late, preset="release")
    assert (
        row["status"] == 2
        and row["child"] == 0
        and row["parses"] == 0
        and row["output"] == ["release=failure"]
    ), row
    save("late-release", row)


if __name__ == "__main__":
    area = Path(tempfile.mkdtemp(dir=OUT, prefix="controls-"))
    print(area, flush=True)
    campaign(area)
