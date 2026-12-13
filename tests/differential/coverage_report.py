"""Reconcile a full run with the fixture catalog and the reviewed coverage obligations."""
import argparse
from collections import Counter
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import differential as diff
from retirement import validate_case, validate_history
from artifacts import directory, file_sha256, read_file, reference
from comparison import Observation, describe, differences
from evidence import ARTIFACT_ID, SHA256, TOOL_NAMES
from manifests import field, unique_keys
from protocol import STREAM_LIMIT
from run import verified_export
from test_native_differential import OUTPUT as NEGATIVE_OUTPUT, mandatory_tests

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "cmake"))
from lint_scope import (expected_variants, first_party_units, owned_units, ownership, phases,
                        qualified_portable, verify_variants)
from build_guard import reject_publication, reject_unowned
from style import changed_sources, comparison_base
from ci_host import LINUX_ANALYSIS_IMAGE, PRODUCTION, qualified_analysis_pair
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import host_evidence

STATUSES = ("passed", "failed", "error", "reference_only", "blocked")
JOB_STAGES = {
    "macos-dev": ("debug", "dev_oracles"),
    "macos-sanitize": ("sanitize", "sanitize_oracles"),
    "macos-presets": ("release", "xcode_debug", "xcode_release_build", "xcode_release_ctest", "layout"),
    "quality-linux": ("formatting",),
    "windows-fixtures": ("build", "capture", "wine_tests"),
    "dynamic-tls-windows": ("oracle",),
    "dynamic-tls-wine": ("oracle",),
    "critical-section-windows": ("oracle",),
    "critical-section-wine": ("oracle",),
    "matherr-windows": ("oracle",),
    "windows-executable-reference": ("matherr_wine", "executable_reference", "crt_streams", "crt_vfprintf", "crt_abort", "provider_pair"),
    "windows-integer-reference": ("cmp16mi", "prefixed_nop", "app_type", "amsg_exit", "guest_buffers", "tail_jump", "math_registration", "critical_section", "dynamic_tls", "bounded_call", "crt_streams", "crt_vfprintf", "virtual_protect", "startup", "provider_pair"),
}
DIFFERENTIAL_PRODUCERS = {"debug": "macos-sanitize", "release": "macos-dev", "negative": "macos-dev"}
RUN_ID = re.compile(r"([1-9][0-9]*)-([1-9][0-9]*)-([0-9a-f]{40})")
INVALID = (ValueError, OSError, KeyError, TypeError)
QUALITY_PLATFORMS = {"macos": "Darwin", "linux": "Linux"}


@dataclass(frozen=True)
class StageEvidence:
    run_id: str
    native_tools: dict[str, str]
    fixture_artifact_id: str
    artifact_id: str


class OwnerEvidenceError(ValueError):
    """A negative result established at one boundary of the existing reader."""

    def __init__(self, message, status, stage):
        super().__init__(message)
        self.status = status
        self.stage = stage


def evidence_problem(error, scope, stage, **identity):
    # A missing artifact establishes no execution outcome. A contradictory
    # publication is incompatible, not a semantic failure. Only explicit stage
    # validation or a fresh comparison below establishes a failed execution.
    status = getattr(error, "status", "unavailable" if isinstance(error, OSError) else "incompatible")
    return dict(status=status, scope=scope, stage=getattr(error, "stage", stage),
                reason=str(error), **identity)


def failed_stage(evidence, stages, stage, order):
    """Validate an unsuccessful producer stage without claiming semantics."""
    index = order.index(stage)
    reason = evidence.get("diagnostic") or f"{stage} incomplete"
    if stages[stage] != "failed":
        raise OwnerEvidenceError(reason, "unavailable", stage)
    require(evidence.get("status") == "infrastructure_failure"
            and all(stages[name] == "passed" for name in order[:index])
            and all(stages[name] == "not_run" for name in order[index + 1:])
            and (evidence.get("failure_categories") == [stage + "_failure"]
                 or (stage == "lifting" and evidence.get("failure_categories") == ["unsupported_lifting_capability"])),
            "inconsistent failed execution stage")
    raise OwnerEvidenceError(reason, "failed", stage)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_baseline(path, definitions):
    baseline = diff.read_json(path)
    require(field(baseline, "schema_version", int) == 1, "unsupported coverage baseline")
    required = set()
    for item in field(baseline, "required_cases", list):
        key = tuple(field(item, k, str) for k in ("id", "config", "target"))
        require(set(item) == {"id", "config", "target"} and key not in required, f"invalid baseline row {key}")
        required.add(key)
    enabled = {(name, config, diff.TARGET) for (name, config), case in definitions.items() if "blocked_reason" not in case}
    require(enabled == required, f"baseline disagrees with definitions: missing {sorted(required - enabled)}, "
                                 f"unlisted {sorted(enabled - required)}")


def build_metadata(binaries, config):
    folder = directory(binaries, config)
    build = diff.read_json(folder / "build.json")
    require(field(build, "schema_version", int) == 1 and build["build_config"] == config
            and build["reproducible"] is True and re.fullmatch(r"sha256:[0-9a-f]{64}", build["toolchain_image_id"])
            and build["checksums_sha256"] == diff.sha256((folder / "SHA256SUMS").read_bytes()),
            f"invalid {config} build provenance or checksum file")
    return build


