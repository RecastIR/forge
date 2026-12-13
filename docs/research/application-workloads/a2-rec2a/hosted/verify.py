"""Replay the hosted owner checks for PR #121 from a clean checkout of the tested merge."""
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
from xml.etree import ElementTree

sys.path.insert(0, str(Path("tools").resolve()))
sys.path.insert(0, str(Path("tests/differential/reference").resolve()))
import dynamic_tls
import execution_retirement as retirement
import matherr
import native_oracles

if len(sys.argv) != 2:
    sys.exit("usage: verify.py EXTRACTED_EVIDENCE")


BASE = "02fd39b6a05bc034179c6054aa9e26334de2f6ac"
HEAD = "c09ad8aa238974145aa67b28e3dfc98c884789d2"
TREE = "48ab66335efed04217205744513b47c978ac2c1a"
TRIGGER = "24db486947fa275e4c082734e2067a2250132988"
MERGE = "c8eb38a8771b94e9851532f9d7c9035eab4ec362"
RUN = 49041155141
IDENTITY = f"{RUN}-1-{MERGE}"
ROOT = Path(sys.argv[1]).resolve()
PRE = ROOT / "preflight"
API = ROOT / "campaign"
ART = ROOT / "artifacts"
POLICY = Path("docs/research/compilation-validation/ci6c3/preflight.json")
ENV = {**os.environ, "FORGE_TEST_RUN_ID": IDENTITY, "FORGE_STYLE_BASE": BASE}
ENV.pop("GITHUB_STEP_SUMMARY", None)


