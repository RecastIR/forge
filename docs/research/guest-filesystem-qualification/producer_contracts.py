#!/usr/bin/env python3
"""Reviewed FS.1 capture command contracts, selected from committed producer bytes.

This checks recorded consistency, not execution authentication. It does not run
the historical producer, infer unrecorded environment variables, or certify
unretained executable bytes. A different producer requires an explicit review.
"""

import copy
import json
from pathlib import PurePosixPath, PureWindowsPath
import re

from evidence_revisions import MissingEvidence, require_commit, sha256


PREFIX = "docs/research/guest-filesystem-qualification"
CAPTURE_SOURCE = PREFIX + "/capture/main.go"
IDENTITY_SOURCE = PREFIX + "/revision.py"
SANITIZER_SCOPE = "only the standalone POSIX probe and paths it executes; no Forge/system-library instrumentation"

# These are the complete capture/main.go bytes, read at each receipt's actual
# revision. Hash selection permits unchanged producers at later commits without
# applying the newer SDK behavior to an older producer.
CONTRACTS = {
    "b1d2b0684019a5b28845086a1e3f1405832f76ac5625b7660f83963e9232ea07": {
        "name": "fs-capture-before-explicit-darwin-sdk", "explicit_sdk": False,
    },
    "599f0ffd0ef273c81c14a28041e1e611e5eb8f9773070a9d3d68413425f0df91": {
        "name": "fs-capture-with-explicit-darwin-sdk", "explicit_sdk": True,
    },
}
IDENTITY_CONTRACTS = {
    "90423b4c38b4d39bd83b34102afb08dcd26906753555d08ab93b40292e1f4fc6": None,
    "2e14f9ed4a1f8bdb92107336355834ad8da5fc603f01e69c6adda3cd38cd0b29": "forge-fs-producer-v2",
}


class ContractError(ValueError):
    """A contradiction at the command/profile validation layer."""

    def __init__(self, predicate, reason):
        self.predicate = predicate
        super().__init__(f"producer-contract/{predicate}: {reason}")


def require(condition, predicate, reason):
    if not condition:
        raise ContractError(predicate, reason)


def same(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(same(left[key], right[key]) for key in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(same(a, b) for a, b in zip(left, right))
    return left == right


def parsed(raw, predicate):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, predicate, f"duplicate JSON key {key}")
            result[key] = value
        return result

    def invalid(value):
        raise ContractError(predicate, f"non-JSON value {value}")

    try:
        return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)
    except (json.JSONDecodeError, TypeError) as error:
        raise ContractError(predicate, f"invalid recorded JSON: {error}") from error


def text(value, predicate, label):
    require(isinstance(value, str) and value and "\x00" not in value, predicate, f"invalid {label}")
    return value


def selected_contract(receipt, history):
    revision = require_commit(receipt.get("expected_source_revision"), "recorded producer")
    digest = sha256(history.read(revision, CAPTURE_SOURCE))
    if digest not in CONTRACTS:
        raise MissingEvidence(f"unreviewed FS.1 capture producer {revision} ({digest}); "
                              "an explicit producer-contract applicability assessment is required")
    identity_digest = sha256(history.read(revision, IDENTITY_SOURCE))
    if identity_digest not in IDENTITY_CONTRACTS:
        raise MissingEvidence(f"unreviewed FS.1 source identity producer {revision} ({identity_digest}); "
                              "an explicit producer-contract applicability assessment is required")
    source_scope = IDENTITY_CONTRACTS[identity_digest]
    identity = receipt.get("identity")
    if identity is not None:
        require(isinstance(identity, dict) and isinstance(identity.get("source_files"), dict) and
                identity["source_files"].get(CAPTURE_SOURCE) == digest,
                "producer-identity", "receipt capture source differs from historical producer bytes")
        declared_scope = identity.get("source_scope")
        if declared_scope not in {None, "forge-fs-producer-v1", "forge-fs-producer-v2"}:
            raise MissingEvidence(f"unreviewed producer source scope: {declared_scope}; assess applicability explicitly")
        fields = {"source_revision", "source_files", "audited_baseline", "committed_source"}
        if source_scope is not None:
            fields.add("source_scope")
        require(identity.keys() == fields and declared_scope == source_scope,
                "source-identity-contract", "source identity shape/scope differs from historical revision.py")
        require(identity["source_files"].get(IDENTITY_SOURCE) == identity_digest,
                "producer-identity", "receipt revision helper differs from historical producer bytes")
    return {**CONTRACTS[digest], "source_scope": source_scope, "identity_source_sha256": identity_digest}, digest


