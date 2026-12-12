"""Recompute live-candidate applicability. This read-only report emits no successors."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import fixtures

HERE = Path(__file__).resolve().parent
OUT = Path(os.environ["OUT"]).resolve()
sys.path.insert(0, str(HERE.parent / "tool-r4"))
import assess as previous
from assess import MAIN, ROOT, assert_equal, hashes, identity, proposal, relative, snapshot

ACCEPTED = "016ab9f7830195a8ef5ed9c9ee91b33e6c5a6ce9"
FIRST = "2e8e43f926b931a668c428a0989ff0ba4258cef1"
CURRENT = "02fd39b6a05bc034179c6054aa9e26334de2f6ac"
RECONCILED = "9c9271e5d6d26e79b993e2b3977f4cae4644ecea"
GUARD = previous.GUARD_FILES | {"Makefile", "CMakePresets.json", "cmake/workflow.py",
                                relative(HERE / "handoff.py")}
R5_LEDGER = relative(HERE.parent / "tool-r5/evidence/qualification.json")


def load(name):
    return json.loads((OUT / name).read_bytes())


def regression(inherited):
    result = {}
    for suite, count in (("test_coverage", 9), ("test_qualification_evidence", 4)):
        rows = {}
        methods = {}
        for label in ("i", "current", "r5", "r6"):
            path = OUT / f"{label}.{suite}.log"
            rows[label] = previous.assertions(path)
            names = re.findall(r"^test_\w+ \((__main__\.[^)]+)\)", path.read_text(), re.M)
            assert_equal(len(names), rows[label]["tests"])
            assert_equal(len(set(names)), len(names))
            methods[label] = names
        assert_equal(methods["i"], methods["current"])
        assert_equal(methods["i"], methods["r5"])
        assert_equal(methods["i"], methods["r6"])
        # Compare subtest identifiers, assertion text and observed results, not just totals.
        assert_equal(rows["i"], inherited[suite]["i"])
        assert_equal(rows["current"], rows["i"])
        assert_equal(rows["r5"], inherited[suite]["r5"])
        assert_equal(rows["r6"], rows["r5"])
        assert_equal(rows["r6"]["failing_assertions"], count)
        result[suite] = dict(rows, ordered_methods_sha256=identity(methods["i"]))
    return result


def application(tested):
    # Preserve the entire A2.1 source and evidence payload. Only the guarded QR
    # tool is part of the tooling closure. The general docs index is independent.
    roots = ("docs/research/application-workloads/a2-1", "tests/differential/workloads/qrencode",
             "tools/qr-inventory")
    git = proposal.prior["git"]
    paths = set(git("diff", "--name-only", MAIN + "^", MAIN).decode().splitlines()) - {"docs/README.md"}
    expected = snapshot(MAIN, paths)
    for revision in (MAIN, CURRENT, ACCEPTED, FIRST, RECONCILED, tested):
        members = set(git("ls-tree", "-r", "--name-only", revision, "--", *roots).decode().splitlines())
        assert_equal(members, paths)
        assert_equal(snapshot(revision, paths), expected)
    assert_equal(hashes(paths), expected)
    return dict(count=len(paths), roots=roots, paths_sha256=identity(expected))


def reconcile(tested, scope):
    git = proposal.prior["git"]

    def changed(base, head):
        return set(git("diff", "--name-only", "--no-renames", base, head).decode().splitlines())

    added = changed(MAIN, CURRENT)
    assert_equal(len(added), 42)
    assert_equal(changed(FIRST, RECONCILED), added)
    assert_equal(added & set(scope["paths"]), set())
    assert_equal(snapshot(MAIN, set(scope["paths"])), snapshot(CURRENT, set(scope["paths"])))

    # Verify the full import, including archived A2.REC.1 payloads, by Git
    # object identity. The shared testing guide needs both parent edits.
    def objects(ref):
        return dict(zip(sorted(added), git("rev-parse", *(ref + ":" + p for p in sorted(added))).decode().splitlines(),
                        strict=True))

    original, merged = objects(CURRENT), objects(RECONCILED)
    assert_equal(objects(tested), merged)
    guide = "docs/testing.md"
    assert_equal(set(previous.changes(original, merged)), {guide})
    parents = git("rev-parse", FIRST + ":" + guide, MAIN + ":" + guide, CURRENT + ":" + guide).decode().splitlines()
    combined = git("merge-file", "--stdout", "--object-id", *parents)
    assert_equal(combined, proposal.prior["base_file"](RECONCILED, guide))

    def pilot(paths):
        return {p for p in paths if p in proposal.pilot.PRODUCERS or
                any(p == root or p.startswith(root + "/") for root in proposal.pilot.SOURCE_SCOPE)}

    # The R4 helper compares against pinned main. Recompute the attribution
    # against actual main, and account for the difference independently.
    current = pilot(changed(CURRENT, tested))
    assert_equal(set(scope["pilot_paths_different_from_main"]), current | pilot(added))
    assert_equal(current & added, set())
    scope["pilot_paths_different_from_main"] = sorted(current)
    return dict(paths=original, combined_guide=merged[guide], pilot_inputs=sorted(pilot(added)),
                authority_overlap=[])


def review_sources(inherited):
    inputs = set(fixtures.INPUTS) | {"CMakeLists.txt", "tests/CMakeLists.txt",
                                    "tests/differential/test_coverage.py",
                                    "tests/differential/test_qualification_evidence.py"}
    inputs.update(relative(p) for p in (ROOT / "conan/profiles").rglob("*") if p.is_file())
    # Include inputs from the real configuration probes alongside the miniature build.
    probes = json.loads((HERE / "evidence/interpreter.json").read_bytes())
    for label, ref in (("main", MAIN), ("r5", ACCEPTED), ("r6", FIRST)):
        binding = probes["sources"][label]
        assert_equal(binding["revision"], ref)
        assert_equal(snapshot(ref, set(binding["sha256"])), binding["sha256"])
        if label == "main":
            assert_equal(snapshot(CURRENT, set(binding["sha256"])), binding["sha256"])
        inputs.update(binding["sha256"])
    assert_equal(previous.digest((HERE / "interpreter.py").read_bytes()), probes["observer_sha256"])
    assert_equal(hashes(inputs), snapshot(ACCEPTED, inputs))
    review = set(inherited["controls"]) | inputs | GUARD
    for directory in (HERE.parent / "tool-r5", HERE):
        review.update(relative(p) for p in directory.rglob("*")
                      if p.is_file() and p.suffix in (".py", ".go", ".sh"))
    return review, {p for p in review if not p.startswith("docs/")}


def verify_guard(scope, tested):
    # R4's general projection discovers the entire tools directory. Bind the
    # expanded R6 file set independently against this job's observed receipt.
    names = {p for p in scope["paths"] if p.startswith("tools/")} | GUARD
    files = hashes(names)
    assert_equal(snapshot(tested, names), files)
    observed = load("live-guard.json")
    assert_equal(observed["revision"], tested)
    assert_equal(observed["worker"], scope["worker"]["executable_sha256"])
    sources = files | dict.fromkeys(scope["guarded_directories"], "")
    assert_equal(observed["sources"], sources)
    scope.update(guarded_files=len(files), guarded_sha256=identity(sources),
                 guard_hashed_python=sorted(p for p in files if p.endswith(".py")),
                 guard_outside_tools=sorted(GUARD))


def assessment():
    pinned = proposal.baseline_footprint(MAIN, Path(os.environ["I"]))
    baseline = proposal.baseline_footprint(CURRENT, Path(os.environ["CURRENT"]))
    assert_equal(baseline, dict(pinned, base=CURRENT))
    inherited = json.loads(proposal.prior["base_file"](ACCEPTED, R5_LEDGER))
    assert_equal(inherited["integrated"], MAIN)
    structural, historical = load("r6.structural.json"), load("r6.historical.json")
    tested = historical["evidence"]["target_revision"]
    for key, expected in (("R5", ACCEPTED), ("W", tested)):
        current = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=os.environ[key], text=True)
        assert_equal(current.strip(), expected)
    # Structural-only output has no target revision. Require the same complete
    # observer projection as the independently identified historical run.
    assert_equal(structural["observation_contracts"], historical["observation_contracts"])
    subprocess.run(["git", "merge-base", "--is-ancestor", RECONCILED, tested], cwd=ROOT, check=True)
    review, comparator = review_sources(inherited["projection"])
    scope = previous.project(baseline, tested, ledger=OUT / "lifecycle.json", review_inputs=review)
    verify_guard(scope, tested)
    assert_equal(scope["main_only_tools"], [])
    refresh = reconcile(tested, scope)
    for key in ("protected", "direct", "forms", "form_digests", "retained_observations",
                "contract_form_links", "pilot_paths_different_from_main", "successors"):
        assert_equal(scope[key], inherited["projection"][key])
    for revision in (MAIN, CURRENT, ACCEPTED, FIRST, RECONCILED, tested):
        assert_equal(snapshot(revision, set(scope["protected"])), scope["protected"])
    paths = set(scope["paths"])
    inherited_paths = set(inherited["projection"]["paths"])
    assert_equal(inherited_paths - paths, set())
    assert_equal(snapshot(ACCEPTED, inherited_paths), inherited["projection"]["paths"])
    accepted = snapshot(ACCEPTED, paths)
    assert_equal(accepted, snapshot(RECONCILED, paths))
    assert_equal(snapshot(tested, comparator), hashes(comparator))
    # Later review harnesses may be published after the tested implementation.
    later = previous.changes(snapshot(tested, paths), scope["paths"])
    assert_equal({p for p in later if not p.startswith(relative(HERE) + "/")}, set())
    stage, offline = load("stage-session.json"), load("offline.json")
    for rev, worker in ((offline["revision"], offline["executable"]), (stage["revision"], stage["worker"])):
        assert_equal((rev, worker), (tested, scope["worker"]["executable_sha256"]))
    results = dict(structural=previous.validation(structural, scope),
                   historical=previous.validation(historical, scope))
    for key, result in results.items():
        result["forms"] = dict(result["forms"])
        result["contracts"] = dict(result["contracts"])
        assert_equal(result, inherited[key])
    return dict(integrated=CURRENT, original_main=MAIN, accepted=ACCEPTED, tested=tested,
                first_reconciliation=FIRST, reconciled=RECONCILED, main_refresh=refresh,
                projection=scope, added_to_review=sorted(paths - inherited_paths),
                r5_delta=previous.changes(accepted, scope["paths"]),
                review_after_tested=later, integrated_comparator=snapshot(CURRENT, comparator),
                application=application(tested), owner_inputs=previous.ownership(baseline),
                regression=regression(inherited["regression"]), **results)


if __name__ == "__main__":
    print(json.dumps(assessment(), indent=1, sort_keys=True))