def check(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=native_oracles.process.unique)


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def elapsed(start, end):
    return int((datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds())


def preflight():
    review = read(PRE / "review.json")
    policy = read(POLICY)
    check(git("rev-parse", "HEAD") == MERGE and not git("status", "--porcelain"),
          "use a clean producer checkout")
    check((review["main"], review["candidate"], review["tree"], review["event"]) ==
          (BASE, HEAD, TREE, "pull_request"), "preflight inputs")
    for rev, parents, path in [(review["preflight_merge"], [BASE, HEAD], PRE / "merge.commit"),
                               (TRIGGER, [HEAD], PRE / "trigger.commit"),
                               (MERGE, [BASE, TRIGGER], API / "merge.commit")]:
        check(git("hash-object", "-t", "commit", str(path)) == rev, "commit identity")
        headers = path.read_text().split("\n\n", 1)[0].splitlines()
        check(headers[0] == "tree " + TREE and [s[7:] for s in headers if s.startswith("parent ")]
              == parents, "commit parents or integration tree")
    check(git("merge-base", BASE, HEAD) == BASE and
          git("rev-parse", HEAD + "^{tree}") == git("rev-parse", "HEAD^{tree}") == TREE,
          "approved integration")
    policy_inputs = (API / "policy-tree.tsv").read_text().splitlines()
    check(len(set(policy_inputs)) == len(policy_inputs) == 40, "policy inventory")
    for line in policy_inputs:
        fields, path = line.split("\t")
        check(fields.split()[2] == git("rev-parse", MERGE + ":" + path) ==
              git("rev-parse", "4229677841f8036888e3594e48a7541e592ee59c:" + path), path)
    ci = Path(".github/workflows/ci.yml").read_bytes()
    check(sha256(ci).hexdigest() == review["workflow_sha256"], "workflow digest")
    jobs = re.findall(r"^  ([\w-]+):$", ci.decode().split("\njobs:\n")[1], re.M)
    claims = re.findall(r"--require-qualified (\S+)", ci.decode())
    check(jobs == review["jobs"] == policy["mandatory_jobs"] and
          claims == policy["mandatory_selections"] and review["ordinary"] == claims[:19] and
          review["managed"] == claims[19:] and len(claims) == 24, "job or claim selection")
    for key in ("watchdogs_seconds", "engineering_targets_seconds"):
        check(review[key] == policy[key], key)
    check(not read(PRE / "settings.json") and review["build_workers"] == 3 and
          review["ctest_default_workers"] == dict(dev=3, sanitize=2, release=1), "resource settings")
    for path, head, merge in [(PRE / "pr.json", HEAD, review["preflight_merge"]),
                              (API / "end-pr.json", TRIGGER, MERGE)]:
        pr = read(path)
        check(pr["number"] == 121 and pr["state"] == "open" and pr["draft"] and not pr["merged"]
              and (pr["base"], pr["head"], pr["merge_commit_sha"]) == (BASE, head, merge), path.name)
    states = ("in_progress", "queued", "pending", "waiting", "requested")
    queues = read(PRE / "launch-queues.json")
    check(len(queues) == 10 and not any(q["count"] or q["ids"] for q in queues) and
          {(q["repo"], q["status"]) for q in queues} ==
          {(r, s) for r in ("RecastIR/forge", "RecastIR/forge-compat") for s in states}, "queues")
    for name in ("structural", "historical"):
        report = read(PRE / (name + ".json"))
        check(not report["validation_failures"] and not report["contract_changes_requiring_review"]
              and len(report["forms"]) == 32 and len(report["observation_contracts"]) == 29, name)
    check(read(PRE / "historical.json")["evidence"]["target_revision"] == review["preflight_merge"],
          "historical target")
    return review


def outcomes(review):
    run = read(API / "run.json")
    check(run["id"] == RUN and run["run_attempt"] == 1 and run["head_sha"] == TRIGGER and
          run["event"] == "pull_request" and run["path"] == ".github/workflows/ci.yml" and
          run["pull_requests"][0]["number"] == 121 and run["status"] == "completed" and
          run["conclusion"] == "success", "campaign")
    other = read(API / "overlap.json")
    triggers = read(API / "trigger-runs.json")
    check(set(other) == set(read(PRE / "repos.json")) and
          [r["id"] for rows in other.values() for r in rows] == [RUN] and
          triggers["total_count"] == 1 and triggers["workflow_runs"][0]["id"] == RUN and
          triggers["workflow_runs"][0]["run_attempt"] == 1, "allocation")
    snapshots = [json.loads(line) for line in (API / "observation.jsonl").read_text().splitlines()]
    for snap in snapshots:
        observed = [r for rows in snap["runs"].values() for r in rows]
        check(len(observed) == 1 and observed[0]["id"] == RUN and observed[0]["run_attempt"] == 1
              and observed[0]["head_sha"] == TRIGGER, "campaign overlap")
    check(snapshots[-1]["status"] == "completed", "incomplete watch")
    records = read(API / "jobs.json")
    jobs = {j["name"]: j for j in records["jobs"]}
    check(set(jobs) == set(review["jobs"]) and len(jobs) == records["total_count"] == 16, "jobs")
    logs = ROOT / "logs"
    raw, = re.findall(r"   JOBS: (\{.*?^\})$", (logs / "regression-gate.log").read_text(), re.M | re.S)
    needs = json.loads(raw, object_pairs_hook=native_oracles.process.unique)
    check(set(needs) == set(jobs) - {"regression-gate"}, "aggregate inputs")
    stages = needs["macos-dev"]["outputs"]
    decisions = read(PRE / "capture-selection.json")
    source = Path(".github/workflows/ci.yml").read_text().replace("\\\n", " ")
    filters = re.findall(r'if git diff --quiet "\$BASE" HEAD -- (.*?); then', source)
    check(len(filters) == 2, "capture filters")
    for flag, spec in zip(("capture_requested", "query_requested"), filters):
        paths = shlex.split(spec)
        check(decisions[flag] == dict(paths=paths, changes=[], requested=False) and
              not git("diff", "--name-only", BASE, MERGE, "--", *paths) and
              stages[flag] == "false", flag)
    check(stages["executable_reference_ready"] == "true" and
          all(stages[k + "_artifact_id"] for k in ("executable_inputs", "cpu3c_inputs", "cpu3c_target"))
          and not any(stages.get(k + "_artifact_id") for k in ("abort", "termination", "query")),
          "Dev reference outputs")
    skips = set()
    if stages["capture_requested"] == stages["query_requested"] == "false":
        skips.add("legacy-windows-capture")
    if stages["query_requested"] == "false":
        skips.add("wine-query-capture")
    check(skips == set(review["conditional_skips"]) and
          set(jobs) - skips == set(review["expected_applicable"]), "selection changed")
    ledger = {}
    for name, job in sorted(jobs.items()):
        wanted = "skipped" if name in skips else "success"
        check(job["run_id"] == RUN and job["run_attempt"] == 1 and job["head_sha"] == TRIGGER
              and job["status"] == "completed" and job["conclusion"] == wanted and
              (name not in needs or needs[name]["result"] == wanted), name)
        row = dict(id=job["id"], result=wanted, labels=job["labels"])
        if name not in skips:
            log = (logs / (name + ".log")).read_text()
            check(re.search(r"^.*Z " + MERGE + r"$", log, re.M), name + " checkout")
            row.update(assigned_seconds=elapsed(job["started_at"], job["completed_at"]),
                       queued_seconds=elapsed(job["created_at"], job["started_at"]))
        ledger[name] = row
    mac = [row for name, row in ledger.items() if name.startswith("macos-")]
    check(len(mac) == 3 and all(row["labels"] == ["macos-26"] for row in mac), "runner labels")
    return raw, needs, dict(jobs=ledger, results=dict(Counter(j["result"] for j in ledger.values())),
                            observations=len(snapshots), capture_flags={k: stages[k] for k in decisions},
                            dev_inputs={k: v for k, v in stages.items() if k.endswith("_artifact_id")},
                            elapsed_seconds=elapsed(run["created_at"], run["updated_at"]),
                            assigned_seconds=sum(j.get("assigned_seconds", 0) for j in ledger.values()),
                            mac_assigned_seconds=sum(j["assigned_seconds"] for j in mac),
                            mac_queue_seconds=sum(j["queued_seconds"] for j in mac))


def artifacts(needs):
    records = read(API / "artifacts.json")
    verified = read(API / "verified.json")
    by_id = {a["id"]: a for a in records["artifacts"]}
    check(len(by_id) == len(verified) == records["total_count"], "artifact inventory")
    names = {}
    for row in verified:
        item = by_id.pop(row["id"])
        check(item["workflow_run"]["id"] == RUN and item["workflow_run"]["head_sha"] == TRIGGER
              and item["name"] == row["name"] and item["digest"] == "sha256:" + row["sha256"]
              and item["size_in_bytes"] == row["bytes"], row["name"])
        files = [p for p in (ART / row["name"]).rglob("*") if p.is_file()]
        check(len(files) == row["files"] and sum(p.stat().st_size for p in files) ==
              row["extracted_bytes"], row["name"])
        names[str(row["id"])] = row["name"]
    for job, entry in needs.items():
        for key, value in entry["outputs"].items():
            if key.endswith("_outcome"):
                check(value == "success", f"{job} {key}")
            if key.endswith("artifact_id"):
                check(value in names, f"{job} {key}")
            if key.endswith("evidence_run_id"):
                check(value == IDENTITY, f"{job} {key}")
    for job, key, filename in [
            ("dynamic-tls-windows", "sha256", "dynamic-tls-windows-a1/oracle.exe"),
            ("critical-section-windows", "sha256", "critical-section-windows-a1/oracle.exe"),
            ("matherr-windows", "probe_sha256", "matherr-reference-a1/oracle.exe"),
            ("macos-dev", "executable_inputs_sha256", "executable-reference-inputs/SHA256SUMS"),
            ("windows-fixtures", "amsg_observer_sha256", "amsg-observer/capture.exe")]:
        outputs = needs[job]["outputs"]
        check(sha256((ART / filename).read_bytes()).hexdigest() == outputs[key], job + " digest")
        if job.endswith("-windows"):
            check(names[outputs["artifact_id"]] == filename.split("/")[0], job + " artifact")
    for platform in ("windows", "wine"):
        oracle_bindings(needs, platform)
    for role in ("dev", "sanitize"):
        folder = ART / f"tested-macos-arm64-{role}-a1"
        with tarfile.open(folder / f"tested-{role}.tgz") as package:
            members = package.getmembers()
            check(len(members) == 3 and all(m.isfile() for m in members), role + " tool inventory")
            hashes = {Path(m.name).name: sha256(package.extractfile(m).read()).hexdigest()
                      for m in members}
        check(hashes == json.loads(needs["macos-" + role]["outputs"]["native_tools"]),
              role + " tested binaries")
    dev = needs["macos-dev"]["outputs"]
    check(names[dev["executable_inputs_artifact_id"]] == "executable-reference-inputs" and
          names[needs["windows-fixtures"]["outputs"]["fixture_artifact_id"]] == "windows-x64-inputs",
          "input artifact binding")
    return names


def oracle_bindings(needs, platform):
    # The Wine TLS container receives the probe digest but no GitHub run variables.
    subdir = "windows" if platform == "windows" else "."
    tls = ART / f"dynamic-tls-{platform}-a1" / subdir
    check(read(tls / "contract.json") == dynamic_tls.expected_contract(platform), platform + " TLS")
    for name in dynamic_tls.SCENARIOS:
        row = read(tls / (name + ".json"))
        check(row["backend"] == platform and row["exit_code"] == dynamic_tls.EXIT_STATUS and
              row["pe_sha256"] == needs["dynamic-tls-windows"]["outputs"]["sha256"], name)
        if platform == "windows":
            check((row["run"], row["commit"]) == (str(RUN), MERGE), name + " provenance")
    critical = read(ART / f"critical-section-{platform}-a1" / subdir / "observations.json")
    check(critical["pe_sha256"] == needs["critical-section-windows"]["outputs"]["sha256"] and
          critical["exit_code"] == 42 and len(critical["records"]) == 14, "critical section")
    probe = "matherr-reference-a1" if platform == "windows" else "matherr-wine-a1"
    raw = read(ART / probe / subdir / "raw.json")
    expected = read(matherr.HERE / f"matherr-{platform}.json")
    raw["stderr"] = bytes.fromhex(raw["stderr"]).decode("latin-1")
    check(raw["probe"] == needs["matherr-windows"]["outputs"]["probe_sha256"] and
          (raw["run"], raw["commit"]) == (str(RUN), MERGE) and
          all(raw[k] == expected[k] for k in matherr.PINNED[platform]), platform + " matherr")


def references():
    folder = ART / "executable-reference-inputs"
    manifest = folder / "SHA256SUMS"
    sums = {}
    for line in manifest.read_text().splitlines():
        digest, name = line.split("  ", 1)
        check(name not in sums, "duplicate standalone input")
        sums[name] = digest
    check(sums == {p.name: sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()
                   if p != manifest}, "standalone input inventory")
    results = {}
    for platform, artifact in (("windows", "execution-retirement-windows-a1"),
                               ("wine", "wine-crt-stream-observations-a1")):
        ref = read(ART / artifact / f"execution-retirement-{platform}.json")
        check(ref["producer"] == dict(manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),
                                      facts=read(folder / retirement.FACTS),
                                      facts_sha256=sums[retirement.FACTS]), platform + " inputs")
        results[platform] = ref
    return results


