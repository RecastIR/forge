"""Reconcile host qualification artifacts against the same immutable guest observations."""
import json
import os
import struct
from pathlib import Path
import sys

import coverage_report as coverage
import differential as diff
import host_evidence
from native_oracles import BEHAVIOR_TESTS, junit_evidence


def producer_artifact(root, label, kind, attempt):
    prefix = f"{label}-{kind}-a"
    candidates = [(int(path.name[len(prefix):]), path) for path in root.glob(prefix + "*")
                  if path.name[len(prefix):].isdigit() and 0 < int(path.name[len(prefix):]) <= int(attempt)]
    if not candidates:
        raise ValueError(f"Missing {label} {kind} evidence")
    return max(candidates)


def executable_contract(path):
    # Forge publishes thin, little-endian ARM64 Mach-O executables.
    with path.open("rb") as stream:
        magic, cpu, _, filetype, count, size, _, _ = struct.unpack("<8I", stream.read(32))
        if (magic, cpu, filetype) != (0xfeedfacf, 0x0100000c, 2) or size > path.stat().st_size - 32:
            raise ValueError(f"Unexpected native executable: {path}")
        end = 32 + size
        contract = None
        for _ in range(count):
            start = stream.tell()
            command, length = struct.unpack("<II", stream.read(8))
            if length < 8 or start + length > end:
                raise ValueError(f"Invalid Mach-O command: {path}")
            if command == 0x32:  # LC_BUILD_VERSION
                if length < 24 or contract is not None:
                    raise ValueError(f"Invalid build version: {path}")
                platform, minimum, sdk, _ = struct.unpack("<4I", stream.read(16))
                if platform != 1 or minimum != 15 << 16 or sdk != (26 << 16 | 2 << 8):
                    raise ValueError(f"Incompatible platform/minimum/SDK in {path}: {platform}/{minimum:#x}/{sdk:#x}")
                contract = (cpu, platform, minimum, sdk)
            stream.seek(start + length)
        if contract is None or stream.tell() != end:
            raise ValueError(f"Missing Mach-O build version: {path}")
    return contract


def check(label, roles, run, revision, attempt, fixture):
    root = diff.BUILD / "compatibility"
    native = {}
    hosts = {}
    contracts = {}
    configs = []
    behavior, archives, stage_dirs = {}, {}, {}
    for role in roles:
        kind = "quality-presets" if role == "presets" else f"native-timings-{role}"
        produced, folder = producer_artifact(root, label, kind, attempt)
        producer_run = f"{run.split('-')[0]}-{produced}-{revision}"
        product = host_evidence.read(folder / "producer.json")
        stages = dict.fromkeys(coverage.JOB_STAGES["macos-presets"], "success") if role == "presets" else None
        hosts[role] = host_evidence.verify(folder, role, label, "matched", producer_run, revision, stages=stages)
        contracts[role] = {k: {field: v[field] for field in ("arch", "minos", "sdk")}
                           for k, v in product["products"].items()}
        if role == "presets":
            # An unqualified matched environment always owns the full native inventory.
            base, plan = coverage.analysis_plan(force_native=True)
            coverage.verify_analysis(folder / "analysis.json", plan["macos"], "Darwin", base,
                                     coverage.RUN_ID.fullmatch(run), revision, producer_run)
        else:
            config = "release" if role == "dev" else "debug"
            configs.append(config)
            observation = junit_evidence(folder / "required-tests.xml")
            streams = observation["behavior"]
            if set(streams) != set(BEHAVIOR_TESTS) or not all(streams.values()):
                raise ValueError(f"{label}/{role}: incomplete deterministic CTest streams")
            behavior[role] = dict(cases=observation["cases"], stdout=streams, stderr=observation["stderr"])
            archives[role] = product["archives"]
            tools = {k: v["sha256"] for k, v in product["products"].items()}
            for stage in ([config, "negative"] if role == "dev" else [config]):
                stage_dirs[stage] = root / f"{label}-macos-arm64-differential-{stage}-a{produced}"
                native[stage] = coverage.StageEvidence(producer_run, tools, fixture, "")
    if len({(h["xcode"], h["sdk_build"], h["compiler"], h["os_build"]) for h in hosts.values()}) != 1:
        raise ValueError(f"{label}: inconsistent toolchains between producers")
    results = {}
    if configs:
        # The production gate requires real directories for artifact paths.
        output = root / label
        output.mkdir()
        for stage, folder in stage_dirs.items():
            folder.rename(output / stage)
        results = coverage.aggregate(run, revision, {}, producers=native, configs=configs, output=output,
                                     negative_output=output / "negative" if "negative" in native else None)
        if results["gate"] != "passed":
            failures = [(row["fixture_id"], row.get("reason")) for row in results["cases"]
                        if row["status"] in {"error", "failed"}]
            raise ValueError(f"{label}: {results['errors']}, failed cases: {failures}")
        for row in results["cases"]:
            if row["status"] != "passed":
                continue
            case = output / row["config"] / row["fixture_id"]
            for variant in diff.VARIANTS:
                executables = list((case / variant / "native/bin").glob("differential_*"))
                if len(executables) != 1:
                    raise ValueError(f"{case}/{variant}: expected one native executable")
                contracts[str(executables[0].relative_to(output))] = executable_contract(executables[0])
    return dict(hosts=hosts, contracts=contracts, behavior=behavior, archives=archives, coverage=results)


def comparable(result):
    report = result["coverage"]
    cases = [{k: v for k, v in row.items() if k != "forge_sha256"} for row in report.get("cases", [])]
    envs = {k: {key: h[key] for key in ("xcode", "sdk_build", "profile_sha256", "deployment_target")}
            for k, h in result["hosts"].items()}
    for role, host in result["hosts"].items():
        envs[role]["compiler"] = host["compiler"].splitlines()[0]
    return envs, result["contracts"], result["behavior"], cases, report.get("negative_tests", {}).get("tests")


def main():
    run, attempt, revision = os.environ["FORGE_TEST_RUN_ID"].split("-")
    roles = json.loads(os.environ["ROLES"])
    results, errors = {}, []
    for label in json.loads(os.environ["HOSTS"]):
        try:
            results[label] = check(label, roles, os.environ["FORGE_TEST_RUN_ID"], revision, attempt,
                                   os.environ["FIXTURE_ID"])
        except (ValueError, KeyError, OSError, TypeError, struct.error) as error:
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
