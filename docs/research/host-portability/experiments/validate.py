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

CONFIG_PATH = "docs/research/host-portability/experiments/config.json"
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


def object_header(raw, target):
    if target["format"] == "COFF":
        require(len(raw) >= 20, "truncated COFF header")
        machine, sections, _, symbols_at, symbols, optional, _ = struct.unpack_from("<HHIIIHH", raw)
        require(machine == 0x8664 and optional == 0, "not an ordinary Windows x64 COFF object")
        require(0 < sections < 128 and 20 + sections * 40 <= len(raw), "invalid COFF sections")
        require(symbols > 0 and symbols_at >= 20 + sections * 40
                and symbols_at + symbols * 18 + 4 <= len(raw), "invalid COFF symbol range")
    else:
        require(len(raw) >= 32, "truncated Mach-O header")
        magic, cpu, _, kind, commands, size, _, _ = struct.unpack_from("<8I", raw)
        require(magic == 0xfeedfacf and cpu == 0x0100000c and kind == 1,
                "not an ARM64 Mach-O relocatable object")
        require(0 < commands < 128 and 32 + size <= len(raw), "invalid Mach-O load commands")


def bounded(raw, offset, size, label):
    require(0 <= offset <= len(raw) and 0 <= size <= len(raw) - offset, f"invalid {label} byte range")
    return raw[offset:offset + size]


def fixed_name(raw, offset, width):
    return bounded(raw, offset, width, "fixed name").split(b"\0", 1)[0].decode("ascii")


def string_name(raw, offset, limit):
    require(0 <= offset < limit <= len(raw), "invalid string-table offset")
    end = raw.find(b"\0", offset, limit)
    require(end >= 0, "unterminated string-table name")
    return raw[offset:end].decode("ascii")


def coff_tables(raw):
    _, section_count, _, symbol_offset, symbol_count, _, _ = struct.unpack_from("<HHIIIHH", raw)
    require(symbol_count < 512, "unexpectedly large synthetic COFF symbol table")
    strings = symbol_offset + 18 * symbol_count
    string_size = struct.unpack_from("<I", raw, strings)[0]
    require(string_size >= 4, "truncated COFF string table")
    bounded(raw, strings, string_size, "COFF string table")
    string_limit = strings + string_size

    symbols = []
    primary_indices = set()
    index = 0
    while index < symbol_count:
        require(len(symbols) < 128, "unexpectedly many COFF symbols")
        offset = symbol_offset + index * 18
        name = bounded(raw, offset, 8, "COFF symbol name")
        if name[:4] == b"\0" * 4:
            displacement = struct.unpack_from("<I", name, 4)[0]
            require(4 <= displacement < string_size, "invalid COFF long-symbol offset")
            decoded = string_name(raw, strings + displacement, string_limit)
        else:
            decoded = name.split(b"\0", 1)[0].decode("ascii")
        auxiliary = raw[offset + 17]
        require(index + 1 + auxiliary <= symbol_count, "truncated COFF auxiliary symbols")
        primary_indices.add(index)
        symbols.append({"name": decoded})
        index += 1 + auxiliary

    sections = []
    for index in range(section_count):
        offset = 20 + 40 * index
        name = fixed_name(raw, offset, 8)
        if name.startswith("/"):
            require(name[1:].isdigit(), "invalid COFF long-section name")
            displacement = int(name[1:])
            require(4 <= displacement < string_size, "invalid COFF long-section offset")
            name = string_name(raw, strings + displacement, string_limit)
        size, contents, relocations = struct.unpack_from("<III", raw, offset + 16)
        count = struct.unpack_from("<H", raw, offset + 32)[0]
        flags = struct.unpack_from("<I", raw, offset + 36)[0]
        require(not flags & 0x01000000 and count < 128, "unsupported COFF relocation overflow")
        if size:
            bounded(raw, contents, size, "COFF section contents")
        bounded(raw, relocations, count * 10, "COFF relocations")
        records = []
        for item in range(count):
            position, symbol, kind = struct.unpack_from("<IIH", raw, relocations + item * 10)
            require(position < size and symbol in primary_indices, "invalid COFF relocation reference")
            records.append({"offset": position, "type": kind})
        sections.append({"name": name, "size": size, "relocations": records})
    return {"llvm_binary_type": 5, "sections": sections, "symbols": symbols}


