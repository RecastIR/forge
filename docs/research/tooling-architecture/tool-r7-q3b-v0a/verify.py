"""Bounded V.0a offline entry. Sampling and stop margins follow Q3b.1."""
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
V0 = HERE.parent / "tool-r7-q3b-v0"
# Reuse the retained local installation fingerprint and private process-tree
# sampler only. Never call the historical task's validation entry point.
spec = importlib.util.spec_from_file_location("limits", HERE.parent / "tool-r7-q4a/validate.py")
limits = importlib.util.module_from_spec(spec)
spec.loader.exec_module(limits)
GO, PY, LIMIT = limits.GO, limits.PY, limits.LIMIT
demand, compact, write = limits.demand, limits.compact, limits.write
usage, scratch, identity = limits.usage, limits.scratch, limits.identity

SELECT={
    "compilation-units": ["V0Build","V0Shared","V0Preparation","TerminalReplay","Q3bCapture","Q3bCommittedInventory"],
    "internal/cteststage":["V0aCTest","Q3b1Settlement","Q3b1Routing","Q3b1Drain","Q3bOutcome","LivePlan","TransferredLock","LivePreservesEarlierMakeFailure"],
    "internal/reservedwait":["Q3bSealed","Q3b1Admission","Q3b1Bounded","ObserveDarwinInvalidMembership"],
    "internal/ctestsession":["Q3bWorkerInputs"],
}


def validate(mode):
    start=time.monotonic()
    root=Path(tempfile.mkdtemp(prefix="q3bv0a-",dir="/private/tmp")).resolve()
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

    def run(*args,cwd=ROOT):
        cmd=list(map(str,args))
        before=time.monotonic()
        row=dict(command=[arg.replace(str(root),"$OUT").replace(str(ROOT),"$ROOT") for arg in cmd])
        row["cwd"]=str(cwd).replace(str(root),"$OUT").replace(str(ROOT),"$ROOT")
        report["steps"].append(row)
        sample()
        # Only the isolated validation command and its tools share this group.
        # On a monitor error the original command is still unreaped.
        stdout = root/"gofmt.log" if cmd[0]=="gofmt" else root/"commands.log"
        with stdout.open("ab") as log, subprocess.Popen(cmd,env=env,cwd=cwd,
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
        # Never hand an unpinned or dirty measurement to the publication.
        if mode != "format":
            def git(*args):
                return subprocess.check_output(["git","--no-replace-objects",*args],cwd=ROOT,env=env).decode().strip()
            report["revision"]=git("rev-parse","HEAD")
            report["tree"]=git("rev-parse","HEAD^{tree}")
            demand(not git("status","--porcelain"),"dirty checkout")
        def script(name,*args):
            run(PY,"-I","-B","-S",HERE/name,*args)

        overlay={}
        src=root/"subject/tools"
        for package,leaf in (("compilation-units","build"),("internal/cteststage","ctest")):
            for name in (("platform",leaf,"preparation") if leaf=="build" else ("platform",leaf)):
                source=HERE if name=="ctest" else V0
                data=(source/(name+".go.txt")).read_text()
                if leaf=="ctest" and name=="platform":
                    data=data.replace("package main","package cteststage",1)
                file=root/(leaf+"_"+name+"_test.go")
                file.write_text(data)
                key=src/package/("v0_"+name+"_test.go")
                overlay[str(key)]=str(file)
        write(root/"overlay.json",{"Replace":overlay})
        if mode=="format":
            run("gofmt","-w",*overlay.values())
            report["complete"]=True
            return
        run("gofmt","-l",*overlay.values())
        script("baseline.py",root)
        # Only the staged subject can shadow an overlay file.
        for key in overlay:
            demand(Path(key).parent.is_dir() and not Path(key).exists(),"overlay shadow")
        flags=["-mod=vendor","-p=1","-buildvcs=false","-overlay="+str(root/"overlay.json")]
        run("go","vet",*flags,*("./"+p for p in SELECT),cwd=src)
        for label in (("first","repeat") if mode=="full" else ("first",)):
            bundle=root/label
            bundle.mkdir()
            # Raw identities differ by pass. Keep them outside every bundle.
            sidecar=root/(label+"-identities.json")
            demand(not sidecar.exists(),"stale sidecar")
            env["V0_OUT"],env["V0_IDENTITIES"]=str(bundle),str(sidecar)
            # Recreate both copies so no mutation from a pass survives.
            for variant in ("git-conflict","build-conflict"):
                if (root/"archive"/variant).exists():
                    shutil.rmtree(root/"archive"/variant)
                shutil.copytree(root/"archive/intact",root/"archive"/variant)
            script("record.py",bundle)
            for package,names in SELECT.items():
                run("go","test",*flags,"-count=1","-parallel=1","-v","-run",
                    "^Test("+"|".join(names)+")$","./"+package,cwd=src)
            demand(sidecar.is_file(),"missing sidecar")
            if mode!="unit":
                script("replay.py",bundle,mode,sidecar)
        log=(root/"commands.log").read_text()
        for names in SELECT.values():
            for name in names:
                demand(log.count("--- PASS: Test"+name+" (")== (2 if mode=="full" else 1),"missing "+name)
        demand("--- SKIP" not in log,"test skipped")
        if mode=="full":
            moved=root/"moved bundle"
            shutil.copytree(root/"first",moved)
            script("replay.py",moved,mode,root/"first-identities.json")
            inventories=[{f.name:limits.digest(f) for f in (root/path).iterdir()}
                         for path in ("first","repeat","moved bundle")]
            demand(inventories[0]==inventories[1]==inventories[2],"replay changed")
            write(root/"repeat.json",inventories)
        demand(not git("status","--porcelain") and git("rev-parse","HEAD")==report["revision"],"checkout drift")
        demand(identity(env)==report["toolchain"],"fingerprint drift")
        sample()
        report["complete"]=True
    finally:
        report.update(seconds=round(time.monotonic()-start,3),
                      child_high_water=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                      parent_high_water=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        write(root/"resources.json",report)
        print(compact({k:v for k,v in report.items() if k not in ("steps","toolchain")}),flush=True)


if __name__=="__main__":
    demand(sys.argv[1:] in (["unit"],["full"],["controls"],["format"]),"unknown mode")
    validate(sys.argv[1])
