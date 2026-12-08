"""Independent expectations and semantic controls for CPU.3d's finite sequences.

The assembly owns initialization and the manifests own ordered inputs/streams.
These integer formulas do not use Forge's semantic helpers. The optional native
control uses the existing scalar harness and CPU.3a SysV-to-Windows bridge; its
Linux observations never stand in for ordinary Windows/macOS qualification.
"""

import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import unittest
from unittest.mock import patch

from comparison import Observation, differences

SUITE = Path(__file__).resolve().parent
MASK64 = (1 << 64) - 1
NAMES = ("sequence_alias", "sequence_carry_borrow", "sequence_flag_preserve",
         "sequence_shift", "sequence_join", "sequence_stack")

# Parent, source, witness, incoming CMP left and right. The projection selector
# is not among these initialized values and survives only in excluded R11.
SEQUENCE_VECTORS = (
    (0x11223344556677ff, 0x88776655443322ff, 0xc001d00d5a5a5a5a, 0, 0),
    (0xffeeddccbbaa990f, 0x0123456789abcd01, 0x0123456789abcdef, 0, 1),
    (0x13579bdf2468acff, 0xfedcba987654327f, 0xfedcba9876543210, 1, 0),
    (0x89abcdef01234500, 0x76543210fedcba01, 0x55aa55aa55aa55aa, 0x8000000000000000, 1),
    (0x0123456789abcd80, 0xfedcba9876543280, 0xaa55aa55aa55aa55, 0x7fffffffffffffff, MASK64),
    (0xf0e1d2c3b4a59681, 0x0f1e2d3c4b5a6901, 0x8000000000000001, 0x10, 1),
    (0x80000000000000fe, 0x7fffffffffffffff, 0x7ffffffffffffffe, 0x80, 0),
    (0x7fffffffffffff55, 0x80000000000000aa, 0x8899aabbccddeeff, MASK64, 0),
)

# Four independent full-width words: low-left, low-right, high-left, high-right.
CHAIN_VECTORS = (
    (MASK64, 1, 0x1122334455667788, 0x8877665544332211),
    (0, 1, 0x1122334455667788, 0x8877665544332211),
    (0x7fffffffffffffff, 1, 0x7fffffffffffffff, 0),
    (0x8000000000000000, 1, 0x8000000000000000, 1),
    (MASK64, MASK64, MASK64, 0),
    (0, 0, 0, 0),
    (0x0123456789abcdef, 0xfedcba9876543210, 0x13579bdf2468ace0, 0xfdb97531eca86420),
    (0x8000000000000000, MASK64, 0x8000000000000000, 0x7fffffffffffffff),
)

# RAX, raw count, CMOVZ alternative, incoming CMP left and right.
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


def arithmetic(left, right, width=64, *, carry=0, subtract=False):
    """Mathematical integers model wrap, carry/borrow and signed overflow."""
    modulus = 1 << width
    sign = modulus >> 1
    left, right = left % modulus, right % modulus
    signed_left = left if left < sign else left - modulus
    signed_right = right if right < sign else right - modulus
    if subtract:
        whole = left - right - carry
        signed_whole = signed_left - signed_right - carry
        cf = int(whole < 0)
        af = int(left % 16 < right % 16 + carry)
    else:
        whole = left + right + carry
        signed_whole = signed_left + signed_right + carry
        cf = int(whole >= modulus)
        af = int(left % 16 + right % 16 + carry >= 16)
    result = whole % modulus
    flags = dict(CF=cf, PF=int(bin(result & 0xff).count("1") % 2 == 0), AF=af,
                 ZF=int(result == 0), SF=int(result >= sign),
                 OF=int(not -sign <= signed_whole < sign))
    return result, flags


def packed_six(flags):
    lahf = (2 | flags["CF"] | flags["PF"] << 2 | flags["AF"] << 4
            | flags["ZF"] << 6 | flags["SF"] << 7)
    return lahf << 8 | flags["OF"]


def vector_count(name):
    return len(SHIFT_VECTORS if name == "sequence_shift" else CHAIN_VECTORS
               if name == "sequence_carry_borrow" else SEQUENCE_VECTORS)


