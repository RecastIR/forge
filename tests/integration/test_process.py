"""Run the single compiled process artifact against fresh, simultaneously registered instances."""
from contextlib import contextmanager
from pathlib import Path
import hashlib
import json
import os
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

from native_inputs import FixtureMetadata, verified_variants
from execution_observation import native_returns, scenario_contract, validate_trace

from pe_layout import Layout
import memory_events
import process_execution
import process_inventory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "differential/reference"))
from amsg_exit import expected_fatal_message

arguments = sys.argv[1:]
GROUP = None
if arguments and arguments[0].startswith("--group"):
    if arguments[0] not in ("--group=process", "--group=managed"):
        sys.exit("unknown guest process group")
    GROUP = arguments.pop(0).split("=")[1]
if any(arg.startswith("--group") for arg in arguments):
    sys.exit("unexpected guest process selector")
FORGE, FIXTURES, OPT, LLC, LIFT, DRIVER, ADAPTERS, RUNTIME, *LINKER = arguments
STACK_END = 0x70001000
ENTRY_RSP = STACK_END - 40
READ, WRITE = 1, 2
OVERFLOW, UNMAPPED, PERMISSION, STACK = 1, 2, 3, 4
R6008 = expected_fatal_message(8)
METADATA = FixtureMetadata(FIXTURES, FORGE)
EXECUTION_FAULT, GUEST_FAULT, MEMORY_FAULT = 2, 9, 1
FRESH = (0, 0)
CONCRETE = 0xffffffffffffffff
RETURN_SLOT = (0x4652474552455401, 0xfefefefefefefefe)
PATTERN = 0x123456789abcdef0
# Fault/effect observation: one call before generated initialization records the entry view.
ENTRY = memory_events.ENTRY
OBSERVED_CALLS = ("call void @probe_scalar_boundary(", "call ptr @probe_resolve_scalar(",
                  "call void @probe_process_view(")


def run(*args):
    return subprocess.check_output(args, text=True, timeout=30)


def memory(address, access, reason):
    return f"memory {address} {access} {reason}"


def stack(below=FRESH, home1=FRESH, home2=FRESH):
    """Qwords at ENTRY_RSP-8, the outer return slot and the first two home slots."""
    slots = (below, RETURN_SLOT, home1, home2)
    return "stack " + " ".join(f"{value:x}/{marks:x}" for value, marks in slots)


def progress(rcx, rdi, df):
    return f" rcx {rcx} rdi {rdi} df {df}"


def edge(producer, request, fault, window):
    """Producer arguments, its published result and memory at the checked failure edge."""
    address, access, reason = fault
    result = f"result {EXECUTION_FAULT} {GUEST_FAULT} 0 {MEMORY_FAULT} {address} {access} {reason}"
    return f"edge {producer} {' '.join(map(str, request))} {result} {window} "


def retired(window):
    """Retained storage after the run left its invocation and before close."""
    return f"retired invocation 0 routing 0 stacks 0 {window} "


