"""Retained application artifacts at their own revisions. Never join attempts."""
from collections import Counter
from contextlib import redirect_stdout
import csv
from io import StringIO
import json
from types import SimpleNamespace

import dispatch
from generations import FIXTURE, FIXTURE_ID, FOLLOW, NEGATIVE_RUN, RELEASE_RUN, STAGES, WATCH
from origins import CRT, INT, NEXT, PARENT, check, encode, imports, module, sha


def read(path):
    return json.loads(path.read_bytes())


def controls(folder):
    library, suite = dispatch.definitions(folder)
    root = folder / "parent"
    original = read(root / FOLLOW / "controls.json")
    paths = [library.FROZEN, library.SUCCESSORS, root / PARENT / "controls.py",
             root / "tests/fixtures/executable-saved-import.s"]
    paths += [root / INT / f for f in ("saved_import.py", "test_imports.py", "test_executable.py", "stricmp_fixture.py")]
    for path in paths:
        check(sha(path.read_bytes()) == original["inputs_sha256"][path.name], path.name)
    positions = Counter()
    for group, mode, rule in dispatch.control_rules(library):
        row = original[group][positions[group]]
        positions[group] += 1
        site = row["site"]
        check(row["case"] == mode and row["code"] == rule["code"] and row["stage"] == rule["stage"], mode)
        check(not rule["pe"] or row["sha256"] == rule["pe"], mode)
        check(not rule["site"] or site == rule["site"], mode)
        check((site in row["bindings"]) == rule["bound"] and (site in row["published"]) == rule["complete"], mode)
        check(original["executable_contract_bases"] == rule["bases"], mode)
        if rule["reason"]:
            check(row["previous_output_preserved"] and rule["reason"] in row["diagnostic"], mode)
        else:
            check(row["target_qword_lookups"] >= 2, mode)
        if "original_baseline_O2" in row:
            check(row["original_baseline_O2"] == {base: [255, 255] for base in rule["bases"]}, mode)
    check(positions.total() == 52 and all(len(original[k]) == n for k, n in positions.items()), "controls")
    omissions = read(root / FOLLOW / "omissions.json")
    for file, digest in omissions["sources"].items():
        check(sha((root / file).read_bytes()) == digest, file)
    rows = omissions["results"]
    rules = dict(dispatch.omission_rules(suite))
    check(list(rows) == list(rules) and len(rows) == 13, "omissions")
    for key, rule in rules.items():
        record = rows[key]
        check(rule["modified"] == record["modified_sha256"], key)
        if rule["images"]:
            names, reason = rule["images"]
            check([x["fixture"] for x in record["cases"]] == names and all(
                x["ordinary"] == reason and x["mutant"] == "published" for x in record["cases"]), key)
        else:
            check(record["contract_failure"] == rule["failure"], key)
    return dict(controls=dict(positions), omissions=list(rows), source_files=len(paths),
                unavailable=["native products", "raw mutation streams"])


def early(folder, work):
    root = folder / "parent"
    with imports(root):
        owner = module(root / CRT / "receipts.py", "crt_pinned")
        initial = owner.verify(read(root / CRT / "native/receipts.json"))
        later = owner.verify(read(root / PARENT / "crt.json"))
        check(initial != later, "distinct runtime reports")
        for preset in later:
            raw = (root / CRT / "native/observations.bin.gz").read_bytes()
            check(sha(owner.gzip.decompress(raw)) == later[preset]["observations"], "service ABI")
    historical = read(root / PARENT / "dispatch.json")
    stages = {}
    for preset, row in zip(("dev", "sanitize", "release"), historical, strict=True):
        names = work.tallies[preset + "/ctest"]["selected"]
        observed = sorted(r["identity"]["label"] for r in work.rows.values() if
                          r["identity"]["lane"] == preset+"/native_executable" and r["identity"]["kind"] == "dispatch")
        check(row["tests"] == len(names) and set(row["incomplete"]) <= set(names), preset)
        check(row["normal"] == 60 and row["guard_faults"] == 4 and
              sha("\n".join(observed).encode()) == row["rows_sha256"], "saved aggregate "+preset)
        stages[preset] = dict(passed=row["tests"]-len(row["incomplete"]), total=len(names),
                              incomplete=row["incomplete"], junit_reopened=False)
    check([r["passed"] for r in stages.values()] == [85, 88, 7], "early totals")
    progress, = read(root / FOLLOW / "old-progress.json").values()
    check(progress["pending"] == {"558": [progress["last_us"], "guest"]}, "unfinished prior process")
    return {"crt": dict(first=sha(encode(initial)), second=sha(encode(later)), returns=4120, faults=4),
            "early": stages, "prior-progress": dict(pending=558, settlement="UNCONFIRMED")}


