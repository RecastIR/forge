"""Substantive mutations of retained compiler and observer evidence.

Each fixture retains the real compiler streams. Receipt/aggregate copies and
retained digests are rewritten together, so rejection cannot come from merely
comparing those copies or detecting a stale digest.
"""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import contracts
import validate_observations as observations


ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / "docs/research/compilation-scalability"


class RawObservationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixtures = {}
        for archive, selected in (
                ("native-2eeb9eb-evidence.zip", {"success": "passed", "admission": "unsupported", "timeout": "timeout"}),
                ("native-a36f45f-observer-qualification.zip", {"delayed": "recursive-100000-O2-r1"})):
            with zipfile.ZipFile(EVIDENCE / archive) as source:
                manifest = json.loads(source.read("manifest.json"))
                rows = json.loads(source.read("results.json"))
                for label, value in selected.items():
                    row = next(row for row in rows if row["status"] == value or row["id"] == value)
                    streams = {name: source.read(f"runs/{row['id']}/{name}") for name in ("stdout.txt", "stderr.txt")}
                    cls.fixtures[label] = (manifest, row, streams)
        cls.diagnostics = observations.parse_diagnostic_contract(
            contracts.contract_source("compiler/src/diagnostics.def"))

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.load("success")

    def load(self, label):
        self.manifest, self.row, self.streams = copy.deepcopy(self.fixtures[label])
        self.contract = {"cleanup_required": label == "delayed", "diagnostics": self.diagnostics}

    def rewrite_profile(self, transform):
        lines = self.streams["stderr.txt"].decode().splitlines()
        for index, line in enumerate(lines):
            value = json.loads(line)
            if value.get("schema") == observations.PROFILE_SCHEMA:
                transform(value)
                lines[index] = json.dumps(value)
                # Reproduce only receipt serialization, not the verifier's checks.
                self.row["profile"] = observations.normalize(value, self.row["receipt"])
        self.streams["stderr.txt"] = ("\n".join(lines) + "\n").encode()

    def check(self):
        directory = self.directory / "runs" / self.row["id"]
        directory.mkdir(parents=True, exist_ok=True)
        for name, value in self.streams.items():
            (directory / name).write_bytes(value)
        (directory / "receipt.json").write_text(json.dumps(self.row))
        (self.directory / "results.json").write_text(json.dumps([self.row]))
        hashes = {path.relative_to(self.directory).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in self.directory.rglob("*") if path.is_file() and path.name != "capture.json"}
        (self.directory / "capture.json").write_text(json.dumps({"retained_file_sha256": hashes}))
        return observations.validate_run(self.directory, self.row, self.manifest, self.contract)

    def rejected(self, text):
        result = self.check()
        self.assertTrue(any(text in error for error in result["errors"]), result)

    def test_unchanged_success_admission_timeout_and_delayed_cleanup(self):
        for label in self.fixtures:
            with self.subTest(label=label):
                self.load(label)
                self.assertEqual(self.check()["errors"], [])

    def test_derived_duration_does_not_override_raw_profile(self):
        self.row["profile"]["stages"][0]["wall_seconds"] *= 2
        self.rejected("derived profile")

    def test_derived_instruction_count_does_not_override_raw_counter(self):
        self.row["profile"]["counts"]["recovered_instructions"] += 1
        self.rejected("derived profile")

    def test_derived_diagnostic_classification_is_bound_to_stream(self):
        self.load("admission")
        self.row["diagnostics"][0]["category"] = "internal"
        self.rejected("derived diagnostics")

    def test_raw_profile_cannot_belong_to_a_different_pid(self):
        self.rewrite_profile(lambda profile: profile.update(pid=profile["pid"] + 1))
        self.rejected("another measured process")

    def test_stage_sample_attribution_is_reconstructed(self):
        self.row["profile"]["stages"][0]["process_group_sample_count"] += 1
        self.rejected("sample attribution")

    def test_optimization_claim_requires_actual_optimization_stage(self):
        self.row["optimization"] = "O2"
        self.rejected("optimization contradicts pipeline")

    def test_ir_only_cannot_claim_o2(self):
        self.row.update(mode="ir", optimization="O2")
        self.rejected("invalid compilation mode")

    def test_rehashed_raw_stage_reordering_is_rejected(self):
        def swap(profile):
            profile["stages"][1], profile["stages"][2] = profile["stages"][2], profile["stages"][1]
        self.rewrite_profile(swap)
        self.rejected("stage order")

    def test_rehashed_raw_stage_outside_total_is_rejected(self):
        self.rewrite_profile(lambda profile: profile["stages"][1].update(
            start_unix_ns=profile["stages"][0]["start_unix_ns"] - 1))
        self.rejected("not contained")

    def test_serial_durations_cannot_exceed_total(self):
        self.rewrite_profile(lambda profile: profile["stages"][-1].update(wall_seconds=profile["stages"][0]["wall_seconds"] + 1))
        self.rejected("serial stage durations")

    def test_parent_highwater_cannot_decrease(self):
        self.rewrite_profile(lambda profile: profile["stages"][-1].update(parent_lifetime_peak_rss_end_bytes=0))
        self.rejected("high-water observation decreased")

    def test_unsampled_profile_requires_explicit_calibration_contract(self):
        profile = next(value for value in observations.compiler_records(self.streams["stderr.txt"].decode())
                       if value["schema"] == observations.PROFILE_SCHEMA)
        receipt = copy.deepcopy(self.row["receipt"])
        wait = receipt.pop("wait4")
        receipt["cpu"] = {key: wait[key] for key in ("user_seconds", "system_seconds")}
        with self.assertRaisesRegex(ValueError, "requires parent wait4"):
            observations.validate_profile(profile, receipt, self.row)
        observations.validate_profile(profile, receipt, self.row, allow_unsampled=True)
        receipt["cpu"] = {"user_seconds": 0, "system_seconds": 0}
        with self.assertRaisesRegex(ValueError, "exceeds unsampled RUSAGE_CHILDREN"):
            observations.validate_profile(profile, receipt, self.row, allow_unsampled=True)
        with self.assertRaisesRegex(ValueError, "distinct CPU accounting"):
            observations.validate_profile(profile, self.row["receipt"], self.row, allow_unsampled=True)

    def test_no_exact_equality_between_steady_and_system_clock_durations(self):
        self.rewrite_profile(lambda profile: profile["stages"][0].update(
            end_unix_ns=profile["stages"][0]["end_unix_ns"] + 1000))
        self.assertEqual(self.check()["errors"], [])

    def test_rss_is_not_interpreted_as_allocation_or_residency_proof(self):
        self.rewrite_profile(lambda profile: profile["stages"][1].update(parent_rss_end_bytes=1))
        self.assertEqual(self.check()["errors"], [])

    def test_unknown_raw_schema_is_rejected(self):
        self.streams["stderr.txt"] = self.streams["stderr.txt"].replace(b"forge.compilation-profile.v1", b"forge.compilation-profile.v99")
        self.rejected("unknown raw compiler")

    def test_raw_profile_cannot_contain_harness_attribution_fields(self):
        self.rewrite_profile(lambda profile: profile["stages"][0].update(process_group_sample_count=12))
        self.rejected("raw stage contains harness")

    def test_profile_on_wrong_stream_is_rejected(self):
        self.streams["stdout.txt"], self.streams["stderr.txt"] = self.streams["stderr.txt"], b""
        self.rejected("wrong stream")

    def test_raw_diagnostic_code_controls_classification(self):
        self.load("admission")
        self.streams["stderr.txt"] = self.streams["stderr.txt"].replace(b'"unsupported"', b'"internal"')
        self.row["diagnostics"][0]["category"] = "internal"
        self.row["status"] = "internal"
        self.rejected("historical compiler code")

    def test_timeout_without_stop_observation_is_rejected(self):
        self.load("timeout")
        self.row["receipt"]["stop_reason"] = None
        self.rejected("classification lacks stop")

    def test_timeout_without_elapsed_guard_is_rejected(self):
        self.load("timeout")
        self.manifest["configuration"]["timeout"] = 60
        self.rejected("elapsed resource-control")

    def test_admission_must_match_diagnostic_category(self):
        self.load("admission")
        self.row["status"] = "compiler-failure"
        self.rejected("classification contradicts raw diagnostics")

    def test_success_after_unsuccessful_exit_is_rejected(self):
        self.row["receipt"]["returncode"] = 1
        self.rejected("success contradicts process exit")

    def test_memory_stop_requires_sampled_budget_exceedance(self):
        self.load("timeout")
        self.row["status"] = self.row["receipt"]["stop_reason"] = "sampled-memory-budget"
        self.rejected("budget exceedance")

    def test_missing_profile_does_not_authorize_arbitrary_failure(self):
        self.load("timeout")
        self.row["receipt"].update(stop_reason=None, returncode=1)
        self.row["status"] = "unsupported"
        self.rejected("missing completed compiler profile")

    def test_profile_free_stop_requires_applicable_signal_exit(self):
        self.load("timeout")
        self.row["receipt"]["returncode"] = -15
        self.rejected("SIGKILL exit")

    def test_failed_process_cannot_publish_successful_output(self):
        self.load("admission")
        self.row["output_bytes"] = 42
        self.rejected("published output")

    def test_failed_process_cannot_retain_unreported_output(self):
        self.load("admission")
        output = self.directory / "runs" / self.row["id"] / "work/program"
        output.parent.mkdir(parents=True)
        output.write_bytes(b"unexpected publication")
        self.rejected("unreported published output")

    def test_malformed_observer_error_list_is_reported(self):
        self.row["receipt"]["sampling_errors"] = None
        self.rejected("invalid observer error record")

    def test_all_derived_metrics_must_be_present_and_bound(self):
        self.row["amplification"].pop("guest_instructions_per_second")
        self.rejected("amplification fields are incomplete")
        self.load("success")
        self.row["amplification"]["guest_instructions_per_second"] *= 2
        self.rejected("amplification contradicts")

    def test_latest_contract_requires_cleanup(self):
        self.load("delayed")
        del self.row["receipt"]["cleanup"]
        self.rejected("requires structured cleanup")

    def test_legacy_contract_reports_absent_cleanup_limit(self):
        result = self.check()
        self.assertEqual(result["errors"], [])
        self.assertTrue(any("did not retain cleanup" in item for item in result["limitations"]))

    def test_zero_rss_is_not_terminal_process_state(self):
        self.load("delayed")
        cleanup = self.row["receipt"]["cleanup"]
        cleanup["observations"][-1]["members"] = copy.deepcopy(cleanup["observations"][0]["members"])
        self.assertEqual(cleanup["observations"][-1]["members"][0]["rss_bytes"], 0)
        self.assertEqual(cleanup["observations"][-1]["members"][0]["state"], "?<E")
        self.rejected("nonterminal members")

    def test_cleanup_sequence_cannot_continue_after_completion(self):
        self.load("delayed")
        self.row["receipt"]["cleanup"]["observations"][0]["members"] = []
        self.rejected("continued after observed process completion")

    def test_multiscan_drain_requires_accepted_signal(self):
        self.load("delayed")
        self.row["receipt"]["cleanup"].update(group_kill_sent=False, drain_timeout_seconds=None)
        self.rejected("unexpectedly entered a drain loop")

    def test_cleanup_sample_cannot_enter_compilation_measurements(self):
        self.load("delayed")
        receipt = self.row["receipt"]
        cleanup = receipt["cleanup"]["observations"][0]
        sample = copy.deepcopy(receipt["samples"][-1])
        sample.update(scan_start_unix_ns=cleanup["scan_start_unix_ns"],
                      scan_end_unix_ns=cleanup["scan_end_unix_ns"], unix_ns=cleanup["scan_end_unix_ns"])
        receipt["samples"].append(sample)
        self.rejected("outside process interval")

    def test_cleanup_process_cannot_extend_measured_process_lifetime(self):
        self.load("delayed")
        receipt = self.row["receipt"]
        receipt["processes"][-1]["last_unix_ns"] = receipt["cleanup"]["observations"][0]["scan_end_unix_ns"]
        self.rejected("not compilation resource scans")

    def test_cleanup_failure_cannot_be_hidden_by_missing_profile(self):
        self.load("delayed")
        self.row["receipt"]["cleanup"]["errors"] = ["Operation not permitted"]
        self.rejected("observer cleanup failed")

    def test_sampling_failure_remains_failure_for_killed_compiler(self):
        self.load("timeout")
        self.row["receipt"]["sampling_errors"] = ["[Errno 1] Operation not permitted"]
        self.rejected("resource sampling: [Errno 1]")

    def test_cleanup_scans_must_start_after_root_completion(self):
        self.load("delayed")
        self.row["receipt"]["cleanup"]["observations"][0]["scan_start_unix_ns"] = self.row["receipt"]["started_unix_ns"]
        self.rejected("overlap compilation measurements")


if __name__ == "__main__":
    unittest.main()