def validate(receipt, history, raw=None):
    """Validate a successful run or a preserved failed command prefix.

    ``raw`` is the retained raw.json bytes, when present. The caller also owns
    ledger/source-digest verification and raw semantic validation; this function
    checks that those bytes were the executed output and the validator's input.
    """
    contract, producer_digest = selected_contract(receipt, history)
    kind, platform = receipt.get("kind"), receipt.get("platform")
    require(kind in {"model", "native"} and platform in {"model", "windows", "darwin", "linux"},
            "profile", "unknown kind/platform")
    require((kind == "model") == (platform == "model"), "profile", "kind/platform disagreement")
    require(type(receipt.get("sanitized")) is bool, "profile", "sanitized must be a boolean")
    sanitized = receipt["sanitized"]
    require(not sanitized or (kind == "native" and platform in {"linux", "darwin"}),
            "profile", "instrumentation is only supported for the POSIX native fixture")
    require(receipt.get("status") in {"passed", "failed"}, "outcome", "unknown recorded outcome")
    passed = receipt["status"] == "passed"
    profiles = {
        "model": {"normal": False, "lifecycle-causality-v2": False},
        "windows": {"windows-ntfs": False},
        "linux": {"linux-portability": False, "linux-portability-sanitize": True},
        "darwin": {"darwin-apfs-default": False, "darwin-apfs-sanitize": True,
                   "darwin-apfs-case-sensitive": False},
    }
    # The producer calls profile descriptive. Known qualification labels still
    # cannot contradict instrumentation; an unregistered development label adds
    # no historical profile authority. The ledger validates its admitted labels.
    profile = text(receipt.get("profile"), "profile", "profile label")
    named = {name: (system, instrumented) for system, entries in profiles.items()
             for name, instrumented in entries.items()}
    if profile in named:
        require(named[profile] == (platform, sanitized), "profile", "named profile contradicts platform/instrumentation")

    host = receipt.get("host")
    require(isinstance(host, dict), "host-profile", "host record must be an object")
    for key in ("os", "architecture", "go"):
        text(host.get(key), "host-profile", "host " + key)
    if kind == "native":
        require(host["os"] == platform, "host-profile", "native claim differs from executing host")
        if platform in {"darwin", "windows"}:
            require(host["architecture"] == {"darwin": "arm64", "windows": "amd64"}[platform],
                    "host-profile", "native architecture is outside the recorded producer profile")
    path_type = PureWindowsPath if host["os"] == "windows" else PurePosixPath
    explicit_sdk = platform == "darwin" and contract["explicit_sdk"]
    order = []
    if platform == "darwin":
        order += ["darwin-os", "darwin-sdk"]
        if explicit_sdk:
            order += ["darwin-sdk-path"]
    order += ["source-identity"]
    # The historical Windows producer intentionally did not probe cl. Its
    # fixture records _MSC_FULL_VER and its host records selected SDK/toolset.
    if platform != "windows":
        order += ["toolchain"]
    order += ["compile", "execute", "semantic-validation", "source-identity-after"]
    commands = receipt.get("commands")
    require(isinstance(commands, list) and commands, "stage-order", "missing command prefix")
    require(all(isinstance(row, dict) for row in commands), "stage-order", "invalid command record")
    stages = [row.get("stage") for row in commands]
    require(stages == order[:len(stages)] and len(stages) <= len(order),
            "stage-order", "missing, duplicate, reordered or unexpected stage")
    if passed:
        require(stages == order, "stage-order", "successful capture lacks complete ordered stages")
        require("failure" not in receipt, "outcome", "successful receipt still records failure")
    else:
        text(receipt.get("failure"), "outcome", "failure explanation")
    lookup = dict(zip(stages, commands))
    root_string = text(commands[0].get("directory"), "working-directory", "source root")
    root = path_type(root_string)
    require(root.is_absolute() and ".." not in root.parts, "working-directory", "source root must be absolute")
    source_dir = root.joinpath(*PurePosixPath(PREFIX).parts)

    expected_fields = {"stage", "argv", "directory", "timeout_seconds", "exit_code", "timed_out", "stdout", "stderr"}
    timeouts = {"source-identity": 30, "compile": 120, "execute": 60,
                "semantic-validation": 30, "source-identity-after": 30}
    for index, row in enumerate(commands):
        stage = row["stage"]
        require(row.keys() == expected_fields, "command-record", f"{stage}: historical command fields changed")
        require(isinstance(row["argv"], list) and row["argv"] and
                all(isinstance(arg, str) and arg and "\x00" not in arg for arg in row["argv"]),
                "command-record", f"{stage}: invalid argument inventory")
        require(row["directory"] == root_string, "working-directory", f"{stage}: source roots differ")
        require(type(row["timeout_seconds"]) is int and row["timeout_seconds"] == timeouts.get(stage, 15),
                "timeout-policy", f"{stage}: timeout differs from historical producer")
        require(type(row["exit_code"]) is int and type(row["timed_out"]) is bool,
                "command-outcome", f"{stage}: invalid exit/timeout types")
        require(isinstance(row["stdout"], str) and isinstance(row["stderr"], str),
                "command-record", f"{stage}: output must remain recorded text")
        ok = row["exit_code"] == 0 and not row["timed_out"]
        require(not row["timed_out"] or row["exit_code"] != 0, "command-outcome", f"{stage}: timeout claims successful exit")
        require(ok or (not passed and index == len(commands) - 1),
                "command-outcome", f"{stage}: execution continued after a failed command")
    if not passed:
        terminal = commands[-1]
        require(terminal["exit_code"] != 0 or terminal["timed_out"],
                "failure-stage", "failed receipt needs its actual terminal command failure")
        require(receipt["failure"].startswith(terminal["stage"] + ": "),
                "failure-stage", "failure explanation names another stage")

    sdk_path, sdk_version = None, None
    metadata = {"darwin-os": ["sw_vers"],
                "darwin-sdk": ["xcrun", "--sdk", "macosx", "--show-sdk-version"],
                "darwin-sdk-path": ["xcrun", "--sdk", "macosx", "--show-sdk-path"]}
    for stage, expected in metadata.items():
        if stage in lookup:
            row = lookup[stage]
            require(row["argv"] == expected, "host-command", stage + " invocation differs")
            if row["exit_code"] == 0:
                text(row["stdout"].strip(), "host-command", stage + " identity output")
                if stage == "darwin-os":
                    darwin_os_identity(row["stdout"])
                elif stage == "darwin-sdk":
                    sdk_version = row["stdout"].strip()
                    require(row["stdout"].splitlines() == [sdk_version] and
                            re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}", sdk_version) is not None,
                            "sdk-selection", "SDK version query must yield one version")
    if "darwin-sdk-path" in lookup and lookup["darwin-sdk-path"]["exit_code"] == 0:
        sdk_output = lookup["darwin-sdk-path"]["stdout"]
        sdk_path = sdk_output.strip()
        require(sdk_output.splitlines() == [sdk_path] and PurePosixPath(sdk_path).is_absolute(),
                "sdk-selection", "SDK query must yield one absolute path")
        require(host.get("sdk_path") == sdk_path, "sdk-selection", "normalized SDK differs from selected SDK")
        versioned_sdk = re.fullmatch(r"MacOSX([0-9]+(?:\.[0-9]+){1,2})\.sdk", PurePosixPath(sdk_path).name)
        require(versioned_sdk is not None and versioned_sdk[1] == sdk_version,
                "sdk-selection", "selected concrete SDK basename differs from SDK version query")
    elif platform == "darwin" and not explicit_sdk:
        require("sdk_path" not in host, "sdk-selection", "old producer did not record an explicit SDK path")

    python = None
    identity = receipt.get("identity")
    for stage in ("source-identity", "source-identity-after"):
        if stage not in lookup:
            continue
        row = lookup[stage]
        if python is None:
            python = row["argv"][0]
        expected = [python, str(source_dir / "revision.py"), "--expected-revision",
                    receipt["expected_source_revision"], "--kind", kind, "--platform", platform]
        require(row["argv"] == expected, "source-identity-command", stage + " invocation differs")
        if row["exit_code"] == 0:
            require(isinstance(identity, dict) and same(parsed(row["stdout"], "source-identity-output"), identity),
                    "source-identity-output", stage + " output differs from receipt identity")
    if "source-identity-after" in lookup and lookup["source-identity-after"]["exit_code"] == 0:
        require(lookup["source-identity"]["stdout"].strip() == lookup["source-identity-after"]["stdout"].strip(),
                "source-identity-output", "identity output changed while capture ran")

    binary, output = None, None
    if "compile" in lookup:
        build = lookup["compile"]["argv"]
        compiler = build[0]
        if platform == "windows":
            outputs = [arg[4:] for arg in build if arg.startswith("/Fe:")]
            require(len(outputs) == 1, "compile-argv", "Windows compilation requires one executable output")
            binary = path_type(outputs[0])
        else:
            require(build.count("-o") == 1 and build.index("-o") + 1 < len(build),
                    "compile-argv", "compilation requires one executable output")
            binary = path_type(build[build.index("-o") + 1])
        expected_name = "fs-probe.exe" if host["os"] == "windows" else "fs-probe"
        require(binary.is_absolute() and ".." not in binary.parts and binary.name == expected_name,
                "compile-argv", "compiled output is not the historical fixture executable")
        output = binary.parent
        if kind == "model":
            expected = [compiler, "build", "-o", str(binary), str(source_dir / "model.go")]
        elif platform == "windows":
            expected = [compiler, "/nologo", "/std:c++20", "/EHsc", "/W4", "/WX", "/O2",
                        str(source_dir / "windows.cpp"), "/Fe:" + str(binary), "/Fo:" + str(output / "probe.obj")]
        else:
            expected = [compiler, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-Wconversion", "-O2",
                        str(source_dir / "posix.cpp"), "-o", str(binary)]
            if explicit_sdk:
                require(sdk_path is not None, "sdk-selection", "compilation lacks its selected SDK")
                expected += ["-isysroot", sdk_path]
            if sanitized:
                expected += ["-g", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                             "-fno-omit-frame-pointer"]
        require(build == expected, "compile-argv", "arguments differ from exact historical producer contract")
        if platform != "windows":
            probe = lookup["toolchain"]
            require(probe["argv"] == [compiler, "version" if kind == "model" else "--version"],
                    "compiler-identity", "compiler identity probe is disconnected from compile invocation")
            text(probe["stdout"].strip(), "compiler-identity", "compiler identity output")
    elif "toolchain" in lookup:
        probe = lookup["toolchain"]
        require(probe["argv"] == [probe["argv"][0], "version" if kind == "model" else "--version"],
                "compiler-identity", "toolchain probe arguments differ")

    # These producers record sanitizer options at compilation. There is no
    # per-child environment receipt: validate what is recorded, do not invent
    # LSAN_OPTIONS, DYLD variables or guarantees about unrelated libraries.
    if sanitized and "compile" in lookup:
        require(receipt.get("sanitizer_scope") == SANITIZER_SCOPE, "instrumentation-scope", "sanitizer scope changed")
        for key in ("ASAN_OPTIONS", "UBSAN_OPTIONS"):
            require(isinstance(host.get(key), str), "sanitizer-environment", key + " was not recorded")
        asan = option_map(host["ASAN_OPTIONS"], "ASAN_OPTIONS")
        ubsan = option_map(host["UBSAN_OPTIONS"], "UBSAN_OPTIONS")
        require(asan.get("detect_leaks") == "0", "sanitizer-environment", "retained profile disables LeakSanitizer")
        require(ubsan.get("halt_on_error") == "1", "sanitizer-environment", "retained profile requires UBSan halt_on_error=1")
        require(ubsan.get("print_stacktrace") == "1", "sanitizer-environment", "retained profile requires UBSan stack traces")
    else:
        require(receipt.get("sanitizer_scope") == "none", "instrumentation-scope", "uninstrumented prefix claims sanitizer coverage")
        require("ASAN_OPTIONS" not in host and "UBSAN_OPTIONS" not in host,
                "sanitizer-environment", "producer did not record sanitizer environment for this prefix")

    if "execute" in lookup:
        execute = lookup["execute"]
        allowed_length = (1, 2) if kind == "native" and platform in {"linux", "darwin"} else (1,)
        require(len(execute["argv"]) in allowed_length and execute["argv"][0] == str(binary),
                "execute-argv", "execution does not select the compiled output with its admitted arguments")
        if len(execute["argv"]) == 2:
            parent = PurePosixPath(execute["argv"][1])
            require(parent.is_absolute() and ".." not in parent.parts, "execute-argv", "fixture parent must be absolute")
        require(isinstance(receipt.get("binary_sha256"), str) and
                re.fullmatch(r"[0-9a-f]{64}", receipt["binary_sha256"]) is not None,
                "binary-digest", "missing or invalid compiled-binary digest")
        executed_raw = execute["stdout"].encode()
        require(receipt.get("raw_sha256") == sha256(executed_raw), "raw-binding", "raw digest differs from fixture output")
        if raw is not None:
            require(raw == executed_raw, "raw-binding", "retained raw bytes differ from fixture output")
        if "observations" in receipt:
            require(same(parsed(execute["stdout"], "raw-binding"), receipt["observations"]),
                    "raw-binding", "normalized observations differ from fixture output")
        if passed and kind == "native":
            require(execute["stderr"] == "", "native-diagnostics", "successful native execution emitted diagnostics")
    else:
        require(not any(key in receipt for key in ("binary_sha256", "raw_sha256", "observations")),
                "failure-stage", "pre-execution failure claims executed artifact evidence")

    if "semantic-validation" in lookup:
        row = lookup["semantic-validation"]
        expected = [python, str(source_dir / "validate.py"), "raw", "--file", str(output / "raw.json"), "--platform", platform]
        require(row["argv"] == expected, "semantic-command", "semantic validator/input/platform is disconnected from retained output")
        if row["exit_code"] == 0:
            summary = parsed(row["stdout"], "semantic-output")
            expected_summary = {"status": "passed", "platform": platform, "negative_controls": [], "positive_controls": []}
            if contract["source_scope"] == "forge-fs-producer-v2":
                expected_summary.update(validation_layer="raw-semantic", historical_qualification=False)
            require(same(summary, expected_summary), "semantic-output",
                    "semantic result differs from the recorded validator contract/platform")
    if "observations" in receipt:
        observed_host(receipt, lookup)

    limitations = ["offline consistency does not authenticate execution or unretained executable bytes",
                   "compiler/loader environment beyond recorded fields was not captured"]
    if platform == "windows":
        limitations.append("historical Windows producer has no separate compiler probe; fixture MSVC identity and selected SDK/toolset are retained")
    if platform == "darwin" and not explicit_sdk:
        limitations.append("historical Darwin producer did not select an explicit sysroot; failed compilation remains failed")
    if sanitized:
        limitations.append("ASan/UBSan cover only executed standalone POSIX fixture paths; LeakSanitizer disabled; no race-detector or Forge/system-library claim")
    return {"contract": contract["name"], "producer_sha256": producer_digest,
            "identity_producer_sha256": contract["identity_source_sha256"], "recorded_outcome": receipt["status"],
            "final_stage": stages[-1], "instrumented_execution": sanitized and "execute" in lookup and passed,
            "limitations": limitations}


