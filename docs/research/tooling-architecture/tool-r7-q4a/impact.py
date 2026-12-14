"""Offline source applicability against Q2a.1. No qualification execution."""
import gzip
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
BASE="ffecb4dd758630e1e1a0243cd1e334fdfaa97868"
PACKAGE="tools/internal/hostreservation/"
OLD=HERE.parent/"tool-r7-q2a/evidence"
PREVIOUS=HERE.parent/"tool-r7-q2a1/evidence"


def require(value,why):
    if not value:
        raise ValueError(why)


def git(*args):
    return subprocess.check_output(["git","--no-replace-objects",*args],cwd=ROOT).decode().strip()


def read(path):
    return json.loads(path.read_bytes())


def sha(value):
    raw=json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def files(paths):
    result={}
    for path in paths:
        with (ROOT/path).open("rb") as stream:
            result[path]=hashlib.file_digest(stream,"sha256").hexdigest()
    return result


def restore(source,row):
    before=source.copy()
    for path,(a,b) in row["delta"].items():
        require(before.get(path,"")==a,"delta preimage "+path)
        if b:
            before[path]=b
        else:
            del before[path]
    require(sha(before)==row["combined_sha256"] and len(before)==row["combined_count"],"archived selection")
    return before


def selected(target,pkg):
    goos,arch=target.split("/")
    raw=subprocess.check_output(["go","list","-mod=vendor","-deps","-p=1","-trimpath","-buildvcs=false",
                                 "-json=Dir,Standard,GoFiles,EmbedFiles,CgoFiles,SFiles,SysoFiles,CFiles,CXXFiles,MFiles,HFiles,FFiles,SwigFiles,SwigCXXFiles",
                                 "./"+pkg],cwd=ROOT/"tools",env=dict(os.environ,GOOS=goos,GOARCH=arch),text=True)
    decoder=json.JSONDecoder()
    paths=set()
    raw=raw.strip()
    while raw:
        item,n=decoder.raw_decode(raw)
        raw=raw[n:].lstrip()
        if item.get("Standard"):
            continue
        directory=Path(item["Dir"]).relative_to(ROOT)
        for key,values in item.items():
            if key.endswith("Files") and values:
                require(key in ("GoFiles","EmbedFiles"),"unexpected compilation input")
                paths.update(str(directory/name) for name in values)
    require(not (ROOT/"tools"/pkg/"default.pgo").exists(),"PGO drift")
    return files(paths)


def summary(before,after):
    return dict(before=len(before),after=len(after),before_sha256=sha(before),after_sha256=sha(after))


