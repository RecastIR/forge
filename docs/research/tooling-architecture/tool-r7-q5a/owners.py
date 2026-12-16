"""Adapters for pinned Python readers. Only consume private, byte-checked copies."""
from collections import Counter
import json

import claims
import gate_checks
import junit
import lift_checks
from origins import imports, sha
import pairings
import pilot_checks
import process_checks
import references
from strict import Rejected, equal, require


def read(path):
    return json.loads(path.read_bytes())


def coverage_record(case):
    """Join two non-overlapping submitted parts. Never infer success from an absent stage."""
    record = read(case / "result.json")
    fields = read(case / "coverage-fields.json")
    require(record.keys().isdisjoint(fields["shared"]), "coverage.duplicate", record["fixture_id"])
    record.update(fields["shared"])
    for key, additions in fields["additions"].items():
        variant = record["variants"][key]
        variant["workspace_controls"]["trap"]["execution_outcome"] = additions.pop("trap_outcome")
        variant.update(additions)
    return record


def windows_reference(snapshot, config, item):
    name = item.case["id"]
    inputs = snapshot / "windows" / config / name
    data = (inputs / "reference.json").read_bytes()
    raw = json.loads(data)
    binary = sha((inputs / item.case["binary"]).read_bytes())
    equal(dict(fixture=name, config=config, manifest=item.sha256, binary=binary, observed=item.case["expected"]),
          raw, "coverage.reference", name)
    return dict(fixture_id=name, config=config, reference=sha(data), binary_sha256=binary), raw["observed"]


def compare(work, snapshot, config, catalog, definitions):
    import coverage_report as coverage
    import retirement
    from comparison import Observation
    stage = snapshot / "differential" / config
    rid = config + "/differential-suite#0"
    names = work.rows[rid]["request"]["inputs"]["selection"]
    selected = [item for item in catalog if item.case["id"] in names]
    run = work.lanes[config + "/inputs"]["run"]
    errors = []
    suite, index = coverage.suite_index(stage, config, run, set(names), errors)
    equal([], errors, "coverage.members", rid)
    equal(names, list(index), "coverage.order", rid)
    plan = retirement.stage_plan(suite, run, config)
    forge = sha((snapshot / pairings.NATIVE[config] / "products/forge").read_bytes())
    reconstruction = dict(graphs={}, selected=selected, definitions=definitions)
    results = Counter()
    for item in selected:
        name = item.case["id"]
        case = stage / name
        row, observed = windows_reference(snapshot, config, item)
        coverage.inspect_result(row, definitions.get((name, config)), coverage_record(case), index[name], case,
                                Observation.from_manifest(observed), run, forge, plan, item, reconstruction)
        require(row["status"] in ("passed", "reference_only", "blocked"), "coverage.outcome", name)
        results[row["status"]] += 1
    require(suite["passed"] == suite["executed"] == results["passed"] and
            suite["uncovered"] == results["reference_only"] and suite["blocked"] == results["blocked"],
            "coverage.counts", rid)
    return dict(results, configurations=len(reconstruction["graphs"]))


def differential(work, folder, snapshot, blocked):
    catalog, definitions, mandatory = pairings.definitions(folder)
    with imports(folder / "candidate"):
        import coverage_report as coverage
        import negative_plan
        coverage.check_baseline(coverage.diff.SUITE / "coverage-baseline.json", definitions)
        results = {}
        for config in ("debug", "release"):
            if config + "/inputs#0" in blocked:
                names = work.rows[config + "/differential-suite#0"]["request"]["inputs"]["selection"]
                for item in catalog:
                    if item.case["id"] in names:
                        windows_reference(snapshot, config, item)
            elif config + "/differential-suite" in work.lanes:
                results[config] = compare(work, snapshot, config, catalog, definitions)
        if "negative/inputs#0" in blocked:
            return results

        stage = snapshot / "differential/negative"
        if work.name == "witness":
            names = work.tallies["negative/controls"]["tests"]
            negative_plan.validate_negative(read(stage / "suite.json"), names, stage)
        else:
            names = mandatory
            coverage.inspect_negative(stage, work.lanes["negative/controls"]["run"], None)
        results["negative"] = len(names)
        return results


def independent(work, root, snapshot):
    identity = work.lanes["workflow/windows-integer-reference"]
    checks = {}
    with imports(root, references.REF):
        import imul
        import workspace_reference
        for name in references.INTEGER:
            args = (snapshot / "independent" / name, snapshot / references.BINARY,
                    identity["revision"], identity["run"], "synthetic-1")
            receipts = (workspace_reference.validate(*args) if name == "workspace_checked"
                        else imul.validate(*args, fixture=name))
            checks[name] = sorted(receipts)
    return checks


