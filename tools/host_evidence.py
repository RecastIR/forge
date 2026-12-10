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

from native_oracles import BEHAVIOR_TESTS, missing_oracles, oracle_streams
from lift_inventory import validate_configuration

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cmake"))
from ci_host import LLVM_ARCHIVE_SHA256, LLVM_VERSION, output, validate_host
from lint_scope import unique_keys


def read(path):
    return json.loads(path.read_text(), object_pairs_hook=unique_keys)


def native_tests(folder):
    tests = read(folder / "inventory.json")["tests"]
    validate_configuration(tests)
    configured = [t["name"] for t in tests]
    try:
        cases = ElementTree.parse(folder / "required-tests.xml").findall(".//testcase")
    except ElementTree.ParseError as error:
        raise ValueError(f"Invalid native JUnit: {error}") from error
    streams = oracle_streams(cases, "system-out")
    oracle_streams(cases, "system-err")
    if set(streams) != set(BEHAVIOR_TESTS) or not all(streams.values()):
        raise ValueError("Incomplete deterministic CTest streams")
    if (missing_oracles(cases) or len(configured) != len(set(configured))
            or sorted(c.get("name", "") for c in cases) != sorted(configured)
            or any(c.get("status") != "run" or any(c.find(k) is not None for k in ("skipped", "failure", "error"))
                   for c in cases)):
        raise ValueError("Missing, skipped, failed or unexpected mandatory native CTest")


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
        build = Path("build") / role
        inventory = subprocess.check_output(["ctest", "--test-dir", str(build), "-C", "Debug", "--show-only=json-v1"])
        (folder / "inventory.json").write_bytes(inventory)
        native_tests(folder)
        report["archives"] = {name: hashlib.sha256((build / name).read_bytes()).hexdigest()
                              for name in ("libforge_runtime.a", "libforge_startup.a")}
        report["products"] = {name: macho(build / (name if name == "forge" else f"tests/{name}"))
                              for name in NATIVE_PRODUCTS}
    (folder / "producer.json").write_text(json.dumps(report, indent=2) + "\n")


def verify(folder, role, label, toolchain, run, revision, tools=None, stages=None):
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
        native_tests(folder)
    return report["host"]


if __name__ == "__main__":
    record(sys.argv[2], Path(sys.argv[3]))
