"""Optional offline check of the retained A2.CRT.4 Debug candidate observations."""

from collections import Counter
from hashlib import sha256
import os
from pathlib import Path

from arrivals import CALL, MAIN, arrivals, fp, loop_graph, require
from entry import publication, snapshots

LOG = "7f2b19a17b101cceb1af28b9bd5bbaa4182802a4939eb4abcff92ab4beeb23d6"
EVENTS = "3e877c7a7b7c7153200c209e4f6987b06b8404f3dc95723482017fd2d51de445"
SUFFIX = "6b2a2b2b7e8dcb7cdea998f7f7d78ca73302b2d5fed78a0e40d6f32fcd55f68e"


def observations():
    root = Path(os.environ["J"])

    def capture(tool, channel, size):
        directory = root / f"head-Debug-{tool}-1"
        with (directory / channel).open("rb") as stream:
            data = stream.read(size + 1)
        require(len(data) == size, (tool, channel))
        return data

    log = capture("trace", "stderr", 564220)
    events = capture("binding", "stdout", 3528)
    report = capture("report", "stdout", 5854)
    suffix = report[len(events):]
    require(report.startswith(events) and
            [sha256(s).hexdigest() for s in (log, events, suffix)] == [LOG, EVENTS, SUFFIX],
            "different observation")
    diag = b"".join(line for line in log.splitlines(keepends=True) if not line.startswith(b"@"))
    failure, group = suffix.split(b"\n", 1)
    publication((events, failure, group, diag), True)
    records = {int(line.split()[3]): line.split()[0] for line in group.splitlines()[1:]}
    require(len(records) == 32 and
            all(records[p] == b"resolved" for p in (0x116e, 0x142a, 0x1494)) and
            all(records[p] == b"guest" for p in (0x124a, 0x124c, 0x1383, 0x13a9, 0x3b90)),
            "ordered startup calls")
    return log, records


def main():
    log, records = observations()
    rows, ends, imports = fp.inventory()
    routes = arrivals(rows, ends, imports)
    _, live, _ = loop_graph(rows, ends)
    calls = {p for p in live if rows[p]["opcode"].startswith("CALL")}
    require(len(calls) == 22 and calls.intersection(records) == {0x3b90, 0x3c5d}, "ordered calls")
    for phase, lines in snapshots(log, True):
        attempt = phase == "attempt"
        steps = {int(s[2]): s for line in lines if (s := line.split())[0] == "@step"}
        bodies = {int(s[1]) for line in lines if (s := line.split())[0] == "@body"}
        main_steps = {p for p, s in steps.items() if int(s[1]) == MAIN}
        require(len(main_steps) == (359 if attempt else 552), "main steps")
        require(len(live & main_steps) == (192 if attempt else 279), "slice steps")
        wanted = {p for p, arms in routes.items()
                  if not attempt or arms[0][1] in ("__main", "_stricmp") or arms[0][0] == "v"}
        require(routes.keys() & main_steps == wanted, "arrival steps")
        flags = Counter(tuple(steps[p][-2:]) for p in calls & main_steps)
        require(flags == {("1", "1"): 16 if attempt else 18, ("0", "0"): 2 if attempt else 4}
                and steps[CALL][-2:] == ["0", "0"], "import return, preserves image")
        require(not {0x1010, 0x1130, 0xd490} & bodies and 0x116e not in steps and
                0xd490 not in steps and int(steps[0xc929][5]) == 0xd490 and
                (0x120a6 not in steps if attempt else int(steps[0x120a6][5]) == 0xd490),
                "initializer or probe discovery")
        print(phase, len(live & main_steps), "of 279 positions,",
              len(wanted), "of 31 incoming sites,", len(calls & main_steps), "of 22 calls")
    print("ordered group intersects the 22 calls only at 3b90 and 3c5d")


if __name__ == "__main__":
    main()
