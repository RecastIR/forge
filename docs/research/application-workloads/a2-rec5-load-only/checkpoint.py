"""Replay the A2.REC.5 application checkpoint. Run only the host observers in private scratch.

  checkpoint.py prepare    Write the observer build scripts under $T. No PE is read.
  checkpoint.py sources    Write the head's two disposable observer sources under $T.
  checkpoint.py selftest   Run every observer and verdict on synthetic images under $T.
  checkpoint.py run        Observe the two cleared qrencode images under $Q. Needs clearance.
  checkpoint.py same A B   Compare two finished scratch trees, cost records included.

`run` reads the images through the pinned input checks of A2.CRT.4. It never executes,
copies or modifies them. Its streams stay under $T and must not be published.

The observers only print. A site's verdict follows six facts of one recovery attempt and
the group it published: admitted, staged, revalidated, in the caller's call map, a recovered
nonempty target body, and a normal continuation in the caller's partitioned graph.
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
CELL, PRODUCER, SITE, TARGET, CONTINUATION = 0x1C1E0, 0x3C81, 0x3C88, 0x1AA50, 0x3C8A
RELEASE_CELL = 0x18170
SITES = "docs/research/application-workloads/a2-rec4-independent/sites.tsv"
TOOLS = {"base": ("binding", "report"), "head": ("binding", "report", "trace", "quiet")}
CALL = ("caller", "block", "site", "producer", "cell", "target", "basis", "continuation",
        "present", "blocks", "returns", "how", "next")
STAGES = ("admitted", "staged before the recheck", "revalidated in a valid attempt",
          "in the caller's call map", "recovered nonempty target body", "normal continuation")
YES, NO, UNKNOWN = "yes", "no", "unknown"
# A scan-cost record. The first nine fields are deterministic. The last three vary.
FIELDS = ("outcome", "guarded sites", "proved sites", "attempts", "scans", "reuses", "windows",
          "relocations", "windows per full scan", "scan ns", "total ns", "peak RSS")
FIXED, MODES, REPEATS = 9, ("recover", "observe"), (1, 2, 3)
COST = re.compile(r"(?P<name>.+)-cost-(?P<mode>recover|observe)-(?P<run>[123])")
OBSERVER = re.compile(r"(?P<name>.+)-(?P<label>base|head)-(?P<tool>binding|report|trace|quiet)-(?P<run>[12])")
BROKEN = """.seh_proc broken
broken:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    callq Unknown
    addq $40, %rsp
    retq
.seh_endproc
"""
# Three calls through one unreferenced cell. The second image loses a proof for another
# cell after settlement, so its first refusal is still a writable-cell proof.
SCAN_FIXTURES = (
    ("computed store before the load", dict(prior="    movb $1, (%rdx)\n")),
    ("lost proof", dict(lost=True)),
)
# One call through one unreferenced cell, from the contract fixture of the unit tests.
CALL_FIXTURES = (
    ("complete returning path", {}),
    ("later unrelated failure", dict(later="callq broken", extra=".text\n" + BROKEN)),
    ("target body fails", dict(edits=[("movl %ecx, %ebx", ".byte 0x06")])),
    ("target body never reached", dict(later="callq broken",
                                       edits=[(".seh_proc accessor\n", BROKEN + ".seh_proc accessor\n")])),
    ("target does not return", dict(edits=[("callq __iob_func", "callq exit")], later="hlt")),
    ("late producer bypass", dict(later="xor %eax, %eax\njmp invoke")),
    ("caller never partitioned", dict(outer="callq broken",
                                      edits=[(".seh_proc entry\n", BROKEN + ".seh_proc entry\n")])),
)
# Site criterion, path through the call, whether recovery stopped, and distinct sites: admitted in any attempt,
# then in the final attempt admitted, staged, revalidated, mapped, with a body, with a continuation.
EXPECTED = {
    "computed store before the load": ("met", "complete returning path", False, (3, 3, 3, 3, 3, 3, 3)),
    "lost proof": ("NOT met", "partial", True, (3, 3, 3, 3, 3, 0, 3)),
    "complete returning path": ("met", "complete returning path", False, (1, 1, 1, 1, 1, 1, 1)),
    "later unrelated failure": ("met", "complete returning path", True, (1, 1, 1, 1, 1, 1, 1)),
    "target body fails": ("met", "partial", True, (1, 1, 1, 1, 1, 0, 1)),
    "target body never reached": ("met", "partial", True, (1, 1, 1, 1, 1, 0, 1)),
    "target does not return": ("met", "partial", False, (1, 1, 1, 1, 1, 1, 0)),
    "late producer bypass": ("NOT met", "not established", True, (1, 0, 0, 0, 0, 0, 0)),
    "caller never partitioned": ("undetermined", "not established", True, (1, 1, 1, 1, 0, 0, 0)),
}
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

FUNCTIONS = "            for (const auto &[rva, fn] : g.functions()) {\n"
FUNCTION = """                llvm::outs() << "+function " << rva << ' ' << fn.graph.size() << ' '
                             << fn.mayReturn << ' ' << fn.calls.size() << '\\n';
