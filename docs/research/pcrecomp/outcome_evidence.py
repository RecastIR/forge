#!/usr/bin/env python3
"""Bounded COMP.2 outcome capture and reconstruction, independent of log hashes.

Capture calls the pinned upstream APIs without modifying their source. Offline
validation uses this producer's declared controls and a separately reproduced
upstream input inventory, never the differential output as its own inventory.
This module does not certify the upstream observer or instruction coverage.
"""

import contextlib
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
PCRECOMP_REVISION = "a23ba8b9f765946714590b475222050608df9bfa"
CORPUS_SOURCE_SHA256 = "5eb23f44bf0da3b8c24271487dd823ece10c47acdf783aea38ec7348b6a3a423"
PATCH_INPUT = "void fixture(void) {\n    /* 0x00401000: fixture */ value = 1;\n}\n"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def reject(message):
    raise ValueError(message)


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            reject(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def parse_json(text, stage):
    try:
        return json.loads(text, object_pairs_hook=strict_object)
    except (TypeError, json.JSONDecodeError) as error:
        raise ValueError(f"{stage}: malformed structured observation") from error


def require_keys(value, keys, label):
    if not isinstance(value, dict) or set(value) != set(keys):
        reject(f"{label}: observation keys differ")


def require_equal(actual, expected, label):
    # Canonical JSON distinguishes bool from int and rejects non-finite values.
    if canonical(actual) != canonical(expected):
        reject(f"{label}: observation contradicts declared control")


def uint(value, bits, label):
    if type(value) is not int or not 0 <= value < 1 << bits:
        reject(f"{label}: invalid unsigned {bits}-bit observation")


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def corpus_inventory(root):
    """Extract case inputs/configuration before any differential execution."""
    from tools.lift import difftest as dt
    from capstone import Cs, CS_ARCH_X86, CS_MODE_32
    source = Path(root) / "pcrecomp/tools/lift/difftest.py"
    source_hash = sha256(source.read_bytes())
    if source_hash != CORPUS_SOURCE_SHA256:
        reject("corpus source differs from pinned revision")
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    cases = []
    for case in dt.CASES:
        cases.append({
            "case": case.name, "code_hex": case.code.hex(),
            "initial_regs": case.start_regs(),
            "initial_memory_hex": {str(address): data.hex() for address, data in sorted(case.mem.items())},
            "undefined_flags": list(case.undef), "known_divergence": case.known,
            "precise_carry": case.precise_carry, "join_offsets": list(case.joins),
            "assembly": "; ".join(f"{insn.mnemonic} {insn.op_str}".strip()
                                  for insn in md.disasm(case.code, dt.BASE)),
        })
    self_cases = []
    for index, case in enumerate(dt.fn_cases(1, 40)):
        arguments = list(struct.unpack_from("<2I", case["stack"], dt.FN_ESP - dt.FN_STACK + 4))
        self_cases.append({
            "case": index, "regs": case["regs"], "depth": case["depth"],
            "st0_hex": case["st0"].hex(), "argument_words": arguments,
            "expected_stop": self_check_expected_stop(arguments),
            "heap": {"bytes": len(case["heap"]), "sha256": sha256(case["heap"])},
            "stack": {"bytes": len(case["stack"]), "sha256": sha256(case["stack"])},
        })
    return {
        "schema": "forge.comp2.corpus-inventory.v1",
        "repository": "pcrecomp", "revision": PCRECOMP_REVISION,
        "source": {"path": "tools/lift/difftest.py", "sha256": source_hash},
        "configuration": {
            "mode": "all upstream instruction cases, verbose, no filter",
            "reference": "Unicorn", "base": dt.BASE, "memory_bytes": dt.SIZE,
            "scratch": dt.SCRATCH, "stack": dt.STACK,
            "registers": list(dt.REGS), "initial_eflags": dt.EFLAGS_START,
            "initial_x87_cw": dt.FPU_CONTROL_WORD,
            "compared_flags": [list(flag) for flag in dt.FLAGS],
            "case_count": len(cases),
        },
        "cases": cases,
        "self_check": {"seed": 1, "case_count": 40, "cases": self_cases},
    }


def capture_corpus(root):
    print(json.dumps(corpus_inventory(root), indent=2, sort_keys=True), flush=True)


def expected_corpus():
    data = parse_json((HERE / "corpus_inventory.json").read_text(), "corpus inventory")
    if data.get("revision") != PCRECOMP_REVISION or data.get("source") != {
            "path": "tools/lift/difftest.py", "sha256": CORPUS_SOURCE_SHA256}:
        reject("authoritative corpus inventory has a different source identity")
    cases = data.get("cases", [])
    names = [case["case"] for case in cases]
    if len(names) != 419 or len(set(names)) != 419 or data["configuration"]["case_count"] != len(names):
        reject("authoritative corpus inventory is incomplete or duplicated")
    self_cases = data["self_check"]["cases"]
    if len(self_cases) != 40 or [row["case"] for row in self_cases] != list(range(40)):
        reject("authoritative function self-check inventory is incomplete")
    for row in self_cases:
        if row["expected_stop"] != self_check_expected_stop(row["argument_words"]):
            reject("function self-check expected stop contradicts its inputs")
    return data


def self_check_expected_stop(arguments):
    """The fixed self-check adds args 0+1, TESTs EAX, and JLE skips a call.

    Its sin/cos replacement cannot affect EAX or this integer branch. Positive
    signed sums reach the external callee at 0x402000; zero/negative sums return
    to the independently supplied caller sentinel 0x30000f00.
    """
    if not isinstance(arguments, list) or len(arguments) != 2:
        reject("function self-check argument inventory differs")
    for argument in arguments:
        uint(argument, 32, "function self-check argument")
    total = sum(arguments) & 0xFFFFFFFF
    return 0x30000F00 if total == 0 or total & 0x80000000 else 0x402000


def validate_corpus_inventory(text):
    actual = parse_json(text, "E2.corpus-inventory")
    require_equal(actual, expected_corpus(), "pinned upstream corpus inputs/configuration")
    return actual


def validate_differential(text, successful):
    """Reconstruct verbose upstream verdicts; this is not raw-state validation."""
    inventory = expected_corpus()
    expected = {case["case"]: case for case in inventory["cases"]}
    rows, summary = [], None
    diagnostic_for = None
    other_lines = []
    for line in text.splitlines():
        if not line:
            continue
        match = re.fullmatch(r"(ok|KNOWN|FAIL|FIXED)\s+(\S+)\s+\[(.*)\]( -- matches now; drop the known= note)?", line)
        if match:
            verdict, name, assembly, fixed_suffix = match.groups()
            if summary is not None or bool(fixed_suffix) != (verdict == "FIXED"):
                reject("differential verdict order or FIXED annotation is invalid")
            if name not in expected or any(row[0] == name for row in rows):
                reject("differential case identity missing from contract or duplicated")
            if assembly != expected[name]["assembly"]:
                reject(f"differential disassembly contradicts inventory: {name}")
            known = bool(expected[name]["known_divergence"])
            if (verdict in ("KNOWN", "FIXED")) != known:
                reject(f"differential known-divergence classification mismatch: {name}")
            rows.append((name, verdict))
            diagnostic_for = verdict if verdict in ("KNOWN", "FAIL") else None
            continue
        totals = re.fullmatch(r"(\d+)/(\d+) match hardware, (\d+) known divergences, (\d+) failures", line)
        if totals:
            if summary is not None:
                reject("duplicate differential summary")
            summary = tuple(int(value) for value in totals.groups())
            diagnostic_for = None
            continue
        if line.startswith("       ") and diagnostic_for:
            continue
        # A failing compile/reference execution can retain useful partial case
        # results before an exception. It cannot turn them into a complete claim.
        other_lines.append(line)
        if successful:
            reject("malformed differential verdict or summary")
    if summary is None:
        if successful:
            reject("successful differential stage has no summary")
        return {"complete": False, "observed_cases": len(rows)}
    if other_lines:
        reject("complete differential outcome contains malformed verdicts or diagnostics")
    names = [row[0] for row in rows]
    if names != [case["case"] for case in inventory["cases"]]:
        reject("differential output does not cover the declared corpus in order")
    matched = sum(verdict in ("ok", "FIXED") for _, verdict in rows)
    known = sum(verdict == "KNOWN" for _, verdict in rows)
    failed = sum(verdict == "FAIL" for _, verdict in rows)
    if summary != (matched, len(rows), known, failed):
        reject("differential summary contradicts retained case verdicts")
    if successful != (failed == 0):
        reject("differential exit classification contradicts its verdicts")
    return {"complete": True, "cases": len(rows), "matches": matched,
            "known_divergences": known, "failures": failed}


def capture_self_check():
    """Observe the unchanged self-check's comparator calls and original summary."""
    from tools.lift import difftest as dt
    original_compare = dt.fn_diff
    index = 0

    def observe(lifted, reference):
        nonlocal index
        differences = original_compare(lifted, reference)
        phase = "original" if index < 40 else "sin_cos_swapped"
        print(json.dumps({"kind": "function-comparison", "phase": phase,
                          "case": index % 40,
                          "reference_stop": reference["stop"],
                          "target_stop": lifted["stop"],
                          "differences": differences}), flush=True)
        index += 1
        return differences

    dt.fn_diff = observe
    try:
        result = dt.self_check()
    finally:
        dt.fn_diff = original_compare
    if result != 0:
        raise RuntimeError("upstream function self-check failed")


def validate_self_check(text, successful):
    rows, summary = [], None
    inputs = expected_corpus()["self_check"]["cases"]
    for line in text.splitlines():
        if line.startswith("{"):
            if summary is not None:
                reject("function self-check has comparisons after its summary")
            row = parse_json(line, "E6.function-self-check")
            require_keys(row, {"kind", "phase", "case", "reference_stop", "target_stop", "differences"},
                         "function comparator row")
            rows.append(row)
        elif line.startswith("self-check"):
            match = re.fullmatch(r"self-check ok: the lift matches on (\d+) cases, the swapped one differs on (\d+)", line)
            if not match or summary is not None:
                reject("malformed or duplicate function self-check summary")
            summary = tuple(int(value) for value in match.groups())
        elif line.strip() and successful:
            reject("unexpected output in successful function self-check")
    if successful and len(rows) != 80:
        reject("function self-check comparison inventory is incomplete")
    if len(rows) > 80:
        reject("function self-check has excess comparison rows")
    counts = {"original": 0, "sin_cos_swapped": 0}
    for index, row in enumerate(rows):
        phase = "original" if index < 40 else "sin_cos_swapped"
        if row["kind"] != "function-comparison" or row["phase"] != phase or type(row["case"]) is not int or row["case"] != index % 40:
            reject("function self-check case identity/order mismatch")
        for key in ("reference_stop", "target_stop"):
            stop = row[key]
            if not (type(stop) is int and 0 <= stop < 1 << 32) and stop not in ("fault", "hang", "skip", "missing"):
                reject("function self-check invalid stop observation")
        differences = row["differences"]
        validate_function_differences(row)
        if successful:
            expected_stop = self_check_expected_stop(inputs[index % 40]["argument_words"])
            if row["reference_stop"] != expected_stop or row["target_stop"] != expected_stop:
                reject("successful function self-check stop contradicts its seeded inputs")
        counts[phase] += bool(differences)
    if summary is not None:
        if len(rows) != 80 or summary != (40, counts["sin_cos_swapped"]):
            reject("function self-check summary contradicts comparisons")
        if counts["original"] or not counts["sin_cos_swapped"]:
            reject("function self-check summary asserts an unobserved outcome")
    if successful and summary is None:
        reject("successful function self-check lacks an outcome summary")
    return {"complete": summary is not None, "original_matches": min(len(rows), 40) - counts["original"],
            "mutation_discrepancies": counts["sin_cos_swapped"]}


def validate_function_differences(row):
    """Check the retained comparator's stop rules and well-formed real deltas."""
    target, reference = row["target_stop"], row["reference_stop"]
    differences = row["differences"]
    if not isinstance(differences, list):
        reject("function comparator differences must be a list")
    if reference in ("fault", "hang") or target == "skip":
        expected = [] if target in (reference, "skip") else [["stop", target, reference]]
        require_equal(differences, expected, "function comparator early stop outcome")
        return
    if target != reference:
        def label(stop):
            if isinstance(stop, str):
                return stop
            return "ret" if stop == 0x30000F00 else f"{stop:08X}"
        require_equal(differences, [["stop", label(target), label(reference)]],
                      "function comparator stop difference")
        return
    fields = set()
    for difference in differences:
        if (not isinstance(difference, list) or len(difference) != 3
                or any(not isinstance(value, str) for value in difference)):
            reject("function comparator malformed field difference")
        field, got, want = difference
        if field in fields or got == want:
            reject("function comparator repeats a field or reports identical values as different")
        fields.add(field)
        if field in ("eax", "ecx", "edx", "ebx", "esp", "ebp", "esi", "edi"):
            valid = all(re.fullmatch(r"[0-9A-F]{8}", value) for value in (got, want))
        elif field in ("CF", "ZF", "SF", "OF"):
            valid = got in ("0", "1") and want in ("0", "1")
        elif field == "x87 depth":
            valid = all(re.fullmatch(r"[0-8]", value) for value in (got, want))
        elif re.fullmatch(r"st\([0-7]\)", field):
            try:
                valid = float(got) != float(want)
            except ValueError:
                valid = False
        elif re.fullmatch(r"\[[0-9A-F]{8}\]", field):
            valid = all(re.fullmatch(r"(?:[0-9A-F]{2}|--){4}", value) for value in (got, want))
        else:
            valid = False
        if not valid:
            reject("function comparator invalid difference field or value representation")


def capture_failure_policies(work):
    from capstone import Cs, CS_ARCH_X86, CS_MODE_32
    from tools.lift.lift32 import Lifter
    from tools.lift import translator
    from types import SimpleNamespace
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    md.detail = True
    insn = next(md.disasm(bytes.fromhex("0fc7f0"), 0x401000))
    output = "\n".join(Lifter().lift_instruction(insn))

    injected_calls = 0

    class InjectedFailure:
        def __init__(self, **kwargs):
            pass

        def lift_function(self, function):
            nonlocal injected_calls
            injected_calls += 1
            raise RuntimeError("COMP2 deliberately injected emission failure")

    original = translator.Lifter
    translator.Lifter = InjectedFailure
    directory = Path(work) / "injected-generation"
    upstream_stdout = io.StringIO()
    try:
        with contextlib.redirect_stdout(upstream_stdout):
            returned = translator.generate_recomp_files(
                {0x401000: SimpleNamespace(address=0x401000, name="sub_00401000")}, {}, str(directory))
    finally:
        translator.Lifter = original
    generated = (directory / "recomp_0000.c").read_text()
    result = {"instruction_hex": "0fc7f0", "decoded": insn.mnemonic,
              "operand": insn.op_str, "instruction_size": insn.size,
              "emitted_text": output, "emitted_sha256": sha256(output.encode()),
              "unimplemented_marker": "UNIMPLEMENTED" in output,
              "todo_marker": "RECOMP_TODO" in output,
              "injected_failure": "COMP2 deliberately injected emission failure",
              "injected_failure_calls": injected_calls,
              "injected_failure_returned_entries": len(returned),
              "returned_entries": [{"address": address, "name": name} for address, name in returned],
              "empty_failed_body_emitted": "{ /* FAILED */ }" in generated,
              "failed_body_count": generated.count("{ /* FAILED */ }"),
              "generated_sha256": sha256(generated.encode()),
              "upstream_stdout": upstream_stdout.getvalue()}
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)


