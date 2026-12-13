"""Run the original controls with a distinct missing symbol in just three synthetic imports."""
from contextlib import chdir
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

OLD = Path(__file__).resolve().parent.parent / "a2-rec2b"
controls = runpy.run_path(str(OLD / "controls/run.py"))
require = controls["require"]
run = controls["run"]
MISSING = "_stricmX"


def successor(build, config, forge, contract, prior):
    pe = controls["assemble"](config, prior["case"])
    data = pe.read_bytes()
    require(sha256(data).hexdigest() == prior["sha256"] and data.count(b"_stricmp\0") == 1, prior["case"])
    data = data.replace(b"_stricmp\0", MISSING.encode() + b"\0")
    pe.write_bytes(data)
    slot = controls["Layout"](data).imported_slots()["msvcrt.dll", MISSING]
    output = Path("product")
    output.write_bytes(b"unchanged")
    result = run(forge, "lift", pe, "--executable", "--output", output, "--diagnostics-format", "json", check=False)
    diag = json.loads(result.stderr)
    ctx = diag["context"]
    require(result.returncode == 1 and not result.stdout and output.read_bytes() == b"unchanged" and
            diag["code"] == prior["current"] and diag["message"] == prior["reason"].replace("_stricmp", MISSING)
            and ctx["instruction_rva"] == prior["site"] and not ctx["recovery_complete"], diag)
    if prior["gate"] == "binding":
        require((ctx["import_dll"], ctx["import_symbol"], ctx["iat_slot_rva"]) ==
                ("msvcrt.dll", MISSING, hex(slot)), diag)

    for base in ("0x140000000", "0x143210000"):
        trace = run(build / "import_trace", pe, base, check=False)
        ir = run(contract, "--guest-base", base, pe, check=False)
        require(trace.returncode == ir.returncode == 1 and not ir.stdout and
                diag["message"] in trace.stderr and diag["message"] in ir.stderr and
                trace.stdout.splitlines() == [line.replace("_stricmp", MISSING) for line in prior["probe"]],
                (base, trace, ir))
    return dict(case=prior["case"], original=prior["sha256"], successor=sha256(data).hexdigest(),
                symbol=MISSING, slot=hex(slot), refusal=diag["message"], trace=trace.stdout.splitlines())


def main(build):
    config, drivers, link = controls["tools"](build)
    historical = (OLD / "evidence/controls.json").read_bytes()
    original = json.loads(historical)
    changed = []
    with TemporaryDirectory() as scratch, chdir(scratch):
        controls["libraries"](config)
        for row, (mode, gate, future) in zip(original, controls["CASES"], strict=True):
            require(mode == row["case"], mode)
            if "missing_binding" in mode:
                changed.append(successor(build, config, *drivers[:2], row))
            else:
                require(controls["check_case"](build, config, drivers, link, mode, gate, future) == row, mode)
    require(len(original) == 31 and len(changed) == 3, "control count")
    return dict(historical_sha256=sha256(historical).hexdigest(), unchanged=28, successors=changed)


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1]).resolve()), indent=2))
