"""One sequential, diagnostic-only memory_or32rm campaign. No retry or receipt reuse."""
from collections import Counter
from contextlib import contextmanager
import inspect
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
from unittest.mock import patch
import uuid

from original import ARTIFACT, FIXTURE, HERE, ROOT, check, digest, inputs, read
from prepare import ARMS, COST, builds, toolchain

sys.path.insert(0, str(ROOT / "tests/differential"))
import differential as diff
import native

sys.path.insert(0, str(HERE.parent / "follow-up/differential"))
import isolate

OWNER = native.ProcessOwner
EXECUTE = native.execute
VARIANT = diff.run_variant
ORDER = diff.VARIANTS


def landmarks():
    """Fail before any experiment if the Python source no longer matches the probe."""
    anchors = {
        EXECUTE: {"deadline =": "registered", "with selectors.DefaultSelector": "deadline",
                  "for key, _ in select.select": "select", "if not chunk:": "read",
                  "status = process.wait": "wait", "stream_errors =": "publish",
                  "if stream_errors:": "published"},
        OWNER.__init__: {"OwnedProcess(args,": "launch"},
        OWNER._observe: {"events = queue.control": "kqueue"},
        OWNER.close: {"deadline =": "cleanup", "self._terminate_group()": "terminate",
                      'result["returncode"] =': "reap", 'result["direct_reaped"] =': "reaped",
                      'result["group_empty"] =': "absent", 'result["status"] =': "settled"},
    }
    events = {}
    for fn, targets in anchors.items():
        lines, first = inspect.getsourcelines(fn)
        for prefix, name in targets.items():
            line, = [first + i for i, text in enumerate(lines) if text.lstrip().startswith(prefix)]
            events[fn.__code__, line] = name
    return events


@contextmanager
def observe(row):
    """Time selected Python boundaries in memory. Never acquire a pipe or child."""
    names = landmarks()
    codes = {code for code, _ in names}
    events = row["events"] = []
    monitor = sys.monitoring
    tool = monitor.PROFILER_ID

    def line(code, number):
        name = names.get((code, number))
        if name is None:
            return
        stamp = time.monotonic_ns()
        if name == "read":
            local = sys._getframe(1).f_locals
            events.append([stamp, name, local["key"].data, len(local["chunk"])])
        elif name == "deadline":
            local = sys._getframe(1).f_locals
            events.append([stamp, name, round(local["deadline"] * 1e9)])
        else:
            events.append([stamp, name])

    def returned(code, offset, value):
        if code is OWNER.__init__.__code__:
            events.append([time.monotonic_ns(), "launched"])
        elif code is OWNER._observe.__code__:
            events.append([time.monotonic_ns(), "observed", value])

    monitor.use_tool_id(tool, "watchdog diagnostic")
    try:
        monitor.register_callback(tool, monitor.events.LINE, line)
        monitor.register_callback(tool, monitor.events.PY_RETURN, returned)
        for code in codes:
            monitor.set_local_events(tool, code, monitor.events.LINE | monitor.events.PY_RETURN)
        yield
    finally:
        for code in codes:
            monitor.set_local_events(tool, code, 0)
        monitor.register_callback(tool, monitor.events.LINE, None)
        monitor.register_callback(tool, monitor.events.PY_RETURN, None)
        monitor.free_tool_id(tool)


def timed_execute(row, *args, **kwargs):
    with observe(row):
        start = resource.getrusage(resource.RUSAGE_CHILDREN)
        row["utc_ns"] = time.time_ns()
        row["begin_ns"] = time.monotonic_ns()
        try:
            return EXECUTE(*args, **kwargs)
        finally:
            row["end_ns"] = time.monotonic_ns()
            end = resource.getrusage(resource.RUSAGE_CHILDREN)
            row["child_us"] = [round((end.ru_utime - start.ru_utime) * 1e6),
                               round((end.ru_stime - start.ru_stime) * 1e6)]


