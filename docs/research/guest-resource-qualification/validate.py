#!/usr/bin/env python3
"""Check retained IO.1a provenance separately from later source applicability.

Exit 0: historical integrity passed (recorded failures remain failures).
Exit 1: contradictory/corrupted evidence, or a requested qualification is absent.
Exit 2: missing evidence or Git history. Nothing is downloaded or executed.
"""

import argparse
import ast
import copy
import importlib.util
import json
import math
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RELATIVE = "docs/research/guest-resource-qualification"
sys.path.insert(0, str(HERE.parent))
from evidence_revisions import (APPLICABILITY_SCOPE, History, MissingEvidence, Observation,  # noqa: E402
                                compare, require_commit, sha256)

SPEC = importlib.util.spec_from_file_location("io1a_capture_validation", HERE / "capture.py")
CAPTURE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CAPTURE)
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
SCHEMA_V1 = "forge.guest-resource-qualification.v1"
SCHEMA_V2 = "forge.guest-resource-qualification.v2"
SCHEMAS = {SCHEMA_V1, SCHEMA_V2}
SOURCE_SCOPE = {f"{RELATIVE}/{name}" for name in ("capture.py", "windows.c", "posix.c", "retention.cpp")}
SOURCE_SCOPE |= {"docs/research/evidence_revisions.py",
                 "docs/research/runtime-component-sourcing/windows_reference.py"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"non-JSON numeric constant: {value}")


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)


def digest(value, label):
    require(isinstance(value, str) and HEX64.fullmatch(value), f"invalid SHA-256: {label}")
    return value


def identifier(value, label):
    require(not isinstance(value, bool) and re.fullmatch(r"[1-9][0-9]*", str(value)) is not None,
            f"invalid positive identifier: {label}")
    return str(value)


def basename(value):
    return value.replace("\\", "/").split("/")[-1]


def historical_inventories(raw):
    """Read inventories and the declared schema from recorded code as data."""
    result = {}
    tree = ast.parse(raw)
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in {"WINDOWS", "POSIX", "MODEL", "BASELINE"}:
                require(name not in result, f"duplicate historical inventory: {name}")
                value = ast.literal_eval(node.value)
                if name == "BASELINE":
                    require_commit(value, "producer baseline")
                else:
                    require(isinstance(value, dict) and value and
                            all(isinstance(key, str) and isinstance(item, str) for key, item in value.items()),
                            f"invalid historical inventory: {name}")
                result[name] = value
    require(set(result) == {"WINDOWS", "POSIX", "MODEL", "BASELINE"}, "missing historical observation inventory")
    schemas = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                if isinstance(key, ast.Constant) and key.value == "schema":
                    schemas.append(ast.literal_eval(value))
    require(len(schemas) == 1 and schemas[0] in SCHEMAS, "missing or unsupported historical producer schema")
    result["SCHEMA"] = schemas[0]
    return result


def checked_rows(text, expected):
    # capture.validate_rows owns the common inventory/outcome rules; this validator
    # additionally rejects ambiguous JSON before that parser consumes retained text.
    for line in text.splitlines():
        if line.strip():
            parse(line)
    try:
        return CAPTURE.validate_rows(text, expected)
    except (RuntimeError, KeyError, TypeError) as error:
        raise ValueError(str(error)) from error


