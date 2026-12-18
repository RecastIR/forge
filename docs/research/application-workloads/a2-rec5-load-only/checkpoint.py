"""Replay the A2.REC.5 application checkpoint. Run only the host observers in private scratch.

  checkpoint.py prepare    Write the observer sources and build script under $T. No PE is read.
  checkpoint.py selftest   Run every observer on two synthetic images. No PE outside $T is read.
  checkpoint.py run        Observe the two cleared qrencode images under $Q. Needs clearance.
  checkpoint.py same A B   Require identical streams in two finished scratch trees.

`run` reads the images through the pinned input checks of A2.CRT.4. It never executes,
copies or modifies them. Its streams stay under $T and must not be published.
"""
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = Path(os.environ.get("T", ""))
LABELS = ("base", "head")
LIMIT = 30
RECIPE = "d443ef28ff860958ef9c37d3f685552ceb1eb2429e8aa13e778bc3e53a3d0f28"
REPORT = "c3bdc9c1d8626c3620126d1d0464eb15e6407e072b34b8ad9af6f97b517f97fa"
RECOVERY = {"base": "b9be425401fe047e7d8dc6f66337104789b01ab2c8d9332bd4e60999f5ef704c",
            "head": "ce5c0b2d758b31a8eb5fbce4360ac36a509fb7bc6422831dd6946a48dd1682ee"}
GUARDED = "guarded-initial-target"
CELL, PRODUCER, SITE, TARGET = 0x1C1E0, 0x3C81, 0x3C88, 0x1AA50
# The compiler at the #153 base is the A2.CRT.4 candidate, whose observations are public.
# Each pair is the SHA-256 of the binding rows and of the rows from `group` to the end.
PINNED = {
    "Debug": ("3e877c7a7b7c7153200c209e4f6987b06b8404f3dc95723482017fd2d51de445",
              "68c9e31e533619424b8375ed749863bf2869801f649b27fad32914b622dee1e3",
              b"failure lifting 15230 15478 15496 CALL64r 0 0",
              b"cannot prove writable pointer cell 0x1c1e0 from load 0x3c81: "
              b"unproved returning call effects at 0x42a3"),
    "Release": ("0d3ed257a4a90385e57e11338b733fbb930e6c323c40ed2dfd07a1c9f2e162f5",
                "1cc3fc86700ab0981674df1e626d86b713154eed09573de08825283070c40768",
                b"failure lifting 95232 96491 96513 CALL64r 0 0",
                b"expected a same-block RIP-relative LEA"),
}

CELLS = """                        if (const auto &cell = target.writableCell) {
                            const bool guarded =
                                cell->basis == x86::CellAdmission::GuardedInitialTarget;
                            llvm::outs() << "cell " << rva << ' ' << site << ' '
                                         << target.evidenceRva << ' ' << cell->cell << ' '
                                         << target.rva << ' '
                                         << (guarded ? "guarded-initial-target" : "prefix-proof")
                                         << '\\n';
                        }
"""
ADMIT = "            const auto flow = stageGuestTarget(caller, call, target);\n"
TRACE_ADMIT = """            if (onImportBinding) {
                const auto phase = "admit";
                const LocalCall &row = candidate;
                const Step &step = call;
#include "checkpoint.inc"
            }
"""
SETTLE = "            discoverReturns();\n            recheckLocalCalls();\n"
TRACE_SETTLE = """            discoverReturns();
            if (onImportBinding) {
                for (const auto &[site, row] : localCalls) {
                    const auto phase = "staged";
                    const Step &step = staging.at(row.caller).cfg.steps().at(site);
#include "checkpoint.inc"
                }
            }
            recheckLocalCalls();
            if (onImportBinding) {
                llvm::errs() << "@settled " << localCalls.size() << ' ' << lostLocalProof << '\\n';
            }
"""
LINK = r"""
(
  cd head
  export TMPDIR="$PWD/tmp"
  objs=()
  for unit in "${core[@]}" lift/local_call lift/frame_store; do
    if [[ "$unit" != lift/recovery ]]; then objs+=("obj/${unit##*/}.o"); fi
  done
  for unit in cells trace; do "$CXX" "${flags[@]}" -c "$unit.cpp" -o "obj/$unit.o"; done
  "$CXX" -arch arm64 --ld-path="$L/ld64.lld" \
    -Wl,--threads=1,--thinlto-jobs=1,--lto-O0,--lto-CGO0,-dead_strip,-cache_path_lto,"$PWD/tmp/lto" \
    obj/cells.o obj/trace.o "${objs[@]}" -L"$SDKROOT/usr/lib" -lc++ -lc++abi \
    $("$LLVM_CONFIG" --link-static --ldflags --libs debuginfodwarf object \
      x86disassembler x86desc x86info --system-libs) -o out/trace
  shasum -a 256 out/trace cells.cpp trace.cpp checkpoint.inc
)
"""


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(data):
    return sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def replace_once(text, before, after):
    require(text.count(before) == 1, f"anchor matched {text.count(before)} times: {before!r}")
    return text.replace(before, after)