def validate_failure_policies(text):
    result = parse_json(text, "E2.failure-policies")
    require_keys(result, {"instruction_hex", "decoded", "operand", "instruction_size", "emitted_text",
                          "emitted_sha256", "unimplemented_marker", "todo_marker", "injected_failure",
                          "injected_failure_calls",
                          "injected_failure_returned_entries", "returned_entries", "empty_failed_body_emitted",
                          "failed_body_count", "generated_sha256", "upstream_stdout"}, "failure policies")
    expected = {"instruction_hex": "0fc7f0", "decoded": "rdrand", "operand": "eax", "instruction_size": 3,
                "unimplemented_marker": True, "todo_marker": False,
                "injected_failure": "COMP2 deliberately injected emission failure", "injected_failure_calls": 1,
                "injected_failure_returned_entries": 1,
                "returned_entries": [{"address": 0x401000, "name": "sub_00401000"}],
                "empty_failed_body_emitted": True, "failed_body_count": 1}
    for key, value in expected.items():
        require_equal(result[key], value, f"failure policies {key}")
    emitted = result["emitted_text"]
    if (not isinstance(emitted, str) or "UNIMPLEMENTED: rdrand eax" not in emitted
            or "RECOMP_TODO" in emitted or sha256(emitted.encode()) != result["emitted_sha256"]):
        reject("failure-policy emitted instruction evidence contradicts its marker result")
    if result["emitted_sha256"] != "c1213f9c1f6cace42d734811b20e8d2e769fa1740b63f10fbaf7cb0a2daf7d5b":
        reject("failure-policy emitted text differs from pinned control")
    if result["generated_sha256"] != "f5d8af066e4e020c18f1f56751d18871d27345940c6de558c0445fd7a71636ef":
        reject("failure-policy failed body artifact differs from pinned control")
    if not isinstance(result["upstream_stdout"], str):
        reject("failure-policy diagnostics are missing")
    return expected


