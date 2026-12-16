"""Run only from this clean checkout, under the network-denial profile in replay.md."""
import ast
import os
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from guard import HERE, PY, Q4, Run, require, support
from q4 import check as retained
from wire import file, load, write

L1 = ["TestClosure","TestChecked","TestDispatch","TestHistorical","TestReleaseWindow"]
L2 = L1+["TestProfiles"]


def environment(root):
    details = support.identity(os.environ.copy())
    for field in ("driver","goroot"):
        del details[field]
    write(root/"tools.json",details)
    for path in HERE.glob("*.py"):
        source = file(path).decode()
        ast.parse(source,filename=path.name)
        require(all(line==line.rstrip() for line in source.splitlines()),path.name)


def produce(run, mode, records):
    tests = L1 if mode=="focused" else L2
    files = sorted(p.name for p in HERE.glob("*_test.go"))
    require(len(files)==6,"test sources")
    executable = support.GO/"bin/go"
    formatted = run.run("format",[support.GO/"bin/gofmt","-l",*files],cwd=HERE)
    require(not file(formatted),"gofmt")
    run.run("vet",[executable,"vet","-p=1",*files],cwd=HERE)
    out = run.root/"generated"
    out.mkdir()
    run.run("events",[*PY,HERE/"stimuli.py",out])
    env = dict(Q5_RECORDS=str(records),Q4_TRACES=str(Q4/"evidence/traces.gz"),
               Q5_EVENTS=str(out/"events.jsonl"),Q5_OUT=str(out))
    pattern = "^("+"|".join(tests)+")$"
    log = run.run("tests",[executable,"test","-v","-p=1","-parallel=1","-count=1",
                          "-run",pattern,*files],extra=env,cwd=HERE)
    lines = file(log).decode()
    require(sorted(re.findall(r"^--- PASS: (\w+) ",lines,re.M))==sorted(tests)
            and "--- SKIP" not in lines and "\nPASS\n" in lines, "go test selection")
    run.run("seal",[*PY,HERE/"audit.py","seal",run.root,mode])
    return run.root/"relocated/bundle"


def main():
    mode, *args = sys.argv[1:]
    if mode == "tools":
        environment(Path(args[0]))
        return
    with Run(mode) as run:
        audit = [*PY,HERE/"audit.py"]
        if mode=="package" and len(args)==12:
            log = run.run("package",[*PY,HERE/"publication.py","package",run.root,*args])
        elif mode=="published" and len(args)==6:
            run.run("bind",[*audit,"bind",run.root,*args])
            retained(run)
            log = run.run("publication",[*PY,HERE/"publication.py","published",run.root])
            run.run("readback",[*audit,"read",run.root,run.root/"relocated/bundle","full",*args])
            for name in ("ledger.jsonl.gz","verdict.json"):
                require(file(run.root/"readback"/name)==file(HERE/"evidence"/name), "published "+name)
        elif mode=="compare" and len(args)==3:
            log = run.run("compare",[*audit,"compare",run.root,*args])
        elif mode in ("focused","full","replay") and len(args)==6+(mode=="replay"):
            run.run("bind",[*audit,"bind",run.root,*args[:6]])
            retained(run)
            if mode=="replay":
                prior = Path(args.pop())
                require(load(prior/"resources.json")["complete"],"incomplete output")
                source = prior/"relocated/bundle"
            else:
                run.run("tools",[*PY,__file__,"tools",run.root])
                source = produce(run,mode,Path(args[2])/"records")
            log = run.run("readback",[*audit,"read",run.root,source,
                          "focused" if mode=="focused" else "full",*args])
        else:
            raise ValueError("see replay.md for command arguments")
        print(file(log).decode().strip())


if __name__ == "__main__":
    main()