def native(preset, policy, refs):
    release = preset == "release"
    folder = ART / ("diagnostics-presets-a1" if release else "native-timings-" + preset + "-a1")
    xml, = folder.rglob("required-tests.xml")
    subprocess.run([sys.executable, "-B", "tools/native_oracles.py", "--preset", preset,
                    "--suite", "release" if release else "native", xml], env=ENV, check=True)
    tests = read(xml.parent / "inventory.json")["tests"]
    cases = ElementTree.parse(xml).findall(".//testcase")
    commands = native_oracles.configured_commands(tests, preset)
    check(len(cases) == policy["presets"][preset], preset + " case count")
    times, receipts = native_oracles.process.results(
        cases, release=release, commands=commands, run=IDENTITY, preset=preset)
    check(len(receipts) == len(commands) == (1 if release else 2), preset + " terminal inventory")
    directory, = (xml.parent / "exec-retirement").glob("run-*")
    retired = retirement.native_run(directory)
    source = retired["producer"]
    check(len(retired["records"]) == 36 and source["revision"] == MERGE and
          source["test_run_id"] == IDENTITY and source["tree"] == TREE and
          retired["manifest_sha256"] == receipts["process"]["artifact"], preset + " retirement")
    comparisons = {}
    for platform, reference in refs.items():
        result = retirement.compare(directory, reference)
        check(result["passed"] and result["comparisons"], preset + " " + platform + " retirement")
        comparisons[platform] = len(result["comparisons"])
    measured = {"release": times["process"]} if release else {**times, "combined": sum(times.values())}
    check(all(t <= policy["watchdogs_seconds"][k] for k, t in measured.items()), "watchdog")
    start = min(r["start_ns"] for r in receipts.values())
    span = max(r["end_ns"] for r in receipts.values()) - start
    gap = span - sum(r["end_ns"] - r["start_ns"] for r in receipts.values())
    return dict(tests=len(cases), terminal=receipts, commands=len(commands),
                seconds={k: round(t, 6) for k, t in measured.items()},
                owner_span_seconds=span / 1e9, inter_group_gap_seconds=gap / 1e9,
                retirement_comparisons=comparisons,
                targets_met={k: t <= policy["engineering_targets_seconds"][k] for k, t in measured.items()},
                retirement_records=len(retired["records"]),
                fixture_seconds=next(float(c.get("time")) for c in cases if c.get("name") == "fixtures"))


