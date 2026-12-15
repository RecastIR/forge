"""Q3b.1 offline-only runner. No native fixture, sealed job or application.

Adapted from the superseded Q3b runner with the same interpreter, toolchain,
environment and resource limits. Historical reconstruction reuses the
original Q3b history.py unchanged.
"""
import importlib.util
import os
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SUPERSEDED = HERE.parent/"tool-r7-q3b"
FROZEN = "c19826c56bf0ff730bd8b0d8285e0ded3fcd3521"
# The lifecycle reconciliation contract was frozen before the F5 and F6 fixes.
LIFECYCLE = "89c95609d4ae4522bf688f3790ffa1c8020f7939"
# Reuse the retained local installation fingerprint and private process-tree
# sampler only. Never call the historical task's validation entry point.
spec = importlib.util.spec_from_file_location("limits", HERE.parent / "tool-r7-q4a/validate.py")
limits = importlib.util.module_from_spec(spec)
spec.loader.exec_module(limits)
GO, PY, LIMIT = limits.GO, limits.PY, limits.LIMIT
demand, compact, write = limits.demand, limits.compact, limits.write
usage, scratch, identity = limits.usage, limits.scratch, limits.identity

PACKAGES = ["./compilation-units", "./internal/reservedwait", "./internal/reservedwait/testkit",
            "./internal/cteststage", "./internal/ctestsession", "./ctest-junit"]
TESTS = {
    PACKAGES[0]: ["Q3bCommittedInventory", "Q3bBuild", "Q3bCapture", "TerminalReplay", "FailedTraceStillRequiresPredecessors",
                  "ProducerSourceDigestBindsNamesBytesAndCompleteInventory",
                  "TrustedProducerInventoryMatchesSnapshot", "ProducerManifestRejectsAmbiguousJSON",
                  "ProducerArtifactRejectsChangedBytesLengthAndSymlinks"],
    PACKAGES[1]: ["ObserveDarwinInvalidMembership","Q3bSealed","Q3bCancellationWindow","Q3bWaitEvents",
                  "Q3b1Admission","Q3b1Bounded"],
    PACKAGES[4]: ["Q3bWorkerInputs"],
    PACKAGES[3]: ["Q3bOutcome", "Q3bWriterRelease", "Q3bCTest", "Q3bStreams","Q3bPartial", "LivePlan", "LiveCapture", "LivePreservesEarlierMakeFailure",
                  "Q3b1Settlement", "Q3b1Routing", "Q3b1Drain", "Q3b1ExpiryWitness"],
}


