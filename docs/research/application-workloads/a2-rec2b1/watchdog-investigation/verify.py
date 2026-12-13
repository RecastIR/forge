"""Reconcile published observations offline. No build, signal or process launch."""
from collections import Counter, defaultdict
from hashlib import sha256
import gzip
import json
from statistics import median
import sys

from original import ARTIFACT, FIXTURE, HERE, OLD, ROOT, check, digest, read

FOLLOW = HERE.parent / "follow-up"
sys.path.insert(0, str(FOLLOW))
import profile_stats


def distribution(values):
    return [round(f(values), 6) for f in (min, median, max)]


def rows(path):
    with (gzip.open(path) if path.suffix == ".gz" else path.open("rb")) as stream:
        return [json.loads(line) for line in stream]


def suite(name):
    record = read(FOLLOW / "attribution.json")[name]
    raw = rows(FOLLOW / (name + ".jsonl.gz"))
    driver = [r for r in raw if r["script"] == "test_executable.py"]
    check(profile_stats.commands(driver) == record["totals"], name)
    check(profile_stats.commands(driver, True) == record["saved"], "saved subset")
    check(profile_stats.commands([r for r in raw if r["script"] == "generate.py"]) == record["generator"],
          "generator")
    result = {}
    for group in ("all", "saved"):
        part = [r for r in driver if group == "all" or r["case"].endswith(".test_saved_import_dispatch")]
        if not part:
            continue
        tests = [r for r in part if r["kind"] == "test"]
        seconds = record["saved_s"] if group == "saved" else next(
            v for k, v in record["ctest_s"].items() if k != "fixtures")
        commands = [r for r in part if r["kind"] == "command"]
        selected = defaultdict(list)
        for r in commands:
            if "input_hash" in r:
                selected[r["name"], r["input_hash"], r.get("base"), r["exit"]].append(r)
        repeats = {}
        for command in ("forge lift", "executable_contract"):
            clusters = [g for key, g in selected.items() if key[0] == command]
            later = [x for g in clusters for x in g[1:]]
            repeats[command] = dict(keys=len(clusters), later=len(later),
                                    later_s=round(sum(x["seconds"] for x in later), 6))
        native = [r for r in commands if profile_stats.group(r["name"]) == "native"]
        result[group] = dict(tests=len(tests), seconds=seconds, commands=profile_stats.commands(commands),
                             residual=round(seconds - sum(x["seconds"] for x in commands), 6),
                             setup_cleanup=round(sum(x["seconds"] for x in part if x["kind"] == "phase"), 6),
                             native_exits=Counter(str(x["exit"]) for x in native),
                             native_range_s=distribution([x["seconds"] for x in native]), repeats=repeats,
                             longest=[[x["case"].split(".")[-1], x["seconds"]] for x in
                                      sorted(tests, key=lambda x: -x["seconds"])[:5]])
    return result


def durations(r):
    events = r["events"]
    stamps = [r["begin_ns"], *(e[0] for e in events), r["end_ns"]]
    check(stamps == sorted(stamps), "non-monotonic timeline")
    first = {e[1]: e[0] for e in reversed(events)}
    deadlines = {e[2] for e in events if e[1] == "deadline"}
    deadline, = deadlines
    start = deadline - 10_000_000_000
    check(first["registered"] <= start <= first["deadline"] < first["observed"] < deadline, "deadline")
    check([e[2] for e in events if e[1] == "observed"] == [True], "exit observation")
    chunks = [e for e in events if e[1] == "read"]
    check([e[2:] for e in chunks if e[3]] == [["stdout", 8943]]
          and sorted(e[2] for e in chunks if not e[3]) == ["stderr", "stdout"], "unexpected stream pattern")
    check(chunks[-1][0] <= first["wait"] <= first["observed"] <= first["cleanup"] <= first["terminate"]
          <= first["reap"] <= first["reaped"] <= first["absent"] <= first["settled"] <= first["publish"],
          "retirement order")
    return dict(wall=r["end_ns"] - r["begin_ns"], launch=first["launched"] - first["launch"],
                registration=start - first["launched"], first_output=first["read"] - start,
                output_to_eof=chunks[-1][0] - first["read"], wait=first["observed"] - first["wait"],
                watchdog_to_observation=first["observed"] - start, termination_to_reap=first["reaped"] - first["terminate"],
                cleanup_to_publish=first["publish"] - first["cleanup"], publish=first["published"] - first["publish"],
                child_cpu=sum(r["child_us"]) * 1000)


def pretty_hash(data):
    return sha256((json.dumps(data, indent=2) + "\n").encode()).hexdigest()


