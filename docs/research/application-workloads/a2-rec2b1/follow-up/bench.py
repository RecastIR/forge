"""Matched macOS Dev recovery trials. Arguments: BASE REVIEWED CORRECTED PRIVATE_IMAGES."""
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import time_ns

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import measure
import omissions
import saved_import
from measure import check, digest

NAMES = ("direct", "saved", "qualified repeated", "split", "split different",
         "split resumed frame_mismatch", "table", "exhausted", "edge limit", "Debug", "Release")
SIDES = ("base", "reviewed", "corrected", "compact", "incremental")


def source(build):
    return Path(next(line.split("=", 1)[1] for line in (build / "CMakeCache.txt").read_text().splitlines()
                     if line.startswith("CMAKE_HOME_DIRECTORY:")))


def identity(build):
    root = source(build)
    files = ("cfg.cpp", "cfg.h", "guarded_call.cpp", "guarded_call.h", "recovery.cpp", "recovery.h")
    return dict(revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
                lift_sha256={f: digest(root / "compiler/src/lift" / f) for f in files},
                forge=digest(build / "forge"), contract=digest(build / "tests/executable_contract"))


def assemble(work, readobj, private, name):
    if name in ("Debug", "Release"):
        pe = private / (name + "-1") / "bin/qrencode.exe"
        manifest = json.loads((measure.TESTS / "differential/workloads/qrencode/images.json").read_text())
        check(dict(bytes=pe.stat().st_size, sha256=digest(pe)) == manifest[name], name)
        return pe
    if name == "edge limit":
        # Same recognized table, with many independent entries to the reload.
        original = saved_import.SOURCE
        text = original.read_text().replace("cmpl $1, %ecx", "cmpl $253, %ecx")
        text = text.replace("    .long .Lreload-.Lchoices, .Lreplace-.Lchoices",
                            "    .rept 254\n    .long .Lreload-.Lchoices\n    .endr")
        check(text.count(".rept 254") == text.count("cmpl $253, %ecx") == 1, "table recipe")
        saved_import.SOURCE = work / "edges.s"
        saved_import.SOURCE.write_text(text)
        try:
            return saved_import.assemble(work, readobj, "table")
        finally:
            saved_import.SOURCE = original
    pe = saved_import.assemble(work, readobj, name)
    ledger = json.loads((HERE.parent / "controls.json").read_text())
    row, = [r for r in ledger["originals"] + ledger["additional"] if r["case"] == name]
    check(row["sha256"] == digest(pe), name)
    return pe


def variants(work, reviewed, corrected, tools):
    # Both variants use the compact Step in every TU. Supply the reviewed eager
    # discovery as a private object. The new walk's optional hook stays empty.
    check(corrected == omissions.DEV, "set BUILD_ROOT to the corrected Dev parent")
    eager = (source(reviewed) / "compiler/src/lift/cfg.cpp").read_text()
    anchor = "std::optional<uint16_t> frameAfter(const Step &step) const;"
    check(eager.count(anchor) == 1, "review cache anchor")
    cached = eager.replace(anchor, """
            mutable const Step *previousFrame = nullptr;
            mutable std::optional<uint16_t> previousDepth;
            std::optional<uint16_t> transfer(const Step &step) const;
            std::optional<uint16_t> frameAfter(const Step &step) const {
                if (!step.frameDepth) return {};
                if (previousFrame != &step) {
                    previousFrame = &step;
                    previousDepth = transfer(step);
                }
                return previousDepth;
            }""").replace("Discovery::frameAfter(", "Discovery::transfer(")
    rows = {}
    for key, text in (("compact", eager), ("incremental", cached)):
        folder = work / key
        folder.mkdir()
        unit = folder / "cfg.cpp"
        unit.write_text(text)
        obj = omissions.compile_object(folder, unit)
        link = shlex.split((corrected / "tests/CMakeFiles/executable_contract.dir/link.txt").read_text())
        tools[key] = folder / "trial"
        link[link.index("-o") + 1] = tools[key]
        i = link.index("CMakeFiles/executable_contract.dir/unit/executable.cpp.o")
        link[i:i + 1] = [tools["corrected"].with_suffix(".o"), obj]
        omissions.run(corrected / "tests", *link, timeout=120)
        rows[key] = dict(source=digest(unit), object=digest(obj), observer_sha256=digest(tools[key]))
    return rows


def sample(tool, pe, base):
    run = subprocess.run([tool, pe, hex(base)], capture_output=True, text=True, timeout=30)
    profile = json.loads(run.stdout)
    stage, = profile["stages"]
    check(profile["schema"] == "forge.compilation-profile.v1" and stage["stage"] == "recovery"
          and stage["complete"] and run.returncode in (0, 1)
          and profile["success"] == (run.returncode == 0) and stage["failed"] == bool(run.returncode)
          and bool(run.stderr) == bool(run.returncode), run.stderr)
    return run.stderr.strip(), [round(stage["wall_seconds"] * 1e6, 3),
                                round(stage["parent_cpu_seconds"] * 1e6, 3),
                                stage["parent_lifetime_peak_rss_end_bytes"]]


def main(baseline, reviewed, corrected, private):
    check((platform.system(), platform.machine()) == ("Darwin", "arm64"), "macOS ARM64 only")
    output = dict(columns=measure.COLUMNS, source=digest(measure.SOURCE), runner=digest(Path(__file__)),
                  inputs={}, tools={}, order=[], host=platform.platform())
    with TemporaryDirectory() as temp:
        work = Path(temp)
        tools = {}
        for key, folder in zip(SIDES[:3], (baseline, reviewed, corrected), strict=True):
            tools[key] = work / key
            config, readobj = measure.observer(folder, tools[key])
            output["tools"][key] = dict(**identity(folder), **config, readobj=str(readobj))
        for field in ("recipe_sha256", "compiler_sha256", "readobj"):
            check(len({tool[field] for tool in output["tools"].values()}) == 1, field)
        output["tools"].update(variants(work, reviewed, corrected, tools))
        for pair in range(30):
            i = (pair // 2) % len(SIDES)
            order = SIDES[i:] + SIDES[:i]
            output["order"].append(order[::-1] if pair % 2 else order)
        output["start_ns"] = time_ns()
        for name in NAMES:
            pe = assemble(work, readobj, private, name)
            record = dict(sha256=digest(pe), diagnostics={}, bases={})
            output["inputs"][name] = record
            for base in saved_import.BASES:
                rows = {side: [] for side in SIDES}
                warm = {}
                for pair, order in enumerate([SIDES, *output["order"]]):
                    for side in order:
                        error, values = sample(tools[side], pe, base)
                        check(record["diagnostics"].setdefault(side, error) == error, name)
                        if pair:
                            rows[side].append(values)
                        else:
                            warm[side] = values
                errors = record["diagnostics"]
                check(len({errors[s] for s in SIDES[1:]}) == 1, errors)
                if name in ("Debug", "direct"):
                    check(errors["base"] == errors["reviewed"], errors)
                if name == "edge limit":
                    check(errors["reviewed"].endswith("saved import: edge budget exhausted"), errors)
                record["bases"][hex(base)] = dict(warmup=warm, samples=rows)
            check(record["sha256"] == digest(pe), name)
            print("sampled", name, file=sys.stderr, flush=True)
        output["end_ns"] = time_ns()
        for key, binary in tools.items():
            check(output["tools"][key]["observer_sha256"] == digest(binary), key)
    return output


if __name__ == "__main__":
    print(json.dumps(main(*(Path(p).resolve() for p in sys.argv[1:])), indent=1))
