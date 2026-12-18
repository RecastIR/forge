"""Measure what the A2.REC.5 image scan costs on synthetic images.

  scan_cost.py instrument SRC
      Add counters to a disposable copy of the compiler sources under SRC and place the
      driver there. Every anchor must match exactly once.
  scan_cost.py measure LLVM_MC LLD_LINK LABEL=DRIVER...
      Build the fixtures, run every case and print one TSV row per case, mode and build.
  scan_cost.py counts LLVM_MC LLD_LINK DRIVER
      Print only the columns that do not depend on the machine.

Nothing here reads an application binary. The working tree is never modified.
"""
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPEATS = 7
KIB = 1024
# mov rax, rcx; ret. No byte is 0x00 or 0xff, so every four-byte window is far from every
# cell both as a value and as a displacement in an image below 16 MiB.
FILLER = 0xC3C88948

PROBE = """#pragma once

#include <chrono>
#include <cstdint>

namespace forge::probe {
    struct ScanCost {
        uint64_t attempts = 0, scans = 0, reuses = 0, windows = 0, relocations = 0;
        std::chrono::steady_clock::duration scan{};
    };

    inline ScanCost cost;
} // namespace forge::probe
"""

LOOKUP = """            if (found == cellReferences.end()) {
                const auto &image = entry.analysis.image();
                found = cellReferences
                            .emplace(cell, findCellReference(image, init, cell, dis, instructions,
                                                             operands))
                            .first;
            }
"""
COUNTED_LOOKUP = """            if (found == cellReferences.end()) {
                const auto probeStart = std::chrono::steady_clock::now();
                const auto &image = entry.analysis.image();
                found = cellReferences
                            .emplace(cell, findCellReference(image, init, cell, dis, instructions,
                                                             operands))
                            .first;
                probe::cost.scan += std::chrono::steady_clock::now() - probeStart;
                ++probe::cost.scans;
            } else {
                ++probe::cost.reuses;
            }
"""
ATTEMPT = "                    GroupDiscovery discovery(entry, services, recovered, *decoder->dis,\n"
WINDOW = "                for (uint64_t field = begin; field < end; ++field) {\n"
FIXUP = "        for (const auto *fixup : init.fields) {\n"
EDITS = {
    "compiler/src/lift/recovery.cpp": [
        (LOOKUP, COUNTED_LOOKUP),
        (ATTEMPT, "                    ++probe::cost.attempts;\n" + ATTEMPT),
    ],
    "compiler/src/lift/local_call.cpp": [
        (WINDOW, WINDOW + "                    ++probe::cost.windows;\n"),
        (FIXUP, FIXUP + "            ++probe::cost.relocations;\n"),
    ],
}


def instrument(source):
    for name, edits in EDITS.items():
        path = source / name
        text = path.read_text()
        for before, after in edits:
            if text.count(before) != 1:
                raise ValueError(f"{name}: anchor matched {text.count(before)} times")
            text = text.replace(before, after)
        path.write_text('#include "lift/scan_probe.h"\n' + text)
    (source / "compiler/src/lift/scan_probe.h").write_text(PROBE)
    (source / "scan_cost.cpp").write_bytes((HERE / "scan_cost.cpp").read_bytes())


def image(folder, tools, *, calls, cells, pad, direct=False, lost=False, prior=""):
    """`calls` sites spread evenly over `cells` unreferenced cells, beside `pad` code bytes."""
    site = "    movl $2, %ecx\n    movq cell{}(%rip), %rax\n    callq *%rax\n"
    if direct:
        site = "    movl $2, %ecx\n    callq leaf\n"
    body = "".join(site.format(index % cells) for index in range(calls))
    arm = extra = ""
    if lost:
        # A referenced cell in a second arm. The edge back to its load appears only after
        # its call returns, so the settled graph loses the proof and recovery replays.
        arm = "    testl %ecx, %ecx\n    jne load_r\n"
        extra = """load_r:
    movq rcell(%rip), %rax
    callq *%rax
    jmp load_r
"""
    source = f"""
.text
.globl entry
.seh_proc entry
entry:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
{arm}{prior}{body}    addq $40, %rsp
    retq
{extra}.seh_endproc
.seh_proc leaf
leaf:
    .seh_endprologue
    movl %ecx, %eax
    retq
.seh_endproc
.seh_proc reference
reference:
    .seh_endprologue
    leaq rcell(%rip), %r11
    retq
.seh_endproc
.section .pad,"xr"
.fill {pad // 4}, 4, {FILLER:#x}
.data
.p2align 3
rcell: .quad leaf
""" + "".join(f"cell{index}: .quad leaf\n" for index in range(cells))
    (folder / "case.s").write_text(source)
    mc, link = tools
    subprocess.run([mc, "-triple=x86_64-pc-windows-msvc", "-filetype=obj", "case.s", "-o", "case.obj"],
                   cwd=folder, check=True, timeout=120)
    subprocess.run([link, "/threads:1", "/nodefaultlib", "/timestamp:0", "/entry:entry",
                    "/subsystem:console", "/out:case.exe", "case.obj"],
                   cwd=folder, check=True, timeout=120)
    return folder / "case.exe"


