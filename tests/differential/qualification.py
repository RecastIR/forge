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
    for outcome in case.get("owner_outcomes", []):
        require(outcome.get("status") in {"failed", "incompatible", "unavailable"},
                f"{name}: broader owner evidence cannot assert positive qualification")
        affected = strings(field(outcome, "configurations", list), f"{name} owner configurations", nonempty=True)
        require(set(affected) <= configurations.keys(), f"{name}: unknown broader owner configuration")
        string(field(outcome, "scope", str), f"{name} owner outcome scope")
        string(field(outcome, "reason", str), f"{name} owner outcome reason")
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
    version = field(document, "schema_version", int)
    require(version in {1, 2}, "unsupported association schema")
    fields = {"schema_version", "implementation_baseline", "provenance", "forms"}
    keys(document, fields | ({"observation_contracts"} if version == 2 else set()), "association document")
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
    observation_contracts = validate_observation_contracts(document, cases)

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
            fields = {"case", "obligations", "configurations", "comparison_policy", "scope", "limitations", "required"}
            case_name = str(association.get("case", ""))
            ordinary = case_name.startswith("differential/")
            managed = case_name.startswith("managed/")
            reviewed_case = ordinary or managed
            keys(association, fields | ({"observation_contract"} if reviewed_case else set()), f"{name} association")
            case_id = identity(association["case"], f"{name} case")
            require(case_id in cases, f"{name}: unknown case reference {case_id}")
            require(case_id not in associated, f"{name}: duplicate case association {case_id}")
            associated.add(case_id)
            require(type(association["required"]) is bool, f"{name}/{case_id}: required must be boolean")
            observed = strings(association["obligations"], f"{name}/{case_id} obligations", nonempty=True)
            require(set(observed) <= obligations.keys(), f"{name}/{case_id}: unknown obligation reference")
            case = cases[case_id]
            if reviewed_case:
                reviewed = association["observation_contract"]
                require(reviewed in observation_contracts and observation_contracts[reviewed]["case"] == case_id,
                        f"{name}/{case_id}: missing or incompatible reviewed observation contract")
            for oid in observed:
                obligation = obligations[oid]
                require(obligation["classification"] == "required",
                        f"{name}/{oid}: associated observation must be an enabled required obligation")
                require(obligation["observation"] in case["observations"],
                        f"{name}/{oid}: observation outside case declared scope: {case_id}")
            configs = strings(association["configurations"], f"{name}/{case_id} configurations")
            require(set(configs) <= configurations.keys(), f"{name}/{case_id}: unknown associated configuration")
            if ordinary:
                defined = observation_contracts[association["observation_contract"]]["definition"]["configurations"]
                require(all(config.startswith("differential-") and config.split("-")[1] in defined for config in configs),
                        f"{name}/{case_id}: observation contract does not bind all associated build configurations")
            if managed:
                defined = observation_contracts[association["observation_contract"]]["definition"]["configurations"]
                require(all((config == "managed-contract-reference" and "reference" in defined)
                            or (config.startswith("managed-") and config.split("-")[1] in defined)
                            for config in configs),
                        f"{name}/{case_id}: observation contract does not bind all managed configurations")
            require(association["comparison_policy"] == case["comparison_policy"],
                    f"{name}/{case_id}: comparison policy differs from case owner")
            string(association["scope"], f"{name}/{case_id} evidence scope")
            strings(association["limitations"], f"{name}/{case_id} limitations", nonempty=True)


def contract_path(value, label):
    string(value, label)
    require(not Path(value).is_absolute() and ".." not in Path(value).parts
            and Path(value).as_posix() == value, f"{label}: invalid repository path")


def contract_digest(value, label):
    require(type(value) is str and DIGEST.fullmatch(value), f"{label}: invalid SHA-256 identity")


