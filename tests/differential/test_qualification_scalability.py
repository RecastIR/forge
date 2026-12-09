"""CPU.3f snapshot-reuse controls; synthetic records never qualify guest code."""

import copy
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

import qualification as q
import qualification_observations as observations
from test_qualification import CONFIGURATIONS, baseline, case, contract, outcome


class IdentitySnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        suite = self.root / "tests/differential"
        (suite / "manifests").mkdir(parents=True)
        (suite / "fixtures/test").mkdir(parents=True)
        (suite / "fixtures/test/body.c").write_text("/* synthetic source */\n")
        self.manifest = {"schema_version": 1, "id": "test/body", "description": "Synthetic identity control",
                         "source": "fixtures/test/body.c", "binary": "body.exe", "args": ["1", "2"],
                         "expected": {"exit_code": 0, "stdout": "", "stderr": ""}}
        self.manifest_path = suite / "manifests/body.json"
        self.manifest_path.write_text(json.dumps(self.manifest))
        self.definitions = [{"fixture_id": "test/body", "scope": "function", "export": "body",
                             "signature": "i64(i64,i64)", "harness": "decimal_pairs"}]
        (suite / "cases.json").write_text(json.dumps(self.definitions))
        self.source = "tests/differential/fixtures/test/body.c"
        self.record = {
            "id": "test.observer", "case": "differential/test/body", "sources": {self.source: ""},
            "manifest": {}, "definition": {"path": "tests/differential/cases.json",
                                             "configurations": {"debug": "", "release": ""}},
            "inputs_sha256": "", "observations": ["result"], "comparison_policy": "synthetic-exact",
            "scope": "Synthetic source identity only", "limitations": ["No guest execution."],
        }
        self.case = {"observations": ["result"], "comparison_policy": "synthetic-exact"}
        current = observations.owner_identities(self.record, self.root)
        self.record.update(sources=current["sources"], manifest=current["manifest"],
                           inputs_sha256=current["inputs_sha256"])
        self.record["definition"]["configurations"] = current["definitions"]

    def assess(self, record=None, root=None):
        record = self.record if record is None else record
        return observations.assess_many([record], {record["case"]: self.case}, root or self.root)[record["id"]]

    def test_batch_matches_selected_case_and_configuration_identities(self):
        other = copy.deepcopy(self.record)
        other["id"] = "test.observer.release-only"
        del other["definition"]["configurations"]["debug"]
        with mock.patch.object(observations, "load_catalog", wraps=observations.load_catalog) as reader:
            first, second = observations.owner_identities_many([self.record, other], self.root)
        self.assertEqual(reader.call_count, 1)
        self.assertEqual(first["sources"], {self.source: observations.sha256((self.root / self.source).read_bytes())})
        self.assertEqual(first["manifest"]["sha256"], observations.sha256(self.manifest_path.read_bytes()))
        self.assertEqual(first["inputs_sha256"], observations.value_digest(["1", "2"]))
        self.assertEqual(first["definitions"], {name: observations.value_digest(self.definitions[0])
                                               for name in ("debug", "release")})
        self.assertEqual(second["definitions"], {"release": first["definitions"]["release"]})
        first["sources"][self.source] = "changed returned value"
        self.assertNotEqual(first["sources"], second["sources"])

    def test_shared_source_is_read_once_per_operation_and_again_on_next_call(self):
        original = Path.read_bytes
        reads = []

        def record_read(path):
            if path == self.root / self.source:
                reads.append(path)
            return original(path)

        with mock.patch.object(Path, "read_bytes", record_read):
            observations.owner_identities_many([self.record] * 32, self.root)
            self.assertEqual(len(reads), 1)
            observations.owner_identities_many([self.record] * 32, self.root)
            self.assertEqual(len(reads), 2)

    def test_same_size_same_mtime_dirty_edit_cannot_reuse_success(self):
        self.assertEqual(self.assess()["status"], "unchanged")
        path = self.root / self.source
        previous = path.stat()
        original = path.read_bytes()
        path.write_bytes(original.replace(b"source", b"change"))
        os.utime(path, ns=(previous.st_atime_ns, previous.st_mtime_ns))
        changed = self.assess()
        self.assertEqual(changed["status"], "changed")
        self.assertIn("source:" + self.source, {row["identity"] for row in changed["changed_identities"]})
        path.write_bytes(original)
        self.assertEqual(self.assess()["status"], "unchanged")

    def test_missing_source_and_repaired_source_are_read_again(self):
        path = self.root / self.source
        original = path.read_bytes()
        # Use a separate dependency so manifest validation still succeeds.
        helper = self.root / "reference-helper.py"
        helper.write_bytes(original)
        self.record["sources"]["reference-helper.py"] = observations.sha256(original)
        self.assertEqual(self.assess()["status"], "unchanged")
        helper.unlink()
        self.assertEqual(self.assess()["status"], "changed")
        helper.write_bytes(original)
        self.assertEqual(self.assess()["status"], "unchanged")

    def test_missing_or_invalid_manifest_does_not_memoize_prior_success_or_failure(self):
        original = self.manifest_path.read_bytes()
        self.assertEqual(self.assess()["status"], "unchanged")
        self.manifest_path.write_text("{")
        with self.assertRaises(ValueError):
            self.assess()
        self.manifest_path.unlink()
        with self.assertRaises(ValueError):
            self.assess()
        self.manifest_path.write_bytes(original)
        self.assertEqual(self.assess()["status"], "unchanged")

    def test_changed_input_and_configuration_definition_are_reassessed(self):
        self.assertEqual(self.assess()["status"], "unchanged")
        self.manifest["args"].reverse()
        self.manifest_path.write_text(json.dumps(self.manifest))
        self.definitions[0]["export"] = "different_body"
        (self.root / "tests/differential/cases.json").write_text(json.dumps(self.definitions))
        changed = {row["identity"] for row in self.assess()["changed_identities"]}
        self.assertTrue({"manifest", "inputs", "definition:debug", "definition:release"} <= changed)

    def test_changed_contract_and_comparison_policy_use_the_new_context(self):
        self.assertEqual(self.assess()["status"], "unchanged")
        revised = copy.deepcopy(self.record)
        revised["sources"][self.source] = "0" * 64
        self.assertEqual(self.assess(revised)["status"], "changed")
        self.case["comparison_policy"] = "synthetic-changed-policy"
        self.assertIn("semantics:comparison_policy",
                      {row["identity"] for row in self.assess()["changed_identities"]})
        self.case["observations"] = ["different-observation"]
        self.assertIn("semantics:observations",
                      {row["identity"] for row in self.assess()["changed_identities"]})

    def test_another_root_cannot_borrow_source_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "copy"
            shutil.copytree(self.root, root)
            (root / self.source).write_text("/* distinct producer */\n")
            self.assertEqual(self.assess(root=root)["status"], "changed")
            self.assertEqual(self.assess()["status"], "unchanged")


