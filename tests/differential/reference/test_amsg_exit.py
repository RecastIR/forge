"""Regression checks for the fatal CRT evidence and the allowed wording differences."""
import copy
import hashlib
import struct
import unittest

from amsg_exit import (check_windows_reference, forge_stderr, PREFIX, prose_frame, SWEEP_IDS,
                       summarize_case, windows_evidence, windows_observations)
from crt_streams import evidence, stream_observation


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
        with self.assertRaisesRegex(ValueError, "no standalone diagnostic expectation"):
            forge_stderr(self.row, 10)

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

    def test_sweep_inputs(self):
        arguments = sorted(number for group in self.reference["error_id_sweep"] for number in group["arguments"])
        self.assertEqual(arguments, list(SWEEP_IDS))
        with self.assertRaisesRegex(ValueError, "missing or extra"):
            windows_observations({"cases": {}, "error_id_sweep": {"0": {}}})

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
