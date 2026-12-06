#!/usr/bin/env python3
"""Verify this RTP.2b research record set offline, without executing providers.

This checks source/receipt identity, internal observation digests, and the two
bounded metadata/comparison reproducers. It does not rebuild native/PE artifacts
or reacquire proprietary runtimes. Historical evidence uses its own commit.
"""

import argparse
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREFIX = HERE.relative_to(ROOT).as_posix() + "/"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


RECORD = load_module("rtp2b_record", HERE / "reference-record.py")
COMPARE = load_module("rtp2b_compare", HERE / "compare-references.py")
SOURCE = load_module("rtp2b_source_record", HERE / "source-record.py")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(name):
    return json.loads((HERE / name).read_text())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def blob(revision, path):
    require(re.fullmatch(r"[0-9a-f]{40}", revision) is not None, "invalid recorded commit")
    return subprocess.check_output(["git", "cat-file", "blob", f"{revision}:{path}"],
                                   cwd=ROOT, timeout=20)


def producer(name, expected, revision=None, *, windows=False, current=False):
    require(Path(name).name == name, "producer must name a file in this research directory")
    data = blob(revision, PREFIX + name) if revision else (HERE / name).read_bytes()
    forms = {"exact_source_bytes": data}
    if windows:
        require(b"\r\n" not in data, "historical Git input unexpectedly already contains CRLF")
        forms["Windows_checkout_LF_to_CRLF"] = data.replace(b"\n", b"\r\n")
    matches = [label for label, value in forms.items() if sha(value) == expected]
    require(len(matches) == 1, f"producer hash mismatch: {name} at {revision or 'working tree'}")
    if current:
        require((HERE / name).read_bytes() == data,
                f"current producer differs from final evidence revision: {name}")
    return {"file": name, "recorded_sha256": expected, "source_revision": revision,
            "verified_byte_form": matches[0], "current_source_equal": current if revision else True}


def syntax():
    files = []
    for path in sorted(HERE.glob("*.json")):
        json.loads(path.read_text())
        files.append(path.name)
    for path in sorted(HERE.glob("*.py")):
        ast.parse(path.read_text(), filename=path.name)
        files.append(path.name)
    return {"parsed_files": files}


def source_audit():
    receipt = read("current-source-audit.json")
    for row in receipt["source_files"]:
        require(sha(blob(receipt["audited_main"], row["path"])) == row["sha256"],
                f"audited-main source hash mismatch: {row['path']}")
    catalogue = "runtime/include/forge/service_signature.h"
    require(sha(blob(receipt["audited_main"], catalogue)) == receipt["catalogue_recheck"]["file_sha256"],
            "audited catalogue hash mismatch")
    return {"audited_main": receipt["audited_main"], "verified_source_files": len(receipt["source_files"]),
            "method": "git cat-file blob at audited main; current files are not substituted"}


def native_source(path):
    receipt = json.loads(path.read_text())
    producers = [producer(name, expected) for name, expected in receipt["producer_sources"].items()]
    common = receipt["common_observations"]
    expected = SOURCE.observation_digest(common)
    require(expected == receipt["common_observations_sha256"], "native common observation digest mismatch")
    provenance = json.loads((HERE.parent / "runtime-component-sourcing/provenance-stateful.json").read_text())
    configurations = 0
    for name, variant in receipt["variants"].items():
        if name.endswith("-original"):
            require(variant["source_sha256"] == provenance["upstream_implementation"]["sha256"],
                    "native original source differs from authoritative provenance")
        for build in variant["builds"].values():
            require(build["observations_sha256"] == expected and build["observation_count"] == len(common),
                    "native build observation reference mismatch")
            configurations += 1
    for name, run in receipt["sanitizers"].items():
        if run["status"] == "passed":
            require("observations_sha256" in run, f"passed sanitizer has no observations: {name}")
        if "observations_sha256" in run:
            count = run["observation_count"]
            require(type(count) is int and 0 <= count <= len(common),
                    f"invalid sanitizer observation count: {name}")
            require(run["observations_sha256"] == SOURCE.observation_digest(common[:count]),
                    f"sanitizer observation prefix digest mismatch: {name}")
            require(run["matches_common_observations"] is (count == len(common)),
                    f"sanitizer full-observation flag inconsistent: {name}")
            if run["status"] == "passed":
                require(count == len(common), f"passed sanitizer has incomplete observations: {name}")
    require(all(row["detected"] for row in receipt["negative_controls"].values()),
            "an expected source negative control was not detected")
    return {"file": path.name, "producers": producers, "configurations": configurations,
            "common_observations": len(common), "observation_sha256": expected,
            "sanitizer_statuses": {name: row["status"] for name, row in receipt["sanitizers"].items()},
            "function_type_detector_outcomes": {
                name: {key: row[key] for key in ("status", "expectation_met", "returncode", "executed")
                       if key in row}
                for name, row in receipt["function_type_checks"].items()},
            "recorded_clean_replay": receipt.get("clean_replay"),
            "generated_object_executable_bytes_rehashed": False,
            "scope": "producer and retained-observation integrity; replay booleans are retained claims, native binaries are not rebuilt or re-executed"}


