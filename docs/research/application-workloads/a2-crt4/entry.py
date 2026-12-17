"""Compare original PE entry observations. Run only the host observers in private scratch."""

from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import tempfile
import time

from private_input import Layout, PINS, ROOT, checked, inspect, require

WORK = Path(os.environ["T"])
LABELS = ("base", "head")
SITES = {0xd681: 0xd630, **dict.fromkeys((0xdb59, 0xdbba, 0xdc6c, 0xdcad), 0xd9d0)}
KEY = ("msvcrt.dll", "strchr")


def observe(label, image, tool, folder):
    work = WORK / label
    folder.mkdir()
    path, before, _ = checked(image)
    try:
        start = time.monotonic()
        child = subprocess.run([work / "out" / tool, path, "0x140000000"], cwd=folder,
                               env=dict(os.environ, TMPDIR=str(work / "tmp")),
                               stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        elapsed = time.monotonic() - start
    finally:
        require(checked(image)[1] == before, "input changed during observation")
    (folder / "stdout").write_bytes(child.stdout)
    (folder / "stderr").write_bytes(child.stderr)
    require(child.returncode == 1, (label, image, tool, child.returncode))
    return (child.stdout, child.stderr), elapsed


def replay(label, image, root):
    streams = {}
    total = 0
    peak = 0
    for tool in ("binding", "report", "trace"):
        for run in (1, 2):
            name = f"{label}-{image}-{tool}-{run}"
            stream, elapsed = observe(label, image, tool, root / name)
            require(streams.setdefault(tool, stream) == stream, f"{name} changed")
            total += elapsed
            peak = max(peak, elapsed)
    raw, diag = streams["binding"]
    report, err = streams["report"]
    other, log = streams["trace"]
    clean = b"".join(line for line in log.splitlines(keepends=True) if not line.startswith(b"@"))
    require(diag == err == clean and report == other and report.startswith(raw), "observers disagree")
    require(diag.startswith(b"LIFT_UNSUPPORTED_CONTROL_FLOW "), "unexpected refusal")
    failure, group = report[len(raw):].split(b"\n", 1)
    print(label, image, f"6 runs {total:.4f}s, longest {peak:.4f}s")
    print(failure.decode(), re.sub(r" \[[0-9a-f]+\]", "", diag.decode()).strip())
    print("callbacks, group", sha256(raw).hexdigest(), sha256(group).hexdigest())
    return (raw, failure, group, diag), log


def catalogue(src):
    # Resolve the two pinned source layouts. Only the DLL spelling is normalized.
    text = (src / "runtime/include/forge/service_signature.h").read_text()
    defs = dict(re.findall(r"inline constexpr auto (\w+)\s*=\s*([^;]+);", text))
    active, = re.findall(r"inline constexpr ServiceBinding services\[\] = \{([^}]+)\};", text)
    functions = []
    for ref in filter(None, map(str.strip, active.split(","))):
        pair, = re.findall(r'"([^"]+\.dll)"\s*,\s*"([^"]+)"', defs[ref])
        functions.append(pair)
    code = (src / "compiler/src/lift/executable.cpp").read_text()
    cells, = re.findall(r"cells\[\]\s*=\s*\{(.+?)\};", code, re.S)
    data = {("msvcrt.dll", name) for name in re.findall(r'\{"(\w+)",\s*FORGE_RT_CRT_\w+\}', cells)}
    require(len(set(functions)) == len(functions) and len(data) == 5 and data.isdisjoint(functions),
            "catalogue collisions")
    return functions, data


def slots(image, expected):
    rel = Path("docs/research/application-workloads/a2-rec2b/evidence")
    file = f"candidate/{image}.jsonl"
    receipt = (ROOT / rel / file).read_bytes()
    for label in LABELS:
        src = WORK / label / "src"
        require((src / PINS).read_bytes() == (ROOT / PINS).read_bytes(), "pins changed")
        require((src / rel / file).read_bytes() == receipt and sha256(receipt).hexdigest() +
                "  " + file in (src / rel / "SHA256SUMS").read_text().splitlines(), "receipt changed")
    dirs = json.loads(receipt.splitlines()[0])["context"]["load_imports"]
    layout = Layout(checked(image)[2])
    hdr = inspect(image, "readobj", "--file-headers", "--coff-imports")
    require("IMAGE_FILE_MACHINE_AMD64" in hdr and layout.directory(13) == (0, 0), "architecture/delay")
    for key, value in (("ImageBase", 0x140000000), ("AddressOfEntryPoint", 0x14d0)):
        require(int(re.search(r"^\s*" + key + r": (\S+)$", hdr, re.M)[1], 0) == value, key)
    found = {}
    for desc, block in zip(dirs, re.findall(r"^Import \{([^}]+)\}", hdr, re.M), strict=True):
        require(not desc["bound"] and not desc["delayed"] and
                re.search(r"Name: (\S+)", block)[1] == desc["dll"], "eager imports")
        start = int(re.search(r"ImportAddressTableRVA: (\S+)", block)[1], 0)
        names = re.findall(r"Symbol: (\S+) \(\d+\)", block)
        for i, (sym, name) in enumerate(zip(desc["symbols"], names, strict=True)):
            slot = start + 8 * i
            require(slot not in found and slot == int(sym["iat_slot_rva"], 0) and
                    sym["name"] == name and not name.startswith("#"), "slot identity")
            found[slot] = desc["dll"].lower(), name
    require(len(found) == len(layout.imported_slots()) == 74 and
            found == {v: k for k, v in layout.imported_slots().items()}, "import map")
    (old, data), (new, other) = (catalogue(WORK / label / "src") for label in LABELS)
    require(len(old) == 48 and new == old + [KEY] and other == data, "service/data drift")
    for functions, count in ((old, 35), (new, 36)):
        totals = Counter("service" if k in functions else "data" if k in data else "missing"
                         for k in found.values())
        require(totals == dict(service=count, data=5, missing=69-count), totals)
    delta = [s for s, k in found.items() if k in new and k not in old]
    require(delta == [expected], delta)
    print(image, "40 -> 41 / 74, sole change", hex(expected), *found[expected])


def publication(sample, debug):
    raw, failure, group, diag = sample
    events = [line.split() for line in raw.splitlines()]
    header, *calls = group.splitlines()
    site = 0x3c88 if debug else 0x17901
    expected = b"15230 15478 15496" if debug else b"95232 96491 96513"
    require(failure == b"failure lifting " + expected + b" CALL64r 0 0", "first refusal")
    require(header == (b"group 5328 5" if debug else b"group 5328 18"), "published functions")
    require(len(events) == (48 if debug else 4) and
            Counter(c.split()[0] for c in calls) == {b"guest": 15 if debug else 16, b"resolved": 17},
            "observer counts")
    require(b"strchr" not in raw + group and all(int(e[1]) != site for e in events) and
            all(int(c.split()[3]) != site for c in calls), "unexpected published call")
    if debug:
        reason = (b"cannot prove writable pointer cell 0x1c1e0 from load 0x3c81: "
                  b"unproved returning call effects at 0x42a3")
        require(diag.rstrip().endswith(reason), "Debug reason")
        require(all(int(c.split()[3]) != 0x1aa57 for c in calls) and
                all(int(c.split()[6]) != 0x1aa50 for c in calls if c.startswith(b"guest ")), "nested edge")
        require(b"resolved 110584 15230 15453 168904 msvcrt.dll atoi forge_rt_msvcrt_atoi ReadOnlyInputsExceptErrno"
                in calls, "missing atoi")
    else:
        require(b"expected a same-block RIP-relative LEA" in diag, "Release reason")
        require(b"95232 95453 152496 msvcrt.dll _stricmp forge_rt_msvcrt_stricmp ReadOnlyInputsExceptErrno"
                in raw and all(int(c.split()[3]) != 0x174dd for c in calls), "staged _stricmp")


def snapshots(log, debug):
    chunks = re.findall(r"^@snapshot (\w+) (\d+) 0 0\n(.*?)^@end \1$", log.decode(), re.M | re.S)
    expected = {"attempt": 24, "staged": 188} if debug else {"staged": 71}
    require(len(chunks) == len(expected), "snapshot count")
    for name, count, text in chunks:
        rows = text.splitlines()
        require(int(count) == expected[name] == sum(r.startswith("@body ") for r in rows), name)
        require(len(set(rows)) == len(rows), "duplicate snapshot rows")
        yield name, set(rows)


def consume(rows, expected):
    require(expected in rows, f"missing snapshot change: {expected}")
    rows.remove(expected)


def changes(before, after, debug, slot):
    sites = SITES if debug else {pc - 0x3d90: fn - 0x3d90 for pc, fn in SITES.items()}
    thunk = 0x1b0c0 if debug else 0x17330
    for (name, old), (phase, new) in zip(snapshots(before, debug), snapshots(after, debug), strict=True):
        require(name == phase, "snapshot phase")
        totals = Counter(r.split()[0] for r in new)
        counts = (totals["@step"], totals["@bound"], totals["@failed"])
        expected = {"attempt": (1303, 37, 11), "staged": (12306, 233, 114) if debug else (3710, 66, 28)}
        require(counts == expected[phase], "candidate steps, resolutions and errors")
        print(phase, totals)
        if debug:
            steps = {int(parts[2]): parts[-2:] for r in new
                     if (parts := r.split())[0] == "@step"}
            for pc in (0xd703, 0xd70f, 0xd878, 0xdc20):
                require(steps[pc] == ["1", "0"], f"lost unknown effect at {pc:x}")
            require(steps[0x3c88] == steps[0x42a3] == ["0", "0"], "unexpected return input")
            for pc in (0x3c8a, 0x1aa57):
                require((pc in steps) == (phase == "staged"), f"unexpected discovery at {pc:x}")
            if phase == "staged":
                require(steps[0x1aa57] == steps[0xd5fd] == ["1", "0"], "stream effects")
                for pc, symbol in ((0xd5e5, "fprintf"), (0xd614, "fputc")):
                    require(any(r.startswith(f"@failed {0xd5a0} {pc} ") and
                                f"unsupported import msvcrt.dll!{symbol} " in r for r in new), symbol)
            for pc, reason in ((0xd66f, "proved"), (0xe041, "store outside proven stack interval"),
                               (0xd84b, "unknown store destination"), (0xd85e, "unknown store destination")):
                require(f"@frame {pc} {reason}" in new, hex(pc))
        removed, added = old - new, new - old
        for pc, caller in sites.items():
            stem = f"{caller} {pc}"
            step = f"@step {stem} CALL64pcrel32 {pc+5} {thunk} "
            consume(removed, step + "0 0")
            consume(added, step + "1 0")
            error, = (r for r in removed if r.startswith(f"@failed {stem} LIFT_UNSUPPORTED_CONTROL_FLOW "))
            require(error.endswith(f"unsupported import msvcrt.dll!strchr at IAT slot {slot:#x}"), error)
            removed.remove(error)
            consume(added, f"@bound {stem} {thunk} {slot} msvcrt.dll strchr forge_rt_msvcrt_strchr 1")
        for caller in set(sites.values()):
            body, = (r for r in removed if r.startswith(f"@body {caller} "))
            require(body.endswith(" 1 1"), body)
            removed.remove(body)
            consume(added, body[:-1] + "0")
        require(not removed and not added, "other changes in staged steps, bindings or failures")
        require(sum(" msvcrt.dll strchr " in r for r in new) == 5, "staged site count")


def main():
    require(WORK.is_absolute(), "absolute private scratch required")
    root = Path(tempfile.mkdtemp(dir=WORK, prefix="crt4-entry-"))
    print(root.name)
    for image, slot in (("Debug", 0x29490), ("Release", 0x25490)):
        slots(image, slot)
        base, head = (replay(label, image, root) for label in LABELS)
        require(base[0] == head[0], "callbacks, diagnostic or published edges changed")
        publication(head[0], image == "Debug")
        changes(base[1], head[1], image == "Debug", slot)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(f"Children including LLVM inspection: {usage.ru_utime+usage.ru_stime:.4f}s CPU, "
          f"{usage.ru_maxrss} peak RSS (Darwin bytes)")


if __name__ == "__main__":
    main()
