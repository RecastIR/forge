"""Bounded COMP.2 architectural observations and independent expectations.

Capture calls the pinned upstream observers. Verification is standard-library
only and reconstructs the declared projection from retained raw state. This is
an experiment contract, not Forge instruction admission or ISA certification.
"""

import copy
from fractions import Fraction
import json
from pathlib import Path


REGISTERS = ("eax", "ecx", "edx", "ebx", "esp", "ebp", "esi", "edi")
FLAG_BITS = {"CF": 0, "PF": 2, "AF": 4, "ZF": 6, "SF": 7, "DF": 10, "OF": 11}
FLAG_MASK = sum(1 << bit for bit in FLAG_BITS.values())
BASE, SIZE, SCRATCH = 0x400000, 0x40000, 0x410000
DESTINATION = SCRATCH + 0x100
OBSERVATION_KEYS = {"regs", "eflags", "mem", "fp_depth", "st"}


def sse_expected_bytes():
    """3/2 + 9/4 = 15/4 = (1 + 7/8) * 2; no lifter/reference input."""
    exact = Fraction(3, 2) + Fraction(9, 4)
    fraction = (exact / 2 - 1) * (1 << 23)
    if fraction.denominator != 1:
        raise ValueError("SSE expectation is not an exact binary32 fraction")
    bits = ((127 + 1) << 23) | int(fraction)
    if bits != 0x40700000:
        raise ValueError("SSE independent expectation is inconsistent")
    return bits.to_bytes(4, "little")


def raw_case_specs():
    common = {"eax": 0x10, "ecx": 3, "edx": 0, "ebx": 0x80,
              "esp": 0x420000, "ebp": 0, "esi": SCRATCH, "edi": DESTINATION}
    # Expected arithmetic/flags are independently authored for these exact
    # inputs. No upstream translation or observed result determines them.
    definitions = [
        ("comp2.add-carry", "01c8", {"eax": 0xFFFFFFFF, "ecx": 1}, {},
         {"eax": 0}, 0x257, {}),
        ("comp2.add-overflow", "01c8", {"eax": 0x7FFFFFFF, "ecx": 1}, {},
         {"eax": 0x80000000}, 0xA96, {}),
        ("comp2.partial-al", "00d8", {"eax": 0x89ABCDFF, "ebx": 1}, {},
         {"eax": 0x89ABCD00}, 0x257, {}),
        ("comp2.inc-carry", "f940", {"eax": 0xFFFFFFFF}, {},
         {"eax": 0}, 0x257, {}),
        ("comp2.zero-shift", "f9c1e000", {}, {}, {}, 0x203, {}),
        ("comp2.backward-copy", "fdf3a4",
         {"ecx": 3, "esi": SCRATCH + 2, "edi": DESTINATION + 2},
         {SCRATCH: "414243", DESTINATION: "78797a"},
         {"ecx": 0, "esi": SCRATCH - 1, "edi": DESTINATION - 1}, 0x602,
         {DESTINATION: "414243"}),
        ("comp2.x87-store", "d906dd1f", {}, {SCRATCH: "00005040"}, {}, 0x202,
         {DESTINATION: "0000000000000a40"}),
        ("comp2.sse-store", "f30f1006f30f104e04f30f58c1f30f1107", {},
         {SCRATCH: "0000c03f00001040"}, {}, 0x202,
         {DESTINATION: sse_expected_bytes().hex()}),
    ]
    specs = []
    for name, code, regs, memory, changed_regs, flags, destinations in definitions:
        start = common | regs
        specs.append({
            "case": name, "code_hex": code, "initial_regs": start,
            "initial_memory_hex": {str(k): v for k, v in memory.items()},
            "initial_eflags": 0x202, "initial_x87_cw": 0x027F,
            "initial_mxcsr": 0x1F80, "initial_xmm": [0] * 8,
            "initial_x87_top": 0, "reference_initial_x87_tag": 0x5555,
            "initial_target_fp_depth": 0,
            "memory_window": {"base": BASE, "bytes": SIZE, "fill": 0,
                              "reference_code_address": BASE,
                              "target_contains_guest_code": False},
            "undefined_flags": [], "comparison_mask": FLAG_MASK,
            "required_registers": list(REGISTERS),
            "expected_regs": start | changed_regs,
            "expected_eflags_masked": flags & FLAG_MASK,
            "expected_memory_hex": {str(k): v for k, v in destinations.items()},
            "expected_fp_depth": 0,
            "unobserved": ["eip", "xmm-register-values", "mmx-register-values",
                           "x87-register-values", "final-x87-status-and-tags",
                           "final-mxcsr", "unmodeled-eflags"],
        })
    return specs


def control_case_specs():
    """Execution controls preserve operands and the original ADDSS objective."""
    positive = raw_case_specs()[-1]
    controls = []
    for name, code, actual in (
            ("comp2.sse-control.subtract", "f30f1006f30f104e04f30f5cc1f30f1107",
             "000040bf"),  # 1.5 - 2.25 = -0.75, exactly representable
            ("comp2.sse-control.unrelated-register", "f30f1006f30f104e04f30f58c1f30f111f",
             "00000000")):  # fresh XMM3 is zero, arithmetic output is discarded
        spec = copy.deepcopy(positive)
        spec.update(case=name, code_hex=code,
                    expected_control_memory_hex={str(DESTINATION): actual})
        controls.append(spec)
    return controls


