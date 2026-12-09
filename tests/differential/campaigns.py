"""Bounded CPU.3f inputs and accounting for existing scalar case owners.

This is execution tooling, not an instruction registry or qualification authority.
The seven original CPU.3a/c bodies keep their owner and oracle. Three explicit
test-only templates exercise already admitted CPU.3d composition patterns.
"""

from dataclasses import dataclass
import hashlib
import itertools
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "docs/research/guest-instruction-qualification"
sys.path[:0] = [str(RESEARCH), str(ROOT / "tests/integration")]
import pilot
from unicorn_reference import ALLOWED_FLAGS, GPRS, INITIAL_GPR, INITIAL_RSP, STACK, STOP


MASK = (1 << 64) - 1
ALGORITHM = "sha256-counter-u64-pairs-v1"
VERSION = "cpu3f-boundaries-and-templates-v1"
TIERS = {"smoke": 32, "standard": 256, "extended": 4096, "randomized": 4096}
MAX_INPUTS = 16384
MAX_BATCH = 256
COMPARISON = "exact-u64-ordered-complete-stream-v1"
TEMPLATES = ROOT / "tests/differential/campaign_templates.s"
SOURCES = (
    "tests/differential/campaigns.py", "tests/differential/campaign_execution.py",
    "tests/differential/campaign_templates.s",
    "docs/research/guest-instruction-qualification/pilot.py",
    "docs/research/guest-instruction-qualification/pilot.s",
    "docs/research/guest-instruction-qualification/applicability.py",
    "docs/research/guest-instruction-qualification/execution_evidence.py",
    "docs/research/evidence_revisions.py", "tests/differential/comparison.py",
    "tests/differential/manifests.py", "tests/integration/unicorn_reference.py",
    "tests/integration/pe_layout.py", "tests/integration/native_inputs.py",
    "tests/support/native_harness.cpp", "tools/host_evidence.py",
)


@dataclass(frozen=True)
class Selection:
    name: str
    family: str
    owner_case: str
    width: int
    observes: str
    preconditions: str


def selections():
    """Resolve original cases from their owner; no copied original expectations."""
    rows = []
    for name, (family, _, observes) in pilot.FUNCTIONS.items():
        width = 8 if name == "cpuq_add8" else 32 if name == "cpuq_shift32" else 64
        rows.append(Selection(name, family, "cpu3a/" + name, width, observes,
                              "Windows x64 integer pair leaf; initialized private stack; normal return"))
    rows.extend((
        Selection("cpuq_sub8", "arithmetic-flags", "differential/arithmetic/sequence_carry_borrow", 8,
                  "result8 and six defined SUB flags; no parent preservation",
                  "test-only SUB variant of cpuq_add8; fully defined low-byte operands"),
        Selection("cpuq_chain32", "arithmetic-flags", "differential/arithmetic/sequence_carry_borrow", 64,
                  "64-bit addition via low ADD32 and high ADC32; result only",
                  "two fully defined u64 operands; initialize high halves before ADD establishes CF"),
        Selection("cpuq_alias_consume", "partial-register", "differential/arithmetic/sequence_alias", 64,
                  "full RAX after AH replacement and wrapping AX increment",
                  "full parent/source defined before partial writes and full-width consumption"),
    ))
    return tuple(rows)


def selection(name):
    return next((row for row in selections() if row.name == name), None)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def source_identity(root=ROOT):
    return {path: hashlib.sha256((root / path).read_bytes()).hexdigest() for path in SOURCES}


def u64(value):
    require(type(value) is int and 0 <= value <= MASK, "operand outside unsigned 64-bit domain")
    return value


def operands(row):
    require(set(row) == {"index", "a", "b", "origin"}, "invalid generated input fields")
    require(type(row["index"]) is int and row["index"] >= 0, "invalid input index")
    require(row["origin"] in {"boundary", "counter"}, "unrecorded input source")
    for key in ("a", "b"):
        require(type(row[key]) is str and len(row[key]) == 18 and row[key].startswith("0x"),
                "input must retain a canonical u64 hexadecimal value")
        require(row[key] == f"{u64(int(row[key], 16)):#018x}", "noncanonical operand")
    return int(row["a"], 16), int(row["b"], 16)


