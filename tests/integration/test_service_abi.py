"""Execute SDK-free Windows x64 calls against statically bound test adapters."""
import json
from pathlib import Path
import platform
import signal
import subprocess
import sys
import tempfile
import unittest

from native_inputs import verified_variants


class EnvironmentRecords(unittest.TestCase):
    def test_comparison_policy(self):
        import environment_fixture as env
        fill = b"\xa5" * 24
        value = fill[:4] + b"A\0=\0B\0\0\0" + fill[12:]
        empty = fill[:4] + b"\0\0" + fill[6:]
        raw = b"".join(env.ROW.pack(0x53100000 + i, eax, 203 if i == 4 else 0x53100000 + i, data)
                       for i, (eax, data) in enumerate(((4, fill), (4, fill), (3, value), (3, value),
                                                       (0, fill), (1, fill), (0, empty))))

        def changed(row, offset):
            pos = env.ROW.size * row + offset
            return raw[:pos] + bytes([raw[pos] ^ 1]) + raw[pos + 1:]

        for windows in (True, False):
            self.assertEqual(len(env.compare(raw, windows=windows)), 7)
            for damaged in (raw[:-1], raw + b"X", changed(0, 0), changed(1, 15), changed(1, 22),
                            changed(2, 7), changed(3, 17), changed(3, 24), changed(4, 8),
                            changed(5, 4), changed(6, 16)):
                with self.assertRaises(ValueError):
                    env.compare(damaged, windows=windows)

        # Windows short-buffer bytes and non-missing last error are observations only.
        for observed in (changed(1, 21), changed(2, 8), changed(6, 8)):
            env.compare(observed, windows=True)
            with self.assertRaises(ValueError):
                env.compare(observed, windows=False)


def run(*command):
    return subprocess.check_output(command, timeout=30)


