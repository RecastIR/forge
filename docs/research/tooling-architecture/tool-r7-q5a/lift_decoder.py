"""Controlled inputs to the writable-target observer. No executable, linker or external decoder."""
from pathlib import PurePosixPath as Path
import struct

from obligations import logical, result
from origins import DIFF, check

BASE = 0x140000000
DIAGNOSTICS = "parent:" + DIFF + "lift_diagnostics.py:92-121"
TABLES = "parent:" + DIFF + "caller_tables.py:296-330"
VALIDATOR = "parent:" + DIFF + "differential.py:301-365"
IN_PROCESS = "validate_writable_target_failure"


def sections(writable):
    def section(name, start, offset, access):
        return dict(name=name, rva=hex(start), virtual_size=512, raw_size=512,
                    file_offset=offset, permissions=access)

    return [section(".text", 0x1000, 512, "r-x"), section(".wcode", 0x5000, 1024, "rwx" if writable else "r-x"),
            section(".rdata", 0x2000, 1536, "r--")]


def snapshot(rows, selected, raw, target, kind, path):
    # A field view for pe_layout.Layout. Deliberately no DOS or PE signature,
    # entry point, executable file mode, real object or loader.
    data = bytearray(2048)
    data[:8] = b"Q5a-view"
    struct.pack_into("<I", data, 0x3c, 64)
    struct.pack_into("<H", data, 64+6, len(rows))
    struct.pack_into("<H", data, 64+20, 112)
    struct.pack_into("<Q", data, 64+24+24, BASE)
    struct.pack_into("<I", data, 64+24+56, 0x6000)
    for i, row in enumerate(rows):
        offset = 64+24+112+40*i
        flags = sum(1 << bit for bit, char in zip((30, 31, 29), row["permissions"], strict=True) if char != "-")
        struct.pack_into("<8sIIII", data, offset, row["name"].encode(), row["virtual_size"], int(row["rva"], 16),
                         row["raw_size"], row["file_offset"])
        struct.pack_into("<I", data, offset+36, flags)
    if target is not None:
        at = 512 + selected - 0x1000
        check(512 <= at < at + len(raw) <= 1024, "caller extent")
        data[at:at+len(raw)] = raw
        if path == "cell_register_target":
            struct.pack_into("<QQ", data, 1536, BASE+0x2008, BASE+target)
        elif path == "forward":
            struct.pack_into("<Q", data, 1536, BASE+target)
        if kind == "import_thunk":
            data[1024:1030] = bytes.fromhex("ff2500000000")
    return bytes(data)


def window(path, selected, target):
    """Short owner-parser inputs with one transfer, constrained by the two assembly fixtures."""
    if target is None:
        return b"", b"", {}, []
    body = bytearray()
    lines = []

    def emit(raw, text):
        lines.append(f" {BASE+selected+len(body):x}: {raw.hex(' ')}  {text}\n")
        body.extend(raw)

    def rip(prefix, destination, operand):
        delta = destination - selected - len(body) - 7
        emit(bytes.fromhex(prefix) + struct.pack("<i", delta), f"{operand} [rip + {delta}]")

    proof = []
    context = dict(branch_target=target)
    if path == "lea_register_target":
        rip("488d05", target, "lea rax,")
        proof = [()]
    if path == "cell_register_target":
        rip("488b05", 0x2000, "mov rax, qword ptr")
        emit(b"\x48\x8b\x00", "mov rax, qword ptr [rax]")
        emit(b"\x48\x85\xc0", "test rax, rax")
        emit(b"\x74\x02", f"je {BASE+selected+17:#x}")
        proof = [(), (0x2000, 0x2008, 0x2008), (0x2008, 0x2010, target)]
    if path == "forward":
        rip("488d1d", 0x2000, "lea rbx,")
        rip("488d35", 0x2008, "lea rsi,")
        emit(b"\x48\x39\xde", "cmp rsi, rbx")
        emit(b"\x74\x13", f"je {BASE+selected+38:#x}")
        context.update(table_first_rva="0x2000", table_last_rva="0x2008", table_target_rva=hex(target),
                       pointer_load_rva=hex(selected+len(body)))
        emit(b"\x48\x8b\x03", "mov rax, qword ptr [rbx]")
        emit(b"\x48\x85\xc0", "test rax, rax")
        emit(b"\x74\x02", f"je {BASE+selected+29:#x}")
        proof = [(0x2000, 0x2008, target)]

    site = selected+len(body)
    if proof:
        opcode, raw = "CALL64r", b"\xff\xd0"
        emit(raw, "call rax")
        if path == "forward":
            emit(b"\x48\x83\xc3\x08", "add rbx, 8")
            emit(b"\x48\x39\xde", "cmp rsi, rbx")
            emit(b"\x75\xed", f"jne {BASE+selected+19:#x}")
    elif path in ("tail_target", "thunk_tail"):
        proof = [()]
        opcode, raw = "JMP_4", b"\xe9" + struct.pack("<i", target-site-5)
        emit(raw, f"jmp {BASE+target:#x}")
    else:
        check(path in ("direct_callee", "inferred_leaf", "thunk_call"), path)
        opcode, raw = "CALL64pcrel32", b"\xe8" + struct.pack("<i", target-site-5)
        emit(raw, f"call {BASE+target:#x}")
    context.update(instruction_rva=hex(site), opcode=opcode, bytes=raw.hex())
    if opcode != "JMP_4":
        emit(b"\xc3", "ret")
    return bytes(body), "".join(lines).encode(), context, proof


