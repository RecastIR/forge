"""Verify the mandatory native oracles in a CTest JUnit report."""

import sys
from xml.etree import ElementTree


REQUIRED = (
    "native", "differential", "guest_stack", "guest_image", "guest_jump", "guest_indirect", "guest_imports",
    "guest_checked_memory", "guest_lstrlen", "guest_service_abi", "guest_process", "runtime_contract",
    "runtime_process_admission", "runtime_sleep_adapter", "executable_contract", "executable_object",
    "executable_readiness", "native_executable", "native_console", "runtime_c_smoke", "runtime_ir_smoke",
    "build_provisioning",
)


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
