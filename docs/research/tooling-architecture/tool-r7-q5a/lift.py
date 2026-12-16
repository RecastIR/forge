"""The lift authority gives ordered subtests and a multiset of operations per method."""
from collections import Counter

from obligations import anchor, functions, logical, static_contract
from origins import INT, check, imports

DRIVER = "parent:" + INT + "test_functions.py"
ORACLE = "parent:" + INT + "lift-inventory.json"


def reconcile(w, folder, preset):
    with imports(folder / "parent"):
        import lift_inventory as owner
        cases = owner.inventory()
        source = dict(functions(folder / "parent" / INT / "test_functions.py", ["Lift", "WritableCode"]))
        check(sorted(source) == list(owner.selection(cases, "lift")), "lift method discovery")
        totals = Counter()
        for name in owner.GROUPS:
            lane = preset + "/" + name
            rows = owner.selection(cases, name)
            records = [["selected", name, list(rows)]]
            fixture = {}
            if name == "lift_writable_code":
                fixture = {"forge inspect": 1}
                w.add(lane, "class-setup", "WritableCode", DRIVER + ":1261", want=logical(fixture))
                w.add(lane, "lift-token", "forge inspect", ORACLE, variant="0", reviewed=True,
                      inputs=dict(direct=True, minimum=False), want=logical(dict(counted=True)))
                totals["direct"] += 1
            for key, case in rows.items():
                node = source[key]
                method = w.add(lane, "lift-method", key, anchor(DRIVER, node), inputs=static_contract(node))
                w.add(lane, "setup", key, DRIVER, parent=method, want=logical({"cleanup": "armed"}))
                totals["cases"] += 1
                for label in case["subtests"]:
                    w.add(lane, "lift-subtest", label, ORACLE, parent=method, reviewed=True)
                    totals["subtests"] += 1

                # Tokens index multiplicity within an operation. The owner records
                # no cross-operation sequence. Do not invent acquisition times.
                multiset = {}
                for operation, count in case["operations"].items():
                    direct = operation != "validate_writable_target_failure"
                    multiset[operation] = dict(ordinals=list(range(count)), direct=direct,
                                               minimum=operation == "llvm-objdump")
                    totals["direct" if direct else "in_process"] += count
                inventory = w.add(lane, "lift-operations", key, ORACLE, parent=method, inputs=multiset,
                                  want=logical(case["operations"]), reviewed=True)
                for operation, item in multiset.items():
                    for ordinal in item["ordinals"]:
                        w.add(lane, "lift-token", operation, ORACLE, parent=inventory, variant=str(ordinal),
                              inputs=dict(direct=item["direct"], minimum=item["minimum"]),
                              want=logical(dict(counted=True)), reviewed=True)
                w.add(lane, "teardown", key, DRIVER, parent=method, want=logical({"workspace_removed": True}))
                records.append(["passed", key, case["subtests"], case["operations"]])
            records.append(["complete", name, fixture])
            owner.validate_records(name, records)
        check(totals == {"cases": 27, "subtests": 244, "direct": 528, "in_process": 29}, totals)
        w.tallies[preset + "/lift"] = dict(totals)
