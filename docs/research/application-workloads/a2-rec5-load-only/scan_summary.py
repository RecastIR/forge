"""Recompute the scan-cost summary from the two recorded tables. Nothing is measured here.

Usage: scan_summary.py

It reads `scan-observed.tsv` (52 rows of seven runs each) and `scan-counts.tsv` beside it
and prints one TSV row per statistic the report quotes.
"""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPREAD = 1.15


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def table(name):
    with open(HERE / name, newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def variability(rows, scope):
    """Rows whose slowest run exceeds 1.15 times the median, and the extremes."""
    for metric in ("scan", "total"):
        low, high, mid = (lambda row, part=part: float(row[f"{metric} ms {part}"]) for part in ("min", "max", "median"))
        over = [row for row in rows if high(row) > SPREAD * mid(row)]
        yield f"{metric} time, rows whose maximum exceeds {SPREAD} x median", scope, f"{len(over)} of {len(rows)}"
        worst = max(rows, key=lambda row: high(row) / mid(row))
        yield (f"{metric} time, largest increase over the median", scope,
               f"{100 * (high(worst) / mid(worst) - 1):.1f} % from {mid(worst):.2f} to {high(worst):.2f} ms, "
               f"{worst['case']} {worst['mode']} {worst['build']}")
        best = max(rows, key=lambda row: 1 - low(row) / mid(row))
        yield (f"{metric} time, largest decrease below the median", scope,
               f"{100 * (1 - low(best) / mid(best)):.1f} % from {mid(best):.2f} to {low(best):.2f} ms, "
               f"{best['case']} {best['mode']} {best['build']}")


def main():
    observed, counts = table("scan-observed.tsv"), table("scan-counts.tsv")
    require(len(observed) == 52 and all(row["runs"] == "7" for row in observed), "expected 52 rows of seven runs")
    scanning = [row for row in observed if int(row["scans"])]
    recovery = [row for row in scanning if row["mode"] != "generate"]
    print("statistic\tscope\tvalue")
    print(f"rows\tall\t{len(observed)}")
    print(f"rows\twith a scan\t{len(scanning)}")
    print(f"rows\twith a scan, without generate\t{len(recovery)}")
    for rows, scope in ((scanning, "with a scan"), (recovery, "with a scan, without generate")):
        for row in variability(rows, scope):
            print("\t".join(row))
    for build in ("O0", "O2"):
        for rows, scope in ((scanning, "with a scan"), (recovery, "with a scan, without generate")):
            rates = [float(row["scan ns per window"]) for row in rows if row["build"] == build]
            span = f"{min(rates):.2f} to {max(rates):.2f} over {len(rates)} rows"
            print(f"median scan ns per window, {build}\t{scope}\t{span}")

    # Every scan first visits each base relocation of the image, then the code windows.
    for row in counts:
        if int(row["scans"]):
            scans, visits = int(row["scans"]), int(row["relocations"])
            require(visits % scans == 0, "a scan stopped among the relocations")
            print(f"relocation visits\t{row['case']} {row['mode']}\t{visits} = {scans} scans x {visits // scans} "
                  f"relocations, beside {row['windows']} windows")

    # Peak resident size of the whole process, to the 0.1 MiB the table keeps.
    for build in ("O0", "O2"):
        def peak(case, mode="recover"):
            return next(row["peak RSS MiB median"] for row in observed
                        if (row["case"], row["mode"], row["build"]) == (case, mode, build))

        cells = [peak(f"cells={count}") for count in (1, 2, 4, 16, 32, 64)]
        print(f"peak RSS MiB, {build}\t1, 2, 4, 16, 32 and 64 cells at 256 KiB of code\t{', '.join(cells)}")
        for size in ("64K", "256K", "1024K", "4096K"):
            print(f"peak RSS MiB, {build}\tcode={size}: eight cells scanned, then no cell\t"
                  f"{peak('code=' + size)}, {peak('no cell, code=' + size)}")


if __name__ == "__main__":
    main()
