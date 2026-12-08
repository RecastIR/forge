#!/usr/bin/env python3
"""Validate IO.1b provenance, scenario semantics and applicability separately.

Exit 0: requested checks passed; preserved failed captures remain failures.
Exit 1: contradictory evidence or an unmet requested qualification.
Exit 2: missing receipt or producer history. No downloads or native executions.
"""

import argparse
import copy
import json
from functools import partial
from pathlib import Path, PurePosixPath
from types import SimpleNamespace
import re
import sys

import capture
import historical_contracts
import receipt_controls
from evidence_revisions import (APPLICABILITY_SCOPE, History, MissingEvidence, Observation,
                                compare, require_commit, sha256)

HERE, ROOT = capture.HERE, capture.ROOT
require, parse, same = capture.require, capture.parse, capture.same
HEX = re.compile(r"[0-9a-f]{64}\Z")
TRACE_CONTRACT = "bounded-lifecycle-traces-v2"


def digest(value):
    require(type(value) is str and HEX.fullmatch(value), "invalid SHA-256")
    return value


def positive(value):
    require(type(value) in (int, str) and re.fullmatch(r"[1-9][0-9]*", str(value)),
            "invalid hosted identifier")
    return str(value)


def normalized_path(value):
    return value.replace("\\", "/")


def receipt_bytes(directory, name):
    require(type(name) is str, "receipt path must be text")
    path = PurePosixPath(name)
    require(not path.is_absolute() and ".." not in path.parts and "\\" not in name,
            "receipt path escapes evidence directory")
    resolved = (directory / path).resolve()
    require(resolved.is_relative_to(directory.resolve()), "receipt symlink escapes evidence directory")
    if not resolved.is_file():
        raise MissingEvidence(f"missing receipt: {resolved}")
    return resolved.read_bytes()


def check_host(receipt):
    host, kind = receipt["host"], receipt["kind"]
    require(type(host) is dict, "host identity must be an object")
    require(type(host.get("pointer_bytes")) is int and host["pointer_bytes"] == 8,
            "host must use 64-bit capture interpreter")
    expected = {"windows": ("Windows", {"AMD64", "x86_64"}),
                "darwin": ("Darwin", {"arm64"}), "model": ("Linux", {"x86_64"})}
    system, machines = expected[kind]
    require(host.get("system") == system and host.get("machine") in machines, "host/profile mismatch")
    require(all(type(host.get(key)) is str and host[key] for key in ("release", "version", "python")),
            "missing host identity")
    if kind == "model":
        require(type(host.get("page_size")) is int and host["page_size"] > 0,
                "missing Linux page size")
    if kind == "windows":
        require(host.get("sdk") == "10.0.26100.0" and host.get("vc_tools") == "14.44.35207",
                "wrong Windows SDK/toolset")
        identity = host.get("windows", {})
        require(type(identity) is dict, "Windows native identity must be an object")
        require(type(identity.get("build")) is int and identity["build"] > 0,
                "missing native Windows build identity")
        require(str(identity["build"]) == str(identity.get("edition_registry", {}).get("CurrentBuildNumber")),
                "Windows build identities disagree")
    elif kind == "darwin":
        require(type(host.get("page_size")) is int and host["page_size"] > 0,
                "missing Darwin page size")
        require(type(host.get("sdk_path")) is str and host["sdk_path"].startswith("/"),
                "missing selected Darwin SDK")


def check_observations(receipt, raw):
    require(sha256(raw.encode()) == digest(receipt.get("stdout_sha256")), "raw stdout digest mismatch")
    observations = capture.rows(raw)
    require(same(observations, receipt.get("observations")), "raw and normalized observations differ")
    return observations


def at_layer(layer, function, *args):
    """Give corruption controls an explicit validation boundary and diagnostic."""
    try:
        return function(*args)
    except (ValueError, KeyError, TypeError) as error:
        raise ValueError(f"{layer}: {error}") from error


