"""Reopen attempt 1 of the A2.REC.1 campaign. Run from the Forge checkout with Python 3.12."""
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
import sys
from xml.etree import ElementTree

sys.path.insert(0, str(Path("tools").resolve()))
sys.path.insert(0, str(Path("tests/differential/reference").resolve()))
import host_evidence
import native_oracles
from execution_retirement import native_run


if len(sys.argv) != 2:
    sys.exit("usage: verify.py EXTRACTED_EVIDENCE")

ROOT = Path(sys.argv[1]).resolve()
API = ROOT / "campaign"
PRE = ROOT / "preflight"
ART = ROOT / "artifacts"
RUN = 49019439309
CANDIDATE = "570a1635b45196a3de51fbc4cb237cc06d615189"
TRIGGER = "1629e108b1510e8ff3efa074a1fecf969e3b61f0"
PRODUCER = "eea828987befec3327db63cbe03960076b18e428"
TREE = "3f624affba95a272b9c95e3e770a50dc20633f09"
MAIN = "137e807786a8c94cd017415fd80c4fbf3cadbdb3"
IDENTITY = f"{RUN}-1-{PRODUCER}"
POLICY = json.loads(Path("docs/research/compilation-validation/ci6c3/preflight.json").read_bytes())


def check(test, reason):
    if not test:
        raise ValueError(reason)


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=native_oracles.process.unique)


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def seconds(begin, end):
    return int((datetime.fromisoformat(end) - datetime.fromisoformat(begin)).total_seconds())


def preflight():
    proof = read(PRE / "review.json")
    check((proof["main"], proof["candidate"], proof["tree"]) == (MAIN, CANDIDATE, TREE), "inputs")
    for rev, parents, path in [(proof["preflight_merge"], MAIN + " " + CANDIDATE, PRE / "merge.commit"),
                               (TRIGGER, CANDIDATE, PRE / "trigger.commit"),
                               (PRODUCER, MAIN + " " + TRIGGER, API / "merge.commit")]:
        check(git("hash-object", "-t", "commit", str(path)) == rev, "commit digest")
        data = path.read_text().split("\n\n", 1)[0].splitlines()
        check(data[0] == "tree " + TREE and [s[7:] for s in data if s.startswith("parent ")]
              == parents.split(), "commit ancestry")
    check(git("rev-parse", CANDIDATE + "^{tree}") == git("rev-parse", PRODUCER + "^{tree}") == TREE,
          "producer tree")
    check(git("merge-base", MAIN, CANDIDATE) == MAIN, "integration base")
    for line in (API / "policy-tree.tsv").read_text().splitlines():
        fields, path = line.split("\t")
        oid = fields.split()[2]
        check(oid == git("rev-parse", PRODUCER + ":" + path) ==
              git("rev-parse", "4229677841f8036888e3594e48a7541e592ee59c:" + path), path)
    check(proof["ordinary"] == POLICY["mandatory_selections"][:19] and
          proof["managed"] == POLICY["mandatory_selections"][19:] and
          proof["watchdogs_seconds"] == POLICY["watchdogs_seconds"], "claim or watchdog change")
    states = {"in_progress", "queued", "pending", "requested", "waiting"}
    queues = read(PRE / "launch-queues.json")
    check(len(queues) == 10 and all(q["count"] == 0 and not q["ids"] for q in queues)
          and {(q["repo"], q["status"]) for q in queues} ==
          {(r, s) for s in states for r in ("RecastIR/forge", "RecastIR/forge-compat")}, "queue check")
    for name in ("structural", "historical"):
        report = read(PRE / (name + ".json"))
        check(not report["validation_failures"] and not report["contract_changes_requiring_review"]
              and len(report["forms"]) == 32 and len(report["observation_contracts"]) == 29, name)


