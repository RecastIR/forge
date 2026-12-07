"""Tests for the RTP.4a.0 evidence validator's raw-field replay.

The replay tests need no Git history: they mutate in-memory copies of the retained
receipts and keep each edited stream's recorded size and digest consistent, so that
only the semantic replay can reject them. A schema 2 receipt is produced by the
corrected capture harness itself, under the scripted Wine capture parent from its own
tests, and then replayed.

The integrity tests need the recorded revisions and are skipped, with the reason, when
the checkout lacks them (for example a shallow CI clone). Fetch them with:

  git fetch origin 3381a5762e1d3f68e6e1324382394b8cc6b1fe15 d291a0a20f0a46abf77f4e060b669fd4cf5c6b67 \\
      2d04bdd756644a6ecc35ccfe4619266fa81b73b5 6700d3dac500ba4aece0c6bed683693155948e29 \\
      510179f40c13732ac73fd203370350749d14569f 9ace454c1d59d037589c77b853e04d4f00e264c8
"""

import copy
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tests/differential/reference"))

import validate_evidence as module  # noqa: E402
from evidence_revisions import History, MissingEvidence, MissingHistory  # noqa: E402

FACTS = json.loads((HERE / module.FACTS).read_bytes())
RECEIPTS = {name: json.loads((HERE / name).read_bytes()) for name in ("windows.json", "wine.json")}


def replay(backend, receipt, facts=FACTS):
    return module.Replay(backend, receipt, facts).run()


def mutated(edit):
    documents = copy.deepcopy(RECEIPTS)
    edit(documents)
    return documents


class RawReplay(unittest.TestCase):
    def test_retained_receipts_replay(self):
        windows, wine = replay("windows", RECEIPTS["windows.json"]), replay("wine", RECEIPTS["wine.json"])
        self.assertEqual(windows["recorded_only"], [])
        self.assertEqual(len(windows["replayed"]), 12)
        self.assertTrue(all(any(item.startswith(name) for item in wine["replayed"]) for name in module.STATUS))

    def test_digest_only_history_is_labelled_not_replayed(self):
        recorded = replay("wine", RECEIPTS["wine.json"])["recorded_only"]
        self.assertIn("missing-export plain run: absence of fixture output and the Wine stub identity "
                      "(stdout kept only as 4722 bytes and a digest)", recorded)
        self.assertIn("missing-export loader run: absence of fixture output (stdout kept only as 4674 bytes and a "
                      "digest)", recorded)
        self.assertFalse(any("missing-export" in item for item in replay("wine", RECEIPTS["wine.json"])["replayed"]))
        # The schema 1 harness substituted empty stdout for a failed observer. That is not replay evidence.
        self.assertTrue(any(item.startswith("arm64 loader run: status and absence") for item in recorded))

    def test_semantic_mutations_with_consistent_digests_are_rejected(self):
        for label, (mutate, expected) in module.MUTATIONS.items():
            if not label.startswith(("raw ", "moved ", "conflicting ", "storage after", "fixture record",
                                     "unconfirmed", "stream digest")):
                continue
            with self.subTest(mutation=label):
                documents = mutated(mutate)
                backend = "windows" if expected.startswith("windows") else "wine"
                with self.assertRaises(ValueError) as raised:
                    replay(backend, documents[f"{backend}.json"])
                self.assertIn(expected, str(raised.exception))

    def test_stored_summaries_must_agree_with_the_raw_fields(self):
        def case(backend, name, run=None):
            receipt = documents[f"{backend}.json"]["cases"][name]
            return receipt[run] if run else receipt
        edits = {
            "relations": ("windows", lambda: case("windows", "positive")["relations"]["provider_bases"].update(
                rip_relative="0x530000")),
            "observation flag": ("wine", lambda: case("wine", "decoy-pointer", "plain").update(
                observation_written=False)),
            "storage summary": ("windows", lambda: case("windows", "positive", "plain").update(storage=None)),
            "loader agreement": ("wine", lambda: case("wine", "decoy-self", "loader")["agreement"].update(
                provider="0x740000")),
            "structural loader bases": ("windows", lambda: case("windows", "arm64", "loader")["agreement"].update(
                provider=None)),
            "breakpoint in a rejected start": ("windows", lambda: case("windows", "missing-export", "loader")[
                "exceptions"].insert(0, dict(event="exception", code="0x80000003", first_chance=True))),
        }
        for label, (backend, edit) in edits.items():
            with self.subTest(edit=label):
                documents = copy.deepcopy(RECEIPTS)
                edit()
                with self.assertRaises(ValueError):
                    replay(backend, documents[f"{backend}.json"])

    def test_raw_fields_drive_the_derivations(self):
        """The replay uses the pinned facts: other target RVAs give other bases."""
        facts = copy.deepcopy(FACTS)
        facts["controls"]["provider-decoy-pointer.dll"]["target_rva"] = "0x3010"
        with self.assertRaisesRegex(ValueError, "decoy-pointer plain run: the four provider-base derivations"):
            replay("windows", RECEIPTS["windows.json"], facts)


