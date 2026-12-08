"""Validate bounded instruction obligations and derive their evidence accounting.

Case owners validate execution. This companion only relates their observations to
reviewed form obligations; it neither admits instructions nor executes guest code.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from manifests import field, unique_keys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASSOCIATIONS = HERE / "qualification-associations.json"
BASELINE = HERE / "qualification-baseline.json"
IDENTIFIER = re.compile(r"[a-z0-9][a-zA-Z0-9_.:/-]*\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
ADMISSION = {"recognized", "admitted", "restricted", "unsupported", "unknown"}
CLASSIFICATIONS = {"required", "non-applicable", "deferred", "unresolved"}
OUTCOMES = {"passed", "failed", "unavailable", "missing", "stale", "incompatible"}
DIMENSIONS = {"isa", "mode", "operation", "operand_form", "width", "encoding",
              "addressing", "features", "context", "preconditions", "restrictions"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_keys)


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def keys(value, expected, label):
    require(type(value) is dict and set(value) == set(expected),
            f"{label}: expected fields {sorted(expected)}; qualification status is derived")


def string(value, label):
    require(type(value) is str and value.strip(), f"{label}: expected nonempty text")
    return value


def identity(value, label):
    require(type(value) is str and IDENTIFIER.fullmatch(value), f"{label}: invalid identity")
    return value


def strings(value, label, nonempty=False):
    require(type(value) is list and (value or not nonempty), f"{label}: expected a list")
    for item in value:
        string(item, label)
    require(len(set(value)) == len(value), f"{label}: duplicate entry")
    return value


def validate_identity(value, label):
    keys(value, DIMENSIONS, label)
    for name, dimension in value.items():
        if name == "width" and type(dimension) is int:
            require(dimension > 0, f"{label}: width must be positive")
        elif name == "width" and type(dimension) is list:
            require(dimension and all(type(item) is int and item > 0 for item in dimension)
                    and len(set(dimension)) == len(dimension), f"{label}: invalid widths")
        elif type(dimension) is list:
            strings(dimension, f"{label}.{name}", nonempty=True)
        else:
            string(dimension, f"{label}.{name}")


def validate_case(name, case, configurations):
    strings(field(case, "observations", list), f"{name} observations", nonempty=True)
    string(field(case, "comparison_policy", str), f"{name} comparison policy")
    string(field(case, "scope", str), f"{name} scope")
    strings(field(case, "limitations", list), f"{name} limitations")
    for config, outcome in field(case, "configurations", dict).items():
        require(config in configurations, f"{name}: unknown configuration {config}")
        require(outcome.get("status") in OUTCOMES, f"{name}/{config}: unknown evidence outcome")
        require(outcome.get("historical_status") in OUTCOMES - {"stale"},
                f"{name}/{config}: invalid historical outcome")
        field(outcome, "provenance", dict)
        applicability = field(outcome, "source_applicability", dict)
        string(field(outcome, "reason", str), f"{name}/{config} reason")
        if outcome["status"] == "passed":
            require(outcome["historical_status"] == "passed" and outcome["provenance"],
                    f"{name}/{config}: passing evidence lacks passing historical provenance")
            require(applicability.get("status") == "unchanged",
                    f"{name}/{config}: incompatible or stale evidence presented as passing")
        if outcome["status"] == "stale":
            require(applicability.get("status") == "changed" and outcome["provenance"],
                    f"{name}/{config}: stale evidence lacks recorded provenance or source change")
        if outcome["historical_status"] == "passed":
            require(outcome["provenance"], f"{name}/{config}: historical pass lacks provenance")


def validate_contract(document, cases, configurations):
    keys(document, {"schema_version", "implementation_baseline", "provenance", "forms"}, "association document")
    require(field(document, "schema_version", int) == 1, "unsupported association schema")
    require(re.fullmatch(r"[0-9a-f]{40}", field(document, "implementation_baseline", str)),
            "invalid implementation baseline")
    provenance = field(document, "provenance", dict)
    for name in ("research", "support_inventory"):
        string(field(provenance, name, str), f"provenance {name}")
    require(configurations, "configuration catalog is empty")
    for name, config in configurations.items():
        identity(name, "configuration")
        require(config.get("role") in {"target", "reference", "supplementary"},
                f"{name}: unknown configuration role")
        require(config.get("variant") in {"baseline", "o2", "reference"},
                f"{name}: unknown execution variant")
        require((config["role"] == "target" and config["variant"] in {"baseline", "o2"})
                or (config["role"] != "target" and config["variant"] == "reference"),
                f"{name}: execution variant is incompatible with configuration role")
    for name, case in cases.items():
        validate_case(name, case, configurations)

    forms, identities, obligation_ids = set(), set(), set()
    for form in field(document, "forms", list):
        keys(form, {"id", "label", "kind", "identity", "admission", "obligations", "associations"}, "form")
        name = identity(form["id"], "form")
        require(name not in forms, f"duplicate form identity: {name}")
        forms.add(name)
        string(form["label"], f"{name} label")
        require(form["kind"] in {"instruction", "sequence", "observation"}, f"{name}: unknown claim kind")
        validate_identity(form["identity"], name)
        signature = digest({"kind": form["kind"], "identity": form["identity"]})
        require(signature not in identities, f"duplicate architectural form identity: {name}")
        identities.add(signature)
        keys(form["admission"], {"status", "basis"}, f"{name} admission")
        require(form["admission"]["status"] in ADMISSION, f"{name}: unknown admission status")
        string(form["admission"]["basis"], f"{name} admission basis")

        obligations = {}
        for obligation in field(form, "obligations", list):
            keys(obligation, {"id", "description", "observation", "classification", "justification",
                              "required_configurations"}, f"{name} obligation")
            oid = identity(obligation["id"], f"{name} obligation")
            require(oid not in obligation_ids, f"{name}: duplicate obligation identity {oid}")
            obligation_ids.add(oid)
            obligations[oid] = obligation
            string(obligation["description"], f"{name}/{oid} description")
            string(obligation["observation"], f"{name}/{oid} observation")
            classification = obligation["classification"]
            require(classification in CLASSIFICATIONS, f"{name}/{oid}: unknown classification")
            require(type(obligation["justification"]) is str, f"{name}/{oid}: invalid justification")
            if classification != "required":
                string(obligation["justification"], f"{name}/{oid}: unjustified {classification} obligation")
            required = strings(obligation["required_configurations"], f"{name}/{oid} configurations")
            require(set(required) <= configurations.keys(), f"{name}/{oid}: unknown required configuration")
            if classification == "non-applicable":
                require(not required, f"{name}/{oid}: non-applicable obligation has required configurations")

        associated = set()
        for association in field(form, "associations", list):
            keys(association, {"case", "obligations", "configurations", "comparison_policy", "scope",
                               "limitations", "required"}, f"{name} association")
            case_id = identity(association["case"], f"{name} case")
            require(case_id in cases, f"{name}: unknown case reference {case_id}")
            require(case_id not in associated, f"{name}: duplicate case association {case_id}")
            associated.add(case_id)
            require(type(association["required"]) is bool, f"{name}/{case_id}: required must be boolean")
            observed = strings(association["obligations"], f"{name}/{case_id} obligations", nonempty=True)
            require(set(observed) <= obligations.keys(), f"{name}/{case_id}: unknown obligation reference")
            case = cases[case_id]
            for oid in observed:
                obligation = obligations[oid]
                require(obligation["classification"] == "required",
                        f"{name}/{oid}: associated observation must be an enabled required obligation")
                require(obligation["observation"] in case["observations"],
                        f"{name}/{oid}: observation outside case declared scope: {case_id}")
            configs = strings(association["configurations"], f"{name}/{case_id} configurations")
            require(set(configs) <= configurations.keys(), f"{name}/{case_id}: unknown associated configuration")
            require(association["comparison_policy"] == case["comparison_policy"],
                    f"{name}/{case_id}: comparison policy differs from case owner")
            string(association["scope"], f"{name}/{case_id} evidence scope")
            strings(association["limitations"], f"{name}/{case_id} limitations", nonempty=True)


def contract_projection(document):
    """Review footprint: obligations and evidence relationships, never captured results."""
    rows = []
    for form in document["forms"]:
        # Freeze explanations too: reclassifying an effect by editing only its prose
        # must be a visible contract change, not a way around an enabled obligation.
        contract = {key: form[key] for key in ("kind", "identity", "admission", "obligations", "associations")}
        contract["obligations"] = sorted(contract["obligations"], key=lambda item: item["id"])
        contract["associations"] = sorted(contract["associations"], key=lambda item: item["case"])
        rows.append({"id": form["id"], "contract_sha256": digest(contract)})
    return sorted(rows, key=lambda item: item["id"])


def baseline_entries(baseline):
    keys(baseline, {"schema_version", "required_forms", "changes"}, "reviewed baseline")
    require(field(baseline, "schema_version", int) == 1, "unsupported qualification baseline")
    result = {}
    for row in field(baseline, "required_forms", list):
        keys(row, {"id", "contract_sha256"}, "baseline form")
        name = identity(row["id"], "baseline form")
        require(name not in result, f"duplicate baseline form {name}")
        require(type(row["contract_sha256"]) is str and DIGEST.fullmatch(row["contract_sha256"]),
                f"{name}: invalid baseline digest")
        result[name] = row["contract_sha256"]
    for row in field(baseline, "changes", list):
        keys(row, {"id", "from_sha256", "to_sha256", "reason"}, "baseline change")
        identity(row["id"], "changed form")
        for field_name in ("from_sha256", "to_sha256"):
            require(row[field_name] is None or (type(row[field_name]) is str and DIGEST.fullmatch(row[field_name])),
                    f"{row['id']}: invalid {field_name}")
        require(row["from_sha256"] != row["to_sha256"], "baseline change must change a contract")
        string(row["reason"], f"{row['id']}: contract change needs a review reason")
    return result


def check_baseline(document, baseline, previous=None):
    current = {row["id"]: row["contract_sha256"] for row in contract_projection(document)}
    required = baseline_entries(baseline)
    require(current == required,
            "reviewed qualification baseline differs: "
            f"removed {sorted(required.keys() - current.keys())}, "
            f"unlisted {sorted(current.keys() - required.keys())}, "
            f"changed {sorted(name for name in current.keys() & required.keys() if current[name] != required[name])}")
    if previous is None:
        return []
    old = baseline_entries(previous)
    changes = []
    for name in sorted(old.keys() | current.keys()):
        if old.get(name) == current.get(name):
            continue
        matches = [row for row in baseline["changes"] if row["id"] == name
                   and row["from_sha256"] == old.get(name) and row["to_sha256"] == current.get(name)]
        require(len(matches) == 1, f"{name}: baseline changed without one explicit old/new contract review record")
        changes.append(matches[0])
    return changes


def previous_baseline(ref):
    """Read the review base's baseline, never a mutable worktree substitute."""
    resolved = subprocess.run(["git", "rev-parse", "--verify", "--end-of-options", ref + "^{commit}"],
                              cwd=ROOT, text=True, capture_output=True, check=False)
    require(resolved.returncode == 0, f"qualification review base is unavailable: {ref}")
    commit = resolved.stdout.strip()
    name = BASELINE.relative_to(ROOT).as_posix()
    exists = subprocess.run(["git", "cat-file", "-e", f"{commit}:{name}"], cwd=ROOT, capture_output=True)
    if exists.returncode:
        # CPU.3b introduces this baseline. Later changes must compare the prior one.
        return None
    data = subprocess.check_output(["git", "show", f"{commit}:{name}"], cwd=ROOT)
    return json.loads(data, object_pairs_hook=unique_keys)


