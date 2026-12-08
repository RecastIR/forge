"""Read bounded qualification evidence through its existing authoritative owners.

This adapter owns observation names, not inputs, expected values or recorded
outcomes. CPU.3a keeps its original ledger and validator. Ordinary cases resolve
through the differential manifest/definition readers; a definition alone never
supplies execution evidence. No native execution or network access happens here.
"""

import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys

from manifests import field, load_catalog as manifest_catalog, unique_keys

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "docs/research/guest-instruction-qualification"
sys.path.insert(0, str(RESEARCH))
import pilot
from applicability import validate_independent_contract
from evidence_revisions import History, MissingEvidence, Observation, compare, sha256


def research_module(name, filename):
    """Keep the research reader's module name distinct from other validators."""
    spec = importlib.util.spec_from_file_location(name, RESEARCH / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pilot_evidence = research_module("cpu3a_qualification_evidence", "validate_evidence.py")
support_inventory = research_module("cpu3a_qualification_inventory", "inventory.py")

CONFIGURATIONS = {
    "forge-baseline": {"role": "target", "variant": "baseline",
                       "profile": "CPU.3a Forge Dev, macOS ARM64, LLVM 23.1.5"},
    "forge-o2": {"role": "target", "variant": "o2",
                 "profile": "CPU.3a Forge Dev, macOS ARM64, LLVM 23.1.5 opt -O2"},
    "unicorn": {"role": "reference", "variant": "reference",
                "profile": "CPU.3a Unicorn 2.1.4 x86-64 default CPU model"},
    "native-windows-x64": {"role": "reference", "variant": "reference",
                           "profile": "CPU.3a native Windows x64 sibling DLL"},
    "native-linux-x64": {"role": "supplementary", "variant": "reference",
                         "profile": "CPU.3a supplementary native Linux x64"},
}
for build in ("debug", "release"):
    for variant in ("baseline", "o2", "wine"):
        CONFIGURATIONS[f"differential-{build}-{variant}"] = {
            "role": "reference" if variant == "wine" else "target",
            "variant": "reference" if variant == "wine" else variant,
            "profile": f"Ordinary differential {build} fixture / {variant}",
        }

# These are bounded names for projections already declared by the case owners.
# They are not a decoder table or a second copy of case inputs/expectations.
PILOT_OBSERVATIONS = {
    "cpuq_add8": ("add-result8", "add-flags-six"),
    "cpuq_alias8": ("alias8-written-byte", "alias8-parent-preservation"),
    "cpuq_alias16": ("alias16-written-word", "alias16-parent-preservation"),
    "cpuq_alias32": ("alias32-result", "alias32-zero-extension"),
    "cpuq_shift32": ("shr-result32", "shr-flags-four"),
    "cpuq_sequence": ("cmp-carry-branch-result",),
    "cpuq_memory": ("stack-slot-readback",),
}
PILOT_LIMITATIONS = {
    "cpuq_add8": ["Only the returned byte and six flag projections are observed; no other register preservation."],
    "cpuq_alias8": ["Only RAX after the selected AH write is observed; no other register or flag preservation."],
    "cpuq_alias16": ["Only RAX after the selected AX write is observed; no other register or flag preservation."],
    "cpuq_alias32": ["Only RAX after the selected EAX write is observed; no other register or flag preservation."],
    "cpuq_shift32": ["No AF/OF observation; zero-count flags use the probe's declared CMP initialization."],
    "cpuq_sequence": ["Only the selected RAX result observes CMP carry through MOV/LEA/JB; no helper certification."],
    "cpuq_memory": ["Scalar stack-slot readback does not observe native stores, write sets, faults or partial commitment."],
}
ORDINARY_OBSERVATIONS = {
    "arithmetic/flag_add": ("add-flags-six",),
    "arithmetic/shift_dword": ("shr-result32", "shr-flags-four"),
    "arithmetic/observe_add_byte": ("add-result8", "add-flags-six", "add-parent-preservation",
                                    "add-source-preservation", "add-r8-preservation"),
    "arithmetic/observe_mov_ah": ("alias8-written-byte", "alias8-parent-preservation",
                                 "alias8-source-preservation", "alias8-r8-preservation", "alias8-preserved-arithmetic-flags"),
    "arithmetic/observe_mov_ax": ("alias16-written-word", "alias16-parent-preservation",
                                 "alias16-source-preservation", "alias16-r8-preservation", "alias16-preserved-arithmetic-flags"),
    "arithmetic/observe_mov_eax": ("alias32-result", "alias32-zero-extension",
                                  "alias32-source-preservation", "alias32-r8-preservation", "alias32-preserved-arithmetic-flags"),
    "arithmetic/observe_shr_dword": ("shr-result32", "shr-flags-four", "shr-parent-register",
                                    "shr-count-preservation", "shr-r8-preservation"),
    "arithmetic/sequence_alias": ("sequence-alias-composed-parent", "sequence-alias-source-preservation",
                                   "sequence-alias-later-dword-replacement", "sequence-alias-word-flags-six"),
    "arithmetic/sequence_carry_borrow": ("sequence-add-low-result", "sequence-adc-high-result",
                                          "sequence-sub-low-result", "sequence-sbb-high-result"),
    "arithmetic/sequence_flag_preserve": ("sequence-cmp-setb-parent", "sequence-cmp-source-preservation",
                                          "sequence-cmp-cmovb-result", "sequence-cmp-jb-result"),
    "arithmetic/sequence_shift": ("sequence-shr-parent", "sequence-shr-cmovz-result",
                                   "sequence-shr-adc-result", "sequence-shr-flags-four"),
    "arithmetic/sequence_join": ("sequence-join-merged-parent", "sequence-join-adc-result",
                                  "sequence-join-source-preservation", "sequence-join-adc-flags-six"),
    "arithmetic/sequence_stack": ("sequence-stack-call-readback", "sequence-stack-adjacent-slot",
                                   "sequence-stack-adc-result", "sequence-stack-adc-flags-six"),
}
ORDINARY_LIMITATIONS = {
    "arithmetic/flag_add": "The ADD destination byte is not returned.",
    "arithmetic/shift_dword": "AF/OF are not observed; zero-count flags use the ordinary fixture's CMP inputs.",
    "arithmetic/observe_add_byte": "Only CL <- CL+DL, its complete RCX parent, RDX source, initialized R8 and six arithmetic flags are projected.",
    "arithmetic/observe_mov_ah": "Only AH <- DL, complete RAX, RDX source, initialized R8 and six incoming arithmetic flags are projected.",
    "arithmetic/observe_mov_ax": "Only AX <- DX, complete RAX, RDX source, initialized R8 and six incoming arithmetic flags are projected.",
    "arithmetic/observe_mov_eax": "Only EAX <- EDX, complete RAX, RDX source, initialized R8 and six incoming arithmetic flags are projected.",
    "arithmetic/observe_shr_dword": "Only SHR EAX,CL, complete RAX, RCX count source, initialized R8 and CF/PF/ZF/SF are projected; AF/OF remain unobserved.",
    "arithmetic/sequence_alias": "Only the mixed-width composed parent, preserved source, later dword replacement and six ADD AX,1 flags are projected; no independent instruction certification.",
    "arithmetic/sequence_carry_borrow": "Only the low/high ADD/ADC and SUB/SBB results observe carry and borrow transfer; final arithmetic flags and other state are not claimed.",
    "arithmetic/sequence_flag_preserve": "Only CMP carry conveyed through MOV/LEA to SETB, CMOVB and JB, plus the named source, is observed; other flags and condition codes are outside scope.",
    "arithmetic/sequence_shift": "Only the SHR parent, CMOVZ/ADC downstream effects and CF/PF/ZF/SF are projected; dynamic AF/OF and broader register preservation remain unobserved.",
    "arithmetic/sequence_join": "Only the selected predecessor parent, downstream ADC result/flags and named source are projected; no general CFG or complete-state certificate.",
    "arithmetic/sequence_stack": "Only the overlapping private-slot readback through the supported internal helper, one adjacent slot and CF-dependent ADC result/flags are projected; no physical-store, complete memory-event, fault or general call-state claim.",
}
ORDINARY_POLICY = "exact-exit-stdout-stderr; no normalization"
PILOT_POLICY = "exact-u64-and-complete-stream; no result masks"
ADDITIONAL_APPLICABILITY_SCOPE = (".github", "tools", "requirements-build.txt", "conan")
HOSTED_RUN = re.compile(r"([1-9][0-9]*)-([1-9][0-9]*)-([0-9a-f]{40})\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")


def read_json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_keys)


