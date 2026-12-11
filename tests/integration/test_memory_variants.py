"""Exercise real subprocess failure boundaries through the managed process owner.

The temporary translation, codegen and linker tools below are deliberately synthetic
orchestration controls. They do not supply native execution or qualification evidence.
The optional optimizer control runs the installed LLVM opt and retains its real error.
"""

import importlib.util
from collections import Counter
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import memory_events as owner


ROOT = Path(__file__).resolve().parents[2]
REAL_OPT = os.environ.get("FORGE_TEST_OPT") or shutil.which("opt")
MODULE = {"image_base_va": "0x140000000", "entry_point_rva": "0x1000",
          "sections": [{"name": ".literal", "rva": "0x4000", "virtual_size": 16},
                       {"name": ".mutable", "rva": "0x6000", "virtual_size": 16}],
          "exports": [{"rva": "0x1000", "names": ["load32"]}]}
IR = 'target triple = "aarch64-apple-macos"\ndefine i64 @control() { ret i64 7 }\n'


def executable(path, code):
    path.write_text("#!" + sys.executable + "\n" + code)
    path.chmod(0o755)
    return str(path)


class VariantFailures(unittest.TestCase):
    def run_owner(self, directory, scenario, *, real_opt=None):
        directory = Path(directory)
        fixture = directory / "image.exe"
        fixture.write_bytes(b"explicit synthetic fixture for orchestration controls")
        selected = owner.case_groups("scalar-faults", {"image": MODULE})[0]
        cases = [(item["inputs"][0], item["inputs"][1], item["expected"]) for item in selected["cases"]]
        expected = "entry 5368709120 4096 4096\n" + "".join(answer + "\n" for _, _, answer in cases)
        inspect = executable(directory / "inspect", "import json\nprint(json.dumps(" + repr({"modules": [MODULE]}) + "))\n")
        lift = executable(directory / "lift", "import sys\n" + (
            "print('actual translation error', file=sys.stderr)\nsys.exit(19)\n" if scenario == "translation-failure"
            else "sys.stdout.write(" + repr(IR) + ")\n"))
        opt = executable(directory / "opt", "import pathlib,subprocess,sys\n"
            "args = sys.argv[1:]\n"
            "optimizing = '-o' in args\n"
            "if optimizing and " + repr(scenario == "optimization-failure") + ":\n"
            "    if " + repr(real_opt) + ":\n"
            "        args = ['-passes=cpu3e1-intentional-missing-pass' if arg.startswith('-passes=') else arg for arg in args]\n"
            "        sys.exit(subprocess.run([" + repr(real_opt) + ", *args]).returncode)\n"
            "    print('actual optimizer control failure', file=sys.stderr)\n"
            "    sys.exit(23)\n"
            "if optimizing:\n"
            "    pathlib.Path(args[-1]).write_bytes(pathlib.Path(args[-3]).read_bytes())\n")
        llc = executable(directory / "llc", "import pathlib,sys\n"
            "source, output = pathlib.Path(sys.argv[-3]), pathlib.Path(sys.argv[-1])\n"
            "if source.name == 'process.ll' and " + repr(scenario == "baseline-codegen-failure") + ":\n"
            "    print('actual baseline codegen failure', file=sys.stderr)\n"
            "    sys.exit(29)\n"
            "output.write_bytes(b'synthetic object control')\n")
        target = "import sys\nsys.stdout.write(" + repr(expected) + ")\n"
        linker = executable(directory / "linker", "import pathlib,sys\n"
            "output = pathlib.Path(sys.argv[-1])\n"
            "code = " + repr(target) + "\n"
            "if output.name == 'process.exe' and " + repr(scenario == "baseline-mismatch") + ":\n"
            "    code = code.replace('return ', 'return 99', 1)\n"
            "if output.name == 'process.o2.exe' and " + repr(scenario == "o2-timeout") + ":\n"
            "    code = \"import time; print('partial target stdout', flush=True); time.sleep(10)\\n\"\n"
            "output.write_text(" + repr("#!" + sys.executable + "\n") + " + code)\n"
            "output.chmod(0o755)\n")
        harness, abi, runtime = (directory / name for name in ("harness.o", "abi.o", "runtime.a"))
        for path in (harness, abi, runtime):
            path.write_bytes(b"synthetic link input")
        arguments = [str(ROOT / "tests/integration/test_process.py"), inspect, str(directory), opt, llc, lift,
                     str(harness), str(abi), str(runtime), linker]
        spec = importlib.util.spec_from_file_location("managed_variant_control", arguments[0])
        process = importlib.util.module_from_spec(spec)
        with mock.patch.object(sys, "argv", arguments):
            spec.loader.exec_module(process)
        with mock.patch.object(owner, "source_identities", return_value={"synthetic-control": "a" * 64}):
            recorder = owner.Recorder(directory / "receipt.json", {}, "supplemental-linux")
        record = recorder.begin("scalar-faults", selected)
        original_run = recorder.run

        def bounded_run(commands, stage, args, timeout=30):
            if scenario == "o2-timeout" and stage == "execution" and Path(args[0]).name == "process.o2.exe":
                timeout = 0.2
            return original_run(commands, stage, args, timeout)

        recorder.run = bounded_run

        class SelectedProcess(process.ProcessExecution):
            def runTest(self):
                self.exercise("image", "load32", cases, recorder=recorder, record=record)

        result = unittest.TestResult()
        with mock.patch.object(process, "Layout") as layout:
            layout.return_value.process_exit_entry.return_value = None
            SelectedProcess().run(result)
        recorder.save()
        return record, result

    def test_successful_independent_identical_outputs_are_retained(self):
        with tempfile.TemporaryDirectory() as directory:
            record, result = self.run_owner(directory, "success")
            self.assertTrue(result.wasSuccessful(), result.errors + result.failures)
            self.assertEqual([row["stage"] for row in record["setup_commands"]], ["translation"])
            baseline, o2 = (record["variants"][name] for name in ("baseline", "o2"))
            for variant in (baseline, o2):
                self.assertTrue(variant["matches_expected"])
                self.assertEqual(len(variant["commands"]), 4)
            self.assertEqual(baseline["commands"][0]["stage"], "baseline-verification")
            self.assertEqual(o2["commands"][0]["stage"], "optimization")
            for name in ("object", "executable"):
                self.assertEqual(baseline["artifacts"][name]["sha256"], o2["artifacts"][name]["sha256"])
                self.assertNotEqual(baseline["artifacts"][name]["source"]["path"], o2["artifacts"][name]["source"]["path"])

    def test_actual_failed_optimizer_preserves_completed_baseline(self):
        with tempfile.TemporaryDirectory() as directory:
            record, result = self.run_owner(directory, "optimization-failure")
            self.assertFalse(result.wasSuccessful())
            self.assertTrue(record["variants"]["baseline"]["matches_expected"])
            failed = record["variants"]["o2"]["commands"]
            self.assertEqual(len(failed), 1)
            self.assertEqual((failed[0]["stage"], failed[0]["returncode"]), ("optimization", 23))
            self.assertIn("actual optimizer control failure", failed[0]["stderr"])
            self.assertGreaterEqual(failed[0]["seconds"], 0)

    @unittest.skipUnless(REAL_OPT, "installed LLVM opt unavailable; no LLVM execution claimed")
    def test_actual_llvm_optimization_error_preserves_completed_baseline(self):
        with tempfile.TemporaryDirectory() as directory:
            record, result = self.run_owner(directory, "optimization-failure", real_opt=REAL_OPT)
            self.assertFalse(result.wasSuccessful())
            self.assertTrue(record["variants"]["baseline"]["matches_expected"])
            failed = record["variants"]["o2"]["commands"][0]
            self.assertNotEqual(failed["returncode"], 0)
            self.assertIn("unknown pass name", failed["stderr"])
            self.assertIn("cpu3e1-intentional-missing-pass", failed["stderr"])
            self.assertEqual(failed["stage"], "optimization")
            self.assertEqual(record["variants"]["o2"]["artifacts"], {})

    def test_baseline_codegen_failure_does_not_prevent_o2(self):
        with tempfile.TemporaryDirectory() as directory:
            record, result = self.run_owner(directory, "baseline-codegen-failure")
            self.assertFalse(result.wasSuccessful())
            baseline = record["variants"]["baseline"]
            self.assertEqual(baseline["commands"][-1]["stage"], "native-object")
            self.assertEqual(baseline["commands"][-1]["returncode"], 29)
            self.assertNotIn("actual_stdout", baseline)
            self.assertTrue(record["variants"]["o2"]["matches_expected"])

    def test_baseline_mismatch_remains_independent_of_matching_o2(self):
        with tempfile.TemporaryDirectory() as directory:
            record, result = self.run_owner(directory, "baseline-mismatch")
            self.assertFalse(result.wasSuccessful())
            baseline = record["variants"]["baseline"]
            self.assertFalse(baseline["matches_expected"])
            self.assertEqual(baseline["commands"][-1]["returncode"], 0)
            self.assertIn("return 99", baseline["actual_stdout"])
            self.assertTrue(record["variants"]["o2"]["matches_expected"])

    def test_translation_failure_leaves_both_variants_unattempted(self):
        with tempfile.TemporaryDirectory() as directory:
            record, result = self.run_owner(directory, "translation-failure")
            self.assertFalse(result.wasSuccessful())
            self.assertEqual(record["setup_commands"][0]["returncode"], 19)
            for variant in record["variants"].values():
                self.assertEqual(variant["commands"], [])
                self.assertEqual(variant["artifacts"], {})
                self.assertNotIn("actual_stdout", variant)

    def test_o2_timeout_preserves_baseline_and_partial_stream(self):
        with tempfile.TemporaryDirectory() as directory:
            record, result = self.run_owner(directory, "o2-timeout")
            self.assertFalse(result.wasSuccessful())
            self.assertTrue(record["variants"]["baseline"]["matches_expected"])
            failed = record["variants"]["o2"]["commands"][-1]
            self.assertEqual(failed["stage"], "execution")
            self.assertIsNone(failed["returncode"])
            self.assertTrue(failed["timed_out"])
            self.assertEqual(failed["stdout"], "partial target stdout\n")
            self.assertNotIn("actual_stdout", record["variants"]["o2"])

    def test_actual_publication_failure_is_saved_inside_variant_boundary(self):
        original = owner.Recorder.artifact

        def conflicting_publication(recorder, source, name):
            if name.endswith("/baseline.o"):
                destination = recorder.artifacts / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(b"actual stale publication destination")
            return original(recorder, source, name)

        with tempfile.TemporaryDirectory() as directory:
            with mock.patch.object(owner.Recorder, "artifact", conflicting_publication):
                record, result = self.run_owner(directory, "success")
            self.assertFalse(result.wasSuccessful())
            baseline = record["variants"]["baseline"]
            self.assertEqual([(row["stage"], row["returncode"]) for row in baseline["commands"]],
                             [("baseline-verification", 0), ("native-object", 0)])
            self.assertEqual(baseline["capture_error"], {"type": "ValueError", "stage": "object-publication",
                                                      "reason": "retained artifact destination must be fresh"})
            self.assertEqual(baseline["artifacts"], {})
            self.assertTrue(record["variants"]["o2"]["matches_expected"])


