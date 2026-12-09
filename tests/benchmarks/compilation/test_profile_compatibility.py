"""Versioned profile/lifetime controls; synthetic records never certify native execution."""

import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import calibrate
import contracts
from evidence_fixtures import native_records, synthetic_build1a_history_sources
import run
from test_calibration_evidence import FINAL, extract_calibration, write_json
import validate_calibration
import validate_observations as observations
from validate_lifetimes import BUILD0, BUILD1A, LIFETIME_SCHEMA, OWNERS, validate_lifetimes


CURRENT = {"profile_contract": BUILD1A}
HISTORICAL = {"profile_contract": BUILD0}


def release_record(profile):
    """Place synthetic releases in existing serial gaps, without changing stages."""
    stages = {stage["stage"]: stage for stage in profile["stages"]}
    verification, serialization = stages["ir_verification"], stages["ir_serialization"]
    times = ((verification["end_unix_ns"] + serialization["start_unix_ns"]) // 2,
             serialization["end_unix_ns"] + 1, serialization["end_unix_ns"] + 2)
    peaks = (verification["parent_lifetime_peak_rss_end_bytes"],
             serialization["parent_lifetime_peak_rss_end_bytes"],
             serialization["parent_lifetime_peak_rss_end_bytes"])
    return {"schema": LIFETIME_SCHEMA, "pid": profile["pid"], "success": profile["success"],
            "releases": [{"owner": owner, "released_unix_ns": timestamp,
                          "parent_rss_bytes": None, "parent_lifetime_peak_rss_bytes": peak}
                         for owner, timestamp, peak in zip(OWNERS, times, peaks)]}


def fixture(mode="object", optimization="O0"):
    names = observations.pipeline({"mode": mode, "optimization": optimization})
    stages = []
    for index, name in enumerate(names):
        start, end = (100, 2000) if index == 0 else (100 + index * 100, 150 + index * 100)
        stages.append({"stage": name, "complete": True, "failed": False,
                       "start_unix_ns": start, "end_unix_ns": end,
                       "wall_seconds": .5 if index == 0 else .01,
                       "parent_cpu_seconds": .5 if index == 0 else .01,
                       "parent_rss_start_bytes": 100, "parent_rss_end_bytes": 100,
                       "parent_lifetime_peak_rss_start_bytes": 100,
                       "parent_lifetime_peak_rss_end_bytes": 100})
    counts = {name: 1 for name in observations.COUNTERS}
    if optimization == "O0":
        counts["optimized_bitcode_bytes"] = None
    if mode == "ir":
        counts["native_object_bytes"] = counts["native_object_text_bytes"] = None
    if mode != "native":
        counts["final_executable_bytes"] = counts["final_executable_text_bytes"] = None
    profile = {"schema": observations.PROFILE_SCHEMA, "pid": 42, "success": True,
               "counts": counts, "stages": stages}
    receipt = {"pid": 42, "returncode": 0, "stop_reason": None,
               "started_unix_ns": 50, "completion_detected_unix_ns": 2100, "wall_seconds": 1,
               "wait4": {"maxrss_raw": 1000, "maxrss_raw_unit": "bytes", "user_seconds": 1, "system_seconds": 0},
               "samples": [], "sampling_errors": [], "sampled_process_group_peak_rss_bytes": 0}
    return profile, receipt, release_record(profile)