def working_changes(paths, root=ROOT):
    """Include staged, unstaged, removed and new files in an explicit scope."""
    commands = (
        ["git", "diff", "--name-only", "--no-renames", "-z", "HEAD", "--", *paths],
        ["git", "ls-files", "--others", "--exclude-standard", "-z", "--", *paths],
    )
    names = set()
    for command in commands:
        raw = subprocess.check_output(command, cwd=root)
        names.update(name.decode() for name in raw.split(b"\0") if name)
    return sorted(names)


def source_applicability(receipt, target, history):
    observation = Observation(
        "CPU.3a selected capture", receipt["source_revision"],
        files=receipt["source_files"], trees=tuple(receipt["production_source_objects"]))
    original = compare(history, observation, target)
    additional = compare(history, Observation(
        "CPU.3b orchestration and toolchain applicability requirement", receipt["source_revision"],
        trees=ADDITIONAL_APPLICABILITY_SCOPE), target)
    states = {original["status"], additional["status"]}
    status = "unknown" if "unknown" in states else "changed" if "changed" in states else "unchanged"
    result = {"status": status, "original_scope": original, "additional_requirement": additional,
              "scope": "Original receipt scopes plus separately declared CPU.3b orchestration/toolchain applicability"}
    if result["status"] != "unknown" and history.commit(target) == history.commit("HEAD"):
        dirty = working_changes([*receipt["production_source_objects"], *receipt["source_files"],
                                 *ADDITIONAL_APPLICABILITY_SCOPE])
        if dirty:
            result["working_changes"] = dirty
            result["status"] = "changed"
    return result