def prepare():
    """The pinned A2.REC.3 recipe with the A2.CRT.4 changes, plus two sources for the head."""
    replay = (ROOT / "docs/research/application-workloads/a2-rec3/replay.md").read_text()
    require(digest(replay) == RECIPE, "unexpected recipe")
    region = replay.split("## Rebuild both PE-entry observers\n")[1]
    blocks = re.findall(r"\x60{3}bash\n(.*?)\n\x60{3}", region.split("## Repeat the private observations\n")[0], re.S)
    require(len(blocks) == 2, "recipe blocks")
    script = "\n".join(blocks)
    script = replace_once(script, 'if [[ "$label" = head ]]; then core+=(lift/local_call); fi',
                          "core+=(lift/local_call lift/frame_store)")
    script = replace_once(script, "-fuse-ld=", "--ld-path=")
    (WORK / "observe.bash").write_text("set -euo pipefail\n" + script + "\n")
    (WORK / "link.bash").write_text("set -euo pipefail\ncd \"$T\"\n" + re.search(
        r"^core=\(.*?^flags=\(.*?\)\n(?=for label)", blocks[1], re.M | re.S)[0] + LINK)


def sources():
    """Runs after the recipe has archived both revisions and written both reports."""
    for label in LABELS:
        text = (WORK / label / "src/compiler/src/lift/recovery.cpp").read_text()
        require(digest(text) == RECOVERY[label], f"{label}: unexpected recovery.cpp")
        require(digest((WORK / label / "report.cpp").read_text()) == REPORT, "unexpected report")
    head = WORK / "head"
    report = (head / "report.cpp").read_text()
    row = "                                     << g.functions().contains(target.rva) << '\\n';\n"
    (head / "cells.cpp").write_text(replace_once(report, row, row + CELLS))
    text = (head / "src/compiler/src/lift/recovery.cpp").read_text()
    text = replace_once(text, ADMIT, TRACE_ADMIT + ADMIT)
    text = replace_once(text, SETTLE, TRACE_SETTLE)
    (head / "trace.cpp").write_text('#include "llvm/Support/raw_ostream.h"\n' + text)
    (head / "checkpoint.inc").write_bytes((HERE / "checkpoint.inc").read_bytes())


def timed(argv, folder, label):
    """One observer under the limit. Returns its streams, wall seconds and peak RSS in bytes."""
    folder.mkdir(parents=True)
    env = dict(os.environ, TMPDIR=str(WORK / label / "tmp"))
    with open(folder / "stdout", "wb") as out, open(folder / "stderr", "wb") as err:
        start = time.monotonic()
        child = subprocess.Popen(argv, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err)
        while True:
            pid, status, usage = os.wait4(child.pid, os.WNOHANG)
            elapsed = time.monotonic() - start
            if pid:
                break
            if elapsed > LIMIT:
                child.kill()
                os.wait4(child.pid, 0)
                child.returncode = -9
                raise ValueError(f"{folder.name} exceeded {LIMIT} seconds")
            time.sleep(0.002)
        child.returncode = os.waitstatus_to_exitcode(status)
    require(child.returncode in (0, 1), f"{folder.name} exited {child.returncode}")
    return ((folder / "stdout").read_bytes(), (folder / "stderr").read_bytes(),
            child.returncode), elapsed, usage.ru_maxrss


def observe(name, pe, checked):
    """Both runs of every observer on one image. `checked` verifies the input around each."""
    result = {}
    for label in LABELS:
        for tool in ("binding", "report") + (("trace",) if label == "head" else ()):
            streams, cost = None, []
            for run in (1, 2):
                before = checked()
                try:
                    stream, elapsed, peak = timed([WORK / label / "out" / tool, pe, "0x140000000"],
                                                  WORK / "streams" / f"{name}-{label}-{tool}-{run}", label)
                finally:
                    require(checked() == before, "input changed during observation")
                require(streams in (None, stream), f"{name} {label} {tool} is not deterministic")
                streams = stream
                cost.append((elapsed, peak))
            print(f"{name}\t{label}\t{tool}\texit {streams[2]}\t"
                  f"wall {max(c[0] for c in cost):.3f} s\tpeak RSS {max(c[1] for c in cost)} bytes")
            result[label, tool] = streams
    return result


