"""Synthetic adverse controls only. Exercise the same admission functions as replay."""
import copy
import json
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import adler as a
import capture
import test_imul_reference
import test_workspace
from adler import Observation, workspace


def flip(data, offset):
    return data[:offset] + bytes([data[offset] ^ 1]) + data[offset + 1:]


class Controls(unittest.TestCase):
    def setUp(self):
        self.expected = a.identity("synthetic", "Debug", "baseline", "a" * 64)
        self.rows = [(case, 0, initial, struct.pack("<II", 0, entry["checksum"]) + initial[8:])
                     for (case, initial), entry in zip(a.INPUTS, a.CORPUS["cases"], strict=True)]
        self.ref = Observation(0, workspace.a1_wire(self.rows), b"")
        self.receipt = dict(identity=self.expected.copy(), host=dict(system="Darwin", machine="arm64",
                            version="synthetic"), retirement=dict(status="confirmed", direct_reaped=True,
                            group_empty=True, returncode=0, errors=[], exit_observed=True, group=123))
        self.events = test_workspace.lifecycle(10)

    def admit(self, stream=None):
        actual = Observation(0, workspace.encode(self.rows) if stream is None else stream, b"")
        life = "\n".join(map(json.dumps, self.events))
        wire = a.native_wire(actual, self.receipt, self.expected, life, [(0x140008000, 11616, 3)])
        return a.compare(self.ref, wire)

    def test_complete_and_independent_return(self):
        self.assertEqual(len(self.admit()), 10)
        case, _, before, after = self.rows[1]
        self.rows[1] = case, 1, before, after
        with self.assertRaisesRegex(ValueError, "driver status"):
            self.admit()

    def test_checksum_bit_16_with_exit_and_low_byte_unchanged(self):
        case, value, before, after = self.rows[1]
        changed = flip(after, 6)
        self.assertEqual(after[4], changed[4])
        self.rows[1] = case, value, before, changed
        with self.assertRaisesRegex(ValueError, "same-PE comparison"):
            self.admit()
        with self.assertRaisesRegex(ValueError, "checksum"):
            a.verify_wire(Observation(0, workspace.a1_wire(self.rows), b""))

    def test_fields(self):
        case, value, before, after = self.rows[1]  # length 1
        for name, offset in (("stored", 0), ("leading", 8), ("consumed", 40),
                             ("unused", 41), ("trailing", 11151), ("reserved", 11183)):
            self.rows[1] = case, value, before, flip(after, offset)
            message = "driver status" if name == "stored" else "guard or reserved"
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, message):
                self.admit()
        self.rows[1] = case, value, self.rows[0][2], after
        with self.assertRaisesRegex(ValueError, "initialization snapshot"):
            self.admit()

    def test_record_set(self):
        for kind, records in (("native", workspace.encode(self.rows).splitlines(keepends=True)),
                              ("wire", [self.ref.stdout[i:i+11195] for i in range(0, 111950, 11195)])):
            for name, changed in (("missing", records[:-1]), ("truncated", [*records[:-1], records[-1][:-1]]),
                                  ("duplicate", [records[0], *records[:-1]]), ("order", records[::-1])):
                with self.subTest(kind=kind, fault=name), self.assertRaises(ValueError):
                    stream = b"".join(changed)
                    if kind == "native":
                        self.admit(stream)
                    else:
                        a.verify_wire(Observation(0, stream, b""))

    def test_identity(self):
        for field in self.expected:
            self.receipt["identity"] = dict(self.expected, **{field: "wrong"})
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "identity"):
                self.admit()
        self.receipt["identity"] = self.expected.copy()
        self.receipt["host"]["machine"] = "x86_64"
        with self.assertRaisesRegex(ValueError, "host"):
            self.admit()

    def test_settlement_and_backing(self):
        self.receipt["retirement"]["status"] = "unconfirmed"
        with self.assertRaisesRegex(ValueError, "retirement"):
            self.admit()
        self.receipt["retirement"]["status"] = "confirmed"
        self.events[4]["size"] -= 1
        with self.assertRaisesRegex(ValueError, "descriptor"):
            self.admit()
        self.events.pop()
        with self.assertRaisesRegex(ValueError, "lifecycle"):
            self.admit()

    def test_manifest_requires_external_digest_and_exact_job(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for config in a.PES:
                (root / config).mkdir()
            stream = root / "Debug/stdout.bin"
            stream.write_bytes(self.ref.stdout)
            manifest = root / "manifest.json"
            a.write(manifest, dict(mode="windows", run="synthetic", files=a.inventory(root)))
            digest = a.sha(manifest)
            a.verify_bundle(root, "windows", "synthetic", digest)
            for role, run, expected in (("mac", "synthetic", digest), ("windows", "other", digest),
                                        ("windows", "synthetic", "a" * 64)):
                with self.assertRaises(ValueError):
                    a.verify_bundle(root, role, run, expected)
            stream.write_bytes(self.ref.stdout[:-1])
            with self.assertRaisesRegex(ValueError, "raw inventory"):
                a.verify_bundle(root, "windows", "synthetic", digest)

    def test_macho_rejects_wrong_architecture_and_kind(self):
        with TemporaryDirectory() as temp:
            product = Path(temp) / "header"
            for cpu, kind in ((0x1000007, 2), (0x100000c, 1)):
                product.write_bytes(struct.pack("<IIII", 0xfeedfacf, cpu, 0, kind))
                with self.assertRaisesRegex(ValueError, "Mach-O"):
                    capture.macho(product, 2)

    def test_windows_admission(self):
        fixture = test_imul_reference.NativeImulReference()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        life = fixture.receipt["configurations"]["debug"]["lifecycle"]
        life["command"] = [r"C:\Debug-1\bin\a1_adler32.exe"]
        life["streams"]["stdout"].update(a.imul.lifecycle.digest(self.ref.stdout))
        expected = a.identity("synthetic", "Debug", "windows", a.PES["Debug"])
        row = dict(identity=expected.copy(), host=fixture.receipt["host"], lifecycle=life)
        a.windows(self.ref, row, expected)
        folder = fixture.root / "Debug"
        folder.mkdir()
        a.write(folder / "receipt.json", dict(row, stage="completed", seconds=0.2, exit_code=0,
                                               deadline=20, command=life["command"]))
        (folder / "stdout.bin").write_bytes(self.ref.stdout)
        (folder / "stderr.bin").write_bytes(b"")
        self.assertEqual(a.reference(fixture.root, "synthetic", "Debug"), self.ref)
        for field in ("pe", "run", "configuration", "observer", "corpus", "product"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "identity"):
                a.windows(self.ref, dict(row, identity=dict(expected, **{field: "wrong"})), expected)
        for offset, field in ((8, "return"), (12, "stored"), (18, "checksum"), (20, "guards"),
                              (52, "payload"), (11194, "guards")):
            changed = Observation(0, flip(self.ref.stdout, offset), b"")
            receipt = copy.deepcopy(row)
            receipt["lifecycle"]["streams"]["stdout"].update(a.imul.lifecycle.digest(changed.stdout))
            with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, field):
                a.windows(changed, receipt, expected)
        with self.assertRaisesRegex(ValueError, "host"):
            a.windows(self.ref, dict(row, host=dict(row["host"], system="Linux")), expected)
        life["cleanup"]["membership"]["complete"] = False
        with self.assertRaisesRegex(ValueError, "retirement"):
            a.windows(self.ref, row, expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
