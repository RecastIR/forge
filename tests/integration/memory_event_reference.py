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
LEGACY_SCHEMA = "forge-cpu3e-independent-memory-reference-v1"
PRE_MEMORY_SCHEMA = "forge-cpu3e-independent-memory-reference-v2"
SCHEMA = "forge-cpu3e-independent-memory-reference-v3"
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
MEMORY_FORMS = ("and32mi", "cmp32mr", "cmp32mi", "cmp64mi32", "or32rm")
# Bodies are checked against actual linked bytes before any reference execution.
BODY_HEX.update({
    "memory_and32mi": "488954240889d08121ffff00008b0148895424104839d2c3",
    "memory_cmp32mr": "488954240889d039110f92c00fb6c048895424104839d2c3",
    "memory_cmp32mi": "488954240889d08139f0ff00000f92c00fb6c048895424104839d2c3",
    "memory_cmp64mi32": "488954240889d0488139af1500000f92c00fb6c048895424104839d2c3",
    "memory_or32rm": "488954240889d00b0148895424104839d2c3",
})
SOURCE_PATHS = ("tests/integration/memory_event_reference.py",
                "tests/integration/test_memory_event_reference.py",
                "tests/integration/unicorn_reference.py", "tests/integration/pe_layout.py",
                "tests/fixtures/provider_pair.py", "tests/fixtures/image.s", "tests/fixtures/stack.s")
LEGACY_SOURCE_PATHS = SOURCE_PATHS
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

for _form in MEMORY_FORMS:
    REFERENCE_SCOPE["memory-" + _form] = (
        2 if _form == "and32mi" else 3,
        ["exact stack and image byte effects", "contract read/modify permissions", "contract faults and retirement"],
        ["fault-time target registers/flags", "Windows exceptions", "positive crossing semantics"])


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


class MemoryReferenceFailure(ReferenceFailure):
    """A started emulator attempt retains its copied state even without completion."""

    def __init__(self, outcome, message, observation, *, error_code=None, events=(), timed_out=False):
        super().__init__(outcome, message, observation.rip, observation.rsp)
        self.observation = observation
        self.evidence = {"kind": outcome, "message": message, "error_code": error_code,
                         "events": [list(event) for event in events], "timed_out": timed_out}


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
        observed = MemoryObservation(
            "incomplete", vm.reg_read(x86.UC_X86_REG_RAX), rip, rsp,
            vm.reg_read(x86.UC_X86_REG_RCX), vm.reg_read(x86.UC_X86_REG_RDI),
            vm.reg_read(x86.UC_X86_REG_EFLAGS), bytes(vm.mem_read(WINDOW_START, 32)),
            tuple(bytes(vm.mem_read(region.address, len(region.contents))) for region in regions))

        def unsuccessful(kind, message, *, timed_out=False):
            raise MemoryReferenceFailure(kind, message, observed,
                                         error_code=failure.errno if failure is not None else None,
                                         events=events, timed_out=timed_out)

        if vm.query(uc.UC_QUERY_TIMEOUT):
            unsuccessful("timeout", "one-second execution deadline exceeded", timed_out=True)
        fault = None
        if failure is not None:
            if len(events) != 1 or events[0][0] not in fault_kinds:
                unsuccessful("execution-failure", str(failure))
            access, address, size, site = events[0]
            error_code, kind, reason = fault_kinds[access]
            if failure.errno != error_code or site != rip or size not in (1, 2, 4, 8):
                unsuccessful("inconsistent-memory-event", str(failure))
            fault = MemoryFault(kind, reason, address, size, site)
        elif events:
            unsuccessful("inconsistent-memory-event", "fault hook without UcError")
        elif rip != STOP:
            unsuccessful("instruction-budget-exhausted", str(instruction_limit))
        elif rsp != ENTRY_RSP + 8:
            unsuccessful("completion-failure", "incorrect final stack position")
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


def reference_specs(facts, *, extended=True):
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
    if extended:
        mutable, _, _ = fixture_section(facts["image"], ".mutable")
        for form in MEMORY_FORMS:
            for label, address in (("stack", ENTRY_RSP + 8), ("image", mutable), ("readonly", literal)):
                if form != "and32mi" or label != "readonly":
                    rows.append(("memory-" + form + "-" + label, "image", "memory_" + form, address, VALUE))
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
    if entry.startswith("memory_"):
        return expected_memory_operand(facts, entry[7:], a, b)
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


