"""Matched live fixture measurements. No hosted or application inference."""

from contextlib import ExitStack
from datetime import datetime
import json
import os
import re
from pathlib import Path
import shutil
import sys
import tempfile

from lab import MAIN, OUT, TREE, create, fixtures, read, request
from live_corpus import lifecycle, names, output, write

R5 = Path(os.environ["R5"]).resolve()


def measured(cmd, cwd, env=None, data=None, trace=None):
    if trace is not None:
        cmd = ["/bin/sh", "-x", *cmd]
    cost, (code, stdout, stderr) = lifecycle.timed(cmd, cwd, env, data)
    if trace is not None:
        # Count only the known launch sites. Never write shell traces or job credentials.
        assert code == 0
        calls = re.findall(rb"(?m)^\++ (\S+)", stderr)
        trace.update(launcher=1)
        for name in ("dirname", "date", "python3", "uname", "shasum", "mkdir", "unlink", "mktemp", "make"):
            trace[name] = calls.count(name.encode())
    if code:
        raise RuntimeError((cwd, code, stderr[-1600:]))
    return cost, stdout


def prepare_python(repo):
    # Keep both publishers, worker validation and caller setup. Invoke one
    # stage, excluding independent probes, layout and unrelated builds.
    source = (repo / "tools/test-forge.sh").read_text()
    before, marker, _ = source.partition('case "$1" in\n--native)')
    assert marker
    script = repo / "tools/single.sh"
    script.write_text(
        before
        + """
require_native
case "$1" in
    --native-dev|--native-sanitize) native_tests "${1#--native-}" ;;
    --native-presets) stage release release_tests ;;
    *) exit 2 ;;
esac
"""
    )
    return script


def instrument(repo):
    # Separate pass, excluded from complete wall/CPU/RSS samples. Measure
    # the actual parse(path) including IO, without adding a second XML walk.
    workflow = repo / "cmake/workflow.py"
    oracle = repo / "tools/native_oracles.py"
    for file, edits in (
        (
            workflow,
            [
                (
                    "            inventory = subprocess",
                    "            from time import perf_counter_ns as now\n"
                    "            capture = now()\n            inventory = subprocess",
                ),
                (
                    "            preflight(directory, name, inventory)",
                    """            validate = now()
            preflight(directory, name, inventory)
            launch = now()""",
                ),
                (
                    '        run(*test, "-C", config, *args, timing=f"{name} {config} CTest")',
                    """        run(*test, "-C", config, *args, timing=f"{name} {config} CTest")
        end = now()
        (directory / "clock").write_text(f"{validate-capture} {launch-validate} {end-launch}")""",
                ),
            ],
        ),
        (
            oracle,
            [
                (
                    "        cases = ElementTree.parse(args.report)",
                    "        from time import perf_counter_ns as now\n"
                    "        start = now()\n        cases = ElementTree.parse(args.report)",
                ),
                (
                    "        missing = missing_oracles(cases, required)",
                    "        parsed = now()\n        missing = missing_oracles(cases, required)",
                ),
                (
                    "            summarize(cases, seconds, receipts)",
                    """            admitted = now()
            summarize(cases, seconds, receipts)
            end = now()
            Path(args.report).with_name("clock2").write_text(f"{parsed-start} {admitted-parsed} {end-admitted}")""",
                ),
            ],
        ),
    ):
        src = file.read_text()
        for old, new in edits:
            assert src.count(old) == 1, old
            src = src.replace(old, new)
        file.write_text(src)


def duration(process):
    start, end = (datetime.fromisoformat(process[k]) for k in ("Started", "Completed"))
    return round((end - start).total_seconds() * 1e9)


def replay(prefix, spec, job, preset, observed, trace=None):
    capture = job / "capture" / preset
    capture.mkdir(parents=True)
    build = Path(observed["Directory"])
    for file in ("inventory.json", "required-tests.xml"):
        shutil.copyfile(build / file, capture / file)
    timing = (
        job.parent / "go" / "release.tsv"
        if preset == "release"
        else job.parent / "go" / "events" / preset / "stages.tsv"
    )
    steps = []
    for line in timing.read_text().splitlines():
        name, sec, code = line.split("\t")
        if name.startswith(preset + " "):
            steps.append(dict(seconds=float(sec), exit=int(code)))
    assert len(steps) == 3
    run = observed["RunID"]
    row = dict(
        preset=preset,
        run_id=run,
        build_root=str(build.parent),
        steps=steps,
        make_exit=observed["Make"]["Exit"],
        report_sha256=observed["ReportSHA"],
        preflight_sha256=observed["PreflightSHA"],
    )
    if preset == "release":
        row["release_filter"] = spec["ReleaseFilter"]
    env = lifecycle.env_for(job, run)
    env.update(CTEST_PARALLEL_LEVEL="2")
    cost, _ = measured(
        [*prefix, *lifecycle.args(preset, job, run)], R5, env, json.dumps([row]).encode(), trace
    )
    assert output(job) == output(job.parent / "go")
    return cost


