"""Refresh TOOL.0's static witnesses on two new Git trees, including archived code."""
import collections
import csv
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from stage import HERE, PIN, BASE

TOOL = HERE.parent
OUT = HERE / "inventory"


def classify(path, component):
    p = Path(path)
    if path == "conanfile.py":
        return 6
    if path.endswith((".py.txt", ".py.gz")) or "/historical/" in path or "/evidence/" in path:
        return 5
    if p.name.startswith("test_") or "fixtures" in path or "controls" in path:
        return 3
    if ("/reference/" in path or "reference" in p.stem or p.name in
            {"pilot.py", "windows_probe.py", "wine_probe.py", "windows_semantics.py", "model_semantics.py"}):
        return 4
    if p.stem.startswith(("historical", "replay", "preserve_history", "baseline_reproduction", "followup_reproduction")):
        return 5
    if (p.name in {"style.py", "lint.py", "workflow.py", "ci_host.py", "process_execution.py",
                   "qualify-native-ctest.py", "qualify-macos-sanitizers.py", "provision_ctest_junit.py",
                   "run.py", "native.py", "process_owner.py", "differential.py", "campaign.py",
                   "campaign_execution.py", "build.py", "sitecustomize.py", "profile_ownership.py", "local.py"}
            or p.stem.startswith(("capture", "measure", "bench", "local_", "probe", "build_archive"))
            and "contract" not in p.stem):
        return 1
    if path.startswith("tests/integration/") and p.stem in {"cli_case", "image_scaling", "native_inputs", "pe_layout"}:
        return 3
    if component in {"tool-r1-history", "patch", "budgets", "frozen-source", "build1-snapshots", "host-snapshots"}:
        return 5
    return 2


def embedded_class(src):
    if src == ".github/workflows/ci.yml" or src == "tests/differential/qualification_evidence.py":
        return 2
    if "test_" in src:
        return 3
    if src.startswith("docs/research/"):
        return 5
    return 1


def rows(folder, name):
    with (folder / (name+".tsv")).open() as f:
        return list(csv.reader(f, delimiter="\t"))[1:]


def table(name, header, data):
    with (OUT / (name+".tsv")).open("w") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(header.split())
        w.writerows([v if v != "" else "-" for v in r] for r in data)


def refresh(rev, folder):
    # Reuse the path, workflow, AST and recursive archive walkers only. Their
    # original count assertions and unrelated historical CI.5 audit stay pinned.
    source = (TOOL / "reproduce.py.txt").read_text()
    source = source[:source.index("# Check the historical receipts")]
    source = source[:source.index("assert len(paths)")] + source[source.index('table("paths.tsv"'):]
    source = source.replace("67db398bc3939d45ea206eb7a12df852a5bb76f8", rev)
    components = json.loads((TOOL / "components.json").read_text())
    components.insert(0, dict(id="tool-r1-history", paths=["docs/research/tooling-architecture/*"]))
    (folder / "components.json").write_text(json.dumps(components))
    script = folder / "walker.py"
    script.write_text(source)
    subprocess.run([sys.executable, script, "--output", folder], cwd=TOOL.parents[2], check=True)
    callers = collections.defaultdict(set)
    external = collections.defaultdict(set)
    for src, line, kind, target in rows(folder, "references"):
        if target.endswith(".py") and "documentation" not in kind:
            callers[target].add(src+":"+line)
    pins = {}
    for path, _, sha, size, component, _, role in rows(folder, "paths"):
        if path.endswith((".py", ".py.gz", ".py.txt")):
            if path.endswith(".py"):
                body = subprocess.check_output(["git", "show", rev+":"+path], cwd=TOOL).decode()
                external[path].update(re.findall(r"(?m)^\s*(?:import|from) (unicorn(?:_reference)?|conan)\b", body))
            pins[path] = (sha, size, component, classify(path, component),
                          ",".join(sorted(external[path])), ",".join(sorted(callers[path])))
    return pins


def main():
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        main = refresh(BASE, folder)
        table("python", "path blob bytes TOOL0_group class ecosystem caller_witnesses",
              [(p, *v) for p, v in main.items()])
        table("archives", "class container member bytes sha256",
              [(5, *r) for r in rows(folder, "archived-sources") if r[1].endswith((".py", ".py.txt"))])
        table("embedded", "class source line witness",
              [(embedded_class(src), src, line, witness) for src, line, witness in rows(folder, "embedded")
               if re.search(r"python|\bPY\b|import |from ", witness)])
        candidate = refresh(PIN, folder)
        table("candidate", "path main_blob candidate_blob class caller_witnesses",
              [(p, main.get(p, ["-"])[0], candidate.get(p, ["-"])[0], (candidate.get(p) or main[p])[3],
                (candidate.get(p) or main[p])[-1]) for p in sorted(set(main) | set(candidate))
               if main.get(p) != candidate.get(p)])
        print(collections.Counter(v[3] for v in main.values()))


if __name__ == "__main__":
    main()