def _same_json(left, right):
    # Python dictionary equality treats True and 1 as equal; contracts do not.
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def _uint(value, bits, label):
    if type(value) is not int or not 0 <= value < 1 << bits:
        raise ValueError(f"invalid {label}: expected uint{bits}")


def _initial_byte(spec, address, kind):
    for start, contents in spec["initial_memory_hex"].items():
        data = bytes.fromhex(contents)
        offset = address - int(start)
        if 0 <= offset < len(data):
            return data[offset]
    if kind == "reference" and BASE <= address < BASE + len(bytes.fromhex(spec["code_hex"])):
        return bytes.fromhex(spec["code_hex"])[address - BASE]
    return 0


def destination_bytes(spec, observation, address, size, kind="reference"):
    """Reconstruct complete destination bytes from the initial image and delta."""
    return bytes(observation["mem"].get(str(at), _initial_byte(spec, at, kind))
                 for at in range(address, address + size))


def validate_observation(spec, observation, kind):
    """Validate the complete projection and return independent semantic failures.

    The upstream x87 `st` field is not a reference register read; it is empty
    here because every bounded case ends at depth zero. Require that record,
    while making no claim about unobserved values or final tags/status.
    """
    if not isinstance(observation, dict) or set(observation) != OBSERVATION_KEYS:
        raise ValueError("raw observation field inventory mismatch")
    registers = observation["regs"]
    if not isinstance(registers, dict) or set(registers) != set(REGISTERS):
        raise ValueError("raw register inventory mismatch")
    for name, value in registers.items():
        _uint(value, 32, f"register {name}")
    _uint(observation["eflags"], 32, "eflags")
    depth = observation["fp_depth"]
    if type(depth) is not int or not 0 <= depth <= 8:
        raise ValueError("invalid floating-point depth")
    if not isinstance(observation["st"], list):
        raise ValueError("invalid floating-point stack observation")
    for value in observation["st"]:
        if type(value) not in (int, float):
            raise ValueError("invalid floating-point stack value")

    memory = observation["mem"]
    if not isinstance(memory, dict):
        raise ValueError("invalid memory observation")
    for address, value in memory.items():
        if not isinstance(address, str) or not address.isdecimal() or str(int(address)) != address:
            raise ValueError("invalid memory observation address")
        if not BASE <= int(address) < BASE + SIZE:
            raise ValueError("memory observation outside mapped window")
        _uint(value, 8, "memory observation byte")
        if value == _initial_byte(spec, int(address), kind):
            raise ValueError("changed-memory observation contains an unchanged byte")

    failures = []
    if registers != spec["expected_regs"]:
        failures.append("registers")
    if observation["eflags"] & spec["comparison_mask"] != spec["expected_eflags_masked"]:
        failures.append("flags")
    if depth != spec["expected_fp_depth"] or observation["st"]:
        failures.append("floating-point-stack")

    expected_changes = {}
    for address, contents in spec["expected_memory_hex"].items():
        for offset, value in enumerate(bytes.fromhex(contents)):
            at = int(address) + offset
            if value != _initial_byte(spec, at, kind):
                expected_changes[str(at)] = value
        actual = destination_bytes(spec, observation, int(address), len(bytes.fromhex(contents)), kind)
        if actual.hex() != contents and "memory" not in failures:
            failures.append("memory")
    if memory != expected_changes and "memory" not in failures:
        failures.append("memory")
    return failures


def _equivalence(spec, reference, target):
    failures = []
    for field in ("regs", "mem", "fp_depth", "st"):
        if reference[field] != target[field]:
            failures.append(field)
    if (reference["eflags"] ^ target["eflags"]) & spec["comparison_mask"]:
        failures.append("flags")
    return failures


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError(f"invalid JSON numeric constant: {value}")


def _rows(text, successful):
    rows = []
    diagnostic_seen = False
    for line in text.splitlines():
        if not line.strip():
            if successful:
                raise ValueError("unexpected blank raw observation line")
            continue
        if not line.startswith("{"):
            if successful:
                raise ValueError("unexpected raw observation diagnostic")
            # The subprocess can retain a traceback after flushed references.
            # Diagnostics are not observations and cannot support a success.
            diagnostic_seen = True
            continue
        if diagnostic_seen:
            raise ValueError("raw structured observation follows failure diagnostics")
        try:
            row = json.loads(line, object_pairs_hook=_unique_object,
                             parse_constant=_reject_constant)
        except json.JSONDecodeError as error:
            raise ValueError("malformed raw observation JSON") from error
        rows.append(row)
    return rows


