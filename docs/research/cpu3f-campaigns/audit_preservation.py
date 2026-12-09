#!/usr/bin/env python3
"""Read-only CPU.3f preservation audit against the merged CPU.3e.1 baseline."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[3]
BASELINE = "7fce6b2d246a72bc553bd00d5039f58a62e62135"
sys.path.insert(0, str(ROOT / "docs/research"))
from evidence_revisions import History


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args]).decode().strip()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def active(document):
    return sorted({row["observation_contract"] for form in document["forms"]
                   for row in form["associations"] if "observation_contract" in row})


def counts(document):
    return {"claims": len(document["forms"]),
            "semantic_obligations": sum(len(form["obligations"]) for form in document["forms"]),
            "retained_contracts": len(document["observation_contracts"]), "active_contracts": len(active(document))}


def main():
    history = History(ROOT)
    baseline = history.commit(BASELINE)
    paths = git("ls-tree", "-r", "--name-only", baseline).splitlines()
    historical = [path for path in paths if path.startswith("docs/research/guest-instruction-qualification")
                  or re.match(r"docs/research/cpu3[a-e]", path)]
    protected_prefixes = ("compiler/", "runtime/", "cli/", "cmake/", "tests/fixtures/",
                          "tests/differential/fixtures/", "tests/differential/reference/",
                          "tests/integration/", "tests/support/")
    protected_files = {"CMakeLists.txt", "CMakePresets.json", "tests/CMakeLists.txt",
                       "tests/differential/CMakeLists.txt", "docs/instruction-qualification.md"}
    protected = [path for path in paths if path.startswith(protected_prefixes) or path in protected_files]
    shared = ["docs/research/evidence_revisions.py", "docs/research/test_evidence_revisions.py"]
    inventory = "tests/differential/qualification-associations.json"
    baseline_file = "tests/differential/qualification-baseline.json"
    workflow = ".github/workflows/ci.yml"
    selected = sorted(set(historical + protected + shared + [inventory, baseline_file, workflow]))
    original = history.read_many(baseline, selected)
    current = {path: (ROOT / path).read_bytes() for path in selected}

    def identities(scope):
        require(all(original[path] == current[path] for path in scope), "preserved source changed")
        return [{"path": path, "bytes": len(current[path]), "sha256": sha(current[path])}
                for path in sorted(scope)]

    historical_identities, protected_identities = identities(historical), identities(protected)
    untracked = git("ls-files", "--others", "--exclude-standard").splitlines()
    current_tracked = git("ls-files").splitlines()
    additions = sorted(path for path in set(current_tracked + untracked) - set(paths)
                       if path.startswith(protected_prefixes) or path in protected_files)
    require(not additions, "unexpected new production or existing fixture source")

    before, after = json.loads(original[inventory]), json.loads(current[inventory])
    old = {row["id"]: row for row in before["observation_contracts"]}
    new = {row["id"]: row for row in after["observation_contracts"]}
    require(len(old) == len(before["observation_contracts"]) == 138, "baseline contract inventory differs")
    require(len(new) == len(after["observation_contracts"]) == 143, "duplicate or unexpected retained contracts")
    require(all(new.get(name) == value for name, value in old.items()), "historical contract object changed")
    families = ("scalar-faults", "exact-width", "prior-store", "rep-progress", "crossing-rejection")
    successors = {"managed." + name + ".v4": "managed." + name + ".v5" for name in families}
    require(set(new) - set(old) == set(successors.values()), "unexpected new contract")
    changed_sources = {"tests/differential/qualification.py", "tests/differential/qualification_observations.py",
                       "tests/differential/test_memory_dependencies.py"}
    for prior, successor in successors.items():
        left, right = old[prior], new[successor]
        require({key: value for key, value in left.items() if key not in {"id", "sources"}} ==
                {key: value for key, value in right.items() if key not in {"id", "sources"}},
                "successor changed domain, policy or observation scope")
        require(left["sources"].keys() == right["sources"].keys() and
                {path for path in left["sources"] if left["sources"][path] != right["sources"][path]} == changed_sources,
                "successor changed unexpected source identities")
        require(all(sha((ROOT / path).read_bytes()) == right["sources"][path] for path in changed_sources),
                "successor source identity is stale")
    require(active(after) == sorted(successors.get(name, name) for name in active(before)), "active contract transition differs")
    require(counts(before) == dict(claims=26, semantic_obligations=139, retained_contracts=138, active_contracts=18),
            "baseline counts differ")
    require(counts(after) == dict(claims=26, semantic_obligations=139, retained_contracts=143, active_contracts=18),
            "current counts differ")
    normalized = json.loads(current[inventory])
    reverse = {value: key for key, value in successors.items()}
    for form in normalized["forms"]:
        for association in form["associations"]:
            name = association.get("observation_contract")
            if name in reverse:
                association["observation_contract"] = reverse[name]
    require(normalized["forms"] == before["forms"], "claim/obligation/association policy changed")
    old_base, new_base = json.loads(original[baseline_file]), json.loads(current[baseline_file])
    for key in ("changes", "observation_changes"):
        require(new_base[key][:len(old_base[key])] == old_base[key], "historical transition changed")
        require(len(new_base[key]) == len(old_base[key]) + 5, "unexpected transition count")
    current_projection = {row["id"]: row for row in new_base["observation_contracts"]}
    for row in old_base["observation_contracts"]:
        expected = {**row, "active": False} if row["id"] in successors else row
        require(current_projection.get(row["id"]) == expected, "historical contract projection changed")

    old_workflow, new_workflow = original[workflow].decode(), current[workflow].decode()
    requirement_pattern = r"--require-qualified\s+(\S+)"
    old_names, new_names = re.findall(requirement_pattern, old_workflow), re.findall(requirement_pattern, new_workflow)
    require(old_names == new_names and len(old_names) == len(set(old_names)) == 18, "named hosted requirements changed")

    def job_blocks(text):
        text = text.split("\njobs:\n", 1)[1]
        matches = list(re.finditer(r"(?m)^  ([A-Za-z0-9_-]+):\s*$", text))
        return {match[1]: text[match.start():matches[index + 1].start() if index + 1 < len(matches) else len(text)]
                for index, match in enumerate(matches)}

    old_jobs, new_jobs = job_blocks(old_workflow), job_blocks(new_workflow)
    require(old_jobs.keys() == new_jobs.keys(), "hosted job identity changed")
    unchanged_jobs = [name for name in old_jobs if name != "quality-linux"]
    require(all(old_jobs[name] == new_jobs[name] for name in unchanged_jobs), "existing non-quality job changed")
    added_lines = ("          # Bounded CPU.3f controls; larger campaigns remain explicit local work.\n"
                   "          python3 -B tests/differential/test_qualification_scaling.py\n"
                   "          python3 -B tests/differential/test_campaigns.py\n")
    require(new_workflow.count(added_lines) == 1 and new_workflow.replace(added_lines, "", 1) == old_workflow,
            "workflow change exceeds the bounded existing quality step")

    report_path = "docs/research/cpu3e-memory-events/report.json"
    report = json.loads(current[report_path])
    failures = [row for row in report["experiments"] if row["status"] == "failed"]
    require(report["status"] == "failed" and report["tests"]["failures"] == len(failures) == 4,
            "original supplemental failures changed")
    require(report["qualification_evidence"] is False and report["tests"]["passed"] is False,
            "original diagnostic relabeled as qualification")
    failure_details = []
    for row in failures:
        expectations = row["inputs_and_owner_expectations"]
        zero = [item for item in expectations if item[1] == 0]
        require(len(zero) == 1 and "return 1311768467463790320" in zero[0][2], "zero-count expectation changed")
        variants = {item["variant"]: item for item in row["executions"]}
        require("guard 3" in variants["baseline"]["stdout"] and
                "return 1311768467463790320" in variants["o2"]["stdout"], "original variant discrepancy changed")
        failure_details.append({"directory": row["directory"], "entry": row["entry"], "options": row["options"],
                                "status": row["status"], "zero_count_input_and_expectation": zero[0],
                                "original_experiment_sha256": sha(canonical(row)), "executions": row["executions"]})

    result = {"schema": "forge.cpu3f-preservation-audit.v1", "status": "passed", "baseline_revision": baseline,
              "audited_head": git("rev-parse", "HEAD"), "working_tree": git("status", "--porcelain=v1"),
              "scope": "Read-only historical preservation and policy comparison; no native execution or qualification promotion.",
              "audit_script_sha256": sha(Path(__file__).read_bytes()),
              "historical_cpu_research": {"unchanged_files": len(historical), "files": historical_identities},
              "production_fixture_and_reference_sources": {"unchanged_files": len(protected), "new_files": additions,
                                                            "files": protected_identities},
              "intentionally_changed_shared_history_owner": [
                  {"path": path, "baseline_sha256": sha(original[path]), "current_sha256": sha(current[path])}
                  for path in shared],
              "inventory": {"before": counts(before), "after": counts(after), "original_objects_equal": True,
                            "original_contracts": [{"id": name, "canonical_sha256": sha(canonical(value))}
                                                   for name, value in sorted(old.items())],
                            "active_successors": successors, "successor_changed_sources": sorted(changed_sources),
                            "successor_domains_and_policies_unchanged": True,
                            "unchanged_claims_after_successor_substitution": True,
                            "historical_transition_records_preserved": True,
                            "association_bytes": {"baseline_sha256": sha(original[inventory]), "current_sha256": sha(current[inventory])},
                            "baseline_bytes": {"baseline_sha256": sha(original[baseline_file]), "current_sha256": sha(current[baseline_file])}},
              "hosted_policy": {"named_requirements": old_names, "count": 18, "job_ids": list(old_jobs),
                                "unchanged_non_quality_jobs": unchanged_jobs,
                                "change": "Two bounded control commands added to the existing quality-linux step only.",
                                "baseline_sha256": sha(original[workflow]), "current_sha256": sha(current[workflow])},
              "original_rep_discrepancy": {"report": report_path, "report_sha256": sha(current[report_path]),
                                           "status": report["status"], "qualification_evidence": False,
                                           "failure_count": 4, "failures": failure_details}}
    output = Path(__file__).with_name("preservation.json")
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "historical_files": len(historical), "protected_files": len(protected),
                      "contracts_preserved": len(old), "hosted_requirements": len(old_names), "rep_failures": len(failures)}))


if __name__ == "__main__":
    main()