def audit_support(target):
    path = RESEARCH / "support-inventory.json"
    data = read_json(path)
    # Preserve the original audit's own validation. Current equality is reported
    # separately: a changed identity is a reassessment trigger, not a defect.
    result = support_inventory.validate(path, data["baseline"])
    files = {row["path"]: row["sha256"] for row in data["source_identities"]}
    history = History(ROOT)
    applicability = compare(history, Observation("CPU.3a support inventory", data["baseline"], files), target)
    if history.commit(target) == history.commit("HEAD"):
        dirty = working_changes(list(files))
        if dirty:
            applicability["status"] = "changed"
            applicability["working_changes"] = dirty
    result["source_applicability"] = applicability
    return result


def pilot_case_catalog():
    # Structural inspection needs only the owned projection declarations. Do
    # not run the historical expectation generator (which needs Python 3.10).
    if set(pilot.FUNCTIONS) != set(PILOT_OBSERVATIONS):
        raise ValueError("CPU.3a case scope inventory differs from the frozen pilot catalog")
    cases = {}
    for name, (_, _, observes) in pilot.FUNCTIONS.items():
        cases[f"cpu3a/{name}"] = {
            "observations": list(PILOT_OBSERVATIONS[name]),
            "comparison_policy": PILOT_POLICY,
            "scope": observes,
            "limitations": [*PILOT_LIMITATIONS[name],
                            "Only the original bounded input vectors and encoded bodies are observed.",
                            "Retained artifact hashes are not independent execution attestation."],
            "configurations": {},
        }
    return cases


def missing_pilot(cases, reason, status="missing"):
    for name, case in cases.items():
        if not name.startswith("cpu3a/"):
            continue
        for backend in pilot_evidence.BACKENDS.values():
            for configuration in backend:
                case["configurations"][configuration] = {
                    "role": CONFIGURATIONS[configuration]["role"],
                    "status": status, "historical_status": status,
                    "provenance": {"ledger": "docs/research/guest-instruction-qualification/captures.json"},
                    "source_applicability": {"status": "unknown"},
                    "reason": reason,
                }


def load_pilot(cases, target):
    ledger_path = RESEARCH / "captures.json"
    try:
        if sys.version_info < (3, 10):
            raise MissingEvidence("The original CPU.3a historical producer requires Python 3.10 or newer; use Python 3.12.")
        # This is the single owner of historical producer replay, capture-ledger
        # selection, execution/artifact binding and frozen reference policy.
        validated = pilot_evidence.validate(ledger_path)
    except (MissingEvidence, FileNotFoundError) as error:
        reason = f"Incomplete historical evidence: {error}"
        missing_pilot(cases, reason, status="unavailable")
        return {"status": "incomplete", "reason": reason}

    raw_ledger = ledger_path.read_bytes()
    if sha256(raw_ledger) != validated["ledger_sha256"]:
        raise ValueError("CPU.3a capture ledger changed after validation")
    ledger = json.loads(raw_ledger, object_pairs_hook=unique_keys)
    selected = set(validated["selected_comparison"]["captures"])
    history = History(ROOT)
    for entry in ledger["captures"]:
        if entry["id"] not in selected:
            continue
        path = ledger_path.parent / entry["path"]
        raw = path.read_bytes()
        # Bind this second read to the bytes the ledger owner just validated.
        if sha256(raw) != entry["sha256"]:
            raise ValueError(f"CPU.3a receipt changed after validation: {entry['id']}")
        receipt = json.loads(raw, object_pairs_hook=unique_keys)
        applicability = source_applicability(receipt, target, history)
        for configuration in pilot_evidence.BACKENDS[receipt["mode"]]:
            for row in receipt["catalog"]:
                name = row["name"]
                case = cases[f"cpu3a/{name}"]
                pilot.require(case["comparison_policy"] == row["comparison"] and case["scope"] == row["observes"],
                              "CPU.3a scope or comparison differs from the original case owner")
                run = receipt["runs"][configuration][name]
                status = "passed"
                reason = "Validated original scalar observations and complete execution evidence."
                if applicability["status"] == "changed":
                    status = "stale"
                    reason = "Recorded source scope changed; reassessment is required, not a semantic regression finding."
                elif applicability["status"] != "unchanged":
                    status = "unavailable"
                    reason = "Current source applicability could not be established."
                cases[f"cpu3a/{name}"]["configurations"][configuration] = {
                    "role": CONFIGURATIONS[configuration]["role"],
                    "status": status, "historical_status": "passed",
                    "provenance": {
                        "capture_id": entry["id"],
                        "receipt": str(path.relative_to(ROOT)),
                        "receipt_sha256": entry["sha256"],
                        "source_revision": receipt["source_revision"],
                        "producer_sha256": receipt["producer_sha256"],
                        "catalog_sha256": receipt["catalog_sha256"],
                        "case_sha256": run["case_sha256"],
                        "reference_identity_sha256": receipt["reference_identity_sha256"],
                        "observations": run["observations"],
                        "validation_policy": validated["schema"],
                    },
                    "source_applicability": applicability,
                    "reason": reason,
                }
    return {
        "status": "validated",
        "ledger_sha256": validated["ledger_sha256"],
        "selected_comparison": validated["selected_comparison"],
        "historical_receipts": validated["historical_receipts"],
        "capture_outcomes": [{key: row[key] for key in ("id", "mode", "status", "backends")}
                             for row in validated["captures"]],
        "scope": validated["scope"],
    }