def campaign():
    run = read(API / "run.json")
    check(run["id"] == RUN and run["run_attempt"] == 1 and run["event"] == "pull_request"
          and run["path"] == ".github/workflows/ci.yml" and run["head_sha"] == TRIGGER
          and run["status"] == "completed" and run["pull_requests"][0]["number"] == 119, "run")
    records = read(API / "jobs.json")
    jobs = {j["name"]: j for j in records["jobs"]}
    check(len(jobs) == len(records["jobs"]) == records["total_count"] == 16 and
          set(jobs) == set(POLICY["mandatory_jobs"]), "job inventory")
    observed = {}
    for name, j in sorted(jobs.items()):
        check(j["run_id"] == RUN and j["run_attempt"] == 1 and j["head_sha"] == TRIGGER, name)
        row = dict(id=j["id"], result=j["conclusion"], labels=j["labels"])
        if j["conclusion"] != "skipped":
            log = ROOT / "logs" / (name + ".log")
            check(PRODUCER.encode() in log.read_bytes(), name + " integration")
            row.update(assigned_seconds=seconds(j["started_at"], j["completed_at"]),
                       queued_seconds=seconds(j["created_at"], j["started_at"]))
        observed[name] = row
    mac = [row for name, row in observed.items() if name.startswith("macos-")]
    check(len(mac) == 3 and all(row["labels"] == ["macos-26"] for row in mac), "runner labels")
    check({name for name, row in observed.items() if row["result"] == "skipped"}
          == {"legacy-windows-capture", "wine-query-capture"}, "skipped job set")
    check(run["conclusion"] == "success" and
          sum(row["result"] == "success" for row in observed.values()) == 14, "job outcomes")
    overlaps = read(API / "overlap.json")
    check([r["id"] for repo in overlaps.values() for r in repo] == [RUN], "other runs in allocation")
    triggers = read(API / "trigger-runs.json")
    check(triggers["total_count"] == 1 and triggers["workflow_runs"][0]["id"] == RUN
          and triggers["workflow_runs"][0]["run_attempt"] == 1, "trigger inventory")
    return dict(conclusion=run["conclusion"], jobs=observed,
                results=dict(Counter(row["result"] for row in observed.values())),
                all_16_succeeded=all(row["result"] == "success" for row in observed.values()),
                elapsed_seconds=seconds(run["created_at"], run["updated_at"]),
                assigned_seconds=sum(row.get("assigned_seconds", 0) for row in observed.values()),
                mac_assigned_seconds=sum(row.get("assigned_seconds", 0) for row in mac),
                mac_queue_seconds=sum(row.get("queued_seconds", 0) for row in mac))


def artifacts():
    api = read(API / "artifacts.json")
    verified = read(API / "verified.json")
    ids = {a["id"]: a for a in api["artifacts"]}
    check(len(ids) == len(verified) == api["total_count"], "artifact count")
    for row in verified:
        item = ids.pop(row["id"])
        check(item["workflow_run"]["id"] == RUN and item["name"] == row["name"]
              and item["digest"] == "sha256:" + row["sha256"]
              and item["size_in_bytes"] == row["bytes"], row["name"])
        files = [p for p in (ART / row["name"]).rglob("*") if p.is_file()]
        check(len(files) == row["files"] and sum(p.stat().st_size for p in files) ==
              row["extracted_bytes"], row["name"])
    return dict(count=len(verified), zip_bytes=sum(v["bytes"] for v in verified),
                files=sum(v["files"] for v in verified))


def native(preset):
    release = preset == "release"
    folder = ART / ("diagnostics-presets-a1" if release else "native-timings-" + preset + "-a1")
    xml, = folder.rglob("required-tests.xml")
    folder = xml.parent
    tests = read(folder / "inventory.json")["tests"]
    cases = ElementTree.parse(xml).findall(".//testcase")
    commands = native_oracles.configured_commands(tests, preset)
    check(sorted(c.get("name") for c in cases) == sorted(t["name"] for t in tests)
          and len(cases) == POLICY["presets"][preset] and
          all(c.get("status") == "run" and not any(c.find(tag) is not None
              for tag in ("skipped", "failure", "error")) for c in cases), preset + " JUnit")
    timings, receipts = native_oracles.process.results(cases, release=release, commands=commands,
                                                       run=IDENTITY, preset=preset)
    retirement, = (folder / "exec-retirement").glob("run-*")
    evidence = native_run(retirement)
    check(len(evidence["records"]) == 36 and evidence["producer"]["revision"] == PRODUCER and
          evidence["producer"]["test_run_id"] == IDENTITY and evidence["producer"]["tree"] == TREE and
          evidence["manifest_sha256"] == receipts["process"]["artifact"], "retirement records")
    if not release:
        host_evidence.verify(folder, preset, "macos-26", "baseline", IDENTITY, PRODUCER)
    return dict(ctests=len(cases), times=timings, combined_seconds=round(sum(timings.values()), 6),
                retirement_records=len(evidence["records"]), commands=len(commands),
                terminal=receipts, fixture_seconds=next(float(c.get("time")) for c in cases
                                                       if c.get("name") == "fixtures"))


def products():
    preset = ART / "quality-presets-a1"
    policy = read(preset / "producer.json")
    host_evidence.verify(preset, "presets", "macos-26", "baseline", IDENTITY,
                         PRODUCER, stages=policy["stages"])
    check(set(policy["stages"].values()) == {"success"}, "preset stages")
    analysis = read(preset / "analysis.json")
    check(analysis["run_id"] == IDENTITY and analysis["revision"] == PRODUCER and
          analysis["base"] == MAIN and analysis["complete"], "macOS analysis")
    fixture_id, = [str(item["id"]) for item in read(API / "verified.json")
                   if item["name"] == "windows-x64-inputs"]
    results = {}
    for config, role in (("release", "dev"), ("negative", "dev"), ("debug", "sanitize")):
        suite = read(ART / ("macos-arm64-differential-" + config + "-a1") / "suite.json")
        host = read(ART / ("native-timings-" + role + "-a1") / "producer.json")
        check(suite["run_id"] == IDENTITY and suite["fixture_artifact_id"] == fixture_id
              and suite["native_tools"] == {k: p["sha256"] for k, p in host["products"].items()},
              config + " differential input binding")
        if config == "negative":
            results[config] = dict(Counter(r["status"] for r in suite["tests"]))
        else:
            results[config] = {k: suite[k] for k in ("executed", "passed", "status", "uncovered", "blocked")}
    return dict(fixture_id=fixture_id, suites=results, lint_units=len(analysis["commands"]),
                stages=policy["stages"])