def capture_patch_targets(root):
    ra2 = load_module("comp2_ra2", Path(root) / "redalert2-recomp/run_lift.py")
    present = ra2.apply_patches(PATCH_INPUT, {0x401000: "value = 2;"})
    absent = ra2.apply_patches(PATCH_INPUT, {0x401010: "value = 2;"})
    replaced = ra2.apply_patches(PATCH_INPUT, {0x401000: "@replace:value = 3;"})
    result = {"original": PATCH_INPUT, "present": present, "absent": absent, "replaced": replaced,
              "present_target_applied": "value = 2;" in present,
              "absent_target_silently_unchanged": absent == PATCH_INPUT,
              "replacement_removed_original": "value = 1;" not in replaced,
              "replacement_present": "value = 3;" in replaced}
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)


def validate_patch_targets(text):
    result = parse_json(text, "E4.patch-targets")
    flags = ("present_target_applied", "absent_target_silently_unchanged",
             "replacement_removed_original", "replacement_present")
    require_keys(result, {"original", "present", "absent", "replaced", *flags}, "patch-target controls")
    require_equal(result["original"], PATCH_INPUT, "patch-target input")
    if any(not isinstance(result[key], str) for key in ("present", "absent", "replaced")):
        reject("patch-target outputs must be retained text")
    derived = {"present_target_applied": result["present"].count("value = 2;") == 1 and "value = 1;" in result["present"],
               "absent_target_silently_unchanged": result["absent"] == PATCH_INPUT,
               "replacement_removed_original": "value = 1;" not in result["replaced"],
               "replacement_present": result["replaced"].count("value = 3;") == 1}
    require_equal({key: result[key] for key in flags}, derived, "patch-target flags/output")
    require_equal(derived, dict.fromkeys(flags, True), "patch-target observed behavior")
    return derived


