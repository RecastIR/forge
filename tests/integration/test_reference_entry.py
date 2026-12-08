"""Require every Windows reference executable to end its process through ExitProcess.

Returning from a raw /entry point exits only the main thread, and an idle loader worker can keep
the process alive (docs/research/reference-process-reliability.md#findings). The fixture
generator links these executables through a process entry that passes the program entry's result
to KERNEL32!ExitProcess.
"""
from pathlib import Path
import struct
import sys
import unittest

from pe_layout import Layout

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "fixtures"))
from generate import WINDOWS_REFERENCES  # noqa: E402

FIXTURES = Path(sys.argv.pop(1)) if __name__ == "__main__" else None


def process_exit_error(data):
    """Return why the image's process entry does not end through ExitProcess, or None."""
    layout = Layout(data)
    if layout.process_exit_entry() is None:
        process = layout.u32(layout.opt + 16)
        code = layout.file_offset(process)
        return f"process entry {process:#x} is not the process-exit entry: {data[code:code + 17].hex()}"
    return None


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


if __name__ == "__main__":
    unittest.main(argv=[__file__], verbosity=2)
