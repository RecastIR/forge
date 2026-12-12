"""Read bounded qualification evidence through its existing authoritative owners.

This adapter owns observation names, not inputs, expected values or recorded
outcomes. CPU.3a keeps its original ledger and validator. Ordinary cases resolve
through the differential manifest/definition readers; a definition alone never
supplies execution evidence. No native execution or network access happens here.
"""

import importlib.util
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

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
    for variant in ("baseline", "o2", "wine", "windows"):
        CONFIGURATIONS[f"differential-{build}-{variant}"] = {
            "role": "reference" if variant in {"wine", "windows"} else "target",
            "variant": "reference" if variant in {"wine", "windows"} else variant,
            "profile": f"Ordinary differential {build} fixture / {variant}",
        }
for preset in ("dev", "sanitize"):
    for variant in ("baseline", "o2"):
        CONFIGURATIONS[f"managed-{preset}-{variant}"] = {
            "role": "target", "variant": variant,
            "profile": f"Existing guest_process CTest, macOS ARM64 {preset} / {variant}",
        }
CONFIGURATIONS["managed-contract-reference"] = {
    "role": "reference", "variant": "reference",
    "profile": "Independent byte/effect formulas for Forge's bounded managed contract; separate fresh Unicorn controls",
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
    "arithmetic/imul_immediate": ("imul-result32", "imul-zero-extension", "imul-cf-of",
                                  "imul-source-preservation", "imul-gpr-preservation", "imul-stack-preservation"),
}
MEMORY_FORMS = ("and32mi", "cmp32mr", "cmp32mi", "cmp64mi32", "or32rm")
for _form in MEMORY_FORMS:
    ORDINARY_OBSERVATIONS["arithmetic/memory_" + _form] = (
        _form + "-result", _form + "-defined-flags", _form + "-memory-preservation",
        _form + "-gpr-preservation", _form + "-stack-preservation", _form + "-conditional-consumers")

