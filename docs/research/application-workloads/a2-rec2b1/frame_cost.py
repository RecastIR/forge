"""Frame tracking attribution. Usage: frame_cost.py PRIVATE_PE_ROOT 'concurrent workload note'"""
import json
from pathlib import Path
import platform
import shlex
import sys
from tempfile import TemporaryDirectory

import measure
from measure import HERE, TESTS, check, digest
from omissions import CFG, DEV, compile_object, run


def main(private, load):
    check((platform.system(), platform.machine()) == ("Darwin", "arm64"), "requires macOS ARM64")
    pe = private / "Debug-1/bin/qrencode.exe"
    frozen = json.loads((TESTS / "differential/workloads/qrencode/images.json").read_text())["Debug"]
    check(dict(sha256=digest(pe), bytes=pe.stat().st_size) == frozen, "wrong Debug PE")
    trace = json.loads((HERE / "proof.json").read_text())["inputs"]["Debug"]
    check(trace["sha256"] == frozen["sha256"] and trace["candidate"]["saved"] == [],
          "the two controls must not depend on a saved proof")
    reason = json.loads((HERE.parent / "a2-crt1/native/admission.json").read_text())["Debug"]["failure"]
    original = CFG.read_text()
    anchor = "if (registerImports) {"
    check(original.count(anchor) == 1, "review frame setup")
    disabled = original.replace(anchor, "if (false && registerImports) {")
    base = 0x140000000
    record = dict(input=frozen, base=hex(base), load_note=load, columns=measure.COLUMNS,
                  warmups_per_side=1, pairs=10, first_pair=measure.SIDES, alternating=True,
                  observer_source=digest(measure.SOURCE), runner=digest(Path(__file__)),
                  revisions={})

    with TemporaryDirectory(dir=DEV.parent / "tmp") as directory:
        work = Path(directory)
        # Build the ordinary measurement driver once. Relink the very same object
        # with an explicit private CFG object before the archive on both sides.
        record["configured"], _ = measure.observer(DEV, work / "driver")
        target = DEV / "tests/CMakeFiles/executable_contract.dir"
        tools = {}
        for side, text in zip(measure.SIDES, [disabled, original], strict=True):
            source = work / "cfg.cpp"
            source.write_text(text)
            obj = compile_object(work, source)
            tools[side] = work / side
            link = shlex.split((target / "link.txt").read_text())
            link[link.index("-o") + 1] = tools[side]
            index = link.index("CMakeFiles/executable_contract.dir/unit/executable.cpp.o")
            link[index:index + 1] = [work / "driver.o", obj]
            run(DEV / "tests", *link, timeout=120)
            record["revisions"][side] = dict(frame_tracking=side == "candidate",
                                              cfg_sha256=digest(source), observer_sha256=digest(tools[side]))
        data = measure.paired(tools, pe, base, dict.fromkeys(measure.SIDES, reason))
        check(data["baseline"]["diagnostic"] == data["candidate"]["diagnostic"], "diagnostic drift")
        check(digest(pe) == frozen["sha256"] and CFG.read_text() == original and
              digest(DEV / "libforge_core.a") == record["configured"]["archive_sha256"], "input drift")
        record["recovery"] = data
    return record


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    print(json.dumps(main(Path(sys.argv[1]).resolve(), sys.argv[2]), indent=2))
