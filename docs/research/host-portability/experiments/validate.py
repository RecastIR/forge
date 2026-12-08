#!/usr/bin/env python3
"""Validate mechanism-record integrity; this never qualifies a Forge target."""

import argparse
import json
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parents[1]))
from evidence_revisions import History, MissingHistory, sha256
from emitted_artifacts import validate_assembly, validate_ir
from object_relationships import decode_object, legacy_observation, validate_fixture_object

CONFIG_PATH = "docs/research/host-portability/experiments/config.json"
HISTORICAL_PRODUCER = "1f2f0c7910e61b584a26c38791688e0b7ec7b20a"
REPLAY_SOURCES = ("validate.py", "object_relationships.py", "emitted_artifacts.py")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
IDS = ("E1.windows-x64", "E1.darwin-arm64", "E2.windows-executable", "E3.windows-memory",
       "E4.windows-abi-native", "E5.three-path-differential")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def invalid(value):
        raise ValueError(f"invalid JSON number: {value}")

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


def validate_config(config):
    require(config["schema"] == "forge.host0.mechanism-configuration.v1", "unknown configuration schema")
    require(config["producer_contract"] == "HOST0-LLVM19-CAPI-1", "unknown producer contract")
    require(config["llvm_version"] == "19.1.7" and config["forge_llvm_pin"] == "23.1.5", "toolchain contract changed")
    require(config["guest_configuration"] is None, "standalone LLVM fixture has no guest configuration")
    require([item["id"] for item in config["experiments"]] == list(IDS), "declared experiment inventory changed")
    require(len(config["sources"]) == len(set(config["sources"])), "duplicate source")
    require(CONFIG_PATH in config["sources"] and config["input"] in config["sources"], "source scope incomplete")


def safe_file(folder, relative):
    path = Path(relative)
    require(not path.is_absolute() and ".." not in path.parts, "unsafe artifact path")
    target = folder / path
    require(target.is_file() and not target.is_symlink(), f"missing or nonregular artifact: {relative}")
    require(target.resolve().is_relative_to(folder.resolve()), "artifact escapes capture directory")
    return target


def decoded_object(raw, target):
    """Preserve the original inspector/receipt projection without losing replay facts."""
    return legacy_observation(decode_object(raw, target))


def validate_observation(row, target, config, folder, receipt, fixture):
    commands = row["commands"]
    require(len(commands) == 1, "cross-compilation requires one bounded child")
    command = commands[0]
    expected_argv = [receipt["python"]["executable"], "-B",
                     receipt["source_root"] + "/docs/research/host-portability/experiments/llvm_probe.py",
                     "--library", receipt["llvm_library"]["path"], "--config",
                     receipt["source_root"] + "/" + CONFIG_PATH, "--input",
                     receipt["source_root"] + "/" + config["input"], "--experiment", target["id"],
                     "--output", receipt["output_directory"] + "/" + target["prefix"]]
    require(command["argv"] == expected_argv and command["cwd"] == receipt["source_root"], "command identity mismatch")
    require(command["timeout_seconds"] == 45 and type(command["timed_out"]) is bool, "invalid command budget")
    require(type(command["stdout"]) is str and type(command["stderr"]) is str, "invalid raw command streams")
    require((command["timed_out"] and command["exit_code"] is None)
            or (not command["timed_out"] and type(command["exit_code"]) is int), "invalid command exit state")
    require(type(command["elapsed_seconds"]) in (int, float) and command["elapsed_seconds"] >= 0,
            "invalid command duration")
    if row["status"] == "failed":
        require(row.get("failure_stage") in ("cross-codegen", "observation-decode"), "unknown failure stage")
        require("observation" not in row, "failed capture cannot publish successful observation")
        if row["failure_stage"] == "cross-codegen":
            require(command["exit_code"] != 0 or command["timed_out"], "failed codegen has no failure evidence")
        else:
            require(command["exit_code"] == 0 and not command["timed_out"], "decode stage cannot conceal command failure")
            try:
                read_json(command["stdout"])
            except ValueError:
                pass
            else:
                raise ValueError("observation-decode label has no actual JSON decoding failure")
        return
    require(row["status"] == "cross_compiled", "invalid cross-compilation outcome")
    require(type(command["exit_code"]) is int and command["exit_code"] == 0
            and not command["timed_out"] and command["stderr"] == "", "failed command labelled cross_compiled")
    observation = read_json(command["stdout"])
    require(observation == row["observation"], "raw observation differs from summary")
    require(observation["triple"] == target["triple"] and observation["codegen"] == config["codegen"]
            and observation["llvm_version"] == config["llvm_version"], "wrong LLVM target/codegen/version")
    require(observation["input_sha256"] == receipt["source_files"][config["input"]], "wrong fixture")
    prefix = target["prefix"]
    require(set(row["artifacts"]) == {f"{prefix}/module.{suffix}" for suffix in ("ll", "s", "object")},
            "incomplete or unexpected artifact inventory")
    ir = safe_file(folder, f"{prefix}/module.ll").read_text()
    ir_properties = validate_ir(fixture, ir, target["triple"], observation["data_layout"])
    assembly = safe_file(folder, f"{prefix}/module.s").read_text()
    assembly_properties = validate_assembly(assembly, target["triple"])
    details = observation["object"]
    decoded = decode_object(safe_file(folder, f"{prefix}/module.object").read_bytes(), target)
    require(details == legacy_observation(decoded),
            "LLVM object observations differ from independently decoded artifact")
    object_relationships = validate_fixture_object(decoded, target)
    require(details["llvm_binary_type"] == (5 if target["format"] == "COFF" else 12), "LLVM object format mismatch")
    require(set(target["required_symbols"]).issubset(item["name"] for item in details["symbols"]),
            "required object symbol absent")
    require(set(target["required_sections"]).issubset(item["name"] for item in details["sections"]),
            "required object section absent")
    require(any(item["relocations"] for item in details["sections"]), "missing relocation observations")
    return {"experiment": target["id"], "status": "validated",
            "ir": ir_properties, "assembly": assembly_properties, "object": object_relationships,
            "cross_artifact_consistency": {
                "method": "Each artifact is independently checked against the same historical fixture contract",
                "shared_properties": ["function and external identity", "global definitions and initializer",
                                      "global pointer target", "mutable global read/write references",
                                      "requested native unwind representation"],
                "assembly_only": ["argument registers and stack offsets", "register preservation",
                                  "stack allocation and restoration", "instruction ordering"],
                "native_machine_code_equivalence": False}}


