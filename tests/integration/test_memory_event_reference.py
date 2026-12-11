"""Pure comparison and optional executed controls for the CPU.3e reference."""

import argparse
import copy
from dataclasses import replace
import gc
import io
import json
import lzma
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import weakref
import zipfile

import memory_event_reference as reference

from memory_event_reference import (DataRegion, ENTRY_RSP, INITIAL_GPR, MemoryFault, MemoryObservation, PAGE,
                                    ReferenceCode, ReferenceFailure, STACK_BASE, STOP, VALUE,
                                    check_exact_width, check_prior_store, execute, expected_window,
                                    validate_capture)

try:
    import unicorn as uc
except ModuleNotFoundError as error:
    if error.name != "unicorn":
        raise
    uc = None


ADDRESS = 0x100000
PRIOR = "48 89 54 24 08 48 8b 01 48 89 44 24 10 c3"
EXACT = {1: "88 11 b8 00 00 00 00 8a 01 c3",
         2: "66 89 11 b8 00 00 00 00 66 8b 01 c3",
         4: "89 11 b8 00 00 00 00 8b 01 c3",
         8: "48 89 11 b8 00 00 00 00 48 8b 01 c3"}
CAPTURE = None


def retained_fixtures(directory):
    """Copy original PE bytes from the unchanged CPU.3e capture, without target code."""
    bundle = Path(__file__).resolve().parents[2] / "docs/research/cpu3e-memory-events/evidence-linux.zip.xz"
    with zipfile.ZipFile(io.BytesIO(lzma.decompress(bundle.read_bytes()))) as archive:
        facts = json.loads(archive.read("managed-observations.json"))["reference"]["fixtures"]
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for name, fact in facts.items():
        (directory / (name + ".exe")).write_bytes(bytes.fromhex(fact["pe_hex"]))
    return directory, facts


def reference_readobj():
    return os.environ.get("FORGE_MEMORY_REFERENCE_READOBJ") or shutil.which("llvm-readobj")


def specimen(encoded):
    contents = bytes.fromhex(encoded)
    return ReferenceCode(ADDRESS, contents, len(contents), ADDRESS)


