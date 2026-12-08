"""Audited IO.1b capture-driver contracts, not a general receipt framework.

Only the exact reviewed capture.py and dependency identities below are admitted.
The same driver was used by the published and archived local producers; compiler
selection was an input (c++ versus g++ is legitimate), not a changed contract.
"""

import math
from pathlib import PurePosixPath, PureWindowsPath
import re

import capture

require, same = capture.require, capture.same
PREFIX = capture.PREFIX
DRIVER_SHA256 = "b7d1023201fa155fa3eb9c38e6d628d505595f14edf4ef7d04683c3026060b6a"
HISTORY_SHA256 = "8ff0eb42e402e066e494a662a3c0c5a47f6ff358e5a9d9ae6cd035c1ca0b35f9"
WINDOWS_HELPER_SHA256 = "176c1f2e8e88d17f41137073b45bc01e8e1c10a1a24f5afb3ca07b4d42946a6e"
INSTRUMENTATION_SCOPE = (
    "only the standalone fixture and executed paths; no Forge or system-library instrumentation")
CLOSURE_PRODUCER = "cd499a625a7c893a57c5d2d51e3e5991765d8aba"
CLOSURE_PREDICATE = "4ccf543d0960568f7505b9ad3e33217a33e7b04e336bfb5f6c1fd2c70299e13b"
CLOSURE_FAILURE = "ValueError: IO-O06.packet_error: semantic mismatch"
FAILURE_CATEGORIES = {
    "source-admission": "source admission",
    "host-admission": "host or toolchain admission",
    "native-translation": "host or toolchain admission",
    "darwin-os": "host or toolchain admission",
    "darwin-sdk": "host or toolchain admission",
    "darwin-sdk-path": "host or toolchain admission",
    "compiler": "host or toolchain admission",
    "build": "compilation",
    # This historical driver retains label execute through decoding. It cannot
    # distinguish all execution/decoding errors from the label alone.
    "execute": "execution, timeout, or output decoding/structure",
    "output-decoding": "output decoding or structural validation",
    "structural-validation": "output decoding or structural validation",
    "semantic-validation": "semantic validation",
}


def producer_contract(receipt):
    files = receipt.get("source_files", {})
    require(files.get(f"{PREFIX}/capture.py") == DRIVER_SHA256,
            "unrecognized historical producer contract; explicit audit required")
    require(files.get("docs/research/evidence_revisions.py") == HISTORY_SHA256,
            "unrecognized historical producer dependency contract")
    if receipt["kind"] == "windows":
        require(files.get("docs/research/runtime-component-sourcing/windows_reference.py") ==
                WINDOWS_HELPER_SHA256, "unrecognized native Windows identity helper contract")
    return "capture-v1-exact-60-second-commands"


def reserves_failed_experiment(receipt, entry):
    """The audited original predicate is failure-only, regardless of mutable labels."""
    files = receipt.get("source_files", {})
    original_predicate = (type(files) is dict and
                          files.get(f"{PREFIX}/windows_semantics.py") == CLOSURE_PREDICATE)
    original_producer = (receipt.get("source_revision") == CLOSURE_PRODUCER and
                         receipt.get("kind") == "windows")
    return (original_predicate or original_producer or
            entry.get("name") == "windows-closure-predicate-failed" or
            entry.get("receipt") == "evidence/windows-closure-predicate-failed.json")


def failure_contract(receipt, entry):
    """Only the retained, specifically audited failed experiment is admitted."""
    stage = receipt.get("failure_stage")
    category = FAILURE_CATEGORIES.get(stage, "unknown failure stage")
    require(entry.get("name") == "windows-closure-predicate-failed" and
            entry.get("receipt") == "evidence/windows-closure-predicate-failed.json",
            f"unsupported historical failure contract ({category}); explicit review required")
    require(receipt.get("status") == "failed" and entry.get("status") == "failed",
            "original failed experiment cannot be promoted to successful qualification")
    require(stage == "semantic-validation",
            "closure failure stage must be semantic-validation")
    require(receipt.get("failure") == CLOSURE_FAILURE,
            "closure failure reason differs from the original predicate rejection")
    require(receipt.get("source_revision") == CLOSURE_PRODUCER and
            receipt.get("kind") == "windows" and receipt.get("profile") == "release",
            "closure failure producer/profile mismatch")
    files = receipt.get("source_files")
    require(type(files) is dict, "closure failure source identities must be an object")
    require(files.get(f"{PREFIX}/windows_semantics.py") == CLOSURE_PREDICATE,
            "closure failure original predicate identity mismatch")
    return "semantic validation"