def audit():
    require(git("rev-parse",BASE+"^{tree}")=="71f1b5b8d2de8ddbc246a196b59651acc9ddceb9","base")
    git("merge-base","--is-ancestor",BASE,"HEAD")
    require(not git("status","--porcelain","--untracked-files=all","--","tools"),"dirty tooling")
    changed=set(git("diff","--name-only",BASE,"HEAD").splitlines())
    # Discovery and the recorded authorization. None of them is a source input.
    discovery={"docs/research/tooling-architecture/"+name for name in
               ("README.md","roadmap.md","tool-r7-q3/decisions.md","tool-r7-q3/readiness.md")}
    require(all(p.startswith((PACKAGE,str(HERE.relative_to(ROOT))+"/")) or p in discovery for p in changed),"scope")
    additions=files(git("ls-tree","-r","--name-only","HEAD","--",PACKAGE).splitlines())
    require(additions and set(additions)=={k for k in changed if k.startswith("tools/")},"package membership")
    require(set(additions)=={str(p.relative_to(ROOT)) for p in (ROOT/PACKAGE).rglob("*") if p.is_file()},"untracked package file")
    old=json.loads(gzip.decompress((OLD/"membership.json.gz").read_bytes()))
    delta=read(PREVIOUS/"sources.json")["sets"]
    baseline={name:restore(paths,delta[name]) for name,paths in old.items()}
    require(len(baseline)==28 and len(baseline["reviewed"])==1942,"membership count")
    require(files(baseline["reviewed"])==baseline["reviewed"],"reviewed bytes")
    candidate={k:dict(v) for k,v in baseline.items()}
    source=(ROOT/"tools/internal/ctestsession/source.go").read_text()
    declaration=source.split("var application = []string{")[1].split("}")[0]
    roots=re.findall(r'"([^"]+)"',declaration)
    application=files(git("ls-tree","--name-only","-r","HEAD","--",*roots).splitlines())
    require(application==baseline["application"]|additions,"application projection")
    for k in ("reviewed","application","guard","ordinary_applicability"):
        candidate[k].update(additions)
    candidate["guard"][PACKAGE]=""
    require('".github", "tools", "requirements-build.txt", "conan"' in
            (ROOT/"tests/differential/qualification_evidence.py").read_text(),"applicability selector")
    require(not (set(baseline["pilot"])&set(additions)),"pilot overlap")
    for key in baseline:
        if key.startswith("worker/"):
            require(selected(key.split("/",1)[1],"ctest-junit")==baseline[key],"selection "+key)
    require(selected("darwin/arm64","ctest-session")==baseline["bootstrap"],"launcher dependency selection")
    workflow=(ROOT/".github/workflows/ci.yml").read_text().replace(chr(92)+"\n"," ")
    selectors=[shlex.split(row) for row in re.findall(r'if git diff --quiet "\$BASE" HEAD -- (.*?); then',workflow)]
    require(list(map(len,selectors))==[24,30],"workflow selectors")
    for selector in selectors:
        require(not git("diff","--name-only",BASE,"HEAD","--",*selector),"workflow overlap")

    previous=read(PREVIOUS/"prospective.json")
    shared=restore(read(OLD/"prospective.json")["corrected"],previous["shared"])
    tools=files(git("ls-tree","-r","--name-only","HEAD","--","tools").splitlines())
    common=files(p for p in shared if not p.startswith("tools/"))|tools
    require(len(shared)==339 and common==shared|additions,"common reassessment")
    catalogue=read(ROOT/"tests/differential/qualification-associations.json")
    links=defaultdict(list)
    for form in catalogue["forms"]:
        for link in form["associations"]:
            if name:=link.get("observation_contract"):
                links[name].append(form["id"])
    records={r["id"]:r for r in catalogue["observation_contracts"]}
    require(len(records)==459 and len(links)==29 and sum(map(len,links.values()))==36,"association inventory")
    require(set(links)==set(previous["contracts"]),"contract drift")
    direct={name:sha(row["sources"]) for name,row in records.items()}
    require(not any(changed.intersection(row["sources"]) for row in records.values()),"direct source change")
    projections={}
    for name,forms in links.items():
        prior=previous["contracts"][name]
        row=records[name]
        require(sha(row)==prior["reviewed_contract_sha256"] and sorted(forms)==sorted(prior["forms"]),"contract identity")
        own=files(row["sources"])
        require(sha(own)==prior["direct"]["combined_sha256"] and
                sha(shared|own)==prior["prospective"]["combined_sha256"],"prior prospective "+name)
        projections[name]=dict(forms=forms,direct=sha(own),prospective=summary(shared|own,common|own))
    regression=read(PREVIOUS/"regression.json")
    failed={name:regression[name]["failures"] for name in ("test_coverage","test_qualification_evidence")}
    require(list(map(len,failed.values()))==[9,4],"inherited failures")
    preflight=read(PREVIOUS/"preflight.json")["revisions"][previous["corrected"]]
    require(files([preflight["path"]])[preflight["path"]]==preflight["actual"]!=preflight["expected"],"preflight")
    return dict(base=BASE,tools_tree=git("rev-parse","HEAD:tools"),package=additions,
                selections={k:summary(baseline[k],v) for k,v in candidate.items()},
                application_sha256=hashlib.sha256("".join(f"{p}\0{h}\n" for p,h in sorted(application.items())).encode()).hexdigest(),
                common=summary(shared,common),contracts=projections,direct_count=len(direct),direct_sha256=sha(direct),
                previous_failures=failed,preflight=preflight,successors=[],workflow_hits=[[],[]])


if __name__=="__main__":
    Path(sys.argv[1]).write_text(json.dumps(audit(),indent=2,sort_keys=True)+"\n")