def gate(work, root, snapshot, verified):
    gate = snapshot / "gate"
    spec = work.tallies["claims"]
    pilot = spec["independent"]
    names = spec["ordinary"] + spec["managed"]
    inputs = read(gate / "inputs.json")
    cells = gate_checks.bindings(snapshot, inputs, verified)
    rows = claims.evaluate(root, inputs, names)
    failed = claims.evaluate(root, inputs, [], control=True)
    paired = {k: sha((snapshot / "differential" / k / "suite.json").read_bytes()) for k in pairings.NATIVE}
    expected = [claims.receipt(rows, pilot, independent=True),
                claims.receipt(failed, pilot, independent=True, control=True),
                dict(synthetic=True, paired=pairings.NATIVE, suites=paired, exit=0),
                claims.receipt(rows, spec["ordinary"]), claims.receipt(rows, spec["managed"])]
    for name, report in zip(claims.REPORTS, expected, strict=True):
        directory = gate / "evaluator" if name in claims.REPORTS[:2] else gate
        equal(report, read(directory / name), "gate.report", name)
    return dict(selections=names, reports=list(claims.REPORTS), exits=[r["exit"] for r in expected],
                control=claims.CONTROL, independent="passed", source="simulated", cells=cells)


def generated_file(snapshot, row):
    return snapshot / row["artifacts"][0]["path"]


def compare_batches(work, snapshot, row, results):
    key, rid = row["identity"], row["id"]
    lane = key["lane"]
    preset, mode = lane.split("/")
    inputs = row["request"]["inputs"]
    data = generated_file(snapshot, work.rows[inputs["vectors"]]).read_bytes()
    equal(inputs["stdin"], sha(data), "behavior.stdin", rid)
    raw = generated_file(snapshot, row).read_bytes()
    equal(bytes.fromhex(row["expect"]["stdout"]), raw, "behavior.stdout", rid)

    vectors = [[int(v, 16) for v in line.split()] for line in data.splitlines()]
    observed = raw.decode().splitlines()
    require(len(vectors) == len(observed) == 272, "behavior.count", rid)
    if mode == "differential-calls":
        source = work.rows[inputs["batch"]]
        equal(key["label"], source["identity"]["label"], "behavior.reference", rid)
        answers = generated_file(snapshot, source).read_bytes().splitlines()
        expected = [[i, a, b, got, "completed"]
                    for i, ((a, b), got) in enumerate(zip(vectors, observed, strict=True))]
        equal(expected, [json.loads(line) for line in answers], "behavior.observations", rid)
    else:
        equal(None, inputs["batch"], "behavior.reference", rid)

    # All four consumers use the same vectors. Verify their physical results
    # across modes and variants in addition to each independent commitment.
    group = results.setdefault((preset, key["label"]), {})
    role = (mode, key["variant"])
    require(role not in group, "behavior.duplicate", rid)
    group[role] = sha(data), sha(raw)


def companions(work, folder, snapshot):
    results = {}
    imports_checked = Counter()
    with imports(folder / "parent"):
        import differential as diff
        for row in work.rows.values():
            key = row["identity"]
            if key["kind"] == "import-leaf-parser":
                inspection, analysis = [read(generated_file(snapshot, work.rows[rid]))
                                        for rid in row["request"]["inputs"]["reports"]]
                entry = diff.resolve_export(inspection, analysis, "last_error")
                equal([0x1000, 0x1100], [entry.start, entry.end], "imports.export", row["id"])
                imports_checked[key["lane"]] += 1
            if key["kind"] == "harness-batch":
                compare_batches(work, snapshot, row, results)

    roles = {(mode+"-calls", variant) for mode in ("native", "differential") for variant in ("baseline", "o2")}
    for (preset, label), group in results.items():
        require(group.keys() == roles and len(set(group.values())) == 1, "behavior.consumers", preset+"/"+label)
    counts = Counter(preset for preset, label in results)
    equal(dict(dev=35, sanitize=35), counts, "behavior.population", work.name)
    equal({"dev/guest_imports-calls": 2, "sanitize/guest_imports-calls": 2},
          imports_checked, "imports.population", work.name)
    return dict(cases=dict(counts), vectors_per_case=272, consumers_per_case=len(roles),
                imports=dict(imports_checked), reference="controlled arithmetic, no Unicorn execution")


def validate(work, folder, snapshot, watchdogs, lock_order, reports, blocked):
    decisions = dict(locks=lock_order)
    try:
        decisions["junit"] = junit.validate(work, folder, snapshot, watchdogs, lock_order)
        decisions["differential"] = differential(work, folder, snapshot, blocked)
        if work.name != "witness":
            decisions["companions"] = companions(work, folder, snapshot)
            decisions["process"] = process_checks.validate(work, folder, snapshot)
            decisions["lift"] = lift_checks.validate(work, folder, snapshot)
            decisions["independent"] = independent(work, folder / "parent", snapshot)
            decisions["packages"] = gate_checks.packages(work, snapshot)
            decisions["pilot"] = pilot_checks.validate(work, folder, snapshot, reports)
            decisions["gate"] = gate(work, folder / "parent", snapshot, decisions)
    except (ValueError, KeyError, IndexError, TypeError) as error:
        raise Rejected("owner.refused", work.name) from error
    return decisions
