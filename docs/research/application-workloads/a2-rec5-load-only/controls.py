"""Positive and negative controls for the checkpoint driver, against its starting revision.

Usage: controls.py ORDINARY INSTRUMENTED START

ORDINARY and INSTRUMENTED are scratch trees in which `checkpoint.py selftest` has finished.
START holds `checkpoint.py` of the starting revision and `trace`, the observer that revision
builds. Every control changes a copy of the recorded synthetic streams. The starting driver
runs unmodified. Nothing here reads an application binary. It prints one TSV row per control.
"""
import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import checkpoint
from checkpoint import require

ORDINARY, INSTRUMENTED, START = (Path(arg).resolve() for arg in sys.argv[1:4])
PYTHON = [sys.executable, "-B", "-Werror"] + ["-O"] * sys.flags.optimize
IMAGE = "computed store before the load"
# The starting driver on one image. Its own observers and its own verdict, unmodified.
SHIM = """
import sys
sys.path.insert(0, sys.argv[1])
import checkpoint
from pathlib import Path
cell, producer, site, target = (int(arg) for arg in sys.argv[3:7])
result = checkpoint.observe("control", Path(sys.argv[2]), lambda: True)
stop = checkpoint.head_report("control", result, cell, (producer, site, target))
print("VERDICT\\t" + ("stops" if stop else "passes its stop conditions"))
"""


def write(folder, streams):
    for name, files in streams.items():
        (folder / "streams" / name).mkdir(parents=True)
        for stream, data in files.items():
            (folder / "streams" / name / stream).write_bytes(data)
    return folder


def both(scratch, first, second):
    """What the starting driver and the corrected driver say about two trees."""
    index = len(list(scratch.iterdir()))
    folders = [write(scratch / f"{index}-{side}", streams) for side, streams in (("a", first), ("b", second))]
    start = subprocess.run([*PYTHON, START / "checkpoint.py", "same", *folders], capture_output=True, text=True)
    require(start.returncode == 0 or "ValueError" in start.stderr, start.stderr)
    try:
        checkpoint.compare(checkpoint.tree(folders[0]), checkpoint.tree(folders[1]))
        corrected = "passes"
    except ValueError as error:
        corrected = f"fails: {error}"
    return "passes" if start.returncode == 0 else "fails", corrected


def cost_controls(mode):
    """(control, change to one build's streams, whether to change the other build alike)."""
    names = [f"{IMAGE}-cost-{mode}-{run}" for run in checkpoint.REPEATS]

    def fields(change, runs=checkpoint.REPEATS):
        def apply(streams):
            for name in names[:len(runs)]:
                row = streams[name]["stdout"][:-1].split(b"\t")
                streams[name]["stdout"] = b"\t".join(change(row)) + b"\n"
        return apply

    def one(index, value=None):
        return lambda row: row[:index] + [value or b"%d" % (int(row[index]) + 1)] + row[index + 1:]

    def stream(suffix, name, data):
        def apply(streams):
            for target in [n for n in streams if n.startswith(IMAGE) and n.endswith(suffix)]:
                streams[target][name] = data(streams[target][name])
        return apply

    def drop(streams):
        del streams[names[-1]]

    yield "scan ns, total ns and peak RSS changed", fields(lambda row: row[:9] + [b"1", b"2", b"3"]), False
    yield "outcome changed in every repeat", fields(one(0, b"LIFT_UNSUPPORTED_CONTROL_FLOW")), False
    for index in range(1, checkpoint.FIXED):
        yield f"{checkpoint.FIELDS[index]} changed in every repeat", fields(one(index)), False
    yield "scans changed in one repeat", fields(one(4), runs=(1,)), False
    yield "scans changed in one repeat of both builds", fields(one(4), runs=(1,)), True
    yield "one record missing", drop, False
    yield "one record missing from both builds", drop, True
    yield "record with 11 fields", fields(lambda row: row[:-1]), True
    yield "record with 13 fields", fields(lambda row: row + [b"0"]), True
    yield "record with a count that is not a number", fields(one(4, b"many")), True
    yield "record of two lines", stream(f"-cost-{mode}-1", "stdout", lambda data: data + data), True
    yield "record without its line end", stream(f"-cost-{mode}-1", "stdout", lambda data: data[:-1]), True
    yield "empty record", stream(f"-cost-{mode}-1", "stdout", lambda data: b""), True
    yield "diagnostic bytes beside a record", stream(f"-cost-{mode}-1", "stderr", lambda data: b"warning\n"), False
    yield "exit status of a record changed", stream(f"-cost-{mode}-1", "exit", lambda data: b"1\n"), False