class ServiceAbi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        module = json.loads(run(FORGE, "inspect", PE, "--format", "json"))["modules"][0]
        cls.base = module["image_base_va"]
        cls.exports = {name: entry["rva"] for entry in module["exports"] for name in entry["names"]}

    def command(self, entry, checked):
        return [LIFT, "--emit-abi-checked" if checked else "--emit-abi", PE, self.exports[entry], self.base]

    def execute(self, entry, cases, checked=False):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "module.ll"
            source.write_bytes(run(*self.command(entry, checked)))
            for ir in verified_variants(OPT, source):
                obj, exe = ir.with_suffix(".o"), ir.with_suffix(".exe")
                run(LLC, "-filetype=obj", ir, "-o", obj)
                run(*LINKER, DRIVER, ADAPTERS, obj, RUNTIME, "-o", exe)
                for a, b, expected in cases:
                    with self.subTest(entry=entry, args=(a, b), ir=ir.name):
                        child = subprocess.run([exe, str(a), str(b)], capture_output=True, timeout=10)
                        status = -signal.SIGTRAP if expected is None else 0
                        self.assertEqual((child.returncode, child.stdout), (status, expected or b""), child.stderr)

    def test_managed_environment(self):
        import environment_fixture as environment
        with tempfile.TemporaryDirectory() as tmp:
            pe = environment.assemble(Path(tmp), Path(OPT).parent)
            environment.observe(pe, FORGE)

    def test_legacy_stricmp(self):
        import stricmp_comparison as legacy
        with tempfile.TemporaryDirectory() as tmp:
            groups, raw = legacy.observe(Path(tmp), RUNTIME, LINKER)

        # Wrong signed result, errno, LastError, input, missing and extra rows.
        state = legacy.STATE.size
        first = legacy.GROUP.size + legacy.INDEX.size + state
        after = first + legacy.OUTCOME.size
        for offset in (first + 4, after, after + 4, after + 8, after + state - 1):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                legacy.compare(groups, raw[:offset] + bytes([raw[offset] ^ 1]) + raw[offset + 1:])
        for damaged in (raw[:-1], raw + b"X"):
            with self.assertRaises(ValueError):
                legacy.compare(groups, damaged)

    def test_registers_and_returns(self):
        for entry, answer in (("pair", -7 * 2**32 + 0xfffffffe), ("triple", 0x6000000000000000 - 4 + 21),
                              ("four", 0xfffffff9), ("echo_bits", -81985529216486896)):
            self.execute(entry, [(0, 0, f"{answer}\n".encode())])

    def test_stack(self):
        total = 23 + 3*29 - 5 + 7*13 - 11*17 + 13*0x7000000000000013
        signed = (total + 2**63) % 2**64 - 2**63
        self.execute("six", [(23, 29, f"S{signed}\n".encode()), (0, 29, None)])
        self.execute("bad_stack", [(1, 2, None)])

    def test_buffers_and_effects(self):
        self.execute("write_call", [(0, 0, b"W201\n"), (1, 0, b"W410\n"), (5, 0, b"W198\n"),
                                    (2, 0, None), (3, 0, None), (6, 0, None)], True)
        self.execute("write_nested", [(0, 0, b"W205\n")], True)
        for entry in ("disjoint_record", "nested_disjoint"):
            self.execute(entry, [(0, 0, b"W5\n")], True)
        self.execute("nested_optional", [(0, 0, b"W201\n"), (1, 0, b"W410\n")], True)
        self.execute("disjoint_spill", [(0, 0, b"W5\n")], True)
        self.execute("image_output", [(0, 0, b"W3\n")], True)
        self.execute("unmapped", [(1, 0, None)], True)

    def test_section_boundaries(self):
        for entry in ("counted_boundary", "counted_with_load", "fixed_boundary"):
            self.execute(entry, [(0, 0, b"W198\n")], True)
        self.execute("counted_gap", [(0, 0, None)], True)
        self.execute("tail_stack_count", [(0, 0, b"67\n")], True)
        self.execute("stack_count", [(0, 0, b"65\n"), (1, 0, b"67\n")], True)
        self.execute("zero_count", [(1, 0, b"W0\n"), (0, 0, None)], True)

    def test_utf16_extents(self):
        # The adapter writes the whole capacity; a save just past those bytes survives.
        self.execute("wide_disjoint_spill", [(0, 0, b"U5\n")], True)
        # Each extent selects every section its bytes reach, not its units.
        for entry in ("wide_boundary", "wide_name_boundary"):
            self.execute(entry, [(0, 0, b"U2\n")], True)
        # An unbounded capacity selects contiguous writable data and faults past it.
        self.execute("wide_dynamic", [(0, 0, b"U2\n"), (1, 0, b"U2\n"), (2, 0, b"U2\n"), (3, 0, None)], True)
        self.execute("wide_zero", [(0, 0, b"U2\n"), (1, 0, b"U2\n")], True)

    def test_rejections(self):
        for entry, checked, reason in (("bad_sig", False, b"vector values"),
                                       ("stale_spill", True, b"proven image/stack provenance"),
                                       ("wide_stale_spill", True, b"proven image/stack provenance"),
                                       ("wide_readonly", True, b"requires writable PE data"),
                                       ("nested_overlap", True, b"proven image/stack provenance"),
                                       ("readonly_output", True, b"requires writable PE data"),
                                       ("void_result", False, b"undefined RAX"),
                                       ("write_call", False, b"--checked-memory")):
            with self.subTest(entry=entry):
                child = subprocess.run(self.command(entry, checked), capture_output=True, timeout=10)
                self.assertEqual((child.returncode, child.stdout), (1, b""))
                self.assertIn(reason, child.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            child = subprocess.run([FORGE, "lift", PE, "--rva", self.exports["six"], "--runtime",
                                    "--signature", "i64(i64,i64)", "--output", Path(tmp) / "lifted.ll"],
                                   capture_output=True, timeout=10)
        self.assertEqual(child.returncode, 1)
        self.assertIn(b"unsupported import ForgeAbi.dll!Six", child.stderr)


if __name__ == "__main__":
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        sys.exit(77)
    FORGE, PE, OPT, LLC, LIFT, DRIVER, ADAPTERS, RUNTIME, *LINKER = sys.argv[1:]
    unittest.main(argv=[__file__], verbosity=2)