def hosted_binding(entry, receipt, history):
    hosted = receipt.get("hosted", {})
    if not hosted.get("GITHUB_RUN_ID"):
        require(not any(key in entry for key in ("run_id", "artifact_id", "job_id")),
                "local receipt falsely marked as hosted")
        return
    for key, observed in (("run_id", "GITHUB_RUN_ID"), ("run_attempt", "GITHUB_RUN_ATTEMPT")):
        require(positive(entry.get(key)) == positive(hosted.get(observed)), "hosted run/attempt mismatch")
    for key in ("job_id", "artifact_id"):
        positive(entry.get(key))
    digest(entry.get("artifact_digest", "").removeprefix("sha256:"))
    require(entry.get("head_sha") == receipt["source_revision"], "hosted source head mismatch")
    require(entry.get("job_name") == hosted.get("GITHUB_JOB"), "hosted job mismatch")
    require(hosted.get("GITHUB_REPOSITORY") == "RecastIR/forge", "wrong hosted repository")
    runner = {"windows": ("Windows", "X64"), "darwin": ("macOS", "ARM64"), "model": ("Linux", "X64")}
    require((hosted.get("RUNNER_OS"), hosted.get("RUNNER_ARCH")) == runner[receipt["kind"]],
            "hosted runner identity contradicts native/model profile")
    event_sha = require_commit(hosted.get("GITHUB_SHA"), "workflow event SHA")
    require(event_sha == entry.get("event_sha"), "workflow event revision differs from ledger")
    require(history.is_ancestor(receipt["source_revision"], event_sha),
            "workflow event does not contain the producer head")
    workflow = entry.get("workflow", "")
    require(workflow.startswith(".github/workflows/") and ".." not in PurePosixPath(workflow).parts,
            "invalid workflow identity")
    require(sha256(history.read(event_sha, workflow)) == digest(entry.get("workflow_sha256")),
            "executed workflow source identity mismatch")


def predicate(receipt, profiles):
    kind, files = receipt["kind"], receipt["source_files"]
    candidates = [item for item in profiles if item["kind"] == kind and
                  item["fixture_sha256"] == files[f"{capture.PREFIX}/{capture.FIXTURES[kind]}"] and
                  item["producer_predicate_sha256"] == files[f"{capture.PREFIX}/{capture.PREDICATES[kind]}"]]
    require(len(candidates) == 1, "unrecognized or ambiguous historical semantic profile")
    chosen = candidates[0]
    filename = chosen.get("validator_file", capture.PREDICATES[kind])
    allowed = {capture.PREDICATES[kind]}
    if kind == "windows":
        allowed.add("historical_windows_v1.py")
    require(filename in allowed, "historical semantic validator is not an audited local module")
    current = HERE / filename
    require(sha256(current.read_bytes()) == chosen["validator_sha256"], "semantic validator changed without review")
    module = capture.module(current)
    contract = chosen.get("evidence_contract", chosen["name"])
    result = {"evidence_contract": contract, "profile_name": chosen["name"]}
    for name in ("validate", "corruption_controls", "legitimate_variations", "characterization_variations"):
        if hasattr(module, name):
            function = getattr(module, name)
            result[name] = partial(function, evidence_contract=contract) if kind == "model" else function
    return SimpleNamespace(**result)


def validate_closure_failure(receipt, original):
    historical_contracts.closure_profile(receipt)
    rows = receipt["observations"]
    require(len(rows) == 9 and rows[5].get("id") == "IO-O06" and
            type(rows[5].get("facts")) is dict and
            type(rows[5]["facts"].get("packet_error")) is int and
            rows[5]["facts"]["packet_error"] == 109,
            "historical IO-O06 closure observation must be ERROR_BROKEN_PIPE (109)")
    # This validator checks the observed discovery across every scenario. It does
    # not supply the experiment's original pass/fail predicate.
    corrected = HERE / "windows_semantics.py"
    require(sha256(corrected.read_bytes()) ==
            "fca535fd6a3ac20a54f547afc1f8df45a8c32d826d02f45b31ddd198ee40a0fd",
            "corrected Windows observation validator changed without audit")
    capture.module(corrected).validate(rows)
    try:
        original.validate(rows)
    except ValueError as error:
        require(f"ValueError: {error}" == historical_contracts.CLOSURE_FAILURE,
                "audited original predicate rejected for an unrelated reason")
    else:
        raise ValueError("audited original closure predicate unexpectedly accepted the observation")