def campaign(original):
    plan = read(HERE / "plan.json")
    static = read(HERE / "static.json")
    hashes = read(HERE / "local-sha256.json")
    graph = gzip.decompress((HERE / "graph.txt.gz").read_bytes())
    check({x["graph"] for x in static["graphs"].values()} == {sha256(graph).hexdigest()}
          and static["graph_source"] == digest(HERE / "graph.cpp"), "graph drift")
    for local, filename in (("host.jsonl", "first.host.jsonl"), ("remaining.host", "remaining.host.jsonl"),
                            ("preflight.host", "preflight.host")):
        check(hashes[local] == digest(HERE / filename), filename)
    for path, key in plan["sources"].items():
        check(digest(HERE / path) == key, path)
    pairs = rows(HERE / "pairs.jsonl")
    check([p["arm"] for p in pairs] == plan["pairs"] and
          Counter(plan["pairs"]) == {"base": 3, "reviewed": 3, "corrected": 3}, "schedule")
    ids = {plan["campaign"]}
    metrics = defaultdict(list)
    table = []
    last = 0
    for i, p in enumerate(pairs, 1):
        case, suite = p["case"], p["suite"]
        check(pretty_hash(p) == hashes[p["pair"]] and pretty_hash(case) == p["products"]["result.json"],
              "pair or case differs from the original capture")
        arm = static["graphs"][p["arm"]]
        check(p["pair"] == f"{i:02}-{p['arm']}" and p["run_id"] == case["run_id"] == suite["run_id"]
              and case["fixture_id"] == suite["selection"] == FIXTURE and case["build_config"] == "release"
              and p["revision"] == arm["revision"] and case["forge_sha256"] == arm["forge"]
              and case["status"] == suite["status"] == "passed" and suite["executed"] == suite["passed"] == 1
              and case["function_rva"] == "0x7fea" and case["binary_sha256"] == static["fixture"]
              and case["reference"] == original["reference"]
              and p["products"]["analysis.json"] == original["files"]["analysis.json"], p["pair"])
        ids.add(p["run_id"])
        check([r["variant"] for r in p["variants"]] == ["baseline", "o2"], "incomplete pair")
        for r in p["variants"]:
            ids.add(r["id"])
            name = r["variant"]
            v = r["report"]
            c = v["cleanup"]
            check(v == case["variants"][name] and v["run_id"] == p["run_id"] and v["variant"] == name
                  and v["binary_sha256"] == case["binary_sha256"] and v["execution_outcome"] == "completed"
                  and v["native_exit_code"] == c["returncode"] == 0 and v["status"] == "passed"
                  and v["stages"] == dict.fromkeys(("native_compilation", "native_execution", "comparison"), "passed")
                  and c["status"] == "confirmed" and c["direct_reaped"] and c["exit_observed"]
                  and c["group_empty"] and c["group"] > 0 and not c["errors"], r["id"])
            check(r["begin_ns"] > last, "overlap")
            last = r["end_ns"]
            for key in ["native/bin/differential_decimal_pairs", "native/tests/lifted.o"]:
                check(r["files"][key] == original["files"][name + "/" + key], key)
            for key in ("stdout.bin", "stderr.bin"):
                check(r["files"][key] == original["files"]["o2/" + key], key)
            canonical = original["files"]["generated/lifted.ll"]
            expected = canonical if name == "baseline" else original["files"]["o2/native/tests/optimized.ll"]
            check(v["canonical_ir_sha256"] == canonical and v["compiler_ir_sha256"] == expected, "compiler IR")
            if name == "o2":
                check(r["files"]["native/tests/optimized.ll"] == expected, "O2 file")
            values = durations(r)
            for k, ns in values.items():
                metrics[k].append(ns / 1e6)
            table.append([p["pair"], name, *[round(ns / 1e6, 6) for ns in values.values()]])
    check(len(ids) == 28, "duplicate evidence identity")
    return dict(columns=["pair", "variant", *metrics.keys()], milliseconds=table,
                min_median_max_ms={k: distribution(v) for k, v in metrics.items()})


def main():
    old = read(HERE / "original.json")
    check(old["artifact"] == ARTIFACT and old["stopped"]["status"] == "infrastructure_failure", "producer")
    historical = OLD / "windows-x64/release"
    check(old["stopped"]["suite"] == digest(historical / "suite.json")
          and old["stopped"]["files"]["result.json"] == digest(historical / FIXTURE / "result.json")
          and old["earlier"]["suite"] == read(HERE.parent / "differential.json")["release"]["suite_sha256"],
          "producer mismatch")
    for path, key in old["source"].items():
        check(digest(ROOT / path) == key, path)
    history = {}
    for key in ("earlier", "stopped"):
        periods = [(b - a) / 1e9 for a, b, _, _ in old[key]["windows"]]
        history[key] = dict(count=len(periods), min_median_max_s=distribution(periods),
                            over_four=sum(s > 4 for s in periods), total_s=round(sum(periods), 6))
    print(json.dumps(dict(history=history, campaign=campaign(old["stopped"]),
                          suites={k: suite(k) for k in ("console", "corrected", "reviewed")}), indent=2))


if __name__ == "__main__":
    main()