@unittest.skipIf(uc is None, "optional Unicorn execution unavailable; no reference execution claimed")
class MemoryReferenceControls(unittest.TestCase):
    def test_pin(self):
        self.assertEqual(uc.__version__, "2.1.4")

    def test_exact_scalar_widths_and_unaligned_neighbors(self):
        for width, encoded in EXACT.items():
            for offset in (0, 1):
                with self.subTest(width=width, offset=offset):
                    address = ENTRY_RSP + 8 + offset
                    check_exact_width(execute(specimen(encoded), address, VALUE), address, width, VALUE)

    def test_original_prior_store_and_terminal_fault(self):
        for value in (0, VALUE):
            for succeeds, address in ((True, ENTRY_RSP + 8), (False, 1)):
                with self.subTest(value=value, succeeds=succeeds):
                    check_prior_store(execute(specimen(PRIOR), address, value), value,
                                      load_site=ADDRESS + 5, succeeds=succeeds)

    def test_actual_missing_prior_write_mutation_is_detected(self):
        changed = "90 90 90 90 90 " + " ".join(PRIOR.split()[5:])
        with self.assertRaisesRegex(AssertionError, "prior committed write"):
            check_prior_store(execute(specimen(changed), 1, VALUE), VALUE,
                              load_site=ADDRESS + 5, succeeds=False)

    def test_actual_incorrect_width_mutation_is_detected(self):
        changed = PRIOR.replace("48 8b 01", "8b 01 90")
        observed = execute(specimen(changed), 1, VALUE)
        self.assertEqual(observed.fault.size, 4)
        with self.assertRaisesRegex(AssertionError, "fault access identity"):
            check_prior_store(observed, VALUE, load_site=ADDRESS + 5, succeeds=False)

    def test_actual_access_beyond_extent_mutation_is_detected(self):
        address = ENTRY_RSP + 8
        with self.assertRaisesRegex(AssertionError, "permitted byte extent"):
            check_exact_width(execute(specimen(EXACT[2]), address, VALUE), address, 1, VALUE)

    def test_actual_fault_removal_and_later_execution_are_detected(self):
        changed = PRIOR.replace("48 8b 01", "90 90 90")
        observed = execute(specimen(changed), 1, VALUE)
        self.assertEqual(observed.outcome, "returned")
        self.assertEqual(int.from_bytes(observed.stack_window[24:32], "little"), INITIAL_GPR)
        with self.assertRaisesRegex(AssertionError, "terminal outcome"):
            check_prior_store(observed, VALUE, load_site=ADDRESS + 5, succeeds=False)

    def test_actual_fault_site_mutation_is_detected(self):
        observed = execute(specimen("90 " + PRIOR), 1, VALUE)
        self.assertEqual(observed.fault.instruction, ADDRESS + 6)
        with self.assertRaisesRegex(AssertionError, "fault access identity"):
            check_prior_store(observed, VALUE, load_site=ADDRESS + 5, succeeds=False)

    def test_readonly_mapping_has_structured_failure_and_unchanged_bytes(self):
        region = DataRegion(0x200000, bytes.fromhex("123456789abcdef0"))
        observed = execute(specimen("89 11 c3"), region.address, VALUE, regions=(region,))
        self.assertEqual(observed.fault, MemoryFault("write", "permission", region.address, 4, ADDRESS))
        self.assertEqual(observed.data_regions, (region.contents,))
        self.assertEqual(observed.stack_window, expected_window())

    def test_fresh_registers_memory_flags_and_fault_state_after_failure(self):
        for _ in range(3):
            execute(specimen(PRIOR), 1, VALUE)
            observed = execute(specimen("48 8b 44 24 08 c3"), 0, 0)
            self.assertEqual((observed.outcome, observed.result, observed.rflags, observed.fault),
                             ("returned", 0, 2, None))
            self.assertEqual(observed.stack_window, expected_window())

    def test_invalid_instruction_fetch_and_budget_are_not_data_faults(self):
        for encoded in ("0f 0b", "48 b8 01 00 00 00 00 00 00 00 ff e0", "eb fe"):
            with self.subTest(encoded=encoded), self.assertRaises(ReferenceFailure):
                execute(specimen(encoded), 0, 0, instruction_limit=10)

    def test_wrong_stack_completion_is_not_a_success(self):
        with self.assertRaises(ReferenceFailure) as raised:
            execute(specimen("c2 08 00"), 0, 0)
        self.assertEqual(raised.exception.outcome, "completion-failure")

    def test_timeout_does_not_become_a_memory_fault(self):
        query = uc.Uc.query

        def timed_out(engine, query_type):
            return True if query_type == uc.UC_QUERY_TIMEOUT else query(engine, query_type)

        with patch.object(uc.Uc, "query", timed_out), self.assertRaises(ReferenceFailure) as raised:
            execute(specimen(PRIOR), 1, VALUE)
        self.assertEqual(raised.exception.outcome, "timeout")

    def test_engines_and_hook_cycles_are_released_on_success_and_failure(self):
        engines, constructor = [], uc.Uc

        def tracked(*args, **kwargs):
            engine = constructor(*args, **kwargs)
            engines.append(weakref.ref(engine))
            return engine

        enabled = gc.isenabled()
        gc.disable()
        try:
            with patch.object(uc, "Uc", tracked):
                execute(specimen(PRIOR), 1, VALUE)
                execute(specimen("c3"), 0, 0)
                with self.assertRaises(ReferenceFailure):
                    execute(specimen("0f 0b"), 0, 0)
            self.assertTrue(all(reference() is None for reference in engines))
        finally:
            if enabled:
                gc.enable()

    def test_reference_mapping_and_input_validation(self):
        for a, b in ((True, 0), (-1, 0), (0, 1 << 64)):
            with self.assertRaises(ValueError):
                execute(specimen("c3"), a, b)
        for limit in (True, 0, 100001):
            with self.assertRaises(ValueError):
                execute(specimen("c3"), 0, 0, instruction_limit=limit)
        for region in (DataRegion(STACK_BASE, b"x"), DataRegion(STOP, b"x"),
                       DataRegion(ADDRESS, b"x"), DataRegion(0x200001, b"x"),
                       DataRegion(0x200000, b""), DataRegion(0x200000, bytes(PAGE + 1))):
            with self.assertRaises(ValueError):
                execute(specimen("c3"), 0, 0, regions=(region,))


