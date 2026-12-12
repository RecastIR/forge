"""Build one faulty candidate at a time through disposable Go source overlays."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from xml.etree import ElementTree as ET

from compare import ROOT, REPLAY, compare_frozen, reader, synthetic
from controls import lift_controls, policy_controls
from inventory_controls import GROUPS, reject_inventory_mutant

# label, case, file, unique original source, replacement. Never touch the checkout.
EDITS = [
    ("release_filter", "release_regex", "main", "opts.required = releaseRequired", "opts.required = nativeRequired"),
    ("duplicate_pass", "duplicate_mandatory", "policy", "len(positions) != 1", "len(positions) == 0"),
    ("status_ignored", "unexpected_status", "policy", 'status != "run"', 'status == "notrun"'),
    ("ignore_error", "error_marker", "policy", "case t.Error:", "case false:"),
    ("boolean_to_number", "ci5_complete_native", "policy", "r.status, r.failure,", "r.status, 0,"),
    ("missing_order", "native_compound", "policy", "return missing, nil", "slices.Reverse(missing); return missing, nil"),
    ("release_truncation", "release_native_system-out", "policy",
     "slices.Contains(nativeRequired, name)", "slices.Contains(releaseRequired, name)"),
    ("ignore_stderr", "truncated_system-err", "policy", "stream = t.SystemErr", "stream = nil"),
    ("first_present", "overwrite_system-out_last", "policy",
     "selected[name] = *stream", "if _, ok := selected[name]; !ok { selected[name] = *stream }"),
    ("anonymous_pass", "native_anonymous", "policy", "if !ok && missing == nil", "if !ok && missing != nil"),
    ("wrong_occurrence", "missing_name", "policy", "attribute\", i)", "attribute\", i+1)"),
    ("weak_oracle", "lift_independent_oracle_omitted", "lift", "got[key] != n",
     'key != "recovery_contract" && got[key] != n'),
    ("exact_disassembly", "lift_disassembly_above_minimum", "lift", "observed >= minimum", "observed == minimum"),
    ("coerced_completion", "lift_strict_true", "lift", 'if n == "-0" {', 'if n == "true" {n="1"}; if n == "-0" {'),
    ("omitted_completion", "lift_completion_removed", "lift", "index != len(cases)+2", "index < len(cases)+1"),
]


def build(work, source, before, after):
    path = ROOT / "tools/ctest-junit" / (source + ".go")
    text = path.read_text()
    if text.count(before) != 1:
        raise ValueError(f"stale or ambiguous mutation {before}")
    override = work / "override.go"
    override.write_text(text.replace(before, after))
    overlay = work / "overlay.json"
    overlay.write_text(json.dumps({"Replace": {str(path): str(override)}}))
    candidate = work / "mutant"
    subprocess.run(["go", "build", "-mod=readonly", "-overlay", overlay, "-o", candidate, "./ctest-junit"],
                   cwd=ROOT / "tools", check=True)
    return candidate


def challenge(work, binary):
    cases = {item["id"]: item for item in REPLAY.MANIFEST["cases"]}
    results, inventory_results = [], []
    with reader.frozen_sources(work / "pinned") as (owner, producer):
        REPLAY.native_oracles, REPLAY.host_evidence = owner, producer
        inputs = REPLAY.MANIFEST["inputs"]
        native = ET.fromstring(REPLAY.source_bytes(inputs["ci5_dev"]))
        release = ET.fromstring(REPLAY.source_bytes(inputs["release"]))
        extras = {c.name: c for c in policy_controls(native, release)}
        extras.update((c.name, c) for c in lift_controls(native) if c.strict)
        for label, name, *edit in EDITS:
            folder = work / label
            folder.mkdir()
            if name in cases:
                def check(executable):
                    return compare_frozen(executable, cases[name], folder)
            else:
                (folder / "inventory.json").write_bytes(REPLAY.source_bytes(inputs["ci5_inventory"]))

                def check(executable):
                    return synthetic(executable, extras[name], folder, owner, producer)

            check(binary)
            mutant = build(folder, *edit)
            try:
                check(mutant)
            except ValueError as error:
                if not str(error).startswith("value"):
                    raise
                results.append({"mutation": label, "control": name, "outcome": "rejected",
                                "difference": str(error).splitlines()[0].split(":", 1)[0]})
            else:
                raise ValueError(f"surviving candidate mutation {label}")
        raw = REPLAY.source_bytes(inputs["ci5_dev"])
        for label, replacement, missing in (
            ("skip_inventory_failure", "return missing, nil", ()),
            ("fabricate_missing_oracles", "missing = append(missing, name); continue", GROUPS),
        ):
            folder = work / label
            folder.mkdir()
            mutant = build(folder, "policy", 'return nil, &policyError{"lift_inventory", err.Error()}', replacement)
            inventory_results.append({"mutation": label, **reject_inventory_mutant(binary, mutant, folder,
                                                                                     raw, missing)})
    return results, inventory_results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--record", type=Path)
    parser.add_argument("--inventory-record", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="policy-mutants-") as temp:
        results, inventory = challenge(Path(temp), args.binary.resolve())
    if args.record:
        args.record.write_text(json.dumps(results, indent=2) + "\n")
    print(f"Rejected {len(results)} compiled policy mutants")
    if args.inventory_record:
        args.inventory_record.write_text(json.dumps(inventory, indent=2) + "\n")
    print(f"Rejected {len(inventory)} additional compiled inventory mutants in both modes")
