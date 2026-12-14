"""One omitted check at a time, using only private copies and Go overlays."""
import gzip
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import reader
from model import Invalid, canonical, require

PACKAGE = "./internal/hostreservation"


def altered(path, target, old, new):
    original = path.read_text()
    require(original.count(old) == 1, "mutation-site/"+old)
    target.write_text(original.replace(old, new))


def stream(path, item):
    with gzip.GzipFile(path, "wb", mtime=0) as dest:
        dest.write((canonical(item)+"\n").encode())


def exercise(root):
    # The enclosing runner already verified the original export.
    controls = [
        ("grant", "C03-history-borrow-omit-t3", "no-delivery"),
        ("borrow", "C03-history-denied-permit-omit-t4", "borrow-undelivered"),
        ("permit", "C03-history-denied-start-omit-t5", "permit-undelivered"),
    ]
    deadline = "C01-continue-late-85"
    witness = "C24-stale-witness"
    receipt = "C02-duplicate-receipt"
    ordinary = "C02-local-borrow"
    follow = "C03-permit-lost"
    needed = {case for _, case, _ in controls} | {deadline, witness, receipt, ordinary, follow,
                                                "C23-read-failed", "C23-read-foreign"}
    export = root/"first"
    rows = {}
    for (trial, plan), trace in zip(reader.planned(export), reader.rows(export/"traces.gz"), strict=True):
        if trial["Id"] in needed:
            reader.check(trial, trace, plan)
            rows[trial["Id"]] = trial, trace, plan
    require(rows.keys() == needed, "intact-controls")
    results = {}

    def go(name, case, file, old, new, expected, test="TestCapturedSnapshots"):
        dest = root/("go-"+name)
        dest.mkdir()
        source = Path(PACKAGE, file).resolve()
        altered(source, dest/file, old, new)
        overlay = dest/"overlay.json"
        overlay.write_text(canonical({"Replace": {str(source): str(dest/file)}}))
        env = dict(os.environ)
        if test == "TestCapturedSnapshots":
            bundle = dest/"bundle"
            bundle.mkdir()
            stream(bundle/"traces.gz", rows[case][1])
            env["Q4A_CAPTURED"] = str(bundle)
        elif test == "TestFrozen":
            stream(dest/"inputs.gz", rows[case][0])
            shutil.copyfile(HERE/"reader.py", dest/"reader.py")
            shutil.copyfile(HERE/"model.py", dest/"model.py")
            env.update(Q4A_PLAN=str(dest), Q4A_OUT=str(dest))
        command = ["go", "test", "-mod=vendor", "-count=1", "-p=1", "-overlay="+str(overlay),
                   "-run", "^"+test+"$", PACKAGE]
        run = subprocess.run(command, env=env, capture_output=True, text=True)
        (dest/"test.log").write_text(run.stdout+run.stderr)
        if test == "TestUnproven":
            require(run.returncode == 1 and expected in run.stdout, name)
            actual = expected
        else:
            require(run.returncode == 0, name+"/go-test")
            if test == "TestCapturedSnapshots":
                result, = reader.rows(dest/"go-inspection.gz")
                require(result["Id"] == case, name)
                actual = result["Reason"] or "accepted"
            else:
                changed, = reader.rows(dest/"traces.gz")
                trial, _, plan = rows[case]
                try:
                    reader.check(trial, changed, plan)
                except Invalid as exc:
                    actual = str(exc)
                else:
                    raise Invalid(name+"/survived")
            require(actual == expected, name+"/"+actual)
        results["Go-"+name] = [case, actual]

    def python(name, case, file, old, new, expected, action="inspect"):
        dest = root/("python-"+name)
        dest.mkdir()
        for path in ("reader.py", "model.py"):
            shutil.copyfile(HERE/path, dest/path)
        altered(HERE/file, dest/file, old, new)
        code = """import sys
sys.path.insert(0, sys.argv[1])
import reader, model
trial, trace, plan = model.parse(sys.stdin.read())
if sys.argv[2] == "inspect":
    print(model.inspect(trace["Recovery"]["Captured"])[1] or "accepted")
else:
    if sys.argv[2] == "follow":
        trace["Follow"][0]["Issued"] = True
    try:
        reader.check(trial, trace, plan)
    except model.Invalid as exc:
        print(str(exc))
    else:
        print("accepted")
"""
        actual = subprocess.check_output([sys.executable, "-I", "-B", "-S", "-c", code, dest, action],
                                         input=canonical(rows[case]), text=True).strip()
        require(actual == expected, name+"/"+actual)
        results["Python-"+name] = [case, actual]

    for name, case, reason in controls:
        go(name, case, "journal.go", "h.Request.Op); why != \"\" {",
           'h.Request.Op); why != "" && why != "'+reason+'" {', "accepted")
        python(name, case, "model.py", "require(not refusal, refusal)",
               f"require(not refusal or refusal == '{reason}', refusal)", "accepted")
    go("deadline", deadline, "state.go", "generation, w.Deadline)", "generation, r.Deadline)", "decision")
    python("deadline", deadline, "model.py", 'deadline = waiting["Deadline"]',
           'deadline = r["Deadline"]', "decision")
    python("ordinary", ordinary, "reader.py", "refusal = local_refusal(v, p, req)", 'refusal = ""',
           "plan-disposition/t3/foreign-owner/no-delivery", "ordinary")
    python("follow", follow, "reader.py", 'same(predicted, attempt, "follow-up-decision")',
           "pass", "accepted", "follow")
    go("witness", witness, "journal.go", "return h.Witness == closeProof(",
       "return true || h.Witness == closeProof(", "accepted")
    go("receipt", receipt, "journal.go", "if !ok || seen[r.Tx] {", "if !ok {", "accepted")
    go("unproven", "TestUnproven", "machine.go", "if hash(m.store.visible) !=",
       "if false && hash(m.store.visible) !=", "unproven store advanced", "TestUnproven")
    for half, cut in [("visible", "foreign"), ("durable", "failed")]:
        go(half, "C23-read-"+cut, "machine.go", "hash(expected) != hash(m.store."+half+")",
           "false", "publication-or-delivery/t3", "TestFrozen")
    (root/"omissions.json").write_text(canonical(results)+"\n")
    print(canonical(results))


if __name__ == "__main__":
    exercise(Path(sys.argv[1]))
