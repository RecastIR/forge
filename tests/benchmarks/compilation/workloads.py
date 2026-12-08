"""Deterministic SDK-free Windows x64 inputs for compilation research.

Generator counts describe the input, never substitute for Forge's recovered
counts. All procedures receive .pdata records and the linker retains all code.
"""
from dataclasses import asdict, dataclass
import hashlib
import math
from pathlib import Path
import struct
import subprocess


FAMILIES = ("independent", "wide", "deep", "dense", "large-body", "branches",
            "data", "recursive")


@dataclass(frozen=True)
class Workload:
    family: str
    target: int
    functions: int = 0
    body: int = 0
    fanout: int = 0
    data_bytes: int = 0

    def validate(self):
        if self.family not in FAMILIES or not 16 <= self.target <= 25_000_000:
            raise ValueError("unknown workload family or target outside [16, 25000000]")
        if min(self.functions, self.body, self.fanout, self.data_bytes) < 0:
            raise ValueError("workload controls cannot be negative")
        if self.functions > 100_000 or self.body > 25_000_000 or self.data_bytes > 2**30:
            raise ValueError("generator safety bound exceeded")
        if self.family in {"large-body", "branches", "data"} and self.functions not in {0, 1}:
            raise ValueError("single-function families require functions=1")
        if self.family == "recursive" and self.functions == 1:
            raise ValueError("recursive workload requires an entry and at least one cyclic function")