def missing_outcome(reason):
    return {"status": "missing", "historical_status": "missing", "provenance": {},
            "source_applicability": {"status": "unknown"}, "reason": reason}


def combine(statuses):
    """Conjunctive case/configuration accounting, with failures kept visible."""
    for status in ("failed", "incompatible", "stale", "unavailable", "missing"):
        if status in statuses:
            return status
    return "passed" if statuses else "missing"


def configuration_cell(obligation, config, associations, cases):
    relevant = [row for row in associations if obligation["id"] in row["obligations"]
                and config in row["configurations"]]
    mandatory = [row for row in relevant if row["required"]]
    evidence, required_statuses, historical = [], [], []
    for row in relevant:
        outcome = cases[row["case"]]["configurations"].get(
            config, missing_outcome("case has no evidence for this execution configuration"))
        evidence.append({"case": row["case"], "required": row["required"], **outcome})
        if row["required"]:
            required_statuses.append(outcome["status"])
            historical.append(outcome["historical_status"])
    if not mandatory:
        required_statuses.append("missing")
        historical.append("missing")
    # An additional applicable contradictory observation cannot be ignored by
    # calling the case optional. Missing optional evidence cannot fill a gap.
    for row in evidence:
        if row["status"] in {"failed", "incompatible"}:
            required_statuses.append(row["status"])
        if row["historical_status"] in {"failed", "incompatible"}:
            historical.append(row["historical_status"])
    return {"configuration": config, "status": combine(required_statuses),
            "historical_status": combine(historical), "evidence": evidence,
            "reason": "" if mandatory else "no mandatory case observes this obligation"}


