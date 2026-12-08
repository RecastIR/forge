"""Configuration and execution-state checks for the bounded COMP.2 capture.

This is a research receipt contract, not a production qualification authority.
Executable hashes identify the selected files; they do not attest execution or
cover the compiler's transitive dependencies.
"""

import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import os


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(text):
    def reject_constant(value):
        raise ValueError(f"invalid JSON numeric constant: {value}")

    return json.loads(text, object_pairs_hook=unique_keys, parse_constant=reject_constant)


def same_json(left, right):
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(right, sort_keys=True, allow_nan=False)


def identity(path):
    data = Path(path).read_bytes()
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def child_environment(paths, contract, adapted=False):
    result = dict(contract["execution_environment"])
    result.update(PYTHONPATH=paths["deps"],
                  PCRECOMP=str(Path(paths["upstream"]) / "pcrecomp"),
                  RECOMP_CC=(str(Path(paths["work"]) / "gcc-with-libm") if adapted
                             else contract["native_build"]["compiler"]))
    return result


def compiler_adapter(contract):
    # Only the declared compiler path and this one link adaptation are allowed.
    return f'#!/bin/sh\nexec {contract["native_build"]["compiler"]} "$@" -lm\n'


def capture_environment(contract):
    """Emit observations before validating them, preserving incompatible hosts."""
    profile = contract["profile"]
    gcc = contract["native_build"]["compiler"]
    make = profile["tools"]["make"]["path"]
    packages, metadata = {}, {}
    unavailable = {}
    for name in contract["python_dependencies"]:
        try:
            distribution = importlib.metadata.distribution(name)
            packages[name] = distribution.version
            raw = distribution.read_text("METADATA")
            require(raw is not None, f"missing distribution METADATA: {name}")
            metadata[name] = hashlib.sha256(raw.encode()).hexdigest()
        except importlib.metadata.PackageNotFoundError:
            unavailable[name] = "distribution not installed"
    result = {
        "schema": "forge.comp2.environment.v2",
        "system": platform.system(), "machine": platform.machine(),
        "platform": platform.platform(), "python_implementation": platform.python_implementation(),
        "packages": packages, "distribution_metadata_sha256": metadata,
        "unavailable_dependencies": unavailable,
        "tools": {
            "python": {"path": sys.executable, "version": platform.python_version(),
                       **identity(sys.executable)},
            "gcc": {"path": gcc, "version": subprocess.check_output(
                [gcc, "-dumpfullversion"], text=True).strip(), **identity(gcc)},
            "make": {"path": make, "version": subprocess.check_output(
                [make, "--version"], text=True).splitlines()[0], **identity(make)},
        },
        "compiler": subprocess.check_output([gcc, "--version"], text=True),
        "make": subprocess.check_output([make, "--version"], text=True),
        "logical_cpus": os.cpu_count(),
        "physical_memory_bytes": os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"),
        "cpu": platform.processor(),
    }
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)
    validate_environment(result, contract, sys.executable)


def validate_environment(observation, contract, python_path):
    profile = contract["profile"]
    require(isinstance(observation, dict) and set(observation) == {
        "schema", "system", "machine", "platform", "python_implementation", "packages",
        "distribution_metadata_sha256", "unavailable_dependencies", "tools", "compiler",
        "make", "logical_cpus", "physical_memory_bytes", "cpu"}, "environment observation inventory mismatch")
    require(observation.get("schema") == "forge.comp2.environment.v2", "environment schema mismatch")
    for field in ("system", "machine", "python_implementation"):
        require(observation.get(field) == profile[field], f"incompatible host profile: {field}")
    require(observation.get("packages") == contract["python_dependencies"],
            "Python dependency version inventory mismatch")
    require(observation.get("unavailable_dependencies") == {}, "required dependency unavailable")
    require(observation.get("distribution_metadata_sha256") == profile["distribution_metadata_sha256"],
            "distribution metadata identities mismatch")
    observed_tools = observation.get("tools")
    require(isinstance(observed_tools, dict) and set(observed_tools) == set(profile["tools"]),
            "tool identity inventory mismatch")
    for name, expected in profile["tools"].items():
        actual = observed_tools[name]
        path = python_path if name == "python" else expected["path"]
        require(actual == {**expected, "path": path}, f"tool identity/configuration mismatch: {name}")
        require(type(actual["bytes"]) is int and actual["bytes"] > 0,
                f"invalid executable size: {name}")
    require(isinstance(observation.get("compiler"), str)
            and observation["compiler"].splitlines()[0] == profile["compiler_banner"],
            "compiler version/banner mismatch")
    require(isinstance(observation.get("make"), str)
            and observation["make"].splitlines()[0] == profile["tools"]["make"]["version"],
            "Make version/banner mismatch")
    for key in ("logical_cpus", "physical_memory_bytes"):
        require(type(observation.get(key)) is int and observation[key] > 0,
                f"invalid informational host observation: {key}")
    for key in ("cpu", "platform"):
        require(isinstance(observation.get(key), str), f"invalid informational host observation: {key}")


def blocked_dependencies(stage_id, stages, contract):
    return [name for name in contract["stage_policy"][stage_id]["requires"]
            if stages[name]["status"] != "success"]


def dependency_reason(names):
    return "required stages did not succeed: " + ", ".join(names)