class CorrectedHarnessReceipt(unittest.TestCase):
    """A schema 2 receipt from the corrected harness replays, and its protocol fields are checked."""

    @classmethod
    def setUpClass(cls):
        import test_provider_pair as harness_tests
        cls.tests = harness_tests
        cls.receipt, error = harness_tests.observe_wine(harness_tests.WINE)
        assert error is None, error
        cls.facts = dict(harness_tests.FACTS, files={})

    def replay(self, receipt):
        return module.Replay("wine", receipt, self.facts).run()

    def edited(self, case, run, edit):
        receipt = copy.deepcopy(self.receipt)
        edit(receipt["cases"][case][run])
        return receipt

    def test_schema_2_receipt_replays_completely(self):
        result = self.replay(self.receipt)
        self.assertEqual(result["recorded_only"], [])
        self.assertIn("missing-export plain run: Wine stub identity", result["replayed"])
        self.assertIn("arm64 loader run: no fixture output", result["replayed"])
        self.assertEqual(module.case_contract(self.receipt["cases"]["arm64"], 2), self.receipt["contract"]["arm64"])

    def test_capture_parent_protocol_is_replayed(self):
        report = self.tests.MISSING_DEPENDENCY.decode()
        edits = {
            "status not in report": ("arm64", "plain", lambda run: run.update(status="0xc000007b"),
                                     "arm64 plain run: the status is not the capture parent's"),
            "readiness": ("arm64", "loader", lambda run: run.update(capture_parent=dict(exit=1, ready=True)),
                          "arm64 loader run: the status is not the capture parent's"),
            "report text": ("stripped-relocations", "plain", lambda run: module.set_stream(
                run["stderr"], "err:module: Library ForgeProvider.dll (0xc0000135)\r\n"),
                "stripped-relocations plain run: the status is not the capture parent's"),
            "exit without readiness": ("missing-export", "loader", lambda run: run.update(
                capture_parent=dict(exit=1, ready=False)), "exit status without the parent's readiness"),
            "incomplete": ("arm64", "loader", lambda run: run.update(outcome="incomplete"),
                           "arm64 loader run: unconfirmed outcome incomplete"),
            "report not retained": ("arm64", "plain", lambda run: run["stderr"].pop("text"),
                                    "arm64 plain run: the loader report was not retained"),
        }
        self.assertTrue(report.endswith("\r\n"))
        for label, (case, run, edit, expected) in edits.items():
            with self.subTest(edit=label):
                with self.assertRaisesRegex(ValueError, re.escape(expected)):
                    self.replay(self.edited(case, run, edit))

    def test_structural_output_and_trace_are_replayed(self):
        address = self.tests.addresses().decode()
        edits = {
            "address after diagnostics": ("missing-export", "plain", lambda run: module.set_stream(
                run["stdout"], self.tests.STUB_REPORT.decode() + address),
                "missing-export plain run: fixture output with a rejected provider"),
            "stub identity": ("missing-export", "plain", lambda run: run.update(wine_stub="forgeprovider.dll.other"),
                              "missing-export plain run: stub identity"),
            "module record": ("positive", "loader", lambda run: run["modules"].append(
                dict(event="loaddll", base="0x7b600000", file="kernel32.dll")),
                "positive: stored module records differ from the loaddll trace"),
            "fixture record summary": ("positive", "plain", lambda run: run.update(fixture_records=["address"]),
                                       "positive plain run: stored fixture records differ"),
        }
        for label, (case, run, edit, expected) in edits.items():
            with self.subTest(edit=label):
                with self.assertRaisesRegex(ValueError, re.escape(expected)):
                    self.replay(self.edited(case, run, edit))


def recorded_history():
    try:
        history = History(ROOT)
        for revision in ("3381a5762e1d3f68e6e1324382394b8cc6b1fe15", "d291a0a20f0a46abf77f4e060b669fd4cf5c6b67",
                         "2d04bdd756644a6ecc35ccfe4619266fa81b73b5", "6700d3dac500ba4aece0c6bed683693155948e29",
                         "510179f40c13732ac73fd203370350749d14569f", "9ace454c1d59d037589c77b853e04d4f00e264c8"):
            history.commit(revision)
        history.is_ancestor("d291a0a20f0a46abf77f4e060b669fd4cf5c6b67", "3381a5762e1d3f68e6e1324382394b8cc6b1fe15")
        return history, ""
    except MissingEvidence as error:
        return None, str(error)


HISTORY, SKIP_REASON = recorded_history()


