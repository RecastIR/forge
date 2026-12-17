"""Verify the mandatory native oracles in a CTest JUnit report."""

import argparse
import json
import os
from pathlib import Path
import re
import sys
from xml.etree import ElementTree


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests/integration"))
import process_inventory as process
from lift_inventory import GROUPS, validate_output, validate_configuration as lift_configuration


REQUIRED = (
    "workspace_observations", "workspace_reference", "architectural_observations", "asm_info_lifetime", "build_config", "build_provisioning", "cli", "codegen", "cpp_style", "dependencies",
    "differential", "differential_coverage", "discovery", "executable_contract", "executable_object",
    "executable_readiness", "execution_observation", "fixtures", "guest_checked_memory", "guest_image", "guest_imports",
    "guest_indirect", "guest_jump", "guest_lstrlen", "guest_process", "guest_process_managed", "guest_service_abi", "guest_stack",
    "independent_cpu_reference", "input_lifetime", "integer_semantics", *GROUPS, "lift_command", "lift_contract", "malformed", "metadata",
    "native", "native_console", "native_executable", "recovery_contract", "runtime_c_smoke", "runtime_contract",
    "runtime_ir_smoke", "runtime_memory_qualification", "runtime_process_admission", "runtime_reservation",
    "runtime_sleep_adapter", "sequence_observations", "unicorn_reference_reset", "windows_differential_runner",
    "windows_fatal_reference", "windows_fixture_manifest_validation",
    "windows_fixture_manifests", "windows_fixture_shape", "windows_reference_runner",
)

# The mandatory filter is a subset. The complete configured native inventory
# also includes these tests, even when both JUnit and configuration lose one.
NATIVE_TESTS = REQUIRED + (
    "backend_lifetime", "compilation_ir_evidence", "compilation_lifetime_evidence",
    "compilation_scalability_harness", "compilation_scalability_summary", "entry_lifecycle_evidence",
    "entry_lifecycle_observer", "imul_contract", "imul_observations", "imul_reference",
    "instruction_qualification", "instruction_qualification_evidence", "instruction_qualification_validation",
    "local_call_contract", "memory_operand_contract", "memory_operand_observations", "native_abi_contract", "native_archive_contract",
    "provider_pair_boundary", "provider_pair_evidence", "provider_pair_shape", "reference_process_exit",
    "reference_reliability_evidence", "research_evidence", "runtime_host_output", "runtime_startup_contract",
    "runtime_target_profile", "target_contract", "windows_entry_lifecycle", "windows_provider_pair_reference",
    "windows_reference_lifecycle", "windows_reference_reliability", "windows_reference_symbolize",
)

RELEASE_REQUIRED = (
    "cli", "execution_observation", "fixtures", "guest_process", "native_executable", "runtime_contract", "runtime_process_admission",
)


BEHAVIOR_TESTS = ("codegen", "native", "differential")


def configured_commands(tests, preset):
    expected = RELEASE_REQUIRED if preset == "release" else NATIVE_TESTS
    if sorted(t["name"] for t in tests) != sorted(expected):
        raise ValueError(f"{preset}: configured CTest inventory differs from the required suite")
    if preset != "release":
        lift_configuration(tests)
    return process.validate_configuration(tests, preset)


def preflight(build, preset, inventory):
    tests = json.loads(inventory, object_pairs_hook=process.unique)["tests"]
    configured_commands(tests, preset)
    (build / "inventory.json").write_bytes(inventory)


def oracle_streams(cases, element):
    # Every required diagnostic must be complete. Only the established deterministic
    # oracle streams participate in comparisons between worker configurations.
    for test in cases:
        name = test.get("name")
        stream = "".join(t.text or "" for t in test.findall(element))
        if (name in REQUIRED and
                "[This part of the test output was removed since it exceeds the threshold of " in stream):
            raise ValueError(f"{name}: truncated CTest {element}")
    return {test.attrib["name"]: test.findtext(element) for test in cases
            if test.attrib["name"] in BEHAVIOR_TESTS and test.find(element) is not None}


def junit_evidence(path):
    cases = ElementTree.parse(path).findall(".//testcase")
    return {
        "cases": sorted(([
            test.attrib["name"], test.get("status"), test.find("failure") is not None,
            test.find("skipped") is not None, test.find("error") is not None,
        ] for test in cases), key=lambda case: case[0]),
        "behavior": oracle_streams(cases, "system-out"),
        "stderr": oracle_streams(cases, "system-err"),
        "missing_oracles": missing_oracles(cases),
    }


