"""Keep original 54-name authority, including its frozen controls, in H."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from lab import GO, ROOT, HERE, module, current, save

H = Path(os.environ["H"]).resolve()
POLICY = HERE.parent.relative_to(ROOT) / "junit-policy"
PIN = "00e7906d8ec7bc1a27661a16a4cc4ddbbdb7e6ec"


def replay(tmp):
    current.same(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=H).decode().strip(), PIN)
    subprocess.run(["git", "diff", "--exit-code", "HEAD"], cwd=H, check=True)
    subprocess.run(["make", "--no-print-directory", "tools-ctest-junit"], check=True, cwd=H)
    old = H / "build/tools/bin/ctest-junit"
    command = module(tmp / "r2")
    selections = H / "tools/ctest-junit/selections.json"
    current.same(len(json.loads(selections.read_bytes())["native"]), 54)
    shutil.copy(selections, command)
    candidate = tmp / "frozen"
    subprocess.run(["go", "build", *GO, "-o", candidate, "."], cwd=command, check=True)
    results = dict(pin=PIN, selection=current.digest(selections.read_bytes()))
    for name, binary in (("original", old), ("candidate", candidate)):
        for script in ("compare", "mutations") if name == "original" else ("compare",):
            record = tmp / (name + "-" + script + ".json")
            inventory = tmp / (name + "-" + script + "-inventory.json")
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    POLICY / (script + ".py"),
                    "--binary",
                    binary,
                    "--record",
                    record,
                    "--inventory-record",
                    inventory,
                ],
                cwd=H,
                check=True,
            )
            main = json.loads(record.read_bytes())
            ledger = json.loads(inventory.read_bytes())
            if script == "compare":
                results[name] = dict(
                    binary=current.digest(binary.read_bytes()),
                    prior=main["prior"],
                    additional=len(main["controls"]),
                    frozen=len(main["frozen"]),
                    retained=len(main["a1_cpu2"]),
                    inventory=len(ledger["inventory_and_precedence"]),
                    lazy=len(ledger["lazy"]),
                    comparison=current.digest(record.read_bytes()),
                )
                current.same(ledger["candidate_binary_sha256"], results[name]["binary"])
                current.same(
                    [
                        len(main["frozen"]),
                        len(main["controls"]),
                        len(main["a1_cpu2"]),
                        len(ledger["inventory_and_precedence"]),
                        len(ledger["lazy"]),
                    ],
                    [53, 87, 3, 34, 14],
                )
                current.same(main["prior"]["rejected_comparator_mutants"], 12)
            else:
                current.same([len(main), len(ledger)], [15, 2])
                results["compiled_policy"] = main
                results["compiled_inventory"] = ledger
    current.same(results["candidate"]["comparison"], results["original"]["comparison"])
    save("historical", results)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        replay(Path(d))
