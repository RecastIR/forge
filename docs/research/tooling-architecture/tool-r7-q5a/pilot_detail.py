"""Pilot v3 commitments. Keep the original evaluator units beside the two controlled owner reports."""
import json

import claims
from origins import HERE, PILOT, check, encode, imports, sha
import pilot_cases
import pilot_targets
import precedence

ARMS = ("ordinary", "control")


def projection(report):
    """Only the seven selected associations. Other evidence has separate owners."""
    forms = []
    for form in report["forms"]:
        for association in form["associations"]:
            if not association["case"].startswith("cpu3a/"):
                continue
            cells = {key: {k: value[k] for k in ("status", "historical_status", "execution_status") if k in value}
                     for key, value in association["outcomes"].items()}
            forms.append(dict(id=form["id"], case=association["case"], status=form["status"], outcomes=cells))
    return forms


def expected(policy, q, control):
    """The control preserves executions. None of its target capture can supply positive credit."""
    cases, _ = policy.load_catalog()
    for label, case in cases.items():
        if not label.startswith("cpu3a/"):
            continue
        for name, cell in case["configurations"].items():
            if name == "native-linux-x64":
                continue
            failed = control and label == claims.ALIAS and name == "forge-baseline"
            execution = "failed" if failed else "passed"
            status = "missing" if control and not failed and name != pilot_cases.WINDOWS else execution
            cell.update(status=status, historical_status=status, execution_status=execution,
                        source_applicability={"status": "unchanged"}, reason="simulated v3",
                        provenance=dict(synthetic=True))
    report = q.evaluate(q.read_json(q.ASSOCIATIONS), cases, policy.CONFIGURATIONS, q.read_json(q.BASELINE))
    forms = projection(report)
    check(len(forms) == 7 and all(len(form["outcomes"]) == 5 for form in forms), "pilot associations")
    check(not report["validation_failures"] and not report["contract_changes_requiring_review"], "pilot contract")
    return dict(synthetic=True, contract="v3", exit=2 if control else 0, incomplete=control, forms=forms)


def publication(work, policy, q):
    rows = {r["identity"]["label"]: r for r in work.rows.values() if r["identity"]["kind"] == "gate-report"}
    for arm, name in zip(ARMS, claims.REPORTS[:2], strict=True):
        row = rows[name]
        original, = row["artifacts"]
        path = original["path"]
        payload = work.artifacts[path]
        check(path == "gate/"+name and sha(payload) == original["sha256"], name)
        prior = work.file("gate/evaluator/"+name, payload)
        body = expected(policy, q, arm == "control")
        check(body["exit"] == row["expect"]["effects"]["exit"], name)
        data = encode(body)+b"\n"
        work.artifacts[path] = data
        report = dict(original, size=len(data), sha256=sha(data))
        work.rows[row["id"]] = dict(row, artifacts=[report, prior])


def extend(work, folder):
    if work.name == "witness":
        return work
    old = work.index()
    jobs = work.tallies["precedence"]["stages"]
    dev = jobs["macos-dev"]
    check(dev[1:8] == ["native", "cpu3c_prepare", "cpu3c_inputs_upload", "cpu3c_target", "cpu3c_control",
                       "cpu3c_target_upload", "executables"], "CPU.3c native workflow")
    check(jobs["windows-integer-reference"][:3] == ["cpu3c_inputs", "cpu3c_reference", "cpu3c_reference_upload"],
          "CPU.3c Windows workflow")
    with imports(folder/"parent", PILOT):
        import applicability
        import pilot
        import qualification as q
        import qualification_evidence as policy

        inputs = pilot_cases.prepare(work, folder, pilot, applicability)
        results = {arm: pilot_targets.target(work, pilot, inputs, applicability, arm) for arm in ARMS}
        results["windows"] = pilot_cases.windows(work, pilot, inputs)
        publication(work, policy, q)
    edges = {"workflow/macos-dev#1": work.last["pilot/control"],
             "workflow/windows-integer-reference#1": work.last["pilot/windows"]}
    precedence.join(work, edges)
    check(len(work.rows) < 40000 and len(work.rows)-old["rows"] == 228, "pilot population")
    work.tallies["pilot"] = dict(primary=old["commitment"], captures=results, edges=edges,
                                 inputs=sha(work.artifacts["pilot/inputs/input.json"]), preparation=5)
    return work.finish()


def summary(work):
    index = work.index()
    return dict(commitment=index["commitment"], occurrences=index["rows"], files=index["files"],
                bytes=index["synthetic_bytes"], lanes=index["lanes"], **work.tallies.get("pilot", {}))


def frozen(folder, catalogue, profile):
    work = extend(precedence.frozen(folder, catalogue, profile), folder)
    doc = json.loads((HERE/"pilot-detail.json").read_bytes())
    check(encode(summary(work)) == encode(doc["profiles"][profile]), "pilot "+profile)
    return work