def stage(needs, names):
    # Mirror the gate's download paths. Never invoke an artifact as a program.
    build = Path("build")
    build.mkdir()
    sources = [
        ("windows-fixtures", "fixture", "."),
        ("macos-dev", "native", "quality/dev"),
        ("macos-sanitize", "native", "quality/sanitize"),
        ("macos-presets", "analysis", "quality/macos"),
        ("macos-sanitize", "debug", "differential/windows-x64/debug"),
        ("macos-dev", "release", "differential/windows-x64/release"),
        ("macos-dev", "negative", "differential/negative-tests"),
        ("macos-dev", "cpu3c_inputs", "cpu3c/inputs"),
        ("macos-dev", "cpu3c_target", "cpu3c/target"),
        ("windows-integer-reference", "cpu3c_reference", "cpu3c/windows"),
        ("windows-integer-reference", "imul_reference", "differential/imul-windows"),
        ("windows-integer-reference", "memory_operands_reference", "differential/memory-operands-windows"),
        ("windows-integer-reference", "workspace_reference", "differential/workspace-windows")]
    if needs["quality-linux"]["outputs"].get("analysis_artifact_id"):
        sources.append(("quality-linux", "analysis", "quality/linux"))
    for job, key, path in sources:
        source = names[needs[job]["outputs"][key + "_artifact_id"]]
        shutil.copytree(ART / source, build / path, dirs_exist_ok=(path == "."))
    return len(sources)