ORDINARY_LIMITATIONS = {
    "arithmetic/imul_immediate": "Twenty explicit IMUL32rri vectors and 17 projections per vector; arithmetic undefined flags are excluded. No memory-source or neighboring width/encoding claim.",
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
            for variant in (("baseline", "o2", "wine", "windows") if name == "arithmetic/imul_immediate" or name.startswith("arithmetic/memory_")
                            else ("baseline", "o2", "wine")):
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


def managed_owner():
    """The integration suite owns selected inputs and expected managed outcomes."""
    import sys as import_sys

    directory = ROOT / "tests/integration"
    if str(directory) not in import_sys.path:
        import_sys.path.insert(0, str(directory))
    import memory_events
    return memory_events


def managed_cases():
    """Definitions alone never fill a native execution cell."""
    owner = managed_owner()
    configurations = [name for name in CONFIGURATIONS if name.startswith("managed-")]
    return {
        "managed/" + name: {
            "observations": list(family["observations"]),
            "comparison_policy": owner.COMPARISON_POLICY,
            "scope": family["scope"],
            "limitations": list(family["limitations"]),
            "configurations": {
                config: {"status": "missing", "historical_status": "missing", "provenance": {},
                         "source_applicability": {"status": "unknown"},
                         "reason": "No validated managed memory-event owner receipt was supplied."}
                for config in configurations},
        } for name, family in owner.FAMILIES.items()
    }


# The reviewed v1 producer is retained for historical reading only. A supplied
# schema label cannot downgrade a newer producer to that weaker contract.
_MANAGED_V1_PRODUCER = "dec7e60fdc926f406a8fdc31353487dbfc23cf9bd13d57f3b9cf70e966538c67"
# The published pre-HOST.1 v2 producer recorded 26 sources, without native recipes.
_MANAGED_V2_PRE_HOST_EMITTER = (
    "edb2a8a21ef9efc4834fa636078073f08b1741bc1c8fee162a7fcdc60f324265",
    "60785c4dd82380387111fad9734bdc3a66fff206a600f445d8caf9071aba15e5",
)
# The published HOST.1-era producer recorded 30 sources, before EXEC.2b startup.
_MANAGED_V2_PRE_EXEC_EMITTER = (
    "92c69006280e993eb72b7c9e4fe8abb49533181936c3698fad1f81387866add1",
    "60785c4dd82380387111fad9734bdc3a66fff206a600f445d8caf9071aba15e5",
)
# Proposed A1.CPU.2 catalog extension; retained source transition requires maintainer review.
_MANAGED_MEMORY_OPERAND_EMITTER = ("8684dd4d5fbab5644d492fa6999606395f4b975526bae7f1b44d2a7a96369b35",
                                   "64abcc4e5dff7cc46c0c9d9f5bdd18016d78ee52509e1de26c6ad6b390d9d21d")


# CI.6 separates the command layouts without reducing the CPU2 reference.
_MANAGED_SPLIT_EMITTER = ("0814dffe82149cbc1c7e16f70d53dd3122fd1fd2398ae13f96e44da44d596ae6",
                          "d1391c9b853310c96a6baff44f9adfe28ba257d87c4289605c64ad1ad67b96c6")


def memory_emitter(receipt):
    sources = receipt.get("source_files", {})
    return tuple(sources.get("tests/integration/" + name) for name in ("memory_events.py", "test_process.py"))


# Updated only with the reviewed recorder/test_process source transition.
_MANAGED_V2_EMITTERS = {
    _MANAGED_SPLIT_EMITTER,
    _MANAGED_MEMORY_OPERAND_EMITTER,
    _MANAGED_V2_PRE_HOST_EMITTER,
    _MANAGED_V2_PRE_EXEC_EMITTER,
    ("4b3ce5b95673cf93788d715f0027a6c204ec254ffb2f63742e3cd29292e45592",
     "006d277805f92eac06cfe030be5d4b74a5c14824e62b43c944f9a69c7a409e34"),
    # MEM.G10 adds a writable-code rejection test outside the managed recorder.
    ("4b3ce5b95673cf93788d715f0027a6c204ec254ffb2f63742e3cd29292e45592",
     "64abcc4e5dff7cc46c0c9d9f5bdd18016d78ee52509e1de26c6ad6b390d9d21d"),
}


def memory_families(receipt):
    owner = managed_owner()
    if memory_emitter(receipt) in (_MANAGED_MEMORY_OPERAND_EMITTER, _MANAGED_SPLIT_EMITTER):
        return tuple(owner.FAMILIES)
    return owner.LEGACY_FAMILIES


def memory_producer_contract(receipt):
    """Recognize the source-bound format before dispatching its interpretation."""
    owner = managed_owner()
    sources = field(receipt, "source_files", dict)
    pilot.require(all(type(value) is str and SHA256.fullmatch(value) for value in sources.values()),
                  "managed producer has invalid source identities")
    if owner.digest(sources) == _MANAGED_V1_PRODUCER:
        expected = owner.LEGACY_SCHEMA
    else:
        emitter = memory_emitter(receipt)
        if emitter not in _MANAGED_V2_EMITTERS:
            raise MissingEvidence("managed producer contract requires review: unrecognized recorder source identity")
        expected = owner.SCHEMA
    pilot.require(receipt.get("schema") == expected,
                  "managed producer source requires receipt schema " + expected)
    return "v1" if expected == owner.LEGACY_SCHEMA else "v2"


def memory_file_identity(item, label):
    """A stage snapshot identifies its actual path and the bytes at that boundary."""
    pilot.require(isinstance(item, dict) and set(item) == {"path", "sha256", "size"}
                  and type(item["path"]) is str and bool(item["path"])
                  and type(item["sha256"]) is str and SHA256.fullmatch(item["sha256"])
                  and type(item["size"]) is int and item["size"] >= 0,
                  f"{label}: incomplete managed file boundary")
    return item


def memory_artifact(receipt_path, item, label):
    """Read an artifact only inside this retained owner capture."""
    pilot.require(isinstance(item, dict) and set(item) in
                  ({"path", "sha256", "size"}, {"path", "sha256", "size", "source"}),
                  f"{label}: incomplete managed artifact identity")
    relative = Path(field(item, "path", str))
    pilot.require(not relative.is_absolute() and ".." not in relative.parts and str(relative) != ".",
                  f"{label}: artifact path escapes its capture")
    root = receipt_path.parent.resolve()
    path = (root / relative).resolve()
    pilot.require(root in path.parents, f"{label}: artifact resolves outside its capture")
    data = path.read_bytes()
    pilot.require(type(item["size"]) is int and item["size"] == len(data)
                  and item["sha256"] == sha256(data), f"{label}: retained artifact identity differs")
    if "source" in item:
        source = memory_file_identity(item["source"], label + "/publication source")
        pilot.require((source["sha256"], source["size"]) == (item["sha256"], item["size"]),
                      f"{label}: publication source and retained copy differ")
    return data


def memory_publication(path, item, label, produced=None):
    """Bind a retained copy to a boundary snapshot, without equating archive paths."""
    data = memory_artifact(path, item, label)
    source = memory_file_identity(item.get("source"), label + "/publication source")
    if produced is not None:
        pilot.require(source == produced, f"{label}: publication differs from its producing stage")
    return data, source


def memory_command_files(row, inputs, outputs, label):
    """Check observed file boundaries against the actual command argument roles."""
    input_paths = {os.path.normpath(path) for path in inputs.values()}
    output_paths = {os.path.normpath(path) for path in outputs.values()}
    pilot.require(not input_paths & output_paths, f"{label}: stage input/output path collision")
    pilot.require(type(row.get("started")) is bool, f"{label}: command launch outcome is missing")
    pilot.require(row["started"] or (row["returncode"] is None and not row["timed_out"]
                  and (row.get("boundary_error") or row.get("infrastructure_error"))),
                  f"{label}: command result contradicts its launch outcome")
    successful = (row["started"] and row["returncode"] == 0 and not row["timed_out"]
                  and not row.get("infrastructure_error") and not row.get("boundary_error"))
    before, after, produced = (field(row, name, dict) for name in ("inputs", "inputs_after", "outputs"))
    pilot.require(not row["started"] or set(before) == set(inputs),
                  f"{label}: launched command lacks complete input snapshots")
    pilot.require(row["started"] or not produced, f"{label}: unlaunched command claims produced files")
    pilot.require(not row["started"] or row.get("boundary_error") or set(after) == set(inputs),
                  f"{label}: missing post-execution input has no boundary failure")
    for recorded, expected, boundary in ((before, inputs, "input"), (after, inputs, "input after"),
                                         (produced, outputs, "output")):
        pilot.require(set(recorded) <= set(expected) and (not successful or set(recorded) == set(expected)),
                      f"{label}: incomplete or unexpected {boundary} bindings")
        for role, item in recorded.items():
            actual = memory_file_identity(item, f"{label}/{boundary}/{role}")
            pilot.require(actual["path"] == expected[role],
                          f"{label}: {boundary} path differs from the actual command")
    for boundary in (list(before.values()), [*after.values(), *produced.values()]):
        identities = {}
        for item in boundary:
            path, identity = os.path.normpath(item["path"]), (item["sha256"], item["size"])
            pilot.require(path not in identities or identities[path] == identity,
                          f"{label}: inconsistent identities for the same path at a file boundary")
            identities[path] = identity
    pilot.require(not successful or before == after, f"{label}: input changed during the producing stage")
    if not row.get("boundary_error"):
        for role in set(before) & set(after):
            pilot.require(before[role] == after[role], f"{label}: input changed during the producing stage")
    return before, produced


def memory_consumes(row, role, expected, label):
    """A consumer must see the same path/content identity its producer established."""
    if role in row["inputs"]:
        pilot.require(row["inputs"][role] == expected, f"{label}: consumed bytes differ from their producing stage")


def memory_commands(commands, stages, label):
    """A crash or timeout remains an execution failure, never a guest fault."""
    pilot.require(isinstance(commands, list), f"{label}: missing raw command outcomes")
    pilot.require([row.get("stage") for row in commands] == stages[:len(commands)]
                  and len(commands) <= len(stages), f"{label}: unexpected command ordering")
    failure = None
    for row in commands:
        pilot.require(failure is None, f"{label}: execution continues after a failed producer")
        argv = row.get("argv")
        pilot.require(isinstance(argv, list) and argv and all(type(value) is str and value for value in argv),
                      f"{label}: missing command arguments")
        pilot.require(type(row.get("timed_out")) is bool
                      and type(row.get("seconds")) in (int, float) and math.isfinite(row["seconds"])
                      and row["seconds"] >= 0 and type(row.get("timeout_seconds")) in (int, float)
                      and 0 < row["timeout_seconds"] <= 60, f"{label}: invalid command bounds")
        pilot.require(type(row.get("stdout")) is str and type(row.get("stderr")) is str,
                      f"{label}: incomplete command streams")
        code = row.get("returncode")
        pilot.require(code is None or type(code) is int, f"{label}: invalid exit status")
        pilot.require(not row["timed_out"] or code is None, f"{label}: timeout contradicts completed exit status")
        pilot.require(code is not None or row["timed_out"] or row.get("infrastructure_error") or row.get("boundary_error"),
                      f"{label}: missing exit status has no execution failure")
        if "started" in row:
            pilot.require(type(row["started"]) is bool and (row["started"] or
                          (code is None and not row["timed_out"] and
                           (row.get("infrastructure_error") or row.get("boundary_error")))),
                          f"{label}: command result contradicts its launch outcome")
        if "infrastructure_error" in row:
            pilot.require(type(row["infrastructure_error"]) is str and bool(row["infrastructure_error"])
                          and code is None and not row["timed_out"],
                          f"{label}: malformed infrastructure failure identity")
        if "boundary_error" in row:
            error = row["boundary_error"]
            pilot.require(isinstance(error, dict) and set(error) == {"type", "reason"}
                          and all(type(value) is str and value for value in error.values()),
                          f"{label}: malformed file-boundary failure")
        if row["timed_out"] or code != 0 or row.get("infrastructure_error") or row.get("boundary_error"):
            kind = {"translation": "translation-failure", "baseline-verification": "verification-failure",
                    "optimization": "optimization-failure", "native-object": "code-generation-failure",
                    "native-link": "link-failure", "execution": "execution-failure"}.get(
                        row["stage"], "infrastructure-failure")
            failure = {"stage": row["stage"], "kind": "timeout" if row["timed_out"] else
                       "boundary-failure" if row.get("boundary_error") else kind,
                       "returncode": code, "stderr": row["stderr"], "command": row}
    if failure:
        return "failed", failure
    if len(commands) != len(stages):
        return "missing", {"kind": "not-attempted" if not commands else "incomplete-command-sequence",
                           "stage": stages[len(commands)]}
    return "passed", None


def memory_source_applicability(receipt, target, *, supplemental=False):
    owner = managed_owner()
    legacy = receipt.get("schema") == owner.LEGACY_SCHEMA
    before = field(receipt, "source_files", dict)
    emitter = memory_emitter(receipt)
    if legacy:
        scope = owner.LEGACY_SOURCE_PATHS
    elif emitter == _MANAGED_V2_PRE_HOST_EMITTER:
        scope = owner.PRE_HOST_SOURCE_PATHS
    elif emitter == _MANAGED_V2_PRE_EXEC_EMITTER:
        scope = owner.PRE_EXEC_SOURCE_PATHS
    elif emitter in _MANAGED_V2_EMITTERS and emitter != _MANAGED_SPLIT_EMITTER:
        scope = owner.PRE_SPLIT_SOURCE_PATHS
    else:
        scope = owner.SOURCE_PATHS
    pilot.require(set(before) == set(scope) and before == receipt.get("source_files_after"),
                  "managed capture source scope is incomplete or changed during execution")
    revision = field(receipt, "source_revision", str)
    pilot.require(re.fullmatch(r"[0-9a-f]{40}", revision), "managed capture has no source revision")
    history = History(ROOT)
    trees = field(receipt, "production_source_objects", dict)
    pilot.require(set(trees) == {"compiler", "runtime"}, "managed production scope differs")
    for name, value in trees.items():
        pilot.require(history.object_id(revision, name) == value, "managed recorded production tree differs: " + name)
    # Supplemental captures cannot fill native cells, but their declared source
    # revision still must identify the actual producer bytes in every format.
    committed = history.read_many(revision, scope)
    for name, value in before.items():
        pilot.require(type(value) is str and SHA256.fullmatch(value) and sha256(committed[name]) == value,
                      "managed recorded source does not match its commit: " + name)
    result = compare(history, Observation("CPU.3e managed memory owner", revision, before,
                                         ("compiler", "runtime")), target)
    if history.commit(target) == history.commit("HEAD"):
        dirty = working_changes([*scope, "compiler", "runtime"])
        if dirty:
            result.update(status="changed", working_changes=dirty)
    return result


def bind_memory_command(command, receipt, group):
    split = group is not None
    identities = receipt["tools"]
    offset = int(split)
    pilot.require(len(command) > 11 + offset and Path(command[2]).name == "test_process.py"
                  and command[1] == "-B" and (not split or command[3] == "--group=" + group)
                  and command[11 + offset:] == receipt["linker_argv"],
                  "managed process linker differs from its native CTest")
    for key, index in (("forge", 3), ("opt", 5), ("llc", 6), ("lift_contract", 7),
                       ("process_harness", 8), ("abi_harness", 9), ("runtime", 10)):
        pilot.require(identities[key]["path"] == command[index + offset],
                      "managed process input differs from its native CTest: " + key)
    for item in receipt.get("setup_commands", []):
        if item["stage"] == "fixture-inspection":
            pilot.require(str(Path(item["argv"][2]).parent) == command[4 + offset],
                          "managed fixture differs from its native CTest")


def memory_hosted_producer(path, receipt, target):
    """Reuse the native CTest/host owner; do not accept a platform label alone."""
    import sys as import_sys

    tools_directory = str(ROOT / "tools")
    if tools_directory not in import_sys.path:
        import_sys.path.insert(0, tools_directory)
    import host_evidence
    from ci_host import PRODUCTION

    producer = read_json(path.parent / "producer.json")
    preset = receipt["configuration"]
    current = HOSTED_RUN.fullmatch(os.environ.get("FORGE_TEST_RUN_ID", ""))
    recorded = HOSTED_RUN.fullmatch(producer.get("run_id", ""))
    pilot.require(current is not None and recorded is not None and current[1] == recorded[1]
                  and int(recorded[2]) <= int(current[2]) and current[3] == recorded[3] == target,
                  "managed native producer is from another run, revision or future attempt")
    pilot.require(receipt.get("run_id") == producer["run_id"] and receipt["source_revision"] == target,
                  "managed capture differs from its native producer")
    host = producer["host"]
    pilot.require(preset in PRODUCTION and host["label"] in PRODUCTION[preset]
                  and host["toolchain"] == PRODUCTION[preset][host["label"]],
                  "managed producer uses an unqualified native allocation")
    identities = receipt["tools"]
    for name in ("forge", "lift_contract"):
        pilot.require(identities[name]["sha256"] == producer["products"][name]["sha256"],
                      "managed capture uses a different tested native tool: " + name)
    pilot.require(identities["runtime"]["sha256"] == producer["archives"]["libforge_runtime.a"],
                  "managed capture uses a different native runtime")
    split = memory_emitter(receipt) == _MANAGED_SPLIT_EMITTER
    if split:
        pilot.require(path.name == "memory-events.json" and not path.is_symlink()
                      and sha256(path.read_bytes()) == producer["process_evidence"][path.name],
                      "managed capture is not the admitted native artifact")
    host_evidence.verify(path.parent, preset, host["label"], host["toolchain"], producer["run_id"], target,
                         historical=not split)
    inventory = read_json(path.parent / "inventory.json")
    tests = inventory["tests"]
    for name, group in ([("guest_process", "process"), ("guest_process_managed", "managed")] if split
                        else [("guest_process", None)]):
        matches = [row for row in tests if row["name"] == name]
        pilot.require(len(matches) == 1, "managed native producer lacks its configured " + name + " command")
        bind_memory_command(matches[0]["command"], receipt, group)
    return {"run_id": producer["run_id"], "role": preset,
            "producer_sha256": sha256((path.parent / "producer.json").read_bytes()),
            "junit_sha256": sha256((path.parent / "required-tests.xml").read_bytes())}


def legacy_memory_group_inputs(path, receipt, selected, record):
    """Bind the chosen instruction/export and transformed bytes to original inputs."""
    from pe_layout import Layout

    owner = managed_owner()
    module = receipt["metadata"][selected["image"]]
    original = bytearray(memory_artifact(path, receipt["inputs"][selected["image"]], "original fixture"))
    if selected["transform"]:
        pilot.require(selected["transform"] == "abut_writable_literal_to_mutable", "unknown managed fixture transform")
        sections = {row["name"]: row for row in module["sections"]}
        Layout(original).abut_writable_sections(int(sections[".literal"]["rva"], 16),
                                               int(sections[".mutable"]["rva"], 16))
    actual = memory_artifact(path, record["artifacts"]["fixture"], "selected fixture")
    pilot.require(actual == original, "managed fixture bytes differ from the declared input/transform")
    exports = {name: int(row["rva"], 16) for row in module["exports"] for name in row["names"]}
    pilot.require(record["entry_rva"] == exports[selected["entry"]]
                  and record["image_base"] == int(module["image_base_va"], 16)
                  and record["pe_entry_rva"] == int(module["entry_point_rva"], 16),
                  "managed guest instruction/export attribution differs")
    mode = "observe-" + selected["observe"] if selected["observe"] else "run"
    pilot.require(record["mode"] == mode and record["optimizer"] == owner.OPTIMIZER,
                  "managed observation or optimizer configuration differs")
    raw = memory_artifact(path, record["artifacts"]["unobserved_ir"], "production IR").decode()
    baseline = memory_artifact(path, record["artifacts"]["baseline_ir"], "baseline IR").decode()
    o2 = memory_artifact(path, record["artifacts"]["o2_ir"], "O2 IR").decode()
    expected = owner.observe_ir(raw) if selected["observe"] else raw
    pilot.require(baseline == expected, "managed baseline includes an undeclared lowering/observer mutation")
    for ir in (raw, baseline, o2):
        pilot.require(re.findall(r'^target triple = "([^"]+)"$', ir, re.M) == ["arm64-apple-macosx11.0.0"],
                      "managed canonical IR is not the production Darwin ARM64 target")
        pilot.require("@forge_lifted_artifact" in ir and "llvm.trap" not in ir,
                      "managed canonical IR lost its artifact or contains a host trap")
    commands = record["setup_commands"]
    pilot.require(commands[0]["stdout"] == raw, "managed production IR differs from raw translation output")
    translation = commands[0]["argv"]
    pilot.require(len(translation) == 5 and translation[0] == receipt["tools"]["lift_contract"]["path"]
                  and translation[1] == "--emit-process" and int(translation[3], 16) == record["entry_rva"]
                  and int(translation[4], 16) == record["image_base"], "managed translation identity differs")
    verify, optimize = commands[1]["argv"], commands[2]["argv"]
    pilot.require(len(verify) == 4 and verify[:3] == [receipt["tools"]["opt"]["path"], "-passes=verify", "-disable-output"]
                  and len(optimize) == 6 and optimize[:3] == [receipt["tools"]["opt"]["path"], *owner.OPTIMIZER]
                  and optimize[3] == verify[3] and optimize[4] == "-o", "managed LLVM commands differ")


def memory_group_inputs(path, receipt, selected, record):
    """Bind the original/selected PE and production/observed IR at translation."""
    from pe_layout import Layout

    owner = managed_owner()
    module = receipt["metadata"][selected["image"]]
    original = bytearray(memory_publication(path, receipt["inputs"][selected["image"]], "original fixture")[0])
    if selected["transform"]:
        pilot.require(selected["transform"] == "abut_writable_literal_to_mutable", "unknown managed fixture transform")
        sections = {row["name"]: row for row in module["sections"]}
        Layout(original).abut_writable_sections(int(sections[".literal"]["rva"], 16),
                                               int(sections[".mutable"]["rva"], 16))
    actual, fixture = memory_publication(path, record["artifacts"]["fixture"], "selected fixture")
    pilot.require(actual == original, "managed fixture bytes differ from the declared input/transform")
    exports = {name: int(row["rva"], 16) for row in module["exports"] for name in row["names"]}
    pilot.require(record["entry_rva"] == exports[selected["entry"]]
                  and record["image_base"] == int(module["image_base_va"], 16)
                  and record["pe_entry_rva"] == int(module["entry_point_rva"], 16),
                  "managed guest instruction/export attribution differs")
    mode = "observe-" + selected["observe"] if selected["observe"] else "run"
    pilot.require(record["mode"] == mode and record["optimizer"] == owner.OPTIMIZER,
                  "managed observation or optimizer configuration differs")
    commands = record["setup_commands"]
    if not commands:
        return
    translation = commands[0]
    argv = translation["argv"]
    pilot.require(argv == [receipt["tools"]["lift_contract"]["path"], "--emit-process", fixture["path"],
                           hex(record["entry_rva"]), hex(record["image_base"])],
                  "managed translation identity or selected PE path differs")
    memory_command_files(translation, {"fixture": argv[2]}, {}, "translation")
    memory_consumes(translation, "fixture", fixture, "translation fixture")
    if (translation["returncode"] != 0 or translation["timed_out"] or translation.get("infrastructure_error")
            or translation.get("boundary_error")):
        return
    if "unobserved_ir" not in record["artifacts"] or "baseline_ir" not in record["artifacts"]:
        pilot.require(record.get("capture_error"), "managed translation/observer publication is missing")
        return
    raw, _ = memory_publication(path, record["artifacts"]["unobserved_ir"], "production IR")
    pilot.require(raw == translation["stdout"].encode(), "managed production IR differs from raw translation output")
    baseline, _ = memory_publication(path, record["artifacts"]["baseline_ir"], "baseline IR")
    expected = owner.observe_ir(raw.decode()).encode() if selected["observe"] else raw
    pilot.require(baseline == expected, "managed baseline includes an undeclared lowering/observer mutation")
    memory_canonical_ir(raw, "production IR")
    memory_canonical_ir(baseline, "baseline IR")


def memory_canonical_ir(data, label):
    ir = data.decode()
    pilot.require(re.findall(r'^target triple = "([^"]+)"$', ir, re.M) == ["arm64-apple-macosx11.0.0"],
                  f"{label}: managed canonical IR is not the production Darwin ARM64 target")
    pilot.require("@forge_lifted_artifact" in ir and "llvm.trap" not in ir,
                  f"{label}: managed canonical IR lost its artifact or contains a host trap")


def memory_fixture_metadata(module, data):
    """Check the existing fixture layout fields used to resolve symbolic inputs."""
    from pe_layout import Layout

    try:
        layout = Layout(data)
        base, = struct.unpack_from("<Q", data, layout.opt + 24)
        pilot.require(int(module["image_base_va"], 16) == base
                      and int(module["entry_point_rva"], 16) == layout.u32(layout.opt + 16),
                      "managed inspected image/entry address differs from the original PE")
        sections = module["sections"]
        pilot.require(len(sections) == len(layout.sections), "managed inspected section inventory differs")
        for index, (actual, values) in enumerate(zip(sections, layout.sections)):
            size, rva, raw_size, offset = values
            header = layout.section_table + 40 * index
            name = data[header:header + 8].split(b"\0", 1)[0].decode("ascii")
            flags = layout.u32(header + 36)
            permissions = "".join(char if flags & mask else "-" for char, mask in
                                  (("r", 0x40000000), ("w", 0x80000000), ("x", 0x20000000)))
            pilot.require((actual["name"], int(actual["rva"], 16), actual["virtual_size"],
                           actual["raw_size"], actual["file_offset"], actual["permissions"])
                          == (name, rva, size, raw_size, offset, permissions),
                          "managed inspected section extent/permissions differ from original bytes")
    except (struct.error, IndexError, UnicodeError) as error:
        raise ValueError("invalid managed fixture metadata: " + str(error)) from error


def legacy_memory_variant(path, receipt, selected, record, variant):
    current = record["variants"].get(variant)
    if current is None:
        return "missing", {"kind": "missing-variant", "variant": variant}
    commands = current.get("commands")
    status, failure = memory_commands(commands, ["native-object", "native-link", "execution"], variant)
    if status != "passed":
        return status, failure
    for name in ("object", "executable"):
        data = memory_artifact(path, current["artifacts"][name], variant + "/" + name)
        if receipt["configuration"] != "supplemental-linux":
            pilot.require(len(data) >= 16 and data[:4] == bytes.fromhex("cffaedfe")
                          and int.from_bytes(data[4:8], "little") == 0x100000c
                          and int.from_bytes(data[12:16], "little") == (1 if name == "object" else 2),
                          "managed native artifact is not a matching Mach-O ARM64 " + name)
    source = record["setup_commands"][1 if variant == "baseline" else 2]["argv"][-1]
    object_command, link, execution = (row["argv"] for row in commands)
    target_options = ["-mtriple=x86_64-unknown-linux-gnu", "-relocation-model=pic"] if receipt["configuration"] == "supplemental-linux" else []
    pilot.require(object_command == [receipt["tools"]["llc"]["path"], *target_options,
                                     "-filetype=obj", source, "-o", object_command[-1]],
                  "managed object command differs")
    expected_link = [*receipt["linker_argv"], receipt["tools"]["process_harness"]["path"],
                     receipt["tools"]["abi_harness"]["path"], object_command[-1],
                     receipt["tools"]["runtime"]["path"], "-o", execution[0]]
    pilot.require(link == expected_link, "managed native link inputs differ")
    args = [str(value) for case in selected["cases"] for value in case["inputs"]]
    pilot.require(execution[1:] == [record["mode"], *args], "managed execution input matrix differs")
    expected_lines = [case["expected"] for case in selected["cases"]]
    expected = (f"entry {record['image_base']} {record['entry_rva']} {record['pe_entry_rva']}\n"
                + "".join(line + "\n" for line in expected_lines))
    actual = commands[-1]["stdout"]
    pilot.require(current.get("expected_lines") == expected_lines and current.get("expected_stdout") == expected,
                  "managed serialized expectations differ from the case owner")
    pilot.require(current.get("actual_stdout") == actual, "managed observed stream differs from raw execution")
    if actual != expected or commands[-1]["stderr"]:
        return "failed", {"kind": "semantic-mismatch" if not commands[-1]["stderr"] else "infrastructure-failure",
                          "expected": expected, "actual": actual, "stderr": commands[-1]["stderr"]}
    return "passed", None


def memory_variant(path, receipt, selected, record, variant):
    """Validate one independently attempted variant and its complete file handoffs."""
    current = record["variants"].get(variant)
    if current is None:
        return "missing", {"kind": "missing-variant", "variant": variant}
    error = current.get("capture_error")
    if error is not None:
        pilot.require(isinstance(error, dict) and set(error) == {"type", "reason", "stage"}
                      and all(type(value) is str and value for value in error.values())
                      and error["stage"] in {"baseline-verification", "optimization", "optimized-ir-publication",
                          "observer-verification", "native-object", "object-publication", "native-link",
                          "executable-publication", "execution", "comparison"},
                      "managed variant capture error is malformed")
    detail = {"capture_error": error} if error is not None else {}
    stages = ["baseline-verification" if variant == "baseline" else "optimization",
              "native-object", "native-link", "execution"]
    commands = current.get("commands")
    status, failure = memory_commands(commands, stages, variant)
    if not commands:
        return status, {**failure, **detail}
    owner = managed_owner()
    if "baseline_ir" not in record["artifacts"]:
        return "missing", {"kind": "missing-publication", "artifact": "baseline_ir", "commands": commands, **detail}
    _, baseline = memory_publication(path, record["artifacts"]["baseline_ir"], "baseline IR")
    prepare = commands[0]
    argv = prepare["argv"]
    if variant == "baseline":
        pilot.require(argv == [receipt["tools"]["opt"]["path"], "-passes=verify", "-disable-output", baseline["path"]],
                      "managed baseline LLVM commands differ")
        memory_command_files(prepare, {"ir": argv[3]}, {}, "baseline verification")
        selected_ir = baseline
    else:
        pilot.require(len(argv) == 6 and argv[:4] == [receipt["tools"]["opt"]["path"], *owner.OPTIMIZER, baseline["path"]]
                      and argv[4] == "-o" and argv[5] != baseline["path"], "managed optimization LLVM commands differ")
        _, outputs = memory_command_files(prepare, {"ir": argv[3]}, {"ir": argv[5]}, "optimization")
        selected_ir = outputs.get("ir")
        if "o2_ir" in record["artifacts"]:
            pilot.require(selected_ir is not None, "managed optimized IR has no producing output snapshot")
            data, _ = memory_publication(path, record["artifacts"]["o2_ir"], "O2 IR", selected_ir)
            if prepare["returncode"] == 0 and not prepare["timed_out"] and not prepare.get("boundary_error"):
                memory_canonical_ir(data, "O2 IR")
        if (prepare["returncode"] == 0 and not prepare["timed_out"] and not prepare.get("infrastructure_error")
                and not prepare.get("boundary_error")):
            if "o2_ir" not in record["artifacts"]:
                return "missing", {"kind": "missing-publication", "artifact": "o2_ir", "commands": commands, **detail}
    memory_consumes(prepare, "ir", baseline, variant + " preparation")
    if len(commands) > 1:
        object_command = commands[1]
        argv = object_command["argv"]
        target_options = (["-mtriple=x86_64-unknown-linux-gnu", "-relocation-model=pic"]
                          if receipt["configuration"] == "supplemental-linux" else [])
        pilot.require(selected_ir is not None and argv == [receipt["tools"]["llc"]["path"], *target_options,
                      "-filetype=obj", selected_ir["path"], "-o", argv[-1]], "managed object command differs")
        _, outputs = memory_command_files(object_command, {"ir": argv[-3]}, {"object": argv[-1]}, variant + " object")
        memory_consumes(object_command, "ir", selected_ir, variant + " object IR")
        produced_object = outputs.get("object")
        if "object" in current["artifacts"]:
            pilot.require(produced_object is not None, "managed object has no producing output snapshot")
            data, _ = memory_publication(path, current["artifacts"]["object"], variant + "/object", produced_object)
            if object_command["returncode"] == 0 and not object_command["timed_out"] and not object_command.get("boundary_error"):
                memory_native_artifact(receipt, data, "object")
        if len(commands) > 2:
            link = commands[2]
            argv = link["argv"]
            tools = receipt["tools"]
            expected = [*receipt["linker_argv"], tools["process_harness"]["path"], tools["abi_harness"]["path"],
                        object_command["argv"][-1], tools["runtime"]["path"], "-o", argv[-1]]
            pilot.require(argv == expected, "managed native link inputs differ")
            link_inputs = {role: argument for role, argument in zip(("harness", "abi", "object", "runtime"), argv[-6:-2])}
            _, outputs = memory_command_files(link, link_inputs, {"executable": argv[-1]}, variant + " link")
            pilot.require(produced_object is not None and "object" in current["artifacts"],
                          "managed object producer/publication is missing")
            memory_consumes(link, "object", produced_object, variant + " link object")
            for role, tool in (("harness", "process_harness"), ("abi", "abi_harness"), ("runtime", "runtime")):
                expected_tool = {key: tools[tool][key] for key in ("path", "sha256", "size")}
                memory_consumes(link, role, expected_tool, variant + " link " + role)
            executable = outputs.get("executable")
            if "executable" in current["artifacts"]:
                pilot.require(executable is not None, "managed executable has no producing output snapshot")
                data, _ = memory_publication(path, current["artifacts"]["executable"], variant + "/executable", executable)
                if link["returncode"] == 0 and not link["timed_out"] and not link.get("boundary_error"):
                    memory_native_artifact(receipt, data, "executable")
            if len(commands) > 3:
                execution = commands[3]
                args = [str(value) for case in selected["cases"] for value in case["inputs"]]
                pilot.require(execution["argv"] == [argv[-1], record["mode"], *args], "managed execution input matrix differs")
                memory_command_files(execution, {"executable": execution["argv"][0]}, {}, variant + " execution")
                pilot.require(executable is not None and "executable" in current["artifacts"],
                              "managed executable producer/publication is missing")
                memory_consumes(execution, "executable", executable, variant + " executed binary")
    if status != "passed":
        return status, {**failure, **detail}
    expected_lines = [case["expected"] for case in selected["cases"]]
    expected = (f"entry {record['image_base']} {record['entry_rva']} {record['pe_entry_rva']}\n"
                + "".join(line + "\n" for line in expected_lines))
    actual = commands[-1]["stdout"]
    if error is not None and any(name not in current for name in ("expected_stdout", "actual_stdout")):
        return "missing", {"kind": "incomplete-comparison", "command": commands[-1], **detail}
    pilot.require(current.get("expected_lines") == expected_lines and current.get("expected_stdout") == expected,
                  "managed serialized expectations differ from the case owner")
    pilot.require(current.get("actual_stdout") == actual, "managed observed stream differs from raw execution")
    if actual != expected or commands[-1]["stderr"]:
        return "failed", {"kind": "semantic-mismatch" if not commands[-1]["stderr"] else "execution-failure",
                          "stage": "execution", "expected": expected, "actual": actual,
                          "stderr": commands[-1]["stderr"], "command": commands[-1], **detail}
    if error is not None:
        return "missing", {"kind": "capture-error", **detail}
    return "passed", None


def memory_native_artifact(receipt, data, name):
    if receipt["configuration"] != "supplemental-linux":
        pilot.require(len(data) >= 16 and data[:4] == bytes.fromhex("cffaedfe")
                      and int.from_bytes(data[4:8], "little") == 0x100000c
                      and int.from_bytes(data[12:16], "little") == (1 if name == "object" else 2),
                      "managed native artifact is not a matching Mach-O ARM64 " + name)


def memory_reference_result(receipt, *, legacy=False):
    """Validate independent outcomes against their committed producer dependencies."""
    import memory_event_reference as reference_owner

    reference = receipt.get("reference", {})
    if legacy and reference.get("status") == "unavailable":
        pilot.require(type(reference.get("reason")) is str and bool(reference["reason"]),
                      "unavailable managed reference has no explanation")
        return {"status": "unavailable", "reason": reference["reason"]}
    scope = reference_owner.LEGACY_SOURCE_PATHS if legacy else reference_owner.SOURCE_PATHS
    history = History(ROOT)
    sources = history.read_many(receipt["source_revision"], scope)
    expected = {name: {"sha256": sha256(data), "size": len(data)} for name, data in sources.items()}
    pilot.require(reference.get("sources") == expected,
                  "managed reference dependencies differ from their committed producer sources")
    if not legacy:
        pilot.require(all(receipt["source_files"].get(name) == value["sha256"] for name, value in expected.items()),
                      "managed capture omits or contradicts an independent reference dependency")
        checkpoint = dict(reference)
        capture_error = checkpoint.pop("capture_error", None)
        if capture_error is not None:
            pilot.require(isinstance(capture_error, dict) and set(capture_error) == {"type", "reason"}
                          and all(type(value) is str and value for value in capture_error.values()),
                          "managed reference orchestration failure is malformed")
        schema = (reference_owner.SCHEMA if any(name.startswith("memory-") for name in memory_families(receipt))
                  else reference_owner.PRE_MEMORY_SCHEMA)
        result = reference_owner.validate_capture(checkpoint, expected_sources=expected, required_schema=schema)
        if capture_error is not None:
            result.update(status="failed", qualification_eligible=False, capture_error=capture_error,
                          reason="Reference producer orchestration failed after the retained checkpoint.")
        elif result.get("status") == "passed" and result.get("qualification_eligible") is not True:
            result.update(status="unavailable", historical_status="passed",
                          reason="Reference diagnostic control is not eligible for qualification.")
    else:
        # The original helper and expectations execute only after the frozen v1
        # producer fingerprint and all committed dependency identities agree.
        with tempfile.TemporaryDirectory(prefix="forge-cpu3e-history-") as directory:
            root = Path(directory)
            for name, data in sources.items():
                destination = root / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)
            program = ("import json,sys; sys.path.insert(0,sys.argv[1]); "
                       "from memory_event_reference import validate_capture; "
                       "print(json.dumps(validate_capture(json.load(sys.stdin))))")
            try:
                completed = subprocess.run([sys.executable, "-I", "-B", "-c", program,
                                            str(root / "tests/integration")], input=json.dumps(reference),
                                           capture_output=True, text=True, cwd=root, timeout=30)
            except subprocess.TimeoutExpired as error:
                raise MissingEvidence("historical managed reference validation exceeded 30 seconds") from error
            pilot.require(completed.returncode == 0,
                          "historical managed reference validation rejected: " + completed.stderr)
            result = json.loads(completed.stdout)
    if result.get("status") == "passed":
        pilot.require(set(result.get("families", {})) == set(memory_families(receipt)),
                      "independent memory reference does not cover the producer's exact families")
    for name, fact in result.get("fixtures", {}).items():
        if name not in receipt.get("inputs", {}) or name not in receipt.get("metadata", {}):
            continue
        exports = {entry: int(row["rva"], 16) for row in receipt["metadata"][name]["exports"] for entry in row["names"]}
        pilot.require(fact["sha256"] == receipt["inputs"][name]["sha256"]
                      and all(exports.get(entry) == rva for entry, rva in fact["exports"].items()),
                      "independent reference fixture or instruction attribution differs from the target")
    return result


