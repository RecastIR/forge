#!/usr/bin/env python3
"""Validate IO.1b provenance, scenario semantics and applicability separately.

Exit 0: requested checks passed; preserved failed captures remain failures.
Exit 1: contradictory evidence or an unmet requested qualification.
Exit 2: missing receipt or producer history. No downloads or native executions.
"""

import argparse
import copy
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import sys

import capture
from evidence_revisions import (APPLICABILITY_SCOPE, History, MissingEvidence, Observation,
                                compare, require_commit, sha256)

HERE, ROOT = capture.HERE, capture.ROOT
require, parse, same = capture.require, capture.parse, capture.same
HEX = re.compile(r"[0-9a-f]{64}\Z")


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
    require(type(host.get("pointer_bytes")) is int and host["pointer_bytes"] == 8,
            "host must use 64-bit capture interpreter")
    expected = {"windows": ("Windows", {"AMD64", "x86_64"}),
                "darwin": ("Darwin", {"arm64"}), "model": ("Linux", {"x86_64"})}
    system, machines = expected[kind]
    require(host.get("system") == system and host.get("machine") in machines, "host/profile mismatch")
    require(all(type(host.get(key)) is str and host[key] for key in ("release", "version", "python")),
            "missing host identity")
    if kind == "windows":
        require(host.get("sdk") == "10.0.26100.0" and host.get("vc_tools") == "14.44.35207",
                "wrong Windows SDK/toolset")
        identity = host.get("windows", {})
        require(type(identity.get("build")) is int and identity["build"] > 0,
                "missing native Windows build identity")
        require(str(identity["build"]) == str(identity.get("edition_registry", {}).get("CurrentBuildNumber")),
                "Windows build identities disagree")
    elif kind == "darwin":
        require(type(host.get("page_size")) is int and host["page_size"] > 0,
                "missing Darwin page size")
        require(type(host.get("sdk_path")) is str and host["sdk_path"].startswith("/"),
                "missing selected Darwin SDK")