def verify_configuration(receipt, logs, contract, commands):
    """Check exact commands, states, predecessor relationships and configuration.

    A valid failed receipt is not a successful experiment. Stage-specific
    validators separately reconstruct conclusions only from complete successes.
    """
    require(receipt.get("schema") == "forge.comp2.capture.v2", "unknown capture schema")
    require(receipt.get("profile") == contract["profile"]["id"], "capture profile mismatch")
    require(same_json(receipt.get("measurement"), contract["measurement"]), "measurement configuration mismatch")
    require(isinstance(receipt.get("paths"), dict)
            and set(receipt["paths"]) == {"upstream", "work", "deps", "python", "producer"},
            "historical path inventory mismatch")
    for name, path in receipt["paths"].items():
        require(isinstance(path, str) and Path(path).is_absolute(), f"invalid historical path: {name}")
        require(not any(c in path for c in "\n\r\0"), f"unsafe historical path: {name}")
    require(isinstance(receipt.get("host"), dict) and set(receipt["host"]) == {
        "platform", "system", "machine", "python_version", "timezone_for_report"}, "host observation inventory mismatch")
    require(receipt["host"].get("system") == contract["profile"]["system"]
            and receipt["host"].get("machine") == contract["profile"]["machine"],
            "incompatible recorded host profile")
    require(receipt["host"].get("timezone_for_report") == "America/New_York",
            "report timezone mismatch")
    stages = receipt.get("stages")
    require(isinstance(stages, list) and [row.get("id") for row in stages] == contract["stages"],
            "stage inventory/order mismatch")
    observed = {}
    for stage in stages:
        name, status = stage["id"], stage.get("status")
        policy = contract["stage_policy"][name]
        if "excluded_profile" in policy:
            expected = {"id": name, "status": "environment_blocked",
                        "profile": policy["excluded_profile"], "reason": policy["reason"]}
            require(stage == expected, f"invalid excluded-profile record: {name}")
            observed[name] = stage
            continue
        missing = blocked_dependencies(name, observed, contract)
        if status == "dependency_blocked":
            expected = {"id": name, "status": status, "blocked_by": missing,
                        "reason": dependency_reason(missing)}
            require(bool(missing) and stage == expected, f"invalid dependency-blocked record: {name}")
            observed[name] = stage
            continue
        require(not missing, f"unsatisfied stage prerequisites: {name}: {missing}")
        require(status in ("success", "nonzero_exit", "timeout", "launch_failed"),
                f"invalid executed stage classification: {name}")
        fields = {"id", "status", "command", "cwd", "environment", "log", "log_sha256",
                  "wall_seconds", "child_maxrss_kib"}
        fields.add("reason" if status == "launch_failed" else "exit_code")
        require(set(stage) == fields, f"executed stage observation inventory mismatch: {name}")
        command, cwd = commands[name]
        require(stage.get("command") == command and stage.get("cwd") == str(cwd),
                f"command/configuration mismatch: {name}")
        expected_env = child_environment(receipt["paths"], contract, policy.get("adapter", False))
        require(stage.get("environment") == expected_env, f"environment configuration mismatch: {name}")
        require(stage.get("log") == name + ".log" and name in logs, f"log/command binding mismatch: {name}")
        if status == "launch_failed":
            require(isinstance(stage.get("reason"), str) and bool(stage["reason"])
                    and "exit_code" not in stage, f"invalid launch failure: {name}")
            require(stage["reason"] in logs[name], f"missing launch failure observation: {name}")
        else:
            code = stage.get("exit_code")
            require(type(code) is int and -255 <= code <= 255, f"invalid exit code: {name}")
            if status == "success":
                require(code == 0, f"success has nonzero exit: {name}")
                require(policy.get("expected_exit") != "nonzero", f"failed command was relabeled successful: {name}")
            elif status == "nonzero_exit":
                require(code != 0, f"nonzero observation has successful exit: {name}")
            else:
                require(code == -9 and stage.get("wall_seconds", -1) >= contract["timeout_seconds_per_stage"],
                        f"invalid timeout observation: {name}")
        for field in ("wall_seconds", "child_maxrss_kib"):
            value = stage.get(field)
            require(type(value) in (int, float) and math.isfinite(value) and value >= 0,
                    f"invalid measurement: {name} {field}")
        require(type(stage["child_maxrss_kib"]) is int, f"invalid RSS measurement: {name}")
        observed[name] = stage

    adapter = receipt.get("compiler_adapter")
    content = compiler_adapter(contract)
    require(isinstance(adapter, dict) and set(adapter) == {"path", "content", "sha256", "purpose"},
            "missing or invalid compiler adapter")
    require(adapter["content"] == content
            and adapter["sha256"] == hashlib.sha256(content.encode()).hexdigest()
            and adapter["path"] == str(Path(receipt["paths"]["work"]) / "gcc-with-libm")
            and adapter["purpose"] == contract["compiler_adapter_purpose"],
            "compiler adapter contents/identity mismatch")
    if observed["environment"]["status"] == "success":
        environment = read_json(logs["environment"])
        validate_environment(environment, contract, receipt["paths"]["python"])
        require(receipt["host"]["platform"] == environment["platform"], "host platform observation mismatch")
        require(receipt["host"]["python_version"] == environment["tools"]["python"]["version"],
                "host Python version observation mismatch")
    return {name: sum(stage["status"] == name for stage in stages)
            for name in ("success", "nonzero_exit", "timeout", "launch_failed",
                         "dependency_blocked", "environment_blocked")}