def legacy_memory_receipt(path, receipt, target):
    """Read original v1 facts with their recorded, explicitly weaker relationships."""
    owner = managed_owner()
    path = Path(path)
    pilot.require(receipt.get("comparison_policy") == owner.COMPARISON_POLICY, "managed comparison policy differs")
    preset = receipt.get("configuration")
    pilot.require(preset in {"dev", "sanitize", "supplemental-linux"}, "unknown managed native configuration")
    supplemental = preset == "supplemental-linux"
    if not supplemental:
        pilot.require(receipt.get("host") == {"system": "Darwin", "machine": "arm64"},
                      "managed target evidence requires the production native platform")
    pilot.require(receipt.get("catalog_sha256") == owner.digest({name: owner.definition(name) for name in memory_families(receipt)}),
                  "managed selected case catalog differs")
    applicability = memory_source_applicability(receipt, target, supplemental=supplemental)
    producer = None
    metadata = field(receipt, "metadata", dict)
    pilot.require(set(metadata) == set(receipt.get("inputs", {})) == {"image", "stack"},
                  "managed fixture metadata/input inventory differs")
    setup = receipt.get("setup_commands")
    status, failure = memory_commands(setup, ["opt-version", "llc-version", "linker-version",
                                             "fixture-inspection", "fixture-inspection"], "managed input preparation")
    pilot.require(status == "passed", "managed fixture preparation is incomplete: " + str(failure))
    for name, command in zip(("opt", "llc"), setup[:2]):
        tool = receipt["tools"][name]
        pilot.require(command["argv"] == [tool["path"], "--version"] and command["stdout"] == tool.get("version")
                      and re.search(r"(?<![0-9.])23\.1\.5(?![0-9.])", tool["version"]),
                      "managed LLVM version identity differs: " + name)
    pilot.require(setup[2]["argv"] == [*receipt["linker_argv"], "--version"]
                  and setup[2]["stdout"] == receipt["tools"]["linker"].get("version"),
                  "managed native linker identity differs")
    for name, command in zip(("image", "stack"), setup[3:]):
        pilot.require(len(command["argv"]) == 5 and command["argv"][0] == receipt["tools"]["forge"]["path"]
                      and command["argv"][1] == "inspect" and command["argv"][-2:] == ["--format", "json"],
                      "managed metadata producer differs")
        pilot.require(json.loads(command["stdout"])["modules"][0] == metadata[name], "managed metadata differs from raw inspection")
        data = memory_artifact(path, receipt["inputs"][name], name + "/input")
        memory_fixture_metadata(metadata[name], data)
    families = field(receipt, "families", dict)
    pilot.require(set(families) <= set(owner.FAMILIES), "managed receipt has unexpected families")
    outcomes = {}
    for name in memory_families(receipt):
        expected = owner.case_groups(name, metadata)
        family = families.get(name)
        if family is None:
            outcomes[name] = {variant: ("missing", [{"kind": "missing-family"}]) for variant in ("baseline", "o2")}
            continue
        pilot.require(family.get("definition_sha256") == owner.digest(owner.definition(name)), "managed family definition differs")
        records = field(family, "groups", list)
        pilot.require([row["definition"] for row in records] == expected[:len(records)] and len(records) <= len(expected),
                      "managed groups, access widths, observations or input matrix differ")
        by_variant = {variant: [] for variant in ("baseline", "o2")}
        for selected, record in zip(expected, records):
            setup_status, setup_failure = memory_commands(record["setup_commands"],
                ["translation", "baseline-verification", "optimization"], name + "/" + selected["id"])
            if setup_status == "passed":
                legacy_memory_group_inputs(path, receipt, selected, record)
                pilot.require(set(record["variants"]) <= {"baseline", "o2"}, "unexpected managed execution variant")
            for variant in by_variant:
                result = legacy_memory_variant(path, receipt, selected, record, variant) if setup_status == "passed" else (setup_status, setup_failure)
                by_variant[variant].append(result)
        outcomes[name] = {}
        for variant, rows in by_variant.items():
            statuses = [row[0] for row in rows]
            outcome = "failed" if "failed" in statuses else "missing" if len(rows) != len(expected) or "missing" in statuses else "passed"
            outcomes[name][variant] = (outcome, [row[1] for row in rows if row[1] is not None])
    reference_result = memory_reference_result(receipt, legacy=True)
    return {"receipt": receipt, "path": str(path), "sha256": sha256(path.read_bytes()), "outcomes": outcomes,
            "source_applicability": applicability, "producer": producer,
            "reference": reference_result, "supplemental": supplemental, "contract": "v1", "legacy": True,
            "stage_binding": "historical-unbound: original v1 does not establish the v2 stage/publication relationships"}