class Decoder:
    def __init__(self, p, launch, image, first, last, listing, proof, target, kind):
        self.p = p
        self.launch = launch
        self.image = image
        self.first, self.last = first, last
        self.listing = listing
        self.proof = proof
        self.target, self.kind = target, kind

    def decode(self, phase, change=None):
        p = self.p

        def request(operation, argv, owner, stdout=b""):
            token = p.tokens[p.method, operation].popleft()
            p.counter[operation] += 1
            p.counter["exit-0"] += 1
            inputs = dict(fixture=p.lane.fixture, method=p.method, subtest=p.current, token=token, phase=phase,
                          change=change, diagnostic=self.launch)
            outputs = [("stdout", stdout)] if stdout else []
            return p.lane.step(p.origin, "lift-request", p.name, owner, argv=argv, inputs=inputs, seconds=30,
                               outputs=outputs, variant=token, want=result(out=stdout))

        requests = [
            request("cmake", ["cmake", "--log-level=ERROR", "-P", "/source/cmake/llvm.cmake"],
                    DIAGNOSTICS, b"/llvm/bin\n"),
            request("llvm-objdump", ["/llvm/bin/llvm-objdump", "-d", "--disassemble-zeroes", "--x86-asm-syntax=intel",
                    f"--start-address={BASE+self.first}", f"--stop-address={BASE+self.last}", self.image],
                    DIAGNOSTICS, self.listing),
        ]
        for pointer in self.proof:
            args = [Path(p.forge).parent / "tests/recovery_contract", "--check-dispatch-spans", self.image,
                    hex(self.first), hex(self.last)]
            if pointer:
                args.extend(["--forward-target", *map(hex, pointer)])
            requests.append(request("recovery_contract", args, TABLES))
        return requests

    def validate(self, change=None):
        p = self.p
        # The three forged contexts reach different validation boundaries.
        # The last control modifies only an inspected section permission.
        calls = []
        if change is None or change == {"permissions": "r-x"}:
            calls.extend(self.decode("parse", change))
            calls.extend(self.decode("transfer", change))
        elif change == {"branch_target": self.target+1}:
            calls.extend(self.decode("parse", change))
        else:
            check(change in ({"branch_target": None}, {"function_rva": hex(self.target)}), change)
        token = p.tokens[p.method, IN_PROCESS].popleft()
        inputs = dict(method=p.method, subtest=p.current, token=token, calls=calls, diagnostic=self.launch,
                      target_rva=self.target, target_kind=self.kind, change=change)
        p.counter[IN_PROCESS] += 1
        if change is None:
            want = logical(dict(writable_code=True, recorded=self.kind == "recorded"))
        else:
            want = logical(dict(raised="ValueError", message=self.refusal(change)))
        p.lane.step(p.origin, "lift-validation", p.name, VALIDATOR, inputs=inputs, variant=token, want=want)

    def refusal(self, change):
        if "permissions" in change:
            return "executable section observation contradicts the PE snapshot"
        if "function_rva" in change:
            if self.kind == "inferred_leaf":
                return f"callee at {self.target:#x} has no discovered function range"
            return "capability diagnostic contradicts inspection or discovery"
        if change["branch_target"] is None:
            return "writable-target rejection lacks its actual target and transfer evidence"
        return "unsupported target disagrees with independently reachable transfer"