class ReferenceCallerIsolation(unittest.TestCase):
    """Caller orchestration only; reference validation and target work are stubs."""

    def test_unsuccessful_reference_fails_owner_without_skipping_target_groups(self):
        import json
        import memory_event_reference as reference

        for status in ("passed", "failed", "unavailable"):
            with self.subTest(reference=status), tempfile.TemporaryDirectory() as directory:
                directory = Path(directory)
                for name in ("image", "stack"):
                    (directory / (name + ".exe")).write_bytes(b"synthetic caller fixture")
                captured = {"status": status, "synthetic_caller_control": True}
                target_calls, recorders = [], []

                class CallerRecorder:
                    def __init__(self, path, tools, configuration):
                        self.data = {"tools": {name: {"path": str(path)} for name, path in tools.items()},
                                     "metadata": {}, "inputs": {}, "setup_commands": [], "families": {}}
                        self.records = []
                        recorders.append(self)

                    def save(self):
                        pass

                    def run(self, commands, stage, args):
                        if stage == "fixture-inspection":
                            return json.dumps({"modules": [MODULE]})
                        return "synthetic tool version\n"

                    def artifact(self, source, name):
                        return {"synthetic_path": name}

                    def begin(self, family, selected):
                        record = {"family": family, "definition": selected,
                                  "synthetic_target_completed": False}
                        self.records.append(record)
                        return record

                    def finish(self):
                        self.data["capture_complete"] = True

                def capture(fixtures, readobj, *, checkpoint):
                    checkpoint(captured)
                    return captured

                arguments = [str(ROOT / "tests/integration/test_process.py"), sys.executable,
                             str(directory), *([sys.executable] * 7)]
                spec = importlib.util.spec_from_file_location("managed_reference_caller_control", arguments[0])
                process = importlib.util.module_from_spec(spec)
                environment = {"FORGE_MEMORY_EVENT_EVIDENCE": str(directory / "synthetic-receipt.json"),
                               "FORGE_MEMORY_EVENT_CONFIGURATION": "supplemental-linux"}
                with mock.patch.object(sys, "argv", arguments), mock.patch.dict(os.environ, environment):
                    spec.loader.exec_module(process)

                    class SelectedProcess(process.ProcessExecution):
                        def exercise(self, image, entry, cases, **options):
                            target_calls.append((str(image), entry, cases))
                            options["record"]["synthetic_target_completed"] = True

                    result = unittest.TestResult()
                    validated = {"status": status, "qualification_eligible": status == "passed"}
                    with mock.patch.object(owner, "Recorder", CallerRecorder), \
                            mock.patch.object(reference, "capture", side_effect=capture), \
                            mock.patch.object(reference, "validate_capture", return_value=validated) as validate, \
                            mock.patch.object(process, "Layout"):
                        SelectedProcess("test_memory_event_qualification").run(result)
                self.assertEqual(result.wasSuccessful(), status == "passed", result.errors + result.failures)
                self.assertEqual(len(result.failures), 0 if status == "passed" else 1)
                self.assertEqual(result.errors, [])
                self.assertEqual(result.skipped, [])
                validate.assert_called_once_with(captured, required_schema=reference.SCHEMA)
                expected_groups = {"scalar-faults": 2, "exact-width": 4, "prior-store": 2,
                                   "rep-progress": 4, "crossing-rejection": 2,
                                   "memory-and32mi": 3, "memory-cmp32mr": 3, "memory-cmp32mi": 3,
                                   "memory-cmp64mi32": 3, "memory-or32rm": 3}
                self.assertEqual(Counter(row["family"] for row in recorders[0].records), expected_groups)
                self.assertEqual(len(target_calls), sum(expected_groups.values()))
                self.assertTrue(all(row["synthetic_target_completed"] for row in recorders[0].records))
                self.assertTrue(recorders[0].data["capture_complete"])
                self.assertIs(recorders[0].data["reference"], captured)


if __name__ == "__main__":
    unittest.main(verbosity=2)
