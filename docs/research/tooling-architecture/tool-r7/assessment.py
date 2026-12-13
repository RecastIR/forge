"""Compare R7 sources and qualification evidence. No contract or baseline writes."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ["OUT"])
sys.path.insert(0, str(HERE.parent / "tool-r4"))
from assess import (ASSOCIATIONS, DEPENDENCY, ROOT, assertions, changes, digest, identity,
                    native, proposal, relative, snapshot)
from qualification import contract_projection, observation_projection

git = proposal.prior["git"]
MAIN = "c2d0bf92e0e98f3f2ac95ba9e53e7fa93e548fc6"
BASE = "356a63169d9c7c60c60078068fb8c69a6b99923c"
MERGE = "34dcad2e1b13c1280f8babc14783b9f22aa2cb8a"
TESTED = os.environ["WORKER_REV"]
REFS = dict(main=MAIN, base=BASE, reconciled=MERGE, r7=TESTED)
LEDGER = "docs/research/tooling-architecture/tool-r6-1/evidence/qualification.json"
PATCH = "docs/research/tooling-architecture/tool-r6/handoff.py"


def load(name):
    return json.loads((OUT / name).read_bytes())


def files(revision, *roots):
    return set(git("ls-tree", "-r", "--name-only", revision, "--", *roots).decode().splitlines())


def changed(a, b):
    return set(git("diff", "--no-renames", "--name-only", a, b).decode().splitlines())


def regression(prior):
    result = {}
    for suite, count in (("test_coverage", 9), ("test_qualification_evidence", 4)):
        old = prior[suite]
        runs = {}
        for label in ("main", "base", "r7"):
            log = OUT / f"{label}.{suite}.log"
            rows = assertions(log)
            methods = re.findall(r"^test_\w+ \((__main__\.[^)]+)\)", log.read_text(), re.M)
            assert len(set(methods)) == len(methods) == rows["tests"]
            assert identity(methods) == old["ordered_methods_sha256"]
            assert rows == old["main" if label == "main" else "r61"], (label, suite, rows)
            assert rows["failing_assertions"] == (0 if label == "main" else count)
            runs[label] = dict(log_sha256=digest(log.read_bytes()), tests=rows["tests"],
                               failing_assertions=rows["failing_assertions"], failing_methods=rows["failing_methods"])
        result[suite] = dict(runs=runs, ordered_methods_sha256=identity(methods),
                             base_and_r7_failures=rows["failures"])
    return result


def inherited():
    previous = json.loads(git("show", BASE + ":" + LEDGER))
    prior = json.loads(git("show", BASE + ":" + previous["inherited"]))["projection"]
    names = set(prior["paths"]) | set(previous["delta"])
    accepted = snapshot(BASE, names)
    assert changes(prior["paths"], accepted) == previous["delta"]
    assert len(accepted) == previous["count"] == 402 and identity(accepted) == previous["sha256"]
    assert not names & changed(BASE, MERGE)
    for ref in REFS.values():
        assert snapshot(ref, set(prior["protected"])) == prior["protected"]
    catalog = json.loads(git("show", MAIN + ":" + ASSOCIATIONS))
    rows = observation_projection(catalog)
    assert len(rows) == previous["retained"] == 459
    assert contract_projection(catalog) == prior["form_digests"]
    selected = {r["id"]: r["contract_sha256"] for r in rows if r["active"]}
    assert selected == {r["id"]: r["contract_sha256"] for r in prior["contracts"]}
    contracts = {r["id"]: r for r in catalog["observation_contracts"] if r["id"] in selected}
    active = {p: h for r in contracts.values() for p, h in r["sources"].items()}
    assert len(active) == 134 and active == snapshot(MAIN, set(active))
    assert sorted(changes(active, {p: accepted[p] for p in active})) == previous["direct"]
    return previous, prior, accepted, contracts, active


def guard_inputs():
    # Expand the selected roots against Git, including each directory entry.
    # Require the production inputs independently of the live session receipt.
    source = git("show", TESTED + ":tools/internal/ctestsession/source.go").decode()
    group = source.split("var application = []string{", 1)[1].split("}", 1)[0]
    roots = set(re.findall(r'"([^"]+)"', group))
    assert {"Makefile", "CMakeLists.txt", "CMakePresets.json", "cli", "compiler", "runtime", "tests",
            "cmake", "conan", "conan.lock", "conanfile.py", "requirements-build.txt", "tools", ".github"} <= roots
    app = files(TESTED, *sorted(roots))
    assert {"cmake/build_guard.py", "cmake/ctest_owner.py", "tests/integration/test_build_guard.py",
            "tests/integration/probe_process_interpreter.py", *proposal.PROCESS} <= app
    paths = snapshot(TESTED, app | {DEPENDENCY, PATCH})
    assert len(paths) == len(app) + 2
    directories = {str(d) + "/" for p in app for d in Path(p).parents if str(d) in roots or
                   any(str(d).startswith(r + "/") for r in roots)}
    application = sha256("".join(f"{p}\0{paths[p]}\n" for p in sorted(app)).encode()).hexdigest()
    return paths, dict.fromkeys(directories, "") | paths, application


def executable(expected, previous):
    live = load("live-guard.json")
    assert live["revision"] == TESTED and live["sources"] == expected
    worker = live["worker"]
    assert re.fullmatch("[a-f0-9]{64}", worker) and worker != previous["worker"]
    records = {"live-guard.json": digest((OUT / "live-guard.json").read_bytes())}
    inputs = {}
    for name, field in (("offline.json", "executable"), ("stage-session.json", "worker")):
        if (OUT / name).is_file():
            evidence = load(name)
            assert (evidence["revision"], evidence[field]) == (TESTED, worker)
            records[name] = digest((OUT / name).read_bytes())
    if "offline.json" in records:
        for name, target in load("offline.json")["targets"].items():
            selected = target["selected"]
            assert selected and all(expected[p] == h for p, h in selected.items())
            inputs[name] = dict(files=len(selected), sha256=identity(selected))
    if (OUT / "lifecycle.json").is_file():
        lifecycle = load("lifecycle.json")
        seen = lifecycle["observations"]
        assert (lifecycle["head"], seen["valid"]["sha256"]) == (TESTED, worker)
        contract = seen["combined dependency contract"]
        assert contract["ReviewSHA"] == expected[DEPENDENCY]
        for stage in ("Bootstrap", "Compilation"):
            selected = {p: expected[p] for group in contract[stage]["Packages"].values() for p in group}
            inputs[stage] = dict(files=len(selected), sha256=identity(selected),
                                 standard_sha256=contract[stage]["StandardSHA"])
        records["lifecycle.json"] = digest((OUT / "lifecycle.json").read_bytes())
    return dict(previous=previous["worker"], sha256=worker, records=records, inputs=inputs)


def research_scopes():
    # Follow R4's discovery lists. The shell launcher belongs to the guard even
    # where a historical producer only bound its Go sources and fixtures.
    groups = {"shared_scalar": set(proposal.prior["SHARED_SCALAR_FILES"])}
    groups["shared_scalar"].update(p for p in files(TESTED, *proposal.prior["SHARED_SCALAR_DIRS"])
                                   if not p.endswith(".md"))
    for tool in ("compilation-units", "block-recovery"):
        members = files(TESTED, "tools/" + tool, "tools/internal/research")
        groups[tool] = {"tools/go.mod"} | {p for p in members if p.endswith(".go") and
                                           str(Path(p).parent) in {"tools/" + tool, "tools/internal/research"}}
    manifest = "docs/research/block-recovery/fixtures/manifest-v2.json"
    fixtures = json.loads(git("show", TESTED + ":" + manifest))["fixtures"]
    groups["block-recovery"].update([manifest, *(s["specimen"]["path"] for s in fixtures if s.get("specimen"))])
    groups["compilation-units"].update(relative(p) for p in ROOT.glob("docs/research/compilation-units/*.ll"))
    return groups


def owner_scopes(previous, paths):
    # Preserve the independent owners' actual lists, including historical versions.
    managed = proposal.managed_owner()
    selectors = {relative(Path(m.__file__).resolve()) for m in (managed, native, proposal.pilot)}
    for definition in selectors | set(previous["build"]):
        assert digest((ROOT / definition).read_bytes()) == paths[definition], definition
    static = {name: set(getattr(managed, name)) for name in previous["owners"] if name.endswith("SOURCE_PATHS")}
    static["native_differential"] = {relative(p) for p in native.shared_sources() if p.is_file()}
    prior_owners = json.loads(git("show", BASE + ":" + previous["inherited"]))["owner_inputs"]
    research = research_scopes()
    static.update(research)
    dynamic = {}
    for definition in previous["build"]:
        # Isolate similarly named imports from the individual capture modules.
        scopes = subprocess.check_output([
            sys.executable, "-B", "-c",
            "import json,runpy,sys; from pathlib import Path; sys.path.insert(0,str(Path(sys.argv[1]).parent)); "
            "print(json.dumps(runpy.run_path(sys.argv[1])['SOURCE_SCOPE']))", definition], cwd=ROOT)
        dynamic[definition] = json.loads(scopes)
    dynamic["pilot"] = list(proposal.pilot.SOURCE_SCOPE) + list(proposal.pilot.PRODUCERS)
    result = {}
    for name in [*static, *dynamic]:
        maps = {label: snapshot(rev, static[name] if name in static else files(rev, *dynamic[name]))
                for label, rev in REFS.items()}
        if name in research:
            assert identity(maps["base"]) == prior_owners[name]["combined"]
            assert identity(maps["main"]) == prior_owners[name]["main"]
        elif name != "pilot":
            prior = (previous["owners"] | previous["build"])[name]
            assert identity(maps["base"]) == prior["after"] and len(maps["base"]) == prior["count"], name
        else:
            assert sorted(changes(maps["main"], maps["reconciled"])) == previous["pilot"]
        result[name] = dict(revisions={k: dict(count=len(v), sha256=identity(v)) for k, v in maps.items()},
                            incoming=sorted(changes(maps["base"], maps["reconciled"])),
                            r7=sorted(changes(maps["reconciled"], maps["r7"])),
                            from_main=sorted(changes(maps["main"], maps["r7"])))
    return result


def validate(previous, contracts, paths):
    # The ordinary differential cases have three extra affected comparison sources.
    # Check each exact observer, including all changed digests and no extra identities.
    reports = {mode: load(mode + ".json") for mode in ("structural", "historical")}
    assert reports["historical"]["evidence"]["target_revision"] == TESTED
    assert reports["historical"]["observation_contracts"] == reports["structural"]["observation_contracts"]
    groups = {}
    for row in reports["historical"]["observation_contracts"]:
        contract = contracts[row["id"]]
        assert row["contract_sha256"] == identity(contract)
        delta = [dict(identity="source:" + p, reviewed=h, current=paths[p])
                 for p, h in sorted(contract["sources"].items()) if paths[p] != h]
        assert row["changed_identities"] == delta, row["id"]
        groups.setdefault(tuple(item["identity"][7:] for item in delta), []).append(row["id"])
    assert sorted(key for ids in groups.values() for key in ids) == sorted(contracts)
    results = {}
    for key, report in reports.items():
        assert report["evidence"]["incomplete"] is False
        summary = dict(mode=report["mode"], validation_failures=report["validation_failures"],
                       changes_requiring_review=report["contract_changes_requiring_review"],
                       forms=Counter(r["status"] for r in report["forms"]),
                       contracts=Counter(r["status"] for r in report["observation_contracts"]),
                       pilot=report["evidence"]["pilot"]["status"])
        assert summary == previous[key], summary
        results[key] = summary
    return dict(groups=[dict(direct=k, contracts=sorted(v)) for k, v in sorted(groups.items())], **results)


def assess():
    if not __debug__:
        raise RuntimeError("Enable Python assertions for this assessment")
    assert git("rev-parse", TESTED).decode().strip() == TESTED
    assert git("show", "-s", "--format=%P", MERGE).decode().split() == [BASE, MAIN]
    git("merge-base", "--is-ancestor", MERGE, TESTED)
    previous, prior, accepted, contracts, active = inherited()
    guarded, expected, app_sha = guard_inputs()
    assert set(active) <= set(guarded)
    paths = guarded | snapshot(TESTED, set(accepted) - set(guarded))
    assert set(accepted) <= set(paths)
    review = {relative(p): digest(p.read_bytes()) for p in HERE.rglob("*")
              if p.is_file() and "evidence" not in p.relative_to(HERE).parts
              and (p.suffix in (".go", ".py", ".sh", ".cmake", ".cpp", ".c", ".json") or p.name == "CMakeLists.txt")}
    assert not set(review) & set(paths)
    paths.update(review)
    incoming = changed(BASE, MERGE)
    assert len(incoming) == 29 and not changed(MAIN, MERGE) & incoming
    application = incoming & set(paths)
    assert application == {"compiler/src/lift/jump_table.cpp", "tests/fixtures/jump.s",
                           "tests/integration/test_jump.py", "tests/unit/recovery.cpp"}
    r7 = changed(MERGE, TESTED)
    assert not r7 & application
    assert not changed(BASE, TESTED) & {PATCH, LEDGER, previous["inherited"]}
    assert not r7 & {p for p in incoming if p.startswith("docs/research/application-workloads/")}
    # Changes in review documentation outside this set cannot establish executable applicability.
    edits = {p for p in r7 if not p.startswith("docs/")}
    assert edits <= set(guarded), edits - set(guarded)
    direct = changes(active, {p: paths[p] for p in active})
    return dict(revisions=REFS, inherited=LEDGER, previous_sha256=previous["sha256"],
                protected=prior["protected"], retained=previous["retained"], form_links=prior["contract_form_links"],
                active_count=len(active), direct=direct,
                new_direct=sorted(set(direct) - set(previous["direct"])),
                revised_direct=sorted(p for p in previous["direct"] if accepted[p] != paths[p]),
                guard=dict(files=len(guarded), entries=len(expected), sha256=identity(expected), application_sha256=app_sha),
                worker=executable(expected, previous), review=review, count=len(paths), sha256=identity(paths),
                outside_guard={p: paths[p] for p in paths.keys() - guarded.keys()},
                incoming=changes(snapshot(BASE, application), snapshot(MERGE, application)),
                r7=changes(snapshot(MERGE, edits), snapshot(TESTED, edits)),
                owners=owner_scopes(previous, paths), regression=regression(previous["regression"]), successors=[],
                **validate(previous, contracts, paths))


if __name__ == "__main__":
    print(json.dumps(assess(), indent=1, sort_keys=True))
