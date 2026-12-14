"""Validate the schema-v1 execution failure from one forge lift invocation."""
import json
from dataclasses import dataclass
from pathlib import Path
import re
import struct
import subprocess
import sys

from build import iat_call_slot, register_call_encoding
from caller_tables import CallerTables, direct_tail_slot, recovery_contract
from manifests import SUITE, field, unique_keys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integration"))
from pe_layout import Layout
sys.path.pop(0)


INSTRUCTION_FAILURES = {"LIFT_IMAGE_MEMORY", "LIFT_UNSUPPORTED_INSTRUCTION", "LIFT_UNSUPPORTED_REGISTER", "LIFT_UNSUPPORTED_PREFIX",
                        "LIFT_UNSUPPORTED_CONTROL_FLOW", "LIFT_UNDEFINED_REGISTER", "LIFT_UNDEFINED_FLAG"}
INVALID_TARGETS = {"LIFT_INVALID_CALL_TARGET", "LIFT_INVALID_BRANCH_TARGET"}
IMPORT_FIELDS = ("iat_slot_rva", "import_descriptor_rva", "import_ownership_reason", "import_dll", "import_symbol")
FAILURE_KINDS = {
    ("input", "io"): {"INPUT_OPEN", "INPUT_READ"},
    ("input", "internal"): {"INPUT_INTERNAL"},
    ("pe", "invalid_input"): {"INVALID_PE"},
    ("pe", "unsupported"): {"UNSUPPORTED_ARCHITECTURE"},
    ("pe", "internal"): {"PE_INTERNAL"},
    ("analysis", "internal"): {"ANALYSIS_INTERNAL"},
    ("target", "invalid_input"): {"GUEST_CONFIGURATION_INVALID", "NATIVE_TARGET_INVALID"},
    ("target", "unsupported"): {"NATIVE_TARGET_UNSUPPORTED", "NATIVE_ABI_INCOMPATIBLE"},
    ("entry", "invalid_input"): {"ENTRY_INVALID_START", "ENTRY_UNMAPPED_CODE"},
    ("entry", "unsupported"): {"ENTRY_DLL", "ENTRY_UNWIND_VERSION", "ENTRY_CHAINED_FRAGMENT",
                               "ENTRY_RELOCATION_OVERLAP", "ENTRY_WRITABLE_CODE"},
    ("entry", "internal"): {"ENTRY_INTERNAL"},
    ("lifting", "invalid_input"): {"LIFT_INVALID_ENCODING", *INVALID_TARGETS},
    ("lifting", "unsupported"): {"LIFT_FUNCTION_SIZE", *INSTRUCTION_FAILURES},
    ("lifting", "internal"): {"LIFT_BACKEND_SETUP", "LIFTING_INTERNAL"},
    ("verification", "internal"): {"IR_VERIFICATION_FAILED", "VERIFICATION_INTERNAL"},
    ("publication", "io"): {"OUTPUT_CREATE", "OUTPUT_DESCRIPTOR", "OUTPUT_WRITE", "OUTPUT_CLOSE",
                            "OUTPUT_REPLACE"},
    ("publication", "internal"): {"PUBLICATION_INTERNAL"},
}


@dataclass(frozen=True)
class ExecutableSection:
    """One inspected section and its complete file-backed executable extent."""
    index: int
    name: str
    start: int
    end: int
    file_offset: int
    permissions: str
    discardable: bool


@dataclass(frozen=True)
class SelectedFunction:
    """Facts from successful AMD64 inspection and discovery of an eligible entry."""
    start: int
    end: int
    file_offset: int
    image_kind: str
    relocation_overlap: bool
    recorded: bool = True
    # The inspected section permits guest writes to these instruction bytes.
    writable_code: bool = False
    section: ExecutableSection = None

    def entry_restriction(self):
        if self.image_kind == "dll":
            return "ENTRY_DLL"
        # Recorded extents are checked before their section's writability. Inferred
        # windows reject writable code before decoding individual relocated instructions.
        if self.recorded and self.relocation_overlap:
            return "ENTRY_RELOCATION_OVERLAP"
        if self.writable_code:
            return "ENTRY_WRITABLE_CODE"
        if self.end - self.start > 64 * 1024:
            return "LIFT_FUNCTION_SIZE"
        return None


