"""Independent arithmetic and comparator controls for the bounded CPU.3c cases.

The assembly owns initialization and observation. These explicit tuples are an
independent review of its finite states, not a run-time fixture generator or CPU
state representation. Ordinary manifests continue to own execution inputs and
expected streams. No target/reference execution is inferred from these tests.
"""

import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import unittest

from comparison import Observation, differences

SUITE = Path(__file__).resolve().parent
MASK64 = (1 << 64) - 1

# Full parent, full source, initialized R8 witness, CMP left and right.
ALIAS_VECTORS = (
    (0x1122334455667700, 0x8877665544332200, 0xc001d00d5a5a5a5a, 0, 0),
    (0xffeeddccbbaa990f, 0x0123456789abcd01, 0x0123456789abcdef, 0, 1),
    (0x13579bdf2468ac7f, 0xfedcba9876543201, 0xfedcba9876543210, 1, 0),
    (0x89abcdef012345ff, 0x76543210fedcba01, 0x55aa55aa55aa55aa, 0x8000000000000000, 1),
    (0x0123456789abcd80, 0xfedcba9876543280, 0xaa55aa55aa55aa55, 0x7fffffffffffffff, MASK64),
    (0xf0e1d2c3b4a59681, 0x0f1e2d3c4b5a6901, 0x8000000000000001, 0x10, 1),
    (0x80000000000000fe, 0x7fffffffffffffff, 0x7ffffffffffffffe, 0x80, 0),
    (0x7fffffffffffff55, 0x80000000000000aa, 0x8899aabbccddeeff, MASK64, 0),
)

# Full RAX, count in RCX, initialized R8 witness, CMP left and right.
SHIFT_VECTORS = (
    (0x1122334480000001, 0, 0xc001d00d5a5a5a5a, 0, 0),
    (0x1122334480000001, 32, 0x0123456789abcdef, 0, 1),
    (0x1122334480000001, 64, 0xfedcba9876543210, 0x7fffffffffffffff, MASK64),
    (0x1122334480000001, 96, 0x55aa55aa55aa55aa, 1, 0),
    (0xfedcba9880000001, 1, 0xaa55aa55aa55aa55, 0x8000000000000000, 1),
    (0x1234567800000002, 1, 0x8000000000000001, 0x10, 1),
    (0x5a5a5a5affffffff, 2, 0x7ffffffffffffffe, 0x80, 0),
    (0xc001d00d80000001, 31, 0x8899aabbccddeeff, 0, 0),
    (0x1111222233334444, 33, 0x0102030405060708, 0, 1),
    (0xffff000040000001, 63, 0x1122334455667788, MASK64, 0),
)

NAMES = ("observe_add_byte", "observe_mov_ah", "observe_mov_ax", "observe_mov_eax", "observe_shr_dword")


def parity(value):
    return int(bin(value & 0xff).count("1") % 2 == 0)


def arithmetic_flags(left, right, width, *, subtract=False):
    mask = (1 << width) - 1
    left, right = left & mask, right & mask
    full = left - right if subtract else left + right
    result = full & mask
    sign = 1 << (width - 1)
    overflow = ((left ^ right) if subtract else ~(left ^ right)) & (left ^ result) & sign
    return dict(CF=int(full < 0 if subtract else full > mask), PF=parity(result),
                AF=(left ^ right ^ result) >> 4 & 1, ZF=int(result == 0),
                SF=int(bool(result & sign)), OF=int(bool(overflow)))


def packed_six(flags):
    lahf = (2 | flags["CF"] | flags["PF"] << 2 | flags["AF"] << 4
            | flags["ZF"] << 6 | flags["SF"] << 7)
    return lahf << 8 | flags["OF"]


def expected_projections(name, index):
    if name == "observe_shr_dword":
        parent, count, witness, left, right = SHIFT_VECTORS[index]
        effective = count & 31
        operand = parent & 0xffffffff
        result = operand >> effective
        if effective:
            flags = dict(CF=operand >> (effective - 1) & 1, PF=parity(result),
                         ZF=int(result == 0), SF=result >> 31)
        else:
            flags = arithmetic_flags(left, right, 64, subtract=True)
        packed = sum(flags[flag] << shift for flag, shift in (("CF", 0), ("PF", 8), ("ZF", 16), ("SF", 24)))
        return result, count, witness, packed

    parent, source, witness, left, right = ALIAS_VECTORS[index]
    flags = arithmetic_flags(left, right, 64, subtract=True)
    if name == "observe_add_byte":
        result = (parent & ~0xff) | ((parent + source) & 0xff)
        flags = arithmetic_flags(parent, source, 8)
    elif name == "observe_mov_ah":
        result = (parent & ~0xff00) | (source & 0xff) << 8
    elif name == "observe_mov_ax":
        result = (parent & ~0xffff) | (source & 0xffff)
    elif name == "observe_mov_eax":
        result = source & 0xffffffff
    else:
        raise ValueError(f"unknown bounded observation {name}")
    return result, source, witness, packed_six(flags)


