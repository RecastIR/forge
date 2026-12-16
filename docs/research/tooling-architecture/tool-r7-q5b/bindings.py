"""Pin local objects, the accepted Q4a export and Q5a.2 readbacks."""
import ast
import os
import shlex
from pathlib import Path
import re

from wire import (FREEZE, HERE, LIMITS, MIB, Q5, SELF, SOURCES,
                  blob, encode, file, git, load, need, parse, sha, trusted_root)


def revision(role):
    return SOURCES["roles"][role]["commit"]


def clean(path):
    need(not git("status", "--porcelain=v1", "--untracked-files=all", cwd=path), "dirty checkout")


def sources(checkout, *, measured):
    from baseline import binding
    binding()
    clean(checkout)
    need(git("rev-parse", "HEAD", cwd=checkout).decode().strip() == revision("q5a"), "Q5a checkout")
    last = git("log", "-1", "--format=%H", "HEAD", "--", str(Q5)+"/*.py", cwd=checkout)
    need(last.decode().strip() == revision("reader"), "Q5a reader")
    need(git("merge-base", "--all", revision("q5a"), revision("candidate")).decode().split()
         == [revision("base")], "original fork")
    need(git("rev-parse", FREEZE+"^").decode().strip() == revision("candidate"), "freeze ancestry")
    need(git("merge-base", FREEZE, "HEAD").decode().strip() == FREEZE, "missing freeze")
    for role, identity in SOURCES["roles"].items():
        current = git("show", "-s", "--format=%H %T %P", identity["commit"]).decode().split()
        need(current == [identity["commit"], identity["tree"], *identity["parents"]], role)
        for name in identity.get("files", {}):
            raw = blob(role, name)
            if role in ("candidate", "q5a"):
                path = (checkout if role == "q5a" else Path.cwd()) / name
                need(file(path, 12*MIB) == raw, name)
    for role in ("policy", "q4a"):
        need(git("merge-base", revision(role), FREEZE).decode().strip() == revision(role), role)
    paths = git("ls-tree", "-r", "--name-only", FREEZE, "--", SELF).decode().splitlines()
    need(len(paths) == 5, "freeze membership")
    for path in paths:
        need(file(HERE/Path(path).name) == git("show", FREEZE+":"+path), "changed freeze " + path)
    if measured:
        clean(Path.cwd())
        need(SELF.resolve() == HERE, "source root")
        members = git("ls-tree", "-r", "--name-only", "HEAD", "--", SELF).decode().splitlines()
        for path in members:
            if Path(path).parent == SELF:
                need(file(Path(path)) == git("show", "HEAD:"+path), path)
        need(set(p.name for p in HERE.iterdir() if p.suffix in (".py", ".go")) ==
             {Path(p).name for p in members if Path(p).suffix in (".py", ".go")}, "source closure")

    plan = parse(blob("history", "docs/research/application-workloads/a2-rec2b1c/plan.json"))
    need(plan["watchdog_target_seconds"] == LIMITS["watchdog_target_seconds"], "target drift")
    for key, n in plan["workers"].items():
        need(n == LIMITS["workers"].get(key, LIMITS["differential_workers"]), key)
    workflow = blob("parent", ".github/workflows/ci.yml").decode()
    for name, seconds in LIMITS["job_seconds"].items():
        job = re.split(r"^  [a-z0-9-]+:", workflow.split("\n  "+name+":\n")[1], flags=re.M)[0]
        need("timeout-minutes: "+str(seconds//60) in job, name)
    need("CMAKE_BUILD_PARALLEL_LEVEL: '3'" in workflow and LIMITS["build_workers"] == 3, "build workers")
    need(b"FORGE_DIFF_JOBS: '4'" in blob("parent", ".github/actions/differential-test/action.yml"),
         "differential partition")
    need(b"--timeout 900" in blob("parent", "tools/test-forge.sh"), "matched fallback")


def impact():
    candidate = revision("candidate")
    paths = git("diff", "--name-only", candidate, "HEAD").decode().splitlines()
    need(paths and all(p.startswith(str(SELF)+"/") for p in paths), "outside experiment")
    need(not git("diff", "--check", candidate+"...HEAD"), "diff")
    root = Path("tools/internal/ctestsession/source.go")
    go = file(root).decode().split("var application = []string{")[1].split("\n}")[0]
    roots = re.findall(r'"([^"]+)"', go)
    need(len(roots) >= 24 and "tools" in roots and "tests" in roots, "application closure")
    owners = [Path(p) for p in ("tests/differential/campaign_evidence.py",
              "docs/research/cpu3d-sequences/capture_producer.py",
              ".github/actions/shared-scalar-qualification/action.yml",
              "tools/ctest-junit/selections.json", "tools/ctest-junit-go-distributions.json")]
    for path in paths:
        need(not any(path == p or path.startswith(p+"/") for p in roots), path)
    need(all(SELF.name.encode() not in file(p) for p in owners), "new binding")
    # Read the static path lists without importing the application.
    capture = file(owners[1]).decode().split("def source_paths(",1)[1].split("def sources(",1)[0]
    declared = file(owners[0]).decode().split("def source_paths(",1)[1].split("def artifact(",1)[0]
    references = set()
    for code in (capture, declared):
        for item in ast.walk(ast.parse("def source_paths("+code)):
            if isinstance(item,ast.Constant) and isinstance(item.value,str) and "/" in item.value:
                references.add(item.value)
    references.update(("compiler", "cmake", "CMakeLists.txt"))
    need("REFERENCE_STAGE_OWNER" in declared and "capture_producer.source_paths()" in declared,
         "campaign dependency")
    references.add("docs/research/guest-instruction-qualification/execution_evidence.py")
    need(len(references) >= 30 and not git("diff","--name-only",candidate,"HEAD","--",*sorted(references)),
         "campaign closure")
    ci = file(Path(".github/workflows/ci.yml")).decode()
    shared = file(owners[2]).decode()
    filters = re.findall(r'git diff --quiet "\$BASE" HEAD -- (.*?); then',ci,re.S)
    filters += re.findall(r'git diff --name-only "\$base" HEAD -- (.*?)\)',shared,re.S)
    need(len(filters)==3, "capture filters")
    count = []
    for group in filters:
        pattern = shlex.split(group.replace(chr(92)+chr(10)," "))
        need(pattern and not git("diff","--name-only",candidate,"HEAD","--",*pattern), "capture selected")
        count.append(len(pattern))
    workflows = sorted(Path(".github/workflows").glob("*.yml"))
    for path in workflows:
        doc = file(path).decode()
        need("codex/tool-r7-q5b" not in doc and "codex/tool-r2-r3-base" not in doc, path)
    return dict(paths=paths, application_roots=roots, capture_filters=count,
                campaign_roots=sorted(references), unchanged={
        str(p): sha(file(p)) for p in [root, *owners, *workflows]})


def files_under(root, maximum):
    trusted_root(root)
    entries = set()
    for folder, folders, names in os.walk(root, onerror=lambda error: fail(error)):
        for part in folders:
            need(not (Path(folder)/part).is_symlink(), "symlink beneath input")
        for part in names:
            path = Path(folder)/part
            need(not path.is_symlink(), "symlink in input")
            entries.add(path.relative_to(root).as_posix())
            need(len(entries) <= maximum, "extra files")
    return entries


def fail(error):
    raise error


def check_export(root, reference):
    index = load(reference)
    need(file(root/"index.json") == file(reference), "replay index")
    records = root/"records"
    need(files_under(records, len(index)) == set(index), "record set")
    for path, spec in index.items():
        data = file(records/path, 32*MIB)
        need({"sha256":sha(data), "size":len(data)} == spec, path)


def monitor(root, kind):
    d = load(root/"resources.json")
    need(d["complete"] is True and d["name"] == kind and d["samples"] > 0
         and d["seconds"] < 1740 and d["combined_peak_bound_bytes"] < 768*MIB
         and d["sampled_scratch_bytes"] < 448*MIB, kind)
    return d


def relocated(path):
    trusted_root(path)
    need(path.parts[-2:] == ("relocated","bundles") and
         not os.path.lexists(path.parents[1]/"generated"), "original location")


class Inputs:
    def __init__(self, args):
        self.checkout, self.bundles, self.replay, self.negatives, self.bad, self.partial = map(Path, args)
        self.records = self.replay/"records"
        self.evidence = self.checkout/Q5/"evidence"

    def verify(self, measured=True):
        for path in (self.checkout, self.replay, self.bad, self.partial):
            trusted_root(path)
        relocated(self.bundles)
        relocated(self.negatives)
        sources(self.checkout, measured=measured)
        sums = file(self.evidence/"SHA256SUMS").decode().splitlines()
        published = files_under(self.evidence, len(sums)+1) - {"SHA256SUMS"}
        need([sha(file(self.evidence/p))+"  "+p for p in sorted(published)] == sums, "Q5a publication")
        check_export(self.replay, self.evidence/"replay-index.json")
        monitor(self.replay, "replay")
        monitor(self.negatives.parents[1], "q5b-fixtures")
        if (self.bundles.parents[1]/"index.json").exists():
            check_export(self.bundles.parents[1], self.evidence/"index.json")
        verdict = load(self.records/"verdict.json")
        need(verdict["reader"] == revision("reader") and verdict["tree"] == SOURCES["roles"]["reader"]["tree"]
             and file(self.records/"verdict.json") == file(self.evidence/"verdict.json"), "Q5a report")
        history = verdict["profiles"]["history"]
        need((history["semantic"], history["completeness"], history["settlement"]) ==
             ("failed", "incomplete", "UNCONFIRMED"), "history")
        controls = {entry["id"]: entry for entry in map(parse, file(self.evidence/"controls.jsonl").splitlines())}
        need(len(controls) == 132, "Q5a control catalogue")
        for name, key, run in (("witness","C08.post-watchdog",self.bad),
                               ("jump","C10.sanitize-partial",self.partial)):
            monitor(run, "check")
            control = controls[key]
            altered = self.negatives/name
            trusted_root(altered)
            archive = file(altered/"receipts.zip", 32*MIB)
            need(sha(archive) == control["zip_sha256"], key+" archive")
            result = load(run/"records"/(name+".json"))
            need(sha(encode(result)) == control["rejected"] and result["accepted"] is False and
                 result["completeness"] == "incomplete" and result["semantic"] == "unassessed" and
                 result["settlement"] == "unknown" and not result["claim_clearance"] and
                 result["discrepancies"][0] == control["first"], key+" reader")
        return verdict
