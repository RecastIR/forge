"""Two real negative harness consumers and a synthetic command seam. No CMake, PE or workload."""
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, "tests/differential")
import native
from build_guard import reject_unowned
from invocation import Attempt, digest, producer, scope
from retirement_fixture import receipt
from retirement import validate_history
from negative_plan import Reader


def command(args, stdout, stderr, **kwargs):
    rows = native.current_commands.get()
    entry = Attempt.plan(args, None, rows).entry(None)
    entry["cleanup"] = receipt(0, 100 + len(rows), entry["invocation"])
    rows.append(entry)
    if entry["command"] == "configure":
        tree = Path(args[args.index("-B") + 1])
        (tree / "tests").mkdir()
        (tree / "tests/native-inputs-Debug.txt").touch()
    else:
        assert entry["command"] == "build"
        variant = args[-1].split("-")[-1]
        folder = Path(args[2]).parent / "harness/decimal_pairs" / variant / "native"
        (folder / "tests").mkdir(parents=True, exist_ok=True)
        for file in ("lifted.o", "objects.ready", "optimized.ll"):
            (folder / "tests" / file).touch()
        (folder / "bin").mkdir(exist_ok=True)
        (folder / "bin/differential_decimal_pairs").touch(mode=0o700)
    return 0


result = {}
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    evidence = root / "negative-tests"
    stage = producer("negative", evidence, root / "forge")
    reader = Reader(stage)
    reader.test = "changed_return"
    with native.invocation(root), native.scratch(root) as temp, patch.object(native, "command_status", command):
        scratch = Path(temp)
        projects = native.HarnessProjects(scratch / "projects", evidence / "cmake-workers")
        records = []
        for test, name in (("test_changed_return", "arithmetic/add_i64"),
                           ("test_weighted_repeatability", "arithmetic/weighted_pair_i64")):
            folder = evidence / name
            folder.mkdir(parents=True)
            ir = folder / "test.ll"
            ir.write_bytes(b"synthetic " + name.encode())
            with native.commands() as rows, scope(producer=stage, test=test, config="debug", fixture=name):
                for v in ("baseline", "o2"):
                    (folder / v).mkdir()
                    exe, _ = projects.build(ir, "decimal_pairs", folder / v, "debug", v)
                    assert exe.is_file()
            record = dict(commands=rows, commands_sha256=digest(rows))
            reader.rows = list(validate_history(record, stage, test=test))
            result[test] = [entry["command"] for entry in rows]
            for v in ("baseline", "o2"):
                reader.build(folder, name, "debug", v, "decimal_pairs")
            assert not reader.rows
            records.extend(rows)
        assert len(reader.graphs) == 1 and len(records) == 5
        assert all(r["invocation"]["inputs"]["configuration"] == digest(records[0]) for r in records[1:])
        assert reader.scratch == scratch
        for label in ("missing", "foreign"):
            altered = Reader(stage)
            altered.test = reader.test
            altered.rows = list(rows)
            if label == "foreign":
                altered.graphs = {tree: (config, "0"*64) for tree, (config, _) in reader.graphs.items()}
            try:
                altered.build(folder, name, "debug", "baseline", "decimal_pairs")
            except ValueError as error:
                assert "missing or foreign configuration authority" in str(error)
                result[label] = str(error)
            else:
                raise AssertionError("admitted " + label)
    assert not scratch.exists()
    reject_unowned(root)
print(json.dumps(result, indent=2))
