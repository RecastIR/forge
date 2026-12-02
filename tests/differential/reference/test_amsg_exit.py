"""Regression checks for the fatal CRT evidence and the allowed wording differences."""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from amsg_exit import (check_forge_sweep, check_windows_reference, forge_messages, forge_stderr, PREFIX,
                       prose_frame, summarize_case, windows_evidence, windows_observations)
from crt_streams import evidence, observe, observe_stream_case, stream_digest, stream_observation


class FatalCrtEvidence(unittest.TestCase):
    def setUp(self):
        self.reference = windows_evidence()["observations"]
        self.row = self.reference["cases"]["31"]["pipe"]

    def test_explicit_native_wording_and_exact_fragments(self):
        message = forge_stderr(self.row, 31)
        self.assertEqual(prose_frame(31, message), self.row["stderr_frame"])
        self.assertNotEqual(hashlib.sha256(message).hexdigest(), self.row["stderr"]["sha256"])
        self.assertEqual(forge_stderr(self.reference["cases"]["-1"]["pipe"], -1), PREFIX)
        self.assertEqual(forge_stderr(self.reference["cases"]["unused"]["pipe"], None), b"")

    def test_reference_probe_mismatches(self):
        check_windows_reference(copy.deepcopy(self.reference), self.reference)
        for field in ("exit_code", "stderr", "stderr_frame", "stdout_hex"):
            with self.subTest(field=field):
                observed = copy.deepcopy(self.reference)
                del observed["cases"]["31"]["pipe"][field]
                with self.assertRaisesRegex(ValueError, "case 31"):
                    check_windows_reference(observed, self.reference)
        observed = copy.deepcopy(self.reference)
        observed["error_id_sweep"].pop()
        with self.assertRaisesRegex(ValueError, "sweep differs"):
            check_windows_reference(observed, self.reference)

    def test_different_wording_changes_reference_digest(self):
        first = PREFIX + b"R6031\r\n- Sample line.\nSecond line.\r\n"
        second = first.replace(b"Sample", b"Edited")
        observed = [summarize_case({"exit_code": 255, "stderr_hex": data.hex()}, 31)
                    for data in (first, second)]
        self.assertEqual(observed[0]["stderr_frame"], observed[1]["stderr_frame"])
        self.assertNotEqual(observed[0]["stderr"], observed[1]["stderr"])
        for bad in (first.replace(b"R6031", b"R6008"),
                    first.replace(b"- ", b"", 1), first.replace(b".\n", b".\r\n"),
                    first + b"extra", first.replace(b"Sample line.", b"")):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "framing"):
                prose_frame(31, bad)

    def test_forge_signed_sweep(self):
        check_forge_sweep(self.reference)
        messages = forge_messages()
        for number, old, new, error in (("33", ".\n", ".\r\n", "framing"),
                                        ("252", "\r\n", "\n", "exact stderr"),
                                        ("unknown", "error ", "error", "exact stderr")):
            with self.subTest(number=number), patch.dict(messages, {number: messages[number].replace(old, new)}):
                with self.assertRaisesRegex(ValueError, error):
                    check_forge_sweep(self.reference)

    def test_sweep_rejects_missing_and_duplicate_inputs(self):
        with self.assertRaisesRegex(ValueError, "missing or extra"):
            windows_observations({"cases": {}, "error_id_sweep": {"0": {}}})
        for change in ("missing", "duplicate"):
            observed = copy.deepcopy(self.reference)
            if change == "missing":
                del observed["cases"]["-2147483648"]
            else:
                observed["error_id_sweep"][0]["arguments"].append(0)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "signed Windows fatal inputs"):
                check_forge_sweep(observed)
        for field, value in (("exit_code", 42), ("stdout_hex", "4d")):
            observed = copy.deepcopy(self.reference)
            observed["error_id_sweep"][0][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "exit code or stdout"):
                check_forge_sweep(observed)

    def test_windows_stream_capture_rejects_stale_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp)
            legacy = destination / "file-36.stderr"
            legacy.write_bytes(b"old private capture")
            with self.assertRaises(FileExistsError):
                observe(destination / "unused-inputs", destination)
            self.assertEqual(list(destination.iterdir()), [legacy])
            self.assertEqual(legacy.read_bytes(), b"old private capture")

    def test_windows_fatal_records_are_checked_before_publication(self):
        marker = b"private!"
        for case in (36, 37):
            expected = evidence("windows")["cases"][str(case)]
            records = b"".join(struct.pack("<12Q", *record) for record in expected["records"])
            for boundary, log in (("valid", records), ("short", records[:-96]),
                                  ("overlap", records[:-len(marker)] + marker),
                                  ("displaced", marker + records)):
                stdout, stderr = (b"M", log + marker) if case == 36 else (log, marker)

                def launch(pe, args, wine, **streams):
                    if "stdout" in streams:
                        streams["stdout"].write(stdout)
                        streams["stderr"].write(stderr)
                    return subprocess.CompletedProcess(args, 255, stdout, stderr)

                for redirect in ("pipe", "file"):
                    context = self.subTest(case=case, boundary=boundary, redirect=redirect)
                    with context, tempfile.TemporaryDirectory() as tmp:
                        destination = Path(tmp)
                        console = io.StringIO()
                        with (patch("crt_streams.launch", launch), contextlib.redirect_stdout(console),
                              contextlib.redirect_stderr(console)):
                            if boundary == "valid":
                                row = observe_stream_case(None, case, redirect, destination, expected, None)
                                self.assertEqual(json.loads(json.dumps(row)), {
                                    "status": 255, "records": expected["records"],
                                    "output": stream_digest(stdout if case == 36 else stderr),
                                    "log_suffix": stream_digest(marker) if case == 36 else "",
                                })
                                for encoding in (marker.decode(), marker.hex(), str(int.from_bytes(marker, "little"))):
                                    self.assertNotIn(encoding, console.getvalue())
                            else:
                                with self.assertRaises(ValueError) as failure:
                                    observe_stream_case(None, case, redirect, destination, expected, None)
                                self.assertEqual(str(failure.exception),
                                                 f"{redirect}-{case}: fatal CRT stream record prefix differs")
                                self.assertEqual(console.getvalue(), "")
                        self.assertEqual(list(destination.iterdir()), [])

    def test_stream_case_37_requires_empty_record_suffix(self):
        row = evidence("windows")["cases"]["37"]
        records = b"".join(struct.pack("<12Q", *record) for record in row["records"])
        diagnostic = b"example diagnostic"
        observed = stream_observation(37, 255, records, diagnostic, row, False)
        self.assertEqual(observed["log_suffix"], "")
        self.assertIn(hashlib.sha256(diagnostic).hexdigest(), observed["output"])
        self.assertNotIn(diagnostic.hex(), observed["output"])
        with self.assertRaisesRegex(ValueError, "unexpected bytes"):
            stream_observation(37, 255, records + b"extra", diagnostic, row, False)


if __name__ == "__main__":
    unittest.main()