def matched_native():
    receipt = read("native-reference-results.json")
    producers = [producer(name, expected) for name, expected in receipt["inputs"].items()]
    COMPARE.validate_native(receipt)
    fixture = (HERE / "reference-fixture.c").read_text()
    markers = receipt["slice_markers"]
    start, end = markers["start_inclusive"], markers["end_exclusive"]
    require(fixture.count(start) == fixture.count(end) == 1, "ambiguous native corpus slice")
    require(sha(fixture[fixture.index(start):fixture.index(end)].encode()) == receipt["corpus_slice_sha256"],
            "native corpus slice differs from authoritative reference fixture")
    control = receipt["negative_controls"]["leak_free_discard_of_callback_created_batch"]
    require(RECORD.digest(control["events"]) == control["observation_sha256"], "mutant event digest mismatch")
    baseline = receipt["common_cases"][control["case"]]
    require(control["baseline_observation_sha256"] == baseline["observation_sha256"],
            "mutant baseline identity mismatch")
    resources = control["native_resources"]
    require(control["detected"] and control["exit_code"] == 0 and resources["live"] == 0 and
            resources["held_locks"] == 0 and control["events"] != baseline["events"],
            "leak-free semantic negative control did not establish its stated result")
    return {"producers": producers, "configurations": len(receipt["builds"]),
            "cases_per_configuration": len(receipt["common_cases"]),
            "corpus_slice_sha256": receipt["corpus_slice_sha256"],
            "leak_free_negative_control": "event mismatch independently verified with normal exit and zero live resources"}


def pe_record(path):
    receipt = json.loads(path.read_text())
    checked = producer("pe-probe.py", receipt["script_sha256"])
    prior = json.loads((HERE.parent / "runtime-component-sourcing/stateful-evidence.json").read_text())
    baseline = prior["variants"]["v12"]
    require(receipt["source_sha256"] == baseline["source_sha256"], "PE input source differs from RTP.1a")
    if receipt["build_mode"] == "RTP.1a-pinned-LLVM-mingw-header-and-import-closure":
        require(receipt["pe"]["sha256"] == baseline["pe"]["sha256"], "pinned PE hash differs from RTP.1a")
        require(receipt["pe"]["imports"] == baseline["pe"]["imports"], "pinned PE import closure changed")
    return {"file": path.name, "producer": checked, "artifact_sha256": receipt["pe"]["sha256"],
            "build_mode": receipt["build_mode"], "forge_translation": receipt["forge_translation"],
            "scope": "producer and existing-authority identity consistency; PE artifact bytes are not rebuilt or redistributed"}


def reference(name, *, final):
    compact = read(name)
    receipt = RECORD.hydrate(compact)
    producers = [producer(path, expected, receipt["source_sha"],
                          windows=receipt["backend"] == "windows", current=final)
                 for path, expected in receipt["inputs"].items()]
    if final:
        COMPARE.validate_reference(receipt)
    return {"file": name, "source_revision": receipt["source_sha"], "status": receipt["status"],
            "children": len(receipt["cases"]), "producers": producers,
            "original_file_sha256": compact.get("record_encoding", {}).get("original_file_sha256"),
            "scope": "historical inputs verified at their recorded commit; final inputs also match current sources"}