def memory_input_preparation(path, receipt):
    """Retain a failed shared preparation without inventing downstream execution."""
    setup = receipt.get("setup_commands")
    status, failure = memory_commands(setup, ["opt-version", "llc-version", "linker-version",
                                             "fixture-inspection", "fixture-inspection"], "managed input preparation")
    metadata, inputs = field(receipt, "metadata", dict), field(receipt, "inputs", dict)
    pilot.require(set(metadata) <= {"image", "stack"} and set(inputs) <= {"image", "stack"},
                  "managed fixture metadata/input inventory differs")
    for index, row in enumerate(setup):
        if index < 3:
            name = ("opt", "llc", "linker")[index]
            tool = receipt["tools"][name]
            argv = [*receipt["linker_argv"], "--version"] if name == "linker" else [tool["path"], "--version"]
            pilot.require(row["argv"] == argv, "managed tool version command differs: " + name)
            memory_command_files(row, {}, {}, "managed " + name + " version")
            if row["returncode"] == 0 and not row["timed_out"] and not row.get("boundary_error"):
                pilot.require(row["stdout"] == tool.get("version"), "managed tool version identity differs: " + name)
                if name != "linker":
                    pilot.require(re.search(r"(?<![0-9.])23\.1\.5(?![0-9.])", tool["version"]),
                                  "managed LLVM version identity differs: " + name)
            continue
        name = ("image", "stack")[index - 3]
        argv = row["argv"]
        pilot.require(len(argv) == 5 and argv[:2] == [receipt["tools"]["forge"]["path"], "inspect"]
                      and argv[-2:] == ["--format", "json"], "managed metadata producer differs")
        memory_command_files(row, {"fixture": argv[2]}, {}, name + " fixture inspection")
        if name in inputs:
            data, original = memory_publication(path, inputs[name], name + "/input")
            memory_consumes(row, "fixture", original, name + " inspected fixture")
            if name in metadata:
                pilot.require(json.loads(row["stdout"])["modules"][0] == metadata[name],
                              "managed metadata differs from raw inspection")
                memory_fixture_metadata(metadata[name], data)
    if status == "passed":
        pilot.require(set(metadata) == set(inputs) == {"image", "stack"},
                      "managed completed preparation has incomplete fixture publications")
    return status, failure


