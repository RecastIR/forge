"""Verify retained producer identities and extract static FunctionLift graph witnesses."""
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from original import BINARY, HERE, ROOT, STOP, SUITE, check, digest, inputs, read

sys.path.insert(0, str(HERE.parent))
import measure

PYTHON = "/opt/homebrew/opt/python@3.12/bin/python3.12"
COST = read(HERE.parent / "follow-up/cost.json")["tools"]
ARMS = ("base", "reviewed", "corrected")


def toolchain():
    child = subprocess.check_output([sys._base_executable, "-B", "-c", "import sys; print(sys.executable)"],
                                    text=True).strip()
    check(PYTHON == sys.executable == sys._base_executable == child, "launcher drift")
    check(platform.system() == "Darwin" and platform.machine() == "arm64", "host")
    paths = (STOP / "focus" / SUITE / "cmake-workers/2/tests/native-inputs-Release.txt").read_text()
    tools = {path: digest(Path(path)) for path in paths.splitlines() if not path.startswith(str(ROOT) + "/")}
    for name in ("opt", "llc", "cmake"):
        check(str(Path(shutil.which(name)).absolute()) in tools, name)
    tools[PYTHON] = digest(Path(PYTHON))
    return {path.replace(os.environ["TOOLS"], "$TOOLS"): key for path, key in tools.items()}


def builds():
    result = {}
    for arm, source in zip(ARMS, (Path(os.environ["BASE_SRC"]), Path(os.environ["REVIEW_SRC"]), ROOT),
                           strict=True):
        expected = COST[arm]
        source = source.resolve()
        build = source / "build/tmp/rec2b1a/focus/dev"
        subprocess.run(["git", "diff", "--quiet", expected["revision"], "--", "compiler", "cli", "runtime",
                        "tests", "cmake", "CMakeLists.txt"], cwd=source, check=True)
        for file, key in expected["lift_sha256"].items():
            check(digest(source / "compiler/src/lift" / file) == key, file)
        cache = (build / "CMakeCache.txt").read_text().splitlines()
        for key in ("Python3_EXECUTABLE", "_Python3_EXECUTABLE"):
            value, = [line.split("=", 1)[1] for line in cache if line.startswith(key + ":")]
            check(value == PYTHON, key)
        for name, key in (("forge", "forge"), ("libforge_core.a", "archive_sha256"),
                          ("tests/executable_contract", "contract")):
            check(digest(build / name) == expected[key], (arm, name))
        result[arm] = build
    return result


def main(work):
    tools = toolchain()
    roots = builds()
    data = inputs()
    work.mkdir()
    pe = work / BINARY.name
    pe.write_bytes(data[str(BINARY)])
    measure.SOURCE = HERE / "graph.cpp"
    report = dict(platform=platform.platform(), python=sys.version, tools_at_inspection=tools,
                  graph_source=digest(measure.SOURCE), fixture=digest(pe), graphs={})
    for arm, build in roots.items():
        dest = work / arm
        target = Path("tests/CMakeFiles/executable_contract.dir")
        (dest / target).mkdir(parents=True)
        for name in ("CMakeCache.txt", "libforge_core.a", target / "flags.make"):
            shutil.copyfile(build / name, dest / name)
        link = (build / target / "link.txt").read_text()
        cache = dest / "lto"
        cache.mkdir()
        (dest / target / "link.txt").write_text(link.replace(str(STOP / "lto"), str(cache)))
        observer = dest / "graph"
        identity, _ = measure.observer(dest, observer)
        for key in ("archive_sha256", "compiler_sha256", "recipe_sha256"):
            check(identity[key] == COST[arm][key], (arm, key))
        path = dest / "graph.txt"
        path.write_bytes(subprocess.check_output([observer, pe], timeout=30))
        lines = path.read_text().splitlines()
        report["graphs"][arm] = dict(identity, revision=COST[arm]["revision"], forge=COST[arm]["forge"],
                                     graph=digest(path), functions=[s for s in lines if s.startswith("function ")],
                                     blocks=sum(s.startswith("block ") for s in lines),
                                     steps=sum(s.startswith("step ") for s in lines))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