def suite_index(folder, config, run_id, expected, errors):
    reject_unowned(folder)
    suite = diff.read_json(directory(folder, "suite.json"))
    require(field(suite, "schema_version", int) == 1 and suite["build_config"] == config
            and suite["selection"] == "all" and suite["run_id"] == run_id,
            "expected a fresh, full differential suite for this configuration")
    index = {}
    for item in field(suite, "cases", list):
        name = field(item, "fixture_id", str)
        require(name not in index and item["report"] == name + "/result.json", f"invalid suite entry {name}")
        index[name] = item
    if index.keys() != expected:
        errors.append(f"{config} suite membership: missing {sorted(expected - index.keys())}, "
                      f"unexpected {sorted(index.keys() - expected)}")
    expected_paths = {name + "/result.json" for name in expected}
    actual_paths = {path.relative_to(folder).as_posix() for path in folder.rglob("result.json")}
    if actual_paths != expected_paths:
        errors.append(f"{config} result files: missing {sorted(expected_paths - actual_paths)}, "
                      f"unexpected {sorted(actual_paths - expected_paths)}")
    return suite, index


def check_stage_inputs(suite, producer):
    if not producer.native_tools or not producer.fixture_artifact_id:
        raise OwnerEvidenceError("required native or fixture producer identity is unavailable",
                                 "unavailable", "producer_identity")
    require(suite.get("native_tools") == producer.native_tools,
            "Forge or contract helper identity differs from the tested native build")
    require(suite.get("fixture_artifact_id") == producer.fixture_artifact_id,
            "Windows input artifact differs from the validated publication")


def inspect_negative(folder, run_id, producer):
    reject_unowned(folder)
    report = diff.read_json(directory(folder, "suite.json"))
    require(field(report, "schema_version", int) == 2 and report.get("stage") == "negative_tests"
            and report.get("run_id") == run_id, "invalid negative suite identity or evidence run ID")
    if producer is not None:
        check_stage_inputs(report, producer)
    names = mandatory_tests()
    records = field(report, "tests", list)
    observed = {}
    for record in records:
        name = field(record, "name", str)
        require(name not in observed, f"duplicate negative test {name}")
        commands = field(record, "commands", list)
        validate_history(record)
        require(commands or name == "test_stale_reference", "negative test missing command history")
        observed[name] = field(record, "status", str)
    require(names and observed.keys() == set(names), "incomplete or unexpected negative test inventory")
    require(report.get("status") == "passed" and all(status == "passed" for status in observed.values()),
            "mandatory negative tests did not all pass")
    return report


def inspect_variant(folder, variant, evidence, identity, canonical_digest, wanted):
    require(all(evidence.get(k) == value for k, value in identity.items())
            and evidence.get("variant") == variant, "variant identity or run ID mismatch")
    require(evidence.get("canonical_ir_sha256") == canonical_digest, "canonical IR digest mismatch")
    stages = field(evidence, "stages", dict)
    require(set(stages) == set(diff.NATIVE_STAGES), "missing variant stages")
    if stages["native_compilation"] != "passed":
        failed_stage(evidence, stages, "native_compilation", diff.NATIVE_STAGES)

    work = directory(folder, variant)
    input_digest = canonical_digest
    if variant == "o2":
        input_digest = file_sha256(directory(work, diff.native.OPTIMIZED_IR))
    require(evidence.get("compiler_ir_sha256") == input_digest, "compiler input IR digest mismatch")
    if stages["native_execution"] != "passed":
        failed_stage(evidence, stages, "native_execution", diff.NATIVE_STAGES)
    require(evidence.get("execution_outcome") == "completed", "native execution outcome contradicts stage")

    cleanup = field(evidence, "cleanup", dict)
    require(diff.native.confirmed_cleanup(cleanup, evidence["native_exit_code"]),
            "native execution lacks confirmed retirement for its observed exit")
    actual = Observation(field(evidence, "native_exit_code", int),
                         read_file(work / "stdout.bin", STREAM_LIMIT), read_file(work / "stderr.bin", STREAM_LIMIT))
    if identity['fixture_id'] == 'workspace/checked':
        import workspace
        receipt = read_file(work / 'workspace-lifecycle.jsonl', STREAM_LIMIT)
        require(file_sha256(work / 'workspace-lifecycle.jsonl') == evidence.get('workspace_receipt_sha256'),
                'workspace receipt digest differs')
        require(read_file(work / 'workspace-input.bin', STREAM_LIMIT) == workspace.request(workspace.fixture_inputs()),
                'workspace owned inputs differ')
        require(file_sha256(work / 'workspace-input.bin') == evidence.get('workspace_input_sha256'),
                'workspace input digest differs')
        require(file_sha256(work / 'native/bin/differential_workspace') == evidence.get('native_product_sha256'),
                'workspace native product differs')
        binding = dict(identity, workspace_rva=workspace.fixture_rva(diff.read_json(folder / 'inspect.json')))
        require(evidence.get('workspace_rva') == binding['workspace_rva'], 'workspace RVA differs')
        workspace.accept(actual.stdout, workspace.fixture_inputs(), receipt, cleanup, binding, binding,
                         workspace.fixture_expected())
        controls = field(evidence, 'workspace_controls', dict)
        require(diff.native.confirmed_cleanup(controls['controls'], 0) and
                controls['trap']['execution_outcome'] == 'signaled' and
                diff.native.confirmed_cleanup(controls['trap']['cleanup'], controls['trap']['native_process_status'])
                and controls['trap']['native_process_status'] < 0, 'workspace controls unsettled')
        workspace.validate_controls(work, controls)
    mismatch = differences(wanted, actual)
    if not mismatch:
        require(evidence["status"] == "passed" and stages["comparison"] == "passed"
                and "native_process_status" not in evidence and actual.exit_code == 0
                and not evidence.get("differences") and not evidence.get("failure_categories"),
                "comparison result disagrees with captured behavior")
    return mismatch


