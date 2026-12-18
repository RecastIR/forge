"""Optional corroboration from #129's committed F1 events on stdin. No build inputs."""

from collections import Counter
import hashlib
import json
import sys

from application import FIRST, SAVE, SLOT, SOURCE, corridor
from inventory import Image, require


def check():
    raw = sys.stdin.buffer.read(263909 + 1)
    require(hashlib.sha256(raw).hexdigest() ==
            "115a0d3aaa21656ac3a898f815cbbb73536c88353bd0aba916ed41c2c4a77c87", "F1 trace")
    evidence = json.loads(raw)["inputs"]["Release"]
    require(evidence["sha256"] == "3eb8645c604d237ea41fe2b674798933a2b6ad5c599e8ac3cf2df648601365ca",
            "wrong image")
    run = evidence["corrected"]
    image = Image("Release")
    pred, loads = corridor(image)
    events = [line.split() for line in run["events"].splitlines()]
    calls = [image.rows[q].after for q in loads]
    first = ["bound", str(FIRST), str(SLOT.rva), "msvcrt.dll", "_stricmp", "2"]
    start = events.index(first)
    events = events[start + 1:]
    all_edges = []
    for i, (load, call) in enumerate(zip(loads, calls, strict=True)):
        expected = [f"direct {call} 0 1 1 320 0"]
        p = call
        while p != SOURCE:
            q, = pred[p]
            phase = 0 if p == call else 2 if p == SAVE else 1
            all_edges.append((q, p, phase))
            expected.append(f"edge {call} {q} {p} {phase}")
            if q == load:
                expected.append(f"reload {call} {q}")
            elif q in (FIRST, *calls[:i]):
                expected.append(f"service {call} {q} _stricmp 2")
            elif q == SAVE:
                expected.append(f"store {call} {q}")
            elif q == SOURCE:
                expected.append(f"producer {call} {q}")
            p = q
        size = 9 + 7 * i
        storage = 256 + 48 * size
        expected += [f"proof {call} 0 {size} {size} {storage} 144 {SLOT.rva} 152 -96 ok",
                     f"bound {call} {SLOT.rva} msvcrt.dll _stricmp 2"]
        require(events[:len(expected)] == [line.split() for line in expected], hex(call))
        events = events[len(expected):]
    require(not any(e[0] == "proof" or (e[0] == "published" and int(e[1]) in calls)
                    for e in events) and "0x175d2: JMP64r" in run["proof"]["diagnostic"],
            "unexpected recheck, publication or stop")
    frame = run["frames"]
    require(frame["activations"] == [[0x17400, 208]] and not frame["losses"], "frame")
    print("F1 order matched", len(calls), "calls", len(all_edges), "edges",
          len({e[:2] for e in all_edges}), "PC pairs")
    print("target/saved/source by phase", sorted(Counter(k for _, _, k in all_edges).items()),
          "distinct", sorted(Counter(k for _, _, k in set(all_edges)).items()))
    print("frame", frame["states"], "states", frame["evaluated_edges"], "edges")


if __name__ == "__main__":
    check()
