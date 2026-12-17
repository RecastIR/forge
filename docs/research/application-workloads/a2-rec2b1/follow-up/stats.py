"""Print paired recovery summaries and work counters from the raw captures."""
import json
from pathlib import Path
from statistics import median
import sys


def delta(a, b):
    values = sorted(x - y for x, y in zip(a, b, strict=True))
    if len(values) != 30:
        raise ValueError("unexpected block count")
    return f"{median(values):+.1f} [{values[9]:+.1f}, {values[20]:+.1f}]"


def tables(root):
    cost = json.loads((root / "cost.json").read_text())
    trace = json.loads((root / "trace.json").read_text())
    print("# Paired recovery observations\n")
    print("B, R and C denote integrated, reviewed and corrected. M and I denote compact and "
          "incremental trials. Each row gives medians over 30 measured blocks. P and A denote "
          "0x140000000 and 0x143210000. Brackets show the tenth and twenty-first ordered paired "
          "differences. See [method and interpretation](README.md).\n")
    for col, header in enumerate(cost["columns"]):
        print(f"## {header.replace('_', ' ')}\n")
        print("| Input | Base | B | R | C | M | I | C − B | C − R |")
        print("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
        for name, row in cost["inputs"].items():
            if row["sha256"] != trace["inputs"][name]["sha256"]:
                raise ValueError(name)
            for base, trials in row["bases"].items():
                label = {"0x140000000": "P", "0x143210000": "A"}[base]
                b, r, c, m, i = [[v[col] for v in trials["samples"][key]]
                                 for key in ("base", "reviewed", "corrected", "compact", "incremental")]
                values = " | ".join(f"{median(x):.1f}" for x in (b, r, c, m, i))
                print(f"| {name} | {label} | {values} | {delta(c, b)} | {delta(c, r)} |")
        print()
    print("## Work per static recovery\n")
    print("Frame columns list activations, reached instructions, evaluated transfers and depth "
          "losses. Walk columns list total queries, rechecks included in them, total states "
          "and edge visits. The shared direct pass includes attempts that fall back to saved "
          "proofs. Queue occupancy and capacity refer to the instrumented propagation loop. "
          "A zero means no enqueue was observed there.\n")
    print("| Input | R frame | C frame | C queue | Direct | Saved |")
    print("| --- | --- | --- | --- | --- | --- |")
    for name, row in trace["inputs"].items():
        def frame(side):
            f = row[side]["frames"]
            return f"{len(f['activations'])}/{f['states']}/{f['evaluated_edges']}/{f['losses']}"
        f = row["corrected"]["frames"]
        direct = row["corrected"]["proof"]["direct"]
        saved = row["corrected"]["proof"]["saved"]
        d = "/".join(str(direct[k]) for k in ("walks", "rechecks", "positions", "edges"))
        s = "/".join(str(n) for n in (len(saved), *(sum(x[k] for x in saved)
                                                   for k in ("recheck", "states", "edges"))))
        queue = f"{f['max_queued']}/{f['max_queue_capacity']}"
        print(f"| {name} | {frame('reviewed')} | {frame('corrected')} | {queue} | {d} | {s} |")


if __name__ == "__main__":
    tables(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent)