def signed_decimal(value):
    return str(value if value < 1 << 63 else value - (1 << 64))


def load_manifest(name):
    return json.loads((SUITE / "manifests" / f"arithmetic_{name}.json").read_text())


class ArchitecturalObservations(unittest.TestCase):
    def test_manifests_match_independent_formulas_and_complete_projection_matrix(self):
        for name in NAMES:
            with self.subTest(name=name):
                manifest = load_manifest(name)
                vector_count = len(SHIFT_VECTORS if name == "observe_shr_dword" else ALIAS_VECTORS)
                pairs = [(int(a), int(b)) for a, b in zip(manifest["args"][::2], manifest["args"][1::2])]
                self.assertEqual(pairs, [(i, projection) for i in range(vector_count) for projection in range(4)])
                expected = "".join(signed_decimal(expected_projections(name, i)[projection]) + "\n"
                                   for i, projection in pairs)
                self.assertEqual(manifest["expected"], dict(exit_code=0, stdout=expected, stderr=""))

    def test_initialized_registers_are_distinct_and_nontrivial(self):
        for parent, source, witness, _, _ in ALIAS_VECTORS:
            self.assertEqual(len({parent, source, witness}), 3)
            self.assertNotEqual(parent >> 32, 0)
            self.assertNotEqual(source >> 32, 0)
            self.assertNotEqual(parent & 0xffff, source & 0xffff)
        for parent, count, witness, _, _ in SHIFT_VECTORS:
            self.assertEqual(len({parent, count, witness}), 3)
            self.assertNotEqual(parent >> 32, 0)

    def test_incoming_mov_flags_and_add_defined_flags_vary_every_bit(self):
        incoming = [arithmetic_flags(left, right, 64, subtract=True) for _, _, _, left, right in ALIAS_VECTORS]
        generated = [arithmetic_flags(parent, source, 8) for parent, source, _, _, _ in ALIAS_VECTORS]
        for flag in ("CF", "PF", "AF", "ZF", "SF", "OF"):
            with self.subTest(flag=flag):
                self.assertEqual({flags[flag] for flags in incoming}, {0, 1})
                self.assertEqual({flags[flag] for flags in generated}, {0, 1})

    def test_masked_zero_has_distinct_incoming_flags_with_identical_destination(self):
        zero = [i for i, row in enumerate(SHIFT_VECTORS) if row[1] & 31 == 0]
        self.assertEqual([SHIFT_VECTORS[i][1] for i in zero], [0, 32, 64, 96])
        self.assertEqual(len({expected_projections("observe_shr_dword", i)[0] for i in zero}), 1)
        for flag in ("CF", "PF", "ZF", "SF"):
            self.assertEqual({arithmetic_flags(*SHIFT_VECTORS[i][3:], 64, subtract=True)[flag] for i in zero}, {0, 1})
        self.assertEqual({row[1] & 31 for row in SHIFT_VECTORS}, {0, 1, 2, 31})

    def test_comparator_detects_specific_architectural_mutations(self):
        mutations = (
            ("destination-byte", "observe_add_byte", 0, 0, 1),
            ("preserved-upper-parent", "observe_add_byte", 0, 0, 1 << 40),
            ("ah-unwritten-low-byte", "observe_mov_ah", 2, 0, 1),
            ("ax-preserved-upper", "observe_mov_ax", 2, 0, 1 << 48),
            ("eax-required-zero-extension", "observe_mov_eax", 2, 0, 1 << 32),
            ("source-register", "observe_mov_ah", 2, 1, 1 << 37),
            ("nondestination-register", "observe_add_byte", 0, 2, 1 << 45),
            ("defined-add-overflow", "observe_add_byte", 2, 3, 1),
            ("preserved-mov-auxiliary-carry", "observe_mov_ax", 1, 3, 1 << 12),
            ("preserved-mov-overflow", "observe_mov_eax", 3, 3, 1),
            ("preserved-masked-zero-carry", "observe_shr_dword", 1, 3, 1),
            ("defined-shr-carry", "observe_shr_dword", 4, 3, 1),
            ("shr-source-count", "observe_shr_dword", 2, 1, 1),
        )
        for mutation, name, vector, projection, bit in mutations:
            with self.subTest(mutation=mutation):
                expected = Observation.from_manifest(load_manifest(name)["expected"])
                lines = expected.stdout.decode().splitlines()
                original = int(lines[vector * 4 + projection]) & MASK64
                lines[vector * 4 + projection] = signed_decimal(original ^ bit)
                actual = Observation(expected.exit_code, ("\n".join(lines) + "\n").encode(), expected.stderr)
                errors = differences(expected, actual)
                self.assertEqual(len(errors), 1)
                self.assertEqual(errors[0]["field"], "stdout")