def current_memory_receipt(path, receipt, target, *, hosted):
    owner = managed_owner()
    pilot.require(receipt.get("comparison_policy") == owner.COMPARISON_POLICY, "managed comparison policy differs")
    preset = receipt.get("configuration")
    pilot.require(preset in {"dev", "sanitize", "supplemental-linux"}, "unknown managed native configuration")
    supplemental = preset == "supplemental-linux"
    pilot.require(not hosted or not supplemental, "supplemental Linux evidence cannot supply hosted target qualification")
    if hosted:
        historical = (memory_emitter(receipt) == _MANAGED_MEMORY_OPERAND_EMITTER
                      and target == receipt.get("source_revision") and target != History(ROOT).commit("HEAD"))
        scope = owner.PRE_SPLIT_SOURCE_PATHS if historical else owner.SOURCE_PATHS
        pilot.require(set(receipt["source_files"]) == set(scope)
                      and (historical or memory_emitter(receipt) == _MANAGED_SPLIT_EMITTER),
                      "fresh hosted managed qualification requires the current source scope")
        pilot.require(receipt.get("collection_finished") is True and receipt.get("capture_complete") is True,
                      "managed native capture is incomplete")
    if not supplemental:
        pilot.require(receipt.get("host") == {"system": "Darwin", "machine": "arm64"},
                      "managed target evidence requires the production native platform")
    pilot.require(receipt.get("catalog_sha256") == owner.digest({name: owner.definition(name) for name in memory_families(receipt)}),
                  "managed selected case catalog differs")
    applicability = memory_source_applicability(receipt, target, supplemental=supplemental)
    producer = memory_hosted_producer(path, receipt, History(ROOT).commit(target)) if hosted else None
    preparation, preparation_failure = memory_input_preparation(path, receipt)
    families = field(receipt, "families", dict)
    pilot.require(set(families) <= set(owner.FAMILIES), "managed receipt has unexpected families")
    outcomes, shared_failures = {}, []
    if preparation != "passed":
        shared_failures.append({"stage": "input-preparation", "outcome": preparation, "failure": preparation_failure})
        pilot.require(not families, "managed family execution continued after unsuccessful shared preparation")
    for name in memory_families(receipt):
        if preparation != "passed":
            outcomes[name] = {variant: ("missing", [{"kind": "not-attempted", "blocked_by": preparation_failure}])
                              for variant in ("baseline", "o2")}
            continue
        expected = owner.case_groups(name, receipt["metadata"])
        family = families.get(name)
        if family is None:
            outcomes[name] = {variant: ("missing", [{"kind": "missing-family"}]) for variant in ("baseline", "o2")}
            continue
        pilot.require(family.get("definition_sha256") == owner.digest(owner.definition(name)), "managed family definition differs")
        records = field(family, "groups", list)
        pilot.require([row["definition"] for row in records] == expected[:len(records)] and len(records) <= len(expected),
                      "managed groups, access widths, observations or input matrix differ")
        by_variant = {variant: [] for variant in ("baseline", "o2")}
        for selected, record in zip(expected, records):
            group = name + "/" + selected["id"]
            setup_status, setup_failure = memory_commands(record["setup_commands"], ["translation"], group)
            pilot.require(set(record["variants"]) <= {"baseline", "o2"}, "unexpected managed execution variant")
            if record["setup_commands"]:
                memory_group_inputs(path, receipt, selected, record)
            if record.get("capture_error"):
                error = record["capture_error"]
                pilot.require(isinstance(error, dict) and set(error) == {"type", "reason"}
                              and all(type(value) is str and value for value in error.values()),
                              "managed group capture error is malformed")
                shared_failures.append({"group": group, "outcome": "missing", "capture_error": error})
            if setup_status != "passed":
                pilot.require(all(not row.get("commands") for row in record["variants"].values()),
                              "managed variant executed after unsuccessful shared translation")
                shared_failures.append({"group": group, "outcome": setup_status, "failure": setup_failure})
            for variant in by_variant:
                result = (memory_variant(path, receipt, selected, record, variant) if setup_status == "passed" else
                          ("missing", {"kind": "not-attempted", "variant": variant, "blocked_by": setup_failure}))
                by_variant[variant].append(result)
        outcomes[name] = {}
        for variant, rows in by_variant.items():
            statuses = [row[0] for row in rows]
            outcome = "failed" if "failed" in statuses else "missing" if len(rows) != len(expected) or "missing" in statuses else "passed"
            outcomes[name][variant] = (outcome, [row[1] for row in rows if row[1] is not None])
    reference = memory_reference_result(receipt)
    return {"receipt": receipt, "path": str(path), "sha256": sha256(path.read_bytes()), "outcomes": outcomes,
            "source_applicability": applicability, "producer": producer, "reference": reference,
            "supplemental": supplemental, "contract": "v2", "legacy": False,
            "stage_binding": "validated-v2", "shared_failures": shared_failures}


