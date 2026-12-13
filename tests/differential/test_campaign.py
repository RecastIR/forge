"""Focused CPU.3f controls; synthetic records are never qualification evidence."""

import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from retirement_fixture import portable_membership as setUpModule
from unittest.mock import patch

import campaign
import campaign_execution as execution
import campaign_evidence as evidence


HAS_UNICORN = importlib.util.find_spec("unicorn") is not None


class Generation(unittest.TestCase):
    def test_same_seed_same_order_and_recorded_values(self):
        for name in campaign.pilot.FUNCTIONS:
            first = campaign.definition(name, 128, 0x1234)
            self.assertEqual(first, campaign.definition(name, 128, 0x1234))
            self.assertEqual(campaign.validate_definition(json.loads(json.dumps(first))), first)

    def test_seed_change_changes_randomized_values(self):
        self.assertNotEqual(campaign.generated_inputs("cpuq_alias8", 32, 1, "randomized"),
                            campaign.generated_inputs("cpuq_alias8", 32, 2, "randomized"))

    def test_splitmix_known_vector(self):
        values = campaign.splitmix64(0)
        self.assertEqual([next(values) for _ in range(3)],
                         [0xe220a8397b1dcdaf, 0x6e789e6aa1b965f4, 0x06c45d188009454f])

    def test_seed_is_not_the_complete_identity(self):
        first = campaign.definition("cpuq_add8", 32, 3)
        with patch.object(campaign, "ALGORITHM", "explicit-test-only-algorithm-v2"):
            second = campaign.definition("cpuq_add8", 32, 3)
        self.assertEqual(first["inputs"], second["inputs"])
        self.assertNotEqual(first["identity"], second["identity"])

    def test_real_generator_source_edit_requires_reassessment(self):
        original = campaign.definition("cpuq_alias8", 32, 3)
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "generator.py"
            source.write_bytes(Path(campaign.__file__).read_bytes())
            with patch.object(campaign, "__file__", str(source)):
                self.assertEqual(original, campaign.definition("cpuq_alias8", 32, 3))
                source.write_bytes(source.read_bytes() + b"\n# real temporary generator edit\n")
                with self.assertRaisesRegex(ValueError, "reassessment"):
                    campaign.validate_definition(original)

    def test_real_reference_dependency_edit_requires_reassessment(self):
        original = campaign.definition("cpuq_alias8", 32, 3)
        actual_digest = campaign.file_digest
        with tempfile.TemporaryDirectory() as folder:
            reference = Path(folder) / "unicorn_reference.py"
            reference.write_bytes((campaign.ROOT / "tests/integration/unicorn_reference.py").read_bytes())

            def changed_digest(path):
                return actual_digest(reference if str(path).endswith("/unicorn_reference.py") else path)

            with patch.object(campaign, "file_digest", side_effect=changed_digest):
                campaign.validate_definition(original)
                reference.write_bytes(reference.read_bytes() + b"\n# real temporary reference edit\n")
                with self.assertRaisesRegex(ValueError, "reassessment"):
                    campaign.validate_definition(original)

    def test_missing_reordered_or_substituted_generated_input_rejects(self):
        original = campaign.definition("cpuq_add8", 32, 4)
        for operation in (lambda rows: rows.pop(), lambda rows: rows.reverse(),
                          lambda rows: rows.__setitem__(0, [0, 1])):
            altered = copy.deepcopy(original)
            operation(altered["inputs"])
            with self.assertRaisesRegex(ValueError, "identity|order"):
                campaign.validate_definition(altered)

    def test_duplicate_inputs_do_not_inflate_unique_states(self):
        result = campaign.input_accounting("cpuq_add8", [[1, 2], [1, 2], [257, 258]])
        self.assertEqual(result["generated_inputs"], 3)
        self.assertEqual(result["unique_architectural_inputs"], 2)
        self.assertEqual(result["unique_effective_inputs"], 1)
        self.assertEqual(result["duplicate_inputs"], 1)

    def test_invalid_preconditions_reject(self):
        for args in (("unknown", 32, 0), ("cpuq_add8", 0, 0), ("cpuq_add8", 16385, 0),
                     ("cpuq_add8", 1, -1), ("cpuq_add8", 1, 1 << 64), ("cpuq_add8", True, 0)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                campaign.generated_inputs(*args)
        for value in (-1, 1 << 64, True, 0.5):
            with self.assertRaises(ValueError):
                campaign.semantic_classes("cpuq_add8", value, 0)

    def test_arithmetic_classes_include_carry_overflow_zero_and_every_flag(self):
        inputs = campaign.generated_inputs("cpuq_add8", 256, 1)
        result = campaign.input_accounting("cpuq_add8", inputs)["semantic_classes"]
        for field in ("carry", "overflow", "zero"):
            self.assertEqual(result[field], [0, 1])
        self.assertGreater(len(result["flags"]), 8)

    def test_shift_classes_include_defined_masking_boundaries(self):
        pairs = campaign.generated_inputs("cpuq_shift32", 256, 1)
        classes = campaign.input_accounting("cpuq_shift32", pairs)["semantic_classes"]
        self.assertTrue({0, 1, 2, 31} <= set(classes["count"]))
        self.assertEqual(classes["masked_zero"], [0, 1])
        self.assertEqual(classes["upper_input_nonzero"], [1])

    def test_aliases_have_nonzero_upper_parents_and_replacements(self):
        for name in ("cpuq_alias8", "cpuq_alias16", "cpuq_alias32"):
            pairs = campaign.generated_inputs(name, 32, 3)
            classes = campaign.input_accounting(name, pairs)["semantic_classes"]
            self.assertEqual(classes["upper_parent_nonzero"], [0, 1])
            self.assertEqual(classes["replacement"], [int(name == "cpuq_alias32")])

    def test_branch_paths_and_local_memory_changes(self):
        for name, field in (("cpuq_sequence", "taken"), ("cpuq_memory", "changed_slot")):
            pairs = campaign.generated_inputs(name, 256, 1)
            self.assertEqual(campaign.input_accounting(name, pairs)["semantic_classes"][field], [0, 1])

    def test_boundary_exhaustion_does_not_repeat_to_fill_quota(self):
        pairs = campaign.generated_inputs("cpuq_add8", 4096, 1, "boundary")
        self.assertLess(len(pairs), 4096)
        self.assertEqual(len(pairs), len({tuple(pair) for pair in pairs}))

    def test_reviewed_sequences_use_defined_state_and_no_flag_clobber(self):
        original = campaign.sequence_source(0)
        for steps in (1, 2):
            source = campaign.sequence_source(steps)
            self.assertIn("movq %r8, %r9", source)
            self.assertEqual(source.count("    cmpq %rdx, %rcx"), original.count("    cmpq %rdx, %rcx"))
            value = campaign.definition("cpuq_sequence", 32, 0, steps=steps)
            self.assertEqual(value["expected"], campaign.definition("cpuq_sequence", 32, 0)["expected"])
            self.assertNotEqual(value["identity"], campaign.definition("cpuq_sequence", 32, 0)["identity"])
        with self.assertRaises(ValueError):
            campaign.sequence_source(3)
        with self.assertRaises(ValueError):
            campaign.definition("cpuq_add8", 32, 0, steps=1)

    def test_generation_ignores_hash_seed(self):
        code = "import sys; sys.path.insert(0,'tests/differential'); import campaign; print(campaign.digest(campaign.generated_inputs('cpuq_shift32',64,23,'randomized')))"
        outputs = [subprocess.check_output([sys.executable, "-B", "-c", code], cwd=campaign.ROOT,
                   env={**os.environ, "PYTHONHASHSEED": str(seed)}) for seed in (0, 11)]
        self.assertEqual(*outputs)


class BatchAccounting(unittest.TestCase):
    def test_complete_stream_and_exact_order(self):
        result = campaign.parse_batch([[1, 2], [3, 4]], b"3\n7\n", b"", 0, "completed")
        self.assertEqual(result["observations"], [3, 7])
        self.assertEqual(result["attempted_input_count"], 2)
        self.assertEqual(result["status"], "completed")

    def test_interrupted_prefix_does_not_guess_attempted_instruction(self):
        result = campaign.parse_batch([[1, 2], [3, 4], [5, 6]], b"3\n7", b"", -9, "timeout")
        self.assertEqual(result["observations"], [3])
        self.assertEqual(result["first_missing_index"], 1)
        self.assertEqual(result["unresolved_inputs"], [1, 2])
        self.assertIsNone(result["attempted_input_count"])
        self.assertEqual(result["exit_code"], -9)

    def test_nonzero_status_or_stderr_cannot_pass_with_full_output(self):
        for stderr, status, exit_code in ((b"error", "completed", 0), (b"", "completed", 1), (b"", "timeout", -9)):
            result = campaign.parse_batch([[1, 2]], b"3\n", stderr, exit_code, status)
            self.assertEqual(result["status"], "incomplete")
            self.assertEqual(result["completed_observations"], 1)

    def test_invalid_and_extra_output_rejects(self):
        for stdout in (b"3\n4\n", b"-1\n", b"0x3\n", b"\xff\n", b"10000000000000000\n"):
            self.assertEqual(campaign.parse_batch([[1, 2]], stdout, b"", 0, "completed")["status"], "incomplete")

    def test_actual_interrupted_process_retains_prefix(self):
        with tempfile.TemporaryDirectory() as folder:
            executable = Path(folder) / "test-only-interruption"
            executable.write_text("#!/usr/bin/env python3\nimport sys\nsys.stdin.readline()\nprint('3',flush=True)\nsys.exit(7)\n")
            executable.chmod(0o700)
            result = execution.execute_batch(executable, [[1, 2], [3, 4]])
            self.assertEqual(result["observations"], [3])
            self.assertEqual(result["exit_code"], 7)
            self.assertEqual(result["unresolved_inputs"], [1])

    def test_actual_timeout_and_output_budget(self):
        with tempfile.TemporaryDirectory() as folder:
            executable = Path(folder) / "test-only-timeout"
            executable.write_text("#!/bin/sh\nprintf '3\\n'\nexec /bin/sleep 10\n")
            executable.chmod(0o700)
            # Expire the observation after reading the prefix. Darwin may take
            # longer than the former 100 ms just to start a fresh executable.
            now = execution.time.monotonic
            offset = 0

            def read_prefix(fd, size):
                nonlocal offset
                data = os.read(fd, size)
                if data:
                    offset = 5
                return data

            with patch.object(execution, "os", wraps=os) as transport, patch.object(execution, "time") as clock:
                transport.read.side_effect = read_prefix
                clock.monotonic.side_effect = lambda: now() + offset
                result = execution.execute_batch(executable, [[1, 2], [3, 4]], timeout=5)
            self.assertEqual(result["process_status"], "timeout")
            self.assertIsNone(result["exit_code"])
            self.assertFalse(result["cleanup"]["exit_observed"])
            self.assertEqual(result["observations"], [3])
            executable.write_text("#!/usr/bin/env python3\nprint('a'*8192,flush=True)\n")
            result = execution.execute_batch(executable, [[1, 2]], limit=1024)
            self.assertEqual(result["process_status"], "output-limit")
            self.assertLessEqual(len(bytes.fromhex(result["stdout_hex"])), 1024)

    def test_full_batch_with_unconfirmed_cleanup_cannot_pass_replay(self):
        definition = campaign.definition("cpuq_add8", 2, 0)
        killpg = os.killpg

        def deny_probe(pid, sig):
            if not sig:
                raise PermissionError("injected group probe denial")
            return killpg(pid, sig)

        with tempfile.TemporaryDirectory() as folder:
            executable = Path(folder) / "bounded-test-command"
            executable.write_text("#!/bin/sh\nprintf '%x\\n' " + str(definition["expected"][0]) + "\n")
            executable.chmod(0o700)
            with patch.object(os, "killpg", side_effect=deny_probe):
                result = execution.observe_batches(definition, executable, batch_size=1)
        row, = result["batches"]
        self.assertEqual((row["process_status"], row["exit_code"]), ("completed", 0))
        self.assertEqual((row["status"], row["cleanup"]["status"]), ("incomplete", "unconfirmed"))
        self.assertEqual([r["status"] for r in result["rows"]], ["completed", "not-attempted"])
        execution.validate_batch_evidence(definition, result, require_cleanup=True)
        row["status"] = "completed"
        with self.assertRaises(ValueError):
            execution.validate_batch_evidence(definition, result, require_cleanup=True)
        del row["cleanup"]
        with self.assertRaisesRegex(ValueError, "missing producer batch cleanup"):
            execution.validate_batch_evidence(definition, result, require_cleanup=True)

    def test_interrupt_keeps_batch_boundary_and_retirement(self):
        definition = campaign.definition("cpuq_add8", 2, 0)
        with tempfile.TemporaryDirectory() as folder:
            executable = Path(folder) / "test-interrupt"
            executable.write_text("#!/bin/sh\nexec sleep 30\n")
            executable.chmod(0o700)
            with patch.object(execution.selectors.DefaultSelector, "select", side_effect=KeyboardInterrupt("stop")), \
                    patch.object(os, "killpg", side_effect=PermissionError("denied")), \
                    self.assertRaises(KeyboardInterrupt) as stopped:
                execution.observe_batches(definition, executable, batch_size=1)
        result = stopped.exception.batch_result
        batch, = result["batches"]
        self.assertEqual((batch["process_status"], batch["exit_code"], batch["error"]), ("interrupted", None, "stop"))
        self.assertEqual(batch["cleanup"]["status"], "unconfirmed")
        self.assertTrue(batch["cleanup"]["direct_reaped"])
        self.assertEqual(result["rows"][1]["status"], "not-attempted")
        execution.validate_batch_evidence(definition, result, require_cleanup=True)

    def test_semantic_mismatch_preserved(self):
        definition = campaign.definition("cpuq_add8", 2, 0)
        rows = [{"index": i, "input": pair, "status": "completed", "actual": value}
                for i, (pair, value) in enumerate(zip(definition["inputs"], definition["expected"]))]
        rows[0]["actual"] ^= 1
        result = campaign.validate_matrix(definition, rows)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failures"][0]["index"], 0)

    def test_missing_reference_outcome_remains_incomplete(self):
        definition = campaign.definition("cpuq_add8", 2, 0)
        result = execution.missing(definition, "test-only unavailable reference")
        self.assertEqual(result["summary"]["status"], "incomplete")
        self.assertEqual(result["summary"]["comparisons"], 0)

    def test_missing_reordered_duplicate_observation_rejects(self):
        definition = campaign.definition("cpuq_alias8", 3, 0)
        rows = [{"index": i, "input": pair, "status": "completed", "actual": value}
                for i, (pair, value) in enumerate(zip(definition["inputs"], definition["expected"]))]
        for altered in (rows[:-1], list(reversed(rows)), [rows[0], rows[0], rows[2]]):
            with self.assertRaises(ValueError):
                campaign.validate_matrix(definition, altered)

    def test_complete_prefix_and_later_unattempted_batches(self):
        definition = campaign.definition("cpuq_alias8", 4, 0)
        batch = campaign.parse_batch(definition["inputs"][:2], b"123\n", b"", 9, "completed")
        batch.update(stdin="".join(f"{a:x} {b:x}\n" for a, b in definition["inputs"][:2]), executable="test-only", elapsed_seconds=0)
        with patch.object(execution, "execute_batch", return_value=batch):
            result = execution.observe_batches(definition, "test-only", batch_size=2)
        self.assertEqual([row["status"] for row in result["rows"]], ["completed", "unresolved", "not-attempted", "not-attempted"])
        execution.validate_batch_evidence(definition, result)
        changed = copy.deepcopy(result)
        changed["batches"][0]["stdin"] = "0 0\n"
        with self.assertRaisesRegex(ValueError, "input stream"):
            execution.validate_batch_evidence(definition, changed)

    def test_altered_evidence_artifact_rejects_and_no_success_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            source = directory / "observations.json"
            source.write_bytes(b"retained actual bytes")
            record = {"path": source.name, "sha256": campaign.file_digest(source), "bytes": source.stat().st_size}
            evidence.artifact(directory, record)
            source.write_bytes(b"changed actual bytes")
            with self.assertRaisesRegex(ValueError, "changed evidence"):
                evidence.artifact(directory, record)
            source.unlink()
            with self.assertRaisesRegex(ValueError, "missing artifact"):
                evidence.artifact(directory, record)

    def test_artifact_path_escape_rejects(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("../outside", "/absolute"):
                with self.assertRaises(ValueError):
                    evidence.artifact(Path(folder), {"path": name, "sha256": "0" * 64, "bytes": 0})


class Reduction(unittest.TestCase):
    def test_reference_execution_failure_is_retained_as_failure(self):
        from unicorn_reference import ReferenceCode, ReferenceFailure
        definition = campaign.definition("cpuq_alias8", 1, 0)
        with patch.object(execution, "execute", side_effect=ReferenceFailure("timeout", "test-only", 0x100000, 0x800000)):
            result = execution.observe_reference(definition, ReferenceCode(0x100000, b"\xc3", 1, 0x100000))
        self.assertEqual(result["summary"]["status"], "failed")
        self.assertEqual(result["summary"]["failures"][0]["category"], "execution-failure")
        self.assertEqual(result["rows"][0]["rip"], 0x100000)

    @unittest.skipUnless(HAS_UNICORN, "pinned Unicorn 2.1.4 execution unavailable")
    def test_executed_semantic_mutation_replays_and_reduces_same_category(self):
        from unicorn_reference import ReferenceCode, execute
        original = bytes.fromhex("4889c888d4c3")
        mutant = original[:-1] + bytes.fromhex("49b800000000010000004c31c0c3")
        code = ReferenceCode(0x100000, mutant, len(mutant), 0x100000)
        pair = [0xabcdef1234567890, 0xfedcba0987654321]
        reduced = campaign.reduce_alias_input(pair, lambda a, b: execute(code, a, b).result)
        self.assertEqual(reduced["reduced_input"], [0, 0])
        self.assertTrue(all(row["same_category"] for row in reduced["attempts"]))
        self.assertLessEqual(len(reduced["attempts"]), 160)
        import hashlib
        failure = {"specimen_hex": mutant.hex(), "specimen_sha256": hashlib.sha256(mutant).hexdigest(),
                   "initial_state": campaign.initial_state(), "input": pair}
        self.assertEqual(execution.reproduce_reference(failure), campaign.pilot.expected("cpuq_alias8", *pair) ^ (1 << 32))

    def test_reduction_rejects_different_mismatch_and_crash(self):
        original = [3, 5]

        def execute_test_only(a, b):
            if [a, b] != original:
                return campaign.pilot.expected("cpuq_alias8", a, b) ^ 1
            return campaign.pilot.expected("cpuq_alias8", a, b) ^ (1 << 32)

        result = campaign.reduce_alias_input(original, execute_test_only)
        self.assertEqual(result["reduced_input"], original)
        self.assertTrue(any(not row["same_category"] for row in result["attempts"]))
        with self.assertRaisesRegex(ValueError, "does not reproduce"):
            campaign.reduce_alias_input(original, lambda a, b: 0)

    @unittest.skipUnless(HAS_UNICORN, "pinned Unicorn 2.1.4 execution unavailable")
    def test_reference_reuses_fresh_owner_and_retains_full_state(self):
        from unicorn_reference import ReferenceCode
        body = bytes.fromhex("4889c888d4c3")
        definition = campaign.definition("cpuq_alias8", 32, 0)
        result = execution.observe_reference(definition, ReferenceCode(0x100000, body, len(body), 0x100000))
        self.assertEqual(result["summary"]["status"], "complete")
        self.assertEqual(result["summary"]["completed_observations"], 32)
        self.assertTrue(all("stack_local" in row["architectural_observation"] for row in result["rows"]))


if __name__ == "__main__":
    unittest.main()
