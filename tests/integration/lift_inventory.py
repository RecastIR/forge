"""The reviewed partition and completion records for the lift CLI suites."""
import json
from pathlib import Path

GROUPS = ("lift_general", "lift_cyclic_state", "lift_writable_code")
PREFIX = "lift record "


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate lift inventory key: {key}")
        result[key] = value
    return result


def inventory():
    data = json.loads(Path(__file__).with_name("lift-inventory.json").read_bytes(), object_pairs_hook=unique_keys)
    if set(data) != set(GROUPS):
        raise ValueError("unexpected lift group inventory")
    owners = [name for cases in data.values() for name in cases]
    if len(set(owners)) != len(owners) or not all(data.values()):
        raise ValueError("empty lift group or duplicate case assignment")
    return data


def selection(groups, group):
    if group == "lift":
        return dict(sorted((name, case) for cases in groups.values() for name, case in cases.items()))
    return groups[group]


def validate_records(group, records):
    expected = selection(inventory(), group)
    if not records or records[0] != ["selected", group, list(expected)]:
        raise ValueError(f"{group}: missing or unexpected case selection")
    fixture = {"forge inspect": 1} if group in ("lift", "lift_writable_code") else {}
    if records[-1] != ["complete", group, fixture] or len(records) != len(expected) + 2:
        raise ValueError(f"{group}: incomplete run or fixture inspection")
    for (name, case), record in zip(expected.items(), records[1:-1]):
        if not isinstance(record, list) or len(record) != 4 or record[:3] != ["passed", name, case["subtests"]]:
            raise ValueError(f"{group}: missing, changed or incomplete observation for {name}")
        if not isinstance(record[3], dict) or any(type(n) is not int or n < 0 for n in record[3].values()):
            raise ValueError(f"{group}: invalid operation counts for {name}")
        operations = record[3].copy()
        # Nonlinear disassembly can request more chunks per decoder.
        observed = operations.pop("llvm-objdump", 0)
        wanted = dict(case["operations"])
        minimum = wanted.pop("llvm-objdump", 0)
        if operations != wanted or observed < minimum:
            raise ValueError(f"{group}: unexpected command or oracle inventory for {name}")


def validate_output(group, output):
    records = [json.loads(line[len(PREFIX):], object_pairs_hook=unique_keys)
               for line in output.splitlines() if line.startswith(PREFIX)]
    validate_records(group, records)


def validate_configuration(tests):
    configured = {test["name"]: test for test in tests}
    if "lift" in configured or any(name not in configured for name in (*GROUPS, "fixtures")):
        raise ValueError("missing or redundant configured lift suite")
    fixture = configured["fixtures"]
    properties = {p["name"]: p["value"] for p in fixture["properties"]}
    if properties.get("FIXTURES_SETUP") != ["pe_images"] or len(fixture.get("command", [])) < 4:
        raise ValueError("invalid lift PE fixture setup")
    for name, budget in zip(GROUPS, (75, 55, 50)):
        test = configured[name]
        props = {p["name"]: p["value"] for p in test["properties"]}
        command = test.get("command", [])
        if (len(command) != 7 or command[1] != "-B" or
                not command[2].endswith("/tests/integration/test_functions.py") or command[3] != name or
                command[5] != fixture["command"][3] or props.get("FIXTURES_REQUIRED") != ["pe_images"] or
                props.get("DEPENDS") != ["fixtures"] or props.get("RESOURCE_LOCK") != ["lift_cli"] or
                props.get("TIMEOUT") != budget or props.get("DISABLED")):
            raise ValueError(f"{name}: invalid lift command, fixture, scheduling or watchdog")