def native_controls(report_path):
    """Opt-in real assembly controls, using the existing native scalar harness.

    This supplemental Linux/x64 experiment does not produce ordinary Windows or
    Forge qualification receipts. No compiler or execution backend is downloaded.
    """
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise ValueError("native observation controls require Linux x64")
    required_tools = ("g++", "as", "nm", "objcopy", "objdump")
    if any(shutil.which(tool) is None for tool in required_tools):
        raise ValueError("native observation controls require installed GNU C++ and binutils")
    root = SUITE.parents[1]
    assembly = SUITE / "fixtures/arithmetic/architectural_observations.S"
    harness = root / "tests/support/native_harness.cpp"
    started = time.monotonic()
    report = dict(schema="forge.cpu3c-observation-controls.v1", status="incomplete", commands=[],
                  original_observations=[], mutation_controls=[],
                  source_revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
                  host=dict(system=platform.system(), machine=platform.machine(), release=platform.release()),
                  scope="supplemental native Linux x64; no Forge/macOS/Windows qualification inferred")
    sources = [assembly, harness, Path(__file__).resolve(), SUITE / "comparison.py"]
    sources.extend(SUITE / "manifests" / f"arithmetic_{name}.json" for name in NAMES)
    report["source_sha256"] = {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
                               for path in sources}
    committed = True
    for path, digest in report["source_sha256"].items():
        original = subprocess.run(["git", "show", "HEAD:" + path], cwd=root, capture_output=True, check=False)
        committed = committed and original.returncode == 0 and hashlib.sha256(original.stdout).hexdigest() == digest
    report["committed_sources"] = committed

    def run(label, argv, data=None):
        begin = time.monotonic()
        result = subprocess.run([str(value) for value in argv], input=data, capture_output=True, timeout=45, check=False)
        report["commands"].append(dict(label=label, argv=[str(value) for value in argv],
                                       exit_code=result.returncode, stdout=result.stdout.decode(), stderr=result.stderr.decode(),
                                       elapsed_seconds=time.monotonic() - begin))
        if result.returncode:
            raise ValueError(f"{label} failed ({result.returncode}): {result.stderr.decode()}")
        return result

    def expected_observation(name, pairs):
        stream = "".join(f"{expected_projections(name, index)[projection]:x}\n" for index, projection in pairs)
        return Observation(0, stream.encode(), b"")

    try:
        report["toolchain"] = {tool: run(tool + "-version", [tool, "--version"]).stdout.decode()
                               for tool in ("g++", "as", "objdump")}
        with tempfile.TemporaryDirectory(prefix="forge-cpu-observation-controls-") as temporary:
            work = Path(temporary)
            harness_object = work / "harness.o"
            run("compile-existing-harness", ["g++", "-std=c++20", "-O2", "-c", harness, "-o", harness_object])
            original = work / "observations.o"
            run("assemble-original", ["as", "--64", "--defsym", "COFF=0", assembly, "-o", original])
            raw_text = work / "observations.bin"
            run("extract-original-text", ["objcopy", "--only-section=.text", "-O", "binary", original, raw_text])
            symbols = run("original-symbols", ["nm", "--format=posix", "--print-size", original]).stdout.decode()
            report["encoded_functions"] = {}
            for line in symbols.splitlines():
                fields = line.split()
                if fields[0] in NAMES:
                    offset, size = int(fields[2], 16), int(fields[3], 16)
                    body = raw_text.read_bytes()[offset:offset + size]
                    report["encoded_functions"][fields[0]] = dict(hex=body.hex(), sha256=hashlib.sha256(body).hexdigest())

            def execute(label, name, obj, pairs):
                bridge = work / (label + ".s")
                # Same SysV -> Windows-x64 register/stack bridge as CPU.3a's pilot.
                bridge.write_text(".text\n.globl forge_lifted\nforge_lifted:\n"
                    " movq %rdi, %rcx\n movq %rsi, %rdx\n subq $40, %rsp\n"
                    f" call {name}\n addq $40, %rsp\n retq\n.section .note.GNU-stack,\"\",@progbits\n")
                executable = work / label
                run("link/" + label, ["g++", harness_object, obj, bridge, "-o", executable])
                stdin = "".join(f"{index:x} {projection:x}\n" for index, projection in pairs)
                result = run("execute/" + label, [executable], stdin.encode())
                return Observation(result.returncode, result.stdout, result.stderr), stdin

            for name in NAMES:
                manifest = load_manifest(name)
                pairs = [(int(a), int(b)) for a, b in zip(manifest["args"][::2], manifest["args"][1::2])]
                actual, stdin = execute(name, name, original, pairs)
                comparison_started = time.monotonic()
                errors = differences(expected_observation(name, pairs), actual)
                comparison_seconds = time.monotonic() - comparison_started
                report["original_observations"].append(dict(name=name, inputs=pairs, stdin=stdin,
                    stdout=actual.stdout.decode(), stderr=actual.stderr.decode(), exit_code=actual.exit_code,
                    comparison_errors=errors, comparison_seconds=comparison_seconds,
                    status="mismatch" if errors else "passed"))
                if errors:
                    raise AssertionError(f"{name}: native original differs from independent expectations: {errors}")

            # Each mutation affects exactly one of the four declared projections
            # for vector zero. MOV/STC preserve every other observed component.
            controls = (
                ("destination-byte", "observe_add_byte", "addb %dl, %cl", "movb $1, %cl", 0, 1),
                ("preserved-upper-parent", "observe_add_byte", "addb %dl, %cl",
                 "movabsq $0x1122324455667700, %rcx", 0, 1 << 40),
                ("source-register", "observe_mov_ah", "movb %dl, %ah",
                 "movabsq $0x8877645544332200, %rdx", 1, 1 << 41),
                ("nondestination-r8", "observe_add_byte", "addb %dl, %cl",
                 "movabsq $0xc001f00d5a5a5a5a, %r8", 2, 1 << 45),
                ("defined-add-carry", "observe_add_byte", "addb %dl, %cl", "stc", 3, 1 << 8),
                ("preserved-mov-carry", "observe_mov_ah", "movb %dl, %ah", "stc", 3, 1 << 8),
                ("preserved-shift-count", "observe_shr_dword", "shrl %cl, %eax", "movq $1, %rcx", 1, 1),
            )
            for label, name, core, injection, projection, changed_bit in controls:
                source = assembly.read_text()
                marker = "    " + core + "\n"
                if source.count(marker) != 1:
                    raise AssertionError("mutation no longer identifies one exact specimen")
                mutant = source.replace(marker, marker + "    " + injection + "\n")
                path, obj = work / (label + ".s"), work / (label + ".o")
                path.write_text(mutant)
                run("assemble/" + label, ["as", "--64", "--defsym", "COFF=0", path, "-o", obj])
                pairs = [(0, selected) for selected in range(4)]
                actual, stdin = execute(label, name, obj, pairs)
                errors = differences(expected_observation(name, pairs), actual)
                expected_values = list(expected_projections(name, 0))
                expected_values[projection] ^= changed_bit
                actual_values = [int(line, 16) for line in actual.stdout.decode().splitlines()]
                if actual_values != expected_values or len(errors) != 1 or errors[0]["field"] != "stdout":
                    raise AssertionError(f"{label}: mutation did not affect only its declared architectural observation")
                report["mutation_controls"].append(dict(name=label, specimen=name, classification="deliberate-test-control",
                    after_instruction=core, inserted_instruction=injection, projection=projection,
                    source_sha256=hashlib.sha256(mutant.encode()).hexdigest(), inputs=pairs, stdin=stdin,
                    stdout=actual.stdout.decode(), stderr=actual.stderr.decode(), exit_code=actual.exit_code,
                    comparison_errors=errors, status="detected-semantic-mismatch"))
            report["temporary_artifact_bytes"] = sum(path.stat().st_size for path in work.iterdir())
        report["status"] = "passed"
    except (AssertionError, OSError, ValueError, subprocess.SubprocessError) as error:
        report["status"] = "failed"
        report["failure"] = str(error)
        raise
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    report_path = None
    if "--native-controls" in sys.argv:
        index = sys.argv.index("--native-controls")
        report_path = Path(sys.argv[index + 1])
        del sys.argv[index:index + 2]
    result = unittest.main(exit=False).result
    if not result.wasSuccessful():
        raise SystemExit(1)
    if report_path is not None:
        report = native_controls(report_path)
        print(f"Native x64: {len(report['original_observations'])} original specimens, "
              f"{len(report['mutation_controls'])} semantic mutations; {report['elapsed_seconds']:.3f} seconds")
