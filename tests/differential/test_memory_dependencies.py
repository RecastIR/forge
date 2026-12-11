"""Real-source applicability controls for the bounded managed memory observer.

Temporary repositories contain copied project sources and committed identities.
The production marker trees below test source applicability only; they are never
compiled or presented as target execution evidence.
"""

import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import qualification
import qualification_evidence as evidence
import qualification_observations as observations

owner = evidence.managed_owner()
import memory_event_reference as reference


DEPENDENCIES = (
    "tests/integration/unicorn_reference.py",
    "tests/fixtures/provider_pair.py",
    "tests/integration/pe_layout.py",
)
NATIVE_BUILD_DEPENDENCIES = (
    "cmake/native_target.cmake", "cmake/native_target.h.in",
    "cmake/runtime_target.cmake", "cmake/native_archive.cmake",
)
STARTUP_DEPENDENCIES = (
    "tests/integration/execution_observation.py",
    "tests/differential/reference/amsg_exit.py",
    "tests/differential/reference/crt_streams.py",
    "tests/differential/reference/lifecycle.py",
    "tests/differential/fixtures/startup/amsg-exit/forge-stderr.json",
)
ORIGINAL_CONTRACTS = {
    "managed.scalar-faults.v1": "abfc43bd3ea6adbe50c02375c3ab5c0c0f41fe81716fb7164865c504ac9183a5",
    "managed.exact-width.v1": "7807cebbf9291bb966b1b0db819966a40bc8f07a83edc56913a58781ba6615a8",
    "managed.prior-store.v1": "7abab92e7e53c2f16be8ecf69e840d8b5b4596768d4df96609d937b9fbcb0248",
    "managed.rep-progress.v1": "b037a7b53882af8afd1cd4747534b71bb9dd9f1abe2f557c8f97df874d1c2f61",
    "managed.crossing-rejection.v1": "86c659c9ccb651d888fafb12c8cff4964e13dac5abb9dc3676408622ebe40bbb",
}
PUBLISHED_V2_CONTRACTS = {
    "managed.scalar-faults.v2": "8f023e541e881f6fe78b7802d2e1a42437a5349c9b691c95753a53e216a5585a",
    "managed.exact-width.v2": "79c50ad28e8bf62b5facd25438228701c967353935b209563f4403b892dd3cd6",
    "managed.prior-store.v2": "308f302933f0b5de789a264ab6a1ee35a4f2f555d39ca25adc5af377347b33fd",
    "managed.rep-progress.v2": "79ac537557c1e1dda753f45668872f28be7ae46527a41a195b4be8dd89535d6b",
    "managed.crossing-rejection.v2": "e5937d6f15b76c9ace0aaf65d5d3f96ea40f9c6a104eada70c20979afd27197b",
}
PUBLISHED_V3_CONTRACTS = {
    "managed.scalar-faults.v3": "bcc75d786500e8c6e7fbf09e13ceddb0569c8d773480cc74db1cd9d53465df12",
    "managed.exact-width.v3": "fae133bf13ccb1810374464fc56ee81a64523ffbaf9c85d2e572e1afd65fe90e",
    "managed.prior-store.v3": "55436482ee69d1a63214c901e68313ed3e7cab9930ef91f36906de6f48f7381d",
    "managed.rep-progress.v3": "45fbdee792e3801e693471ab18b7794337757c0b9a45eed33cadfe0b7a1f58f8",
    "managed.crossing-rejection.v3": "2feef567e79e3a58d01015fd9cf462f6cdadbbeb6363cfa758669c40ace1d75a",
}
PUBLISHED_V4_CONTRACTS = {
    "managed.scalar-faults.v4": "dd1adbc33b3f7d13bbb1e686aad098b4f8b8d4a3301709eea84d02eebc1f8495",
    "managed.exact-width.v4": "2d1b1e266ecde16a44c75a81badb2879caaed04578608db337a0b76a6a471feb",
    "managed.prior-store.v4": "1b8c90e950e28319b32690f54f4817624c4d75c585df5ec4e85f25674905380a",
    "managed.rep-progress.v4": "083aa014606cf08d8ff3148eab0fea50e762074b950be04962f784b6bc721d8f",
    "managed.crossing-rejection.v4": "dd285cabacdd623dcafc88428e007196595bea409c478bbdc1eafaacc6e03cc1",
}
READOBJ = os.environ.get("FORGE_MEMORY_REFERENCE_READOBJ") or shutil.which("llvm-readobj")
EXECUTED_REFERENCE = bool(READOBJ and importlib.util.find_spec("unicorn"))


