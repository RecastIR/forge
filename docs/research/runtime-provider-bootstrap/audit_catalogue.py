#!/usr/bin/env python3
"""Reproduce RTP.1's catalogue inventory, without inferring semantic support."""

import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess


def main():
    root = Path(__file__).resolve().parents[3]
    catalogue = root / "runtime/include/forge/service_signature.h"
    inventory = root / "docs/research/wine8-msvcrt-bindings.tsv"
    source = catalogue.read_text()
    declarations = {}
    for match in re.finditer(r"inline constexpr auto (\w+)\s*=(.*?);", source, re.S):
        identity = re.search(r'"([^"\n]+\.dll)"\s*,\s*"([^"\n]+)"', match[2])
        if identity:
            declarations[match[1]] = tuple(identity.groups())
    array = re.search(r"ServiceBinding services\[\]\s*=\s*\{(.*?)\};", source, re.S)
    if array is None:
        raise RuntimeError("Service catalogue layout changed; review the inventory parser")
    names = re.findall(r"\b\w+\b", array[1])
    bindings = {declarations[name] for name in names}
    if len(bindings) != len(names):
        raise RuntimeError("Repeated binding identity; review rather than silently deduplicating")
    with inventory.open() as stream:
        imports = [row for row in csv.DictReader(stream, delimiter="\t")
                   if row["binding"] == "direct"]
    matches = sorted(row["module"] + "!" + row["symbol"] for row in imports
                     if (row["module"], row["symbol"]) in bindings)
    result = {
        "tree_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
        "catalogue_sha256": hashlib.sha256(catalogue.read_bytes()).hexdigest(),
        "wine_inventory_sha256": hashlib.sha256(inventory.read_bytes()).hexdigest(),
        "function_bindings": len(bindings),
        "by_library": {library: sum(pair[0] == library for pair in bindings)
                       for library in sorted({pair[0] for pair in bindings})},
        "ordinary_wine_imports": len(imports),
        "matching_names": matches,
        "matching_count": len(matches),
        "unmatched_count": len(imports) - len(matches),
        "qualification": "Name intersection only; no ABI or behavior qualification",
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