class EvaluationContextTests(unittest.TestCase):
    def test_missing_or_failed_evidence_after_success_is_evaluated_again(self):
        document, cases = contract(), {"test/case": case()}
        reviewed = baseline(document)

        def status():
            return q.evaluate(document, cases, CONFIGURATIONS, reviewed)["forms"][0]["status"]

        self.assertEqual(status(), "qualified")
        cases["test/case"]["configurations"]["test-o2"] = outcome("failed")
        self.assertEqual(status(), "failed")
        cases["test/case"]["configurations"].pop("test-o2")
        self.assertNotEqual(status(), "qualified")
        cases["test/case"]["configurations"]["test-o2"] = outcome()
        self.assertEqual(status(), "qualified")

    def test_additional_required_configuration_cannot_reuse_success(self):
        document, cases = contract(), {"test/case": case()}
        original = baseline(document)
        self.assertEqual(q.evaluate(document, cases, CONFIGURATIONS, original)["forms"][0]["status"], "qualified")
        configurations = copy.deepcopy(CONFIGURATIONS)
        configurations["test-second-baseline"] = {"role": "target", "variant": "baseline"}
        document["forms"][0]["obligations"][0]["required_configurations"].append("test-second-baseline")
        revised = baseline(document)
        self.assertNotEqual(q.evaluate(document, cases, configurations, revised)["forms"][0]["status"], "qualified")
        with self.assertRaisesRegex(ValueError, "reviewed qualification baseline differs"):
            q.evaluate(document, cases, configurations, original)


if __name__ == "__main__":
    unittest.main()
