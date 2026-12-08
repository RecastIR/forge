"""Bounded independent x86 observations for the CPU.3e managed-memory cases.

The existing section-local ReferenceCode supplies original PE instruction bytes.
Each input owns a fresh pinned Unicorn engine. This profile observes ordinary
x86 mapped/unmapped/read-only memory, not Forge initialization marks, protected
synthetic return slots, Windows exceptions, guard growth or execution resumption.
It emits no native-target qualification receipt.
"""

import argparse
from dataclasses import asdict, dataclass
import gc
import hashlib
import json
import math
from pathlib import Path
import platform
import re
import struct
import subprocess
import sys
import time

from pe_layout import Layout
from unicorn_reference import GPRS, INITIAL_GPR, PAGE, STOP, ReferenceCode, ReferenceFailure


ROOT = Path(__file__).resolve().parents[2]
STACK_BASE = 0x70000000
ENTRY_RSP = STACK_BASE + PAGE - 40
WINDOW_START = ENTRY_RSP - 8
VALUE = 0x211223344
SCHEMA = "forge-cpu3e-independent-memory-reference-v1"
MASK64 = (1 << 64) - 1
BODY_HEX = {
    "access_b": "8811b8000000008a01c3",
    "access_w": "668911b800000000668b01c3",
    "access_l": "8911b8000000008b01c3",
    "access_q": "488911b800000000488b01c3",
    "store_then_load": "4889542408488b014889442410c3",
    "load32": "8b01c3",
    "write32": "4883faff7405891189d0c38b01c3",
}
SOURCE_PATHS = ("tests/integration/memory_event_reference.py",
                "tests/integration/test_memory_event_reference.py",
                "tests/integration/unicorn_reference.py", "tests/integration/pe_layout.py",
                "tests/fixtures/provider_pair.py", "tests/fixtures/image.s", "tests/fixtures/stack.s")
PROFILE = {"stack_base": STACK_BASE, "stack_size": PAGE, "entry_rsp": ENTRY_RSP,
           "stack_initialization": "zero bytes; mapped ordinary x86 memory without Forge marks",
           "completion": STOP, "incoming_gpr": INITIAL_GPR, "incoming_flags": 2,
           "instruction_limit": 100, "timeout_microseconds": 1000000,
           "cpu_model": "Unicorn 2.1.4 default x86-64; no override",
           "data_page_limit": "page-rounded; no sub-page inaccessible-tail claim"}
LIMITATIONS = ["No native Windows/Wine exception classification or macOS target execution.",
               "No Forge protected-return or initialization-mark equivalence.",
               "No crossing success, retry, restart, resumption or complete instruction qualification.",
               "Reference fault-time registers/flags are not observations available from the target profile."]
REFERENCE_SCOPE = {
    "scalar-faults": (5, ["selected scalar result", "unmapped/read-only model fault", "contract extent overflow"],
                       ["Windows exception", "sub-page Unicorn protection", "target fault-time registers/flags"]),
    "exact-width": (8, ["scalar result", "selected retained bytes", "contract initialization marks"],
                     ["physical access composition", "memory outside the declared observation window"]),
    "prior-store": (4, ["prior committed bytes", "dependent sentinel suppression", "contract protected/uninitialized faults"],
                     ["target fault-time destination/flags", "public continuation state"]),
    "rep-progress": (0, ["contract committed prefix", "contract pending RCX/RDI/DF", "contract zero-count suppression"],
                       ["Unicorn equivalence for Forge return-slot protection", "retry", "restart", "resumption"]),
    "crossing-rejection": (0, ["contract accessible-cross-row rejection", "first inaccessible byte"],
                             ["positive crossing-load semantics", "positive crossing-store semantics"]),
}


@dataclass(frozen=True)
class DataRegion:
    address: int
    contents: bytes
    writable: bool = False


@dataclass(frozen=True)
class MemoryFault:
    access: str
    reason: str
    address: int
    size: int
    instruction: int


@dataclass(frozen=True)
class MemoryObservation:
    outcome: str
    result: int
    rip: int
    rsp: int
    rcx: int
    rdi: int
    rflags: int
    stack_window: bytes
    data_regions: tuple
    fault: object = None

    def serialized(self):
        row = asdict(self)
        row["stack_window"] = self.stack_window.hex()
        row["data_regions"] = [value.hex() for value in self.data_regions]
        return row


