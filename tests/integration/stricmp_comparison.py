"""Compare the managed adapter with the archived, independently decoded Windows rows."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
STAGE = ROOT / "docs/research/application-workloads/a2-crt1/stage1"
DRIVER = ROOT / "tests/fixtures/stricmp-observer.cpp"
sys.path.insert(0, str(STAGE))
import verify

GROUP = struct.Struct("<I")
INDEX = struct.Struct("<I")
STATE = struct.Struct("<Ii16s16s")
OUTCOME = struct.Struct("<IiQII")
FAULTS = {"inaccessible-left": 0x140001000, "inaccessible-right": 0x140003000,
          "unterminated-left": 0x140001000, "unterminated-right": 0x140003000}


def reference():
    sources = verify.producer()
    raw = verify.verified(STAGE / "windows.zip", verify.ARCHIVE)
    with ZipFile(BytesIO(raw)) as archive:
        env = json.loads(archive.read("output/environment.json"))
        seconds = verify.campaign(json.loads(archive.read("launch.json")), env, sources, len(raw))
        groups, corpus = verify.replay(archive, env)
        report = dict(run=verify.RUN, seconds=seconds, members=len(archive.namelist()),
                      **verify.assess(groups, corpus))
    verify.check(report == json.loads((STAGE / "result.json").read_bytes()), "Stage 1 replay")
    return groups, corpus


def state(row):
    return STATE.pack(row["last_error"], row["errno"], bytes.fromhex(row["left"]), bytes.fromhex(row["right"]))


def compare(groups, raw):
    stream = BytesIO(raw)
    totals = {}
    for number, group in enumerate(groups):
        name = group["group"]
        if name == "english-1252":
            continue
        verify.check(stream.read(GROUP.size) == GROUP.pack(number), name)
        for row in group["rows"]:
            label = name + "/" + row["case"]
            verify.check(stream.read(INDEX.size) == INDEX.pack(row["index"]), label + " index")
            verify.check(stream.read(STATE.size) == state(row["before"]), label + " before")
            if name in FAULTS:
                # Only the Windows process status exists. These are Forge-specific checks
                # for GUEST_FAULT, untouched I32, failing VA, READ and FAULT_UNMAPPED.
                expected = (9, -987, FAULTS[name], 1, 2)
                after = row["before"]
            else:
                after = row["after"]
                expected = (0, after["result"], 31, 32, 33)
            verify.check(stream.read(OUTCOME.size) == OUTCOME.pack(*expected), label + " outcome")
            verify.check(stream.read(STATE.size) == state(after), label + " after")
        totals[name] = len(group["rows"])
    verify.check(not stream.read(1), "trailing native observations")
    verify.check(sum(totals.values()) == 4124 and set(FAULTS) <= totals.keys(), "incomplete comparison")
    return totals


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def observe(directory, runtime, linker):
    groups, corpus = reference()
    header = directory / "corpus.h"
    header.write_bytes(corpus.header().encode())
    producer = json.loads((STAGE.parent / "evidence/producer.json").read_bytes())
    verify.check(digest(header) == producer["sha256"]["corpus.h"], "case identity")
    binary = directory / "stricmp"
    subprocess.run([*linker, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-I", ROOT / "runtime/include",
                    "-I", directory, DRIVER, runtime, "-o", binary], check=True, timeout=30)
    child = subprocess.run([binary], capture_output=True, check=True, timeout=45)
    verify.check(not child.stderr, child.stderr)
    totals = compare(groups, child.stdout)
    report = dict(schema="forge.stricmp.native.v1", run=verify.RUN, attempt=1, artifact=16679198058,
                  archive=verify.ARCHIVE, producer=verify.PROBE, corpus=digest(header),
                  verifier=digest(STAGE / "verify.py"), comparison=digest(__file__), driver=digest(DRIVER),
                  runtime=digest(runtime), binary=digest(binary), observations=sha256(child.stdout).hexdigest(),
                  groups=totals, exact_returns=sum(totals.values()) - len(FAULTS), checked_faults=len(FAULTS))
    print(json.dumps(report, sort_keys=True), flush=True)
    return groups, child.stdout
