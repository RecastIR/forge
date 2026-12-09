"""CPU.3f.1 preparation boundaries; fixture substitutions are test-only.

These controls use the original smoke PE/IR/object fixtures to stand in for
successful production compiler stages. They never create a successful producer
build record or publish qualification evidence. GNU reference operations and
execution of the retained Linux scalar executables are real, bounded operations.
Committed-source public captures are retained separately by the correction task.
"""

import argparse
import copy
import io
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import campaign
import campaign_execution as execution


sys.path.insert(0, str(campaign.ROOT / "docs/research/cpu3f-scalability"))
import capture_campaign as producer


HAS_NATIVE = ((platform.system(), platform.machine()) == ("Linux", "x86_64")
              and all(shutil.which(name) for name in ("g++", "as", "objcopy", "nm")))


@unittest.skipUnless(HAS_NATIVE, "requires the bounded Linux x64/GNU reference environment")
class PreparationIndependence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_directory = tempfile.TemporaryDirectory()
        cls.fixtures = Path(cls.fixture_directory.name)
        archive = campaign.ROOT / "docs/research/cpu3f-scalability/campaign-evidence.tar.xz"
        with tarfile.open(archive) as retained:
            for member in retained.getmembers():
                if member.name.startswith("smoke/") and len(Path(member.name).parts) == 2:
                    path = cls.fixtures / Path(member.name).name
                    path.write_bytes(retained.extractfile(member).read())
                    path.chmod(member.mode)
        cls.original = json.loads((cls.fixtures / "report.json").read_bytes())
        cls.stages = {row["stage"]: row for row in cls.original["stage_receipts"]}

    @classmethod
    def tearDownClass(cls):
        cls.fixture_directory.cleanup()

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.args = argparse.Namespace(output=self.root / "capture", llvm_bin=self.root / "test-only-llvm",
            lift_probe=self.root / "missing-probe", producer_build_record=self.root / "missing-producer.json",
            tier="smoke", count=4, seed=0x3f, mode="mixed")
        self.experiment = producer.CampaignExperiment(self.args)
        self.fixture_sources(self.experiment)
        self.experiment.definitions()

    @staticmethod
    def fixture_sources(experiment):
        # Narrow fixture setup, not successful historical source applicability.
        name = "tests/differential/campaign.py"
        experiment.report.update(source_directory=str(campaign.ROOT), test_only_control=True,
            sources={name: {**producer.inspect_ir.identity(campaign.ROOT / name), "matches_source_revision": False}})

    def replay_stage(self, experiment, label, category, argv, data=None, *, failed=None):
        """Only successful compiler-stage fixtures are substituted here."""
        argv = [str(value) for value in argv]
        receipt = copy.deepcopy(self.stages[label])
        receipt["argv"] = argv
        if label == failed:
            receipt.update(returncode=19, stdout="test-only partial compiler output\n",
                           stderr="test-only selected preparation failure\n", outputs={})
        else:
            _, outputs = producer.CampaignCommands.command_files(label, argv)
            for path in outputs.values():
                shutil.copy2(self.fixtures / Path(path).name, path)
                experiment.artifact(Path(path))
        experiment.report["stage_receipts"].append(receipt)
        experiment.report["commands"].append({"label": label, "argv": argv, "exit_code": receipt["returncode"],
            "stdout": receipt["stdout"], "stderr": receipt["stderr"]})
        if label == failed:
            raise subprocess.CalledProcessError(19, argv, receipt["stdout"], receipt["stderr"])
        return subprocess.CompletedProcess(argv, 0, receipt["stdout"].encode(), receipt["stderr"].encode())

    def prepare_images(self, experiment=None, *, failed=None):
        experiment = experiment or self.experiment
        with patch.object(experiment, "run", side_effect=lambda *args, **kwargs:
                          self.replay_stage(experiment, *args, **kwargs, failed=failed)):
            experiment.prepare_images()

    def retained_reference(self, definition, code):
        original = next(case for case in self.original["cases"] if case["template"] == definition["sequence_template"]
                        and case["name"].split("-template-")[0] == definition["name"])
        rows = copy.deepcopy(original["executions"]["unicorn"]["rows"][:len(definition["inputs"])])
        self.assertEqual([row["input"] for row in rows], definition["inputs"])
        return {"rows": rows, "summary": campaign.validate_matrix(definition, rows), "elapsed_seconds": 0,
                "test_only_control": "retained original observations; no fresh Unicorn execution"}

    def references(self, *, mismatch=False):
        def observe(definition, code):
            result = self.retained_reference(definition, code)
            if mismatch and definition["name"] == "cpuq_add8":
                result["rows"][0]["actual"] ^= 1
                result["rows"][0]["architectural_observation"]["result"] ^= 1
                result["summary"] = campaign.validate_matrix(definition, result["rows"])
            return result

        runtime = SimpleNamespace(__version__="2.1.4", __file__="test-only-retained-reference")
        with patch.dict(sys.modules, {"unicorn": runtime}), patch.object(execution, "observe_reference", side_effect=observe):
            self.experiment.references()

    def targets(self, experiment=None, *, failed=None):
        experiment = experiment or self.experiment

        def tools():
            # The real producer validator is tested separately below. This
            # stage fixture intentionally supplies no successful producer record.
            experiment.report["tools"].update({name: {"version": "LLVM version 23.1.5"}
                                                for name in ("opt", "llc", "clang++")})

        with patch.object(experiment, "native_tools", side_effect=tools), patch.object(experiment, "run",
                side_effect=lambda *args, **kwargs: self.replay_stage(experiment, *args, **kwargs, failed=failed)):
            experiment.targets()

    def assert_complete(self, configuration, *, except_template=None):
        for case in self.experiment.report["cases"]:
            result = case["executions"][configuration]
            wanted = "incomplete" if case["template"] == except_template else "complete"
            self.assertEqual(result["summary"]["status"], wanted, (case["name"], configuration, result))

    def test_source_identity_does_not_import_unicorn(self):
        with patch.dict(sys.modules, {"unicorn": None}), patch.object(producer.campaign_evidence, "source_paths",
                return_value=["tests/differential/campaign.py"]):
            self.experiment.source_identities()
        self.assertEqual(self.experiment.report["preparations"]["unicorn"]["status"], "not-attempted")
        self.assertNotIn("reference_runtime", self.experiment.report)

    def public_main_missing_unicorn(self, *, checkpoint_failure=False):
        # The normal CLI owns ordering, result aggregation and final publication.
        # Its production compiler successes are explicit fixture substitutions.
        output = self.root / "public-capture"
        argv = ["capture_campaign.py", "--llvm-bin", str(self.args.llvm_bin), "--lift-probe", str(self.args.lift_probe),
                "--producer-build-record", str(self.args.producer_build_record), "--output", str(output),
                "--tier", "smoke", "--count", "4", "--seed", "0x3f"]
        prepare = producer.CampaignExperiment.prepare_images
        targets = producer.CampaignExperiment.targets

        def fixture_images(experiment):
            with patch.object(experiment, "run", side_effect=lambda *args, **kwargs:
                              self.replay_stage(experiment, *args, **kwargs)):
                prepare(experiment)

        def fixture_targets(experiment):
            with patch.object(producer.CampaignExperiment, "targets", targets):
                self.targets(experiment)

        write_bytes = Path.write_bytes

        def publish(path, data):
            if checkpoint_failure and path.name == "references-checkpoint.json":
                raise OSError("test-only optional checkpoint publication failure")
            return write_bytes(path, data)

        with patch.object(sys, "argv", argv), patch.dict(sys.modules, {"unicorn": None}), \
                patch.object(producer.CampaignExperiment, "source_identities", self.fixture_sources), \
                patch.object(producer.CampaignExperiment, "prepare_images", fixture_images), \
                patch.object(producer.CampaignExperiment, "targets", fixture_targets), \
                patch.object(Path, "write_bytes", autospec=True, side_effect=publish), \
                patch("sys.stdout", new_callable=io.StringIO):
            code = producer.main()
        report = json.loads((output / "report.json").read_bytes())
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "incomplete-or-failed")
        self.assertEqual(report["preparations"]["unicorn"]["status"], "unavailable")
        for case in report["cases"]:
            self.assertEqual(case["executions"]["unicorn"]["summary"]["comparisons"], 0)
            for configuration in ("native-linux-x64", "forge-linux-baseline", "forge-linux-o2"):
                self.assertEqual(case["executions"][configuration]["summary"]["status"], "complete")
        self.assertNotIn("producer_build", report)
        return report

    def test_public_main_missing_unicorn_keeps_native_and_target_execution(self):
        self.public_main_missing_unicorn()

    def test_optional_reference_checkpoint_failure_does_not_suppress_targets(self):
        report = self.public_main_missing_unicorn(checkpoint_failure=True)
        self.assertEqual(report["checkpoint_failure"]["path"], "references-checkpoint.json")
        self.assertIn("optional checkpoint publication failure", report["checkpoint_failure"]["reason"])

    def test_incompatible_unicorn_keeps_native_and_target_execution(self):
        self.prepare_images()
        runtime = SimpleNamespace(__version__="2.1.3", __file__="test-only-incompatible-runtime")
        with patch.dict(sys.modules, {"unicorn": runtime}):
            self.experiment.references()
        self.experiment.linux_references()
        self.targets()
        self.assertEqual(self.experiment.report["preparations"]["unicorn"]["status"], "incompatible")
        self.assert_complete("native-linux-x64")
        self.assert_complete("forge-linux-baseline")
        self.assert_complete("forge-linux-o2")
        for case in self.experiment.report["cases"]:
            self.assertEqual(case["executions"]["unicorn"]["summary"]["comparisons"], 0)

    def test_unavailable_native_assembler_keeps_reference_and_target_observations(self):
        self.prepare_images()
        self.references()
        before = [copy.deepcopy(case["executions"]["unicorn"]) for case in self.experiment.report["cases"]]
        actual = shutil.which
        with patch.object(producer.shutil, "which", side_effect=lambda name: str(self.root / "absent-as") if name == "as" else actual(name)):
            self.experiment.linux_references()
        self.targets()
        receipt = next(row for row in self.experiment.report["stage_receipts"] if row["stage"] == "version/as")
        self.assertFalse(receipt["started"])
        self.assertIsNone(receipt["returncode"])
        self.assertEqual(receipt["infrastructure_error"], "FileNotFoundError")
        self.assertEqual(before, [case["executions"]["unicorn"] for case in self.experiment.report["cases"]])
        self.assert_complete("forge-linux-baseline")
        self.assert_complete("forge-linux-o2")

    def test_real_reference_compiler_failure_keeps_other_configurations(self):
        self.prepare_images()
        self.references()
        original = self.experiment.run

        def reject_compilation(label, category, argv, data=None):
            if label == "compile-reference-harness":
                argv = [argv[0], "-fCPU3f-deliberately-invalid-option", *argv[1:]]
            return original(label, category, argv, data)

        with patch.object(self.experiment, "run", side_effect=reject_compilation):
            self.experiment.linux_references()
        self.targets()
        report = self.experiment.report
        receipt = next(row for row in report["stage_receipts"] if row["stage"] == "compile-reference-harness")
        self.assertTrue(receipt["started"])
        self.assertNotEqual(receipt["returncode"], 0)
        self.assertIn("-fCPU3f-deliberately-invalid-option", receipt["argv"])
        self.assertTrue(receipt["stderr"])
        self.assertEqual(report["preparations"]["native-harness"]["failure_stage"], "compile-reference-harness")
        self.assert_complete("unicorn")
        self.assert_complete("forge-linux-baseline")
        self.assert_complete("forge-linux-o2")
        for case in report["cases"]:
            self.assertEqual(case["executions"]["native-linux-x64"]["summary"]["comparisons"], 0)

    def test_malformed_template_symbols_do_not_suppress_other_execution(self):
        self.prepare_images()
        self.references()
        original = self.experiment.run

        def malformed_symbols(label, category, argv, data=None):
            result = original(label, category, argv, data)
            if label == "reference-symbols/1":
                # Controlled parser input after the actual nm operation; the
                # malformed output is deliberately test-only in both views.
                result.stdout = b"cpuq_sequence T\n"
                self.experiment.report["commands"][-1]["stdout"] = result.stdout.decode()
                self.experiment.report["stage_receipts"][-1]["stdout"] = result.stdout.decode()
            return result

        with patch.object(self.experiment, "run", side_effect=malformed_symbols):
            self.experiment.linux_references()
        self.targets()
        preparation = self.experiment.report["preparations"]["native-template/1"]
        self.assertEqual(preparation["status"], "failed")
        self.assertIn("malformed native reference symbol", preparation["reason"])
        self.assert_complete("native-linux-x64", except_template=1)
        self.assert_complete("unicorn")
        self.assert_complete("forge-linux-baseline")
        self.assert_complete("forge-linux-o2")

    def test_missing_production_probe_preserves_completed_references(self):
        self.prepare_images()
        self.references()
        self.experiment.linux_references()
        before = copy.deepcopy([case["executions"] for case in self.experiment.report["cases"]])
        self.experiment.targets()
        self.assertNotIn("producer_build", self.experiment.report)
        self.assertEqual(self.experiment.report["preparations"]["target"]["status"], "failed")
        for case, original in zip(self.experiment.report["cases"], before):
            for config in ("unicorn", "native-linux-x64"):
                self.assertEqual(case["executions"][config], original[config])
            for config in ("forge-linux-baseline", "forge-linux-o2"):
                self.assertEqual(case["executions"][config]["summary"]["comparisons"], 0)

    def test_invalid_producer_provenance_never_creates_success(self):
        self.prepare_images()
        self.references()
        self.args.producer_build_record.write_text('{"schema":"deliberately-incompatible-test-record"}\n')
        self.experiment.targets()
        self.assertNotIn("producer_build", self.experiment.report)
        self.assertIn("record_artifact", self.experiment.report["target_selection"])
        self.assertIn("incomplete or incompatible", self.experiment.report["target_setup_failure"])
        self.assert_complete("unicorn")

    def test_baseline_failure_does_not_suppress_o2(self):
        self.prepare_images()
        self.references()
        self.targets(failed="codegen-linux/cpuq_add8.baseline")
        case = self.experiment.report["cases"][0]
        self.assertEqual(case["executions"]["forge-linux-baseline"]["summary"]["comparisons"], 0)
        self.assertEqual(case["executions"]["forge-linux-o2"]["summary"]["status"], "complete")
        self.assertEqual(self.experiment.report["preparations"]["variant/cpuq_add8/baseline"]["failure_stage"],
                         "codegen-linux/cpuq_add8.baseline")
        self.assert_complete("forge-linux-o2")

    def test_o2_failure_does_not_erase_baseline(self):
        self.prepare_images()
        self.references()
        self.targets(failed="optimize/cpuq_add8")
        case = self.experiment.report["cases"][0]
        self.assertEqual(case["executions"]["forge-linux-o2"]["summary"]["comparisons"], 0)
        self.assertEqual(case["executions"]["forge-linux-baseline"]["summary"]["status"], "complete")
        self.assertEqual(self.experiment.report["preparations"]["variant/cpuq_add8/O2"]["failure_stage"], "optimize/cpuq_add8")
        self.assert_complete("forge-linux-baseline")

    def test_shared_specimen_failure_stops_only_dependent_template(self):
        self.prepare_images(failed="assemble/1")
        self.references()
        self.experiment.linux_references()
        self.targets()
        self.assertEqual(self.experiment.report["preparations"]["specimen/1"]["status"], "failed")
        self.assertEqual(set(self.experiment.images), {0, 2})
        for config in ("unicorn", "native-linux-x64", "forge-linux-baseline", "forge-linux-o2"):
            self.assert_complete(config, except_template=1)
        selected = next(case for case in self.experiment.report["cases"] if case["template"] == 1)
        self.assertTrue(all(row["status"] == "not-attempted" for row in selected["executions"]["unicorn"]["rows"]))

    def test_truncated_successful_pe_stage_does_not_stop_other_templates(self):
        def truncated_image(label, category, argv, data=None):
            result = self.replay_stage(self.experiment, label, category, argv, data)
            if label == "link-pe/1":
                image = self.experiment.output / "template-1.exe"
                image.write_bytes(image.read_bytes()[:16])
                self.experiment.artifact(image)
            return result

        with patch.object(self.experiment, "run", side_effect=truncated_image):
            self.experiment.prepare_images()
        self.references()
        self.experiment.linux_references()
        self.targets()
        preparation = self.experiment.report["preparations"]["specimen/1"]
        self.assertEqual(preparation["status"], "failed")
        self.assertIn("buffer", preparation["reason"])
        self.assertEqual(set(self.experiment.images), {0, 2})
        for configuration in ("unicorn", "native-linux-x64", "forge-linux-baseline", "forge-linux-o2"):
            self.assert_complete(configuration, except_template=1)

    def test_reference_mismatch_is_retained_alongside_target_outcomes(self):
        self.prepare_images()
        self.references(mismatch=True)
        self.experiment.linux_references()
        self.targets()
        self.experiment.retain_failures()
        case = self.experiment.report["cases"][0]
        self.assertEqual(case["executions"]["unicorn"]["summary"]["status"], "failed")
        self.assert_complete("native-linux-x64")
        self.assert_complete("forge-linux-baseline")
        self.assert_complete("forge-linux-o2")
        self.assertEqual(len(self.experiment.report["failures"]), 1)


if __name__ == "__main__":
    unittest.main()