def validate(folder, producer, history):
    producer = history.commit(producer)
    require(producer == HISTORICAL_PRODUCER,
            "this replay contract covers only the original HOST.0 LLVM 19.1.7 producer; "
            "future producers require a separately reviewed fixture contract")
    config = read_json(history.read(producer, CONFIG_PATH))
    validate_config(config)
    fixture = history.read(producer, config["input"]).decode("utf-8")
    receipt_bytes = safe_file(folder, "receipt.json").read_bytes()
    receipt = read_json(receipt_bytes)
    require(receipt["schema"] == "forge.host0.mechanism-capture.v1", "unknown receipt schema")
    require(receipt["producer"] == producer, "receipt does not belong to requested producer")
    require(receipt["baseline"] == config["baseline"] and history.is_ancestor(config["baseline"], producer),
            "invalid baseline relationship")
    require(receipt["configuration"] == config and receipt["producer_contract"] == config["producer_contract"],
            "receipt differs from historical producer configuration")
    require(receipt["configuration_sha256"] == sha256(history.read(producer, CONFIG_PATH)), "configuration digest differs")
    require(set(receipt["source_files"]) == set(config["sources"]), "source inventory differs")
    for path, digest in receipt["source_files"].items():
        require(digest == sha256(history.read(producer, path)), f"historical source mismatch: {path}")
    require(receipt["forge_integration"] is False and receipt["native_target_execution"] is False,
            "mechanism capture cannot claim native or Forge execution")
    require(receipt["host"]["system"] and receipt["host"]["machine"], "missing capture host")
    for tool in (receipt["python"], receipt["llvm_library"]):
        require(DIGEST.fullmatch(tool["sha256"]), "missing tool binary identity")
    expected = {item["id"]: item for item in config["experiments"]}
    actual = receipt["experiments"]
    require(len(actual) == len(expected) and {row["id"] for row in actual} == set(expected),
            "missing, duplicate or unexpected experiment")
    recorded = {"receipt.json"}
    reconstructed = []
    for row in actual:
        target = expected[row["id"]]
        for path, digest in row["artifacts"].items():
            require(path not in recorded, "shared artifact identity")
            recorded.add(path)
            require(DIGEST.fullmatch(digest) and sha256(safe_file(folder, path).read_bytes()) == digest,
                    f"artifact digest mismatch: {path}")
        if target["mode"] == "not-run":
            require(row["status"] == "not_run" and row["reason"] == target["prerequisite"]
                    and row["commands"] == [] and row["artifacts"] == {} and "observation" not in row,
                    "unexecuted native experiment promoted or misrepresented")
        else:
            replay = validate_observation(row, target, config, folder, receipt, fixture)
            if replay is not None:
                reconstructed.append(replay)
    files = {str(path.relative_to(folder)) for path in folder.rglob("*") if path.is_file()}
    require(files == recorded, "unrecorded capture artifact")
    return {"integrity": "valid", "producer": producer,
            "cross_compiled": [row["id"] for row in actual if row["status"] == "cross_compiled"],
            "failed": [row["id"] for row in actual if row["status"] == "failed"],
            "not_run": [row["id"] for row in actual if row["status"] == "not_run"],
            "native_target_qualified": False, "forge_integration_qualified": False,
            "replay_validation": {
                "schema": "forge.host0.historical-replay.v1",
                "contract": "HOST0-LLVM19-CAPI-1/fixture-relationships-v1",
                "historical_observation_schema": receipt["schema"],
                "capture_receipt_sha256": sha256(receipt_bytes),
                "fixture_sha256": sha256(fixture.encode("utf-8")),
                "verifier_sources": {
                    **{str((HERE / name).relative_to(ROOT)): sha256((HERE / name).read_bytes())
                       for name in REPLAY_SOURCES},
                    "docs/research/evidence_revisions.py": sha256((HERE.parents[1] / "evidence_revisions.py").read_bytes())},
                "experiments": reconstructed,
                "limitations": ["Static reconstruction from retained artifacts, not new experimental execution",
                                "No native machine-code equivalence, linking, execution or ABI qualification",
                                "Exact historical LLVM 19.1.7 fixture; not a general object/IR/assembly verifier",
                                "No Forge integration, guest instruction or LLVM 23.1.5 qualification"]}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--producer", required=True, help="Independently selected exact producer commit")
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--history", type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        print(json.dumps(validate(args.capture.resolve(), args.producer, History(args.history)), indent=2))
    except MissingHistory as error:
        print(f"incomplete: {error}", file=sys.stderr)
        raise SystemExit(2)
    except (ValueError, KeyError, TypeError, OSError, struct.error) as error:
        print(f"invalid: {error}", file=sys.stderr)
        raise SystemExit(1)
