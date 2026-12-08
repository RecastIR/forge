"""Validate retained CPU.3a evidence under its original and supplemental policies.

The original v1 producer and its comparison dependencies are read from recorded
Git objects, then executed separately from the v2 execution/applicability
checks. Neither the receipts nor their historical negative_controls are changed.
This validates recorded relationships, not cryptographic execution attestation
or current instruction certification. No native probe or download is performed.
"""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from pilot import (BASELINE, FUNCTIONS, HERE, PRODUCERS, ROOT, SOURCE_SCOPE, canonical,
                   require, validate_receipt)
from applicability import validate_applicability
from execution_evidence import validate_execution
from evidence_revisions import History, MissingEvidence, require_commit, sha256
from manifests import unique_keys
from supplemental_controls import run_controls, summarize_controls

BACKENDS = {"linux-reference": ("native-linux-x64",),
            "windows-reference": ("native-windows-x64",),
            "darwin": ("forge-baseline", "forge-o2", "unicorn")}
VALIDATION_POLICY = "forge.cpu3a-validation.v2"
VALIDATOR_FILES = (
    "docs/research/guest-instruction-qualification/validate_evidence.py",
    "docs/research/guest-instruction-qualification/applicability.py",
    "docs/research/guest-instruction-qualification/execution_evidence.py",
    "docs/research/guest-instruction-qualification/supplemental_controls.py",
    *PRODUCERS,
)


def validate_completed_receipt(receipt, check_sources=True):
    """Apply the frozen pilot profile without altering its v1 comparison policy.

    check_sources=False is only for hermetic structure tests and mutations.
    The ledger always checks recorded source history and the original producer.
    """
    require(receipt.get("schema") == "forge.cpu3a-pilot.v1", "wrong research receipt schema")
    require(receipt.get("status") == "completed", "capture did not complete")
    applicability = validate_applicability(receipt)
    validate_receipt(receipt, check_sources=check_sources)
    completed_pe_binding(receipt)
    assembly = None
    if receipt["mode"] == "darwin":
        path = "docs/research/guest-instruction-qualification/pilot.s"
        if check_sources:
            assembly = History(ROOT).read(receipt["source_revision"], path)
        else:
            # Hermetic mutations may use this unchanged local fixture only
            # when its digest matches the original receipt (checked below).
            if not (ROOT / path).is_file():
                raise MissingEvidence(f"missing original pilot assembly fixture: {path}")
            assembly = (ROOT / path).read_bytes()
    execution = validate_execution(receipt, assembly_source=assembly)
    return {"policy": VALIDATION_POLICY, "applicability": applicability,
            "execution_evidence": execution}


def validate_historical_contract(receipt, history=None):
    """Replay original validation using only the recorded producer dependencies.

    Parent-side Git/digest checks establish source provenance. The isolated
    child runs comparison and controls with check_sources=False because its
    temporary source snapshot is intentionally not a new repository. It imports
    the original helpers, not whatever modules this validator already loaded.
    """
    history = history if history is not None else History(ROOT)
    revision = history.commit(require_commit(receipt["source_revision"], "capture producer"))
    require(set(receipt.get("source_files", {})) == set(PRODUCERS),
            "incomplete historical producer dependencies")
    require(receipt.get("producer_sha256") == sha256(canonical(receipt["source_files"])),
            "historical producer inventory digest mismatch")
    with tempfile.TemporaryDirectory(prefix="forge-cpu3a-history-") as temporary:
        root = Path(temporary)
        for path, digest in receipt["source_files"].items():
            if history.object_id(revision, path) is None:
                raise MissingEvidence(f"missing historical dependency: {revision}:{path}")
            raw = history.read(revision, path)
            require(sha256(raw) == digest, f"historical producer dependency mismatch: {path}")
            destination = root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
        program = """
import json
import sys
sys.path.insert(0, sys.argv[1])
import pilot
receipt = json.load(sys.stdin, object_pairs_hook=pilot.unique_keys)
pilot.validate_receipt(receipt, check_sources=False)
controls = pilot.negative_controls(receipt)
pilot.require(receipt.get('negative_controls') == controls,
              'historical negative-control record mismatch')
print(json.dumps({'status': 'validated', 'control_executions': len(controls),
                  'rejected_mutations': sum(row['status'] == 'rejected' for row in controls)}))
"""
        try:
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-c", program,
                 str(root / "docs/research/guest-instruction-qualification")],
                input=json.dumps(receipt), capture_output=True, text=True,
                cwd=root, timeout=45, check=False)
        except subprocess.TimeoutExpired as error:
            raise MissingEvidence("historical producer validation did not complete within 45 seconds") from error
        if result.returncode != 0:
            detail = result.stderr.strip()
            if "ModuleNotFoundError" in detail or "ImportError" in detail:
                raise MissingEvidence(f"historical producer dependency unavailable: {detail}")
            raise ValueError(f"historical producer contract rejected evidence: {detail}")
        report = json.loads(result.stdout, object_pairs_hook=unique_keys)
    require(report.get("status") == "validated" and report.get("control_executions") == 10 and
            report.get("rejected_mutations") == 10, "incomplete historical control validation")
    return {"policy": "forge.cpu3a-pilot.v1", "source_revision": revision,
            "producer_sha256": receipt["producer_sha256"], **report}