def missing_dimensions(obligation, configurations):
    required = [configurations[name] for name in obligation["required_configurations"]]
    dimensions = set()
    for config in required:
        if config["role"] == "target":
            dimensions.add(config["variant"])
        elif config["role"] == "reference":
            dimensions.add("reference")
    return sorted({"baseline", "o2", "reference"} - dimensions)


def status_for(obligations, historical=False):
    key = "historical_status" if historical else "status"
    required = [row for row in obligations if row["classification"] == "required"]
    states = [cell[key] for row in required for cell in row["configurations"]]
    supplemental = [item[key] for row in required for item in row["supplemental_evidence"]]
    gaps = any(row["missing_dimensions"] for row in required)
    unresolved = any(row["classification"] in {"deferred", "unresolved"} for row in obligations)
    if any(state in {"failed", "incompatible"} for state in states + supplemental):
        return "failed"
    if "stale" in states:
        return "stale"
    if "unavailable" in states:
        return "unavailable"
    if required and states and all(state == "passed" for state in states) and not gaps and not unresolved:
        return "qualified"
    if "passed" in states:
        return "partial"
    return "unqualified" if required else "unknown"


def derive_form(form, cases, configurations):
    obligations = []
    for obligation in form["obligations"]:
        cells, supplemental = [], []
        if obligation["classification"] == "required":
            cells = [configuration_cell(obligation, config, form["associations"], cases)
                     for config in obligation["required_configurations"]]
            for association in form["associations"]:
                if obligation["id"] not in association["obligations"]:
                    continue
                for config in association["configurations"]:
                    if config not in obligation["required_configurations"]:
                        outcome = cases[association["case"]]["configurations"].get(
                            config, missing_outcome("supplementary case configuration is missing"))
                        supplemental.append({"case": association["case"], "configuration": config, **outcome})
        obligations.append({**obligation, "configurations": cells,
                            "supplemental_evidence": supplemental,
                            "missing_dimensions": missing_dimensions(obligation, configurations)
                            if obligation["classification"] == "required" else []})
    current = status_for(obligations)
    historical = status_for(obligations, historical=True)
    if form["admission"]["status"] == "unsupported":
        require(current != "qualified" and historical != "qualified",
                f"{form['id']}: unsupported form cannot be promoted as qualified")
    elif form["admission"]["status"] not in {"admitted", "restricted"}:
        if current == "qualified":
            current = "unqualified"
        if historical == "qualified":
            historical = "unqualified"
    associated_evidence = []
    for row in form["associations"]:
        case = cases[row["case"]]
        associated_evidence.append({**row, "case_scope": case["scope"],
                                    "case_limitations": case["limitations"],
                                    "outcomes": {name: case["configurations"].get(
                                        name, missing_outcome("case configuration is missing"))
                                        for name in row["configurations"]}})
    return {"id": form["id"], "label": form["label"], "kind": form["kind"], "identity": form["identity"],
            "admission": form["admission"], "status": current, "historical_status": historical,
            "obligations": obligations, "associations": associated_evidence}