def context_rva(context, name):
    text = field(context, name, str)
    if not re.fullmatch(r"0x[0-9a-f]{1,8}", text):
        raise ValueError(f"invalid {name}")
    return int(text, 16)


def caller_decoder(image, begin, end):
    from native import checked_output
    from invocation import content
    bindir = checked_output(["cmake", "--log-level=ERROR", "-P",
                                      SUITE.parents[1] / "cmake/llvm.cmake"], role="llvm-directory", text=True, timeout=30)
    tool = Path(bindir.strip()) / "llvm-objdump"
    rows = {}
    row = re.compile(r"^[ \t]*([0-9a-f]+):[ \t]+((?:[0-9a-f]{2} )*[0-9a-f]{2})[ \t]+(\S.*)$", re.MULTILINE)

    def disassemble(first, limit):
        # Include enough bytes to decode any instruction starting before the chunk limit.
        stop = min(end, limit + 15)
        listing = checked_output([tool, "-d", "--disassemble-zeroes", "--x86-asm-syntax=intel",
                                           f"--start-address={first}", f"--stop-address={stop}", image], role="disassemble", inputs=dict(pe=content(image)),
                                          text=True, timeout=30)
        for address, raw, text in row.findall(listing):
            address = int(address, 16)
            following = address + len(bytes.fromhex(raw))
            if first <= address < limit and following <= end:
                rows[address] = (" ".join(text.split()), following)

    disassemble(begin, end)

    def decode(address):
        if address not in rows:
            # A branch can skip inline bytes whose linear disassembly hid the target.
            disassemble(address, min(end, address + 256))
        if address not in rows:
            raise ValueError(f"no complete caller instruction at {address:#x}")
        return rows[address]

    return decode


def relative_jump_target(opcode, instruction, encoded):
    size, byte = (1, 0xeb) if opcode == "JMP_1" else (4, 0xe9)
    body = encoded[1:] if 0x40 <= encoded[0] <= 0x4f else encoded
    if len(body) != size + 1 or body[0] != byte:
        raise ValueError("invalid relative JMP encoding")
    return instruction + len(encoded) + int.from_bytes(body[1:], "little", signed=True)


def verify_tail_slot(image, context, target):
    data = Path(image).read_bytes()
    try:
        layout = Layout(data)
        start = layout.file_offset(target)
        end = layout.file_offset(target + 5)
        if end != start + 5 or data[start:start+2] != b"\xff\x25":
            raise ValueError("expected a complete indirect JMP thunk")
        slot = target + 6 + struct.unpack_from("<i", data, start + 2)[0]
    except struct.error as error:
        raise ValueError("incomplete PE import thunk evidence") from error
    if slot != context_rva(context, "iat_slot_rva"):
        raise ValueError("IAT slot disagrees with the JMP thunk")