class PureReferenceControls(unittest.TestCase):
    """Synthetic comparator checks are not recorded as executed ISA evidence."""

    def test_serialized_only_destination_corruption_is_rejected(self):
        observed = MemoryObservation("memory-fault", INITIAL_GPR, ADDRESS + 5, ENTRY_RSP,
                                     1, INITIAL_GPR, 2, expected_window([(ENTRY_RSP + 8, 8, VALUE)]),
                                     (), MemoryFault("read", "unmapped", 1, 8, ADDRESS + 5))
        check_prior_store(observed, VALUE, load_site=ADDRESS + 5, succeeds=False)
        with self.assertRaisesRegex(AssertionError, "destination preservation"):
            check_prior_store(replace(observed, result=0), VALUE, load_site=ADDRESS + 5, succeeds=False)

    def test_incomplete_or_asserted_success_is_not_evidence(self):
        for record in (None, {}, {"status": "passed"}, {"reference": "fresh-unicorn-2.1.4"}):
            with self.subTest(record=record), self.assertRaises(ValueError):
                validate_capture(record)

    def test_missing_or_incompatible_reader_is_structured_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = Path(directory) / "readobj"
            absent = reference.capture(directory, reader, memory_operands=False)
            self.assertEqual(reference.validate_capture(absent)["status"], "unavailable")
            self.assertEqual(absent["preparation"]["failure"]["kind"], "os-error")
            reader.write_text(f"#!{sys.executable}\nprint('LLVM version 0.0.0')\n")
            reader.chmod(0o700)
            incompatible = reference.capture(directory, reader, memory_operands=False)
            self.assertEqual(reference.validate_capture(incompatible)["status"], "unavailable")
            self.assertEqual(incompatible["preparation"]["failure"]["kind"], "incompatible-reader")
        for record in (absent, incompatible):
            self.assertTrue(all(row["status"] == "unavailable" and row["observation"] is None
                                for row in record["cases"] + record["mutations"]))

    def test_initial_checkpoint_is_incomplete_and_cannot_downgrade(self):
        snapshots = []

        def interrupt_first(snapshot):
            snapshots.append(snapshot)
            if len(snapshots) == 1:
                raise KeyboardInterrupt("synthetic interruption before preparation")

        with self.assertRaises(KeyboardInterrupt):
            reference.capture("/missing/fixtures", "/missing/readobj", checkpoint=interrupt_first)
        result = reference.validate_capture(snapshots[-1])
        self.assertEqual(result["status"], "missing")
        self.assertTrue(all(row["status"] == "not-attempted" for row in result["outcomes"].values()))
        with self.assertRaisesRegex(ValueError, "required schema"):
            reference.validate_capture({"schema": reference.LEGACY_SCHEMA}, required_schema=reference.SCHEMA)

    def test_validator_import_and_rejection_do_not_import_unicorn(self):
        source = """import importlib.abc, sys
class BlockUnicorn(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'unicorn' or fullname.startswith('unicorn.'):
            raise AssertionError('pure validation attempted to import Unicorn')
sys.meta_path.insert(0, BlockUnicorn())
sys.path.insert(0, sys.argv[1])
from memory_event_reference import validate_capture
try:
    validate_capture({'status': 'passed'})
except ValueError:
    pass
else:
    raise AssertionError('asserted success was accepted as execution evidence')
"""
        subprocess.run([sys.executable, "-c", source, str(Path(__file__).resolve().parent)],
                       check=True, capture_output=True, text=True, timeout=30)


@unittest.skipIf(uc is None or reference_readobj() is None,
                 "actual capture controls require pinned Unicorn and an LLVM reader")