def decisions():
    log = (ROOT / "logs/regression-gate.log").read_text()
    values = re.findall(r"   JOBS: (\{.*?^\})$", log, re.M | re.S)
    check(len(values) == 1, "aggregate needs")
    needs = json.loads(values[0])
    jobs = read(API / "jobs.json")["jobs"]
    check(len(needs) == 15 and all(needs[j["name"]]["result"] == j["conclusion"]
          for j in jobs if j["name"] != "regression-gate"), "aggregate job outcomes")
    selection = read(API / "capture-selection.json")
    stages = needs["macos-dev"]["outputs"]
    for flag, choice in selection.items():
        changes = git("diff", "--name-only", MAIN, PRODUCER, "--", *choice["paths"]).splitlines()
        check(choice["changes"] == changes and str(bool(changes)).lower() == stages[flag],
              "path filter " + flag)
    check(set(selection) == {"capture_requested", "query_requested"}
          and all(stages[k] == "false" for k in selection), "capture decisions")
    return {key: stages[key] for key in selection}


def gate():
    folder = ART / "regression-coverage"
    coverage = read(folder / "coverage.json")
    check(coverage["revision"] == PRODUCER and coverage["run_id"] == IDENTITY, "aggregate identity")
    ordinary = read(folder / "qualification.json")
    managed = read(folder / "cpu3e-memory-events.json")
    wanted = POLICY["mandatory_selections"]
    admission = ordinary["acceptance"]
    check(set(admission["required_claims"]) == set(wanted[:19]), "ordinary selections")
    claims = {item["id"]: item["status"] for item in admission["claims"]}
    check(set(claims) == set(wanted[:19]), "ordinary outcomes")
    memory = {item["id"]: item["status"] for item in managed["forms"] if item["id"] in wanted[19:]}
    check(set(memory) == set(wanted[19:]), "managed outcomes")
    cases = Counter(r["config"] for r in coverage["cases"] if r.get("executed") and r["status"] == "passed")
    negatives = Counter(r["status"] for r in coverage["negative_tests"]["tests"])
    independent = read(folder / "cpu3c-independent.json")
    control = read(folder / "cpu3c-failure-control.json")
    check(not independent["validation_failures"] and not control["validation_failures"] and
          independent["evidence"]["incomplete"] is False and control["evidence"]["incomplete"] is True and
          next(r["status"] for r in control["forms"] if r["id"] == "x86-64.mov.ah-dl.leaf") == "failed",
          "independent execution or failure control")
    check(admission["status"] == coverage["ordinary_gate"] == coverage["gate"] == "passed"
          and not coverage["errors"] and not ordinary["validation_failures"]
          and not managed["validation_failures"], "gate outcome")
    check(len(admission["claims"]) == 19 and len(memory) == 5
          and set(claims.values()) == set(memory.values()) == {"qualified"}, "claim outcomes")
    check(cases == {"debug": 82, "release": 82} and negatives == {"passed": 26},
          "positive or negative case counts")
    check(set(coverage["producers"]) == {"debug", "release", "negative"}
          and all(p["run_id"] == IDENTITY for p in coverage["producers"].values()),
          "aggregate product identity")
    return dict(ordinary=claims, managed=memory, ordinary_acceptance=admission["status"],
                ordinary_validation_failures=ordinary["validation_failures"],
                managed_validation_failures=managed["validation_failures"],
                gate=coverage["gate"], ordinary_gate=coverage["ordinary_gate"], errors=coverage["errors"],
                passed_cases=dict(cases), negative_tests=dict(negatives))


if __name__ == "__main__":
    preflight()
    report = dict(candidate=CANDIDATE, main=MAIN, producer=PRODUCER, tree=TREE, run=IDENTITY,
                  workflow=campaign(), artifacts=artifacts(),
                  native={name: native(name) for name in ("dev", "sanitize", "release")},
                  coverage=gate(), differential=products(), capture_flags=decisions())
    # Reproducing an incomplete allocation must retain its two missing job outcomes.
    check(report["workflow"]["all_16_succeeded"] is False, "strict job requirement")
    print(json.dumps(report, indent=2, sort_keys=True))