def missing_oracles(cases, required=REQUIRED, *, historical=False):
    missing = []
    for name in required:
        found = [case for case in cases if case.get("name") == name]
        if (len(found) != 1 or found[0].get("status") != "run"
                or any(found[0].find(kind) is not None for kind in ("skipped", "failure", "error"))):
            missing.append(name)
        elif name in process.GROUPS and not historical:
            try:
                process.validate_output(found[0], process.GROUPS[name])
            except (ValueError, TypeError, KeyError, IndexError):
                missing.append(name)
        elif name in GROUPS:
            try:
                validate_output(name, found[0].findtext("system-out") or "")
            except (ValueError, TypeError, KeyError):
                missing.append(name)
    if not historical and not set(missing).intersection(process.GROUPS):
        try:
            process.results(cases, release=required == RELEASE_REQUIRED)
        except (ValueError, TypeError, KeyError, IndexError):
            missing.extend(name for name in process.GROUPS if name in required)
    return missing


def stage_note(message):
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as stream:
            print(message, file=stream)
    print(message, file=sys.stderr)


def summarize(cases, seconds, receipts):
    start = min(row["start_ns"] for row in receipts.values())
    end = max(row["end_ns"] for row in receipts.values())
    span = (end - start) / 1e9
    gap = span - sum((row["end_ns"] - row["start_ns"]) / 1e9 for row in receipts.values())
    release = "managed" not in seconds
    measurements = [(name, value, 45 if release else process.TARGET[name]) for name, value in seconds.items()]
    if not release:
        measurements.append(("combined", sum(seconds.values()), 125))
    rows = [f"{name} {value:.3f}s (target {target}s{', review' if value > target else ''})"
            for name, value, target in measurements]
    fixture = next((t.get("time") for t in cases if t.get("name") == "fixtures"), None)
    message = (f"- guest_process {', '.join(rows)}, observed owner span {span:.3f}s, "
               f"inter-group gap {gap:.3f}s, fixture {fixture or 'unreported'}s. Forced cleanup excluded.")
    stage_note(message)


def failed_summary(cases):
    # A failed CTest time can include termination latency. Never present
    # partial times as consumption of the successful test-body allowance.
    times = [f"{case.get('name')} {case.get('time', '?')}s" for case in cases
             if case.get("name") in (*process.GROUPS, "fixtures")]
    stage_note("- Native CTest incomplete. Recorded times may include forced cleanup. " + ", ".join(times))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", nargs="?", help="CTest JUnit report to validate")
    parser.add_argument("--suite", choices=("native", "release"), default="native")
    parser.add_argument("--preset", choices=("dev", "sanitize", "release"), help="bind results to preflight inventory")
    parser.add_argument("--ctest-regex", action="store_true", help="print the selected suite's exact CTest filter")
    args = parser.parse_args()
    required = RELEASE_REQUIRED if args.suite == "release" else REQUIRED
    if args.ctest_regex:
        if args.report:
            parser.error("--ctest-regex does not accept a report")
        print("^(" + "|".join(re.escape(name) for name in required) + ")$")
        sys.exit(0)
    if not args.report:
        parser.error("a CTest JUnit report is required")
    cases = []
    try:
        cases = ElementTree.parse(args.report).findall(".//testcase")
        missing = missing_oracles(cases, required)
        oracle_streams(cases, "system-out")
        oracle_streams(cases, "system-err")
        if not missing:
            commands = None
            if args.preset:
                tests = json.loads(Path(args.report).with_name("inventory.json").read_bytes(),
                                   object_pairs_hook=process.unique)["tests"]
                commands = configured_commands(tests, args.preset)
                if (sorted(c.get("name", "") for c in cases) != sorted(t["name"] for t in tests)
                        or any(c.get("status") != "run" or any(c.find(k) is not None for k in
                               ("failure", "error", "skipped")) for c in cases)):
                    raise ValueError("incomplete configured CTest suite")
            elif args.suite == "release" and sorted(c.get("name", "") for c in cases) != sorted(required):
                raise ValueError("unexpected Release CTest inventory")
            seconds, receipts = process.results(cases, release=args.suite == "release", commands=commands,
                                                run=os.environ.get("FORGE_TEST_RUN_ID") if args.preset else None,
                                                preset=args.preset)
            summarize(cases, seconds, receipts)
    except (OSError, ElementTree.ParseError, ValueError, KeyError, TypeError, IndexError) as error:
        failed_summary(cases)
        sys.exit(f"Could not validate mandatory CTest results: {error}")
    if missing:
        failed_summary(cases)
        sys.exit(f"Required CTest oracles did not pass exactly once: {', '.join(missing)}. "
                 "Activate the documented build-tools environment before running the native gate.")