def inspect_result(row, case, record, entry, folder, wanted, run_id, expected_forge):
    name = row["fixture_id"]
    require(field(record, "schema_version", int) == 3 and record["fixture_id"] == name
            and record["build_config"] == row["config"] and record["run_id"] == run_id,
            "case identity or run ID mismatch")
    require((entry["status"], entry["scope"]) == (record["status"], record["scope"]),
            "suite and case disagree")
    if record["status"] in ("passed", "behavioral_failure"):
        validate_history(record)
    if record["status"] == "passed":
        require("cleanup" not in record, "successful case has contradictory command failure evidence")
    stages = field(record, "stages", dict)
    row["stages"] = stages
    if record["status"] in {"infrastructure_failure", "behavioral_failure"}:
        # Retain the producer's original diagnostic even when a later identity
        # check prevents treating it as validated qualification evidence.
        row["recorded_failure"] = {key: record[key] for key in
                                   ("status", "diagnostic", "failure_categories", "execution_outcome", "native_process_status",
                                    "error_type", "original_diagnostic", "cleanup", "variants") if key in record}
    require(record["binary_sha256"] == row["binary_sha256"] and record["reference"] == row["reference"]
            and stages["reference_validation"] == "passed", "PE or validated reference identity mismatch")
    if case is None or "blocked_reason" in case:
        validate_case(record)
        expected = "blocked" if case else "uncovered"
        require(record["status"] == expected and record["scope"] is None and set(stages) == {"reference_validation"},
                f"unexpected execution or classification for {name}")
        if case:
            require(record["diagnostic"] == case["blocked_reason"], "blocking reason disagrees with case definition")
            row.update(status="blocked", reason=case["blocked_reason"])
        else:
            row["status"] = "reference_only"
        return

    require(record["scope"] == case["scope"] and record["function"] == case["export"]
            and record["signature"] == case["signature"] and record["native_target"] == "Darwin/arm64",
            "function contract or native target mismatch")
    require(re.fullmatch("[0-9a-f]{64}", field(record, "forge_sha256", str)), "missing Forge digest")
    if expected_forge is not None:
        require(record["forge_sha256"] == expected_forge, "Forge executable differs from the tested native build")
    row["forge_sha256"] = record["forge_sha256"]
    require(set(stages) == set(diff.STAGES), "shared reference, analysis or lifting stages missing")
    for stage in diff.STAGES[:3]:
        if stages[stage] != "passed":
            failed_stage(record, stages, stage, diff.STAGES)
    if record["status"] == "infrastructure_failure":
        row["variants"] = record.get("variants", {})
    try:
        canonical_digest = file_sha256(directory(folder, diff.CANONICAL_IR))
    except INVALID as error:
        raise ValueError(f"baseline and o2: canonical IR: {error}") from error
    identity = dict(fixture_id=name, build_config=row["config"], binary_sha256=row["binary_sha256"], run_id=run_id)
    variants = field(record, "variants", dict)
    require(not (variants.keys() - set(diff.VARIANTS)), "unexpected native variant")
    errors, failures = [], []
    outcomes = row.setdefault("qualification_outcomes", [])
    for variant in diff.VARIANTS:
        try:
            mismatch = inspect_variant(folder, variant, field(variants, variant, dict), identity,
                                       canonical_digest, wanted)
            row["executed"] = True
            failures.extend(f"{variant}: {describe(item)}" for item in mismatch)
            if mismatch:
                outcomes.append(dict(status="failed", scope="fixture-variant", stage="comparison",
                                     fixture_id=name, config=row["config"], variant=variant,
                                     reason="\n".join(describe(item) for item in mismatch),
                                     differences=mismatch,
                                     observation_scope="Complete fixture comparison; individual semantic effects are not localized."))
        except INVALID as error:
            errors.append(f"{variant}: {error}")
            outcomes.append(evidence_problem(error, "fixture-variant", "variant_validation",
                                             fixture_id=name, config=row["config"], variant=variant))
    if errors:
        raise ValueError("\n".join(errors + failures))
    validate_case(record)
    if failures:
        row.update(status="failed", reason="\n".join(failures))
    else:
        require(record["status"] == "passed" and all(stages[s] == "passed" for s in diff.NATIVE_STAGES)
                and not record.get("failure_categories"), "fixture result disagrees with variant evidence")
        row["status"] = "passed"
        row["variant_artifacts"] = {
            variant: {"canonical_ir_sha256": canonical_digest,
                      "compiler_ir_sha256": variants[variant]["compiler_ir_sha256"]}
            for variant in diff.VARIANTS}
        row["validated_result_sha256"] = diff.sha256(
            json.dumps(record, sort_keys=True, separators=(",", ":")).encode())