def option_map(value, name):
    result = {}
    for token in value.split(":"):
        require("=" in token, "sanitizer-environment", f"{name}: ambiguous recorded option")
        key, item = token.split("=", 1)
        require(key and item and key not in result, "sanitizer-environment", f"{name}: duplicate/invalid option")
        result[key] = item
    # These are the complete effective options recorded by the retained
    # qualification profiles. Unknown options need review, not default trust.
    allowed = {"detect_leaks"} if name == "ASAN_OPTIONS" else {"halt_on_error", "print_stacktrace"}
    require(result.keys() == allowed, "sanitizer-environment", name + ": option inventory differs from qualified profile")
    return result


def darwin_os_identity(raw):
    fields = {}
    for line in raw.splitlines():
        key, separator, value = line.partition(":")
        require(separator and key not in fields and value.strip(), "host-identity", "invalid/duplicate sw_vers field")
        fields[key] = value.strip()
    require(fields.keys() == {"ProductName", "ProductVersion", "BuildVersion"},
            "host-identity", "sw_vers did not record the complete macOS identity")
    require(fields["ProductName"] == "macOS", "host-identity", "sw_vers product contradicts Darwin macOS profile")
    require(re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}", fields["ProductVersion"]) is not None and
            re.fullmatch(r"[0-9]+[A-Z][0-9]+[a-z]?", fields["BuildVersion"]) is not None,
            "host-identity", "invalid recorded macOS version/build syntax")