def validate_observation_contracts(document, cases):
    """Validate review data, never interpret a current digest as approval."""
    records = {}
    for row in document.get("observation_contracts", []):
        keys(row, {"id", "case", "sources", "manifest", "definition", "inputs_sha256", "observations",
                   "comparison_policy", "scope", "limitations", "source_scope"}, "observation contract")
        name = identity(row["id"], "observation contract")
        require(name not in records, f"duplicate observation contract: {name}")
        records[name] = row
        require(row["case"] in cases and row["case"].startswith(("differential/", "managed/")),
                f"{name}: unknown reviewed observation case")
        managed = row["case"].startswith("managed/")
        strings(row["observations"], f"{name} observations", nonempty=True)
        strings(row["limitations"], f"{name} limitations", nonempty=True)
        for key in ("comparison_policy", "scope", "source_scope"):
            string(row[key], f"{name} {key}")
        sources = field(row, "sources", dict)
        require(sources, f"{name}: empty observation source scope")
        for path, value in sources.items():
            contract_path(path, f"{name} source")
            contract_digest(value, f"{name}/{path}")
        keys(row["manifest"], {"path", "sha256"}, f"{name} manifest")
        contract_path(row["manifest"]["path"], f"{name} manifest")
        contract_digest(row["manifest"]["sha256"], f"{name} manifest")
        keys(row["definition"], {"path", "configurations"}, f"{name} definition")
        owner = "tests/integration/memory_events.py" if managed else "tests/differential/cases.json"
        require(row["definition"]["path"] == owner,
                f"{name}: observation definition must retain its existing owner")
        defined = field(row["definition"], "configurations", dict)
        allowed = {"dev", "sanitize", "reference"} if managed else {"debug", "release"}
        require(defined and set(defined) <= allowed, f"{name}: invalid definition configurations")
        for config, value in defined.items():
            contract_digest(value, f"{name} definition/{config}")
        contract_digest(row["inputs_sha256"], f"{name} inputs")
    return records


def contract_projection(document):
    """Review footprint: obligations and evidence relationships, never captured results."""
    rows = []
    reviewed = {row["id"]: row for row in document.get("observation_contracts", [])}
    for form in document["forms"]:
        # Freeze explanations too: reclassifying an effect by editing only its prose
        # must be a visible contract change, not a way around an enabled obligation.
        contract = {key: form[key] for key in ("kind", "identity", "admission", "obligations", "associations")}
        contract["obligations"] = sorted(contract["obligations"], key=lambda item: item["id"])
        contract["associations"] = sorted(contract["associations"], key=lambda item: item["case"])
        selected = sorted({row["observation_contract"] for row in contract["associations"]
                           if "observation_contract" in row})
        if selected:
            contract["observation_contracts"] = [reviewed[name] for name in selected]
        rows.append({"id": form["id"], "contract_sha256": digest(contract)})
    return sorted(rows, key=lambda item: item["id"])


def observation_projection(document):
    active = {row["observation_contract"] for form in document["forms"] for row in form["associations"]
              if "observation_contract" in row}
    return sorted([{"id": row["id"], "case": row["case"], "contract_sha256": digest(row),
                    "active": row["id"] in active} for row in document.get("observation_contracts", [])],
                  key=lambda row: row["id"])


def baseline_entries(baseline):
    version = field(baseline, "schema_version", int)
    require(version in {1, 2}, "unsupported qualification baseline")
    fields = {"schema_version", "required_forms", "changes"}
    keys(baseline, fields | ({"observation_contracts", "observation_changes"} if version == 2 else set()),
         "reviewed baseline")
    observation_baseline(baseline)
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


def observation_baseline(baseline):
    records, active = {}, {}
    for row in baseline.get("observation_contracts", []):
        keys(row, {"id", "case", "contract_sha256", "active"}, "baseline observation contract")
        name = identity(row["id"], "baseline observation contract")
        identity(row["case"], f"{name} case")
        require(name not in records, f"duplicate baseline observation contract: {name}")
        contract_digest(row["contract_sha256"], name)
        require(type(row["active"]) is bool, f"{name}: active must be boolean")
        records[name] = row
        if row["active"]:
            require(row["case"] not in active, f"{row['case']}: multiple active observation contracts")
            active[row["case"]] = row
    for row in baseline.get("observation_changes", []):
        keys(row, {"case", "from_id", "from_sha256", "to_id", "to_sha256", "reason"},
             "observation contract review transition")
        identity(row["case"], "observation transition case")
        for side in ("from", "to"):
            name, value = row[side + "_id"], row[side + "_sha256"]
            require((name is None) == (value is None), "incomplete observation transition identity")
            if name is not None:
                identity(name, "observation transition")
                contract_digest(value, name)
        require(row["from_id"] != row["to_id"], "observation update must retain the previous immutable version")
        string(row["reason"], "observation change needs a review reason")
    return records, active