def successful(result):
    return (result["status"] == "passed" and result.get("execution_outcome") == "completed"
            and native.confirmed_cleanup(result.get("cleanup"), result.get("native_exit_code")))


@contextmanager
def gated(rows, journal):
    # The ordinary loop continues after a failed variant. Stop iteration after the
    # actual report is returned, so run_case still owns its failure classification.
    def variants():
        for name in ORDER:
            yield name
            if not successful(rows[-1]["report"]):
                return

    def record(ir, harness, args, wanted, work, identity, variant, timings):
        row = dict(id=str(uuid.uuid4()), variant=variant)
        rows.append(row)

        def execute(*args, **kwargs):
            return timed_execute(row, *args, **kwargs)

        try:
            with patch.object(native, "execute", execute):
                row["report"] = VARIANT(ir, harness, args, wanted, work, identity, variant, timings)
            return row["report"]
        except KeyboardInterrupt as error:
            row["report"] = getattr(error, "variant_report", {"status": "interrupted"})
            raise
        finally:
            row["files"] = {str(f.relative_to(work)): digest(f) for f in sorted(work.rglob("*")) if f.is_file()}
            print(json.dumps(row), file=journal, flush=True)

    with patch.object(diff, "VARIANTS", variants()), patch.object(diff, "run_variant", record):
        yield


def pair(directory, arm, build, data):
    directory.mkdir()
    for path, content in data.items():
        target = directory / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        target.chmod(0o444)
    run_id = str(uuid.uuid4())
    rows = []
    timings = Counter()
    token = native.current_timings.set(timings)
    output = directory / "output"
    case = output / "release" / FIXTURE
    try:
        with (directory / "variants.jsonl").open("x") as journal, gated(rows, journal), \
                patch.dict(os.environ, FORGE_TEST_RUN_ID=run_id, FORGE_DIFF_INPUT_ARTIFACT=ARTIFACT):
            status = diff.run("release", FIXTURE, forge=build / "forge", jobs=1, output=output,
                              binaries=directory / "fixtures/windows-x64",
                              references=directory / "differential/reference/windows-x64/wine")
    finally:
        native.current_timings.reset(token)
        result = case / "result.json"
        suite = output / "release/suite.json"
        observed = dict(pair=directory.name, arm=arm, run_id=run_id, revision=COST[arm]["revision"],
                        timings=timings, variants=rows, suite=read(suite) if suite.exists() else None,
                        case=read(result) if result.exists() else None,
                        products={str(x.relative_to(case)): digest(x) for x in sorted(case.glob("*"))
                                  if x.is_file()})
        diff.write_json(directory / "pair.json", observed)
    check(status == 0 and [r["variant"] for r in rows] == list(ORDER)
          and all(successful(r["report"]) for r in rows), "campaign stopped at " + directory.name)
    check(observed["case"]["forge_sha256"] == COST[arm]["forge"], "compiler changed")


def main(work):
    check(ORDER == ("baseline", "o2") and native.EXECUTION_TIMEOUT == 10, "execution contract")
    check(os.environ.get("CMAKE_BUILD_PARALLEL_LEVEL") == "1", "serial builds required")
    check(toolchain() == read(HERE / "static.json")["tools_at_inspection"], "toolchain drift")
    roots = builds()
    data = inputs()
    landmarks()
    work.mkdir()
    signal.signal(signal.SIGTERM, diff.interrupt)
    planned = [arm for i in range(3) for arm in ARMS[i:] + ARMS[:i]]
    diff.write_json(work / "plan.json", dict(campaign=str(uuid.uuid4()), pairs=planned, variants=ORDER,
                                            sources={p.name: digest(p) for p in sorted(HERE.glob("*.py"))}))
    for i, arm in enumerate(planned, 1):
        check(not isolate.sample(os.getpid()), "external work detected")
        pair(work / f"{i:02}-{arm}", arm, roots[arm], data)
    check(toolchain() == read(HERE / "static.json")["tools_at_inspection"], "final toolchain drift")
    builds()


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
