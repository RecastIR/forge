"""Synthetic lift rows for native producer and aggregate rejection controls."""
import json
from xml.etree import ElementTree

from lift_inventory import GROUPS, PREFIX, inventory


def configured(name):
    if name == "fixtures":
        return {"name": name, "command": ["python", "-B", "/tests/fixtures/generate.py", "/fixtures"],
                "properties": [{"name": "FIXTURES_SETUP", "value": ["pe_images"]}]}
    if name not in GROUPS:
        return {"name": name}
    properties = {"FIXTURES_REQUIRED": ["pe_images"], "DEPENDS": ["fixtures"], "RESOURCE_LOCK": ["lift_cli"],
                  "TIMEOUT": {"lift_general": 75, "lift_cyclic_state": 55, "lift_writable_code": 50}[name]}
    return {"name": name, "command": ["python", "-B", "/tests/integration/test_functions.py", name,
                                      "/forge", "/fixtures", "/llvm-readobj"],
            "properties": [{"name": key, "value": value} for key, value in properties.items()]}


def add_lift_stream(case):
    name = case.get("name")
    if name in GROUPS:
        cases = inventory()[name]
        records = [["selected", name, list(cases)]]
        records.extend(["passed", key, case["subtests"], case["operations"]] for key, case in cases.items())
        records.append(["complete", name, {"forge inspect": 1} if name == "lift_writable_code" else {}])
        ElementTree.SubElement(case, "system-out").text = "\n".join(PREFIX + json.dumps(row) for row in records)