def observed_host(receipt, lookup):
    require(isinstance(receipt["observations"], dict), "host-profile", "observations must be an object")
    env = receipt["observations"].get("environment")
    require(isinstance(env, dict), "host-profile", "fixture lacks observed environment")
    host, platform = receipt["host"], receipt["platform"]
    if receipt["kind"] == "model":
        require(env.get("os") == host["os"] and env.get("architecture") == host["architecture"],
                "host-profile", "model execution host differs from receipt")
        expected = "go version " + text(env.get("compiler"), "compiler-identity", "model compiler") + " " + host["os"] + "/" + host["architecture"]
        require(lookup["toolchain"]["stdout"].strip() == expected, "compiler-identity", "Go probe differs from model runtime compiler")
    elif platform == "windows":
        require(isinstance(env.get("os"), str) and env["os"].startswith("Windows ") and
                env.get("architecture") == "x86_64" and type(env.get("pointer_bits")) is int and env["pointer_bits"] == 64,
                "host-profile", "Windows observed host/architecture disagrees")
        require(isinstance(env.get("compiler"), str) and re.fullmatch(r"MSVC [0-9]{9}", env["compiler"]) is not None,
                "compiler-identity", "fixture did not record MSVC full version")
        text(host.get("vc_tools"), "compiler-identity", "selected Visual C++ tools")
        text(host.get("windows_sdk"), "host-profile", "selected Windows SDK")
    else:
        expected_os = "Darwin" if platform == "darwin" else "Linux"
        machines = {"amd64": {"x86_64"}, "arm64": {"arm64", "aarch64"}}
        require(env.get("os") == expected_os and host["architecture"] in machines and
                env.get("architecture") in machines[host["architecture"]],
                "host-profile", "POSIX observed host/architecture disagrees")
        if platform == "darwin":
            require(env.get("architecture") == "arm64", "host-profile", "Darwin fixture must execute natively on ARM64")
            probe = lookup["toolchain"]["stdout"]
            require(re.search(r"^Target: arm64-apple-darwin[^\r\n]*$", probe, re.MULTILINE) is not None,
                    "compiler-identity", "Darwin compiler default target is not ARM64 Darwin")
            identity = text(env.get("compiler"), "compiler-identity", "observed Apple compiler")
            match = re.fullmatch(r"Apple LLVM (.+)", identity)
            require(match is not None and probe.splitlines()[0] == "Apple clang version " + match[1],
                    "compiler-identity", "Darwin compiler probe differs from fixture compiler identity")
        else:
            # Retained Linux portability receipts were built with GCC. The
            # fixture records GCC's __VERSION__; bind that value to the actual
            # --version header without guessing a target the probe did not emit.
            identity = text(env.get("compiler"), "compiler-identity", "observed GCC compiler")
            require(re.fullmatch(r"[0-9]+(?:\.[0-9]+){2}", identity) is not None,
                    "compiler-identity", "Linux fixture compiler is outside the reviewed GCC version profile")
            header = lookup["toolchain"]["stdout"].splitlines()[0]
            compiler_name = PurePosixPath(lookup["toolchain"]["argv"][0]).name
            require(re.fullmatch(r"(?:[A-Za-z0-9_.+-]+-)?(?:g\+\+|c\+\+)(?:-[0-9]+)?", compiler_name) is not None and
                    re.fullmatch(re.escape(compiler_name) + r" \([^\r\n]+\) " + re.escape(identity), header) is not None,
                    "compiler-identity", "Linux GCC probe header differs from fixture compiler identity")


