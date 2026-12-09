"""Replay retained CPU.3f diagnostic evidence and retain qualification debt.

This reader validates input/observation/configuration relationships. It never
imports campaign pass counts as qualification. Existing owner/evaluator inputs
remain unchanged and their complete report is available through accounting().
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

import campaign
import campaign_execution as execution
from pe_layout import Layout


def source_paths():
    sys.path.insert(0, str(campaign.ROOT / "docs/research/cpu3d-sequences"))
    import capture_producer
    paths = set(capture_producer.source_paths())
    paths.update(("tests/differential/campaign.py", "tests/differential/campaign_execution.py",
                  "tests/differential/campaign_evidence.py", "tests/differential/comparison.py",
                  "tests/differential/native.py", "tests/differential/reference/protocol.py",
                  "tests/differential/reference/docker_wine.py", "tests/differential/manifests.py",
                  "tests/differential/qualification-associations.json", "tests/differential/qualification-baseline.json",
                  "tests/integration/unicorn_reference.py", "tests/integration/pe_layout.py",
                  "tests/integration/native_inputs.py", "tests/fixtures/provider_pair.py",
                  "tests/integration/memory_events.py", "tests/differential/test_sequence_observations.py",
                  "tests/support/native_harness.cpp", "docs/research/evidence_revisions.py",
                  "docs/research/cpu3d-sequences/inspect_ir.py",
                  "docs/research/guest-instruction-qualification/pilot.py",
                  "docs/research/guest-instruction-qualification/pilot.s",
                  "docs/research/cpu3f-scalability/capture_campaign.py"))
    return sorted(paths)


def artifact(directory, record):
    campaign.require(type(record) is dict and set(record) == {"path", "sha256", "bytes"}, "invalid artifact identity")
    name = Path(record["path"])
    campaign.require(not name.is_absolute() and name.parts and all(part not in (".", "..") for part in name.parts),
                     "artifact path escapes capture directory")
    path = directory / name
    campaign.require(not any(parent.is_symlink() for parent in (path, *path.parents) if parent != directory.parent),
                     "artifact path contains a symlink")
    campaign.require(path.is_file() and path.resolve().is_relative_to(directory.resolve()), "missing artifact payload")
    raw = path.read_bytes()
    campaign.require(len(raw) == record["bytes"] and hashlib.sha256(raw).hexdigest() == record["sha256"],
                     "changed evidence artifact: " + str(name))
    return raw


def command(report, label):
    found = [row for row in report["commands"] if row["label"] == label]
    campaign.require(len(found) == 1, "missing or repeated stage: " + label)
    row = found[0]
    campaign.require(row.get("exit_code") == 0 and "status" not in row, "unsuccessful stage: " + label)
    return row


def stage_bindings(report):
    """Check original recorder boundaries, independently of artifact summaries."""
    sys.path.insert(0, str(campaign.ROOT / "docs/research/cpu3f-scalability"))
    from capture_campaign import CampaignCommands
    stages = report["stage_receipts"]
    campaign.require(len(stages) == len(report["commands"]), "missing raw stage receipt")
    source_root = Path(report["source_directory"])
    for row, public in zip(stages, report["commands"]):
        campaign.require(row["stage"] == public["label"] and row["argv"] == public["argv"], "stage command identity differs")
        tool = CampaignCommands.command_tool(row["stage"])
        campaign.require(row["argv"][0] == report["tools"][tool]["path"], "stage tool identity differs: " + row["stage"])
        campaign.require(row["returncode"] == public["exit_code"] and row["stdout"] == public["stdout"]
                         and row["stderr"] == public["stderr"], "stage outcome differs")
        inputs, outputs = CampaignCommands.command_files(row["stage"], row["argv"])
        if row["returncode"] != 0:
            continue
        campaign.require(row["started"] and not row["timed_out"] and not row.get("boundary_error"), "stage did not complete")
        campaign.require(set(row["inputs"]) == set(inputs) and row["inputs"] == row["inputs_after"], "stage input snapshot differs")
        campaign.require(set(row["outputs"]) == set(outputs), "stage output snapshot missing")
        for paths, identities in ((inputs, row["inputs"]), (outputs, row["outputs"])):
            for role, path in paths.items():
                identity = identities[role]
                campaign.require(identity["path"] == path, "stage file path binding differs")
                parsed = Path(path)
                if parsed.name in report["artifacts"]:
                    expected = report["artifacts"][parsed.name]
                else:
                    campaign.require(parsed.is_relative_to(source_root), "unretained stage input")
                    expected = report["sources"].get(str(parsed.relative_to(source_root)), {})
                campaign.require(identity["sha256"] == expected.get("sha256") and identity["size"] == expected.get("bytes"),
                                 "stage/artifact content binding differs: " + row["stage"])


def require_artifact(report, record):
    campaign.require(report["artifacts"].get(record["path"]) == record, "artifact relationship is not retained")


def output_binding(report, label, output, inputs):
    row = command(report, label)
    argv = row["argv"]
    campaign.require(argv[-2:] == ["-o", str(output)], "stage output binding differs: " + label)
    campaign.require(all(str(value) in argv for value in inputs), "stage input binding differs: " + label)
    return row


def producer_binding(report, directory, *, check_local):
    producer = report.get("producer_build")
    campaign.require(type(producer) is dict and set(producer) == {"record", "source_revision", "validation"},
                     "missing production build provenance")
    require_artifact(report, producer["record"])
    record = json.loads(artifact(directory, producer["record"]))
    campaign.require(record.get("schema") == "forge.cpu3d-probe-build.v1" and record.get("status") == "passed",
                     "incomplete production build record")
    campaign.require(record.get("source_revision") == producer["source_revision"] and
                     producer["validation"] == "current-committed-inputs-and-artifacts-match", "producer source relationship differs")
    import capture_producer
    campaign.require(set(record["sources_before"]) == set(capture_producer.source_paths()) and
                     record["sources_before"] == record["sources_after"], "producer source snapshot differs")
    for name, identity in record["sources_before"].items():
        campaign.require(identity == {key: report["sources"][name][key] for key in ("sha256", "bytes")},
                         "producer and campaign sources differ")
    for field, tool in (("probe", "lift_probe"), ("compiler", "clang++"), ("llvm_config", "llvm-config")):
        if tool == "llvm-config":
            # The build receipt owns this tool; its version is explicitly
            # recorded there, while native_tools queries the target executables.
            campaign.require(record[field]["version"].strip() == "23.1.5", "producer LLVM version differs")
            continue
        campaign.require(all(record[field][key] == report["tools"][tool][key] for key in ("path", "sha256", "bytes")),
                         "production executable/tool identity differs")
    commands = record["commands"]
    campaign.require([row["label"] for row in commands] == ["configure", "build-core", "link-probe"]
                     and all(row["exit_code"] == 0 for row in commands), "producer build stages differ")
    for row in commands:
        for stream in ("stdout", "stderr"):
            retained = report["artifacts"]["producer-" + row["label"] + "." + stream]
            campaign.require(all(row[stream][key] == retained[key] for key in ("sha256", "bytes")), "producer build log differs")
    config = report["artifacts"]["producer-CMakeCache.txt"]
    campaign.require(all(config[key] == record["configuration"][key] for key in ("sha256", "bytes")), "producer CMake cache differs")
    probe = record["probe"]["path"]
    campaign.require(all(row["argv"][0] == probe for row in report["commands"] if row["label"].startswith("lift/")),
                     "translation did not use the recorded production probe")
    if check_local:
        # Use the existing producer validator while its build outputs exist.
        # Archives retain IR/objects/executables plus the complete build record;
        # the large compiler/probe build is reproducible, not copied per tier.
        available = all(Path(record[key]["path"]).is_file() for key in
                        ("cmake", "compiler", "llvm_config", "core_archive", "configuration", "probe"))
        if available:
            capture_producer.validate_record(record, Path(probe))
            return "existing owner verified local build artifacts and committed sources"
        return "retained build identities; full local producer replay requires the recorded fresh build"
    return "test-only data replay; local producer artifacts not revalidated"


def reduction_binding(report, directory):
    selected = report.get("reduction_control")
    campaign.require(type(selected) is dict, "missing executed reduction control")
    require_artifact(report, selected)
    failure = json.loads(artifact(directory, selected))
    campaign.require(failure.get("classification") == "deliberate-test-only-semantic-mutation", "reduction must remain a test-only failure")
    definitions = [row for row in report["definitions"] if row["identity"] == failure.get("campaign_identity")]
    campaign.require(len(definitions) == 1, "reduction campaign identity differs")
    definition = definitions[0]
    campaign.require(definition["name"] == failure.get("name") == "cpuq_alias8", "unsupported reduction family")
    index = failure["original_input_index"]
    campaign.require(type(index) is int and 0 <= index < len(definition["inputs"]), "invalid original failure index")
    campaign.require(failure["generator"] == definition["generator"] and failure["input"] == definition["inputs"][index]
                     and failure["expected"] == definition["expected"][index], "reduction does not retain the original generated input")
    case = next(row for row in report["cases"] if row["campaign_identity"] == definition["identity"])
    original = bytes.fromhex(case["specimen_hex"])
    mutant = original[:-1] + bytes.fromhex("49b800000000010000004c31c0c3")
    campaign.require(failure["original_specimen_hex"] == original.hex() and failure["specimen_hex"] == mutant.hex()
                     and failure["specimen_sha256"] == hashlib.sha256(mutant).hexdigest(), "reduction specimen mutation differs")
    campaign.require(failure["initial_state"] == definition["initial_state"] and failure["source_revision"] == report["source_revision"]
                     and failure["sources"] == report["sources"] and failure["tools"] == report["tools"], "reduction source/state provenance differs")
    result = failure["reduction"]
    campaign.require(result["category"] == failure["category"] == "upper-parent-bit-32" and
                     result["original_input"] == failure["input"], "reduction mismatch category differs")
    campaign.require(type(result["budget"]) is int and 1 <= result["budget"] <= 512
                     and 1 <= len(result["attempts"]) <= result["budget"], "reduction exceeded its budget")
    current = list(failure["input"])
    for attempt_index, attempt in enumerate(result["attempts"]):
        pair = attempt["input"]
        campaign.require(len(pair) == 2 and all(type(value) is int and 0 <= value <= campaign.MASK for value in pair), "invalid reduced precondition")
        campaign.require(attempt_index != 0 or pair == current, "first reduction attempt must be original")
        if "actual" in attempt:
            expected = campaign.pilot.expected("cpuq_alias8", *pair)
            campaign.require(attempt["expected"] == expected, "reduction oracle changed")
            same = attempt["actual"] ^ expected == 1 << 32
            campaign.require(attempt["same_category"] == same, "reduced case fails differently")
            if same:
                current = pair
        else:
            campaign.require(attempt.get("same_category") is False, "failed execution cannot supply successful reduction")
    campaign.require(result["attempts"][0].get("same_category") is True and result["reduced_input"] == current,
                     "reduction result lacks a same-category execution")
    campaign.require(failure["outcomes"] == {"test-mutant-unicorn": result["attempts"][0]["actual"]}, "original failure execution differs")
    return {"original_input": failure["input"], "reduced_input": current, "attempts": len(result["attempts"]),
            "category": result["category"], "scope": "retained actual mutation executions; use reproduce_reference for fresh execution"}


def failure_payloads(report):
    """Retain the first established input failure and every interrupted batch.

    A process failure is unlocalized: even a completed output prefix does not
    establish which input caused it. Its exact bounded batch is independently
    replayable, without claiming the first missing or last completed input failed.
    """
    capsules = []
    for case, definition in zip(report["cases"], report["definitions"]):
        indices = sorted({failure["index"] for result in case["executions"].values()
                          for failure in result["summary"]["failures"]})
        interrupted = []
        for configuration in sorted(case["executions"]):
            result = case["executions"][configuration]
            for batch in result.get("batches", []):
                if batch["status"] == "completed":
                    continue
                first, count = batch["first_index"], batch["submitted_inputs"]
                missing = batch["first_missing_index"]
                interrupted.append({"configuration": configuration, "batch": batch,
                                    "ordered_inputs": definition["inputs"][first:first + count],
                                    "expected": definition["expected"][first:first + count],
                                    "first_missing_input_index": None if missing is None else first + missing,
                                    "attribution": "unlocalized process outcome; no failing input or guest instruction established"})
        if not indices and not interrupted:
            continue
        index = indices[0] if indices else None
        capsules.append({"schema": "forge.cpu3f-failure.v1", "classification": "observed-campaign-failure",
                         "campaign_identity": definition["identity"], "case_name": case["name"], "name": definition["name"],
                         "generator": definition["generator"], "original_input_index": index,
                         "input": None if index is None else definition["inputs"][index],
                         "expected": None if index is None else definition["expected"][index],
                         "initial_state": definition["initial_state"], "specimen_hex": case["specimen_hex"],
                         "specimen_sha256": case["specimen_sha256"], "source_revision": report["source_revision"],
                         "sources": report["sources"], "tools": report["tools"],
                         "variants": {key: {field: row[field] for field in ("ir", "darwin_object") if field in row}
                                      for key, row in case["variants"].items()},
                         "execution_artifacts": {key: {field: row[field] for field in ("object", "executable") if field in row}
                                                 for key, row in case["executions"].items()},
                         "outcomes": {} if index is None else {key: row["rows"][index] for key, row in case["executions"].items()},
                         "interrupted_batches": interrupted, "all_failed_input_indices": indices,
                         "first_established_divergence": "scalar/reference execution outcome" if indices else "unlocalized batch process outcome"})
    return capsules


def failure_bindings(report, directory):
    expected = failure_payloads(report)
    retained = report.get("failures")
    campaign.require(type(retained) is list and len(retained) == len(expected), "missing or extra failure capsule")
    for record, payload in zip(retained, expected):
        require_artifact(report, record)
        campaign.require(json.loads(artifact(directory, record)) == payload, "failure capsule differs from validated observations/provenance")
    return len(expected)


def validate(directory, *, check_sources=True):
    begin = time.monotonic()
    directory = Path(directory).resolve()
    report_path = directory / "report.json"
    campaign.require(report_path.stat().st_size <= campaign.MAX_REPORT_BYTES, "campaign report storage budget exceeded")
    report = json.loads(report_path.read_bytes())
    campaign.require(report.get("schema") == "forge.cpu3f-experiment.v1", "unknown campaign evidence schema")
    campaign.require(report.get("source_unchanged_during_capture") is True, "source changed during campaign")
    campaign.require(report.get("qualification_effect") == "none: generated domains require explicit observation reassessment",
                     "campaign must not assert qualification authority")
    payload_bytes = 0
    for name, record in report["artifacts"].items():
        campaign.require(record["path"] == name, "artifact catalog key differs")
        payload_bytes += len(artifact(directory, record))
    campaign.require(payload_bytes <= 64 * 1024 * 1024, "retained artifact budget exceeded")
    campaign.require(set(report["sources"]) == set(source_paths()), "incomplete producer/reference source scope")
    stage_bindings(report)
    producer_replay = producer_binding(report, directory, check_local=check_sources)
    if check_sources:
        from evidence_revisions import History
        sources = report["sources"]
        originals = History(campaign.ROOT).read_many(report["source_revision"], sorted(sources))
        for path, identity in sources.items():
            campaign.require(identity["matches_source_revision"] is True, "uncommitted producing source")
            raw = originals[path]
            campaign.require(len(raw) == identity["bytes"] and hashlib.sha256(raw).hexdigest() == identity["sha256"],
                             "historical producer source differs: " + path)
            campaign.require(campaign.file_digest(campaign.ROOT / path) == identity["sha256"],
                             "changed producer/reference dependency requires reassessment: " + path)
    expected_names = [(name, 0) for name in campaign.pilot.FUNCTIONS] + [("cpuq_sequence", 1), ("cpuq_sequence", 2)]
    campaign.require(len(report["definitions"]) == len(report["cases"]) == len(expected_names), "incomplete campaign specimen inventory")
    campaign.require([(row["name"], row["sequence_template"]) for row in report["definitions"]] == expected_names,
                     "missing or reordered campaign definitions")
    configurations = ("unicorn", "forge-macos-baseline", "forge-macos-o2", "native-linux-x64", "forge-linux-baseline", "forge-linux-o2")
    summaries = []
    original_code = campaign.pilot.independent_image(artifact(directory, report["images"]["0"]["image"]), "exe")["code"]
    for case, definition in zip(report["cases"], report["definitions"]):
        campaign.validate_definition(definition)
        campaign.require(case["campaign_identity"] == definition["identity"], "case/input/oracle binding differs")
        campaign.require("inputs" not in case and "expected" not in case, "case must refer to its single campaign input definition")
        expected_tag = definition["name"] + (f"-template-{definition['sequence_template']}" if definition["sequence_template"] else "")
        campaign.require(case["name"] == expected_tag and case["template"] == definition["sequence_template"], "specimen template binding differs")
        image_record = report["images"][str(case["template"])]
        source = artifact(directory, image_record["source"])
        campaign.require(source == (".set COFF, 1\n" + campaign.sequence_source(case["template"])).encode(), "generated template changed")
        image = artifact(directory, image_record["image"])
        layout = Layout(image)
        rva = image_record["exports"][definition["name"]]
        campaign.require(rva == case["entry_rva"], "different selected PE entry")
        pdata, size = layout.directory(3)
        extents = [struct.unpack_from("<III", image, layout.file_offset(pdata) + at) for at in range(0, size, 12)]
        ends = [end for start, end, _ in extents if start == rva]
        campaign.require(len(ends) == 1, "ambiguous selected function extent")
        body = image[layout.file_offset(rva):layout.file_offset(rva) + ends[0] - rva]
        campaign.require(body.hex() == case["specimen_hex"] and hashlib.sha256(body).hexdigest() == case["specimen_sha256"],
                         "selected specimen bytes differ from retained PE")
        if case["template"] == 0:
            campaign.require(body.hex() == original_code[definition["name"]]["hex"], "changed original case body")
        campaign.require(set(case["executions"]) == set(configurations), "missing reference or target configuration")
        summary = {"campaign": definition["identity"], "accounting": definition["accounting"], "configurations": {}}
        for configuration, result in case["executions"].items():
            derived = campaign.validate_matrix(definition, result["rows"])
            if "batches" in result:
                derived = execution.validate_batch_evidence(definition, result)
                require_artifact(report, result["executable"])
                executable = result["executable"]["path"]
                campaign.require(all(Path(row["executable"]).name == executable for row in result["batches"]),
                                 "batch executable binding differs")
                expected_executable = {"sha256": result["executable"]["sha256"], "size": result["executable"]["bytes"]}
                campaign.require(all(row.get("executable_before") == expected_executable
                                     and row.get("executable_after") == expected_executable for row in result["batches"]),
                                 "batch executable content binding differs")
            else:
                campaign.require(result["summary"] == derived, "aggregate summary differs from observations")
            if configuration == "unicorn":
                from unicorn_reference import INITIAL_RSP, STOP
                for row in result["rows"]:
                    if row["status"] == "completed":
                        observed = row["architectural_observation"]
                        campaign.require(observed["result"] == row["actual"] and observed["rip"] == STOP
                                         and observed["rsp"] == INITIAL_RSP + 8, "reference completion or projection differs")
            if configuration.startswith("forge-macos-"):
                campaign.require(derived["status"] == "incomplete" and derived["completed_observations"] == 0,
                                 "supplemental producer cannot populate native qualification cells")
            summary["configurations"][configuration] = derived
        reference = case["executions"]["native-linux-x64"]
        if "batches" in reference:
            tag = case["name"]
            linked = command(report, "link-reference/" + tag)
            origin = Path(linked["argv"][-1]).parent
            output_binding(report, "link-reference/" + tag, origin / reference["executable"]["path"],
                           [origin / "reference-harness.o", origin / reference["object"]["path"],
                            origin / reference["bridge"]["path"]])
            campaign.require(artifact(directory, reference["bridge"]).decode() ==
                             campaign.pilot.independent_linux_bridge(definition["name"]), "reference bridge differs")
            symbols = command(report, f"reference-symbols/{case['template']}")["stdout"]
            raw = artifact(directory, report["artifacts"][f"reference-template-{case['template']}.bin"])
            selected = []
            for line in symbols.splitlines():
                fields = line.split()
                if fields[0] == definition["name"]:
                    offset, extent = int(fields[2], 16), int(fields[3], 16)
                    selected.append(raw[offset:offset + extent])
            campaign.require(selected == [body], "native reference body differs from the selected PE specimen")
        for variant, config in (("baseline", "forge-linux-baseline"), ("O2", "forge-linux-o2")):
            actual = case["executions"][config]
            if "batches" not in actual:
                continue
            item = case["variants"][variant]
            campaign.require(item["linux_execution"] == {"configuration": config}, "variant execution association differs")
            for key in ("ir", "darwin_object"):
                require_artifact(report, item[key])
            tag = case["name"]
            # Paths in commands refer to the original capture directory. Replay
            # binds basenames and content identities, permitting archive moves.
            original_directory = Path(command(report, "lift/" + tag)["argv"][-1]).parent
            base = original_directory / (tag + ".baseline.ll")
            current = original_directory / item["ir"]["path"]
            lifted = command(report, "lift/" + tag)
            campaign.require(lifted["argv"][1:] == [str(original_directory / image_record["image"]["path"]), f"{rva:x}", str(base)],
                             "production translation input differs")
            if variant == "baseline":
                checked = command(report, "verify/" + tag)
                campaign.require(checked["argv"][1:] == ["-passes=verify", "-disable-output", str(base)], "baseline verifier differs")
                campaign.require(current == base, "baseline IR substituted")
            else:
                checked = command(report, "optimize/" + tag)
                campaign.require(checked["argv"][1:] == ["-S", "-passes=verify,default<O2>,verify", str(base), "-o", str(current)],
                                 "O2 pipeline or input differs")
            codegen = output_binding(report, "codegen-linux/" + tag + "." + variant,
                original_directory / actual["object"]["path"], [current])
            campaign.require(codegen["argv"][1:5] == ["-O=2", "-mtriple=x86_64-unknown-linux-gnu", "-relocation-model=pic", "-filetype=obj"],
                             "supplemental code generation configuration differs")
            output_binding(report, "link-linux/" + tag + "." + variant,
                           original_directory / actual["executable"]["path"],
                           [original_directory / "harness.o", original_directory / actual["object"]["path"]])
            arm = original_directory / item["darwin_object"]["path"]
            arm_command = output_binding(report, "codegen-arm64/" + tag + "/" + variant, arm, [current])
            campaign.require(arm_command["argv"][1:] == ["-O=2", "-filetype=obj", str(current), "-o", str(arm)],
                             "Darwin object configuration differs")
            inspected = command(report, "inspect-arm64/" + tag + "/" + variant)
            campaign.require(inspected["argv"][1:] == ["--file-header", str(arm)], "Darwin object inspection differs")
            import inspect_ir
            campaign.require(item["darwin_object_header"] == inspect_ir.darwin_object_header(inspected["stdout"]),
                             "Darwin object header differs")
            campaign.require(item["target"] == inspect_ir.validate_ir_target(artifact(directory, item["ir"]).decode(), rva),
                             "IR target identity differs")
        summaries.append(summary)
    reduction = reduction_binding(report, directory)
    failure_count = failure_bindings(report, directory)
    complete = all(row["configurations"][config]["status"] == "complete" for row in summaries
                   for config in ("unicorn", "native-linux-x64", "forge-linux-baseline", "forge-linux-o2"))
    # No aggregate pass can hide a per-input disagreement or missing variant.
    if report["status"] == "supplemental-complete":
        campaign.require(complete, "asserted supplemental success lacks complete outcomes")
    return {"schema": "forge.cpu3f-replay.v1", "supplemental_complete": complete,
            "native_qualification": "incomplete", "campaigns": summaries, "payload_bytes": payload_bytes,
            "report_bytes": report_path.stat().st_size,
            "producer_replay": producer_replay, "reduction": reduction,
            "failure_capsules": failure_count,
            "elapsed_seconds": time.monotonic() - begin}


def accounting():
    """Ask the existing evaluator; experimental domains supply no passing rows."""
    import qualification
    from qualification_evidence import CONFIGURATIONS, load_catalog
    cases, metadata = load_catalog()
    result = qualification.evaluate(qualification.read_json(qualification.ASSOCIATIONS), cases,
                                    CONFIGURATIONS, qualification.read_json(qualification.BASELINE))
    result.update(mode="structural-only; CPU.3f generated domains are supplemental", evidence=metadata)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--qualification-report", type=Path)
    args = parser.parse_args()
    result = validate(args.directory)
    if args.report:
        args.report.write_text(json.dumps(result, indent=2) + "\n")
    if args.qualification_report:
        args.qualification_report.write_text(json.dumps(accounting(), indent=2) + "\n")
    print(json.dumps({key: result[key] for key in ("supplemental_complete", "native_qualification", "payload_bytes", "elapsed_seconds")}))
    return int(not result["supplemental_complete"])


if __name__ == "__main__":
    raise SystemExit(main())
