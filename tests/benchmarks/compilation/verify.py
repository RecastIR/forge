"""Offline BUILD.0 capture integrity and optional source-identity applicability.

Exit 0: historical records passed (a target may be changed).
Exit 1: retained evidence contradicts its records.
Exit 2: required records/history, or a requested applicability target, are absent.
No binaries run and no hosted artifact is downloaded or implicitly rehashed.
"""

import argparse
import json
from pathlib import Path, PurePosixPath
import re
import sys
import tempfile

import contracts
import summarize


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "docs/research"))
from evidence_revisions import (APPLICABILITY_SCOPE, History, MissingEvidence, Observation,  # noqa: E402
                                compare, require_commit, sha256)

PRODUCER_DIRECTORY = "tests/benchmarks/compilation"
REQUIRED_PRODUCERS = {"run.py", "measure.py", "workloads.py", "components.py", "calibrate.py"}
SOURCE_SCOPE = ("compiler", "cli", "runtime", "cmake", "conan", "CMakeLists.txt",
                "CMakePresets.json", "Makefile", "conanfile.py", "conan.lock", "requirements-build.txt",
                ".github/actions/native-setup", ".github/actions/llvm",
                "tests/CMakeLists.txt", *(f"{PRODUCER_DIRECTORY}/{name}" for name in
                                          ("driver.cpp", "measure.py", "run.py", "workloads.py",
                                           "components.py", "calibrate.py")))
HISTORICAL_SCOPE = ("Retained records are internally consistent and bound to their recorded Git revisions. "
                    "This does not requalify a later implementation, execute binaries, authenticate remote "
                    "API metadata, establish performance/corpus acceptance, or verify bytes of "
                    "products/archives that are not retained.")
LEDGER = ROOT / "docs/research/compilation-scalability/execution-ledger.json"
FINAL_OBSERVER_REVISION = "a36f45fc547cafec611944129648a08d11ed9e95"


