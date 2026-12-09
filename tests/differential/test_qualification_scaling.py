"""Real temporary-source controls for bounded observation identity reuse.

The copied contracts below are synthetic validator fixtures. They do not supply
execution evidence, update historical contracts or qualify instructions.
"""

from collections import Counter
import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

import qualification as q
import qualification_observations as observations


class ObservationSnapshotTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        shutil.copytree(q.HERE, self.root / "tests/differential", ignore=shutil.ignore_patterns("__pycache__"))
        document = q.read_json(q.ASSOCIATIONS)
        selected = {row["observation_contract"] for form in document["forms"] for row in form["associations"]
                    if "observation_contract" in row}
        cases = {"differential/arithmetic/flag_add", "differential/arithmetic/shift_dword"}
        self.contracts = [copy.deepcopy(row) for row in document["observation_contracts"]
                          if row["id"] in selected and row["case"] in cases]
        for contract in self.contracts:
            for name in contract["sources"]:
                path = self.root / name
                if not path.exists():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(q.ROOT / name, path)
        self.original = observations.owner_identities_many(self.contracts, self.root)
        for contract, current in zip(self.contracts, self.original):
            contract.update(sources=current["sources"], manifest=current["manifest"],
                            inputs_sha256=current["inputs_sha256"])
            contract["definition"]["configurations"] = current["definitions"]
        self.cases = {row["case"]: {"observations": row["observations"],
                                    "comparison_policy": row["comparison_policy"]} for row in self.contracts}

    def assess(self):
        return observations.assess_many(self.contracts, self.cases, self.root)

    def test_shared_catalog_and_source_are_read_once_per_operation(self):
        source = "tests/differential/fixtures/arithmetic/integer_cases.S"
        calls = Counter()
        original = Path.read_bytes

        def read(path):
            calls[path] += 1
            return original(path)

        with mock.patch.object(observations, "load_catalog", wraps=observations.load_catalog) as catalog, \
                mock.patch.object(Path, "read_bytes", new=read):
            current = observations.owner_identities_many(self.contracts, self.root)
        self.assertEqual(current, self.original)
        self.assertEqual(catalog.call_count, 1)
        self.assertEqual(calls[self.root / source], 1)
        self.assertTrue(all(row["sources"][source] == self.original[0]["sources"][source] for row in current))

    def test_dirty_source_edit_is_not_hidden_by_prior_success(self):
        self.assertEqual({row["status"] for row in self.assess().values()}, {"unchanged"})
        path = self.root / "tests/differential/fixtures/arithmetic/integer_cases.S"
        raw = path.read_bytes()
        path.write_bytes(raw + b"\n# Real dirty source identity control.\n")
        self.assertEqual({row["status"] for row in self.assess().values()}, {"changed"})
        path.write_bytes(raw)
        self.assertEqual({row["status"] for row in self.assess().values()}, {"unchanged"})

    def test_missing_then_restored_source_is_rechecked(self):
        path = self.root / "tests/support/decimal_pairs.cpp"
        self.assertTrue(all(str(path.relative_to(self.root)) in row["sources"] for row in self.contracts))
        raw = path.read_bytes()
        self.assess()
        path.unlink()
        self.assertEqual({row["status"] for row in self.assess().values()}, {"changed"})
        path.write_bytes(raw)
        self.assertEqual({row["status"] for row in self.assess().values()}, {"unchanged"})

    def test_invalid_manifest_after_success_fails_and_recovery_is_fresh(self):
        path = self.root / self.contracts[0]["manifest"]["path"]
        raw = path.read_bytes()
        self.assess()
        path.write_bytes(b'{"invalid":')
        with self.assertRaises(ValueError):
            self.assess()
        path.write_bytes(raw)
        self.assertEqual({row["status"] for row in self.assess().values()}, {"unchanged"})

    def test_changed_input_and_reference_dependency_require_reassessment(self):
        contract = self.contracts[0]
        path = self.root / contract["manifest"]["path"]
        raw = path.read_bytes()
        data = json.loads(raw)
        data["args"].append("synthetic-changed-input")
        path.write_text(json.dumps(data))
        changes = self.assess()[contract["id"]]["changed_identities"]
        self.assertIn("inputs", {row["identity"] for row in changes})
        path.write_bytes(raw)
        dependency = self.root / "tests/differential/reference/run.py"
        self.assertTrue(dependency.is_file())
        dependency.write_bytes(dependency.read_bytes() + b"\n# Changed reference producer dependency.\n")
        changed = {item["identity"] for row in self.assess().values() for item in row["changed_identities"]}
        self.assertIn("source:tests/differential/reference/run.py", changed)

    def test_changed_contract_scope_is_never_accepted_from_old_identity(self):
        self.assess()
        contract = self.contracts[0]
        contract["sources"]["tests/differential/new-source.py"] = "0" * 64
        result = self.assess()[contract["id"]]
        self.assertEqual(result["status"], "changed")
        self.assertIn("source:tests/differential/new-source.py",
                      {row["identity"] for row in result["changed_identities"]})

    def test_changed_observations_or_comparison_policy_are_not_reused(self):
        self.assess()
        contract = self.contracts[0]
        self.cases[contract["case"]] = {"observations": ["synthetic-new-observation"],
                                         "comparison_policy": "synthetic-new-policy"}
        changed = {row["identity"] for row in self.assess()[contract["id"]]["changed_identities"]}
        self.assertTrue({"semantics:observations", "semantics:comparison_policy"} <= changed)

    def test_mutating_returned_facts_does_not_poison_next_operation(self):
        current = observations.owner_identities_many(self.contracts, self.root)
        current[0]["sources"].clear()
        current[0]["definitions"].clear()
        self.assertEqual(observations.owner_identities_many(self.contracts, self.root), self.original)

    def test_other_root_and_configuration_do_not_share_context(self):
        with tempfile.TemporaryDirectory() as temporary:
            other = Path(temporary) / "checkout"
            shutil.copytree(self.root, other)
            path = other / "tests/differential/fixtures/arithmetic/integer_cases.S"
            path.write_bytes(path.read_bytes() + b"\n# Other checkout.\n")
            actual = observations.owner_identities_many(self.contracts, other)
        self.assertNotEqual(actual[0]["sources"], self.original[0]["sources"])
        changed = copy.deepcopy(self.contracts[0])
        changed["definition"]["configurations"] = {"release": "0" * 64}
        selected = observations.owner_identities_many([changed], self.root)[0]
        self.assertEqual(set(selected["definitions"]), {"release"})
        self.assertEqual(selected["definitions"]["release"], self.original[0]["definitions"]["release"])

    def test_empty_operation_needs_no_owner_reads(self):
        with mock.patch.object(observations, "load_catalog") as catalog:
            self.assertEqual(observations.owner_identities_many([], self.root), [])
            self.assertEqual(observations.assess_many([], {}, self.root), {})
        catalog.assert_not_called()


if __name__ == "__main__":
    unittest.main()