def windows_partial_replay():
    earlier = RECORD.hydrate(read("windows-attempt-2.json"))
    final = RECORD.hydrate(read("windows-reference.json"))
    run_ids = [row["workflow"]["GITHUB_RUN_ID"] for row in (earlier, final)]
    require(all(run_ids) and run_ids[0] != run_ids[1], "Windows captures are not independent jobs")
    require(earlier["backend"] == final["backend"] == "windows", "unexpected replay backend")
    require(earlier["inputs"]["reference-fixture.c"] == final["inputs"]["reference-fixture.c"],
            "Windows replay fixture source changed")
    require(earlier["environment"] == final["environment"], "Windows replay environment changed")
    require(earlier["producer"] == final["producer"],
            "Windows replay compiler, headers, flags or fixture artifact identity changed")
    require(earlier["producer"]["builds"].keys() == {"O0", "O2"}, "missing replay fixture build")
    require(earlier["runtime_files"] and earlier["runtime_files"] == final["runtime_files"],
            "Windows replay runtime hashes, sizes or export identities changed")
    require(len(earlier["cases"]) == 11 and earlier["cases"].keys() <= final["cases"].keys(),
            "unexpected partial Windows replay coverage")
    children = {}
    for key, left in earlier["cases"].items():
        right = final["cases"][key]
        difference = COMPARE.difference(left, right)
        require(difference["equal"] and left["events"] == right["events"] and
                left["classification"] == right["classification"],
                f"partial Windows replay differs: {key}")
        children[key] = {"classification": left["classification"], "exit_code": left["exit_code"],
                         "complete": COMPARE.complete(left),
                         "semantic_sha256": difference["left_projection_sha256"]}
    return {"run_ids": run_ids, "matched_children": len(children), "children": children,
            "fixture_source_sha256": earlier["inputs"]["reference-fixture.c"],
            "fixture_artifacts": {name: {"sha256": row["sha256"], "bytes": row["bytes"]}
                                  for name, row in earlier["producer"]["builds"].items()},
            "runtime_files": earlier["runtime_files"],
            "scope": "eleven overlapping children from independent jobs, with identical identity/semantic events, exit status and stderr; a partial replay, not a second full 56-child capture or the separate O0/O2 comparison"}


def full_reference_replay(backend):
    first = RECORD.hydrate(read(f"{backend}-reference.json"))
    replay = RECORD.hydrate(read(f"{backend}-reference-replay.json"))
    COMPARE.validate_reference(first)
    COMPARE.validate_reference(replay)
    run_ids = [row["workflow"]["GITHUB_RUN_ID"] for row in (first, replay)]
    require(all(run_ids) and run_ids[0] != run_ids[1], "reference replay used the same job")
    require(first["backend"] == replay["backend"] == backend, "unexpected replay backend")
    for field in ("inputs", "producer", "runtime_files", "runtime_inventory", "status",
                  "optimization_comparisons", "abnormal_characterizations", "observation_sha256"):
        require(first[field] == replay[field], f"{backend} replay changed {field}")
    require(first["runtime_files"], "reference replay omitted runtime identity")
    for key, left in first["cases"].items():
        right = replay["cases"][key]
        require(COMPARE.difference(left, right)["equal"] and left == right,
                f"{backend} full child replay differs: {key}")
    before, after = first["environment"], replay["environment"]
    environment_changes = {key: {"first": before.get(key), "replay": after.get(key)}
                           for key in sorted(before.keys() | after.keys())
                           if before.get(key) != after.get(key)}
    return {"backend": backend, "run_ids": run_ids,
            "source_revisions": [row["source_sha"] for row in (first, replay)],
            "capture_status": first["status"], "matched_children": len(first["cases"]),
            "full_child_records_sha256": RECORD.digest(first["cases"]),
            "compiler_headers_builds_sha256": RECORD.digest(first["producer"]),
            "runtime_files_sha256": RECORD.digest(first["runtime_files"]),
            "environment_equal": not environment_changes, "environment_changes": environment_changes,
            "scope": "full independent-job replay of all 56 child records, including raw stdout identity, all events, exact exit/completion/outcome and stderr; fixture/compiler/header/build/runtime artifacts match, environment differences are listed separately, O0/O2 comparisons are a separate check"}


def composition():
    receipt = read("composition-results.json")
    checked = producer("composition-validator.py", receipt["script_sha256"])
    replay = subprocess.check_output([sys.executable, "-B", HERE / "composition-validator.py"],
                                     cwd=ROOT, timeout=30)
    require(replay == (HERE / "composition-results.json").read_bytes(), "composition replay differs")
    return {"producer": checked, "replay": "byte-identical", "cases": len(receipt["cases"])}