def receipt_scope(receipt):
    expected = ("independent lifecycle model" if receipt["kind"] == "model"
                else "native reference mechanism")
    require(receipt.get("scope") == expected, "capture kind/profile/receipt scope mismatch")


def command_policy(receipt):
    kind, profile = receipt["kind"], receipt["profile"]
    windows = kind == "windows"
    path_type = PureWindowsPath if windows else PurePosixPath
    for name in ("source_root", "output_directory"):
        value = receipt.get(name)
        require(type(value) is str and path_type(value).is_absolute(),
                f"{name} must be an absolute native path")
    compiler = receipt.get("compiler")
    require(type(compiler) is str and compiler, "missing compiler identity")
    source = path_type(receipt["source_root"]) / PREFIX / capture.FIXTURES[kind]
    binary = path_type(receipt["output_directory"]) / ("fixture.exe" if windows else "fixture")
    if windows:
        require(profile == "release", "Windows sanitizer profile not admitted")
        build = [compiler, "/nologo", "/std:c11", "/W4", "/WX", "/O2", "/MD", "/Bv",
                 str(source), "/Fe:" + str(binary)]
    else:
        flags = ["-std=c++20", "-Wall", "-Wextra", "-Werror", "-g", "-pthread"]
        if kind == "darwin":
            flags += ["-isysroot", receipt["host"]["sdk_path"]]
        flags += (["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                   "-fno-omit-frame-pointer"] if profile == "sanitize" else ["-O2"])
        build = [compiler, *flags, str(source), "-o", str(binary)]
    policy = []
    if kind == "darwin":
        policy += [
            ("native-translation", ["sysctl", "-in", "sysctl.proc_translated"], (0, 1)),
            ("darwin-os", ["sw_vers"], (0,)),
            ("darwin-sdk", ["xcrun", "--sdk", "macosx", "--show-sdk-version"], (0,)),
            ("darwin-sdk-path", ["xcrun", "--sdk", "macosx", "--show-sdk-path"], (0,)),
        ]
    policy += [
        ("compiler", [compiler] if windows else [compiler, "--version"], (0, 2) if windows else (0,)),
        ("build", build, (0,)),
        ("execute", [str(binary)], (0,)),
    ]
    return policy, binary


def check_commands(receipt):
    """Check completed stages required by passed or admitted semantic-failure records."""
    policy, binary = command_policy(receipt)
    commands = receipt.get("commands")
    require(type(commands) is list and all(type(row) is dict for row in commands),
            "invalid commands")
    require([row.get("label") for row in commands] == [item[0] for item in policy],
            "command inventory/order mismatch")
    sanitizer_environment = capture.SANITIZER_ENVIRONMENT if receipt["profile"] == "sanitize" else {}
    for row, (label, argv, allowed) in zip(commands, policy):
        require(type(row.get("argv")) is list and all(type(item) is str for item in row["argv"]) and
                row["argv"] == argv, f"{label}: exact historical command argv mismatch")
        require(row.get("cwd") == receipt["output_directory"],
                f"{label}: unexpected command working directory")
        require(type(row.get("timeout_seconds")) is int and row["timeout_seconds"] == 60,
                f"{label}: historical timeout policy is exactly 60 seconds")
        require("timed_out" not in row or row["timed_out"] is False,
                f"{label}: completed timed_out must be omitted or boolean false")
        require(type(row.get("exit_code")) is int and row["exit_code"] in allowed,
                f"{label}: completed command outcome mismatch")
        require(type(row.get("stdout")) is str and type(row.get("stderr")) is str,
                f"{label}: raw command outputs must be strings")
        duration = row.get("elapsed_seconds")
        require((type(duration) is int or type(duration) is float and math.isfinite(duration)) and
                duration >= 0,
                f"{label}: elapsed duration must be finite and nonnegative")
        environment = sanitizer_environment if label == "execute" else {}
        require(type(row.get("environment")) is dict and same(row["environment"], environment),
                f"{label}: unsupported command environment override")
    by_label = {row["label"]: row for row in commands}
    require(by_label["compiler"]["stdout"] or by_label["compiler"]["stderr"],
            "empty compiler identity")
    require(by_label["execute"]["stderr"] == "", "fixture/runtime emitted diagnostics")
    identity = receipt.get("binary", {})
    require(identity.get("name") == binary.name and type(identity.get("bytes")) is int and
            identity["bytes"] > 0, "invalid executable identity")
    require(type(identity.get("sha256")) is str and
            re.fullmatch(r"[0-9a-f]{64}", identity["sha256"]), "invalid executable SHA-256")
    instrumentation = receipt.get("instrumentation")
    expected_instrumentation = {
        "sanitizers": ["address", "undefined"] if receipt["profile"] == "sanitize" else [],
        "translation_units": [f"{PREFIX}/{capture.FIXTURES[receipt['kind']]}"],
        "scope": INSTRUMENTATION_SCOPE,
        "environment": sanitizer_environment,
        "race_detector": False,
        "leak_detection_claim": False,
    }
    require(type(instrumentation) is dict and same(instrumentation, expected_instrumentation),
            "exact historical instrumentation contract mismatch")
    if receipt["kind"] == "windows":
        require(receipt["compiler"] == "cl", "Windows compiler executable is outside the audited profile")
        compiler_output = by_label["compiler"]["stdout"] + by_label["compiler"]["stderr"]
        require("Version 19.44.35230 for x64" in compiler_output,
                "Windows compiler identity differs from the qualified toolchain")
        require("14.44.35207" in by_label["build"]["stderr"] and
                "Version 19.44.35230.0" in by_label["build"]["stderr"],
                "Windows build compiler/toolset identity mismatch")
    if receipt["kind"] == "model":
        # These are the retained Debian local profiles and the hosted v2 profile.
        # Unknown compiler names/banners require an explicit contract audit.
        banners = {
            ("c++", "c++ (Debian 14.2.0-19) 14.2.0"),
            ("g++", "g++ (Debian 14.2.0-19) 14.2.0"),
            ("g++", "g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0"),
        }
        output = by_label["compiler"]["stdout"]
        require((receipt["compiler"], output.splitlines()[0] if output else "") in banners and
                "Free Software Foundation, Inc." in output and by_label["compiler"]["stderr"] == "",
                "model compiler executable/banner differs from the audited profile")
    if receipt["kind"] == "darwin":
        require(by_label["native-translation"]["stdout"].strip() in {"", "0"},
                "translated or malformed Darwin native-admission observation")
        sdk = "/Applications/Xcode_26.6.app/Contents/Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX26.5.sdk"
        compiler_directory = "/Applications/Xcode_26.6.app/Contents/Developer/Toolchains/XcodeDefault.xctoolchain/usr/bin"
        require(receipt["host"]["sdk_path"] == sdk and
                by_label["darwin-sdk-path"]["stdout"].strip() == sdk and
                by_label["darwin-sdk"]["stdout"].strip() == "26.5",
                "Darwin SDK observations differ from the audited native profile")
        os_fields = {}
        for line in by_label["darwin-os"]["stdout"].splitlines():
            parts = line.split(":", 1)
            require(len(parts) == 2 and parts[0] not in os_fields,
                    "malformed Darwin OS identity observation")
            os_fields[parts[0]] = parts[1].strip()
        require(os_fields == {"ProductName": "macOS", "ProductVersion": "26.7.2",
                              "BuildVersion": "25G332"} and receipt["host"]["release"] == "25.6.0",
                "Darwin OS observations differ from the audited native profile")
        compiler_lines = by_label["compiler"]["stdout"].splitlines()
        require(receipt["compiler"] == compiler_directory + "/clang++" and compiler_lines == [
            "Apple clang version 21.0.0 (clang-2100.1.1.101)",
            "Target: arm64-apple-darwin25.6.0", "Thread model: posix",
            "InstalledDir: " + compiler_directory,
        ] and by_label["compiler"]["stderr"] == "",
                "Darwin compiler executable/banner differs from the audited native profile")
    return by_label["execute"]["stdout"]


def closure_profile(receipt):
    """The discovery is this retained Windows configuration, not a universal rule."""
    host = receipt["host"]
    require(host["system"] == "Windows" and host["machine"] == "AMD64" and
            host["release"] == "2022Server" and host["version"] == "10.0.20348",
            "historical closure native host identity mismatch")
    identity = host["windows"]
    expected = {"major": 10, "minor": 0, "build": 20348, "product_type": 3}
    require(all(type(identity.get(key)) is int and identity[key] == value
                for key, value in expected.items()), "historical closure Windows version mismatch")
    registry = {"ProductName": "Windows Server 2022 Datacenter", "EditionID": "ServerDatacenter",
                "InstallationType": "Server", "CurrentBuildNumber": "20348", "UBR": 5870}
    require(same(identity.get("edition_registry"), registry),
            "historical closure Windows edition/build mismatch")
    require(all(row["exit_code"] == 0 for row in receipt["commands"]),
            "historical closure compiler/build/execution did not all succeed")
