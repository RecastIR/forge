"""Run from the unmodified reviewed Q2 checkout. No real child processes."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, "tests/differential")
import native
import retirement as reader
from retirement_fixture import receipt
from build_guard import reject_publication, reject_unowned

head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
assert head == "87512e6b51cfef37b411faffb41148d443f8e1ff"
report = dict(head=head)
with tempfile.TemporaryDirectory() as tmp:
    build = Path(tmp).resolve()
    root = build / "differential"
    sibling = build / "tmp"
    sibling.mkdir()
    ir = sibling / "input.ll"
    ir.write_bytes(b"synthetic")
    work = root / "negative-tests"
    def interrupt(project, source, harness, slot, *args, **kwargs):
        global product
        product = slot / "native/tests/lifted.o"
        product.parent.mkdir(parents=True)
        product.write_bytes(b"partial")
        native.current_stop.get().refuse()
        raise ValueError("unconfirmed retirement")
    with native.invocation(root), native.scratch(sibling) as scratch, patch.object(native.SuiteBuild, "build", interrupt):
        work.mkdir()
        try:
            native.HarnessProjects(Path(scratch)).build(ir, "workspace", work, "debug", "baseline")
        except ValueError as error:
            assert str(error) == "unconfirmed retirement"
    assert product.read_bytes() == b"partial" and (root / ".ctest-unsettled").exists()
    report["F1"] = dict(preserved=True)
    for check in (reject_unowned, reject_publication):
        for key, path in (("reserved", work), ("scratch", scratch), ("product", product)):
            try:
                check(path)
                result = "admitted"
            except ValueError as error:
                result = str(error).replace(str(build), "BUILD")
            report["F1"][check.__name__ + "/" + key] = result
            assert (result == "admitted") == (key != "reserved")

def case(name, run, start):
    rows = [dict(command=role, cleanup=receipt(pid=i + start)) for i, role in enumerate(
        ("inspect", "analyze", "lift", "configure", "build", "execute", "build", "execute"))]
    return dict(schema_version=3, fixture_id=name, build_config="debug", run_id=run, status="passed",
                variants={}, commands=rows)

def finalize(record):
    rows = record["commands"]
    record.update(commands_sha256=reader.command_digest(rows))
    for variant, pos in zip(("baseline", "o2"), [i for i, row in enumerate(rows) if row["command"] == "execute"], strict=True):
        record["variants"][variant] = dict(native_exit_code=0, cleanup=rows[pos]["cleanup"])
    reader.validate_case(record)
    return record

a, b, old = map(finalize, (case("unit/a", "fresh", 10), case("unit/b", "fresh", 30), case("unit/a", "earlier", 50)))
report["F2"] = {}
for key, dest, source in (("case", 4, b["commands"][4]), ("variant", 7, b["commands"][5]),
                          ("run", 2, old["commands"][2]), ("argv", 0, None),
                          ("relabeled", 1, b["commands"][4]), ("history", None, old["commands"]),
                          ("omitted_configuration", 3, None)):
    r = deepcopy(a)
    if dest is None:
        r["commands"] = source
    elif key == "argv":
        r["commands"][dest]["cleanup"]["retirement"]["events"][0][2][1] = "f"*64
    elif key == "omitted_configuration":
        r["commands"].pop(dest)
    elif key == "variant":
        r["commands"][5], r["commands"][7] = r["commands"][7], r["commands"][5]
    else:
        r["commands"][dest]["cleanup"] = source["cleanup"]
    finalize(r)
    report["F2"][key] = dict(result="admitted", recomputed=r["commands_sha256"])
print(json.dumps(report, indent=2))
