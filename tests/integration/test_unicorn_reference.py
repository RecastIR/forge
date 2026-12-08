"""Original reset and completion controls for the ordinary Unicorn oracle."""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import gc
import hashlib
import json
from pathlib import Path
import platform
import random
import statistics
import struct
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
import weakref

from unicorn_reference import (ARITHMETIC_FLAGS, GPRS, INITIAL_GPR, INITIAL_RSP, PAGE, STACK,
                               STOP, ReferenceCode, ReferenceFailure, execute)

try:
    import unicorn as uc
    from unicorn import x86_const as x86
except ModuleNotFoundError:
    print("Optional pinned Unicorn x86 oracle unavailable; reset qualification not run.")
    sys.exit(77)


def specimen(encoded):
    code = bytes.fromhex(encoded)
    return ReferenceCode(0x100000, code, len(code), 0x100000)


def direct_setup(code):
    """Independent fresh control, also used to measure rejected reuse policies."""
    vm = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_64)
    vm.mem_map(code.address, PAGE, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
    vm.mem_write(code.address, code.contents)
    vm.mem_map(STACK, PAGE, uc.UC_PROT_READ | uc.UC_PROT_WRITE)
    vm.mem_write(STACK, bytes(PAGE))
    vm.mem_write(INITIAL_RSP, struct.pack("<Q", STOP))
    vm.mem_map(STOP, PAGE, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
    for name in GPRS:
        vm.reg_write(getattr(x86, "UC_X86_REG_" + name), INITIAL_GPR)
    vm.reg_write(x86.UC_X86_REG_RSP, INITIAL_RSP)
    vm.reg_write(x86.UC_X86_REG_RIP, code.entry)
    vm.reg_write(x86.UC_X86_REG_EFLAGS, 2)
    return vm


def direct_observe(vm):
    return {
        "result": vm.reg_read(x86.UC_X86_REG_RAX),
        "rbx": vm.reg_read(x86.UC_X86_REG_RBX),
        "r10": vm.reg_read(x86.UC_X86_REG_R10),
        "rflags": vm.reg_read(x86.UC_X86_REG_EFLAGS),
        "rip": vm.reg_read(x86.UC_X86_REG_RIP),
        "rsp": vm.reg_read(x86.UC_X86_REG_RSP),
        "stack_local": bytes(vm.mem_read(INITIAL_RSP - 16, 16)),
    }


def direct_run(vm, code, a, b):
    # These are precisely the four resets in the pre-CPU.3c ordinary oracle.
    vm.reg_write(x86.UC_X86_REG_RSP, INITIAL_RSP)
    vm.reg_write(x86.UC_X86_REG_RCX, a)
    vm.reg_write(x86.UC_X86_REG_RDX, b)
    vm.reg_write(x86.UC_X86_REG_RAX, INITIAL_GPR)
    vm.emu_start(code.entry, STOP, timeout=1000000, count=100)
    if vm.reg_read(x86.UC_X86_REG_RIP) != STOP or vm.reg_read(x86.UC_X86_REG_RSP) != INITIAL_RSP + 8:
        raise AssertionError("direct control did not complete")
    return direct_observe(vm)


class ResetControls(unittest.TestCase):
    def test_pinned_reference(self):
        self.assertEqual(uc.__version__, "2.1.4")

    def test_completed_engines_release_without_cyclic_collection(self):
        # A removed ctypes hook can retain its engine until cyclic collection.
        # The selected helper needs no hooks and must release each engine when
        # its copied observation is returned, even with cyclic GC disabled.
        engines = []
        create = uc.Uc

        def track_engine(*args, **kwargs):
            engine = create(*args, **kwargs)
            engines.append(weakref.ref(engine))
            return engine

        collection_enabled = gc.isenabled()
        gc.disable()
        try:
            with patch.object(uc, "Uc", new=track_engine):
                for value in range(8):
                    self.assertEqual(execute(specimen("48 89 c8 c3"), value, 0).result, value)
                    self.assertIsNone(engines[-1]())
            self.assertEqual(len(engines), 8)
            self.assertTrue(all(reference() is None for reference in engines))
        finally:
            if collection_enabled:
                gc.enable()

    def test_all_general_registers_initialized(self):
        # MOV RAX, source; RET. Source RCX/RDX are the two declared inputs.
        encodings = {
            "RAX": "48 89 c0", "RBX": "48 89 d8", "RCX": "48 89 c8", "RDX": "48 89 d0",
            "RDI": "48 89 f8", "RSI": "48 89 f0", "RBP": "48 89 e8", "RSP": "48 89 e0",
            "R8": "4c 89 c0", "R9": "4c 89 c8", "R10": "4c 89 d0", "R11": "4c 89 d8",
            "R12": "4c 89 e0", "R13": "4c 89 e8", "R14": "4c 89 f0", "R15": "4c 89 f8",
        }
        for name, encoded in encodings.items():
            with self.subTest(register=name):
                expected = {"RCX": 17, "RDX": 31, "RSP": INITIAL_RSP}.get(name, INITIAL_GPR)
                self.assertEqual(execute(specimen(encoded + " c3"), 17, 31).result, expected)

    def test_register_modified_by_previous_invocation(self):
        code = specimen("48 89 d8 48 89 cb c3")  # RAX=old RBX; RBX=RCX.
        for a in (1, 0x123456789abcdef0, 0, 1):
            observation = execute(code, a, 0)
            self.assertEqual(observation.result, INITIAL_GPR)
            self.assertEqual(observation.rbx, a)

    def test_aliases_start_with_known_parent_bits(self):
        for encoded, mask, shift in (("88 c8 c3", 0xff, 0), ("88 cc c3", 0xff00, 8),
                                     ("66 89 c8 c3", 0xffff, 0)):
            for a in (0, 0xff, 0x1234, 0):
                expected = (INITIAL_GPR & ~mask) | ((a << shift) & mask)
                self.assertEqual(execute(specimen(encoded), a, 0).result, expected)

    def test_arithmetic_flags_and_direction_flag_are_explicit(self):
        code = specimen("9c 58 fd c3")  # Return incoming RFLAGS, then set DF.
        for flags in (2, 2 | ARITHMETIC_FLAGS, 2 | 0x41, 2 | 0x884, 2 | 0x400, 2):
            observation = execute(code, 0, 0, incoming_flags=flags)
            self.assertEqual(observation.result, flags)
            self.assertEqual(observation.rflags, flags | 0x400)
        self.assertEqual(execute(specimen("9c 58 c3"), 0, 0).rflags, 2)

    def test_modified_stack_memory_is_not_retained(self):
        code = specimen("48 8b 44 24 f8 48 89 4c 24 f8 c3")  # Read old local, write RCX.
        for a in (1, 0xfeedfacecafebeef, 0, 1):
            observation = execute(code, a, 0)
            self.assertEqual(observation.result, 0)
            self.assertEqual(observation.stack_local, bytes(8) + struct.pack("<Q", a))

    def test_repeated_reversed_and_permuted_order_matches_isolated_baseline(self):
        code = specimen("48 8b 44 24 f8 48 89 4c 24 f8 48 89 d3 49 01 ca c3")
        inputs = [(0, 1), (1, 2), (0x7fffffffffffffff, 5), (0xffffffffffffffff, 7)]
        baseline = {pair: direct_run(direct_setup(code), code, *pair) for pair in inputs}
        permuted = list(inputs)
        random.Random(0xC03C).shuffle(permuted)
        for order in (inputs, inputs * 3, list(reversed(inputs)), permuted):
            for pair in order:
                with self.subTest(input=pair, order=order):
                    self.assertEqual(asdict(execute(code, *pair)), baseline[pair])

    def test_after_failed_invocation_registers_are_fresh(self):
        # Nonzero RCX modifies RBX and loops; zero RCX returns the prior RBX.
        code = specimen("e3 05 48 89 cb eb fe 48 89 d8 c3")
        with self.assertRaises(ReferenceFailure) as failure:
            execute(code, 0x1234, 0, instruction_limit=12)
        self.assertEqual(failure.exception.outcome, "instruction-budget-exhausted")
        self.assertEqual(execute(code, 0, 0).result, INITIAL_GPR)

    def test_after_emulator_error_memory_and_completion_are_fresh(self):
        with self.assertRaises(ReferenceFailure) as failure:
            execute(specimen("48 89 4c 24 f8 0f 0b"), 0x1234, 0)
        self.assertEqual(failure.exception.outcome, "execution-failure")
        observation = execute(specimen("48 8b 44 24 f8 c3"), 0, 0)
        self.assertEqual(observation.result, 0)
        self.assertEqual((observation.rip, observation.rsp), (STOP, INITIAL_RSP + 8))

    def test_wrong_completion_address_is_rejected(self):
        with self.assertRaises(ReferenceFailure) as failure:
            execute(specimen("48 83 04 24 01 c3"), 0, 0)  # RET to sentinel+1.
        self.assertEqual(failure.exception.outcome, "completion-failure")
        self.assertEqual(failure.exception.rip, STOP + 1)
        self.assertEqual(execute(specimen("48 89 c8 c3"), 17, 0).result, 17)

    def test_wrong_final_stack_position_is_rejected(self):
        with self.assertRaises(ReferenceFailure) as failure:
            execute(specimen("c2 08 00"), 0, 0)  # RET 8 consumes an extra stack slot.
        self.assertEqual(failure.exception.outcome, "completion-failure")
        self.assertEqual(failure.exception.rsp, INITIAL_RSP + 16)

    def test_instruction_budget_is_enforced(self):
        with self.assertRaises(ReferenceFailure) as failure:
            execute(specimen("eb fe"), 0, 0, instruction_limit=11)
        self.assertEqual(failure.exception.outcome, "instruction-budget-exhausted")
        self.assertEqual(failure.exception.rip, 0x100000)

    def test_code_memory_is_not_writable(self):
        # mov byte ptr [rip-7], 0x90; ret: rewriting this specimen is outside the profile.
        with self.assertRaises(ReferenceFailure) as failure:
            execute(specimen("c6 05 f9 ff ff ff 90 c3"), 0, 0)
        self.assertEqual(failure.exception.outcome, "execution-failure")

    def test_legacy_four_register_reset_negative_controls(self):
        # Establish omitted-state behavior in original controls. These are not
        # claimed to be discovered failures of any existing admitted fixture.
        for encoded in ("48 89 d8 48 89 cb c3", "48 8b 44 24 f8 48 89 4c 24 f8 c3",
                        "9c 58 48 01 d1 c3", "9c 58 fd c3"):
            with self.subTest(specimen=encoded):
                code = specimen(encoded)
                reused = direct_setup(code)
                first = direct_run(reused, code, 17, 23)
                second = direct_run(reused, code, 17, 23)
                isolated = direct_run(direct_setup(code), code, 17, 23)
                self.assertEqual(first, isolated)
                self.assertNotEqual(second, isolated)
                self.assertEqual(asdict(execute(code, 17, 23)), isolated)

    def test_unsafe_controls_and_empty_mappings_are_rejected(self):
        code = specimen("c3")
        for flags in (0, -1, 0x202, 0x102, 1 << 63):
            with self.assertRaises(ValueError):
                execute(code, 0, 0, incoming_flags=flags)
        for limit in (0, -1, 100001, True):
            with self.assertRaises(ValueError):
                execute(code, 0, 0, instruction_limit=limit)
        for a, b in ((-1, 0), (0, 1 << 64), (True, 0)):
            with self.assertRaises(ValueError):
                execute(code, a, b)
        for invalid in (ReferenceCode(STACK, b"\xc3", 1, STACK),
                        ReferenceCode(STOP, b"\xc3", 1, STOP),
                        ReferenceCode(0x100001, b"\xc3", 1, 0x100001),
                        ReferenceCode(0x100000, b"", 0, 0x100000)):
            with self.assertRaises(ValueError):
                execute(invalid, 0, 0)


def measure(output):
    """Bounded strategy measurements; no whole-ISA throughput extrapolation."""
    code = specimen("48 8b 44 24 f8 48 89 4c 24 f8 48 89 d3 49 01 ca c3")
    inputs = [(a, (a * 17) ^ 0x5a5a) for a in range(1, 97)]
    expected = [asdict(execute(code, *pair)) for pair in inputs]
    samples = []
    for strategy in ("fresh-per-input", "fresh-per-batch-four-register-reset", "context-and-stack-reset",
                     "explicit-gpr-flags-stack-reset"):
        for repetition in range(3):
            start = time.perf_counter()
            setup = reset = execution = observation = 0.0
            actual = []
            vm = None
            for a, b in inputs:
                before = time.perf_counter()
                if vm is None or strategy == "fresh-per-input":
                    vm = direct_setup(code)
                    if strategy in ("context-and-stack-reset", "explicit-gpr-flags-stack-reset"):
                        stack_bytes = bytes(vm.mem_read(STACK, PAGE))
                    if strategy == "context-and-stack-reset":
                        context = vm.context_save()
                setup += time.perf_counter() - before
                before = time.perf_counter()
                if strategy == "context-and-stack-reset":
                    vm.context_restore(context)
                    vm.mem_write(STACK, stack_bytes)
                elif strategy == "explicit-gpr-flags-stack-reset":
                    for name in GPRS:
                        vm.reg_write(getattr(x86, "UC_X86_REG_" + name), INITIAL_GPR)
                    vm.reg_write(x86.UC_X86_REG_RIP, code.entry)
                    vm.reg_write(x86.UC_X86_REG_EFLAGS, 2)
                    vm.mem_write(STACK, stack_bytes)
                vm.reg_write(x86.UC_X86_REG_RSP, INITIAL_RSP)
                vm.reg_write(x86.UC_X86_REG_RCX, a)
                vm.reg_write(x86.UC_X86_REG_RDX, b)
                vm.reg_write(x86.UC_X86_REG_RAX, INITIAL_GPR)
                reset += time.perf_counter() - before
                before = time.perf_counter()
                vm.emu_start(code.entry, STOP, timeout=1000000, count=100)
                execution += time.perf_counter() - before
                before = time.perf_counter()
                actual.append(direct_observe(vm))
                observation += time.perf_counter() - before
            elapsed = time.perf_counter() - start
            mismatches = sum(got != want for got, want in zip(actual, expected))
            if mismatches != (95 if strategy == "fresh-per-batch-four-register-reset" else 0):
                raise AssertionError((strategy, "unexpected strategy observations", mismatches))
            samples.append(dict(strategy=strategy, repetition=repetition + 1, inputs=len(inputs),
                                setup_seconds=setup, reset_seconds=reset, execution_seconds=execution,
                                observation_seconds=observation, total_seconds=elapsed, mismatches=mismatches))
    creation = []
    for _ in range(3):
        elapsed = 0.0
        for _ in inputs:
            start = time.perf_counter()
            vm = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_64)
            elapsed += time.perf_counter() - start
            del vm
        creation.append(dict(inputs=len(inputs), creation_seconds=elapsed))
    selected = []
    for _ in range(3):
        start = time.perf_counter()
        actual = [asdict(execute(code, *pair)) for pair in inputs]
        comparison_start = time.perf_counter()
        if actual != expected:
            raise AssertionError("selected ordinary helper differs from isolated observations")
        end = time.perf_counter()
        selected.append(dict(total_seconds=end - start, comparison_seconds=end - comparison_start))
    root = Path(__file__).resolve().parents[2]
    identity = {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in (Path(__file__), Path(__file__).with_name("unicorn_reference.py"))}
    report = {
        "schema": "forge-cpu3c-reference-reset-measurements-v1",
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "baseline_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
        "sources_sha256": identity, "python": platform.python_version(), "host": platform.platform(),
        "unicorn_package_version": uc.__version__, "unicorn_core_version": list(uc.uc_version()),
        "cpu_model_policy": "Unicorn 2.1.4 x86-64 default; no explicit CPU model override",
        "specimen_hex": code.contents.hex(), "inputs": inputs, "samples": samples,
        "emulator_creation_samples": creation,
        "selected_helper_samples": selected,
        "selected_helper_median_seconds": statistics.median(row["total_seconds"] for row in selected),
        "limits": "100 instructions and 1000000 microseconds per input",
        "interpretation": "Local reset control, not native target qualification or whole-ISA throughput.",
    }
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"measurements": str(output), "storage_bytes": output.stat().st_size,
                      "selected_helper_median_seconds": report["selected_helper_median_seconds"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measure-output", type=Path)
    args, remaining = parser.parse_known_args()
    result = unittest.main(argv=[sys.argv[0], *remaining], exit=False).result
    if not result.wasSuccessful():
        sys.exit(1)
    if args.measure_output:
        measure(args.measure_output)