def file_digest(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def retain(evidence, name, data):
    """Retain exact bytes independently of CTest's diagnostic output limit."""
    if isinstance(data, str):
        data = data.encode()
    (evidence["folder"] / name).write_bytes(data)
    identity = dict(path=name, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
    evidence["files"][name] = identity
    return identity


def retirement_evidence():
    """Bind this test's products to the actual checkout and configured native build."""
    binary = Path(FORGE).resolve()
    build = next((folder for folder in (binary.parent, binary.parent.parent)
                  if (folder / "CMakeCache.txt").is_file()), None)
    if build is None:
        raise ValueError("native retirement evidence requires its actual CMake build")
    cache = {}
    for line in (build / "CMakeCache.txt").read_text().splitlines():
        if line and not line.startswith(("//", "#")) and "=" in line:
            key, value = line.split("=", 1)
            cache[key.split(":", 1)[0]] = value
    configuration = (binary.parent.name if cache.get("CMAKE_CONFIGURATION_TYPES")
                     else cache.get("CMAKE_BUILD_TYPE"))
    if configuration not in ("Debug", "Release", "RelWithDebInfo", "MinSizeRel"):
        raise ValueError("unidentified native build configuration")
    root = Path(__file__).resolve().parents[2]
    if not cache.get("CMAKE_HOME_DIRECTORY") or Path(cache["CMAKE_HOME_DIRECTORY"]).resolve() != root:
        raise ValueError("native retirement build belongs to a different source checkout")
    event_file = os.environ.get("GITHUB_EVENT_PATH")
    event = json.loads(Path(event_file).read_text()) if event_file else {}
    sources = ("tests/integration/test_process.py", "tests/integration/execution_observation.py",
               "tests/support/process.cpp", "tests/support/abi_services.h",
               "tests/fixtures/executable-execution-retirement.s", "tests/fixtures/generate.py",
               *process_inventory.SOURCES)
    producer = dict(
        schema="forge.execution-retirement-producer.v3",
        revision=run("git", "-C", root, "rev-parse", "HEAD").strip(),
        tree=run("git", "-C", root, "rev-parse", "HEAD^{tree}").strip(),
        dirty=bool(run("git", "-C", root, "status", "--porcelain", "--untracked-files=no").strip()),
        reviewed_head=event.get("pull_request", {}).get("head", {}).get("sha"),
        run_id=os.environ.get("GITHUB_RUN_ID"), run_attempt=os.environ.get("GITHUB_RUN_ATTEMPT"),
        test_run_id=os.environ.get("FORGE_TEST_RUN_ID"), job=os.environ.get("GITHUB_JOB"),
        host=dict(system=platform.system(), machine=platform.machine(), release=platform.release()),
        configuration=configuration, preset=cache.get("FORGE_PRESET"),
        sanitizers_cache_value=cache.get("FORGE_ENABLE_SANITIZERS", "OFF"),
        sanitizers_requested=cache.get("FORGE_ENABLE_SANITIZERS", "OFF").upper() in ("ON", "TRUE", "YES", "Y", "1"),
        generated_objects_sanitized=False, cmake_cache_sha256=file_digest(build / "CMakeCache.txt"),
        sources_sha256={name: file_digest(root / name) for name in sources},
        products_sha256={name: file_digest(path) for name, path in
                        (("forge", FORGE), ("lift_contract", LIFT), ("harness", DRIVER),
                         ("adapters", ADAPTERS), ("runtime", RUNTIME), ("opt", OPT), ("llc", LLC))},
        linker=list(LINKER))
    host = Path(os.environ.get("RUNNER_TEMP", str(build))) / "forge-host.json"
    if host.is_file():
        producer["host_inventory"] = json.loads(host.read_text())
        producer["host_inventory_sha256"] = file_digest(host)
    parent = build / "exec-retirement"
    parent.mkdir(exist_ok=True)
    evidence = dict(folder=Path(tempfile.mkdtemp(prefix="run-", dir=parent)), files={}, records=[])
    evidence["producer"] = retain(evidence, "producer.json", json.dumps(producer, sort_keys=True, indent=2) + "\n")
    evidence["configuration"] = configuration
    return evidence


class ProcessExecution(unittest.TestCase):
    observer = None

    @contextmanager
    def subTest(self, **kwargs):
        if self.observer:
            params = {k: process_execution.normalize(v) for k, v in kwargs.items()}
            self.observer.subtests.append(params)
            self.observer.progress("enter", len(self.observer.subtests), params)
        with super().subTest(**kwargs):
            yield
        if self.observer:
            self.observer.progress("leave", params)

    def test_native_fault_retirement(self):
        pe = Path(FIXTURES) / "executable-execution-retirement.exe"
        pe_bytes, module = METADATA.read(pe)
        evidence = retirement_evidence()
        retain(evidence, "fixture.exe", pe_bytes)
        retain(evidence, "fixture.json", json.dumps(module, sort_keys=True, indent=2) + "\n")
        self.addCleanup(self.finish_retirement_evidence, evidence)
        base = int(module["image_base_va"], 16)
        exports = {n: int(e["rva"], 16) for e in module["exports"] for n in e["names"]}
        payload, effects = (base + exports[name] for name in ("payload", "effects"))
        success = [1, 0, 42, 0, 0, 0, 0]
        committed, completed = [0xa1, 0xb1, 0xc1, 0, 0, 0, 0, 0], [0xa1, 0xb1, 0xc1, 0xa2, 0xb2, 0xc2, 0, 0]

        def fault(address=1, access=READ, reason=UNMAPPED):
            return [EXECUTION_FAULT, GUEST_FAULT, 0, MEMORY_FAULT, address, access, reason]

        def case(address, result, sentinels, *, count=0, last_error=0, window=None, pending=None):
            return dict(address=address, count=count, result=result, effects=sentinels,
                        last_error=last_error, window=window, pending=pending)

        for root in ("direct", "before_call", "indirect", "runtime", "runtime_then_fault",
                     "callback", "repeat", "repeat_down", "exit_root"):
            with self.subTest(root=root):
                last_error = 81 if root.startswith("runtime") else 0
                fault_effects = [0xa1, 0, 0, 0, 0, 0, 0, 0] if root == "before_call" else committed
                normal_effects = completed[:]
                if root == "callback":
                    normal_effects[6] = 0xd1
                good = case(payload, success, normal_effects, last_error=last_error)
                bad = case(1, fault(), fault_effects, last_error=last_error)
                # Independent, pre-registered occurrences include consecutive faults and
                # alternating success/failure. No attempt resumes a terminal occurrence.
                cases = [bad, good, bad, bad, good]
                if root in ("direct", "indirect"):
                    cases += [case(ENTRY_RSP, fault(ENTRY_RSP, READ, STACK), committed),
                              case(ENTRY_RSP + 24, fault(ENTRY_RSP + 24, READ, STACK), committed), good]
                if root in ("repeat", "repeat_down"):
                    down = root == "repeat_down"
                    pending = [1 if down else 2, ENTRY_RSP, int(down)]
                    window = [list(FRESH if down else (PATTERN, CONCRETE)), list(RETURN_SLOT),
                              list((PATTERN, CONCRETE) if down else FRESH),
                              list((PATTERN, CONCRETE) if down else FRESH)]
                    bad = case(ENTRY_RSP + 16 if down else ENTRY_RSP - 8,
                               fault(ENTRY_RSP, WRITE, STACK), committed, count=3,
                               window=window, pending=pending)
                    # The zero-count control must not dereference its unmapped address.
                    good = case(1, success, completed)
                    cases = [bad, good, bad, bad, good]
                elif root == "exit_root":
                    cases = [case(0, [5, 0, 57, 0, 0, 0, 0], committed)] * 3
                self.exercise_retirement(pe, pe_bytes, module, exports, effects, cases, root, evidence)

        expected = {(root, variant, traced)
                    for root in ("direct", "before_call", "indirect", "runtime", "runtime_then_fault",
                                 "callback", "repeat", "repeat_down", "exit_root")
                    for variant in ("retirement.ll", "retirement.o2.ll") for traced in (False, True)}
        self.assertEqual({(row["root"], row["variant"], row["traced"]) for row in evidence["records"]}, expected)
        self.assertEqual(len(evidence["records"]), 36)
        self.assertTrue(all(row.get("validated") and row.get("raw_instrumented_match")
                            for row in evidence["records"]))
        evidence["complete"] = True

    def finish_retirement_evidence(self, evidence):
        manifest = dict(schema="forge.execution-retirement-manifest.v3",
                        complete=evidence.get("complete", False), configuration=evidence["configuration"],
                        producer=evidence["producer"], records=[row["record_path"] for row in evidence["records"]],
                        files=sorted(evidence["files"].values(), key=lambda row: row["path"]))
        (evidence["folder"] / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
        print("EXEC_RETIREMENT_MANIFEST " + json.dumps(dict(
            path=str(evidence["folder"] / "manifest.json"), complete=manifest["complete"],
            records=len(manifest["records"]), sha256=file_digest(evidence["folder"] / "manifest.json")), sort_keys=True))

        if self.observer:
            self.observer.publication(evidence["folder"] / "manifest.json")

    @process_execution.batch
    def exercise_retirement(self, pe, pe_bytes, module, exports, effects, cases, root, evidence):
        base = int(module["image_base_va"], 16)
        rva = exports[root]
        expected_imports = {
            "runtime": [("kernel32.dll", "SetLastError"), ("kernel32.dll", "lstrlenA")],
            "runtime_then_fault": [("kernel32.dll", "SetLastError")],
            "callback": [("msvcrt.dll", "_initterm")],
            "exit_root": [("kernel32.dll", "ExitProcess")],
        }.get(root, [])
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "retirement.ll"
            source.write_text(run(LIFT, "--emit-process", pe, hex(rva), hex(base)))
            self.assertNotIn("llvm.trap", source.read_text())
            for variant in verified_variants(OPT, source):
                observed, bodies = native_returns(variant.read_text())
                contract = scenario_contract(root, exports, variant.read_text(), bodies,
                                             optimized=variant != source, image_base=base)
                prefix = f"{root}-{'optimized' if variant != source else 'baseline'}"
                selected = retain(evidence, prefix + ".selected.ll", variant.read_bytes())
                contract_identity = retain(evidence, prefix + ".contract.json",
                                           json.dumps(contract, sort_keys=True, indent=2) + "\n")
                traced_source = variant.with_suffix(".trace.ll")
                traced_source.write_text(observed)
                retain(evidence, prefix + ".observed.ll", traced_source.read_bytes())
                run(OPT, "-passes=verify", "-disable-output", traced_source)
                snapshots, paired = [], []
                for traced, native_source in ((False, variant), (True, traced_source)):
                    with self.subTest(root=root, variant=variant.name, traced=traced):
                        obj, exe = native_source.with_suffix(".o"), native_source.with_suffix(".exe")
                        run(LLC, "-filetype=obj", native_source, "-o", obj)
                        run(*LINKER, DRIVER, ADAPTERS, obj, RUNTIME, "-o", exe)
                        args = [str(value) for case in cases for value in (case["address"], case["count"])]
                        record_name = prefix + ("-traced" if traced else "-raw")
                        record = dict(
                            schema="forge.execution-retirement.v3", root=root, variant=variant.name,
                            traced=traced, producer_sha256=evidence["producer"]["sha256"],
                            configuration=evidence["configuration"], record_path=record_name + ".record.json",
                            pe_sha256=hashlib.sha256(pe_bytes).hexdigest(), selected_ir=selected,
                            ir_sha256=file_digest(native_source), object_sha256=file_digest(obj),
                            executable_sha256=file_digest(exe), contract_identity=contract_identity,
                            inputs=cases, bodies=bodies, contract=contract, validated=False,
                            raw_instrumented_match=False, native_returncode=None)
                        evidence["records"].append(record)
                        paired.append(record)
                        command = [str(exe), f"retirement:{effects}", *args]
                        try:
                            completed = subprocess.run(command, capture_output=True, timeout=30, check=False)
                        except subprocess.TimeoutExpired as error:
                            record["stdout"] = retain(evidence, record_name + ".stdout", error.stdout or b"")
                            record["stderr"] = retain(evidence, record_name + ".stderr", error.stderr or b"")
                            record["native_timeout"] = True
                            retain(evidence, record["record_path"], json.dumps(record, sort_keys=True) + "\n")
                            raise
                        record["native_returncode"] = completed.returncode
                        record["stdout"] = retain(evidence, record_name + ".stdout", completed.stdout)
                        record["stderr"] = retain(evidence, record_name + ".stderr", completed.stderr)
                        retain(evidence, record["record_path"], json.dumps(record, sort_keys=True) + "\n")
                        self.assertEqual(completed.returncode, 0, completed.stderr.decode(errors="replace"))
                        self.assertEqual(completed.stderr, b"", "unexpected native or sanitizer diagnostic")
                        lines = completed.stdout.decode().splitlines()
                        self.assertEqual(lines[0], f"entry {base} {rva} {int(module['entry_point_rva'], 16)}")
                        imports = [tuple(line.split()[1:]) for line in lines[1:] if line.startswith("import ")]
                        self.assertCountEqual([(dll.lower(), name) for dll, name in imports], expected_imports)
                        events = [json.loads(line) for line in lines if line.startswith("{")]
                        record["events"] = events
                        retain(evidence, record["record_path"], json.dumps(record, sort_keys=True) + "\n")
                        other = [line for line in lines[1:] if not line.startswith(("{", "import "))]
                        expected_lines = ["return 42" if case["result"][0] == 1 else
                                          "exit 57" if case["result"][0] == 5 else
                                          memory(*case["result"][4:]) for case in cases]
                        self.assertEqual(other, expected_lines)
                        self.assertEqual(sorted({event["execution"] for event in events}),
                                         list(range(1, len(cases) + 1)))
                        self.assertEqual([event["execution"] for event in events],
                                         sorted(event["execution"] for event in events),
                                         "a later execution began before its predecessor retired")
                        final = []
                        tokens = set()
                        for execution, case in enumerate(cases, 1):
                            current = [event for event in events if event["execution"] == execution]
                            actual = validate_trace(current, bodies, case["result"], traced=traced,
                                                    contract=contract)
                            self.assertNotIn(actual["invocation"], tokens)
                            tokens.add(actual["invocation"])
                            self.assertEqual(actual["effects"], case["effects"])
                            self.assertEqual(actual["last_error"], case["last_error"])
                            if case["window"] is not None:
                                self.assertEqual(actual["stack"], case["window"])
                                self.assertEqual(actual["progress"], case["pending"])
                            snapshot = {key: actual[key] for key in
                                        ("result", "effects", "last_error", "stack", "active",
                                         "routing", "callback", "stacks")}
                            # Only the faulted REP boundary publishes this progress contract.
                            snapshot["progress"] = actual["progress"] if case["pending"] is not None else None
                            final.append(snapshot)
                        record.update(observations=final, validated=True)
                        snapshots.append(final)
                self.assertEqual(len(snapshots), 2, "both native variants must produce observations")
                self.assertEqual(snapshots[0], snapshots[1],
                                 "observer changed committed effects or terminal outcome")
                for record in paired:
                    record["raw_instrumented_match"] = True
                    retain(evidence, record["record_path"], json.dumps(record, sort_keys=True) + "\n")
                    # Complete bytes also live in the retained files; the existing
                    # JUnit validator independently rejects diagnostic truncation.
                    print("EXEC_RETIREMENT " + json.dumps(record, sort_keys=True, separators=(",", ":")))

    @process_execution.batch
    def exercise(self, image, entry, cases, *, base=None, imports=(), probe=False, fail_get=False,
                 observe=None, probe_app_type=False, section_mode=None, expected_stderr=None,
                 atomic_backing=False, recorder=None, record=None):
        pe = (Path(FIXTURES) / image).with_suffix(".exe")
        _, module = METADATA.read(pe)
        pe_entry = int(module["entry_point_rva"], 16)
        exports = {n: int(e["rva"], 16) for e in module.get("exports", []) for n in e["names"]}
        # A Windows reference fixture's header entry calls the program and then ExitProcess
        # (tests/fixtures/generate.py). These cases invoke the program entry repeatedly in one
        # process, so they start at the program itself.
        program = Layout(pe.read_bytes()).process_exit_entry() or pe_entry
        rva = program if entry is None else exports[entry]
        base = int(module["image_base_va"], 16) if base is None else base
        mode = section_mode or ("fail-get" if fail_get else f"observe-{observe}" if observe
                                else "atomic-backing" if atomic_backing else "run")
        if recorder:
            record.update(mode=mode, optimizer=list(memory_events.OPTIMIZER))
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "process.ll"
            if recorder:
                record.update(metadata=module, entry_rva=rva, image_base=base, pe_entry_rva=pe_entry)
                record["artifacts"]["fixture"] = recorder.artifact(pe, record["artifact_prefix"] + "/input.exe")
                ir = recorder.run(record["setup_commands"], "translation",
                                  [LIFT, "--emit-process", pe, hex(rva), hex(base)])
                original = Path(tmp) / "unobserved.ll"
                original.write_text(ir)
                record["artifacts"]["unobserved_ir"] = recorder.artifact(original, record["artifact_prefix"] + "/unobserved.ll")
            else:
                ir = run(LIFT, "--emit-process", pe, hex(rva), hex(base))
            self.assertNotIn("llvm.trap", ir)
            if probe:
                self.assertIn("call i32 @forge_rt_get_last_error(", ir)
                ir = ir.replace("@forge_rt_get_last_error(", "@probe_process_get(")
            if section_mode:
                self.assertIn("call i32 @forge_rt_get_last_error(", ir)
                ir = ir.replace("@forge_rt_get_last_error(", "@probe_section_checkpoint(")
            if probe_app_type:
                self.assertIn("call i32 @forge_rt_msvcrt_set_app_type(", ir)
                ir = ir.replace("@forge_rt_msvcrt_set_app_type(", "@probe_process_set_app_type(")
            if observe:
                # Failure producers report at the checked edge after publishing their results.
                self.assertIn("call void @forge_rt_report_scalar_boundary(", ir)
                self.assertIn("call ptr @forge_rt_resolve_process_scalar(", ir)
                self.assertEqual(ir.count(ENTRY), 1)
                ir = memory_events.observe_ir(ir)
            if atomic_backing:
                # The entry capture records each case's native target before any guest instruction.
                # Every resolution of the target, and any failure edge, is printed in order.
                self.assertIn("cmpxchg ptr", ir)
                self.assertIn("call ptr @forge_rt_resolve_process_scalar(", ir)
                self.assertEqual(ir.count(ENTRY), 1)
                ir = ir.replace("@forge_rt_resolve_process_scalar(", "@probe_resolve_scalar(")
                ir = ir.replace(ENTRY, ENTRY + "  call void @probe_process_view(ptr %0)\n")
                ir += "\ndeclare void @probe_process_view(ptr)\n"
            source.write_text(ir)
            if recorder:
                record["artifacts"]["baseline_ir"] = recorder.artifact(source, record["artifact_prefix"] + "/baseline.ll")
                variants = (source, source.with_suffix(".o2.ll"))
            else:
                variants = verified_variants(OPT, source)
            for variant_index, variant in enumerate(variants):
                variant_name = "baseline" if variant_index == 0 else "o2"
                current = record["variants"][variant_name] if recorder else None
                phase = "baseline-verification" if variant_name == "baseline" else "optimization"
                with self.subTest(image=image, entry=entry, mode=variant.name):
                    try:
                        if recorder:
                            if variant_name == "baseline":
                                recorder.run(current["commands"], "baseline-verification",
                                             [OPT, "-passes=verify", "-disable-output", source])
                            else:
                                recorder.run(current["commands"], "optimization",
                                             [OPT, *memory_events.OPTIMIZER, source, "-o", variant])
                                phase = "optimized-ir-publication"
                                record["artifacts"]["o2_ir"] = recorder.artifact(variant, record["artifact_prefix"] + "/o2.ll")
                        phase = "observer-verification"
                        if observe:
                            # Each variant must keep the observed failure edges and the entry capture.
                            optimized = variant.read_text()
                            for call in OBSERVED_CALLS:
                                self.assertIn(call, optimized)
                        obj, exe = variant.with_suffix(".o"), variant.with_suffix(".exe")
                        if recorder:
                            phase = "native-object"
                            recorder.run(current["commands"], "native-object", [LLC, "-filetype=obj", variant, "-o", obj])
                            phase = "object-publication"
                            current["artifacts"]["object"] = recorder.artifact(obj, record["artifact_prefix"] + "/" + variant_name + ".o")
                            phase = "native-link"
                            recorder.run(current["commands"], "native-link", [*LINKER, DRIVER, ADAPTERS, obj, RUNTIME, "-o", exe])
                            phase = "executable-publication"
                            current["artifacts"]["executable"] = recorder.artifact(exe, record["artifact_prefix"] + "/" + variant_name + ".exe")
                        else:
                            run(LLC, "-filetype=obj", variant, "-o", obj)
                            run(*LINKER, DRIVER, ADAPTERS, obj, RUNTIME, "-o", exe)
                        args = [str(v) for a, b, _ in cases for v in (a, b)]
                        command = [exe, mode, *args]
                        phase = "execution"
                        if expected_stderr is None:
                            if recorder:
                                output = recorder.run(current["commands"], "execution", command)
                                lines = output.splitlines()
                                current["actual_stdout"] = output
                                current["expected_stdout"] = (f"entry {base} {rva} {pe_entry}\n"
                                                              + "".join(f"import {dll} {name}\n" for dll, name in imports)
                                                              + "".join(answer + "\n" for _, _, answer in cases))
                                current["matches_expected"] = output == current["expected_stdout"]
                                recorder.save()
                                phase = "comparison"
                                self.assertEqual(output, current["expected_stdout"])
                                self.assertEqual(current["commands"][-1]["stderr"], "")
                            else:
                                lines = run(*command).splitlines()
                        else:
                            # A regular file exercises embedded CRT output under the host's signal policy.
                            with tempfile.TemporaryFile() as stderr:
                                lines = subprocess.check_output(command, text=True, stderr=stderr, timeout=30).splitlines()
                                stderr.seek(0)
                                self.assertEqual(stderr.read(), expected_stderr)
                        phase = "comparison"
                        self.assertEqual(lines[0], f"entry {base} {rva} {pe_entry}")
                        actual_imports = []
                        for line in lines[1:]:
                            if not line.startswith("import "):
                                break
                            _, dll, symbol = line.split()
                            actual_imports.append((dll.lower(), symbol))
                        self.assertCountEqual(actual_imports, imports)
                        self.assertEqual(lines[1 + len(imports):], [answer for _, _, answer in cases])
                    except Exception as error:
                        if recorder:
                            current["capture_error"] = {"type": type(error).__name__, "reason": str(error), "stage": phase}
                            recorder.save()
                        raise

    def test_memory_event_qualification(self):
        """Retain the bounded matrix through the existing native process owner."""
        if not os.environ.get("FORGE_MEMORY_EVENT_EVIDENCE"):
            self.skipTest("CPU.3e retained capture not requested")
        recorder = memory_events.Recorder(
            os.environ["FORGE_MEMORY_EVENT_EVIDENCE"],
            {"forge": FORGE, "lift_contract": LIFT, "opt": OPT, "llc": LLC,
             "process_harness": DRIVER, "abi_harness": ADAPTERS, "runtime": RUNTIME},
            os.environ.get("FORGE_MEMORY_EVENT_CONFIGURATION", ""))
        try:
            # The reference producer reads the linked fixtures itself and executes before
            # any target inspect/translation. Failure cannot be filled from Forge output.
            from memory_event_reference import SCHEMA as reference_schema, capture, validate_capture

            def save_reference(reference):
                recorder.data["reference"] = reference
                recorder.save()

            try:
                save_reference(capture(Path(FIXTURES), Path(OPT).resolve().with_name("llvm-readobj"),
                                       checkpoint=save_reference,
                                       **({"progress": self.observer.reference} if self.observer else {})))
            except Exception as error:
                # Preserve the last completed checkpoint when an unexpected producer
                # error escapes. It cannot establish reference success or erase targets.
                reference = recorder.data.setdefault("reference", {})
                reference["capture_error"] = {"type": type(error).__name__, "reason": str(error)}
                recorder.save()
            with self.subTest(memory_reference="independent"):
                reference = recorder.data["reference"]
                self.assertNotIn("capture_error", reference)
                validated = validate_capture(reference, required_schema=reference_schema)
                self.assertEqual(validated["status"], "passed")
                self.assertTrue(validated["qualification_eligible"])
            recorder.data["linker_argv"] = list(LINKER)
            recorder.data["tools"]["linker"] = {"path": shutil.which(LINKER[0]),
                                                **memory_events.file_identity(shutil.which(LINKER[0]))}
            for name in ("opt", "llc"):
                recorder.data["tools"][name]["version"] = recorder.run(
                    recorder.data["setup_commands"], name + "-version", [recorder.data["tools"][name]["path"], "--version"])
            recorder.data["tools"]["linker"]["version"] = recorder.run(
                recorder.data["setup_commands"], "linker-version", [*LINKER, "--version"])
            metadata = recorder.data["metadata"]
            for name in ("image", "stack"):
                path = Path(FIXTURES) / (name + ".exe")
                output = recorder.run(recorder.data["setup_commands"], "fixture-inspection", [FORGE, "inspect", path, "--format", "json"])
                metadata[name] = json.loads(output)["modules"][0]
                recorder.data["inputs"][name] = recorder.artifact(path, "inputs/" + name + ".exe")
            recorder.save()
            with tempfile.TemporaryDirectory() as directory:
                for family in memory_events.FAMILIES:
                    for selected in memory_events.case_groups(family, metadata):
                        with self.subTest(memory_family=family, memory_group=selected["id"]):
                            record = recorder.begin(family, selected)
                            image = selected["image"]
                            if selected["transform"]:
                                self.assertEqual(selected["transform"], "abut_writable_literal_to_mutable")
                                data = bytearray((Path(FIXTURES) / "image.exe").read_bytes())
                                sections = {row["name"]: row for row in metadata["image"]["sections"]}
                                Layout(data).abut_writable_sections(int(sections[".literal"]["rva"], 16),
                                                                   int(sections[".mutable"]["rva"], 16))
                                image = Path(directory) / "adjacent.exe"
                                image.write_bytes(data)
                            cases = [(item["inputs"][0], item["inputs"][1], item["expected"]) for item in selected["cases"]]
                            try:
                                self.exercise(image, selected["entry"], cases, observe=selected["observe"], recorder=recorder, record=record)
                            except Exception as error:
                                record["capture_error"] = {"type": type(error).__name__, "reason": str(error)}
                                recorder.save()
                                raise
        finally:
            recorder.finish()
            if self.observer:
                self.observer.publication(recorder.path)

    def test_critical_section_checkpoints(self):
        trace = "901:0 902:1 903:2 904:1 905:0 906:absent 907:0 908:1 909:0 910:absent return 42"
        imports = [("kernel32.dll", name) for name in
                   ("InitializeCriticalSection", "EnterCriticalSection", "LeaveCriticalSection",
                    "DeleteCriticalSection", "SetLastError", "GetLastError")]
        for base in (None, 0x180000000):
            self.exercise("critical-section", None, [(0, 0, trace), (0, 0, trace)], base=base,
                          imports=[*imports, ("msvcrt.dll", "_initterm")], section_mode="run")
        self.exercise("critical-section", None, [(0, 0, "901:0 902:1 unsupported critical-section contention")],
                      imports=[*imports, ("msvcrt.dll", "_initterm")], section_mode="section-contention")

    def test_app_type_argument(self):
        self.exercise("crt-app-type-argument", None,
                      [(0x100000001, 0x1fffffff9, "app_type 1 app_type -7 exit 255"),
                       (0x180000000, 0x200000002, "app_type -2147483648 app_type 2 exit 255")],
                      imports=[("msvcrt.dll", "__set_app_type"), ("msvcrt.dll", "_amsg_exit")],
                      probe_app_type=True, expected_stderr=R6008 * 2)

    def test_app_type_fatal_routes(self):
        # The standalone executable suite exercises the same PEs at the same RVA.
        for variant, result, stderr in (("conflict", "exit 255", R6008),
                                        ("gui", "unsupported CRT routing", b""),
                                        ("gui-unknown", "exit 255", b""),
                                        ("gui-newline", "exit 255", b"")):
            with self.subTest(variant=variant):
                self.exercise("crt-app-type-fatal-" + variant, None, [(0, 0, result)],
                              imports=[("msvcrt.dll", "__set_app_type"), ("msvcrt.dll", "_amsg_exit")],
                              expected_stderr=stderr)

    def test_header_entry(self):
        self.exercise("add", None, [(23, 47, "return 70"), (0, 0, "return 0"),
                                    (-1, 0, f"return {2**64-1}")])
        pe = Path(FIXTURES) / "add.exe"
        _, module = METADATA.read(pe)
        # Even an addition with no stack operations reserves the whole PE in managed mode.
        invalid = subprocess.run([LIFT, "--emit-process", pe, module["entry_point_rva"], "0x70000000"],
                                 capture_output=True, text=True, timeout=10)
        self.assertEqual((invalid.returncode, invalid.stdout), (1, ""))
        self.assertIn("overlaps the guest stack", invalid.stderr)

    def test_writable_code_is_not_emitted(self):
        # MEM.G10: a process artifact never embeds compiled code for writable executable bytes.
        pe = Path(FIXTURES) / "writable-code.exe"
        _, module = METADATA.read(pe)
        exports = {n: int(e["rva"], 16) for e in module["exports"] for n in e["names"]}
        base = module["image_base_va"]
        data = bytearray(pe.read_bytes())
        layout = Layout(data)
        flags = layout.section_header(exports["wc_callee"]) + 36
        struct.pack_into("<I", data, flags, layout.u32(flags) | 0x80000000)  # IMAGE_SCN_MEM_WRITE
        with tempfile.TemporaryDirectory() as tmp:
            writable = Path(tmp) / "writable-code.exe"
            writable.write_bytes(data)
            for root, message in (("call_callee", "function bytes are in writable executable section .wcode"),
                                  ("call_leaf", "inferred leaf requires immutable executable bytes"),
                                  ("wc_root", "function bytes are in writable executable section .wcode")):
                with self.subTest(root=root):
                    self.assertIn("define", run(LIFT, "--emit-process", pe, hex(exports[root]), base))
                    rejected = subprocess.run([LIFT, "--emit-process", writable, hex(exports[root]), base],
                                              capture_output=True, text=True, timeout=10)
                    self.assertEqual((rejected.returncode, rejected.stdout), (1, ""))
                    self.assertIn(message, rejected.stderr)

    def test_rebased_writable_alias(self):
        # Each run reads the same initial counter through a relocated PE pointer.
        self.exercise("image", "update_alias", [(3, 0, "return 4663"), (11, 0, "return 4671"),
                                                (0, 0, "return 4660")], base=0x10000000)

    def test_scalar_faults(self):
        pe = Path(FIXTURES) / "image.exe"
        _, module = METADATA.read(pe)
        literal = next(s for s in module["sections"] if s["name"] == ".literal")
        start = int(module["image_base_va"], 16) + int(literal["rva"], 16)
        end = start + literal["virtual_size"]
        self.exercise("image", "load32", [(start, 0, "return 2018915346"),
                                           (end-1, 0, memory(end, READ, UNMAPPED)),
                                           (1, 0, memory(1, READ, UNMAPPED)),
                                           (-1, 0, memory(2**64-1, READ, OVERFLOW))])
        self.exercise("image", "write32", [(start, 123, memory(start, WRITE, PERMISSION))])

    def test_scalar_stack_boundaries(self):
        # A fresh prefix is unreadable but writable right up to either boundary.
        for entry, access in (("load32", READ), ("write32", WRITE), ("update", READ | WRITE)):
            cases = []
            for boundary in (ENTRY_RSP, STACK_END):
                start = boundary - 1
                first_invalid = boundary if access == WRITE else start
                cases.append((start, 7, memory(first_invalid, access, STACK)))
            self.exercise("image", entry, cases)

        cases = []
        for boundary in (ENTRY_RSP, STACK_END):
            # One concrete byte, then an uninitialized byte before the boundary.
            cases.append((boundary - 2, 0, memory(boundary - 1, READ, STACK)))
            # With a valid one-byte prefix the first failure is the boundary itself.
            cases.append((boundary - 1, 0, memory(boundary, READ, STACK)))
            # The same opaque prefix is readable by a register copy but not by MOVZX.
            cases.append((boundary - 1, 1, memory(boundary, READ, STACK)))
            cases.append((boundary - 1, 2, memory(boundary - 1, READ, STACK)))
        self.exercise("stack", "scalar_boundary_prefix", cases)

    def test_store_then_faulting_load(self):
        # The home-slot store precedes the load; the sentinel stores the loaded value. A load
        # denied by access policy cannot be constructed: every mapped process row is readable.
        value = 0x211223344  # Distinct low bytes within the harness operand bound.
        stored = (value, CONCRETE)
        frame = stack(home1=stored)
        cases = [
            # A successful load lets the sentinel store reach retained storage.
            (ENTRY_RSP + 8, value, retired(stack(home1=stored, home2=stored)) + f"return {value}"),
            # The runtime resolver finds no mapping.
            (1, value, edge("resolve", (1, 8, READ, 0), (1, READ, UNMAPPED), frame)
             + retired(frame) + memory(1, READ, UNMAPPED)),
            # The generated boundary helper refuses the protected outer return slot.
            (ENTRY_RSP, value, edge("boundary", (ENTRY_RSP, 8, READ, 1), (ENTRY_RSP, READ, STACK), frame)
             + retired(frame) + memory(ENTRY_RSP, READ, STACK)),
            # The inline mark check refuses an uninitialized home slot without a runtime edge.
            (ENTRY_RSP + 24, value, retired(frame) + memory(ENTRY_RSP + 24, READ, STACK)),
        ]
        self.exercise("stack", "store_then_load", cases, observe="store")

    def test_repeated_store_partial_fault(self):
        # Completed iterations keep their qwords; RDI and RCX name the pending iteration.
        pattern = (PATTERN, CONCRETE)
        for entry, start, window in (
                ("repeat_to_address", ENTRY_RSP - 8, stack(below=pattern) + progress(2, ENTRY_RSP, 0)),
                ("repeat_down_to_address", ENTRY_RSP + 16,
                 stack(home1=pattern, home2=pattern) + progress(1, ENTRY_RSP, 1))):
            fault = edge("boundary", (ENTRY_RSP, 8, WRITE, 1), (ENTRY_RSP, WRITE, STACK), window)
            line = fault + retired(window) + memory(ENTRY_RSP, WRITE, STACK)
            self.exercise("stack", entry, [(start, 3, line)], observe="repeat")

    def test_repeated_store_zero_count(self):
        # A zero count performs no access in either direction, even with an unmapped RDI.
        for entry in ("repeat_to_address", "repeat_down_to_address"):
            self.exercise("stack", entry, [(1, 0, f"return {PATTERN}")])

    def test_atomic_access_contract(self):
        pe = Path(FIXTURES) / "stack.exe"
        _, module = METADATA.read(pe)
        section = next(section for section in module["sections"] if section["name"] == ".rdata")
        address = int(module["image_base_va"], 16) + int(section["rva"], 16)
        self.exercise("stack", "atomic_readonly", [(address, 1, memory(address, READ | WRITE, PERMISSION))])
        self.exercise("stack", "atomic_unaligned", [(1, 2, "unsupported")])

    def test_atomic_backing_alignment(self):
        # The harness appends one writable template per case and views it in the final 256 bytes
        # of the image, outside every linked row, so the runtime resolver supplies each pointer.
        # Each case addresses its row's first qword, initialized to all ones. RAX is all ones, so
        # a supported LOCK CMPXCHG stores RDX and returns all ones. The generated check on
        # (native | guest) & 7 must reject either misalignment before any byte changes.
        pe = Path(FIXTURES) / "stack.exe"
        data, module = METADATA.read(pe)
        layout = Layout(data)
        size_of_image, = struct.unpack_from("<I", data, layout.opt + 56)
        window = int(module["image_base_va"], 16) + size_of_image - 0x100
        initial, stored = "ffffffffffffffff", 0x2a

        def case(guest, native, outcome):
            # The read and the read-write resolution both succeed, with no boundary report, so
            # only the generated alignment check can turn the result into unsupported.
            resolved = f"resolve {READ} {native} resolve {READ | WRITE} {native}"
            return f"guest {guest} native {native} before {initial} {resolved} {outcome}"

        supported = f"after {stored:x} return {CONCRETE}"
        unchanged = f"after {initial} unsupported"
        cases = [
            (window, stored, case(0, 0, supported)),
            (window + 0x10, stored, case(0, 4, unchanged)),
            (window + 0x24, stored, case(4, 0, unchanged)),
            (window + 0x34, stored, case(4, 4, unchanged)),
        ]
        self.exercise("stack", "atomic_readonly", cases, atomic_backing=True)

    def test_dynamic_memcpy(self):
        pe = Path(FIXTURES) / "crt-service-buffers.exe"
        _, module = METADATA.read(pe)
        base = int(module["image_base_va"], 16)
        sections = {s["name"]: base + int(s["rva"], 16) for s in module["sections"]}
        src, dst = sections[".payload"], sections[".sink"]
        self.exercise(pe, "copy_four", [(dst, src, f"return {dst}"),
                                        (dst + 1, dst, f"return {dst + 1}"),
                                        (dst, src + 10, memory(src + 12, READ, UNMAPPED)),
                                        (src, dst, memory(src, WRITE, PERMISSION)),
                                        (ENTRY_RSP - 2, src, memory(ENTRY_RSP, WRITE, STACK))],
                      imports=[("msvcrt.dll", "memcpy")])

    def test_scalar_crosses_image_intervals(self):
        source = Path(FIXTURES) / "image.exe"
        _, module = METADATA.read(source)
        sections = {s["name"]: s for s in module["sections"]}
        left = int(sections[".literal"]["rva"], 16)
        right = int(sections[".mutable"]["rva"], 16)
        boundary = int(module["image_base_va"], 16) + right
        gap = boundary + sections[".mutable"]["virtual_size"]
        data = bytearray(source.read_bytes())
        layout = Layout(data)
        left_header, right_header = layout.section_header(left), layout.section_header(right)
        read_only = layout.u32(left_header + 36)
        layout.abut_writable_sections(left, right)
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "adjacent.exe"
            image.write_bytes(data)
            for entry, access, left_value, right_value in (
                    ("load32", READ, 0, 0x1234), ("write32", WRITE, 7, 7),
                    ("update", READ | WRITE, 1, 0x1235)):
                self.exercise(image, entry, [(boundary - 4, 7, f"return {left_value}"),
                                             (boundary, 7, f"return {right_value}"),
                                             (boundary - 2, 7, "unsupported"),
                                             (gap - 2, 7, memory(gap, access, UNMAPPED))])

            # A write admitted in the first interval reaches a read-only second one.
            struct.pack_into("<I", data, right_header + 36, read_only)
            image.write_bytes(data)
            for entry, access in (("write32", WRITE), ("update", READ | WRITE)):
                self.exercise(image, entry, [(boundary - 2, 7, memory(boundary, access, PERMISSION))])

    def test_repeated_store_after_void_service(self):
        self.exercise("service-abi", "repeat_after_void",
                      [(0, 0, "return 17"), (0, 1, "guard 3")],
                      imports=[("kernel32.dll", "SetLastError")])

    def test_persistent_cursor_occurrences(self):
        for base in (0x140000000, 0x180000000):
            self.exercise("executable-cursor-call", "check", [(0, 0, "return 42")] * 2, base=base)

    def test_bounded_table_calls(self):
        self.exercise("executable-forward-call", None, [(0, 0, "return 42"), (0, 0, "return 42")],
                      base=0x10000000, imports=[("kernel32.dll", "SetLastError"), ("kernel32.dll", "GetLastError")])
        image = "executable-bounded-call"
        self.exercise(image, None, [(0, 0, "return 42"), (0, 0, "return 42")], base=0x10000000)

    def test_virtual_protect(self):
        self.exercise("executable-virtual-protect", None, [(0, 0, "return 42"), (0, 0, "return 42")],
                      base=0x10000000, imports=[("kernel32.dll", name) for name in
                                               ("GetLastError", "SetLastError", "VirtualProtect")])

    def test_tail_transfers(self):
        image = "executable-tail-jump"
        self.exercise(image, None, [(0, 0, "return 42"), (0, 0, "return 42")], base=0x10000000,
                      imports=[("kernel32.dll", "SetLastError"), ("kernel32.dll", "GetLastError")])
        self.exercise(image, "bad_register", [(0, 0, "guard 3")])
        self.exercise(image, "nested_clobber", [(0, 0, "guard 3")])
        self.exercise(image, "bad_stack", [(0, 0, "guard 2")])
        self.exercise(image, "pivot", [(0, 0, "guard 3")])
        self.exercise(image, "bad_memory", [(1, 0, memory(1, READ, UNMAPPED))])

    def test_import_tail_activation(self):
        getter = [("kernel32.dll", "GetLastError")]
        for name, fault in (("unbalanced", "guard 2"), ("clobber", "guard 3")):
            self.exercise("executable-import-tail", name, [(0, 0, fault)], imports=getter)
        self.exercise("executable-import-tail", "failed_adapter_caller", [(0, 0, "Gruntime 4")],
                      imports=getter, probe=True, fail_get=True)

    def test_return_slot_continuations(self):
        self.exercise("stack", "tail_nine", [(0, 0, "return 144")])
        self.exercise("recursive-continuation", None, [(1, 0, "return 72"), (0, 0, memory(ENTRY_RSP, READ, STACK))])

    def test_cmp16mi_read_boundaries(self):
        source = Path(FIXTURES) / "executable-cmp16mi.exe"
        _, module = METADATA.read(source)
        sections = {s["name"]: s for s in module["sections"]}
        left, right = (int(sections[name]["rva"], 16) for name in (".worda", ".wordb"))
        base = int(module["image_base_va"], 16)
        boundary = base + right
        end = boundary + sections[".wordb"]["virtual_size"]
        data = bytearray(source.read_bytes())
        Layout(data).abut_writable_sections(left, right)
        with tempfile.TemporaryDirectory() as tmp:
            pe = Path(tmp) / "adjacent.exe"
            pe.write_bytes(data)
            self.exercise(pe, "compare_at", [
                (boundary - 2, 0, "Greturn 1"), (boundary + 1, 0, "Greturn 2"),
                (end - 2, 0, "Greturn 1"), (boundary - 1, 0, "unsupported"),
                (end - 1, 0, memory(end, READ, UNMAPPED)),
                (ENTRY_RSP - 1, 0, memory(ENTRY_RSP, READ, STACK)),
            ], imports=[("kernel32.dll", "GetLastError")], probe=True)

    def test_stack_guard_and_service_failures(self):
        getter = [("kernel32.dll", "GetLastError")]
        self.exercise("checked-memory", "guard_then_service",
                      [(0, 17, "Greturn 0"), (8, 17, memory(ENTRY_RSP, WRITE, STACK))],
                      imports=getter, probe=True)
        self.exercise("checked-memory", "guard_then_service", [(0, 17, "Gruntime 4")],
                      imports=getter, probe=True, fail_get=True)
        self.exercise("stack", "call_misaligned", [(0, 0, "guard 3")])
        self.exercise("stack", "call_bad_teardown", [(0, 0, "guard 2")])

    def test_pointer_service_and_fault_order(self):
        imports = [("kernel32.dll", n) for n in ("SetLastError", "GetLastError", "lstrlenA")]
        cases = [(8, 0, "Greturn 6"), (4, 0, "Greturn 4"),
                 (9, 0, memory(ENTRY_RSP - 8 - 64 + 40, READ, STACK)), (5, 0, "Greturn 6")]
        self.exercise("lstrlen", "string_length", cases, imports=imports, probe=True)

    def test_generalized_service_abi(self):
        total = (23 + 3*29 - 5 + 7*13 - 11*17 + 13*0x7000000000000013) % 2**64
        self.exercise("service-abi", "six",
                      [(23, 29, f"Sreturn {total}"), (0, 29, memory(ENTRY_RSP - 56 + 40, READ, STACK))],
                      imports=[("forgeabi.dll", "Six")])
        imports = [("kernel32.dll", n) for n in ("SetLastError", "GetLastError")]
        imports.append(("forgeabi.dll", "WriteProbe"))
        self.exercise("service-abi", "write_call", [(0, 0, "WGreturn 201"), (1, 0, "WGreturn 410"),
                      (3, 0, memory(ENTRY_RSP, WRITE, STACK))], imports=imports, probe=True)


if __name__ == "__main__":
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        sys.exit(77)
    if GROUP:
        sys.exit(process_execution.execute(ProcessExecution, GROUP, Path(FORGE).parent))
    unittest.main(argv=[__file__], verbosity=2)