def aggregate(run_id, revision, jobs, *, suite_root=diff.SUITE, binaries=diff.BINARIES,
              references=diff.REFERENCES, output=diff.OUTPUT, negative_output=None,
              producers=None, prerequisite_errors=(), configs=diff.CONFIGS):
    report = dict(schema_version=1, revision=revision, run_id=run_id, target=diff.TARGET, jobs=jobs,
                  fixture_count=0, enabled_case_count=0, gate="failed", configurations={}, cases=[],
                  errors=list(prerequisite_errors), qualification_outcomes=[])
    errors = report["errors"]
    for job, outcome in jobs.items():
        if outcome != "success":
            errors.append(f"{job}: {outcome}")
    if producers is not None:
        report["producers"] = {stage: dict(run_id=producer.run_id, artifact_id=producer.artifact_id,
                                          fixture_artifact_id=producer.fixture_artifact_id,
                                          native_tools=producer.native_tools)
                               for stage, producer in producers.items()}
    if negative_output is not None:
        producer = producers["negative"] if producers is not None else None
        try:
            report["negative_tests"] = inspect_negative(negative_output, producer.run_id if producer else run_id,
                                                        producer)
        except INVALID as error:
            errors.append(f"negative tests: {error}")
    try:
        catalog = diff.load_catalog(suite_root)
        report["fixture_count"] = len(catalog)
        definitions = diff.case_definitions(catalog, suite_root / "cases.json")
        report["enabled_case_count"] = len({name for (name, _), case in definitions.items()
                                            if "blocked_reason" not in case})
    except INVALID as error:
        errors.append(str(error))
        return report
    try:
        check_baseline(suite_root / "coverage-baseline.json", definitions)
    except INVALID as error:
        errors.append(str(error))

    names = {m.case["id"] for m in catalog}
    for config in configs:
        producer = producers[config] if producers is not None else None
        stage_run = producer.run_id if producer else run_id
        folder = output / config
        counts = dict.fromkeys(STATUSES, 0)
        categories = {}
        scopes = dict(function=0, application=0)
        summary = dict(counts=counts, by_category=categories, passing_by_scope=scopes, references_validated=0)
        report["configurations"][config] = summary
        trusted_inputs = jobs.get("windows-fixtures", "success") == "success"
        try:
            if not trusted_inputs:
                raise OwnerEvidenceError("fixture producer did not complete successfully",
                                         "unavailable", "fixture_build")
            summary["build"] = build_metadata(binaries, config)
        except INVALID as error:
            errors.append(f"{config} build: {error}")
            report["qualification_outcomes"].append(
                evidence_problem(error, "build", "fixture_build", config=config))
        suite, index = None, {}
        try:
            if producer is not None and not producer.run_id:
                raise OwnerEvidenceError("required evidence producer identity is unavailable",
                                         "unavailable", "producer_identity")
            directory(output, config)
            suite, index = suite_index(folder, config, stage_run, names, errors)
            if producer is not None:
                check_stage_inputs(suite, producer)
        except INVALID as error:
            errors.append(f"{config} suite: {error}")
            report["qualification_outcomes"].append(
                evidence_problem(error, "build", "suite_validation", config=config))
        executed = 0
        for manifest in catalog:
            name = manifest.case["id"]
            case = definitions.get((name, config))
            category = name.split("/")[0]
            row = dict(fixture_id=name, category=category, config=config, target=diff.TARGET, status="error",
                       scope=case.get("scope") if case else None, reference_status="invalid",
                       report=f"{config}/{name}/result.json", qualification_outcomes=[])
            boundary = "fixture_input"
            try:
                if not trusted_inputs:
                    row["reference_status"] = "unavailable"
                    raise OwnerEvidenceError("fixture producer did not publish trusted inputs",
                                             "unavailable", "reference_validation")
                directory(binaries, config)
                _, row["binary_sha256"] = verified_export(binaries, config, manifest.case["binary"])
                boundary = "reference_validation"
                wanted, row["reference"] = reference(references, manifest, config, row["binary_sha256"])
                row["reference_status"] = "validated"
                summary["references_validated"] += 1
                boundary = "case_validation"
                if name not in index:
                    raise OwnerEvidenceError("missing full-suite evidence", "unavailable", boundary)
                work = directory(output, config + "/" + name)
                record = diff.read_json(directory(work, "result.json"))
                inspect_result(row, case, record, index[name], work, wanted, stage_run,
                               producer.native_tools.get("forge", "") if producer else None)
            except INVALID as error:
                row["reason"] = str(error)
                if not row["qualification_outcomes"]:
                    row["qualification_outcomes"].append(
                        evidence_problem(error, "reference" if boundary == "reference_validation" else "fixture-build",
                                         boundary, fixture_id=name, config=config))
            executed += row.get("executed", False)
            counts[row["status"]] += 1
            categories.setdefault(category, Counter())[row["status"]] += 1
            if row["status"] == "passed":
                scopes[row["scope"]] += 1
            report["cases"].append(row)
        summary["executed"] = executed
        if not counts["passed"]:
            errors.append(f"{config}: zero successful differential executions")
        if suite:
            expected = dict(executed=executed, passed=counts["passed"], uncovered=counts["reference_only"],
                            blocked=counts["blocked"])
            if suite.get("status") != "passed" or any(type(suite.get(k)) is not int or suite[k] != v
                                                      for k, v in expected.items()):
                errors.append(f"{config}: failed or inconsistent suite totals")
    if not errors and all(row["status"] not in ("failed", "error") for row in report["cases"]):
        report["gate"] = "passed"
    return report


