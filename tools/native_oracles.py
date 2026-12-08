"""Verify the mandatory native oracles in a CTest JUnit report."""

import sys
from xml.etree import ElementTree


REQUIRED = (
    "architectural_observations", "asm_info_lifetime", "build_config", "build_provisioning", "cli", "codegen", "cpp_style", "dependencies",
    "differential", "differential_coverage", "discovery", "executable_contract", "executable_object",
    "executable_readiness", "fixtures", "guest_checked_memory", "guest_image", "guest_imports",
    "guest_indirect", "guest_jump", "guest_lstrlen", "guest_process", "guest_service_abi", "guest_stack",
    "independent_cpu_reference", "input_lifetime", "integer_semantics", "lift", "lift_command", "lift_contract", "malformed", "metadata",
    "native", "native_console", "native_executable", "recovery_contract", "runtime_c_smoke", "runtime_contract",
    "runtime_ir_smoke", "runtime_memory_qualification", "runtime_process_admission", "runtime_reservation",
    "runtime_sleep_adapter", "sequence_observations", "unicorn_reference_reset", "windows_differential_runner",
    "windows_fatal_reference", "windows_fixture_manifest_validation",
    "windows_fixture_manifests", "windows_fixture_shape", "windows_reference_runner",
)


BEHAVIOR_TESTS = ("codegen", "native", "differential")


def oracle_streams(cases, element):
    streams = {test.attrib["name"]: test.findtext(element) for test in cases
               if test.attrib["name"] in BEHAVIOR_TESTS and test.find(element) is not None}
    for name, stream in streams.items():
        if "[This part of the test output was removed since it exceeds the threshold of " in stream:
            raise ValueError(f"{name}: truncated CTest {element}")
    return streams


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


def missing_oracles(cases):
    missing = []
    for name in REQUIRED:
        found = [case for case in cases if case.get("name") == name]
        if len(found) != 1 or found[0].get("status") != "run" or found[0].find("skipped") is not None:
            missing.append(name)
    return missing


if __name__ == "__main__":
    try:
        missing = missing_oracles(ElementTree.parse(sys.argv[1]).findall(".//testcase"))
    except (OSError, ElementTree.ParseError) as error:
        sys.exit(f"Could not read mandatory CTest results: {error}")
    if missing:
        sys.exit(f"Required CTest oracles did not execute: {', '.join(missing)}. "
                 "Activate the documented build-tools environment before running the native gate.")
