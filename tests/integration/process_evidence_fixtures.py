"""Synthetic CTest rows for admission controls. No native observations."""
import json
from xml.etree import ElementTree

import lift_evidence_fixtures as lift
import process_inventory as policy


def configured(name, preset="dev"):
    fixtures = "/build/fixtures/" + ("Release" if preset == "release" else "Debug")
    row = lift.configured(name)
    if "command" in row:
        row["command"] = [fixtures if arg == "/fixtures" else arg for arg in row["command"]]
    if name == "fixtures":
        row["command"].extend(["--mc", "/llvm/llvm-mc", "--link", "/llvm/lld-link", "--dlltool", "/llvm/llvm-dlltool",
                               "--clang", "/llvm/clang", "--readobj", "/llvm/llvm-readobj"])
    if name in ("native_executable", "native"):
        command = configured("guest_process", preset)["command"]
        row["command"] = (["native"] * 10 + command[12:] if name == "native" else
                          ["executable"] * 4 + [fixtures, command[4], "contract", *command[6:8], "readobj",
                                               "invalid", command[9], "startup", command[11], command[14], *command[16:-2]])
    if name not in policy.GROUPS:
        return row
    group = policy.GROUPS[name]
    properties = {"FIXTURES_REQUIRED": ["pe_images"], "DEPENDS": ["fixtures"], "RESOURCE_LOCK": ["guest_process"],
                  "SKIP_RETURN_CODE": 77, "TIMEOUT": policy.WATCHDOG[group], "WORKING_DIRECTORY": "/build/tests"}
    flags = ["-fsanitize=address,undefined"] if preset == "sanitize" else []
    return {"name": name, "command": [
        "python", "-B", "/tests/integration/test_process.py", "--group=" + group, "/build/forge", fixtures,
        "/llvm/opt", "/llvm/llc", "/build/tests/lift_contract",
        "/build/tests/CMakeFiles/process_harness.dir/support/process.cpp.o",
        "/build/tests/CMakeFiles/abi_service_harness.dir/support/abi_services.cpp.o",
        "/build/libforge_runtime.a", "xcrun", "--sdk", "macosx", "/usr/bin/c++", *flags, "-arch", "arm64"],
        "properties": [{"name": key, "value": value} for key, value in properties.items()]}


def add_stream(case, preset="dev", run="synthetic"):
    lift.add_lift_stream(case)
    name = case.get("name")
    if name not in policy.GROUPS:
        return
    group = policy.GROUPS[name]
    expected = policy.inventory()[group]
    start = 1 if group == "process" else 2_000_000_001
    case.set("time", "1.2")
    records = [["selected", group, list(expected)]]
    records.extend(["passed", key, value] for key, value in expected.items())
    records.append(["complete", group, policy.digest(expected),
                    dict(start_ns=start, end_ns=start + 1_000_000_000, run=run, preset=preset,
                         command=policy.digest(configured(name, preset)["command"]), artifact="a" * 64)])
    ElementTree.SubElement(case, "system-out").text = "".join(policy.PREFIX + json.dumps(row) + "\n" for row in records)
