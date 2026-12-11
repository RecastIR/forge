"""Unit tests for the CI.4c entry-lifecycle driver (entry_lifecycle.py).

The suites cover the authoritative plan and budget, producer and job-built identity, the strict
observation parser, guest record decoding, the shared experiment validator and its mutations.
With --observer-fake PATH only the ObserverFake suite runs: the host build of the unchanged
observer (observe_fake.c) through every scripted scenario and injected fault. None of this is a
lifecycle observation.
"""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import entry_lifecycle as driver

# --observer-fake PATH selects the host observer harness; it is read before the classes below.
OBSERVER_FAKE = None
if "--observer-fake" in sys.argv:
    _index = sys.argv.index("--observer-fake")
    OBSERVER_FAKE = sys.argv[_index + 1]
    del sys.argv[_index:_index + 2]

EXITED = """schema_version=2
fault=none
action=none
horizon_ms=8000
error_mode=32771
process_created=1
initial_thread_id=4104
phase1_wait=1
ready=0
phase2_wait=0
initial_retired=1
initial_retired_ms=2
initial_exit=42
process_probe=0
process_alive_at_initial_retirement=0
phase3_wait=0
process_ended_ms=4
process_exit=42
outcome=exited
cleanup.required=0
initial_final_exit=42
cleanup_confirmed=1
observer_status=0
observer_complete=1
"""

SURVIVED = """schema_version=2
fault=none
action=none
horizon_ms=5000
error_mode=32771
process_created=1
initial_thread_id=4104
phase1_wait=0
ready=1
workers_opened=1
phase2_wait=0
initial_retired=1
initial_retired_ms=2
initial_exit=3
process_probe=258
process_alive_at_initial_retirement=1
threads_at_initial_retirement_ids=4108
threads_at_initial_retirement_count=1
threads_at_initial_retirement_initial_live=0
phase3_wait=258
threads_at_horizon_ids=4108
threads_at_horizon_count=1
threads_at_horizon_initial_live=0
outcome=survived-horizon
cleanup.required=1
cleanup.terminate=1
cleanup.wait=0
cleanup.process_exit=241
cleanup.initial_final_exit=3
cleanup.worker_exit.4108=241
cleanup_confirmed=1
observer_status=0
observer_complete=1
"""

TERMINATED = """schema_version=2
fault=none
action=terminate-after-ready
horizon_ms=8000
error_mode=32771
process_created=1
initial_thread_id=4104
phase1_wait=0
ready=1
workers_opened=1
terminate_requested=1
initial_retired=0
phase3_wait=0
process_ended_ms=2
process_exit=225
outcome=terminated-by-request
cleanup.required=0
initial_final_exit=225
worker_exit.4108=225
cleanup_confirmed=1
observer_status=0
observer_complete=1
"""

UNCREATED_WITH_OUTCOME = """schema_version=2
fault=none
action=none
horizon_ms=8000
error_mode=1
process_created=0
outcome=exited
cleanup_confirmed=1
observer_status=0
observer_complete=1
"""


def edit(text, **values):
    """Replace the value of existing facts; keys use __ for '.' (cleanup__wait is cleanup.wait)."""
    lines = text.splitlines()
    for key, value in values.items():
        key = key.replace("__", ".")
        index = next(i for i, line in enumerate(lines) if line.split("=", 1)[0] == key)
        lines[index] = f"{key}={value}"
    return "\n".join(lines) + "\n"


def drop(text, *keys):
    keys = {key.replace("__", ".") for key in keys}
    return "".join(line + "\n" for line in text.splitlines() if line.split("=", 1)[0] not in keys)


def insert(text, before, line):
    before = before.replace("__", ".")
    lines = text.splitlines()
    index = next(i for i, item in enumerate(lines) if item.split("=", 1)[0] == before)
    return "\n".join(lines[:index] + [line] + lines[index:]) + "\n"


def check(text, status=0):
    facts = driver.parse_observation(text)
    driver.check_observation(facts, status)
    return facts


def record(tag, value=0, thread=0, stream=0, sequence=0):
    return struct.pack("<IIQ", tag | stream << 8 | sequence << 16, thread, value)


def records(*rows, stream=0, thread=0):
    """Rows (tag, value) numbered 0..n-1 within one stream."""
    return b"".join(record(tag, value, thread, stream, index) for index, (tag, value) in enumerate(rows))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def synthesize_experiment(out, admission, inputs, environment, arm, run="900", attempt="1", research="a" * 40,
                          root=driver.REPOSITORY):
    """A retained experiment as observe() writes it, with synthetic EXITED observations. Shared by
    the archive tests (docs/research/entry-lifecycle/test_validate_evidence.py)."""
    manifest = driver.load_manifest(Path(root) / driver.MANIFEST_PATH)
    experiment_id = f"{run}-a{attempt}-{environment}-{arm}"
    directory = Path(out) / experiment_id
    (directory / "producer").mkdir(parents=True)
    for name in ("identity.json", "SHA256SUMS", "admission.json"):
        shutil.copyfile(inputs / name, directory / "producer" / name)
    driver.write_json(directory / "host.json", {"driver": {"platform": "synthetic"}})
    driver.write_json(directory / "plan.json", driver.plan_document(manifest, environment, arm))
    listed = driver.read_sums(inputs / "SHA256SUMS")
    for planned in driver.plan(manifest, environment, arm):
        raw, image = None, None
        if planned["applicability"] == "required" and planned["producer"] == "msvc-in-job":
            raw = {"unavailable": "job-built.json is missing"}
        elif planned["applicability"] == "required":
            text = edit(EXITED, horizon_ms=planned["horizon_ms"], action=planned["action"])
            raw = {"observer_exit": 0, "launch_failure": None, "observation": text,
                   "records_hex": records((1, 0), (11, 42)).hex(), "stdout_hex": "", "fault": None,
                   "lifecycle": None}
            image = {"sha256": listed[planned["name"]], "identity": "producer-sha256sums"}
        derived = driver.derive(planned, raw, driver.fixture(manifest, planned["fixture"]))
        driver.write_json(directory / driver.launch_file(planned),
                          {"schema": driver.LAUNCH_SCHEMA, "planned": planned, "image": image, "raw": raw,
                           "derived": derived})
    experiment = {
        "schema": driver.EXPERIMENT_SCHEMA, "experiment_id": experiment_id, "environment": environment,
        "authority": driver.AUTHORITY[environment], "arm": arm, "partial": False,
        "run": {"run_id": run, "run_attempt": attempt},
        "research": {"commit": research, "workflow_ref": None, "sources": driver.source_identities(root)},
        "producer": {key: admission[key] for key in ("identity_sha256", "run_id", "head_commit", "sha256sums",
                                                     "artifact_digest", "compatibility")},
        "plan_version": driver.PLAN_VERSION}
    driver.write_json(directory / "experiment.json", experiment)
    reseal(directory)
    return directory


