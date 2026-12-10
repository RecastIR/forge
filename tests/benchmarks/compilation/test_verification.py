"""Hermetic identity and observer-qualification controls; no Git history or native work."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from zipfile import ZipFile

import contracts
from evidence_fixtures import synthetic_build1a_history_sources, synthetic_history_sources
import verify


ARCHIVES = verify.ROOT / "docs/research/compilation-scalability"
FINAL = ARCHIVES / "native-a36f45f-observer-qualification.zip"


def reviewed_source_fixture(template):
    manifest = copy.deepcopy(template)
    manifest["measurement_revision"] = "f" * 40
    names = set(manifest["producer_sha256"]) | set(contracts.BUILD1A_PRODUCERS)
    sources = synthetic_build1a_history_sources(names)
    manifest["producer_sha256"] = {
        name: hashlib.sha256(sources[f"{contracts.PRODUCER_DIRECTORY}/{name}"]).hexdigest() for name in names}
    manifest["source_sha256"] = dict(contracts.BUILD1A_SOURCE_CONTRACT)
    return manifest, sources


class HistoricalContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(FINAL) as archive:
            cls.manifest = json.loads(archive.read("manifest.json"))
            cls.capture = json.loads(archive.read("capture.json"))
            cls.results = json.loads(archive.read("results.json"))
            cls.provenance = {path: archive.read(path) for path in cls.capture["provenance"].values()}

    def test_old_observer_hash_cannot_downgrade_a_new_revision(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["measurement_revision"] = "f" * 40
        manifest["producer_sha256"]["measure.py"] = next(iter(contracts.LEGACY_OBSERVERS.values()))
        with self.assertRaisesRegex(ValueError, "observer producer contract"):
            contracts.resolve_contract(manifest)

    def test_producer_digest_must_select_an_existing_contract(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["producer_sha256"]["run.py"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "unqualified compilation producer contract"):
            contracts.resolve_contract(manifest)

    def test_historical_vocabulary_is_independent_of_current_compiler(self):
        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(contracts, "ROOT", Path(temporary)):
            contract = contracts.resolve_contract(self.manifest)
        self.assertIn("NATIVE_LINK_FAILED", contract["diagnostics"])
        self.assertNotIn("NATIVE_ARTIFACT_INCOMPATIBLE", contract["diagnostics"])
        self.assertFalse(contract["committed_source_contract_verified"])

    def test_missing_or_altered_historical_source_fixture_fails(self):
        raw = contracts.SOURCE_FIXTURE.read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "source-fixture.zip"
            with mock.patch.object(contracts, "SOURCE_FIXTURE", path):
                with self.assertRaisesRegex(ValueError, "source fixture unavailable"):
                    contracts.resolve_contract(self.manifest)
                path.write_bytes(raw[:-1])
                with self.assertRaisesRegex(ValueError, "source fixture digest mismatch"):
                    contracts.resolve_contract(self.manifest)

    def test_hosted_contract_distinguishes_workflow_values_from_historical_defaults(self):
        contract = contracts.resolve_contract(self.manifest, hosted_workflow=contracts.CALIBRATION_WORKFLOW)
        matrix = contract["hosted_matrix"]
        self.assertFalse(matrix["committed_workflow_verified"])
        self.assertEqual(matrix["workflow_values"]["sizes"], "1000,3000,10000,100000,1000000")
        self.assertEqual(matrix["workflow_values"]["repetitions"], 3)
        self.assertEqual(matrix["producer_defaults"]["repeat_max_target"], 10000)
        self.assertEqual(matrix["producer_defaults"]["mode"], "native")
        self.assertEqual(matrix["producer_sha256"]["run.py"], self.manifest["producer_sha256"]["run.py"])
        self.assertEqual(matrix["optimization_configurations"], ["O0", "O2"])
        self.assertEqual(contract["calibration"]["targets"], [1000, 10000])
        self.assertEqual(contract["calibration"]["repetitions"], 3)

    def test_unknown_hosted_workflow_cannot_select_a_known_configuration(self):
        with self.assertRaisesRegex(ValueError, "unqualified native compilation workflow"):
            contracts.resolve_contract(self.manifest, hosted_workflow=".github/workflows/unreviewed.yml")

    def test_unknown_revision_cannot_reuse_historical_helpers(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["measurement_revision"] = "f" * 40
        with self.assertRaisesRegex(ValueError, "unqualified compilation producer"):
            contracts.resolve_contract(manifest, hosted_workflow=contracts.CALIBRATION_WORKFLOW)

    def test_unknown_workflow_bytes_cannot_reuse_the_historical_contract(self):
        for historical in (True, False):
            with self.subTest(historical=historical):
                if historical:
                    manifest = copy.deepcopy(self.manifest)
                    sources = synthetic_history_sources(manifest["producer_sha256"])
                    manifest["producer_sha256"] = {
                        name: hashlib.sha256(sources[f"{contracts.PRODUCER_DIRECTORY}/{name}"]).hexdigest()
                        for name in manifest["producer_sha256"]}
                else:
                    manifest, sources = reviewed_source_fixture(self.manifest)
                sources[contracts.CALIBRATION_WORKFLOW] += b"# Unknown workflow configuration\n"
                history = mock.Mock(spec=["read_many"])
                history.read_many.side_effect = lambda revision, paths: {path: sources[path] for path in paths}
                expected = "historical workflow differs" if historical else "unqualified native calibration workflow"
                # Both paths use their actual pinned source/helper identities.
                # The workflow mutation must fail after source binding succeeds.
                with self.assertRaisesRegex(ValueError, expected):
                    contracts.resolve_contract(manifest, history, hosted_workflow=contracts.CALIBRATION_WORKFLOW)

    def test_committed_compiler_profile_contract_is_checked(self):
        manifest, sources = reviewed_source_fixture(self.manifest)

        def read_many(revision, paths):
            self.assertEqual(revision, manifest["measurement_revision"])
            return {path: sources[path] for path in paths}

        # Exercise the contract boundary through an explicit in-memory history
        # reader. Historical object availability belongs to the separate suite.
        history = mock.Mock(spec=["read_many"])
        history.read_many.side_effect = read_many
        self.assertTrue(contracts.resolve_contract(manifest, history)["committed_source_contract_verified"])
        sources["compiler/src/compilation_profile.cpp"] = b"changed profile semantics"
        with self.assertRaisesRegex(ValueError, "unqualified compiler observation contract"):
            contracts.resolve_contract(manifest, history)

    def test_ledger_rejects_another_measurement_revision_or_workflow(self):
        for location, key, value in ((None, "measurement_revision", "f" * 40),
                                     ("run", "id", 47963698835),
                                     ("artifact", "id", 16126253466)):
            capture = copy.deepcopy(self.capture)
            (capture if location is None else capture[location])[key] = value
            with self.subTest(location=location), self.assertRaisesRegex(ValueError, "execution ledger"):
                verify.ledger_identity(capture)

    def test_artifact_api_cannot_be_reassigned_to_another_run_after_rehashing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            capture = copy.deepcopy(self.capture)
            for relative, raw in self.provenance.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            path = root / capture["provenance"]["artifact"]
            artifact = json.loads(path.read_text())
            artifact["workflow_run"]["id"] += 1
            path.write_text(json.dumps(artifact))
            capture["retained_file_sha256"][str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, "artifact API identity"):
                verify.provenance_records(root, capture, contracts.resolve_contract(self.manifest),
                                          capture["retained_file_sha256"])

    def test_current_capture_requires_retained_provenance(self):
        capture = copy.deepcopy(self.capture)
        del capture["provenance"]
        with self.assertRaisesRegex(verify.MissingEvidence, "requires retained workflow"):
            verify.provenance_records(Path("unused"), capture, contracts.resolve_contract(self.manifest), {})

    def observer_rows(self):
        # Keep the complete identity inventory for the consumer's uniqueness
        # check. Only this selected row is mutable; copying all 188 unrelated
        # process/sample histories adds work without adding mutation isolation.
        rows = list(self.results)
        index = next(index for index, row in enumerate(rows) if row["id"] == "recursive-100000-O2-r1")
        rows[index] = copy.deepcopy(rows[index])
        return rows, rows[index]

    def test_observer_fixture_copies_only_the_mutated_row_without_reducing_inventory(self):
        rows, selected = self.observer_rows()
        self.assertEqual(rows, self.results)
        self.assertEqual([row["id"] for row in rows], [row["id"] for row in self.results])
        self.assertEqual(sum(row is not original for row, original in zip(rows, self.results)), 1)
        selected["receipt"]["cleanup"]["observations"][1]["members"][0]["state"] = "changed test input"
        later, fresh = self.observer_rows()
        self.assertEqual(later, self.results)
        self.assertEqual(fresh["receipt"]["cleanup"]["observations"][1]["members"][0]["state"], "?<E")

    def test_delayed_cleanup_sequence_cannot_be_changed(self):
        rows, row = self.observer_rows()
        # Zero RSS with a different state is no longer the retained discovery.
        row["receipt"]["cleanup"]["observations"][1]["members"][0]["state"] = "Z"
        with self.assertRaisesRegex(ValueError, "cleanup state sequence"):
            verify.observer_qualification(Path("unused"), self.capture, rows, contracts.resolve_contract(self.manifest))

    def test_cleanup_cannot_enter_compilation_samples(self):
        rows, row = self.observer_rows()
        receipt = row["receipt"]
        receipt["samples"][-1]["scan_end_unix_ns"] = receipt["cleanup"]["observations"][0]["scan_end_unix_ns"]
        with self.assertRaisesRegex(ValueError, "cleanup observations entered"):
            verify.observer_qualification(Path("unused"), self.capture, rows, contracts.resolve_contract(self.manifest))

    def test_signal_failure_is_not_qualified(self):
        rows, row = self.observer_rows()
        row["receipt"]["cleanup"]["group_kill_sent"] = False
        with self.assertRaisesRegex(ValueError, "timeout/cleanup outcome"):
            verify.observer_qualification(Path("unused"), self.capture, rows, contracts.resolve_contract(self.manifest))


if __name__ == "__main__":
    unittest.main()