def check_commands(receipt):
    commands = receipt["commands"]
    require(type(commands) is list and all(type(row) is dict for row in commands), "invalid commands")
    labels = [row.get("label") for row in commands]
    expected_labels = (["native-translation", "darwin-os", "darwin-sdk", "darwin-sdk-path"]
                       if receipt["kind"] == "darwin" else []) + ["compiler", "build", "execute"]
    require(labels == expected_labels, "command inventory/order mismatch")
    by_label = {row["label"]: row for row in commands}
    for label, row in by_label.items():
        require(row.get("timed_out") is not True and type(row.get("exit_code")) is int,
                "missing command outcome or unexpected timeout")
        allowed = (0, 1) if label == "native-translation" else (
            (0, 2) if label == "compiler" and receipt["kind"] == "windows" else (0,))
        require(row["exit_code"] in allowed, f"{label} did not succeed")
        require(type(row.get("stdout")) is str and type(row.get("stderr")) is str,
                "command output missing")
        require(type(row.get("argv")) is list and all(type(x) is str for x in row["argv"]),
                "command argv missing")
        require(type(row.get("timeout_seconds")) is int and 0 < row["timeout_seconds"] <= 60,
                "unbounded capture command")
        require(normalized_path(row.get("cwd", "")) == normalized_path(receipt["output_directory"]),
                "unexpected command working directory")
    kind, profile = receipt["kind"], receipt["profile"]
    windows = kind == "windows"
    path_type = PureWindowsPath if windows else PurePosixPath
    source = path_type(receipt["source_root"]) / capture.PREFIX / capture.FIXTURES[kind]
    binary = path_type(receipt["output_directory"]) / ("fixture.exe" if windows else "fixture")
    compiler = receipt["compiler"]
    if windows:
        require(profile == "release", "Windows sanitizer profile not admitted")
        wanted = [compiler, "/nologo", "/std:c11", "/W4", "/WX", "/O2", "/MD", "/Bv",
                  str(source), "/Fe:" + str(binary)]
    else:
        flags = ["-std=c++20", "-Wall", "-Wextra", "-Werror", "-g", "-pthread"]
        if kind == "darwin":
            flags += ["-isysroot", receipt["host"]["sdk_path"]]
        flags += (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                   "-fno-omit-frame-pointer"] if profile == "sanitize" else ["-O2"])
        wanted = [compiler, *flags, str(source), "-o", str(binary)]
    require([normalized_path(x) for x in by_label["build"]["argv"]] ==
            [normalized_path(x) for x in wanted], "build does not match the qualified source/flags/output")
    require([normalized_path(x) for x in by_label["execute"]["argv"]] == [normalized_path(str(binary))],
            "executed binary differs from built binary")
    require(by_label["compiler"]["argv"] == ([compiler] if windows else [compiler, "--version"]),
            "compiler identity command mismatch")
    require(by_label["compiler"]["stdout"] or by_label["compiler"]["stderr"], "empty compiler identity")
    require(by_label["execute"]["stderr"] == "", "fixture/runtime emitted diagnostics")
    require(receipt["binary"]["name"] == binary.name and type(receipt["binary"]["bytes"]) is int and
            receipt["binary"]["bytes"] > 0, "invalid executable identity")
    digest(receipt["binary"]["sha256"])
    instrumentation = receipt["instrumentation"]
    require(instrumentation.get("sanitizers") == (["address", "undefined"] if profile == "sanitize" else []),
            "instrumentation profile mismatch")
    require(instrumentation.get("translation_units") == [f"{capture.PREFIX}/{capture.FIXTURES[kind]}"],
            "instrumented source scope mismatch")
    require(instrumentation.get("race_detector") is False and instrumentation.get("leak_detection_claim") is False,
            "unqualified race/leak claim")
    require(same(by_label["execute"]["environment"], instrumentation.get("environment")),
            "sanitizer environment differs from executed command")
    if profile == "sanitize":
        environment = instrumentation["environment"]
        require(same(environment, capture.SANITIZER_ENVIRONMENT), "unqualified sanitizer execution options")
    else:
        require(instrumentation["environment"] == {}, "unexpected release instrumentation")
    if kind == "darwin":
        require(by_label["native-translation"]["argv"] == ["sysctl", "-in", "sysctl.proc_translated"] and
                by_label["native-translation"]["stdout"].strip() != "1", "translated Darwin capture")
        require(by_label["darwin-os"]["argv"] == ["sw_vers"] and
                by_label["darwin-sdk"]["argv"] == ["xcrun", "--sdk", "macosx", "--show-sdk-version"] and
                by_label["darwin-sdk-path"]["argv"] == ["xcrun", "--sdk", "macosx", "--show-sdk-path"],
                "Darwin identity probe command mismatch")
        require(by_label["darwin-sdk-path"]["stdout"].strip() == receipt["host"]["sdk_path"], "SDK mismatch")
        require(by_label["darwin-os"]["stdout"].strip() and by_label["darwin-sdk"]["stdout"].strip(),
                "missing Darwin OS/SDK observations")
    raw = by_label["execute"]["stdout"]
    require(sha256(raw.encode()) == digest(receipt["stdout_sha256"]), "raw stdout digest mismatch")
    observations = capture.rows(raw)
    require(same(observations, receipt["observations"]), "raw and normalized observations differ")
    return observations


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
    current = HERE / capture.PREDICATES[kind]
    require(sha256(current.read_bytes()) == chosen["validator_sha256"], "semantic validator changed without review")
    return capture.module(current)


def check(receipt, entry, history, profiles):
    require(receipt.get("schema") == capture.SCHEMA and receipt.get("baseline") == capture.BASELINE,
            "unknown schema/baseline")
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
    require(set(files) == set(capture.source_scope(receipt["kind"])), "incomplete producer source scope")
    for path, recorded in files.items():
        require(sha256(history.read(revision, path)) == digest(recorded), "historical source identity mismatch")
    require(receipt.get("status") == entry.get("status") and entry["status"] in ("passed", "failed"),
            "capture status differs from ledger")
    hosted_binding(entry, receipt, history)
    if receipt["status"] == "failed":
        require(type(receipt.get("failure")) is str and receipt["failure"] and
                type(receipt.get("failure_stage")) is str, "failed capture lacks diagnostics")
        return None
    require("failure" not in receipt and "failure_stage" not in receipt, "passed capture carries failure")
    check_host(receipt)
    observations = check_commands(receipt)
    semantics = predicate(receipt, profiles)
    semantics.validate(observations)
    return semantics


def rewrite_observations(receipt, observations):
    changed = copy.deepcopy(receipt)
    raw = "".join(json.dumps(row, sort_keys=True) + "\n" for row in observations)
    next(row for row in changed["commands"] if row["label"] == "execute")["stdout"] = raw
    changed["stdout_sha256"] = sha256(raw.encode())
    changed["observations"] = observations
    return changed


