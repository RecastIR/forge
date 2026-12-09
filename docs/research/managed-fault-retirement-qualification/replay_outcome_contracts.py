"""Retrospectively apply EXEC.2b.2 obligations to one retained EXEC.2b.1 run.

Usage: python3 -B replay_outcome_contracts.py NATIVE_RUN_DIRECTORY REPORT.json
       [--evidence release|sanitize]

The original native artifact and historical source snapshot are pinned before
loading their historical comparator. Its v2 interpretation remains unchanged.
Current contracts are rebuilt from fixture metadata and selected IR, then the
current native qualification validator reads the original observed events. This
produces a retrospective report, never a replacement native receipt or a claim
that the current implementation executed on Darwin.
"""

import argparse
from contextlib import contextmanager
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[2]
HISTORICAL_HEAD = "c81cebd69eabfe90c376b473d1753f729a9ee175"
HISTORICAL_MERGE = "6a05d5df2babbef12ba3d03bc1c01e3182c9358d"
HISTORICAL_TREE = "0f085fb757e7018a69a065c51ecee6a09488f625"
SOURCE_ARCHIVE = HERE / "exec2b2-historical-producer.zip"
SOURCE_SHA256 = "c159c69ec27ee002c62ae01b68a360f01471527b8fe2f935db7e3cc8827af26e"
NATIVE_ARTIFACTS = {
    "release": dict(
        archive="exec2b2-release-native-diagnostics.zip", artifact_id=16228672436,
        sha256="3ae1678a424f8636b06cf05de310dbfe0672e08d1c5bbca6a500c378dfa2c524",
        directory="forge/forge/build/release/exec-retirement/run-8sev8qbg/",
        configuration="Release", preset="release", job="macos-presets",
        sanitizers_cache_value="OFF", sanitizers_requested=False),
    "sanitize": dict(
        archive="exec2b2-sanitize-native-timings.zip", artifact_id=16229964548,
        sha256="04b4edffd8f28b75a491157c1771c8f4847ffef451855bc4729585850c531fdf",
        directory="exec-retirement/run-6zpwgmms/",
        configuration="Debug", preset="sanitize", job="macos-sanitize",
        sanitizers_cache_value="TRUE", sanitizers_requested=True),
}
OBSERVER = "tests/integration/execution_observation.py"
DRIVER = "tests/integration/test_process.py"
COMPARATOR = "tests/differential/reference/execution_retirement.py"
PRESERVED_SOURCES = (
    "tests/fixtures/executable-execution-retirement.s",
    "tests/fixtures/generate.py",
    "tests/support/process.cpp",
    "tests/support/abi_services.h",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    data = Path(path).read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def pinned_bytes(path, expected, message):
    data = Path(path).read_bytes()
    require(hashlib.sha256(data).hexdigest() == expected, message)
    return data


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@contextmanager
def historical_sources():
    source_bytes = pinned_bytes(SOURCE_ARCHIVE, SOURCE_SHA256,
                                "historical source archive differs from its pinned identity")
    # The digest above authenticates this exact reviewed, regular-file archive;
    # no caller-supplied source code is imported or extracted.
    with tempfile.TemporaryDirectory(prefix="forge-exec2b2-history-") as temporary:
        source = Path(temporary)
        with ZipFile(io.BytesIO(source_bytes)) as archive:
            archive.extractall(source)
        manifest = json.loads((source / "source-manifest.json").read_bytes())
        require((manifest["revision"], manifest["tree"], manifest["tested_merge_revision"]) ==
                (HISTORICAL_HEAD, HISTORICAL_TREE, HISTORICAL_MERGE),
                "historical source snapshot has a different publication identity")
        for item in manifest["files"]:
            require(identity(source / item["path"]) == {key: item[key] for key in ("bytes", "sha256")},
                    f"historical source differs: {item['path']}")
        dependencies = ("crt_streams", "provider_pair", "lifecycle", "protocol")
        names = (*dependencies, "_exec2b2_historical_comparator", "_exec2b2_historical_observer")
        previous = {name: sys.modules.pop(name) for name in names if name in sys.modules}
        search_path = list(sys.path)
        try:
            sys.path.insert(0, str(source / "tests/differential/reference"))
            comparator = load_module(names[-2], source / COMPARATOR)
            observer = load_module(names[-1], source / OBSERVER)
            for name in dependencies:
                require(Path(sys.modules[name].__file__).resolve() ==
                        source / f"tests/differential/reference/{name}.py",
                        "historical comparator imported a nonhistorical dependency")
            yield source, manifest, comparator, observer
        finally:
            sys.path[:] = search_path
            for name in names:
                sys.modules.pop(name, None)
            sys.modules.update(previous)


def old_projection(contract):
    """Remove only the explicit v3 additions, leaving all v2 structure intact."""
    projected = copy.deepcopy(contract)
    projected.pop("schema")
    projected.pop("terminal_observation")
    for path in projected["paths"].values():
        for event in path or []:
            if event["event"] == "return":
                event.pop("normal")
                event.pop("result")
    return projected


def rejected(call, diagnostic):
    try:
        call()
    except ValueError as error:
        require(diagnostic in str(error), f"negative control failed for an unrelated reason: {error}")
        return str(error)
    raise ValueError("negative control was incorrectly accepted")


def source_compatibility(source, producer):
    rows = []
    require(set(producer["sources_sha256"]) == set(PRESERVED_SOURCES) | {OBSERVER, DRIVER},
            "historical observation owner inventory differs")
    for path, expected in sorted(producer["sources_sha256"].items()):
        historical = identity(source / path)["sha256"]
        current = identity(REPOSITORY / path)["sha256"]
        require(historical == expected, "historical owner source is not bound to the native producer")
        if path in PRESERVED_SOURCES:
            require(current == historical, f"historical observations are inapplicable to changed source: {path}")
        rows.append(dict(path=path, historical_sha256=historical, current_sha256=current,
                         interpretation="unchanged observation/fixture source" if path in PRESERVED_SOURCES else
                         "explicitly corrected qualification owner; historical implementation remains frozen"))
    return rows


def replay_record(record, bodies, contract, observer, historical):
    tokens, snapshots = set(), []
    for execution, case in enumerate(record["inputs"], 1):
        events = [event for event in record["events"] if event["execution"] == execution]
        # Both calls use the same original events and seven-field expected result.
        historical.validate_trace(events, bodies, case["result"], traced=record["traced"],
                                  contract=record["contract"])
        actual = observer.validate_trace(events, bodies, case["result"], traced=record["traced"],
                                         contract=contract)
        require(actual["invocation"] not in tokens, "historical occurrence reuses invocation authority")
        tokens.add(actual["invocation"])
        require(actual["effects"] == case["effects"] and actual["last_error"] == case["last_error"],
                "retained guest-visible effects or last error differ from original fixture obligations")
        if case["window"] is not None:
            require(actual["stack"] == case["window"] and actual["progress"] == case["pending"],
                    "retained REP stack/progress differs from original fixture obligations")
        snapshot = {key: actual[key] for key in
                    ("result", "effects", "last_error", "stack", "active", "routing", "callback", "stacks")}
        snapshot["progress"] = actual["progress"] if case["pending"] is not None else None
        snapshots.append(snapshot)
    require(snapshots == record["observations"], "replayed snapshots differ from the original native receipt")
    return snapshots


def reproduction(record, contract, observer, historical):
    bodies = {int(key): value for key, value in record["bodies"].items()}
    original = [event for event in record["events"] if event["execution"] == 1]
    expected = record["inputs"][0]["result"]
    delayed = copy.deepcopy(original)
    first = next(event for event in delayed if event["event"] == "return")
    require(bodies[first["body"]] == contract["terminal_observation"]["body"] and first["normal"] == 0
            and first["result"] == expected, "original direct trace lacks the expected C fault return")
    first["normal"], first["result"] = 1, [0] * 7
    historical.validate_trace(delayed, bodies, expected, traced=True, contract=record["contract"])
    diagnostic = rejected(lambda: observer.validate_trace(delayed, bodies, expected, traced=True, contract=contract),
                          "scenario-specific outcome obligation")
    schema_diagnostic = rejected(
        lambda: observer.validate_trace(original, bodies, expected, traced=True, contract=record["contract"]),
        "required v3 return outcome obligations")
    return dict(source_record=record["record_path"], source_execution=1,
                classification="synthetic negative control derived from retained native observations",
                changes=["C return normal: 0 -> 1", "C return result: expected fault -> pending"],
                historical_validator_accepts=True, strengthened_validator_rejects=diagnostic,
                unchanged_historical_contract_rejected=schema_diagnostic,
                expected_result=expected, original_events=original, negative_control_events=delayed)


def replay(native_directory, *, evidence="release"):
    native_directory = Path(native_directory).resolve()
    require(evidence in NATIVE_ARTIFACTS, "unknown historical native artifact selection")
    selected_artifact = NATIVE_ARTIFACTS[evidence]
    native_bytes = pinned_bytes(HERE / selected_artifact["archive"], selected_artifact["sha256"],
                                "retained native artifact differs from its authenticated GitHub digest")
    original_manifest = (native_directory / "manifest.json").read_bytes()
    with ZipFile(io.BytesIO(native_bytes)) as archive:
        require(original_manifest == archive.read(selected_artifact["directory"] + "manifest.json"),
                "native run manifest does not belong to the selected retained historical artifact")
    validation_paths = (OBSERVER, DRIVER, COMPARATOR, str(Path(__file__).resolve().relative_to(REPOSITORY)))
    validation_sources = {path: identity(REPOSITORY / path) for path in validation_paths}
    observer = load_module("_exec2b2_current_observer", REPOSITORY / OBSERVER)
    with historical_sources() as (source, source_manifest, comparator, historical):
        # This exact historical function verifies all source, product, record,
        # stream and raw/instrumented bindings under its original v2 semantics.
        native = comparator.native_run(native_directory)
        producer = native["producer"]
        require((producer["reviewed_head"], producer["revision"], producer["tree"],
                 producer["run_id"], producer["run_attempt"]) ==
                (HISTORICAL_HEAD, HISTORICAL_MERGE, HISTORICAL_TREE, "48181347300", "1"),
                "native producer differs from the reviewed historical qualification")
        for field in ("configuration", "preset", "job", "sanitizers_cache_value", "sanitizers_requested"):
            require(type(producer.get(field)) is type(selected_artifact[field]) and
                    producer[field] == selected_artifact[field],
                    f"native producer {field} differs from the selected historical artifact contract")
        compatibility = source_compatibility(source, producer)
        fixture = json.loads((native_directory / "fixture.json").read_bytes())
        image_base = int(fixture["image_base_va"], 16)
        exports = {name: int(item["rva"], 16) for item in fixture["exports"] for name in item["names"]}
        records, contracts, snapshots = [], {}, {}
        for record in native["records"]:
            prefix = record["selected_ir"]["path"].removesuffix(".selected.ll")
            if prefix not in contracts:
                selected = (native_directory / record["selected_ir"]["path"]).read_text()
                observed, bodies = observer.native_returns(selected)
                require(observed.encode() == (native_directory / (prefix + ".observed.ll")).read_bytes(),
                        "current instrumentation differs from the actual historical observed module")
                contract = observer.scenario_contract(record["root"], exports, selected, bodies,
                                                      optimized=record["variant"] == "retirement.o2.ll",
                                                      image_base=image_base)
                require(old_projection(contract) == record["contract"],
                        "strengthened contract changes the reviewed historical activation projection")
                contracts[prefix] = dict(
                    bodies=bodies, contract=contract,
                    contract_sha256=hashlib.sha256(encoded(contract)).hexdigest(),
                    historical_contract=record["contract_identity"], selected_ir=record["selected_ir"],
                    observed_ir=dict(path=prefix + ".observed.ll",
                                     **identity(native_directory / (prefix + ".observed.ll"))),
                    instrumentation_byte_identical=True, historical_projection_identical=True)
            current = contracts[prefix]
            require({int(key): value for key, value in record["bodies"].items()} == current["bodies"],
                    "historical body inventory differs from current selected-module inspection")
            snapshots[record["record_path"]] = replay_record(record, current["bodies"], current["contract"],
                                                              observer, historical)
            records.append(dict(path=record["record_path"],
                                sha256=native["records_sha256"][record["record_path"]],
                                occurrences=len(record["inputs"]), traced=record["traced"],
                                original_ir_sha256=record["ir_sha256"],
                                original_object_sha256=record["object_sha256"],
                                original_executable_sha256=record["executable_sha256"],
                                original_stdout=record["stdout"], original_stderr=record["stderr"],
                                historical_validation="passed", strengthened_validation="passed"))
        for raw, traced in zip(native["records"][::2], native["records"][1::2]):
            require(snapshots[raw["record_path"]] == snapshots[traced["record_path"]],
                    "raw/instrumented effects differ after strengthened replay")
        occurrences = sum(record["occurrences"] for record in records)
        require((len(records), len(contracts), occurrences) == (36, 18, 196),
                "historical native scope differs from its reviewed complete inventory")
        direct = next(record for record in native["records"]
                      if record["record_path"] == "direct-baseline-traced.record.json")
        controls = reproduction(direct, contracts["direct-baseline"]["contract"], observer, historical)
        require((native_directory / "manifest.json").read_bytes() == original_manifest,
                "historical native manifest changed during retrospective replay")
        require(validation_sources == {path: identity(REPOSITORY / path) for path in validation_paths},
                "current validation sources changed during retrospective replay")
        return dict(
            schema="forge.execution-retirement-outcome-replay.v1", status="passed",
            classification="retrospective validation of historical native execution",
            fresh_native_execution=False, native_receipt_rewritten=False,
            native_qualification_of_current_implementation=False,
            limitations=["Does not execute regenerated native code or qualify the current merged producer.",
                         "Only the selected historical configuration; other native and reference gates remain separate.",
                         "First required terminal observation is not the production result-publication store.",
                         "Cleanup-error architecture and existing managed-execution restrictions are unchanged."],
            historical_native_artifact=dict(path=selected_artifact["archive"],
                                            artifact_id=selected_artifact["artifact_id"],
                                            sha256=selected_artifact["sha256"], selection=evidence,
                                            native_directory=selected_artifact["directory"].rstrip("/")),
            historical_source_archive=dict(path=SOURCE_ARCHIVE.name, sha256=SOURCE_SHA256,
                                           revision=source_manifest["revision"], tree=source_manifest["tree"]),
            original_producer=producer, original_producer_sha256=native["producer_sha256"],
            original_manifest_sha256=native["manifest_sha256"], original_schema="forge.execution-retirement.v2",
            source_compatibility=compatibility,
            current_validation_sources=validation_sources,
            checked=dict(records=36, occurrences=196, contracts=18, raw_instrumented_pairs=18,
                         historical_owner_receipt="passed", original_guest_visible_effects="passed",
                         applicable_rep_stack_and_progress="passed", authority_retirement="passed"),
            contracts=contracts, records=records, negative_controls=controls)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native_run", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--evidence", choices=tuple(NATIVE_ARTIFACTS), default="release")
    args = parser.parse_args()
    require(args.native_run.resolve() not in args.report.resolve().parents,
            "retrospective report must not modify the original native evidence directory")
    report = replay(args.native_run, evidence=args.evidence)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_bytes(encoded(report))
    print(json.dumps(dict(status=report["status"], classification=report["classification"],
                          checked=report["checked"]), sort_keys=True))


if __name__ == "__main__":
    main()
