"""Bind the independently verifiable native and preset evidence to its producing job."""
from importlib.metadata import version
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from xml.etree import ElementTree

from native_oracles import BEHAVIOR_TESTS, REQUIRED, configured_commands, missing_oracles, oracle_streams, process
from lift_inventory import validate_configuration

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cmake"))
from build_guard import reject_publication, reject_unowned
from ci_host import LLVM_ARCHIVE_SHA256, LLVM_VERSION, output, validate_host
from lint_scope import unique_keys


def read(path):
    return json.loads(path.read_text(), object_pairs_hook=unique_keys)


def process_artifacts(folder, report, commands, receipts, stream):
    """Reopen both owners. Progress files and a successful sibling are never inputs."""
    directory = Path(__file__).resolve().parents[1] / "tests/differential"
    sys.path[:0] = [str(directory), str(directory / "reference")]
    from execution_retirement import native_run
    from qualification_evidence import validate_memory_receipt, bind_memory_command

    markers = [json.loads(line.removeprefix("EXEC_RETIREMENT_MANIFEST "), object_pairs_hook=unique_keys)
               for line in stream.splitlines() if line.startswith("EXEC_RETIREMENT_MANIFEST ")]
    if len(markers) != 1:
        raise ValueError("missing or duplicate retirement manifest")
    manifest = markers[0]
    original = Path(manifest["path"])
    if (original.name != "manifest.json" or not original.parent.name.startswith("run-")
            or original.parent.parent != Path(commands["process"][4]).parent / "exec-retirement"
            or manifest["complete"] is not True or manifest["records"] != 36
            or manifest["sha256"] != receipts["process"]["artifact"]):
        raise ValueError("wrong retirement manifest")
    archive = folder / "exec-retirement"
    if archive.is_symlink() or list(archive.iterdir()) != [archive / original.parent.name]:
        raise ValueError("mixed retirement directories")
    retirement = native_run(archive / original.parent.name)
    producer = retirement["producer"]
    job = "compatibility" if report["host"]["toolchain"] == "matched" else "macos-" + report["role"]
    records = [json.loads(line.removeprefix("EXEC_RETIREMENT "), object_pairs_hook=unique_keys)
               for line in stream.splitlines() if line.startswith("EXEC_RETIREMENT ")]
    if (retirement["manifest_sha256"] != manifest["sha256"] or process.digest(records) != process.digest(retirement["records"])
            or producer["revision"] != report["revision"] or producer["test_run_id"] != report["run_id"]
            or producer["tree"] != output("git", "rev-parse", report["revision"] + "^{tree}")
            or f"{producer['run_id']}-{producer['run_attempt']}-{producer['revision']}" != report["run_id"]
            or producer["job"] != job
            or producer["host_inventory_sha256"] != hashlib.sha256(json.dumps(report["host"], sort_keys=True).encode()).hexdigest()
            or producer["preset"] != report["role"] or producer["configuration"] != "Debug"
            or producer["sanitizers_requested"] != (report["role"] == "sanitize")
            or producer["linker"] != commands["process"][12:] or producer["host_inventory"] != report["host"]):
        raise ValueError("retirement producer, records or manifest differ from native CTest")

    # Raw replay avoids re-entering hosted producer verification recursively.
    verified = validate_memory_receipt(folder / "memory-events.json", report["revision"])
    memory = verified["receipt"]
    if (verified["sha256"] != receipts["managed"]["artifact"] or verified["contract"] != "v2"
            or memory["run_id"] != report["run_id"] or memory["source_revision"] != report["revision"]
            or memory["configuration"] != report["role"] or memory.get("capture_complete") is not True
            or memory.get("collection_finished") is not True or verified["source_applicability"]["status"] != "unchanged"
            or verified["shared_failures"] or verified["reference"]["status"] != "passed"
            or len(verified["outcomes"]) != 10
            or any(result[0] != "passed" for variants in verified["outcomes"].values() for result in variants.values())):
        raise ValueError("incomplete managed capture or mismatched native producer")
    for group, command in commands.items():
        bind_memory_command(command, memory, group)
    products = producer["products_sha256"]
    for name, value in products.items():
        key = {"harness": "process_harness", "adapters": "abi_harness"}.get(name, name)
        if (value != memory["tools"][key]["sha256"]
                or (name in report["products"] and value != report["products"][name]["sha256"])
                or (name == "runtime" and value != report["archives"]["libforge_runtime.a"])):
            raise ValueError(f"native process product differs: {name}")


def native_tests(folder, report, *, historical=False):
    tests = read(folder / "inventory.json")["tests"]
    configured = [t["name"] for t in tests]
    try:
        cases = ElementTree.parse(folder / "required-tests.xml").findall(".//testcase")
    except ElementTree.ParseError as error:
        raise ValueError(f"Invalid native JUnit: {error}") from error
    streams = oracle_streams(cases, "system-out")
    oracle_streams(cases, "system-err")
    if set(streams) != set(BEHAVIOR_TESTS) or not all(streams.values()):
        raise ValueError("Incomplete deterministic CTest streams")
    required = REQUIRED
    if historical:
        validate_configuration(tests)
        required = tuple(name for name in REQUIRED if name != "guest_process_managed")
        if "guest_process_managed" in configured:
            raise ValueError("split process producer cannot use historical policy")
    if (missing_oracles(cases, required, historical=historical) or len(configured) != len(set(configured))
            or sorted(c.get("name", "") for c in cases) != sorted(configured)
            or any(c.get("status") != "run" or any(c.find(k) is not None for k in ("skipped", "failure", "error"))
                   for c in cases)):
        raise ValueError("Missing, skipped, failed or unexpected mandatory native CTest")
    if not historical:
        commands = configured_commands(tests, report["role"])
        _, receipts = process.results(cases, commands=commands, run=report["run_id"], preset=report["role"])
        output = next(case.findtext("system-out") for case in cases if case.get("name") == "guest_process")
        process_artifacts(folder, report, commands, receipts, output)
        return {name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
                for name in ("inventory.json", "required-tests.xml", "memory-events.json")}