def validate_memory_receipt(path, target="HEAD", *, hosted=False):
    """Bind producer format before validating outcomes; no asserted success is trusted."""
    path = Path(path)
    receipt = read_json(path)
    try:
        contract = memory_producer_contract(receipt)
        pilot.require(not hosted or contract == "v2", "fresh hosted managed qualification requires producer contract v2")
        if contract == "v1":
            return legacy_memory_receipt(path, receipt, target)
        return current_memory_receipt(path, receipt, target, hosted=hosted)
    except (KeyError, TypeError, IndexError, UnicodeError, struct.error) as error:
        raise ValueError("malformed managed memory-event capture: " + str(error)) from error


def load_memory_cases(paths, target="HEAD", *, hosted=False):
    cases, metadata = load_catalog()
    metadata.update(mode="managed-memory-events", managed_captures=[], incomplete=False)
    seen = set()
    for path in paths:
        if not Path(path).is_file():
            metadata["managed_captures"].append({"receipt": str(path), "status": "missing",
                                               "reason": "Existing native owner capture was not produced or supplied."})
            metadata["incomplete"] = True
            continue
        validated = validate_memory_receipt(path, target, hosted=hosted)
        receipt, applicability = validated["receipt"], validated["source_applicability"]
        preset = receipt["configuration"]
        pilot.require(preset not in seen, "duplicate managed native configuration")
        seen.add(preset)
        provenance = {"receipt": str(path), "sha256": validated["sha256"], "source_revision": receipt["source_revision"],
                      "native_producer": validated["producer"], "scope": "bounded existing guest_process owner; no full architectural snapshot"}
        metadata["managed_captures"].append({**provenance, "configuration": preset,
                                           "supplemental": validated["supplemental"], "outcomes": validated["outcomes"],
                                           "reference": validated["reference"], "contract": validated.get("contract"),
                                           "stage_binding": validated.get("stage_binding"),
                                           "shared_failures": validated.get("shared_failures", [])})
        if validated.get("legacy") or validated["supplemental"] or not hosted:
            metadata["managed_captures"][-1]["qualification"] = (
                "unavailable: historical v1 lacks the strengthened stage/publication contract" if validated.get("legacy")
                else "unavailable: existing hosted native producer binding required")
            metadata["incomplete"] = True
            continue
        for family, outcomes in validated["outcomes"].items():
            case = cases["managed/" + family]
            for variant, (execution_status, failures) in outcomes.items():
                status = execution_status if applicability["status"] == "unchanged" or execution_status == "failed" else "stale"
                case["configurations"][f"managed-{preset}-{variant}"] = {
                    "status": status, "historical_status": execution_status, "provenance": provenance,
                    "source_applicability": applicability, "reason": "Validated full managed input matrix and raw command outcomes.",
                    "failures": failures}
                metadata["incomplete"] |= execution_status != "passed"
            reference_status = validated["reference"].get("status")
            pilot.require(reference_status in {"passed", "failed", "unavailable", "missing"}, "managed reference validation has no outcome")
            previous = case["configurations"]["managed-contract-reference"]
            # Independent fresh observations from both producers must agree; one
            # passing producer cannot erase another producer's reference failure.
            reference_current = (reference_status if applicability["status"] == "unchanged"
                                 or reference_status in {"failed", "unavailable", "missing"} else "stale")
            severity = {"passed": 0, "stale": 1, "missing": 2, "unavailable": 3, "failed": 4}
            if not previous["provenance"] or severity[reference_current] > severity[previous["status"]]:
                case["configurations"]["managed-contract-reference"] = {
                    "status": reference_current,
                    "historical_status": reference_status, "provenance": provenance,
                    "source_applicability": applicability,
                    "outcomes": validated["reference"].get("outcomes", {}),
                    "reason": "Independent managed byte/effect formulas and explicitly bounded fresh Unicorn observations validated."}
            metadata["incomplete"] |= reference_status != "passed"
    if hosted and seen != {"dev", "sanitize"}:
        metadata.update(incomplete=True, missing_native_configurations=sorted({"dev", "sanitize"} - seen))
    return cases, metadata