def verify_memory_jump(image, owner, context, instruction, forge, code, *, direct_tail):
    try:
        layout = Layout(Path(image).read_bytes())
        base, = struct.unpack_from("<Q", layout.data, layout.opt + 24)
        begin, site = base + owner.start, base + instruction
        if not direct_tail:
            # A shifted direct tail can be presented as an ordinary memory JMP by stripping its slot.
            asm, following = caller_decoder(image, site, base + owner.end)(site)
            start = owner.file_offset + instruction - owner.start
            if (not asm.startswith("jmp ") or "[" not in asm.partition("#")[0]
                    or context.get("bytes") != layout.data[start:start + following - site].hex()
                    or any(k in context for k in IMPORT_FIELDS)):
                raise ValueError("reported memory JMP disagrees with the instruction")
            return

        if forge is None:
            raise ValueError("direct IAT JMP requires independent PE binding evidence")
        decode = caller_decoder(image, begin, base + owner.end)
        caller = CallerTables(image, base, owner, decode)

        def encoding(first, last):
            return layout.data[owner.file_offset + first - begin:owner.file_offset + last - begin]

        graph = caller.reachable(encoding, diagnostic_site=site)
        if site not in graph:
            raise ValueError("direct IAT JMP is not a reachable instruction")
        encoded = encoding(site, decode(site)[1])
        slot = direct_tail_slot(instruction, encoded)
        if (slot is None or context.get("opcode") != "JMP64m" or context.get("bytes") != encoded.hex()
                or "branch_target" in context):
            raise ValueError("direct IAT JMP disagrees with the reachable instruction")
        registers = caller.register_targets(graph, encoding)
        caller.validate(graph, forge, register_calls=bool(registers))
        if not 0 <= slot <= 0xffffffff:
            if code != "LIFT_UNSUPPORTED_CONTROL_FLOW" or any(k in context for k in IMPORT_FIELDS):
                raise ValueError("out-of-range direct IAT JMP cannot identify an import")
            return
        if "iat_slot_rva" not in context:
            raise ValueError("direct IAT JMP lacks its slot")
        if slot != context_rva(context, "iat_slot_rva"):
            raise ValueError("direct JMP disagrees with reported slot")
        from native import checked_output
        from invocation import content
        raw = checked_output([recovery_contract(forge), "--import-slot", image, hex(slot)], role="import-slot",
                             inputs=dict(pe=content(image)), timeout=30)
    except (OSError, struct.error, subprocess.SubprocessError) as error:
        raise ValueError("cannot verify memory JMP evidence") from error

    evidence = json.loads(raw)
    lookup = evidence.pop("lookup")
    if ((lookup == "error" and code != evidence.pop("code"))
            or (lookup == "absent" and code != "LIFT_UNSUPPORTED_CONTROL_FLOW")):
        raise ValueError("direct IAT JMP failure classification disagrees with the PE")
    if lookup not in ("absent", "error", "found"):
        raise ValueError("unknown PE slot lookup result")
    if evidence != {key: context[key] for key in IMPORT_FIELDS if key != "iat_slot_rva" and key in context}:
        raise ValueError("direct IAT JMP import ownership or identity disagrees with the PE")