def failed_binding(receipt, history):
    require(isinstance(receipt.get("failure"), str) and receipt["failure"], "missing failure detail")
    if (set(receipt.get("source_files", {})) != set(PRODUCERS) or
            set(receipt.get("production_source_objects", {})) != set(SOURCE_SCOPE)):
        raise MissingEvidence("failed capture has incomplete recorded source bindings")
    revision = history.commit(receipt["source_revision"])
    require(receipt.get("committed_source") is True and receipt.get("dirty_source_files") == [],
            "failed capture was not produced from committed sources")
    require(history.is_ancestor(BASELINE, revision), "failed producer does not descend from baseline")
    require(receipt.get("producer_sha256") == sha256(canonical(receipt["source_files"])),
            "failed producer inventory digest mismatch")
    require(all(sha256(history.read(revision, path)) == digest
                for path, digest in receipt["source_files"].items()), "failed producer source mismatch")
    require(all(history.object_id(revision, path) == identity
                for path, identity in receipt["production_source_objects"].items()),
            "failed production source mismatch")


def pe_bodies(code, label):
    require(isinstance(code, dict) and set(code) == set(FUNCTIONS),
            f"{label} does not identify all seven PE functions")
    ranges, bodies = [], {}
    for name in FUNCTIONS:
        record = code[name]
        begin, end = record.get("rva"), record.get("end_rva")
        require(type(begin) is int and type(end) is int and 0 < begin < end <= 0xffffffff,
                f"{label} has an invalid function extent")
        body = bytes.fromhex(record["hex"])
        require(body and record.get("sha256") == sha256(body) and end - begin == len(body),
                f"{label} function identity or extent differs from its retained bytes")
        bodies[name] = body
        ranges.append((begin, end))
    ranges.sort()
    require(all(left[1] <= right[0] for left, right in zip(ranges, ranges[1:])),
            f"{label} probe function extents overlap")
    return bodies


def completed_pe_binding(receipt):
    if receipt["mode"] == "linux-reference":
        return
    require(receipt.get("container_profile") == "exe-forge-dll-reference",
            "completed PE capture lacks the explicit EXE/DLL profile")
    fields = ("image_sha256", "reference_image_sha256") if receipt["mode"] == "darwin" else (
        "image_sha256", "forge_image_sha256", "forge_receipt_sha256")
    for field in fields:
        value = receipt.get(field)
        require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value),
                f"completed PE capture lacks a valid {field}")
    bodies = pe_bodies(receipt.get("code"), "primary PE")
    if receipt["mode"] == "darwin":
        artifacts = receipt.get("artifact_sha256", {})
        require(artifacts.get("pilot.exe") == receipt["image_sha256"] and
                artifacts.get("pilot.dll") == receipt["reference_image_sha256"],
                "Darwin EXE/DLL identities differ from their produced artifacts")
        reference = pe_bodies(receipt.get("reference_code"), "reference DLL")
        require(bodies == reference, "Forge EXE and reference DLL function bytes differ")


def backend_summary(receipt):
    result = {}
    runs = receipt.get("runs", {})
    require(isinstance(runs, dict) and set(runs).issubset(BACKENDS[receipt["mode"]]),
            "unexpected recorded execution backend")
    for backend in BACKENDS[receipt["mode"]]:
        rows = runs.get(backend)
        require(rows is None or isinstance(rows, dict), "invalid backend observation record")
        if rows is None or rows.get("status") == "unavailable":
            result[backend] = {"status": "not-run" if rows is None else "unavailable",
                               "observations": 0, "probes": 0}
            if rows is not None:
                require(set(rows) == {"status", "reason"}, "unavailable backend contains conflicting records")
                require(isinstance(rows.get("reason"), str) and rows["reason"],
                        "unavailable execution lacks a reason")
                result[backend]["reason"] = rows["reason"]
            continue
        require(set(rows).issubset(FUNCTIONS), "unknown recorded probe")
        observations = 0
        for row in rows.values():
            require(isinstance(row, dict) and isinstance(row.get("stdout"), str),
                    "probe lacks retained output for observation accounting")
            count = len(row["stdout"].splitlines())
            require(type(row.get("observations")) is int and row["observations"] == count,
                    "observation count differs from retained output rows")
            observations += count
        result[backend] = {"status": "completed" if receipt["status"] == "completed" else "unqualified-partial",
                           "observations": observations, "probes": len(rows)}
    return result


