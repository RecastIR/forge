"""Module-identity and symbolization contracts, with synthetic images and a scripted cdb.

No Windows host or debugger is needed: images are built in memory and cdb is
replaced by a function that returns debugger-shaped output. Native cdb output
formats are confirmed only by the hosted reproduction workflow.
"""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import module_identity  # noqa: E402
import symbolize  # noqa: E402

HISTORICAL = HERE.parents[2] / "docs/research/reference-process-reliability/reproductions"
GUID_A = bytes(range(16))
GUID_B = bytes(range(16, 32))
IMAGE_SIZE = 0x200000
OFFSET = 0xA3EC4


def image(timestamp=0x5F5E100, size=IMAGE_SIZE, guid=GUID_A, age=1, pdb=b"ntdll.pdb", debug_size=28,
          terminate=True):
    """A minimal PE32+ file with one section holding a debug directory and an RSDS record."""
    data = bytearray(0x600)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, 0x80)
    data[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", data, 0x84, 0x8664, 1, timestamp, 0, 0, 0xF0, 0x22)
    optional = 0x98
    struct.pack_into("<H", data, optional, 0x20B)
    struct.pack_into("<II", data, optional + 56, size, 0x400)
    struct.pack_into("<I", data, optional + 108, 16)
    struct.pack_into("<II", data, optional + 112 + 6 * 8, 0x1000, debug_size)
    struct.pack_into("<8sIIII", data, optional + 0xF0, b".rdata", 0x200, 0x1000, 0x200, 0x400)
    record = b"RSDS" + guid + struct.pack("<I", age) + pdb + (b"\0" if terminate else b"")
    struct.pack_into("<IIHHIIII", data, 0x400, 0, timestamp, 0, 0, 2, len(record), 0x1000 + 28, 0x400 + 28)
    data[0x41C:0x41C + len(record)] = record
    return bytes(data)


def mapped(raw):
    """Lay a file out as the loader maps it: headers at 0, the section at its RVA."""
    memory = bytearray(0x1200)
    memory[:0x400] = raw[:0x400]
    memory[0x1000:0x1200] = raw[0x400:0x600]
    return bytes(memory)


def identity_of(raw, name="ntdll.dll"):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / name
        path.write_bytes(raw)
        return module_identity.from_file(path)


class Identity(unittest.TestCase):
    def test_file_identity_has_the_symbol_store_keys(self):
        identity = identity_of(image())
        self.assertEqual({key: identity[key] for key in ("name", "machine", "timestamp", "size_of_image")},
                         {"name": "ntdll.dll", "machine": "x64", "timestamp": 0x5F5E100, "size_of_image": IMAGE_SIZE})
        self.assertEqual(identity["codeview"], {"guid": "03020100-0504-0706-0809-0A0B0C0D0E0F", "age": 1,
                                                "pdb": "ntdll.pdb"})

    def test_mapped_and_file_images_agree(self):
        raw = image()
        memory = mapped(raw)

        def read(rva, size):
            if rva + size > len(memory):
                raise module_identity.Malformed("beyond mapping")
            return memory[rva:rva + size]

        self.assertEqual(module_identity.from_memory("NTDLL.DLL", read), identity_of(raw))

    def test_builds_differ_by_key(self):
        self.assertNotEqual(module_identity.key(identity_of(image())),
                            module_identity.key(identity_of(image(guid=GUID_B))))
        self.assertNotEqual(module_identity.key(identity_of(image())),
                            module_identity.key(identity_of(image(timestamp=1))))

    def test_malformed_images_are_rejected(self):
        raw = image()
        cases = {
            "truncated": raw[:0x90],
            "no MZ": b"ZM" + raw[2:],
            "e_lfanew out of range": raw[:0x3C] + struct.pack("<I", 0xFFFFFF00) + raw[0x40:],
            "odd debug directory": image(debug_size=27),
            "unterminated PDB name": image(pdb=b"x" * 40, terminate=False)[:0x41C + 24 + 40],
            "debug beyond image": image(size=0x1010),
        }
        for label, data in cases.items():
            with self.subTest(label), self.assertRaises(module_identity.Malformed):
                identity_of(data)

    def test_locations_parse_only_module_relative_values(self):
        self.assertEqual(module_identity.parse_location("NTDLL.dll+0xA3EC4"), ("ntdll.dll", OFFSET))
        for value in ("outside-modules", "0x7ffb8a3e3ec0", "ntdll.dll", None):
            self.assertIsNone(module_identity.parse_location(value))


def lifecycle_record(identity=None, *, schema="forge.reference-lifecycle.v2", rip=f"ntdll.dll+{OFFSET:#x}",
                     candidates=(), entry=None, dump=None):
    module = entry if entry is not None else {"name": "ntdll.dll", "identity": identity}
    process = {"image": "guest.exe", "modules": [module],
               "threads": [{"tid": 1, "rip": rip, "start": "outside-modules", "return_candidates": list(candidates)}]}
    if dump:
        process["minidump"] = {"path": dump, "size": 1}
    return {"schema": schema, "snapshot": {"processes": {"9": process}}}


def lmv(identity, symbols="pdb symbols"):
    return (f"00000001`80000000 00000001`80200000   ntdll      ({symbols})\n"
            f"    Image name: ntdll.dll\n"
            f"    Timestamp:        Fri Sep 13 2020 ({identity['timestamp']:X})\n"
            f"    ImageSize:        {identity['size_of_image']:08X}\n")


def ln_section(offset, symbol="ntdll!NtWaitForWorkViaWorkerFactory+0x14"):
    return (f"FORGE-BEGIN {offset:#x}\n(00000001`800a3eb0)   {symbol}   |  (00000001`800a3ed0)   ntdll!Next\n"
            f"FORGE-END {offset:#x}\n")


class ScriptedCdb:
    """Return debugger output per target; record every invocation."""

    def __init__(self, output=None, status=0):
        self.output = output
        self.status = status
        self.calls = []

    def __call__(self, target, symbols, commands):
        self.calls.append((Path(target), commands))
        output = self.output(Path(target), commands) if callable(self.output) else self.output
        return {"status": self.status, "output": output, "error": ""}


class Symbolization(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.evidence = self.root / "evidence"
        self.binaries = self.root / "binaries"
        self.evidence.mkdir()
        self.binaries.mkdir()
        self.identity_a = identity_of(image())
        self.identity_b = identity_of(image(guid=GUID_B, timestamp=0x60000000))

    def build(self, label, raw):
        path = self.binaries / label / "ntdll.dll"
        path.parent.mkdir()
        path.write_bytes(raw)
        return path

    def write(self, name, record):
        (self.evidence / name).write_text(json.dumps(record))

    def run_symbolizer(self, cdb):
        before = {path: path.read_bytes() for path in self.evidence.rglob("*")}
        report = symbolize.symbolize(self.evidence, cdb, "srv*cache", symbolize.Binaries([self.binaries]))
        after = {path: path.read_bytes() for path in self.evidence.rglob("*")}
        self.assertEqual(before, after, "symbolization must not modify retained evidence")
        return report

    def statuses(self, report):
        return [(location["field"], location["status"]) for row in report["records"] for location in row["locations"]]

    def test_matching_build_is_resolved(self):
        self.build("a", image())
        self.write("a.lifecycle.json", lifecycle_record(self.identity_a))
        report = self.run_symbolizer(ScriptedCdb(lmv(self.identity_a) + ln_section(OFFSET)))
        rip = report["records"][0]["locations"][0]
        self.assertEqual((rip["status"], rip["symbol"], rip["authority"]),
                         ("resolved", "ntdll!NtWaitForWorkViaWorkerFactory+0x14", "instruction-pointer"))
        self.assertEqual(report["records"][0]["sha256"],
                         hashlib.sha256((self.evidence / "a.lifecycle.json").read_bytes()).hexdigest())

    def test_mismatched_build_is_never_resolved(self):
        self.build("b", image(guid=GUID_B, timestamp=0x60000000))
        self.write("a.lifecycle.json", lifecycle_record(self.identity_a))
        cdb = ScriptedCdb("unused")
        report = self.run_symbolizer(cdb)
        self.assertEqual(report["records"][0]["locations"][0]["status"], "identity-mismatch")
        self.assertEqual(cdb.calls, [])

    def test_missing_binary_is_reported(self):
        self.write("a.lifecycle.json", lifecycle_record(self.identity_a))
        report = self.run_symbolizer(ScriptedCdb("unused"))
        self.assertEqual(report["records"][0]["locations"][0]["status"], "binary-unavailable")

    def test_each_record_uses_its_own_build(self):
        path_a = self.build("a", image())
        path_b = self.build("b", image(guid=GUID_B, timestamp=0x60000000))
        self.write("a.lifecycle.json", lifecycle_record(self.identity_a))
        self.write("b.lifecycle.json", lifecycle_record(self.identity_b))

        def output(target, commands):
            identity = self.identity_a if target == path_a else self.identity_b
            symbol = "ntdll!BuildA" if target == path_a else "ntdll!BuildB"
            return lmv(identity) + ln_section(OFFSET, symbol)

        cdb = ScriptedCdb(output)
        report = self.run_symbolizer(cdb)
        symbols = {row["path"]: row["locations"][0]["symbol"] for row in report["records"]}
        self.assertEqual(symbols, {"a.lifecycle.json": "ntdll!BuildA", "b.lifecycle.json": "ntdll!BuildB"})
        self.assertEqual(sorted(call[0] for call in cdb.calls), sorted([path_a, path_b]))

    def test_debugger_reporting_another_build_is_a_mismatch(self):
        self.build("a", image())
        self.write("a.lifecycle.json", lifecycle_record(self.identity_a))
        report = self.run_symbolizer(ScriptedCdb(lmv(self.identity_b) + ln_section(OFFSET)))
        self.assertEqual(report["records"][0]["locations"][0]["status"], "identity-mismatch")

    def test_export_symbols_are_not_resolution(self):
        self.build("a", image())
        self.write("a.lifecycle.json", lifecycle_record(self.identity_a))
        report = self.run_symbolizer(ScriptedCdb(lmv(self.identity_a, "export symbols") + ln_section(OFFSET)))
        self.assertEqual(report["records"][0]["locations"][0]["status"], "symbols-unavailable")

    def test_invalid_or_incomplete_debugger_output_fails(self):
        self.build("a", image())
        self.write("a.lifecycle.json", lifecycle_record(self.identity_a))
        cases = {"garbage": ScriptedCdb("Debugger exploded\n"),
                 "missing end marker": ScriptedCdb(lmv(self.identity_a) + f"FORGE-BEGIN {OFFSET:#x}\n(1) ntdll!X\n"),
                 "nonzero status": ScriptedCdb(lmv(self.identity_a) + ln_section(OFFSET), status=1)}
        for label, cdb in cases.items():
            with self.subTest(label):
                report = self.run_symbolizer(cdb)
                self.assertEqual(report["records"][0]["locations"][0]["status"], "symbolization-failed")

    def test_unnamed_location_is_symbols_unavailable(self):
        self.build("a", image())
        self.write("a.lifecycle.json", lifecycle_record(self.identity_a))
        empty = f"FORGE-BEGIN {OFFSET:#x}\nNo symbol found\nFORGE-END {OFFSET:#x}\n"
        report = self.run_symbolizer(ScriptedCdb(lmv(self.identity_a) + empty))
        self.assertEqual(report["records"][0]["locations"][0]["status"], "symbols-unavailable")

    def test_incomplete_captures_are_unsupported(self):
        self.build("a", image())
        records = {
            "outside": lifecycle_record(self.identity_a, rip="outside-modules"),
            "identity-error": lifecycle_record(entry={"name": "ntdll.dll", "identity_error": "OSError: denied"}),
            "no-codeview": lifecycle_record({**self.identity_a, "codeview": None}),
            "beyond-image": lifecycle_record(self.identity_a, rip="ntdll.dll+0x7fffffff"),
            "absent-module": lifecycle_record(self.identity_a, rip="kernel32.dll+0x10"),
        }
        for label, record in records.items():
            self.write(f"{label}.lifecycle.json", record)
        report = self.run_symbolizer(ScriptedCdb("unused"))
        rip = {row["path"]: row["locations"][0]["status"] for row in report["records"]}
        self.assertEqual(set(rip.values()), {"unsupported-capture"}, rip)

    def test_stack_candidates_stay_heuristic(self):
        self.build("a", image())
        self.write("a.lifecycle.json", lifecycle_record(self.identity_a, candidates=[f"ntdll.dll+{0x10:#x}"]))
        cdb = ScriptedCdb(lmv(self.identity_a) + ln_section(OFFSET) + ln_section(0x10, "ntdll!Caller+0x2"))
        report = self.run_symbolizer(cdb)
        candidate = next(location for location in report["records"][0]["locations"]
                         if location["field"] == "return_candidates[0]")
        self.assertEqual((candidate["authority"], candidate["status"]), ("heuristic-stack-candidate", "resolved"))
        self.assertEqual(len(cdb.calls), 1, "one debugger run per build")

    def test_historical_records_report_missing_identity(self):
        records = sorted(HISTORICAL.rglob("*.lifecycle.json"))
        self.assertGreaterEqual(len(records), 4)
        for number, record in enumerate(records):
            shutil.copy(record, self.evidence / f"{number:03}-{record.name}")
        cdb = ScriptedCdb("must not be called")
        self.build("a", image())
        report = self.run_symbolizer(cdb)
        statuses = {location["status"] for row in report["records"] for location in row["locations"]}
        rips = [location for row in report["records"] for location in row["locations"]
                if location["field"] == "rip" and location["location"] == "ntdll.dll+0xa3ec4"]
        self.assertEqual(statuses, {"missing-identity", "unsupported-capture"})
        self.assertEqual({location["status"] for location in rips}, {"missing-identity"})
        # Every retained record holds the stalled worker's RIP in its deadline snapshot, and again in
        # the snapshot after the diagnostic window where the record has one.
        late = sum(1 for record in records if json.loads(record.read_text()).get("late_snapshot"))
        self.assertEqual(len(report["records"]), len(records))
        self.assertEqual(sorted(location["snapshot"] for location in rips),
                         ["late_snapshot"] * late + ["snapshot"] * len(records))
        self.assertEqual(cdb.calls, [])

    def test_dump_is_checked_against_recorded_identities(self):
        self.write("a.lifecycle.json", lifecycle_record(self.identity_a, dump="guest-9.dmp"))
        (self.evidence / "guest-9.dmp").write_bytes(b"MDMP")
        cases = {"resolved": lmv(self.identity_a) + "  # Child-SP RetAddr Call Site\n",
                 "identity-mismatch": lmv(self.identity_b)}
        for status, output in cases.items():
            with self.subTest(status):
                report = self.run_symbolizer(ScriptedCdb(lambda target, commands, output=output:
                                                         output if target.suffix == ".dmp" else ""))
                self.assertEqual(report["records"][0]["dumps"][0]["status"], status)

    def test_command_line_writes_only_the_report(self):
        self.build("a", image())
        self.write("a.lifecycle.json", lifecycle_record(self.identity_a))
        scripted = {"status": 0, "output": lmv(self.identity_a) + ln_section(OFFSET), "error": ""}
        with mock.patch.object(symbolize, "run_cdb", return_value=scripted), mock.patch("sys.stdout"):
            symbolize.main([str(self.evidence), "cdb", "srv*cache", "--binaries", str(self.binaries)])
        self.assertEqual(sorted(path.name for path in self.evidence.iterdir()), ["a.lifecycle.json", "symbols.json"])
        report = json.loads((self.evidence / "symbols.json").read_text())
        self.assertEqual((report["schema"], report["summary"]), (symbolize.SCHEMA,
                                                                 {"resolved": 1, "unsupported-capture": 1}))


if __name__ == "__main__":
    unittest.main()
