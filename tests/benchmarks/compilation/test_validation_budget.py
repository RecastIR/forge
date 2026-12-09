"""Fail-closed source batching, fresh evidence reads and bounded Git operations."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import contracts
import test_summary
import verify
from evidence_revisions import History, MissingHistory


GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "Forge", "GIT_AUTHOR_EMAIL": "forge@example.invalid",
           "GIT_COMMITTER_NAME": "Forge", "GIT_COMMITTER_EMAIL": "forge@example.invalid"}


def git(repository, *arguments):
    return subprocess.run(["git", "-C", str(repository), *arguments], env=GIT_ENV,
                          capture_output=True, check=True, timeout=contracts.GIT_TIMEOUT_SECONDS).stdout.strip()


def commit(repository, sources):
    for name, content in sources.items():
        path = repository / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    git(repository, "add", "-A")
    git(repository, "commit", "-q", "-m", "source snapshot")
    return git(repository, "rev-parse", "HEAD").decode()


def batch_blob(raw):
    identity = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    return identity.encode() + b" blob " + str(len(raw)).encode() + b"\n" + raw + b"\n"


class BatchSourceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repository = self.root / "history"
        self.repository.mkdir()
        git(self.repository, "-c", "init.defaultBranch=main", "init", "-q")
        self.sources = {f"source/{number}.txt": f"source {number}\n".encode() for number in range(32)}
        self.sources["source/binary"] = b"\x00\xff\nembedded\nbytes\x00"
        self.revision = commit(self.repository, self.sources)
        self.history = History(self.repository, timeout=contracts.GIT_TIMEOUT_SECONDS)

    def test_source_growth_does_not_multiply_git_subprocesses(self):
        for paths in (["source/0.txt"], [*self.sources, "source/0.txt"]):
            with self.subTest(paths=len(paths)), mock.patch.object(
                    self.history, "_git", wraps=self.history._git) as calls:
                snapshot = self.history.read_many(self.revision, paths)
            self.assertEqual(dict(snapshot), {path: self.sources[path] for path in paths})
            self.assertEqual(calls.call_count, 2)
            self.assertEqual(calls.call_args_list[0].args[:2], ("rev-parse", "--verify"))
            self.assertEqual(calls.call_args_list[1].args, ("cat-file", "--batch"))

    def test_full_commit_object_lookup_uses_one_query_for_files_and_trees(self):
        for path in ("source", "source/0.txt"):
            with self.subTest(path=path), mock.patch.object(self.history, "_git", wraps=self.history._git) as calls:
                identity = self.history.object_id(self.revision, path)
            self.assertEqual(identity, git(self.repository, "rev-parse", f"{self.revision}:{path}").decode())
            self.assertEqual(calls.call_count, 1)

    def test_object_lookup_distinguishes_missing_revision_from_absent_path(self):
        self.assertIsNone(self.history.object_id(self.revision, "absent/path"))
        with self.assertRaises(MissingHistory):
            self.history.object_id("f" * 40, "source/0.txt")
        for path in ("source", "source/0.txt"):
            identity = git(self.repository, "rev-parse", f"{self.revision}:{path}").decode()
            with self.subTest(noncommit=path), self.assertRaises(MissingHistory):
                self.history.object_id(identity, "source/0.txt")

    def test_object_lookup_resolves_moving_references_again(self):
        before = self.history.object_id("HEAD", "source/0.txt")
        later = commit(self.repository, {"source/0.txt": b"changed on the next revision"})
        after = self.history.object_id("HEAD", "source/0.txt")
        self.assertNotEqual(before, after)
        self.assertEqual(self.history.object_id(self.revision, "source/0.txt"), before)
        self.assertEqual(self.history.object_id(later, "source/0.txt"), after)

    def test_snapshot_is_immutable_and_next_call_resolves_moved_reference(self):
        before = self.history.read_many("HEAD", ["source/0.txt"])
        with self.assertRaises(TypeError):
            before["source/0.txt"] = b"cannot modify shared source bytes"
        (self.repository / "source/0.txt").write_bytes(b"uncommitted")
        self.assertEqual(self.history.read_many("HEAD", ["source/0.txt"]), before)
        later = commit(self.repository, {"source/0.txt": b"committed later"})
        self.assertNotEqual(later, self.revision)
        self.assertEqual(self.history.read_many("HEAD", ["source/0.txt"])["source/0.txt"], b"committed later")
        self.assertEqual(self.history.read_many(self.revision, ["source/0.txt"]), before)

    def test_same_path_in_another_repository_does_not_reuse_source_bytes(self):
        other = self.root / "other"
        other.mkdir()
        git(other, "-c", "init.defaultBranch=main", "init", "-q")
        revision = commit(other, {"source/0.txt": b"other repository"})
        self.assertEqual(self.history.read_many(self.revision, ["source/0.txt"])["source/0.txt"], b"source 0\n")
        history = History(other, timeout=contracts.GIT_TIMEOUT_SECONDS)
        self.assertEqual(history.read_many(revision, ["source/0.txt"])["source/0.txt"], b"other repository")

    def test_missing_object_after_success_is_not_hidden_by_a_prior_snapshot(self):
        self.history.read_many(self.revision, ["source/0.txt"])
        blob = git(self.repository, "rev-parse", self.revision + ":source/0.txt").decode()
        (self.repository / ".git/objects" / blob[:2] / blob[2:]).unlink()
        with self.assertRaises(MissingHistory):
            self.history.read_many(self.revision, ["source/0.txt"])

    def test_missing_revision_path_and_nonblob_cannot_return_partial_sources(self):
        with self.assertRaises(MissingHistory):
            self.history.read_many("f" * 40, ["source/0.txt"])
        for path in ("missing.txt", "source"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.history.read_many(self.revision, ["source/0.txt", path])

    def test_malformed_incomplete_or_extra_batch_responses_fail_closed(self):
        first, second = batch_blob(b"source 0\n"), batch_blob(b"source 1\n")
        responses = {
            "missing-header": b"", "partial-header": first.split(b"\n")[0],
            "missing-second-blob": first, "missing-body-byte": first + second[:-2],
            "missing-body-terminator": first + second[:-1],
            "wrong-type": first.replace(b" blob ", b" tree ", 1) + second,
            "wrong-size": first.replace(b" blob 9\n", b" blob 8\n", 1) + second,
            "wrong-identity": b"0" * 40 + first[40:] + second,
            "extra-response": first + second + batch_blob(b"unexpected"),
        }
        original = self.history._git
        for label, response in responses.items():
            def malformed(*arguments, **keywords):
                if arguments == ("cat-file", "--batch"):
                    return subprocess.CompletedProcess(arguments, 0, response, b"")
                return original(*arguments, **keywords)

            with self.subTest(response=label), mock.patch.object(self.history, "_git", side_effect=malformed):
                with self.assertRaises((ValueError, MissingHistory)):
                    self.history.read_many(self.revision, ["source/0.txt", "source/1.txt"])

    def test_batch_path_cannot_inject_another_protocol_request(self):
        for path in ("source/0.txt\nHEAD:other", "source/0.txt\r", "source/0.txt\0"):
            with self.subTest(path=repr(path)), mock.patch.object(self.history, "_git") as calls:
                with self.assertRaises(ValueError):
                    self.history.read_many(self.revision, [path])
                calls.assert_not_called()

    def test_real_child_deadline_is_missing_history_not_success(self):
        history = self.history
        # Only the deliberately stalled child gets the short deadline; real
        # fixture setup keeps its normal budget even on a contended runner.
        history.timeout = 0.05
        run = subprocess.run

        def stalled_git(arguments, **keywords):
            self.assertEqual(keywords["timeout"], 0.05)
            # Exercise subprocess.run's actual kill-and-wait timeout path with
            # one direct child; no shell, descendants, retries or host tooling.
            return run([sys.executable, "-c", "import time; time.sleep(10)"], **keywords)

        with mock.patch("evidence_revisions.subprocess.run", side_effect=stalled_git):
            with self.assertRaisesRegex(MissingHistory, "deadline exceeded") as raised:
                history.read_many(self.revision, ["source/0.txt"])
        self.assertIsInstance(raised.exception.__cause__, subprocess.TimeoutExpired)


class ValidationFailureTests(unittest.TestCase):
    def setUp(self):
        # Reuse the existing fixture builder without inheriting/discovering its
        # test cases for a second time in the authoritative suite.
        self.fixture = test_summary.CaptureVerifierTests(methodName="runTest")
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()

    def test_modified_and_missing_evidence_are_rechecked_each_invocation(self):
        self.assertEqual(self.fixture.inspect()["status"], "passed")
        path = self.fixture.directory / "completion.json"
        original = path.read_bytes()
        path.write_bytes(b"modified after the successful verification")
        self.assertEqual(self.fixture.inspect()["status"], "failed")
        path.unlink()
        self.assertEqual(self.fixture.inspect()["status"], "incomplete")
        path.write_bytes(original)
        self.assertEqual(self.fixture.inspect()["status"], "passed")

    def test_mutation_after_source_loading_still_reaches_raw_evidence_validation(self):
        read_many = History.read_many
        stream = next(self.fixture.directory.glob("runs/*/stderr.txt"))

        def mutate(history, revision, paths):
            sources = read_many(history, revision, paths)
            stream.write_text("raw compiler observations removed after source binding\n")
            return sources

        with mock.patch.object(History, "read_many", new=mutate):
            result = self.fixture.inspect()
        self.assertEqual(result["status"], "failed")
        self.assertIn("measurement evidence failed validation", result["historical_integrity"]["reason"])

    def test_git_expiry_publishes_an_incomplete_report_and_exit_two(self):
        output = self.fixture.root / "verification.json"
        output.write_text('{"status": "passed", "stale": true}\n')
        timeout = subprocess.TimeoutExpired("git", contracts.GIT_TIMEOUT_SECONDS)
        with mock.patch("evidence_revisions.subprocess.run", side_effect=timeout) as run:
            status = verify.main(["--directory", str(self.fixture.directory),
                                  "--history", str(self.fixture.repository), "--output", str(output)])
        self.assertEqual(status, 2)
        self.assertEqual(run.call_args.kwargs["timeout"], contracts.GIT_TIMEOUT_SECONDS)
        report = json.loads(output.read_text())
        self.assertEqual(report["status"], "incomplete")
        self.assertIsNone(report["measurement_outcomes"])
        self.assertIn("deadline exceeded", report["historical_integrity"]["reason"])
        self.assertEqual(list(output.parent.glob(output.name + ".*.tmp")), [])

    def test_partial_report_write_preserves_previous_complete_report(self):
        output = self.fixture.root / "verification.json"
        previous = b'{"status": "incomplete", "retained": true}\n'
        output.write_bytes(previous)
        write_text = Path.write_text

        def fail_partial_write(path, content, *arguments, **keywords):
            if path.parent == output.parent and path.name.startswith(output.name + "."):
                write_text(path, content[:10], *arguments, **keywords)
                raise OSError("injected partial report publication")
            return write_text(path, content, *arguments, **keywords)

        with mock.patch.object(Path, "write_text", new=fail_partial_write):
            with self.assertRaisesRegex(OSError, "partial report publication"):
                verify.main(["--directory", str(self.fixture.directory),
                             "--history", str(self.fixture.repository), "--output", str(output)])
        self.assertEqual(output.read_bytes(), previous)
        self.assertEqual(list(output.parent.glob(output.name + ".*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