class Validator:
    def __init__(self, directory, history):
        self.directory = Path(directory).resolve()
        self.history = history
        self.rejected_entries = []

    def load(self, name):
        path = PurePosixPath(name)
        require(not path.is_absolute() and ".." not in path.parts and "\\" not in name,
                f"invalid evidence path: {name}")
        local = (self.directory / path).resolve()
        require(local.is_relative_to(self.directory), f"evidence path escapes directory: {name}")
        if not local.is_file():
            raise MissingEvidence(f"missing retained evidence: {name}")
        return local.read_bytes()

    def hosted_binding(self, entry, receipt, revision):
        hosted = receipt.get("hosted", {})
        run_id = hosted.get("GITHUB_RUN_ID")
        if not run_id:
            require(not any(entry.get(key) is not None for key in
                            ("run_id", "run_attempt", "job_id", "artifact_id", "artifact_digest")),
                    "local receipt falsely carries hosted execution identifiers")
            return "local committed capture; no hosted execution attestation"

        for key in ("run_id", "run_attempt", "job_id", "artifact_id", "artifact_digest",
                    "head_sha", "job_name", "workflow"):
            if entry.get(key) is None:
                raise MissingEvidence(f"hosted capture lacks {key}: {entry['name']}")
        require(identifier(entry["run_id"], "run_id") == identifier(run_id, "receipt run id"),
                "workflow run does not match receipt")
        require(identifier(entry["run_attempt"], "run_attempt") ==
                identifier(hosted.get("GITHUB_RUN_ATTEMPT"), "receipt run attempt"),
                "workflow attempt does not match receipt")
        identifier(entry["job_id"], "job_id")
        identifier(entry["artifact_id"], "artifact_id")
        digest(str(entry["artifact_digest"]).removeprefix("sha256:"), "artifact digest")
        require(require_commit(entry["head_sha"], "workflow head") == revision,
                "tested source does not match recorded workflow branch head")
        require(entry["job_name"] == hosted.get("GITHUB_JOB"), "workflow job name differs from receipt")
        require(hosted.get("GITHUB_REPOSITORY") == "RecastIR/forge", "unexpected hosted repository")
        require_commit(hosted.get("GITHUB_SHA"), "workflow event SHA")
        workflow = entry["workflow"]
        require(isinstance(workflow, str) and workflow.startswith(".github/workflows/") and
                ".." not in PurePosixPath(workflow).parts, "workflow must name its repository path")
        self.history.read(revision, workflow)
        return ("receipt bound to retained run/head/job/artifact metadata; offline integrity check "
                "does not independently authenticate GitHub execution or rehash expired artifacts")

    def commands(self, receipt, inventories):
        system = receipt["host"]["system"]
        explicit_sdk = system == "Darwin" and receipt["schema"] == SCHEMA_V2
        sanitized = receipt["sanitized"]
        passed = receipt["status"] == "passed"
        commands = receipt.get("commands", [])
        require(isinstance(commands, list), "commands must be a list")
        order = ["c-compiler", "cxx-compiler", "native-compile"]
        if system == "Darwin":
            metadata_order = ["native-translation", "darwin-os", "darwin-sdk"]
            if explicit_sdk:
                metadata_order += ["darwin-sdk-path"]
            order = [*metadata_order, *order, "native-architecture"]
        order += ["native-execute", "model-compile"]
        if system == "Darwin":
            order += ["model-architecture"]
        order += ["model-execute"]
        labels = [row.get("label") for row in commands]
        require(labels == order[:len(labels)], "missing, repeated, reordered or unexpected command stage")
        require(len(labels) <= len(order), "extra command stages")
        if passed:
            require(labels == order, "passing capture lacks required command stages")
        lookup = dict(zip(labels, commands))
        sdk_path = None
        if explicit_sdk and "darwin-sdk-path" in lookup and lookup["darwin-sdk-path"].get("exit_code") == 0:
            sdk_output = lookup["darwin-sdk-path"].get("stdout", "")
            require(isinstance(sdk_output, str), "invalid raw SDK lookup output")
            sdk_path = sdk_output.strip()
            require(sdk_path and sdk_output.splitlines() == [sdk_path] and PurePosixPath(sdk_path).is_absolute() and
                    receipt["host"].get("sdk_path") == sdk_path, "recorded SDK path differs from selected SDK")
        elif system == "Darwin" and not explicit_sdk:
            require("sdk_path" not in receipt["host"], "v1 producer did not record an explicit SDK path")
        path_type = PureWindowsPath if system == "Windows" else PurePosixPath
        source_root = None
        if commands:
            source_root = path_type(lookup.get("c-compiler", commands[0]).get("cwd", ""))
            require(source_root.is_absolute(), "recorded source root is not absolute")
        output_parent = None
        observed = []
        for index, row in enumerate(commands):
            label = row["label"]
            require(isinstance(row.get("argv"), list) and row["argv"] and
                    all(isinstance(value, str) for value in row["argv"]), f"invalid argv: {label}")
            require(type(row.get("timeout_seconds")) is int and 0 < row["timeout_seconds"] <= 120,
                    f"unbounded command: {label}")
            duration = row.get("elapsed_seconds")
            require(isinstance(duration, (int, float)) and not isinstance(duration, bool) and
                    math.isfinite(duration) and duration >= 0, f"invalid duration: {label}")
            allowed = {0, 2} if system == "Windows" and label in {"c-compiler", "cxx-compiler"} else {0}
            if label == "native-translation":
                allowed = {0, 1}
            command_ok = type(row.get("exit_code")) is int and row["exit_code"] in allowed and not row.get("timed_out")
            require(command_ok or (not passed and index == len(commands) - 1),
                    f"failed command represented as successful or execution continued after failure: {label}")
            require(isinstance(row.get("stdout", ""), str) and isinstance(row.get("stderr", ""), str),
                    f"invalid raw output: {label}")

            if label in {"c-compiler", "cxx-compiler"}:
                expected_probe = [row["argv"][0]] + ([] if system == "Windows" else ["--version"])
                require(row["argv"] == expected_probe and row.get("cwd") == str(source_root) and
                        row["timeout_seconds"] == 60 and row.get("environment") == {},
                        f"compiler identity probe differs from capture contract: {label}")

            metadata = {"native-translation": ["sysctl", "-in", "sysctl.proc_translated"],
                        "darwin-os": ["sw_vers"],
                        "darwin-sdk": ["xcrun", "--sdk", "macosx", "--show-sdk-version"],
                        "darwin-sdk-path": ["xcrun", "--sdk", "macosx", "--show-sdk-path"]}
            if label in metadata:
                require(row["argv"] == metadata[label] and row.get("cwd") == str(source_root) and
                        row["timeout_seconds"] == 60 and row.get("environment") == {},
                        f"native identity command differs from capture contract: {label}")

            if label.endswith("-compile"):
                fixture = label.removesuffix("-compile")
                source = "retention.cpp" if fixture == "model" else ("windows.c" if system == "Windows" else "posix.c")
                argv = row["argv"]
                directory = path_type(row.get("cwd", ""))
                require(directory.is_absolute() and directory.name == fixture,
                        f"compile directory does not identify its fixture: {label}")
                if output_parent is None:
                    output_parent = directory.parent
                require(directory.parent == output_parent, "fixture builds use different capture output directories")
                binary = str(directory / ("fixture.exe" if system == "Windows" else "fixture"))
                source_path = str(source_root.joinpath(*PurePosixPath(RELATIVE).parts, source))
                compiler = lookup["cxx-compiler" if fixture == "model" else "c-compiler"]["argv"][0]
                # The historical schema selects an exact profile. Subset checks
                # would admit overriding flags or an unrelated source.
                if system == "Windows":
                    flags = ["/nologo", "/W4", "/WX", "/O2", "/MD",
                             "/std:c++20" if fixture == "model" else "/std:c11"]
                    if fixture == "model":
                        flags += ["/EHsc"]
                    expected = [compiler, *flags, source_path, "/Fe:" + binary]
                    if fixture == "native":
                        expected += ["Ws2_32.lib"]
                    require(not sanitized, "unsupported Windows sanitizer claim")
                else:
                    flags = ["-std=c++20" if fixture == "model" else "-std=c11", "-Wall", "-Wextra", "-Werror", "-g"]
                    if explicit_sdk:
                        require(sdk_path is not None, "Darwin v2 compilation lacks its selected SDK")
                        flags += ["-isysroot", sdk_path]
                    if fixture == "model":
                        flags += ["-pthread"]
                    flags += (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
                              if sanitized else ["-O2"])
                    expected = [compiler, *flags, source_path, "-o", binary]
                require(argv == expected and row["timeout_seconds"] == 120 and row.get("environment") == {},
                        f"compile command differs from exact recorded producer profile: {label}")
                if fixture + "-execute" in lookup:
                    execution = lookup[fixture + "-execute"]
                    require(execution["argv"] == [binary] and execution.get("cwd") == str(directory),
                            f"execution does not name compiled binary or its directory: {fixture}")
                if fixture + "-architecture" in lookup:
                    architecture = lookup[fixture + "-architecture"]
                    require(architecture["argv"] == ["lipo", "-archs", binary] and
                            architecture.get("cwd") == str(source_root) and
                            architecture.get("environment") == {} and architecture["timeout_seconds"] == 60,
                            f"architecture probe does not inspect the compiled binary: {fixture}")

            if label.endswith("-execute"):
                fixture = label.removesuffix("-execute")
                require(row["timeout_seconds"] == 30, "native/model execution timeout differs")
                require(row.get("environment", {}) == receipt.get("sanitizer_options", {}),
                        "effective execution options do not match recorded sanitizer profile")
                if command_ok:
                    expected = inventories["MODEL" if fixture == "model" else ("WINDOWS" if system == "Windows" else "POSIX")]
                    try:
                        rows = checked_rows(row["stdout"], expected)
                    except (ValueError, json.JSONDecodeError):
                        if passed or index != len(commands) - 1:
                            raise
                    else:
                        observed.extend({**item, "fixture": fixture} for item in rows)
        require(receipt.get("observations", []) == observed, "normalized observations disagree with successful raw execution")
        return lookup

    def capture(self, entry, baseline, raw=None):
        require(isinstance(entry.get("name"), str) and entry["name"], "capture lacks a name")
        raw = self.load(entry["receipt"]) if raw is None else raw
        require(sha256(raw) == digest(entry["receipt_sha256"], "receipt"), "retained receipt digest mismatch")
        receipt = parse(raw)
        require(receipt.get("schema") in SCHEMAS, "unknown receipt schema")
        require(receipt.get("status") == entry.get("outcome"), "ledger outcome disagrees with receipt")
        require(receipt.get("status") in {"passed", "failed", "incomplete"}, "development snapshot is not a committed observation")
        if receipt["status"] == "incomplete":
            raise MissingEvidence(f"capture did not finish: {entry['name']}")
        if receipt.get("source_revision") is None or receipt.get("source_files") is None:
            raise MissingEvidence(f"capture stopped before recording source identity: {entry['name']}")
        revision = require_commit(entry["source_revision"], "capture revision")
        require(receipt.get("source_revision") == revision == receipt.get("expected_source_revision"),
                "receipt actual/requested revision differs from capture ledger")
        require(receipt.get("audited_baseline") == baseline, "receipt names another audit baseline")
        require(self.history.is_ancestor(baseline, revision), "capture does not descend from audited baseline")
        if receipt.get("committed_source") is not True or receipt.get("dirty_source_files") != []:
            raise MissingEvidence(f"no exact committed producer for {entry['name']}")
        sources = receipt.get("source_files")
        require(isinstance(sources, dict) and set(sources) == SOURCE_SCOPE, "source scope is incomplete or unexpected")
        for path, expected in sources.items():
            require(sha256(self.history.read(revision, path)) == digest(expected, path),
                    f"source digest differs at recorded revision: {path}")
        inventories = historical_inventories(self.history.read(revision, f"{RELATIVE}/capture.py"))
        require(inventories["BASELINE"] == baseline, "audit baseline differs from recorded producer")
        require(inventories["SCHEMA"] == receipt["schema"], "receipt schema differs from recorded producer declaration")
        binding = self.hosted_binding(entry, receipt, revision)
        host = receipt.get("host", {})
        system = host.get("system")
        require(system in {"Windows", "Darwin", "Linux"} and host.get("pointer_bytes") == 8,
                "unknown or non-64-bit native environment")
        require(all(isinstance(host.get(key), str) and host[key] for key in ("machine", "release", "version", "python")),
                "incomplete native environment identity")
        require(type(receipt.get("sanitized")) is bool, "missing boolean instrumentation profile")
        if system == "Darwin":
            require(host["machine"] == "arm64", "Darwin receipt is not native ARM64")
        elif system == "Windows":
            require(host["machine"].lower() in {"amd64", "x86_64"}, "Windows receipt is not x64")
        lookup = self.commands(receipt, inventories)
        qualified = receipt["status"] == "passed"
        if qualified:
            require(set(receipt.get("binaries", {})) == {"native", "model"}, "missing binary identities")
            for label, binary in receipt["binaries"].items():
                digest(binary.get("sha256"), label + " binary")
                require(type(binary.get("bytes")) is int and binary["bytes"] > 0, "invalid binary size")
                if system == "Windows":
                    require(binary.get("machine") == "IMAGE_FILE_MACHINE_AMD64", "binary is not AMD64 PE")
                elif system == "Darwin":
                    require(lookup[label + "-architecture"]["stdout"].strip() == "arm64", "binary is not native ARM64")
            options = receipt.get("sanitizer_options")
            if receipt["sanitized"]:
                require(isinstance(options, dict) and set(options) == {"ASAN_OPTIONS", "LSAN_OPTIONS", "UBSAN_OPTIONS"},
                        "missing effective sanitizer options")
                require(options["UBSAN_OPTIONS"] == "halt_on_error=1:print_stacktrace=1", "UBSan recovery profile differs")
                require("system libraries and Forge are not instrumented" in receipt.get("sanitizer_scope", ""),
                        "instrumentation scope is overstated")
            else:
                require(options == {} and receipt.get("sanitizer_scope") == "none", "normal profile claims sanitizer coverage")
            if system == "Darwin":
                require(lookup["native-translation"]["stdout"].strip() != "1", "Rosetta execution")
                require(lookup["darwin-os"]["stdout"].strip() and lookup["darwin-sdk"]["stdout"].strip(), "missing Darwin profile")
            elif system == "Windows":
                ucrt = receipt.get("ucrt", {})
                require(basename(ucrt.get("loaded_path", "")).lower() == "ucrtbase.dll", "missing loaded UCRT identity")
                digest(ucrt.get("sha256"), "loaded UCRT")
                require(isinstance(ucrt.get("file_version"), list) and len(ucrt["file_version"]) == 4 and
                        all(type(value) is int and value >= 0 for value in ucrt["file_version"]), "invalid UCRT version")
                require(host.get("sdk") and host.get("vc_tools") and isinstance(host.get("windows"), dict), "missing Windows profile")
        else:
            require(isinstance(receipt.get("error"), str) and receipt["error"], "recorded failure lacks its reason")
        return {"name": entry["name"], "source_revision": revision, "observed_outcome": receipt["status"],
                "qualified_at_recorded_revision": qualified, "system": system, "sanitized": receipt["sanitized"],
                "schema": receipt["schema"], "binding": binding}, Observation(entry["name"], revision, files=sources)

    def rejected_capture(self, entry, baseline, raw=None):
        """Preserve one diagnosed checkout rejection without admitting its sources."""
        require(entry.get("rejection_reason") == "checkout-crlf-conversion", "unknown prequalification rejection")
        require(isinstance(entry.get("name"), str) and entry["name"], "rejected capture lacks a name")
        raw = self.load(entry["receipt"]) if raw is None else raw
        require(sha256(raw) == digest(entry["receipt_sha256"], "rejected receipt"), "rejected receipt digest mismatch")
        receipt = parse(raw)
        require(receipt.get("schema") == SCHEMA_V1, "unknown rejected receipt schema")
        require(entry.get("outcome") == receipt.get("status") == "failed", "checkout rejection is not a failure")
        require(receipt.get("error") == "RuntimeError: producer files differ from HEAD; commit before qualification",
                "rejection does not name the exact producer-integrity failure")
        revision = require_commit(entry["source_revision"], "rejected capture revision")
        require(receipt.get("source_revision") == revision == receipt.get("expected_source_revision"),
                "rejected receipt actual/requested revision differs from ledger")
        require(receipt.get("audited_baseline") == baseline and self.history.is_ancestor(baseline, revision),
                "rejected capture does not bind to the audited baseline")
        require(receipt.get("committed_source") is False, "checkout rejection falsely claims committed sources")
        require(receipt.get("commands") == [] and not receipt.get("observations") and not receipt.get("binaries"),
                "checkout rejection contains compilation, execution or qualified observations")
        host = receipt.get("host", {})
        require(host.get("system") == "Windows" and host.get("machine", "").lower() in {"amd64", "x86_64"} and
                host.get("pointer_bytes") == 8 and receipt.get("sanitized") is False,
                "CRLF rejection is not the supported Windows x64 capture profile")
        sources = receipt.get("source_files")
        require(isinstance(sources, dict) and all(isinstance(path, str) for path in sources),
                "rejected source scope is not a path mapping")
        normalized = {path.replace("\\", "/"): (path, actual) for path, actual in sources.items()}
        require(len(normalized) == len(sources) and set(normalized) == SOURCE_SCOPE,
                "rejected source paths collide or omit a required producer")
        converted = []
        raw_converted = []
        for path, (raw_path, actual) in normalized.items():
            original = self.history.read(revision, path)
            digest(actual, path)
            if actual != sha256(original):
                checkout = re.sub(rb"(?<!\r)\n", b"\r\n", original)
                require(checkout != original and sha256(checkout) == actual,
                        f"checkout difference is not the diagnosed LF-to-CRLF conversion: {path}")
                converted.append(path)
                raw_converted.append(raw_path)
        dirty = receipt.get("dirty_source_files")
        require(converted and isinstance(dirty, list) and len(set(dirty)) == len(dirty) and
                set(dirty) == set(raw_converted), "raw dirty-path inventory does not match exact checkout conversion")
        producer = historical_inventories(self.history.read(revision, f"{RELATIVE}/capture.py"))
        require(producer["BASELINE"] == baseline, "rejected producer names a different audit baseline")
        require(producer["SCHEMA"] == receipt["schema"], "rejected receipt schema differs from its producer")
        binding = self.hosted_binding(entry, receipt, revision)
        return {"name": entry["name"], "source_revision": revision,
                "classification": "rejected before qualification", "observed_outcome": "failed",
                "qualified_at_recorded_revision": False, "rejection_reason": entry["rejection_reason"],
                "verified_crlf_paths": sorted(converted), "binding": binding,
                "recorded_windows_path_separators": any("\\" in path for path in sources),
                "scope": "diagnoses rejected checkout bytes only; no execution or applicability observation"}

    def ledger(self):
        ledger = parse(self.load("captures.json"))
        require(ledger.get("schema") == "forge.guest-resource-captures.v1", "unknown capture-ledger schema")
        baseline = require_commit(ledger.get("baseline"), "audited baseline")
        self.history.commit(baseline)
        entries = ledger.get("captures", [])
        self.rejected_entries = ledger.get("rejected_captures", [])
        require(isinstance(entries, list) and isinstance(self.rejected_entries, list), "capture inventories must be lists")
        if not entries and not self.rejected_entries:
            raise MissingEvidence("no retained captures")
        combined = entries + self.rejected_entries
        require(len({entry.get("name") for entry in combined}) == len(combined), "duplicate capture names")
        return baseline, entries


