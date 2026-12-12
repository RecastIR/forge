"""Print the CI.6b review objects. No writes to either qualification authority."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT / "tests/differential"), str(ROOT / "tests/integration")]
import qualification as q
import qualification_evidence as evidence
import qualification_observations as observations

PRIOR = "835eae329f08230dd4b0be84eddd1c801a6db610"
MAIN = "9c55afbbfa141a3baaf2ffefcc9307586b54c081"
IMPLEMENTATION = "08b7cb87d52129e423d3bb383c58f583c8d4fb3f"
REASON = ("Proposed CI.6b native process split and shared producer validation. "
          "Source applicability only. Pending separate review, with no new qualification claim.")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def read(revision, kind):
    return json.loads(git("show", revision + ":tests/differential/qualification-" + kind + ".json"),
                      object_pairs_hook=q.unique_keys)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def shared_paths():
    # The common host gate now reopens both raw owners even for ordinary claims.
    # Include the owner inputs and imported reader dependencies, fixture sources
    # behind all the selected PEs, and the changed gate and regression sources.
    changed = set(git("diff", "--name-only", PRIOR, IMPLEMENTATION).decode().splitlines())
    changed.remove("docs/testing.md")
    inputs = """add.c leaf-range.s checked-memory.s critical-section.s crt-app-type.s crt-service-buffers.s
        executable-bounded-call.s executable-cmp16mi.s executable-cursor-call.s executable-execution-retirement.s
        executable-forward-call.s executable-import-tail.s executable-tail-jump.s executable-virtual-protect.s
        recursive-continuation.s service-abi.s writable-code.s""".split()
    return changed | set(evidence.managed_owner().SOURCE_PATHS) | {"tests/fixtures/" + name for name in inputs} | {
        "Makefile", "CMakePresets.json", "cmake/ci_host.py", "cmake/dependencies.cmake",
        "docs/research/evidence_revisions.py", "docs/research/guest-instruction-qualification/applicability.py",
        "docs/research/guest-instruction-qualification/pilot.py", "tests/differential/comparison.py",
        "tests/differential/compare_hosts.py", "tests/differential/coverage_report.py",
        "tests/differential/fixtures/imports/lstrlen.S", "tests/differential/manifests.py",
        "tests/integration/lift_evidence_fixtures.py", "tests/integration/lift_inventory.py",
        "tests/integration/lift-inventory.json",
    }


def ledger(before, projected):
    forms = q.baseline_entries(before)
    old = q.observation_baseline(before)[1]
    now = q.observation_baseline(projected)[1]
    assert set(old) == set(now)
    cases = [dict(case=case, from_id=old[case]["id"], from_sha256=old[case]["contract_sha256"],
                  to_id=row["id"], to_sha256=row["contract_sha256"], reason=REASON)
             for case, row in sorted(now.items()) if old[case]["id"] != row["id"]]
    changes = [dict(id=name, from_sha256=forms[name], to_sha256=value, reason=REASON)
               for name, value in q.baseline_entries(projected).items() if forms[name] != value]
    assert len(cases) == len(changes) == 29
    return dict(observation_changes=cases, changes=changes)


def proposal():
    plan = json.loads((HERE.parent / "ci6/bindings.json").read_bytes())
    data = read(PRIOR, "associations")
    baseline = read(PRIOR, "baseline")
    assert read(IMPLEMENTATION, "associations") == data and read(IMPLEMENTATION, "baseline") == baseline
    original = data["observation_contracts"]
    objects = {row["id"]: row for row in original}
    assert len(objects) == len(original) == 401
    q.check_baseline(data, baseline)
    active = {row["id"]: row["contract_sha256"] for row in baseline["observation_contracts"] if row["active"]}
    assert active == {row["current"]: row["current_sha256"] for row in plan["successors"]}
    cases, _ = evidence.load_catalog()
    assessment = observations.assess_many([objects[name] for name in active], cases)
    assert all(row["status"] == "changed" for row in assessment.values())
    prior = {name: value for key in active for name, value in objects[key]["sources"].items()}
    assert prior == plan["reviewed_sources"] and len(prior) == 96
    common = shared_paths()
    paths = sorted(set(prior) | common)
    integrated = git("merge-tree", "--write-tree", IMPLEMENTATION, MAIN).decode().strip()
    assert not git("diff", "--name-only", IMPLEMENTATION, integrated, "--", *paths)
    hashes = {p: sha(git("show", IMPLEMENTATION + ":" + p)) for p in paths}
    for p in paths:
        assert hashes[p] == sha((ROOT / p).read_bytes())
        if p in prior:
            assert prior[p] == sha(git("show", PRIOR + ":" + p))
    replacements, successors = {}, []
    for row in plan["successors"]:
        old, new = row["current"], row["proposed"]
        candidate = deepcopy(objects[old])
        candidate["id"] = new
        candidate["sources"] = {p: hashes[p] for p in sorted(common | set(candidate["sources"]))}
        if candidate["case"].startswith("managed/"):
            candidate["manifest"]["sha256"] = hashes[candidate["manifest"]["path"]]
        replacements[old] = new
        successors.append(candidate)
    document = deepcopy(data)
    document["observation_contracts"].extend(successors)
    dependencies = {}
    for form in document["forms"]:
        for entry in form["associations"]:
            name = entry.get("observation_contract")
            if name:
                dependencies.setdefault(form["id"], {})[name] = replacements[name]
                entry["observation_contract"] = replacements[name]
    assert {row["form"]: row["replace"] for row in plan["transitions"]} == {
        key: sorted(value) for key, value in dependencies.items()}
    assert document["observation_contracts"][:401] == original
    projected = dict(baseline, observation_contracts=q.observation_projection(document),
                     required_forms=q.contract_projection(document))
    bases = {PRIOR: baseline, MAIN: read(MAIN, "baseline")}
    transitions = {base: ledger(before, projected) for base, before in bases.items()}
    for key in ("changes", "observation_changes"):
        projected[key] = list(baseline[key])
        for rows in transitions.values():
            projected[key].extend(row for row in rows[key] if row not in projected[key])
    for previous in bases.values():
        report = q.evaluate(document, cases, evidence.CONFIGURATIONS, projected, previous)
        assert len(report["contract_changes_requiring_review"]) == 58
        assert all(row["status"] == "unchanged" for row in report["observation_contracts"])
    review = dict(status="Proposed for separate maintainer review. No activation.", implementation=IMPLEMENTATION,
                  main=MAIN, integration_tree=integrated, previous_pr=PRIOR, retained_objects=len(original),
                  retained_objects_sha256=q.digest(original), previous_source_count=len(prior),
                  changed_prior_sources={p: dict(before=prior[p], after=hashes[p]) for p in prior if prior[p] != hashes[p]},
                  added_sources={p: hashes[p] for p in paths if p not in prior}, shared_scope=sorted(common),
                  source_closure=hashes, successors=successors, form_replacements=dependencies,
                  transitions_by_base=transitions)
    return review, document, projected


if __name__ == "__main__":
    print(json.dumps(proposal()[0], indent=2, sort_keys=True))