@unittest.skipUnless(HISTORY, f"RTP.4a.0 recorded revisions unavailable: {SKIP_REASON}")
class Integrity(unittest.TestCase):
    def test_historical_integrity_and_self_check(self):
        validator = module.Validator(HERE, HISTORY)
        summary = validator.run()
        self.assertEqual(summary["capture_commit"], "3381a5762e1d3f68e6e1324382394b8cc6b1fe15")
        self.assertEqual(set(validator.self_check()), set(module.MUTATIONS))

    def test_requalification_is_bound_and_fully_replayed(self):
        validator = module.Validator(HERE, HISTORY)
        first, second = validator.run()["requalification"]
        self.assertEqual((first["capture_commit"], first["run"]), ("2d04bdd756644a6ecc35ccfe4619266fa81b73b5",
                                                                  47734749940))
        self.assertEqual(second["capture_commit"], "510179f40c13732ac73fd203370350749d14569f")
        facts = json.loads((HERE / module.FACTS).read_bytes())
        documents = {name: json.loads((HERE / module.REQUALIFICATION / name).read_bytes())
                     for name in ("windows.json", "wine.json")}
        edits = {
            "another run": (lambda d: d["windows.json"]["environment"].update(run="47722387364"),
                            "requalification windows: another run, attempt or revision"),
            "historical schema": (lambda d: d["wine.json"].update(schema_version=1), "requalification wine: schema"),
            "digest-only output": (lambda d: d["wine.json"]["cases"]["missing-export"]["plain"]["stdout"].pop("text"),
                                   "requalification wine: claims without raw evidence"),
            "unconfirmed loader outcome": (lambda d: d["wine.json"]["cases"]["arm64"]["loader"].update(
                capture_parent=dict(exit=1, ready=True)), "the status is not the capture parent's"),
        }
        for label, (edit, expected) in edits.items():
            with self.subTest(edit=label):
                variant = copy.deepcopy(documents)
                edit(variant)
                with self.assertRaisesRegex(ValueError, re.escape(expected)):
                    validator.requalification(facts, variant)
        # The historical observation changed with the harness; the retained follow-up requalifies it.
        reference = validator.applicability(first["capture_commit"])["observations"][0]
        self.assertEqual((reference["historical_status"], reference["status"]), ("changed", "requalified"))
        self.assertEqual(reference["changed_paths"], list(module.REFERENCE_HARNESSES[::-1]))
        self.assertEqual(reference["requalified_by"], "provider-pair references (corrected harness)")
        # The later capture requalifies the reference at the revision that holds the complete behavioral
        # validation, which changed the harness again. The first capture no longer applies there.
        later = validator.applicability(second["capture_commit"])["observations"][0]
        self.assertEqual((later["historical_status"], later["status"]), ("changed", "requalified"))
        self.assertEqual(later["requalified_by"], "provider-pair references (corrected harness) 2")
        self.assertEqual([item["status"] for item in later["subsequent"]], ["changed", "unchanged"])

    def test_a_later_capture_must_descend_from_its_predecessor(self):
        validator = module.Validator(HERE, HISTORY)
        facts = json.loads((HERE / module.FACTS).read_bytes())
        _, second = validator.run()["requalification"]
        # Presented as the first capture, the later one names a predecessor that does not exist.
        with self.assertRaisesRegex(ValueError, "does not descend from its predecessor"):
            validator.requalification(facts, None, module.REQUALIFICATIONS[1], None)
        # Presented after the wrong predecessor, it is rejected for the same reason.
        with self.assertRaisesRegex(ValueError, "does not descend from its predecessor"):
            validator.requalification(facts, None, module.REQUALIFICATIONS[1], second["capture_commit"])

    def test_retained_file_tampering_and_missing_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            copy_dir = Path(temp) / "evidence"
            shutil.copytree(HERE, copy_dir, ignore=shutil.ignore_patterns("__pycache__"))
            target = copy_dir / "wine.json"
            target.write_bytes(target.read_bytes().replace(b'"0x2a"', b'"0x2b"', 1))
            with self.assertRaisesRegex(ValueError, "retained file digest mismatch: wine.json"):
                module.Validator(copy_dir, HISTORY).run()
            target.unlink()
            with self.assertRaises(MissingEvidence):
                module.Validator(copy_dir, HISTORY)
        with tempfile.TemporaryDirectory() as temp:
            copy_dir = Path(temp) / "evidence"
            shutil.copytree(HERE, copy_dir, ignore=shutil.ignore_patterns("__pycache__"))
            target = copy_dir / module.REQUALIFICATION / "windows.json"
            target.write_bytes(target.read_bytes().replace(b'"0xa"', b'"0xb"', 1))
            with self.assertRaisesRegex(ValueError, "retained file digest mismatch: requalification/windows.json"):
                module.Validator(copy_dir, HISTORY).run()
            shutil.rmtree(copy_dir / module.REQUALIFICATION)
            with self.assertRaisesRegex(MissingEvidence, "missing requalification record"):
                module.Validator(copy_dir, HISTORY).run()
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run(["git", "init", "-q", temp], check=True, env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull})
            with self.assertRaises(MissingHistory):
                module.Validator(HERE, History(temp)).run()
        result = subprocess.run([sys.executable, "-B", str(HERE / "validate_evidence.py"), "applicability",
                                 "--revision", "0" * 40], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