def markdown(report):
    lines = [f"## Forge differential coverage — {report['gate'].upper()}", "",
             f"Revision `{report['revision']}` · {report['target']} · {report['fixture_count']} fixtures",
             ""]
    if "qualification_acceptance" in report:
        acceptance = report["qualification_acceptance"]
        lines.extend([f"Ordinary regression: **{report['ordinary_gate']}**. "
                      f"Named instruction qualification acceptance: **{acceptance['status']}**.", ""])
        for claim in acceptance["claims"]:
            lines.append(f"- Required `{claim['id']}` ({claim['kind'] or 'unknown kind'}): {claim['status']}")
        for failure in acceptance["failures"]:
            lines.append(f"- Qualification acceptance failure: {failure}")
        lines.append("")
    for job, outcome in report["jobs"].items():
        stages = report.get("job_stages", {}).get(job, {})
        details = ", ".join(f"{k}={v}" for k, v in stages.items())
        lines.append(f"- {job}: {outcome}" + (f" ({details})" if details else ""))
    if "negative_tests" in report:
        lines.append(f"- Negative tests: {len(report['negative_tests']['tests'])} passed")
    lines.extend(["", "| Configuration / category | References | " + " | ".join(STATUSES) + " |",
                  "|---|---|" + "---|" * len(STATUSES)])
    for config, item in report["configurations"].items():
        for label, counts in [(config, item["counts"]), *sorted(item["by_category"].items())]:
            refs = f"{item['references_validated']}/{report['fixture_count']}" if label == config else ""
            lines.append(f"| {label} | {refs} | " + " | ".join(str(counts.get(k, 0)) for k in STATUSES) + " |")
    for config, item in report["configurations"].items():
        scopes = item["passing_by_scope"]
        build = "reproducible" if "build" in item else "missing or invalid"
        lines.append(f"\n{config} PE build: {build}. Passing executions: "
                     f"{scopes['function']} function, {scopes['application']} application.")
    for error in report["errors"]:
        lines.append(f"\n- {error}")
    for row in report["cases"]:
        if row["status"] in ("failed", "error", "blocked"):
            lines.append(f"\n- {row['config']} `{row['fixture_id']}` ({row['status']}): {row.get('reason', '')[:800]}")
    lines.append("\nDiagnostics: `build/differential/windows-x64/<config>/<fixture-id>/`.")
    return "\n".join(lines) + "\n"


def verify_analysis(path, expected, platform, base, current, revision, expected_run):
    report = diff.read_json(path)
    run_id = field(report, "run_id", str)
    producer = RUN_ID.fullmatch(run_id)
    require(run_id == expected_run and current and producer and current[1] == producer[1] and int(producer[2]) <= int(current[2])
            and current[3] == producer[3] == revision == report.get("revision"),
            "stale analysis run or revision")
    require(report.get("complete") is True and report.get("scope") == "owned"
            and report.get("platform") == platform and report.get("base") == base,
            "incomplete analysis, wrong platform, or wrong style base")
    phase_inputs = expected["phases"]
    verify_variants(phase_inputs["whole"], expected["variants"],
                    field(report, "commands", dict), field(report, "variants", dict))
    actual = field(report, "phases", dict)
    require(actual.keys() == phase_inputs.keys(), "missing or unexpected analysis phases")
    for phase, units in phase_inputs.items():
        entries = field(actual, phase, dict)
        require(entries.keys() == units, f"missing or unexpected {phase} analysis translation units")
        require(all(field(result, "exit", int) == 0 for result in entries.values()),
                f"failed {phase} analysis worker")


def analysis_plan(force_native=False, linux_qualified=True):
    base = comparison_base()
    changes = changed_sources(base)
    owners = ownership(first_party_units())
    portable = qualified_portable(owners) if linux_qualified else set()
    plan = {}
    for job, system in QUALITY_PLATFORMS.items():
        units = owned_units(owners, set() if force_native and system == "Darwin" else portable, system, base, changes)
        plan[job] = dict(phases={phase: {str(path) for path in inputs}
                                 for phase, inputs in phases(units, changes).items()},
                         variants=expected_variants(owners, units))
    return base, plan