def comparator_inputs():
    return {"float_word_integers": [0x3F800000, 0x3F800001], "gpr_eax": [0, 1],
            "stops": {"reference": "fault", "target": "skip"},
            "pointer_shaped_scalars": [0x400000, 0x400001],
            "ordinary_scalars": [0, 1], "input_lengths": [1, 2, 1, 1]}


def capture_comparator_controls(root):
    from tools.lift import difftest as dt
    base = {"stop": dt.FN_RET, "regs": {reg: 0 for reg in dt.REGS},
            "eflags": 0x202, "depth": 0, "st": [], "mem": {}}
    base["regs"]["esp"] = dt.FN_ESP
    a, b = copy.deepcopy(base), copy.deepcopy(base)
    for state, value in ((a, 0x3F800000), (b, 0x3F800001)):
        state["mem"] = {dt.FN_SCRATCH + index: byte for index, byte in enumerate(value.to_bytes(4, "little"))}
    tolerated = dt.fn_diff(a, b)
    b["regs"]["eax"] = 1
    register_control = dt.fn_diff(a, b)
    skip = dt.fn_diff({"stop": "skip"}, {"stop": "fault"})
    oracle = load_module("comp2_oracle", Path(root) / "civ3/tools/oracle.py")
    scalar_a, scalar_b = (0x400000).to_bytes(4, "little"), (0x400001).to_bytes(4, "little")
    result = {
        "inputs": comparator_inputs(),
        "function_adjacent_float_word_integer_delta": tolerated,
        "function_gpr_negative_control": register_control,
        "reference_fault_target_skip": skip,
        "civ3_pointer_shaped_scalar_delta": oracle.compare("synthetic", scalar_a, scalar_a, scalar_b, scalar_b),
        "civ3_small_scalar_negative_control": oracle.compare("synthetic", bytes(4), bytes(4), b"\x01\0\0\0", b"\x01\0\0\0"),
        "civ3_length_negative_control": oracle.compare("synthetic", b"0", b"00", b"0", b"0"),
    }
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)


