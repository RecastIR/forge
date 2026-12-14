"""Single-check omissions in disposable Go overlays, using only injected tests."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

TOOLS = Path(__file__).resolve().parents[4]/"tools"
OWNER = "internal/reservedwait/owner.go"
CTEST = "internal/cteststage/retirement.go"
BUILD = "compilation-units"
R7 = "internal/cteststage"
CASES = [
    ("terminal", OWNER, "snapshot != *o.firstTerminal", "false",
     BUILD,"Q3bBuild/C06-changed","incorrect command eligibility"),
    ("seal", OWNER, "if o.sealed || o.lost {", "if o.lost {",
     "internal/reservedwait","Q3bSealed","post-seal observation"),
    ("absence", OWNER, "o.confirmAbsence(until)", "",
     R7,"Q3bCTest/normal","inconsistent release or consumption"),
    ("loss", OWNER, "if !o.lost && o.finishWait(until) {", "if o.finishWait(until) {",
     R7,"Q3bCTest/C07-lost","consumed after authority loss"),
    ("window", OWNER, "if !o.Retiring.IsZero() {","if false {",
     "internal/reservedwait","Q3bCancellationWindow","cancellation reset the budget"),
    ("partial", BUILD+"/capture.go","if row.Owner.PID != 0 && !row.Owner.Retired {","if false {",
     BUILD,"Q3bCapture/C06-changed","unstable BUILD streams"),
    ("drain", CTEST, "&& streamErr == nil && p.Exit","&& p.Exit",
     R7,"Q3bStreams/delayed-writer","unsafe stream disposition"),
    ("enclosing", CTEST, "Enclosing: outer}", "Enclosing: outer.Add(time.Hour)}",
     R7,"Q3bCTest/R7-expiry","enclosing expiry ignored"),
    ("worker", "internal/ctestsession/inputs.go","return slices.Equal(files,","return len(files)>0 || slices.Equal(files,",
     "internal/ctestsession","Q3bWorkerInputs","worker accepted invalid selection"),
    ("snapshot", BUILD+"/provenance.go","return count == len(sources) && count > 0","return count > 0",
     BUILD,"Q3bCommittedInventory","committed membership mismatch"),
]


def main(out):
    results = {}
    for key,path,old,new,pkg,name,message in CASES:
        source = TOOLS/path
        original = source.read_text()
        if original.count(old)!=1:
            raise ValueError("preimage "+key)
        folder = out/key
        folder.mkdir()
        mutant = folder/source.name
        mutant.write_text(original.replace(old,new))
        overlay = folder/"overlay.json"
        overlay.write_text(json.dumps({"Replace":{str(source):str(mutant)}}))
        test = "Test"+name
        pattern = "/".join("^"+part+"$" for part in test.split("/"))
        results[key] = dict(path=path,sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                            mutant=hashlib.sha256(mutant.read_bytes()).hexdigest(),steps=[])
        for changed in (False,True):
            cmd = ["go","test","-p=1","-parallel=1","-count=1","-mod=vendor","-buildvcs=false","-v","-run",pattern]
            if changed:
                cmd.append("-overlay="+str(overlay))
            cmd.append("./"+pkg)
            run = subprocess.run(cmd,cwd=TOOLS,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            log = run.stdout.replace(str(out),"$OUT")
            results[key]["steps"].append(dict(command=[a.replace(str(out),"$OUT") for a in cmd],
                                              exit=run.returncode,log=log))
            (out/"omissions.json").write_text(json.dumps(results,sort_keys=True,indent=2)+"\n")
            marker = "--- "+("FAIL" if changed else "PASS")+": "+test+" ("
            if (run.returncode!=int(changed) or marker not in log or "panic:" in log or "[build failed]" in log
                    or "--- SKIP:" in log or changed and message not in log):
                raise ValueError(key+" unexpected result "+log)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