def self_check(receipts, history):
    """Focused contract controls, independent of outer ledger hashes.

    Each mutation starts with a fully validated receipt and leaves raw/source
    identities unchanged. Calling this layer directly intentionally prevents a
    stale enclosing ledger digest from becoming an incidental rejection.
    """
    receipts = list(receipts)
    positives = []
    for receipt in receipts:
        result = validate(receipt, history)
        positives.append({"producer_revision": receipt["expected_source_revision"], "platform": receipt["platform"],
                          "profile": receipt["profile"], "recorded_outcome": receipt["status"], "contract": result["contract"]})
    candidates = [receipt for receipt in receipts if receipt["status"] == "passed"]
    require(candidates, "controls", "no successful receipts for controls")
    mutations = []

    def add(identifier, label, receipt, predicate, change):
        altered = copy.deepcopy(receipt)
        change(altered)
        mutations.append((identifier, label, altered, predicate))

    def command(receipt, stage):
        return next(row for row in receipt["commands"] if row["stage"] == stage)

    # Exercise all distinct relevant command contracts, not one convenient
    # compiler. A stale flag check cannot survive on the other platform.
    selected = {}
    for receipt in candidates:
        contract, _ = selected_contract(receipt, history)
        scope = receipt.get("identity", {}).get("source_scope", "forge-fs-producer-v1")
        selected[(contract["name"], receipt["platform"], receipt["sanitized"], scope)] = receipt
    for receipt in selected.values():
        suffix = receipt["platform"] + "/" + receipt["expected_source_revision"][:7] + "/" + str(receipt["sanitized"])
        if receipt["sanitized"]:
            add("FS-N16", "recovery-override/" + suffix, receipt, "compile-argv",
                lambda r: command(r, "compile")["argv"].append("-fsanitize-recover=all"))
        add("FS-N17", "extra-source/" + suffix, receipt, "compile-argv",
            lambda r: command(r, "compile")["argv"].append("unrelated.cpp"))
        add("FS-N17", "incompatible-option/" + suffix, receipt, "compile-argv",
            lambda r: command(r, "compile")["argv"].append("/Od" if r["platform"] == "windows" else "-O0"))
        add("FS-N18", "reordered-stages/" + suffix, receipt, "stage-order",
            lambda r: r["commands"].__setitem__(slice(-3, -1), r["commands"][-3:-1][::-1]))
        add("FS-N18", "repeated-stage/" + suffix, receipt, "stage-order",
            lambda r: r["commands"].insert(-1, copy.deepcopy(command(r, "semantic-validation"))))
        add("FS-N19", "unrelated-raw/" + suffix, receipt, "semantic-command",
            lambda r: command(r, "semantic-validation")["argv"].__setitem__(4, "unrelated.json"))
        add("FS-N20", "wrong-platform/" + suffix, receipt, "semantic-command",
            lambda r: command(r, "semantic-validation")["argv"].__setitem__(6, "windows" if r["platform"] != "windows" else "linux"))
        add("FS-N20", "wrong-validator/" + suffix, receipt, "semantic-command",
            lambda r: command(r, "semantic-validation")["argv"].__setitem__(1, "always-pass.py"))
        if receipt["platform"] != "windows":
            add("FS-N21", "disconnected-compiler/" + suffix, receipt, "compiler-identity",
                lambda r: command(r, "toolchain")["argv"].__setitem__(0, "unrelated-compiler"))
            add("FS-N21", "unrelated-compiler-version-output/" + suffix, receipt, "compiler-identity",
                lambda r: command(r, "toolchain").__setitem__("stdout", "Unrelated compiler 99.0 targeting Windows ARM32\n"))
        if receipt["platform"] == "darwin":
            add("FS-N23", "contradictory-darwin-os-output/" + suffix, receipt, "host-identity",
                lambda r: command(r, "darwin-os").__setitem__("stdout", "ProductName:\tWindows\nProductVersion:\t10.0\nBuildVersion:\t25G332\n"))
            add("FS-N23", "disconnected-sdk-version/" + suffix, receipt, "sdk-selection",
                lambda r: command(r, "darwin-sdk").__setitem__("stdout", "99.9\n"))
        add("FS-N22", "wrong-timeout/" + suffix, receipt, "timeout-policy",
            lambda r: command(r, "compile").__setitem__("timeout_seconds", 1))
        add("FS-N22", "false-success-after-timeout/" + suffix, receipt, "command-outcome",
            lambda r: command(r, "execute").__setitem__("timed_out", True))
        add("FS-N23", "wrong-scope/" + suffix, receipt, "instrumentation-scope",
            lambda r: r.__setitem__("sanitizer_scope", "Forge production and system libraries"))
        add("FS-N23", "wrong-host/" + suffix, receipt, "host-profile",
            lambda r: r["host"].__setitem__("architecture", "unrelated") if r["kind"] == "model"
            else r["host"].__setitem__("os", "windows" if r["host"]["os"] != "windows" else "darwin"))
        if receipt["sanitized"]:
            add("FS-N23", "runtime-recovery-override/" + suffix, receipt, "sanitizer-environment",
                lambda r: r["host"].__setitem__("UBSAN_OPTIONS", "halt_on_error=0:print_stacktrace=1"))

    def upgrade_old_identity(receipt):
        receipt["identity"]["source_scope"] = "forge-fs-producer-v2"
        identity = json.dumps(receipt["identity"], sort_keys=True) + "\n"
        for stage in ("source-identity", "source-identity-after"):
            command(receipt, stage)["stdout"] = identity
        summary = parsed(command(receipt, "semantic-validation")["stdout"], "controls")
        summary.update(validation_layer="raw-semantic", historical_qualification=False)
        command(receipt, "semantic-validation")["stdout"] = json.dumps(summary) + "\n"

    old_native = next(receipt for receipt in candidates if receipt["kind"] == "native" and
                      "source_scope" not in receipt["identity"])
    add("FS-N23", "old-native-producer-cannot-claim-v2-identity-and-validator-summary", old_native,
        "source-identity-contract", upgrade_old_identity)
    negatives = []
    for identifier, label, changed, expected in mutations:
        try:
            validate(changed, history)
        except ContractError as error:
            require(error.predicate == expected, "controls", f"{label}: wrong rejection layer: {error}")
            negatives.append({"id": identifier, "control": label, "rejection_layer": "producer-contract/" + error.predicate,
                              "reason": str(error)})
        else:
            raise ContractError("controls", "accepted mutation " + label)
    for receipt in receipts:
        if receipt["status"] != "failed":
            continue
        changed = copy.deepcopy(receipt)
        changed["status"] = "passed"
        changed.pop("failure", None)
        try:
            validate(changed, history)
        except ContractError as error:
            require(error.predicate == "stage-order", "controls", "failed prefix rejected by unexpected predicate")
            negatives.append({"id": "FS-N18", "control": "failed-prefix-promoted-to-success/" + receipt["profile"] + "/" + receipt["expected_source_revision"][:7],
                              "rejection_layer": "producer-contract/" + error.predicate, "reason": str(error)})
        else:
            raise ContractError("controls", "failed command prefix promoted to successful qualification")

    class UnreviewedProducer:
        def read(self, revision, path):
            result = history.read(revision, path)
            return result + b"\n// Unreviewed producer variation.\n" if path == CAPTURE_SOURCE else result

    try:
        validate(candidates[0], UnreviewedProducer())
    except MissingEvidence as error:
        negatives.append({"id": "FS-N23", "control": "unknown-producer-does-not-inherit-current-contract",
                          "rejection_layer": "producer-contract/applicability-required", "reason": str(error)})
    else:
        raise ContractError("controls", "unreviewed producer inherited a known command contract")

    class UnreviewedIdentityProducer:
        def read(self, revision, path):
            result = history.read(revision, path)
            return result + b"\n# Unreviewed identity producer variation.\n" if path == IDENTITY_SOURCE else result

    try:
        validate(candidates[0], UnreviewedIdentityProducer())
    except MissingEvidence as error:
        negatives.append({"id": "FS-N23", "control": "unknown-identity-producer-does-not-inherit-current-contract",
                          "rejection_layer": "producer-contract/applicability-required", "reason": str(error)})
    else:
        raise ContractError("controls", "unreviewed identity producer inherited a known source/summary contract")
    return {"positive_controls": positives, "negative_controls": negatives,
            "digest_coordination": "producer-contract layer invoked directly after baseline validation; ledger hashes are outside this control"}