def load_catalog():
    """Resolve case scopes without validating or promoting historical evidence."""
    cases = pilot_case_catalog()
    reason = "Historical evidence not validated in structural-only mode."
    missing_pilot(cases, reason)
    cases.update(ordinary_cases())
    cases.update(managed_cases())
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
    native_references = {"imul_immediate": report.get("imul_windows", {}),
                         **report.get("memory_operands_windows", {})}
    for fixture, references in native_references.items():
        pilot.require(fixture in {"imul_immediate", *("memory_" + form for form in MEMORY_FORMS)},
                      "unknown ordinary native reference fixture")
        for build, reference in references.items():
            pilot.require(build in {"debug", "release"} and reference["source_revision"] == revision
                          and reference["fixture_artifact_id"] in fixture_artifacts,
                          "Windows instruction reference differs from ordinary producer")
            outcome = cases["differential/arithmetic/" + fixture]["configurations"][f"differential-{build}-windows"]
            outcome.update(status="passed", historical_status="passed",
                           source_applicability={"status": "unchanged", "recorded_revision": revision,
                                                 "target_revision": revision, "scope": list(source_scope)},
                           reason="Coverage owner reopened native Windows raw streams, exact PE and retired Job evidence.")
            outcome["provenance"].update(reference)
    pilot.require(len(fixture_artifacts) == 1, "ordinary cases use different fixture artifact publications")
    return cases, metadata
