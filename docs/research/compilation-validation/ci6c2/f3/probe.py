"""Capture the two F3 O0 link controls on Darwin ARM64."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
DEVELOPER = Path("/Applications/Xcode_26.6.app/Contents/Developer")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def run(evidence, name, argv, *, env=None, expected=0):
    remaining = int(os.environ["DIAGNOSTIC_DEADLINE"]) - time.time()
    require(remaining > 0, f"{name}: assigned deadline reached")
    argv = list(map(os.fsdecode, argv))
    print(json.dumps([name, argv]), flush=True)
    write(evidence / f"{name}.command.json", argv)
    try:
        result = subprocess.run(argv, capture_output=True, timeout=min(35, remaining), env=env)
    except subprocess.TimeoutExpired as error:
        (evidence / f"{name}.stdout").write_bytes(error.stdout or b"")
        (evidence / f"{name}.stderr").write_bytes(error.stderr or b"")
        write(evidence / f"{name}.status.json", {"timeout": True})
        raise
    (evidence / f"{name}.stdout").write_bytes(result.stdout)
    (evidence / f"{name}.stderr").write_bytes(result.stderr)
    write(evidence / f"{name}.status.json", {"exit": result.returncode})
    if expected is not None:
        require(result.returncode == expected, f"{name}: exit {result.returncode}, expected {expected}")
    return result


def executable_identity(command):
    path = Path(command)
    return {"path": str(path), "resolved": str(path.resolve(strict=True)), "sha256": digest(path)}


ATOMIC = ("__atomic_monitor_global", "__atomic_wait_global_table", "__atomic_notify_all_global_table")


def inspect_sdk(evidence, sdk, nm, capture):
    sdk = Path(sdk).resolve(strict=True)
    stub = (sdk / "usr/lib/libc++.tbd").resolve(strict=True)
    require(stub.is_relative_to(sdk) and stub.is_file(), "invalid SDK libc++ stub path")
    raw = stub.read_bytes()
    require(bool(raw.strip()), "empty SDK libc++ stub")
    raw_lines = [line for line in raw.decode().splitlines() if "__atomic_" in line]
    (evidence / "sdk-libcxx-atomic.txt").write_text("".join(line + "\n" for line in raw_lines))
    identity = {"path": str(stub), "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                "raw_atomic_lines": len(raw_lines)}
    write(evidence / "sdk-libcxx.json", identity)

    result = capture("sdk-libcxx-exports", nm, "--arch=arm64", "--defined-only", "--extern-only", stub)
    exports = result.stdout.decode()
    require(re.search(r"^/usr/lib/libc\+\+(?:\.1)?\.dylib \(for architecture arm64\):$", exports, re.M),
            "SDK libc++ stub lacks a parsed ARM64 slice")
    symbol_lines = [line for line in exports.splitlines() if "__atomic_" in line]
    write(evidence / "sdk-libcxx.json",
          identity | {"parsed_atomic_lines": len(symbol_lines),
                      "parsed_atomic_symbols": symbol_lines,
                      "expected_atomic_matches": [symbol for symbol in ATOMIC if symbol in exports]})


def libcxx_paths(search):
    _, marker, tail = search.partition("#include <...> search starts here:")
    lines, end, _ = tail.partition("End of search list.")
    require(marker and end, "compiler did not report an include search list")
    return [Path(line.strip()) for line in lines.splitlines() if line.strip().endswith("/include/c++/v1")]


def header_identity(header, version):
    real = header.resolve(strict=True)
    return {"directory": str(header), "resolved": str(real), "version": version,
            "sha256": {name: digest(real / name) for name in ("version", "latch", "atomic", "__config")}}


def scalar_probe(evidence, temp, llvm):
    old = json.loads((HERE / "scalar-input.json").read_bytes())
    env = os.environ.copy()
    env["DEVELOPER_DIR"] = str(DEVELOPER)
    target = old["target"]

    def capture(name, *argv, expected=0):
        return run(evidence, name, argv, env=env, expected=expected)

    def output(name, *argv, standard_error=False):
        result = capture(name, *argv)
        return (result.stderr if standard_error else result.stdout).decode().strip()

    require(output("xcode", "xcodebuild", "-version") == "Xcode 26.6\nBuild version 17F113",
            "retained Xcode build unavailable")
    sdk = output("sdk-path", "xcrun", "--sdk", "macosx", "--show-sdk-path")
    require(output("sdk-version", "xcrun", "--sdk", "macosx", "--show-sdk-version") == "26.5"
            and output("sdk-build", "xcrun", "--sdk", "macosx", "--show-sdk-build-version") == "25F70",
            "retained macOS SDK unavailable")
    require(Path(sdk).resolve(strict=True) == Path(old["sdk"]).resolve(strict=True),
            "selected SDK differs from retained SDK")
    sdk = old["sdk"]
    driver = output("apple-driver-path", "xcrun", "--find", "clang++")
    linker = output("apple-linker-path", "xcrun", "--find", "ld")
    paths = {"clang++": str(llvm / "clang++"), "opt": str(llvm / "opt"), "llc": str(llvm / "llc"),
             "link-driver": driver, "linker": linker}
    for name, path in paths.items():
        require(digest(path) == old["tools"][name]["sha256"], f"{name}: tool differs from retained tool")
    tools = paths | {"llvm-nm": str(llvm / "llvm-nm")}
    write(evidence / "scalar-tools.json", {name: executable_identity(path) for name, path in tools.items()})
    for name, path in tools.items():
        capture("tool-" + name, path, "-version_details" if name == "linker" else "--version")

    for name, checksum in old["sources"].items():
        source = ROOT / name
        require(digest(source) == checksum, f"archived source differs: {name}")
        copy = temp / "sources" / name
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(source.read_bytes())

    out = temp / "O0/native"
    out.mkdir(parents=True)
    original_paths = {item["path"]: paths[name] for name, item in old["tools"].items()}
    original_paths["--ld-path=" + old["tools"]["linker"]["path"]] = "--ld-path=" + linker

    def retained(name):
        return [str(temp) + word[len(old["output"]):] if word.startswith(old["output"] + "/")
                else original_paths.get(word, word) for word in old["commands"][name]]

    environment = retained("cxx-environment")
    macros = output("original-cxx-environment", *environment)
    require(re.search(r"^#define _LIBCPP_VERSION 230105$", macros, re.M), "original libc++ version differs")
    original_headers = libcxx_paths(output("original-header-search", *environment, "-v", standard_error=True))
    require(bool(original_headers), "pinned Clang did not report libc++ headers")
    write(evidence / "original-header-identity.json", header_identity(original_headers[0], "230105"))
    inspect_sdk(evidence, sdk, tools["llvm-nm"], capture)

    for name in ("O0-native-atomic-access-opt", "O0-native-atomic-access-object", "O0-native-compile",
                 "O0-helpers-compile"):
        capture("original-" + name, *retained(name))
    atomic_object = digest(out / "atomic-access.o")

    def select_apple_headers():
        apple_search = output("apple-header-search", driver, "-std=c++20", "--target=" + target, "-isysroot", sdk,
                              "-E", "-v", "-x", "c++", "/dev/null", standard_error=True)
        header_paths = libcxx_paths(apple_search)
        require(bool(header_paths), "selected Apple libc++ header path unavailable")
        header = header_paths[0]
        require(header.resolve(strict=True).is_relative_to(DEVELOPER.resolve(strict=True)),
                "selected libc++ headers are outside Xcode")
        header_flags = ["-nostdinc++", "-isystem", str(header)]
        selected = [environment[0], *header_flags, *environment[1:]]
        candidate_search = output("candidate-header-search", *selected, "-v", standard_error=True)
        candidates = libcxx_paths(candidate_search)
        require(candidates and candidates[0].resolve(strict=True) == header.resolve(strict=True),
                "pinned Clang did not select the Apple headers")
        apple_macros = output("apple-cxx-environment", driver, *environment[1:])
        candidate_macros = output("candidate-cxx-environment", *selected)
        versions = [re.findall(r"^#define _LIBCPP_VERSION (\d+)$", text, re.M)
                    for text in (apple_macros, candidate_macros)]
        require(len(versions[0]) == 1 and versions[0] == versions[1] and versions[0] != ["230105"],
                "candidate libc++ version does not match the selected Apple headers")
        write(evidence / "candidate-header-identity.json", header_identity(header, versions[0][0]))
        return header_flags

    links = {}
    original_expansion = None
    original_symbols = []
    for control in ("original", "candidate"):
        if control == "candidate":
            header_flags = select_apple_headers()
            for name in ("O0-native-compile", "O0-helpers-compile"):
                argv = retained(name)
                capture("candidate-" + name, argv[0], *header_flags, *argv[1:])
            require(digest(out / "atomic-access.o") == atomic_object, "atomic-access.o changed")
        for name in ("native", "helpers", "atomic-access"):
            path = out / (name + ".o")
            symbols = output(f"{control}-{name}-undefined", "xcrun", "nm", "-u", str(path))
            write(evidence / f"{control}-{name}-object.json", {"path": str(path), "sha256": digest(path)})
            if control == "original" and name == "native":
                original_symbols = [symbol for symbol in ATOMIC if symbol in symbols]
        expansion = capture(control + "-link-plan", *retained("O0-link-plan")).stderr.decode()
        linker_line, = [line for line in expansion.splitlines() if line.strip().startswith(f'"{linker}"')]
        expanded = shlex.split(linker_line)
        require(all(value in expanded for value in ("-platform_version", "-syslibroot", "-lc++")),
                "retained linker expansion is incomplete")
        platform_version = expanded.index("-platform_version")
        require(expanded[platform_version + 1:platform_version + 4] == ["macos", "11.0.0", "26.5"]
                and Path(expanded[expanded.index("-syslibroot") + 1]).resolve(strict=True) == Path(sdk).resolve(),
                "retained deployment or SDK changed")
        if control == "original":
            original_expansion = expanded
        else:
            require(expanded == original_expansion, "candidate linker expansion differs from the original")
        result = capture(control + "-link", *retained("O0-link"), expected=None)
        links[control] = result.returncode
        write(evidence / "link-exits.json", links)
        if control == "original":
            stderr = result.stderr.decode()
            reproduced = (result.returncode != 0 and "Undefined symbols for architecture arm64" in stderr
                          and original_symbols == list(ATOMIC) and all(symbol in stderr for symbol in ATOMIC))
        if result.returncode == 0:
            product = out / "experiment"
            capture(control + "-load-commands", "xcrun", "otool", "-l", str(product))
            write(evidence / (control + "-product.json"), {"sha256": digest(product)})
            product.unlink()
    require(reproduced, "original atomic link failure did not reproduce")
    require(links["candidate"] == 0, "matching Apple headers did not fix the O0 link")


def main():
    require((platform.system(), platform.machine()) == ("Darwin", "arm64"), "Darwin ARM64 required")
    evidence, temporary, llvm = map(Path, sys.argv[1:])
    evidence.mkdir(exist_ok=True)
    try:
        scalar_probe(evidence, temporary / "scalar", llvm)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        write(evidence / "outcomes.json", {"F3": {"passed": False, "error": str(error)}})
        print(f"F3: {error}", file=sys.stderr, flush=True)
        return 1
    write(evidence / "outcomes.json", {"F3": {"passed": True}})
    return 0


if __name__ == "__main__":
    sys.exit(main())
