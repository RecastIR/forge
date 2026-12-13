"""Reconcile host qualification artifacts against the same immutable guest observations."""
import json
import os
import struct
from pathlib import Path
import sys

import coverage_report as coverage
import differential as diff
import host_evidence
from build_guard import reject_unowned
from native_oracles import junit_evidence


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


def native_result(label, role, root, folder, product, produced, run, producer_run, revision, fixture):
    config = "release" if role == "dev" else "debug"
    observation = junit_evidence(folder / "required-tests.xml")
    tools = {k: v["sha256"] for k, v in product["products"].items()}
    output = root / label / role
    output.mkdir(parents=True)
    producers = {}
    for stage in ([config, "negative"] if role == "dev" else [config]):
        # Publish real directories for the production gate's artifact-path checks.
        (root / f"{label}-macos-arm64-differential-{stage}-a{produced}").rename(output / stage)
        producers[stage] = coverage.StageEvidence(producer_run, tools, fixture, "")
    report = coverage.aggregate(run, revision, {}, producers=producers, configs=[config], output=output,
                                negative_output=output / "negative" if role == "dev" else None)
    if report["gate"] != "passed":
        failures = [(row["fixture_id"], row.get("reason")) for row in report["cases"]
                    if row["status"] in {"error", "failed"}]
        raise ValueError(f"{report['errors']}, failed cases: {failures}")
    binaries = {}
    for row in report["cases"]:
        if row["status"] != "passed":
            continue
        case = output / config / row["fixture_id"]
        for variant in diff.VARIANTS:
            executables = list((case / variant / "native/bin").glob("differential_*"))
            if len(executables) != 1:
                raise ValueError(f"{case}/{variant}: expected one native executable")
            binaries[str(executables[0].relative_to(output))] = executable_contract(executables[0])
    return dict(observation=observation, archives=product["archives"], coverage=report, binaries=binaries)


def check(label, role, run, revision, attempt, fixture):
    root = diff.BUILD / "compatibility"
    kind = "quality-presets" if role == "presets" else f"native-timings-{role}"
    produced, folder = producer_artifact(root, label, kind, attempt)
    producer_run = f"{run.split('-')[0]}-{produced}-{revision}"
    product = host_evidence.read(folder / "producer.json")
    stages = dict.fromkeys(coverage.JOB_STAGES["macos-presets"], "success") if role == "presets" else None
    host = host_evidence.verify(folder, role, label, "matched", producer_run, revision, stages=stages)
    if not coverage.field(host, "cmake", str).startswith("cmake version "):
        raise ValueError("Missing CMake version line in host evidence")
    contracts = {k: {field: v[field] for field in ("arch", "minos", "sdk")} for k, v in product["products"].items()}
    result = dict(host=host, products=contracts, run_id=producer_run)
    if role == "presets":
        base, plan = coverage.analysis_plan(force_native=True)
        coverage.verify_analysis(folder / "analysis.json", plan["macos"], "Darwin", base,
                                 coverage.RUN_ID.fullmatch(run), revision, producer_run)
    else:
        result.update(native_result(label, role, root, folder, product, produced, run, producer_run,
                                    revision, fixture))
    return result


def comparable(result):
    report = result.get("coverage", {})
    cases = [{k: v for k, v in row.items() if k != "forge_sha256"} for row in report.get("cases", [])]
    host = result["host"]
    environment = {key: host[key] for key in ("xcode", "sdk_build", "profile_sha256", "deployment_target")}
    environment["compiler"] = host["compiler"].splitlines()[0]
    return (environment, result["products"], result.get("binaries"), result.get("observation"), cases,
            report.get("negative_tests", {}).get("tests"))


def main():
    reject_unowned(diff.BUILD / "compatibility")
    reject_unowned(diff.BUILD / "compatibility-report.json")
    run = os.environ["FORGE_TEST_RUN_ID"]
    _, attempt, revision = run.split("-")
    roles = json.loads(os.environ["ROLES"])
    fixture_result = os.environ["FIXTURE_RESULT"]
    results, errors = {}, []
    for label in json.loads(os.environ["HOSTS"]):
        results[label] = {}
        for role in roles:
            if role != "presets" and fixture_result != "success":
                errors.append(f"{label}/{role}: blocked by fixture publication ({fixture_result})")
                continue
            try:
                results[label][role] = check(label, role, run, revision, attempt, os.environ["FIXTURE_ID"])
            except (ValueError, KeyError, OSError, TypeError, struct.error) as error:
                errors.append(f"{label}/{role}: {error}")
        identities = {(r["host"]["os_build"], r["host"]["image_version"]) for r in results[label].values()}
        if len(identities) > 1:
            errors.append(f"{label}: different image builds across producers")
    if len(results) == 2:
        for role in results["macos-15"].keys() & results["macos-26"].keys():
            older, newer = results["macos-15"][role], results["macos-26"][role]
            cmake15, cmake26 = (r["host"]["cmake"].splitlines()[0] for r in (older, newer))
            if cmake15 != cmake26:
                errors.append(f"{role}: CMake mismatch: macos-15 uses {cmake15}, macos-26 uses {cmake26}")
            if comparable(older) != comparable(newer):
                errors.append(f"{role}: cross-host native contracts or guest observations differ")
    if os.environ["JOB_RESULT"] != "success":
        errors.append("A selected compatibility workload failed or did not run")
    diff.write_json(diff.BUILD / "compatibility-report.json",
                    dict(run_id=run, revision=revision, roles=roles, hosts=results, errors=errors))
    print("\n".join(errors) or "All selected compatibility evidence verified.")
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