def expected_projections(name, index):
    if name == "sequence_carry_borrow":
        low_left, low_right, high_left, high_right = CHAIN_VECTORS[index]
        low_sum = low_left + low_right
        low_difference = low_left - low_right
        return (low_sum & MASK64,
                (high_left + high_right + int(low_sum > MASK64)) & MASK64,
                low_difference & MASK64,
                (high_left - high_right - int(low_difference < 0)) & MASK64)

    if name == "sequence_shift":
        parent, raw_count, alternative, left, right = SHIFT_VECTORS[index]
        count = raw_count & 31
        operand = parent & 0xffffffff
        result = operand >> count
        if count:
            flags = dict(CF=operand >> (count - 1) & 1,
                         PF=int(bin(result & 0xff).count("1") % 2 == 0),
                         ZF=int(result == 0), SF=result >> 31)
        else:
            _, flags = arithmetic(left, right, subtract=True)
        packed = sum(flags[flag] << shift for flag, shift in
                     (("CF", 0), ("PF", 8), ("ZF", 16), ("SF", 24)))
        return result, alternative if flags["ZF"] else result, result + flags["CF"], packed

    parent, source, _, _, _ = SEQUENCE_VECTORS[index]
    if name == "sequence_alias":
        patched = (parent & ~0xff00) | (source & 0xff) << 8
        low, flags = arithmetic(patched, 1, 16)
        composed = (patched & ~0xffff) | low
        return composed, source, source & 0xffffffff, packed_six(flags)

    if name == "sequence_flag_preserve":
        carry = int(parent < source)
        return ((parent & ~0xff) | carry, source,
                source if carry else (parent + 8) & MASK64,
                0xfedcba9876543210 if carry else 0x1020304050607080)

    if name == "sequence_join":
        partial_path = parent < source
        merged = (parent & ~0xff00) | (source & 0xff) << 8 if partial_path else source
        consumed, flags = arithmetic(0, merged, carry=int(partial_path))
        return merged, consumed, source, packed_six(flags)

    if name == "sequence_stack":
        loaded = (parent & ~(0xffff << 16)) | (source & 0xffff) << 16
        loaded = (loaded & ~(0xff << 56)) | 0x5a << 56
        consumed, flags = arithmetic(0, loaded, carry=int(parent < source))
        return loaded, source, consumed, packed_six(flags)

    raise ValueError(f"unknown sequence {name}")


def signed_decimal(value):
    return str(value if value < 1 << 63 else value - (1 << 64))


def load_manifest(name):
    return json.loads((SUITE / "manifests" / f"arithmetic_{name}.json").read_text())


def manifest_pairs(name):
    arguments = load_manifest(name)["args"]
    if len(arguments) % 2:
        raise ValueError("sequence manifest has an unpaired input argument")
    pairs = [(int(a), int(b)) for a, b in zip(arguments[::2], arguments[1::2])]
    required = [(i, p) for i in range(vector_count(name)) for p in range(4)]
    if pairs != required:
        raise ValueError("sequence manifest does not contain its complete ordered projection matrix")
    return pairs