def evaluate(document, cases, configurations, baseline, previous=None):
    validate_contract(document, cases, configurations)
    changes = check_baseline(document, baseline, previous)
    return {"schema": "forge.instruction-qualification.v1", "implementation_baseline": document["implementation_baseline"],
            "forms": [derive_form(form, cases, configurations) for form in document["forms"]],
            "contract_changes_requiring_review": changes, "validation_failures": [],
            "scope": "Bounded obligations only; no overall ISA certification denominator."}


def require_qualified(report, names):
    """Gate explicitly named expansions without freezing unrelated existing debt."""
    forms = {form["id"]: form for form in report["forms"]}
    failures = []
    for name in sorted(set(names)):
        if name not in forms:
            failures.append(f"required support claim is unknown: {name}")
        elif forms[name]["status"] != "qualified":
            failures.append(f"{name}: support expansion requires qualified current evidence; "
                            f"derived {forms[name]['status']}")
    report["validation_failures"].extend(failures)
    return not failures


def text_report(report):
    lines = ["Instruction qualification report", f"Mode: {report.get('mode', 'validation')}"]
    for error in report["validation_failures"]:
        lines.append(f"ERROR: {error}")
    for form in report.get("forms", []):
        lines.extend(["", f"{form['label']} [{form['id']}]",
                      f"  Kind: {form['kind']}; declared admission: {form['admission']['status']}; current: {form['status']}; "
                      f"historical: {form['historical_status']}",
                      f"  Restrictions: {form['identity']['restrictions']}"])
        for obligation in form["obligations"]:
            lines.append(f"  {obligation['id']} ({obligation['classification']}): {obligation['description']}")
            if obligation["justification"]:
                lines.append(f"    {obligation['justification']}")
            if obligation["missing_dimensions"]:
                lines.append(f"    Missing required configuration dimensions: {', '.join(obligation['missing_dimensions'])}")
            for cell in obligation["configurations"]:
                case_names = ", ".join(row["case"] for row in cell["evidence"]) or "no case"
                lines.append(f"    {cell['configuration']}: {cell['status']} "
                             f"(historical {cell['historical_status']}; {case_names})")
            for evidence in obligation["supplemental_evidence"]:
                lines.append(f"    Additional {evidence['configuration']}: {evidence['status']} "
                             f"(historical {evidence['historical_status']}; {evidence['case']})")
        for association in form["associations"]:
            lines.append(f"  Case {association['case']}: {association['scope']}")
            for limitation in association["limitations"]:
                lines.append(f"    Limit: {limitation}")
    metadata = report.get("evidence", {})
    if metadata:
        lines.extend(["", "Evidence applicability:", json.dumps(metadata, sort_keys=True, indent=2)])
    lines.extend(["", report.get("scope", "Structural validation did not complete.")])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--associations", type=Path, default=ASSOCIATIONS)
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    parser.add_argument("--base-ref", default=os.environ.get("FORGE_STYLE_BASE"),
                        help="compare against the reviewed baseline at this Git revision")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--target", default="HEAD", help="source applicability revision for full evidence validation")
    parser.add_argument("--structural-only", action="store_true",
                        help="validate associations without claiming that historical evidence was validated")
    parser.add_argument("--require-qualified", action="append", default=[], metavar="FORM_ID",
                        help="fail unless this explicitly named support expansion has qualified current evidence")
    args = parser.parse_args()
    try:
        from qualification_evidence import CONFIGURATIONS, load_cases, load_catalog
        cases, metadata = load_catalog() if args.structural_only else load_cases(args.target)
        previous = previous_baseline(args.base_ref) if args.base_ref else None
        report = evaluate(read_json(args.associations), cases, CONFIGURATIONS, read_json(args.baseline), previous)
        report.update(mode="structural-only" if args.structural_only else "historical-and-current", evidence=metadata)
        result = 0 if require_qualified(report, args.require_qualified) else 1
        if not args.structural_only and metadata.get("incomplete"):
            result = 2
    except (ValueError, OSError, KeyError, TypeError) as error:
        report = {"schema": "forge.instruction-qualification.v1", "validation_failures": [str(error)], "forms": []}
        result = 1
    print(json.dumps(report, indent=2) if args.format == "json" else text_report(report))
    return result


if __name__ == "__main__":
    sys.exit(main())
