"""Bounded CPU.3e cases owned by the existing managed-process integration suite.

Expected memory is computed from initialized bytes and permitted committed writes.
This module neither implements guest memory nor grants instruction qualification.
The optional recorder preserves raw execution for the existing qualification owner.
"""

import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import time

from process_inventory import SOURCES as PROCESS_SOURCES


LEGACY_SCHEMA = "forge-managed-memory-events-v1"
SCHEMA = "forge-managed-memory-events-v2"
COMPARISON_POLICY = "exact-managed-output-and-complete-matrix; no normalization"
ROOT = Path(__file__).resolve().parents[2]
STACK_END = 0x70001000
ENTRY_RSP = STACK_END - 40
READ, WRITE = 1, 2
OVERFLOW, UNMAPPED, PERMISSION, STACK = 1, 2, 3, 4
PATTERN = 0x123456789abcdef0
VALUE = 0x211223344
MASK64 = (1 << 64) - 1
OPTIMIZER = ["-S", "-passes=verify,default<O2>,verify"]
ENTRY = "define internal void @forge_process_entry(ptr %0) {\nentry:\n"

FAMILIES = {
    "scalar-faults": {
        "observations": ["managed-scalar-result", "managed-scalar-fault-category"],
        "scope": "Selected MOV32 load results and managed overflow, unmapped and write-permission outcomes.",
        "limitations": ["P0 exposes address/access/reason, not instruction PC, width or fault-time registers/flags.",
                        "Guest instruction attribution is the retained fixture and selected export only."],
    },
    "exact-width": {
        "observations": ["managed-store-byte-extent", "managed-adjacent-byte-preservation"],
        "scope": "MOV byte/word/dword/qword stores and readback inside the retained four-qword stack window.",
        "limitations": ["P2 observes retained bytes and initialization marks, not physical native access composition.",
                        "No overread claim outside the declared semantic observation window."],
    },
    "prior-store": {
        "observations": ["managed-prior-store", "managed-following-store-suppression", "managed-terminal-settlement"],
        "scope": "A committed home-slot store followed by successful or faulting MOV64 and its dependent sentinel store.",
        "limitations": ["P1 observes selected bytes at an available failure edge; P2 observes retained bytes after retirement.",
                        "Destination registers and arithmetic flags at fault are unavailable.",
                        "Representative P0 runs check terminal parity without the observation calls."],
    },
    "rep-progress": {
        "observations": ["managed-rep-committed-prefix", "managed-rep-pending-progress", "managed-zero-count-no-access"],
        "scope": "Forward/backward REP STOSQ stopped by the protected outer return slot, and zero-count suppression.",
        "limitations": ["P1/P2 privately observe RCX/RDI/DF at the failure edge and before close; this is not a public continuation API.",
                        "Protected synthetic return bytes are Forge safety policy, not a Windows page-fault model.",
                        "No retry, restart or execution resumption is implemented or qualified."],
    },
    "crossing-rejection": {
        "observations": ["managed-crossing-load-rejection", "managed-crossing-inaccessible-fault", "managed-crossing-store-rejection"],
        "scope": "Current rejection of accessible cross-row MOV32 and first inaccessible byte on a partly mapped load.",
        "limitations": ["Passing unsupported outcomes qualify rejection only; successful crossing semantics await MEM.2b.",
                        "The store case preserves the existing rejection, with no crossing-store semantic claim."],
    },
}

# Preserve the original catalog as a separate historical contract.
LEGACY_FAMILIES = tuple(FAMILIES)
MEMORY_FORMS = ("and32mi", "cmp32mr", "cmp32mi", "cmp64mi32", "or32rm")
for _form in MEMORY_FORMS:
    FAMILIES["memory-" + _form] = {
        "observations": [_form + "-checked-access", _form + "-fault-category",
                         _form + "-retained-bytes", _form + "-terminal-settlement"],
        "scope": "Exact " + _form + " stack/image accesses, retained stack bytes, permission/bounds/marks faults and crossing rejection.",
        "limitations": ["P1/P2 observe existing managed failure edges and retained stack bytes; fault-time registers/flags are unavailable.",
                        "Image byte effects are separately observed by the ordinary exact instruction fixture.",
                        "Read permission is intrinsic to admitted PE backing; write-only backing is not admitted.",
                        "Accessible crossing remains unsupported; no retry or guard-trap recovery."],
    }

