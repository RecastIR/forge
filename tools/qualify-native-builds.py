"""Compare fresh native build trees on one host."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests/differential"))
from differential import run
from evidence import native_tools


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timed(args, log, env):
    begin = time.monotonic()
    peak = 0
    with log.open("w") as stream, subprocess.Popen(
            args, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT) as process:
        while process.poll() is None:
            rows = [tuple(map(int, row.split())) for row in output("ps", "-axo", "pid=,ppid=,rss=").splitlines()]
            children = {process.pid}
            while new := {pid for pid, parent, _ in rows if parent in children} - children:
                children.update(new)
            peak = max(peak, sum(rss for pid, _, rss in rows if pid in children))
            time.sleep(0.25)
    if process.returncode:
        print(log.read_text()[-8000:], file=sys.stderr)
        raise SystemExit(f"{log}: exit {process.returncode}")
    return dict(seconds=round(time.monotonic() - begin, 2), peak_process_tree_rss_kib=peak)


def mach(path):
    loads = output("xcrun", "vtool", "-show-build", path)
    fields = dict(re.findall(r"^\s*(platform|minos|sdk)\s+(\S+)$", loads, re.M))
    if set(fields) != {"platform", "minos", "sdk"} or fields["platform"] != "MACOS":
        raise ValueError(f"invalid Mach-O build contract: {path}")
    fields["arch"] = output("lipo", "-archs", path)
    fields["dylibs"] = [line.strip() for line in output("otool", "-L", path).splitlines()[1:]]
    fields["forge_symbols"] = sorted(
        symbol for symbol in output("nm", "-gjU", path).splitlines() if symbol.startswith("_forge_"))
    entry = "_forge_lifted_with_runtime" if path.name == "differential_runtime_pairs" else "_forge_lifted"
    if entry not in fields["forge_symbols"]:
        raise ValueError(f"missing harness entry point: {path}")
    return fields


def inventory(folder, expected):
    suite = json.loads((folder / "suite.json").read_text())
    if (suite["status"], suite["passed"], suite["uncovered"], suite["blocked"]) != ("passed", 62, 16, 2):
        raise ValueError(f"incomplete Debug suite: {folder}")
    rows = {}
    for entry in suite["cases"]:
        case = folder / entry["fixture_id"]
        report = json.loads((folder / entry["report"]).read_text())
        row = {key: report[key] for key in ("status", "scope", "binary_sha256", "reference", "stages")}
        if report["status"] == "passed":
            row["ir_sha256"] = digest(case / "generated/lifted.ll")
            row["variants"] = {}
            for name in ("baseline", "o2"):
                variant = case / name
                executable, = (variant / "native/bin").glob("differential_*")
                contract = mach(executable)
                if expected != (contract["arch"], contract["minos"], contract["sdk"]):
                    raise ValueError(f"unexpected architecture, minimum OS or SDK: {executable}: {contract}")
                result = report["variants"][name]
                row["variants"][name] = dict(
                    compiler_ir=result["compiler_ir_sha256"], exit=result["native_exit_code"],
                    stdout=digest(variant / "stdout.bin"), stderr=digest(variant / "stderr.bin"),
                    native=contract)
        rows[entry["fixture_id"]] = row
    return rows


def build_counts(path, *, generator=None):
    counts = Counter()
    logs = path.rglob("compilation.log") if path.is_dir() else (path,)
    for log in logs:
        for line in log.read_text(errors="replace").splitlines():
            if generator == "Xcode":
                name = line.partition(" ")[0]
                if name in ("CompileC", "Ld", "Libtool", "ExecuteExternalTool"):
                    counts[name] += 1
            elif re.search(r"\bclang(?:\+\+)? .* -c ", line):
                counts["clang_compile"] += 1
            elif re.search(r"\bclang(?:\+\+)? .* -o .*differential_\w+", line):
                counts["clang_link"] += 1
    return dict(counts)


def write(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def record_flags(folder, path):
    with path.open("w") as stream:
        for case in ("arithmetic/add_i64", "frames/calculate", "imports/last_error"):
            log = folder / "debug" / case / "baseline/compilation.log"
            contents = log.read_text()
            print(contents, file=stream)
            for line in contents.splitlines():
                if ".resp" not in line or " -c " not in line:
                    continue
                for arg in shlex.split(line):
                    if arg.startswith("@") and arg.endswith(".resp"):
                        response = Path(arg[1:])
                        if response.is_file():
                            print(response, response.read_text(), file=stream)


def differential(options, env):
    reference = options.baseline.resolve()
    inputs = options.inputs.resolve()
    forge = options.forge.resolve()
    suite = json.loads((reference / "suite.json").read_text())
    if native_tools(forge) != suite["native_tools"]:
        raise ValueError("Forge or its helpers differ from the published Debug suite")
    sdk = output("xcrun", "--sdk", "macosx", "--show-sdk-version")
    sdk_root = output("xcrun", "--sdk", "macosx", "--show-sdk-path")
    env.update(SDKROOT=sdk_root, MACOSX_DEPLOYMENT_TARGET=options.deployment,
               CC=output("xcrun", "--find", "clang"), CXX=output("xcrun", "--find", "clang++"),
               CXXFLAGS="-O0 -g -DDEBUG=1", CMAKE_BUILD_PARALLEL_LEVEL="1", VERBOSE="1",
               FORGE_DIFF_INPUT_ARTIFACT=suite["fixture_artifact_id"],
               FORGE_DIFF_TESTED_TOOLS=json.dumps(suite["native_tools"]))
    for key in ("CMAKE_ARGS", "CMAKE_TOOLCHAIN_FILE", "CMAKE_CXX_COMPILER_LAUNCHER", "LDFLAGS"):
        env.pop(key, None)
    results = {}
    expected = ("arm64", options.deployment, sdk)
    observations = inventory(reference, expected)
    write(options.output / "published-contract.json", observations)
    for index, generator in enumerate(("Xcode", "Ninja", "Ninja", "Xcode"), 1):
        label = f"{index}-{generator}"
        folder = options.output / label
        metrics = timed([sys.executable, "-B", __file__, "run-debug", str(folder), str(inputs), str(forge)],
                        options.output / f"{label}.log", dict(env, CMAKE_GENERATOR=generator))
        log = (options.output / f"{label}.log").read_text()
        metrics["worker_profile"] = next(line for line in log.splitlines() if line.startswith("Differential debug:"))
        metrics.update(commands=build_counts(folder, generator=generator),
                       artifact_bytes=sum(path.stat().st_size for path in folder.rglob("*") if path.is_file()),
                       executable_bytes=sum(path.stat().st_size for path in folder.glob("debug/*/*/*/native/bin/*")))
        results[label] = metrics
        print(label, json.dumps(metrics), flush=True)
        record_flags(folder, options.output / f"{label}-flags.log")
        current = inventory(folder / "debug", expected)
        write(options.output / f"{label}-contract.json", current)
        write(options.output / "differential.json", results)
        changed = [name for name in observations.keys() | current.keys()
                   if current.get(name) != observations.get(name)]
        if changed:
            raise ValueError(f"{label}: different contracts or observations for {changed}")


def presets(options, env):
    build = options.output / "preset-build"
    launcher = output("which", "ccache")
    cache = options.output / "objects"
    env.update(BUILD_ROOT=str(build), CCACHE_DIR=str(cache), CCACHE_COMPILERCHECK="content",
               CCACHE_MAXSIZE="256M", CMAKE_BUILD_PARALLEL_LEVEL="3")
    base_args = [arg for arg in shlex.split(env.get("CMAKE_ARGS", ""))
                 if not arg.startswith(("-DCMAKE_CXX_COMPILER_LAUNCHER=", "-DCMAKE_C_COMPILER_LAUNCHER="))]
    results = {}
    for name in ("uncached", "cold", "warm"):
        (build / "tmp").mkdir(parents=True)
        env["CCACHE_STATSLOG"] = str(options.output / f"{name}-ccache.log")
        if name != "uncached":
            subprocess.run([launcher, "--zero-stats"], env=env, check=True)
        for preset in ("release", "xcode"):
            with (options.output / f"{name}-{preset}-provision.log").open("w") as stream:
                subprocess.run(["make", "provision", f"PRESET={preset}", "CACHE_ONLY=1"], env=env,
                               check=True, stdout=stream, stderr=subprocess.STDOUT)
        options_cache = []
        if name != "uncached":
            options_cache = [f"-DCMAKE_CXX_COMPILER_LAUNCHER={launcher}",
                             f"-DCMAKE_XCODE_ATTRIBUTE_C_COMPILER_LAUNCHER={launcher}"]
        preset_env = dict(env, CMAKE_ARGS=shlex.join(base_args + options_cache), VERBOSE="1",
                          FORGE_CI_TIMING_FILE=str(options.output / f"{name}-presets.tsv"))
        if preset_env.get("LDFLAGS", "").startswith("-Wl,-cache_path_lto,"):
            lto = options.output / f"{name}-lto"
            lto.mkdir()
            preset_env["LDFLAGS"] = f"-Wl,-cache_path_lto,{lto}"
        args = ["./tools/test-forge.sh", "--native-presets"]
        if env.get("GITHUB_ACTIONS") == "true":
            args[:0] = ["/usr/bin/sandbox-exec", "-p", '(version 1)(allow default)(deny network-outbound (remote ip "*:*"))']
        metrics = timed(args, options.output / f"{name}-presets.log", preset_env)
        metrics["stages"] = Path(preset_env["FORGE_CI_TIMING_FILE"]).read_text()
        if name != "uncached":
            stats = subprocess.check_output([launcher, "--show-stats"], env=env, text=True)
            metrics["ccache"] = stats
        results[name] = metrics
        print(name, json.dumps(metrics), flush=True)
        build.rename(options.output / f"{name}-preset-build")
    write(options.output / "presets.json", results)


def main():
    if sys.argv[1] == "run-debug":
        folder, inputs, forge = map(Path, sys.argv[2:])
        return run("debug", output=folder, binaries=inputs / "fixtures/windows-x64",
                   references=inputs / "differential/reference/windows-x64/wine",
                   forge=forge, jobs=4, record_tools=True)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("differential", "presets"))
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--forge", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--deployment", default="26.5")
    options = parser.parse_args()
    options.output = options.output.resolve()
    options.output.mkdir(parents=True)
    env = dict(os.environ)
    env.pop("GITHUB_OUTPUT", None)
    env.pop("GITHUB_STEP_SUMMARY", None)
    if options.mode == "differential":
        if not all((options.inputs, options.forge, options.baseline)):
            parser.error("differential requires --inputs, --forge and --baseline")
        differential(options, env)
    else:
        presets(options, env)
    return 0


if __name__ == "__main__":
    sys.exit(main())