def macho(path):
    text = output("xcrun", "vtool", "-show-build", str(path))
    def version(key):
        return re.search(rf"^\s*{key}\s+([\d.]+)$", text, re.M)[1]
    return dict(arch=output("lipo", "-archs", str(path)), minos=version("minos"), sdk=version("sdk"),
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())


PRESET_PRODUCTS = {"release": "build/release/forge", "xcode_debug": "build/xcode/Debug/forge",
                   "xcode_release_build": "build/xcode/Release/forge"}
NATIVE_PRODUCTS = ("forge", "recovery_contract", "lift_contract")


def record(role, folder):
    reject_publication(folder / "producer.json")
    if role == "presets":
        for path in PRESET_PRODUCTS.values():
            reject_unowned(path)
    else:
        build = Path("build") / role
        reject_unowned(build)
    folder.mkdir(parents=True, exist_ok=True)
    host = read(Path(os.environ["RUNNER_TEMP"]) / "forge-host.json")
    report = dict(host=host, role=role, run_id=os.environ["FORGE_TEST_RUN_ID"],
                  revision=output("git", "rev-parse", "HEAD"), llvm=os.environ["FORGE_LLVM_SHA256"],
                  llvm_version=output(os.environ["LLVM_CONFIG"], "--version"),
                  build_tools=dict(python=sys.version.split()[0], conan=version("conan"), unicorn=version("unicorn")))
    if role == "dev":
        report["build_tools"]["ninja"] = version("ninja")
    if role == "presets":
        stages = json.loads(os.environ["PRESET_STAGES"])
        report.update(stages=stages, lint=os.environ["LINT_OUTCOME"],
                      products={k: macho(Path(v)) for k, v in PRESET_PRODUCTS.items() if stages.get(k) == "success"})
    else:
        inventory = subprocess.check_output(["ctest", "--test-dir", str(build), "-C", "Debug", "--show-only=json-v1"])
        if json.loads(inventory, object_pairs_hook=unique_keys)["tests"] != read(folder / "inventory.json")["tests"]:
            raise ValueError("native CTest inventory changed after preflight")
        reject_unowned(build)
        report["archives"] = {name: hashlib.sha256((build / name).read_bytes()).hexdigest()
                              for name in ("libforge_runtime.a", "libforge_startup.a")}
        report["products"] = {name: macho(build / (name if name == "forge" else f"tests/{name}"))
                              for name in NATIVE_PRODUCTS}
        report["process_evidence"] = native_tests(folder, report)
    (folder / "producer.json").write_text(json.dumps(report, indent=2) + "\n")


def verify(folder, role, label, toolchain, run, revision, tools=None, stages=None, *, historical=False):
    report = read(folder / "producer.json")
    validate_host(report["host"], label, toolchain)
    if (report["run_id"] != run or report["revision"] != revision or report["role"] != role
            or report["llvm_version"] != LLVM_VERSION
            or report["llvm"] != LLVM_ARCHIVE_SHA256):
        raise ValueError(f"{role}: wrong producer, LLVM or run identity")
    pins = dict(line.split("==") for line in (Path(__file__).resolve().parents[1] / "requirements-build.txt")
                .read_text().splitlines() if line.strip())
    if role == "dev":
        pins["ninja"] = "1.11.1.4"
    actual = report["build_tools"]
    if not re.fullmatch(r"3\.12\.\d+", actual["python"]) or any(actual.get(k) != v for k, v in pins.items()):
        raise ValueError(f"{role}: unsupported Python tooling: {actual}")
    products = report["products"]
    expected = PRESET_PRODUCTS if role == "presets" else NATIVE_PRODUCTS
    if set(products) != set(expected):
        raise ValueError(f"{role}: incomplete Mach-O product inventory")
    for name, product in products.items():
        if (product["arch"] != "arm64" or product["sdk"] != report["host"]["sdk"]
                or not re.fullmatch(r"\d+(\.\d+){1,2}", product["minos"])
                or tuple(map(int, product["minos"].split("."))) > tuple(map(int, report["host"]["os"].split(".")))
                or (toolchain == "matched" and product["minos"] != "15.0")
                or not re.fullmatch(r"[a-f0-9]{64}", product["sha256"])
                or (tools is not None and tools[name] != product["sha256"])):
            raise ValueError(f"{role}: incompatible Mach-O contract for {name}: {product}")
    if role == "presets":
        if report["stages"] != stages or report["lint"] != "success":
            raise ValueError("Independent preset or lint evidence differs from job outcomes")
    else:
        archives = report["archives"]
        if (set(archives) != {"libforge_runtime.a", "libforge_startup.a"}
                or any(not re.fullmatch(r"[a-f0-9]{64}", digest) for digest in archives.values())):
            raise ValueError(f"{role}: missing runtime archive identity")
        if historical and ("process_evidence" in report or output("git", "rev-parse", "HEAD") == revision):
            raise ValueError("current producer cannot request historical process admission")
        if native_tests(folder, report, historical=historical) != report.get("process_evidence"):
            raise ValueError("native CTest evidence digest differs")
    return report["host"]


if __name__ == "__main__":
    record(sys.argv[2], Path(sys.argv[3]))