def validate(ledger_path):
    if not ledger_path.is_file():
        raise MissingEvidence(f"missing capture ledger: {ledger_path}")
    ledger = json.loads(ledger_path.read_bytes(), object_pairs_hook=unique_keys)
    require(ledger.get("audited_baseline") == BASELINE, "wrong ledger baseline")
    require(isinstance(ledger.get("captures"), list) and ledger["captures"], "empty capture ledger")
    history, captures, reports, paths = History(ROOT), {}, [], set()
    supplemental_controls = []
    digests = set()
    head = history.commit("HEAD")
    dirty = subprocess.check_output(["git", "diff", "--name-only", "HEAD", "--", *SOURCE_SCOPE],
                                    cwd=ROOT, text=True).splitlines()
    for entry in ledger["captures"]:
        name = entry["id"]
        require(isinstance(name, str) and name and name not in captures, "duplicate or empty capture ID")
        path = (ledger_path.parent / entry["path"]).resolve()
        require(not Path(entry["path"]).is_absolute() and path.is_relative_to(ledger_path.parent.resolve()),
                "receipt path must stay beneath the ledger directory")
        require(path not in paths, "duplicate receipt path")
        paths.add(path)
        if not path.is_file():
            raise MissingEvidence(f"missing retained receipt: {entry['path']}")
        raw = path.read_bytes()
        require(sha256(raw) == entry["sha256"], f"receipt digest mismatch: {name}")
        require(entry["sha256"] not in digests, "same capture receipt appears more than once")
        digests.add(entry["sha256"])
        receipt = json.loads(raw, object_pairs_hook=unique_keys)
        require(receipt.get("schema") == "forge.cpu3a-pilot.v1" and
                receipt.get("audited_baseline") == BASELINE, "wrong receipt schema or baseline")
        require(all(receipt.get(key) == entry[key] for key in ("mode", "status", "source_revision")),
                f"ledger/receipt identity mismatch: {name}")
        require(entry["mode"] in BACKENDS and entry["status"] in ("completed", "failed"),
                "unsupported capture mode or outcome")
        revision = require_commit(entry["source_revision"], name)
        if entry["status"] == "completed":
            original_validation = validate_historical_contract(receipt, history)
            strengthened = validate_completed_receipt(receipt)
            controls = run_controls(receipt, validator=lambda value: validate_completed_receipt(
                value, check_sources=False))
            require(all(row["status"] in ("rejected", "unavailable", "non-applicable")
                        for row in controls), "supplemental control accepted or rejected for an unintended reason")
            supplemental_controls.extend({"capture_id": name, **row} for row in controls)
        else:
            failed_binding(receipt, history)
            original_validation = {"policy": "forge.cpu3a-pilot.v1", "status": "failed-capture-retained",
                                   "control_executions": 0, "rejected_mutations": 0}
            strengthened = {"policy": VALIDATION_POLICY, "status": "not-applicable-failed-capture"}
        if "workflow" in entry:
            workflow = entry["workflow"]
            require(all(type(workflow[key]) is int and workflow[key] > 0
                        for key in ("run_id", "attempt", "job_id", "artifact_id")), "invalid workflow IDs")
            require(re.fullmatch(r"[0-9a-f]{64}", workflow["artifact_sha256"]), "invalid archive digest")
            require_commit(workflow["pr_head_sha"], "workflow PR head")
            require(workflow["merge_sha"] == revision and
                    history.is_ancestor(workflow["pr_head_sha"], revision), "workflow producer mismatch")
            if receipt["mode"] == "darwin" and receipt["status"] == "completed":
                expected_run = f"{workflow['run_id']}-{workflow['attempt']}-{revision}"
                require(receipt["forge_producer"].get("run_id") == expected_run,
                        "Forge Dev producer differs from the recorded workflow run and attempt")
        changed = [path for path, identity in receipt["production_source_objects"].items()
                   if history.object_id(head, path) != identity]
        report = {"id": name, "mode": entry["mode"], "source_revision": revision,
                  "status": entry["status"], "backends": backend_summary(receipt),
                  "historical_validation": original_validation, "supplemental_validation": strengthened,
                  "current_production_sources": {"revision": head, "status": "changed" if changed or dirty else "unchanged",
                                                 "changed_objects": changed, "working_changes": dirty}}
        if entry["status"] == "failed":
            report["failure"] = receipt["failure"]
        reports.append(report)
        captures[name] = (entry, receipt)

    completed = [(entry, receipt) for entry, receipt in captures.values() if entry["status"] == "completed"]
    bindings, linux_bytes = [], []
    for win_entry, windows in completed:
        if windows["mode"] != "windows-reference":
            continue
        matches = [(entry, receipt) for entry, receipt in completed if receipt["mode"] == "darwin" and
                   entry["sha256"] == windows.get("forge_receipt_sha256")]
        require(len(matches) == 1, "completed Windows capture lacks its exact completed Darwin receipt")
        darwin_entry, darwin = matches[0]
        require(all(windows.get(key) == darwin.get(key) for key in
                    ("container_profile", "catalog", "catalog_sha256", "source_files", "production_source_objects")),
                "Windows/Darwin input, code or source identity mismatch")
        require(windows["image_sha256"] == darwin["reference_image_sha256"] and
                windows["forge_image_sha256"] == darwin["image_sha256"] and
                windows["code"] == darwin["reference_code"],
                "Windows input differs from the exact paired DLL and Forge EXE identities")
        require(pe_bodies(windows["code"], "Windows DLL") == pe_bodies(darwin["code"], "Forge EXE"),
                "Windows DLL and Forge EXE function bytes differ")
        bindings.append({"windows": win_entry["id"], "darwin": darwin_entry["id"], "status": "matched"})
    for left, linux in completed:
        for right, darwin in completed:
            if linux["mode"] == "linux-reference" and darwin["mode"] == "darwin":
                different = [name for name in FUNCTIONS if linux["code"][name]["hex"] != darwin["code"][name]["hex"]]
                linux_bytes.append({"linux": left["id"], "darwin": right["id"], "different_probes": different,
                                    "status": "different" if different else "identical"})

    selected = ledger.get("selected_comparison_captures")
    require(isinstance(selected, list) and len(selected) == 3 and
            all(isinstance(name, str) for name in selected) and len(set(selected)) == 3,
            "selected comparison must name three distinct captures")
    require(all(name in captures and captures[name][0]["status"] == "completed" for name in selected),
            "selected comparison contains a missing or failed capture")
    cohort = [captures[name][1] for name in selected]
    require({receipt["mode"] for receipt in cohort} == set(BACKENDS),
            "selected comparison must contain one completed capture per environment")
    require(all(all(receipt[key] == cohort[0][key] for key in
                    ("source_revision", "catalog_sha256", "source_files", "production_source_objects"))
                for receipt in cohort), "selected comparison inputs or producers differ")
    require(all(all(receipt["code"][name]["hex"] == cohort[0]["code"][name]["hex"]
                    for name in FUNCTIONS) for receipt in cohort),
            "selected comparison instruction bodies differ")
    selected_backends = {backend: row for report in reports if report["id"] in selected
                         for backend, row in report["backends"].items()}
    require(all(row["status"] == "completed" for row in selected_backends.values()),
            "selected comparison contains unavailable execution")
    selection = {"captures": selected, "source_revision": cohort[0]["source_revision"],
                 "backends": selected_backends,
                 "scalar_observations": sum(row["observations"] for row in selected_backends.values())}
    selected_controls = [row for row in supplemental_controls if row["capture_id"] in selected]
    validator_sources = {path: sha256((ROOT / path).read_bytes()) for path in VALIDATOR_FILES}
    committed = all(history.object_id(head, path) is not None and
                    sha256(history.read(head, path)) == digest for path, digest in validator_sources.items())
    return {"schema": VALIDATION_POLICY,
            "validator": {"source_revision": head, "committed_sources": committed,
                          "source_files": validator_sources},
            "ledger_sha256": sha256(ledger_path.read_bytes()),
            "historical_receipts": [{"id": entry["id"], "sha256": entry["sha256"],
                                     "source_revision": entry["source_revision"]}
                                    for entry in ledger["captures"]],
            "captures": reports, "windows_bindings": bindings, "linux_byte_comparisons": linux_bytes,
            "selected_comparison": selection,
            "supplemental_negative_controls": {"all_completed_captures": summarize_controls(supplemental_controls),
                                               "selected_comparison": summarize_controls(selected_controls),
                                               "records": supplemental_controls,
                                               "new_instruction_observations": 0},
            "scope": "Original producer comparison, retained execution consistency and pilot applicability; "
                     "no native re-execution, cryptographic attestation or current semantic requalification."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, default=HERE / "captures.json")
    print(json.dumps(validate(parser.parse_args().ledger), indent=2))


if __name__ == "__main__":
    try:
        main()
    except MissingEvidence as error:
        print(f"incomplete evidence: {error}", file=sys.stderr)
        sys.exit(2)