"""
# Facts of the published group alone. The last two fields say where the caller's
# partitioned graph goes after the CALL: the next step, the one successor block, or nowhere.
CELLS = """                        if (const auto &cell = target.writableCell) {
                            const bool guarded =
                                cell->basis == x86::CellAdmission::GuardedInitialTarget;
                            const auto callee = g.functions().find(target.rva);
                            const bool present = callee != g.functions().end();
                            const char *how = "lost";
                            uint32_t next = 0;

                            const auto block = fn.graph.find(call.block);
                            if (block != fn.graph.end()) {
                                const auto &steps = block->second.steps;
                                const auto &exits = block->second.successors;
                                for (size_t i = 0; i < steps.size(); ++i) {
                                    if (steps[i].rva != site) {
                                        continue;
                                    }

                                    if (steps[i].flow == x86::Flow::TerminalCall) {
                                        how = "none";
                                    } else if (i + 1 < steps.size()) {
                                        how = "step";
                                        next = steps[i + 1].rva;
                                    } else if (block->second.exit == x86::Flow::Fallthrough &&
                                               exits.size() == 1 && fn.graph.contains(exits[0])) {
                                        how = "block";
                                        next = exits[0];
                                    } else {
                                        how = "exit";
                                    }
                                }
                            }

                            llvm::outs() << "+cell " << rva << ' ' << call.block << ' ' << site << ' '
                                         << target.evidenceRva << ' ' << cell->cell << ' '
                                         << target.rva << ' '
                                         << (guarded ? "guarded-initial-target" : "prefix-proof")
                                         << ' ' << call.continuation.value_or(0) << ' ' << present
                                         << ' ' << (present ? callee->second.graph.size() : 0) << ' '
                                         << (present && callee->second.mayReturn) << ' ' << how
                                         << ' ' << next << '\\n';
                        }
