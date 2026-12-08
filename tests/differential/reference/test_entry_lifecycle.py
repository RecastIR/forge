"""Unit tests for the CI.4c entry-lifecycle driver: decoding, comparison and input binding."""
import hashlib
from pathlib import Path
import struct
import tempfile
import unittest

import entry_lifecycle as driver


def row(tag, thread, value):
    return struct.pack("<IIQ", tag, thread, value)


def facts(**values):
    return driver.parse_observation("".join(f"{key}={value}\n" for key, value in values.items()))


class Decoding(unittest.TestCase):
    def test_records_and_torn_tail(self):
        rows, torn = driver.decode_records(row(1, 0, 0) + row(11, 0, 0x10000002A) + b"\x01\x02")
        self.assertEqual([(entry["tag"], entry["value"]) for entry in rows],
                         [("start", 0), ("initial-terminal", 0x10000002A)])
        self.assertEqual(torn, 2)

    def test_repeated_observer_failures_are_kept(self):
        parsed = driver.parse_observation("observer_failure=open-worker:87\nready=1\nobserver_failure=proceed:6\n")
        self.assertEqual(parsed["observer_failure"], ["open-worker:87", "proceed:6"])

    def test_roles_follow_the_observer_and_worker_records(self):
        records, _ = driver.decode_records(row(3, 7, 9) + row(20, 7, 0x101) + row(20, 9, 2) + row(20, 7, 3)
                                           + row(20, 9, 0x100) + row(20, 5, 2))
        summary = driver.summarize(facts(initial_thread_id=7, outcome="exited", process_exit=10,
                                         **{"worker_exit.9": 10}), records, 0, b"")
        self.assertEqual(summary["dll"], ["process-attach+reserved:initial", "thread-attach:worker",
                                          "thread-detach:initial", "process-detach+reserved:worker",
                                          "thread-attach:other"])
        self.assertEqual(summary["worker_exits"], [10])

    def test_survival_requires_confirmed_cleanup(self):
        survived = driver.summarize(facts(outcome="survived-horizon", cleanup_confirmed=0), [], 0, b"")
        exited = driver.summarize(facts(outcome="exited", process_exit=3), [], 0, b"")
        self.assertFalse(survived["cleanup_confirmed"])
        self.assertTrue(exited["cleanup_confirmed"])


class Comparison(unittest.TestCase):
    def summary(self, **values):
        base = driver.summarize(facts(outcome="exited", process_exit=42, initial_exit=42), [], 0, b"probe\r\n")
        return {**base, **values}

    def test_matching_and_unpredicted_fields(self):
        hypothesis = {"outcome": "exited", "process_exit": 42, "onexit": None}
        self.assertEqual(driver.compare(hypothesis, self.summary()), [])

    def test_a_contradiction_is_reported(self):
        mismatches = driver.compare({"outcome": "exited", "process_exit": 9}, self.summary())
        self.assertEqual(mismatches, [{"field": "process_exit", "expected": 9, "observed": 42}])

    def test_survival_is_never_an_expected_completion(self):
        survived = self.summary(outcome="survived-horizon", process_exit=None)
        self.assertEqual([row["field"] for row in driver.compare({"outcome": "exited", "process_exit": 42}, survived)],
                         ["outcome", "process_exit"])

    def test_environment_dependent_survival_skips_only_exit_facts(self):
        survived = self.summary(outcome="survived-horizon", process_exit=None, initial_exit=42, stdout_hex="")
        hypothesis = {"outcome": None, "process_exit": 42, "stdout_hex": "70726f62650d0a", "initial_exit": 3}
        self.assertEqual([row["field"] for row in driver.compare(hypothesis, survived)], ["initial_exit"])


class Inputs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.manifest = driver.load_manifest()
        for name in driver.input_names(self.manifest):
            (self.dir / name).write_bytes(name.encode())
        self.write_sums()

    def write_sums(self, skip=()):
        lines = [f"{hashlib.sha256((self.dir / name).read_bytes()).hexdigest()}  {name}"
                 for name in driver.input_names(self.manifest) if name not in skip]
        (self.dir / "SHA256SUMS").write_text("\n".join(lines) + "\n")
        return hashlib.sha256((self.dir / "SHA256SUMS").read_bytes()).hexdigest()

    def test_bound_inputs_and_job_built_fixture(self):
        digest = self.write_sums()
        (self.dir / "lifecycle-ucrt-main.exe").write_bytes(b"msvc")
        identities = driver.verify_inputs(self.dir, self.manifest, digest)
        self.assertEqual(identities["lifecycle-return.exe"]["identity"], "producer-sha256sums")
        self.assertEqual(identities["lifecycle-ucrt-main.exe"],
                         {"sha256": hashlib.sha256(b"msvc").hexdigest(), "identity": "built-in-job"})

    def test_job_built_fixture_is_optional(self):
        self.assertNotIn("lifecycle-ucrt-main.exe", driver.verify_inputs(self.dir, self.manifest, None))

    def test_another_sums_file_is_rejected(self):
        with self.assertRaisesRegex(driver.InputError, "differs from the producer"):
            driver.verify_inputs(self.dir, self.manifest, "0" * 64)

    def test_a_changed_input_is_rejected(self):
        (self.dir / "lifecycle-return.exe").write_bytes(b"changed")
        with self.assertRaisesRegex(driver.InputError, "lifecycle-return.exe has digest"):
            driver.verify_inputs(self.dir, self.manifest, None)

    def test_an_unlisted_input_is_rejected(self):
        self.write_sums(skip=("lifecycle-dll.dll",))
        with self.assertRaisesRegex(driver.InputError, "does not list"):
            driver.verify_inputs(self.dir, self.manifest, None)


class Plans(unittest.TestCase):
    def test_arms_select_their_cases(self):
        manifest = driver.load_manifest()
        idle = driver.plan(manifest, "idle", 2, set())
        self.assertEqual(len(idle), 2 * len(manifest["fixtures"]))
        load = {fixture["id"] for fixture, _ in driver.plan(manifest, "load", 1, set())}
        self.assertEqual(load, {row["id"] for row in manifest["fixtures"] if row["class"] == "environment-dependent"})
        self.assertEqual([(fixture["id"], horizon) for fixture, horizon in driver.plan(manifest, "long", 1, set())],
                         [("L10", driver.LONG_HORIZON_MS)])

    def test_every_fixture_declares_a_windows_hypothesis(self):
        for fixture in driver.load_manifest()["fixtures"]:
            with self.subTest(fixture=fixture["id"]):
                self.assertIn(fixture["action"], ("none", "release-after-initial", "terminate-after-ready"))
                self.assertIn(fixture["class"], ("terminates", "survives-horizon", "environment-dependent"))
                self.assertEqual(fixture["windows"]["outcome"] is None, fixture["class"] == "environment-dependent")


if __name__ == "__main__":
    unittest.main(verbosity=2)