def self_check(validator, baseline, entry):
    """Exercise corruption defenses on in-memory copies of real, already checked evidence."""
    original = parse(validator.load(entry["receipt"]))

    def change_source(item):
        command = next(row for row in item["commands"] if row["label"] == "native-compile")
        index = next(index for index, value in enumerate(command["argv"])
                     if basename(value) in {"posix.c", "windows.c"})
        command["argv"][index] = "/unrecorded/" + basename(command["argv"][index])

    controls = {
        "receipt-schema-disagrees-with-producer": lambda item: item.update(
            schema=SCHEMA_V2 if item["schema"] == SCHEMA_V1 else SCHEMA_V1),
        "wrong-requested-revision": lambda item: item.update(expected_source_revision="0" * 40),
        "changed-source-digest": lambda item: item["source_files"].update({f"{RELATIVE}/retention.cpp": "0" * 64}),
        "missing-normalized-row": lambda item: item["observations"].pop(),
        "duplicate-raw-row": lambda item: next(row for row in item["commands"] if row["label"] == "native-execute").update(
            stdout=next(row for row in item["commands"] if row["label"] == "native-execute")["stdout"] * 2),
        "false-success-after-process-failure": lambda item: next(row for row in item["commands"] if row["label"] == "model-execute").update(exit_code=1),
        "unrecorded-full-source-path": change_source,
        "compiler-disconnected-from-probe": lambda item: next(row for row in item["commands"] if row["label"] == "native-compile")["argv"].__setitem__(0, "/unrecorded/compiler"),
        "later-sanitizer-disabling-override": lambda item: next(row for row in item["commands"] if row["label"] == "native-compile")["argv"].append("-fno-sanitize=all"),
    }
    if original["schema"] == SCHEMA_V2 and original["host"]["system"] == "Darwin":
        def remove_sysroot(item):
            argv = next(row for row in item["commands"] if row["label"] == "native-compile")["argv"]
            index = argv.index("-isysroot")
            del argv[index:index + 2]

        def change_sysroot(item):
            argv = next(row for row in item["commands"] if row["label"] == "native-compile")["argv"]
            argv[argv.index("-isysroot") + 1] = "/unrecorded/SDK"

        controls.update({
            "sdk-sysroot-missing": remove_sysroot,
            "sdk-sysroot-disconnected-from-lookup": change_sysroot,
            "sdk-normalized-path-mismatch": lambda item: item["host"].update(sdk_path="/unrecorded/SDK"),
            "sdk-multiline-lookup": lambda item: next(row for row in item["commands"] if row["label"] == "darwin-sdk-path").update(
                stdout=item["host"]["sdk_path"] + "\n/unrecorded/second-sdk\n"),
        })
    detected = []
    for label, change in controls.items():
        altered = copy.deepcopy(original)
        change(altered)
        raw = json.dumps(altered).encode()
        amended_entry = {**entry, "receipt_sha256": sha256(raw)}
        try:
            validator.capture(amended_entry, baseline, raw)
        except ValueError:
            detected.append(label)
        else:
            raise ValueError(f"negative control falsely passed: {label}")
    missing = "__io1a_negative_control_missing__.json"
    require(not (validator.directory / missing).exists(), "missing-file control path unexpectedly exists")
    try:
        validator.capture({**entry, "receipt": missing}, baseline)
    except MissingEvidence:
        detected.append("missing-receipt-is-incomplete")
    else:
        raise ValueError("negative control falsely passed: missing receipt")
    return detected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", nargs="?", choices=("historical", "applicability"), default="historical")
    parser.add_argument("--directory", type=Path, default=HERE)
    parser.add_argument("--history", type=Path, default=ROOT)
    parser.add_argument("--revision", default="HEAD")
    parser.add_argument("--require-native", action="store_true")
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    output = {"operation": args.operation, "status": "incomplete"}
    try:
        validator = Validator(args.directory, History(args.history))
        baseline, entries = validator.ledger()
        checked = [validator.capture(entry, baseline) for entry in entries]
        results = [result for result, _ in checked]
        rejections = [validator.rejected_capture(entry, baseline) for entry in validator.rejected_entries]
        output.update(baseline=baseline, captures=results, rejected_captures=rejections)
        if args.require_native:
            profiles = {(row["system"], row["sanitized"]) for row in results if row["qualified_at_recorded_revision"]}
            require({("Windows", False), ("Darwin", False), ("Darwin", True)}.issubset(profiles),
                    "required Windows/Darwin/Darwin-sanitizer qualification is absent")
        if args.self_check:
            profiles = set()
            self_checks = []
            aggregate = []
            for entry, (result, _) in zip(entries, checked):
                if not result["qualified_at_recorded_revision"]:
                    continue
                profile = (result["schema"], result["system"], result["sanitized"])
                if profile in profiles:
                    continue
                profiles.add(profile)
                controls = self_check(validator, baseline, entry)
                self_checks.append({"capture": entry["name"], "schema": result["schema"],
                                    "system": result["system"], "sanitized": result["sanitized"],
                                    "negative_controls_detected": controls})
                aggregate.extend(name for name in controls if name not in aggregate)
            if not self_checks:
                raise MissingEvidence("self-check requires one passing committed capture")
            output["self_checks"] = self_checks
            output["negative_controls_detected"] = aggregate
        if args.operation == "applicability":
            output["scope"] = APPLICABILITY_SCOPE
            output["applicability"] = [compare(validator.history, observation, args.revision)
                                       for _, observation in checked]
            if any(row["status"] == "unknown" for row in output["applicability"]):
                output["status"] = "incomplete"
                print(json.dumps(output, indent=2, sort_keys=True))
                return 2
        output["status"] = "passed"
        print(json.dumps(output, indent=2, sort_keys=True))
        return 0
    except MissingEvidence as error:
        output.update(status="incomplete", error=str(error))
        code = 2
    except (ValueError, KeyError, TypeError, IndexError) as error:
        output.update(status="failed", error=f"{type(error).__name__}: {error}")
        code = 1
    print(json.dumps(output, indent=2, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