def validate_context(context, stage, category, code, image, selected, ir, resolve_callee, register_target, forge):
    allowed = {"input", "entry_rva", "signature"}
    owner = selected
    # A PE failure at an indirect transfer has both metadata and instruction provenance.
    dispatch_pe = code == "INVALID_PE" and "instruction_rva" in context
    instruction_failure = (code in INSTRUCTION_FAILURES or code in INVALID_TARGETS
                           or code == "LIFT_INVALID_ENCODING" or dispatch_pe)
    if "function_rva" in context and (instruction_failure or code == "LIFT_FUNCTION_SIZE"):
        start = context_rva(context, "function_rva")
        if resolve_callee is None or start == selected.start or selected.entry_restriction():
            raise ValueError("diagnostic requires an independently discovered callee")
        if instruction_failure and "instruction_rva" not in context:
            raise ValueError("callee instruction diagnostic lacks the instruction RVA")
        if "call_site_rva" in context:
            owner = resolve_callee(start, context_rva(context, "caller_rva"), context_rva(context, "call_site_rva"))
            allowed.update(("caller_rva", "call_site_rva"))
        else:
            owner = resolve_callee(start)
        if owner.start != start:
            raise ValueError("diagnostic disagrees with the discovered callee")
        allowed.add("function_rva")
    if "signature" in context and field(context, "signature", str) != "i64(i64,i64)":
        raise ValueError("diagnostic signature disagrees with the function harness")
    if instruction_failure:
        allowed.add("block_rva")
        if "block_rva" in context:
            start = context_rva(context, "block_rva")
            if not owner.start <= start <= context_rva(context, "instruction_rva"):
                raise ValueError("basic block disagrees with the instruction location")
    relative_jump = context.get("opcode") in ("JMP_1", "JMP_4")
    # Inspect the snapshot even if a diagnostic omitted its bytes, opcode or slot.
    direct_tail = False
    if instruction_failure and owner.recorded and "instruction_rva" in context:
        site = context_rva(context, "instruction_rva")
        if owner.start <= site < owner.end:
            with Path(image).open("rb") as source:
                source.seek(owner.file_offset + site - owner.start)
                prefix = source.read(min(7, owner.end - site))
            size = 7 if prefix.startswith(b"\x48") else 6
            direct_tail = direct_tail_slot(site, prefix[:size]) is not None
            if direct_tail or (context.get("opcode") == "JMP64m" and code == "LIFT_UNSUPPORTED_CONTROL_FLOW"):
                verify_memory_jump(image, owner, context, site, forge, code, direct_tail=direct_tail)
    if not direct_tail and context.get("opcode") == "JMP64m" and "iat_slot_rva" in context:
        raise ValueError("reported direct IAT JMP lacks complete instruction evidence")
    import_tail = (relative_jump and "iat_slot_rva" in context) or direct_tail
    if import_tail or code == "LIFT_UNSUPPORTED_CONTROL_FLOW" or code in INVALID_TARGETS or (dispatch_pe and context.get("opcode") == "CALL64r"):
        allowed.add("branch_target")
        if "branch_target" in context:
            target = field(context, "branch_target", int)
            if not -(1 << 31) <= target < (1 << 32) + (1 << 31):
                raise ValueError("invalid branch destination")
    if code == "LIFT_INVALID_CALL_TARGET" and (context.get("opcode") not in {"CALL64pcrel32", "CALL64r"}
            or not {"instruction_rva", "branch_target", "bytes"} <= context.keys()):
        raise ValueError("invalid call target diagnostic lacks a resolved call site")
    if context.get("opcode") == "CALL64r" and "bytes" not in context:
        raise ValueError("register call diagnostic lacks instruction bytes")
    local_range = False
    range_fields = ("table_first_rva", "table_last_rva", "pointer_load_rva")
    if (instruction_failure or code == "LIFT_FUNCTION_SIZE") and any(key in context for key in range_fields):
        proof = tuple(context_rva(context, key) for key in range_fields)
        target = context_rva(context, "table_target_rva") if "table_target_rva" in context else None
        local_range = owner.start <= proof[2] < owner.end
        if local_range:
            if context.get("opcode") != "CALL64r":
                raise ValueError("forward range requires a register call")
            table_owner, site = owner, context_rva(context, "instruction_rva")
            if "branch_target" in context and target != context["branch_target"]:
                raise ValueError("forward call target disagrees with its branch target")
        else:
            if "call_site_rva" not in allowed or target != owner.start:
                raise ValueError("forward range lacks its incoming call edge")
            table_owner = resolve_callee(context_rva(context, "caller_rva"))
            site = context_rva(context, "call_site_rva")
        if register_target is None:
            raise ValueError("forward range requires independent caller evidence")
        register_target(table_owner, site, reported_range=proof, expected_target=target)
        allowed.update((*range_fields, "table_target_rva"))
    if code == "LIFT_INVALID_BRANCH_TARGET" and ((context.get("opcode") != "JMP64r" and not relative_jump)
            or not {"instruction_rva", "branch_target", "bytes"} <= context.keys()):
        raise ValueError("invalid branch target diagnostic lacks a dispatch site")
    if dispatch_pe and not import_tail and (context.get("opcode") not in {"JMP64r", "CALL64r", "CALL64m"}
                        or "bytes" not in context
                        or (context["opcode"] == "CALL64m" and "iat_slot_rva" not in context)):
        raise ValueError("PE diagnostic at a dispatch lacks instruction or slot evidence")
    if stage in ("pe", "entry", "lifting", "verification"):
        allowed.add("file_offset")
    if stage in ("entry", "lifting", "verification") or dispatch_pe:
        allowed.add("end_rva")
    if stage == "publication":
        allowed.add("output")
        if field(context, "output", str) != str(ir):
            raise ValueError("diagnostic disagrees with the output path")
    if stage == "target":
        allowed.add("architecture")
        if "architecture" in context and field(context, "architecture", str) != "AMD64":
            raise ValueError("target diagnostic contradicts the inspected guest architecture")
    if category == "unsupported" and stage != "target":
        restriction = owner.entry_restriction()
        if code != restriction and (restriction is not None or code not in INSTRUCTION_FAILURES):
            raise ValueError("capability diagnostic contradicts inspection or discovery")
    if code in INSTRUCTION_FAILURES or code in INVALID_TARGETS or dispatch_pe:
        allowed.update(("instruction_rva", "bytes", "opcode"))
    elif code == "LIFT_INVALID_ENCODING":
        allowed.update(("instruction_rva", "bytes"))
    if import_tail or (context.get("opcode") == "CALL64m" and "iat_slot_rva" in context):
        if "bytes" not in context:
            raise ValueError("IAT call diagnostic lacks instruction bytes")
        allowed.update(("iat_slot_rva", "import_dll", "import_symbol"))
        if "import_descriptor_rva" in context or "import_ownership_reason" in context:
            allowed.update(("import_descriptor_rva", "import_ownership_reason"))
            context_rva(context, "import_descriptor_rva")
            reasons = {"INVALID_PE": {"overlapping_iat", "overlapping_lookup", "overlapping_loader_field"},
                       "LIFT_UNSUPPORTED_CONTROL_FLOW": {"relocated_ownership", "loader_written_ownership"}}
            if field(context, "import_ownership_reason", str) not in reasons.get(code, ()):
                raise ValueError("invalid import ownership reason")
        for key in ("import_dll", "import_symbol"):
            if key in context and not field(context, key, str):
                raise ValueError("empty import identity")
        if "import_symbol" in context and "import_dll" not in context:
            raise ValueError("import symbol requires its module")
    if context.keys() - allowed:
        raise ValueError("unexpected context fields for this diagnostic")
    entry = context_rva(context, "entry_rva")
    if field(context, "input", str) != str(image) or entry != selected.start:
        raise ValueError("diagnostic disagrees with the requested image or RVA")
    if "end_rva" in context and context_rva(context, "end_rva") != selected.end:
        raise ValueError("diagnostic disagrees with the discovered function end")
    offset = owner.file_offset
    if "instruction_rva" in context:
        instruction = context_rva(context, "instruction_rva")
        if not owner.start <= instruction < owner.end:
            raise ValueError("instruction RVA outside the discovered function range")
        offset += instruction - owner.start
    elif "opcode" in context or "bytes" in context:
        raise ValueError("instruction detail without an instruction RVA")
    if "opcode" in context and not field(context, "opcode", str).strip().encode("utf-8"):
        raise ValueError("empty opcode")
    if "file_offset" in context:
        supplied = field(context, "file_offset", int)
        if not 0 <= supplied <= 0xffffffffffffffff:
            raise ValueError("invalid file offset")
        if (stage in ("entry", "lifting", "verification") or dispatch_pe) and supplied != offset:
            raise ValueError("file offset disagrees with the inspected section")
    if "bytes" in context:
        text = field(context, "bytes", str)
        if not re.fullmatch(r"(?:[0-9a-f]{2}){1,15}", text):
            raise ValueError("invalid instruction bytes")
        encoded = bytes.fromhex(text)
        if instruction + len(encoded) > owner.end:
            raise ValueError("instruction bytes extend beyond the diagnostic function range")
        if context.get("opcode") == "JMP64r" and (code == "LIFT_INVALID_BRANCH_TARGET" or dispatch_pe):
            # JMP r64 is FF /4 with register addressing and one optional REX.
            body = encoded[1:] if 0x40 <= encoded[0] <= 0x4f else encoded
            if len(body) != 2 or body[0] != 0xff or body[1] & 0xf8 != 0xe0:
                raise ValueError("invalid register jump encoding")
        if relative_jump and (import_tail or code == "LIFT_INVALID_BRANCH_TARGET"):
            target = relative_jump_target(context["opcode"], instruction, encoded)
            if target != field(context, "branch_target", int):
                raise ValueError("branch target disagrees with relative JMP")
            if import_tail:
                verify_tail_slot(image, context, target)
        elif not direct_tail and "iat_slot_rva" in context:
            if iat_call_slot(encoded, instruction) != context_rva(context, "iat_slot_rva"):
                raise ValueError("IAT slot disagrees with RIP-relative CALL")
        if context.get("opcode") == "CALL64r":
            if not register_call_encoding(encoded, rejected_prefix=code == "LIFT_UNSUPPORTED_PREFIX"):
                raise ValueError("invalid register call encoding")
            if code == "LIFT_INVALID_CALL_TARGET" and not local_range and (register_target is None
                    or register_target(owner, instruction) != context["branch_target"]):
                raise ValueError("call target disagrees with the reachable RIP-relative LEA")
        elif code == "LIFT_INVALID_CALL_TARGET":
            if len(encoded) < 5 or encoded[-5] != 0xe8:
                raise ValueError("invalid direct call encoding")
            target = instruction + len(encoded) + int.from_bytes(encoded[-4:], "little", signed=True)
            if target != context["branch_target"]:
                raise ValueError("call target disagrees with the signed displacement")
        if (register_target is not None and code == "LIFT_UNSUPPORTED_CONTROL_FLOW" and not import_tail and not local_range
                and context.get("opcode") in ("CALL64pcrel32", "CALL64r", "JMP_1", "JMP_4")
                and 0 <= context.get("branch_target", -1) <= 0xffffffff):
            # The owner can be eligible while the destination is incompatible. The
            # category alone says nothing about why a target was rejected, but its
            # claimed identity must still follow from a reachable transfer.
            if register_target(owner, instruction) != context["branch_target"]:
                raise ValueError("unsupported target disagrees with independently reachable transfer")
        with Path(image).open("rb") as source:
            source.seek(offset)
            if source.read(len(encoded)) != encoded:
                raise ValueError("instruction bytes disagree with the PE snapshot")