def expected_memory_operand(facts, form, address, seed):
    """Independent x86 success effects; the final CMP defines all flags for this observer."""
    literal, _, literal_bytes = fixture_section(facts["image"], ".literal")
    mutable, _, mutable_bytes = fixture_section(facts["image"], ".mutable")
    width = 8 if form == "cmp64mi32" else 4
    source = seed.to_bytes(8, "little") if address == ENTRY_RSP + 8 else (
        literal_bytes if address == literal else mutable_bytes)
    value = int.from_bytes(source[:width], "little")
    writes = [(ENTRY_RSP + 8, 8, seed), (ENTRY_RSP + 16, 8, seed)]
    if form == "and32mi":
        result = value & 65535
        if address == ENTRY_RSP + 8:
            writes.append((address, 4, result))
        else:
            mutable_bytes = result.to_bytes(4, "little") + mutable_bytes[4:]
    elif form == "or32rm":
        result = (value | seed) % (1 << 32)
    else:
        immediate = {"cmp32mr": seed % (1 << 32), "cmp32mi": 65520, "cmp64mi32": 5551}[form]
        result = int(value < immediate)
    return MemoryObservation("returned", result, STOP, ENTRY_RSP + 8, address, INITIAL_GPR, 0x46,
                             expected_window(writes), (literal_bytes, mutable_bytes))


def memory_operand_formulas(facts):
    """Forge policy formulas, independent of the target case/output formatter."""
    literal, size, _ = fixture_section(facts["image"], ".literal")
    mutable, mutable_size, _ = fixture_section(facts["image"], ".mutable")
    rows = {}
    for form in MEMORY_FORMS:
        width = 8 if form == "cmp64mi32" else 4
        access = "read-modify-write" if form == "and32mi" else "read"
        end = mutable + mutable_size if form == "and32mi" else literal + size
        retained = managed_window([(ENTRY_RSP + 8, 8, VALUE)])
        cases = []
        for address in (ENTRY_RSP + 8, mutable, literal):
            denied = form == "and32mi" and address == literal
            success = None if denied else expected_memory_operand(facts, form, address, VALUE)
            writes = [(ENTRY_RSP + 8, 8, VALUE)]
            if not denied:
                writes.append((ENTRY_RSP + 16, 8, VALUE))
                if form == "and32mi" and address == ENTRY_RSP + 8:
                    writes.append((address, 4, VALUE & 65535))
            cases.append({"address": address, "outcome": "memory-fault" if denied else "returned",
                          "value": None if denied else success.result, "width": width, "access": access,
                          "reason": "permission" if denied else None, "retained": managed_window(writes),
                          "subsequent_store": not denied})
        for address, invalid, reason in ((1, 1, "unmapped"), (MASK64, MASK64, "overflow"),
                (ENTRY_RSP, ENTRY_RSP, "stack"), (ENTRY_RSP + 24, ENTRY_RSP + 24, "stack"),
                (ENTRY_RSP + 17 - width, ENTRY_RSP + 16, "stack"),
                (end - 1, end, "unmapped"), (STACK_BASE + PAGE - 1, STACK_BASE + PAGE - 1, "stack")):
            cases.append({"address": address, "first_invalid": invalid, "width": width, "access": access,
                          "outcome": "memory-fault", "reason": reason, "retained": retained,
                          "subsequent_store": False, "fault_registers_and_flags": "unavailable"})
        cases.append({"address": mutable - 2, "width": width, "access": access,
                      "outcome": "unsupported", "positive_crossing_semantics": False})
        rows["memory-" + form] = cases
    return rows


def managed_formulas(facts, *, extended=True):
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
    if extended:
        rows.update(memory_operand_formulas(facts))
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