def split(result, label):
    """The binding rows, the failure row if any, the group rows and the diagnostic."""
    raw, diag, code = result[label, "binding"]
    report, err, other = result[label, "report"]
    require(diag == err and code == other and report.startswith(raw), f"{label}: observers disagree")
    rest = report[len(raw):]
    failure = b""
    if code:
        failure, rest = rest.split(b"\n", 1)
        require(failure.startswith(b"failure "), "missing failure row")
    require(rest.startswith(b"group "), "missing group")
    return raw, failure, rest, diag


def trace(result):
    """The trace must repeat the report once its own rows are removed."""
    out, log, code = result["head", "trace"]
    report, err, other = result["head", "report"]
    plain = b"".join(line for line in out.splitlines(keepends=True) if not line.startswith(b"cell "))
    quiet = b"".join(line for line in log.splitlines(keepends=True) if not line.startswith(b"@"))
    require((plain, quiet, code) == (report, err, other), "the trace changed recovery")
    cells = [line.split() for line in out.decode().splitlines() if line.startswith("cell ")]
    rows = [line.split(" ", 3) for line in log.decode().splitlines() if line.startswith("@")]
    return cells, rows


def cell_sites(rows, kind, cell):
    """Sites of one cell: caller, site, producer, cell, target, basis after the row kind."""
    found = {}
    for row in rows:
        fields = " ".join(row).split()
        if fields[0] == kind and int(fields[4]) == cell:
            require(int(fields[2]) not in found, "duplicate site")
            found[int(fields[2])] = (int(fields[3]), int(fields[5]), fields[6])
    return found


def head_report(name, result, cell, edge):
    """Print what the head did with one cell. Returns True when a stop condition holds."""
    raw, failure, group, diag = split(result, "head")
    cells, rows = trace(result)
    admitted, staged, published = (cell_sites(source, kind, cell) for source, kind in
                                   ((rows, "@admit"), (rows, "@staged"), (cells, "cell")))
    settled = [row for row in rows if row[0] == "@settled"]
    walks = Counter((row[1], re.sub(r"0x[0-9a-f]+", "N", row[3]) if len(row) > 3 else "")
                    for row in rows if row[0] == "@walk")
    print(f"{name}\thead\tcell {cell:#x}: admitted {len(admitted)}, staged at settlement "
          f"{len(staged)}, published {len(published)}")
    print(f"{name}\thead\tbasis {dict(Counter(v[2] for v in admitted.values()))}")
    print(f"{name}\thead\tsettled {' '.join(settled[0][1:]) if settled else 'never reached'}")
    for (phase, verdict), count in sorted(walks.items()):
        print(f"{name}\thead\told walk, {phase}: {count} × {verdict}")
    for row in rows:
        if row[0] == "@walk" and int(row[2]) == edge[1]:
            print(f"{name}\thead\told walk at {edge[1]:#x}, {row[1]}: {row[3]}")
    print(f"{name}\thead\tfirst refusal: {failure.decode() or 'none'}")
    text = re.sub(r" \[[0-9a-f]+\]", "", diag.decode()).strip()
    print(f"{name}\thead\tdiagnostic: {text or 'none'}")
    print(f"{name}\thead\tcallbacks, group {digest(raw)} {digest(group)}")
    want = (edge[0], edge[2], GUARDED)
    lost = [where for where, sites in (("admission", admitted), ("settlement", staged),
                                       ("partition", published)) if sites.get(edge[1]) != want]
    cell_refusal = b"writable pointer cell" in diag or b"guarded initial target" in diag
    if lost:
        print(f"{name}\tSTOP\tthe edge {edge[0]:#x} -> {edge[1]:#x} -> {edge[2]:#x} is missing at {', '.join(lost)}")
    if cell_refusal:
        print(f"{name}\tSTOP\tthe first refusal is still a writable-cell proof")
    return bool(lost) or cell_refusal


def cost(name, pe, checked):
    """The instrumented scan-cost driver, when $COST names one. Timing columns vary."""
    driver = os.environ.get("COST")
    if not driver:
        print(f"{name}\thead\tscan cost: not measured, COST is unset")
        return
    for mode in ("recover", "observe"):
        fixed = None
        for run in (1, 2, 3):
            before = checked()
            try:
                (out, err, code), elapsed, peak = timed([driver, mode, pe],
                                                        WORK / "streams" / f"{name}-cost-{mode}-{run}", "head")
            finally:
                require(checked() == before, "input changed during observation")
            fields = out.decode().rstrip("\n").split("\t")
            require(code == 0 and not err and len(fields) == 12, "scan cost driver failed")
            require(fixed in (None, fields[:9]), "scan counts changed between runs")
            fixed = fields[:9]
            print(f"{name}\thead\tscan cost, {mode}: outcome {fields[0]}, guarded {fields[1]}, proved {fields[2]}, "
                  f"attempts {fields[3]}, scans {fields[4]}, reuses {fields[5]}, windows {fields[6]}, "
                  f"relocations {fields[7]}, windows per full scan {fields[8]}, scan {int(fields[9]) / 1e6:.2f} ms, "
                  f"recovery {int(fields[10]) / 1e6:.2f} ms, peak RSS {peak} bytes")