def decode_diagnostic(raw):
    if not raw.endswith(b"\n") or raw.count(b"\n") != 1:
        raise ValueError("expected one newline-terminated JSON record")
    try:
        diagnostic = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys)
    except RecursionError as error:
        raise ValueError("excessively nested JSON record") from error
    if field(diagnostic, "schema_version", int) != 1:
        raise ValueError("unsupported diagnostic schema version")
    if diagnostic.keys() != {"schema_version", "stage", "category", "code", "message", "context"}:
        raise ValueError("unexpected diagnostic fields")
    for key in ("stage", "category", "code"):
        field(diagnostic, key, str)
    field(diagnostic, "context", dict)
    message = field(diagnostic, "message", str)
    if not message.strip():
        raise ValueError("empty diagnostic message")
    # Escaped unpaired surrogates can survive JSON parsing but cannot be reported as UTF-8.
    message.encode("utf-8")
    return diagnostic


def parse_diagnostic(raw, image, selected, ir, resolve_callee=None, register_target=None, *, forge=None):
    diagnostic = decode_diagnostic(raw)
    kind = diagnostic["stage"], diagnostic["category"]
    if diagnostic["code"] not in FAILURE_KINDS.get(kind, ()):
        raise ValueError("unrecognized diagnostic stage, category and code combination")
    validate_context(diagnostic["context"], *kind, diagnostic["code"], image,
                     selected, ir, resolve_callee, register_target, forge)
    return diagnostic