def associations():
    return json.loads((evidence.ROOT / "tests/differential/qualification-associations.json").read_bytes())


def baseline(document):
    return {"schema_version": 2, "required_forms": qualification.contract_projection(document),
            "changes": [], "observation_contracts": qualification.observation_projection(document),
            "observation_changes": []}


class ReviewedManagedScope(unittest.TestCase):
    def test_capture_scope_covers_every_declared_reference_source(self):
        self.assertTrue(set(reference.SOURCE_PATHS) <= set(owner.SOURCE_PATHS))
        self.assertTrue(set(STARTUP_DEPENDENCIES) <= set(owner.SOURCE_PATHS))
        self.assertTrue(set(NATIVE_BUILD_DEPENDENCIES) <= set(owner.SOURCE_PATHS))

    def test_active_successors_cover_dependencies_without_rewriting_prior_versions(self):
        document = associations()
        records = {row["id"]: row for row in document["observation_contracts"]}
        active = {row["case"]: records[row["observation_contract"]] for form in document["forms"]
                  for row in form["associations"] if row["case"].startswith("managed/")}
        required = set(owner.SOURCE_PATHS) | set(reference.SOURCE_PATHS)
        original_cases = {records[identifier]["case"] for identifier in ORIGINAL_CONTRACTS}
        instruction_cases = {"managed/memory-" + form for form in
                             ("and32mi", "cmp32mr", "cmp32mi", "cmp64mi32", "or32rm")}
        self.assertEqual(set(active), original_cases | instruction_cases)
        for case, successor in active.items():
            self.assertTrue(required <= successor["sources"].keys(), case)
        historical = {**ORIGINAL_CONTRACTS, **PUBLISHED_V2_CONTRACTS, **PUBLISHED_V3_CONTRACTS,
                      **PUBLISHED_V4_CONTRACTS}
        for identifier, expected in historical.items():
            with self.subTest(contract=identifier):
                original = records[identifier]
                successor = active[original["case"]]
                self.assertEqual(qualification.digest(original), expected)
                self.assertNotEqual(identifier, successor["id"])
                self.assertTrue((required | original["sources"].keys()) <= successor["sources"].keys())
                for field in ("case", "definition", "inputs_sha256", "observations", "comparison_policy",
                              "scope", "limitations"):
                    self.assertEqual(successor[field], original[field], field)