def comparison(directory):
    receipt = read("reference-comparison.json")
    for value in receipt["inputs"].values():
        require(sha((HERE / value["file"]).read_bytes()) == value["sha256"],
                f"comparison input changed: {value['file']}")
    for name, expected in receipt["scripts"].items():
        producer(name, expected)
    for key, value in receipt["comparison_pool"].items():
        require(RECORD.digest(value) == key, "comparison detail digest mismatch")
    output = directory / "comparison-replay.json"
    subprocess.run([sys.executable, "-B", HERE / "compare-references.py",
                    "--windows", HERE / "windows-reference.json", "--wine", HERE / "wine-reference.json",
                    "--native", HERE / "native-reference-results.json", "--output", output],
                   cwd=ROOT, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    require(output.read_bytes() == (HERE / "reference-comparison.json").read_bytes(),
            "final comparison replay differs")
    return {"replay": "byte-identical", "pool_entries": len(receipt["comparison_pool"])}


def upstream_source(root):
    receipt = read("reference-source-audit.json")
    actual = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True, timeout=20).strip()
    require(actual == receipt["source_commit"], "optional MinGW checkout has wrong revision")
    for path, expected in receipt["files"].items():
        require(sha((root / path).read_bytes()) == expected, f"optional upstream source mismatch: {path}")
    provenance = json.loads((HERE.parent / "runtime-component-sourcing/provenance-stateful.json").read_text())
    implementation = provenance["upstream_implementation"]
    require(sha((root / implementation["path"]).read_bytes()) == implementation["sha256"],
            "optional upstream implementation hash mismatch")
    return {"revision": actual, "additional_contract_source_files": len(receipt["files"]),
            "implementation_sha256": implementation["sha256"], "downloads": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--darwin-native", type=Path, help="optional compact native-probe receipt")
    parser.add_argument("--darwin-pe", type=Path, help="optional pe-probe receipt")
    parser.add_argument("--mingw", type=Path, help="optional already-present pinned v12 checkout")
    args = parser.parse_args()
    require(not args.output.exists(), f"refusing to overwrite {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    checks = []

    def check(name, function):
        try:
            checks.append({"check": name, "status": "passed", "details": function()})
        except Exception as error:
            checks.append({"check": name, "status": "failed", "error_type": type(error).__name__,
                           "error": str(error)})

    check("JSON and Python syntax", syntax)
    check("audited main source identities", source_audit)
    for name in ("native-linux-gcc.json", "native-linux-clang.json"):
        check(name, lambda name=name: native_source(HERE / name))
    check("matched native corpus and negative control", matched_native)
    check("original PE identity", lambda: pe_record(HERE / "pe-original.json"))
    for name in ("windows-attempt-1.json", "windows-attempt-2.json", "windows-reference.json", "wine-reference.json"):
        check(name, lambda name=name: reference(name, final=name.endswith("-reference.json")))
    check("partial Windows independent-job replay", windows_partial_replay)
    for backend in ("windows", "wine"):
        name = f"{backend}-reference-replay.json"
        check(name, lambda name=name: reference(name, final=True))
        check(f"full {backend} independent-job replay", lambda backend=backend: full_reference_replay(backend))
    check("composition metadata replay", composition)
    with tempfile.TemporaryDirectory(prefix="rtp2b-records-", dir=args.output.parent) as directory:
        check("final semantic comparison replay", lambda: comparison(Path(directory)))
    optional = []
    darwin_native = args.darwin_native or HERE / "native-darwin.json"
    darwin_pe = args.darwin_pe or HERE / "pe-darwin.json"
    for label, path, function, explicit in (
            ("Darwin native", darwin_native, native_source, args.darwin_native is not None),
            ("Darwin PE", darwin_pe, pe_record, args.darwin_pe is not None)):
        if path.exists() or explicit:
            check(label + " record", lambda path=path, function=function: function(path))
            optional.append({"record": path.name, "status": "checked_as_listed_above"})
        else:
            optional.append({"record": path.name, "status": "not_checked_missing"})
    context = HERE / "darwin-context.json"
    if context.exists():
        check("Darwin host context syntax", lambda: {
            "fields": list(json.loads(context.read_text())), "sha256": sha(context.read_bytes()),
            "scope": "context parsed only; native/PE producer integrity is checked independently"})
        optional.append({"record": context.name, "status": "checked_as_listed_above"})
    else:
        optional.append({"record": context.name, "status": "not_checked_missing"})
    if args.mingw:
        check("optional pinned upstream source", lambda: upstream_source(args.mingw))
    result = {"schema_version": 1, "scope": "offline RTP.2b source and receipt integrity verification",
              "status": "passed" if all(row["status"] == "passed" for row in checks) else "failed",
              "checks": checks, "optional_records": optional,
              "limits": ["does not rebuild or execute native/PE providers or rerun Windows/Wine/Darwin experiments",
                         "proprietary runtime and omitted generated artifact bytes are not present for local rehashing",
                         "external upstream source records remain under their authoritative RTP.1a provenance",
                         "sanitizer failures/blocked stages remain reported outcomes, not converted into passes",
                         "verification does not establish production guest-provider qualification"]}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "checks": len(checks),
                      "failed": [row["check"] for row in checks if row["status"] != "passed"],
                      "output": str(args.output)}))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