def hosted_report(raw_needs, current_run, revision, *, negative_output=NEGATIVE_OUTPUT,
                  quality_root=diff.BUILD / "quality", quality_plan=None, **paths):
    errors = []
    qualification_outcomes = []
    try:
        needs = json.loads(raw_needs, object_pairs_hook=unique_keys)
        require(isinstance(needs, dict), "expected an object")
    except (ValueError, TypeError) as error:
        errors.append(f"invalid GitHub needs: {error}")
        needs = {}

    jobs, stages, outputs = {}, {}, {}

    def check_stages(job, expected):
        entry = needs.get(job)
        entry = entry if isinstance(entry, dict) else {}
        jobs[job] = entry.get("result", "missing")
        outputs[job] = entry.get("outputs")
        if not isinstance(outputs[job], dict):
            outputs[job] = {}
        try:
            raw = field(outputs[job], "stages", str)
            observed = json.loads(raw, object_pairs_hook=unique_keys)
            require(isinstance(observed, dict), "invalid stage outputs")
        except (ValueError, TypeError) as error:
            errors.append(f"{job}: {error}")
            observed = {}
        stages[job] = {k: observed.get(k, "not_run") for k in expected}
        for name, outcome in stages[job].items():
            if outcome != "success":
                errors.append(f"{job}: {name}={outcome}")
                qualification_outcomes.append(dict(
                    status="failed" if outcome == "failure" else "unavailable",
                    scope="producer", producer=job, stage=name, reason=f"{job}: {name}={outcome}"))

    try:
        if quality_plan is None:
            host = host_evidence.read(quality_root / "macos" / "producer.json")["host"]
            linux_outputs = field(field(needs, "quality-linux", dict), "outputs", dict)
            linux_image = linux_outputs.get("linux_image")
            base, expected_quality = analysis_plan(force_native=not qualified_analysis_pair(host, linux_image),
                                                   linux_qualified=linux_image == LINUX_ANALYSIS_IMAGE)
        else:
            base, expected_quality = quality_plan
    except (*INVALID, subprocess.CalledProcessError, SystemExit) as error:
        errors.append(f"invalid quality analysis plan: {error}")
        base, expected_quality = "", {key: {"phases": {"whole": set()}} for key in QUALITY_PLATFORMS}

    for job, expected in JOB_STAGES.items():
        if job == "quality-linux" and expected_quality["linux"]["phases"]["whole"]:
            expected += ("lint",)
        check_stages(job, expected)

    native_tools = {}
    for job in dict.fromkeys(DIFFERENTIAL_PRODUCERS.values()):
        try:
            tools = json.loads(field(outputs[job], "native_tools", str), object_pairs_hook=unique_keys)
            require(isinstance(tools, dict) and tools.keys() == set(TOOL_NAMES)
                    and all(isinstance(digest, str) and SHA256.fullmatch(digest) for digest in tools.values()),
                    "invalid Forge or contract helper digests")
            native_tools[job] = tools
        except INVALID as error:
            errors.append(f"{job}: {error}")
            native_tools[job] = {}
            qualification_outcomes.append(dict(
                status="incompatible" if outputs[job].get("native_tools") else "unavailable",
                scope="producer", producer=job, stage="native_tools", reason=str(error)))

    producer_inputs = outputs["macos-dev"].get("executable_inputs_sha256")
    wine_inputs = outputs["windows-executable-reference"].get("executable_inputs_sha256")
    matching_inputs = (isinstance(producer_inputs, str) and re.fullmatch("[0-9a-f]{64}", producer_inputs)
                       and producer_inputs == wine_inputs)
    if not matching_inputs:
        errors.append("standalone PE input checksums missing or different across macOS and Wine jobs")

    windows_stages = []
    for decision, observers in (("capture_requested", ("termination", "abort")),
                                ("query_requested", ("query", "sdk"))):
        requested = outputs["macos-dev"].get(decision)
        if requested == "true":
            windows_stages.extend(observers)
        elif requested != "false":
            errors.append(f"macos-dev: missing or invalid Windows capture decision ({decision})")

    if windows_stages:
        check_stages("legacy-windows-capture", windows_stages)
    if outputs["macos-dev"].get("query_requested") == "true":
        check_stages("wine-query-capture", ("query",))

    def artifact_id(job, key):
        value = outputs[job].get(key)
        if not isinstance(value, str) or not ARTIFACT_ID.fullmatch(value):
            errors.append(f"{job}: missing or invalid {key}")
            qualification_outcomes.append(dict(
                status="incompatible" if value else "unavailable", scope="producer", producer=job,
                stage=key, reason=f"{job}: missing or invalid {key}"))
            return ""
        return value

    fixture_artifact = artifact_id("windows-fixtures", "fixture_artifact_id")
    seen_artifacts = {fixture_artifact}
    current = RUN_ID.fullmatch(current_run)
    labels = (needs.get("runners") or {}).get("outputs") or {}
    hosts = {}
    for role in PRODUCTION:
        job = f"macos-{role}"
        label = labels.get(role)
        run_id = outputs[job].get("evidence_run_id", "")
        producer = RUN_ID.fullmatch(run_id) if isinstance(run_id, str) else None
        try:
            if (needs.get("runners") or {}).get("result") != "success" or not label:
                raise OwnerEvidenceError(f"missing qualified {role} runner", "unavailable", "native_producer")
            require(label in PRODUCTION[role],
                    f"unqualified {role} runner: {label}")
            if not run_id:
                raise OwnerEvidenceError("missing host evidence run ID", "unavailable", "native_producer")
            require(current and producer and current[1] == producer[1] and int(producer[2]) <= int(current[2])
                    and current[3] == producer[3] == revision, "invalid host evidence run ID")
            if role == "presets":
                lint = outputs[job].get("lint_outcome")
                require(lint == "success", f"lint={lint}")
                folder = quality_root / "macos"
            else:
                artifact = artifact_id(job, "native_artifact_id")
                if not artifact:
                    raise OwnerEvidenceError("missing native artifact ID", "unavailable", "native_producer")
                require(artifact not in seen_artifacts, "invalid or duplicate native artifact ID")
                seen_artifacts.add(artifact)
                folder = quality_root / role
            hosts[role] = host_evidence.verify(folder, role, label, PRODUCTION[role][label], run_id, revision,
                                               tools=native_tools.get(job), stages=stages[job])
        except INVALID as error:
            errors.append(f"{job}: {error}")
            qualification_outcomes.append(evidence_problem(error, "producer", "native_producer", producer=job))

    for name, system in QUALITY_PLATFORMS.items():
        job = "macos-presets" if name == "macos" else "quality-linux"
        expected = expected_quality[name]
        if not expected["phases"]["whole"]:
            if name == "macos":
                errors.append("macOS must retain mandatory analysis coverage")
            continue
        artifact = artifact_id(job, "analysis_artifact_id")
        if artifact and artifact in seen_artifacts:
            errors.append(f"{job}: duplicate artifact ID {artifact}")
        seen_artifacts.add(artifact)
        try:
            verify_analysis(quality_root / name / "analysis.json", expected, system, base, current, revision,
                            outputs[job].get("evidence_run_id"))
        except INVALID as error:
            errors.append(f"{job}: {error}")

    producers = {}
    for stage, job in DIFFERENTIAL_PRODUCERS.items():
        stage_name = "negative_tests" if stage == "negative" else f"differential_{stage}"
        outcome = outputs[job].get(f"{stage}_outcome") or "not_run"
        stages[job][stage_name] = outcome
        if outcome != "success":
            errors.append(f"{job}: {stage_name}={outcome}")
            qualification_outcomes.append(dict(
                status="failed" if outcome == "failure" else "unavailable",
                scope="build", producer=job, config=stage, stage=stage_name,
                reason=f"{job}: {stage_name}={outcome}"))
        artifact = artifact_id(job, f"{stage}_artifact_id")
        if artifact and artifact in seen_artifacts:
            errors.append(f"{job}: duplicate artifact ID {artifact} for {stage}")
            qualification_outcomes.append(dict(status="incompatible", scope="build", producer=job,
                                                config=stage, stage="artifact_identity",
                                                reason=f"{job}: duplicate artifact ID {artifact} for {stage}"))
        seen_artifacts.add(artifact)
        # Jobs reused by GitHub retain the outputs and attempt of their actual execution.
        run_id = outputs[job].get("evidence_run_id")
        producer = RUN_ID.fullmatch(run_id) if isinstance(run_id, str) else None
        if not (current and producer and current[1] == producer[1] and int(producer[2]) <= int(current[2])
                and current[3] == producer[3] == revision):
            errors.append(f"{job}: missing or invalid {stage} evidence run ID, attempt, or revision")
            qualification_outcomes.append(dict(
                status="incompatible" if run_id else "unavailable", scope="build", producer=job,
                config=stage, stage="producer_identity",
                reason=f"{job}: missing or invalid {stage} evidence run ID, attempt, or revision"))
            run_id = ""
        producers[stage] = StageEvidence(run_id, native_tools[job], fixture_artifact, artifact)

    report = aggregate(current_run, revision, jobs, negative_output=negative_output, producers=producers,
                       prerequisite_errors=errors, **paths)
    report["hosts"] = hosts
    report["job_stages"] = stages
    report["qualification_outcomes"].extend(qualification_outcomes)
    if matching_inputs:
        report["executable_inputs_sha256"] = producer_inputs
    return report