class SequenceObservations(unittest.TestCase):
    def test_ordered_inputs_and_exact_streams_match_independent_formulas(self):
        for name in NAMES:
            with self.subTest(name=name):
                pairs = [(index, projection) for index in range(vector_count(name)) for projection in range(4)]
                self.assertEqual(manifest_pairs(name), pairs)
                expected = "".join(signed_decimal(expected_projections(name, i)[p]) + "\n" for i, p in pairs)
                self.assertEqual(load_manifest(name)["expected"], dict(exit_code=0, stdout=expected, stderr=""))

    def test_input_matrix_rejects_missing_reordered_duplicate_or_unpaired_inputs(self):
        name = "sequence_alias"
        original = load_manifest(name)
        arguments = original["args"]
        variants = (arguments[:-2], arguments[2:4] + arguments[:2] + arguments[4:],
                    arguments[:2] + arguments, arguments + ["0"], [])
        for changed in variants:
            with self.subTest(arguments=changed), patch(
                    __name__ + ".load_manifest", return_value={**original, "args": changed}):
                with self.assertRaisesRegex(ValueError, "unpaired input|complete ordered"):
                    manifest_pairs(name)

    def test_alias_boundary_carry_overflow_preservation_and_replacement(self):
        observations = [expected_projections("sequence_alias", i) for i in range(len(SEQUENCE_VECTORS))]
        self.assertEqual(observations[0][0] & 0xffff, 0)
        self.assertEqual(observations[0][3] >> 8 & 1, 1)
        self.assertEqual(observations[2][0] & 0xffff, 0x8000)
        self.assertEqual(observations[2][3] & 1, 1)
        for row, result in zip(SEQUENCE_VECTORS, observations):
            parent, source = row[:2]
            self.assertNotEqual(parent >> 32, 0)
            self.assertNotEqual(source >> 32, 0)
            self.assertEqual(result[0] >> 16, parent >> 16)
            self.assertEqual(result[1], source)
            self.assertEqual(result[2], source % (1 << 32))
            self.assertNotEqual(result[0], result[2])

    def test_chains_equal_independent_128_bit_addition_and_subtraction(self):
        carries, borrows, add_overflows, sub_overflows = set(), set(), set(), set()
        for i, (a, b, c, d) in enumerate(CHAIN_VECTORS):
            low_add, high_add, low_sub, high_sub = expected_projections("sequence_carry_borrow", i)
            left, right = (c << 64) | a, (d << 64) | b
            self.assertEqual((high_add << 64) | low_add, (left + right) % (1 << 128))
            self.assertEqual((high_sub << 64) | low_sub, (left - right) % (1 << 128))
            carries.add(int(a + b > MASK64))
            borrows.add(int(a < b))
            add_overflows.add(arithmetic(a, b)[1]["OF"])
            sub_overflows.add(arithmetic(a, b, subtract=True)[1]["OF"])
        for outcomes in (carries, borrows, add_overflows, sub_overflows):
            self.assertEqual(outcomes, {0, 1})
        self.assertEqual(expected_projections("sequence_carry_borrow", 4)[:2], (MASK64 - 1, 0))

    def test_flag_consumers_reach_both_outcomes_without_zero_upper_parents(self):
        carries = set()
        for i, (parent, source, _, _, _) in enumerate(SEQUENCE_VECTORS):
            carry = int(parent < source)
            carries.add(carry)
            replaced, preserved, selected, branch = expected_projections("sequence_flag_preserve", i)
            self.assertEqual(replaced >> 8, parent >> 8)
            self.assertEqual(replaced & 0xff, carry)
            self.assertEqual(preserved, source)
            self.assertEqual(selected, source if carry else (parent + 8) & MASK64)
            self.assertNotEqual(selected, parent)
            self.assertEqual(branch, 0xfedcba9876543210 if carry else 0x1020304050607080)
        self.assertEqual(carries, {0, 1})

    def test_shift_mask_classes_and_masked_zero_flag_consumers(self):
        self.assertEqual({row[1] & 31 for row in SHIFT_VECTORS}, {0, 1, 2, 31})
        self.assertEqual([row[1] for row in SHIFT_VECTORS[:4]], [0, 32, 64, 96])
        self.assertEqual({expected_projections("sequence_shift", i)[0] for i in range(4)}, {0x80000001})
        for flag in ("CF", "PF", "ZF", "SF"):
            self.assertEqual({arithmetic(*row[3:], subtract=True)[1][flag] for row in SHIFT_VECTORS[:4]}, {0, 1})
        self.assertEqual(expected_projections("sequence_shift", 0)[1], SHIFT_VECTORS[0][2])
        self.assertEqual(expected_projections("sequence_shift", 1)[2], 0x80000002)

    def test_join_has_full_and_partial_predecessors_and_downstream_carry(self):
        partial = []
        full = []
        for i, (parent, source, _, _, _) in enumerate(SEQUENCE_VECTORS):
            merged, consumed, preserved, _ = expected_projections("sequence_join", i)
            self.assertEqual(preserved, source)
            if parent < source:
                partial.append(i)
                self.assertEqual(merged & ~0xff00, parent & ~0xff00)
                self.assertEqual(consumed, (merged + 1) & MASK64)
            else:
                full.append(i)
                self.assertEqual(merged, source)
                self.assertEqual(consumed, source)
        self.assertTrue(partial)
        self.assertTrue(full)

    def test_stack_overlap_is_bounded_and_adjacent_source_is_preserved(self):
        for i, (parent, source, _, _, _) in enumerate(SEQUENCE_VECTORS):
            loaded, adjacent, consumed, _ = expected_projections("sequence_stack", i)
            self.assertEqual(loaded & 0xffff, parent & 0xffff)
            self.assertEqual(loaded >> 16 & 0xffff, source & 0xffff)
            self.assertEqual(loaded >> 32 & 0xffffff, parent >> 32 & 0xffffff)
            self.assertEqual(loaded >> 56, 0x5a)
            self.assertEqual(adjacent, source)
            self.assertEqual(consumed, loaded + int(parent < source))

    def test_comparator_rejects_each_declared_dependency_mutation(self):
        for control in specimen_mutations():
            with self.subTest(control=control["name"]):
                name, vector = control["specimen"], control["vector"]
                expected = Observation.from_manifest(load_manifest(name)["expected"])
                lines = expected.stdout.decode().splitlines()
                lines[4 * vector:4 * vector + 4] = [signed_decimal(value) for value in control["expected_mutant"]]
                actual = Observation(0, ("\n".join(lines) + "\n").encode(), b"")
                errors = differences(expected, actual)
                self.assertEqual(len(errors), 1)
                self.assertEqual(errors[0]["field"], "stdout")