def macho_tables(raw):
    _, _, _, _, command_count, command_size, _, _ = struct.unpack_from("<8I", raw)
    limit = 32 + command_size
    cursor = 32
    sections = []
    relocation_symbols = []
    symbol_table = None
    for _ in range(command_count):
        require(cursor + 8 <= limit, "truncated Mach-O load command")
        kind, size = struct.unpack_from("<II", raw, cursor)
        require(size >= 8 and size % 8 == 0 and size <= limit - cursor, "invalid Mach-O command size")
        if kind == 0x19:  # LC_SEGMENT_64
            require(size >= 72, "truncated Mach-O segment")
            count = struct.unpack_from("<I", raw, cursor + 64)[0]
            require(count < 128 and size == 72 + 80 * count, "invalid Mach-O section inventory")
            for index in range(count):
                require(len(sections) < 128, "unexpectedly many Mach-O sections")
                offset = cursor + 72 + 80 * index
                name = fixed_name(raw, offset, 16)
                extent = struct.unpack_from("<Q", raw, offset + 40)[0]
                contents, _, relocations, relocation_count, flags = struct.unpack_from("<5I", raw, offset + 48)
                require((flags & 0xff) in (0, 0x0b), "fixture expects regular or coalesced Mach-O section storage")
                bounded(raw, contents, extent, "Mach-O section contents")
                require(relocation_count < 128, "unexpectedly many Mach-O relocations")
                bounded(raw, relocations, 8 * relocation_count, "Mach-O relocations")
                records = []
                for item in range(relocation_count):
                    position, info = struct.unpack_from("<II", raw, relocations + 8 * item)
                    require(not position & 0x80000000, "scattered Mach-O relocation is outside this fixture")
                    width = 1 << ((info >> 25) & 3)
                    require(position <= extent and width <= extent - position, "invalid Mach-O relocation offset")
                    records.append({"offset": position, "type": info >> 28})
                    relocation_symbols.append((bool((info >> 27) & 1), info & 0x00ffffff))
                sections.append({"name": name, "size": extent, "relocations": records})
        elif kind == 2:  # LC_SYMTAB
            require(size == 24 and symbol_table is None, "invalid or duplicate Mach-O symbol command")
            symbol_table = struct.unpack_from("<4I", raw, cursor + 8)
        cursor += size
    require(cursor == limit and symbol_table is not None, "incomplete Mach-O command inventory")
    symbol_offset, symbol_count, strings, string_size = symbol_table
    require(0 < symbol_count < 128 and string_size > 0, "invalid Mach-O symbol/string count")
    bounded(raw, symbol_offset, 16 * symbol_count, "Mach-O symbols")
    bounded(raw, strings, string_size, "Mach-O strings")
    symbols = []
    for index in range(symbol_count):
        displacement, symbol_type, section, _, _ = struct.unpack_from("<IBBHQ", raw, symbol_offset + 16 * index)
        require(displacement < string_size, "invalid Mach-O symbol name offset")
        require((symbol_type & 0x0e) != 0x0e or 1 <= section <= len(sections), "invalid Mach-O symbol section")
        symbols.append({"name": string_name(raw, strings + displacement, strings + string_size)})
    for external, index in relocation_symbols:
        require(index < symbol_count if external else index <= len(sections), "invalid Mach-O relocation symbol")
    return {"llvm_binary_type": 12, "sections": sections, "symbols": symbols}


def decoded_object(raw, target):
    object_header(raw, target)
    return coff_tables(raw) if target["format"] == "COFF" else macho_tables(raw)


def validate_observation(row, target, config, folder, receipt):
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
    require('target triple = "' + target["triple"] + '"' in ir, "target not bound in emitted IR")
    require(observation["data_layout"] and 'target datalayout = "' + observation["data_layout"] + '"' in ir,
            "data layout not bound in emitted IR")
    assembly = safe_file(folder, f"{prefix}/module.s").read_text()
    for name in target["required_symbols"]:
        require(name in assembly, "required boundary absent from native assembly")
    details = observation["object"]
    independently_decoded = decoded_object(safe_file(folder, f"{prefix}/module.object").read_bytes(), target)
    require(details == independently_decoded, "LLVM object observations differ from independently decoded artifact")
    require(details["llvm_binary_type"] == (5 if target["format"] == "COFF" else 12), "LLVM object format mismatch")
    require(set(target["required_symbols"]).issubset(item["name"] for item in details["symbols"]),
            "required object symbol absent")
    require(set(target["required_sections"]).issubset(item["name"] for item in details["sections"]),
            "required object section absent")
    require(any(item["relocations"] for item in details["sections"]), "missing relocation observations")


def validate(folder, producer, history):
    producer = history.commit(producer)
    config = read_json(history.read(producer, CONFIG_PATH))
    validate_config(config)
    receipt = read_json(safe_file(folder, "receipt.json").read_bytes())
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
            validate_observation(row, target, config, folder, receipt)
    files = {str(path.relative_to(folder)) for path in folder.rglob("*") if path.is_file()}
    require(files == recorded, "unrecorded capture artifact")
    return {"integrity": "valid", "producer": producer,
            "cross_compiled": [row["id"] for row in actual if row["status"] == "cross_compiled"],
            "failed": [row["id"] for row in actual if row["status"] == "failed"],
            "not_run": [row["id"] for row in actual if row["status"] == "not_run"],
            "native_target_qualified": False, "forge_integration_qualified": False}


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
