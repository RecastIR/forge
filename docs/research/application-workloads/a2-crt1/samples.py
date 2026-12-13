"""Validate the paired batches and summarize per-call times in nanoseconds."""
import csv
import sys
from pathlib import Path
from statistics import median

DATA = Path(__file__).resolve().parent / "native/timings.csv"


def summarize(rows, service, metric):
    values = [row[service][metric] for row in rows]
    return f"{median(values):,.1f} ({min(values):,.1f}–{max(values):,.1f})"


def read():
    path = Path(sys.argv[1]) if len(sys.argv) == 2 else DATA
    with path.open(newline="") as source:
        data = csv.DictReader(source)
        for length in (4, 16, 64, 256, 4096):
            for case, required in (("early", 1), ("late", length), ("equal", length + 1)):
                rows = []
                for repeat in range(1, 10):
                    services = ("_stricmp", "strcmp")
                    row = {}
                    for service in services if repeat % 2 else reversed(services):
                        entry = next(data)
                        calls = 65536 // required
                        expected = [str(length), case, str(repeat), service, str(calls)]
                        if list(entry.values())[:5] != expected:
                            raise ValueError(entry)
                        times = [int(entry[k]) / calls for k in ("wall_ns", "cpu_ns")]
                        if min(times) <= 0:
                            raise ValueError(entry)
                        row[service] = times
                    rows.append(row)
                yield length, case, rows
        if next(data, None) is not None:
            raise ValueError("extra samples")


if __name__ == "__main__":
    print("| Bytes | Case | _stricmp wall | strcmp wall | _stricmp CPU | strcmp CPU |")
    print("| ---: | --- | ---: | ---: | ---: | ---: |")
    for length, case, rows in read():
        cells = [summarize(rows, service, metric)
                 for metric in (0, 1) for service in ("_stricmp", "strcmp")]
        print(f"| {length} | {case} | " + " | ".join(cells) + " |")