def check(receipt, entry, history, profiles):
    require(receipt.get("schema") == capture.SCHEMA and receipt.get("baseline") == capture.BASELINE,
            "unknown schema/baseline")
    require(receipt.get("status") == entry.get("status") and entry["status"] in ("passed", "failed"),
            "capture status differs from ledger")
    if receipt["status"] == "failed" or historical_contracts.reserves_failed_experiment(receipt, entry):
        at_layer("failure-contract", historical_contracts.failure_contract, receipt, entry)
    else:
        require("failure" not in receipt and "failure_stage" not in receipt, "passed capture carries failure")
    revision = require_commit(receipt.get("source_revision"), "source")
    require(revision == entry.get("revision") == receipt.get("expected_source_revision"), "producer mismatch")
    require(history.is_ancestor(capture.BASELINE, revision), "producer does not descend from audited baseline")
    require(receipt.get("committed_source") is True and receipt.get("dirty_source_files") == [],
            "dirty development evidence cannot qualify")
    require(receipt.get("kind") in capture.FIXTURES and receipt.get("profile") in ("release", "sanitize"),
            "unknown fixture/profile")
    require(entry.get("kind") == receipt["kind"] and entry.get("profile") == receipt["profile"],
            "ledger profile mismatch")
    files = receipt.get("source_files", {})
    require(type(files) is dict and set(files) == set(capture.source_scope(receipt["kind"])),
            "incomplete producer source scope")
    for path, recorded in files.items():
        require(sha256(history.read(revision, path)) == digest(recorded), "historical source identity mismatch")
    at_layer("producer-contract", historical_contracts.producer_contract, receipt)
    at_layer("receipt-scope", historical_contracts.receipt_scope, receipt)
    at_layer("workflow", hosted_binding, entry, receipt, history)
    at_layer("host", check_host, receipt)
    raw = at_layer("commands", historical_contracts.check_commands, receipt)
    observations = at_layer("raw-observations", check_observations, receipt, raw)
    semantics = at_layer("semantic-profile", predicate, receipt, profiles)
    if receipt["status"] == "failed":
        at_layer("closure-observation", validate_closure_failure, receipt, semantics)
        return None
    at_layer("semantics", semantics.validate, observations)
    return semantics


def checked_record(raw, entry, history, profiles):
    require(sha256(raw) == digest(entry["sha256"]), "receipt digest mismatch")
    receipt = parse(raw)
    require(type(receipt) is dict, "receipt must be an object")
    return receipt, check(receipt, entry, history, profiles)


def rewrite_observations(receipt, observations):
    changed = copy.deepcopy(receipt)
    raw = "".join(json.dumps(row, sort_keys=True) + "\n" for row in observations)
    next(row for row in changed["commands"] if row["label"] == "execute")["stdout"] = raw
    changed["stdout_sha256"] = sha256(raw.encode())
    changed["observations"] = observations
    return changed


