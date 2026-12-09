"""Require every Windows reference executable to end its process through ExitProcess.

Returning from a raw /entry point exits only the main thread, and an idle loader worker can keep
the process alive (docs/research/reference-process-reliability.md#findings). The fixture
generator links these executables through a process entry that passes the program entry's result
to KERNEL32!ExitProcess.

The CI.4c lifecycle manifest is the only exception: its research fixtures keep the entry they
declare, and must never join an ordinary reference list (docs/research/entry-lifecycle-semantics.md).
"""
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

from pe_layout import Layout

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "fixtures"))
from generate import WINDOWS_REFERENCES, LIFECYCLE_MANIFEST, lifecycle_admission  # noqa: E402

FIXTURES = Path(sys.argv.pop(1)) if __name__ == "__main__" else None


def process_exit_error(data):
    """Return why the image's process entry does not end through ExitProcess, or None."""
    layout = Layout(data)
    if layout.process_exit_entry() is None:
        process = layout.u32(layout.opt + 16)
        code = layout.file_offset(process)
        return f"process entry {process:#x} is not the process-exit entry: {data[code:code + 17].hex()}"
    return None


def imported_names(data):
    return {(dll, name) for dll, name in Layout(data).imported_slots()}


# Each declared disposition names the import evidence it requires. Every fixture imports
# ExitProcess for its record-failure path, so a raw return and an explicit ExitProcess are told
# apart by the native observation (their terminal record and statuses), not by this check.
DISPOSITIONS = {
    "returns": lambda names: ("kernel32.dll", "ExitThread") not in names and ("msvcrt.dll", "exit") not in names,
    "exit-thread": lambda names: ("kernel32.dll", "ExitThread") in names,
    "exit-process": lambda names: ("kernel32.dll", "ExitThread") not in names and ("msvcrt.dll", "exit") not in names,
    "crt-exit": lambda names: ("msvcrt.dll", "exit") in names and ("msvcrt.dll", "__getmainargs") in names,
    "held": lambda names: ("kernel32.dll", "ExitThread") not in names and ("msvcrt.dll", "exit") not in names,
}


class ReferenceEntry(unittest.TestCase):
    def test_reference_executables_exit_the_process(self):
        listed = {name for path in WINDOWS_REFERENCES for name in path.read_text().split()}
        names = sorted(name for name in listed if name.endswith(".exe"))
        self.assertGreater(len(names), 100)
        for name in names:
            with self.subTest(name=name):
                self.assertIsNone(process_exit_error((FIXTURES / name).read_bytes()))

    def test_returning_entry_is_rejected(self):
        # minimal.exe is not run on Windows and keeps its returning entry: a negative control.
        error = process_exit_error((FIXTURES / "minimal.exe").read_bytes())
        self.assertRegex(error or "", "not the process-exit entry")

    def test_call_through_another_import_is_rejected(self):
        data = bytearray((FIXTURES / "crt-observe-startup.exe").read_bytes())
        layout = Layout(data)
        code = layout.file_offset(layout.u32(layout.opt + 16))
        displacement, = struct.unpack_from("<i", data, code + 13)
        struct.pack_into("<i", data, code + 13, displacement + 8)
        self.assertRegex(process_exit_error(bytes(data)) or "", "not the process-exit entry")


class LifecycleAdmission(unittest.TestCase):
    """Only the CI.4c manifest admits returning entries, and only for its own research images."""

    def setUp(self):
        self.manifest = lifecycle_admission()

    def test_observer_exits_the_process(self):
        observer = self.manifest["observer"]
        self.assertEqual(observer["disposition"], "process-exit")
        self.assertIsNone(process_exit_error((FIXTURES / observer["name"]).read_bytes()))

    def test_fixtures_keep_their_declared_entry(self):
        fixtures = [row for row in self.manifest["fixtures"] if row.get("producer", "generate.py") == "generate.py"]
        self.assertGreaterEqual(len(fixtures), 10)
        for fixture in fixtures:
            with self.subTest(name=fixture["name"]):
                data = (FIXTURES / fixture["name"]).read_bytes()
                self.assertIsNone(Layout(data).process_exit_entry(), "a lifecycle fixture must not be wrapped")
                self.assertTrue(DISPOSITIONS[fixture["disposition"]](imported_names(data)), fixture["disposition"])

    def test_dll_has_its_admitted_entry(self):
        dll = self.manifest["dll"]
        data = (FIXTURES / dll["name"]).read_bytes()
        layout = Layout(data)
        self.assertTrue(struct.unpack_from("<H", data, layout.pe + 22)[0] & 0x2000, "not a DLL")
        self.assertNotEqual(layout.u32(layout.opt + 16), 0)

    def admission_error(self, edit, ordinary=frozenset()):
        manifest = json.loads(LIFECYCLE_MANIFEST.read_text())
        edit(manifest)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "manifest.json"
            path.write_text(json.dumps(manifest))
            with self.assertRaises(ValueError) as raised:
                lifecycle_admission(path, set(ordinary))
        return str(raised.exception)

    def test_an_ordinary_reference_cannot_be_admitted(self):
        def admit_ordinary(manifest):
            manifest["fixtures"][0]["name"] = "lifecycle-crt-observe-startup.exe"
        self.assertRegex(self.admission_error(admit_ordinary, {"lifecycle-crt-observe-startup.exe"}),
                         "may not be ordinary Windows references")

    def test_ordinary_lists_cannot_name_lifecycle_images(self):
        self.assertRegex(self.admission_error(lambda manifest: None, {"lifecycle-anything.exe"}),
                         "ordinary Windows reference lists name lifecycle images")

    def test_admission_is_limited_to_lifecycle_names(self):
        def rename(manifest):
            manifest["fixtures"][0]["name"] = "minimal.exe"
        self.assertRegex(self.admission_error(rename), "must be named lifecycle-")

    def test_admission_rejects_another_schema(self):
        def reschema(manifest):
            manifest["schema"] = "forge.entry-lifecycle-fixtures.v0"
        self.assertRegex(self.admission_error(reschema), "unexpected lifecycle manifest schema")


if __name__ == "__main__":
    unittest.main(argv=[__file__], verbosity=2)
