#!/usr/bin/env python3
"""Run the exact reference-fixture nonterminal corpus against native MinGW.

No downloads, guest execution or Windows error-state comparison. The generated
case body is copied verbatim from the authoritative reference fixture. Record
callback and phase events so a live drain and detached batches cannot accidentally
compare equal merely because their final concatenated callback order agrees.
"""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SOURCE = "mingw-w64-crt/misc/onexit_table.c"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def comparable(events):
    """Common observable contract; explicitly exclude backend error mechanisms."""
    result = []
    for event in events:
        if event["kind"] in {"callback", "phase", "complete"}:
            result.append(event)
        elif event["kind"] == "result":
            result.append({key: event[key] for key in ("kind", "operation", "table", "rc")})
        elif event["kind"] not in {"contract", "function", "native_resources"}:
            raise ValueError(f"unrecognized event kind: {event['kind']}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mingw", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--cc-arg", action="append", default=[])
    parser.add_argument("--replay", type=Path,
                        help="Compare an earlier results.json from a clean output directory")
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

    def run(argv):
        argv = list(map(str, argv))
        child = subprocess.run(argv, capture_output=True, text=True, timeout=30)
        commands.append({"argv": argv, "returncode": child.returncode,
                         "stdout": child.stdout, "stderr": child.stderr})
        (output / "commands.json").write_text(json.dumps(commands, indent=2) + "\n")
        if child.returncode:
            raise RuntimeError(f"failed: {argv!r}\n{child.stderr}")
        return child.stdout

    reference = load(HERE / "reference.py", "rtp2b_reference")
    old = load(HERE.parent / "runtime-component-sourcing/stateful_probe.py", "rtp1a_stateful")
    baseline = load(HERE.parent / "runtime-provider-bootstrap/runtime_provider_probe.py", "rtp1_baseline")
    root = args.mingw.resolve()
    if run(["git", "-C", root, "rev-parse", "HEAD"]).strip() != old.BASE_REV:
        raise RuntimeError("unexpected upstream revision")
    if run(["git", "-C", root, "status", "--porcelain"]).strip():
        raise RuntimeError("upstream source checkout must be clean")

    fixture = (HERE / "reference-fixture.c").read_text()
    start_marker = "static void initialize(_onexit_table_t *table, const char *name) {"
    end_marker = "\nint main(int argc, char **argv) {"
    assert fixture.count(start_marker) == fixture.count(end_marker) == 1
    body = fixture[fixture.index(start_marker):fixture.index(end_marker)]
    corpus = output / "native-reference-corpus.inc"
    corpus.write_text(body)

    shim = output / "shim"
    shim.mkdir()
    (shim / "process.h").write_text(baseline.STATE_HEADER)
    (shim / "stdlib.h").write_text(old.STDLIB_SHIM)
    (shim / "stdint.h").write_text(
        "#define SIZE_MAX __SIZE_MAX__\n#define PTRDIFF_MAX __PTRDIFF_MAX__\n")
    harness_include = output / "harness-include"
    harness_include.mkdir()
    (harness_include / "process.h").write_text(baseline.STATE_HEADER)
    adapted_root = output / "adapted"
    adapted_source = adapted_root / SOURCE
    adapted_source.parent.mkdir(parents=True)
    shutil.copyfile(root / SOURCE, adapted_source)
    run(["patch", "--batch", "--fuzz=0", "-p1", "-d", adapted_root,
         "-i", HERE / "adaptation.patch"])

    primary = tuple(reference.PRIMARY)
    characterization = tuple(case for case in reference.CHARACTERIZATION if case != "terminal")
    result = {
        "schema_version": 1, "scope": "matched native nonterminal reference corpus",
        "source_revision": run(["git", "rev-parse", "HEAD"]).strip(),
        "source_revision_note": "input hashes identify any uncommitted research additions",
        "platform": platform.platform(), "machine": platform.machine(),
        "compiler": run([*cc, "--version"]), "compiler_sha256": sha(Path(compiler)),
        "upstream_revision": old.BASE_REV,
        "inputs": {p.name: sha(p) for p in [Path(__file__), HERE / "native-reference-adapter.c",
                   HERE / "native-harness.c", HERE / "reference.py", HERE / "reference-fixture.c",
                   HERE / "adaptation.patch"]},
        "corpus_slice_sha256": sha(corpus),
        "slice_markers": {"start_inclusive": start_marker, "end_exclusive": end_marker},
        "primary": primary, "characterization": characterization,
        "excluded": {"terminal": "Windows ExitProcess is not a native returning callback contract",
                     "errno_last_error": "backend-specific state retained in reference evidence, not compared to host test allocator"},
        "builds": {}, "common_cases": {}}

    provider_flags = ["-std=gnu11", "-fno-builtin", "-nostdinc", "-I", shim,
                      "-Dcalloc=rtp_calloc", "-Drealloc=rtp_realloc", "-Dfree=rtp_free"]
    for variant, source in [("original", root / SOURCE), ("adapted", adapted_source)]:
        for optimization in ("O0", "O2"):
            name = f"{variant}-{optimization}"
            obj = output / f"{name}.o"
            executable = output / name
            build_command = [*cc, "-" + optimization, *provider_flags, "-c", source, "-o", obj]
            link_command = [*cc, "-" + optimization, "-std=gnu11", "-fno-builtin",
                            "-I", harness_include, "-I", output,
                            HERE / "native-reference-adapter.c", obj, "-o", executable]
            run(build_command)
            run(link_command)
            build = {"source_sha256": sha(source), "object_sha256": sha(obj),
                     "executable_sha256": sha(executable),
                     "compile": list(map(str, build_command)), "link": list(map(str, link_command)),
                     "case_receipts": {}}
            for case in (*primary, *characterization):
                events = [json.loads(line) for line in run([executable, case]).splitlines()]
                observation = comparable(events)
                assert observation[-1]["kind"] == "complete"
                assert observation[-1]["callback_count"] == sum(event["kind"] == "callback" for event in observation)
                resources = [event for event in events if event["kind"] == "native_resources"]
                assert len(resources) == 1 and resources[0]["live"] == resources[0]["held_locks"] == 0
                row = {"classification": "primary" if case in primary else "characterization",
                       "events": observation, "native_resources": resources[0],
                       "observation_sha256": digest(observation)}
                if case in result["common_cases"]:
                    assert row == result["common_cases"][case], (name, case)
                else:
                    result["common_cases"][case] = row
                build["case_receipts"][case] = {"exit_code": 0, "observation_sha256": digest(observation),
                                               "native_resources_sha256": digest(resources[0])}
            result["builds"][name] = build
    result["all_variants_equal"] = True

    # Independent semantic control: resource accounting alone cannot detect a
    # newly registered batch that is deliberately freed without its callbacks.
    # Keep this isolated from the frozen source/lifecycle qualification harness.
    original_adapted = adapted_source.read_text()
    assert original_adapted.count("    free(first);") == 1
    mutant = output / "mutant-discard-new-batch.c"
    mutant.write_text(original_adapted.replace(
        "    free(first);",
        "    if (table->_first) {\n"
        "        free(table->_first);\n"
        "        _initialize_onexit_table(table);\n"
        "    }\n"
        "    free(first);"))
    mutant_object = output / "mutant-discard-new-batch.o"
    mutant_executable = output / "mutant-discard-new-batch"
    mutant_compile = [*cc, "-O2", *provider_flags, "-c", mutant, "-o", mutant_object]
    mutant_link = [*cc, "-O2", "-std=gnu11", "-fno-builtin",
                   "-I", harness_include, "-I", output,
                   HERE / "native-reference-adapter.c", mutant_object, "-o", mutant_executable]
    run(mutant_compile)
    run(mutant_link)
    mutant_stdout = run([mutant_executable, "register_during"])
    mutant_events = [json.loads(line) for line in mutant_stdout.splitlines()]
    mutant_observation = comparable(mutant_events)
    mutant_resources = [event for event in mutant_events if event["kind"] == "native_resources"]
    assert len(mutant_resources) == 1
    assert mutant_resources[0]["live"] == mutant_resources[0]["held_locks"] == 0
    baseline_events = result["common_cases"]["register_during"]["events"]
    assert [event["id"] for event in baseline_events if event["kind"] == "callback"] == [4, 1, 3]
    assert [event["id"] for event in mutant_observation if event["kind"] == "callback"] == [4, 1]
    assert mutant_observation[-1] == {"kind": "complete", "callback_count": 2}
    assert mutant_observation != baseline_events
    result["negative_controls"] = {
        "leak_free_discard_of_callback_created_batch": {
            "detected": True, "detection": "changed callback/phase/return/completion event sequence",
            "case": "register_during", "optimization": "O2", "exit_code": 0,
            "source_sha256": sha(mutant), "object_sha256": sha(mutant_object),
            "executable_sha256": sha(mutant_executable),
            "compile": list(map(str, mutant_compile)), "link": list(map(str, mutant_link)),
            "events": mutant_observation, "native_resources": mutant_resources[0],
            "observation_sha256": digest(mutant_observation),
            "stdout_sha256": hashlib.sha256(mutant_stdout.encode()).hexdigest(),
            "baseline_observation_sha256": digest(baseline_events),
            "lost_callback_ids": [3],
            "scope": "safe isolated mutant; resource checks pass, semantic comparison rejects"}}

    if args.replay:
        previous = json.loads(args.replay.read_text())
        assert previous["inputs"] == result["inputs"]
        assert previous["common_cases"] == result["common_cases"]
        negative_replay = previous["negative_controls"]["leak_free_discard_of_callback_created_batch"]
        negative_current = result["negative_controls"]["leak_free_discard_of_callback_created_batch"]
        for key in ("events", "native_resources", "observation_sha256", "source_sha256",
                    "object_sha256", "executable_sha256", "exit_code", "lost_callback_ids"):
            assert negative_replay[key] == negative_current[key], key
        result["clean_replay"] = {
            "same_input_hashes": True, "same_observations": True,
            "objects_identical": all(result["builds"][key]["object_sha256"] == row["object_sha256"]
                                     for key, row in previous["builds"].items()),
            "executables_identical": all(result["builds"][key]["executable_sha256"] == row["executable_sha256"]
                                         for key, row in previous["builds"].items()),
            "negative_control_observations_and_artifacts_identical": True}
    (output / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"builds": len(result["builds"]), "primary_cases": len(primary),
                      "characterization_cases": len(characterization), "all_variants_equal": True,
                      "leak_free_discard_negative_control_detected": True,
                      "register_during_events": result["common_cases"]["register_during"]["events"]}, indent=2))


if __name__ == "__main__":
    main()
