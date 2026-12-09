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
    if contract["case"].startswith("managed/"):
        return managed_identities(contract, root)
    from differential import case_definitions

    root = root or ROOT
    suite = root / "tests/differential"
    catalog = load_catalog(suite)
    definitions = case_definitions(catalog, root / contract["definition"]["path"])
    fixture = contract["case"].removeprefix("differential/")
    manifest = next((row for row in catalog if row.case["id"] == fixture), None)
    sources = {}
    for path in contract["sources"]:
        source = root / path
        sources[path] = sha256(source.read_bytes()) if source.is_file() else None
    return {
        "sources": sources,
        "manifest": None if manifest is None else {
            "path": "tests/differential/" + manifest.path, "sha256": manifest.sha256},
        "definitions": {build: value_digest(definitions[fixture, build])
                        if (fixture, build) in definitions else None
                        for build in contract["definition"]["configurations"]},
        "inputs_sha256": value_digest(manifest.case["args"]) if manifest else None,
    }


def managed_identities(contract, root=None):
    """Bind the existing managed integration owner and symbolic case matrix."""
    from qualification_evidence import managed_owner

    root = root or ROOT
    owner = managed_owner()
    name = contract["case"].removeprefix("managed/")
    path = "tests/integration/memory_events.py"
    source = root / path
    definition = owner.definition(name)
    return {
        "sources": {name: sha256((root / name).read_bytes()) if (root / name).is_file() else None
                    for name in contract["sources"]},
        "manifest": {"path": path, "sha256": sha256(source.read_bytes())} if source.is_file() else None,
        "definitions": {config: value_digest({"profile": config, "definition": definition})
                        for config in contract["definition"]["configurations"]},
        "inputs_sha256": value_digest(definition),
    }


def assess(contract, case, root=None):
    """A fresh execution does not approve changed observation semantics."""
    current = owner_identities(contract, root)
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
