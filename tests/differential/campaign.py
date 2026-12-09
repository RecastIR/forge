"""Bounded CPU.3f input campaigns for the existing CPU.3a case owner.

This is test input generation and diagnostic accounting, not a qualification
registry. The existing pilot owns the specimen semantics and scalar oracle;
qualification.py remains the sole authority for instruction claims.
"""

import hashlib
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / "docs/research/guest-instruction-qualification"
sys.path[:0] = [str(PILOT), str(ROOT / "tests/integration")]
import pilot


MASK = (1 << 64) - 1
ALGORITHM = "boundary-prefix-splitmix64-v1"
MAX_INPUTS = 16384
MAX_BATCH = 256
MAX_REPORT_BYTES = 128 * 1024 * 1024
TIERS = {"smoke": 32, "standard": 256, "extended": 4096, "randomized": 8192}
COMPARISON = "exact-u64-and-complete-stream; no result masks"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def file_digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def u64(value):
    require(type(value) is int and 0 <= value <= MASK, "architectural input must be a u64 integer")
    return value


def boundaries(width):
    """Ordered arithmetic boundaries followed by bit and alternating patterns."""
    require(width in (8, 16, 32, 64), "unsupported operand width")
    mask, sign = (1 << width) - 1, 1 << (width - 1)
    values = [0, 1, mask, mask - 1, sign, sign - 1, sign + 1, sign - 2,
              0x55 & mask if width == 8 else int("55" * (width // 8), 16),
              int("aa" * (width // 8), 16), 15, 16, 17]
    values.extend(1 << bit for bit in range(width))
    values.extend(mask ^ (1 << bit) for bit in range(width))
    return list(dict.fromkeys(values))


def splitmix64(seed):
    """Explicit modulo-2**64 algorithm; independent of Python random/hash state."""
    state = u64(seed)
    while True:
        state = (state + 0x9e3779b97f4a7c15) & MASK
        value = state
        value = ((value ^ (value >> 30)) * 0xbf58476d1ce4e5b9) & MASK
        value = ((value ^ (value >> 27)) * 0x94d049bb133111eb) & MASK
        yield (value ^ (value >> 31)) & MASK


def boundary_pairs(name):
    require(name in pilot.FUNCTIONS, "unknown existing pilot case")
    if name == "cpuq_add8":
        values = boundaries(8)
        # Lead with carry, overflow, zero and nibble transitions, not a long
        # cartesian prefix with a fixed left operand.
        pairs = [(0, 0), (255, 1), (127, 1), (128, 128), (15, 1), (1, 255), (128, 127)]
        pairs.extend((a, b) for a in values for b in (0, 1, 255, a, 255 - a))
    elif name == "cpuq_shift32":
        counts = (0, 1, 31, 32, 33, 63, 64, 65, 255, 2, 96, 127, 128, MASK)
        values = boundaries(32)
        # Nonzero upper RAX/RCX input bits distinguish actual architectural
        # states from the smaller effective operand/count classes.
        pairs = [(0x1234567800000000 | a, b) for a in values for b in counts]
    elif name.startswith("cpuq_alias") or name == "cpuq_memory":
        width = 16 if name == "cpuq_memory" else int(name.removeprefix("cpuq_alias"))
        values = boundaries(width)
        parents = [0x1122334455667788, 0xffeeddccbbaa9900, MASK, 0, 1 << 63]
        pairs = [(a, b) for b in values for a in parents]
        pairs.extend((a, b) for a in boundaries(64) for b in values[:5])
    else:
        pairs = []
        for a in boundaries(64):
            pairs.extend((a, b) for b in (a, (a - 1) & MASK, (a + 1) & MASK, 0, MASK))
        pairs[:0] = [(MASK - 16, MASK), (MASK, 0), (0, 1), (1, 0), (0, 0)]
    return list(dict.fromkeys(pairs))


def generated_inputs(name, count, seed, mode="mixed"):
    require(type(count) is int and 1 <= count <= MAX_INPUTS, "input budget must be 1..16384")
    require(mode in ("boundary", "mixed", "randomized"), "unknown generation mode")
    u64(seed)
    boundary = boundary_pairs(name)
    pairs = boundary[:count] if mode != "randomized" else []
    if mode == "boundary":
        # Exhaustion is explicit; repeated boundaries do not inflate coverage.
        return [list(pair) for pair in pairs]
    random = splitmix64(seed)
    while len(pairs) < count:
        a, b = next(random), next(random)
        if name == "cpuq_add8":
            a, b = a & 255, b & 255
        # Duplicates are retained and counted separately from unique states.
        pairs.append((a, b))
    return [list(pair) for pair in pairs]


def semantic_classes(name, a, b):
    u64(a)
    u64(b)
    result = pilot.expected(name, a, b)
    if name == "cpuq_add8":
        return {"carry": result >> 8 & 1, "overflow": result & 1,
                "zero": result >> 14 & 1, "flags": result & 0xffff}
    if name == "cpuq_shift32":
        return {"count": b & 31, "masked_zero": int(b != 0 and b & 31 == 0),
                "zero": int(result & 0xffffffff == 0),
                "carry": result >> 32 & 1, "flags": result >> 32,
                "upper_input_nonzero": int(a >> 32 != 0)}
    if name.startswith("cpuq_alias"):
        width = int(name.removeprefix("cpuq_alias"))
        return {"upper_parent_nonzero": int(a >> (16 if width == 8 else width) != 0),
                "zero_result": int(result == 0), "replacement": int(width == 32),
                "low_byte_preserved": int(width == 8 and result & 255 == a & 255)}
    if name == "cpuq_memory":
        return {"changed_slot": int(result != a), "zero_word": int(b & 65535 == 0),
                "adjacent_nonzero": int(a & ~(65535 << 16) != 0)}
    return {"taken": int(a < b), "lea_wrap": int(a + 17 > MASK), "zero_result": int(result == 0)}


def input_accounting(name, inputs):
    classes = {}
    for a, b in inputs:
        for key, value in semantic_classes(name, a, b).items():
            classes.setdefault(key, set()).add(value)
    unique = len({tuple(pair) for pair in inputs})
    effective = set()
    for a, b in inputs:
        if name == "cpuq_add8":
            effective.add((a & 255, b & 255))
        elif name == "cpuq_shift32":
            effective.add((a & 0xffffffff, b & 31))
        elif name.startswith("cpuq_alias"):
            width = int(name.removeprefix("cpuq_alias"))
            effective.add((a if width != 32 else 0, b & ((1 << width) - 1)))
        elif name == "cpuq_memory":
            effective.add((a, b & 65535))
        else:
            effective.add((a, b))
    return {"generated_inputs": len(inputs), "unique_architectural_inputs": unique,
            "duplicate_inputs": len(inputs) - unique, "unique_effective_inputs": len(effective),
            "semantic_classes": {key: sorted(values) for key, values in classes.items()}}


def sequence_source(steps):
    """Three reviewed templates, not an arbitrary instruction-stream grammar.

    CMP defines CF. MOV/LEA preserve it, R8/R9 are defined before use, JB consumes
    that same CF, and all paths return the existing scalar projection.
    """
    require(type(steps) is int and 0 <= steps <= 2, "only sequence templates 0..2 are admitted to the pilot")
    text = (PILOT / "pilot.s").read_text()
    before = "    movq %rcx, %r8\n    leaq 17(%r8), %rax\n"
    require(text.count(before) == 1, "existing sequence template changed; reassessment required")
    inserted = ("    movq %r8, %r9\n" if steps else "")
    inserted += "    leaq 0(%r9), %r8\n" if steps == 2 else ""
    return text.replace(before, "    movq %rcx, %r8\n" + inserted + "    leaq 17(%r8), %rax\n")


def initial_state():
    from unicorn_reference import INITIAL_GPR, INITIAL_RSP, STACK, STOP
    return {"profile": pilot.INDEPENDENT_PROFILE, "arguments": "RCX=a,RDX=b",
            "unicorn_other_gprs": INITIAL_GPR, "unicorn_rsp": INITIAL_RSP,
            "unicorn_stack": STACK, "unicorn_return": STOP, "incoming_flags": 2,
            "instruction_limit": 100, "target_entry": "WindowsX64I64Pair",
            "definedness": "only initialized inputs, private written stack and declared RAX projection; no AF/OF for SHR",
            "completion": "ordinary return; Unicorn exact RIP and RSP; native complete stream and exit 0"}


def definition(name, count, seed, mode="mixed", steps=0):
    require(name in pilot.FUNCTIONS, "unknown existing pilot case")
    require(name == "cpuq_sequence" or steps == 0, "sequence composition only applies to the flag sequence")
    source = sequence_source(steps)
    inputs = generated_inputs(name, count, seed, mode)
    associations = json.loads((ROOT / "tests/differential/qualification-associations.json").read_bytes())
    owners = [form for form in associations["forms"]
              if any(row["case"] == "cpu3a/" + name for row in form["associations"])]
    require(len(owners) == 1, "campaign must resolve one existing case/claim owner")
    form = owners[0]
    selected = {row["observation_contract"] for row in form["associations"] if "observation_contract" in row}
    contracts = [row for row in associations["observation_contracts"] if row["id"] in selected]
    body = {"schema": "forge.cpu3f-campaign.v1", "case": "cpu3a/" + name,
            "name": name, "family": pilot.FUNCTIONS[name][0], "sequence_template": steps,
            "claim": form["id"], "claim_contract_sha256": digest(form),
            "related_observation_contracts": {row["id"]: digest(row) for row in contracts},
            "generator": {"algorithm": ALGORITHM, "source_sha256": file_digest(__file__),
                          "seed": u64(seed), "mode": mode, "requested_inputs": count},
            "specimen_source_sha256": hashlib.sha256(source.encode()).hexdigest(),
            "oracle_source_sha256": file_digest(PILOT / "pilot.py"),
            "reference_source_sha256": file_digest(ROOT / "tests/integration/unicorn_reference.py"),
            "initial_state": initial_state(), "input_domain": "two unsigned 64-bit integers",
            "observes": pilot.FUNCTIONS[name][2], "comparison": COMPARISON,
            "inputs": inputs, "expected": [pilot.expected(name, a, b) for a, b in inputs],
            "accounting": input_accounting(name, inputs),
            "budgets": {"max_inputs": MAX_INPUTS, "batch_inputs": MAX_BATCH,
                        "batch_seconds": 10, "stream_bytes": 65536,
                        "artifact_bytes": 64 * 1024 * 1024, "report_bytes": MAX_REPORT_BYTES},
            "required_execution": ["unicorn", "forge-macos-baseline", "forge-macos-o2"],
            "supplementary_execution": ["native-linux-x64", "forge-linux-baseline", "forge-linux-o2"],
            "qualification": "expanded input domain/sequence requires reassessment; contributes no qualified cells"}
    return {**body, "identity": digest(body)}


def validate_definition(value):
    generator = value.get("generator", {})
    expected = definition(value.get("name"), generator.get("requested_inputs"), generator.get("seed"),
                          generator.get("mode"), value.get("sequence_template"))
    require(value == expected, "campaign identity, source, order, domain or expected semantics changed; reassessment required")
    return value


def parse_batch(inputs, stdout, stderr, exit_code, process_status):
    """Retain a completed prefix without guessing which guest input was attempted.

    The existing scalar harness supplies one ordered line per pair. An absent
    line is unresolved, including when stdio buffering loses executed results.
    It cannot be labelled an instruction failure from process termination alone.
    """
    require(len(inputs) <= MAX_BATCH, "batch input budget exceeded")
    for pair in inputs:
        require(type(pair) is list and len(pair) == 2, "invalid batch input pair")
        for value in pair:
            u64(value)
    import re
    lines = stdout.splitlines(keepends=True)
    observations = []
    malformed = False
    for line in lines:
        if not re.fullmatch(rb"[0-9a-f]{1,16}\n", line) or len(observations) >= len(inputs):
            malformed = True
            break
        observations.append(int(line, 16))
    complete = (process_status == "completed" and exit_code == 0 and not stderr
                and not malformed and len(observations) == len(inputs))
    return {"status": "completed" if complete else "incomplete", "observations": observations,
            "completed_observations": len(observations), "submitted_inputs": len(inputs),
            "attempted_input_count": len(inputs) if complete else None,
            "first_missing_index": len(observations) if len(observations) < len(inputs) else None,
            "unresolved_inputs": list(range(len(observations), len(inputs))),
            "malformed_or_extra_output": malformed, "process_status": process_status,
            "exit_code": exit_code, "stdout": stdout.decode("utf-8", "backslashreplace"),
            "stderr": stderr.decode("utf-8", "backslashreplace"),
            "stdout_hex": stdout.hex(), "stderr_hex": stderr.hex()}


def validate_matrix(campaign, rows):
    """Recompute exact per-input accounting; summaries cannot supply evidence."""
    validate_definition(campaign)
    require(len(rows) == len(campaign["inputs"]), "incomplete observation matrix")
    failures, completed = [], 0
    for index, (pair, expected, row) in enumerate(zip(campaign["inputs"], campaign["expected"], rows)):
        require(row.get("index") == index and row.get("input") == pair, "reordered or substituted input observation")
        require(row.get("status") in ("completed", "failed", "unavailable", "unresolved", "not-attempted"),
                "invalid observation status")
        if row["status"] == "completed":
            actual = u64(row.get("actual"))
            completed += 1
            if actual != expected:
                failures.append({"index": index, "category": "scalar-mismatch", "expected": expected, "actual": actual})
        else:
            require("actual" not in row, "incomplete execution cannot assert an observation")
            if row["status"] == "failed":
                failures.append({"index": index, "category": "execution-failure",
                                 "detail": row.get("error", "execution failed without a scalar observation")})
    return {"completed_observations": completed, "comparisons": completed, "failures": failures,
            "status": "failed" if failures else "complete" if completed == len(rows) else "incomplete"}


def reduce_alias_input(pair, execute_mutant, *, budget=160):
    """Greedy bit clearing for AH parent corruption, preserving its category.

    The callback actually executes a retained test specimen and returns a u64.
    Every accepted step must preserve exactly the upper-parent-bit-32 mismatch;
    a crash, missing output, or different wrong result is never a reduction.
    """
    require(type(budget) is int and 1 <= budget <= 512, "invalid reduction budget")
    original = [u64(value) for value in pair]
    require(len(original) == 2, "alias reducer requires two operands")
    attempts = []

    def check(candidate):
        try:
            actual = u64(execute_mutant(*candidate))
            expected = pilot.expected("cpuq_alias8", *candidate)
            same = actual ^ expected == 1 << 32
            row = {"input": list(candidate), "expected": expected, "actual": actual,
                   "same_category": same}
        except (OSError, ValueError, AssertionError) as error:
            row = {"input": list(candidate), "same_category": False, "failure": str(error)}
        attempts.append(row)
        return row["same_category"]

    require(check(original), "original input does not reproduce the required upper-parent-bit-32 mismatch")
    current = original[:]
    for operand in range(2):
        for bit in reversed(range(64)):
            if len(attempts) >= budget:
                break
            if current[operand] & (1 << bit):
                candidate = current[:]
                candidate[operand] &= ~(1 << bit)
                if check(candidate):
                    current = candidate
    return {"category": "upper-parent-bit-32", "original_input": original,
            "reduced_input": current, "attempts": attempts, "budget": budget,
            "budget_exhausted": len(attempts) == budget}
