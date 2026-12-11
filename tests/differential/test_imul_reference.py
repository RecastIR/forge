"""Fail-closed controls for the raw IMUL native reference boundary (synthetic evidence)."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent / "reference"))
import imul


class NativeImulReference(unittest.TestCase):
    fixture = "imul_immediate"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.inputs, self.output = self.root / "inputs", self.root / "output"
        self.output.mkdir()
        self.revision, self.run_id, self.artifact = "a" * 40, "123-1-" + "a" * 40, "456"
        manifest_path, schema = imul.fixture_spec(self.fixture)
        manifest = imul.read(manifest_path)
        self.receipt = {"schema": schema, "revision": self.revision, "run_id": self.run_id,
                        "fixture_artifact_id": self.artifact,
                        "host": {"system": "Windows", "machine": "AMD64", "version": "synthetic"},
                        "sources": {path: imul.sha(imul.ROOT / path) for path in imul.SOURCES},
                        "manifest_sha256": imul.sha(manifest_path), "args": manifest["args"], "configurations": {}}
        for config in ("debug", "release"):
            folder = self.inputs / config
            folder.mkdir(parents=True)
            for name in (self.fixture + ".exe", "build.json", "SHA256SUMS"):
                (folder / name).write_bytes(f"synthetic {config} {name}".encode())
            life = {"schema": imul.lifecycle.SCHEMA, "platform": "win32",
                    "ownership": {"mechanism": "job-object", "limitation": None},
                    "command": ["C:\\fixtures\\" + self.fixture + ".exe", *manifest["args"]],
                    "outcome": "completed", "phase": "completed", "process_terminated": True,
                    "guest_status": 0, "errors": [], "failure_kinds": [], "timeout_seconds": 20,
                    "termination": {"deadline_expired": False, "ended_by": "guest-before-deadline"},
                    "cleanup": {"required": False, "status": "not-required",
                                "membership": {"pids": [], "complete": True, "error": None}},
                    "streams": {}, "redirection": {"stdout": "pipe", "stderr": "pipe"}}
            for stream in ("stdout", "stderr"):
                data = manifest["expected"][stream].encode()
                (self.output / f"{config}.{stream}").write_bytes(data)
                life["streams"][stream] = {"error": None, "eof_seconds": 0.01, **imul.lifecycle.digest(data)}
            self.receipt["configurations"][config] = {"inputs": imul.inputs(folder, self.fixture), "exit_code": 0, "lifecycle": life}

    def validate(self, receipt=None):
        (self.output / "receipt.json").write_text(json.dumps(receipt or self.receipt))
        return imul.validate(self.output, self.inputs, self.revision, self.run_id, self.artifact, self.fixture)

    def test_complete_synthetic_record(self):
        self.assertEqual(set(self.validate()), {"debug", "release"})

    def test_identity_and_retirement_controls(self):
        for field in ("revision", "run_id", "fixture_artifact_id", "manifest_sha256", "sources", "args"):
            with self.subTest(field=field):
                changed = copy.deepcopy(self.receipt)
                changed[field] = "incorrect"
                with self.assertRaises(ValueError):
                    self.validate(changed)
        for field, replacement in (("process_terminated", False), ("outcome", "timeout"),
                                   ("failure_kinds", ["cleanup-unconfirmed"]), ("cleanup", {}),
                                   ("ownership", {"mechanism": "unowned"})):
            with self.subTest(field=field):
                changed = copy.deepcopy(self.receipt)
                changed["configurations"]["debug"]["lifecycle"][field] = replacement
                with self.assertRaises(ValueError):
                    self.validate(changed)
        for mutate in (lambda row: row["host"].update(machine=123),
                       lambda row: row.update(configurations=["debug", "release"]),
                       lambda row: row["configurations"]["debug"]["lifecycle"]["command"].__setitem__(0, 123)):
            changed = copy.deepcopy(self.receipt)
            mutate(changed)
            with self.assertRaises(ValueError):
                self.validate(changed)
        changed = copy.deepcopy(self.receipt)
        del changed["configurations"]["release"]
        with self.assertRaises(ValueError):
            self.validate(changed)
        (self.inputs / "debug" / (self.fixture + ".exe")).write_bytes(b"substituted PE")
        with self.assertRaises(ValueError):
            self.validate()

    def test_coverage_owner_checks_stage_and_artifact_identity(self):
        import coverage_report

        self.validate()
        prefix = "imul" if self.fixture == "imul_immediate" else "memory_operands"
        outputs = {prefix + "_reference_outcome": "success", prefix + "_evidence_run_id": self.run_id,
                   prefix + "_reference_artifact_id": "789"}
        needs = {"windows-integer-reference": {"result": "success", "outputs": outputs},
                 "windows-fixtures": {"outputs": {"fixture_artifact_id": self.artifact}}}
        report = {"run_id": self.run_id, "revision": self.revision, "gate": "passed", "errors": [],
                  "qualification_outcomes": [], "cases": [
                      {"fixture_id": "arithmetic/" + self.fixture, "config": config,
                       "binary_sha256": imul.sha(self.inputs / config / (self.fixture + ".exe"))}
                      for config in ("debug", "release")]}
        valid = copy.deepcopy(report)
        coverage_report.imul_windows_reference(valid, json.dumps(needs), self.output, self.inputs, self.fixture)
        self.assertEqual(valid["gate"], "passed")
        self.assertEqual(set(valid["imul_windows"] if prefix == "imul" else
                             valid["memory_operands_windows"][self.fixture]), {"debug", "release"})
        for field, value in ((prefix + "_reference_outcome", "failure"), (prefix + "_evidence_run_id", "124-1-" + self.revision),
                             (prefix + "_reference_artifact_id", self.artifact)):
            with self.subTest(field=field):
                changed = copy.deepcopy(needs)
                changed["windows-integer-reference"]["outputs"][field] = value
                rejected = copy.deepcopy(report)
                coverage_report.imul_windows_reference(rejected, json.dumps(changed), self.output, self.inputs, self.fixture)
                self.assertEqual(rejected["gate"], "failed")
                self.assertNotIn(prefix + "_windows", rejected)
                self.assertTrue(rejected["qualification_outcomes"])

        for malformed in (None, "invalid"):
            changed = copy.deepcopy(needs)
            changed["windows-fixtures"]["outputs"] = malformed
            rejected = copy.deepcopy(report)
            coverage_report.imul_windows_reference(rejected, json.dumps(changed), self.output, self.inputs, self.fixture)
            self.assertEqual(rejected["gate"], "failed")
            self.assertNotIn(prefix + "_windows", rejected)

    def test_defined_projections_and_order_cannot_be_masked(self):
        path = self.output / "debug.stdout"
        original = path.read_text().splitlines(keepends=True)
        # Result, source, other register, full parent/upper clearing, CF, OF, RSP,
        # missing tail, duplicate and reordered records. Update stream identities
        # too, so the exact semantic comparator must detect the corruption.
        mutations = []
        for index, value in ((0, "1\n"), (1, "0\n"), (2, "0\n"),
                             (0, "4294967296\n"), (15, "1\n"), (15, "256\n"), (16, "0\n")):
            changed = list(original)
            changed[index] = value
            mutations.append(changed)
        mutations.extend((original[:-1], original + original[:1], [original[1], original[0], *original[2:]]))
        for changed in mutations:
            data = ''.join(changed).encode()
            path.write_bytes(data)
            receipt = copy.deepcopy(self.receipt)
            receipt["configurations"]["debug"]["lifecycle"]["streams"]["stdout"].update(imul.lifecycle.digest(data))
            with self.assertRaisesRegex(ValueError, "defined observation mismatch"):
                self.validate(receipt)


class NativeMemoryReference(NativeImulReference):
    fixture = "memory_and32mi"

    def test_every_exact_form_and_cross_fixture_rejection(self):
        for fixture in imul.MEMORY_FIXTURES:
            with self.subTest(fixture=fixture):
                self.fixture = fixture
                self.setUp()
                self.assertEqual(set(self.validate()), {"debug", "release"})
                for alternate in imul.MEMORY_FIXTURES:
                    if alternate != fixture:
                        with self.assertRaisesRegex(ValueError, "producer identity differs"):
                            imul.validate(self.output, self.inputs, self.revision, self.run_id,
                                          self.artifact, alternate)
                for index in (15, 16, 17, 18, 19, 20, 21):
                    path = self.output / "debug.stdout"
                    original = path.read_bytes()
                    lines = original.decode().splitlines()
                    lines[index] = str(int(lines[index]) ^ 1)
                    changed = ("\n".join(lines) + "\n").encode()
                    path.write_bytes(changed)
                    receipt = copy.deepcopy(self.receipt)
                    receipt["configurations"]["debug"]["lifecycle"]["streams"]["stdout"].update(
                        imul.lifecycle.digest(changed))
                    with self.assertRaisesRegex(ValueError, "defined observation mismatch"):
                        self.validate(receipt)
                    path.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