class LifetimeObservationTests(unittest.TestCase):
    def setUp(self):
        self.profile, self.receipt, self.record = fixture()

    def check(self, records=None, **kwargs):
        return validate_lifetimes([self.record] if records is None else records, self.profile, self.receipt,
                                  contract=CURRENT, mode="object", optimization="O0", **kwargs)

    def test_owning_ir_o0_o2_and_native_have_their_actual_boundaries(self):
        for execution, mode, optimization in (("driver", "ir", "O0"), ("driver", "object", "O0"),
                                              ("driver", "object", "O2"), ("driver", "native", "O2"),
                                              ("cli", "ir", "O0"), ("cli", "native", "O2")):
            with self.subTest(execution=execution, mode=mode, optimization=optimization):
                profile, receipt, record = fixture(mode, optimization)
                result = validate_lifetimes([record], profile, receipt, contract=CURRENT,
                                            execution=execution, mode=mode, optimization=optimization)
                self.assertTrue(result["complete"])
                self.assertTrue(result["owners_complete"])
                if mode == "ir":
                    self.assertNotIn("code_generation", [stage["stage"] for stage in profile["stages"]])
                if optimization == "O0":
                    self.assertNotIn("optimization", [stage["stage"] for stage in profile["stages"]])

    def test_current_success_requires_lifetime_record(self):
        with self.assertRaisesRegex(ValueError, "omitted required lifetime"):
            self.check([])

    def test_historical_stream_rejects_new_lifetime_observation(self):
        with self.assertRaisesRegex(ValueError, "historical producer"):
            observations.compiler_records(json.dumps(self.record), HISTORICAL)

    def test_unknown_schema_and_duplicate_lifetime_are_not_ignored(self):
        unknown = dict(self.record, schema="forge.compilation-lifetimes.v2")
        for stream, error in ((json.dumps(unknown), "unknown raw compiler"),
                              (json.dumps(self.record) + "\n" + json.dumps(self.record), "duplicate lifetime")):
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                observations.compiler_records(stream, CURRENT)

    def test_profile_remains_final_record(self):
        with self.assertRaisesRegex(ValueError, "follows completed profile"):
            observations.compiler_records(json.dumps(self.profile) + "\n" + json.dumps(self.record), CURRENT)

    def test_duplicate_json_fields_are_rejected(self):
        stream = json.dumps(self.record).replace('"pid": 42', '"pid": 42, "pid": 43')
        with self.assertRaisesRegex(ValueError, "duplicate raw compiler JSON field"):
            observations.compiler_records(stream, CURRENT)

    def test_pid_is_bound_to_profile_and_independent_observer(self):
        self.record["pid"] += 1
        with self.assertRaisesRegex(ValueError, "PID contradicts compiler"):
            self.check()
        self.profile["pid"] += 1
        with self.assertRaisesRegex(ValueError, "another measured process"):
            self.check()

    def test_record_fields_and_types_are_exact(self):
        for transform in (lambda record: record.update(extra=True),
                          lambda record: record.update(success=1),
                          lambda record: record.update(pid=True),
                          lambda record: record.update(releases=[]),
                          lambda record: record["releases"][0].update(extra=True)):
            with self.subTest(transform=transform):
                record = copy.deepcopy(self.record)
                transform(record)
                with self.assertRaises(ValueError):
                    self.check([record])

    def test_unique_owner_destruction_order_is_required(self):
        for owners in (("analyzed_image", "llvm_context", "llvm_module"),
                       ("analyzed_image", "llvm_module", "llvm_module")):
            record = copy.deepcopy(self.record)
            for release, owner in zip(record["releases"], owners):
                release["owner"] = owner
            with self.subTest(owners=owners), self.assertRaisesRegex(ValueError, "owner destruction order"):
                self.check([record])

    def test_module_release_requires_completed_serialization(self):
        serialization = next(stage for stage in self.profile["stages"] if stage["stage"] == "ir_serialization")
        self.record["releases"][1]["released_unix_ns"] = serialization["end_unix_ns"] - 1
        with self.assertRaisesRegex(ValueError, "module release precedes completed serialization"):
            self.check()

    def test_context_must_follow_module_destruction(self):
        self.record["releases"][2]["released_unix_ns"] = self.record["releases"][1]["released_unix_ns"] - 1
        with self.assertRaisesRegex(ValueError, "timestamps are reordered"):
            self.check()

    def test_backend_cannot_start_before_context_release(self):
        backend = next(stage for stage in self.profile["stages"] if stage["stage"] == "code_generation")
        backend["start_unix_ns"] = self.record["releases"][2]["released_unix_ns"] - 1
        with self.assertRaisesRegex(ValueError, "backend started before required owner release"):
            self.check()

    def test_analysis_release_follows_verification_and_precedes_serialization(self):
        for stage_name, field, delta, error in (("ir_verification", "end_unix_ns", -1, "precedes completed generation"),
                                               ("ir_serialization", "start_unix_ns", 1, "follows serialization start")):
            stage = next(stage for stage in self.profile["stages"] if stage["stage"] == stage_name)
            record = copy.deepcopy(self.record)
            record["releases"][0]["released_unix_ns"] = stage[field] + delta
            with self.subTest(stage=stage_name), self.assertRaisesRegex(ValueError, error):
                self.check([record])

    def test_resource_values_are_nullable_nonnegative_integers(self):
        for value in (-1, True, 1.5, "100"):
            record = copy.deepcopy(self.record)
            record["releases"][0]["parent_rss_bytes"] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "resource observation"):
                self.check([record])

    def test_cumulative_highwater_cannot_decrease_at_release(self):
        self.record["releases"][1]["parent_lifetime_peak_rss_bytes"] = 99
        with self.assertRaisesRegex(ValueError, "high-water observation decreased"):
            self.check()

    def test_rss_reclamation_is_not_a_required_owner_observation(self):
        for release in self.record["releases"]:
            release["parent_rss_bytes"] = 100
        self.assertTrue(self.check()["complete"])
        for release in self.record["releases"]:
            release["parent_rss_bytes"] = None
            release["parent_lifetime_peak_rss_bytes"] = None
        self.assertTrue(self.check()["complete"])

    def test_borrowed_api_cannot_claim_caller_destruction(self):
        self.assertFalse(self.check([], execution="borrowed")["owners_complete"])
        with self.assertRaisesRegex(ValueError, "caller-owned"):
            self.check(execution="borrowed")

    def test_profile_disabled_path_has_neither_profile_nor_lifetimes(self):
        self.profile = None
        self.assertIsNone(self.check([], profiling=False)["record"])
        with self.assertRaisesRegex(ValueError, "profiling-disabled"):
            self.check(profiling=False)

    def test_failed_frontend_absence_is_instrumentation_limit(self):
        self.receipt["returncode"] = 1
        self.profile["success"] = False
        self.profile["stages"] = self.profile["stages"][:6]
        self.profile["stages"][0]["failed"] = self.profile["stages"][-1]["failed"] = True
        result = self.check([])
        self.assertFalse(result["complete"])
        self.assertIn("uninstrumented", " ".join(result["limitations"]))

    def test_failed_serialization_can_retain_only_analysis_release(self):
        self.receipt["returncode"] = 1
        self.profile["success"] = self.record["success"] = False
        self.profile["stages"] = self.profile["stages"][:8]
        self.profile["stages"][0]["failed"] = self.profile["stages"][-1]["failed"] = True
        self.record["releases"] = self.record["releases"][:1]
        result = self.check()
        self.assertFalse(result["complete"])
        self.assertFalse(result["owners_complete"])

    def test_backend_failure_retains_releases_without_claiming_success(self):
        self.receipt["returncode"] = 1
        self.profile["success"] = self.record["success"] = False
        self.profile["stages"].pop()
        self.profile["stages"][0]["failed"] = self.profile["stages"][-1]["failed"] = True
        result = self.check()
        self.assertTrue(result["owners_complete"])
        self.assertFalse(result["complete"])
        with self.assertRaisesRegex(ValueError, "omitted required lifetime"):
            self.check([])
        self.record["success"] = True
        with self.assertRaisesRegex(ValueError, "success contradicts process"):
            self.check()

    def test_interruption_does_not_invent_a_completed_release_sequence(self):
        self.receipt.update(returncode=-9, stop_reason="timeout")
        with self.assertRaisesRegex(ValueError, "outcome contradicts process"):
            self.check()
        self.profile = None
        self.assertFalse(self.check([])["complete"])

    def test_sparse_historical_ir_receipt_requires_explicit_limitation(self):
        profile, _, record = fixture("ir", "O0")
        receipt = {"returncode": 0, "argv": ["retained-driver", "input", "output"]}
        with self.assertRaisesRegex(ValueError, "measured process"):
            validate_lifetimes([record], profile, receipt, contract=CURRENT, mode="ir", optimization="O0")
        result = validate_lifetimes([record], profile, receipt, contract=CURRENT, mode="ir", optimization="O0",
                                    allow_unmeasured=True)
        self.assertIn("no independent observer PID", " ".join(result["limitations"]))
        self.assertIn("no independent process interval", " ".join(result["limitations"]))
        row = {"mode": "ir", "optimization": "O0", "status": "passed", "output_bytes": 1, "output_sha256": "a" * 64}
        observations.validate_profile(profile, receipt, row, allow_unmeasured=True)
        profile["stages"][-1]["end_unix_ns"] = profile["stages"][0]["end_unix_ns"] + 1
        with self.assertRaisesRegex(ValueError, "not contained"):
            observations.validate_profile(profile, receipt, row, allow_unmeasured=True)