def observer_controls():
    def stream(suffixes, name, data):
        def apply(streams):
            for target in [n for n in streams if n.startswith(IMAGE) and n.endswith(suffixes)]:
                streams[target][name] = data(streams[target][name])
        return apply

    def extra(streams):
        streams[f"{IMAGE}-head-report-3"] = dict(streams[f"{IMAGE}-head-report-1"])

    pair = ("-head-report-1", "-head-report-2")
    yield "diagnostic bytes of an observer changed", stream(pair, "stderr", lambda data: data + b"note\n"), False
    yield "rows of an observer changed", stream(pair, "stdout", lambda data: data + b"row\n"), False
    yield "exit status of an observer changed", stream(pair, "exit", lambda data: b"1\n"), False
    yield "one repeat of an observer changed in both builds", stream(pair[1:], "stdout", lambda d: d + b"row\n"), True
    yield "an observation this driver does not record", extra, True


def comparisons(scratch):
    first, second = checkpoint.tree(ORDINARY), checkpoint.tree(INSTRUMENTED)
    yield "F7", "both", "an ordinary build against itself", *both(scratch, first, first)
    yield "F7", "both", "the ordinary and the instrumented build as recorded", *both(scratch, first, second)
    cases = [(mode, *case) for mode in checkpoint.MODES for case in cost_controls(mode)]
    cases += [("observers", *case) for case in observer_controls()]
    for mode, control, change, alike in cases:
        changed = copy.deepcopy(second)
        change(changed)
        other = copy.deepcopy(first)
        if alike:
            change(other)
        yield "F7", mode, control, *both(scratch, other, changed)


def starting(scratch, name, cell, edge):
    """The starting driver's verdict on one recorded image, with the observers it builds."""
    work = scratch / "start"
    if not work.exists():
        (work / "head/out").mkdir(parents=True)
        (work / "head/tmp").mkdir()
        (work / "base").symlink_to(ORDINARY / "base")
        for tool in ("binding", "report"):
            (work / "head/out" / tool).symlink_to(ORDINARY / "head/out" / tool)
        (work / "head/out/trace").symlink_to(START / "trace")
    for old in (work / "streams").glob("control-*"):
        for stream in old.iterdir():
            stream.unlink()
        old.rmdir()
    pe = ORDINARY / "selftest" / (name.replace(" ", "-") + ".pe")
    caller, producer, site, target, _ = edge
    child = subprocess.run([*PYTHON, "-c", SHIM, START, pe, str(cell), str(producer), str(site), str(target)],
                           env=dict(os.environ, T=str(work)), capture_output=True, text=True, timeout=120)
    require(child.returncode == 0, child.stderr)
    rows = child.stdout.splitlines()
    count = next(row.split("\t")[2] for row in rows if "published" in row)
    return rows[-1].split("\t")[1] + "; " + count.split(": ", 1)[1]


def corrected(result, cell, edge):
    try:
        verdict = checkpoint.judge(result, cell, edge)
    except ValueError as error:
        return f"rejects the streams: {error}"
    reasons = "".join(f" ({problem})" for problem in verdict["problems"])
    return f"site criterion {verdict['criterion']}{reasons}; path {verdict['path']}"


def lines(change):
    """Apply a change to each line of a stream. A line the change returns None for is dropped."""
    def apply(data):
        return b"".join(new for new in map(change, data.splitlines(keepends=True)) if new is not None)
    return apply


def final_attempt(change):
    """Apply a line change to the trace rows of the final attempt alone."""
    def apply(data):
        rows = data.splitlines(keepends=True)
        start = max(index for index, row in enumerate(rows) if row.startswith(b"@attempt begin "))
        return b"".join(rows[:start]) + lines(change)(b"".join(rows[start:]))
    return apply


def field(prefix, index, change):
    def apply(row):
        if not row.startswith(prefix):
            return row
        fields = row[:-1].split(b" ")
        fields[index] = change(fields[index])
        return b" ".join(fields) + b"\n"
    return apply


def changed(result, out=None, log=None, tools=("trace", "quiet")):
    """A copy of one image's streams with the traced observers' rows or log changed."""
    result = dict(result)
    for tool in tools:
        rows, text, code = result["head", tool]
        result["head", tool] = (out(rows) if out else rows, log(text) if log else text, code)
    return result