def relative_path(value):
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError("invalid retained relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in {".", ".."} for part in value.split("/")):
        raise ValueError("invalid retained relative path: " + value)
    return path


def read_json(root, name):
    path = summarize.local_path(root, str(relative_path(name)))
    if not path.is_file():
        raise MissingEvidence("missing retained record: " + name)
    return json.loads(path.read_text())


def positive_id(value, label):
    if isinstance(value, bool) or not re.fullmatch(r"[1-9][0-9]*", str(value)):
        raise ValueError("invalid " + label)
    return str(value)


def ledger_identity(capture):
    """Bind named historical captures to the durable execution ledger.

The three old producers predate retained API snapshots. Only those exact
ledger-bound observations receive that omission qualification. New captures
must retain their provenance and use the current observer contract.
"""
    ledger = json.loads(LEDGER.read_text())
    run, artifact = capture["run"], capture["artifact"]
    candidates = [row for row in ledger["attempts"]
                  if (row.get("source_revision") == capture["measurement_revision"]
                      or str(row.get("run_id")) == str(run["id"])
                      or str(row.get("artifact", {}).get("id")) == str(artifact["id"]))]
    if not candidates:
        if capture["measurement_revision"] in {*contracts.LEGACY_OBSERVERS, FINAL_OBSERVER_REVISION}:
            raise MissingEvidence("historical capture lacks its authoritative execution ledger identity")
        return {"status": "new-capture", "scope": "No named historical ledger observation is claimed."}
    if len(candidates) != 1:
        raise ValueError("capture conflicts with multiple execution ledger identities")
    expected = candidates[0]
    expected_artifact = expected["artifact"]
    checks = ((capture["measurement_revision"], expected["source_revision"], "measurement revision"),
              (str(run["id"]), str(expected["run_id"]), "workflow run"),
              (str(run["attempt"]), str(expected["run_attempt"]), "workflow attempt"),
              (run["workflow"], expected["workflow"], "workflow path"),
              (str(artifact["id"]), str(expected_artifact["id"]), "artifact ID"),
              (artifact["name"], expected_artifact["name"], "artifact name"),
              (artifact.get("size_in_bytes"), expected_artifact["size_bytes"], "artifact size"),
              (artifact.get("digest"), expected_artifact["api_digest"], "artifact digest"),
              (artifact.get("archive_sha256"), expected_artifact["downloaded_sha256"], "downloaded archive"))
    for actual, declared, name in checks:
        if actual != declared:
            raise ValueError("capture differs from authoritative execution ledger: " + name)
    return {"status": "matched", "run_id": expected["run_id"],
            "outcome": expected["outcome"],
            "used_for_resource_models": expected.get("used_for_resource_models",
                                                       expected["source_revision"] == "2eeb9ebf71a980068490abc70602b061ef30b84e")}


def provenance_records(directory, capture, contract, retained):
    """Check retained API relationships, not remote authenticity or signatures."""
    references = capture.get("provenance", {})
    if not references:
        if contract["provenance_required"]:
            raise MissingEvidence("capture contract requires retained workflow and artifact API provenance")
        return {"status": "historical-limitation",
                "scope": "Original API declarations remain ledger-bound; raw API responses were not retained."}
    if not isinstance(references, dict):
        raise ValueError("capture provenance must map record kinds to paths")
    for name in ("workflow_run", "artifact"):
        if name not in references or references[name] not in retained:
            raise MissingEvidence("capture lacks retained API provenance: " + name)
    raw_run = read_json(directory, references["workflow_run"])
    raw_artifact = read_json(directory, references["artifact"])
    run, artifact = capture["run"], capture["artifact"]
    run_checks = ((raw_run.get("id"), run["id"]), (raw_run.get("head_sha"), run["head_sha"]),
                  (raw_run.get("run_attempt"), run["attempt"]), (raw_run.get("path"), run["workflow"]),
                  (raw_run.get("html_url"), run["url"]), (raw_run.get("conclusion"), run["conclusion"]))
    if any(actual != expected for actual, expected in run_checks):
        raise ValueError("retained workflow API identity contradicts capture")
    if raw_run.get("status") != "completed" or raw_run.get("repository", {}).get("full_name") != "RecastIR/forge":
        raise ValueError("retained workflow API is not a completed Forge run")
    for name in ("id", "name", "size_in_bytes", "digest", "workflow_run"):
        if raw_artifact.get(name) != artifact.get(name):
            raise ValueError("retained artifact API identity contradicts capture: " + name)
    if "jobs" in references:
        if references["jobs"] not in retained:
            raise MissingEvidence("capture lacks declared job API provenance")
        jobs = read_json(directory, references["jobs"])
        selected = [row for row in jobs.get("jobs", []) if row.get("id") == run.get("job_id")]
        if len(selected) != 1 or selected[0].get("run_id") != run["id"]:
            raise ValueError("retained job API identity contradicts capture")
        if selected[0].get("head_sha") != run["head_sha"] or selected[0].get("conclusion") != run["conclusion"]:
            raise ValueError("retained job API outcome/head contradicts capture")
    return {"status": "consistent", "records": references,
            "scope": "Offline consistency of retained API snapshots. This does not authenticate GitHub responses."}


def observer_qualification(directory, capture, results, contract):
    """Reconstruct the named delayed teardown qualification from raw receipts."""
    if capture["measurement_revision"] != FINAL_OBSERVER_REVISION:
        return None
    if not contract["cleanup_required"]:
        raise ValueError("final observer qualification cannot use a legacy cleanup contract")
    selected = [row for row in results if row.get("id") == "recursive-100000-O2-r1"]
    if len(selected) != 1:
        raise MissingEvidence("missing unique delayed observer qualification cell")
    row = selected[0]
    receipt = row["receipt"]
    cleanup = receipt["cleanup"]
    scans = cleanup["observations"]
    if (row["status"] != "timeout" or receipt["stop_reason"] != "timeout"
            or receipt["returncode"] != -9 or cleanup["group_kill_sent"] is not True
            or cleanup["status"] != "no-nonterminal-members" or cleanup["errors"] or receipt["sampling_errors"]):
        raise ValueError("delayed observer qualification contradicts its timeout/cleanup outcome")
    if len(scans) != 4 or scans[-1].get("members") != []:
        raise ValueError("delayed observer qualification does not retain the four-scan teardown sequence")
    identities = []
    for scan in scans[:-1]:
        members = scan.get("members", [])
        if (len(members) != 1 or members[0].get("command") != "(opt)"
                or members[0].get("state") != "?<E" or members[0].get("rss_bytes") != 0
                or members[0].get("pgid") != receipt["pid"]):
            raise ValueError("delayed observer qualification cleanup state sequence differs from retained discovery")
        identities.append((members[0]["pid"], members[0]["identity"]))
    if len(set(identities)) != 1:
        raise ValueError("delayed observer qualification changes descendant identity between scans")
    completion = receipt["completion_detected_unix_ns"]
    if any(sample["scan_end_unix_ns"] > completion for sample in receipt["samples"]):
        raise ValueError("cleanup observations entered compilation resource measurements")
    if any(scan["scan_start_unix_ns"] < completion for scan in scans):
        raise ValueError("cleanup observation predates compilation completion detection")
    timeouts = [item for item in results if item.get("status") == "timeout"]
    if any(item["receipt"]["cleanup"]["group_kill_sent"] is not True
           or item["receipt"]["cleanup"]["status"] != "no-nonterminal-members"
           or item["receipt"]["cleanup"]["errors"] for item in timeouts):
        raise ValueError("final observer capture contains an unqualified timeout teardown")
    return {"status": "qualified", "cell": row["id"], "timeout_cells": len(timeouts),
            "cleanup_scans": len(scans), "nonterminal_states": [scan["members"][0]["state"] for scan in scans[:-1]],
            "nonterminal_rss_bytes": [scan["members"][0]["rss_bytes"] for scan in scans[:-1]],
            "final_members": [], "group_kill_sent": True, "cleanup_wall_seconds": cleanup["wall_seconds"],
            "scope": "Raw state scans establish observed drain completion after accepted timeout signaling. "
                     "Zero RSS was not treated as termination. No-resend behavior is established by the pinned "
                     "producer control flow, not a separately retained syscall trace. This does not diagnose the earlier EPERM."}


def historical(directory, history):
    directory = Path(directory).resolve()
    capture = read_json(directory, "capture.json")
    if not isinstance(capture, dict) or capture.get("schema") != "forge.compilation-capture.v1":
        raise ValueError("unknown capture schema")
    baseline = require_commit(capture.get("audited_baseline"), "audited_baseline")
    revision = require_commit(capture.get("measurement_revision"), "measurement_revision")
    run = capture["run"]
    run_id = positive_id(run["id"], "run ID")
    attempt = positive_id(run["attempt"], "run attempt")
    if require_commit(run.get("head_sha"), "run head") != revision:
        raise ValueError("capture revision differs from hosted run head")
    expected_url = rf"https://github\.com/RecastIR/forge/actions/runs/{run_id}(?:/attempts/{attempt})?"
    if not isinstance(run.get("url"), str) or not re.fullmatch(expected_url, run["url"], re.IGNORECASE):
        raise ValueError("run URL does not identify the recorded Forge run/attempt")
    workflow = str(relative_path(run["workflow"]))
    if not workflow.startswith(".github/workflows/") or not workflow.endswith((".yml", ".yaml")):
        raise ValueError("run.workflow must be a repository workflow path")
    history.read(revision, workflow)
    if not history.is_ancestor(baseline, revision):
        raise ValueError("capture does not descend from its audited baseline")

    retained = capture["retained_file_sha256"]
    if not isinstance(retained, dict) or "capture.json" in retained:
        raise ValueError("retained_file_sha256 must exclude capture.json")
    for name, expected in retained.items():
        name = str(relative_path(name))
        if not summarize.sha256_identity(expected):
            raise ValueError("invalid retained SHA-256: " + name)
        path = summarize.local_path(directory, name)
        if not path.is_file():
            raise MissingEvidence("declared retained file is missing: " + name)
        if summarize.digest(path) != expected:
            raise ValueError("retained file digest mismatch: " + name)
    actual = {path.relative_to(directory).as_posix() for path in directory.rglob("*")
              if path.is_file() and path != directory / "capture.json"}
    if actual - retained.keys():
        raise MissingEvidence("retained files lack capture digests: " + ", ".join(sorted(actual - retained.keys())))
    for name in ("manifest.json", "results.json", "completion.json"):
        if name not in retained:
            raise MissingEvidence("capture lacks required record digest: " + name)
    manifest = read_json(directory, "manifest.json")
    results = read_json(directory, "results.json")
    completion = read_json(directory, "completion.json")
    for row in results:
        if "receipt" not in row:
            continue
        if row["workload"] + "-input.json" not in retained:
            raise MissingEvidence("capture lacks input manifest: " + row["workload"])
        receipt_path = f"runs/{row['id']}/receipt.json"
        for name in (receipt_path, f"runs/{row['id']}/stdout.txt", f"runs/{row['id']}/stderr.txt"):
            if name not in retained:
                raise MissingEvidence("capture lacks per-run record: " + name)
        if read_json(directory, receipt_path) != row:
            raise ValueError("per-run receipt disagrees with results: " + row["id"])
    if manifest.get("schema") != "forge.compilation-experiment.v1":
        raise ValueError("unknown experiment manifest schema")
    if manifest.get("measurement_revision") != revision or manifest.get("audited_baseline") != baseline:
        raise ValueError("manifest revisions differ from capture")
    if (positive_id(manifest.get("run_id"), "manifest run ID") != run_id
            or positive_id(manifest.get("run_attempt"), "manifest run attempt") != attempt):
        raise ValueError("manifest run identity differs from capture")
    status = manifest.get("git_status", {})
    if status.get("returncode") != 0 or not isinstance(status.get("stdout"), str) or status["stdout"].strip():
        raise ValueError("manifest does not establish a clean committed measurement checkout")

    producers = manifest["producer_sha256"]
    if not isinstance(producers, dict) or not REQUIRED_PRODUCERS.issubset(producers):
        raise MissingEvidence("manifest lacks required compilation producers")
    for name, expected in producers.items():
        path = relative_path(name)
        if len(path.parts) != 1 or not name.endswith(".py") or not summarize.sha256_identity(expected):
            raise ValueError("invalid producer identity: " + str(name))
        if sha256(history.read(revision, f"{PRODUCER_DIRECTORY}/{name}")) != expected:
            raise ValueError("producer differs from its committed capture source: " + name)
    contract = contracts.resolve_contract(manifest, history)

    artifact = capture["artifact"]
    positive_id(artifact["id"], "artifact ID")
    if artifact.get("name") != f"compilation-scalability-native-{revision}-a{attempt}":
        raise ValueError("artifact name does not bind the measured head and run attempt")
    if artifact.get("archive_sha256") is not None and not summarize.sha256_identity(artifact["archive_sha256"]):
        raise ValueError("invalid declared archive SHA-256")
    if artifact.get("digest") is not None and not re.fullmatch(r"sha256:[0-9a-f]{64}", artifact["digest"]):
        raise ValueError("invalid declared hosted artifact digest")
    if not isinstance(artifact.get("workflow_run"), dict):
        raise MissingEvidence("artifact lacks owning workflow metadata")
    owner = artifact["workflow_run"]
    if positive_id(owner["id"], "artifact run ID") != run_id or owner.get("head_sha") != revision:
        raise ValueError("artifact metadata belongs to a different run/head")
    positive_id(artifact.get("size_in_bytes"), "artifact archive size")
    if artifact.get("digest") != "sha256:" + str(artifact.get("archive_sha256")):
        raise ValueError("hosted and downloaded artifact digests disagree")
    ledger = ledger_identity(capture)
    provenance = provenance_records(directory, capture, contract, retained)

    summary = summarize.summarize(directory, contract=contract)
    if (summary.get("calibration", {}).get("cells")
            and run["workflow"] != (contract.get("calibration") or {}).get("workflow")):
        raise ValueError("calibration configuration belongs to another workflow")
    measurement_passed = summary["validation"]["passed"]
    if ("native_darwin_arm64" not in manifest or "native_environment" not in completion
            or "successful_native_cells" not in completion):
        raise MissingEvidence("capture lacks native environment/success observation")
    native = manifest["native_darwin_arm64"]
    successes = sum(row["status"] == "passed" and row.get("mode") == "native" for row in results)
    if (not isinstance(native, bool) or completion["native_environment"] is not native
            or type(completion["successful_native_cells"]) is not int
            or completion["successful_native_cells"] != successes):
        raise ValueError("native environment/success observations contradict manifest/results")
    outcomes = {"native_environment": native, "successful_native_cells": successes,
                "status_counts": summary["status_counts"],
                "experiment_inventory": summary.get("experiment_inventory"),
                "qualification": summary.get("qualification"),
                "calibration": summary.get("calibration"),
                "validation_errors": summary["validation"]["errors"],
                "scope": "Observed outcomes only. Passing historical integrity does not require successful native cells and does not establish performance or corpus acceptance."}
    missing_products = [item["path"] for item in summary["validation"]["artifact_checks"]
                        if item["status"] == "not-retained"]
    observation = Observation("BUILD.0 compilation capture", revision, trees=(*SOURCE_SCOPE, workflow))
    integrity = {"status": "passed" if measurement_passed else "failed",
            "audited_baseline": baseline, "measurement_revision": revision,
            "run": run, "artifact": artifact, "retained_files_verified": len(retained),
            "committed_producers_verified": len(producers),
            "producer_contract": {key: contract[key] for key in
                                  ("contract_id", "cleanup_required", "committed_source_contract_verified", "source_sha256")},
            "limitations": summary["validation"]["limitations"], "execution_ledger": ledger, "api_provenance": provenance,
            "products_not_retained": missing_products,
            "archive_verification": "Declared hosted metadata/digests only; archive bytes are not implicitly fetched or rehashed.",
            "scope": HISTORICAL_SCOPE}
    if not measurement_passed:
        integrity["reason"] = "measurement evidence failed validation: " + json.dumps(summary["validation"]["errors"])
    else:
        integrity["observer_qualification"] = observer_qualification(directory, capture, results, contract)
    return integrity, observation, outcomes


def verify_capture(directory, history_repository=ROOT, target=None):
    result = {"schema": "forge.compilation-capture-verification.v1", "status": "incomplete",
              "historical_integrity": None, "measurement_outcomes": None, "applicability": None,
              "validation_producer_sha256": {
                  name: summarize.digest(Path(__file__).with_name(name)) for name in
                  ("verify.py", "contracts.py", "inventory.py", "validate_observations.py",
                   "validate_calibration.py", "summarize.py")},
              "history_verifier_sha256": summarize.digest(ROOT / "docs/research/evidence_revisions.py")}
    try:
        history = History(history_repository)
        integrity, observation, outcomes = historical(directory, history)
        result.update(status=integrity["status"], historical_integrity=integrity, measurement_outcomes=outcomes)
        if target is not None:
            resolved_target = None
            try:
                resolved_target = history.commit(target)
            except MissingEvidence as error:
                applicability = {"observation": observation.name, "recorded_revision": observation.revision,
                                 "status": "unknown", "reason": str(error)}
            else:
                # Resolve a movable name once, then compare and record that same commit.
                applicability = compare(history, observation, resolved_target)
            result["applicability"] = {**applicability, "requested_target": target,
                                       "target_revision": resolved_target, "scope": list(observation.trees),
                                       "interpretation": APPLICABILITY_SCOPE,
                                       "build_file_policy": "tests/CMakeLists.txt is included because it controls driver construction; test-only edits there can change source identity without proving a semantic difference."}
            if applicability["status"] == "unknown" and result["status"] != "failed":
                result["status"] = "incomplete"
    except MissingEvidence as error:
        result.update(status="incomplete", historical_integrity={"status": "incomplete", "reason": str(error)})
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
        result.update(status="failed", historical_integrity={"status": "failed", "reason": str(error)})
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--history", type=Path, default=ROOT)
    parser.add_argument("--target", help="optional committed source target; use HEAD explicitly")
    parser.add_argument("--output", type=Path, help="write JSON outside the immutable capture directory")
    args = parser.parse_args(argv)
    if args.output and args.output.resolve().is_relative_to(args.directory.resolve()):
        parser.error("verification output must be outside the capture directory")
    result = verify_capture(args.directory, args.history, args.target)
    text = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", dir=args.output.parent, prefix=args.output.name + ".",
                                         suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
        try:
            temporary.write_text(text)
            temporary.replace(args.output)
        finally:
            temporary.unlink(missing_ok=True)
    else:
        print(text, end="")
    return {"passed": 0, "failed": 1, "incomplete": 2}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
