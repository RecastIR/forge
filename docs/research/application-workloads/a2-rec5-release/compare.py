"""Check private observer receipts offline and emit only counts, RVAs, costs and hashes."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import struct
import sys

from events import calls, require, rows, settled

HERE = Path(__file__).resolve().parent
AUDIT = HERE.parent / "a2-rec4-guard"
sys.path.insert(0, str(AUDIT))
from switches import BASES, BYTE, MEMORY, OPTION, START, SWITCHES, signed_entries
from application import FIRST, SAVE, SOURCE

REVISIONS = {
    "base": ("1269f9182dd6345993101a90b4e0402c195eb122", "e5802d5976ceaf2ecffd3c3b6d1fb522d489069d"),
    "head": ("d628e06b9d570751ed9340e0ee2153fd4b18a55c", "c811e0e06a697637a0e1c56e71fc6778eefbf9d8"),
}
SLOT = 0x253b0
TOOLS = ("binding", "report", "trace")
PROFILES = ("ordinary", "instrumented")
PIN = "3eb8645c604d237ea41fe2b674798933a2b6ad5c599e8ac3cf2df648601365ca"


def ledger():
    data = (AUDIT / "audit.txt").read_bytes()
    require(sha256(data).hexdigest() == "0123b9965cd21aef37bc3d5c789304acaaba12c64002df818a69e7d323e4542f",
            "offline ledger changed")
    records = re.findall(r"^(0x\w+) (0x\w+) +(\d+) +(\d+) +\d+ +\d+$", data.decode(), re.M)
    require(len(records) == 13, "incomplete offline ledger")
    return {int(pc, 16): (int(load, 16), int(n), int(edges)) for load, pc, n, edges in records}


def read(job, side, mode, base, identity, times):
    streams, diagnostics = [], []
    for tool in TOOLS:
        folder = job / f"{base:x}-{tool}"
        receipt = json.loads((folder / "result.json").read_bytes())
        require([receipt[k] for k in ("side", "mode", "base", "tool", "status", "digest")] ==
                [side, mode, base, tool, 1, PIN], "mismatched receipt")
        wall, rss = receipt["wall"], receipt["rss"]
        require(0 < wall < 30 and rss > 0 and receipt["identity"][2] == 483138, "limits or size")
        identity.add(tuple(receipt["identity"]))
        times.append(f"{side}\t{mode}\t{base:#x}\t{tool}\t{wall:.6f}\t{rss}")
        streams.append((folder / "stdout").read_bytes())
        diagnostics.append((folder / "stderr").read_bytes())
    require(len(set(diagnostics)) == 1, "diagnostics differ")
    return (*streams, diagnostics[0])


def switches(base, candidate, events, group, signed):
    # Include both the checked defaults and every ordered duplicate edge.
    guards = {OPTION: (0x17469, 0x17471), BYTE: (0x175bb, 0x175cb), MEMORY: (0x178cf, 0x178e2)}
    staged = rows(events, "table", START)
    require([r[1] for r in staged] == (list(SWITCHES) if candidate else [OPTION]), "switch order")
    tables = [tuple(map(int, line[1:])) for line in group
              if line[0] == "switch" and int(line[1]) == START]
    require(tables == (staged if candidate else []), "partition changed the ordered edges")
    require(rows(events, "guards", START) == ([(START, 3)] if candidate else []), "final guards")
    require(rows(events, "partition", START) == ([(START, 131)] if candidate else []), "partition")
    result = []
    for _, jump, compare, guard, load, table, default, *targets in staged:
        spec = SWITCHES[jump]
        require((compare, guard, load, table, default) ==
                (spec.compare, *guards[jump], spec.table, spec.default), "guard roles")
        require((len(targets), len(set(targets))) == (spec.count, spec.distinct), "case counts")
        words, addresses = bytearray(), bytearray()
        for dest, (word, expected) in zip(targets, signed[jump], strict=True):
            require(dest == expected and base + table + word == base + dest, "ordered entry")
            words.extend(struct.pack("<i", dest - table))
            addresses.extend(struct.pack("<Q", base + dest))
        status = "checked+partitioned" if candidate else "staged"
        result.append(f"{jump:#x} {len(targets)}/{len(set(targets))} {status} "
                      f"rel32 {sha256(words).hexdigest()} VA {sha256(addresses).hexdigest()}")
    return result


def saved(events, audit, published):
    sites = list(audit)
    frames = calls(events, START, sites, SLOT)
    require(rows(events, "reload") == [(pc, audit[pc][0], 56) for pc in sites] * 2, "reload")
    require(rows(events, "source") == [(pc, SOURCE, SLOT) for pc in sites] * 2, "source")
    require(rows(events, "cross") == [(pc, previous) for i, pc in enumerate(sites)
                                     for previous in reversed([FIRST, *sites[:i]])] * 2,
            "own, missing or future effect")
    require(rows(events, "walk") == [(pc, n, edges, SLOT, -96)
                                     for pc, (_, n, edges) in audit.items()] * 2, "offline costs")
    require(all(store == SAVE and floor == -160 for pc, store, n, e, rsp, floor, d in frames),
            "save or storage floor")
    require(not rows(events, "refusal") and not rows(events, "no-frame"), "extra failed query")
    # All three batches of predecessor edges precede the first final proof.
    stages = [(tag, row[1]) for tag, row in events if row[0] == START and tag in
              ("table", "bound", "recheck", "final", "guards", "partition")]
    require(stages == [("table", OPTION), ("bound", FIRST), *(("bound", pc) for pc in sites),
                       ("table", BYTE), ("table", MEMORY),
                       *((tag, pc) for pc in sites for tag in ("recheck", "final")),
                       ("guards", 3), ("partition", 131)], "event order")
    result = ["reload   call     bound final published states/edges each   frame initial -> final"]
    for i, (pc, (load, n, edges)) in enumerate(audit.items()):
        first, last = frames[i], frames[i + len(sites)]
        result.append(f"{load:#x}  {pc:#x}  yes   yes   {('yes' if pc in published else 'no'):9}"
                      f" {n:2}/{edges:<2}                {first[2]:3}/{first[3]} -> {last[2]}/{last[3]}")
    return result


def compare(side, base, streams, signed):
    candidate = side == "head"
    raw, report, trace, diagnostic = streams
    audit = ledger()
    require(report.startswith(raw), "binding observer mismatch")
    passes, events = settled(trace, report)
    require(passes == 2, "unexpected retries")
    first, *group = [line.split() for line in report[len(raw):].decode().splitlines()]
    pc, block, opcode, slot = ((0x1749c, 0x17493, "CALL64m", 0x18170) if candidate else
                               (0x17901, 0x178eb, "CALL64r", 0))
    require(first == ["failure", "lifting", str(START), str(block), str(pc), opcode, str(slot), "0"]
            and diagnostic.startswith(f"LIFT_UNSUPPORTED_CONTROL_FLOW {pc:#x}: {opcode} ".encode())
            and (b"no complete validated IAT slot at 0x18170" if candidate else
                 b"unsupported register call") in diagnostic, "first diagnostic")
    require(group[0] == ["group", str(0x14d0), "18"] and
            [r[2:] for r in group if r[:2] == ["body", str(START)]] ==
            ([["131", "3"]] if candidate else [["0", "0"]]), "partial caller")
    expected = [FIRST, *audit] if candidate else [FIRST]
    bindings = [line.split() for line in raw.decode().splitlines() if line.startswith(f"{START} ")]
    require(bindings == [[str(START), str(site), str(SLOT), "msvcrt.dll", "_stricmp",
                          "forge_rt_msvcrt_stricmp", "ReadOnlyInputsExceptErrno"] for site in expected],
            "ordinary bindings")
    caller = [int(r[3]) for r in group if
              (r[0] == "resolved" and int(r[2]) == START) or (r[0] == "guest" and int(r[1]) == START)]
    published = set(caller).intersection(audit)
    require(caller == ([0x17435, 0x17458, 0x17484] if candidate else []) and not published,
            "changed publication boundary")
    legacy = b"".join(line for line in report.splitlines(keepends=True)
                      if line.startswith((b"group ", b"resolved ", b"guest ")))
    if not candidate:
        require(sha256(raw).hexdigest() == "0d3ed257a4a90385e57e11338b733fbb930e6c323c40ed2dfd07a1c9f2e162f5"
                and sha256(legacy).hexdigest() == "1cc3fc86700ab0981674df1e626d86b713154eed09573de08825283070c40768"
                and not rows(events, "final"), "prior baseline disagrees")
    label = "candidate" if candidate else "#152"
    out = [f"{label} at {base:#x} settled pass {passes} of {passes} caller {START:#x}",
           f"bindings {sha256(raw).hexdigest()} group projection {sha256(legacy).hexdigest()}",
           f"first refusal {pc:#x} {opcode} block {block:#x} slot {slot:#x}",
           *switches(base, candidate, events, group, signed)]
    if candidate:
        out.extend(saved(events, audit, published))
    out.append(f"saved bound {len(bindings) - 1} final {len(rows(events, 'final', START))} "
               f"published {len(published)}/13")
    return "\n".join(out)


def controls(streams, signed):
    """Only in-memory copies of captured logs. No image or observer required."""
    raw, report, trace, diag = streams
    pre, marker, tail = trace.partition(b"@attempt 1\n")
    require(marker, "missing notifying pass")
    variants = {}
    for tag in (b"table", b"reload", b"source", b"cross", b"frame", b"walk", b"final",
                b"guards", b"partition"):
        match = next(line for line in tail.splitlines(keepends=True) if line.startswith(b"@" + tag + b" ")
                     and (tag not in (b"table", b"guards", b"partition") or
                          line.split()[1] == str(START).encode()))
        # Leave the identical proof on the quiet pass intact.
        variants[tag] = (raw, report, pre + marker + tail.replace(match, b"", 1), diag)
    final = next(line for line in tail.splitlines(keepends=True) if line.startswith(b"@final "))
    variants["duplicate"] = (raw, report, pre + marker + tail.replace(final, final * 2, 1), diag)
    variants["unsettled"] = (raw, report, trace.replace(b"@settled 1", b"@discard 1"), diag)
    variants["bound"] = (raw.replace(b"_stricmp", b"unknown"), report, trace, diag)
    variants["diagnostic"] = (raw, report, trace, diag.replace(b"0x18170", b"0x18178"))
    def pair(left, right):
        return f" {left} {right} ".encode()

    for name, old, new in (
            ("publication", pair(0x17484, 0x253c8), pair(0x17901, SLOT)),
            ("changed target", pair(0x17a16, 0x17a16), pair(0x17a16, 0x17a3d))):
        # Change report and trace together so agreement alone cannot catch this.
        require(old in report and old in trace, name)
        variants[name] = (raw, report.replace(old, new), trace.replace(old, new), diag)
    for name, altered in variants.items():
        try:
            compare("head", BASES[0], altered, signed)
        except ValueError:
            continue
        raise ValueError(f"accepted corrupt log: {name}")
    print(f"{len(variants)} corruptions refused", file=sys.stderr)


def main():
    root = Path(os.environ["O"])
    require(os.environ["H"] == REVISIONS["head"][0], "use the tested candidate")
    times = ["revision\tprofile\tbase\tobserver\twall_s\tpeak_rss_bytes"]
    identities = set()
    with (root / "tables.csv").open("rb") as stream:
        signed = signed_entries(stream)
    for side in ("base", "head"):
        reference = None
        for mode in PROFILES:
            job = root / f"{side}-{mode}"
            require(tuple((job / "revision").read_text().split()) == REVISIONS[side],
                    "compiler revision or tree")
            for base in BASES:
                streams = read(job, side, mode, base, identities, times)
                result = compare(side, base, streams, signed)
                if side == "head" and mode == PROFILES[0] and base == BASES[0]:
                    controls(streams, signed)
                require(reference is None or reference == streams, "base or profile disagreement")
                reference = streams
                if mode == PROFILES[0]:
                    print(result, end="\n\n" if (side, base) != ("head", BASES[-1]) else "\n")
    require(len(identities) == 1, "input changed between observers")
    (root / "times.tsv").write_text("\n".join(times) + "\n")


if __name__ == "__main__":
    main()