"""
WALK = """#include "llvm/Support/raw_ostream.h"
#ifndef CHECKPOINT_WALK
#define CHECKPOINT_WALK 1
#endif
"""
ATTEMPT = """                    std::exception_ptr failure;
                    try {
                        discovery.run();
"""
TRACE_ATTEMPT = """                    llvm::errs() << "@attempt begin " << entryRva << ' '
                                 << (notify ? "notifying" : "silent") << '\\n';
"""
VALID = """                    if (!discovery.validateAttempt(retries)) {
                        continue;
                    }
"""
TRACE_VALID = """                    if (!discovery.validateAttempt(retries)) {
                        llvm::errs() << "@attempt abandoned\\n";
                        continue;
                    }
                    llvm::errs() << "@attempt valid " << (failure ? "failed" : "complete") << '\\n';
"""
ADMIT = "            const auto flow = stageGuestTarget(caller, call, target);\n"
TRACE_ADMIT = """            {
                const auto phase = "admit";
                const bool walk = CHECKPOINT_WALK;
                const LocalCall &row = candidate;
                const Step &step = call;
#include "checkpoint.inc"
            }
"""
SETTLE = "            discoverReturns();\n            recheckLocalCalls();\n"
# `staged` rows precede the recheck. Only `revalidated` rows of a valid attempt show settlement.
TRACE_SETTLE = """            discoverReturns();
            for (const auto &[site, row] : localCalls) {
                const auto phase = "staged";
                const bool walk = CHECKPOINT_WALK;
                const Step &step = staging.at(row.caller).cfg.steps().at(site);
#include "checkpoint.inc"
            }
            recheckLocalCalls();
            for (const auto &[site, row] : localCalls) {
                const auto refused = refusals.sites.find(site);
                if (refused != refusals.sites.end()) {
                    llvm::errs() << "@lost " << site << ' ' << refused->second << '\\n';
                    continue;
                }

                const auto phase = "revalidated";
                const bool walk = false;
                const Step &step = staging.at(row.caller).cfg.steps().at(site);
#include "checkpoint.inc"
            }
            llvm::errs() << "@settled " << localCalls.size() << ' ' << lostLocalProof << '\\n';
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
  # The same trace without its diagnostic walk, to show the walk changes no other row.
  "$CXX" "${flags[@]}" -DCHECKPOINT_WALK=0 -c trace.cpp -o obj/quiet.o
  for tool in trace quiet; do
    "$CXX" -arch arm64 --ld-path="$L/ld64.lld" \
      -Wl,--threads=1,--thinlto-jobs=1,--lto-O0,--lto-CGO0,-dead_strip,-cache_path_lto,"$PWD/tmp/lto" \
      obj/cells.o "obj/$tool.o" "${objs[@]}" -L"$SDKROOT/usr/lib" -lc++ -lc++abi \
      $("$LLVM_CONFIG" --link-static --ldflags --libs debuginfodwarf object \
        x86disassembler x86desc x86info --system-libs) -o "out/$tool"
  done
  shasum -a 256 out/trace out/quiet cells.cpp trace.cpp checkpoint.inc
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
    report = replace_once(report, FUNCTIONS, FUNCTIONS + FUNCTION)
    (head / "cells.cpp").write_text(replace_once(report, row, row + CELLS))
    text = (head / "src/compiler/src/lift/recovery.cpp").read_text()
    text = replace_once(text, ATTEMPT, TRACE_ATTEMPT + ATTEMPT)
    text = replace_once(text, VALID, TRACE_VALID)
    text = replace_once(text, ADMIT, TRACE_ADMIT + ADMIT)
    text = replace_once(text, SETTLE, TRACE_SETTLE)
    (head / "trace.cpp").write_text(WALK + text)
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
    # The outcome is part of the observation that `same` compares.
    (folder / "exit").write_text(f"{child.returncode}\n")
    require(child.returncode in (0, 1), f"{folder.name} exited {child.returncode}")
    return ((folder / "stdout").read_bytes(), (folder / "stderr").read_bytes(),
            child.returncode), elapsed, usage.ru_maxrss


def observe(name, pe, checked):
    """Both runs of every observer on one image. `checked` verifies the input around each."""
    result = {}
    for label in LABELS:
        for tool in TOOLS[label]:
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


def recorded(tree, name):
    """The first run of every observer on one image, as `observe` returned it."""
    result = {}
    for label in LABELS:
        for tool in TOOLS[label]:
            folder = Path(tree, "streams", f"{name}-{label}-{tool}-1")
            result[label, tool] = ((folder / "stdout").read_bytes(), (folder / "stderr").read_bytes(),
                                   int((folder / "exit").read_text()))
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


def without(data, prefix):
    return b"".join(line for line in data.splitlines(keepends=True) if not line.startswith(prefix))


def attempts(log):
    """The trace rows of each recovery attempt in order, and how each attempt ended."""
    found = []
    for line in log.decode().splitlines():
        if not line.startswith("@"):
            continue
        kind, _, rest = line.partition(" ")
        if kind == "@attempt" and rest.startswith("begin "):
            require(not found or found[-1]["end"], "an attempt began inside another")
            _, entry, mode = rest.split(" ")
            found.append({"entry": int(entry), "mode": mode, "end": "", "rows": []})
            continue
        require(found and not found[-1]["end"], f"trace row outside an attempt: {line}")
        if kind == "@attempt":
            require(rest in ("abandoned", "valid complete", "valid failed"), f"unknown attempt end: {rest}")
            found[-1]["end"] = rest
        else:
            found[-1]["rows"].append((kind, rest))
    require(found and len({attempt["entry"] for attempt in found}) == 1, "expected one recovery")
    for attempt in found:
        kinds = Counter(kind for kind, _ in attempt["rows"])
        require(kinds["@settled"] <= 1, "an attempt settled twice")
        if kinds["@settled"]:
            # The settlement record counts the staged calls and says whether the recheck lost one.
            count, lost = next(rest for kind, rest in attempt["rows"] if kind == "@settled").split(" ")
            require(int(count) == kinds["@staged"] == kinds["@revalidated"] + kinds["@lost"]
                    and lost == str(int(kinds["@lost"] > 0)), "a settlement record disagrees with its rows")
            require(lost == "0" or attempt["end"] in ("abandoned", ""), "an attempt outlived a lost proof")
        else:
            require(not kinds["@staged"] + kinds["@revalidated"] + kinds["@lost"], "settlement rows without a record")
    return found


def published(out, report):
    """What the traced report adds about the published group, checked against the plain report."""
    functions, cells, guests, group = {}, {}, {}, None
    for line in out.decode().splitlines():
        fields = line.split(" ")
        if fields[0] == "+function":
            rva, *facts = (int(field) for field in fields[1:])
            require(len(facts) == 3 and rva not in functions, f"function row: {line}")
            functions[rva] = dict(zip(("blocks", "returns", "calls"), facts))
        elif fields[0] == "+cell":
            require(len(fields) == 14, f"cell row: {line}")
            call = dict(zip(CALL, fields[1:]))
            call.update((key, int(value)) for key, value in call.items() if key not in ("basis", "how"))
            require(call["site"] not in cells, "duplicate cell call")
            cells[call["site"]] = call
    for line in report.decode().splitlines():
        fields = line.split(" ")
        if fields[0] == "group":
            group = int(fields[2])
        elif fields[0] == "guest":
            caller, block, site = (int(field) for field in fields[1:4])
            guests[caller, site] = (block, *(int(field) for field in fields[5:9]))
    require(group == len(functions), "the function rows disagree with the group")
    for site, call in cells.items():
        # The plain observer already reports the caller, block, producer, target,
        # recorded continuation and presence of every guest call.
        require(guests.get((call["caller"], site)) == tuple(
            call[key] for key in ("block", "producer", "target", "continuation", "present")),
            f"cell row at {site:#x} disagrees with the plain report")
        callee = functions.get(call["target"])
        require(bool(call["present"]) == (callee is not None), f"presence of the target at {site:#x}")
        require(callee is None or (callee["blocks"], callee["returns"]) == (call["blocks"], call["returns"]),
                f"body of the target at {site:#x}")
    return functions, cells


def trace(result):
    """The trace must repeat the report once its own rows are removed, with or without the walk."""
    out, log, code = result["head", "trace"]
    report, err, other = result["head", "report"]
    require((without(out, b"+"), without(log, b"@"), code) == (report, err, other),
            "the trace changed recovery")
    require(result["head", "quiet"] == (out, without(log, b"@walk "), code),
            "the diagnostic walk changed the trace")
    functions, cells = published(out, report)
    return {"attempts": attempts(log), "functions": functions, "cells": cells}


def facts(rows, kind, cell):
    """Rows of one kind for one cell: {site: {(caller, producer, target, basis)}}."""
    found = {}
    for row_kind, rest in rows:
        if row_kind == kind:
            caller, site, producer, slot, target, basis = rest.split(" ")
            if int(slot) == cell:
                found.setdefault(int(site), set()).add((int(caller), int(producer), int(target), basis))
    return found


def first_candidate(view):
    """The cell, site and facts of the lowest admitted site, from the first attempt that admits one."""
    for attempt in view["attempts"]:
        for kind, rest in attempt["rows"]:
            if kind == "@admit":
                cell = int(rest.split(" ")[3])
                site, found = min(facts(attempt["rows"], "@admit", cell).items())
                require(len(found) == 1, "conflicting admissions")
                return cell, site, next(iter(found))
    raise ValueError("no writable-cell call was admitted")


def stages(view, cell, site, want, continuation, failure):
    """Six facts about one site, each (state, detail), for the final attempt and its group.
    Also returns how the streams contradict themselves, if they do.

    `want` is the caller, producer, target and basis together. A fact that recovery stopped
    too early to show is unknown. The first four form a chain: one cannot hold once an
    earlier one fails. The body and the continuation each need the published call.
    """
    last = view["attempts"][-1]
    rows = last["rows"]
    settled = any(kind == "@settled" for kind, _ in rows)
    lost = dict((int(rest.split(" ")[0]), rest.split(" ", 1)[1]) for kind, rest in rows if kind == "@lost")

    def seen(kind, absent):
        found = facts(rows, kind, cell).get(site, set())
        if found == {want}:
            return YES, ""
        return NO, absent if not found else "recorded with other facts"

    chain = [seen("@admit", "not admitted in the final attempt")]
    if not settled:
        chain += [(UNKNOWN, "recovery stopped before settlement")] * 2
    else:
        chain.append(seen("@staged", "not staged at settlement"))
        if site in lost:
            chain.append((NO, "lost at the recheck: " + lost[site]))
        elif seen("@revalidated", "")[0] == NO:
            chain.append(seen("@revalidated", "absent after the recheck"))
        elif last["end"] == "abandoned":
            chain.append((NO, "the attempt was abandoned"))
        elif not last["end"]:
            chain.append((UNKNOWN, "the attempt ended before it was validated"))
        else:
            chain.append((YES, ""))

    call = view["cells"].get(site)
    caller = view["functions"].get(want[0])
    if call and (call["cell"], call["caller"], call["producer"], call["target"], call["basis"]) == (cell, *want):
        chain.append((YES, ""))
    elif call:
        chain.append((NO, "the call map holds other facts"))
    elif not caller or not caller["blocks"]:
        chain.append((UNKNOWN, "the caller was not partitioned"))
    elif failure and int(failure.split()[2]) == want[0]:
        chain.append((UNKNOWN, "recovery stopped while publishing the caller's calls"))
    else:
        chain.append((NO, "absent from the partitioned caller"))

    broken = ""
    for index in range(1, len(chain)):
        before = [state for state, _ in chain[:index] if state != YES]
        if before and chain[index][0] == YES:
            # Publication follows settlement in one attempt. The streams contradict themselves.
            broken = f"{STAGES[index]} holds at {site:#x} without every earlier stage"
        if NO in before and chain[index][0] != NO:
            chain[index] = (NO, "an earlier stage failed")

    if chain[-1][0] != YES or broken:
        state = NO if chain[-1][0] == NO else UNKNOWN
        return chain + [(state, "no settled published call to read it from")] * 2, broken
    if call["present"] and call["blocks"]:
        body = (YES, f"{call['blocks']} blocks" + ("" if call["returns"] else ", not known to return"))
    elif call["present"]:
        body = (NO, "present with an empty body")
    else:
        body = (NO, "absent from the published group")
    if call["how"] == "none":
        resume = (NO, "the call ends its block")
    elif call["how"] not in ("step", "block") or call["next"] != call["continuation"]:
        resume = (NO, f"recorded {call['continuation']:#x}, graph {call['how']} {call['next']:#x}")
    elif continuation not in (None, call["next"]):
        resume = (NO, f"the graph continues at {call['next']:#x}, not {continuation:#x}")
    else:
        resume = (YES, f"{call['next']:#x}, the next {call['how']}")
    return chain + [body, resume], broken


def cell_refusal(view, failure, diag):
    """Why the first refusal still concerns a writable-cell call, or nothing."""
    if not failure:
        return ""
    if b"writable pointer cell" in diag or b"guarded initial target" in diag:
        return "its diagnostic is a writable-cell proof"
    site = int(failure.split()[4])
    rows = [row for attempt in view["attempts"] for row in attempt["rows"]]
    if any(kind == "@lost" and int(rest.split(" ")[0]) == site for kind, rest in rows):
        return f"it is at {site:#x}, a call that an attempt admitted and then lost"
    if any(kind == "@admit" and int(rest.split(" ")[1]) == site for kind, rest in rows):
        return f"it is at {site:#x}, an admitted writable-cell call"
    return ""


def ledger(image, cell):
    """The public A2.REC.4 site ledger for one cell: {site: (function, producer, target)}."""
    rows = [line.split("\t") for line in (ROOT / SITES).read_text().splitlines()]
    found = {}
    for row in (dict(zip(rows[0], row)) for row in rows[1:]):
        if row["image"] == image and row["field"] == hex(cell):
            found[int(row["rva"], 16)] = (row["function"], int(row["producers"], 16), int(row["target"], 16))
    return found


def described(names, found):
    return [f"{stage} {state}" + (f" ({detail})" if detail else "") for stage, (state, detail) in zip(names, found)]


def judge(result, cell, edge=None, known=None):
    """What the head did with one cell and with one edge of it, from the streams alone.

    `edge` is caller, producer, site, target and the expected continuation, or None for the
    counts alone. `known` is a public ledger of the cell's sites. The site criterion and the
    path through the call are separate verdicts. Neither assesses execution readiness.
    The criterion is undetermined when recovery stopped before a stage could be observed.
    """
    raw, failure, group, diag = split(result, "head")
    view = trace(result)
    tried, last = view["attempts"], view["attempts"][-1]
    settle = [rest for kind, rest in last["rows"] if kind == "@settled"]
    ever = set().union(*(facts(attempt["rows"], "@admit", cell) for attempt in tried))
    admitted, staged, kept = (facts(last["rows"], kind, cell) for kind in ("@admit", "@staged", "@revalidated"))
    if not last["end"].startswith("valid"):
        kept = {}
    mapped = {site: call for site, call in view["cells"].items() if call["cell"] == cell}
    bodies = {site for site, call in mapped.items() if call["present"] and call["blocks"]}
    resumed = {site for site, call in mapped.items()
               if call["how"] in ("step", "block") and call["next"] == call["continuation"]}
    complete = {site for site in bodies & resumed & set(kept) if mapped[site]["returns"]}
    known_count = UNKNOWN if not settle else None
    kept_count = UNKNOWN if not settle or not last["end"] else len(kept)
    scope = f" of {len(known)} ledger sites" if known else ""
    lines = [
        "attempts: " + "; ".join(f"{a['mode']} {a['end'] or 'unfinished'}" for a in tried),
        f"cell {cell:#x}, distinct sites{scope}: admitted in any attempt {len(ever)}; in the final attempt "
        f"admitted {len(admitted)}, staged before the recheck {known_count or len(staged)}, "
        f"revalidated in a valid attempt {kept_count}",
        f"cell {cell:#x}, published group: in the caller's call map {len(mapped)}, with a recovered nonempty "
        f"target body {len(bodies)}, with a normal continuation {len(resumed)}, complete returning paths "
        f"{len(complete)}",
        f"basis {dict(Counter(basis for found in admitted.values() for *_, basis in found))}",
        f"settled {settle[0] if settle else 'never reached'}",
    ]
    problems = []
    if known is not None:
        seen = {site: found for source in (admitted, staged, kept) for site, found in source.items()}
        seen.update((site, {(call["caller"], call["producer"], call["target"], call["basis"])})
                    for site, call in mapped.items())
        outside = sorted((set(seen) | ever) - set(known))
        wrong = sorted(site for site, found in seen.items() if site in known and any(
            (producer, target) != known[site][1:] for _, producer, target, _ in found))
        lines.append(f"ledger: {len(outside)} sites outside it, {len(wrong)} with another producer or target")
        problems += [f"site {site:#x} is not in the ledger" for site in outside]
        problems += [f"site {site:#x} disagrees with the ledger" for site in wrong]
    walks = [rest.split(" ", 2) for kind, rest in last["rows"] if kind == "@walk"]
    counted = Counter((phase, re.sub(r"0x[0-9a-f]+", "N", outcome)) for phase, _, outcome in walks)
    lines += [f"old walk, {phase}: {count} × {outcome}" for (phase, outcome), count in sorted(counted.items())]
    lines += [f"first refusal: {failure.decode() or 'none'}",
              "diagnostic: " + (re.sub(r" \[[0-9a-f]+\]", "", diag.decode()).strip() or "none"),
              f"callbacks, group {digest(raw)} {digest(group)}"]
    refusal, unknown = cell_refusal(view, failure, diag), ""
    verdict = {"criterion": "NOT met", "path": "not established", "failure": bool(failure),
               "counts": (len(ever), len(admitted), len(staged), len(kept), len(mapped), len(bodies), len(resumed))}
    if edge is not None:
        caller, producer, site, target, continuation = edge
        lines += [f"old walk at {site:#x}, {phase}: {outcome}" for phase, where, outcome in walks if int(where) == site]
        found, broken = stages(view, cell, site, (caller, producer, target, GUARDED), continuation,
                               failure.decode())
        texts = described(STAGES, found)
        lines.append(f"edge {producer:#x} -> {site:#x} -> {target:#x} in {caller:#x}: " + "; ".join(texts))
        chain = [state for state, _ in found[:4]]
        if broken:
            problems.append("the streams contradict themselves: " + broken)
        elif NO in chain:
            problems.append("the edge is not settled and partitioned: "
                            + "; ".join(text for text, state in zip(texts, chain) if state == NO))
        elif UNKNOWN in chain:
            unknown = "; ".join(text for text, state in zip(texts, chain) if state == UNKNOWN)
        else:
            missing = [text for text, (state, _) in zip(texts[4:], found[4:]) if state != YES]
            if not missing and not view["cells"][site]["returns"]:
                missing = ["the target body is not known to return"]
            verdict["path"] = "partial: " + "; ".join(missing) if missing else "complete returning path"
        verdict["stages"] = found
    if refusal:
        problems.append("the first refusal is still a writable-cell refusal: " + refusal)
    if edge is not None and not problems:
        verdict["criterion"] = f"undetermined: {unknown}" if unknown else "met"
    verdict["problems"] = problems
    verdict["lines"] = [("head", line) for line in lines] + [("STOP", problem) for problem in problems]
    if edge is not None:
        verdict["lines"] += [("head", f"site criterion: {verdict['criterion']}"),
                             ("head", f"path through the call: {verdict['path']}")]
    verdict["lines"].append(("head", "recovery: " + ("stopped at the first refusal above" if failure else "completed")
                             + "; execution readiness is not assessed here"))
    return verdict


def head_report(name, result, cell, edge=None, known=None):
    verdict = judge(result, cell, edge, known)
    for kind, line in verdict["lines"]:
        print(f"{name}\t{kind}\t{line}")
    return verdict


def cost_row(data):
    """One scan-cost record: the outcome, eight counts, then scan ns, total ns and peak RSS."""
    require(data.endswith(b"\n") and data.count(b"\n") == 1, "a cost record is one line")
    fields = data[:-1].decode("ascii", "replace").split("\t")
    require(len(fields) == 12, f"a cost record has 12 fields, not {len(fields)}")
    require(re.fullmatch(r"recovered|[A-Z][A-Z0-9_]*", fields[0]), "a cost record starts with an outcome")
    require(all(re.fullmatch(r"0|[1-9][0-9]*", field) for field in fields[1:]), "cost fields are decimal counts")
    return fields


def cost(name, pe, checked):
    """The instrumented scan-cost driver, when $COST names one. Timing columns vary."""
    driver = os.environ.get("COST")
    if not driver:
        print(f"{name}\thead\tscan cost: not measured, COST is unset")
        return
    for mode in MODES:
        fixed = None
        for run in REPEATS:
            before = checked()
            try:
                (out, err, code), elapsed, peak = timed([driver, mode, pe],
                                                        WORK / "streams" / f"{name}-cost-{mode}-{run}", "head")
            finally:
                require(checked() == before, "input changed during observation")
            require(code == 0 and not err, "scan cost driver failed")
            fields = cost_row(out)
            require(fixed in (None, fields[:FIXED]), "scan counts changed between runs")
            fixed = fields[:FIXED]
            print(f"{name}\thead\tscan cost, {mode}: outcome {fields[0]}, guarded {fields[1]}, proved {fields[2]}, "
                  f"attempts {fields[3]}, scans {fields[4]}, reuses {fields[5]}, windows {fields[6]}, "
                  f"relocations {fields[7]}, windows per full scan {fields[8]}, scan {int(fields[9]) / 1e6:.2f} ms, "
                  f"recovery {int(fields[10]) / 1e6:.2f} ms, peak RSS {peak} bytes")


def fixtures(folder):
    """Synthetic images for every verdict: (name, PE path). Nothing here reads an application."""
    sys.path[:0] = [str(HERE), str(ROOT / "tests/integration")]
    from scan_cost import image
    import test_local_call as contract

    tools = [str(Path(os.environ["L"], name)) for name in ("llvm-mc", "lld-link", "llvm-dlltool")]
    contract.MC, contract.LINK, contract.DLLTOOL = tools

    class Builder(contract.LocalCall):
        def runTest(self):
            pass

    for name, options in SCAN_FIXTURES:
        yield name, image(folder, tools[:2], calls=3, cells=1, pad=4096, **options)
    Builder.setUpClass()
    try:
        for name, options in CALL_FIXTURES:
            pe = folder / (name.replace(" ", "-") + ".exe")
            pe.write_bytes(Builder().image(guarded=True, **options))
            yield name, pe
    finally:
        Builder.doClassCleanups()


def selftest():
    """Every observer and every verdict above, on images this script assembles."""
    folder = WORK / "selftest"
    folder.mkdir()
    for name, pe in fixtures(folder):
        data = pe.read_bytes()
        (folder / (name.replace(" ", "-") + ".pe")).write_bytes(data)
        result = observe(name, pe, lambda: digest(pe.read_bytes()) == digest(data))
        raw, failure, group, diag = split(result, "base")
        # The strict proof of the base refuses the first two images and admits the others.
        require(bool(failure) or name not in dict(SCAN_FIXTURES), "the base must refuse the fixture")
        print(f"{name}\tbase\tfirst refusal: {failure.decode() or 'none'}")
        view = trace(result)
        cell, site, (caller, producer, target, basis) = first_candidate(view)
        require(basis == GUARDED, "the fixtures admit guarded calls")
        call = view["cells"].get(site)
        edge = (caller, producer, site, target, call["continuation"] if call else None)
        verdict = head_report(name, result, cell, edge)
        got = (verdict["criterion"].split(":")[0], verdict["path"].split(":")[0], verdict["failure"],
               verdict["counts"])
        require(got == EXPECTED[name], f"{name}: verdict {got}")
        # The same streams cannot support another target or another continuation.
        wrong = judge(result, cell, (caller, producer, site, target + 1, None))
        require((wrong["criterion"], wrong["path"]) == ("NOT met", "not established"), "an absent edge must stop")
        print(f"{name}\thead\twith target {target + 1:#x} instead: site criterion NOT met, path not established")
        if call:
            wrong = judge(result, cell, edge[:4] + (edge[4] + 1,))
            require(wrong["path"].startswith("partial: "), "another continuation is not a complete path")
            print(f"{name}\thead\twith continuation {edge[4] + 1:#x} instead: {wrong['path']}")
        if name in dict(SCAN_FIXTURES):
            cost(name, pe, lambda: True)
    print("selftest passed")


def run():
    sys.path.insert(0, str(ROOT / "docs/research/application-workloads/a2-crt4"))
    from private_input import PINS, checked

    require(WORK.is_absolute() and Path(os.environ["Q"]).is_absolute(), "absolute paths required")
    for label in LABELS:
        require((WORK / label / "src" / PINS).read_bytes() == (ROOT / PINS).read_bytes(), "pins changed")
    # The public records are checked before any image is opened.
    sites = ledger("Debug", CELL)
    caller, _, site = (int(field) for field in PINNED["Debug"][2].split()[2:5])
    require(len(sites) == 37 and site == SITE and sites[SITE][1:] == (PRODUCER, TARGET),
            "the public ledger no longer describes the edge")
    summary = []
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
            # The pinned base refusal names the caller of the edge: function, block, instruction.
            print(f"{name}\thead\tcaller {caller:#x} is {sites[SITE][0]} in the public ledger")
            verdict = head_report(name, result, CELL, (caller, PRODUCER, SITE, TARGET, CONTINUATION), sites)
            cost(name, pe, lambda: checked(name)[1])
            summary.append(f"Debug site criterion {verdict['criterion']}; "
                           f"path through the call: {verdict['path']}; "
                           + ("first new refusal recorded" if verdict["failure"] else "no refusal"))
            continue
        same = all(result["head", tool] == result["base", tool] for tool in ("binding", "report"))
        view = trace(result)
        staged = sum(kind == "@staged" for kind, _ in view["attempts"][-1]["rows"])
        print(f"{name}\thead\t{'unchanged from the base' if same else 'CHANGED from the base'}, "
              f"{len(view['cells'])} cell calls in the call map and {staged} staged in the final attempt")
        print(f"{name}\thead\tfirst refusal: {split(result, 'head')[1].decode() or 'none'}")
        if not same:
            head_report(name, result, RELEASE_CELL)
        summary.append(f"Release {'unchanged from' if same else 'CHANGED from'} the #153 base")
    print("checkpoint: " + "; ".join(summary) + ". Record the evidence and go no further.")


def tree(root):
    """Every recorded stream of one scratch tree: {observation: {stream: bytes}}."""
    base = Path(root, "streams")
    found = {}
    for path in sorted(base.rglob("*")):
        if path.is_file():
            require(path.parent.parent == base, f"unexpected file {path.relative_to(base)}")
            found.setdefault(path.parent.name, {})[path.name] = path.read_bytes()
    return found


def records(streams):
    """Validate one tree alone. Returns the nine deterministic cost fields of each record."""
    require(streams, "no observations")
    repeats, fixed = {}, {}
    for name, files in streams.items():
        require(sorted(files) == ["exit", "stderr", "stdout"], f"{name}: expected stdout, stderr and exit")
        record = COST.fullmatch(name)
        if record:
            require(files["exit"] == b"0\n" and not files["stderr"], f"{name}: the cost driver failed")
            try:
                fixed[name] = cost_row(files["stdout"])[:FIXED]
            except ValueError as error:
                raise ValueError(f"{name}: {error}") from None
            repeats.setdefault(record["name"] + "-cost-" + record["mode"], {})[int(record["run"])] = fixed[name]
        else:
            ordinary = OBSERVER.fullmatch(name)
            require(ordinary, f"{name}: not an observation this script records")
            repeats.setdefault(name[:-2], {})[int(ordinary["run"])] = files
    for name, runs in repeats.items():
        cost_record = "-cost-" in name and COST.fullmatch(name + "-1")
        require(sorted(runs) == list(REPEATS if cost_record else (1, 2)), f"{name}: missing a repeat")
        require(all(run == runs[1] for run in runs.values()), f"{name}: its repeats disagree")
    images = {name[:name.index("-cost-")] for name in fixed}
    for image in images:
        require({f"{image}-cost-{mode}-{run}" for mode in MODES for run in REPEATS} <= set(fixed),
                f"{image}: missing a cost record")
    return fixed


def compare(first, second):
    """Two trees agree on everything deterministic. Only scan ns, total ns and peak RSS may vary."""
    fixed = [records(first), records(second)]
    require(sorted(first) == sorted(second), "the trees hold different observations")
    for name in sorted(first):
        if name in fixed[0]:
            require(first[name]["stderr"] == second[name]["stderr"] and first[name]["exit"] == second[name]["exit"],
                    f"{name}: the diagnostic or outcome differs")
            differing = [FIELDS[index] for index in range(FIXED) if fixed[0][name][index] != fixed[1][name][index]]
            require(not differing, f"{name}: the builds differ in {', '.join(differing)}")
        else:
            differing = [stream for stream in sorted(first[name]) if first[name][stream] != second[name][stream]]
            require(not differing, f"{name}: the builds differ in {', '.join(differing)}")
    return len(first) - len(fixed[0]), len(fixed[0])


def same(first, second):
    ordinary, costs = compare(tree(first), tree(second))
    print(f"{ordinary} ordinary observations identical in stdout, stderr and exit; {costs} cost records "
          f"agree on their {FIXED} deterministic fields, diagnostics and exits")


def main():
    command = sys.argv[1]
    if command == "same":
        same(*sys.argv[2:4])
        return
    require(WORK.is_absolute(), "absolute private scratch required in T")
    {"prepare": prepare, "sources": sources, "selftest": selftest, "run": run}[command]()


if __name__ == "__main__":
    main()
