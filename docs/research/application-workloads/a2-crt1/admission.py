"""Recheck the two frozen PE-entry refusals and observe the successful binding separately."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "a2-rec2b"
saved = runpy.run_path(str(OLD / "verify.py"))
tables = saved["previous"]
require = saved["require"]


def trace(tool, pe, bases, failure):
    runs = []
    for base in bases:
        result = subprocess.run([tool, pe, hex(base)], text=True, capture_output=True, timeout=30)
        require(result.returncode == 1 and result.stderr.strip() == failure["code"] + " " + failure["message"],
                (tool.name, result.stderr))
        runs.append(result.stdout)
    require(runs[0] == runs[1], "rebased trace differs")
    return runs[0].splitlines()


def inspect(build, images, config):
    tree = images / (config + "-1")
    pe = tree / "bin/qrencode.exe"
    base, header, end, targets = saved["prior"]["independent"](tree, config)
    bases = [base, base + 0x3210000]
    expected = [header + targets]
    debug = config == "Debug"
    if debug:
        extra, _, _, _ = tables["inspect_debug"](tree, base)
        expected.extend(extra)
    else:
        saved["release"](tree, base, header, end, targets)

    with TemporaryDirectory() as scratch:
        (Path(scratch) / "bin").symlink_to(tree / "bin", target_is_directory=True)
        output = Path(scratch) / "qr-native"
        cli = subprocess.run([build / "forge", "lift", "bin/qrencode.exe", "--executable", "--output", output.name,
                              "--diagnostics-format", "json", "--profile"], cwd=scratch, timeout=60, capture_output=True)
        require(cli.returncode == 1 and not cli.stdout and not output.exists(), "unexpected publication")
    raw, profile = cli.stderr.splitlines()
    failure = json.loads(raw)
    require(json.loads(profile)["counts"]["recovered_functions"] is None, "recovery completed")

    # Only the catalogue flag in the old partial diagnostic may change.
    old = (OLD / "evidence/candidate" / (config + ".jsonl")).read_bytes().splitlines()[0]
    baseline = json.loads(old)
    slot, = [s for d in baseline["context"]["load_imports"] if d["dll"].lower() == "msvcrt.dll"
             for s in d["symbols"] if s["name"] == "_stricmp"]
    require(slot["catalogued_service"] is False, "unexpected baseline")
    slot["catalogued_service"] = True
    require(failure == baseline, "review changed diagnostic")
    table_trace = tables["trace"](build / "qr_trace", pe, bases, failure, expected, debug)
    binding = trace(build / "binding_observer", pe, bases, failure)
    matches = []
    for line in binding:
        caller, site, address, dll, name, adapter, effect = line.split()
        if name == "_stricmp":
            require((hex(int(address)), dll, adapter, effect) ==
                    (slot["iat_slot_rva"], "msvcrt.dll", "forge_rt_msvcrt_stricmp", "ReadOnlyInputsExceptErrno"), line)
            matches.append([hex(int(caller)), hex(int(site))])

    events = trace(build / "import_trace", pe, bases, failure)
    if not debug:
        require(matches == [["0x17400", "0x174dd"]] and slot["iat_slot_rva"] == "0x253b0", matches)
        focused = [line for line in events if int(line.split()[1]) in (0x174dd, 0x17901)]
        require(focused == [f"walk {0x174dd} 2 256 candidate {0x253b0}",
                            f"walk {0x17901} 1 256 unproved 0"], focused)
    require(matches and not any("_stricmp" in event for event in events), "unresolved comparison")
    return dict(pe=sha256(pe.read_bytes()).hexdigest(), bases=list(map(hex, bases)),
                diagnostic_sha256=sha256(raw).hexdigest(), failure=failure["message"], tables=table_trace,
                slot=slot, bindings=matches, effect="ReadOnlyInputsExceptErrno",
                deferred=sum(event.startswith("deferred ") for event in events))


if __name__ == "__main__":
    build, images = (Path(p).resolve() for p in sys.argv[1:])
    print(json.dumps({c: inspect(build, images, c) for c in ("Release", "Debug")}, indent=2))
