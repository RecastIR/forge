"""Exercise the disposable observers without any application input."""
import os
from pathlib import Path
import struct

from fixtures import controls, fixture
from checked_call import BASES, NO_SLOT, TERMINAL
from events import require, rows, settled
from evidence import Point, summarize
from fresh import check_completed, observe
from pe_layout import Layout
from saved_import import TABLES


def report_part(trace):
    return b"".join(line for line in trace.splitlines(keepends=True) if not line.startswith(b"@"))


def point_and_tables(data, names):
    layout = Layout(data)
    slot = layout.imported_slots()["msvcrt.dll", "_stricmp"]
    cell = max(layout.dir64_fields())
    target = struct.unpack_from("<Q", data, layout.file_offset(cell))[0] - BASES[0]
    point = Point(names["sample"], names["done"], cell, target, names["done"] + 6)
    tables = []
    for key, label, count, _ in TABLES:
        table = names[label]
        words = struct.unpack_from(f"<{count}i", data, layout.file_offset(table))
        tables.append((point.caller, *(names[key + "_" + role] for role in ("jump", "cmp", "ja", "load")),
                       table, names["done"], *(table + word for word in words)))
    return point, [names[f"invoke{i}"] for i in range(13)], slot, tables


def reject_corruption(trace, args):
    # Drop witnesses from just the notifying attempt. Earlier discoveries
    # must never supply a missing certificate, body, or continuation.
    earlier, marker, last = trace.partition(b"@attempt 1\n")
    require(marker, "no final attempt")
    point, sites, slot, guards = args
    binding = f"{point.caller} {sites[0]} {slot} msvcrt.dll _stricmp ".encode()
    require(b"\n" + binding in last, "no binding witness")
    changed = earlier + marker + last.replace(b"\n" + binding,
                                              b"\n" + binding.replace(b"_stricmp", b"wrong"), 1)
    try:
        summarize(report_part(changed), changed, *args)
    except ValueError as error:
        require(error.args == ("wrong saved binding identity",), "wrong negative control")
    else:
        raise ValueError("saved binding drift accepted")


    def remove(prefix):
        lines = last.splitlines(keepends=True)
        rest = [line for line in lines if not line.startswith(prefix)]
        require(len(rest) + 1 == len(lines), prefix)
        changed = earlier + marker + b"".join(rest)
        return summarize(report_part(changed), changed, *args)

    for prefix in [b"@revalidated ", f"@final {point.caller} {sites[0]} ".encode(), b"@guards " +
                   str(point.caller).encode() + b" ", b"@settled 1",
                   f"switch {point.caller} {guards[0][1]} ".encode()]:
        try:
            remove(prefix)
        except ValueError as error:
            require(error.args != (prefix,), "missing negative control")
        else:
            raise ValueError("stale evidence accepted")
    late = remove(f"@complete {point.target} ".encode())["site"]
    require(late["nonempty_body"] and late["normal_continuation"] is None, "speculative return")
    early = remove(b"checked ")["site"]
    require(early["revalidated"] and not early["published"] and
            early["normal_continuation"] is None, "speculative publication")


def check_group(data, names, reverse, base, reference, candidate, pe):
    args = point_and_tables(data, names)
    point, sites, slot, _ = args
    old = tuple(observe(reference / tool, pe, base, 1) for tool in ("report", "trace"))
    off = tuple(observe(candidate / tool, pe, base, 1) for tool in ("report", "trace"))
    require(old == off, "ordinary attempt differs from #157")
    baseline = summarize(*off, *args)
    require(int(baseline["refusal"][3]) == point.pc and not baseline["site"]["published"],
            "wrong ordinary refusal")

    report, trace = (observe(candidate / tool, pe, base) for tool in ("on", "on-trace"))
    result = summarize(report, trace, *args)
    require(result["refusal"] is None and result["saved"] == [13] * 3 and
            len(result["switches"]) == 3 and
            all(all(s.values()) for s in result["switches"].values()) and
            all(result["site"].values()), result)
    _, events = settled(trace, report)
    check_completed(report, events, point.caller, sites, slot, names, reverse)
    reject_corruption(trace, args)
    return result