def synthesize_producer(directory, run="4242", head="a" * 40, research=None, root=driver.REPOSITORY, attempt="1"):
    """A synthetic producer artifact admitted against ROOT; returns (admission, admitted inputs)."""
    manifest = driver.load_manifest(Path(root) / driver.MANIFEST_PATH)
    inputs = Path(directory) / f"producer-{run}"
    inputs.mkdir(parents=True)
    for name in driver.input_names(manifest):
        (inputs / name).write_bytes(name.encode())
    lines = [f"{sha((inputs / name).read_bytes())}  {name}" for name in driver.input_names(manifest)]
    (inputs / "SHA256SUMS").write_text("\n".join(lines) + "\n")
    environ = {"GITHUB_RUN_ID": run, "GITHUB_RUN_ATTEMPT": attempt, "GITHUB_SHA": head, "FORGE_PRODUCER_HEAD_SHA": head}
    identity = driver.producer_identity(inputs, None, environ, root,
                                        tools={tool: {"version": tool, "sha256": "0" * 64} for tool in driver.TOOLS})
    (inputs / "identity.json").write_bytes(driver.canonical(identity))
    archive = Path(directory) / f"producer-{run}.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        for path in sorted(inputs.iterdir()):
            # Repeated synthetic runs have one identity, independent of filesystem timestamps.
            bundle.writestr(zipfile.ZipInfo(path.name), path.read_bytes())
    admitted = Path(directory) / f"admitted-{run}"
    admission = driver.admit(archive, "sha256:" + sha(archive.read_bytes()), run, head, admitted, root,
                             research or head)
    return admission, admitted


def reseal(directory):
    """Recompute every aggregate a forger would recompute: digests, report and INVENTORY."""
    experiment = json.loads((directory / "experiment.json").read_text())
    experiment["plan_sha256"] = sha((directory / "plan.json").read_bytes())
    experiment["host_sha256"] = sha((directory / "host.json").read_bytes())
    driver.write_json(directory / "experiment.json", experiment)
    plan_doc = json.loads((directory / "plan.json").read_text())
    launches = [json.loads((directory / driver.launch_file(row)).read_text())
                for row in plan_doc["launches"] if (directory / driver.launch_file(row)).is_file()]
    driver.write_json(directory / "report.json", driver.build_report(experiment, launches))
    (directory / "INVENTORY").write_text(driver.inventory(directory))