LEGACY_SOURCE_PATHS = (
    "tests/integration/memory_events.py", "tests/integration/test_process.py",
    "tests/integration/memory_event_reference.py",
    "tests/integration/native_inputs.py", "tests/integration/pe_layout.py",
    "tests/support/process.cpp", "tests/support/abi_services.cpp", "tests/support/abi_services.h",
    "tests/fixtures/image.s", "tests/fixtures/stack.s", "tests/fixtures/generate.py",
    "tests/differential/fixtures/arithmetic/operand.h", "tests/unit/lift.cpp",
    "tests/CMakeLists.txt", "CMakeLists.txt", "cmake/llvm.cmake",
    "compiler/CMakeLists.txt", "runtime/CMakeLists.txt", ".github/actions/native-test/action.yml",
)
# Original v2 captures predate HOST.1 and retain exactly this recorded scope.
PRE_HOST_SOURCE_PATHS = LEGACY_SOURCE_PATHS + (
    "tests/integration/unicorn_reference.py", "tests/fixtures/provider_pair.py",
    "tests/integration/test_memory_event_reference.py",
    # test_process imports these before selecting its managed capture method.
    "tests/differential/reference/amsg_exit.py", "tests/differential/reference/crt_streams.py",
    "tests/differential/reference/lifecycle.py",
    "tests/differential/fixtures/startup/amsg-exit/forge-stderr.json",
)
# Published HOST.1-era captures predate the EXEC.2b startup dependency.
PRE_EXEC_SOURCE_PATHS = PRE_HOST_SOURCE_PATHS + (
    # These included recipes sit outside the compiler/runtime tree identities.
    "cmake/native_target.cmake", "cmake/native_target.h.in",
    "cmake/runtime_target.cmake", "cmake/native_archive.cmake",
)
PRE_SPLIT_SOURCE_PATHS = PRE_EXEC_SOURCE_PATHS + (
    # test_process imports this observer before selecting its memory capture.
    "tests/integration/execution_observation.py",
)

SOURCE_PATHS = PRE_SPLIT_SOURCE_PATHS + PROCESS_SOURCES


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def file_identity(path):
    path = Path(path)
    data = path.read_bytes()
    return {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}


def observe_ir(ir):
    """Use the existing process harness's P1 failure edges and P2 retained view."""
    if ir.count(ENTRY) != 1:
        raise ValueError("managed memory observer requires one production entry")
    replacements = (("@forge_rt_report_scalar_boundary(", "@probe_scalar_boundary("),
                    ("@forge_rt_resolve_process_scalar(", "@probe_resolve_scalar("))
    for original, replacement in replacements:
        if replacement in ir or original not in ir:
            raise ValueError("managed memory observer requires the unchanged production failure producers")
    if "@probe_process_view(" in ir:
        raise ValueError("managed memory observer cannot be applied twice")
    for original, replacement in replacements:
        ir = ir.replace(original, replacement)
    return ir.replace(ENTRY, ENTRY + "  call void @probe_process_view(ptr %0)\n") + "\ndeclare void @probe_process_view(ptr)\n"


def definition(family):
    """Freeze logical inputs independently of the linked PE's section placement."""
    specifications = {
        "scalar-faults": {"image": "image", "loads": ["literal", "literal+4", "literal_end-4", "literal_end-1", 1, -1],
                          "store": ["literal", VALUE], "width": 4, "profile": "P0"},
        "exact-width": {"image": "stack", "widths": [1, 2, 4, 8], "offsets": [0, 1],
                        "base": "entry_rsp+8", "value": VALUE, "profile": "P0+P2"},
        "prior-store": {"image": "stack", "entry": "store_then_load", "values": [0, VALUE],
                        "addresses": ["entry_rsp+8", 1, "entry_rsp", "entry_rsp+24"],
                        "profile": "P0+P1+P2 (P1 only at available helper edges)", "p0_controls": [["entry_rsp+8", VALUE], [1, VALUE]]},
        "rep-progress": {"image": "stack", "directions": ["up", "down"], "count": 3,
                         "starts": ["entry_rsp-8", "entry_rsp+16"], "zero": [1, 0],
                         "pattern": PATTERN, "profile": "P0+P1+P2 (P1 only on failure)", "p0_controls": "same inputs"},
        "crossing-rejection": {"image": "image", "transform": "abut_writable_literal_to_mutable",
                               "loads": ["boundary-4", "boundary", "boundary-2", "gap-2"],
                               "store": ["boundary-2", 7], "width": 4, "profile": "P0"},
    }
    if family.startswith("memory-") and family[7:] in MEMORY_FORMS:
        specifications[family] = {
            "image": "image", "entry": "memory_" + family[7:], "value": VALUE,
            "width": 8 if family == "memory-cmp64mi32" else 4,
            "addresses": ["entry_rsp+8", "mutable", "literal", 1, -1, "entry_rsp",
                          "entry_rsp+24", "entry_rsp+17-width", "mutable_end-1 (AND) or literal_end-1", "stack_end-1"],
            "profile": "P0+P1+P2 (P1 only at existing failure producers)",
            "p0_controls": ["entry_rsp+8", 1],
            "crossing_control": "abut writable literal to mutable; boundary-2; unsupported",
        }
    return {"id": family, **FAMILIES[family], "inputs": specifications[family]}