class CaptureOutcomeControls(unittest.TestCase):
    """Public capture controls retain actual execution, not fabricated successes."""

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.fixtures, _ = retained_fixtures(cls.directory.name)
        cls.readobj = reference_readobj()
        cls.completed = reference.capture(cls.fixtures, cls.readobj, memory_operands=False)

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def test_actual_mutated_execution_retains_prefix_and_later_cases(self):
        record = reference.capture(self.fixtures, self.readobj, memory_operands=False, testing_control=reference.TESTING_CONTROL)
        validated = reference.validate_capture(record, required_schema=reference.PRE_MEMORY_SCHEMA)
        index = next(i for i, row in enumerate(record["cases"]) if row["id"] == f"prior-store-{VALUE}-1")
        self.assertTrue(all(row["status"] == "completed" for row in record["cases"][:index]))
        wrong = record["cases"][index]
        self.assertEqual((record["status"], wrong["status"]), ("failed", "semantic-mismatch"))
        self.assertEqual(wrong["observation"]["fault"],
                         {"access": "read", "reason": "unmapped", "address": 1, "size": 8,
                          "instruction": wrong["definition"]["code"]["entry"] + 5})
        self.assertEqual(wrong["observation"]["stack_window"], expected_window().hex())
        self.assertTrue(all(row["status"] == "completed" for row in record["cases"][index + 1:] + record["mutations"]))
        self.assertEqual((validated["cases"], validated["executed_mutations"]), (17, 5))
        self.assertFalse(validated["qualification_eligible"])

    def test_unavailable_before_execution_has_no_observations(self):
        with patch.dict(sys.modules, {"unicorn": None}):
            record = reference.capture(self.fixtures, self.readobj, memory_operands=False)
        self.assertEqual(reference.validate_capture(record)["status"], "unavailable")
        self.assertEqual(record["preparation"]["failure"]["kind"], "missing-module")
        self.assertTrue(all(row["status"] == "unavailable" and row["observation"] is None
                            for row in record["cases"] + record["mutations"]))
        self.assertEqual(set(record["fixtures"]), {"stack", "image"})

    def test_injected_timeout_preserves_actual_prefix_and_state(self):
        query, count = uc.Uc.query, 0

        def timeout_on_third(engine, what):
            nonlocal count
            if what == uc.UC_QUERY_TIMEOUT:
                count += 1
                if count == 3:
                    return True
            return query(engine, what)

        with patch.object(uc.Uc, "query", timeout_on_third):
            record = reference.capture(self.fixtures, self.readobj, memory_operands=False)
        self.assertEqual(reference.validate_capture(record)["status"], "failed")
        self.assertEqual([row["status"] for row in record["cases"][:3]], ["completed", "completed", "timeout"])
        timed_out = record["cases"][2]
        self.assertEqual(timed_out["observation"]["outcome"], "incomplete")
        self.assertEqual(timed_out["observation"]["stack_window"],
                         expected_window([(ENTRY_RSP + 8, 2, VALUE)]).hex())
        self.assertTrue(all(row["status"] == "completed" for row in record["cases"][3:] + record["mutations"]))
        changed = copy.deepcopy(record)
        changed["cases"][2]["failure"]["details"]["timed_out"] = False
        with self.assertRaisesRegex(ValueError, "timeout"):
            reference.validate_capture(changed)

    def test_interruption_checkpoint_retains_explicit_unattempted_suffix(self):
        snapshots, interrupted = [], False

        def stop_after_three(snapshot):
            nonlocal interrupted
            snapshots.append(snapshot)
            completed = sum(row["status"] == "completed" for row in snapshot["cases"])
            if completed == 3 and not interrupted:
                interrupted = True
                raise KeyboardInterrupt("synthetic interruption after completed observations")

        with self.assertRaises(KeyboardInterrupt):
            reference.capture(self.fixtures, self.readobj, memory_operands=False, checkpoint=stop_after_three)
        record = snapshots[-1]
        self.assertEqual(reference.validate_capture(record)["status"], "missing")
        self.assertTrue(all(row["status"] == "completed" for row in record["cases"][:3]))
        self.assertTrue(all(row["status"] == "not-attempted" and row["observation"] is None
                            for row in record["cases"][3:] + record["mutations"]))
        self.assertEqual(record["interruption"]["type"], "KeyboardInterrupt")
        self.assertFalse(record["collection_complete"])

    def test_execution_failure_continues_independent_cases(self):
        # The selected exception is synthetic; preceding and subsequent inputs
        # execute independently through the actual pinned reference backend.
        for failure in (RuntimeError("synthetic failed emulator attempt"), RuntimeError(),
                        OSError("synthetic backend failure without errno")):
            with self.subTest(error=type(failure).__name__, message=str(failure)):
                execute, count = reference.execute, 0
                snapshots = []

                def fail_third(*args, **kwargs):
                    nonlocal count
                    count += 1
                    if count == 3:
                        raise failure
                    return execute(*args, **kwargs)

                with patch.object(reference, "execute", fail_third):
                    record = reference.capture(self.fixtures, self.readobj, memory_operands=False, checkpoint=snapshots.append)
                self.assertEqual(reference.validate_capture(record)["status"], "failed")
                self.assertEqual(reference.validate_capture(snapshots[-1])["status"], "failed")
                self.assertEqual(count, 22)
                self.assertTrue(record["collection_complete"])
                self.assertTrue(all(row["status"] == "completed" for row in record["cases"][:2]))
                unsuccessful = record["cases"][2]
                self.assertEqual(unsuccessful["status"], "execution-failure")
                self.assertEqual(unsuccessful["failure"]["type"], type(failure).__name__)
                self.assertEqual(unsuccessful["failure"]["message"], str(failure) or type(failure).__name__)
                self.assertIsNone(unsuccessful["observation"])
                self.assertTrue(all(row["status"] == "completed" for row in record["cases"][3:] + record["mutations"]))
                if isinstance(failure, OSError):
                    self.assertEqual(unsuccessful["failure"]["details"], {"errno": None, "filename": "None"})
                    malformed = copy.deepcopy(record)
                    malformed["cases"][2]["failure"]["details"]["errno"] = "unknown"
                    with self.assertRaisesRegex(ValueError, "OS failure"):
                        reference.validate_capture(malformed)

    def test_wrong_aggregate_and_missing_outcomes_do_not_qualify(self):
        mismatch = reference.capture(self.fixtures, self.readobj, memory_operands=False, testing_control=reference.TESTING_CONTROL)
        mismatch["status"] = "passed"
        with self.assertRaisesRegex(ValueError, "aggregate"):
            reference.validate_capture(mismatch)
        for edit in ("missing-row", "missing-observation", "capture-error", "false-mismatch", "missing-source"):
            changed = copy.deepcopy(self.completed)
            if edit == "missing-row":
                changed["cases"].pop()
            elif edit == "missing-observation":
                changed["cases"][0]["observation"] = None
            elif edit == "capture-error":
                changed["capture_error"] = {"type": "RuntimeError", "reason": "synthetic orchestration failure"}
            elif edit == "false-mismatch":
                changed["cases"][0]["status"] = "semantic-mismatch"
                changed["status"] = "failed"
            else:
                changed["sources"].pop("tests/integration/unicorn_reference.py")
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                reference.validate_capture(changed)

    def test_source_applicability_is_supplied_not_inferred_from_current_files(self):
        with patch.object(reference, "identity", side_effect=AssertionError("current working bytes are not historical provenance")):
            result = reference.validate_capture(self.completed, expected_sources=self.completed["sources"],
                                                required_schema=reference.PRE_MEMORY_SCHEMA)
        self.assertEqual(result["status"], "passed")
        incomplete = dict(self.completed["sources"])
        incomplete.pop("tests/fixtures/provider_pair.py")
        with self.assertRaisesRegex(ValueError, "scope"):
            reference.validate_capture(self.completed, expected_sources=incomplete)