def counts(trace, name, names, expected):
    attempts, events = settled(trace, report_part(trace))
    caller, pc = names["entry"], names["invoke"]

    def targets(tag):
        return [r[-1] for r in rows(events, tag, caller) if r[1] == pc]

    wanted = [names["first"], names["second"]][:expected]
    require(sorted(targets("admit")) == sorted(wanted), "wrong entry set")
    cells = name in ("cell", "alias", "conflict")
    require(targets("candidate") == targets("revalidated") == (wanted if cells else []),
            "wrong fresh validation count")
    inputs = rows(events, "inputs", pc)
    loops = [r for r in rows(events, "loop", caller) if r[1] == pc]
    require(inputs == [(pc,)] and bool(loops) == (name == "bounded"), "missing input/loop checks")
    return attempts, len(wanted), len(inputs), len(loops), len(targets("revalidated"))


def incomplete(case):
    # The nested import can expose a diagnostic continuation and a nonempty
    # partition before its own ordered scan fails. Neither proves a RET.
    for error, first in [(True, "callq *__imp_Unknown(%rip)\nretq"), (False, TERMINAL)]:
        data = case.dispatch_image(first=first)
        names, _ = case.saved_probe(data, failure=NO_SLOT)
        point = Point(*(names[n] for n in ("entry", "invoke", "cell", "first", "resume")))
        for profile in ("ordinary", "instrumented"):
            directory = Path(os.environ["O"], "head-" + profile, "out")
            for base in BASES:
                report, trace = (observe(directory / tool, case.folder / "input.exe", base, int(error))
                                 for tool in ("on", "on-trace"))
                result = summarize(report, trace, point, [], 0, [])
                site = result["site"]
                require(site["published"] and site["nonempty_body"], "missing partial fixture")
                if error:
                    require(site["normal_continuation"] is None and site["decoded_fallthrough"] and
                            int(result["refusal"][3]) == point.target, "false normal return")
                else:
                    require(site["normal_continuation"] is False and not site["decoded_fallthrough"],
                            "resumed terminal target")


def main():
    summary = {}
    with fixture() as case:
        incomplete(case)
        for reverse in (False, True):
            for name, data in controls(case, reverse):
                failure = NO_SLOT if name in ("cell", "alias", "combined") else None
                names, _ = case.saved_probe(data, failure=failure)
                pe = case.folder / "input.exe"
                for profile in ("ordinary", "instrumented"):
                    reference = Path(os.environ["B"], "checkpoint", "head-" + profile, "out")
                    candidate = Path(os.environ["O"], "head-" + profile, "out")
                    for base in BASES:
                        if name == "combined":
                            check_group(data, names, reverse, base, reference, candidate, pe)
                            continue
                        for tool in (["on-trace", "pair-trace"] if failure else ["on-trace"]):
                            trace = observe(candidate / tool, pe, base)
                            result = counts(trace, name, names, 1 + int(name == "bounded" or tool == "pair-trace"))
                            summary.setdefault((name, tool), set()).add(result)

            data = case.dispatch_image(
                reverse=reverse, before="movl $2, %edx", second=TERMINAL, after="movl $1, %edx\ncallq first",
                first="cmpl $2, %edx\nje 1f\nmovl $111, %eax\nretq\n1: movl $101, %eax\nretq")
            names, _ = case.saved_probe(data, failure=NO_SLOT)
            for profile in ("ordinary", "instrumented"):
                for base in BASES:
                    trace = observe(Path(os.environ["O"], "head-" + profile, "out/pair-trace"),
                                    case.folder / "input.exe", base)
                    result = counts(trace, "conflict", names, 2)
                    require(result[0] > 2 and b"@discard 0\n" in trace, "no discarded caller proof")
                    summary.setdefault(("conflict", "pair-trace"), set()).add(result)
    for key, results in summary.items():
        require(len(results) == 1, (key, results))
        print(*key, *results.pop())
    print("both orders, profiles and bases: three guards, 13/13/13 saved, corruption controls passed")


if __name__ == "__main__":
    main()