def specimen_mutations():
    """Exact executed changes and independently predicted affected projections."""
    controls = []

    def add(label, name, vector, before, after, replacement):
        controls.append(dict(name=label, specimen=name, vector=vector, before=before,
                             after=after, expected_mutant=tuple(replacement)))

    original = list(expected_projections("sequence_alias", 0))
    original[0] ^= 1 << 40
    add("preserved-parent-bit", "sequence_alias", 0,
        "    movq %r8, %r9\n", "    movq %r8, %r9\n    movabsq $0x1122324455660000, %r9\n", original)
    original = list(expected_projections("sequence_alias", 0))
    original[0] = SEQUENCE_VECTORS[0][0]
    add("stale-full-register-consumer", "sequence_alias", 0,
        "    addw $1, %ax\n    movq %rax, %r8\n",
        "    addw $1, %ax\n    movabsq $0x11223344556677ff, %r8\n", original)
    original = list(expected_projections("sequence_carry_borrow", 0))
    original[1] = (original[1] - 1) & MASK64
    add("lost-carry", "sequence_carry_borrow", 0,
        "    adcq %r8, %rdx\n", "    addq %r8, %rdx\n", original)
    original = list(expected_projections("sequence_carry_borrow", 1))
    original[3] = (original[3] + 1) & MASK64
    add("lost-borrow", "sequence_carry_borrow", 1,
        "    sbbq %r8, %r10\n", "    subq %r8, %r10\n", original)
    parent, source = SEQUENCE_VECTORS[0][:2]
    add("intervening-flag-clobber", "sequence_flag_preserve", 0,
        "    leaq 8(%rax), %r8\n", "    leaq 8(%rax), %r8\n    cmpq %rcx, %rcx\n",
        (parent & ~0xff, source, (parent + 8) & MASK64, 0x1020304050607080))
    original = list(expected_projections("sequence_shift", 1))
    original[2] -= 1
    original[3] ^= 1
    add("masked-zero-carry-replaced", "sequence_shift", 1,
        "    shrl %cl, %eax\n", "    shrl %cl, %eax\n    clc\n", original)
    merged = source
    consumed, flags = arithmetic(0, merged, carry=1)
    add("wrong-join-predecessor", "sequence_join", 0,
        "1:\n    movb %dl, %ah\n2:\n", "1:\n    movq %rdx, %rax\n2:\n",
        (merged, consumed, source, packed_six(flags)))
    loaded = expected_projections("sequence_stack", 0)[0] & ~0xff
    consumed, flags = arithmetic(0, loaded, carry=1)
    add("corrupted-stack-byte", "sequence_stack", 0,
        "    movb $0x5a, 47(%rsp)\n", "    movb $0x5a, 47(%rsp)\n    movb $0, 40(%rsp)\n",
        (loaded, source, consumed, packed_six(flags)))
    return controls