def ordinary_cases():
    # Use the existing definitions reader, including its enabled/configuration
    # checks. No fixture inputs, expected values or execution records are copied.
    from differential import CONFIGS, SUITE, case_definitions

    catalog = manifest_catalog(SUITE)
    definitions = case_definitions(catalog, SUITE / "cases.json")
    manifests = {row.case["id"]: row for row in catalog}
    result = {}
    for name, observations in ORDINARY_OBSERVATIONS.items():
        if name not in manifests:
            raise ValueError(f"unknown ordinary qualification case: {name}")
        manifest = manifests[name]
        configurations = {}
        for build in CONFIGS:
            definition = definitions.get((name, build))
            if definition is None or "blocked_reason" in definition:
                raise ValueError(f"ordinary qualification case is not enabled: {name}/{build}")
            for variant in ("baseline", "o2", "wine"):
                configuration = f"differential-{build}-{variant}"
                configurations[configuration] = {
                    "role": CONFIGURATIONS[configuration]["role"],
                    "status": "missing", "historical_status": "missing",
                    "provenance": {
                        "fixture_id": name,
                        "manifest": f"tests/differential/{manifest.path}",
                        "manifest_sha256": manifest.sha256,
                        "definition": "tests/differential/cases.json",
                        "definition_sha256": sha256(pilot.canonical(definition)),
                        "evidence_owner": "tests/differential/coverage_report.py",
                    },
                    "source_applicability": {"status": "unknown"},
                    "reason": "No retained ordinary execution artifacts are supplied to this bounded association adapter.",
                }
        specific_limit = ORDINARY_LIMITATIONS.get(name, "Only the case owner's explicitly declared projections apply.")
        result[f"differential/{name}"] = {
            "observations": list(observations),
            "comparison_policy": ORDINARY_POLICY,
            "scope": manifest.case["description"],
            "limitations": [
                "An enabled ordinary case is a reusable definition, not passing execution evidence.",
                "Only scalar return streams and process completion are compared; no complete architectural state.",
                "Wine is the ordinary reference mechanism; no native Windows observation is inferred.",
                "Inputs and expected streams remain owned by the existing fixture manifest.",
                specific_limit,
            ],
            "configurations": configurations,
        }
    return result


def load_catalog():
    """Resolve case scopes without validating or promoting historical evidence."""
    cases = pilot_case_catalog()
    reason = "Historical evidence not validated in structural-only mode."
    missing_pilot(cases, reason)
    cases.update(ordinary_cases())
    return cases, {
        "mode": "structural-only", "pilot": {"status": "not-run", "reason": reason},
        "incomplete": False,
        "ordinary_evidence": "Case definitions only; no retained execution evidence imported.",
    }