def stack_window(writes=()):
    """Compute exact bytes/marks from the fresh managed-entry initialization."""
    data, marks = bytearray(32), bytearray(32)
    data[8:16] = (0x4652474552455401).to_bytes(8, "little")
    marks[8:16] = b"\xfe" * 8
    origin = ENTRY_RSP - 8
    for address, size, value in writes:
        offset = address - origin
        if not 0 <= offset <= len(data) - size:
            raise ValueError("selected write is outside the observation window")
        data[offset:offset + size] = (value & ((1 << (8 * size)) - 1)).to_bytes(size, "little")
        marks[offset:offset + size] = b"\xff" * size
    return "stack " + " ".join(f"{int.from_bytes(data[i:i+8], 'little'):x}/{int.from_bytes(marks[i:i+8], 'little'):x}"
                                for i in range(0, 32, 8))


def fault(address, access, reason):
    return f"memory {address} {access} {reason}"


def retired(window):
    return f"retired invocation 0 routing 0 stacks 0 {window} "


def edge(producer, address, width, access, stack, reason, window, fault_address=None):
    invalid = address if fault_address is None else fault_address
    result = f"result 2 9 0 1 {invalid} {access} {reason}"
    return f"edge {producer} {address} {width} {access} {stack} {result} {window} "


def case(identifier, a, b, expected, profile):
    return {"id": identifier, "inputs": [a, b], "expected": expected, "profile": profile}


def group(identifier, image, entry, cases, observe=None, transform=None):
    return {"id": identifier, "image": image, "entry": entry, "observe": observe,
            "transform": transform, "cases": cases}


def memory_operand_groups(form, metadata):
    """Explicit access and retirement observations; no fault-time scalar projection."""
    module = metadata["image"]
    base = int(module["image_base_va"], 16)
    sections = {row["name"]: row for row in module["sections"]}
    literal = base + int(sections[".literal"]["rva"], 16)
    mutable = base + int(sections[".mutable"]["rva"], 16)
    end = (mutable + sections[".mutable"]["virtual_size"] if form == "and32mi"
           else literal + sections[".literal"]["virtual_size"])
    width, access = (8 if form == "cmp64mi32" else 4), (3 if form == "and32mi" else READ)
    prior = [(ENTRY_RSP + 8, 8, VALUE)]
    window = stack_window(prior)
    cases = []
    def result(value):
        if form == "and32mi":
            return value & 0xffff
        if form == "or32rm":
            return (value | VALUE) & 0xffffffff
        rhs = VALUE & 0xffffffff if form == "cmp32mr" else 0xfff0 if form == "cmp32mi" else 0x15af
        return int(value < rhs)
    for label, address, value in (("stack", ENTRY_RSP + 8, VALUE),
                                  ("image", mutable, 0x1234),
                                  ("readonly", literal, 0xf0debc9a78563412)):
        value &= (1 << (width * 8)) - 1
        if label == "readonly" and form == "and32mi":
            expected = (edge("resolve", address, width, access, 0, PERMISSION, window)
                        + retired(window) + fault(address, access, PERMISSION))
        else:
            writes = prior + ([(address, 4, result(value))] if label == "stack" and form == "and32mi" else [])
            expected = retired(stack_window(writes + [(ENTRY_RSP + 16, 8, VALUE)])) + f"return {result(value)}"
        cases.append(case(label, address, VALUE, expected, "P0+P1+P2"))
    for label, address, invalid, reason, producer, stack in (
            ("unmapped", 1, 1, UNMAPPED, "resolve", 0),
            ("overflow", -1, MASK64, OVERFLOW, "resolve", 0),
            ("protected-return", ENTRY_RSP, ENTRY_RSP, STACK, "boundary", 1),
            ("uninitialized", ENTRY_RSP + 24, ENTRY_RSP + 24, STACK, None, 1),
            ("later-uninitialized", ENTRY_RSP + 17 - width, ENTRY_RSP + 16, STACK, None, 1),
            ("later-unmapped", end - 1, end, UNMAPPED, "resolve", 0),
            ("stack-boundary", STACK_END - 1, STACK_END - 1, STACK, "boundary", 1)):
        expected = (edge(producer, address & MASK64, width, access, stack, reason, window, invalid) if producer else "")
        expected += retired(window) + fault(invalid, access, reason)
        cases.append(case(label, address, VALUE, expected, "P0+P1+P2" if producer else "P0+P2"))
    public = [case("stack", ENTRY_RSP + 8, VALUE, "return " + str(result(VALUE & ((1 << (width * 8)) - 1))), "P0"),
              case("unmapped", 1, VALUE, fault(1, access, UNMAPPED), "P0")]
    crossing = [case("accessible-crossing", mutable - 2, VALUE, "unsupported", "P0")]
    return [group("observed", "image", "memory_" + form, cases, "store"),
            group("public-control", "image", "memory_" + form, public),
            group("crossing", "image", "memory_" + form, crossing,
                  transform="abut_writable_literal_to_mutable")]


