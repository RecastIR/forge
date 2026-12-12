"""One independently compiled omission per adverse stage observation."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

from stages import ROOT, WORKER, args, current, env_for, materialize, prepare, run, specimens

MUTANTS = [
    ("failure", "run", "make-pass", "result.Inspection = &status", "result.Status = status", 42, 0),
    ("stale", "admit", "changed-report", "if binding != nil && fmt.Sprintf", "if false && binding != nil && fmt.Sprintf", 3, 0),
    ("order", "config", "sanitize", 'expected = []string{"dev", "sanitize"}',
     'expected = []string{"sanitize", "dev"}', 2, 2),
    ("admission", "run", "dev-failed-cli", "out := o.Selection.AdmitBound(ctx, req, binding)",
     "_, _ = req, binding; out := ctestadmission.Outcome{Note: \"omitted\"}", 1, 0),
    ("preflight", "admit", "changed-capture", "if fmt.Sprintf(\"%x\", sha256.Sum256(data)) != binding.InventorySHA",
     "if false && fmt.Sprintf(\"%x\", sha256.Sum256(data)) != binding.InventorySHA", 1, 0),
]


def controls(work):
    data = prepare(work)
    cases = {name:(row,xml,inv) for name,row,xml,inv in specimens(data)}
    result = {}
    for name,stem,case,before,after,normal,weakened in MUTANTS:
        package = "ctestadmission" if stem=="admit" else "cteststage"
        path = ROOT/"tools/internal"/package/(stem+".go")
        text = path.read_text()
        assert text.count(before)==1
        other, overlay = work/"new.go",work/"overlay.json"
        other.write_text(text.replace(before,after))
        overlay.write_text(json.dumps({"Replace":{str(path):str(other)}}))
        row,xml,inv = cases[case]
        for changed in (False,True):
            area = work/(name+str(changed))
            materialize(area/"capture", [(row,xml,inv)])
            binary = area/"worker"
            subprocess.run(["go","build","-trimpath","-mod=vendor","-buildvcs=false",
                            *(["-overlay",overlay] if changed else []),"-o",binary,"./ctest-junit"],
                           cwd=ROOT/"tools",check=True)
            scope = "native" if name=="order" else "dev"
            proc = subprocess.run([binary,*args(scope,area,run)],cwd=WORKER,env=env_for(area,run),
                                  input=json.dumps([row]).encode(),capture_output=True,timeout=10)
            assert proc.returncode==(weakened if changed else normal), (name,proc)
            if name=="order":
                # A misplaced Sanitize must never publish even a single stage.
                assert (area/"output").exists()==changed
                if changed:
                    assert (area/"output").read_text().startswith("sanitize=success")
        result[name] = dict(case=case, original=normal, weakened=weakened,
                            weakened_worker=current.digest(binary.read_bytes()),output=(area/"output").read_text())
    return result


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as name:
        print(json.dumps(controls(Path(name).resolve()),indent=1))
