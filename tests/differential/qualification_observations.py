"""Compare reviewed ordinary observation identities with their existing owners.

This reads case definitions; it owns no inputs, expectations, runner or execution
evidence. Source-file scopes are explicit and conservative, not dependency
inference. Frozen contract versions and baseline transitions remain review data.
"""

import json
from pathlib import Path
import sys

from manifests import load_catalog

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs/research"))
from evidence_revisions import sha256


def value_digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def owner_identities(contract, root=None):
    """Hash the selected case-owned entries without copying their contents."""
    return owner_identities_many((contract,), root)[0]


def owner_identities_many(contracts, root=None):
    """Read shared owner facts once within this operation, then discard them.

    Reuse is limited to source hashes and case-owned definitions. No validation
    outcome, evidence receipt, source revision or required configuration is
    cached. A new invocation reads again, including after a failed validation,
    missing source, dirty edit, changed contract or changed comparison policy.
    """
    root = root or ROOT
    contracts = tuple(contracts)
    ordinary = [row for row in contracts if not row["case"].startswith("managed/")]
    managed = [row for row in contracts if row["case"].startswith("managed/")]
    paths = {path for row in contracts for path in row["sources"]}
    managed_path = "tests/integration/memory_events.py"
    if managed:
        paths.add(managed_path)
    sources = {}
    for path in sorted(paths):
        source = root / path
        sources[path] = sha256(source.read_bytes()) if source.is_file() else None

    manifests, definitions, managed_definitions = {}, {}, {}
    if ordinary:
        from differential import case_definitions

        catalog = load_catalog(root / "tests/differential")
        manifests = {row.case["id"]: row for row in catalog}
        definitions = {path: case_definitions(catalog, root / path)
                       for path in sorted({row["definition"]["path"] for row in ordinary})}
    if managed:
        from qualification_evidence import managed_owner

        owner = managed_owner()
        managed_definitions = {case: owner.definition(case.removeprefix("managed/"))
                               for case in sorted({row["case"] for row in managed})}

    result = []
    for contract in contracts:
        selected = {path: sources[path] for path in contract["sources"]}
        configurations = contract["definition"]["configurations"]
        if contract["case"].startswith("managed/"):
            definition = managed_definitions[contract["case"]]
            result.append({
                "sources": selected,
                "manifest": {"path": managed_path, "sha256": sources[managed_path]}
                if sources[managed_path] is not None else None,
                "definitions": {config: value_digest({"profile": config, "definition": definition})
                                for config in configurations},
                "inputs_sha256": value_digest(definition),
            })
        else:
            fixture = contract["case"].removeprefix("differential/")
            manifest = manifests.get(fixture)
            defined = definitions[contract["definition"]["path"]]
            result.append({
                "sources": selected,
                "manifest": None if manifest is None else {
                    "path": "tests/differential/" + manifest.path, "sha256": manifest.sha256},
                "definitions": {build: value_digest(defined[fixture, build])
                                if (fixture, build) in defined else None for build in configurations},
                "inputs_sha256": value_digest(manifest.case["args"]) if manifest else None,
            })
    return result


def managed_identities(contract, root=None):
    """Bind the existing managed integration owner and symbolic case matrix."""
    return owner_identities(contract, root)


def assess(contract, case, root=None):
    """A fresh execution does not approve changed observation semantics."""
    return _assess_identities(contract, case, owner_identities(contract, root))


def assess_many(contracts, cases, root=None):
    contracts = tuple(contracts)
    identities = owner_identities_many(contracts, root)
    return {contract["id"]: _assess_identities(contract, cases[contract["case"]], current)
            for contract, current in zip(contracts, identities)}


def _assess_identities(contract, case, current):
    changes = []

    def compare(name, reviewed, actual):
        if reviewed != actual:
            changes.append({"identity": name, "reviewed": reviewed, "current": actual})

    for path, reviewed in sorted(contract["sources"].items()):
        compare("source:" + path, reviewed, current["sources"][path])
    compare("manifest", contract["manifest"], current["manifest"])
    for build, reviewed in sorted(contract["definition"]["configurations"].items()):
        compare("definition:" + build, reviewed, current["definitions"][build])
    compare("inputs", contract["inputs_sha256"], current["inputs_sha256"])
    compare("semantics:observations", contract["observations"], case["observations"])
    compare("semantics:comparison_policy", contract["comparison_policy"], case["comparison_policy"])
    return {
        "id": contract["id"], "case": contract["case"], "contract_sha256": value_digest(contract),
        "status": "changed" if changes else "unchanged", "changed_identities": changes,
        "scope": contract["scope"], "limitations": contract["limitations"],
        "reason": ("Reviewed observation identities changed; explicit contract reassessment is required. "
                   "This is not an instruction correctness finding." if changes else
                   "Reviewed observation identities still apply; execution evidence is assessed separately."),
    }


def applicable_outcome(outcome, applicability):
    """Keep execution, observation applicability and derived status separate."""
    if applicability is None:
        return outcome
    result = {**outcome, "observation_contract_applicability": applicability}
    if applicability["status"] != "unchanged":
        result.update(execution_status=outcome["status"],
                      execution_historical_status=outcome["historical_status"])
        if outcome["status"] not in {"failed", "incompatible"}:
            result["status"] = "stale"
        # Fresh scalar success for changed code cannot be reinterpreted as an
        # observation under the old contract, even in the historical column.
        if outcome["historical_status"] == "passed":
            result["historical_status"] = "missing"
        result["reason"] = outcome["reason"] + " " + applicability["reason"]
    return result