def check_observation_baseline(document, baseline, previous):
    required = baseline.get("observation_contracts", [])
    require(observation_projection(document) == required,
            "reviewed observation baseline differs from retained contracts or active associations")
    current, active = observation_baseline(baseline)
    old, old_active = observation_baseline(previous or {})
    for name, row in old.items():
        require(name in current and all(current[name][key] == row[key]
                                       for key in ("case", "contract_sha256")),
                f"{name}: previous reviewed observation contract must be retained unchanged")
    if previous is None:
        return []
    changes = []
    for case_id in sorted(active.keys() | old_active.keys()):
        before, after = old_active.get(case_id, {}), active.get(case_id, {})
        if before.get("id") == after.get("id"):
            continue
        matches = [row for row in baseline.get("observation_changes", []) if row["case"] == case_id
                   and row["from_id"] == before.get("id") and row["from_sha256"] == before.get("contract_sha256")
                   and row["to_id"] == after.get("id") and row["to_sha256"] == after.get("contract_sha256")]
        require(len(matches) == 1,
                f"{case_id}: observation contract changed without one explicit old/new contract review record")
        changes.append(matches[0])
    return changes


def check_baseline(document, baseline, previous=None):
    current = {row["id"]: row["contract_sha256"] for row in contract_projection(document)}
    required = baseline_entries(baseline)
    observation_changes = check_observation_baseline(document, baseline, previous)
    require(current == required,
            "reviewed qualification baseline differs: "
            f"removed {sorted(required.keys() - current.keys())}, "
            f"unlisted {sorted(current.keys() - required.keys())}, "
            f"changed {sorted(name for name in current.keys() & required.keys() if current[name] != required[name])}")
    if previous is None:
        return observation_changes
    old = baseline_entries(previous)
    changes = []
    for name in sorted(old.keys() | current.keys()):
        if old.get(name) == current.get(name):
            continue
        matches = [row for row in baseline["changes"] if row["id"] == name
                   and row["from_sha256"] == old.get(name) and row["to_sha256"] == current.get(name)]
        require(len(matches) == 1, f"{name}: baseline changed without one explicit old/new contract review record")
        changes.append(matches[0])
    return changes + observation_changes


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


def associated_outcome(association, case, config, observation_contracts):
    from qualification_observations import applicable_outcome

    outcome = case["configurations"].get(config, missing_outcome("case has no evidence for this execution configuration"))
    reviewed = observation_contracts.get(association.get("observation_contract"))
    return applicable_outcome(outcome, reviewed)


def configuration_cell(obligation, config, associations, cases, observation_contracts):
    relevant = [row for row in associations if obligation["id"] in row["obligations"]
                and config in row["configurations"]]
    mandatory = [row for row in relevant if row["required"]]
    evidence, required_statuses, historical = [], [], []
    for row in relevant:
        outcome = associated_outcome(row, cases[row["case"]], config, observation_contracts)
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


def derive_form(form, cases, configurations, observation_contracts):
    obligations = []
    for obligation in form["obligations"]:
        cells, supplemental = [], []
        if obligation["classification"] == "required":
            cells = [configuration_cell(obligation, config, form["associations"], cases, observation_contracts)
                     for config in obligation["required_configurations"]]
            for association in form["associations"]:
                if obligation["id"] not in association["obligations"]:
                    continue
                for config in association["configurations"]:
                    if config not in obligation["required_configurations"]:
                        outcome = associated_outcome(association, cases[association["case"]], config, observation_contracts)
                        supplemental.append({"case": association["case"], "configuration": config, **outcome})
        obligations.append({**obligation, "configurations": cells,
                            "supplemental_evidence": supplemental,
                            "missing_dimensions": missing_dimensions(obligation, configurations)
                            if obligation["classification"] == "required" else []})
    current = status_for(obligations)
    historical = status_for(obligations, historical=True)
    owner_outcomes = [outcome for row in form["associations"]
                      for outcome in cases[row["case"]].get("owner_outcomes", [])
                      if set(outcome["configurations"]) & set(row["configurations"])]
    if any(row["status"] in {"failed", "incompatible"} for row in owner_outcomes):
        current = "failed"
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
                                    "owner_outcomes": [outcome for outcome in case.get("owner_outcomes", [])
                                                       if set(outcome["configurations"]) & set(row["configurations"])],
                                    "outcomes": {name: associated_outcome(row, case, name, observation_contracts)
                                        for name in row["configurations"]}})
    return {"id": form["id"], "label": form["label"], "kind": form["kind"], "identity": form["identity"],
            "admission": form["admission"], "status": current, "historical_status": historical,
            "obligations": obligations, "associations": associated_evidence}