def load_cases(target="HEAD"):
    """Return evidence-derived cases and metadata; contradictions reject loading.

    Missing history is explicit unavailable evidence. Current source changes
    yield stale applicability while retaining historical success separately.
    Callers cannot bypass historical validation or supply asserted success rows.
    """
    cases, metadata = load_catalog()
    metadata["mode"] = "historical-validation"
    try:
        metadata["pilot"] = load_pilot(cases, target)
    except FileNotFoundError as error:
        reason = f"Incomplete historical evidence: {error}"
        missing_pilot(cases, reason, status="unavailable")
        metadata["pilot"] = {"status": "incomplete", "reason": reason}
    try:
        metadata["support_audit"] = audit_support(target)
    except (MissingEvidence, FileNotFoundError) as error:
        metadata["support_audit"] = {"status": "incomplete", "reason": str(error)}
    metadata["incomplete"] = any(metadata[name].get("status") == "incomplete"
                                 for name in ("pilot", "support_audit"))
    metadata["target"] = target
    try:
        metadata["target_revision"] = History(ROOT).commit(target)
    except MissingEvidence as error:
        metadata.update(incomplete=True, target_revision=None, target_error=str(error))
    return cases, metadata


def load_independent_cases(input_directory, receipt_paths, target="HEAD", required_contract=None):
    """Use fresh pilot captures through their owner, without importing history.

    The cpu3a/ identifiers name the unchanged seven case definitions. Independent
    executions have new source/producer/receipt identities; the historical
    ledger and receipts are neither read nor replaced by this path. A deliberate
    failure control retains every execution outcome but supplies no positive
    instruction evidence from its instrumented target capture.
    """
    cases, metadata = load_catalog()
    input_directory = Path(input_directory)
    input_raw = (input_directory / "input.json").read_bytes()
    provenance = json.loads(input_raw, object_pairs_hook=unique_keys)
    pilot.validate_input_provenance(provenance, input_directory)
    contract = validate_independent_contract(provenance, required=required_contract)
    pilot.require(receipt_paths, "independent qualification needs at least one actual capture")
    metadata.update(mode="independent-pilot", target=target, target_revision=History(ROOT).commit(target),
                    pilot={"status": "not-imported", "reason": "Original historical receipts remain unchanged."},
                    independent_inputs_sha256=sha256(input_raw), independent_captures=[],
                    independent_contract=contract, required_independent_contract=required_contract)
    for name, case in cases.items():
        if not name.startswith("cpu3a/"):
            continue
        for outcome in case["configurations"].values():
            outcome["reason"] = "No independent capture was supplied for this configuration; historical evidence is not substituted."
            outcome["provenance"] = {}
    seen = set()
    required = {"forge-baseline", "forge-o2", "unicorn", "native-windows-x64"}
    complete = True
    for path in receipt_paths:
        raw = Path(path).read_bytes()
        receipt = json.loads(raw, object_pairs_hook=unique_keys)
        owner_complete = pilot.validate_independent_receipt(receipt, provenance, artifact_directory=Path(path).parent)
        pilot.require(receipt["input_sha256"] == sha256(input_raw), "independent input changed after validation")
        backends = set(receipt["runs"])
        pilot.require(not seen & backends, "independent captures duplicate an execution configuration")
        seen.update(backends)
        applicability = source_applicability(receipt, target, History(ROOT))
        control = receipt.get("testing_control")
        if backends & required:
            complete = complete and owner_complete and not control and applicability["status"] == "unchanged"
        else:
            # Linux is supplementary. Its absence, unavailability or stale
            # success cannot make the four-configuration cohort incomplete;
            # an actual unsuccessful observation still remains a blocker.
            complete = complete and not any(
                run["status"] in ("failed", "semantic-mismatch", "timeout")
                for rows in receipt["runs"].values() for run in rows.values())
        metadata["independent_captures"].append({
            "receipt": str(path), "receipt_sha256": sha256(raw), "mode": receipt["mode"],
            "receipt_schema": receipt["schema"],
            "producer_contract": contract,
            "status": receipt["status"], "testing_control": control,
            "source_revision": receipt["source_revision"], "producer_sha256": receipt["producer_sha256"],
            "source_applicability": applicability, "target_setup": receipt.get("target_setup"),
        })
        for configuration, runs in receipt["runs"].items():
            for name, run in runs.items():
                status = {"completed": "passed", "failed": "failed", "semantic-mismatch": "failed",
                          "timeout": "failed", "unavailable": "unavailable", "not-run": "missing"}[run["status"]]
                execution_status = status
                reason = run.get("failure") or run.get("reason") or "Independent owner validated exact observations and execution."
                if status == "passed" and control:
                    status = "missing"
                    reason = "Completed execution belongs to a deliberate failure control; it is retained but is not positive qualification evidence."
                historical = status
                if status == "passed" and applicability["status"] != "unchanged":
                    status = "stale" if applicability["status"] == "changed" else "unavailable"
                    reason = "Independent execution is retained, but current source applicability requires reassessment."
                cases[f"cpu3a/{name}"]["configurations"][configuration] = {
                    "role": CONFIGURATIONS[configuration]["role"], "status": status,
                    "historical_status": historical, "execution_status": execution_status,
                    "source_applicability": applicability, "reason": reason,
                    "provenance": {
                        "receipt": str(path), "receipt_sha256": sha256(raw),
                        "source_revision": receipt["source_revision"], "producer_sha256": receipt["producer_sha256"],
                        "input_sha256": receipt["input_sha256"], "case_sha256": run["case_sha256"],
                        "execution_outcome": run, "testing_control": control,
                        "validation_policy": f"{receipt['schema']} owner validation",
                        "producer_contract": contract,
                        **({"target_setup": receipt["target_setup"]}
                           if configuration in ("forge-baseline", "forge-o2") and "target_setup" in receipt else {}),
                    },
                }
    metadata["missing_independent_configurations"] = sorted(required - seen)
    metadata["incomplete"] = not complete or bool(required - seen)
    return cases, metadata