def _validate_capture_v1(record, expected_sources=None):
    """Pure replay of complete outcomes, source bindings and independent formulas.

    Importing or validating this report requires neither Unicorn nor native tools.
    No boolean result in the serialized report can replace the recomputed checks.
    """
    required = {"schema", "reference", "profile", "host", "python", "unicorn_version", "unicorn_core_version",
                "readobj", "sources", "fixtures", "cases", "mutations", "managed_contract_formulas", "costs", "limitations"}
    if not isinstance(record, dict) or set(record) != required:
        raise ValueError("independent memory capture fields differ")
    if (record["schema"] != LEGACY_SCHEMA or record["reference"] != "fresh-unicorn-2.1.4"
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
    sources = expected_sources if expected_sources is not None else {path: identity(ROOT / path) for path in LEGACY_SOURCE_PATHS}
    if set(sources) != set(LEGACY_SOURCE_PATHS) or not exactly_equal(record["sources"], sources):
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
    specifications = reference_specs(facts, extended=False)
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
    if not exactly_equal(record["managed_contract_formulas"], managed_formulas(facts, extended=False)):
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


TESTING_CONTROL = "prior-store-missing-prior-write"
ROW_STATUSES = {"completed", "semantic-mismatch", "execution-failure", "unavailable", "timeout", "not-attempted"}


def _case_ids(extended=True):
    return ([f"exact-width-{width}-{offset}" for width in (1, 2, 4, 8) for offset in (0, 1)]
            + [f"prior-store-{value}-{address}" for value in (0, VALUE) for address in (ENTRY_RSP + 8, 1)]
            + ["scalar-first", "scalar-second", "scalar-last-permitted", "scalar-unmapped", "scalar-readonly"]
            + ["memory-" + form + "-" + label for form in MEMORY_FORMS
               for label in ("stack", "image", "readonly") if extended and (form != "and32mi" or label != "readonly")])


def _pending(identifier):
    return {"id": identifier, "definition": None, "status": "not-attempted", "stage": "preparation",
            "reason": "capture did not reach this case", "observation": None, "failure": None}


def _code(facts, image, entry):
    address, extent, section = fixture_section(facts[image], ".text")
    data = bytes.fromhex(facts[image]["pe_hex"])
    base, = struct.unpack_from("<Q", data, Layout(data).opt + 24)
    return ReferenceCode(address, section, extent, base + facts[image]["exports"][entry])


def _prepared_rows(facts, testing_control, extended=True):
    """Bind every actual execution to retained original bytes or a declared control."""
    literal, _, contents = fixture_section(facts["image"], ".literal")
    region = DataRegion(literal, contents)
    mutable, _, mutable_contents = fixture_section(facts["image"], ".mutable")
    mutable_region = DataRegion(mutable, mutable_contents, True)
    cases, mutations = [], []
    controlled = f"prior-store-{VALUE}-1"
    for identifier, image, entry, a, b in reference_specs(facts, extended=extended):
        code = _code(facts, image, entry)
        if testing_control == TESTING_CONTROL and identifier == controlled:
            code = mutated_code(code, mutation_specs()[0][1])
        definition = {"image": image, "entry": entry, "entry_rva": facts[image]["exports"][entry],
                      "inputs": [a, b], "code": {"address": code.address, "entry": code.entry,
                                               "section_sha256": hashlib.sha256(code.contents).hexdigest()}}
        regions = (region, mutable_region) if entry.startswith("memory_") else (region,) if image == "image" else ()
        cases.append((identifier, definition, code, regions,
                      expected_reference(facts, image, entry, a, b).serialized()))
    original = _code(facts, "stack", "store_then_load")
    for kind, body, address in mutation_specs():
        definition = {"original_entry": "store_then_load", "entry_address": original.entry,
                      "mutated_body_hex": body, "inputs": [address, VALUE]}
        mutations.append((kind, definition, mutated_code(original, body), (),
                          expected_mutation(kind, original.entry).serialized()))
    return cases, mutations


def _aggregate(record):
    states = [record["preparation"]["status"], *(row["status"] for row in record["cases"] + record["mutations"])]
    if any(state in {"semantic-mismatch", "execution-failure", "timeout"} for state in states):
        return "failed"
    if "unavailable" in states:
        return "unavailable"
    if "not-attempted" in states or not record["collection_complete"]:
        return "missing"
    return "passed"


def _validate_sources(record, expected_sources):
    sources = expected_sources if expected_sources is not None else {path: identity(ROOT / path) for path in SOURCE_PATHS}
    if not isinstance(sources, dict) or set(sources) != set(SOURCE_PATHS):
        raise ValueError("independent memory source applicability scope is incomplete")
    for item in sources.values():
        if (not isinstance(item, dict) or set(item) != {"sha256", "size"}
                or not isinstance(item["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])
                or type(item["size"]) is not int or item["size"] < 0):
            raise ValueError("invalid applicable reference source identity")
    if not exactly_equal(record["sources"], sources) or not exactly_equal(record["sources_after"], sources):
        raise ValueError("independent memory observer source changed; reassessment required")


def _validate_fixtures(record, partial):
    tool = record["readobj"]
    if tool is None:
        if not partial or record["fixtures"]:
            raise ValueError("independent LLVM reader is missing")
    elif (not isinstance(tool, dict) or set(tool) != {"path", "sha256", "size", "version"}
          or not isinstance(tool["path"], str) or not Path(tool["path"]).is_absolute()
          or not isinstance(tool["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", tool["sha256"])
          or type(tool["size"]) is not int or tool["size"] <= 0
          or not isinstance(tool["version"], str) or not tool["version"]
          or (not partial and "LLVM version 23.1.5" not in tool["version"])):
        raise ValueError("independent LLVM reader identity is incomplete or incompatible")
    facts = record["fixtures"]
    if (not isinstance(facts, dict) or not set(facts) <= {"image", "stack"}
            or (not partial and set(facts) != {"image", "stack"})):
        raise ValueError("independent fixture inventory differs")
    for name, fact in facts.items():
        if not isinstance(fact, dict) or set(fact) != {"sha256", "size", "exports", "readobj_stdout", "pe_hex"}:
            raise ValueError("fixture evidence fields differ")
        data = bytes.fromhex(fact["pe_hex"])
        if (type(fact["size"]) is not int or len(data) != fact["size"]
                or hashlib.sha256(data).hexdigest() != fact["sha256"]
                or read_exports(fact["readobj_stdout"]) != fact["exports"]):
            raise ValueError("fixture original bytes or export evidence differ")
        layout = Layout(data)
        if struct.unpack_from("<H", data, layout.pe + 4)[0] != 0x8664:
            raise ValueError("fixture is not an x64 PE")
        entries = ["access_b", "access_w", "access_l", "access_q", "store_then_load"] if name == "stack" else ["load32", "write32", *("memory_" + form for form in MEMORY_FORMS if record["schema"] == SCHEMA)]
        for entry in entries:
            offset, wanted = layout.file_offset(fact["exports"][entry]), bytes.fromhex(BODY_HEX[entry])
            if data[offset:offset + len(wanted)] != wanted:
                raise ValueError("original instruction bytes differ for " + entry)
    if "image" in facts:
        literal, size, contents = fixture_section(facts["image"], ".literal")
        if size != 16 or contents != bytes.fromhex("123456789abcdef0") + literal.to_bytes(8, "little"):
            raise ValueError("independent literal fixture initialization differs")
    return facts


def _validate_observation(row, *, incomplete=False, regions=()):
    fields = {"outcome", "result", "rip", "rsp", "rcx", "rdi", "rflags", "stack_window", "data_regions", "fault"}
    if not isinstance(row, dict) or set(row) != fields:
        raise ValueError("reference observation fields are incomplete")
    for key in ("result", "rip", "rsp", "rcx", "rdi", "rflags"):
        if type(row[key]) is not int or not 0 <= row[key] <= MASK64:
            raise ValueError("reference register observation is invalid")
    if (not isinstance(row["stack_window"], str) or len(bytes.fromhex(row["stack_window"])) != 32
            or not isinstance(row["data_regions"], list) or len(row["data_regions"]) != len(regions)
            or any(not isinstance(value, str) or len(bytes.fromhex(value)) != len(region.contents)
                   for value, region in zip(row["data_regions"], regions))):
        raise ValueError("reference memory observation extent differs")
    fault = row["fault"]
    if fault is not None:
        if (not isinstance(fault, dict) or set(fault) != {"access", "reason", "address", "size", "instruction"}
                or fault["access"] not in {"read", "write"} or fault["reason"] not in {"unmapped", "permission"}
                or type(fault["size"]) is not int or fault["size"] not in (1, 2, 4, 8)
                or any(type(fault[key]) is not int or not 0 <= fault[key] <= MASK64 for key in ("address", "instruction"))):
            raise ValueError("reference fault identity is invalid")
    if incomplete:
        if row["outcome"] != "incomplete" or fault is not None:
            raise ValueError("unfinished execution claims a completed architectural outcome")
    elif not ((row["outcome"] == "returned" and fault is None)
              or (row["outcome"] == "memory-fault" and fault is not None)):
        raise ValueError("reference terminal outcome is invalid")


def _exception(error, *, started):
    detail = {"kind": "exception", "type": type(error).__name__, "message": str(error) or type(error).__name__,
              "started": started, "details": {}}
    if isinstance(error, MemoryReferenceFailure):
        detail.update(kind="emulator", details=error.evidence)
    elif isinstance(error, subprocess.TimeoutExpired):
        detail.update(kind="subprocess-timeout", details={"command": [str(arg) for arg in error.cmd],
                      "timeout": error.timeout, "stdout": _text(error.stdout), "stderr": _text(error.stderr)})
    elif isinstance(error, subprocess.CalledProcessError):
        detail.update(kind="subprocess-failure", details={"command": [str(arg) for arg in error.cmd],
                      "returncode": error.returncode, "stdout": _text(error.stdout), "stderr": _text(error.stderr)})
    elif isinstance(error, ModuleNotFoundError):
        detail.update(kind="missing-module", details={"module": error.name})
    elif isinstance(error, OSError):
        detail.update(kind="os-error", details={"errno": error.errno, "filename": str(error.filename)})
    return detail


def _text(value):
    return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value or ""


def _failure_status(failure, observation, regions):
    fields = {"kind", "type", "message", "started", "details"}
    if (not isinstance(failure, dict) or set(failure) != fields
            or any(not isinstance(failure[key], str) or not failure[key] for key in ("kind", "type", "message"))
            or type(failure["started"]) is not bool or not isinstance(failure["details"], dict)):
        raise ValueError("unsuccessful reference outcome has no actual failure information")
    kind, details = failure["kind"], failure["details"]
    if kind == "emulator":
        if (not failure["started"] or set(details) != {"kind", "message", "error_code", "events", "timed_out"}
                or type(details["timed_out"]) is not bool or not isinstance(details["message"], str)
                or not isinstance(details["events"], list)
                or (details["error_code"] is not None and type(details["error_code"]) is not int)):
            raise ValueError("reference emulator failure evidence differs")
        _validate_observation(observation, incomplete=True, regions=regions)
        for event in details["events"]:
            if (not isinstance(event, list) or len(event) != 4
                    or any(type(value) is not int or value < 0 for value in event)):
                raise ValueError("reference failure event is malformed")
        label = details["kind"]
        if label == "timeout":
            if not details["timed_out"]:
                raise ValueError("reference timeout contradicts actual timeout query")
            return "timeout"
        if details["timed_out"]:
            raise ValueError("reference timeout was relabeled as another failure")
        code, events = details["error_code"], details["events"]
        # Constants belong to the pinned Unicorn 2.1.4 invalid-memory interface.
        fault_errors = {19: 6, 20: 7, 22: 12, 23: 13}
        valid_fault = (len(events) == 1 and events[0][0] in fault_errors
                       and code == fault_errors[events[0][0]] and events[0][3] == observation["rip"]
                       and events[0][2] in (1, 2, 4, 8))
        valid = (
            (label == "execution-failure" and code is not None and
             (len(events) != 1 or events[0][0] not in fault_errors))
            or (label == "inconsistent-memory-event" and not valid_fault and
                ((code is not None and bool(events)) or (code is None and bool(events))))
            or (label == "instruction-budget-exhausted" and code is None and not events and observation["rip"] != STOP)
            or (label == "completion-failure" and code is None and not events and
                observation["rip"] == STOP and observation["rsp"] != ENTRY_RSP + 8)
            or (label == "interrupted" and code is None))
        if not valid:
            raise ValueError("reference execution failure contradicts its actual boundary")
        return "execution-failure"
    if observation is not None:
        raise ValueError("non-emulator failure includes an unsupported state observation")
    if kind in {"subprocess-failure", "subprocess-timeout"}:
        common = {"command", "stdout", "stderr"}
        extra = "returncode" if kind == "subprocess-failure" else "timeout"
        if (set(details) != common | {extra} or not isinstance(details["command"], list) or not details["command"]
                or any(type(arg) is not str or not arg for arg in details["command"])
                or any(type(details[key]) is not str for key in ("stdout", "stderr"))):
            raise ValueError("reference reader failure lost command evidence")
        if kind == "subprocess-timeout":
            if type(details["timeout"]) not in (int, float) or not 0 < details["timeout"] <= 30:
                raise ValueError("reference reader timeout is invalid")
            return "timeout"
        if type(details["returncode"]) is not int or details["returncode"] == 0:
            raise ValueError("reference reader failure has a successful exit status")
        return "execution-failure"
    if kind == "missing-module":
        if set(details) != {"module"} or not isinstance(details["module"], str) or not details["module"]:
            raise ValueError("reference unavailable module is not identified")
        return "execution-failure" if failure["started"] else "unavailable"
    if kind == "os-error":
        # Python OS failures may carry a diagnostic without a numeric errno
        # (for example a native backend's dynamic-library loading failure).
        # Keep that absence explicit instead of losing the original attempt.
        if (set(details) != {"errno", "filename"}
                or (details["errno"] is not None and type(details["errno"]) is not int)
                or not isinstance(details["filename"], str)):
            raise ValueError("reference OS failure is not identified")
        return "execution-failure" if failure["started"] else "unavailable"
    if kind == "incompatible-version":
        if failure["started"] or set(details) != {"actual"} or details["actual"] == "2.1.4":
            raise ValueError("reference unavailable version contradicts its identity")
        return "unavailable"
    if kind == "incompatible-reader":
        if (failure["started"] or set(details) != {"actual"} or not isinstance(details["actual"], str)
                or "LLVM version 23.1.5" in details["actual"]):
            raise ValueError("reference unavailable reader contradicts its identity")
        return "unavailable"
    if kind != "exception" or details:
        raise ValueError("unknown reference failure category")
    return "execution-failure"


def _validate_capture_v2(record, expected_sources):
    extended = record["schema"] == SCHEMA
    required = {"schema", "reference", "profile", "host", "python", "unicorn_version", "unicorn_core_version",
                "readobj", "sources", "sources_after", "fixtures", "cases", "mutations", "managed_contract_formulas",
                "costs", "limitations", "preparation", "collection_complete", "status", "testing_control", "interruption"}
    if not isinstance(record, dict) or set(record) != required:
        raise ValueError("independent memory capture fields differ")
    if (record["schema"] not in (PRE_MEMORY_SCHEMA, SCHEMA) or record["reference"] != "fresh-unicorn-2.1.4"
            or not exactly_equal(record["profile"], PROFILE) or record["limitations"] != LIMITATIONS
            or type(record["collection_complete"]) is not bool
            or record["testing_control"] not in (None, TESTING_CONTROL)):
        raise ValueError("independent memory capture profile differs")
    if any(not isinstance(record[key], str) or not record[key] for key in ("host", "python")):
        raise ValueError("independent reference host identity is missing")
    _validate_sources(record, expected_sources)
    preparation = record["preparation"]
    if (not isinstance(preparation, dict) or set(preparation) != {"status", "stage", "failure"}
            or preparation["stage"] not in {"preparation", "reader-version", "fixture-stack", "fixture-image", "unicorn"}
            or preparation["status"] not in {"completed", "execution-failure", "unavailable", "timeout", "not-attempted"}):
        raise ValueError("reference preparation boundary differs")
    prepared = preparation["status"] == "completed"
    if preparation["status"] in {"completed", "not-attempted"}:
        if preparation["failure"] is not None or preparation["stage"] != "preparation":
            raise ValueError("reference preparation contradicts failure evidence")
    elif _failure_status(preparation["failure"], None, ()) != preparation["status"]:
        raise ValueError("reference preparation status contradicts its actual failure")
    facts = _validate_fixtures(record, partial=not prepared)
    ready = set(facts) == {"image", "stack"}
    version, core_version = record["unicorn_version"], record["unicorn_core_version"]
    if ((version is not None and (not isinstance(version, str) or not version))
            or (core_version is not None and (not isinstance(core_version, list) or len(core_version) != 3
                or any(type(value) is not int or value < 0 for value in core_version)))
            or ((version is None) != (core_version is None))):
        raise ValueError("reference emulator identity is malformed")
    if prepared and (record["unicorn_version"] != "2.1.4" or record["unicorn_core_version"][:2] != [2, 1]):
        raise ValueError("completed reference preparation has an incompatible emulator")
    if preparation["status"] == "unavailable":
        failure = preparation["failure"]
        if failure["kind"] == "incompatible-version" and failure["details"]["actual"] != version:
            raise ValueError("unavailable emulator version differs from recorded identity")
        if failure["kind"] == "incompatible-reader" and (
                record["readobj"] is None or failure["details"]["actual"] != record["readobj"]["version"]):
            raise ValueError("unavailable LLVM reader version differs from recorded identity")
    if ready:
        groups = _prepared_rows(facts, record["testing_control"], extended)
        if not exactly_equal(record["managed_contract_formulas"], managed_formulas(facts, extended=extended)):
            raise ValueError("independent managed-contract formula differs")
    else:
        groups = (None, None)
        if record["managed_contract_formulas"] is not None:
            raise ValueError("reference formulas lack their independently bound fixture inputs")
    interrupted = record["interruption"]
    if interrupted is not None:
        if (not isinstance(interrupted, dict) or set(interrupted) != {"type", "message", "stage"}
                or any(not isinstance(value, str) for value in interrupted.values())
                or not interrupted["type"] or not interrupted["stage"] or record["collection_complete"]):
            raise ValueError("reference interruption boundary differs")
    unattempted_seen = False
    outcomes = {}
    for name, identifiers, bindings in zip(("cases", "mutations"),
            (_case_ids(extended), [row[0] for row in mutation_specs()]), groups):
        rows = record[name]
        if not isinstance(rows, list) or [row.get("id") for row in rows] != identifiers:
            raise ValueError("independent reference execution matrix incomplete or reordered")
        for index, row in enumerate(rows):
            if set(row) != {"id", "definition", "status", "stage", "reason", "observation", "failure"}:
                raise ValueError("reference case outcome fields differ")
            if row["status"] not in ROW_STATUSES or not isinstance(row["reason"], str) or not row["reason"]:
                raise ValueError("reference case outcome or reason is missing")
            binding = bindings[index] if bindings is not None else None
            if not exactly_equal(row["definition"], binding[1] if binding else None):
                raise ValueError("independent reference input or executed-code binding differs")
            if row["status"] in {"not-attempted", "unavailable"}:
                unattempted_seen = True
                if row["observation"] is not None or row["failure"] is not None:
                    raise ValueError("unattempted reference case contains fabricated observations")
                if row["status"] == "unavailable" and preparation["status"] != "unavailable":
                    raise ValueError("unavailable case has no unavailable prerequisite")
                if row["stage"] != ("execution" if prepared else "preparation"):
                    raise ValueError("unattempted case stage contradicts preparation")
            else:
                if not prepared or unattempted_seen or binding is None:
                    raise ValueError("reference execution bypasses an unattempted prerequisite or earlier case")
                if row["status"] in {"completed", "semantic-mismatch"}:
                    _validate_observation(row["observation"], regions=binding[3])
                    matches = exactly_equal(row["observation"], binding[4])
                    wanted = "completed" if matches else "semantic-mismatch"
                    if row["status"] != wanted or row["stage"] != "comparison" or row["failure"] is not None:
                        raise ValueError("reference comparison status contradicts actual observations")
                elif (row["stage"] != "execution"
                      or _failure_status(row["failure"], row["observation"], binding[3]) != row["status"]):
                    raise ValueError("reference execution status contradicts actual failure")
            outcomes[row["id"]] = dict(row)
    if record["collection_complete"] and any(row["status"] == "not-attempted" for row in record["cases"] + record["mutations"]) and prepared:
        raise ValueError("completed reference capture contains unattempted cases")
    status = _aggregate(record)
    if record["status"] != status:
        raise ValueError("independent reference aggregate contradicts actual outcomes")
    costs = record["costs"]
    if (not isinstance(costs, dict) or set(costs) != {"reference_execution_seconds", "total_seconds"}
            or any(type(value) not in (int, float) or not math.isfinite(value) or value < 0 for value in costs.values())
            or costs["reference_execution_seconds"] > costs["total_seconds"]):
        raise ValueError("independent reference costs invalid")
    formulas = record["managed_contract_formulas"]
    return {"schema": record["schema"], "status": status, "cases": len(record["cases"]),
            "executed_mutations": sum(row["status"] in {"completed", "semantic-mismatch"} for row in record["mutations"]),
            "testing_control": record["testing_control"], "qualification_eligible": status == "passed" and record["testing_control"] is None,
            "outcomes": outcomes,
            "families": {name: {"status": status, "formula_cases": len(formulas["families"][name]) if formulas else 0,
                                "reference": "specified-managed-contract-independent-formula",
                                "executed_x86_cases": sum(row["status"] in {"completed", "semantic-mismatch"}
                                    for row in record["cases"] if row["id"].startswith(
                                        {"scalar-faults": "scalar-", "exact-width": "exact-width-",
                                         "prior-store": "prior-store-", "rep-progress": "none", "crossing-rejection": "none",
                                         **{"memory-" + form: "memory-" + form + "-" for form in MEMORY_FORMS}}[name])),
                                "required_x86_cases": scope[0], "covered_fields": scope[1], "excluded_fields": scope[2],
                                "native_target_execution": False} for name, scope in REFERENCE_SCOPE.items() if extended or not name.startswith("memory-")},
            "fixtures": {name: {"sha256": fact["sha256"], "exports": fact["exports"]} for name, fact in facts.items()}}


def validate_capture(record, *, expected_sources=None, required_schema=None):
    """Validate evidence without execution; historical callers supply committed sources.

    The managed owner replays v1 with its recorded validator and seven dependencies.
    Fresh hosted evidence explicitly requires SCHEMA; it cannot fall back to v1.
    """
    try:
        schema = record.get("schema") if isinstance(record, dict) else None
        if required_schema is not None and schema != required_schema:
            raise ValueError("independent reference contract does not meet the required schema")
        if schema == LEGACY_SCHEMA:
            return _validate_capture_v1(record, expected_sources)
        if schema in (PRE_MEMORY_SCHEMA, SCHEMA):
            return _validate_capture_v2(record, expected_sources)
        raise ValueError("unsupported independent memory capture schema")
    except (AttributeError, KeyError, TypeError, IndexError, OverflowError, struct.error) as error:
        raise ValueError("malformed independent memory capture: " + str(error)) from error


def capture(fixtures, readobj, *, checkpoint=None, testing_control=None, memory_operands=True, progress=None):
    """Retain every independent outcome, including failures and unattempted suffixes.

    Checkpoints belong to the existing recorder. External interruption publishes
    the retained prefix and propagates; no reference result is borrowed from Forge.
    """
    if testing_control not in (None, TESTING_CONTROL):
        raise ValueError("unknown bounded memory reference testing control")
    fixtures, readobj = Path(fixtures), Path(readobj)
    started = time.perf_counter()
    sources = {path: identity(ROOT / path) for path in SOURCE_PATHS}
    report = {"schema": SCHEMA if memory_operands else PRE_MEMORY_SCHEMA, "reference": "fresh-unicorn-2.1.4", "profile": PROFILE,
              "host": platform.platform(), "python": platform.python_version(),
              "unicorn_version": None, "unicorn_core_version": None, "readobj": None,
              "sources": sources, "sources_after": sources, "fixtures": {},
              "cases": [_pending(name) for name in _case_ids(memory_operands)],
              "mutations": [_pending(row[0]) for row in mutation_specs()],
              "managed_contract_formulas": None, "costs": {"reference_execution_seconds": 0.0, "total_seconds": 0.0},
              "limitations": LIMITATIONS, "preparation": {"status": "not-attempted", "stage": "preparation", "failure": None},
              "collection_complete": False, "status": "missing", "testing_control": testing_control, "interruption": None}
    phase = "preparation"

    def publish():
        report["costs"]["total_seconds"] = time.perf_counter() - started
        report["sources_after"] = {path: identity(ROOT / path) for path in SOURCE_PATHS}
        report["status"] = _aggregate(report)
        if checkpoint is not None:
            checkpoint(json.loads(json.dumps(report)))

    def observe(row, binding):
        nonlocal phase
        identifier, _, code, regions, expected = binding
        phase = identifier
        before = time.perf_counter()
        try:
            observed = execute(code, *row["definition"]["inputs"], regions=regions)
            row["observation"] = observed.serialized()
            matches = exactly_equal(row["observation"], expected)
            row.update(status="completed" if matches else "semantic-mismatch", stage="comparison",
                       reason="actual observation matches the independent expectation" if matches else
                              "actual observation contradicts the independent expectation")
        except BaseException as error:
            if not isinstance(error, Exception):
                row.update(status="execution-failure", stage="execution", reason="reference attempt was interrupted",
                           failure=_exception(error, started=True))
                raise
            row["failure"] = _exception(error, started=True)
            row["observation"] = error.observation.serialized() if isinstance(error, MemoryReferenceFailure) else None
            row.update(status=_failure_status(row["failure"], row["observation"], regions),
                       stage="execution", reason=row["failure"]["message"])
        finally:
            report["costs"]["reference_execution_seconds"] += time.perf_counter() - before
            publish()

    try:
        publish()
        try:
            phase = "reader-version"
            version = subprocess.run([str(readobj), "--version"], check=True, capture_output=True, text=True, timeout=30)
            report["readobj"] = {"path": str(readobj.resolve()), **identity(readobj), "version": version.stdout}
            if "LLVM version 23.1.5" not in version.stdout:
                raise ValueError("memory reference requires LLVM reader 23.1.5")
            for name in ("stack", "image"):
                phase = "fixture-" + name
                (fixtures / (name + ".exe")).read_bytes()
                report["fixtures"][name] = fixture_facts(fixtures / (name + ".exe"), readobj)
            _validate_fixtures(report, partial=False)
            groups = _prepared_rows(report["fixtures"], testing_control, memory_operands)
            report["managed_contract_formulas"] = managed_formulas(report["fixtures"], extended=memory_operands)
            for name, bindings in zip(("cases", "mutations"), groups):
                for row, binding in zip(report[name], bindings):
                    row["definition"] = binding[1]
            phase = "unicorn"
            import unicorn as uc
            report["unicorn_version"], report["unicorn_core_version"] = uc.__version__, list(uc.uc_version())
            if uc.__version__ != "2.1.4":
                report["preparation"] = {"status": "unavailable", "stage": phase,
                    "failure": {"kind": "incompatible-version", "type": "ValueError",
                                "message": "memory reference requires pinned Unicorn 2.1.4", "started": False,
                                "details": {"actual": uc.__version__}}}
            else:
                report["preparation"] = {"status": "completed", "stage": "preparation", "failure": None}
                for row in report["cases"] + report["mutations"]:
                    row["stage"] = "execution"
        except Exception as error:
            failure = _exception(error, started=False)
            if phase == "reader-version" and report["readobj"] is not None and "LLVM version 23.1.5" not in report["readobj"]["version"]:
                failure.update(kind="incompatible-reader", details={"actual": report["readobj"]["version"]})
            report["preparation"] = {"status": _failure_status(failure, None, ()), "stage": phase, "failure": failure}
        if report["preparation"]["status"] != "completed":
            for row in report["cases"] + report["mutations"]:
                row.update(status="unavailable" if report["preparation"]["status"] == "unavailable" else "not-attempted",
                           stage="preparation", reason="required reference preparation did not complete")
        else:
            publish()
            for name, bindings in zip(("cases", "mutations"), groups):
                for row, binding in zip(report[name], bindings):
                    if progress is not None:
                        progress(name, row["id"])
                    observe(row, binding)
        report["collection_complete"] = True
    except BaseException as error:
        report["interruption"] = {"type": type(error).__name__, "message": str(error), "stage": phase}
        publish()
        raise
    publish()
    validate_capture(report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--readobj", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--testing-control", choices=(TESTING_CONTROL,))
    arguments = parser.parse_args()

    def save(report):
        arguments.output.write_text(json.dumps(report, indent=2) + "\n")

    report = capture(arguments.fixtures, arguments.readobj, checkpoint=save, testing_control=arguments.testing_control)
    print(json.dumps({"status": report["status"], "cases": len(report["cases"]), "output": str(arguments.output),
                      "bytes": arguments.output.stat().st_size, "costs": report["costs"]}))
    sys.exit(0 if report["status"] == "passed" and report["testing_control"] is None else 1)