def validate_comparator_controls(text):
    result = parse_json(text, "E6.comparator-controls")
    expected = {"inputs": comparator_inputs(),
                "function_adjacent_float_word_integer_delta": [],
                "function_gpr_negative_control": [["eax", "00000000", "00000001"]],
                "reference_fault_target_skip": [], "civ3_pointer_shaped_scalar_delta": [],
                "civ3_small_scalar_negative_control": [0], "civ3_length_negative_control": None}
    require_equal(result, expected, "comparator controls")
    return {key: value for key, value in result.items() if key != "inputs"}


def capture_artifact(work):
    raw = (Path(work) / "minimal/native-probe").read_bytes()
    result = {"format": "ELF64", "machine": struct.unpack_from("<H", raw, 18)[0],
              "architecture": "x86_64", "header_hex": raw[:20].hex(),
              "sha256": sha256(raw), "bytes": len(raw),
              "meaning": "native synthetic translated artifact, not a game host or Windows executable"}
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)


def validate_artifact(text, identity):
    result = parse_json(text, "E3.artifact")
    require_keys(result, {"format", "machine", "architecture", "header_hex", "sha256", "bytes", "meaning"}, "native artifact")
    require_equal({key: result[key] for key in ("format", "machine", "architecture")},
                  {"format": "ELF64", "machine": 62, "architecture": "x86_64"}, "native artifact format")
    try:
        header = bytes.fromhex(result["header_hex"])
    except (ValueError, TypeError) as error:
        raise ValueError("native artifact header is malformed") from error
    if (len(header) != 20 or header[:7] != b"\x7fELF\x02\x01\x01"
            or struct.unpack_from("<H", header, 16)[0] not in (2, 3)
            or struct.unpack_from("<H", header, 18)[0] != 62):
        reject("native artifact header contradicts format/architecture")
    if type(result["bytes"]) is not int or result["bytes"] < 64 or result["bytes"] != identity["bytes"] or result["sha256"] != identity["sha256"]:
        reject("native artifact size/digest contradicts captured snapshot")
    require_equal(result["meaning"], "native synthetic translated artifact, not a game host or Windows executable", "artifact scope")
    return {key: result[key] for key in ("format", "machine", "architecture", "sha256", "bytes")}


