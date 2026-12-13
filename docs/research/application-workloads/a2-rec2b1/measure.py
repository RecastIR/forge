"""Paired macOS ARM64 recovery measurements. Arguments: BASE_DEV CANDIDATE_DEV PRIVATE_PE_ROOT."""
from hashlib import sha256
import json
from pathlib import Path
import platform
import shlex
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
TESTS = HERE.parents[3] / "tests"
sys.path.insert(0, str(TESTS / "integration"))
import saved_import

SOURCE = HERE / "measure.cpp"
COLUMNS = ("wall_us", "parent_cpu_us", "lifetime_peak_rss_bytes")
SIDES = ("baseline", "candidate")


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def observer(build, output):
    """Use the unmodified archive and the executable_contract target's exact Dev recipes."""
    root = build / "tests"
    target = root / "CMakeFiles/executable_contract.dir"
    cache = dict(line.split("=", 1) for line in (build / "CMakeCache.txt").read_text().splitlines()
                 if "=" in line and not line.startswith(("#", "//")))
    check(cache["CMAKE_BUILD_TYPE:STRING"] == "Debug" and cache["CMAKE_GENERATOR:INTERNAL"] == "Unix Makefiles",
          "expected provisioned Dev Makefiles")
    flags = dict(line.split(" = ", 1) for line in (target / "flags.make").read_text().splitlines() if " = " in line)
    compile_args = [arg for key in ("CXX_DEFINES", "CXX_INCLUDES", "CXX_FLAGS") for arg in shlex.split(flags[key])]
    link = shlex.split((target / "link.txt").read_text())
    compiler = cache["CMAKE_CXX_COMPILER:FILEPATH"]
    obj = "CMakeFiles/executable_contract.dir/unit/executable.cpp.o"
    check(link[0] == compiler and link.count(obj) == 1 and link.count("../libforge_core.a") == 1
          and link[link.index("-o") + 1] == "executable_contract", "review configured link recipe")
    home = cache["CMAKE_HOME_DIRECTORY:INTERNAL"]
    recipe = [arg.replace(home, "$SRC") for arg in compile_args + link
              if not arg.startswith("-Wl,-cache_path_lto,")]
    identity = dict(archive_sha256=digest(build / "libforge_core.a"), compiler_sha256=digest(Path(compiler)),
                    recipe_sha256=sha256(json.dumps(recipe).encode()).hexdigest())
    temporary = output.with_suffix(".o")
    subprocess.run([compiler, *compile_args, "-c", SOURCE, "-o", temporary], cwd=root, timeout=120, check=True)
    link[link.index(obj)] = temporary
    link[link.index("-o") + 1] = output
    subprocess.run(link, cwd=root, timeout=120, check=True)
    identity["observer_sha256"] = digest(output)
    return identity, Path(cache["llvm-readobj:FILEPATH"])


def summary(samples):
    return {key: [min(column), median(column), max(column)]
            for key, column in zip(COLUMNS, zip(*samples), strict=True)}


def paired(tools, pe, base, expected):
    data = {side: dict(samples=[]) for side in SIDES}
    for pair in range(-1, 10):
        for side in SIDES if pair % 2 == 0 else SIDES[::-1]:
            result = subprocess.run([tools[side], pe, hex(base)], text=True, capture_output=True, timeout=30)
            row = data[side]
            refusal = expected[side]
            diagnostic = result.stderr.strip()
            check(result.returncode == int(bool(refusal)), (side, base, diagnostic))
            if refusal:
                check(diagnostic.startswith("LIFT_UNSUPPORTED_CONTROL_FLOW ") and refusal in diagnostic, diagnostic)
            else:
                check(not diagnostic, diagnostic)
            check(row.setdefault("diagnostic", diagnostic) == diagnostic, "disposition drift")
            profile = json.loads(result.stdout)
            stage, = profile["stages"]
            check(profile["schema"] == "forge.compilation-profile.v1" and profile["success"] == (not refusal)
                  and stage["stage"] == "recovery" and stage["complete"] and stage["failed"] == bool(refusal),
                  "incomplete recovery measurement")
            if pair >= 0:
                row["samples"].append([round(stage["wall_seconds"] * 1e6, 3),
                                       round(stage["parent_cpu_seconds"] * 1e6, 3),
                                       stage["parent_lifetime_peak_rss_end_bytes"]])
    for row in data.values():
        row["min_median_max"] = summary(row["samples"])
    differences = [[round(y - x, 3) for x, y in zip(a, b, strict=True)]
                   for a, b in zip(data["baseline"]["samples"], data["candidate"]["samples"], strict=True)]
    data["paired_candidate_minus_baseline_min_median_max"] = summary(differences)
    return data


def main(baseline, candidate, private):
    check((platform.system(), platform.machine()) == ("Darwin", "arm64"), "requires macOS ARM64")
    records = dict(columns=COLUMNS, source_sha256=digest(SOURCE), runner_sha256=digest(Path(__file__)),
                   warmups_per_side=1, pairs=10, first_pair=SIDES, alternating=True, tools={}, inputs={})
    manifest = json.loads((TESTS / "differential/workloads/qrencode/images.json").read_text())
    original = {row["case"]: row for row in json.loads((HERE.parent / "a2-rec2b/evidence/controls.json").read_text())}
    prior = json.loads((HERE.parent / "a2-crt1/native/admission.json").read_text())
    cases = {
        "direct": ("", ""),
        "saved": (original["saved"]["reason"], ""),
        "qualified repeated": ("CALL64r [ffd0]: unsupported register call", ""),
        "exhausted": (original["exhausted"]["reason"], "0x1127: CALL64r [ffd0]: saved import: state budget exhausted"),
        "Debug": (prior["Debug"]["failure"], prior["Debug"]["failure"]),
        "Release": (prior["Release"]["failure"],
                    "0x175d2: JMP64r [ffe0]: unsupported control transfer: unrecognized relative jump-table dispatch"),
    }
    with TemporaryDirectory() as temp:
        work = Path(temp)
        tools = {side: work / side for side in SIDES}
        left, first = observer(baseline, tools["baseline"])
        right, readobj = observer(candidate, tools["candidate"])
        check(first == readobj and left["recipe_sha256"] == right["recipe_sha256"], "different build recipes")
        check(left["archive_sha256"] != right["archive_sha256"], "same archive on both sides")
        records["tools"] = dict(baseline=left, candidate=right)
        for name, dispositions in cases.items():
            if name in manifest:
                pe = private / (name + "-1") / "bin/qrencode.exe"
                check(dict(bytes=pe.stat().st_size, sha256=digest(pe)) == manifest[name], "wrong frozen image")
            else:
                pe = saved_import.assemble(work, readobj, name)
                if name in original:
                    check(digest(pe) == original[name]["sha256"], name)
            record = dict(sha256=digest(pe), bases={})
            for base in saved_import.BASES:
                record["bases"][hex(base)] = paired(tools, pe, base, dict(zip(SIDES, dispositions, strict=True)))
            preferred, alternate = record["bases"].values()
            check(all(preferred[s]["diagnostic"] == alternate[s]["diagnostic"] for s in SIDES), "base drift")
            check(record["sha256"] == digest(pe), "input changed during measurement")
            records["inputs"][name] = record
    return records


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    print(json.dumps(main(*(Path(p).resolve() for p in sys.argv[1:])), indent=2))