def evaluate(document, cases, configurations, baseline, previous=None):
    from qualification_observations import assess

    validate_contract(document, cases, configurations)
    changes = check_baseline(document, baseline, previous)
    active = {row["observation_contract"] for form in document["forms"] for row in form["associations"]
              if "observation_contract" in row}
    observation_contracts = {row["id"]: assess(row, cases[row["case"]])
                             for row in document.get("observation_contracts", []) if row["id"] in active}
    return {"schema": "forge.instruction-qualification.v1", "implementation_baseline": document["implementation_baseline"],
            "forms": [derive_form(form, cases, configurations, observation_contracts) for form in document["forms"]],
            "observation_contracts": list(observation_contracts.values()),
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
            for outcome in association["owner_outcomes"]:
                lines.append(f"    Owner outcome: {json.dumps(outcome, sort_keys=True)}")
            for limitation in association["limitations"]:
                lines.append(f"    Limit: {limitation}")
    metadata = report.get("evidence", {})
    for reviewed in report.get("observation_contracts", []):
        lines.extend(["", f"Observation contract {reviewed['id']}: {reviewed['status']}",
                      f"  {reviewed['reason']}"])
        for change in reviewed["changed_identities"]:
            lines.append(f"  Changed {change['identity']}: {json.dumps(change, sort_keys=True)}")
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
    parser.add_argument("--independent-inputs", type=Path,
                        help="prepared pilot inputs for fresh CPU.3c captures; historical receipts are not imported")
    parser.add_argument("--independent-receipt", type=Path, action="append", default=[],
                        help="actual independent capture; repeat for distinct target/reference producers")
    parser.add_argument("--require-independent-contract", choices=("v3",),
                        help="require the current producer-bound contract for fresh hosted CPU evidence")
    parser.add_argument("--memory-event-receipt", type=Path, action="append", default=[],
                        help="raw guest_process owner capture; repeat for Dev and Sanitize")
    parser.add_argument("--require-memory-event-hosted", action="store_true",
                        help="bind managed captures to their existing native CTest/producer evidence")
    parser.add_argument("--require-qualified", action="append", default=[], metavar="FORM_ID",
                        help="fail unless this explicitly named support expansion has qualified current evidence")
    args = parser.parse_args()
    try:
        from qualification_evidence import (CONFIGURATIONS, MissingEvidence, load_cases, load_catalog,
                                            load_independent_cases, load_memory_cases)
        require(not args.independent_receipt or args.independent_inputs,
                "independent receipts require validated input provenance")
        require(not (args.structural_only and args.independent_inputs),
                "independent execution evidence is incompatible with structural-only mode")
        require(not args.require_independent_contract or args.independent_inputs,
                "a required independent contract needs independent input evidence")
        require(not (args.memory_event_receipt and (args.independent_inputs or args.structural_only)),
                "managed owner evidence requires its own existing qualification invocation")
        require(not args.require_memory_event_hosted or args.memory_event_receipt,
                "hosted managed qualification requires actual owner receipts")
        if args.memory_event_receipt:
            cases, metadata = load_memory_cases(args.memory_event_receipt, args.target,
                                                hosted=args.require_memory_event_hosted)
        elif args.independent_inputs:
            cases, metadata = load_independent_cases(args.independent_inputs, args.independent_receipt, args.target,
                                                    required_contract=args.require_independent_contract)
        else:
            cases, metadata = load_catalog() if args.structural_only else load_cases(args.target)
        previous = previous_baseline(args.base_ref) if args.base_ref else None
        report = evaluate(read_json(args.associations), cases, CONFIGURATIONS, read_json(args.baseline), previous)
        mode = ("managed-memory-events" if args.memory_event_receipt else "independent-pilot"
                if args.independent_inputs else "structural-only" if args.structural_only else "historical-and-current")
        report.update(mode=mode, evidence=metadata)
        result = 0 if require_qualified(report, args.require_qualified) else 1
        if not args.structural_only and metadata.get("incomplete"):
            result = 2
    except MissingEvidence as error:
        report = {"schema": "forge.instruction-qualification.v1", "validation_failures": [], "forms": [],
                  "evidence": {"incomplete": True, "reason": str(error)}}
        result = 2
    except (ValueError, OSError, KeyError, TypeError) as error:
        report = {"schema": "forge.instruction-qualification.v1", "validation_failures": [str(error)], "forms": []}
        result = 1
    print(json.dumps(report, indent=2) if args.format == "json" else text_report(report))
    return result


if __name__ == "__main__":
    sys.exit(main())