def validate(mode):
    start=time.monotonic()
    root=Path(tempfile.mkdtemp(prefix="q3b1-",dir="/private/tmp")).resolve()
    print(root,flush=True)
    for name in ("home","cache","mod","path","tmp"):
        (root/name).mkdir()
    env=dict(PATH=str(GO/"bin")+":/usr/bin:/bin",LC_ALL="C",HOME=str(root/"home"),
             TMPDIR=str(root/"tmp"),GOTMPDIR=str(root/"tmp"),GOROOT=str(GO),GOCACHE=str(root/"cache"),
             GOMODCACHE=str(root/"mod"),GOPATH=str(root/"path"),GOFLAGS="",GOEXPERIMENT="",
             GOENV="off",GOWORK="off",GOTOOLCHAIN="local",GOPROXY="off",GOSUMDB="off",
             CGO_ENABLED="0",GOMAXPROCS="1",GOMEMLIMIT="240MiB",GOTELEMETRY="off")
    report=dict(mode=mode,steps=[],samples=0,max_rss=0,max_scratch=0,max_processes=0,complete=False)

    def sample(disk=True):
        seen=set()
        rss=usage(os.getpid(),seen)
        report["max_processes"]=max(report["max_processes"],len(seen))
        report["max_rss"]=max(report["max_rss"],rss)
        if disk:
            report["max_scratch"]=max(report["max_scratch"],scratch(root))
        report["samples"]+=1
        demand(report["max_rss"]<768*LIMIT,"memory safety margin")
        demand(report["max_scratch"]<448*LIMIT,"scratch safety margin")
        demand(time.monotonic()-start<1740,"time safety margin")

    def run(*args):
        cmd=list(map(str,args))
        before=time.monotonic()
        row=dict(command=[arg.replace(str(root),"$OUT").replace(str(ROOT),"$ROOT") for arg in cmd])
        report["steps"].append(row)
        sample()
        # Only the isolated validation command and its tools share this group.
        # On a monitor error the original command is still unreaped.
        stdout = root/"gofmt.log" if cmd[0]=="gofmt" else root/"commands.log"
        with stdout.open("ab") as log, subprocess.Popen(cmd,env=env,cwd=ROOT/"tools",
                                                       stdout=log,stderr=subprocess.STDOUT,start_new_session=True) as child:
            try:
                tick=0
                while child.poll() is None:
                    sample(tick%12==0)
                    tick+=1
                    time.sleep(.02)
            except BaseException:
                if child.returncode is None:
                    try:
                        os.killpg(child.pid,signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                raise
            row.update(exit=child.returncode,seconds=round(time.monotonic()-before,3))
            demand(child.returncode==0,"command failed "+str(row))
        if cmd[:2]==["gofmt","-l"]:
            demand(not stdout.stat().st_size,"format differences")
        sample()

    try:
        sample()
        report["toolchain"]=identity(env)
        sample()
        demand(limits.digest(PY)=="92c58b6032c27880fc0d4c3dd37bf5cd89bb3a34d4e16c489bda96f686f5de8e","interpreter")
        demand("go 1.27" in (ROOT/"tools/go.mod").read_text().splitlines(),"module language")
        # Expectations frozen before the correction stay byte for byte.
        demand(subprocess.run(["git","diff","--quiet",FROZEN,"--",*(str(HERE/n) for n in
               ("expected.tsv","windows.tsv","boundary.md"))],cwd=ROOT).returncode==0,"frozen expectations")
        demand(subprocess.run(["git","diff","--quiet",LIFECYCLE,"--",*(str(HERE/n) for n in
               ("lifecycle.md","mutations.tsv"))],cwd=ROOT).returncode==0,"frozen lifecycle contract")
        fmt = ["./internal/reservedwait", "./compilation-units/owner.go",
               "./compilation-units/reserved_test.go", "./compilation-units/provenance.go",
               "./compilation-units/owner_test.go", "./internal/cteststage/retirement.go",
               "./internal/cteststage/retirement_test.go", "./internal/cteststage/boundary_test.go",
               "./internal/cteststage/live.go",
               "./internal/cteststage/live_process.go", "./internal/ctestsession/inputs.go", "./internal/ctestsession/inputs_test.go"]
        if mode=="format":
            run("gofmt","-w",*fmt)
        run("gofmt","-l",*PACKAGES)
        if mode in ("unit","full"):
            run("go","vet","-mod=vendor","-p=1","-buildvcs=false",*PACKAGES)
            run("go","build","-mod=vendor","-p=1","-buildvcs=false","-o",os.devnull,
                "./compilation-units","./ctest-junit","./ctest-session")
            for label in (("first","repeat") if mode=="full" else ("first",)):
                dest=root/label
                dest.mkdir()
                env["Q3B_OUT"]=str(dest)
                for pkg,names in TESTS.items():
                    run("go","test","-mod=vendor","-buildvcs=false","-p=1","-parallel=1","-count=1",
                        "-v","-run","^Test("+"|".join(names)+")$",pkg)
                if mode=="full":
                    run(PY,"-I","-B","-S",HERE/"reader.py",dest)
            del env["Q3B_OUT"]
            log=(root/"commands.log").read_text()
            for names in TESTS.values():
                for name in names:
                    demand("--- PASS: Test"+name+" (" in log,"missing "+name)
            demand("--- SKIP" not in log,"unexpected skip")
        if mode=="full":
            moved=root/"moved bundle"
            shutil.copytree(root/"first",moved)
            run(PY,"-I","-B","-S",HERE/"reader.py",moved)
            for file in (root/"first").iterdir():
                demand(all((root/d/file.name).read_bytes()==file.read_bytes()
                           for d in ("repeat","moved bundle")),"repeat or relocation drift")
            run(PY,"-I","-B","-S",SUPERSEDED/"history.py",root/"history.json")
            run(PY,"-I","-B","-S",HERE/"impact.py",root/"impact.json")
            run(PY,"-I","-B","-S",HERE/"inventory.py",root/"inventory.json","--list")
            run(PY,"-I","-B","-S",HERE/"witness.py",root,"--reader",root/"first")
        if mode=="omissions":
            run(PY,"-I","-B","-S",HERE/"omissions.py",root)
            run(PY,"-I","-B","-S",HERE/"witness.py",root)
        demand(identity(env)==report["toolchain"],"toolchain drift")
        sample()
        report["complete"]=True
    finally:
        report.update(seconds=round(time.monotonic()-start,3),
                      child_high_water=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                      parent_high_water=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        write(root/"resources.json",report)
        print(compact({k:v for k,v in report.items() if k not in ("steps","toolchain")}),flush=True)


if __name__=="__main__":
    demand(sys.argv[1:] in (["format"],["unit"],["full"],["omissions"]),"unknown mode")
    validate(sys.argv[1])