def ordinary_windows_reference(report, raw_needs, folder, binaries, validate, prefix, case, binary):
    """Reopen the additive native reference; ordinary producer validation stays authoritative."""
    try:
        needs = json.loads(raw_needs, object_pairs_hook=unique_keys)
        job = needs["windows-integer-reference"]
        outputs = job["outputs"]
        require(job["result"] == "success" and outputs[f"{prefix}_reference_outcome"] == "success",
                f"{prefix} native Windows reference stage did not succeed")
        run_id = outputs[f"{prefix}_evidence_run_id"]
        current, producer = RUN_ID.fullmatch(report["run_id"]), RUN_ID.fullmatch(run_id)
        require(current and producer and current[1] == producer[1]
                and int(producer[2]) <= int(current[2]) and producer[3] == current[3] == report["revision"],
                f"{prefix} native Windows producer identity differs")
        artifact = outputs[f"{prefix}_reference_artifact_id"]
        fixture = needs["windows-fixtures"]["outputs"]["fixture_artifact_id"]
        require(ARTIFACT_ID.fullmatch(artifact) and ARTIFACT_ID.fullmatch(fixture) and artifact != fixture,
                f"{prefix} native Windows artifact identity is invalid")
        other_artifacts = set()
        for name, dependency in needs.items():
            require(isinstance(dependency, dict), f"{prefix} reference has a malformed producer dependency")
            for key, value in field(dependency, "outputs", dict).items():
                if key.endswith("artifact_id") and (name, key) != ("windows-integer-reference", f"{prefix}_reference_artifact_id"):
                    require(isinstance(value, str), f"{prefix} reference has a malformed artifact identity")
                    other_artifacts.add(value)
        require(artifact not in other_artifacts, f"{prefix} reference reuses another producer artifact")
        evidence = validate(folder, binaries, report["revision"], run_id, fixture)
        for config, row in evidence.items():
            matched = [item for item in report["cases"] if item["fixture_id"] == case
                       and item["config"] == config]
            require(len(matched) == 1 and matched[0]["binary_sha256"] == row["inputs"][binary],
                    f"{prefix} reference and ordinary target use different PEs")
            row.update(run_id=run_id, artifact_id=artifact, fixture_artifact_id=fixture,
                       source_revision=report["revision"])
        return evidence
    except INVALID as error:
        report["errors"].append(f"{prefix} native Windows reference: {error}")
        report["gate"] = "failed"
        report["qualification_outcomes"].append(evidence_problem(error, "reference", f"{prefix}_windows"))


def imul_windows_reference(report, raw_needs, folder, binaries=diff.BINARIES, fixture="imul_immediate"):
    from functools import partial
    from reference import imul

    prefix = "imul" if fixture == "imul_immediate" else "memory_operands"
    evidence = ordinary_windows_reference(report, raw_needs, folder, binaries,
                                          partial(imul.validate, fixture=fixture), prefix,
                                          "arithmetic/" + fixture, fixture + ".exe")
    if evidence is not None:
        if fixture == "imul_immediate":
            report["imul_windows"] = evidence
        else:
            report.setdefault("memory_operands_windows", {})[fixture] = evidence


def workspace_windows_reference(report, raw_needs, folder, binaries=diff.BINARIES):
    from reference import workspace_reference

    evidence = ordinary_windows_reference(report, raw_needs, folder, binaries, workspace_reference.validate,
                                          'workspace', 'workspace/checked', 'workspace_checked.exe')
    if evidence is not None:
        report['workspace_windows'] = evidence


