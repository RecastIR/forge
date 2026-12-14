"""Compare standalone ARM64 executables built from conventional Windows C startup fixtures."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import sys
import tempfile

from comparison import describe, differences
from lift_diagnostics import FAILURE_KINDS, decode_diagnostic
from manifests import SUITE, load_catalog

sys.path.insert(0, str(SUITE / "reference"))
from artifacts import reference
from run import BINARIES, BUILD, REFERENCES, snapshot
import native
from invocation import content, context, producer, scope
from retirement import command_digest, validate_startup


# These failure codes supplement the common function-lifting diagnostics.
EXECUTABLE_FAILURES = {
    ("entry", "unsupported", "EXECUTABLE_UNSUPPORTED_STARTUP"),
    ("optimization", "tool", "NATIVE_OPTIMIZATION_FAILED"),
    ("codegen", "tool", "NATIVE_CODEGEN_FAILED"),
    ("linking", "io", "NATIVE_TOOL_UNAVAILABLE"),
    ("linking", "unsupported", "NATIVE_HOST_UNSUPPORTED"),
    ("linking", "invalid_input", "NATIVE_ARTIFACT_INCOMPATIBLE"),
    ("linking", "tool", "NATIVE_LINK_FAILED"),
    ("publication", "invalid_input", "OUTPUT_ALIAS"),
}


def compiler_diagnostic(raw, status, pe, output):
    record = decode_diagnostic(raw)
    stage, category, code = record["stage"], record["category"], record["code"]
    context = record["context"]
    if context.get("input") != str(pe) or context.get("output") != str(output):
        raise ValueError("compiler diagnostic disagrees with the input or output path")
    if status == 0 and (stage, category, code) == ("publication", "success", "EXECUTABLE_READY"):
        if (context.get("entry_recovered") is not True or context.get("recovery_complete") is not True
                or context.get("unresolved_calls") != []):
            raise ValueError("published executable lacks a complete entry recovery")
        return record
    if status == 1 and ((stage, category, code) in EXECUTABLE_FAILURES
                        or code in FAILURE_KINDS.get((stage, category), ())):
        return record
    raise ValueError(f"unexpected compiler diagnostic for exit {status}: {stage}/{category}/{code}")


def verify_executable(path):
    if path.is_symlink() or not path.is_file() or not os.access(path, os.X_OK):
        raise ValueError("Forge did not publish a regular executable file")
    archs = native.checked_output(["/usr/bin/lipo", "-archs", path], text=True, role="startup-arch", inputs=dict(executable=content(path))).strip()
    header = native.checked_output(["/usr/bin/otool", "-hv", path], text=True, role="startup-header", inputs=dict(executable=content(path)))
    if archs != "arm64" or not re.search(r"^MH_MAGIC_64\s+ARM64\s+[^\n]*\bEXECUTE\b", header, re.MULTILINE):
        raise ValueError(f"expected a standalone ARM64 Mach-O executable, found {archs!r}")
    links = native.checked_output(["/usr/bin/otool", "-L", path], text=True, role="startup-links", inputs=dict(executable=content(path))).splitlines()[1:]
    if any(re.search(r"wine|rosetta|libforge", dep, re.IGNORECASE) for dep in links):
        raise ValueError(f"unexpected standalone executable dependencies: {links}")


def run_case(forge, manifest, config, work):
    plan = context.get().get("producer") or producer("startup", work, forge)
    with native.commands() as records, scope(producer=plan, fixture=manifest.case["id"], config=config):
        try:
            result = observe_case(forge, manifest, config, work, records)
        except KeyboardInterrupt as error:
            persist(work, error.startup_report, plan)
            raise
        persist(work, result, plan)
        if result.get("status") == "passed":
            validate_startup(result, plan, manifest, config, work)
        return result


def persist(work, report, plan):
    report.update(producer=plan, commands_sha256=command_digest(report["commands"]))
    path = work / "result.json"
    with native.admission(path, diagnostic=True):
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def observe_case(forge, manifest, config, work, records):
    case = manifest.case
    stages = dict.fromkeys(("reference", "recovery", "translation", "native_build", "publication",
                            "artifact", "execution", "comparison"), "not_run")
    report = dict(schema_version=3, commands=records, fixture_id=case["id"], config=config, args=case["args"], stages=stages)
    stage = "reference"
    try:
        with native.scratch(work) as staging:
            pe, digest = snapshot(BINARIES, config, case["binary"], Path(staging))
            wanted, provenance = reference(REFERENCES, manifest, config, digest)
            report.update(binary_sha256=digest, reference=provenance)
            stages[stage] = "passed"

            stage = "compiler"
            executable = work / "translated"
            if os.path.lexists(executable):
                raise ValueError("expected a fresh executable output path")
            log = work / "compiler.stderr"
            stages.update(recovery="unknown", translation="unknown", native_build="unknown", publication="unknown")
            with (work / "compiler.stdout").open("wb") as stdout, log.open("wb") as stderr, \
                    scope(operation="startup-translate", inputs=dict(pe=digest)):
                status = native.command_status([forge, "lift", pe, "--executable", "--output", executable,
                                                "--diagnostics-format", "json"], stdout, stderr)
            report["compiler_exit_code"] = status
            diagnostic = compiler_diagnostic(log.read_bytes(), status, pe, executable)
            report["compiler_diagnostic"] = diagnostic
            context = diagnostic["context"]
            if context.get("recovery_complete") is True:
                stages["recovery"] = "passed"
            elif context.get("entry_recovered") is True and context.get("recovery_complete") is False:
                stages["recovery"] = "failed"
            if status:
                phase = diagnostic["stage"]
                if phase in ("optimization", "codegen", "linking"):
                    stage = "native_build"
                    stages.update(translation="passed", publication="not_run")
                elif phase == "publication":
                    # Publication also preflights the path before lifting. This code
                    # alone cannot establish whether a module or object was built.
                    stage = "publication"
                else:
                    stage = "translation"
                    stages.update(native_build="not_run", publication="not_run")
                raise ValueError(f"{diagnostic['code']}: {diagnostic['message']}")
            stages.update(translation="passed", native_build="passed", publication="passed")

        stage = "artifact"
        report["native_product_sha256"] = content(executable)
        verify_executable(executable)
        stages[stage] = "passed"

        stage = "execution"
        retirement = {}
        with scope(operation="startup-execute"):
            actual = native.execute(executable, case["args"], work, require_zero=False, retirement=retirement)
        native.require_execution(retirement, actual.exit_code)
        report.update(native_exit_code=actual.exit_code, execution_outcome="completed", cleanup=retirement)
        stages[stage] = "passed"

        stage = "comparison"
        mismatches = differences(wanted, actual)
        if mismatches:
            raise ValueError("\n".join(map(describe, mismatches)))
        stages[stage] = "passed"
        report["status"] = "passed"
    except (Exception, KeyboardInterrupt) as error:
        report.update(native.failure_facts(error))
        stages[stage] = "failed"
        report.update(status="failed", failure_stage=stage, diagnostic=str(error))
        if isinstance(error, KeyboardInterrupt):
            error.startup_report = report
            raise
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", choices=("debug", "release"), help="default: both PE configurations")
    parser.add_argument("--fixture", help="select one startup fixture, e.g. startup/argv")
    parser.add_argument("--forge", type=Path, default=BUILD / "dev/forge")
    args = parser.parse_args()
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        parser.exit(1, "Standalone native execution requires an ARM64 macOS host.\n")
    cases = [m for m in load_catalog() if m.case["id"].startswith("startup/")
             and (args.fixture is None or args.fixture == m.case["id"])]
    if not cases:
        parser.error("no matching startup fixtures")
    output = BUILD / "differential/startup"
    with native.invocation(output.parent):
        return run_selected(args, cases, output)


def run_selected(args, cases, output):
    with native.admission(output):
        output.mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix="run-", dir=output))
    print(f"Results: {folder}", flush=True)
    failed = 0
    for config in ([args.config] if args.config else ["debug", "release"]):
        for manifest in cases:
            if native.unsettled():
                return 1
            label = f"{config}/{manifest.case['id']}"
            work = folder / label
            with native.admission(work):
                work.mkdir(parents=True)
            report = run_case(args.forge.resolve(), manifest, config, work)
            if report["status"] == "passed":
                print(f"PASS {label}", flush=True)
            else:
                failed += 1
                print(f"FAIL {label}: {report['diagnostic']}", file=sys.stderr, flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