def generate(spec):
    spec.validate()
    family, target = spec.family, spec.target
    if family == "dense":
        count = spec.functions or max(3, math.isqrt(2 * target))
    elif family in {"large-body", "branches", "data"}:
        count = 1
    else:
        per_function = {"independent": 16, "wide": 17, "deep": 20, "recursive": 24}[family]
        count = spec.functions or max(2, target // per_function)
    if count > 100_000:
        raise ValueError("target requires more than 100000 functions; set explicit controls")
    fanout = min(spec.fanout or count, count - 1)
    edge_count = fanout * count - fanout * (fanout + 1) // 2 if family == "dense" else count
    if family == "large-body":
        estimated_instructions = (spec.body + 3) if spec.body else target
    elif family == "branches":
        estimated_instructions = (spec.body * 3 + 3) if spec.body else target
    else:
        estimated_instructions = count * ((spec.body or 13) + 10) + edge_count
    if edge_count > 2_000_000 or estimated_instructions > 25_000_000:
        raise ValueError("combined workload controls exceed graph/instruction safety bounds")

    edges = []
    if family == "wide":
        edges = [(0, callee) for callee in range(1, count)]
    elif family == "deep":
        edges = [(caller, caller + 1) for caller in range(count - 1)]
    elif family == "dense":
        edges = [(caller, callee) for caller in range(count)
                 for callee in range(caller + 1, min(count, caller + 1 + (spec.fanout or count)))]
    elif family == "recursive":
        # Entry seeds one finite invocation of a cycle. No tail recursion is used.
        edges = [(0, 1)] + [(caller, caller + 1 if caller + 1 < count else 1)
                            for caller in range(1, count)]
    calls = {index: [] for index in range(count)}
    for caller, callee in edges:
        calls[caller].append(callee)

    lines = [".text", ".globl entry"]
    instruction_counts = []
    branch_counts = []
    for index in range(count):
        name = "entry" if index == 0 else f"function_{index}"
        lines.extend([f".seh_proc {name}", f"{name}:"])
        instructions = 0
        branches = 0

        def instruction(text, repetitions=1):
            nonlocal instructions
            if repetitions == 1:
                lines.append("    " + text)
            elif repetitions:
                lines.extend([f".rept {repetitions}", "    " + text, ".endr"])
            instructions += repetitions

        has_calls = bool(calls[index])
        if has_calls:
            instruction("subq $40, %rsp")
            lines.append(".seh_stackalloc 40")
        lines.append(".seh_endprologue")

        if family == "recursive" and index:
            instruction("testl %ecx, %ecx")
            instruction(f"je finish_{index}")
            instruction("subl $1, %ecx")
            branches = 1
        elif family == "recursive":
            instruction("movl seed(%rip), %ecx")
        else:
            instruction("movl seed(%rip), %ecx")
        instruction("movl $42, %eax")
        for callee in calls[index]:
            instruction(f"call function_{callee}")

        if family == "large-body":
            body = spec.body or max(1, target - instructions - 1)
        elif family == "branches":
            body = spec.body or max(1, (target - instructions - 1) // 3)
        elif family == "data":
            body = spec.body or 13
        else:
            body = spec.body or (2 if family == "dense" else 13)

        if family == "branches":
            for branch in range(body):
                instruction("testl %ecx, %ecx")
                instruction(f"je join_{branch}")
                instruction("addl $1, %eax")
                lines.append(f"join_{branch}:")
            branches = body
        else:
            # Alternating operations preserve an input-dependent scalar chain.
            pairs, extra = divmod(body, 2)
            if pairs:
                lines.extend([f".rept {pairs}", "    addl %ecx, %eax",
                              "    xorl $45, %eax", ".endr"])
                instructions += 2 * pairs
            instruction("addl %ecx, %eax", extra)
        if family == "recursive" and index:
            lines.append(f"finish_{index}:")
            instruction("movl $42, %eax")
        if has_calls:
            instruction("addq $40, %rsp")
        instruction("retq")
        lines.append(".seh_endproc")
        instruction_counts.append(instructions)
        branch_counts.append(branches)

    lines.extend([".data", ".p2align 2", "seed:", "    .long 7"])
    data_bytes = spec.data_bytes or (target * 64 if family == "data" else 0)
    if data_bytes:
        if data_bytes > 2**30:
            raise ValueError("data workload exceeds the explicit 1 GiB generator limit")
        lines.extend(['.section .rdata,"dr"', "unused_data:", f"    .fill {data_bytes},1,90"])

    reachable = {0}
    work = [0]
    while work:
        for callee in calls[work.pop()]:
            if callee not in reachable:
                reachable.add(callee)
                work.append(callee)
    manifest = {
        "schema": "forge.compilation-workload.v1", "parameters": asdict(spec),
        "catalogue_functions": count, "input_guest_instructions": sum(instruction_counts),
        "expected_reachable_functions": len(reachable),
        "expected_reachable_instructions": sum(instruction_counts[i] for i in reachable),
        "expected_call_edges": len(edges),
        "input_conditional_branches": sum(branch_counts), "unused_data_bytes": data_bytes,
        "root": "entry", "reachability": "declared source graph; must match recovered counters",
        "semantics": "synthetic compilation input; not a real application compatibility claim",
    }
    # Keep the declared cyclic graph. Any recovery pruning must be investigated
    # as a count mismatch, never silently credited as the requested workload.
    if family == "recursive":
        manifest["reachability"] = "cyclic source graph; known argument proofs may prune recovery"
    return "\n".join(lines) + "\n", manifest


def pe_inventory(path):
    """Independent bounds-checked fixture inventory, not a replacement PE loader."""
    data = Path(path).read_bytes()

    def unpack(fmt, offset):
        if offset < 0 or offset + struct.calcsize(fmt) > len(data):
            raise ValueError("truncated PE fixture")
        return struct.unpack_from(fmt, data, offset)

    if data[:2] != b"MZ":
        raise ValueError("fixture is not an MZ image")
    pe, = unpack("<I", 0x3c)
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("fixture is not PE")
    machine, sections, timestamp = unpack("<HHI", pe + 4)
    optional_size, = unpack("<H", pe + 20)
    magic, = unpack("<H", pe + 24)
    if machine != 0x8664 or magic != 0x20b or optional_size < 144:
        raise ValueError("fixture must be AMD64 PE32+")
    entry, = unpack("<I", pe + 24 + 16)
    exception_rva, exception_size = unpack("<II", pe + 24 + 112 + 3 * 8)
    inventory = []
    for index in range(sections):
        start = pe + 24 + optional_size + index * 40
        name, size, rva, raw_size, raw_start = unpack("<8sIIII", start)
        flags, = unpack("<I", start + 36)
        if raw_start + raw_size > len(data):
            raise ValueError("section exceeds fixture storage")
        inventory.append({"name": name.rstrip(b"\0").decode("ascii"), "virtual_bytes": size,
                          "rva": rva, "raw_bytes": raw_size, "raw_offset": raw_start,
                          "executable": bool(flags & 0x20000000)})
    functions = []
    if exception_size:
        section = next((item for item in inventory if item["rva"] <= exception_rva and
                        exception_rva + exception_size <= item["rva"] + item["raw_bytes"]), None)
        if not section or exception_size % 12:
            raise ValueError("invalid fixture exception directory")
        start = section["raw_offset"] + exception_rva - section["rva"]
        for offset in range(0, exception_size, 12):
            begin, end, unwind = unpack("<III", start + offset)
            if end <= begin:
                raise ValueError("invalid retained procedure range")
            functions.append({"begin": begin, "end": end, "unwind": unwind})
    return {"sha256": hashlib.sha256(data).hexdigest(), "file_bytes": len(data),
            "timestamp": timestamp, "entry_rva": entry, "sections": inventory,
            "executable_section_bytes": sum(item["virtual_bytes"] for item in inventory if item["executable"]),
            "pdata_function_count": len(functions),
            "largest_function_bytes": max((item["end"] - item["begin"] for item in functions), default=0),
            "recorded_function_code_bytes": sum(item["end"] - item["begin"] for item in functions)}


def build(spec, directory, mc, linker, run=subprocess.run):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    source, manifest = generate(spec)
    assembly, obj, image = (directory / name for name in ("input.s", "input.obj", "input.exe"))
    assembly.write_text(source)
    commands = [[str(mc), "-triple=x86_64-pc-windows-msvc", "-filetype=obj", str(assembly), "-o", str(obj)],
                [str(linker), "/threads:1", "/nodefaultlib", "/timestamp:0", "/opt:noref", "/opt:noicf",
                 "/entry:entry", "/subsystem:console", "/out:" + str(image), str(obj)]]
    for argv in commands:
        run(argv, check=True, capture_output=True, text=True, timeout=120)
    inventory = pe_inventory(image)
    if inventory["timestamp"] != 0 or inventory["pdata_function_count"] != manifest["catalogue_functions"]:
        raise ValueError("generated PE lost procedures or deterministic timestamp")
    manifest.update({"assembly_sha256": hashlib.sha256(assembly.read_bytes()).hexdigest(),
                     "commands": commands, "pe": inventory})
    return image, manifest