def observe(work, job, preset, owner, prefixes, script, probe=False, trace=None):
    repo, root, _ = work
    build = root / preset
    executed = build / "executed.txt"
    if executed.exists():
        executed.rename(job.parent / (owner + "-previous"))
    filter_cost = None
    regex = ""
    if preset == "release" and owner == "go":
        filter_cost, value = measured(
            [sys.executable, "-B", "tools/native_oracles.py", "--suite", "release", "--ctest-regex"], MAIN
        )
        regex = value.decode().removesuffix("\n")
    args, spec = request(work, job, preset, filter_value=regex)
    if owner == "python":
        mode = "--native-presets" if preset == "release" else "--native-" + preset
        cost, _ = measured(
            [script, mode] if trace is not None else ["/bin/sh", script, mode],
            repo,
            spec["Environment"],
            trace=trace,
        )
        if probe:
            times = [int(value) for f in ("clock", "clock2") for value in (build / f).read_text().split()]
            cost["phases_ns"] = dict(
                zip(
                    ("registration", "validation", "execution", "read_parse", "policy", "summary"),
                    times,
                    strict=True,
                )
            )
    else:
        cost, _ = measured([*prefixes["go"], *args], TREE, data=json.dumps(spec).encode(), trace=trace)
        if filter_cost:
            cost["filter"] = filter_cost
            for key in ("wall_ns", "cpu_s"):
                cost[key] += filter_cost[key]
            cost["rss_bytes"] = max(cost["rss_bytes"], filter_cost["rss_bytes"])
        result = read(job, preset)
        assert result["Status"] == result["Oracle"] == 0 and not result["Quarantined"]
        phases = {
            k.lower(): result[k] for k in ("Validation", "Acquisition", "Admission", "Recheck", "Publication")
        }
        phases.update(registration=duration(result["Registration"]), execution=duration(result["Execution"]))
        cost["phases_ns"] = phases
    tests = names(build)
    expected = 7 if preset == "release" else 89
    records = json.loads((build / "inventory.json").read_bytes())["tests"]
    assert sorted(tests) == sorted(r["name"] for r in records) and len(tests) == expected
    assert (job / "summary").read_text().count("- guest_process ") == 1
    assert len(output(job)) == (1 if preset == "release" else 2) and all(
        x.endswith("=success") for x in output(job)
    )
    if trace is not None:
        trace.update(ctest=2, tests=len(tests), workflow=1, configure=1, build=1)
        if owner == "go":
            assert trace["uname"] == trace["shasum"] == 1 and result["Make"]["PID"] > 1
            trace.update(make=1, filter=int(preset == "release"))
        else:
            assert trace["python3"] == 1 + int(preset == "release") and trace["make"] == 1, trace
    cost["tests"] = len(tests)
    cost["xml_bytes"] = (build / "required-tests.xml").stat().st_size
    cost["inventory_bytes"] = (build / "inventory.json").stat().st_size
    return cost, spec


def campaign(area):
    log = {"sessions": {}, "trials": {}, "python_probes": {}}
    log["launches"] = {}
    work = {
        label: create(area / label, fixtures.PRESETS, candidate=label == "go") for label in ("python", "go")
    }
    script = prepare_python(work["python"][0])
    with ExitStack() as stack:
        prefixes = {}
        for label, tree in (("go", TREE), ("replay", R5)):
            record = log["sessions"][label] = {}
            place = area / (label + "-session")
            place.mkdir()
            setup = stack.enter_context(lifecycle.job(tree, place, record))
            prefixes[label] = stack.enter_context(lifecycle.session(tree, setup, record, True))
        for preset in fixtures.PRESETS:
            trials = log["trials"][preset] = []
            counts = log["launches"][preset] = {k: {} for k in ("python", "go", "replay")}
            for i in range(7):
                folder = area / (preset + str(i))
                folder.mkdir()
                row = {}
                for owner in ("python", "go") if i % 2 else ("go", "python"):
                    row[owner], spec = observe(
                        work[owner],
                        folder / owner,
                        preset,
                        owner,
                        prefixes,
                        script,
                        trace=None if i != 6 else counts[owner],
                    )
                    if owner == "go":
                        go_spec = spec
                assert output(folder / "python") == output(folder / "go")
                row["replay"] = replay(
                    prefixes["replay"],
                    go_spec,
                    folder / "replay",
                    preset,
                    read(folder / "go", preset),
                    None if i != 6 else counts["replay"],
                )
                if 0 < i < 6:
                    trials.append(row)
                print(preset, i, flush=True)
        instrument(work["python"][0])
        for preset in fixtures.PRESETS:
            probes = log["python_probes"][preset] = []
            for i in range(5):
                folder = area / ("probe-" + preset + str(i))
                folder.mkdir()
                cost, _ = observe(work["python"], folder / "python", preset, "python", prefixes, script, True)
                probes.append(cost["phases_ns"])
    # Independent empty successful action isolates the shell date/output
    # overhead, including forks. Neither these timings nor the Python probes
    # are subtracted from complete uninstrumented measurements.
    source = (MAIN / "tools/test-forge.sh").read_text()
    stage = source[source.index("stage() (") : source.index("run_differential_stage()")]
    script = area / "publication.sh"
    script.write_text(
        "set -eu\n"
        + stage
        + """
i=0
while test "$i" -lt 30; do
    stage sample :
    i=$((i+1))
done
"""
    )
    pubenv = work["python"][2] | dict(
        GITHUB_OUTPUT=str(area / "records"),
        GITHUB_STEP_SUMMARY=str(area / "summary"),
        FORGE_CI_TIMING_FILE=str(area / "timing"),
    )
    log["thirty_shell_publications"], _ = measured(["/bin/sh", script], area, pubenv)
    for file in ("records", "summary", "timing"):
        assert len((area / file).read_text().splitlines()) == 30
    for record in log["sessions"].values():
        record.pop("owner")
    write("measure", log)


if __name__ == "__main__":
    area = Path(tempfile.mkdtemp(dir=OUT, prefix="measure-"))
    print(area, flush=True)
    campaign(area)