class ProducerCompatibilityTests(unittest.TestCase):
    def manifest(self):
        return {"measurement_revision": "f" * 40,
                "producer_sha256": {**contracts.BUILD1A_PRODUCERS, "measure.py": contracts.CURRENT_OBSERVER},
                "source_sha256": dict(contracts.BUILD1A_SOURCE_CONTRACT)}

    def test_current_contract_has_explicit_immutable_source_identity(self):
        contract = contracts.resolve_contract(self.manifest())
        self.assertEqual(contract["profile_contract"], BUILD1A)
        self.assertEqual(contract["source_sha256"], contracts.BUILD1A_SOURCE_CONTRACT)
        self.assertFalse(contract["committed_source_contract_verified"])

    def test_missing_or_altered_reviewed_source_fixture_fails(self):
        raw = contracts.BUILD1A_SOURCE_FIXTURE.read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "source-fixture.zip"
            with mock.patch.object(contracts, "BUILD1A_SOURCE_FIXTURE", path):
                with self.assertRaisesRegex(ValueError, "source fixture unavailable"):
                    contracts.read_build1a_source_fixture()
                path.write_bytes(raw[:-1])
                with self.assertRaisesRegex(ValueError, "source fixture digest mismatch"):
                    contracts.read_build1a_source_fixture()

    def test_new_sources_cannot_select_reviewed_current_contract(self):
        for path in ("tests/benchmarks/compilation/driver.cpp", "cli/src/commands/lift_execution.cpp",
                     "compiler/src/output/executable.cpp", "compiler/src/compilation_profile.h"):
            manifest = self.manifest()
            manifest["source_sha256"][path] = "a" * 64
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "unqualified compiler observation"):
                contracts.resolve_contract(manifest)

    def test_arbitrary_future_revision_cannot_claim_historical_producer(self):
        manifest = self.manifest()
        manifest["producer_sha256"].update(contracts.PRODUCERS)
        manifest["source_sha256"] = dict(contracts.SOURCE_CONTRACT)
        with self.assertRaisesRegex(ValueError, "unqualified compilation producer"):
            contracts.resolve_contract(manifest)

    def test_source_declarations_do_not_override_committed_bytes(self):
        manifest = self.manifest()
        source = synthetic_build1a_history_sources(manifest["producer_sha256"])
        history = mock.Mock(spec=["read_many"])
        history.read_many.side_effect = lambda revision, paths: {path: source[path] for path in paths}
        self.assertTrue(contracts.resolve_contract(manifest, history)["committed_source_contract_verified"])
        source["cli/src/commands/lift_execution.cpp"] += b"// changed ownership\n"
        with self.assertRaisesRegex(ValueError, "unqualified compiler observation"):
            contracts.resolve_contract(manifest, history)

    def test_paired_baseline_uses_historical_profile_semantics(self):
        contract = contracts.resolve_observation_contract(contracts.PAIRED_BASELINE,
                    source_sha256={**contracts.BASELINE_SOURCE_CONTRACT, "other/verified.cpp": "a" * 64})
        self.assertEqual(contract["profile_contract"], BUILD0)

    def test_portable_matrix_does_not_inherit_native_calibration_obligation(self):
        manifest = self.manifest()
        source = synthetic_build1a_history_sources(manifest["producer_sha256"])
        history = mock.Mock(spec=["read_many"])
        history.read_many.side_effect = lambda revision, paths: {path: source[path] for path in paths}
        for mode in ("object", "ir"):
            manifest.update(configuration={"mode": mode}, native_darwin_arm64=False)
            with self.subTest(mode=mode):
                contract = contracts.resolve_contract(manifest, history)
                self.assertIsNone(contract["calibration"])
        manifest.update(configuration={"mode": "native"}, native_darwin_arm64=True)
        self.assertEqual(contracts.resolve_contract(manifest, history)["calibration"]["targets"], [1000, 10000])

    def test_harness_and_raw_consumer_share_lifetime_interpretation(self):
        manifest, rows, source, logs = copy.deepcopy(native_records())
        row = rows[0]
        stream = logs[f'runs/{row["id"]}/stderr.txt'].decode()
        profile = observations.compiler_records(stream)[0]
        lifetime = release_record(profile)
        stream = json.dumps(lifetime) + "\n" + stream
        outcome = run.qualify(row["receipt"], stream, source, "native", "O0", contract=CURRENT)
        self.assertEqual(outcome["status"], "passed", outcome)
        self.assertEqual(outcome["lifetimes"], lifetime)
        row.update(outcome)
        contract = {**CURRENT, "cleanup_required": True,
                    "diagnostics": observations.parse_diagnostic_contract((contracts.ROOT / "compiler/src/diagnostics.def").read_text())}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = root / "runs" / row["id"]
            directory.mkdir(parents=True)
            (directory / "stdout.txt").write_text("")
            (directory / "stderr.txt").write_text(stream)
            checked = observations.validate_run(root, row, manifest, contract)
            self.assertEqual(checked["errors"], [])
            self.assertTrue(checked["lifetime_observation"]["complete"])
            row["lifetimes"] = None
            self.assertIn("derived lifetime record", " ".join(observations.validate_run(root, row, manifest, contract)["errors"]))

    def test_current_cli_calibration_parses_profile_on_and_off(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            extract_calibration(FINAL, root)
            manifest = json.loads((root / "manifest.json").read_text())
            contract = contracts.resolve_contract(manifest)
            # This copied-record control exercises consumer semantics only. It
            # is not a producer-identity fixture or a new native measurement.
            contract.update(CURRENT, source_sha256=dict(contracts.BUILD1A_SOURCE_CONTRACT))
            report_path = root / "calibration-1000/calibration.json"
            report = json.loads(report_path.read_text())
            report["source"]["source_sha256"] = contract["source_sha256"]
            for row in report["rows"]:
                directory = report_path.parent / row["directory"]
                row["lifetimes"] = None
                if row["profile_enabled"]:
                    profile = json.loads((directory / "profile.json").read_text())
                    row["lifetimes"] = release_record(profile)
                    path = directory / "stderr.txt"
                    text = path.read_text()
                    lines = text.splitlines()
                    lines.insert(len(lines) - 1, json.dumps(row["lifetimes"]))
                    path.write_text("\n".join(lines) + "\n")
                output = directory / "synthetic-product"
                output.write_bytes(b"nonempty")
                receipt = json.loads((directory / "measurement.json").read_text())
                outcome = calibrate.qualify(receipt, (directory / "stderr.txt").read_text(),
                                            row["profile_enabled"], output, contract=contract)
                self.assertEqual(outcome["status"], "passed", outcome)
            write_json(report_path, report)
            result = validate_calibration.validate_calibrations(root, contract)
            self.assertTrue(result["passed"], result["errors"])
            row = next(row for row in report["rows"] if row["profile_enabled"])
            directory = report_path.parent / row["directory"]
            lines = (directory / "stderr.txt").read_text().splitlines()
            lines = [line for line in lines if LIFETIME_SCHEMA not in line]
            (directory / "stderr.txt").write_text("\n".join(lines) + "\n")
            row["lifetimes"] = None
            write_json(report_path, report)
            failed = validate_calibration.validate_calibrations(root, contract)
            self.assertIn("omitted required lifetime", json.dumps(failed["errors"]))


if __name__ == "__main__":
    unittest.main()
