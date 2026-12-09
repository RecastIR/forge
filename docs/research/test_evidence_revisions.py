"""Tests for historical evidence integrity and applicability.

The first group builds throwaway Git repositories, so it needs no project history.
The second group mutates in-memory or disposable copies of the retained RTP.2a
evidence. It needs the recorded revisions and is skipped, with the reason, when the
checkout lacks them (for example a shallow CI clone). Fetch them with:

  git fetch --unshallow origin main refs/pull/46/head:refs/remotes/origin/rtp2a \\
      refs/pull/48/head:refs/remotes/origin/prefixed-nop
"""

import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "runtime-leaf-qualification"))

from evidence_revisions import (CHANGED, REQUALIFIED, UNCHANGED, UNKNOWN, History, MissingEvidence,  # noqa: E402
                                MissingHistory, Observation, assess, compare)

# Commits must not depend on the host's Git configuration.
GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "Forge", "GIT_AUTHOR_EMAIL": "forge@example.invalid",
           "GIT_COMMITTER_NAME": "Forge", "GIT_COMMITTER_EMAIL": "forge@example.invalid"}


def git(repository, *args):
    return subprocess.run(["git", "-C", str(repository), *args], env=GIT_ENV, check=True,
                          capture_output=True).stdout.decode().strip()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Repository:
    def __init__(self, path):
        self.path = path
        path.mkdir(parents=True)
        git(path, "-c", "init.defaultBranch=main", "init", "-q")

    def commit(self, files, message):
        for name, text in files.items():
            target = self.path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        git(self.path, "add", "-A")
        git(self.path, "commit", "-q", "-m", message)
        return git(self.path, "rev-parse", "HEAD")


class MechanismTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Repository(Path(self.temp.name) / "repo")
        self.capture = self.repo.commit({"runtime/a.c": "a1", "runtime/b.c": "b1", "compiler/x.cpp": "x1"}, "capture")
        self.later = self.repo.commit({"tests/CMakeLists.txt": "later"}, "legitimate later change")
        self.history = History(self.repo.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_reads_committed_objects_not_the_working_tree(self):
        (self.repo.path / "runtime/a.c").write_text("uncommitted")
        self.assertEqual(self.history.read(self.capture, "runtime/a.c"), b"a1")
        self.assertEqual(self.history.read(self.later, "runtime/a.c"), b"a1")

    def test_batch_snapshot_bounds_git_work_without_retaining_reader_sources(self):
        # BUILD.0c replaces the earlier reader cache with a fresh, bounded
        # snapshot. Each invocation owns its immutable bytes and rechecks Git.
        for paths in (["runtime/a.c"], ["runtime/a.c", "runtime/b.c", "runtime/a.c"]):
            with mock.patch.object(self.history, "_git", wraps=self.history._git) as query:
                snapshot = self.history.read_many(self.capture, paths)
            self.assertEqual(snapshot["runtime/a.c"], b"a1")
            self.assertEqual(query.call_count, 2)
            self.assertEqual(query.call_args_list[0].args[:2], ("rev-parse", "--verify"))
            self.assertEqual(query.call_args_list[1].args, ("cat-file", "--batch"))
            with self.assertRaises(TypeError):
                snapshot["runtime/a.c"] = b"changed"

    def test_committed_reads_do_not_freeze_named_refs_or_other_paths(self):
        self.assertEqual(self.history.read("HEAD", "runtime/a.c"), b"a1")
        changed = self.repo.commit({"runtime/a.c": "a2"}, "move HEAD")
        self.assertEqual(self.history.commit("HEAD"), changed)
        self.assertEqual(self.history.read("HEAD", "runtime/a.c"), b"a2")
        self.assertEqual(self.history.read(self.capture, "runtime/a.c"), b"a1")
        self.assertEqual(self.history.read(changed, "runtime/b.c"), b"b1")

    def test_applicability_batches_file_reads_with_exact_revision_and_missing_path(self):
        observed = Observation("batch", self.capture,
                               files={"runtime/a.c": digest(b"a1"), "runtime/b.c": digest(b"b1")})
        with mock.patch.object(self.history, "_git", wraps=self.history._git) as query:
            self.assertEqual(compare(self.history, observed, self.later)["status"], UNCHANGED)
        self.assertEqual(sum(call.args == ("cat-file", "--batch") for call in query.call_args_list), 1)
        self.assertEqual(query.call_count, 4)
        (self.repo.path / "runtime/a.c").unlink()
        changed = self.repo.commit({"runtime/b.c": "b2"}, "delete and change")
        self.assertEqual(compare(self.history, observed, changed)["changed_paths"],
                         ["runtime/a.c", "runtime/b.c"])
        self.assertEqual(compare(self.history, observed, self.capture)["status"], UNCHANGED)

    def test_optional_batch_absence_is_not_reused_after_a_real_commit(self):
        snapshot = self.history.read_many("HEAD", ["runtime/a.c", "new.c"], allow_missing=True)
        self.assertEqual(dict(snapshot), {"runtime/a.c": b"a1", "new.c": None})
        self.repo.commit({"runtime/a.c": "changed", "new.c": "new"}, "new contents")
        fresh = self.history.read_many("HEAD", ["runtime/a.c", "new.c"], allow_missing=True)
        self.assertEqual(dict(fresh), {"runtime/a.c": b"changed", "new.c": b"new"})
        self.assertEqual(snapshot["runtime/a.c"], b"a1")
        with self.assertRaisesRegex(ValueError, "not a file"):
            self.history.read_many(self.capture, ["new.c"])

    def test_optional_absence_does_not_hide_missing_blob_or_incomplete_batch(self):
        request = f"{self.capture}:runtime/a.c".encode()
        original = self.history._git

        def missing_blob(*args, **kwargs):
            if args == ("cat-file", "--batch"):
                return subprocess.CompletedProcess(args, 0, request + b" missing\n", b"")
            return original(*args, **kwargs)

        with mock.patch.object(self.history, "_git", side_effect=missing_blob):
            with self.assertRaisesRegex(MissingHistory, "missing Git blob"):
                self.history.read_many(self.capture, ["runtime/a.c"], allow_missing=True)
        self.assertEqual(self.history.read_many(self.capture, ["runtime/a.c"])["runtime/a.c"], b"a1")

        def truncated(*args, **kwargs):
            if args == ("cat-file", "--batch"):
                return subprocess.CompletedProcess(args, 0, b"", b"")
            return original(*args, **kwargs)

        with mock.patch.object(self.history, "_git", side_effect=truncated):
            with self.assertRaisesRegex(MissingHistory, "incomplete Git batch"):
                self.history.read_many(self.capture, ["runtime/a.c"], allow_missing=True)

    def test_missing_commit_can_be_fetched_into_the_same_history_reader(self):
        clone = Path(self.temp.name) / "clone"
        git(self.repo.path, "clone", "-q", "--no-local", self.repo.path.as_uri(), str(clone))
        history = History(clone)
        changed = self.repo.commit({"runtime/a.c": "a2"}, "new committed source")
        with self.assertRaises(MissingHistory):
            history.read(changed, "runtime/a.c")
        git(clone, "fetch", "-q", "origin", changed)
        self.assertEqual(history.read(changed, "runtime/a.c"), b"a2")

    def test_missing_blob_is_not_cached_as_a_success(self):
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "not a file at recorded revision"):
                self.history.read(self.capture, "tests/CMakeLists.txt")
        self.assertEqual(self.history.read(self.later, "tests/CMakeLists.txt"), b"later")

    def test_missing_revision_is_missing_evidence_not_contradiction(self):
        with self.assertRaises(MissingHistory) as raised:
            self.history.read("0" * 40, "runtime/a.c")
        self.assertIn("Current files are never substituted", str(raised.exception))
        self.assertIsInstance(raised.exception, MissingEvidence)
        self.assertNotIsInstance(raised.exception, ValueError)

    def test_recorded_path_absent_at_its_revision_is_contradiction(self):
        with self.assertRaisesRegex(ValueError, "not a file at recorded revision"):
            self.history.read(self.capture, "tests/CMakeLists.txt")

    def test_ancestry_and_shallow_boundaries(self):
        self.assertTrue(self.history.is_ancestor(self.capture, self.later))
        self.assertFalse(self.history.is_ancestor(self.later, self.capture))
        shallow = Path(self.temp.name) / "shallow"
        subprocess.run(["git", "clone", "-q", "--depth", "1", self.repo.path.as_uri(), str(shallow)],
                       env=GIT_ENV, check=True, capture_output=True)
        git(shallow, "fetch", "-q", "--depth", "1", "origin", self.capture)
        history = History(shallow)
        with self.assertRaisesRegex(MissingHistory, "shallow"):
            history.is_ancestor(self.capture, self.later)
        git(shallow, "fetch", "-q", "--unshallow", "origin")
        self.assertTrue(history.is_ancestor(self.capture, self.later))

    def test_compare_distinguishes_unchanged_changed_and_unknown(self):
        files = {"runtime/a.c": digest(b"a1"), "runtime/b.c": digest(b"b1")}
        recorded = Observation("service", self.capture, files=files)
        # A change outside the recorded scope leaves the observation unchanged.
        self.assertEqual(compare(self.history, recorded, self.later)["status"], UNCHANGED)
        edited = self.repo.commit({"runtime/b.c": "b2"}, "edit recorded source")
        report = compare(self.history, recorded, edited)
        self.assertEqual((report["status"], report["changed_paths"]), (CHANGED, ["runtime/b.c"]))
        git(self.repo.path, "rm", "-q", "runtime/a.c")
        git(self.repo.path, "commit", "-q", "-m", "remove recorded source")
        removed = git(self.repo.path, "rev-parse", "HEAD")
        self.assertIn("runtime/a.c", compare(self.history, recorded, removed)["changed_paths"])
        missing = compare(self.history, Observation("lost", "1" * 40, files=files), self.later)
        self.assertEqual(missing["status"], UNKNOWN)
        self.assertIn("not available", missing["reason"])

    def test_tree_scope_reports_changed_files(self):
        recorded = Observation("translation", self.capture, trees=("compiler", "runtime"))
        self.assertEqual(compare(self.history, recorded, self.later)["status"], UNCHANGED)
        edited = self.repo.commit({"compiler/x.cpp": "x2"}, "edit compiler")
        report = compare(self.history, recorded, edited)
        self.assertEqual((report["status"], report["changed_paths"]), (CHANGED, ["compiler/x.cpp"]))

    def test_requalification_requires_an_unchanged_later_observation(self):
        historical = Observation("historical rejection", self.capture, trees=("compiler",))
        fixed = self.repo.commit({"compiler/x.cpp": "x2"}, "fix")
        follow_up = Observation("follow-up success", fixed, trees=("compiler",))
        report = assess(self.history, historical, fixed, (follow_up,))
        self.assertEqual((report["status"], report["historical_status"], report["requalified_by"]),
                         (REQUALIFIED, CHANGED, "follow-up success"))
        # A later edit to the same scope leaves both observations changed. Neither is invalidated.
        moved = self.repo.commit({"compiler/x.cpp": "x3"}, "later compiler change")
        report = assess(self.history, historical, moved, (follow_up,))
        self.assertEqual((report["status"], report["subsequent"][0]["status"]), (CHANGED, CHANGED))
        # The historical observation applies unchanged at its own revision.
        self.assertEqual(assess(self.history, historical, self.capture, (follow_up,))["status"], UNCHANGED)
        unknown = assess(self.history, historical, moved, (Observation("lost", "2" * 40, trees=("compiler",)),))
        self.assertEqual(unknown["status"], UNKNOWN)

    def test_observation_requires_a_commit_and_a_scope(self):
        with self.assertRaisesRegex(ValueError, "invalid recorded commit"):
            Observation("short", self.capture[:12], trees=("compiler",))
        with self.assertRaisesRegex(ValueError, "no source scope"):
            Observation("empty", self.capture)