class CommittedManagedDependencies(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        document = associations()
        self.form = copy.deepcopy(next(form for form in document["forms"]
                                       if form["id"] == "x86-64.observation.managed-scalar-faults"))
        selected = self.form["associations"][0]["observation_contract"]
        self.contract = copy.deepcopy(next(row for row in document["observation_contracts"]
                                           if row["id"] == selected))
        sources = set(self.contract["sources"]) | set(owner.SOURCE_PATHS) | set(reference.SOURCE_PATHS)
        for name in sources:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(evidence.ROOT / name, target)
        for name in ("compiler", "runtime"):
            marker = self.root / name / "applicability-control.txt"
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text("Temporary source-identity control; no production execution.\n")
        self.contract["sources"] = dict.fromkeys(sorted(sources), "")
        self.refresh_contract(self.contract)
        self.original_contract = copy.deepcopy(self.contract)
        self.document = {"observation_contracts": [self.contract], "forms": [self.form]}
        self.reviewed = baseline(self.document)
        self.case = evidence.managed_cases()["managed/scalar-faults"]
        self.git("init", "-q")
        self.original_revision = self.commit("Copied applicable source identities")
        self.original_receipt = self.receipt(self.original_revision)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], check=True,
                              capture_output=True, text=True, timeout=15).stdout.strip()

    def commit(self, message):
        self.git("add", ".")
        self.git("-c", "user.name=Managed dependency control", "-c", "user.email=control@example.invalid",
                 "commit", "--no-gpg-sign", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def change(self, name):
        path = self.root / name
        path.write_bytes(path.read_bytes() + b"\n# Actual temporary dependency edit for reassessment.\n")
        return self.commit("Change " + name)

    def receipt(self, revision):
        history = evidence.History(self.root)
        sources = {name: evidence.sha256(history.read(revision, name)) for name in owner.SOURCE_PATHS}
        return {"schema": owner.SCHEMA, "source_revision": revision,
                "source_files": sources, "source_files_after": dict(sources),
                "production_source_objects": {name: history.object_id(revision, name)
                                              for name in ("compiler", "runtime")}}

    def applicability(self, receipt, target="HEAD", *, supplemental=False):
        working_changes = evidence.working_changes
        with mock.patch.object(evidence, "ROOT", self.root), mock.patch.object(
                evidence, "working_changes", lambda paths: working_changes(paths, root=self.root)):
            return evidence.memory_source_applicability(receipt, target, supplemental=supplemental)

    def refresh_contract(self, contract):
        current = observations.owner_identities(contract, self.root)
        contract["sources"] = current["sources"]
        contract["manifest"] = current["manifest"]
        contract["definition"]["configurations"] = current["definitions"]
        contract["inputs_sha256"] = current["inputs_sha256"]

    def assert_reassessment(self, name):
        assessment = observations.assess(self.original_contract, self.case, self.root)
        self.assertEqual(assessment["status"], "changed")
        self.assertIn("source:" + name, {row["identity"] for row in assessment["changed_identities"]})
        return assessment

    def test_committed_reference_helpers_require_reassessment(self):
        for name in DEPENDENCIES:
            with self.subTest(source=name):
                self.change(name)
                self.assertEqual(self.applicability(self.original_receipt)["status"], "changed")
                self.assert_reassessment(name)

    def test_committed_native_build_helpers_require_reassessment(self):
        for name in NATIVE_BUILD_DEPENDENCIES:
            with self.subTest(source=name):
                self.change(name)
                self.assertEqual(self.applicability(self.original_receipt)["status"], "changed")
                self.assert_reassessment(name)

    def test_committed_execution_observer_requires_reassessment(self):
        name = "tests/integration/execution_observation.py"
        self.change(name)
        self.assertEqual(self.applicability(self.original_receipt)["status"], "changed")
        self.assert_reassessment(name)

    def test_fresh_source_receipt_does_not_approve_old_observer(self):
        revision = self.change(DEPENDENCIES[0])
        fresh = self.receipt(revision)
        self.assertEqual(self.applicability(fresh)["status"], "unchanged")
        assessment = self.assert_reassessment(DEPENDENCIES[0])
        synthetic_success = {"status": "passed", "historical_status": "passed",
                             "reason": "Synthetic downstream success cannot approve a changed observer."}
        result = observations.applicable_outcome(synthetic_success, assessment)
        self.assertEqual(result["status"], "stale")
        self.assertEqual(result["execution_status"], "passed")

    def test_changed_initial_register_policy_requires_reassessment(self):
        name = DEPENDENCIES[0]
        path = self.root / name
        original = path.read_text()
        self.assertIn("INITIAL_GPR = 0xdeadbeefdeadbeef", original)
        path.write_text(original.replace("INITIAL_GPR = 0xdeadbeefdeadbeef",
                                         "INITIAL_GPR = 0x1122334455667788", 1))
        self.commit("Change actual independent reference register initialization")
        self.assertEqual(self.applicability(self.original_receipt)["status"], "changed")
        self.assert_reassessment(name)

    def test_recomputed_digest_cannot_rebind_a_recorded_revision(self):
        for name in DEPENDENCIES[:2]:
            with self.subTest(source=name):
                self.change(name)
                changed = copy.deepcopy(self.original_receipt)
                changed["source_files"][name] = evidence.sha256((self.root / name).read_bytes())
                changed["source_files_after"] = dict(changed["source_files"])
                with self.assertRaisesRegex(ValueError, "source.*commit|committed.*source"):
                    self.applicability(changed)

    def test_missing_reference_identity_is_not_unchanged(self):
        for name in reference.SOURCE_PATHS:
            with self.subTest(source=name):
                changed = copy.deepcopy(self.original_receipt)
                changed["source_files"].pop(name)
                changed["source_files_after"].pop(name)
                with self.assertRaisesRegex(ValueError, "source scope|dependency|source identity"):
                    self.applicability(changed)

    def test_fresh_supplemental_capture_cannot_replace_committed_dependency(self):
        name = DEPENDENCIES[0]
        self.change(name)
        changed = copy.deepcopy(self.original_receipt)
        changed["source_files"][name] = evidence.sha256((self.root / name).read_bytes())
        changed["source_files_after"] = dict(changed["source_files"])
        with self.assertRaisesRegex(ValueError, "source.*commit|committed.*source"):
            self.applicability(changed, supplemental=True)

    def test_current_files_cannot_replace_unavailable_committed_sources(self):
        changed = copy.deepcopy(self.original_receipt)
        changed["source_revision"] = "f" * 40
        self.assertEqual(changed["source_files"], owner.source_identities(self.root))
        with self.assertRaisesRegex(LookupError, "revision.*not available"):
            self.applicability(changed)

    def test_missing_helper_requires_observer_reassessment(self):
        name = DEPENDENCIES[1]
        (self.root / name).unlink()
        self.commit("Remove actual reference parser")
        assessment = self.assert_reassessment(name)
        changed = next(row for row in assessment["changed_identities"] if row["identity"] == "source:" + name)
        self.assertIsNone(changed["current"])

    def test_unrelated_source_commit_does_not_invalidate_scope(self):
        (self.root / "unrelated-review-note.txt").write_text("Outside the selected observer scope.\n")
        revision = self.commit("Unrelated documentation only")
        self.assertNotEqual(revision, self.original_revision)
        self.assertEqual(self.applicability(self.original_receipt, revision)["status"], "unchanged")
        self.assertEqual(observations.assess(self.contract, self.case, self.root)["status"], "unchanged")

    def test_identical_dependencies_at_a_new_revision_remain_eligible(self):
        (self.root / "unrelated-review-note.txt").write_text("A distinct producer revision.\n")
        revision = self.commit("Preserve every applicable dependency")
        fresh = self.receipt(revision)
        self.assertNotEqual(fresh["source_revision"], self.original_receipt["source_revision"])
        self.assertEqual(fresh["source_files"], self.original_receipt["source_files"])
        self.assertEqual(self.applicability(fresh)["status"], "unchanged")

    def test_recomputing_reviewed_contract_without_successor_is_rejected(self):
        self.change(DEPENDENCIES[0])
        self.refresh_contract(self.contract)
        refreshed = baseline(self.document)
        with self.assertRaisesRegex(ValueError, "previous reviewed observation contract must be retained unchanged"):
            qualification.check_baseline(self.document, refreshed, self.reviewed)

    @unittest.skipUnless(EXECUTED_REFERENCE, "actual reference capture requires pinned Unicorn and LLVM readobj")
    def test_actual_fresh_capture_after_dependency_change_cannot_approve_old_contract(self):
        from test_memory_event_reference import retained_fixtures

        fixtures, _ = retained_fixtures(self.root / "retained-fixtures")
        # These retained PEs predate the memory-operand exports. Exercise their
        # original reference inventory through the copied, changed source owner.
        capture_original = """import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from memory_event_reference import capture
report = capture(Path(sys.argv[2]), Path(sys.argv[3]), memory_operands=False)
Path(sys.argv[4]).write_text(json.dumps(report))
sys.exit(0 if report['status'] == 'passed' else 1)
"""
        for name in DEPENDENCIES[:2]:
            with self.subTest(source=name):
                revision = self.change(name)
                output = self.root / "fresh-reference.json"
                result = subprocess.run(
                    [sys.executable, "-B", "-c", capture_original,
                     str(self.root / "tests/integration"), str(fixtures), str(READOBJ), str(output)],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                captured = json.loads(output.read_bytes())
                history = evidence.History(self.root)
                expected = {}
                for path in reference.SOURCE_PATHS:
                    contents = history.read(revision, path)
                    expected[path] = {"sha256": evidence.sha256(contents), "size": len(contents)}
                validated = reference.validate_capture(captured, expected_sources=expected)
                self.assertEqual(validated["status"], "passed")
                self.assertEqual(len(captured["cases"]), 17)
                self.assertEqual(len(captured["mutations"]), 5)
                self.assertEqual(self.applicability(self.receipt(revision))["status"], "unchanged")
                assessment = self.assert_reassessment(name)
                outcome = observations.applicable_outcome(
                    {"status": validated["status"], "historical_status": validated["status"],
                     "reason": "Actual independently completed reference capture."}, assessment)
                self.assertEqual(outcome["status"], "stale")
                self.assertEqual(outcome["execution_status"], "passed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