def expected_catalogue(count, configuration):
    start = configuration["image_base"] + configuration["entry_rva"]
    stride = configuration["function_stride"]
    return [{"address": f"0x{start + index * stride:08X}", "address_int": start + index * stride,
             "name": f"sub_{start + index * stride:08X}", "size": 10 if index + 1 == count else 13,
             "num_blocks": 1, "num_instructions": 5 if index + 1 == count else 6, "is_thunk": False,
             "calls_to": [] if index + 1 == count else [f"0x{start + (index + 1) * stride:08X}"]}
            for index in range(count)]


def validate_catalogues(receipt, contract):
    snapshots = receipt["snapshots"]
    catalogues = receipt.get("catalogues", {})
    expected_names = {name for name, snapshot in snapshots.items() if "functions.json" in snapshot}
    if set(catalogues) != expected_names:
        reject("recovered catalogue inventory differs from snapshots")
    counts = {}
    for name, text in catalogues.items():
        if not isinstance(text, str):
            reject("recovered catalogue must retain original JSON text")
        identity = snapshots[name]["functions.json"]
        if identity["sha256"] != sha256(text.encode()) or identity["bytes"] != len(text.encode()):
            reject("recovered catalogue bytes do not match artifact snapshot")
        count = contract["fixture"]["minimal_functions" if name.startswith("minimal") else "scalability_functions"]
        require_equal(parse_json(text, "recovered catalogue"), expected_catalogue(count, contract["fixture"]),
                      f"recovered function inventory: {name}")
        counts[name] = count
    return counts


def validate_translation(text, count, parts, successful, directory=None):
    patterns = {
        "disassembled": r"\[\*\] Successfully disassembled (\d+) functions \(\d+ discovery rounds\)",
        "exported": r"\[\*\] Exported (\d+) functions to .+",
        "generated": r"\[\*\] Generated (\d+) source files in .+",
        "dispatch": r"\[\*\] Generated dispatch table with (\d+) entries",
        "complete": r"\[\*\] Complete! (\d+) functions recompiled in [0-9.]+s",
    }
    observations = {}
    for key, pattern in patterns.items():
        matches = re.findall(pattern, text)
        if len(matches) > 1 or (successful and len(matches) != 1):
            reject(f"translation {key} observation inventory is invalid")
        if matches:
            observations[key] = int(matches[0])
            expected = parts if key == "generated" else count
            if observations[key] != expected:
                reject(f"translation {key} contradicts synthetic fixture inventory")
    if directory is not None and successful:
        expected_paths = {
            "input": (r"\[\*\] Analyzing PE: (.+)", str(Path(directory) / "input.exe")),
            "catalogue": (r"\[\*\] Exported \d+ functions to (.+)", str(Path(directory) / "functions.json")),
            "generated": (r"\[\*\] Generated \d+ source files in (.+)", str(Path(directory) / "gen")),
        }
        for role, (pattern, expected) in expected_paths.items():
            if re.findall(pattern, text) != [expected]:
                reject(f"translation {role} path contradicts historical command")
    return observations


