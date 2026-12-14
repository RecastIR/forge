"""Reopen pinned evidence as data only. No extraction or binary execution."""
import gzip
import hashlib
import json
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PINS = {
    "retirement": ("afe5209af0896f266e1ddb78521cb753bddf045d", 4, 2),
    "retirement-f1": ("9d714ca5143b59d6401995bb652bb3b427136dd6", 5, 3),
    "integration": ("935fdc641b03f3afeccabfa1ceb7d7275a1bf589", 5, 3),
}


def check(ok, label):
    if not ok:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(mapping):
    return sha(b"".join(p.encode()+b"\0"+v.encode()+b"\n" for p,v in sorted(mapping.items())))


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT)


def sources(rev, shared=False):
    dirs = {"tools/compilation-units", "tools/internal/research"}
    if shared:
        dirs.update(["tools/internal/reservedwait", "tools/internal/reservedwait/testkit"])
    llvm = "docs/research/compilation-units"
    paths = git("ls-tree","--name-only","-r",rev,"--","tools/go.mod",*sorted(dirs),llvm).decode().splitlines()
    inputs = {}
    for p in paths:
        directory, file = p.rsplit("/", 1)
        if (directory in dirs and file.endswith(".go") or
                directory == llvm and file.endswith(".ll") or p == "tools/go.mod"):
            inputs[p] = sha(git("show",rev+":"+p))
    return inputs


def load(label):
    name = f"docs/research/compilation-units/{label}/evidence.tar.gz"
    archive = ROOT/name
    frozen = (HERE/"baseline.txt").read_text().splitlines()
    check(sha(archive.read_bytes())+"  "+name in frozen, "archive drift")
    raw = {}
    with tarfile.open(archive,"r|gz") as stream:
        for entry in stream:
            if entry.isdir() or entry.name.startswith(("validation/", "development/", "checks/", "tool/")):
                continue
            path = entry.name.removeprefix("capture/")
            check(entry.isfile() and path != entry.name and path not in raw, "archive member")
            raw[path] = stream.extractfile(entry).read()
    rev, _, _ = PINS[label]
    tree = git("rev-parse", rev+"^{tree}").decode().strip()
    return raw, sources(rev), tree


def replay(label, data):
    raw, expected, tree = data
    rev, native, runner = PINS[label]
    n, p, b = (json.loads(raw[path]) for path in ("receipt.json","producer/receipt.json","producer/build.json"))
    names = (f"forge-build1-native-mechanism-v{native}", f"forge-build1-runner-build-v{runner}")
    check(n["schema"] == p["schema"] == names[0] and b["schema"] == names[1], "generation")
    check(n["status"] == "blocked" and p["status"] == "not_run" and not n["guest_semantics_qualified"]
          and [e["status"] for e in n["experiments"]] == ["blocked"]+["not_run"]*7, "historical verdict")
    producer = n["producer"]
    check(b["revision"] == producer["revision"] == rev and b["tree"] == producer["tree"] == tree, "foreign pin")
    check(n["inputs"] == p["inputs"] == b["sources"] == expected, "source inventory")
    check(producer["source_digest"] == b["source_digest"] == digest(expected), "digest")
    for folder, receipt in (("",n), ("producer/",p)):
        files = {path.removeprefix(folder):sha(content) for path,content in raw.items()
                 if path.startswith(folder) and path != folder+"receipt.json"}
        check({k[7:]:v for k,v in files.items() if k.startswith("inputs/")} == expected,"snapshot")
        check(files == receipt["retained_files"], "retained files")
    for a, path in ((producer["build_manifest"],"producer/build.json"), (producer["executable"],"producer/runner")):
        check(a == dict(path=path,sha256=sha(raw[path]),size=len(raw[path])), "artifact")
    check(b["executable"] == dict(producer["executable"],path="runner"), "executable binding")
    check(b["build_command"] == p["commands"][-1], "preparation")
    flags = f"-X main.builtSourceDigest={digest(expected)} -X main.builtRevision={rev} -X main.builtTree={tree}"
    if native == 5:
        flags += " -X main.builtSchemas="+"/".join(names)
    check(b["build_command"]["argv"][-4] == flags, "flags")
    commands = p["commands"]+n["commands"]
    check([c["label"] for c in commands] == ["build-revision","build-tree","build-source-state","tool-go",
                                             "build-runner","repository-revision"], "commands")
    for c in commands:
        t = c["ownership"]
        check(t["retired"] and t["primary"] == "exited" and not t["cancelled"] and
              c["passed"] and c["returncode"] == 0 and c["streams"] == "retained" and
              0 <= t["retirement_ns"] <= 10**9, "retirement")
        check([s["operation"] for s in t["steps"]] ==
              "acquire observe members settle seal reap absent release".split(), "observations")
        for step in t["steps"]:
            op = step["operation"]
            want = dict(operation=op)
            if op in ("observe","settle","reap"):
                want["exit"] = dict(code=0,signal=0)
            if op in ("members","settle"):
                want["members"] = [t["pid"]]
            check(step == want, "trace")
    return dict(schemas=names, revision=rev, tree=tree, inputs=len(expected), source_digest=digest(expected),
                runner=b["executable"]["sha256"], preparation=p["status"], status=n["status"], commands=len(commands))