def _validate(text, specs, successful, controls):
    rows = _rows(text, successful)
    expected = [(kind, spec) for kind in ("reference", "target") for spec in specs]
    if len(rows) > len(expected) or (successful and len(rows) != len(expected)):
        raise ValueError("raw observation inventory mismatch")
    references = {}
    for row, (kind, spec) in zip(rows, expected):
        if row.get("kind") != kind or row.get("case") != spec["case"]:
            raise ValueError("raw observation inventory mismatch")
        keys = {"kind", "observation", "semantic_failures"}
        keys |= set(spec) if kind == "reference" else {"case", "differences"}
        if set(row) != keys:
            raise ValueError("raw record field inventory mismatch")
        if kind == "reference" and not _same_json({key: row[key] for key in spec}, spec):
            raise ValueError("raw input/comparison contract mismatch")
        observation = row["observation"]
        failures = validate_observation(spec, observation, kind)
        if not _same_json(row["semantic_failures"], failures):
            raise ValueError("raw semantic outcome contradicts retained observation")
        if kind == "reference":
            references[spec["case"]] = observation
        else:
            differences = _equivalence(spec, references[spec["case"]], observation)
            if not _same_json(row["differences"], differences):
                raise ValueError("raw comparison outcome contradicts retained observation")
            if successful and differences:
                raise ValueError("successful raw comparison contains disagreement")
        if successful and not controls and failures:
            raise ValueError("raw observation contradicts independent semantic expectation")
        if successful and controls:
            if failures != ["memory"]:
                raise ValueError("execution control did not reject the original semantic objective")
            # The wrong-result control itself also has an independently known
            # outcome. An arbitrary corruption cannot masquerade as this run.
            mutated = copy.deepcopy(spec)
            mutated["expected_memory_hex"] = spec["expected_control_memory_hex"]
            if validate_observation(mutated, observation, kind):
                raise ValueError("execution control contradicts its defined mutation")
    return {"reference_cases": min(len(rows), len(specs)),
            "target_cases": max(0, len(rows) - len(specs)),
            "complete": len(rows) == len(expected), "controls": controls}


def validate_raw(text, successful=True):
    return _validate(text, raw_case_specs(), successful, False)


def validate_controls(text, successful=True):
    return _validate(text, control_case_specs(), successful, True)


def _upstream_cases(specs):
    from tools.lift import difftest as dt
    if ((dt.BASE, dt.SIZE, dt.EFLAGS_START, dt.FPU_CONTROL_WORD, dt.REGS) !=
            (BASE, SIZE, 0x202, 0x027F, REGISTERS)):
        raise ValueError("upstream bounded observer configuration changed")
    if dict(dt.FLAGS) != FLAG_BITS:
        raise ValueError("upstream modeled-flags inventory changed")
    fresh = dt.Uc(dt.UC_ARCH_X86, dt.UC_MODE_32)
    if fresh.reg_read(dt.X.UC_X86_REG_FPSW) != 0 or fresh.reg_read(dt.X.UC_X86_REG_FPTAG) != 0x5555:
        raise ValueError("Unicorn initial x87 state differs from the declared profile")
    if any(fresh.reg_read(getattr(dt.X, f"UC_X86_REG_XMM{index}")) for index in range(8)):
        raise ValueError("Unicorn initial XMM state differs from the declared profile")
    cases = [dt.Case(spec["case"], bytes.fromhex(spec["code_hex"]), regs=spec["initial_regs"],
                     mem={int(k): bytes.fromhex(v) for k, v in spec["initial_memory_hex"].items()},
                     undef=tuple(spec["undefined_flags"])) for spec in specs]
    if any(case.start_regs() != spec["initial_regs"] for case, spec in zip(cases, specs)):
        raise ValueError("upstream initial register state differs from specification")
    return dt, cases


def _json_observation(observation):
    # Raw API memory keys are integer addresses; JSON represents object keys as
    # strings. Normalize before computing the same contract used offline.
    return json.loads(json.dumps(observation))


def _capture(work, specs, directory_name, controls):
    dt, cases = _upstream_cases(specs)
    references, rows = [], []
    for case, spec in zip(cases, specs):
        observation = _json_observation(dt.run_unicorn(case))
        references.append(observation)
        row = {"kind": "reference", **spec, "observation": observation,
               "semantic_failures": validate_observation(spec, observation, "reference")}
        rows.append(row)
        print(json.dumps(row), flush=True)

    directory = Path(work) / directory_name
    directory.mkdir()
    targets = dt.run_lifted(cases, str(directory), False)
    if len(targets) != len(cases):
        raise ValueError("upstream target observation inventory differs from bounded cases")
    for spec, reference, raw_target in zip(specs, references, targets):
        target = _json_observation(raw_target)
        row = {"kind": "target", "case": spec["case"], "observation": target,
               "semantic_failures": validate_observation(spec, target, "target"),
               "differences": _equivalence(spec, reference, target)}
        rows.append(row)
        print(json.dumps(row), flush=True)
    _validate("".join(json.dumps(row) + "\n" for row in rows), specs, True, controls)


def capture_raw(work):
    _capture(work, raw_case_specs(), "raw-instruction-observations", False)


def capture_controls(work):
    _capture(work, control_case_specs(), "observer-execution-controls", True)