def boundaries(width):
    require(width in (8, 16, 32, 64), "unsupported boundary width")
    maximum, sign = (1 << width) - 1, 1 << (width - 1)
    alternating = int("aa" * (width // 8), 16)
    candidates = [0, 1, 2, maximum, maximum - 1, sign, sign - 1, sign + 1,
                  15, 16, 17, alternating, maximum ^ alternating]
    candidates += [1 << bit for bit in range(width)]
    candidates += [maximum ^ (1 << bit) for bit in range(width)]
    return tuple(dict.fromkeys(candidates))


def boundary_pairs(spec):
    values = boundaries(spec.width)
    maximum = (1 << spec.width) - 1
    if spec.name == "cpuq_shift32":
        # Upper source bits and raw counts are retained even when only low32/CL
        # participate. Zero, one, interior and mask-boundary classes come first.
        counts = (0, 1, 31, 32, 33, 63, 64, 65, 255, 2, 30, 96, 256)
        for a, b in itertools.product(values[:8], counts):
            yield (0xa5a55a5a << 32) | a, b
        yield from itertools.product(values, counts)
        return
    if spec.family == "partial-register":
        # Keep distinctive upper bits while exercising AH/AX wrap and replacement.
        parents = (0x11223344556677ff, 0xffeeddccbbaa990f, 0x13579bdf2468acff,
                   0x89abcdef01234500, 0x0123456789abcd80, MASK, 0, 1)
        sources = (0, 1, 0xff, 0x7f, 0x80, 0xffff, 0xffffffff, MASK)
        yield from itertools.product(parents, sources)
    # Prioritize carry/borrow, signed overflow, zero, equal/unequal and branches.
    for value in values:
        yield value, 1
        yield value, value
        yield value, maximum ^ value
        yield value, 0
    yield from itertools.product(values, values)


def generate(name, count, seed, *, mode="boundary"):
    spec = selection(name)
    require(spec is not None, "unknown bounded specimen")
    require(type(count) is int and 1 <= count <= MAX_INPUTS, "input count outside campaign budget")
    u64(seed)
    require(mode in {"boundary", "randomized"}, "unknown input generation mode")
    rows, seen = [], set()

    def append(a, b, origin):
        if spec.width == 8:
            a, b = a & 255, b & 255
        pair = u64(a), u64(b)
        if pair in seen:
            return
        seen.add(pair)
        rows.append(dict(index=len(rows), a=f"{a:#018x}", b=f"{b:#018x}", origin=origin))

    if mode == "boundary":
        for a, b in boundary_pairs(spec):
            append(a, b, "boundary")
            if len(rows) == count:
                return rows
    counter = 0
    # SHA-256 counter output and big-endian interpretation are the algorithm;
    # Python's random implementation and hash randomization are not involved.
    while len(rows) < count:
        raw = hashlib.sha256(f"{ALGORITHM}\0{name}\0{seed:016x}\0{counter:016x}".encode("ascii")).digest()
        append(int.from_bytes(raw[:8], "big"), int.from_bytes(raw[8:16], "big"), "counter")
        counter += 1
        require(counter <= count * 16, "input uniqueness budget exhausted")
    return rows


def expected(name, a, b):
    u64(a)
    u64(b)
    if name in pilot.FUNCTIONS:
        return pilot.expected(name, a, b)
    if name == "cpuq_sub8":
        left, right = a & 255, b & 255
        result = (left - right) & 255
        signed = (left if left < 128 else left - 256) - (right if right < 128 else right - 256)
        flags = (2 | int(left < right) | int(bin(result).count("1") % 2 == 0) << 2
                 | int((left & 15) < (right & 15)) << 4 | int(result == 0) << 6
                 | int(result >= 128) << 7)
        return (result << 16) | (flags << 8) | int(not -128 <= signed < 128)
    if name == "cpuq_chain32":
        # Mathematical 64-bit addition, independent of the ADD/ADC decomposition.
        return (a + b) & MASK
    if name == "cpuq_alias_consume":
        patched = (a & ~0xff00) | (b & 255) << 8
        return (patched & ~0xffff) | ((patched + 1) & 0xffff)
    raise ValueError("unknown bounded specimen")


def diversity(name, inputs):
    pairs = [operands(row) for row in inputs]
    result = {"generated_inputs": len(inputs), "unique_initial_states": len(set(pairs)),
              "semantic_classes": {}, "unique_effective_operands": 0}
    classes, effective = {}, set()
    for a, b in pairs:
        value = expected(name, a, b)
        semantic_result = value >> 16 & 255 if name in {"cpuq_add8", "cpuq_sub8"} else \
            value & 0xffffffff if name == "cpuq_shift32" else value
        labels = {"result_zero": int(semantic_result == 0)}
        if name in {"cpuq_add8", "cpuq_sub8"}:
            effective.add((a & 255, b & 255))
            labels.update(CF=value >> 8 & 1, PF=value >> 10 & 1, AF=value >> 12 & 1,
                          ZF=value >> 14 & 1, SF=value >> 15 & 1, OF=value & 1)
            labels["six_flags"] = value & 0xffff
        elif name == "cpuq_shift32":
            effective.add((a & 0xffffffff, b & 31))
            labels.update(effective_count=b & 31, count_class="zero" if b & 31 == 0 else
                          "one" if b & 31 == 1 else "maximum" if b & 31 == 31 else "interior",
                          CF=value >> 32 & 1, ZF=value >> 48 & 1)
        elif name == "cpuq_chain32":
            effective.add((a, b))
            labels.update(low_carry=int((a & 0xffffffff) + (b & 0xffffffff) > 0xffffffff),
                          full_carry=int(a + b > MASK))
        elif name == "cpuq_sequence":
            effective.add((a, b))
            labels["taken"] = int(a < b)
        elif name in {"cpuq_alias8", "cpuq_alias16", "cpuq_alias32", "cpuq_alias_consume"}:
            width = 16 if name == "cpuq_alias16" else 32 if name == "cpuq_alias32" else 8
            effective.add((a if width != 32 else 0, b & ((1 << width) - 1)))
            labels.update(nonzero_parent_upper=int(a >> 32 != 0), parent_changed=int(value != a),
                          low_word_wrap=int(name == "cpuq_alias_consume" and value & 0xffff == 0))
        else:
            effective.add((a, b & 0xffff))
            labels["slot_changed"] = int(value != a)
        for key, value in labels.items():
            classes.setdefault(key, set()).add(str(value))
    result["semantic_classes"] = {key: sorted(values) for key, values in sorted(classes.items())}
    result["unique_effective_operands"] = len(effective)
    return result


def binding(spec, associations):
    matches = [form for form in associations["forms"]
               if any(row["case"] == spec.owner_case for row in form["associations"])]
    require(matches, "campaign case has no authoritative qualification association")
    contracts = {row["observation_contract"] for form in matches for row in form["associations"]
                 if row["case"] == spec.owner_case and "observation_contract" in row}
    objects = {row["id"]: row for row in associations["observation_contracts"]}
    return {"owner_case": spec.owner_case,
            "relationship": "same specimen; expanded operands" if spec.name in pilot.FUNCTIONS else
                            "test-only template; related case is not evidence for this new specimen",
            "related_claims": [{"id": form["id"], "kind": form["kind"]} for form in matches],
            "reviewed_observation_contracts": {key: digest(objects[key]) for key in sorted(contracts)},
            "applicability": "reassessment-required: generated input domain or template differs from reviewed case",
            "supplies_qualification_evidence": False}


def definition(name, code, count, seed, tier, sources, associations, *, mode="boundary"):
    spec = selection(name)
    require(spec is not None and tier in TIERS, "unknown campaign selection/tier")
    raw = bytes.fromhex(code["hex"])
    require(raw and code["sha256"] == hashlib.sha256(raw).hexdigest(), "specimen identity mismatch")
    inputs = generate(name, count, seed, mode=mode)
    value = {"schema": "forge.cpu3f-campaign.v1", "name": name, "family": spec.family,
             "qualification": binding(spec, associations), "specimen": code,
             "initial_state": {"profile": "existing-unicorn-integer-pair-leaf-v1",
                 "argument_registers": ["RCX", "RDX"], "other_gprs": {key: hex(INITIAL_GPR) for key in GPRS
                                                                            if key not in {"RCX", "RDX"}},
                 "rsp": hex(INITIAL_RSP), "rflags": "0x2", "private_stack": [hex(STACK), 4096],
                 "return_address": hex(STOP), "stack_initialization": "zero except checked return slot",
                 "native_relation": "Exact RCX/RDX inputs and ABI stack; other incoming registers are opaque. "
                                    "Every consumed scratch value is defined by the specimen; no full-state equivalence claim."},
             "domain": {"operands": "unsigned 64-bit integer pair", "preconditions": spec.preconditions,
                        "excluded": ["undefined flag consumption", "external memory", "crossing memory events",
                                     "fault/resumption", "arbitrary instruction composition"]},
             "generator": {"algorithm": ALGORITHM, "version": VERSION, "seed": hex(seed), "mode": mode, "count": count,
                           "source_sha256": sources},
             "inputs": inputs, "inputs_sha256": digest(inputs), "required_observations": spec.observes,
             "oracle": "independent mathematical/byte-effect formulas; original owner where applicable",
             "comparison_policy": COMPARISON, "tier": tier,
             "required_configurations": ["unicorn", "forge-baseline", "forge-o2", "native-windows-x64"],
             "supplemental_configurations": ["native-linux-x64", "historical-linux-baseline", "historical-linux-o2"],
             "budgets": {"max_inputs": MAX_INPUTS, "batch_inputs": MAX_BATCH,
                         "process_seconds": 45, "reference_instructions": 100, "reference_seconds": 120,
                         "artifact_bytes": 64 * 1024 * 1024}}
    value["identity"] = digest(value)
    return value


def validate_definition(value, *, current_sources=None):
    require(value.get("schema") == "forge.cpu3f-campaign.v1", "unsupported campaign schema")
    require(value.get("identity") == digest({k: v for k, v in value.items() if k != "identity"}),
            "campaign identity changed")
    spec = selection(value["name"])
    require(spec is not None and value["family"] == spec.family, "unknown campaign semantic profile")
    require(value["comparison_policy"] == COMPARISON and value["tier"] in TIERS, "changed comparison policy/tier")
    require(value["qualification"]["supplies_qualification_evidence"] is False, "campaign cannot certify a claim")
    generator = value["generator"]
    require(generator["algorithm"] == ALGORITHM and generator["version"] == VERSION, "generator reassessment required")
    require(set(generator["source_sha256"]) == set(SOURCES), "incomplete generator/reference dependencies")
    if current_sources is not None:
        require(generator["source_sha256"] == current_sources, "generator/reference source reassessment required")
    inputs = value["inputs"]
    require(inputs == generate(value["name"], generator["count"], int(generator["seed"], 16), mode=generator["mode"]),
            "missing, reordered, duplicate or changed generated input")
    require(value["inputs_sha256"] == digest(inputs), "input identity changed")
    code = value["specimen"]
    require(code["sha256"] == hashlib.sha256(bytes.fromhex(code["hex"])).hexdigest(), "specimen bytes changed")
    require(value["initial_state"]["rflags"] == "0x2" and ALLOWED_FLAGS & 2, "invalid architectural precondition")
    require(value["budgets"] == {"max_inputs": MAX_INPUTS, "batch_inputs": MAX_BATCH, "process_seconds": 45,
                                 "reference_instructions": 100, "reference_seconds": 120, "artifact_bytes": 64 * 1024 * 1024},
            "changed execution budget")
    associations = json.loads((ROOT / "tests/differential/qualification-associations.json").read_bytes())
    reconstructed = definition(spec.name, code, generator["count"], int(generator["seed"], 16), value["tier"],
                               generator["source_sha256"], associations, mode=generator["mode"])
    require(value == reconstructed, "architectural precondition, scope or configuration contract changed")
    return diversity(value["name"], inputs)


def mismatch_category(name, actual, wanted):
    if actual == wanted:
        return None
    if name == "cpuq_chain32" and actual & 0xffffffff == wanted & 0xffffffff:
        return "result/high32-carry-dependency"
    return "result/scalar-projection"


def reduce_chain(a, b, observe, *, budget=160):
    """Small operand reducer; every accepted candidate executes the same mutant.

    The original remains separate. No claim of globally minimal counterexample
    is made. Reject traps, unavailable outcomes and differently located failures.
    """
    u64(a)
    u64(b)
    require(type(budget) is int and 1 <= budget <= 512, "reduction budget outside bounded profile")
    original = (a, b)
    category = mismatch_category("cpuq_chain32", observe(a, b), expected("cpuq_chain32", a, b))
    require(category == "result/high32-carry-dependency", "original is not the selected mismatch category")
    attempts = []

    def score(pair):
        return sum(bin(value).count("1") for value in pair), sum(pair), pair

    candidates = [(a & 0xffffffff, b & 0xffffffff), (0xffffffff, 1), (1, 0xffffffff),
                  (1 << 31, 1 << 31)]
    best = original
    for pair in candidates + [(original[0] & ~(1 << bit), original[1]) for bit in range(64)]:
        if len(attempts) == budget:
            break
        if score(pair) >= score(best):
            continue
        actual = observe(*pair)
        found = mismatch_category("cpuq_chain32", actual, expected("cpuq_chain32", *pair))
        accepted = found == category
        attempts.append({"a": hex(pair[0]), "b": hex(pair[1]), "actual": hex(actual),
                         "category": found, "accepted": accepted})
        if accepted:
            best = pair
    final = observe(*best)
    require(mismatch_category("cpuq_chain32", final, expected("cpuq_chain32", *best)) == category,
            "reduced case fails differently")
    return {"original": [hex(v) for v in original], "reduced": [hex(v) for v in best],
            "category": category, "attempts": attempts, "budget": budget,
            "final_actual": hex(final), "final_expected": hex(expected("cpuq_chain32", *best))}