def retained_history():
    try:
        history = History(ROOT)
        for revision in ("fe170b53061a9e11847d7a3ac0a47d42e629b26b", "01621140a4d6a30aeb546656389457ddf51ca5d1",
                         "4f9a4838dce24fb40eddad5dd710de7f9a42a9dc", "3208f7dc577832e926859eddbbc4d194c8906471",
                         "f7ec58865cad3f25041d1421a034e3ed77d4c001", "201b06c1ec80319f66cbe53f87746c676b4471e2"):
            history.commit(revision)
        if history.shallow:
            return None, "the checkout is shallow, so capture ancestry cannot be established"
        return history, ""
    except MissingEvidence as error:
        return None, str(error)


HISTORY, SKIP_REASON = retained_history()


@unittest.skipUnless(HISTORY, f"RTP.2a recorded revisions unavailable: {SKIP_REASON}")
class RetainedEvidenceTests(unittest.TestCase):
    """Mutations of the retained RTP.2a evidence. The retained files are never edited."""

    @classmethod
    def setUpClass(cls):
        import validate_evidence
        cls.module = validate_evidence
        cls.directory = HERE / "runtime-leaf-qualification"
        cls.validator = validate_evidence.Validator(ROOT, cls.directory, HISTORY)
        cls.summary = cls.validator.run(require_final=True)
        cls.original = copy.deepcopy(cls.validator.documents)

    def setUp(self):
        self.validator.documents = copy.deepcopy(self.original)
        self.validator.follow_up = self.summary["follow_up"]

    def test_unchanged_evidence_validates_against_recorded_revisions(self):
        self.assertEqual(self.summary["capture_revisions"]["forge-linux-evidence.json"],
                         "01621140a4d6a30aeb546656389457ddf51ca5d1")
        self.assertEqual(self.summary["follow_up"]["historical_o2"], "rejected")
        self.assertEqual(self.summary["follow_up"]["follow_up_o2"], "executed")

    def test_working_tree_changes_do_not_affect_historical_integrity(self):
        # MEM.1b.1 already changed tests/CMakeLists.txt after the audit. Also change the
        # audited runtime header and a recorded runtime source in a disposable checkout.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "checkout"
            shutil.copytree(self.directory, root / self.module.RELATIVE)
            shutil.copytree(HERE.parent.parent / "runtime", root / "runtime")
            for name in ("runtime/include/forge/runtime.h", "runtime/src/compat/crt/msvcrt.cpp"):
                with open(root / name, "a") as source:
                    source.write("\n// later development\n")
            validator = self.module.Validator(root, root / self.module.RELATIVE, HISTORY)
            self.assertEqual(validator.run(require_final=True)["audit_commit"], self.summary["audit_commit"])

    def test_applicability_reports_source_changes_without_invalidating(self):
        main_before_fix = "b494ba60bb0566d7a9c1b868f1930521dca59068"  # MEM.1b.1
        if not self.validator.history.object_id(main_before_fix, "tests/CMakeLists.txt"):
            self.skipTest("MEM.1b.1 revision unavailable")
        reports = {item["observation"]: item for item in self.validator.applicability(main_before_fix)["observations"]}
        audit = reports["RTP.2a source audit"]
        self.assertEqual(audit["status"], CHANGED)
        self.assertIn("tests/CMakeLists.txt", audit["changed_paths"])
        service = reports["RTP.2a checked runtime service (forge-darwin-evidence.json)"]
        self.assertEqual(service["status"], UNCHANGED)
        # Before PR #48 neither guest observation's Forge sources match.
        guest = reports["RTP.2a guest translation (O0 executed, O2 rejected)"]
        self.assertEqual((guest["status"], guest["subsequent"][0]["status"]), (CHANGED, CHANGED))
        at_audit = {item["observation"]: item["status"]
                    for item in self.validator.applicability(self.summary["audit_commit"])["observations"]}
        self.assertEqual(at_audit["RTP.2a source audit"], UNCHANGED)

    def test_follow_up_requalifies_only_where_its_sources_apply(self):
        follow_up = self.summary["follow_up"]["capture_commit"]
        guest = next(item for item in self.validator.applicability(follow_up)["observations"]
                     if item["observation"].startswith("RTP.2a guest translation"))
        self.assertEqual((guest["status"], guest["historical_status"]), (REQUALIFIED, CHANGED))
        self.assertIn("compiler/src/lift/cfg.cpp", guest["changed_paths"])

    def test_historical_integrity_does_not_report_applicability(self):
        self.assertNotIn("observations", self.summary)
        self.assertIn("establishes nothing about any other revision", self.module.HISTORICAL_SCOPE)

    def test_modified_historical_source_digest_is_rejected(self):
        files = self.validator.documents["source-audit.json"]["files"]
        files["tests/CMakeLists.txt"] = digest((ROOT / "tests/CMakeLists.txt").read_bytes())
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch: audited main at"):
            self.validator.source_audit()
        receipt = self.validator.documents["forge-darwin-evidence.json"]
        receipt["source_sha256"]["runtime/src/core/guest_memory.cpp"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch: forge-darwin-evidence.json at"):
            self.validator.forge_receipt(receipt, "forge-darwin-evidence.json")

    def test_modified_receipt_contents_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            copy_dir = Path(temp) / "evidence"
            shutil.copytree(self.directory, copy_dir)
            target = copy_dir / "forge-darwin-evidence.json"
            target.write_bytes(target.read_bytes().replace(b'"passed"', b'"passed" ', 1))
            validator = self.module.Validator(ROOT, copy_dir, HISTORY)
            with self.assertRaisesRegex(ValueError, "hosted ledger: forge-darwin-evidence.json"):
                validator.run(require_final=True)

    def test_incorrect_capture_revisions_are_rejected(self):
        documents = self.validator.documents
        # A local Linux receipt that borrows the Darwin capture's revision.
        documents["forge-linux-evidence.json"]["source_commit"] = "3208f7dc577832e926859eddbbc4d194c8906471"
        with self.assertRaisesRegex(ValueError, "capture revision differs from the ledger: forge-linux-evidence.json"):
            self.validator.captures()
        # A ledger head that does not descend from the audited main.
        documents["forge-linux-evidence.json"]["source_commit"] = "01621140a4d6a30aeb546656389457ddf51ca5d1"
        ledger = documents["hosted-evidence.json"]
        try:
            older = HISTORY.commit("fe170b53061a9e11847d7a3ac0a47d42e629b26b^")
        except MissingEvidence:
            self.skipTest("audited main's parent unavailable")
        for run in ledger["capture_runs"]:
            if run["head_sha"] == "3208f7dc577832e926859eddbbc4d194c8906471":
                run["head_sha"] = older
        for name in ("forge-darwin-evidence.json", "forge-darwin-sanitize-evidence.json", "strcmp-darwin.json"):
            documents[name]["source_commit"] = older
        documents["guest-darwin.json"]["source_head"] = older
        documents["fp-darwin-vectors.json"]["receipt"]["source_sha"] = older
        with self.assertRaisesRegex(ValueError, "does not descend from audited main"):
            self.validator.captures()

    def test_missing_historical_objects_are_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            empty = Path(temp) / "empty"
            empty.mkdir()
            git(empty, "init", "-q")
            with self.assertRaises(MissingHistory) as raised:
                self.module.Validator(ROOT, self.directory, History(empty)).run(require_final=True)
            self.assertIn("fe170b53061a9e11847d7a3ac0a47d42e629b26b", str(raised.exception))
        result = subprocess.run([sys.executable, "-B", str(self.directory / "validate_evidence.py"),
                                 "applicability", "--revision", "0" * 40], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("incomplete", result.stderr)

    def follow_up_copy(self, temp, edit):
        """Copy the evidence, edit a follow-up receipt, and rebind capture.json to the new bytes."""
        copy_dir = Path(temp) / "evidence"
        shutil.copytree(self.directory, copy_dir)
        folder = copy_dir / self.module.FOLLOW_UP
        receipt = json.loads((folder / "guest-darwin.json").read_text())
        edit(receipt)
        raw = (json.dumps(receipt, indent=2) + "\n").encode()
        (folder / "guest-darwin.json").write_bytes(raw)
        capture = json.loads((folder / "capture.json").read_text())
        capture["receipts"]["guest-darwin.json"] = digest(raw)
        (folder / "capture.json").write_text(json.dumps(capture, indent=2) + "\n")
        validator = self.module.Validator(ROOT, copy_dir, HISTORY)
        validator.documents = copy.deepcopy(self.original)
        return validator

    def test_missing_follow_up_stage_cannot_succeed(self):
        with tempfile.TemporaryDirectory() as temp:
            validator = self.follow_up_copy(temp, lambda receipt: receipt["builds"].pop("O2"))
            with self.assertRaisesRegex(ValueError, "incomplete O0/O2 stages"):
                validator.follow_up_capture()

    def test_incorrect_follow_up_pe_identity_cannot_succeed(self):
        def edit(receipt):
            receipt["builds"]["O2"]["pe_sha256"] = receipt["builds"]["O0"]["pe_sha256"]
        with tempfile.TemporaryDirectory() as temp:
            validator = self.follow_up_copy(temp, edit)
            with self.assertRaisesRegex(ValueError, "translated body differs from Windows fixture identity"):
                validator.follow_up_capture()

    def test_follow_up_rejection_cannot_pass_as_success(self):
        def reject(receipt):
            receipt["builds"]["O2"].update(stage="Forge-rejected-or-build-blocked", compiler_exit=1, published=False)
        with tempfile.TemporaryDirectory() as temp:
            validator = self.follow_up_copy(temp, reject)
            with self.assertRaisesRegex(ValueError, "guest O2 stage differs from the recorded outcome"):
                validator.follow_up_capture()

    def test_historical_failure_stays_distinct_from_follow_up_success(self):
        historical = self.validator.documents["guest-darwin.json"]
        follow_up = json.loads((self.directory / self.module.FOLLOW_UP / "guest-darwin.json").read_text())
        historical["builds"]["O2"] = follow_up["builds"]["O2"]
        with self.assertRaisesRegex(ValueError, "guest O2 stage differs from the recorded outcome: guest-darwin.json"):
            self.validator.follow_up_capture()


if __name__ == "__main__":
    unittest.main(verbosity=2)
