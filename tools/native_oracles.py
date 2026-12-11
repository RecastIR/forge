"""Verify the mandatory native oracles in a CTest JUnit report."""

import argparse
from pathlib import Path
import re
import sys
from xml.etree import ElementTree


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests/integration"))
from lift_inventory import GROUPS, validate_output


REQUIRED = (
    "workspace_observations", "workspace_reference", "architectural_observations", "asm_info_lifetime", "build_config", "build_provisioning", "cli", "codegen", "cpp_style", "dependencies",
    "differential", "differential_coverage", "discovery", "executable_contract", "executable_object",
    "executable_readiness", "execution_observation", "fixtures", "guest_checked_memory", "guest_image", "guest_imports",
    "guest_indirect", "guest_jump", "guest_lstrlen", "guest_process", "guest_service_abi", "guest_stack",
    "independent_cpu_reference", "input_lifetime", "integer_semantics", *GROUPS, "lift_command", "lift_contract", "malformed", "metadata",
    "native", "native_console", "native_executable", "recovery_contract", "runtime_c_smoke", "runtime_contract",
    "runtime_ir_smoke", "runtime_memory_qualification", "runtime_process_admission", "runtime_reservation",
    "runtime_sleep_adapter", "sequence_observations", "unicorn_reference_reset", "windows_differential_runner",
    "windows_fatal_reference", "windows_fixture_manifest_validation",
    "windows_fixture_manifests", "windows_fixture_shape", "windows_reference_runner",
)

RELEASE_REQUIRED = (
    "cli", "execution_observation", "fixtures", "guest_process", "native_executable", "runtime_contract", "runtime_process_admission",
)


BEHAVIOR_TESTS = ("codegen", "native", "differential")


def oracle_streams(cases, element):
    # Every required diagnostic must be complete. Only the established deterministic
    # oracle streams participate in comparisons between worker configurations.
    for test in cases:
        name = test.get("name")
        stream = test.findtext(element) or ""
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


def missing_oracles(cases, required=REQUIRED):
    missing = []
    for name in required:
        found = [case for case in cases if case.get("name") == name]
        if (len(found) != 1 or found[0].get("status") != "run"
                or any(found[0].find(kind) is not None for kind in ("skipped", "failure", "error"))):
            missing.append(name)
        elif name in GROUPS:
            try:
                validate_output(name, found[0].findtext("system-out") or "")
            except (ValueError, TypeError, KeyError):
                missing.append(name)
    return missing


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", nargs="?", help="CTest JUnit report to validate")
    parser.add_argument("--suite", choices=("native", "release"), default="native")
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
    try:
        cases = ElementTree.parse(args.report).findall(".//testcase")
        missing = missing_oracles(cases, required)
        oracle_streams(cases, "system-out")
        oracle_streams(cases, "system-err")
    except (OSError, ElementTree.ParseError, ValueError) as error:
        sys.exit(f"Could not validate mandatory CTest results: {error}")
    if missing:
        sys.exit(f"Required CTest oracles did not pass exactly once: {', '.join(missing)}. "
                 "Activate the documented build-tools environment before running the native gate.")