def execute(code, a, b, *, regions=(), instruction_limit=100):
    """Copy selected state after a checked return or a structured data fault.

    Invalid-memory hooks record the emulator's access, width and RIP. The matching
    UcError must independently agree before an event becomes a memory fault.
    Fetch faults, timeouts, budget exhaustion and all other emulator errors raise
    ReferenceFailure. Hook removal and collection release the binding's ctypes
    callback cycles before the next independently initialized input.
    """
    import unicorn as uc
    from unicorn import x86_const as x86

    if uc.__version__ != "2.1.4":
        raise ValueError("memory reference requires pinned Unicorn 2.1.4")
    if any(type(value) is not int or not 0 <= value <= MASK64 for value in (a, b)):
        raise ValueError("reference inputs must be unsigned 64-bit integers")
    if type(instruction_limit) is not int or not 1 <= instruction_limit <= 100000:
        raise ValueError("instruction limit must be between 1 and 100000")
    if (code.address % PAGE or not 0 < len(code.contents) <= code.memory_size
            or not code.address <= code.entry < code.address + len(code.contents)):
        raise ValueError("reference code must have a nonempty aligned section and initialized entry")
    code_size = (code.memory_size + PAGE - 1) & -PAGE
    extents = [(STACK_BASE, STACK_BASE + PAGE), (STOP, STOP + PAGE),
               (code.address, code.address + code_size)]
    for region in regions:
        if (region.address % PAGE or not 0 < len(region.contents) <= PAGE
                or type(region.writable) is not bool):
            raise ValueError("reference data must fit one explicitly permitted aligned page")
        extents.append((region.address, region.address + PAGE))
    if any(left < 0 or right > 1 << 64 for left, right in extents):
        raise ValueError("reference mapping overflows its address space")
    for index, (left, right) in enumerate(extents):
        if any(left < end and start < right for start, end in extents[index + 1:]):
            raise ValueError("reference mappings overlap")

    fault_kinds = {
        uc.UC_MEM_READ_UNMAPPED: (uc.UC_ERR_READ_UNMAPPED, "read", "unmapped"),
        uc.UC_MEM_WRITE_UNMAPPED: (uc.UC_ERR_WRITE_UNMAPPED, "write", "unmapped"),
        uc.UC_MEM_READ_PROT: (uc.UC_ERR_READ_PROT, "read", "permission"),
        uc.UC_MEM_WRITE_PROT: (uc.UC_ERR_WRITE_PROT, "write", "permission"),
    }
    events = []

    def invalid_memory(engine, access, address, size, _value, _data):
        events.append((access, address, size, engine.reg_read(x86.UC_X86_REG_RIP)))
        return False

    vm = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_64)
    hook = None
    try:
        vm.mem_map(code.address, code_size, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
        vm.mem_write(code.address, code.contents)
        vm.mem_map(STACK_BASE, PAGE, uc.UC_PROT_READ | uc.UC_PROT_WRITE)
        vm.mem_write(STACK_BASE, bytes(PAGE))
        vm.mem_write(ENTRY_RSP, struct.pack("<Q", STOP))
        for region in regions:
            permissions = uc.UC_PROT_READ | (uc.UC_PROT_WRITE if region.writable else 0)
            vm.mem_map(region.address, PAGE, permissions)
            vm.mem_write(region.address, region.contents)
        for name in GPRS:
            vm.reg_write(getattr(x86, "UC_X86_REG_" + name), INITIAL_GPR)
        vm.reg_write(x86.UC_X86_REG_RCX, a)
        vm.reg_write(x86.UC_X86_REG_RDX, b)
        vm.reg_write(x86.UC_X86_REG_RSP, ENTRY_RSP)
        vm.reg_write(x86.UC_X86_REG_RIP, code.entry)
        vm.reg_write(x86.UC_X86_REG_EFLAGS, 2)
        hook = vm.hook_add(uc.UC_HOOK_MEM_INVALID, invalid_memory)
        failure = None
        try:
            vm.emu_start(code.entry, STOP, timeout=1000000, count=instruction_limit)
        except uc.UcError as error:
            failure = error
        rip = vm.reg_read(x86.UC_X86_REG_RIP)
        rsp = vm.reg_read(x86.UC_X86_REG_RSP)
        if vm.query(uc.UC_QUERY_TIMEOUT):
            raise ReferenceFailure("timeout", "one-second execution deadline exceeded", rip, rsp)
        fault = None
        if failure is not None:
            if len(events) != 1 or events[0][0] not in fault_kinds:
                raise ReferenceFailure("execution-failure", str(failure), rip, rsp)
            access, address, size, site = events[0]
            error_code, kind, reason = fault_kinds[access]
            if failure.errno != error_code or site != rip or size not in (1, 2, 4, 8):
                raise ReferenceFailure("inconsistent-memory-event", str(failure), rip, rsp)
            fault = MemoryFault(kind, reason, address, size, site)
        elif events:
            raise ReferenceFailure("inconsistent-memory-event", "fault hook without UcError", rip, rsp)
        elif rip != STOP:
            raise ReferenceFailure("instruction-budget-exhausted", str(instruction_limit), rip, rsp)
        elif rsp != ENTRY_RSP + 8:
            raise ReferenceFailure("completion-failure", "incorrect final stack position", rip, rsp)
        return MemoryObservation(
            "memory-fault" if fault else "returned", vm.reg_read(x86.UC_X86_REG_RAX), rip, rsp,
            vm.reg_read(x86.UC_X86_REG_RCX), vm.reg_read(x86.UC_X86_REG_RDI),
            vm.reg_read(x86.UC_X86_REG_EFLAGS), bytes(vm.mem_read(WINDOW_START, 32)),
            tuple(bytes(vm.mem_read(region.address, len(region.contents))) for region in regions), fault)
    finally:
        if hook is not None:
            vm.hook_del(hook)
        del vm
        # The pinned binding's removed ctypes callbacks may otherwise retain the
        # engine until an unrelated future collection. No engine is reused.
        gc.collect()


def expected_window(writes=()):
    """Independent byte formula; the native return sentinel is not Forge's marker."""
    expected = bytearray(32)
    expected[8:16] = STOP.to_bytes(8, "little")
    for address, width, value in writes:
        offset = address - WINDOW_START
        if width not in (1, 2, 4, 8) or not 0 <= offset <= len(expected) - width:
            raise ValueError("write is outside the selected reference window")
        expected[offset:offset + width] = (value & ((1 << (8 * width)) - 1)).to_bytes(width, "little")
    return bytes(expected)


def check_exact_width(observed, address, width, value):
    expected = expected_window([(address, width, value)])
    result = value & ((1 << (8 * width)) - 1)
    if (observed.outcome != "returned" or observed.fault is not None
            or observed.result != result or observed.stack_window != expected):
        raise AssertionError("exact-width value or permitted byte extent differs")


def check_prior_store(observed, value, *, load_site, succeeds):
    writes = [(ENTRY_RSP + 8, 8, value)]
    if succeeds:
        writes.append((ENTRY_RSP + 16, 8, value))
        if observed.outcome != "returned" or observed.fault is not None or observed.result != value:
            raise AssertionError("successful dependent load/store did not complete")
    elif (observed.outcome != "memory-fault"
          or observed.fault != MemoryFault("read", "unmapped", 1, 8, load_site)
          or observed.rsp != ENTRY_RSP or observed.result != INITIAL_GPR):
        raise AssertionError("fault access identity, destination preservation or terminal outcome differs")
    if observed.stack_window != expected_window(writes):
        raise AssertionError("prior committed write or following-store suppression differs")


def identity(path):
    data = Path(path).read_bytes()
    return {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}


def read_exports(text):
    sys.path.insert(0, str(ROOT / "tests/fixtures"))
    from provider_pair import number, one, parse_readobj, values

    tree = parse_readobj(text)
    if one(tree, "Format") != "COFF-x86-64" or one(tree, "AddressSize") != "64bit":
        raise ValueError("memory reference requires the linked x64 PE fixture")
    rows = values(tree, "Export")
    exports = {one(row, "Name"): number(one(row, "RVA")) for row in rows}
    if len(exports) != len(rows):
        raise ValueError("ambiguous reference export inventory")
    return exports


def fixture_facts(path, readobj):
    """Use the existing independent LLVM text parser, never the Forge PE reader."""
    result = subprocess.run([str(readobj), "--coff-exports", str(path)], check=True,
                            capture_output=True, text=True, timeout=30)
    return {**identity(path), "exports": read_exports(result.stdout), "readobj_stdout": result.stdout,
            "pe_hex": Path(path).read_bytes().hex()}


def fixture_section(facts, name):
    data = bytes.fromhex(facts["pe_hex"])
    layout = Layout(data)
    base, = struct.unpack_from("<Q", data, layout.opt + 24)
    rows = [row for row in layout.sections
            if data[layout.section_header(row[1]):layout.section_header(row[1]) + 8].rstrip(b"\0") == name.encode()]
    if len(rows) != 1:
        raise ValueError("reference fixture section identity changed: " + name)
    size, rva, raw_size, offset = rows[0]
    return base + rva, size, data[offset:offset + min(size, raw_size)]


def reference_specs(facts):
    rows = []
    for width, suffix in ((1, "b"), (2, "w"), (4, "l"), (8, "q")):
        for offset in (0, 1):
            rows.append((f"exact-width-{width}-{offset}", "stack", "access_" + suffix,
                         ENTRY_RSP + 8 + offset, VALUE))
    for value in (0, VALUE):
        for address in (ENTRY_RSP + 8, 1):
            rows.append((f"prior-store-{value}-{address}", "stack", "store_then_load", address, value))
    literal, size, _ = fixture_section(facts["image"], ".literal")
    for label, relative in (("first", 0), ("second", 4), ("last-permitted", size - 4)):
        rows.append(("scalar-" + label, "image", "load32", literal + relative, 0))
    rows.extend([("scalar-unmapped", "image", "load32", 1, 0),
                 ("scalar-readonly", "image", "write32", literal, VALUE)])
    return rows


def subtraction_flags(left, right):
    value = (left - right) & MASK64
    return (2 | int(left < right) | (int(bin(value & 255).count("1") % 2 == 0) << 2)
            | (((left ^ right ^ value) >> 4 & 1) << 4) | (int(value == 0) << 6)
            | ((value >> 63) << 7) | ((((left ^ right) & (left ^ value)) >> 63 & 1) << 11))


def expected_reference(facts, image, entry, a, b):
    literal, _, literal_bytes = fixture_section(facts["image"], ".literal")
    data = bytes.fromhex(facts[image]["pe_hex"])
    layout = Layout(data)
    base, = struct.unpack_from("<Q", data, layout.opt + 24)
    site = base + facts[image]["exports"][entry]
    result, fault, writes, flags = INITIAL_GPR, None, [], 2
    if entry.startswith("access_"):
        width = {"b": 1, "w": 2, "l": 4, "q": 8}[entry[-1]]
        result = b & ((1 << (width * 8)) - 1)
        writes = [(a, width, b)]
    elif entry == "store_then_load":
        writes = [(ENTRY_RSP + 8, 8, b)]
        if a == 1:
            fault = MemoryFault("read", "unmapped", 1, 8, site + 5)
        else:
            result = b
            writes.append((ENTRY_RSP + 16, 8, b))
    elif entry == "load32":
        if a == 1:
            fault = MemoryFault("read", "unmapped", 1, 4, site)
        else:
            result = int.from_bytes(literal_bytes[a - literal:a - literal + 4], "little")
    elif entry == "write32":
        fault = MemoryFault("write", "permission", a, 4, site + 6)
        flags = subtraction_flags(b, MASK64)
    else:
        raise ValueError("unreviewed reference entry")
    return MemoryObservation("memory-fault" if fault else "returned", result,
                             fault.instruction if fault else STOP, ENTRY_RSP if fault else ENTRY_RSP + 8,
                             a, INITIAL_GPR, flags, expected_window(writes),
                             (literal_bytes,) if image == "image" else (), fault)


def managed_window(writes):
    """Integer-bitvector reference independent of the target observer's byte loops."""
    data = 0x4652474552455401 << 64
    marks = int.from_bytes(b"\xfe" * 8, "little") << 64
    for address, width, value in writes:
        bit = (address - WINDOW_START) * 8
        mask = ((1 << (width * 8)) - 1) << bit
        if bit < 0 or bit + width * 8 > 256:
            raise ValueError("managed reference effect exceeds the declared window")
        data = (data & ~mask) | ((value << bit) & mask)
        marks |= mask
    return {"bytes": data.to_bytes(32, "little").hex(), "marks": marks.to_bytes(32, "little").hex()}


def managed_formulas(facts):
    """Specified Forge safety effects, explicitly separate from Unicorn's model."""
    literal, size, literal_bytes = fixture_section(facts["image"], ".literal")
    mutable, mutable_size, mutable_bytes = fixture_section(facts["image"], ".mutable")
    rows = {name: [] for name in ("scalar-faults", "exact-width", "prior-store", "rep-progress", "crossing-rejection")}
    for relative in (0, 4, size - 4):
        rows["scalar-faults"].append({"address": literal + relative, "width": 4, "access": "read",
                                      "outcome": "returned", "value": int.from_bytes(literal_bytes[relative:relative + 4], "little")})
    for address, invalid, access, reason in ((literal + size - 1, literal + size, "read", "unmapped"),
                                           (1, 1, "read", "unmapped"), (MASK64, MASK64, "read", "overflow"),
                                           (literal, literal, "write", "permission")):
        rows["scalar-faults"].append({"address": address, "width": 4, "access": access,
                                      "outcome": "memory-fault", "first_invalid": invalid, "reason": reason})
    for width in (1, 2, 4, 8):
        for offset in (0, 1):
            address = ENTRY_RSP + 8 + offset
            rows["exact-width"].append({"address": address, "width": width, "input": VALUE,
                                        "value": VALUE & ((1 << (width * 8)) - 1),
                                        "retained": managed_window([(address, width, VALUE)])})
    for value in (0, VALUE):
        for address in (ENTRY_RSP + 8, 1, ENTRY_RSP, ENTRY_RSP + 24):
            writes = [(ENTRY_RSP + 8, 8, value)]
            succeeds = address == ENTRY_RSP + 8
            if succeeds:
                writes.append((ENTRY_RSP + 16, 8, value))
            rows["prior-store"].append({"address": address, "input": value, "width": 8,
                                        "outcome": "returned" if succeeds else "memory-fault",
                                        "reason": None if succeeds else "unmapped" if address == 1 else "stack",
                                        "retained": managed_window(writes), "subsequent_store": succeeds,
                                        "fault_destination_and_arithmetic_flags": "unavailable"})
    pattern = 0x123456789abcdef0
    for backwards, start, committed in ((False, ENTRY_RSP - 8, [ENTRY_RSP - 8]),
                                       (True, ENTRY_RSP + 16, [ENTRY_RSP + 16, ENTRY_RSP + 8])):
        rows["rep-progress"].append({"start": start, "count": 3, "backwards": backwards,
                                     "outcome": "memory-fault", "first_invalid": ENTRY_RSP, "reason": "stack",
                                     "remaining": 3 - len(committed), "pending_address": ENTRY_RSP,
                                     "retained": managed_window([(address, 8, pattern) for address in committed]),
                                     "retry": "unavailable"})
        rows["rep-progress"].append({"start": 1, "count": 0, "backwards": backwards,
                                     "outcome": "returned", "value": pattern, "events": 0,
                                     "retained": managed_window([])})
    for address, outcome, value, invalid in ((mutable - 4, "returned", 0, None),
                                           (mutable, "returned", int.from_bytes(mutable_bytes[:4], "little"), None),
                                           (mutable - 2, "unsupported", None, None),
                                           (mutable + mutable_size - 2, "memory-fault", None, mutable + mutable_size)):
        rows["crossing-rejection"].append({"address": address, "width": 4, "access": "read", "outcome": outcome,
                                           "value": value, "first_invalid": invalid,
                                           "reason": "unmapped" if invalid is not None else None})
    rows["crossing-rejection"].append({"address": mutable - 2, "width": 4, "access": "write", "outcome": "unsupported",
                                       "positive_crossing_store_semantics": False})
    return {"model": "specified-forge-managed-contract; independent byte/effect formulas",
            "windows_or_unicorn_exception_equivalence": False, "families": rows}


def mutated_code(code, body):
    start = code.entry - code.address
    replacement = bytes.fromhex(body)
    return ReferenceCode(code.address, code.contents[:start] + replacement + code.contents[start + len(replacement):],
                         code.memory_size, code.entry)


def mutation_specs():
    original = BODY_HEX["store_then_load"]
    return [("missing-prior-write", original.replace("4889542408", "9090909090"), 1),
            ("incorrect-access-width", original.replace("488b01", "8b0190"), 1),
            ("removed-terminal-fault", original.replace("488b01", "909090"), 1),
            ("incorrect-fault-site", "90" + original, 1),
            ("access-beyond-extent", BODY_HEX["access_w"], ENTRY_RSP + 8)]


def expected_mutation(kind, site):
    if kind == "access-beyond-extent":
        return MemoryObservation("returned", VALUE & 65535, STOP, ENTRY_RSP + 8, ENTRY_RSP + 8,
                                 INITIAL_GPR, 2, expected_window([(ENTRY_RSP + 8, 2, VALUE)]), ())
    writes = [(ENTRY_RSP + 8, 8, VALUE)] if kind != "missing-prior-write" else []
    if kind == "removed-terminal-fault":
        writes.append((ENTRY_RSP + 16, 8, INITIAL_GPR))
        return MemoryObservation("returned", INITIAL_GPR, STOP, ENTRY_RSP + 8, 1, INITIAL_GPR, 2,
                                 expected_window(writes), ())
    fault = MemoryFault("read", "unmapped", 1, 4 if kind == "incorrect-access-width" else 8,
                        site + (6 if kind == "incorrect-fault-site" else 5))
    return MemoryObservation("memory-fault", INITIAL_GPR, fault.instruction, ENTRY_RSP, 1, INITIAL_GPR,
                             2, expected_window(writes), (), fault)


def exactly_equal(left, right):
    """JSON scalar types are part of an observation; True is not integer one."""
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(right, sort_keys=True, allow_nan=False)


def _validate_capture(record):
    """Pure replay of complete outcomes, source bindings and independent formulas.

    Importing or validating this report requires neither Unicorn nor native tools.
    No boolean result in the serialized report can replace the recomputed checks.
    """
    required = {"schema", "reference", "profile", "host", "python", "unicorn_version", "unicorn_core_version",
                "readobj", "sources", "fixtures", "cases", "mutations", "managed_contract_formulas", "costs", "limitations"}
    if not isinstance(record, dict) or set(record) != required:
        raise ValueError("independent memory capture fields differ")
    if (record["schema"] != SCHEMA or record["reference"] != "fresh-unicorn-2.1.4"
            or record["profile"] != PROFILE or record["limitations"] != LIMITATIONS
            or record["unicorn_version"] != "2.1.4" or record["unicorn_core_version"][:2] != [2, 1]):
        raise ValueError("independent memory capture profile differs")
    if any(not isinstance(record[field], str) or not record[field] for field in ("host", "python")):
        raise ValueError("independent reference host identity is missing")
    tool = record["readobj"]
    if (not isinstance(tool, dict) or set(tool) != {"path", "sha256", "size", "version"}
            or not isinstance(tool["path"], str) or not Path(tool["path"]).is_absolute()
            or not isinstance(tool["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", tool["sha256"])
            or type(tool["size"]) is not int or tool["size"] <= 0
            or not isinstance(tool["version"], str) or "LLVM version 23.1.5" not in tool["version"]):
        raise ValueError("independent LLVM reader identity is incomplete or incompatible")
    if record["sources"] != {path: identity(ROOT / path) for path in SOURCE_PATHS}:
        raise ValueError("independent memory observer source changed; reassessment required")
    facts = record["fixtures"]
    if not isinstance(facts, dict) or set(facts) != {"image", "stack"}:
        raise ValueError("independent fixture inventory differs")
    for name, fact in facts.items():
        if set(fact) != {"sha256", "size", "exports", "readobj_stdout", "pe_hex"}:
            raise ValueError("fixture evidence fields differ")
        pe = bytes.fromhex(fact["pe_hex"])
        if len(pe) != fact["size"] or hashlib.sha256(pe).hexdigest() != fact["sha256"]:
            raise ValueError("fixture original bytes do not match their identity")
        if read_exports(fact["readobj_stdout"]) != fact["exports"]:
            raise ValueError("fixture export evidence differs")
        layout = Layout(pe)
        if struct.unpack_from("<H", pe, layout.pe + 4)[0] != 0x8664:
            raise ValueError("fixture is not an x64 PE")
        for entry in (["access_b", "access_w", "access_l", "access_q", "store_then_load"] if name == "stack" else ["load32", "write32"]):
            offset = layout.file_offset(fact["exports"][entry])
            wanted = bytes.fromhex(BODY_HEX[entry])
            if pe[offset:offset + len(wanted)] != wanted:
                raise ValueError("original instruction bytes differ for " + entry)
    literal, size, literal_bytes = fixture_section(facts["image"], ".literal")
    if size != 16 or literal_bytes != bytes.fromhex("123456789abcdef0") + literal.to_bytes(8, "little"):
        raise ValueError("independent literal fixture initialization differs")
    specifications = reference_specs(facts)
    if not isinstance(record["cases"], list) or len(record["cases"]) != len(specifications):
        raise ValueError("independent reference execution matrix incomplete")
    for row, (identifier, image, entry, a, b) in zip(record["cases"], specifications):
        if set(row) != {"id", "image", "entry", "entry_rva", "inputs", "code", "observation"}:
            raise ValueError("independent reference case fields differ")
        if (row["id"], row["image"], row["entry"], row["entry_rva"], row["inputs"]) != (
                identifier, image, entry, facts[image]["exports"][entry], [a, b]):
            raise ValueError("independent reference input/order/attribution differs")
        address, extent, section = fixture_section(facts[image], ".text")
        pe = bytes.fromhex(facts[image]["pe_hex"])
        base, = struct.unpack_from("<Q", pe, Layout(pe).opt + 24)
        code = {"address": address, "entry": base + row["entry_rva"],
                "section_sha256": hashlib.sha256(section).hexdigest()}
        if not exactly_equal(row["code"], code) or not exactly_equal(
                row["observation"], expected_reference(facts, image, entry, a, b).serialized()):
            raise ValueError("independent reference semantic or instruction-binding mismatch: " + identifier)
    mutations = record["mutations"]
    if not isinstance(mutations, list) or len(mutations) != len(mutation_specs()):
        raise ValueError("executed mutation matrix incomplete")
    stack_pe = bytes.fromhex(facts["stack"]["pe_hex"])
    stack_base, = struct.unpack_from("<Q", stack_pe, Layout(stack_pe).opt + 24)
    site = stack_base + facts["stack"]["exports"]["store_then_load"]
    for row, (kind, body, address) in zip(mutations, mutation_specs()):
        if set(row) != {"id", "original_entry", "entry_address", "mutated_body_hex", "inputs", "observation"}:
            raise ValueError("executed mutation evidence fields differ")
        if (row["id"], row["original_entry"], row["entry_address"], row["mutated_body_hex"], row["inputs"]) != (
                kind, "store_then_load", site, body, [address, VALUE]):
            raise ValueError("executed mutation identity differs")
        if not exactly_equal(row["observation"], expected_mutation(kind, site).serialized()):
            raise ValueError("executed mutation outcome differs: " + kind)
    if not exactly_equal(record["managed_contract_formulas"], managed_formulas(facts)):
        raise ValueError("independent managed-contract formula differs")
    if (set(record["costs"]) != {"reference_execution_seconds", "total_seconds"}
            or any(type(value) not in (int, float) or not math.isfinite(value) or value < 0
                   for value in record["costs"].values())):
        raise ValueError("independent reference costs invalid")
    return {"status": "passed", "cases": len(specifications), "executed_mutations": len(mutations),
            "families": {name: {"status": "passed", "formula_cases": len(rows),
                                 "reference": "specified-managed-contract-independent-formula",
                                 "executed_x86_cases": REFERENCE_SCOPE[name][0],
                                 "covered_fields": REFERENCE_SCOPE[name][1],
                                 "excluded_fields": REFERENCE_SCOPE[name][2],
                                 "native_target_execution": False}
                         for name, rows in record["managed_contract_formulas"]["families"].items()},
            "fixtures": {name: {"sha256": fact["sha256"], "exports": fact["exports"]}
                         for name, fact in facts.items()}}


def validate_capture(record):
    """Reject malformed evidence as a validation error without native dependencies."""
    try:
        return _validate_capture(record)
    except (KeyError, TypeError, IndexError, OverflowError, struct.error) as error:
        raise ValueError("malformed independent memory capture: " + str(error)) from error


def capture(fixtures, readobj):
    """Run the complete comparable reference subset before any target dependency.

    This is a supplemental reference report, not an additional qualification
    registry. The existing managed-memory owner decides applicable claim scope.
    """
    import unicorn as uc

    fixtures, readobj = Path(fixtures), Path(readobj)
    started = time.perf_counter()
    facts = {name: fixture_facts(fixtures / (name + ".exe"), readobj) for name in ("stack", "image")}
    cases = []
    execution_seconds = 0.0

    def observe(image, entry, identifier, a, b, regions=()):
        nonlocal execution_seconds
        code = ReferenceCode.from_image(fixtures / (image + ".exe"), facts[image]["exports"][entry])
        before = time.perf_counter()
        outcome = execute(code, a, b, regions=regions)
        execution_seconds += time.perf_counter() - before
        cases.append({"id": identifier, "image": image, "entry": entry,
                      "entry_rva": facts[image]["exports"][entry], "inputs": [a, b],
                      "code": {"address": code.address, "entry": code.entry,
                               "section_sha256": hashlib.sha256(code.contents).hexdigest()},
                      "observation": outcome.serialized()})
        return code, outcome

    for width, suffix in ((1, "b"), (2, "w"), (4, "l"), (8, "q")):
        for offset in (0, 1):
            address = ENTRY_RSP + 8 + offset
            _, outcome = observe("stack", "access_" + suffix, f"exact-width-{width}-{offset}", address, VALUE)
            check_exact_width(outcome, address, width, VALUE)
    for value in (0, VALUE):
        for succeeds, address in ((True, ENTRY_RSP + 8), (False, 1)):
            code, outcome = observe("stack", "store_then_load", f"prior-store-{value}-{address}", address, value)
            start = code.entry - code.address
            expected = bytes.fromhex("48 89 54 24 08 48 8b 01 48 89 44 24 10 c3")
            if code.contents[start:start + len(expected)] != expected:
                raise ValueError("original store/load/sentinel instruction identity changed")
            check_prior_store(outcome, value, load_site=code.entry + 5, succeeds=succeeds)

    image = fixtures / "image.exe"
    data = image.read_bytes()
    layout = Layout(data)
    base, = struct.unpack_from("<Q", data, layout.opt + 24)
    selected = [row for row in layout.sections
                if data[layout.section_header(row[1]):layout.section_header(row[1]) + 8].rstrip(b"\0") == b".literal"]
    if len(selected) != 1:
        raise ValueError("reference fixture must have exactly one literal section")
    size, rva, raw_size, offset = selected[0]
    if size != 16 or raw_size < size:
        raise ValueError("literal fixture extent changed")
    region = DataRegion(base + rva, data[offset:offset + size])
    for label, relative in (("first", 0), ("second", 4), ("last-permitted", size - 4)):
        _, outcome = observe("image", "load32", "scalar-" + label, region.address + relative, 0, (region,))
        expected = int.from_bytes(region.contents[relative:relative + 4], "little")
        if (outcome.outcome != "returned" or outcome.fault is not None or outcome.result != expected
                or outcome.data_regions != (region.contents,)):
            raise AssertionError("independent scalar little-endian read differs")
    code, outcome = observe("image", "load32", "scalar-unmapped", 1, 0, (region,))
    if (outcome.fault != MemoryFault("read", "unmapped", 1, 4, code.entry)
            or outcome.result != INITIAL_GPR or outcome.stack_window != expected_window()):
        raise AssertionError("independent scalar fault identity or preserved state differs")
    code, outcome = observe("image", "write32", "scalar-readonly", region.address, VALUE, (region,))
    if (outcome.outcome != "memory-fault" or outcome.fault is None
            or (outcome.fault.access, outcome.fault.reason, outcome.fault.address, outcome.fault.size)
            != ("write", "permission", region.address, 4)
            or outcome.data_regions != (region.contents,)):
        raise AssertionError("independent readonly store or preserved bytes differ")

    version = subprocess.run([str(readobj), "--version"], check=True, capture_output=True, text=True, timeout=30)
    code = ReferenceCode.from_image(fixtures / "stack.exe", facts["stack"]["exports"]["store_then_load"])
    mutations = []
    for kind, body, address in mutation_specs():
        before = time.perf_counter()
        observed = execute(mutated_code(code, body), address, VALUE)
        execution_seconds += time.perf_counter() - before
        mutations.append({"id": kind, "original_entry": "store_then_load", "entry_address": code.entry,
                          "mutated_body_hex": body, "inputs": [address, VALUE],
                          "observation": observed.serialized()})
    report = {"schema": SCHEMA, "reference": "fresh-unicorn-2.1.4", "profile": PROFILE,
            "host": platform.platform(), "python": platform.python_version(),
            "unicorn_version": uc.__version__, "unicorn_core_version": list(uc.uc_version()),
            "readobj": {"path": str(readobj.resolve()), **identity(readobj), "version": version.stdout},
            "sources": {path: identity(ROOT / path) for path in SOURCE_PATHS}, "fixtures": facts,
            "cases": cases, "mutations": mutations, "managed_contract_formulas": managed_formulas(facts),
            "costs": {"reference_execution_seconds": execution_seconds,
                                       "total_seconds": time.perf_counter() - started},
            "limitations": LIMITATIONS}
    validate_capture(report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--readobj", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    report = capture(arguments.fixtures, arguments.readobj)
    arguments.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"cases": len(report["cases"]), "output": str(arguments.output),
                      "bytes": arguments.output.stat().st_size, "costs": report["costs"]}))