def native_controls(report_path):
    """Actual specimen mutation experiment with the established native harness."""
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise ValueError("sequence native controls require Linux x64")
    tool_names = ("g++", "as", "nm", "objcopy", "objdump")
    if any(shutil.which(tool) is None for tool in tool_names):
        raise ValueError("sequence native controls require installed GNU C++ and binutils")
    root = SUITE.parents[1]
    assembly = SUITE / "fixtures/arithmetic/sequence_observations.S"
    harness = root / "tests/support/native_harness.cpp"
    started = time.monotonic()
    report = dict(schema="forge.cpu3d-sequence-controls.v1", status="incomplete", commands=[],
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
        values = [expected_projections(name, i)[p] for i, p in pairs]
        return Observation(0, "".join(f"{value:x}\n" for value in values).encode(), b"")

    try:
        report["toolchain"] = {tool: run(tool + "-version", [tool, "--version"]).stdout.decode() for tool in tool_names}
        with tempfile.TemporaryDirectory(prefix="forge-cpu-sequence-controls-") as temporary:
            work = Path(temporary)
            harness_object = work / "harness.o"
            run("compile-existing-harness", ["g++", "-std=c++20", "-O2", "-c", harness, "-o", harness_object])
            original = work / "sequences.o"
            run("assemble-original", ["as", "--64", "--defsym", "COFF=0", assembly, "-o", original])

            def execute(label, name, obj, pairs):
                bridge = work / (label + ".s")
                # Established CPU.3a bridge: Windows shadow space and call alignment.
                bridge.write_text(".text\n.globl forge_lifted\nforge_lifted:\n"
                    " movq %rdi, %rcx\n movq %rsi, %rdx\n subq $40, %rsp\n"
                    f" call {name}\n addq $40, %rsp\n retq\n.section .note.GNU-stack,\"\",@progbits\n")
                executable = work / label
                run("link/" + label, ["g++", harness_object, obj, bridge, "-o", executable])
                # Record actual linked instruction bytes, including the resolved
                # stack helper CALL. Relocatable object bytes alone are insufficient.
                headers = run("sections/" + label, ["objdump", "-h", executable]).stdout.decode()
                text_start = int(re.search(r"^\s*\d+\s+\.text\s+\S+\s+(\S+)", headers, re.M)[1], 16)
                symbols = run("symbols/" + label, ["nm", "--format=posix", "--print-size", executable]).stdout.decode()
                raw = work / (label + ".text")
                run("text/" + label, ["objcopy", "--only-section=.text", "-O", "binary", executable, raw])
                bodies = {}
                for line in symbols.splitlines():
                    fields = line.split()
                    if fields[0] in (name, "sequence_stack_reload"):
                        offset, extent = int(fields[2], 16) - text_start, int(fields[3], 16)
                        body = raw.read_bytes()[offset:offset + extent]
                        if offset < 0 or len(body) != extent or not extent:
                            raise ValueError("linked specimen symbol does not identify complete text")
                        bodies[fields[0]] = dict(hex=body.hex(), sha256=hashlib.sha256(body).hexdigest())
                if name not in bodies or "sequence_stack_reload" not in bodies:
                    raise ValueError("missing linked sequence or helper identity")
                vector_started = time.monotonic()
                stdin = "".join(f"{index:x} {projection:x}\n" for index, projection in pairs)
                vector_seconds = time.monotonic() - vector_started
                result = run("execute/" + label, [executable], stdin.encode())
                return Observation(result.returncode, result.stdout, result.stderr), stdin, bodies, vector_seconds

            for name in NAMES:
                pairs = manifest_pairs(name)
                actual, stdin, bodies, vector_seconds = execute(name, name, original, pairs)
                comparison_started = time.monotonic()
                errors = differences(expected_observation(name, pairs), actual)
                report["original_observations"].append(dict(name=name, inputs=pairs, stdin=stdin,
                    stdout=actual.stdout.decode(), stderr=actual.stderr.decode(), exit_code=actual.exit_code,
                    encoded_functions=bodies, input_generation_seconds=vector_seconds,
                    comparison_errors=errors, comparison_seconds=time.monotonic() - comparison_started,
                    status="mismatch" if errors else "passed"))
                if errors:
                    raise AssertionError(f"{name}: native original differs from independent expectations: {errors}")

            for control in specimen_mutations():
                label, name, vector = control["name"], control["specimen"], control["vector"]
                source = assembly.read_text()
                if source.count(control["before"]) != 1:
                    raise AssertionError("mutation no longer identifies one exact sequence")
                mutant = source.replace(control["before"], control["after"])
                path, obj = work / (label + ".s"), work / (label + ".o")
                path.write_text(mutant)
                run("assemble/" + label, ["as", "--64", "--defsym", "COFF=0", path, "-o", obj])
                pairs = [(vector, selected) for selected in range(4)]
                actual, stdin, bodies, vector_seconds = execute(label, name, obj, pairs)
                comparison_started = time.monotonic()
                errors = differences(expected_observation(name, pairs), actual)
                actual_values = tuple(int(line, 16) for line in actual.stdout.decode().splitlines())
                if actual_values != control["expected_mutant"] or len(errors) != 1 or errors[0]["field"] != "stdout":
                    raise AssertionError(f"{label}: normal execution did not expose exactly the intended dependency mutation")
                report["mutation_controls"].append(dict(control, classification="deliberate-test-control",
                    source_sha256=hashlib.sha256(mutant.encode()).hexdigest(), inputs=pairs, stdin=stdin,
                    stdout=actual.stdout.decode(), stderr=actual.stderr.decode(), exit_code=actual.exit_code,
                    encoded_functions=bodies, input_generation_seconds=vector_seconds,
                    comparison_errors=errors, comparison_seconds=time.monotonic() - comparison_started,
                    status="detected-semantic-mismatch"))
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
