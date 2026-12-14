"""Compare function-level native executions with validated Windows observations."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import platform
import re
import signal
import struct
import subprocess
import sys
import tempfile
import time

from build import direct_target
from caller_tables import CallerTables, ForwardCall
from comparison import describe, differences
from lift_diagnostics import ExecutableSection, SelectedFunction, caller_decoder, context_rva, parse_diagnostic
from manifests import FIXTURE_ID, SUITE, field, load_catalog, unique_keys

sys.path.insert(0, str(SUITE / "reference"))
from artifacts import directory, file_sha256, reference
from run import BINARIES, BUILD, REFERENCES, interrupt, sha256, snapshot, verified_export
import native
from invocation import context, producer, scope
from retirement import command_digest, validate_case
import workspace
from evidence import stage_inputs
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "cmake"))
from build_guard import reject_publication, reject_unowned

OUTPUT = BUILD / "differential/windows-x64"
DEFAULT_FORGE = BUILD / "dev/forge"
STAGES = ("reference_validation", "analysis", "lifting", "native_compilation",
          "native_execution", "comparison")
VARIANTS = ("baseline", "o2")
CANONICAL_IR = Path("generated/lifted.ll")
NATIVE_STAGES = STAGES[3:]
CONFIGS = ("debug", "release")
TARGET = "macos-arm64"


class Unsupported(ValueError):
    pass


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def write_json(path, data):
    with native.admission(path, diagnostic=True):
        pass
    stream = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            json.dump(data, stream, indent=2)
            stream.write("\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def case_definitions(catalog, path):
    cases = read_json(path)
    if not isinstance(cases, list):
        raise ValueError("differential cases must be a list")
    ids = {m.case["id"] for m in catalog}
    definitions = {}
    for case in cases:
        name = field(case, "fixture_id", str)
        if name not in ids:
            raise ValueError(f"unknown differential fixture {name!r}")
        configs = case.get("configs", list(CONFIGS))
        if (not isinstance(configs, list) or not configs or any(c not in CONFIGS for c in configs)
                or len(set(configs)) != len(configs)):
            raise ValueError(f"invalid differential configs for {name}")
        keys = set(case) - {"configs", "checked_memory"}
        if "checked_memory" in case and (type(case["checked_memory"]) is not bool or
                                          case.get("harness") not in ("runtime_pairs", "workspace")):
            raise ValueError(f"invalid checked-memory contract for {name}")
        if keys == {"fixture_id", "blocked_reason"}:
            if not field(case, "blocked_reason", str).strip():
                raise ValueError(f"empty blocking reason for {name}")
        elif (keys != {"fixture_id", "scope", "export", "signature", "harness"}
                or case.get("scope") != "function" or case.get("signature") != "i64(i64,i64)"
                or not re.fullmatch(r"[A-Za-z_]\w*", field(case, "export", str), flags=re.ASCII)
                or not re.fullmatch(r"[a-z][a-z0-9_]*", field(case, "harness", str))):
            raise ValueError(f"invalid differential function contract for {name}")
        for config in configs:
            if (name, config) in definitions:
                raise ValueError(f"duplicate differential fixture {name!r} for {config}")
            definitions[name, config] = case
    return definitions


def resolve_export(inspection, analysis, name):
    if (field(inspection, "schema_version", int) != 1 or field(analysis, "schema_version", int) != 1
            or inspection["inspection"] != {"status": "completed", "root_module": 0}):
        raise ValueError("unsupported or incomplete Forge analysis report")
    module = inspection["modules"][0]
    if module["machine"] != "AMD64" or module["image_kind"] not in ("dll", "exe"):
        raise ValueError("expected an inspected AMD64 executable image")
    exports = [entry for entry in module["exports"] if name in entry["names"]]
    if len(exports) != 1 or "forwarder" in exports[0]:
        raise ValueError(f"expected one local export named {name}, found {exports!r}")
    rva = int(exports[0]["rva"], 16)
    return resolve_function(module, analysis, rva, f"export {name}")


def executable_section(module, rva, end=None):
    """Require a unique executable mapping from inspected facts, never diagnostic prose."""
    matches = []
    for index, section in enumerate(field(module, "sections", list)):
        start = int(field(section, "rva", str), 16)
        extent = min(field(section, "virtual_size", int), field(section, "raw_size", int))
        permissions = field(section, "permissions", str)
        offset = field(section, "file_offset", int)
        if not re.fullmatch(r"[r-][w-][x-]", permissions) or min(start, extent, offset) < 0:
            raise ValueError("invalid inspected executable section")
        if start <= rva < start + extent and (end is None or end <= start + extent) and permissions[2] == "x":
            matches.append(ExecutableSection(index, section.get("name", ""), start, start + extent,
                                             offset, permissions, section.get("discardable", False)))
    if len(matches) != 1:
        raise ValueError("function range requires one executable file-backed section")
    return matches[0]


def relocation_overlap(module, rva, end):
    # Relocations can start before the selected extent and still touch it.
    def overlaps(reloc):
        address = int(field(reloc, "rva", str), 16)
        width = {0: 0, 1: 2, 2: 2, 3: 4, 4: 2}.get(field(reloc, "type", int), 8)
        return width > 0 and address < end and address + width > rva

    return any(overlaps(reloc) for block in field(module, "relocations", list)
               for reloc in field(block, "entries", list))


def resolve_function(module, analysis, rva, description):
    rows = [row for row in analysis["functions"] if int(row["start_rva"], 16) == rva]
    if not rows:
        raise ValueError(f"{description} at {rva:#x} has no discovered function range")
    if len(rows) != 1 or "overlap_diagnostic" in rows[0]:
        raise ValueError(f"ambiguous or invalid function range for {description} at {rva:#x}")
    if (rows[0]["liftable"] is not True or rows[0]["status"] != "valid"
            or rows[0].get("chained_fragment") or "unwind_version" in rows[0]):
        raise ValueError(f"{description} at {rva:#x} is ineligible for lifting: {rows[0]}")
    end = int(field(rows[0], "end_rva", str), 16)
    if not 0 <= rva < end <= 0xffffffff:
        raise ValueError("invalid discovered function extent")
    section = executable_section(module, rva, end)
    return SelectedFunction(rva, end, section.file_offset + rva - section.start, module["image_kind"],
                            relocation_overlap(module, rva, end),
                            writable_code=section.permissions[1] == "w", section=section)


def verified_call_target(image, module, caller, site, forge, *, require_continuation,
                         reported_range=None, expected_target=None, allow_tail=False, with_kind=False):
    base = int(field(module, "image_base_va", str), 16)
    begin, end = base + caller.start, base + caller.end
    try:
        decode = caller_decoder(image, begin, end)
        tables = CallerTables(image, base, caller, decode)
        with image.open("rb") as source:
            def encoding(first, last):
                source.seek(caller.file_offset + first - begin)
                return source.read(last - first)

            graph = tables.reachable(encoding, tail_site=base + site if allow_tail else None)

            unguarded = base + site if reported_range is not None and not require_continuation else None
            registers = tables.register_targets(graph, encoding, unguarded_site=unguarded)
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError(f"cannot disassemble the leaf caller: {error}") from error

    address = base + site
    if address in graph:
        text, continuation = decode(address)
        opcode, _, operands = text.partition(" ")
        if opcode == "call" and (not require_continuation or continuation < end):
            dest = registers.get(address, direct_target(operands))
            if isinstance(dest, ForwardCall):
                if reported_range is not None and (dest.first, dest.last, dest.load) != reported_range:
                    raise ValueError("forward range or load disagrees with the caller instructions")
                if expected_target is None:
                    if reported_range is None:
                        raise ValueError("forward register call requires a site-specific target")
                    # Check the caller even when the diagnostic describes a malformed range.
                    table_target = ()
                else:
                    table_target = (dest.first, dest.last, expected_target)
                tables.validate(graph, forge, register_calls=True, forward_target=table_target)
                return (expected_target, "bounded_table") if with_kind else expected_target
            if reported_range is not None:
                raise ValueError("reported pointer range requires a forward register call")
            if dest is not None:
                tables.validate(graph, forge, register_calls=bool(registers))
                kind = "guarded_cell" if address in tables.cell_calls else "lea_register" if address in registers else "direct"
                return (dest - base, kind) if with_kind else dest - base
        if allow_tail and opcode == "jmp" and address in tables.tail_targets:
            tables.validate(graph, forge, register_calls=True)
            dest = tables.tail_targets[address] - base
            return (dest, "tail") if with_kind else dest
    raise ValueError("callee disagrees with reachable direct CALL or register call evidence")


def resolve_leaf_window(module, analysis, image, rva, caller_rva, site, forge=DEFAULT_FORGE):
    caller = resolve_function(module, analysis, caller_rva, "leaf caller")
    if caller.entry_restriction() or not caller.start <= site < caller.end:
        raise ValueError("leaf call site outside eligible caller")
    target = verified_call_target(image, module, caller, site, forge, require_continuation=True,
                                  expected_target=rva)
    if rva != target:
        raise ValueError("callee disagrees with reachable direct CALL or register call evidence")

    if any(int(row["start_rva"], 16) == rva for row in analysis["functions"]):
        return resolve_function(module, analysis, rva, "callee")

    return inferred_window(module, analysis, rva)


def inferred_window(module, analysis, rva):
    # Bound a reported location independently. No gap becomes an analysis function.
    if not 0 <= rva < 0xffffffff:
        raise ValueError("inferred callee has no bounded RVA window")
    limit = min(0xffffffff, rva + 65536)
    for record in analysis["functions"]:
        begin, end = (int(record[key], 16) for key in ("start_rva", "end_rva"))
        if begin == rva or begin <= rva < end:
            raise ValueError("inferred callee conflicts with an observed record")
        if begin > rva:
            limit = min(limit, begin)
    section = executable_section(module, rva)
    end = min(section.end, limit)
    return SelectedFunction(rva, end, section.file_offset + rva - section.start,
                            module["image_kind"], relocation_overlap(module, rva, end), recorded=False,
                            writable_code=section.permissions[1] == "w", section=section)


def analyze(forge, image, symbol, work):
    inspect_path, analysis_path = work / "inspect.json", work / "analysis.json"
    inputs = dict(pe=file_sha256(image))
    with scope(operation="inspect", inputs=inputs):
        native.command([forge, "inspect", image, "--format", "json"], work / "inspect.log", inspect_path)
    with scope(operation="analyze", inputs=inputs):
        native.command([forge, "analyze", image, "--functions", "--format", "json"],
                       work / "analysis.log", analysis_path)
    return resolve_export(read_json(inspect_path), read_json(analysis_path), symbol)


def lift(forge, image, case, selected, ir):
    if os.path.lexists(ir):
        raise ValueError(f"lift needs a fresh output path: {ir}")
    work = ir.parent.parent
    log, stdout = work / "lifting.log", work / "lifting.stdout"
    args = [forge, "lift", image, "--rva", hex(selected.start), "--signature", case["signature"],
            "--output", ir, "--diagnostics-format", "json"]
    if case.get("harness") in ("runtime_pairs", "workspace"):
        args.append("--checked-memory" if case.get("checked_memory", False) else "--runtime")
    with stdout.open("wb") as output, log.open("wb") as errors:
        with scope(operation="lift", inputs=dict(pe=file_sha256(image))):
            status = native.command_status(args, output, errors)

    if stdout.stat().st_size:
        raise ValueError(f"forge lift exited {status} with unexpected stdout ({stdout.name})")
    if status == 0:
        if log.stat().st_size:
            raise ValueError(f"forge lift exited 0 with unexpected diagnostics ({log.name})")
        if ir.is_symlink() or not ir.is_file() or not ir.stat().st_size:
            raise ValueError(f"forge lift exited 0 without producing IR: {ir}")
        return
    if status != 1 or os.path.lexists(ir):
        raise ValueError(f"unexpected forge lift status {status} or output after failure ({log.name})")
    try:
        diagnostic = parse_lift_failure(log.read_bytes(), image, selected, ir, forge)
    except ValueError as error:
        raise ValueError(f"invalid forge lift diagnostic ({log.name}): {error}") from error
    detail = f"{diagnostic['stage']}/{diagnostic['code']}: {diagnostic['message']} ({log.name})"
    if diagnostic["category"] == "unsupported" and diagnostic["stage"] != "target":
        raise Unsupported(detail)
    raise ValueError(detail)


def parse_lift_failure(raw, image, selected, ir, forge):
    work = ir.parent.parent

    def resolve_callee(rva, caller=None, site=None):
        module = read_json(work / "inspect.json")["modules"][0]
        analysis = read_json(work / "analysis.json")
        if caller is not None:
            return resolve_leaf_window(module, analysis, image, rva, caller, site, forge)
        return resolve_function(module, analysis, rva, "callee")

    def register_target(owner, site, **evidence):
        module = read_json(work / "inspect.json")["modules"][0]
        if owner.entry_restriction():
            raise ValueError("transfer requires an independently eligible caller")
        return verified_call_target(image, module, owner, site, forge, require_continuation=False,
                                    allow_tail=True, **evidence)

    return parse_diagnostic(raw, image, selected, ir, resolve_callee, register_target, forge=forge)


def validate_writable_target_failure(raw, image, selected, ir, forge, *, target_rva, target_kind):
    """Qualify a writable-target rejection using an independently specified obligation.

    Ordinary unsupported-control-flow validation does not certify this reason. A
    focused control supplies the intended target and recovery class, then this
    observer establishes the transfer, mapping and path-specific precedence from
    the inspected image, disassembly and source bytes. No message is interpreted.
    """
    diagnostic = parse_lift_failure(raw, image, selected, ir, forge)
    context = diagnostic["context"]
    required = {"instruction_rva", "opcode", "bytes", "branch_target"}
    if not required <= context.keys() or field(context, "branch_target", int) != target_rva:
        raise ValueError("writable-target rejection lacks its actual target and transfer evidence")
    work = ir.parent.parent
    module = read_json(work / "inspect.json")["modules"][0]
    analysis = read_json(work / "analysis.json")
    root = resolve_function(module, analysis, selected.start, "selected root")
    if root != selected:
        raise ValueError("selected root contradicts independently inspected observations")
    caller_rva = context_rva(context, "function_rva") if "function_rva" in context else selected.start
    caller = resolve_function(module, analysis, caller_rva, "diagnostic caller")
    if selected.entry_restriction() or caller.entry_restriction():
        raise ValueError("writable-target rejection requires eligible root and caller")
    if caller_rva != selected.start:
        if not {"caller_rva", "call_site_rva"} <= context.keys() or context_rva(context, "caller_rva") != selected.start:
            raise ValueError("writable-target caller lacks an independently bound incoming edge")
        incoming = verified_call_target(image, module, selected, context_rva(context, "call_site_rva"), forge,
                                        require_continuation=True, expected_target=caller_rva)
        if incoming != caller_rva:
            raise ValueError("writable-target diagnostic owner contradicts the incoming edge")
    site = context_rva(context, "instruction_rva")
    actual, transfer = verified_call_target(image, module, caller, site, forge, require_continuation=False,
                                            expected_target=target_rva, allow_tail=True, with_kind=True)
    if actual != target_rva:
        raise ValueError("writable-target rejection disagrees with the independently resolved destination")
    opcodes = {"direct": {"CALL64pcrel32"}, "tail": {"JMP_1", "JMP_4"},
               "lea_register": {"CALL64r"}, "guarded_cell": {"CALL64r"}, "bounded_table": {"CALL64r"}}
    if context["opcode"] not in opcodes[transfer]:
        raise ValueError("writable-target diagnostic reports a different transfer class")
    recorded = any(int(row["start_rva"], 16) == actual for row in analysis["functions"])
    target = resolve_function(module, analysis, actual, "target") if recorded else inferred_window(module, analysis, actual)
    kind = "recorded" if recorded else "inferred_leaf"
    with image.open("rb") as source:
        source.seek(target.file_offset)
        prefix = source.read(min(6, target.end - target.start))
    if not recorded and len(prefix) == 6 and prefix[:2] == b"\xff\x25" and transfer in ("direct", "tail"):
        kind = "import_thunk"
    if transfer == "tail" and kind == "inferred_leaf":
        raise ValueError("tail admission requires an independently recorded target or import thunk")
    if target_kind != kind:
        raise ValueError("writable-target recovery class disagrees with independent evidence")
    verify_section_snapshot(image, caller.section)
    verify_section_snapshot(image, target.section)
    if not target.writable_code or target.section.permissions != "rwx" or target.section.discardable:
        raise ValueError("target does not independently establish isolated writable executable content")
    # Recorded direct/LEA/cell callees check relocations first. Leaf windows and
    # specialized immutable-section gates reject writable content before decoding.
    if recorded and transfer not in ("tail", "bounded_table") and target.relocation_overlap:
        raise ValueError("recorded target relocation rejection precedes writable-code rejection")
    expected = "LIFT_INVALID_CALL_TARGET" if transfer == "bounded_table" else "LIFT_UNSUPPORTED_CONTROL_FLOW"
    category = "invalid_input" if transfer == "bounded_table" else "unsupported"
    if (diagnostic["stage"], diagnostic["category"], diagnostic["code"]) != ("lifting", category, expected):
        raise ValueError("writable-target diagnostic disagrees with its recovery boundary")
    return target


def verify_section_snapshot(image, section):
    """Bind inspected executable permissions and extent to the PE section table."""
    from pe_layout import Layout
    try:
        layout = Layout(Path(image).read_bytes())
        if section is None or not 0 <= section.index < len(layout.sections):
            raise ValueError("missing executable section identity")
        header = layout.section_table + section.index * 40
        size, start, raw_size, offset = layout.sections[section.index]
        flags = layout.u32(header + 36)
        permissions = "".join(letter if flags & mask else "-"
                              for letter, mask in (("r", 0x40000000), ("w", 0x80000000), ("x", 0x20000000)))
        name = layout.data[header:header + 8].rstrip(b"\0").decode("utf-8")
        actual = ExecutableSection(section.index, name, start, start + min(size, raw_size), offset,
                                   permissions, bool(flags & 0x02000000))
        if section != actual:
            raise ValueError("executable section observation contradicts the PE snapshot")
    except (OSError, UnicodeError, struct.error) as error:
        raise ValueError("cannot verify executable section observation") from error


def native_differences(wanted, actual, harness, args):
    mismatches = differences(wanted, actual)
    for mismatch in mismatches:
        if harness in ("decimal_pairs", "calculate_pairs", "runtime_pairs") and mismatch["field"] == "stdout":
            offset = mismatch["offset"]
            first = 2 * wanted.stdout.count(b"\n", 0, offset)
            if offset < len(wanted.stdout) and first + 1 < len(args):
                mismatch["operands"] = args[first:first + 2]
    return mismatches


@contextmanager
def timed(timings, phase):
    start = time.monotonic()
    try:
        yield
    finally:
        timings[phase] += time.monotonic() - start


def run_variant(ir, harness, args, wanted, work, identity, variant, timings):
    stages = dict.fromkeys(NATIVE_STAGES, "not_run")
    report = dict(identity, variant=variant, stages=stages)
    stage = "native_compilation"
    try:
        with native.admission(work):
            work.mkdir(exist_ok=True)
        executable, compiler_input = native.build(ir, harness, work, identity["build_config"], variant)
        report["compiler_ir_sha256"] = file_sha256(compiler_input)
        stages[stage] = "passed"

        stage = "native_execution"
        with timed(timings, stage):
            retirement = {}
            native_args = args
            if harness == "workspace":
                source, receipt = workspace.prepare(work)
                native_args = [str(identity["workspace_rva"]), str(source), str(receipt)]
            report["native_product_sha256"] = file_sha256(executable)
            with scope(operation="workspace-main" if harness == "workspace" else "execute"):
                actual = native.execute(executable, native_args, work, retirement=retirement)
            native.require_execution(retirement, actual.exit_code)
            if harness == "workspace":
                workspace.accept(actual.stdout, workspace.fixture_inputs(), receipt.read_bytes(),
                                 retirement, identity, identity, workspace.fixture_expected())
                report["workspace_receipt_sha256"] = file_sha256(receipt)
                report["workspace_input_sha256"] = file_sha256(source)
                report["workspace_controls"] = workspace.run_controls(native, executable, native_args, work)
        report["native_exit_code"] = actual.exit_code
        report.update(execution_outcome="completed", cleanup=retirement)
        stages[stage] = "passed"

        stage = "comparison"
        with timed(timings, stage):
            mismatches = native_differences(wanted, actual, harness, args)
        if mismatches:
            report.update(status="behavioral_failure", differences=mismatches,
                          failure_categories=[e["field"] + "_mismatch" for e in mismatches])
            stages[stage] = "failed"
        else:
            report["status"] = stages[stage] = "passed"
    except (Exception, KeyboardInterrupt) as error:
        report.update(native.failure_facts(error))
        report.update(status="infrastructure_failure", diagnostic=str(error),
                      failure_categories=[stage + "_failure"])
        stages[stage] = "failed"
        if isinstance(error, KeyboardInterrupt):
            error.variant_report = report
            raise
    return report


def run_case(manifest, case, config, binaries, references, forge, work, timings):
    with native.commands() as records, scope(fixture=manifest.case["id"], config=config):
        result = observe_case(manifest, case, config, binaries, references, forge, work, timings, records)
        result["commands_sha256"] = command_digest(records)
        if result["status"] in ("passed", "behavioral_failure") and not context.get().get("test"):
            validate_case(result, context.get()["producer"], manifest, case, worker=native.current_worker.get())
        return result


def observe_case(manifest, case, config, binaries, references, forge, work, timings, records):
    report = dict(schema_version=4, producer=command_digest(context.get().get("producer")), commands=records, fixture_id=manifest.case["id"], build_config=config,
                  status="uncovered", scope=None)
    enabled = case is not None and "blocked_reason" not in case
    report.update(run_id=os.environ.get("FORGE_TEST_RUN_ID"), stages={"reference_validation": "not_run"})
    if enabled:
        report.update(scope=case["scope"], function=case["export"], signature=case["signature"],
                      native_target=f"{platform.system()}/{platform.machine()}",
                      stages=dict.fromkeys(STAGES, "not_run"))
    stage = "reference_validation"
    stages = report["stages"]
    try:
        with timed(timings, stage):
            directory(binaries, config)
            if enabled:
                image, digest = snapshot(binaries, config, manifest.case["binary"], work)
            else:
                _, digest = verified_export(binaries, config, manifest.case["binary"])
            report["binary_sha256"] = digest
            wanted, report["reference"] = reference(references, manifest, config, digest)
        stages[stage] = "passed"

        if not enabled:
            if case:
                report.update(status="blocked", diagnostic=case["blocked_reason"])
            return report

        stage = "analysis"
        with timed(timings, stage):
            report["forge_sha256"] = sha256(forge.read_bytes())
            selected = analyze(forge, image, case["export"], work)
        report["function_rva"] = hex(selected.start)
        stages[stage] = "passed"

        stage = "lifting"
        if wanted.exit_code:
            raise ValueError(f"function harness cannot convey Windows termination status {wanted.exit_code}")
        ir = work / CANONICAL_IR
        ir.parent.mkdir(exist_ok=True)
        with timed(timings, stage):
            lift(forge, image, case, selected, ir)
        identity = {key: report[key] for key in ("fixture_id", "build_config", "binary_sha256", "run_id")}
        identity["canonical_ir_sha256"] = file_sha256(ir)
        if case["harness"] == "workspace":
            identity["workspace_rva"] = workspace.fixture_rva(read_json(work / "inspect.json"))
        stages[stage] = "passed"

        variants = report["variants"] = {}
        stage = "native_compilation"
        for variant in VARIANTS:
            if native.unsettled():
                break
            variant_work = work / variant
            with scope(variant=variant):
                variants[variant] = run_variant(ir, case["harness"], manifest.case["args"], wanted,
                                                variant_work, identity, variant, timings)
        if native.unsettled() and all(v["status"] == "passed" for v in variants.values()):
            raise ValueError("unsettled peer prevents result admission")
        for name in NATIVE_STAGES:
            states = [r["stages"][name] for r in variants.values()]
            stages[name] = "failed" if "failed" in states else "not_run" if "not_run" in states else "passed"
        failures = {v: r for v, r in variants.items() if r["status"] != "passed"}
        if failures:
            report["status"] = ("infrastructure_failure" if any(r["status"] == "infrastructure_failure"
                                for r in failures.values()) else "behavioral_failure")
            report["failure_categories"] = sorted({c for r in failures.values() for c in r["failure_categories"]})
            report["diagnostic"] = "\n".join(f"{v}: {r.get('diagnostic', r['status'])}" for v, r in failures.items())
        else:
            report["status"] = "passed"
    except (Exception, KeyboardInterrupt) as error:
        report.update(native.failure_facts(error))
        capability = isinstance(error, Unsupported)
        report.update(status="infrastructure_failure", diagnostic=str(error),
                      failure_categories=["unsupported_lifting_capability" if capability else stage + "_failure"])
        stages[stage] = "failed"
        if isinstance(error, KeyboardInterrupt):
            variant = getattr(error, "variant_report", None)
            if variant:
                report["variants"][variant["variant"]] = variant
                report["stages"].update(variant["stages"])
                report["failure_categories"] = variant["failure_categories"]
            report["commands_sha256"] = command_digest(records)
            write_json(work / "result.json", report)
            raise
    return report


def contains_path(parent, path):
    resolved = path.resolve()
    if resolved.is_relative_to(parent.resolve()):
        return True
    try:
        identity = parent.stat()
    except FileNotFoundError:
        return False
    # A case-insensitive volume can retain two spellings for the same directory.
    # Inspect the resolved ancestry as well as the path used to reach a symlink.
    for ancestor in dict.fromkeys((resolved, *resolved.parents, *path.absolute().parents)):
        try:
            if os.path.samestat(identity, ancestor.stat()):
                return True
        except FileNotFoundError:
            continue
    return False


def run_selection(selected, definitions, config, binaries, references, forge, folder, jobs, full_suite, step_summary,
                  standalone_cmake=False):
    workers = min(jobs, len(selected))
    stop = native.current_stop.get() or native.ActiveProcesses()
    started = time.monotonic()
    cpu_started = time.process_time()
    parent_timings = native.current_timings.get()

    stage_context = context.get()

    def run_group(index):
        group = selected[index::workers]
        cases = [definitions[m.case["id"], config] for m in group
                 if (m.case["id"], config) in definitions and "blocked_reason" not in definitions[m.case["id"], config]]
        timings = Counter()
        compiler = None
        if full_suite or (not standalone_cmake and native.negative_projects.get() is None):
            tree = (folder / "cmake-workers" / str(index + 1) if full_suite
                    else folder / group[0].case["id"] / "cmake-worker")
            compiler = native.SuiteBuild(tree, config, folder, cases, stop, timings, parallel=1 if workers > 1 else None)
        admission = native.current_stop.set(stop)
        token = native.current_worker.set(compiler)
        timing_token = native.current_timings.set(timings)
        try:
            for manifest in group:
                if stop.unsettled:
                    break
                stop.check()
                name = manifest.case["id"]
                work = folder / name
                with native.admission(work):
                    work.mkdir(parents=True, exist_ok=True)
                with scope(**stage_context):
                    result = run_case(manifest, definitions.get((name, config)), config, binaries, references,
                                      forge, work, timings)
                write_json(work / "result.json", result)
            return timings
        except KeyboardInterrupt as error:
            if stop.unsettled and str(error) == "differential worker cancelled":
                return timings
            raise
        finally:
            native.current_timings.reset(timing_token)
            native.current_worker.reset(token)
            native.current_stop.reset(admission)

    if workers == 1:
        timings = run_group(0)
    else:
        timings = Counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            try:
                futures = [pool.submit(run_group, i) for i in range(workers)]
                for future in as_completed(futures):
                    timings.update(future.result())
            except BaseException:
                stop.cancel()
                raise
    if stop.unsettled:
        return
    if parent_timings is not None:
        parent_timings.update(timings)
    elapsed = time.monotonic() - started
    details = ", ".join(f"{name}={value}" if name.endswith(" invocations") else f"{name}={value:.2f}s"
                        for name, value in sorted(timings.items()))
    line = (f"Differential {config}: {elapsed:.2f}s wall, {workers} worker(s), "
            f"{time.process_time() - cpu_started:.2f}s Python CPU. {details} (summed across workers).")
    print(line)
    if full_suite and step_summary:
        reject_publication(step_summary)
        with Path(step_summary).open("a") as stream:
            print(f"- {line}", file=stream)


def index_result(summary, name, result):
    status = result["status"]
    summary["cases"].append(dict(fixture_id=name, status=status, scope=result["scope"],
                                 report=name + "/result.json"))
    summary["passed"] += status == "passed"
    summary["uncovered"] += status == "uncovered"
    summary["blocked"] += status == "blocked"
    summary["executed"] += any(v.get("execution_outcome") == "completed"
                               and v["stages"]["native_execution"] != "not_run"
                               for v in result.get("variants", {}).values())


def run(config, fixture=None, *, binaries=BINARIES, references=REFERENCES, output=OUTPUT,
        forge=DEFAULT_FORGE, suite=SUITE, jobs=1, step_summary=None, record_tools=False, standalone_cmake=False):
    if config not in ("debug", "release") or (fixture is not None and not FIXTURE_ID.fullmatch(fixture)):
        raise ValueError("invalid configuration or fixture ID")
    if jobs < 1:
        raise ValueError("jobs must be positive")
    folder = output / config
    if native.current_stop.get() is None:
        reject_unowned(folder)
    if fixture is None and step_summary:
        reject_publication(step_summary)
    if record_tools:
        reject_unowned(forge)
    claim = output.parent if output == OUTPUT else output
    with native.invocation(claim, borrow=True) as stop:
        lock_path = output / ("." + config + ".lock")
        with native.admission(folder, lock_path):
            output.mkdir(parents=True, exist_ok=True)
        with lock_path.open("a+b") as lock:
            return run_locked(config, fixture, binaries, references, output, forge, suite, jobs,
                              step_summary, record_tools, standalone_cmake, stop, lock)


def run_locked(config, fixture, binaries, references, output, forge, suite, jobs,
               step_summary, record_tools, standalone_cmake, stop, lock):
    folder = output / config
    fcntl.flock(lock, fcntl.LOCK_EX)
    for source in (binaries / config, references / config):
        if contains_path(folder, source) or contains_path(source, folder):
            raise ValueError(f"differential output overlaps input artifacts: {source}")
    target = folder / fixture if fixture else folder
    if target.absolute() != target.resolve():
        raise ValueError(f"refusing symbolic link in output path: {target}")
    summary_path = folder / "suite.json"
    if contains_path(target, forge) or contains_path(summary_path, forge):
        raise ValueError(f"differential output overlaps selected Forge executable: {forge}")
    from build_guard import reject_nested
    with native.admission(target, summary_path):
        reject_nested(target)
        folder.mkdir(exist_ok=True)
        summary_path.unlink(missing_ok=True)
    if target.exists():
        native.reset_tree(target)
    folder.mkdir(exist_ok=True)
    summary = dict(schema_version=2, build_config=config, selection=fixture or "all",
                   status="failed", executed=0, passed=0, uncovered=0, blocked=0, cases=[],
                   run_id=os.environ.get("FORGE_TEST_RUN_ID"))
    selected = []
    try:
        if record_tools:
            summary.update(stage_inputs(forge))
        catalog = load_catalog(suite)
        cases = case_definitions(catalog, suite / "cases.json")
        selected = [m for m in catalog if fixture is None or m.case["id"] == fixture]
        if not selected:
            raise ValueError(f"unknown fixture {fixture!r}")
        plan = context.get().get("producer") or producer(
            config, folder, forge, workers=min(jobs, len(selected)), selection=fixture or "all",
            native_tools=summary.get("native_tools"), fixture_artifact_id=summary.get("fixture_artifact_id"))
        summary["producer"] = plan
        with scope(producer=plan):
            run_selection(selected, cases, config, binaries, references, forge, folder, jobs, fixture is None,
                          step_summary, standalone_cmake)
        if stop.unsettled:
            summary["diagnostic"] = "unconfirmed differential retirement"
            for manifest in selected:
                name = manifest.case["id"]
                partial = folder / name / "result.json"
                if partial.is_file():
                    index_result(summary, name, read_json(partial))
            write_json(summary_path, summary)
            return 1
        graphs = {}
        for manifest in selected:
            name = manifest.case["id"]
            result = read_json(folder / name / "result.json")
            if result["status"] == "passed" and not context.get().get("test"):
                validate_case(result, plan, manifest, cases[name, config], graphs=graphs,
                              selected=selected, definitions=cases)
            index_result(summary, name, result)
            status = result["status"]
            label = f"{status.upper()} {name} [{config}]"
            print(f"{label} {result['scope']}" if result["scope"] else label)
            if "stages" in result:
                print("  " + ", ".join(f"{k}={v}" for k, v in result["stages"].items()))
            if "reference" in result and result["scope"]:
                print(f"  {result['reference']['wine_version']} -> {result['native_target']}, "
                      f"{result['function']} {result.get('function_rva', '(unresolved)')} {result['signature']}")
            if "diagnostic" in result:
                print(result["diagnostic"])
            for variant, evidence in result.get("variants", {}).items():
                print(f"  {variant}: {evidence['status']}")
                for mismatch in evidence.get("differences", []):
                    print("  " + describe(mismatch))
                    if "operands" in mismatch:
                        print("  operands: " + ", ".join(mismatch["operands"]))
        if not summary["executed"]:
            raise ValueError("zero differential cases executed")
        if summary["passed"] + summary["uncovered"] + summary["blocked"] == len(selected):
            summary["status"] = "passed"
    except KeyboardInterrupt as error:
        # The pool has joined. Preserve incomplete retirement as diagnostic evidence.
        summary.update(status="failed", cases=[], executed=0, passed=0, uncovered=0, blocked=0)
        for manifest in selected:
            name = manifest.case["id"]
            path = folder / name / "result.json"
            if path.is_file():
                result = read_json(path)
                index_result(summary, name, result)
        summary.update(diagnostic=str(error) or "differential run interrupted")
        write_json(summary_path, summary)
        raise
    except (OSError, ValueError) as error:
        summary["diagnostic"] = str(error)
        print(error, file=sys.stderr)
    write_json(summary_path, summary)
    print(f"{summary['passed']} passed, {summary['executed']} executed, "
          f"{summary['uncovered']} reference only, {summary['blocked']} blocked. Report: {summary_path}")
    return int(summary["status"] != "passed")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true")
    group.add_argument("--fixture", metavar="CATEGORY/NAME")
    parser.add_argument("--jobs", type=int, default=1, metavar="N", help="maximum concurrent fixture workers")
    parser.add_argument("--config", required=True, choices=("debug", "release"))
    parser.add_argument("--reference-root", type=Path, default=REFERENCES)
    parser.add_argument("--binary-root", type=Path, default=BINARIES)
    parser.add_argument("--forge", type=Path, default=DEFAULT_FORGE, metavar="PATH",
                        help="Forge executable (default: dev/forge under the build root)")
    parser.add_argument("--record-tools", action="store_true",
                        help="verify and record the tools used by the mandatory stage")
    options = parser.parse_args(argv)
    reject_unowned(options.forge)
    return run(options.config, options.fixture, references=options.reference_root,
               binaries=options.binary_root, forge=options.forge.resolve(), jobs=options.jobs,
               step_summary=os.environ.get("GITHUB_STEP_SUMMARY"), record_tools=options.record_tools)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, interrupt)
    try:
        sys.exit(main())
    except (ValueError, OSError) as error:
        sys.exit(str(error))
    except KeyboardInterrupt:
        sys.exit(130)