def hosted_qualification(report, required_claims, base_ref=None, *, hosted=True, memory_receipts=()):
    """Consume the owner's live result and apply the existing named-claim gate.

    Keep the selected derived forms, including their obligation details, in the
    acceptance record. This is reporting of evaluate()'s output, not another
    status evaluator or a reader of a previously exported evidence summary.
    """
    from qualification import (ASSOCIATIONS, BASELINE, evaluate, previous_baseline,
                               read_json as read_qualification, require_qualified)

    try:
        require(hosted, "instruction qualification requires fresh --jobs hosted validation")
        from qualification_evidence import CONFIGURATIONS, load_hosted_cases, load_memory_cases
        cases, metadata = load_hosted_cases(report)
        if memory_receipts:
            memory_cases, memory_metadata = load_memory_cases(memory_receipts, report["revision"], hosted=True)
            cases.update({name: case for name, case in memory_cases.items() if name.startswith("managed/")})
            metadata["managed_memory"] = memory_metadata
        previous = previous_baseline(base_ref) if base_ref else None
        result = evaluate(read_qualification(ASSOCIATIONS), cases, CONFIGURATIONS,
                          read_qualification(BASELINE), previous)
        result.update(mode="hosted-ordinary", evidence=metadata)
    except (ValueError, OSError, KeyError, TypeError, LookupError, subprocess.SubprocessError) as error:
        result = {"schema": "forge.instruction-qualification.v1", "mode": "hosted-ordinary",
                  "validation_failures": [str(error)], "forms": []}
    accepted = require_qualified(result, required_claims)
    forms = {form["id"]: form for form in result["forms"]}
    result["acceptance"] = {
        "required_claims": list(required_claims),
        "claims": [forms.get(name, {"id": name, "kind": None, "status": "unknown", "obligations": []})
                   for name in required_claims],
        "failures": list(result["validation_failures"]),
        "status": "failed" if not accepted or result["validation_failures"] else
                  "passed" if required_claims else "not-requested",
    }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", help="JSON GitHub needs context for all required CI jobs")
    parser.add_argument("--local-jobs", nargs=3, choices=("success", "failure", "skipped"))
    parser.add_argument("--comparison", choices=("success", "failure"), default="success")
    parser.add_argument("--qualification-report", type=Path,
                        help="emit bounded ordinary qualification from fresh hosted owner validation")
    parser.add_argument("--require-qualified", action="append", default=[], metavar="FORM_ID",
                        help="require this exact claim through fresh hosted validation; repeat for each claim")
    parser.add_argument("--workspace-windows", type=Path, help="raw native Windows workspace observations")
    parser.add_argument("--memory-event-receipt", type=Path, action="append", default=[],
                        help="reopen a raw managed owner receipt for joint instruction qualification; repeat per native preset")
    parser.add_argument("--imul-windows", type=Path, help="raw native Windows IMUL observation directory")
    parser.add_argument("--memory-operands-windows", type=Path, help="raw native Windows memory-operand observations")
    args = parser.parse_args()
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        reject_publication(step_summary)
    run_id = os.environ["FORGE_TEST_RUN_ID"]
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=diff.SUITE, text=True).strip()
    if args.jobs is not None:
        report = hosted_report(args.jobs, run_id, revision)
        if args.workspace_windows is not None:
            workspace_windows_reference(report, args.jobs, args.workspace_windows)
        if args.imul_windows is not None:
            imul_windows_reference(report, args.jobs, args.imul_windows)
        if args.memory_operands_windows is not None:
            from reference.imul import MEMORY_FIXTURES
            for fixture in MEMORY_FIXTURES:
                imul_windows_reference(report, args.jobs, args.memory_operands_windows / fixture, fixture=fixture)
    else:
        jobs = {"differential": args.comparison}
        if args.local_jobs:
            jobs = dict(zip(("macos", "windows-fixtures", "differential"), args.local_jobs))
        report = aggregate(run_id, revision, jobs, negative_output=NEGATIVE_OUTPUT)
    report["environment"] = "github-actions" if args.jobs is not None else "local"
    folder = diff.BUILD / "differential/coverage"
    reject_unowned(folder)
    folder.mkdir(parents=True, exist_ok=True)
    qualification_path = args.qualification_report
    if qualification_path is None and args.require_qualified:
        qualification_path = folder / "qualification.json"
    if qualification_path is not None:
        report["ordinary_gate"] = report["gate"]
        qualification = hosted_qualification(report, args.require_qualified,
                                             os.environ.get("FORGE_STYLE_BASE"), hosted=args.jobs is not None,
                                             memory_receipts=args.memory_event_receipt)
        report["qualification_acceptance"] = qualification["acceptance"]
        if qualification["acceptance"]["status"] == "failed":
            report["errors"].extend(f"instruction qualification: {failure}"
                                    for failure in qualification["acceptance"]["failures"])
            report["gate"] = "failed"
        try:
            require(qualification_path.resolve() != (folder / "coverage.json").resolve(),
                    "instruction qualification report must be separate from coverage.json")
            reject_unowned(qualification_path)
            qualification_path.parent.mkdir(parents=True, exist_ok=True)
            diff.write_json(qualification_path, qualification)
        except (OSError, ValueError) as error:
            report["errors"].append(f"instruction qualification report publication: {error}")
            report["gate"] = "failed"
    diff.write_json(folder / "coverage.json", report)
    summary = markdown(report)
    if step_summary:
        reject_publication(step_summary)
        with Path(step_summary).open("a") as stream:
            stream.write(summary)
    print(summary)
    return int(report["gate"] != "passed")


if __name__ == "__main__":
    sys.exit(main())