class Plans(unittest.TestCase):
    def setUp(self):
        self.manifest = driver.load_manifest()

    def test_launch_ids_are_deterministic_and_unique(self):
        for environment, arm in (("windows", "idle"), ("windows", "load"), ("windows", "long"), ("wine", "idle")):
            with self.subTest(environment=environment, arm=arm):
                rows = driver.plan(self.manifest, environment, arm)
                self.assertEqual(rows, driver.plan(self.manifest, environment, arm))
                ids = [row["launch_id"] for row in rows]
                self.assertEqual(len(ids), len(set(ids)))
                self.assertTrue(all(row["launch_id"] == f"{environment}/{arm}/{row['fixture']}/r{row['repetition']}"
                                    for row in rows))
                self.assertEqual(len({driver.launch_file(row) for row in rows}), len(rows))

    def test_arms_select_their_cases_and_repeats(self):
        fixtures = [row["id"] for row in self.manifest["fixtures"]]
        self.assertEqual(len(driver.plan(self.manifest, "windows", "idle")), 3 * len(fixtures))
        self.assertEqual(len(driver.plan(self.manifest, "wine", "idle")), 2 * len(fixtures))
        load = {row["fixture"] for row in driver.plan(self.manifest, "windows", "load")}
        self.assertEqual(load, {row["id"] for row in self.manifest["fixtures"]
                                if row["class"] == "environment-dependent"})
        self.assertEqual([(row["fixture"], row["horizon_ms"]) for row in driver.plan(self.manifest, "windows", "long")],
                         [("L10", 300000)])

    def test_job_built_fixture_is_required_on_windows_and_inapplicable_under_wine(self):
        windows = [row for row in driver.plan(self.manifest, "windows", "idle") if row["fixture"] == "L07u"]
        wine = [row for row in driver.plan(self.manifest, "wine", "idle") if row["fixture"] == "L07u"]
        self.assertEqual({row["applicability"] for row in windows}, {"required"})
        self.assertEqual({row["applicability"] for row in wine}, {"inapplicable"})
        self.assertTrue(all(row["reason"] for row in wine))

    def test_undefined_and_empty_plans_are_errors(self):
        with self.assertRaisesRegex(driver.PlanError, "unknown arm"):
            driver.plan(self.manifest, "windows", "fast")
        with self.assertRaisesRegex(driver.PlanError, "not defined"):
            driver.plan(self.manifest, "wine", "load")
        manifest = copy.deepcopy(self.manifest)
        manifest["arms"]["long"]["select"] = ["L07u"]
        manifest["arms"]["long"]["environments"].append("wine")
        manifest["arms"]["long"]["repeat"]["wine"] = 1
        with self.assertRaisesRegex(driver.PlanError, "no applicable launch"):
            driver.plan(manifest, "wine", "long")
        manifest["arms"]["long"]["select"] = ["L99"]
        with self.assertRaisesRegex(driver.PlanError, "unknown fixtures"):
            driver.plan(manifest, "windows", "long")

    def test_invalid_manifests_are_rejected(self):
        text = driver.MANIFEST.read_text()
        for name, mutate in (
                ("schema", lambda m: m.update(schema="forge.entry-lifecycle-fixtures.v1")),
                ("duplicate", lambda m: m["fixtures"].append(dict(m["fixtures"][0]))),
                ("repeat", lambda m: m["arms"]["idle"]["repeat"].pop("wine")),
                ("zero", lambda m: m["arms"]["idle"]["repeat"].update(windows=0))):
            with self.subTest(name=name):
                manifest = json.loads(text)
                mutate(manifest)
                with self.assertRaises(driver.InputError):
                    driver.load_manifest(text=json.dumps(manifest))

    def test_every_fixture_declares_records_and_a_windows_hypothesis(self):
        for row in self.manifest["fixtures"]:
            with self.subTest(fixture=row["id"]):
                self.assertIn(row["action"], driver.ACTIONS)
                self.assertIn(row["class"], ("terminates", "survives-horizon", "environment-dependent"))
                self.assertEqual(row["windows"]["outcome"] is None, row["class"] == "environment-dependent")
                self.assertTrue(set(row["records"]) <= set(driver.TAGS.values()))
                self.assertIn("start", row["records"])

    def test_budget_fits_and_workflow_timeouts_cover_every_bound(self):
        workflow = (driver.REPOSITORY / driver.WORKFLOW_PATH).read_text()
        report = driver.budget_report(self.manifest, workflow)
        self.assertTrue(report["fits"], report)
        self.assertTrue(report["timeouts_cover_bounds"], report)
        self.assertTrue(report["timeouts_fit"], report)
        self.assertEqual(set(report["timeouts"]), {"source", "windows", "wine"})

    def test_budget_rejects_an_overlong_arm(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["arms"]["long"]["horizon_ms"] = 3_600_000
        self.assertFalse(driver.budget_report(manifest)["fits"])

    def test_workflow_timeouts_are_read_per_job(self):
        text = "jobs:\n  source:\n    timeout-minutes: 3\n  windows:\n    steps: []\n    timeout-minutes: 30\n"
        self.assertEqual(driver.workflow_timeouts(text), {"source": 3, "windows": 30})


class Records(unittest.TestCase):
    def test_contiguous_streams_decode(self):
        data = records((1, 0), (3, 4108), (4, 0), stream=0, thread=4104) + records((2, 0), stream=2, thread=4108)
        rows, problems = driver.decode_records(data)
        self.assertEqual(problems, [])
        self.assertEqual([row["tag"] for row in rows], ["start", "worker", "ready", "thread"])

    def test_torn_tail_is_a_problem(self):
        rows, problems = driver.decode_records(records((1, 0), (11, 42)) + b"\x01\x02")
        self.assertEqual(len(rows), 2)
        self.assertEqual(problems, ["torn record: 2 trailing bytes"])

    def test_lost_and_repeated_records_are_problems(self):
        lost = record(1, sequence=0) + record(11, 42, sequence=2)
        repeated = record(1, sequence=0) + record(11, 42, sequence=0)
        for data in (lost, repeated):
            self.assertRegex(driver.decode_records(data)[1][0], "not one contiguous sequence")

    def test_unknown_tags_and_streams_are_problems(self):
        self.assertRegex(driver.decode_records(record(99))[1][0], "unknown tag 99")
        self.assertRegex(driver.decode_records(record(1, stream=7))[1][0], "unknown record stream 7")

    def test_stream_writers_must_be_consistent(self):
        two = record(1, 0, 4104, 0, 0) + record(11, 0, 4200, 0, 1)
        self.assertRegex(driver.decode_records(two)[1][0], "several threads")
        crossed = record(1, 0, 4104, 0, 0) + record(2, 0, 4104, 2, 0)
        self.assertRegex(driver.decode_records(crossed)[1][0], "other-thread stream written by the initial")

    def test_dll_roles_follow_the_observer_and_worker_records(self):
        data = records((3, 9), thread=7) + b"".join(
            record(20, value, thread, 1, index)
            for index, (value, thread) in enumerate(((0x101, 7), (2, 9), (3, 7), (0x100, 9), (2, 5))))
        rows, problems = driver.decode_records(data)
        facts = driver.parse_observation(insert(edit(EXITED, initial_thread_id=7), "cleanup_confirmed",
                                                "worker_exit.9=10"))
        summary = driver.summarize(facts, rows, b"")
        self.assertEqual(problems, [])
        self.assertEqual(summary["dll"], ["process-attach+reserved:initial", "thread-attach:worker",
                                          "thread-detach:initial", "process-detach+reserved:worker",
                                          "thread-attach:other"])
        self.assertEqual(summary["worker_exits"], [10])


class Observations(unittest.TestCase):
    def test_valid_outcomes(self):
        self.assertEqual(check(EXITED)["outcome"], "exited")
        self.assertEqual(check(SURVIVED)["outcome"], "survived-horizon")
        self.assertEqual(check(TERMINATED)["worker_exits"], {4108: 225})

    def test_wait_failed_is_never_survival(self):
        relabelled = edit(SURVIVED, phase3_wait=0xFFFFFFFF)
        with self.assertRaisesRegex(driver.ObservationError, "phase-3 timeout"):
            check(relabelled)
        failed = insert(edit(relabelled, outcome="observer-failure", observer_status=2), "outcome",
                        "observer_failure=phase3_wait:6")
        facts = check(failed, 2)
        self.assertEqual(facts["observer_failure"], [{"operation": "phase3_wait", "error": 6, "phase": "observation"}])
        with self.assertRaisesRegex(driver.ObservationError, "without an observer failure"):
            check(edit(SURVIVED, phase1_wait=0xFFFFFFFF))

    def test_a_genuine_timeout_is_survival_with_confirmed_cleanup(self):
        facts = check(SURVIVED)
        self.assertEqual((facts["phase3_wait"], facts["cleanup.wait"], facts["cleanup_confirmed"]),
                         (driver.WAIT_TIMEOUT, 0, True))

    def test_operation_failures_require_the_observer_failure_outcome(self):
        for failure in ("process-exit-code:5", "set-proceed:6", "terminate-request:5", "snapshot-walk:18"):
            with self.subTest(failure=failure):
                hidden = insert(SURVIVED, "outcome", f"observer_failure={failure}")
                with self.assertRaisesRegex(driver.ObservationError, "must coincide"):
                    check(hidden)
                with self.assertRaisesRegex(driver.ObservationError, "differs from the observer"):
                    check(hidden, 2)
                reported = edit(hidden, outcome="observer-failure", observer_status=2)
                self.assertEqual(check(reported, 2)["observer_failure"][0]["operation"], failure.split(":")[0])

    def test_unconfirmed_termination(self):
        stuck = drop(edit(SURVIVED, cleanup__wait=258, cleanup_confirmed=0, observer_status=3),
                     "cleanup__process_exit", "cleanup__initial_final_exit", "cleanup__worker_exit.4108")
        self.assertFalse(check(stuck, 3)["cleanup_confirmed"])
        with self.assertRaisesRegex(driver.ObservationError, "cleanup_confirmed disagrees"):
            check(edit(stuck, cleanup_confirmed=1, observer_status=0))
        with self.assertRaisesRegex(driver.ObservationError, "cleanup_confirmed disagrees"):
            check(edit(stuck, observer_status=0))

    def test_missing_cleanup_confirmation_fails_closed(self):
        for text in (EXITED, SURVIVED):
            with self.assertRaisesRegex(driver.ObservationError, "cleanup_confirmed"):
                check(drop(text, "cleanup_confirmed"))
        with self.assertRaisesRegex(driver.ObservationError, "cleanup.terminate"):
            check(drop(SURVIVED, "cleanup__terminate"))

    def test_contradictory_process_and_thread_facts(self):
        cases = {
            "survived with an exit code": insert(SURVIVED, "outcome", "process_exit=0"),
            "exited without a signalled wait": edit(EXITED, phase3_wait=258),
            "exited after observer cleanup": edit(EXITED, cleanup__required=1),
            "initial live after retiring": edit(SURVIVED, threads_at_horizon_initial_live=1),
            "thread count": edit(SURVIVED, threads_at_horizon_count=2),
            "ready without a signal": edit(SURVIVED, ready=0),
            "process alive probe": edit(SURVIVED, process_alive_at_initial_retirement=0),
            "ended yet survived": edit(SURVIVED, process_probe=0, process_alive_at_initial_retirement=0),
            "STILL_ACTIVE exit": edit(EXITED, process_exit=259),
            "natural worker exit after cleanup": insert(SURVIVED, "cleanup_confirmed", "worker_exit.4108=0"),
            "termination without the action": edit(TERMINATED, action="none"),
            "missing worker exit": drop(TERMINATED, "worker_exit.4108"),
            "uncreated process outcome": UNCREATED_WITH_OUTCOME,
        }
        for name, text in cases.items():
            with self.subTest(case=name), self.assertRaises(driver.ObservationError):
                check(text)

    def test_duplicates_are_rejected(self):
        with self.assertRaisesRegex(driver.ObservationError, "duplicate fact process_exit"):
            check(insert(EXITED, "outcome", "process_exit=42"))
        with self.assertRaisesRegex(driver.ObservationError, "duplicate fact worker_exit.4108"):
            check(insert(TERMINATED, "cleanup_confirmed", "worker_exit.4108=225"))

    def test_malformed_values_are_rejected(self):
        for value in ("0x2a", "-1", "042", "", "4294967296", "1 "):
            with self.subTest(value=value), self.assertRaises(driver.ObservationError):
                check(edit(EXITED, process_exit=value))
        for key, value in (("ready", "2"), ("outcome", "survived"), ("action", "detach"), ("observer_status", "1")):
            with self.subTest(key=key), self.assertRaises(driver.ObservationError):
                check(edit(EXITED, **{key: value}))
        with self.assertRaisesRegex(driver.ObservationError, "unknown fact"):
            check(insert(EXITED, "outcome", "process_exit_guess=42"))
        with self.assertRaisesRegex(driver.ObservationError, "malformed line"):
            check(insert(EXITED, "outcome", "process_exit"))

    def test_truncated_observations_are_rejected(self):
        for text in ("", EXITED[:-1], drop(EXITED, "observer_complete"), EXITED[:len(EXITED) // 2]):
            with self.assertRaises(driver.ObservationError):
                check(text)

    def test_status_disagreement_is_rejected(self):
        with self.assertRaisesRegex(driver.ObservationError, "differs from the observer's exit status"):
            check(EXITED, 2)
        with self.assertRaisesRegex(driver.ObservationError, "rejected its arguments"):
            check(edit(EXITED, observer_status=64), 64)
        with self.assertRaisesRegex(driver.ObservationError, "status 2 without"):
            check(edit(EXITED, observer_status=2), 2)

    def test_cleanup_failures_keep_the_outcome_but_never_qualify(self):
        text = edit(insert(drop(EXITED, "initial_final_exit"), "cleanup_confirmed",
                           "observer_failure=final-exit-code:6"), observer_status=2)
        self.assertEqual(check(text, 2)["observer_failure"][0]["phase"], "cleanup")
        self.assertEqual(self.derive(text, 2)["status"], "observer-failure")

    def derive(self, text, status=0, records_hex=None, fixture_id="L01", **raw):
        manifest = driver.load_manifest()
        planned = next(row for row in driver.plan(manifest, "windows", "idle") if row["fixture"] == fixture_id)
        data = {"observer_exit": status, "launch_failure": None, "observation": text,
                "records_hex": records_hex if records_hex is not None else records((1, 0), (11, 42)).hex(),
                "stdout_hex": "", "fault": None, "lifecycle": None, **raw}
        return driver.derive(planned, data, driver.fixture(manifest, planned["fixture"]))

    def test_derivation_statuses(self):
        self.assertEqual(self.derive(EXITED)["comparison"]["result"], "consistent")
        cases = (
            ("observed", self.derive(EXITED)),
            ("infrastructure-failure", self.derive(None, 4)),
            ("infrastructure-failure", self.derive(EXITED, None, launch_failure="LifecycleTimeout")),
            ("invalid-observation", self.derive(EXITED, 2)),
            ("invalid-observation", self.derive(edit(EXITED, horizon_ms=5000))),
            ("fault-injected", self.derive(edit(EXITED, fault="resume"))),
            ("guest-publication-failure", self.derive(edit(EXITED, process_exit=111, initial_final_exit=111))),
            ("guest-setup-failure", self.derive(edit(EXITED, process_exit=113, initial_final_exit=113))),
            ("incomplete-records", self.derive(EXITED, records_hex=records((1, 0)).hex())),
            ("incomplete-records", self.derive(EXITED, records_hex=(records((1, 0), (11, 42)) + b"\0").hex())),
            ("unavailable-required", self.derive(EXITED, unavailable="job-built.json is missing")),
        )
        for expected, derived in cases:
            with self.subTest(expected=expected, detail=derived.get("detail")):
                self.assertEqual(derived["status"], expected)
        contradicted = self.derive(edit(EXITED, process_exit=43, initial_final_exit=43))
        self.assertEqual(contradicted["comparison"]["result"], "contradicts")

    def test_a_publication_failure_is_never_an_observation(self):
        self.assertEqual(self.derive(EXITED[: EXITED.index("cleanup_confirmed")], 4)["status"],
                         "infrastructure-failure")

    def test_comparison_is_recomputed_from_the_summary(self):
        summary = driver.summarize(driver.parse_observation(SURVIVED), [], b"")
        hypothesis = {"outcome": None, "process_exit": 42, "stdout_hex": "70726f62650d0a", "initial_exit": 2}
        result = driver.compare(hypothesis, summary)
        self.assertEqual(result["result"], "contradicts")
        self.assertEqual([item["field"] for item in result["mismatches"]], ["initial_exit"])
        self.assertEqual(result["unobserved"], ["process_exit", "stdout_hex"])
        self.assertEqual(driver.compare({"outcome": None}, summary)["result"], "not-predicted")

    def test_a_guest_outliving_a_faulted_cleanup_needs_the_observers_own_report(self):
        text = drop(edit(SURVIVED, fault="cleanup-terminate", cleanup__terminate=0, cleanup__wait=258,
                         cleanup_confirmed=0, observer_status=3),
                    "cleanup__process_exit", "cleanup__initial_final_exit", "cleanup__worker_exit.4108")
        text = insert(text, "cleanup__terminate", "observer_failure=cleanup-terminate:536874767")
        terminated = {"process_terminated": True}
        self.assertTrue(driver.outlived_observer({"observation": text, "lifecycle": terminated}, "cleanup-terminate"))
        self.assertFalse(driver.outlived_observer({"observation": text, "lifecycle": None}, "cleanup-terminate"))
        self.assertFalse(driver.outlived_observer({"observation": text, "lifecycle": terminated}, "cleanup.wait"))
        self.assertFalse(driver.outlived_observer({"observation": None, "lifecycle": terminated}, "cleanup-terminate"))
        self.assertFalse(driver.outlived_observer({"observation": SURVIVED, "lifecycle": terminated},
                                                  "cleanup-terminate"))

    def test_fixture_verdicts(self):
        verdict = driver.fixture_verdict
        self.assertEqual(verdict({"observed": 3}, {"consistent": 3}), "consistent")
        self.assertEqual(verdict({"observed": 3}, {"consistent": 2, "contradicts": 1}), "contradicting")
        self.assertEqual(verdict({"observed": 2, "observer-failure": 1}, {"contradicts": 1}), "contradicting")
        self.assertEqual(verdict({"observed": 2, "observer-failure": 1}, {"consistent": 2}), "observer-failure")
        self.assertEqual(verdict({"observed": 2, "infrastructure-failure": 1}, {"consistent": 2}),
                         "infrastructure-failure")
        self.assertEqual(verdict({"observed": 2, "incomplete-records": 1}, {"consistent": 2}), "incomplete")
        self.assertEqual(verdict({"inapplicable": 2}, {}), "inapplicable")


class ProducerArtifact(unittest.TestCase):
    """A synthetic producer artifact, admitted against the real research checkout."""

    HEAD = "a" * 40
    MERGE = "b" * 40
    RUN = "4242"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.manifest = driver.load_manifest()
        self.inputs = self.dir / "inputs"
        self.inputs.mkdir()
        for name in driver.input_names(self.manifest):
            (self.inputs / name).write_bytes(name.encode())
        self.seal()

    def environ(self, **values):
        return {"GITHUB_RUN_ID": self.RUN, "GITHUB_RUN_ATTEMPT": "1", "GITHUB_SHA": self.MERGE,
                "FORGE_PRODUCER_HEAD_SHA": self.HEAD, **values}

    def write_sums(self):
        lines = [f"{sha((self.inputs / name).read_bytes())}  {name}" for name in driver.input_names(self.manifest)]
        (self.inputs / "SHA256SUMS").write_text("\n".join(lines) + "\n")

    def seal(self, identity_edit=None):
        self.write_sums()
        identity = driver.producer_identity(self.inputs, None, self.environ(),
                                            tools={tool: {"version": tool, "sha256": "0" * 64}
                                                   for tool in driver.TOOLS})
        if identity_edit:
            identity_edit(identity)
        (self.inputs / "identity.json").write_bytes(driver.canonical(identity))

    def bundle(self, extra=(), skip=()):
        archive = self.dir / f"inputs-{len(list(self.dir.glob('*.zip')))}.zip"
        with zipfile.ZipFile(archive, "w") as bundle:
            for path in sorted(self.inputs.iterdir()):
                if path.name not in skip:
                    bundle.write(path, path.name)
            for name, data in extra:
                bundle.writestr(name, data)
        return archive, "sha256:" + sha(archive.read_bytes())

    def admit(self, archive=None, digest=None, research=None, run=None, head=None, root=driver.REPOSITORY):
        if archive is None:
            archive, digest = self.bundle()
        out = self.dir / f"admitted-{len(list(self.dir.glob('admitted-*')))}"
        admission = driver.admit(archive, digest, run or self.RUN, head or self.HEAD, out, root, research or self.HEAD)
        return admission, out


class Producer(ProducerArtifact):
    def test_synthetic_producer_identity_is_independent_of_archive_time(self):
        digests = []
        for year in (2025, 2026):
            with patch("zipfile.time.localtime", return_value=(year, 1, 1, 0, 0, 0, 2, 1, -1)):
                admission, _ = synthesize_producer(self.dir / f"clock-{year}")
            digests.append(admission["artifact_digest"])
        self.assertEqual(digests[0], digests[1])

    def test_matching_identity_is_admitted(self):
        admission, out = self.admit()
        self.assertEqual(admission["compatibility"], "same-revision")
        self.assertEqual(admission["sha256sums"], sha((out / "SHA256SUMS").read_bytes()))
        self.assertEqual(driver.verify_inputs(out, self.manifest, admission)["lifecycle-return.exe"]["identity"],
                         "producer-sha256sums")

    def test_a_different_revision_with_identical_sources_is_compatible(self):
        admission, _ = self.admit(research="c" * 40)
        self.assertEqual(admission["compatibility"], "identical-experiment-sources")

    def test_a_stale_producer_is_rejected_even_when_resealed(self):
        def stale(identity):
            identity["sources"][driver.MANIFEST_PATH] = "0" * 64
        self.seal(stale)
        with self.assertRaisesRegex(driver.InputError, "differ in experiment sources"):
            self.admit()

    def test_modified_research_sources_are_rejected(self):
        for path in (driver.MANIFEST_PATH, "tests/differential/reference/entry-lifecycle/observe.c",
                     driver.DRIVER_PATH, driver.WORKFLOW_PATH):
            with self.subTest(path=path):
                root = self.dir / f"root-{Path(path).name}"
                for source in driver.EXPERIMENT_SOURCES:
                    (root / source).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(driver.REPOSITORY / source, root / source)
                with open(root / path, "a") as stream:
                    stream.write("\n" if path.endswith(".json") else "# changed\n")
                with self.assertRaisesRegex(driver.InputError, "differ in experiment sources"):
                    self.admit(root=root)

    def test_github_digest_is_required_and_checked(self):
        archive, digest = self.bundle()
        for wrong in (None, "", "sha256:" + "0" * 64, digest.upper(), digest[7:]):
            with self.subTest(digest=wrong), self.assertRaises(driver.InputError):
                self.admit(archive, wrong)

    def test_run_and_head_must_match_github(self):
        with self.assertRaisesRegex(driver.InputError, "GitHub reports run"):
            self.admit(run="4243")
        with self.assertRaisesRegex(driver.InputError, "GitHub reports run"):
            self.admit(head="d" * 40)

    def test_wrong_or_regenerated_sums_are_rejected(self):
        self.seal(lambda identity: identity.update(sha256sums="0" * 64))
        with self.assertRaisesRegex(driver.InputError, "recorded digest"):
            self.admit()
        self.seal()
        (self.inputs / "lifecycle-return.exe").write_bytes(b"substituted")
        with self.assertRaisesRegex(driver.InputError, "differs from SHA256SUMS"):
            self.admit()
        self.write_sums()
        with self.assertRaisesRegex(driver.InputError, "recorded digest"):
            self.admit()

    def test_missing_identity_and_unexpected_members_are_rejected(self):
        with self.assertRaisesRegex(driver.InputError, "no identity.json"):
            self.admit(*self.bundle(skip=("identity.json",)))
        with self.assertRaisesRegex(driver.InputError, "unlisted files"):
            self.admit(*self.bundle(extra=(("extra.exe", b"x"),)))
        with self.assertRaisesRegex(driver.InputError, "plain file name"):
            self.admit(*self.bundle(extra=(("../escape.exe", b"x"),)))
        self.seal(lambda identity: identity.update(schema="forge.entry-lifecycle-producer.v0"))
        with self.assertRaisesRegex(driver.InputError, "unexpected schema"):
            self.admit()

    def test_producer_identity_requires_its_run_and_listed_inputs(self):
        with self.assertRaisesRegex(driver.InputError, "FORGE_PRODUCER_HEAD_SHA"):
            driver.producer_identity(self.inputs, None, self.environ(FORGE_PRODUCER_HEAD_SHA=""), tools={})
        (self.inputs / "lifecycle-dll.dll").write_bytes(b"changed")
        with self.assertRaisesRegex(driver.InputError, "differs from SHA256SUMS"):
            driver.producer_identity(self.inputs, None, self.environ(), tools={})

    def test_admitted_sums_bind_the_inputs(self):
        admission, out = self.admit()
        (out / "lifecycle-return.exe").write_bytes(b"substituted")
        with self.assertRaisesRegex(driver.InputError, "not the admitted producer image"):
            driver.verify_inputs(out, self.manifest, admission)
        with self.assertRaisesRegex(driver.InputError, "not the admitted producer manifest"):
            driver.verify_inputs(out, self.manifest, {**admission, "sha256sums": "0" * 64})


class JobBuilt(unittest.TestCase):
    IMPORTS = "  Dump of file x\n    VCRUNTIME140.dll\n    api-ms-win-crt-runtime-l1-1-0.dll\n    KERNEL32.dll\n"
    ENVIRON = {"GITHUB_RUN_ID": "7", "GITHUB_RUN_ATTEMPT": "1", "VCToolsVersion": "14.44.35207",
               "WindowsSDKVersion": "10.0.26100.0\\", "VisualStudioVersion": "17.0"}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.manifest = driver.load_manifest()
        self.row = next(row for row in self.manifest["fixtures"] if row.get("producer") == "msvc-in-job")
        (self.dir / self.row["name"]).write_bytes(b"MZ msvc")

    def record(self, imports=IMPORTS, **environ):
        return driver.job_built_record(self.dir / self.row["name"], self.row["source"], "cl /O2 /MD ucrt-main.c",
                                       "Microsoft (R) C/C++ Optimizing Compiler Version 19.44",
                                       "Microsoft (R) Incremental Linker Version 14.44", imports,
                                       {**self.ENVIRON, **environ})

    def validate(self, record):
        return driver.validate_job_built(record, self.dir, self.manifest, self.ENVIRON)

    def test_a_valid_record_binds_the_exe(self):
        self.assertEqual(self.validate(self.record())["identity"], "job-built")

    def test_invalid_records_are_rejected(self):
        cases = {
            "missing": None,
            "source": {**self.record(), "source": {"path": self.row["source"], "sha256": "0" * 64}},
            "name": {**self.record(), "name": "other.exe"},
            "toolchain": self.record(VCToolsVersion=""),
            "arguments": {**self.record(), "arguments": ""},
            "static CRT": self.record(imports="    KERNEL32.dll\n"),
            "other run": self.record(GITHUB_RUN_ATTEMPT="2"),
        }
        for name, record in cases.items():
            with self.subTest(case=name), self.assertRaises(driver.InputError):
                self.validate(record)

    def test_a_substituted_exe_is_rejected(self):
        record = self.record()
        (self.dir / self.row["name"]).write_bytes(b"MZ other")
        with self.assertRaisesRegex(driver.InputError, "differs from job-built.json"):
            self.validate(record)


class Experiments(ProducerArtifact):
    """check_experiment over a synthetic retained experiment, and mutations that re-seal every
    count, digest and inventory entry that a careless or deliberate edit would leave stale."""

    def build(self, environment="windows", arm="long", attempt="1"):
        admission, inputs = self.admit()
        out = self.dir / f"experiments-{len(list(self.dir.glob('experiments-*')))}"
        return synthesize_experiment(out, admission, inputs, environment, arm, run="900", attempt=attempt,
                                     research=self.HEAD)

    def check(self, directory, sources=None):
        return driver.check_experiment(directory, self.manifest, sources)

    @staticmethod
    def mutate_json(path, change):
        document = json.loads(path.read_text())
        change(document)
        driver.write_json(path, document)

    def resealed(self, mutate, arm="long"):
        directory = self.build(arm=arm)
        mutate(directory)
        reseal(directory)
        return self.check(directory)

    def test_a_faithful_experiment_is_valid(self):
        directory = self.build()
        self.assertEqual(self.check(directory, driver.source_identities()), [])
        report = json.loads((directory / "report.json").read_text())
        self.assertTrue(report["complete"])
        # The synthetic L10 observation has no stdout, which contradicts the hypothesis.
        self.assertEqual(report["fixtures"]["L10"]["verdict"], "contradicting")

    def test_an_unavailable_job_built_fixture_is_valid_but_incomplete(self):
        directory = self.build(arm="idle")
        self.assertEqual(self.check(directory), [])
        report = json.loads((directory / "report.json").read_text())
        self.assertFalse(report["complete"])
        self.assertEqual(report["statuses"]["unavailable-required"], 3)
        self.assertEqual(report["fixtures"]["L07u"]["verdict"], "incomplete")

    def test_unsealed_edits_are_detected(self):
        directory = self.build()
        (directory / "host.json").write_text("{}\n")
        problems = self.check(directory)
        self.assertIn("INVENTORY differs from the experiment's files", problems)
        self.assertIn("experiment.json host_sha256 differs from host.json", problems)

    def test_resealed_inventory_and_evidence_mutations_are_rejected(self):
        def first(directory):
            return sorted((directory / "launches").glob("*.json"))[0]

        def drop_launch(directory):
            first(directory).unlink()

        def drop_planned_launch(directory):
            planned = json.loads(first(directory).read_text())["planned"]
            first(directory).unlink()
            self.mutate_json(directory / "plan.json", lambda doc: doc["launches"].remove(planned))

        def duplicate(directory):
            self.mutate_json(directory / "plan.json", lambda doc: doc["launches"].append(doc["launches"][0]))

        def unexpected(directory):
            shutil.copyfile(first(directory), directory / "launches" / "L99-r1.json")

        def substitute(directory):
            self.mutate_json(first(directory), lambda doc: doc["image"].update(sha256="0" * 64))

        def horizon(directory):
            self.mutate_json(directory / "plan.json", lambda doc: doc["launches"][0].update(horizon_ms=1000))
            self.mutate_json(first(directory), lambda doc: doc["planned"].update(horizon_ms=1000))

        def repeat(directory):
            def add(doc):
                doc["launches"].append({**doc["launches"][0], "repetition": 2,
                                        "launch_id": doc["launches"][0]["launch_id"][:-1] + "2"})
            self.mutate_json(directory / "plan.json", add)
            document = json.loads(first(directory).read_text())
            document["planned"] = json.loads((directory / "plan.json").read_text())["launches"][1]
            driver.write_json(directory / driver.launch_file(document["planned"]), document)

        def empty(directory):
            self.mutate_json(directory / "plan.json", lambda doc: doc.update(launches=[]))
            first(directory).unlink()

        def mismatches(directory):
            self.mutate_json(first(directory), lambda doc: doc["derived"].update(
                comparison={"result": "consistent", "mismatches": [], "unobserved": []}))

        def status(directory):
            self.mutate_json(first(directory), lambda doc: doc["derived"].update(status="observer-failure"))

        def raw(directory):
            self.mutate_json(first(directory), lambda doc: doc["raw"].update(
                observation=edit(doc["raw"]["observation"], process_exit=43, initial_final_exit=43)))

        def authority(directory):
            self.mutate_json(directory / "experiment.json", lambda doc: doc.update(authority="comparative"))

        def producer(directory):
            (directory / "producer" / "SHA256SUMS").write_text("0" * 64 + "  lifecycle-return.exe\n")

        def attribution(directory):
            self.mutate_json(directory / "producer" / "admission.json", lambda doc: doc.update(run_id="1"))

        def regenerated(directory):
            self.mutate_json(directory / "experiment.json", lambda doc: doc["producer"].update(
                identity_sha256="0" * 64))

        cases = {"dropped launch": drop_launch, "dropped planned launch": drop_planned_launch,
                 "duplicate launch": duplicate, "unexpected launch": unexpected,
                 "substituted image": substitute, "changed horizon": horizon, "extra repetition": repeat,
                 "empty plan": empty, "edited mismatch list": mismatches, "edited status": status,
                 "modified raw facts": raw, "windows labelled comparative": authority,
                 "replaced producer manifest": producer, "wrong attribution": attribution,
                 "regenerated metadata": regenerated}
        for name, mutate in cases.items():
            with self.subTest(case=name):
                self.assertNotEqual(self.resealed(mutate), [])

    def test_silently_excluding_the_job_built_fixture_is_rejected(self):
        def exclude(directory):
            for path in (directory / "launches").glob("L07u-*.json"):
                path.unlink()
            self.mutate_json(directory / "plan.json", lambda doc: doc.update(
                launches=[row for row in doc["launches"] if row["fixture"] != "L07u"]))
        self.assertIn("plan.json differs from the manifest's plan", self.resealed(exclude, arm="idle"))

    def test_a_job_built_launch_needs_a_job_built_record(self):
        def claim(directory):
            for path in (directory / "launches").glob("L07u-*.json"):
                self.mutate_json(path, lambda doc: doc.update(image={"sha256": "0" * 64, "identity": "job-built"}))
        problems = self.resealed(claim, arm="idle")
        self.assertTrue(any("image identity differs" in problem for problem in problems), problems)

    def test_a_partial_experiment_is_valid_but_never_complete(self):
        directory = self.build()
        self.mutate_json(directory / "plan.json", lambda doc: doc.update(partial=True))
        self.mutate_json(directory / "experiment.json", lambda doc: doc.update(partial=True))
        reseal(directory)
        self.assertEqual(self.check(directory), [])
        self.assertFalse(json.loads((directory / "report.json").read_text())["complete"])

    def test_research_sources_are_checked_when_given(self):
        directory = self.build()
        sources = {**driver.source_identities(), driver.DRIVER_PATH: "0" * 64}
        self.assertIn("recorded research sources differ from the research revision", self.check(directory, sources))

    def test_missing_records_are_reported(self):
        directory = self.build()
        (directory / "host.json").unlink()
        self.assertEqual(self.check(directory), ["missing host.json"])
        directory = self.build(attempt="2")
        (directory / "producer" / "identity.json").unlink()
        self.assertEqual(self.check(directory), ["missing producer/identity.json"])


@unittest.skipUnless(OBSERVER_FAKE, "needs --observer-fake (CTest entry_lifecycle_observer)")
class ObserverFake(unittest.TestCase):
    """The unchanged observer against scripted Win32 results: exit status, strict parsing,
    classification and released handles for each scenario and injected fault."""

    # scenario: (observer exit, outcome, fixture whose action it scripts, derived status)
    SCENARIOS = {
        "exits": (0, "exited", "L01", "incomplete-records"),
        "survives": (0, "survived-horizon", "L03", "incomplete-records"),
        "release": (0, "exited", "L04", "incomplete-records"),
        "terminate": (0, "terminated-by-request", "L11", "incomplete-records"),
        "wait-failed": (2, "observer-failure", "L03", "observer-failure"),
        "cleanup-stuck": (3, "survived-horizon", "L03", "unconfirmed-cleanup"),
        "terminate-stuck": (3, "observer-failure", "L11", "unconfirmed-cleanup"),
    }
    FIXTURE_SCENARIO = {"L01": "exits", "L04": "release", "L11": "terminate", "L03": "survives"}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.manifest = driver.load_manifest()

    def run_fake(self, scenario, fault=None):
        work = self.dir / f"{scenario}-{fault or 'none'}"
        work.mkdir()
        result = subprocess.run([OBSERVER_FAKE, scenario, str(work), *([f"fault={fault}"] if fault else [])],
                                capture_output=True, timeout=30)
        observation = work / "observation.txt"
        raw = {"observer_exit": result.returncode, "launch_failure": None,
               "observation": observation.read_text() if observation.is_file() else None,
               "records_hex": (work / "records.bin").read_bytes().hex() if (work / "records.bin").is_file() else "",
               "stdout_hex": "", "fault": fault, "lifecycle": None}
        self.assertEqual((work / "handles.txt").read_text(), "open=0\n", f"{scenario}/{fault} leaked a handle")
        return raw

    def derive(self, fixture_id, raw):
        row = driver.fixture(self.manifest, fixture_id)
        planned = {"launch_id": f"fake/{fixture_id}", "fixture": fixture_id, "name": row["name"], "horizon_ms": 5000,
                   "action": row["action"], "applicability": "required", "producer": "generate.py"}
        return driver.derive(planned, raw, row)

    def test_scenarios(self):
        for scenario, (status, outcome, fixture_id, derived) in self.SCENARIOS.items():
            with self.subTest(scenario=scenario):
                raw = self.run_fake(scenario)
                self.assertEqual(raw["observer_exit"], status)
                facts = driver.parse_observation(raw["observation"])
                driver.check_observation(facts, status)
                self.assertEqual(facts["outcome"], outcome)
                self.assertEqual(self.derive(fixture_id, raw)["status"], derived)

    def test_wait_failed_never_reports_survival(self):
        facts = driver.parse_observation(self.run_fake("wait-failed")["observation"])
        self.assertEqual((facts["phase3_wait"], facts["outcome"]), (0xFFFFFFFF, "observer-failure"))
        self.assertNotIn("threads_at_horizon_count", facts)

    def test_every_injected_fault_is_named_and_classified(self):
        for operation, fixture_id in driver.FAULT_OPERATIONS.items():
            with self.subTest(operation=operation):
                raw = self.run_fake(self.FIXTURE_SCENARIO[fixture_id], operation)
                result = self.derive(fixture_id, raw)
                if operation == "publish":
                    self.assertEqual((raw["observer_exit"], result["status"]),
                                     (driver.OBSERVER_UNPUBLISHED, "infrastructure-failure"))
                else:
                    self.assertEqual(result["status"], "fault-injected", result)
                    self.assertIn(operation, [item["operation"] for item in result["failures"]])

    def test_an_empty_fault_is_a_usage_error(self):
        work = self.dir / "usage"
        work.mkdir()
        result = subprocess.run([OBSERVER_FAKE, "exits", str(work), "fault="], capture_output=True, timeout=30)
        self.assertEqual(result.returncode, driver.OBSERVER_USAGE)


if __name__ == "__main__":
    # The observer CTest runs only the harness suite; windows_entry_lifecycle runs the others.
    unittest.main(argv=[sys.argv[0], *(["ObserverFake"] if OBSERVER_FAKE else sys.argv[1:])], verbosity=2)