def stream_controls(recorded):
    """Changes to recorded streams that the corrected verdict must not survive."""
    complete = recorded["complete returning path"]
    bypass = recorded["late producer bypass"]
    bump = lambda value: b"%d" % (int(value) + 1)
    zero = lambda value: b"0"

    def drop(prefix):
        return lambda row: None if row.startswith(prefix) else row

    def first_attempt_only(data):
        rows = data.splitlines(keepends=True)
        end = rows.index(b"@attempt abandoned\n") + 1
        return b"".join(rows[:end] + [row for row in rows[end:] if not row.startswith(b"@")])

    def lose(row):
        """The recheck loses the site, and the settlement record and the attempt say so."""
        if row.startswith(b"@revalidated "):
            return b"@lost 4122 changed by this control\n"
        if row.startswith(b"@settled "):
            return b"@settled 1 1\n"
        return b"@attempt abandoned\n" if row.startswith(b"@attempt valid") else row

    # Settlement lost in the trace, in a group that no longer holds the call.
    unpublished = lines(drop(b"+cell "))
    for control, change in (
            ("the final attempt recorded as abandoned",
             lambda row: b"@attempt abandoned\n" if row.startswith(b"@attempt valid") else row),
            ("the final attempt never validated", drop(b"@attempt valid")),
            ("only the row before the recheck remains", drop(b"@revalidated ")),
            ("the recheck recorded as losing the site", lose),
            ("no settlement in the final attempt", lambda row: None if row.startswith(
                (b"@staged ", b"@walk staged ", b"@revalidated ", b"@settled ")) else row)):
        yield control, "complete returning path", changed(complete, out=unpublished, log=final_attempt(change))
    yield ("a published call whose settlement the trace lost", "complete returning path", changed(
        complete, log=final_attempt(lose)))
    yield ("only the abandoned attempt remains", "late producer bypass", changed(bypass, log=first_attempt_only))
    yield ("a settlement record that disagrees with its rows", "complete returning path", changed(
        complete, log=final_attempt(field(b"@settled ", 1, bump))))
    yield ("a lost proof in an attempt recorded as valid", "late producer bypass", changed(bypass, log=lines(
        lambda row: b"@attempt valid failed\n" if row == b"@attempt abandoned\n" else row)))
    yield ("another target in the traced call row", "complete returning path", changed(complete, out=lines(
        field(b"+cell ", 6, bump))))
    yield ("another recorded continuation in the traced call row", "complete returning path", changed(
        complete, out=lines(field(b"+cell ", 8, bump))))
    yield ("the graph continues elsewhere", "complete returning path", changed(complete, out=lines(
        field(b"+cell ", 13, bump))))
    yield ("the call ends its block", "complete returning path", changed(complete, out=lines(
        lambda row: field(b"+cell ", 12, lambda value: b"none")(field(b"+cell ", 13, zero)(row)))))
    yield ("an empty body in the call row alone", "complete returning path", changed(complete, out=lines(
        field(b"+cell ", 10, zero))))
    yield ("an empty target body", "complete returning path", changed(complete, out=lines(
        lambda row: field(b"+cell ", 10, zero)(field(b"+cell ", 11, zero)(
            field(b"+function 4129 ", 2, zero)(field(b"+function 4129 ", 3, zero)(row)))))))
    yield ("a row that is not instrumentation", "complete returning path", changed(complete, out=lambda data: (
        data + b"guest 0 0 0 CALL64r 0 0 0 0\n")))
    yield ("the walk changed another trace row", "complete returning path", changed(complete, log=lines(
        field(b"@settled ", 1, bump)), tools=("trace",)))


def verdicts(scratch):
    for name in checkpoint.EXPECTED:
        results = [checkpoint.recorded(tree, name) for tree in (ORDINARY, INSTRUMENTED)]
        require(results[0] == results[1], f"{name}: the two builds recorded different streams")
        view = checkpoint.trace(results[0])
        cell, site, (caller, producer, target, _) = checkpoint.first_candidate(view)
        call = view["cells"].get(site)
        edge = (caller, producer, site, target, call["continuation"] if call else None)
        yield "F8", "fixture", name, starting(scratch, name, cell, edge), corrected(results[0], cell, edge)
    recorded = {name: checkpoint.recorded(ORDINARY, name) for name in checkpoint.EXPECTED}
    for control, name, result in stream_controls(recorded):
        view = checkpoint.trace(recorded[name])
        cell, site, (caller, producer, target, _) = checkpoint.first_candidate(view)
        call = view["cells"].get(site)
        edge = (caller, producer, site, target, call["continuation"] if call else None)
        yield "F8", f"changed streams of {name}", control, "not applicable", corrected(result, cell, edge)


def main():
    print("finding\tscope\tcontrol\tstarting driver\tcorrected driver")
    with tempfile.TemporaryDirectory() as scratch:
        for row in (*comparisons(Path(scratch)), *verdicts(Path(scratch))):
            print("\t".join(row))


if __name__ == "__main__":
    main()