def stages(folder):
    root = folder / "parent"
    release = root / STAGES / "windows-x64/release"
    negative = root / STAGES / "negative-tests"
    with imports(root):
        import coverage_report as coverage
        names = {m.case["id"] for m in coverage.diff.load_catalog()}
        errors = []
        suite, index = coverage.suite_index(release, "release", RELEASE_RUN, names, errors)
        absent = sorted(k+"/result.json" for k in names if k != FIXTURE)
        check(errors == [f"release result files: missing {absent}, unexpected []"] and len(absent) == 99,
              "historical result coverage")
        check(suite["schema_version"] == 1 and suite["status"] == "failed" and
              suite["fixture_artifact_id"] == FIXTURE_ID and index[FIXTURE]["status"] == "infrastructure_failure"
              and [suite[k] for k in ("passed", "executed", "uncovered", "blocked")] == [81, 82, 16, 2], "suite")
        item = read(release / FIXTURE / "result.json")
        a, b = [item["variants"][k] for k in ("baseline", "o2")]
        check(item["schema_version"] == 2 and item["status"] == index[FIXTURE]["status"]
              and item["run_id"] == RELEASE_RUN and item["fixture_id"] == FIXTURE, "original case")
        check(a["execution_outcome"] == "timeout" and a["stages"]["comparison"] == "not_run" and
              a["native_process_status"] is None and a["cleanup"]["status"] == "confirmed" and
              a["cleanup"]["direct_reaped"] and a["cleanup"]["group_empty"] and a["cleanup"]["returncode"] == -9
              and b["status"] == "passed" and b["stages"]["comparison"] == "passed", "Release failure")
        binding = SimpleNamespace(native_tools=suite["native_tools"], fixture_artifact_id=FIXTURE_ID)
        report = coverage.inspect_negative(negative, NEGATIVE_RUN, binding)
        check(report["schema_version"] == 1 and len(report["tests"]) == 26, "original negative")
    with imports(root, WATCH, FOLLOW):
        watch = module(root / WATCH / "verify.py", "watch_replay")
        with redirect_stdout(StringIO()) as buf:
            watch.main()
        analysis = json.loads(buf.getvalue())
        times = analysis["campaign"].pop("milliseconds")
        check(analysis == read(root / WATCH / "summary.json"), "watchdog campaign")
    pairs = list(map(json.loads, (root / WATCH / "pairs.jsonl").read_bytes().splitlines()))
    check(len(pairs) == 9 and len({p["run_id"] for p in pairs}) == len(pairs) and
          all(p["run_id"] != RELEASE_RUN and p["case"]["status"] == "passed" for p in pairs), "serial reruns")
    return dict(release=dict(semantic="failed", completeness="incomplete", claimed_passed=81, executed=82,
                             missing_results=len(absent), fixture=FIXTURE, baseline="timeout", comparison="not_run",
                             cleanup="producer-confirmed", cleanup_exit=-9, o2="passed", settlement="unassessed"),
                negative=dict(schema=1, tests=26, invocation_history=False),
                pairs=dict(runs=[dict(arm=p["arm"], revision=p["revision"], run=p["run_id"]) for p in pairs],
                           timings=sha(encode(times)), variants=2*len(pairs), replacement_credit=False))


def successor(folder):
    tables = Counter()
    seen = set()
    for row in csv.DictReader((folder / "jump" / NEXT / "tables.csv").read_text().splitlines()):
        key = row["image"], row["jump_rva"], row["table_rva"]
        index = int(row["index"])
        delta = int(row["signed_rel32"])
        check(key[0] in ("Debug", "Release") and (key, index) not in seen and
              -(1 << 31) <= delta < 1 << 31 and int(key[2], 16)+delta == int(row["target_rva"], 16), key)
        seen.add((key, index))
        tables[key] += 1
    check(tables.total() == 403 and all((k, i) in seen for k, n in tables.items() for i in range(n)), "table slots")
    return dict(tables=len(tables), slots=tables.total(), verified="retained indexing and arithmetic",
                development_only=True, original_images="unavailable")
