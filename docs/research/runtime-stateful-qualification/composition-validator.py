#!/usr/bin/env python3
"""RTP.2b research-only ownership validator; never loads or calls a provider.

The positive cases supply hypothetical capabilities explicitly. They do not
assert that the audited Forge revision implements those capabilities. All
rejections happen in immutable metadata before any guest or native execution.
"""

import argparse
import copy
import hashlib
import json
from pathlib import Path


CONTRACT = "ucrt-onexit-table-amd64-int-callback"
LAYOUT = {"bytes": 24, "alignment": 8, "pointer_bits": 64,
          "representation": "canonical-guest"}
REQUIRED = ["admitted-callback", "coherent-reallocation", "crt-lock-domain",
            "guest-table-access", "terminal-result-propagation"]


def validate(composition):
    """Check only these explicit research constraints, not arbitrary ABI safety."""
    instances = {item["id"]: item for item in composition["instances"]}
    if len(instances) != len(composition["instances"]):
        return "duplicate-runtime-identity"

    # Private state may not silently merge independent occurrences. Legitimate
    # sharing is represented by multiple callers naming the SAME instance.
    for field in ("allocation_domain", "lock_domain", "error_state"):
        owners = [(item["process"], item[field]) for item in instances.values()]
        if len(set(owners)) != len(owners):
            return "independent-runtime-state-aliased"

    storage = set()
    table_ids = set()
    for table in composition["tables"]:
        if table["id"] in table_ids:
            return "duplicate-table-identity"
        table_ids.add(table["id"])

        owner = instances.get(table["runtime_instance"])
        if owner is None:
            return "unknown-runtime-instance"

        identity = (owner["process"], table["guest_storage"])
        if identity in storage:
            return "independent-table-storage-aliased"
        storage.add(identity)

        claims = table["state_owner_claims"]
        if len(claims) != 1 or claims[0] != owner["provider"]:
            return "competing-table-owners"

        if table["contract"] != CONTRACT or table["layout"] != LAYOUT:
            return "incompatible-table-abi"

        # The complete init/register/execute family is one substitution unit.
        if set(table["operations"]) != {"initialize", "register", "execute"}:
            return "incomplete-table-family"
        if any(provider != owner["provider"]
               for provider in table["operations"].values()):
            return "mixed-table-family"

        if set(table["allocation_operations"]) != {"allocate", "grow", "release"}:
            return "incomplete-allocation-family"
        if any(domain != owner["allocation_domain"]
               for domain in table["allocation_operations"].values()):
            return "incompatible-allocation-domain"

        if not set(REQUIRED).issubset(owner["available_capabilities"]):
            return "explicit-provider-capability-unavailable"

        for callback in table["callbacks"]:
            if (not callback["admitted"] or callback["guest_va"] == 0
                    or callback["signature"] != "windows-x64:int(void)"
                    or callback["runtime_instance"] != owner["id"]
                    or callback["image"] not in owner["admitted_images"]):
                return "callback-identity-not-admitted"

    for caller in composition["callers"]:
        if caller["table"] not in table_ids:
            return "unknown-caller-table"
    return "accepted-research-metadata"


def instance(identifier):
    return {"id": identifier, "process": "process-1",
            "implementation": "mingw-v12-adapted", "provider": f"provider-{identifier}",
            "allocation_domain": f"heap-{identifier}", "lock_domain": f"lock-{identifier}",
            "error_state": f"errno-{identifier}", "available_capabilities": REQUIRED.copy(),
            "admitted_images": ["application-image"]}


def table(identifier, owner, address):
    return {"id": identifier, "runtime_instance": owner["id"], "guest_storage": address,
            "contract": CONTRACT, "layout": LAYOUT.copy(),
            "state_owner_claims": [owner["provider"]],
            "operations": {name: owner["provider"]
                           for name in ("initialize", "register", "execute")},
            "allocation_operations": {name: owner["allocation_domain"]
                                      for name in ("allocate", "grow", "release")},
            "callbacks": [{"guest_va": 0x140001000, "image": "application-image",
                           "signature": "windows-x64:int(void)", "admitted": True,
                           "runtime_instance": owner["id"]}]}


