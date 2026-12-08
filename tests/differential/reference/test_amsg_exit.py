"""Regression checks for the fatal CRT evidence and the allowed wording differences."""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from amsg_exit import (check_forge_sweep, check_windows_reference, forge_messages, forge_stderr, PREFIX,
                       prose_frame, summarize_case, verify_windows, windows_evidence, windows_observations)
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


class CaptureFailureDiagnostics(unittest.TestCase):
    def test_stream_timeout_preserves_partial_bytes_and_original_failure(self):
        stdout, stderr = b"partial record\0", b"#|"
        for redirect in ("pipe", "file"):
            with self.subTest(redirect=redirect), tempfile.TemporaryDirectory() as tmp:
                destination = Path(tmp)
                failure = subprocess.TimeoutExpired(["probe.exe", "47"], 20,
                                                    output=stdout if redirect == "pipe" else None,
                                                    stderr=stderr if redirect == "pipe" else None)

                def launch(pe, args, wine, **streams):
                    if redirect == "file":
                        streams["stdout"].write(stdout)
                        streams["stderr"].write(stderr)
                    raise failure

                with patch("crt_streams.launch", launch), self.assertRaises(subprocess.TimeoutExpired) as caught:
                    observe_stream_case(None, 47, redirect, destination, {}, None)
                self.assertIs(caught.exception, failure)
                detail = json.loads((destination / f"{redirect}-47.timeout.json").read_bytes())
                self.assertEqual((detail["case"], detail["redirect"], detail["timeout_seconds"], detail["status"]),
                                 (47, redirect, 20, "timeout"))
                for stream, data in (("stdout", stdout), ("stderr", stderr)):
                    self.assertEqual((destination / f"{redirect}-47.{stream}").read_bytes(), data)
                    self.assertEqual(detail["streams"][stream]["sha256"], hashlib.sha256(data).hexdigest())
                    self.assertEqual(detail["streams"][stream]["size"], len(data))

    def test_private_stream_timeout_does_not_publish_raw_diagnostics(self):
        marker = b"private fatal diagnostic"
        for case in (36, 37):
            for redirect in ("pipe", "file"):
                with self.subTest(case=case, redirect=redirect), tempfile.TemporaryDirectory() as tmp:
                    destination = Path(tmp)
                    failure = subprocess.TimeoutExpired(["probe.exe", str(case)], 20,
                                                        output=marker, stderr=marker)

                    def launch(pe, args, wine, **streams):
                        if redirect == "file":
                            streams["stdout"].write(marker)
                            streams["stderr"].write(marker)
                        raise failure

                    with patch("crt_streams.launch", launch), self.assertRaises(subprocess.TimeoutExpired) as caught:
                        observe_stream_case(None, case, redirect, destination, {}, None)
                    self.assertIs(caught.exception, failure)
                    paths = list(destination.iterdir())
                    self.assertEqual([path.name for path in paths], [f"{redirect}-{case}.timeout.json"])
                    retained = paths[0].read_bytes()
                    for encoded in (marker, marker.hex().encode(), marker.decode().encode("utf-16-le")):
                        self.assertNotIn(encoded, retained)
                    self.assertFalse(any(row["retained"] for row in json.loads(retained)["streams"].values()))

    def test_stream_timeout_distinguishes_unavailable_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp)
            failure = subprocess.TimeoutExpired(["probe.exe", "47"], 20)
            with patch("crt_streams.launch", side_effect=failure), self.assertRaises(subprocess.TimeoutExpired):
                observe_stream_case(None, 47, "pipe", destination, {}, None)
            self.assertFalse((destination / "pipe-47.stdout").exists())
            self.assertFalse((destination / "pipe-47.stderr").exists())
            detail = json.loads((destination / "pipe-47.timeout.json").read_bytes())
            self.assertTrue(all(row == {"retained": False, "reason": "partial stream unavailable"}
                                for row in detail["streams"].values()))

    def test_timeout_retention_error_does_not_replace_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            failure = subprocess.TimeoutExpired(["probe.exe", "47"], 20, output=b"partial")
            console = io.StringIO()
            with (patch("crt_streams.launch", side_effect=failure),
                  patch.object(Path, "write_bytes", side_effect=OSError("destination unavailable")),
                  contextlib.redirect_stderr(console),
                  self.assertRaises(subprocess.TimeoutExpired) as caught):
                observe_stream_case(None, 47, "pipe", Path(tmp), {}, None)
            self.assertIs(caught.exception, failure)
            self.assertIn("Could not retain timeout evidence", console.getvalue())

    @staticmethod
    def windows_inputs(root):
        inputs = root / "inputs"
        inputs.mkdir()
        fixture = b"fixture executable"
        fixture_sha256 = hashlib.sha256(fixture).hexdigest()
        (inputs / "fixture.exe").write_bytes(fixture)
        manifest = f"{fixture_sha256}  fixture.exe\n".encode()
        (inputs / "SHA256SUMS").write_bytes(manifest)
        observer = root / "capture.exe"
        observer.write_bytes(b"observer executable")
        observer_sha256 = hashlib.sha256(observer.read_bytes()).hexdigest()
        historical = {"pe_sha256": {"fixture.exe": fixture_sha256, "capture.exe": "old-observer"},
                      "environment": {"dll_sha256": "dll-digest", "architecture": "AMD64", "user_ui_language": 1033},
                      "observations": {"cases": {}, "error_id_sweep": []}}
        return inputs, observer, observer_sha256, manifest, historical

    def test_amsg_failure_retains_operational_records_and_omits_prose(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs, observer, observer_sha256, manifest, historical = self.windows_inputs(root)
            destination = root / "evidence"
            marker = b"private CRT diagnostic"
            operational = b"AllocConsole: Windows error 5\r\n"
            lifecycle_record = b"child_wait=258 error=0 elapsed_ms=12000\nterminate=1 error=0 confirmed_wait=0\n"
            status = b"exit=255\r\n"
            failure = subprocess.CalledProcessError(1, ["observer", "--sweep"])
            workspaces = []

            def run(command, *, cwd, **options):
                workspaces.append(cwd)
                raw = cwd / "raw"
                (raw / "unused-console-pipe").mkdir(parents=True)
                (raw / "unused-console-pipe/launcher-stderr.bin").write_bytes(operational)
                (raw / "unused-console-pipe/lifecycle.txt").write_bytes(lifecycle_record)
                (raw / "31-pipe").mkdir()
                (raw / "31-pipe/observation.txt").write_bytes(status)
                (raw / "31-pipe/stderr.bin").write_bytes(marker)
                (raw / "31-pipe/after.utf16le").write_bytes(marker.decode().encode("utf-16-le"))
                (raw / "unneeded.exe").write_bytes(b"binary")
                aggregate = {"environment": historical["environment"],
                             "pe_sha256": {**historical["pe_sha256"], "capture.exe": observer_sha256},
                             "cases": {"31": {"pipe": {"exit_code": 255, "stderr_hex": marker.hex()}}}}
                (raw / "results.json").write_text(json.dumps(aggregate), encoding="utf-8")
                raise failure

            with (patch.dict(os.environ, {"PE_MANIFEST_SHA256": hashlib.sha256(manifest).hexdigest()}),
                  patch("amsg_exit.windows_evidence", return_value=historical),
                  patch("amsg_exit.subprocess.run", run), self.assertRaises(subprocess.CalledProcessError) as caught):
                verify_windows(inputs, observer, observer_sha256, destination)
            self.assertIs(caught.exception, failure)
            self.assertFalse(workspaces[0].exists())
            self.assertEqual((destination / "raw/unused-console-pipe/launcher-stderr.bin").read_bytes(), operational)
            self.assertEqual((destination / "raw/31-pipe/observation.txt").read_bytes(), status)
            retained = b"\n".join(path.read_bytes() for path in destination.rglob("*") if path.is_file())
            for encoded in (marker, marker.hex().encode(), marker.decode().encode("utf-16-le")):
                self.assertNotIn(encoded, retained)
            self.assertEqual({path.relative_to(destination).as_posix() for path in destination.rglob("*")
                              if path.is_file()},
                             {"failure.json", "raw/unused-console-pipe/launcher-stderr.bin",
                              "raw/unused-console-pipe/lifecycle.txt", "raw/31-pipe/observation.txt"})
            self.assertEqual((destination / "raw/unused-console-pipe/lifecycle.txt").read_bytes(), lifecycle_record)
            report = json.loads((destination / "failure.json").read_bytes())
            self.assertEqual(report["environment"], historical["environment"])
            self.assertEqual(report["pe_sha256"]["capture.exe"], observer_sha256)
            self.assertEqual(report["producer_manifest_sha256"], hashlib.sha256(manifest).hexdigest())
            records = {row["path"]: row for row in report["records"]}
            self.assertEqual(records["raw/31-pipe/stderr.bin"]["sha256"], hashlib.sha256(marker).hexdigest())
            self.assertFalse(records["raw/31-pipe/stderr.bin"]["retained"])
            self.assertEqual(report["failure"]["returncode"], 1)

    def test_amsg_reference_mismatch_still_fails_and_retains_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs, observer, observer_sha256, manifest, historical = self.windows_inputs(root)
            destination = root / "evidence"

            def run(command, *, cwd, **options):
                raw = cwd / "raw"
                raw.mkdir()
                aggregate = {"pe_sha256": {**historical["pe_sha256"], "capture.exe": observer_sha256},
                             "environment": {**historical["environment"], "architecture": "different"}}
                (raw / "results.json").write_text(json.dumps(aggregate), encoding="utf-8")
                return subprocess.CompletedProcess(command, 0)

            with (patch.dict(os.environ, {"PE_MANIFEST_SHA256": hashlib.sha256(manifest).hexdigest()}),
                  patch("amsg_exit.windows_evidence", return_value=historical),
                  patch("amsg_exit.subprocess.run", run),
                  self.assertRaisesRegex(ValueError, "reference identity changed for architecture")):
                verify_windows(inputs, observer, observer_sha256, destination)
            report = json.loads((destination / "failure.json").read_bytes())
            self.assertEqual(report["failure"]["type"], "ValueError")
            self.assertEqual(report["environment"]["architecture"], "different")

    def test_amsg_retention_failure_preserves_original_failure_and_previous_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs, observer, observer_sha256, manifest, historical = self.windows_inputs(root)
            destination = root / "evidence"
            destination.mkdir()
            sentinel = destination / "previous.txt"
            sentinel.write_bytes(b"previous failure")
            failure = subprocess.CalledProcessError(1, ["observer", "--sweep"])
            console = io.StringIO()
            with (patch.dict(os.environ, {"PE_MANIFEST_SHA256": hashlib.sha256(manifest).hexdigest()}),
                  patch("amsg_exit.windows_evidence", return_value=historical),
                  patch("amsg_exit.subprocess.run", side_effect=failure),
                  contextlib.redirect_stderr(console),
                  self.assertRaises(subprocess.CalledProcessError) as caught):
                verify_windows(inputs, observer, observer_sha256, destination)
            self.assertIs(caught.exception, failure)
            self.assertEqual(sentinel.read_bytes(), b"previous failure")
            self.assertEqual(list(destination.iterdir()), [sentinel])
            self.assertIn("Could not retain Windows fatal-probe failure evidence", console.getvalue())


if __name__ == "__main__":
    unittest.main()