def case_groups(family, metadata):
    """Resolve the frozen logical matrix using actual inspected fixture placement."""
    if family.startswith("memory-") and family[7:] in MEMORY_FORMS:
        return memory_operand_groups(family[7:], metadata)
    if family == "scalar-faults":
        module = metadata["image"]
        literal = next(row for row in module["sections"] if row["name"] == ".literal")
        start = int(module["image_base_va"], 16) + int(literal["rva"], 16)
        end = start + literal["virtual_size"]
        initial = bytes.fromhex("123456789abcdef0")
        loads = [case("first", start, 0, f"return {int.from_bytes(initial[:4], 'little')}", "P0"),
                 case("second", start + 4, 0, f"return {int.from_bytes(initial[4:], 'little')}", "P0"),
                 case("last-permitted", end - 4, 0, f"return {start >> 32}", "P0"),
                 case("later-byte-unmapped", end - 1, 0, fault(end, READ, UNMAPPED), "P0"),
                 case("first-byte-unmapped", 1, 0, fault(1, READ, UNMAPPED), "P0"),
                 case("extent-overflow", -1, 0, fault(MASK64, READ, OVERFLOW), "P0")]
        return [group("load32", "image", "load32", loads),
                group("write32-readonly", "image", "write32",
                      [case("readonly", start, VALUE, fault(start, WRITE, PERMISSION), "P0")])]
    if family == "exact-width":
        groups = []
        for width, suffix in ((1, "b"), (2, "w"), (4, "l"), (8, "q")):
            cases = []
            for offset in (0, 1):
                address = ENTRY_RSP + 8 + offset
                window = stack_window([(address, width, VALUE)])
                value = VALUE & ((1 << (8 * width)) - 1)
                cases.append(case(f"offset-{offset}", address, VALUE, retired(window) + f"return {value}", "P0+P2"))
            groups.append(group(f"width-{width}", "stack", "access_" + suffix, cases, "store"))
        return groups
    if family == "prior-store":
        cases = []
        for value in (0, VALUE):
            window = stack_window([(ENTRY_RSP + 8, 8, value)])
            successful = stack_window([(ENTRY_RSP + 8, 8, value), (ENTRY_RSP + 16, 8, value)])
            selections = [
                ("success", ENTRY_RSP + 8, retired(successful) + f"return {value}"),
                ("unmapped", 1, edge("resolve", 1, 8, READ, 0, UNMAPPED, window) + retired(window) + fault(1, READ, UNMAPPED)),
                ("protected-return", ENTRY_RSP, edge("boundary", ENTRY_RSP, 8, READ, 1, STACK, window)
                 + retired(window) + fault(ENTRY_RSP, READ, STACK)),
                ("uninitialized", ENTRY_RSP + 24, retired(window) + fault(ENTRY_RSP + 24, READ, STACK)),
            ]
            cases.extend(case(f"{name}-{value}", address, value, expected,
                              "P0+P1+P2" if name in ("unmapped", "protected-return") else "P0+P2")
                         for name, address, expected in selections)
        public = [case("success", ENTRY_RSP + 8, VALUE, f"return {VALUE}", "P0"),
                  case("unmapped", 1, VALUE, fault(1, READ, UNMAPPED), "P0")]
        return [group("observed", "stack", "store_then_load", cases, "store"),
                group("public-control", "stack", "store_then_load", public)]
    if family == "rep-progress":
        groups = []
        for direction, entry, start, writes, remaining, df in (
                ("up", "repeat_to_address", ENTRY_RSP - 8, [(ENTRY_RSP - 8, 8, PATTERN)], 2, 0),
                ("down", "repeat_down_to_address", ENTRY_RSP + 16,
                 [(ENTRY_RSP + 16, 8, PATTERN), (ENTRY_RSP + 8, 8, PATTERN)], 1, 1)):
            progress = f" rcx {remaining} rdi {ENTRY_RSP} df {df}"
            window = stack_window(writes) + progress
            expected = (edge("boundary", ENTRY_RSP, 8, WRITE, 1, STACK, window)
                        + retired(window) + fault(ENTRY_RSP, WRITE, STACK))
            observed = [case("partial", start, 3, expected, "P0+P1+P2"),
                        case("zero-count", 1, 0, retired(stack_window()) + f"return {PATTERN}", "P0+P2")]
            public = [case("partial", start, 3, fault(ENTRY_RSP, WRITE, STACK), "P0"),
                      case("zero-count", 1, 0, f"return {PATTERN}", "P0")]
            groups.extend([group(direction + "-observed", "stack", entry, observed, "repeat"),
                           group(direction + "-public-control", "stack", entry, public)])
        return groups
    if family == "crossing-rejection":
        module = metadata["image"]
        right = next(row for row in module["sections"] if row["name"] == ".mutable")
        boundary = int(module["image_base_va"], 16) + int(right["rva"], 16)
        gap = boundary + right["virtual_size"]
        transform = "abut_writable_literal_to_mutable"
        loads = [case("left", boundary - 4, 7, "return 0", "P0"),
                 case("right", boundary, 7, "return 4660", "P0"),
                 case("fully-accessible-crossing", boundary - 2, 7, "unsupported", "P0"),
                 case("later-byte-unmapped", gap - 2, 7, fault(gap, READ, UNMAPPED), "P0")]
        return [group("load32", "image", "load32", loads, transform=transform),
                group("store-rejection", "image", "write32",
                      [case("fully-accessible-crossing", boundary - 2, 7, "unsupported", "P0")], transform=transform)]
    raise ValueError(f"unknown memory-event family: {family}")