# Name, fixture and driver modes. The first two groups share the 8-cell, 256 KiB image.
CASES = [
    *((f"cells={cells}", dict(calls=64, cells=cells, pad=256 * KIB), ("recover",))
      for cells in (1, 2, 4, 16, 32, 64)),
    *((f"code={pad // KIB}K", dict(calls=64, cells=8, pad=pad), ("recover", "generate"))
      for pad in (64 * KIB, 256 * KIB, 1024 * KIB, 4096 * KIB)),
    *((f"no cell, code={pad // KIB}K", dict(calls=64, cells=1, pad=pad, direct=True),
       ("recover", "generate")) for pad in (64 * KIB, 256 * KIB, 1024 * KIB, 4096 * KIB)),
    ("one cell, 37 calls", dict(calls=37, cells=1, pad=256 * KIB), ("recover",)),
    ("one cell, 256 calls", dict(calls=256, cells=1, pad=256 * KIB), ("recover",)),
    ("observer replay", dict(calls=64, cells=8, pad=256 * KIB), ("observe",)),
    ("lost proof replay", dict(calls=64, cells=8, pad=256 * KIB, lost=True), ("recover",)),
]
FIXED = ("outcome", "guarded sites", "proved sites", "attempts", "scans", "reuses", "windows",
         "relocations", "windows per full scan")


def run(driver, mode, pe):
    result = subprocess.run([driver, mode, pe], text=True, capture_output=True, timeout=600, check=True)
    if result.stderr:
        raise ValueError(result.stderr)
    fields = result.stdout.rstrip("\n").split("\t")
    return fields[:9], [int(value) for value in fields[9:]]


def expected(fixture, mode, fixed):
    """What one scan per distinct cell per recovery predicts. Raises when the run disagrees."""
    outcome, guarded, proved, attempts, scans, reuses, windows, _, full = fixed
    calls, cells = fixture["calls"], fixture["cells"]
    replays = 2 if mode == "observe" or fixture.get("lost") else 1
    if fixture.get("direct"):
        want = ("recovered", 0, 0, 1, 0, 0, 0)
    elif fixture.get("lost"):
        # The second attempt refuses the lost site before it consults the cache.
        want = ("LIFT_UNSUPPORTED_CONTROL_FLOW", 0, 0, 2, cells + 1, 2 * calls - cells, None)
    else:
        want = ("recovered", calls, 0, replays, cells, replays * calls - cells, cells * int(full))
    got = (outcome, int(guarded), int(proved), int(attempts), int(scans), int(reuses), int(windows))
    if any(a != b for a, b in zip(want, got) if a is not None):
        raise ValueError(f"{fixture} {mode}: expected {want}, measured {got}")
    # The scan of the referenced cell stops at its first reference.
    if fixture.get("lost") and not cells * int(full) < int(windows) < (cells + 1) * int(full):
        raise ValueError(f"{fixture}: unexpected early exit")


def measure(tools, drivers, repeats):
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        for name, fixture, modes in CASES:
            pe = image(folder, tools, **fixture)
            for label, driver in drivers:
                for mode in modes:
                    fixed, varying = run(driver, mode, pe)
                    expected(fixture, mode, fixed)
                    samples = [varying]
                    for _ in range(repeats - 1):
                        again, varying = run(driver, mode, pe)
                        if again != fixed:
                            raise ValueError(f"{name}: counts changed between runs")
                        samples.append(varying)
                    yield name, mode, label, fixture, fixed, samples


def main():
    command = sys.argv[1]
    if command == "instrument":
        instrument(Path(sys.argv[2]))
        return

    tools = sys.argv[2:4]
    head = ("case", "mode", "calls", "cells", "code bytes added", *FIXED)
    if command == "counts":
        print("\t".join(head))
        for name, mode, _, fixture, fixed, _ in measure(tools, [("", sys.argv[4])], 2):
            print("\t".join(map(str, (name, mode, fixture["calls"], 0 if fixture.get("direct") else
                                      fixture["cells"], fixture["pad"], *fixed))))
        return

    if command != "measure":
        raise ValueError("expected instrument, measure or counts")
    drivers = [tuple(item.split("=", 1)) for item in sys.argv[4:]]
    print("\t".join(("case", "mode", "build", "scans", "windows", "runs",
                     "scan ms median", "scan ms min", "scan ms max",
                     "total ms median", "total ms min", "total ms max",
                     "scan ns per window", "peak RSS MiB median", "peak RSS MiB max")))
    for name, mode, label, _, fixed, samples in measure(tools, drivers, REPEATS):
        scan, total, rss = (sorted(column) for column in zip(*samples))
        windows = int(fixed[6])
        per = f"{statistics.median(scan) / windows:.2f}" if windows else "-"
        ms = lambda value: f"{value / 1e6:.2f}"  # noqa: E731
        mib = lambda value: f"{value / 2 ** 20:.1f}"  # noqa: E731
        print("\t".join((name, mode, label, fixed[4], fixed[6], str(len(samples)),
                         ms(statistics.median(scan)), ms(scan[0]), ms(scan[-1]),
                         ms(statistics.median(total)), ms(total[0]), ms(total[-1]),
                         per, mib(statistics.median(rss)), mib(rss[-1]))), flush=True)


if __name__ == "__main__":
    main()
