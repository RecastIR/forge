"""Rotating completed-operation costs. The replay clock excludes fixture preparation."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import sys
import tempfile
import time
from xml.etree import ElementTree as ET

from stages import MAIN, ROOT, WORKER, args, env_for, current, materialize, prepare, run, REPORT
from session import OUT, job, session, timed, locked, wait_for
from resources import MIB, repeat

REFERENCE = Path(os.environ["R4_W"]).resolve()


def shell(work):
    # Use main's actual stage publisher, with Make replaced by the three
    # already completed timing observations. Neither branch runs a build.
    source = (MAIN/"tools/test-forge.sh").read_text()
    stage = source[source.index("stage() ("):source.index("run_differential_stage()")]
    script = work/"completed.sh"
    script.write_text('''#!/bin/sh
set -eu
'''+stage+'''
emit() {
    while IFS= read -r line; do printf '%s\\n' "$line" >> "$FORGE_CI_TIMING_FILE"; done < "$dir/times"
    if test -n "${GITHUB_STEP_SUMMARY:-}"; then
        while IFS= read -r line; do printf '%s\\n' "$line" >> "$GITHUB_STEP_SUMMARY"; done < "$dir/notes"
    fi
    return "$EXTERNAL_STATUS"
}
inspect() {
    if test "$MODE" = python; then
        if test "$preset" = release; then
            "$PY" -B tools/native_oracles.py --suite release --preset release "$dir/required-tests.xml"
        else
            "$PY" -B tools/native_oracles.py --preset "$preset" "$dir/required-tests.xml"
        fi
    else
        "$@" --admit --preset "$preset" --run-id "$FORGE_TEST_RUN_ID" --inventory "$dir/inventory.json" -- "$dir/required-tests.xml"
    fi
}
release() {
    emit || exit "$?"
    inspect "$@"
}
for preset in $ROLES; do
    dir="$INPUT/$preset"
    if test "$preset" = release; then
        stage release release "$@"
    else
        export FORGE_CI_TIMING_FILE="$dir/stages.tsv"
        printf 'stage\\tseconds\\texit_code\\n' > "$FORGE_CI_TIMING_FILE"
        name=$preset
        if test "$name" = dev; then name=debug; fi
        stage "$name" emit || { failed=$?; inspect "$@" || :; exit "$failed"; }
        stage "${preset}_oracles" inspect "$@"
    fi
done
''')
    return script


def pad(path, xml):
    cases = ET.fromstring(xml).findall(".//testcase")
    retained = sum(len(k.encode())+len(v.encode()) for c in cases for k,v in c.attrib.items())
    retained += sum(len((s.text or "").encode()) for c in cases for s in c if s.tag in ("system-out","system-err"))
    with path.open("wb") as f:
        start, rest = xml.split(b"</testcase>",1)
        f.write(start)
        n = 192*MIB-retained
        for i in range(25):
            f.write(b"<system-out>")
            repeat(f,n//25+int(i<n%25))
            f.write(b"</system-out>")
        body,tail = rest.split(b"</testsuite>",1)
        f.write(b"</testcase>"+body)
        tail = b"</testsuite>"+tail
        repeat(f,256*MIB-f.tell()-len(tail))
        f.write(tail)
    with path.open("rb") as f:
        import hashlib
        return hashlib.file_digest(f,"sha256").hexdigest()


def small_launcher(work):
    code = (ROOT/"docs/research/tooling-architecture/tool-r1/xml/rss.go").read_text()
    code = code.replace("if err := command.Run()", "command.Stdin = os.Stdin\n if err := command.Run()")
    (work/"rss.go").write_text(code)
    path = work/"rss"
    subprocess.run(["go","build","-trimpath","-o",path,work/"rss.go"],check=True,cwd=ROOT/"tools")
    return path


def allocation_probe(work):
    # Unsealed instrumentation only. Never substitute this binary for the
    # independent sealed observation. Count actual walks and admission calls.
    files = {}
    for i,(path, before, after) in enumerate([
        ("ctest-junit/main.go", "os.Exit(run(os.Args[1:], os.Stdout, os.Stderr))",
         """var a,b runtime.MemStats
         runtime.ReadMemStats(&a)
         status:=run(os.Args[1:], os.Stdout, os.Stderr)
         runtime.ReadMemStats(&b)
         runtime.GC()
         var live runtime.MemStats
         runtime.ReadMemStats(&live)
         fmt.Fprintf(os.Stdout,"%d %d %d %d %d\\n",b.TotalAlloc-a.TotalAlloc,b.Mallocs-a.Mallocs,
           live.HeapAlloc,ctestadmission.ReplayCalls,ctestreport.ReplayParses)
         os.Exit(status)"""),
        ("internal/ctestadmission/admit.go","if binding.BuildDir ==", "ReplayCalls++; if binding.BuildDir =="),
        ("internal/ctestreport/admission.go","if len(data) > MaxReportBytes", "ReplayParses++; if len(data) > MaxReportBytes"),
    ]):
        original = ROOT/"tools"/path
        text = original.read_text()
        assert text.count(before)==1
        dest = work/f"instrument{i}.go"
        text = text.replace(before,after)
        if i==0:
            text = text.replace("import (",'import (\n "runtime"')
        else:
            text += "\nvar "+("ReplayCalls" if i==1 else "ReplayParses")+" int\n"
        dest.write_text(text)
        files[str(original)] = str(dest)
    overlay = work/"overlay.json"
    overlay.write_text(json.dumps(dict(Replace=files)))
    binary = work/"counts"
    subprocess.run(["go","build","-mod=vendor","-trimpath","-buildvcs=false","-overlay",overlay,
                    "-o",binary,"./ctest-junit"],cwd=ROOT/"tools",check=True)
    return binary


def costs(work, data, prefixes, script, rss, probe, label, scope, repetitions, summary=True, stress=False):
    area = work/label
    roles = ["dev","sanitize"] if scope=="native" else [scope]
    rows = [dict(data[p][0]) for p in roles]
    materialize(area/"capture",[data[p] for p in roles])
    if stress:
        for p,row in zip(roles,rows):
            row["report_sha256"] = pad(area/"capture"/p/REPORT,data[p][1])
    expected = 42 if label=="diagnostic" else 0
    if expected:
        rows[0]["make_exit"] = expected
    payload = json.dumps(rows).encode()
    env = env_for(area,run)
    env.update(CTEST_PARALLEL_LEVEL={"dev":"3","sanitize":"2"}.get(scope,"1"),
               INPUT=str(area/"capture"),PY=sys.executable,ROLES=" ".join(roles),EXTERNAL_STATUS=str(expected))
    if not summary:
        env["GITHUB_STEP_SUMMARY"] = ""
    options = args(scope,area,run)
    commands = dict(python=(MAIN,["/bin/sh",script]), standalone=(REFERENCE,["/bin/sh",script,*prefixes["standalone"]]),
                    stage=(WORKER,[*prefixes["stage"],*options]))
    if stress:
        commands = {"stage":commands["stage"]}
    samples = {name:[] for name in commands}
    outputs = [area/"output", area/"summary", area/"presets.tsv", *(area/"capture"/p/"stages.tsv" for p in roles)]

    def clean():
        for path in outputs:
            path.unlink(missing_ok=True)

    reference = None
    for i in range(repetitions):
        order = list(commands)
        for k in range(len(order)):
            name = order[(k+i)%len(order)]
            root,cmd = commands[name]
            clean()
            observation, (status,out,err) = timed(cmd,root,env|dict(MODE=name),payload if name=="stage" else None)
            assert status==expected and not out, (name,status,err)
            significant = (err,(area/"output").read_bytes())
            if reference is None:
                reference = significant
            assert significant==reference, (name,significant,reference)
            if i<3:
                clean()
                observed = subprocess.check_output([rss,str(expected),*cmd],cwd=root,env=env|dict(MODE=name),input=payload)
                observation["small_parent_rss"] = int(observed)
            samples[name].append(observation)
    clean()
    proc = subprocess.run([probe,*options],cwd=WORKER,env=env,input=payload,capture_output=True)
    assert proc.returncode==expected,proc
    counts = dict(zip(["allocated","mallocs","after_gc","admissions","parses"],map(int,proc.stdout.split()),strict=True))
    assert counts["admissions"]==counts["parses"]==len(roles)
    medians = {}
    for name, points in samples.items():
        medians[name] = {k:statistics.median(p[k] for p in points if k in p)
                         for k in ("wall_ns","cpu_s","small_parent_rss")}
    result = dict(medians=medians,samples=samples,probe=counts,roles=roles,summary=summary)
    # Separate xtrace controls count named process launches without
    # including tracing or printing caller-held capabilities in the ledger.
    result["external_programs"] = {}
    for name,(root,command) in commands.items():
        if stress:
            continue
        clean()
        trace = ["/bin/sh","-x",*command] if name=="stage" else ["/bin/sh","-x",script]
        if name=="standalone":
            trace.extend(["/bin/sh","-x",*prefixes[name]])
        traced = subprocess.run(trace,cwd=root,env=env|dict(MODE=name),capture_output=True,input=payload)
        assert traced.returncode==expected
        calls = re.findall(rb"(?m)^\++ (\S+)",traced.stderr)
        count = dict(launcher=1, date=calls.count(b"date"), python=calls.count(os.fsencode(sys.executable)),
                     nested_entry=calls.count(b"/bin/sh"), uname=calls.count(b"uname"), shasum=calls.count(b"shasum"))
        assert count["python"]==(len(roles) if name=="python" else 0),count
        assert count["uname"]==count["shasum"]==({"python":0,"standalone":len(roles),"stage":1}[name]),count
        result["external_programs"][name]=count
    if stress:
        clean()
        with subprocess.Popen(commands["stage"][1],cwd=WORKER,env=env,stdin=-1,stdout=-1,stderr=-1) as p:
            p.stdin.write(payload)
            p.stdin.close()
            p.stdin=None
            wait_for(lambda:(area/"output").exists() and "sanitize=success" in (area/"output").read_text(),p)
            time.sleep(.16)
            lock = prefixes["stage"][2]/prefixes["stage"][4]/"lock"
            assert locked(lock)
            p.terminate()
            out,err = p.communicate(timeout=10)
            assert p.returncode==130 and (area/"output").read_text().splitlines()==["debug=success","dev_oracles=success","sanitize=success"] and not locked(lock), (p.returncode,out,err)
            result["interrupted"] = dict(status=p.returncode,output=(area/"output").read_text(),stderr=err.decode())
    print(label,medians,counts,flush=True)
    return result


def campaign(work):
    data = prepare(work)
    script,rss,probe = shell(work),small_launcher(work),allocation_probe(work)
    record = dict(host=platform.platform(),python=sys.version,sessions={},calls={})
    prefixes = {}
    with ExitStack() as stack:
        for name, tree in (("standalone",REFERENCE),("stage",WORKER)):
            storage = work/name
            storage.mkdir()
            log = record["sessions"][name] = dict(cold={},cached={})
            setup = stack.enter_context(job(tree,storage,log))
            with session(tree,setup,log["cold"]):
                pass
            prefixes[name] = stack.enter_context(session(tree,setup,log["cached"]))
            assert log["cold"]["worker"]==log["cached"]["worker"]
        for label,scope in (("dev","dev"),("sanitize","sanitize"),("release","release"),("native","native"),
                            ("diagnostic","dev"),("no-summary","dev"),("stress","native")):
            record["calls"][label] = costs(work,data,prefixes,script,rss,probe,label,scope,
                                             2 if label=="stress" else 12,label!="no-summary",label=="stress")
    return record


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        result = campaign(Path(tmp).resolve())
        (OUT/"cost.json").write_text(json.dumps(result,indent=1)+"\n")
