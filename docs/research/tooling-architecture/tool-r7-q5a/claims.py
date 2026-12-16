"""Controlled qualification inputs at the existing decision boundary.

Real hosted adapters require independent evidence. Nothing here calls these
controlled inputs hosted evidence or writes a production report.
"""
from copy import deepcopy

from obligations import logical
from origins import DIFF, check, encode, imports, sha

ASSOCIATIONS = "parent:" + DIFF + "qualification-associations.json"
OWNER = "parent:" + DIFF + "qualification.py"
CONTROL = "x86-64.mov.ah-dl.leaf"
ALIAS = "cpu3a/cpuq_alias8"
REPORTS = ("cpu3c-independent.json", "cpu3c-failure-control.json", "coverage.json",
           "qualification.json", "cpu3e-memory-events.json")


def inputs(root):
    with imports(root):
        import qualification as q
        import qualification_evidence as owner
        cases = owner.pilot_case_catalog() | owner.ordinary_cases() | owner.managed_cases()
        definitions = q.read_json(q.ASSOCIATIONS)
        check(q.check_baseline(definitions, q.read_json(q.BASELINE)) == [], "association baseline")
        for form in definitions["forms"]:
            for row in form["associations"]:
                case = cases[row["case"]]
                for config in row["configurations"]:
                    cell = dict(status="passed", historical_status="passed", reason="controlled Q5a input",
                                source_applicability={"status": "unchanged"}, provenance={"synthetic": True})
                    if config == "native-linux-x64":
                        cell = q.missing_outcome("supplementary Linux outside the job set")
                    case["configurations"][config] = cell
        return definitions, cases


def evaluate(root, cases, names, *, control=False):
    """Replay the real contract, observer applicability and form derivation."""
    with imports(root):
        import qualification as q
        from qualification_evidence import CONFIGURATIONS
        evidence = deepcopy(cases)
        if control:
            cells = evidence[ALIAS]["configurations"]
            cells["forge-baseline"].update(status="failed", historical_status="failed",
                                           reason="deliberate control mismatch")
            cells["forge-o2"] = dict(q.missing_outcome("control arm"), execution_status="passed")
        report = q.evaluate(q.read_json(q.ASSOCIATIONS), evidence, CONFIGURATIONS, q.read_json(q.BASELINE))
        check(not report["contract_changes_requiring_review"] and not report["validation_failures"],
              "qualification baseline")
        check(all(r["status"] == "unchanged" for r in report["observation_contracts"]), "observer drift")
        cells = {row["id"]: row for row in report["forms"]}
        if control:
            form = cells[CONTROL]
            outcomes, = [a["outcomes"] for a in form["associations"] if a["case"] == ALIAS]
            check(form["status"] == "failed" and outcomes["forge-baseline"]["status"] == "failed" and
                  outcomes["forge-o2"]["status"] == "missing" and outcomes["forge-o2"]["execution_status"] == "passed"
                  and outcomes["native-windows-x64"]["status"] == "passed", "control truth table")
        else:
            check(q.require_qualified(report, names), report["validation_failures"])
        return cells


def receipt(forms, names, *, independent=False, control=False):
    selected = [forms[name] for name in names]
    return dict(synthetic=True, required=[] if independent else names, forms=selected,
                evidence=dict(contract="v3" if independent else None, incomplete=control), exit=2 if control else 0)


def reconcile(w, root, lane, names, workflow):
    definitions, cases = inputs(root)
    authority = w.add(lane, "gate-input", "controlled qualification cases", ASSOCIATIONS,
                      files=[w.file("gate/inputs.json", encode(cases) + b"\n")],
                      inputs=dict(contract=sha(encode(definitions))), reviewed=True)
    for case, facts in cases.items():
        for config, cell in facts["configurations"].items():
            w.add(lane, "qualification-cell", case, ASSOCIATIONS, parent=authority, variant=config,
                  inputs={"comparison": facts["comparison_policy"], "observations": facts["observations"]},
                  want=logical(cell, outcome="observed" if cell["status"] == "passed" else "not-started"))
    forms = evaluate(root, cases, names)
    failed = evaluate(root, cases, [], control=True)
    pilot = [form["id"] for form in definitions["forms"]
             if any(a["case"].startswith("cpu3a/") for a in form["associations"])]
    check(len(pilot) == 7 and len(forms) == 32 and len(names) == 24 and len(set(names)) == 24, "gate populations")
    for i, name in enumerate(names):
        scope = "ordinary" if i < 19 else "managed"
        claim = forms[name]
        check(scope == ("managed" if claim["associations"][0]["case"].startswith("managed/") else "ordinary"),
              "claim partition")
        w.add(lane, "gate-selection", name, workflow, parent=authority, variant=scope,
              inputs=dict(position=i, requirements=sha(encode(claim["obligations"]))),
              want=logical(dict(status=claim["status"])), reviewed=True)
    coverage = dict(synthetic=True, paired={"debug": "sanitize", "release": "dev", "negative": "dev"},
                    suites={config: sha(w.artifacts[f"differential/{config}/suite.json"])
                            for config in ("debug", "release", "negative")}, exit=0)
    receipts = [receipt(forms, pilot, independent=True), receipt(failed, pilot, independent=True, control=True),
                coverage, receipt(forms, names[:19]), receipt(forms, names[19:])]
    for name, body in zip(REPORTS, receipts, strict=True):
        # coverage and qualification are separate artifacts from one command.
        w.add(lane, "gate-report", name, workflow if name == "coverage.json" else OWNER, parent=authority,
              files=[w.file("gate/" + name, encode(body) + b"\n")], reviewed=True,
              want=logical(dict(exit=body["exit"], producer="coverage" if name in REPORTS[2:4] else name,
                                failing_control=body["exit"] == 2)))
    w.tallies["claims"] = dict(ordinary=names[:19], managed=names[19:], reports=list(REPORTS), independent=pilot,
                               deliberate=CONTROL, exit=2, reference="passed")