class CaptureReplayControls(unittest.TestCase):
    def setUp(self):
        if CAPTURE is None:
            self.skipTest("supply --capture with a freshly recorded original-fixture run")
        self.record = json.loads(CAPTURE.read_text())

    def test_complete_execution_and_formula_matrix_replays(self):
        result = validate_capture(self.record)
        self.assertEqual((result["status"], result["cases"], result["executed_mutations"]), ("passed", 31 if self.record["schema"] == reference.SCHEMA else 17, 5))
        families = {"scalar-faults", "exact-width", "prior-store", "rep-progress", "crossing-rejection"}
        if self.record["schema"] == reference.SCHEMA:
            families.update("memory-" + form for form in reference.MEMORY_FORMS)
        self.assertEqual(set(result["families"]), families)

    def test_memory_forms_cannot_reuse_old_scope_or_wrong_effects(self):
        if self.record["schema"] != reference.SCHEMA:
            self.skipTest("new memory-operand capture not supplied")
        for index, row in enumerate(self.record["cases"]):
            if not row["id"].startswith("memory-"):
                continue
            for field in ("result", "stack_window", "data_regions"):
                changed = copy.deepcopy(self.record)
                observed = changed["cases"][index]["observation"]
                if field == "result":
                    observed[field] ^= 1
                elif field == "stack_window":
                    observed[field] = "ff" + observed[field][2:]
                else:
                    observed[field][0] = "ff" + observed[field][0][2:]
                with self.subTest(case=row["id"], field=field), self.assertRaises(ValueError):
                    validate_capture(changed)
        downgraded = copy.deepcopy(self.record)
        downgraded["schema"] = reference.PRE_MEMORY_SCHEMA
        with self.assertRaises(ValueError):
            validate_capture(downgraded)

    def test_missing_reordered_and_duplicated_inputs_are_rejected(self):
        missing = copy.deepcopy(self.record)
        missing["cases"].pop()
        reversed_cases = copy.deepcopy(self.record)
        reversed_cases["cases"].reverse()
        duplicate = copy.deepcopy(self.record)
        duplicate["cases"][1] = copy.deepcopy(duplicate["cases"][0])
        for changed in (missing, reversed_cases, duplicate):
            with self.assertRaises(ValueError):
                validate_capture(changed)

    def test_wrong_observed_width_site_effect_and_outcome_are_rejected(self):
        for field, value in (("size", 4), ("instruction", ADDRESS), ("address", 8)):
            changed = copy.deepcopy(self.record)
            changed["cases"][9]["observation"]["fault"][field] = value
            with self.assertRaises(ValueError):
                validate_capture(changed)
        for field, value in (("stack_window", "00" * 32), ("outcome", "execution-infrastructure-failure"),
                             ("result", 0), ("rsp", True)):
            changed = copy.deepcopy(self.record)
            changed["cases"][9]["observation"][field] = value
            with self.assertRaises(ValueError):
                validate_capture(changed)

    def test_formula_control_cannot_fabricate_retry_or_crossing_success(self):
        for family, index, field, value in (("rep-progress", 0, "retry", "completed"),
                                             ("crossing-rejection", 2, "outcome", "returned"),
                                             ("prior-store", 1, "subsequent_store", True)):
            changed = copy.deepcopy(self.record)
            changed["managed_contract_formulas"]["families"][family][index][field] = value
            with self.assertRaises(ValueError):
                validate_capture(changed)

    def test_stale_source_and_original_fixture_bytes_are_rejected(self):
        source = copy.deepcopy(self.record)
        source["sources"]["tests/integration/memory_event_reference.py"]["sha256"] = "0" * 64
        fixture = copy.deepcopy(self.record)
        fixture["fixtures"]["stack"]["pe_hex"] = "00" + fixture["fixtures"]["stack"]["pe_hex"][2:]
        for changed in (source, fixture):
            with self.assertRaises(ValueError):
                validate_capture(changed)

    def test_missing_or_unexecuted_mutation_is_rejected(self):
        missing = copy.deepcopy(self.record)
        missing["mutations"].pop()
        fabricated = copy.deepcopy(self.record)
        fabricated["mutations"][0]["observation"] = {"status": "passed"}
        for changed in (missing, fabricated):
            with self.assertRaises(ValueError):
                validate_capture(changed)

    def test_pure_replay_does_not_import_unicorn(self):
        source = """import importlib.abc, json, sys
class BlockUnicorn(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'unicorn' or fullname.startswith('unicorn.'):
            raise AssertionError('pure replay attempted to import Unicorn')
sys.meta_path.insert(0, BlockUnicorn())
sys.path.insert(0, sys.argv[1])
from memory_event_reference import validate_capture
with open(sys.argv[2]) as stream:
    result = validate_capture(json.load(stream))
assert result['status'] == 'passed'
"""
        subprocess.run([sys.executable, "-c", source, str(Path(__file__).resolve().parent), str(CAPTURE)],
                       check=True, capture_output=True, text=True, timeout=30)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path)
    arguments, remaining = parser.parse_known_args()
    CAPTURE = arguments.capture
    unittest.main(argv=[sys.argv[0], *remaining], verbosity=2)
