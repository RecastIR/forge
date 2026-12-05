"""Select and verify the macOS environments used by hosted Forge workflows."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ROLES = ("dev", "sanitize", "presets")
# Promotion requires a successful full compatibility trial on this configuration.
DEFAULTS = dict.fromkeys(ROLES, "macos-26")
PRODUCTION = {role: {"macos-26": "baseline"} for role in ROLES}
LLVM_VERSION = "23.1.5"
LLVM_ARCHIVE_SHA256 = "503de30ef90311e0b143623801b19af2250adac6d69faed65ad0051170202e3b"


@dataclass(frozen=True)
class Toolchain:
    xcode: str
    build: str
    sdk: str
    sdk_build: str
    compiler: str
    linker: str
    profile: str
    deployment: str
    debug_differential_deployment: str = ""


TOOLCHAINS = {
    "baseline": Toolchain("26.6", "17F113", "26.5", "25F70", "Apple clang version 21.0.0 (clang-2100.1.1.101)",
                          "1267", "macos-arm64-appleclang", "generator-default",
                          debug_differential_deployment="26.5"),
    "matched": Toolchain("26.3", "17C529", "26.2", "25C58", "Apple clang version 17.0.0 (clang-1700.6.4.2)",
                         "1230.1", "macos-arm64-appleclang17", "15.0"),
}


# CI.3b established sole Linux ownership only for this pair of analysis environments.
LINUX_ANALYSIS_IMAGE = "20261129.199.1"


def qualified_analysis_pair(host, linux_image):
    return (linux_image == LINUX_ANALYSIS_IMAGE
            and host.get("label") == "macos-26" and host.get("toolchain") == "baseline"
            and host.get("os_build") == "25G332" and host.get("image_version") == "20261130.0538.1"
            and host.get("sdk_build") == "25F70")


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def publish(file, **items):
    with Path(os.environ[file]).open("a") as stream:
        for key, value in items.items():
            print(f"{key}={value}", file=stream)


def selection():
    for role in ROLES:
        label = os.getenv(f"FORGE_MACOS_{role.upper()}_RUNNER") or DEFAULTS[role]
        if label not in PRODUCTION[role]:
            raise ValueError(f"{role}: unsupported production runner {label!r}; qualified: {list(PRODUCTION[role])}")
        publish("GITHUB_OUTPUT", **{role: label})


def validate_host(host, label, toolchain):
    spec = TOOLCHAINS[toolchain]
    expected = dict(label=label, architecture="arm64", system="Darwin", xcode=f"Xcode {spec.xcode}\nBuild version {spec.build}",
                    sdk=spec.sdk, sdk_build=spec.sdk_build, profile=spec.profile, toolchain=toolchain,
                    image=f"macos{label[6:]}", deployment_target=spec.deployment)
    linker = json.loads(host["linker"])
    if (not isinstance(linker, dict) or label not in {"macos-15", "macos-26"} or not host["os"].startswith(label[6:] + ".")
            or any(host.get(key) != value for key, value in expected.items())
            or host["compiler"].splitlines()[:1] != [spec.compiler] or linker.get("version") != spec.linker
            or "arm64" not in linker.get("architectures", [])
            or not all(host.get(key) for key in ("os_build", "image_version", "cmake", "profile_sha256"))):
        raise ValueError(f"Unsupported host/toolchain for {label}/{toolchain}: {host}")
    path = ROOT / "conan/profiles" / spec.profile
    if host["profile_sha256"] != hashlib.sha256(path.read_bytes()).hexdigest():
        raise ValueError(f"Conan profile differs from the checked-out {spec.profile}")


def record():
    label = os.environ["FORGE_MACOS_LABEL"]
    toolchain = os.getenv("FORGE_MACOS_TOOLCHAIN") or PRODUCTION[os.environ["FORGE_MACOS_ROLE"]][label]
    spec = TOOLCHAINS[toolchain]
    profile = spec.profile
    developer = f"/Applications/Xcode_{spec.xcode}.app/Contents/Developer"
    os.environ["DEVELOPER_DIR"] = developer
    deployment = spec.deployment
    host = dict(label=label, toolchain=toolchain, system=platform.system(), architecture=platform.machine(),
                os=output("sw_vers", "-productVersion"), os_build=output("sw_vers", "-buildVersion"),
                cpu=int(output("sysctl", "-n", "hw.ncpu")), memory=int(output("sysctl", "-n", "hw.memsize")),
                image=os.environ["ImageOS"], image_version=os.environ["ImageVersion"],
                xcode=output("xcodebuild", "-version"), sdk=output("xcrun", "--sdk", "macosx", "--show-sdk-version"),
                sdk_build=output("xcrun", "--sdk", "macosx", "--show-sdk-build-version"),
                compiler=output("xcrun", "clang++", "--version"), linker=output("xcrun", "ld", "-version_details"),
                cmake=output("cmake", "--version"), profile=profile, deployment_target=deployment,
                profile_sha256=hashlib.sha256((ROOT / "conan/profiles" / profile).read_bytes()).hexdigest())
    print(json.dumps(host, indent=2), flush=True)
    validate_host(host, label, toolchain)
    temp = Path(os.environ["RUNNER_TEMP"])
    (temp / "forge-host.json").write_text(json.dumps(host, sort_keys=True))
    portable = qualified_analysis_pair(host, os.getenv("FORGE_LINUX_IMAGE"))
    publish("GITHUB_ENV", DEVELOPER_DIR=developer, FORGE_APPLE_PROFILE=profile,
            FORGE_FULL_MACOS_LINT="0" if portable else "1")
    if toolchain == "matched":
        publish("GITHUB_ENV", MACOSX_DEPLOYMENT_TARGET=deployment)
    if os.getenv("FORGE_MACOS_ROLE") == "sanitize" and spec.debug_differential_deployment:
        publish("GITHUB_ENV", FORGE_DIFF_DEBUG_DEPLOYMENT_TARGET=spec.debug_differential_deployment)


if __name__ == "__main__":
    {"select": selection, "record": record}[sys.argv[1]]()
