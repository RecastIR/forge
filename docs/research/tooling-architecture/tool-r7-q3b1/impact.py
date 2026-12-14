"""Q3b.1 source reassessment. Never opens a sealed job or changes a gate.

Reuses the superseded Q3b reconstruction and helpers unchanged. Extends
the audit to deltas under .github, which belong to the application,
guard, reviewed and ordinary applicability selections.
"""
import importlib.util
import json
from pathlib import Path
import re
import shlex
import sys
from collections import defaultdict

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORKFLOW = ".github/workflows/compilation-units-native.yml"
SCOPES = ("reviewed", "application", "guard", "ordinary_applicability")


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


prior = module("q3b_impact", HERE.parent/"tool-r7-q3b/impact.py")
old, history = prior.old, prior.history
git, check, sha, files, read = old.git, old.require, old.sha, old.files, old.read
BASE, SHARED = prior.BASE, prior.SHARED


def changed_under(root):
    return set(git("diff", "--no-renames", "--name-only", BASE, "HEAD", "--", root).splitlines())


def audit(out):
    check(git("rev-parse", BASE+"^{tree}") == "0164e528dd20a82d5212a804039b65fee9badde2", "base")
    git("merge-base", "--is-ancestor", BASE, "HEAD")
    check(not git("status", "--porcelain", "--untracked-files=all", "--", "tools", ".github"), "dirty inputs")
    q4, before, common, previous = prior.reconstruct()
    changed = changed_under("tools")
    workflow = changed_under(".github")
    check(workflow == {WORKFLOW}, "workflow delta")
    tools = files(git("ls-tree", "-r", "--name-only", "HEAD", "--", "tools").splitlines())
    original = {k: v for k, v in common.items() if k.startswith("tools/")}
    deltas = {p: [original.get(p), tools.get(p)] for p in sorted(original.keys() | tools.keys())
              if original.get(p) != tools.get(p)}
    check(set(deltas) == changed, "changed tooling")
    for p in changed:
        if p in tools:
            check(history.sha(history.git("show", "HEAD:"+p)) == tools[p], p)
        if p in original:
            check(history.sha(history.git("show", BASE+":"+p)) == original[p], p)
    # The workflow is outside the shared prospective map. It is edited in
    # place in each selection that already contains it.
    github = {}
    for p in sorted(workflow):
        github[p] = [history.sha(history.git("show", BASE+":"+p)), files([p])[p]]
        check(github[p][1] == history.sha(history.git("show", "HEAD:"+p)) and p not in common, p)
    holders = sorted(k for k, m in before.items() if workflow & m.keys())
    check(holders == sorted(SCOPES), "workflow selections")

    def update(m):
        return {p: tools[p] if p in changed else v for p, v in m.items() if p not in changed or p in tools}
    after = {k: update(m) for k, m in before.items()}
    for key in SCOPES:
        check(all(before[key][p] == v for p, v in original.items()), key)
        after[key].update(tools)
        for p, (a, b) in github.items():
            check(before[key][p] == a, key+" workflow preimage")
            after[key][p] = b
    after["guard"].update({SHARED: "", SHARED+"testkit/": ""})
    declaration = (ROOT/"tools/internal/ctestsession/source.go").read_text().split("var application = []string{")[1].split("}")[0]
    roots = re.findall(r'"([^"]+)"', declaration)
    application = files(git("ls-tree", "--name-only", "-r", "HEAD", "--", *roots).splitlines())
    check(application == after["application"], "projection")
    check(files(after["reviewed"]) == after["reviewed"], "reviewed")
    check(old.selected("darwin/arm64", "ctest-session") == after["bootstrap"], "bootstrap")
    check('".github", "tools", "requirements-build.txt", "conan"' in
          (ROOT/"tests/differential/qualification_evidence.py").read_text(), "applicability selector")
    check(set(p for p in tools if p.startswith(SHARED)) ==
          {str(p.relative_to(ROOT)) for p in (ROOT/SHARED).rglob("*") if p.is_file()}, "untracked file")

    inputs = history.sources("HEAD", shared=True)
    check(inputs == files(inputs), "producer input bytes")
    observed = read(out/"first/snapshot.json")
    after["compilation-units"] = inputs
    check(observed["Digest"] == history.digest(inputs), "BUILD source digest")
    controls = {"BUILD": prior.adverse("BUILD", inputs, observed["Sources"])}
    snapshot = out/"snapshot"
    for name in inputs:
        path = snapshot/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((ROOT/name).read_bytes())
    for key in before:
        if key.startswith(("worker/", "runner/")):
            kind, system, *arch = key.split("/")
            shared = {SHARED+"owner.go", SHARED+"observe.go", SHARED+"observe_"+system+".go"}
            want = after[key] | files(shared)
            if kind == "worker":
                want.update(files(["tools/internal/cteststage/retirement.go"]))
                actual = old.selected(system+"/"+arch[0], "ctest-junit")
            else:
                actual = prior.compiled(snapshot, system)
            controls[key] = prior.adverse(key, want, actual)
            after[key] = actual
    check(before["worker"] == before["worker/darwin/arm64"], "worker alias")
    after["worker"] = after["worker/darwin/arm64"]
    text = (ROOT/".github/workflows/ci.yml").read_text().replace(chr(92)+"\n", " ")
    selectors = [shlex.split(row) for row in re.findall(r'if git diff --quiet "\$BASE" HEAD -- (.*?); then', text)]
    check(list(map(len, selectors)) == [24, 30], "workflow selectors")
    hits = [git("diff", "--name-only", BASE, "HEAD", "--", *s).splitlines() for s in selectors]
    shared_after = files(p for p in common if not p.startswith("tools/")) | tools
    catalogue = read(ROOT/"tests/differential/qualification-associations.json")
    links = defaultdict(list)
    for form in catalogue["forms"]:
        for link in form["associations"]:
            if name := link.get("observation_contract"):
                links[name].append(form["id"])
    records = {r["id"]: r for r in catalogue["observation_contracts"]}
    direct = {name: sha(row["sources"]) for name, row in records.items()}
    check(len(records) == 459 and sha(direct) == q4["direct_sha256"], "direct catalogue")
    check(len(links) == 29 and sum(map(len, links.values())) == 36 and set(links) == set(q4["contracts"]), "links")
    check(not any((changed | workflow).intersection(r["sources"]) for r in records.values()), "direct change")
    projections = {}
    for name, forms in links.items():
        row = records[name]
        earlier = q4["contracts"][name]
        own = files(row["sources"])
        check(sorted(forms) == sorted(earlier["forms"]) and sha(own) == earlier["direct"] and
              sha(row) == previous["contracts"][name]["reviewed_contract_sha256"], "contract "+name)
        diff = old.summary(common | own, shared_after | own)
        check(diff["before_sha256"] == earlier["prospective"]["after_sha256"] != diff["after_sha256"], "projection "+name)
        projections[name] = dict(forms=forms, direct=sha(own), prospective=diff)
    preflight = q4["preflight"]
    check(files([preflight["path"]])[preflight["path"]] == preflight["actual"] != preflight["expected"], "A1.2")
    return dict(base=BASE, revision=git("rev-parse", "HEAD"), tree=git("rev-parse", "HEAD^{tree}"),
                tools_tree=git("rev-parse", "HEAD:tools"), github_tree=git("rev-parse", "HEAD:.github"),
                tool_delta=deltas, github_delta=github, workflow_hits=hits,
                selections={k: prior.report(before[k], v) for k, v in after.items()},
                application_sha256=history.digest(application),
                build_sha256=history.digest(inputs), source_mutations_accepted=controls,
                common=old.summary(common, shared_after), contracts=projections, direct_count=len(direct),
                direct_sha256=sha(direct), previous_failures=q4["previous_failures"], preflight=preflight,
                successors=[])


def compare(result):
    # Relate each prospective identity to the superseded campaign's value.
    superseded = read(HERE.parent/"tool-r7-q3b/evidence/impact.json")
    return {name: dict(superseded=superseded["contracts"][name]["prospective"]["after_sha256"],
                       corrected=row["prospective"]["after_sha256"])
            for name, row in result["contracts"].items()}


if __name__ == "__main__":
    destination = Path(sys.argv[1])
    result = audit(destination.parent)
    result["superseded_prospective"] = compare(result)
    destination.write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