def hosted_producer(report, build, revision):
    """Bind a freshly verified producer to the configuration being associated."""
    producer = field(field(report, "producers", dict), build, dict)
    current = HOSTED_RUN.fullmatch(field(report, "run_id", str))
    actual = HOSTED_RUN.fullmatch(field(producer, "run_id", str))
    pilot.require(current and actual and current[1] == actual[1] and int(actual[2]) <= int(current[2])
                  and current[3] == actual[3] == revision,
                  f"ordinary {build}: producer run, revision or attempt differs from hosted validation")
    for key in ("artifact_id", "fixture_artifact_id"):
        pilot.require(re.fullmatch(r"[1-9][0-9]*", field(producer, key, str)),
                      f"ordinary {build}: missing {key}")
    tools = field(producer, "native_tools", dict)
    pilot.require(set(tools) == {"forge", "recovery_contract", "lift_contract"}
                  and all(isinstance(value, str) and SHA256.fullmatch(value) for value in tools.values()),
                  f"ordinary {build}: incompatible native producer identities")
    role = "sanitize" if build == "debug" else "dev"
    host = field(field(report, "hosts", dict), role, dict)
    pilot.require(host.get("system") == "Darwin" and host.get("architecture") == "arm64",
                  f"ordinary {build}: incompatible native producer platform")
    stages = field(field(report, "job_stages", dict), f"macos-{role}", dict)
    pilot.require(stages.get(f"differential_{build}") == "success",
                  f"ordinary {build}: differential execution was missing, skipped or failed")
    summary = field(field(report, "configurations", dict), build, dict)
    fixture_build = field(summary, "build", dict)
    pilot.require(fixture_build.get("build_config") == build and fixture_build.get("reproducible") is True,
                  f"ordinary {build}: fixture build configuration differs")
    return producer, host, fixture_build


def hosted_case(row, case, build, producer):
    """Check association inputs, leaving execution validation with coverage_report."""
    from differential import STAGES, VARIANTS

    pilot.require(row.get("status") == "passed" and row.get("executed") is True
                  and row.get("reference_status") == "validated" and row.get("scope") == "function"
                  and row.get("target") == "macos-arm64", "ordinary case lacks successful bounded owner evidence")
    stages = field(row, "stages", dict)
    pilot.require(set(stages) == set(STAGES) and all(value == "passed" for value in stages.values()),
                  "ordinary case has missing or unsuccessful execution stages")
    pilot.require(row.get("forge_sha256") == producer["native_tools"]["forge"],
                  "ordinary case differs from its verified native producer")
    for key in ("binary_sha256", "validated_result_sha256"):
        pilot.require(SHA256.fullmatch(field(row, key, str)), f"ordinary case lacks {key}")
    reference = field(row, "reference", dict)
    expected = case["configurations"][f"differential-{build}-wine"]["provenance"]
    pilot.require(reference.get("execution_backend") == "wine"
                  and reference.get("container_platform") == "linux/amd64"
                  and reference.get("manifest_sha256") == expected["manifest_sha256"]
                  and reference.get("manifest_file") == expected["manifest"].removeprefix("tests/differential/")
                  and reference.get("path") == f"{build}/{expected['fixture_id']}",
                  "ordinary case reference mechanism, manifest or configuration differs")
    pilot.require(SHA256.fullmatch(field(reference, "result_sha256", str))
                  and field(reference, "wine_version", str) and field(reference, "runner_version", str)
                  and re.fullmatch(r"sha256:[0-9a-f]{64}", field(reference, "container_image_id", str)),
                  "ordinary case lacks validated reference identities")
    variants = field(row, "variant_artifacts", dict)
    pilot.require(set(variants) == set(VARIANTS), "ordinary case lacks distinct baseline/O2 artifacts")
    for variant, artifacts in variants.items():
        pilot.require(set(artifacts) == {"canonical_ir_sha256", "compiler_ir_sha256"}
                      and all(isinstance(value, str) and SHA256.fullmatch(value) for value in artifacts.values()),
                      f"ordinary {variant}: incomplete artifact identities")
    canonical = variants["baseline"]["canonical_ir_sha256"]
    pilot.require(variants["baseline"]["compiler_ir_sha256"] == canonical
                  and variants["o2"]["canonical_ir_sha256"] == canonical,
                  "ordinary baseline/O2 canonical IR bindings differ")