def replay(raw, review):
    reports = ART / "regression-coverage"
    qualify = ["tests/differential/qualification.py", "--format", "json"]
    memory = ["--memory-event-receipt", "build/quality/dev/memory-events.json",
              "--memory-event-receipt", "build/quality/sanitize/memory-events.json"]
    python = [sys.executable, "-B"]
    compared = []

    def compare(name, value):
        check(value == read(reports / name), name + " differs from replay")
        compared.append(name)

    def selections(group):
        return [arg for claim in review[group] for arg in ("--require-qualified", claim)]

    def evaluate(name, args, status=0):
        env = ENV.copy()
        if "--independent-inputs" in args:
            env.pop("FORGE_STYLE_BASE", None)
        result = subprocess.run(python + qualify + args, env=env, stdout=subprocess.PIPE)
        check(result.returncode == status, name + " unexpected qualification exit")
        report = json.loads(result.stdout, object_pairs_hook=native_oracles.process.unique)
        check(not report["validation_failures"], name + " validation failures")
        compare(name, report)
        return report

    control = None
    for kind, filename, status in [("ordinary", "cpu3c-independent.json", 0),
                                   ("control", "cpu3c-failure-control.json", 2)]:
        args = ["--require-independent-contract", "v3", "--independent-inputs", "build/cpu3c/inputs",
                "--independent-receipt", f"build/cpu3c/target/{kind}/receipt.json",
                "--independent-receipt", "build/cpu3c/windows/receipt.json"]
        pilot = evaluate(filename, args, status)
        if kind == "control":
            form, = [r for r in pilot["forms"] if r["id"] == "x86-64.mov.ah-dl.leaf"]
            observed, = [r["outcomes"] for r in form["associations"] if r["case"] == "cpu3a/cpuq_alias8"]
            control = form["status"]
            check(pilot["evidence"]["incomplete"] is True and control == "failed"
                  and observed["forge-baseline"]["status"] == "failed"
                  and observed["forge-o2"]["execution_status"] == "passed"
                  and observed["forge-o2"]["status"] == "missing"
                  and observed["native-windows-x64"]["status"] == "passed", "independent control")
    subprocess.run(python + ["docs/research/guest-instruction-qualification/pilot.py", "verify-independent",
                             "--input-directory", "build/cpu3c/inputs", "--receipt",
                             "build/cpu3c/target/control/receipt.json", "--require-control",
                             "--require-contract", "v3"], check=True, env=ENV, stdout=sys.stderr)
    out = Path("build/differential/coverage")
    command = python + ["tests/differential/coverage_report.py", "--jobs", raw,
                        "--qualification-report", str(out / "qualification.json"),
                        "--workspace-windows", "build/differential/workspace-windows",
                        "--imul-windows", "build/differential/imul-windows",
                        "--memory-operands-windows", "build/differential/memory-operands-windows"]
    subprocess.run(command + memory + selections("ordinary"), env=ENV, check=True, stdout=sys.stderr)
    coverage = read(out / "coverage.json")
    ordinary = read(out / "qualification.json")
    compare("coverage.json", coverage)
    compare("qualification.json", ordinary)
    managed = evaluate("cpu3e-memory-events.json", memory + ["--require-memory-event-hosted"] +
                       selections("managed"))
    check(coverage["revision"] == MERGE and coverage["run_id"] == IDENTITY and not coverage["errors"]
          and coverage["ordinary_gate"] == coverage["gate"] == ordinary["acceptance"]["status"] == "passed",
          "aggregate outcome")
    claims = {row["id"]: row["status"] for row in ordinary["acceptance"]["claims"]}
    events = {row["id"]: row["status"] for row in managed["forms"] if row["id"] in review["managed"]}
    check(ordinary["acceptance"]["required_claims"] == review["ordinary"] and
          len(ordinary["acceptance"]["claims"]) == len(claims) == 19 and len(events) == 5 and
          claims == dict.fromkeys(review["ordinary"], "qualified") and
          events == dict.fromkeys(review["managed"], "qualified"), "mandatory claims")
    check(all(row["run_id"] == IDENTITY for row in coverage["producers"].values()), "producer run")
    analysis = read(Path("build/quality/macos/analysis.json"))
    return dict(reproduced=compared, gate=coverage["gate"], ordinary=claims, managed=events,
                producers=coverage["producers"], job_stages=coverage["job_stages"],
                lint_commands=len(analysis["commands"]), failure_control=control,
                suites={c: dict(Counter(r["status"] for r in coverage["cases"] if r["config"] == c))
                        for c in ("debug", "release")},
                negative=dict(Counter(r["status"] for r in coverage["negative_tests"]["tests"])))


if __name__ == "__main__":
    review = preflight()
    raw, needs, workflow = outcomes(review)
    names = artifacts(needs)
    refs = references()
    native_results = {preset: native(preset, read(POLICY), refs) for preset in ("dev", "sanitize", "release")}
    staged = stage(needs, names)
    report = dict(candidate=HEAD, producer=MERGE, tree=TREE, trigger=TRIGGER, base=BASE, run=IDENTITY,
                  workflow=workflow, artifacts=len(names), gate_inputs=staged,
                  native=native_results, qualification=replay(raw, review))
    print(json.dumps(report, sort_keys=True, indent=2))
