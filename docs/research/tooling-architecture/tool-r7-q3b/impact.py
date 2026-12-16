"""Reconstruct Q4a inputs and prospective changes. Never open a sealed job."""
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
from collections import defaultdict

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = "482f269d84f4a676a0ca1b2a531c671f6e13fdec"
Q4 = HERE.parent/"tool-r7-q4a"
SHARED = "tools/internal/reservedwait/"


def module(name, path):
    spec = importlib.util.spec_from_file_location(name,path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


old = module("prior",Q4/"impact.py")
history = module("historical",HERE/"history.py")
git, check, sha, files, read = old.git, old.require, old.sha, old.files, old.read


def reconstruct():
    archive = Q4/"evidence/impact.json"
    check(history.sha(archive.read_bytes())+"  "+str(archive.relative_to(ROOT)) in
          (HERE/"baseline.txt").read_text().splitlines(), "Q4a pin")
    q4 = read(archive)
    check(git("rev-parse",BASE+":tools") == q4["tools_tree"], "Q4a tooling")
    sets = json.loads(gzip.decompress((old.OLD/"membership.json.gz").read_bytes()))
    changes = read(old.PREVIOUS/"sources.json")["sets"]
    baseline = {k:old.restore(v,changes[k]) for k,v in sets.items()}
    for k in ("reviewed","application","guard","ordinary_applicability"):
        baseline[k].update(q4["package"])
    baseline["guard"][old.PACKAGE] = ""
    check(len(baseline)==28 and set(baseline)==set(q4["selections"]), "selections")
    for key, value in baseline.items():
        check(sha(value)==q4["selections"][key]["after_sha256"], key)
    earlier = read(old.PREVIOUS/"prospective.json")
    common = old.restore(read(old.OLD/"prospective.json")["corrected"],earlier["shared"]) | q4["package"]
    check(len(common)==346 and sha(common)==q4["common"]["after_sha256"], "prior prospective")
    return q4, baseline, common, earlier


def report(before, after):
    return dict(**old.summary(before,after), added=sorted(after.keys()-before.keys()),
                removed=sorted(before.keys()-after.keys()),
                edited=sorted(k for k in before.keys() & after.keys() if before[k]!=after[k]))


def compiled(snapshot, system):
    # Same no-vendor topology as BUILD's staged snapshot, metadata only.
    fmt = '{{if not .Standard}}{{.Dir}} {{join .GoFiles " "}}{{end}}'
    cmd = ["go","list","-p=1","-deps","-buildvcs=false","-mod=readonly","-f",fmt,"."]
    rows = subprocess.check_output(cmd,cwd=snapshot/"tools/compilation-units",text=True,
                                   env=dict(os.environ,GOOS=system,GOARCH="arm64"))
    result = {}
    for row in rows.splitlines():
        directory,*names = row.split()
        for name in names:
            p = Path(directory)/name
            result[str(p.relative_to(snapshot))] = history.sha(p.read_bytes())
    return result


def adverse(key, expected, active):
    # Compare the complete source identity even if a producer recomputes
    # its own digest. The authoritative map comes from a separate selection.
    controls = {}
    def validate(candidate, claimed):
        return candidate == expected and history.digest(expected) == claimed
    check(validate(active,history.digest(active)), key+" intact")
    for p in sorted(k for k in expected if k.startswith(SHARED)):
        for action in ("omit","replace"):
            changed = active.copy()
            if action == "omit":
                del changed[p]
            else:
                changed[p] = history.sha(b"package reservedwait\n")
            controls[action+" "+p] = validate(changed,history.digest(changed))
    changed = active | {SHARED+"extra.go":history.sha(b"package reservedwait\n")}
    controls["add"] = validate(changed,history.digest(changed))
    check(len(controls)>=7 and not any(controls.values()),"accepted drift "+key)
    return controls


def audit(out):
    check(git("rev-parse",BASE+"^{tree}")=="0164e528dd20a82d5212a804039b65fee9badde2","base")
    git("merge-base","--is-ancestor",BASE,"HEAD")
    check(not git("status","--porcelain","--untracked-files=all","--","tools"),"dirty tooling")
    q4, before, common, previous = reconstruct()
    changed = set(git("diff","--no-renames","--name-only",BASE,"HEAD","--","tools").splitlines())
    tools = files(git("ls-tree","-r","--name-only","HEAD","--","tools").splitlines())
    original = {k:v for k,v in common.items() if k.startswith("tools/")}
    deltas = {p:[original.get(p),tools.get(p)] for p in sorted(original.keys()|tools.keys()) if original.get(p)!=tools.get(p)}
    check(set(deltas)==changed,"changed tooling")
    for p in changed:
        if p in tools:
            check(history.sha(history.git("show","HEAD:"+p))==tools[p],p)
        if p in original:
            check(history.sha(history.git("show",BASE+":"+p))==original[p],p)
    def update(m):
        return {p:tools[p] if p in changed else v for p,v in m.items() if p not in changed or p in tools}
    after = {k:update(m) for k,m in before.items()}
    for key in ("reviewed","application","guard","ordinary_applicability"):
        check(all(before[key][p]==v for p,v in original.items()),key)
        after[key].update(tools)
    after["guard"].update({SHARED:"",SHARED+"testkit/":""})
    declaration = (ROOT/"tools/internal/ctestsession/source.go").read_text().split("var application = []string{")[1].split("}")[0]
    roots = re.findall(r'"([^"]+)"',declaration)
    application = files(git("ls-tree","--name-only","-r","HEAD","--",*roots).splitlines())
    check(application==after["application"],"projection")
    check(files(after["reviewed"])==after["reviewed"],"reviewed")
    check(old.selected("darwin/arm64","ctest-session")==after["bootstrap"],"bootstrap")
    check('".github", "tools", "requirements-build.txt", "conan"' in
          (ROOT/"tests/differential/qualification_evidence.py").read_text(),"applicability selector")
    check(set(p for p in tools if p.startswith(SHARED)) ==
          {str(p.relative_to(ROOT)) for p in (ROOT/SHARED).rglob("*") if p.is_file()}, "untracked file")

    inputs = history.sources("HEAD",shared=True)
    check(inputs==files(inputs),"producer input bytes")
    observed = read(out/"first/snapshot.json")
    after["compilation-units"] = inputs
    check(observed["Digest"] == history.digest(inputs), "BUILD source digest")
    controls = {"BUILD":adverse("BUILD",inputs,observed["Sources"])}
    snapshot = out/"snapshot"
    for name in inputs:
        path = snapshot/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes((ROOT/name).read_bytes())
    for key in before:
        if key.startswith(("worker/","runner/")):
            kind,system,*arch = key.split("/")
            shared = {SHARED+"owner.go",SHARED+"observe.go",SHARED+"observe_"+system+".go"}
            want = after[key] | files(shared)
            if kind == "worker":
                want.update(files(["tools/internal/cteststage/retirement.go"]))
                actual = old.selected(system+"/"+arch[0],"ctest-junit")
            else:
                actual = compiled(snapshot,system)
            controls[key] = adverse(key,want,actual)
            after[key] = actual
    check(before["worker"]==before["worker/darwin/arm64"],"worker alias")
    after["worker"] = after["worker/darwin/arm64"]
    workflow = (ROOT/".github/workflows/ci.yml").read_text().replace(chr(92)+"\n"," ")
    selectors = [shlex.split(row) for row in re.findall(r'if git diff --quiet "\$BASE" HEAD -- (.*?); then',workflow)]
    check(list(map(len,selectors))==[24,30],"workflow selectors")
    hits = [git("diff","--name-only",BASE,"HEAD","--",*s).splitlines() for s in selectors]
    shared_after = files(p for p in common if not p.startswith("tools/")) | tools
    catalogue = read(ROOT/"tests/differential/qualification-associations.json")
    links = defaultdict(list)
    for form in catalogue["forms"]:
        for link in form["associations"]:
            if name:=link.get("observation_contract"):
                links[name].append(form["id"])
    records = {r["id"]:r for r in catalogue["observation_contracts"]}
    direct = {name:sha(row["sources"]) for name,row in records.items()}
    check(len(records)==459 and sha(direct)==q4["direct_sha256"], "direct catalogue")
    check(len(links)==29 and sum(map(len,links.values()))==36 and set(links)==set(q4["contracts"]), "links")
    check(not any(changed.intersection(r["sources"]) for r in records.values()), "direct change")
    projections = {}
    for name, forms in links.items():
        row = records[name]
        prior = q4["contracts"][name]
        own = files(row["sources"])
        check(sorted(forms)==sorted(prior["forms"]) and sha(own)==prior["direct"] and
              sha(row)==previous["contracts"][name]["reviewed_contract_sha256"], "contract "+name)
        diff = old.summary(common|own,shared_after|own)
        check(diff["before_sha256"]==prior["prospective"]["after_sha256"]!=diff["after_sha256"],"projection "+name)
        projections[name] = dict(forms=forms,direct=sha(own),prospective=diff)
    preflight = q4["preflight"]
    check(files([preflight["path"]])[preflight["path"]]==preflight["actual"]!=preflight["expected"],"A1.2")
    return dict(base=BASE, revision=git("rev-parse","HEAD"),tree=git("rev-parse","HEAD^{tree}"),
                tools_tree=git("rev-parse","HEAD:tools"),tool_delta=deltas,workflow_hits=hits,
                selections={k:report(before[k],v) for k,v in after.items()},application_sha256=history.digest(application),
                build_sha256=history.digest(inputs),source_mutations_accepted=controls,
                common=old.summary(common,shared_after),contracts=projections,direct_count=len(direct),direct_sha256=sha(direct),
                previous_failures=q4["previous_failures"],preflight=preflight,successors=[])


if __name__=="__main__":
    destination=Path(sys.argv[1])
    destination.write_text(json.dumps(audit(destination.parent),indent=2,sort_keys=True)+"\n")