def validate_native_execution(text, expected, stage):
    match = re.fullmatch(r"eax=(\d+) esp=(\d+) ebp=(\d+)\n", text)
    if not match:
        reject(f"{stage}: native register observation is missing or malformed")
    values = {key: int(value) for key, value in zip(("eax", "esp", "ebp"), match.groups())}
    for key, value in values.items():
        uint(value, 32, f"{stage} {key}")
    require_equal(values, {"eax": expected, "esp": 0x420004, "ebp": 0x421000}, stage)
    return values


def validate_reference(text, identity, expected):
    result = parse_json(text, "E1.reference")
    require_keys(result, {"eax", "esp", "ebp", "eip", "eflags", "input_sha256"}, "synthetic reference")
    for key in ("eax", "esp", "ebp", "eip", "eflags"):
        uint(result[key], 32, f"reference {key}")
    require_equal({key: result[key] for key in ("eax", "esp", "ebp", "eip")},
                  {"eax": expected, "esp": 0x420004, "ebp": 0x421000, "eip": 0x430000}, "synthetic reference")
    if result["input_sha256"] != identity["sha256"]:
        reject("reference input differs from original synthetic artifact")
    # Initial EFLAGS is 0x202. 41+1 sets none of CF/PF/AF/ZF/SF/OF;
    # all other bits are preserved. Native flags are not observed or compared.
    require_equal(result["eflags"], 0x202, "synthetic reference flags")
    return result


def verify_outcomes(receipt, logs, contract):
    stages = {stage["id"]: stage for stage in receipt["stages"]}
    successful = lambda name: stages[name].get("exit_code") == 0
    outcomes = {"catalogues": validate_catalogues(receipt, contract)}
    fixture = contract["fixture"]
    scale_count = fixture["scalability_functions"]
    split = fixture["scalability_split"]
    scale_parts = (scale_count + split - 1) // split
    translations = (("E1.translate", fixture["minimal_functions"], fixture["minimal_functions"], "minimal"),
                    ("E5.translate-cold", scale_count, scale_parts, "scale"),
                    ("E5.translate-identical", scale_count, scale_parts, "scale"),
                    ("E5.translate-edit", scale_count, scale_parts, "scale"))
    for name, count, parts, directory in translations:
        if name in logs:
            outcomes[name] = validate_translation(logs[name], count, parts, successful(name),
                                                 Path(receipt["paths"]["work"]) / directory)
    minimal = receipt["snapshots"].get("minimal", {})
    expected = fixture["leaf_value"] + fixture["minimal_functions"] - 1
    if successful("E1.reference"):
        outcomes["E1.reference"] = validate_reference(logs["E1.reference"], minimal["input.exe"], expected)
    if successful("E1.execute"):
        outcomes["E1.execute"] = validate_native_execution(logs["E1.execute"], expected, "E1.execute")
    if successful("E2.corpus-inventory"):
        outcomes["E2.corpus-inventory"] = {"cases": len(validate_corpus_inventory(logs["E2.corpus-inventory"])["cases"])}
    for name in ("E2.original-differential", "E2.libm-differential"):
        if name in logs:
            outcomes[name] = validate_differential(logs[name], successful(name))
    for name, validator in (("E2.failure-policies", validate_failure_policies),
                            ("E4.patch-targets", validate_patch_targets),
                            ("E6.comparator-controls", validate_comparator_controls)):
        if successful(name):
            outcomes[name] = validator(logs[name])
    if successful("E3.artifact"):
        outcomes["E3.artifact"] = validate_artifact(logs["E3.artifact"], minimal["native-probe"])
    if "E6.function-self-check" in logs:
        outcomes["E6.function-self-check"] = validate_self_check(logs["E6.function-self-check"], successful("E6.function-self-check"))
    return outcomes