def owner_configurations(outcome):
    """Map an owner's explicit scope, without inferring a failed variant."""
    build = outcome.get("config")
    producer = outcome.get("producer")
    if build is None:
        build = {"macos-dev": "release", "macos-sanitize": "debug"}.get(producer)
    builds = [build] if build in ("debug", "release") else []
    if not builds and producer == "windows-fixtures":
        builds = ["debug", "release"]
    variants = ["baseline", "o2", "wine"]
    if outcome["scope"] == "fixture-variant":
        variant = outcome.get("variant")
        pilot.require(variant in ("baseline", "o2"), "ordinary owner negative evidence has unknown variant")
        variants = [variant]
    elif outcome["scope"] == "reference":
        variants = ["wine"]
    elif producer in ("macos-dev", "macos-sanitize"):
        variants = ["baseline", "o2"]
    return [f"differential-{build}-{variant}" for build in builds for variant in variants]


def negative_owner_outcomes(owner):
    """Read negative facts produced by the existing execution validator only."""
    outcomes = owner.get("qualification_outcomes", [])
    pilot.require(isinstance(outcomes, list), "ordinary owner negative outcomes must be a list")
    for outcome in outcomes:
        pilot.require(isinstance(outcome, dict) and outcome.get("status") in {"failed", "unavailable", "incompatible"}
                      and outcome.get("scope") in {"producer", "build", "fixture-build", "fixture-variant", "reference"},
                      "ordinary owner negative evidence has unknown status or scope")
        field(outcome, "stage", str)
        field(outcome, "reason", str)
    return outcomes


def failed_hosted_cases(report, selected, cases):
    """Preserve established negatives, keeping broader failures out of variants.

    A hosted stage failure does not establish that every fixture, variant or
    individual projected effect failed. Case-level owner outcomes retain that
    wider attribution; the qualification evaluator consumes the failed required
    boundary separately. Passing rows remain unavailable after any owner failure.
    """
    broad = negative_owner_outcomes(report)
    for name, case in cases.items():
        if not name.startswith("differential/"):
            continue
        case["owner_outcomes"] = []
        for outcome in case["configurations"].values():
            outcome.update(status="unavailable", historical_status="unavailable",
                           reason="Hosted owner gate failed; no positive evidence imported. See ordinary_owner for exact failures.")
        fixture = name.removeprefix("differential/")
        relevant = [outcome for outcome in broad if outcome.get("fixture_id", fixture) == fixture]
        for outcome in relevant:
            configurations = owner_configurations(outcome)
            if configurations:
                case["owner_outcomes"].append({**outcome, "configurations": configurations})
        for row in selected:
            if row.get("fixture_id") != fixture:
                continue
            build = row.get("config")
            if build not in ("debug", "release"):
                continue
            outcomes = negative_owner_outcomes(row)
            # Older in-memory owner rows can establish an overall semantic
            # mismatch without recording which baseline/O2 comparison failed.
            # Keep it at fixture/build scope; never parse its prose for a variant.
            if not outcomes and row.get("status") == "failed":
                outcomes = [dict(status="failed", scope="fixture-build", stage="comparison",
                                 fixture_id=fixture, config=build,
                                 reason=row.get("reason") or "Validated owner comparison failed.")]
            for outcome in outcomes:
                pilot.require(outcome.get("fixture_id") == fixture and outcome.get("config") == build,
                              "ordinary owner negative evidence differs from its case/configuration")
                configurations = owner_configurations(outcome)
                blockers = [fact for fact in case["owner_outcomes"]
                            if fact["status"] in {"incompatible", "unavailable"}
                            and set(configurations) & set(fact["configurations"])]
                if blockers:
                    # Exact original diagnostics remain in ordinary_owner. A
                    # contradictory/missing producer cannot attest a new failure.
                    continue
                if outcome["scope"] not in {"fixture-variant", "reference"}:
                    case["owner_outcomes"].append({**outcome, "configurations": configurations})
                    continue
                for configuration in configurations:
                    target = case["configurations"][configuration]
                    target.update(status=outcome["status"], historical_status=outcome["status"],
                                  reason=outcome["reason"], failure_scope=outcome["scope"],
                                  observation_scope="Owner failure is scoped to this fixture/configuration, not individual projected effects.")
                    target["provenance"].update(owner_run_id=report.get("run_id"),
                                                source_revision=report.get("revision"),
                                                owner_outcome=outcome)


