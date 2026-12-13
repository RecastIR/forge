"""Compare R6.1 against pinned Git objects. Never mint or activate a successor."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
RESEARCH = ROOT / "docs/research/tooling-architecture"
OUT = Path(os.environ["OUT"])
sys.path.insert(0, str(RESEARCH / "tool-r4"))
from assess import ASSOCIATIONS, COMMON, assertions, changes, identity, native, proposal, snapshot, validation

git = proposal.prior["git"]
MAIN = "02fd39b6a05bc034179c6054aa9e26334de2f6ac"
R6 = "7c2784cf4134dda74d4d77e6b2f40eb7b1051729"
BASE = "926f4cf63af4954e0714babbeea0f9800341889c"
TESTED = "8fccb4cb73252787a8698d6e520b68be67319c00"
REGISTRATION = "tests/CMakeLists.txt"
FIXTURE = "tests/integration/test_process_inventory.py"
PROBE = "tests/integration/probe_process_interpreter.py"
LEDGER = "docs/research/tooling-architecture/tool-r6/evidence/qualification.json"


def load(name):
    return json.loads((OUT / name).read_bytes())


def regression(previous):
    result = {}
    for suite in ("test_coverage", "test_qualification_evidence"):
        runs = {}
        for label in ("main", "r6", "r61"):
            log = OUT / f"{label}.{suite}.log"
            rows = assertions(log)
            names = re.findall(r"^test_\w+ \((__main__\.[^)]+)\)", log.read_text(), re.M)
            assert len(set(names)) == len(names) == rows["tests"]
            assert identity(names) == previous[suite]["ordered_methods_sha256"]
            assert rows == previous[suite]["current" if label == "main" else "r6"]
            runs[label] = rows
        result[suite] = dict(ordered_methods_sha256=identity(names), main=runs["main"], r61=runs["r61"],
                             matches_r6=runs["r61"] == runs["r6"])
    return result


def owners(previous):
    managed = proposal.managed_owner()
    result = {}
    for name, prior in previous.items():
        if name == "native_differential":
            members = {p.relative_to(ROOT).as_posix() for p in native.shared_sources() if p.is_file()}
        elif name.endswith("SOURCE_PATHS"):
            members = set(getattr(managed, name))
        else:
            continue
        accepted, tested = snapshot(R6, members), snapshot(TESTED, members)
        assert len(members) == prior["count"] and identity(accepted) == prior["combined"]
        assert set(changes(accepted, tested)) == {REGISTRATION}
        result[name] = dict(count=len(members), before=identity(accepted), after=identity(tested),
                            changed=[REGISTRATION])
    return result


def build_scopes():
    # Load the producers' declarations in separate interpreters to isolate their module names.
    result = {}
    for definition in ("tests/benchmarks/compilation/verify.py",
                       "docs/research/compilation-backend-lifetimes/capture_contract.py",
                       "docs/research/compilation-backend-lifetimes/followup-validation/native_capture.py"):
        scopes = json.loads(subprocess.check_output([
            sys.executable, "-B", "-c",
            "import json,runpy,sys; from pathlib import Path; sys.path.insert(0,str(Path(sys.argv[1]).parent)); "
            "print(json.dumps(runpy.run_path(sys.argv[1])['SOURCE_SCOPE']))", definition]))
        names = set(git("ls-tree", "-r", "--name-only", R6, "--", *scopes).decode().splitlines())
        assert names == set(git("ls-tree", "-r", "--name-only", TESTED, "--", *scopes).decode().splitlines())
        before, after = snapshot(R6, names), snapshot(TESTED, names)
        assert set(changes(before, after)) == {REGISTRATION}
        result[definition] = dict(count=len(names), before=identity(before), after=identity(after),
                                  changed=[REGISTRATION])
    return result


def assess():
    if not __debug__:
        raise RuntimeError("Enable Python assertions for this assessment")
    assert git("rev-parse", "HEAD").decode().strip() == TESTED
    assert not git("diff", "--name-only", R6, BASE, "--", "tests", "tools", "cmake")
    assert set(git("diff", "--name-only", BASE, TESTED).decode().splitlines()) == {REGISTRATION, FIXTURE, PROBE}
    old = json.loads(git("show", R6 + ":" + LEDGER))
    prior = old["projection"]
    inherited = set(prior["paths"])
    assert len(inherited) == 399 and snapshot(R6, inherited) == snapshot(BASE, inherited) == prior["paths"]
    assert identity(prior["paths"]) == prior["projected_sha256"]
    for ref in (MAIN, R6, BASE, TESTED):
        assert snapshot(ref, set(prior["protected"])) == prior["protected"]
    baseline = proposal.baseline_footprint(MAIN, Path(os.environ["CURRENT"]))
    assert baseline["historical_observation_objects"] == prior["retained_observations"] == 459
    assert baseline["other_preserved_sha256"] == prior["protected"]
    assert baseline["form_digests"] == prior["form_digests"]
    inputs = load("baseline.json")["sources"]["r6"]["sha256"]
    assert snapshot(BASE, set(inputs)) == inputs

    paths = snapshot(TESTED, inherited | {PROBE})
    assert set(changes(prior["paths"], paths)) == {REGISTRATION, FIXTURE, PROBE}
    review = {"docs/research/tooling-architecture/tool-r6-1/" + p.name: sha256(p.read_bytes()).hexdigest()
              for p in sorted(HERE.glob("*.py"))}
    paths.update(review)
    active = baseline["active_source_sha256"]
    direct = sorted(changes(active, {p: paths[p] for p in active}))
    assert set(direct) == set(prior["direct"]) | {REGISTRATION, FIXTURE}

    guard = load("live-guard.json")
    assert guard["revision"] == TESTED and identity(guard["sources"]) == prior["guarded_sha256"]
    assert guard["worker"] == prior["worker"]["executable_sha256"]
    assert all(paths[p] == h for p, h in guard["sources"].items() if h)
    declared = json.loads(git("show", COMMON + ":" + proposal.INTEGRATION + "transitions.json"))
    extra = (set(prior["controls"]) | {p for p in inherited if p.startswith("tools/")} |
             (set(declared["stages"]["tool2d2"]["bind"]) & inherited) |
             {".github/actions/native-qualification-round/action.yml", ".github/actions/native-setup/action.yml"})
    catalog = json.loads(git("show", MAIN + ":" + ASSOCIATIONS))
    selected = {c["id"]: c for c in prior["contracts"]}
    projected = {}
    for contract in catalog["observation_contracts"]:
        key = contract["id"]
        if key not in selected:
            continue
        scope = set(contract["sources"]) | extra
        assert identity({p: prior["paths"][p] for p in scope}) == selected[key]["projected_sha256"]
        scope.update({PROBE, *review})
        projected[key] = dict(count=len(scope), sha256=identity({p: paths[p] for p in scope}))
    assert set(projected) == set(selected)
    source_changes = git("diff", "--name-only", MAIN, TESTED).decode().splitlines()
    pilot = proposal.pilot
    affected = [p for p in source_changes if p in pilot.PRODUCERS or
                any(p == root or p.startswith(root + "/") for root in pilot.SOURCE_SCOPE)]
    assert set(affected) == set(prior["pilot_paths_different_from_main"]) | {REGISTRATION, FIXTURE, PROBE}

    reports = {k: load(k + ".json") for k in ("structural", "historical")}
    assert reports["historical"]["evidence"]["target_revision"] == TESTED
    assert reports["historical"]["observation_contracts"] == reports["structural"]["observation_contracts"]
    for row in reports["historical"]["observation_contracts"]:
        assert row["changed_identities"] == [
            dict(identity="source:" + p, reviewed=active[p], current=paths[p]) for p in direct]
    results = {k: validation(report, dict(prior, direct=direct)) for k, report in reports.items()}
    assert all(summary == old[k] for k, summary in results.items())
    return dict(integrated=MAIN, accepted=R6, base=BASE, tested=TESTED, inherited=LEDGER,
                inherited_count=len(inherited), inherited_sha256=prior["projected_sha256"],
                count=len(paths), sha256=identity(paths), delta=changes(prior["paths"], paths),
                projected=projected, active_count=len(active), direct=direct, owners=owners(old["owner_inputs"]),
                build=build_scopes(), pilot=affected, protected=len(prior["protected"]), retained=prior["retained_observations"],
                guard=identity(guard["sources"]), worker=guard["worker"], successors=[],
                regression=regression(old["regression"]), **results)


if __name__ == "__main__":
    print(json.dumps(assess(), indent=1, sort_keys=True))
