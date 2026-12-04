"""Reconcile host qualification artifacts against the same immutable guest observations."""
import json
import os
from pathlib import Path
import sys

import coverage_report as coverage
import differential as diff
import host_evidence


def check(label, roles, run, revision, attempt, fixture):
    root = diff.BUILD / "compatibility"
    native = {}
    hosts = {}
    contracts = {}
    configs = []
    for role in roles:
        kind = "quality-presets" if role == "presets" else f"native-timings-{role}"
        folder = root / f"{label}-{kind}-a{attempt}"
        product = host_evidence.read(folder / "producer.json")
        stages = dict.fromkeys(coverage.JOB_STAGES["macos-presets"], "success") if role == "presets" else None
        hosts[role] = host_evidence.verify(folder, role, label, "matched", run, revision, stages=stages)
        contracts[role] = {k: {field: v[field] for field in ("arch", "minos", "sdk")}
                           for k, v in product["products"].items()}
        if role == "presets":
            # An unqualified matched environment always owns the full native inventory.
            base, plan = coverage.analysis_plan(force_native=True)
            coverage.verify_analysis(folder / "analysis.json", plan["macos"], "Darwin", base,
                                     coverage.RUN_ID.fullmatch(run), revision, run)
        else:
            config = "release" if role == "dev" else "debug"
            configs.append(config)
            tools = {k: v["sha256"] for k, v in product["products"].items()}
            for stage in ([config, "negative"] if role == "dev" else [config]):
                native[stage] = coverage.StageEvidence(run, tools, fixture, "")
    if len({(h["xcode"], h["sdk_build"], h["compiler"], h["os_build"]) for h in hosts.values()}) != 1:
        raise ValueError(f"{label}: inconsistent toolchains between producers")
    results = {}
    if configs:
        # The production gate requires real directories for artifact paths.
        output = root / label
        output.mkdir()
        for stage in native:
            (root / f"{label}-macos-arm64-differential-{stage}-a{attempt}").rename(output / stage)
        results = coverage.aggregate(run, revision, {}, producers=native, configs=configs, output=output,
                                     negative_output=output / "negative" if "negative" in native else None)
        if results["gate"] != "passed":
            raise ValueError(f"{label}: {results['errors']}")
    return dict(hosts=hosts, contracts=contracts, coverage=results)


def comparable(result):
    report = result["coverage"]
    cases = [{k: v for k, v in row.items() if k != "forge_sha256"} for row in report.get("cases", [])]
    envs = {k: {key: h[key] for key in ("xcode", "sdk_build", "compiler", "profile_sha256", "deployment_target")}
            for k, h in result["hosts"].items()}
    return envs, result["contracts"], cases, report.get("negative_tests", {}).get("tests")


def main():
    run, attempt, revision = os.environ["FORGE_TEST_RUN_ID"].split("-")
    roles = json.loads(os.environ["ROLES"])
    results, errors = {}, []
    for label in json.loads(os.environ["HOSTS"]):
        try:
            results[label] = check(label, roles, os.environ["FORGE_TEST_RUN_ID"], revision, attempt,
                                   os.environ["FIXTURE_ID"])
        except (ValueError, KeyError, OSError, TypeError) as error:
            errors.append(f"{label}: {error}")
    if len(results) == 2 and comparable(results["macos-15"]) != comparable(results["macos-26"]):
        errors.append("Cross-host native contracts or guest observations differ")
    if os.environ["JOB_RESULT"] != "success":
        errors.append("A selected compatibility workload failed or did not run")
    diff.write_json(diff.BUILD / "compatibility-report.json",
                    dict(run_id=run, revision=revision, roles=roles, hosts=results, errors=errors))
    print("\n".join(errors) or "All selected compatibility evidence verified.")
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