def load_hosted_cases(report):
    """Associate the coverage owner's fresh, in-memory hosted result only.

    Called by coverage_report after hosted_report has reopened and validated all
    native, reference, producer and stage artifacts. There is deliberately no
    summary-file input, local success shortcut or alternative receipt reader.
    A failed overall gate imports no passing ordinary evidence; its exact owner
    failures remain available without guessing which unvalidated variant failed.
    """
    pilot.require(report.get("environment") == "github-actions", "ordinary qualification requires hosted owner validation")
    cases, metadata = load_catalog()
    metadata["mode"] = "hosted-ordinary"
    metadata["ordinary_evidence"] = "Fresh existing hosted coverage owner validation; no summary-file import."
    selected = [row for row in field(report, "cases", list) if row.get("fixture_id") in ORDINARY_OBSERVATIONS]
    metadata["ordinary_owner"] = {
        "gate": report.get("gate"), "revision": report.get("revision"), "run_id": report.get("run_id"),
        "errors": list(field(report, "errors", list)),
        "jobs": report.get("jobs", {}), "job_stages": report.get("job_stages", {}),
        "qualification_outcomes": report.get("qualification_outcomes", []),
        "case_outcomes": [{key: row[key] for key in ("fixture_id", "config", "status", "reason", "stages",
                                                     "reference_status", "qualification_outcomes", "recorded_failure") if key in row}
                          for row in selected],
    }
    if report.get("gate") != "passed":
        pilot.require(report.get("gate") == "failed", "ordinary owner has an unknown gate outcome")
        failed_hosted_cases(report, selected, cases)
        metadata["incomplete"] = True
        return cases, metadata

    revision = History(ROOT).commit("HEAD")
    pilot.require(report.get("revision") == revision, "ordinary owner source revision differs from current HEAD")
    pilot.require(report.get("schema_version") == 1 and report.get("target") == "macos-arm64"
                  and not report["errors"], "ordinary owner result is incomplete or incompatible")
    jobs = field(report, "jobs", dict)
    pilot.require({"macos-dev", "macos-sanitize", "windows-fixtures"} <= jobs.keys()
                  and all(outcome == "success" for outcome in jobs.values()),
                  "ordinary owner has missing, skipped or failed producers")
    source_scope = (*pilot.SOURCE_SCOPE, *ADDITIONAL_APPLICABILITY_SCOPE)
    dirty = working_changes(source_scope)
    pilot.require(not dirty, f"ordinary owner requires clean applicable sources: {', '.join(dirty)}")
    metadata.update(target="HEAD", target_revision=revision)

    index = {}
    for row in selected:
        key = (field(row, "fixture_id", str), field(row, "config", str))
        pilot.require(key not in index, f"duplicate ordinary owner case/configuration: {key}")
        index[key] = row
    expected = {(name, build) for name in ORDINARY_OBSERVATIONS for build in ("debug", "release")}
    pilot.require(set(index) == expected, "ordinary owner is missing or has incompatible case configurations")
    seen_artifacts, fixture_artifacts = set(), set()
    for build in ("debug", "release"):
        producer, host, fixture_build = hosted_producer(report, build, revision)
        artifact = producer["artifact_id"]
        pilot.require(artifact not in seen_artifacts and artifact != producer["fixture_artifact_id"],
                      "ordinary owner reuses incompatible producer artifacts")
        seen_artifacts.add(artifact)
        fixture_artifacts.add(producer["fixture_artifact_id"])
        for name in ORDINARY_OBSERVATIONS:
            row, case = index[name, build], cases[f"differential/{name}"]
            hosted_case(row, case, build, producer)
            for variant in ("baseline", "o2", "wine"):
                configuration = f"differential-{build}-{variant}"
                outcome = case["configurations"][configuration]
                outcome.update(status="passed", historical_status="passed",
                               source_applicability={"status": "unchanged", "recorded_revision": revision,
                                                     "target_revision": revision, "scope": list(source_scope)},
                               reason="Existing hosted coverage owner validated complete execution and exact comparison.")
                outcome["provenance"].update(
                    source_revision=revision, owner_run_id=report["run_id"], producer=producer,
                    native_host=host, fixture_build=fixture_build, binary_sha256=row["binary_sha256"],
                    reference=row["reference"], validated_result_sha256=row["validated_result_sha256"],
                    variant=variant, variant_artifacts=row["variant_artifacts"].get(variant))
    pilot.require(len(fixture_artifacts) == 1, "ordinary cases use different fixture artifact publications")
    return cases, metadata
