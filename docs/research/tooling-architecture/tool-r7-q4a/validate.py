"""Serial Q4a validation. Private output is deliberately retained on failure."""
import ctypes
import errno
import hashlib
import json
import os
import platform
import resource
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
GO = Path("/opt/homebrew/Cellar/go/1.27.4/libexec")
PY = Path(sys.executable).resolve()
PACKAGE = "./internal/hostreservation"
LIMIT = 1024 * 1024
LIB = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def compact(data):
    return json.dumps(data,sort_keys=True,separators=(",", ":"))


def demand(ok, why):
    if not ok:
        raise RuntimeError(why)


def identity(env):
    driver = (GO/"bin/go").resolve(strict=True)
    receipt = GO.parent/"INSTALL_RECEIPT.json"
    package = json.loads(receipt.read_bytes())
    version = subprocess.check_output([driver,"version"],env=env,text=True).strip()
    demand(version=="go version go1.27.4 darwin/arm64" and platform.machine()=="arm64","host/compiler")
    demand("toolchain go1.27.4" in (ROOT/"tools/go.mod").read_text().splitlines(),"module pin")
    demand(sys.version_info[:3]==(3,12,16),"Python pin")
    entries=[]
    for directory,dirs,files in os.walk(GO,onerror=raise_error):
        for name in dirs+files:
            p = Path(directory)/name
            mode = p.lstat().st_mode
            if stat.S_ISDIR(mode):
                continue
            demand(stat.S_ISREG(mode),"Go file type")
            entries.append((p.relative_to(GO).as_posix(),bool(mode & 0o111),digest(p)))
    tree=hashlib.sha256((compact(sorted(entries))+"\n").encode()).hexdigest()
    demand(tree=="2415068d82022b61835d951a9b081ff72e0747905d7e7725d8c0710bf7df8183","local GOROOT drift")
    demand(digest(driver)=="05f88ad8cc1e19f455104bd936e255e9ac9acf7b7725df96fb59e7260b425252","driver drift")
    return dict(version=version,driver=str(driver),driver_sha256=digest(driver),goroot=str(GO),
                tree_sha256=tree,files=len(entries),receipt_sha256=digest(receipt),
                formula_sha256=digest(GO.parent/".brew/go.rb"),homebrew=package["homebrew_version"],
                tap=package["source"]["tap"],bottle=package["poured_from_bottle"],
                stable=package["source"]["versions"]["stable"],arch=package["arch"],
                python=platform.python_version(),python_sha256=digest(PY))


def raise_error(exc):
    raise exc


def usage(pid,seen):
    # Darwin proc_taskinfo starts with the virtual and resident sizes.
    if pid in seen:
        return 0
    seen.add(pid)
    task=(ctypes.c_uint64*12)()
    size=LIB.proc_pidinfo(pid,4,ctypes.c_uint64(0),task,ctypes.sizeof(task))
    if size==0 and ctypes.get_errno()==errno.ESRCH:
        return 0
    demand(size==ctypes.sizeof(task),"task memory unavailable")
    children=(ctypes.c_int*128)()
    n=LIB.proc_listchildpids(pid,children,ctypes.sizeof(children))
    if n<0 and ctypes.get_errno()==errno.ESRCH:
        return task[1]
    demand(n>=0 and not children[-1],"child measurement truncated")
    return task[1]+sum(usage(child,seen) for child in children if child>0)


def transient(exc):
    # Go removes its private temporary directories as compilation completes.
    if not isinstance(exc, FileNotFoundError):
        raise exc


def scratch(root):
    demand(root.is_dir(), "missing scratch root")
    total=0
    for directory,dirs,files in os.walk(root,onerror=transient):
        for name in dirs+files:
            try:
                info=os.lstat(os.path.join(directory,name))
            except FileNotFoundError:
                continue
            total+=max(info.st_size,info.st_blocks*512)
    return total


def write(path,data):
    path.write_text(compact(data),encoding="ascii")


def seal(root):
    write(root/"manifest.json",dict(Files=[dict(Path=f.name,Size=f.stat().st_size,SHA256=digest(f))
                                           for f in sorted(root.iterdir())],Version=1))


def validate(mode):
    start=time.monotonic()
    root=Path(tempfile.mkdtemp(prefix="q4a-",dir="/private/tmp")).resolve()
    print(root,flush=True)
    for name in ("home","cache","mod","path","tmp"):
        (root/name).mkdir()
    env=dict(PATH=str(GO/"bin")+":/usr/bin:/bin",LC_ALL="C",HOME=str(root/"home"),
             TMPDIR=str(root/"tmp"),GOTMPDIR=str(root/"tmp"),GOROOT=str(GO),GOCACHE=str(root/"cache"),
             GOMODCACHE=str(root/"mod"),GOPATH=str(root/"path"),GOFLAGS="",GOEXPERIMENT="",
             GOENV="off",GOWORK="off",GOTOOLCHAIN="local",GOPROXY="off",GOSUMDB="off",
             CGO_ENABLED="0",GOMAXPROCS="1",GOMEMLIMIT="240MiB",Q4A_PYTHON=str(PY),Q4A_PLAN=str(HERE))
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
                                                       stdout=log,start_new_session=True) as child:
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
        if cmd[0]=="gofmt":
            demand(not stdout.stat().st_size,"format differences")
        sample()

    try:
        sample()
        report["toolchain"]=identity(env)
        sample()
        run("gofmt","-l",PACKAGE)
        run("go","vet","-mod=vendor","-p=1",PACKAGE)
        if mode=="unit":
            run("go","test","-mod=vendor","-count=1","-p=1","-skip","TestFrozen",PACKAGE)
        else:
            for label in (("first","repeat") if mode=="full" else ("first",)):
                dest=root/label
                dest.mkdir()
                env["Q4A_OUT"]=str(dest)
                for name in ("inputs.gz","expected.gz"):
                    shutil.copyfile(HERE/name,dest/name)
                run("go","test","-mod=vendor","-count=1","-p=1",PACKAGE)
                seal(dest)
                if label=="first":
                    env["Q4A_CAPTURED"]=str(dest)
                    run("go","test","-mod=vendor","-count=1","-p=1","-run","^TestCapturedSnapshots$",PACKAGE)
                    del env["Q4A_CAPTURED"]
                    run(PY,"-I","-B","-S",HERE/"compare.py",root)
                if label=="repeat":
                    demand((dest/"manifest.json").read_bytes()==(root/"first/manifest.json").read_bytes(),"writer drift")
                run(PY,"-I","-B","-S",HERE/"reader.py","verify",dest,root/(label+".jsonl"))
        if mode=="omissions":
            run(PY,"-I","-B","-S",HERE/"omissions.py",root)
        if mode=="full":
            moved=root/"moved bundle"
            shutil.copytree(root/"first",moved)
            run(PY,"-I","-B","-S",HERE/"reader.py","verify",moved,root/"moved.jsonl")
            demand(len({digest(root/(k+".jsonl")) for k in ("first","repeat","moved")})==1,"verdict drift")
            report["verdict_sha256"]=digest(root/"first.jsonl")
            report["manifest_sha256"]=digest(root/"first/manifest.json")
            run(PY,"-I","-B","-S",HERE/"adverse.py",root/"first",root/"controls")
            run(PY,"-I","-B","-S",HERE/"impact.py",root/"impact.json")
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
    demand(sys.argv[1:] in (["unit"],["review"],["omissions"],["full"]),"select unit, review, omissions or full")
    validate(sys.argv[1])