def selftest():
    """Every observer and every check above, on images this script assembles."""
    sys.path.insert(0, str(HERE))
    from scan_cost import image

    tools = [Path(os.environ["L"], name) for name in ("llvm-mc", "lld-link")]
    folder = WORK / "selftest"
    folder.mkdir()
    # The second image loses a proof for another cell after settlement, so its first refusal
    # is still a writable-cell proof. Both publish the three guarded calls.
    for name, fixture, complete in (
            ("computed store before the load", dict(prior="    movb $1, (%rdx)\n"), True),
            ("lost proof", dict(lost=True), False)):
        pe = image(folder, tools, calls=3, cells=1, pad=4096, **fixture)
        data = pe.read_bytes()
        result = observe(name, pe, lambda: digest(pe.read_bytes()) == digest(data))
        raw, failure, group, diag = split(result, "base")
        require(failure and b"cannot prove writable pointer cell" in diag, "base must refuse the cell")
        print(f"{name}\tbase\tfirst refusal: {failure.decode()}")
        cells, rows = trace(result)
        require((result["head", "report"][2] == 0) == complete and len(cells) == 3, "head outcome")
        cell = int(cells[0][4])
        staged = cell_sites(rows, "@staged", cell)
        site = min(staged)
        producer, target, _ = staged[site]
        require(head_report(name, result, cell, (producer, site, target)) != complete, "stop conditions")
        require(head_report(name + ", absent edge", result, cell, (producer, site, target + 1)),
                "an absent edge must stop")
        cost(name, pe, lambda: True)
    print("selftest passed")


def run():
    sys.path.insert(0, str(ROOT / "docs/research/application-workloads/a2-crt4"))
    from private_input import PINS, checked

    require(WORK.is_absolute() and Path(os.environ["Q"]).is_absolute(), "absolute paths required")
    for label in LABELS:
        require((WORK / label / "src" / PINS).read_bytes() == (ROOT / PINS).read_bytes(), "pins changed")
    stop = False
    for name in ("Debug", "Release"):
        pe = checked(name)[0]
        result = observe(name, pe, lambda: checked(name)[1])
        raw, failure, group, diag = split(result, "base")
        callbacks, partial, row, reason = PINNED[name]
        # A base that differs from its public record disqualifies the comparison.
        require((digest(raw), digest(group), failure) == (callbacks, partial, row) and reason in diag,
                f"{name}: the base no longer matches its pinned observation")
        print(f"{name}\tbase\tmatches the pinned A2.CRT.4 observation: {row.decode()}")
        if name == "Debug":
            stop = head_report(name, result, CELL, (PRODUCER, SITE, TARGET)) or stop
            cost(name, pe, lambda: checked(name)[1])
            continue
        same = all(result["head", tool] == result["base", tool] for tool in ("binding", "report"))
        cells, rows = trace(result)
        print(f"{name}\thead\t{'unchanged from the base' if same else 'CHANGED from the base'}, "
              f"{len(cells)} published and {sum(r[0] == '@staged' for r in rows)} staged cell calls")
        if not same:
            head_report(name, result, 0x18170, (0, 0, 0))
            stop = True
    print("STOP: record the evidence and go no further" if stop else "checkpoint passed its stop conditions")


def same(first, second):
    names = sorted(path.relative_to(first) for path in Path(first, "streams").rglob("std*"))
    require(names and names == sorted(p.relative_to(second) for p in Path(second, "streams").rglob("std*")),
            "different observations")
    differing = [str(n) for n in names if "-cost-" not in str(n) and
                 Path(first, n).read_bytes() != Path(second, n).read_bytes()]
    require(not differing, f"streams differ: {differing}")
    print(len(names), "streams,", sum("-cost-" not in str(n) for n in names), "identical outside the cost rows")


def main():
    command = sys.argv[1]
    if command == "same":
        same(*sys.argv[2:4])
        return
    require(WORK.is_absolute(), "absolute private scratch required in T")
    {"prepare": prepare, "sources": sources, "selftest": selftest, "run": run}[command]()


if __name__ == "__main__":
    main()
