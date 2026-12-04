"""Select and verify the macOS environments used by hosted Forge workflows."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ROLES = ("dev", "sanitize", "presets")
# Promotion requires a successful full compatibility trial on this configuration.
DEFAULTS = dict.fromkeys(ROLES, "macos-26")
PRODUCTION = {role: {"macos-26": "baseline"} for role in ROLES}
TOOLCHAINS = {
    "baseline": ("26.6", "17F113", "26.5", 21, "macos-arm64-appleclang"),
    "matched": ("26.3", "17C529", "26.2", 17, "macos-arm64-appleclang17"),
}


# CI.3b established sole Linux ownership only for this pair of analysis environments.
LINUX_ANALYSIS_IMAGE = "20261129.199.1"


def qualified_mac_analysis(host):
    return (host.get("label") == "macos-26" and host.get("toolchain") == "baseline"
            and host.get("os_build") == "25G332" and host.get("image_version") == "20261130.0538.1"
            and host.get("sdk_build") == "25F70")


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def publish(file, **items):
    with Path(os.environ[file]).open("a") as stream:
        for key, value in items.items():
            print(f"{key}={value}", file=stream)


def selection():
    publish("GITHUB_OUTPUT", linux_image=os.environ["ImageVersion"])
    for role in ROLES:
        label = os.getenv(f"FORGE_MACOS_{role.upper()}_RUNNER") or DEFAULTS[role]
        if label not in PRODUCTION[role]:
            raise ValueError(f"{role}: unsupported production runner {label!r}; qualified: {list(PRODUCTION[role])}")
        publish("GITHUB_OUTPUT", **{role: label})


def validate_host(host, label, toolchain):
    xcode, build, sdk, major, profile = TOOLCHAINS[toolchain]
    expected = dict(label=label, architecture="arm64", system="Darwin", xcode=f"Xcode {xcode}\nBuild version {build}",
                    sdk=sdk, profile=profile, toolchain=toolchain)
    if (label not in {"macos-15", "macos-26"} or not host["os"].startswith(label[6:] + ".")
            or any(host.get(key) != value for key, value in expected.items())
            or not re.match(rf"Apple clang version {major}\.", host["compiler"])
            or not all(host.get(key) for key in ("os_build", "sdk_build", "linker", "image", "image_version",
                                                 "deployment_target", "cmake", "profile_sha256"))):
        raise ValueError(f"Unsupported host/toolchain for {label}/{toolchain}: {host}")
    path = ROOT / "conan/profiles" / profile
    if host["profile_sha256"] != hashlib.sha256(path.read_bytes()).hexdigest():
        raise ValueError(f"Conan profile differs from the checked-out {profile}")


def record():
    label = os.environ["FORGE_MACOS_LABEL"]
    toolchain = os.environ["FORGE_MACOS_TOOLCHAIN"]
    xcode, _, _, _, profile = TOOLCHAINS[toolchain]
    developer = f"/Applications/Xcode_{xcode}.app/Contents/Developer"
    os.environ["DEVELOPER_DIR"] = developer
    deployment = "15.0" if toolchain == "matched" else "generator-default"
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
    portable = qualified_mac_analysis(host) and os.getenv("FORGE_LINUX_IMAGE") == LINUX_ANALYSIS_IMAGE
    publish("GITHUB_ENV", DEVELOPER_DIR=developer, FORGE_APPLE_PROFILE=profile,
            FORGE_FULL_MACOS_LINT="0" if portable else "1")
    if toolchain == "matched":
        publish("GITHUB_ENV", MACOSX_DEPLOYMENT_TARGET=deployment)


if __name__ == "__main__":
    {"select": selection, "record": record}[sys.argv[1]]()