def source_identities(root=ROOT):
    return {name: file_identity(root / name)["sha256"] for name in SOURCE_PATHS}


class Recorder:
    """Opt-in raw evidence for guest_process; no evidence is read as success here."""

    def __init__(self, path, tools, configuration):
        if configuration not in ("dev", "sanitize", "supplemental-linux"):
            raise ValueError("memory-event capture requires explicit dev, sanitize or supplemental-linux configuration")
        self.path = Path(path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.artifacts = self.path.with_suffix(".artifacts")
        if self.path.exists() or self.artifacts.exists():
            raise ValueError("memory-event capture destination must be fresh")
        self.artifacts.mkdir()
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        trees = {name: subprocess.check_output(["git", "rev-parse", "HEAD:" + name], cwd=ROOT, text=True).strip()
                 for name in ("compiler", "runtime")}
        self.data = {"schema": SCHEMA, "source_revision": revision, "source_files": source_identities(),
                     "run_id": os.environ.get("FORGE_TEST_RUN_ID"), "comparison_policy": COMPARISON_POLICY,
                     "production_source_objects": trees, "host": {"system": platform.system(), "machine": platform.machine()},
                     "configuration": configuration, "catalog_sha256": digest({name: definition(name) for name in FAMILIES}),
                     "tools": {name: {"path": str(path), **file_identity(path)} for name, path in tools.items()},
                     "metadata": {}, "setup_commands": [], "inputs": {}, "families": {},
                     "source_files_after": None, "capture_complete": False}
        self.started = time.perf_counter()
        self.save()

    def save(self):
        self.data["elapsed_seconds"] = time.perf_counter() - self.started
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(json.dumps(self.data, indent=2, sort_keys=True) + "\n")
        temporary.replace(self.path)

    def artifact(self, source, name):
        source = Path(source)
        target = self.artifacts / name
        if target.exists():
            raise ValueError("retained artifact destination must be fresh")
        target.parent.mkdir(parents=True, exist_ok=True)
        before = file_identity(source)
        shutil.copyfile(source, target)
        retained = file_identity(target)
        if before != file_identity(source) or before != retained:
            raise ValueError("artifact changed during evidence publication")
        return {"path": str(target.relative_to(self.path.parent)), **retained,
                "source": {"path": str(source), **before}}

    @staticmethod
    def command_files(stage, argv):
        """Derive file boundaries from the command that will actually execute."""
        if stage in ("fixture-inspection", "translation"):
            return {"fixture": argv[2]}, {}
        if stage == "baseline-verification":
            return {"ir": argv[3]}, {}
        if stage == "optimization":
            return {"ir": argv[3]}, {"ir": argv[5]}
        if stage == "native-object":
            return {"ir": argv[-3]}, {"object": argv[-1]}
        if stage == "native-link":
            return dict(zip(("harness", "abi", "object", "runtime"), argv[-6:-2])), {"executable": argv[-1]}
        if stage == "execution":
            return {"executable": argv[0]}, {}
        return {}, {}

    def run(self, commands, stage, args, timeout=30):
        command = {"stage": stage, "argv": [str(arg) for arg in args], "timeout_seconds": timeout,
                   "inputs": {}, "inputs_after": {}, "outputs": {}, "started": False,
                   "returncode": None, "stdout": "", "stderr": "", "timed_out": False}
        started = time.perf_counter()
        input_paths, output_paths = {}, {}
        try:
            input_paths, output_paths = self.command_files(stage, command["argv"])
            for role, path in input_paths.items():
                command["inputs"][role] = {"path": path, **file_identity(path)}
            for path in output_paths.values():
                if Path(path).exists():
                    raise ValueError("stage output must not preexist: " + path)
            command["started"] = True
            result = subprocess.run(command["argv"], capture_output=True, text=True, timeout=timeout)
            command.update(returncode=result.returncode, stdout=result.stdout, stderr=result.stderr, timed_out=False)
        except subprocess.TimeoutExpired as error:
            def decoded(value):
                return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value or ""
            command.update(returncode=None, stdout=decoded(error.stdout), stderr=decoded(error.stderr), timed_out=True)
            raise
        except OSError as error:
            command.update(returncode=None, stdout="", stderr=str(error), timed_out=False, started=False,
                           infrastructure_error=type(error).__name__)
            raise
        except (IndexError, ValueError) as error:
            command["boundary_error"] = {"type": type(error).__name__, "reason": str(error)}
            raise
        finally:
            try:
                for role, path in input_paths.items():
                    if Path(path).is_file():
                        command["inputs_after"][role] = {"path": path, **file_identity(path)}
                if command["started"]:
                    for role, path in output_paths.items():
                        if Path(path).is_file():
                            command["outputs"][role] = {"path": path, **file_identity(path)}
                if command["inputs"] != command["inputs_after"]:
                    raise ValueError("stage input changed during execution")
                if command["returncode"] == 0 and set(command["outputs"]) != set(output_paths):
                    raise ValueError("successful stage did not produce its declared output")
            except (OSError, ValueError) as error:
                command["boundary_error"] = {"type": type(error).__name__, "reason": str(error)}
            command["seconds"] = time.perf_counter() - started
            commands.append(command)
            self.save()
        if command.get("boundary_error"):
            raise ValueError(command["boundary_error"]["reason"])
        if result.returncode:
            raise subprocess.CalledProcessError(result.returncode, command["argv"], result.stdout, result.stderr)
        return result.stdout

    def begin(self, family, selected):
        families = self.data["families"]
        if family not in families:
            families[family] = {"definition_sha256": digest(definition(family)), "groups": []}
        record = {"definition": selected, "artifact_prefix": "groups/" + family + "/" + selected["id"],
                  "setup_commands": [], "artifacts": {},
                  "variants": {name: {"commands": [], "artifacts": {},
                                      "expected_lines": [item["expected"] for item in selected["cases"]]}
                               for name in ("baseline", "o2")}}
        families[family]["groups"].append(record)
        self.save()
        return record

    def finish(self):
        self.data["source_files_after"] = source_identities()
        complete = set(self.data["families"]) == set(FAMILIES)
        if complete:
            for family, captured in self.data["families"].items():
                expected = case_groups(family, self.data["metadata"])
                actual = captured["groups"]
                complete = complete and [row["definition"] for row in actual] == expected
                for row in actual:
                    complete = complete and set(row["variants"]) == {"baseline", "o2"}
                    for variant in row["variants"].values():
                        complete = complete and any(command["stage"] == "execution" for command in variant["commands"])
        self.data["capture_complete"] = complete
        self.data["collection_finished"] = True
        self.save()