def scenarios():
    owner = instance("runtime-A")
    shared = {"instances": [owner], "tables": [table("table-A", owner, 0x10000)],
              "callers": [{"id": "caller-1", "table": "table-A"},
                          {"id": "caller-2", "table": "table-A"}]}
    independent = copy.deepcopy(shared)
    other = instance("runtime-B")
    independent["instances"].append(other)
    independent["tables"].append(table("table-B", other, 0x20000))
    independent["callers"][1]["table"] = "table-B"
    yield "shared-instance-callers", shared, "accepted-research-metadata"
    yield "independent-instances-same-code", independent, "accepted-research-metadata"

    compatible_tables = copy.deepcopy(shared)
    compatible_tables["tables"].append(table("table-B", owner, 0x20000))
    compatible_tables["callers"][1]["table"] = "table-B"
    yield "independent-tables-compatible-domain", compatible_tables, "accepted-research-metadata"

    value = copy.deepcopy(shared)
    value["tables"][0]["operations"]["execute"] = "forge-legacy-live-stack"
    yield "mixed-legacy-drain", value, "mixed-table-family"

    value = copy.deepcopy(shared)
    value["tables"][0]["allocation_operations"]["release"] = "incompatible-heap"
    yield "mixed-release-domain", value, "incompatible-allocation-domain"

    value = copy.deepcopy(shared)
    value["tables"][0]["allocation_operations"]["grow"] = "incompatible-heap"
    yield "mixed-reallocation-domain", value, "incompatible-allocation-domain"

    value = copy.deepcopy(shared)
    value["tables"][0]["state_owner_claims"].append("another-provider")
    yield "two-state-owners", value, "competing-table-owners"

    value = copy.deepcopy(shared)
    value["tables"][0]["callbacks"][0]["admitted"] = False
    yield "unadmitted-callback", value, "callback-identity-not-admitted"

    value = copy.deepcopy(shared)
    value["tables"][0]["layout"]["pointer_bits"] = 32
    yield "wrong-table-width", value, "incompatible-table-abi"

    value = copy.deepcopy(shared)
    value["tables"][0]["layout"]["representation"] = "host-pointer-mirror"
    yield "host-pointers-as-guest-state", value, "incompatible-table-abi"

    value = copy.deepcopy(shared)
    value["instances"][0]["available_capabilities"].remove("admitted-callback")
    yield "explicit-selection-unavailable", value, "explicit-provider-capability-unavailable"

    value = copy.deepcopy(independent)
    value["instances"][1]["error_state"] = value["instances"][0]["error_state"]
    yield "independent-error-state-conflated", value, "independent-runtime-state-aliased"

    value = copy.deepcopy(independent)
    value["tables"][1]["guest_storage"] = value["tables"][0]["guest_storage"]
    yield "independent-table-storage-conflated", value, "independent-table-storage-aliased"

    value = copy.deepcopy(independent)
    value["tables"][0]["callbacks"][0]["runtime_instance"] = "runtime-B"
    yield "callback-from-wrong-instance", value, "callback-identity-not-admitted"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    records = []
    for name, value, expected in scenarios():
        actual = validate(value)
        records.append({"case": name, "input": value, "expected": expected,
                        "actual": actual, "passed": actual == expected})
    result = {"schema": "rtp2b-research-composition-v1",
              "scope": "metadata validation only; no production resolver or provider execution",
              "positive_capabilities": "hypothetical supplied model, not audited Forge capabilities",
              "layout_scope": "selected modeled AMD64 profile; not universal CRT layout proof",
              "transfer_contract_scope": "none; distinct domains cannot share owners in this model",
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "cases": records, "all_passed": all(row["passed"] for row in records)}
    output = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_text(output)
    else:
        print(output, end="")
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
