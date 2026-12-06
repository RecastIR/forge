#!/usr/bin/env python3
"""RTP.2b opt-in native source qualification; no downloads or guest execution.

Provide clean RTP.1a MinGW v12/v13 checkouts and an empty disposable output
directory. Provider objects use original declaration shims under -nostdinc.
The original/adapted bodies, host fixture and sanitizer runtime are distinguished.
"""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import signal
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SOURCE = "mingw-w64-crt/misc/onexit_table.c"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mingw", type=Path, required=True)
    parser.add_argument("--update-mingw", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--cc-arg", action="append", default=[])
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        parser.error("--output must be empty")
    compiler = shutil.which(args.cc)
    if not compiler:
        parser.error(f"compiler not found: {args.cc}")
    cc = [compiler, *args.cc_arg]
    commands = []

    def run(argv, *, environment=None, required=True):
        argv = list(map(str, argv))
        result = subprocess.run(argv, capture_output=True, text=True, timeout=90,
                                env={**os.environ, **(environment or {})})
        commands.append({"argv": argv, "returncode": result.returncode,
                         "stdout": result.stdout, "stderr": result.stderr,
                         "environment_overrides": environment or {}})
        (output / "commands.json").write_text(json.dumps(commands, indent=2) + "\n")
        if required and result.returncode:
            raise RuntimeError(f"command failed: {argv!r}\n{result.stderr}")
        return result

    baseline_path = HERE.parent / "runtime-provider-bootstrap/runtime_provider_probe.py"
    spec = importlib.util.spec_from_file_location("rtp1", baseline_path)
    baseline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(baseline)
    old_probe_path = HERE.parent / "runtime-component-sourcing/stateful_probe.py"
    spec = importlib.util.spec_from_file_location("rtp1a", old_probe_path)
    previous = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(previous)
    shim = output / "shim"
    shim.mkdir()
    (shim / "process.h").write_text(baseline.STATE_HEADER)
    (shim / "stdlib.h").write_text(previous.STDLIB_SHIM)
    (shim / "stdint.h").write_text(
        "#ifndef RTP_STDINT_H\n#define RTP_STDINT_H\n"
        "#ifndef RTP_TEST_SIZE_MAX\n#define RTP_TEST_SIZE_MAX __SIZE_MAX__\n#endif\n"
        "#ifndef RTP_TEST_PTRDIFF_MAX\n#define RTP_TEST_PTRDIFF_MAX __PTRDIFF_MAX__\n#endif\n"
        "#define SIZE_MAX RTP_TEST_SIZE_MAX\n#define PTRDIFF_MAX RTP_TEST_PTRDIFF_MAX\n#endif\n")
    harness_include = output / "harness-include"
    harness_include.mkdir()
    (harness_include / "process.h").write_text(baseline.STATE_HEADER)
    flags = ["-std=gnu11", "-fno-builtin"]
    provider_flags = [*flags, "-nostdinc", "-I", shim,
                      "-Dcalloc=rtp_calloc", "-Drealloc=rtp_realloc", "-Dfree=rtp_free"]
    results = {"schema_version": 1, "kind": "host-owned source qualification",
               "platform": platform.platform(), "machine": platform.machine(),
               "libc": platform.libc_ver(), "python": platform.python_version(),
               "compiler": run([*cc, "--version"]).stdout, "variants": {},
               "producer_sources": {p.name: digest(p) for p in [Path(__file__),
                   HERE / "native-harness.c", HERE / "native-boundary.c", HERE / "adaptation.patch"]},
               "authoritative_provenance": "../runtime-component-sourcing/provenance-stateful.json",
               "shims": {p.name: digest(p) for p in shim.iterdir()}}
    sources = {}
    for version, root, expected in [("v12", args.mingw.resolve(), previous.BASE_REV),
                                    ("v13", args.update_mingw.resolve(), previous.UPDATE_REV)]:
        if run(["git", "-C", root, "rev-parse", "HEAD"]).stdout.strip() != expected:
            raise RuntimeError("unexpected source revision")
        if run(["git", "-C", root, "status", "--porcelain"]).stdout.strip():
            raise RuntimeError("source checkout must be clean")
        adapted_root = output / version
        adapted_source = adapted_root / SOURCE
        adapted_source.parent.mkdir(parents=True)
        shutil.copyfile(root / SOURCE, adapted_source)
        run(["patch", "--batch", "--fuzz=0", "-p1", "-d", adapted_root,
             "-i", HERE / "adaptation.patch"])
        sources[version] = {"original": root / SOURCE, "adapted": adapted_source}
        for variant, source in sources[version].items():
            key = f"{version}-{variant}"
            data = {"source_revision": expected, "source_sha256": digest(source), "builds": {}}
            for optimization in ["O0", "O2", "O3"]:
                obj = output / f"{key}-{optimization}.o"
                executable = output / f"{key}-{optimization}"
                run([*cc, f"-{optimization}", *provider_flags, "-c", source, "-o", obj])
                run([*cc, f"-{optimization}", *flags, "-I", harness_include,
                     HERE / "native-harness.c", obj, "-o", executable])
                observation = run([executable])
                data["builds"][optimization] = {
                    "object_sha256": digest(obj), "executable_sha256": digest(executable),
                    "observations": [json.loads(line) for line in observation.stdout.splitlines()]}
            results["variants"][key] = data

    observations = [build["observations"] for variant in results["variants"].values()
                    for build in variant["builds"].values()]
    results["all_normal_observations_equal"] = all(item == observations[0] for item in observations)
    assert results["all_normal_observations_equal"]
    results["patch_applies_to_both_pins_without_fuzz"] = True
    results["adapted_sources_identical"] = digest(sources["v12"]["adapted"]) == digest(sources["v13"]["adapted"])
    results["arithmetic_models"] = []
    for bits, slot_bytes in [(32, 4), (64, 8)]:
        size_max = (1 << bits) - 1
        ptrdiff_max = (1 << (bits - 1)) - 1
        maximum = min(size_max // slot_bytes, ptrdiff_max)
        for capacity in [maximum // 2 - 1, maximum // 2, maximum // 2 + 1, maximum]:
            admitted = capacity <= maximum // 2
            mathematical_bytes = capacity * 2 * slot_bytes
            if admitted:
                assert mathematical_bytes <= size_max and capacity * 2 <= ptrdiff_max
            results["arithmetic_models"].append({
                "integer_bits": bits, "callback_slot_bytes": slot_bytes,
                "capacity": capacity, "maximum": maximum, "adapted_admits": admitted,
                "mathematical_requested_bytes": mathematical_bytes,
                "original_unsigned_requested_bytes": mathematical_bytes % (1 << bits),
                "scope": "integer model; no synthetic pointers or large allocations"})

    results["growth_boundaries"] = {}
    for name, definitions in {
        "size_bound": ["-DRTP_TEST_SIZE_MAX=511"],
        "ptrdiff_bound": ["-DRTP_TEST_PTRDIFF_MAX=63"]}.items():
        obj = output / f"{name}.o"
        executable = output / name
        run([*cc, "-O2", *provider_flags, *definitions, "-c", sources["v12"]["adapted"], "-o", obj])
        run([*cc, "-O2", *flags, "-I", harness_include, HERE / "native-boundary.c", obj, "-o", executable])
        results["growth_boundaries"][name] = {
            "test_only_definitions": definitions, "observations": json.loads(run([executable]).stdout),
            "scope": "lowered arithmetic limits; actual source branch; valid 32-element allocation"}

    results["sanitizers"] = {}
    sanitizer_flags = ["-O1", "-g", "-fsanitize=address,undefined",
                       "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
    for variant, source in sources["v12"].items():
        obj = output / f"{variant}-sanitized.o"
        executable = output / f"{variant}-sanitized"
        compilation = run([*cc, *sanitizer_flags, *provider_flags, "-c", source, "-o", obj], required=False)
        linkage = run([*cc, *sanitizer_flags, "-I", harness_include, HERE / "native-harness.c",
                       obj, "-o", executable], required=False) if not compilation.returncode else None
        for leak in [1, 0]:
            key = f"{variant}-detect-leaks-{leak}"
            if compilation.returncode or linkage is None or linkage.returncode:
                results["sanitizers"][key] = {"status": "blocked compilation/linkage", "executed": False}
                continue
            observation = run([executable], environment={"ASAN_OPTIONS": f"detect_leaks={leak}",
                                                        "UBSAN_OPTIONS": "halt_on_error=1"}, required=False)
            results["sanitizers"][key] = {
                "status": "passed" if not observation.returncode else "failed",
                "returncode": observation.returncode, "stderr": observation.stderr,
                "stdout": observation.stdout,
                "observations": [json.loads(line) for line in observation.stdout.splitlines()
                                 if line.startswith("{") and line.endswith("}")],
                "instrumented": ["provider body", "host harness"],
                "not_instrumented": ["host libc internals", "Forge", "guest execution"]}

    results["function_type_checks"] = {}
    for variant, source in sources["v12"].items():
        obj = output / f"{variant}-function-type.o"
        executable = output / f"{variant}-function-type"
        type_flags = ["-O2", "-fsanitize=function", "-fsanitize-trap=function"]
        compilation = run([*cc, *type_flags, *provider_flags, "-c", source, "-o", obj], required=False)
        linkage = run([*cc, *type_flags, "-I", harness_include, HERE / "native-harness.c",
                       obj, "-o", executable], required=False) if not compilation.returncode else None
        if compilation.returncode or linkage is None or linkage.returncode:
            results["function_type_checks"][variant] = {
                "status": "unsupported by compiler/linker", "executed": False,
                "diagnostic": compilation.stderr if compilation.returncode else linkage.stderr}
            continue
        observation = run([executable], required=False)
        if variant == "original":
            expectation_met = observation.returncode in (-signal.SIGILL, -signal.SIGTRAP)
            if expectation_met:
                status = "trapped"
            elif observation.returncode == 0:
                status = "expected source defect not detected"
            else:
                status = "unexpected failure instead of function-type trap"
        else:
            expectation_met = observation.returncode == 0
            status = "passed" if expectation_met else "failed"
        results["function_type_checks"][variant] = {
            "status": status, "expectation_met": expectation_met,
            "returncode": observation.returncode, "stdout": observation.stdout,
            "stderr": observation.stderr,
            "expected": "trap on incompatible original invocation" if variant == "original" else "normal completion"}
        # A missed negative control is evidence about this compiler/platform,
        # not a pass and not permission to call through incompatible C types.
        # Preserve that failed expectation and continue independent experiments.
        # The adapted implementation must still execute normally.
        if variant == "adapted":
            assert expectation_met

    adapted = sources["v12"]["adapted"].read_text()
    harness = (HERE / "native-harness.c").read_text()
    reverse = """    while (last != first) {
        --last;
        if (*last)
            ((_onexit_t)*last)();
    }"""
    forward = """    _PVFV *cursor = first;
    while (cursor != last) {
        if (*cursor) ((_onexit_t)*cursor)();
        ++cursor;
    }"""
    mutations = {
        "wrong_callback_order": (adapted.replace(reverse, forward), harness),
        "lost_reentry_registration": (adapted.replace("    free(first);", "    _initialize_onexit_table(table);\n    free(first);"), harness),
        "failed_growth_loses_registrations": (adapted.replace("        if (!new_buf) {", "        if (!new_buf) {\n            table->_last = table->_first;"), harness),
        "missing_batch_release": (adapted.replace("    free(first);", "    /* mutant omits release */"), harness),
        "duplicate_batch_release": (adapted.replace("    free(first);", "    free(first);\n    free(first);"),
                                    harness.replace("    free(pointer);\n    *entry = (Allocation){0};",
                                                    "    /* Negative double retains backing until process exit. */\n    *entry = (Allocation){0};")),
        "wrong_detached_owner": (adapted, harness.replace("void rtp_free(void *pointer) {", "void rtp_free(void *pointer) {\n    domain = 1 - domain;")),
        "merged_runtime_domains": (adapted, harness.replace("    entry->domain = domain;", "    entry->domain = 0;"))}
    results["negative_controls"] = {}
    for name, (body, test) in mutations.items():
        assert body != adapted or test != harness
        source = output / f"mutant-{name}.c"
        fixture = output / f"harness-{name}.c"
        obj = output / f"mutant-{name}.o"
        executable = output / f"mutant-{name}"
        source.write_text(body)
        fixture.write_text(test)
        run([*cc, "-O2", *provider_flags, "-c", source, "-o", obj])
        run([*cc, "-O2", *flags, "-I", harness_include, fixture, obj, "-o", executable])
        observation = run([executable], required=False)
        assert observation.returncode != 0 and "assertion" in observation.stderr.lower()
        results["negative_controls"][name] = {
            "detected": True, "returncode": observation.returncode, "diagnostic": observation.stderr,
            "scope": "disposable mutated source/test double; production unchanged"}

    results["callback_identity"] = {
        "registration_type": "int (*)(void)", "storage_type": "void (*)(void)",
        "adapted_invocation_type": "int (*)(void)", "identity": "named host functions in native-harness.c",
        "domains": "explicit test context 0/1; no guest/runtime provider resolver",
        "convention": "native compiler C calling convention", "result": "ignored int",
        "normal_vs_terminal": "all return normally; terminal signal model intentionally continues"}
    results["limitations"] = [
        "No guest pointer or callback conversion; all memory and callable identities are host owned.",
        "Lock instrumentation checks sequential ownership, not Windows CRT recursion or contention.",
        "Lowered numeric bounds are deterministic test models, not actual huge allocations.",
        "Failed ordinary/sanitizer processes are recorded; successful counters are not a LeakSanitizer pass.",
        "Passing original-source observations does not resolve its ISO C undefined behavior."]
    (output / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps({"normal_builds": len(observations),
                      "cases_per_build": len(observations[0]),
                      "negative_controls": len(mutations),
                      "sanitizers": {k: v["status"] for k, v in results["sanitizers"].items()}}, indent=2))


if __name__ == "__main__":
    main()