def self_check(receipt, entry, history, profiles, semantics):
    controls = receipt_controls.negative_controls(receipt, entry, rewrite_observations)
    if semantics is not None:
        for name, observations in semantics.corruption_controls(receipt["observations"]):
            controls.append((name, "semantics:", rewrite_observations(receipt, observations), entry))
    results = []
    for name, expected, changed, altered_entry in controls:
        raw = (json.dumps(changed, indent=2, allow_nan=False) + "\n").encode()
        ledger = {**altered_entry, "sha256": sha256(raw)}
        try:
            checked_record(raw, ledger, history, profiles)
        except ValueError as error:
            reason = str(error)
            require(expected in reason, f"{name}: wrong rejection layer: {reason}")
            results.append({"name": name, "intended_layer": expected.rstrip(":"),
                            "reason": reason, "receipt_digest_recomputed": True})
        else:
            raise ValueError(f"false pass for coordinated corruption: {name}")

    # Test the selector itself with coherent unknown identity input. The full
    # provenance path would reject a forged source digest earlier; that incidental
    # rejection must not count as coverage of this independent contract gate.
    unknown = copy.deepcopy(receipt)
    unknown["source_files"][f"{capture.PREFIX}/capture.py"] = "0" * 64
    try:
        historical_contracts.producer_contract(unknown)
    except ValueError as error:
        require("unrecognized historical producer contract" in str(error),
                "unknown producer rejected for an unrelated reason")
        results.append({"name": "IO-EN24-unrecognized-producer-contract",
                        "intended_layer": "producer-contract selector",
                        "reason": str(error), "entry_point": "isolated audited-contract selector"})
    else:
        raise ValueError("false pass for unrecognized historical producer contract")

    variations = receipt_controls.positive_controls(receipt)
    if semantics is not None:
        for function in ("legitimate_variations", "characterization_variations"):
            if hasattr(semantics, function):
                variations.extend((name, rewrite_observations(receipt, observations))
                                  for name, observations in getattr(semantics, function)(receipt["observations"]))
    for name, changed in variations:
        raw = (json.dumps(changed, indent=2, allow_nan=False) + "\n").encode()
        checked_record(raw, {**entry, "sha256": sha256(raw)}, history, profiles)
    return {"rejected_controls": len(results), "accepted_variations": len(variations),
            "control_results": results, "positive_controls": [name for name, _ in variations]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("historical", "applicability"))
    parser.add_argument("--directory", type=Path, default=HERE)
    parser.add_argument("--history", type=Path, default=ROOT)
    parser.add_argument("--revision", default="HEAD")
    parser.add_argument("--require-profiles", action="store_true")
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--require-model-traces", action="store_true",
                        help="require release and sanitizer evidence under the strengthened trace contract")
    args = parser.parse_args()
    try:
        directory = args.directory.resolve()
        ledger = parse(receipt_bytes(directory, "captures.json"))
        profiles = parse(receipt_bytes(directory, "semantic-profiles.json"))
        require(type(ledger) is list and type(profiles) is list, "invalid qualification inventories")
        history = History(args.history)
        passed = set()
        trace_profiles = set()
        current_trace_profiles = set()
        seen = set()
        reports = []
        for entry in ledger:
            require(entry["name"] not in seen, "duplicate capture ledger identity")
            seen.add(entry["name"])
            raw = receipt_bytes(directory, entry["receipt"])
            receipt, semantics = checked_record(raw, entry, history, profiles)
            report = {"name": entry["name"], "status": receipt["status"], "revision": receipt["source_revision"]}
            if args.self_check:
                report.update(self_check(receipt, entry, history, profiles, semantics))
            if semantics:
                passed.add((receipt["kind"], receipt["profile"]))
                report["evidence_contract"] = semantics.evidence_contract
                if receipt["kind"] == "model" and semantics.evidence_contract == TRACE_CONTRACT:
                    trace_profiles.add(receipt["profile"])
                if args.command == "applicability":
                    observation = Observation(entry["name"], receipt["source_revision"], receipt["source_files"])
                    report["applicability"] = compare(history, observation, args.revision)
                    if (receipt["kind"] == "model" and semantics.evidence_contract == TRACE_CONTRACT and
                            report["applicability"]["status"] == "unchanged"):
                        current_trace_profiles.add(receipt["profile"])
            else:
                report["failure_stage"] = receipt["failure_stage"]
                report["historical_validation"] = "valid record of a failed experiment"
                report["observation"] = "verified profile-specific closure hypothesis contradiction"
                report["qualifies_as_success"] = False
            reports.append(report)
        required = {("windows", "release"), ("darwin", "release"), ("darwin", "sanitize"),
                    ("model", "release"), ("model", "sanitize")}
        if args.require_profiles:
            require(required <= passed, f"required qualification missing: {sorted(required - passed)}")
            if args.command == "applicability":
                current = {(entry["kind"], entry["profile"]) for entry, report in zip(ledger, reports)
                           if report.get("applicability", {}).get("status") == "unchanged"}
                require(required <= current, f"current source applicability missing: {sorted(required - current)}")
        if args.require_model_traces:
            required_traces = {"release", "sanitize"}
            require(required_traces <= trace_profiles,
                    f"strengthened model trace qualification missing: {sorted(required_traces - trace_profiles)}")
            if args.command == "applicability":
                require(required_traces <= current_trace_profiles,
                        "current strengthened model trace source applicability missing")
        print(json.dumps({"command": args.command, "captures": reports,
                          "scope": APPLICABILITY_SCOPE if args.command == "applicability" else
                          "Offline integrity and scenario semantics; not independent execution authentication"}, indent=2))
        return 0
    except MissingEvidence as error:
        print(f"missing evidence: {error}", file=sys.stderr)
        return 2
    except (ValueError, KeyError, TypeError, OSError) as error:
        print(f"invalid evidence: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
