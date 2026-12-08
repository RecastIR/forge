"""Offline configuration and execution-state regressions for COMP.2a.

Run: python3 -B docs/research/pcrecomp/test_capture_contract.py
These exercise the configuration boundary directly; end-to-end tests in
`test_probe.py` additionally rehash mutated retained logs and validate artifacts.
"""

import copy
import hashlib
import json
from pathlib import Path
import unittest

import capture_contract as configuration
import probe


HERE = Path(__file__).resolve().parent


class ConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.contract = json.loads((HERE / "contract.json").read_text())
        self.receipt = json.loads((HERE / "evidence/capture.json").read_text())
        self.logs = {stage["id"]: (HERE / "evidence" / stage["log"]).read_text()
                     for stage in self.receipt["stages"] if "log" in stage}

    def stage(self, name):
        return next(row for row in self.receipt["stages"] if row["id"] == name)

    def verify(self):
        return configuration.verify_configuration(
            self.receipt, self.logs, self.contract,
            probe.expected_commands(self.receipt["paths"], self.contract))

    def reject(self):
        with self.assertRaises(ValueError):
            self.verify()

    def environment(self):
        return json.loads(self.logs["environment"])

    def write_environment(self, observation):
        self.logs["environment"] = json.dumps(observation)

    def block_dependents(self):
        seen = {}
        for stage in self.receipt["stages"]:
            policy = self.contract["stage_policy"][stage["id"]]
            if "excluded_profile" not in policy:
                blocked = configuration.blocked_dependencies(stage["id"], seen, self.contract)
                if blocked:
                    name = stage["id"]
                    stage.clear()
                    stage.update(id=name, status="dependency_blocked", blocked_by=blocked,
                                 reason=configuration.dependency_reason(blocked))
                    self.logs.pop(name, None)
            seen[stage["id"]] = stage

    def test_retained_configuration_passes(self):
        self.assertEqual(self.verify(), {"success": 22, "nonzero_exit": 2, "timeout": 0,
                                         "launch_failed": 0, "dependency_blocked": 0,
                                         "environment_blocked": 3})

    def test_original_failures_do_not_block_explicit_adapted_attempts(self):
        self.assertEqual(self.stage("E1.build-original")["status"], "nonzero_exit")
        self.assertEqual(self.stage("E2.original-differential")["status"], "nonzero_exit")
        self.assertEqual(self.stage("E1.build")["status"], "success")
        self.assertEqual(self.stage("E2.libm-differential")["status"], "success")
        self.verify()

    def test_changed_adapter_rehashed_still_rejected(self):
        adapter = self.receipt["compiler_adapter"]
        adapter["content"] = adapter["content"].replace(" -lm", " -pthread")
        adapter["sha256"] = hashlib.sha256(adapter["content"].encode()).hexdigest()
        self.reject()

    def test_missing_adapter_rejected(self):
        self.receipt.pop("compiler_adapter")
        self.reject()

    def test_adapter_path_substitution_rejected(self):
        self.receipt["compiler_adapter"]["path"] += ".other"
        self.reject()

    def test_adapted_stage_using_original_compiler_rejected(self):
        self.stage("E2.observer-controls")["environment"]["RECOMP_CC"] = "/usr/bin/gcc"
        self.reject()

    def test_original_stage_using_adapter_rejected(self):
        self.stage("E2.original-differential")["environment"]["RECOMP_CC"] = self.receipt["compiler_adapter"]["path"]
        self.reject()

    def test_inherited_make_flags_rejected(self):
        self.stage("E5.build-cold")["environment"]["MAKEFLAGS"] = "-j32"
        self.reject()

    def test_environment_variable_inventory_is_exact(self):
        self.stage("E1.build")["environment"]["LD_PRELOAD"] = "/arbitrary/inject.so"
        self.reject()

    def test_dependency_versions_are_bound(self):
        observed = self.environment()
        observed["packages"]["unicorn"] = "2.0.0"
        self.write_environment(observed)
        self.reject()

    def test_dependency_inventory_is_exact(self):
        observed = self.environment()
        observed["packages"]["extra"] = "1.0"
        self.write_environment(observed)
        self.reject()

    def test_dependency_metadata_digest_is_bound(self):
        observed = self.environment()
        observed["distribution_metadata_sha256"]["capstone"] = "0" * 64
        self.write_environment(observed)
        self.reject()

    def test_required_dependencies_cannot_be_unavailable_on_success(self):
        observed = self.environment()
        observed["unavailable_dependencies"]["capstone"] = "distribution not installed"
        self.write_environment(observed)
        self.reject()

    def test_tool_identity_digest_version_path_and_size_are_bound(self):
        original = self.environment()
        for key, value in (("sha256", "0" * 64), ("version", "13.0"),
                           ("path", "/usr/bin/clang"), ("bytes", 1)):
            with self.subTest(key=key):
                observed = copy.deepcopy(original)
                observed["tools"]["gcc"][key] = value
                self.write_environment(observed)
                self.reject()

    def test_tool_size_boolean_alias_is_rejected(self):
        observed = self.environment()
        observed["tools"]["gcc"]["bytes"] = True
        self.write_environment(observed)
        self.reject()

    def test_incompatible_environment_host_rejected(self):
        observed = self.environment()
        observed["machine"] = "aarch64"
        self.write_environment(observed)
        self.reject()

    def test_incompatible_receipt_host_rejected(self):
        self.receipt["host"]["system"] = "Darwin"
        self.reject()

    def test_host_and_environment_platform_must_agree(self):
        self.receipt["host"]["platform"] += "-changed"
        self.reject()

    def test_measurement_integer_type_cannot_be_boolean(self):
        self.receipt["measurement"]["parallelism"] = True
        self.reject()

    def test_informational_cpu_count_requires_positive_integer(self):
        observed = self.environment()
        observed["logical_cpus"] = True
        self.write_environment(observed)
        self.reject()

    def test_profile_exclusion_cannot_be_promoted(self):
        self.stage("E3.windows").update(status="success", exit_code=0,
                                        command=["/bin/true"], cwd="/")
        self.reject()

    def test_profile_exclusion_reason_is_required(self):
        self.stage("E6.gameplay").pop("reason")
        self.reject()

    def test_required_stage_cannot_be_environment_blocked(self):
        stage = self.stage("E4.patch-targets")
        stage.clear()
        stage.update(id="E4.patch-targets", status="environment_blocked",
                     profile="unprovisioned", reason="not available")
        self.reject()

    def test_required_stage_cannot_be_blocked_with_satisfied_dependencies(self):
        stage = self.stage("E4.patch-targets")
        stage.clear()
        stage.update(id="E4.patch-targets", status="dependency_blocked",
                     blocked_by=["environment"],
                     reason=configuration.dependency_reason(["environment"]))
        self.reject()

    def test_successful_dependent_cannot_follow_failed_prerequisite(self):
        self.stage("E1.translate").update(status="nonzero_exit", exit_code=1)
        self.reject()

    def test_valid_failed_predecessor_blocks_only_declared_dependents(self):
        self.stage("E1.translate").update(status="nonzero_exit", exit_code=1)
        self.block_dependents()
        result = self.verify()
        self.assertEqual(result["dependency_blocked"], 4)
        self.assertEqual(self.stage("E1.reference")["status"], "success")
        self.assertEqual(self.stage("E2.raw-observations")["status"], "success")

    def test_success_cannot_carry_contradictory_blocked_fields(self):
        self.stage("environment").update(reason="dependency absent", blocked_by=["nonexistent"])
        self.reject()

    def test_success_requires_zero_integer_exit(self):
        original = copy.deepcopy(self.stage("E4.patch-targets"))
        for value in (1, -9, False, 0.0):
            with self.subTest(value=value):
                self.stage("E4.patch-targets").update(original)
                self.stage("E4.patch-targets")["exit_code"] = value
                self.reject()

    def test_nonzero_status_cannot_have_zero_exit(self):
        self.stage("E4.patch-targets")["status"] = "nonzero_exit"
        self.reject()

    def test_valid_timeout_is_retained_without_success(self):
        self.stage("E4.patch-targets").update(status="timeout", exit_code=-9, wall_seconds=120.5)
        self.logs["E4.patch-targets"] = ""
        result = self.verify()
        self.assertEqual((result["success"], result["timeout"]), (21, 1))

    def test_timeout_requires_bound_and_killed_exit(self):
        stage = self.stage("E4.patch-targets")
        stage.update(status="timeout", exit_code=-9, wall_seconds=119.5)
        self.reject()
        stage.update(exit_code=0, wall_seconds=120.5)
        self.reject()

    def test_valid_launch_failure_is_retained_without_exit(self):
        stage = self.stage("E4.patch-targets")
        stage.pop("exit_code")
        stage.update(status="launch_failed", reason="[Errno 2] No such file", child_maxrss_kib=0)
        self.logs["E4.patch-targets"] = stage["reason"]
        result = self.verify()
        self.assertEqual((result["success"], result["launch_failed"]), (21, 1))

    def test_launch_failure_cannot_have_exit_code(self):
        stage = self.stage("E4.patch-targets")
        stage.update(status="launch_failed", reason="[Errno 2] No such file")
        self.logs["E4.patch-targets"] = stage["reason"]
        self.reject()

    def test_launch_failure_reason_must_be_retained(self):
        stage = self.stage("E4.patch-targets")
        stage.pop("exit_code")
        stage.update(status="launch_failed", reason="[Errno 2] No such file")
        self.reject()

    def test_measurements_require_finite_nonnegative_values(self):
        original = copy.deepcopy(self.stage("E4.patch-targets"))
        for value in (-1, float("nan"), float("inf"), True):
            with self.subTest(value=value):
                self.stage("E4.patch-targets").update(original)
                self.stage("E4.patch-targets")["wall_seconds"] = value
                self.reject()

    def test_paths_remain_historical_and_need_not_exist_now(self):
        historical = Path("/nonexistent-comp2-historical-capture")
        self.assertFalse(historical.exists())
        self.receipt["paths"] = {
            name: str(historical / name / Path(path).name)
            for name, path in self.receipt["paths"].items()
        }
        commands = probe.expected_commands(self.receipt["paths"], self.contract)
        for stage in self.receipt["stages"]:
            if "command" in stage:
                command, cwd = commands[stage["id"]]
                stage.update(command=command, cwd=str(cwd), environment=configuration.child_environment(
                    self.receipt["paths"], self.contract,
                    self.contract["stage_policy"][stage["id"]].get("adapter", False)))
        self.receipt["compiler_adapter"]["path"] = str(
            Path(self.receipt["paths"]["work"]) / "gcc-with-libm")
        observed = self.environment()
        observed["tools"]["python"]["path"] = self.receipt["paths"]["python"]
        self.write_environment(observed)
        self.verify()

    def test_nonfinite_json_constants_are_rejected(self):
        for value in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    configuration.read_json('{"unused":' + value + '}')

    def test_duplicate_json_fields_are_rejected(self):
        with self.assertRaises(ValueError):
            configuration.read_json('{"status":"success","status":"nonzero_exit"}')


if __name__ == "__main__":
    unittest.main()