def r7():
    archive = ROOT/"docs/research/compilation-units/integration/evidence.tar.gz"
    with tarfile.open(archive,"r:gz") as stream:
        saved = json.load(stream.extractfile("checks/integrated.sealed.json"))
    rev = PINS["integration"][0]
    check(saved["revision"] == rev and saved["Schema"] == 2 and saved["Target"] == "darwin/arm64", "R7 pin")
    official = json.loads(git("show",rev+":tools/ctest-junit-go-distributions.json"))
    check(saved["Release"] == official["go1.27.4"]["darwin/arm64"],"R7 distribution")
    def projection(key):
        paths = [p for files in saved[key]["Packages"].values() for p in files]
        check(len(paths)==len(set(paths)), "duplicate selection")
        return {p:sha(git("show",rev+":"+p)) for p in paths}
    launcher, worker = projection("Bootstrap"), projection("Compilation")
    check(len(launcher)==8 and len(worker)==54, "historical selection")
    def bound(revision, selected, sources):
        return (revision == rev and selected == worker and
                all(sources.get(p)==v for p,v in (launcher|selected).items()))
    check(bound(rev, worker, saved["sources"]), "historical worker")
    path = "tools/internal/cteststage/live_process.go"
    current = sha((ROOT/path).read_bytes())
    check(not bound(git("rev-parse","HEAD").decode().strip(),worker,saved["sources"]), "relabel")
    check(not bound(rev, worker|{path:current},saved["sources"]|{path:current}), "mixed worker")
    folder = HERE.parent/"tool-r7/evidence"
    sums = (folder/"SHA256SUMS").read_text().splitlines()
    captures = {}
    for mode in ("explicit","standard"):
        names = {}
        for case,count in (("dev-inventory",89),("sanitize-inventory",89),("release-registered",88),("release-inventory",7)):
            name = f"captures/{mode}-{case}.json.gz"
            data = (folder/name).read_bytes()
            check(sha(data)+"  "+name in sums,"R7 retained digest")
            names[case] = [r["name"] for r in json.loads(gzip.decompress(data))["tests"]]
            check(len(set(names[case]))==len(names[case])==count,"registration count")
            captures[name] = dict(sha256=sha(data),count=count)
        check(set(names["release-inventory"]) < set(names["release-registered"]),"Release subset")
    return dict(revision=rev,worker=saved["Worker"]["SHA256"],inputs=digest(worker),
                captures=captures,rejected=["relabel","mixed worker"])


def main():
    all_data = {label:load(label) for label in PINS}
    result = {label:replay(label,data) for label,data in all_data.items()}
    refusals = {}
    for label, (raw, inputs, tree) in all_data.items():
        other = "retirement-f1" if label == "integration" else "integration"
        for case in ("relabel","mixed","foreign","missing","verdict","contradiction"):
            changed = raw.copy()
            receipt = json.loads(raw["receipt.json"])
            if case == "relabel":
                receipt["schema"] = "forge-build1-native-mechanism-v"+("5" if label=="retirement" else "4")
            elif case == "mixed":
                changed["producer/receipt.json"] = all_data[other][0]["producer/receipt.json"]
            elif case == "foreign":
                changed = all_data[other][0].copy()
                receipt = json.loads(changed["receipt.json"])
            elif case == "missing":
                del changed["inputs/tools/compilation-units/observe_darwin.go"]
            elif case == "verdict":
                receipt["status"] = "passed"
            else:
                receipt["commands"][0]["ownership"]["steps"][5]["exit"]["code"] = 7
            receipt["retained_files"] = {k:sha(v) for k,v in changed.items() if k!="receipt.json"}
            changed["receipt.json"] = json.dumps(receipt).encode()
            try:
                replay(label,(changed,inputs,tree))
            except ValueError as error:
                refusals[label+"/"+case] = str(error)
            else:
                raise ValueError("accepted "+case)
    return dict(pinned=result, rejected=refusals, R7=r7())


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(main(),sort_keys=True,indent=2)+"\n")