def self_check(receipt, entry, history, profiles, semantics):
    controls = []
    changed = copy.deepcopy(receipt)
    changed["host"]["pointer_bytes"] = True
    controls.append(("host-bool-integer-confusion", changed))
    changed = copy.deepcopy(receipt)
    changed["instrumentation"]["race_detector"] = True
    controls.append(("unqualified-race-claim", changed))
    changed = copy.deepcopy(receipt)
    next(row for row in changed["commands"] if row["label"] == "execute")["argv"][0] += "-stale"
    controls.append(("different-executed-binary", changed))
    changed = copy.deepcopy(receipt)
    changed["observations"] = []
    controls.append(("normalized-only-corruption", changed))
    changed = copy.deepcopy(receipt)
    changed["source_files"][f"{capture.PREFIX}/{capture.FIXTURES[receipt['kind']]}"] = "0" * 64
    controls.append(("producer-digest-corruption", changed))
    changed = copy.deepcopy(receipt)
    next(row for row in changed["commands"] if row["label"] == "execute")["stderr"] = "AddressSanitizer: diagnostic\n"
    controls.append(("runtime-diagnostic-with-zero-exit", changed))
    if receipt["profile"] == "sanitize":
        changed = copy.deepcopy(receipt)
        changed["instrumentation"]["environment"]["ASAN_OPTIONS"] = "exitcode=0"
        next(row for row in changed["commands"] if row["label"] == "execute")["environment"]["ASAN_OPTIONS"] = "exitcode=0"
        controls.append(("sanitizer-zero-exit-override", changed))
    if receipt["kind"] == "darwin":
        changed = copy.deepcopy(receipt)
        next(row for row in changed["commands"] if row["label"] == "darwin-sdk")["argv"] = ["echo", "unverified"]
        controls.append(("substituted-sdk-probe", changed))
    if receipt.get("hosted", {}).get("GITHUB_RUN_ID"):
        changed = copy.deepcopy(receipt)
        changed["hosted"]["GITHUB_SHA"] = "1" * 40
        controls.append(("unrelated-workflow-event", changed))
    for name, observations in semantics.corruption_controls(receipt["observations"]):
        controls.append((name, rewrite_observations(receipt, observations)))
    for name, changed in controls:
        try:
            check(changed, entry, history, profiles)
        except (ValueError, KeyError, TypeError):
            continue
        raise ValueError(f"false pass for coordinated corruption: {name}")
    variations = []
    for name in ("legitimate_variations", "characterization_variations"):
        if hasattr(semantics, name):
            variations.extend(getattr(semantics, name)(receipt["observations"]))
    for name, observations in variations:
        check(rewrite_observations(receipt, observations), entry, history, profiles)
    return {"rejected_controls": len(controls), "accepted_variations": len(variations)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("historical", "applicability"))
    parser.add_argument("--directory", type=Path, default=HERE)
    parser.add_argument("--history", type=Path, default=ROOT)
    parser.add_argument("--revision", default="HEAD")
    parser.add_argument("--require-profiles", action="store_true")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    try:
        directory = args.directory.resolve()
        ledger = parse(receipt_bytes(directory, "captures.json"))
        profiles = parse(receipt_bytes(directory, "semantic-profiles.json"))
        require(type(ledger) is list and type(profiles) is list, "invalid qualification inventories")
        history = History(args.history)
        passed = set()
        seen = set()
        reports = []
        for entry in ledger:
            require(entry["name"] not in seen, "duplicate capture ledger identity")
            seen.add(entry["name"])
            raw = receipt_bytes(directory, entry["receipt"])
            require(sha256(raw) == digest(entry["sha256"]), "receipt digest mismatch")
            receipt = parse(raw)
            semantics = check(receipt, entry, history, profiles)
            report = {"name": entry["name"], "status": receipt["status"], "revision": receipt["source_revision"]}
            if semantics:
                passed.add((receipt["kind"], receipt["profile"]))
                if args.self_check:
                    report.update(self_check(receipt, entry, history, profiles, semantics))
                if args.command == "applicability":
                    observation = Observation(entry["name"], receipt["source_revision"], receipt["source_files"])
                    report["applicability"] = compare(history, observation, args.revision)
            else:
                report["failure_stage"] = receipt["failure_stage"]
            reports.append(report)
        required = {("windows", "release"), ("darwin", "release"), ("darwin", "sanitize"),
                    ("model", "release"), ("model", "sanitize")}
        if args.require_profiles:
            require(required <= passed, f"required qualification missing: {sorted(required - passed)}")
            if args.command == "applicability":
                current = {(entry["kind"], entry["profile"]) for entry, report in zip(ledger, reports)
                           if report.get("applicability", {}).get("status") == "unchanged"}
                require(required <= current, f"current source applicability missing: {sorted(required - current)}")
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
