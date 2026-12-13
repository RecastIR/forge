"""Protocol controls only. The synthetic rows deliberately do not implement _stricmp."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import capture
import corpus
import lifecycle

DLL = r"C:\Windows\System32\msvcrt.dll"
IMAGE = {"machine": "x64", "timestamp": 111, "size_of_image": 65536}
PE = None


def wire(group, *, handler=0, exception=False, dll=DLL):
    active = b"English_United States.1252" if group == 2 else b"C"
    result = bytearray(capture.HEADER.pack(
        0x31494353, group, 7 << 16, 1, 111, 65536, 4096, 8192, 12288, handler,
        dll.encode("utf-16-le"), b"C", active))
    cases = corpus.VALID + corpus.INVALID
    for i in corpus.indices(group):
        case = cases[i]
        result += capture.BEFORE.pack(i, 0x43210000 + i, 71 + i % 11, case.left, case.right)
        if exception:
            return result
        result += capture.AFTER.pack(i, 123, -2, -2147483648 + i, 1, case.left, case.right)
    return result + active.ljust(64, b"\0")


def child(data, status=42):
    process = subprocess.CompletedProcess(["probe.exe"], status, bytes(data), b"")
    process.lifecycle = dict(
        schema=lifecycle.SCHEMA, platform="win32", ownership=dict(mechanism="job-object"),
        phase="completed", outcome="completed", process_terminated=True, guest_status=status,
        termination=dict(ended_by="guest-before-deadline", deadline_expired=False),
        errors=[], failure_kinds=[],
        cleanup=dict(status="not-required", membership=lifecycle.Membership((), True, None).summary()),
        streams={name: dict(error=None, eof_seconds=0.1, **lifecycle.digest(getattr(process, name)))
                 for name in ("stdout", "stderr")})
    return process


class Protocol(unittest.TestCase):
    def test_corpus(self):
        self.assertEqual(len(corpus.VALID), 2058)
        self.assertEqual(len({row.name for row in corpus.VALID}), len(corpus.VALID))
        for other in (0, 65, 97, 127, 128, 255):
            self.assertEqual({case.left[2] for case in corpus.VALID
                              if case.name.startswith("byte-") and case.right[2] == other},
                             set(range(256)))
        for case in corpus.VALID:
            self.assertIn(0, case.left[case.first:])
            self.assertIn(0, case.right[case.second:])
        for index, case in enumerate(corpus.INVALID, 3):
            self.assertEqual(corpus.GROUPS[index], case.name)
            self.assertEqual(list(corpus.indices(index)), [len(corpus.VALID) + index - 3])

    def test_complete_groups_preserve_signed_bits_and_effects(self):
        for group in range(len(corpus.GROUPS)):
            with self.subTest(group=group):
                record = capture.decode(child(wire(group, handler=16384)), group, DLL, IMAGE)
                rows = record["rows"]
                self.assertEqual(len(rows), len(corpus.indices(group)))
                for row in rows:
                    self.assertEqual(row["after"]["result"], -2147483648 + row["index"])
                    self.assertEqual(row["after"]["errno"], -2)
                    self.assertEqual(row["after"]["last_error"], 123)
                    self.assertEqual(row["after"]["callbacks"], 1)

    def test_fault_requires_isolated_precall(self):
        status = capture.ACCESS_VIOLATION
        result = capture.decode(child(wire(3, exception=True), status), 3, DLL, IMAGE)
        self.assertEqual(result["status"], status)
        self.assertIsNone(result["final"])
        self.assertNotIn("after", result["rows"][0])
        for group, raw, code in ((0, wire(0, exception=True), status), (3, wire(3), status),
                                 (3, wire(3, exception=True), 42), (3, wire(3), 1),
                                 (3, wire(3, exception=True)[:-1], status)):
            with self.assertRaises(ValueError):
                capture.decode(child(raw, code), group, DLL, IMAGE)

    def test_bad_module_or_locale(self):
        for data in (wire(3, dll=r"C:\Windows\System32\ucrtbase.dll"), wire(4),
                     wire(3, handler=65536), wire(3, handler=4096)):
            with self.assertRaises(ValueError):
                capture.decode(child(data), 3, DLL, IMAGE)
        with self.assertRaises(ValueError):
            capture.decode(child(wire(3)), 3, DLL, dict(IMAGE, timestamp=112))
        with self.assertRaises(ValueError):
            capture.decode(child(wire(corpus.HANDLER)), corpus.HANDLER, DLL, IMAGE)

    def test_bad_size_sequence_sentinel_or_seed(self):
        raw = wire(3)
        for size in (0, 688, 688 + 44, len(raw) - 1):
            with self.assertRaises(ValueError):
                capture.decode(child(raw[:size]), 3, DLL, IMAGE)
        for offset in (0, 4, 16, 560, 624, 688, 692, 696, 700, 731, 732, len(raw) - 64):
            altered = raw.copy()
            altered[offset] ^= 1
            with self.assertRaises(ValueError):
                capture.decode(child(altered), 3, DLL, IMAGE)
        for malformed in (raw + b"\0", raw[:-64] + raw[688:]):
            with self.assertRaises(ValueError):
                capture.decode(child(malformed), 3, DLL, IMAGE)

    def test_missing_or_duplicated_matrix_row(self):
        raw = wire(0)
        for altered in (raw[:688] + raw[784:], raw[:784] + raw[688:]):
            with self.assertRaises(ValueError):
                capture.decode(child(altered), 0, DLL, IMAGE)

    def test_bad_lifecycle_or_stream(self):
        for change in (dict(guest_status=0), dict(outcome="timeout"), dict(process_terminated=False),
                       dict(cleanup=dict(status="unconfirmed")), dict(ownership=dict(mechanism="none")),
                       dict(errors=["observer error"]), dict(platform="linux")):
            proc = child(wire(3))
            proc.lifecycle.update(change)
            with self.assertRaises(ValueError):
                capture.decode(proc, 3, DLL, IMAGE)
        proc = child(wire(3))
        proc.lifecycle["streams"]["stdout"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            capture.decode(proc, 3, DLL, IMAGE)

    def test_producer_identity(self):
        self.assertEqual(capture.check_producer(PE), capture.digest(PE))
        with TemporaryDirectory() as tmp:
            changed = Path(tmp) / "probe.exe"
            changed.write_bytes(PE.read_bytes() + b"x")
            with self.assertRaisesRegex(ValueError, "wrong probe"):
                capture.check_producer(changed)


class Campaign(unittest.TestCase):
    def simulate(self, tmp, launch):
        dll = tmp / "System32/msvcrt.dll"
        dll.parent.mkdir()
        dll.write_bytes(b"synthetic file")
        with (patch.dict(os.environ, {"SystemRoot": str(tmp), "FORGE_WINE": ""}),
              patch.object(capture.platform, "platform", return_value="synthetic"),
              patch.object(capture.platform, "machine", return_value="AMD64"),
              patch.object(capture.sys, "platform", "win32"),
              patch.object(capture.module_identity, "from_file", return_value=IMAGE),
              patch.object(lifecycle, "run", side_effect=launch)):
            capture.observe(PE, tmp / "result")

    def test_owned_sequence_with_optional_handler(self):
        for handler in (0, 16384):
            with TemporaryDirectory() as tmp:
                root = Path(tmp)
                calls = []

                def mock_launch(argv, timeout, **options):
                    self.assertEqual((argv, timeout), ([PE], 20))
                    group = ord(options["env"]["FORGE_STRICMP_GROUP"]) - 65
                    calls.append(group)
                    return child(wire(group, handler=handler, dll=str(root / "System32/msvcrt.dll")))

                self.simulate(root, mock_launch)
                record = json.loads((root / "result/observations.json").read_bytes())
                self.assertEqual(record["handler_available"], bool(handler))
                self.assertEqual(calls, list(range(len(corpus.GROUPS) if handler else corpus.HANDLER)))
                self.assertEqual([r["group"] for r in record["groups"]], list(corpus.GROUPS[:len(calls)]))

    def test_failed_child_never_publishes_campaign(self):
        for failure in (lifecycle.ObserverFailure("failed", {"phase": "ownership"}),
                        lifecycle.LifecycleTimeout(["probe"], 20, b"partial", b"trace", {"phase": "timeout"})):
            with TemporaryDirectory() as tmp:
                root = Path(tmp)
                with self.assertRaises(type(failure)):
                    self.simulate(root, failure)
                self.assertFalse((root / "result/observations.json").exists())
                detail = root / "result/startup/lifecycle.json"
                self.assertEqual(json.loads(detail.read_bytes()), failure.lifecycle)
                if isinstance(failure, lifecycle.LifecycleTimeout):
                    self.assertEqual((detail.parent / "stdout.bin").read_bytes(), b"partial")
                    self.assertEqual((detail.parent / "stderr.bin").read_bytes(), b"trace")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: test_capture.py PROBE_EXE")
    PE = Path(sys.argv.pop()).resolve()
    unittest.main(verbosity=2)
