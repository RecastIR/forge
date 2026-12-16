"""Q5a.1. Derive the reviewed corrections only after all earlier commitments match."""
import ast
from collections import Counter
import json
from pathlib import PurePosixPath
import struct

import dispatch
from obligations import assigned, functions, logical
from origins import HERE, INT, check, encode, sha
import pilot_detail
import registration
import successor


def replace_product(work, descriptor, data):
    path = descriptor["path"]
    check(sha(work.artifacts[path]) == descriptor["sha256"], path)
    work.artifacts[path] = data
    return dict(descriptor, size=len(data), sha256=sha(data))


def driver_directory(row, driver):
    key, request = row["identity"], row["request"]
    lane, kind = key["lane"], key["kind"]
    directory = driver["inputs"]["properties"]["WORKING_DIRECTORY"]
    check(directory == driver["cwd"], lane)

    # Only saved_import.assemble passes cwd=work. stricmp_fixture uses
    # absolute paths and inherits the driver even for the same tools.
    if row["owner"] == dispatch.SAVED and kind in ("library", "assemble", "link-pe"):
        return "assembly", "/job/" + lane + "/work"
    if kind == "program" and request["inputs"].get("line") == 5004:
        return "deployment", str(PurePosixPath(request["argv"][0]).parent)
    if kind == "process-call" and request["argv"][:2] == ["git", "rev-parse"]:
        # memory_events.py passes cwd=ROOT. test_process.py uses git -C.
        return "source", "/source"
    return "inherited", directory


def windows_command(row, commands):
    key, request = row["identity"], row["request"]
    config = key["variant"]
    binary = request["argv"][0].removeprefix("C:/fixtures/")
    check(config in ("debug", "release") and binary in request["inputs"], row["id"])
    argv = ["C:/fixtures/" + config + "/" + binary, *request["argv"][1:]]
    life = row["expect"]["effects"]["lifecycle"]
    check(life["command"] == request["argv"] and config not in commands, row["id"])
    commands[config] = dict(life, command=argv)
    row["expect"] = dict(row["expect"], effects=dict(lifecycle=commands[config]))
    return argv


def windows_receipt(work, row, commands):
    item, = row["artifacts"]
    data = json.loads(work.artifacts[item["path"]])
    check(commands.keys() == data["configurations"].keys() == {"debug", "release"}, row["id"])
    for config, life in commands.items():
        record = data["configurations"][config]
        old = record["lifecycle"]
        check(old == dict(life, command=old["command"]) and
              life["command"][0].endswith("/" + row["identity"]["label"] + ".exe"), row["id"])
        record["lifecycle"] = life
    row["artifacts"] = [replace_product(work, item, encode(data) + b"\n")]
    commands.clear()


def directories(work):
    drivers = {r["identity"]["lane"]: r["request"] for r in work.rows.values() if r["identity"]["kind"] == "driver"}
    changed, rules = Counter(), Counter()
    saved = {}
    dispatch_ids = set()
    commands = {}
    for row in work.rows.values():
        key, request = row["identity"], row["request"]
        kind, lane = key["kind"], key["lane"]
        if key["label"] == "Native.test_saved_import_dispatch" or key["parent"] in dispatch_ids:
            dispatch_ids.add(row["id"])
        if kind == "reference-receipt":
            windows_receipt(work, row, commands)
        if "argv" not in request:
            continue
        argv = request["argv"]
        primary = lane.removesuffix("-calls")
        if primary in drivers:
            rule, cwd = driver_directory(row, drivers[primary])
            if kind == "driver":
                check(cwd == request["cwd"], lane)
                rule = "registered"
            if row["id"] in dispatch_ids:
                saved.setdefault(lane, Counter())[rule] += 1
            if kind.startswith("byte-"):
                # test_jump.py and GuestExecution use self.work / name.
                paths = {"edited.exe", "prior.ll", "byte.ll", "byte.o2.ll", "byte.o", "byte.o2.o",
                         "byte.exe", "byte.o2.exe"}
                argv = ["/job/" + lane + "/work/" + arg if arg in paths else arg for arg in argv]
        elif kind == "original-binding":
            rule, cwd = "comparison", "/source"
        elif kind == "native-reference":
            rule, cwd = "windows", "C:/source"
            argv = windows_command(row, commands)
        else:
            check(kind in ("pilot-command", "differential-call", "negative-call", "build-stage", "xcode-test"),
                  row["id"])
            rule, cwd = kind, request["cwd"]

        rules[rule] += 1
        if cwd != request["cwd"]:
            changed[lane] += 1
        if cwd != request["cwd"] or argv != request["argv"]:
            row["request"] = dict(request, cwd=cwd, argv=argv, argv_sha256=work.argv_digest(argv))

    check(not commands and len(saved) == (1 if work.name == "witness" else 3), "cwd coverage")
    for lane, counts in saved.items():
        check(counts == {"inherited": 284, "assembly": 32} and
              counts.total() == work.tallies[lane + "/dispatch"]["calls"], lane)
    return dict(rules=dict(rules), changed=dict(changed), saved=saved)


def destinations(node):
    """Read the pinned finite concatenation and repetition of integer lists."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        values = destinations(node.left) + destinations(node.right)
    elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        count = ast.literal_eval(node.right)
        check(type(count) is int and 0 < count <= 256, "jump repetition")
        values = destinations(node.left) * count
    else:
        values = ast.literal_eval(node)
        check(type(values) is list and all(type(v) is int for v in values), "jump offsets")
    check(0 < len(values) <= 256, "jump bound")
    return values


def table_bytes(folder):
    methods = dict(functions(folder / "jump" / INT / "test_jump.py", ["JumpTables"]))
    node = methods["JumpTables.test_byte_switch"]
    offsets = destinations(assigned(node.body, "destinations"))
    words = [successor.ROOT + offset - successor.TABLE for offset in offsets]
    check(len(words) == 256 and all(word < 0 for word in words), "jump table")
    return struct.pack("<256i", *words)


def jump_ir(base, table):
    text = "".join(chr(b) if 32 <= b < 127 and b not in b'"\\' else f"\\{b:02X}" for b in table)
    return (f'; simulated {base}\n@image_{successor.TABLE:x} = private constant [1024 x i8] c"{text}"\n').encode()


def jump_products(work, folder):
    table = table_bytes(folder)
    damaged = bytes(4) + table[4:]
    counts = Counter()
    for row in work.rows.values():
        key = row["identity"]
        kind = key["kind"]
        if kind == "byte-lift":
            row["expect"] = dict(row["expect"], stdout=jump_ir(key["label"], table).hex())
        elif kind == "byte-opt":
            base, state = key["label"].split("/")
            lift = work.rows[row["request"]["inputs"]["lift"]]
            check(bytes.fromhex(lift["expect"]["stdout"]) == jump_ir(base, table), row["id"])
            corrupt = row["request"]["inputs"]["slot_zero_overwritten"]
            check(state == ("corrupt" if corrupt else "clean"), row["id"])
            ir = jump_ir(base, damaged if corrupt else table)
            row["artifacts"] = [replace_product(work, item, data)
                                for item, data in zip(row["artifacts"], (ir, b"O2 " + ir), strict=True)]
        else:
            continue
        counts[kind] += 1
    check(counts == {"byte-lift": 4, "byte-opt": 8}, "jump products")
    return dict(clean=sha(table), corrupt=sha(damaged))


def close_commands(work):
    """The product can be ready before the enclosing command has retired."""
    closes = {}
    for preset in (("dev",) if work.name == "witness" else registration.PRESETS):
        direct = preset == "xcode-release"
        lane = preset + "/registration"
        start = lane + ("#1" if direct else "#0")
        row = work.rows[start]
        request = row["request"]
        check(request["argv"][0] == ("ctest" if direct else "make"), start)
        check(work.commands[lane].pop() == start, start)
        check(work.groups.pop((lane, row["identity"]["parent"])) == [start], start)
        check(bool(row["artifacts"]) != direct, start)

        # Keep the original build owner, registration and selection IDs.
        # Only the closing receipt carries this command's physical terminal.
        inputs = dict(request["inputs"], enclosing_argv_sha256=request["argv_sha256"])
        row["request"] = dict(branch=request["branch"], inputs=inputs, reference=request["reference"],
                              transient=request["transient"], after=request["after"])
        row["expect"] = logical({"test_requested": True} if direct else {"build_ready": True})
        test_lane = preset + "/ctest"
        test = work.last[test_lane]
        check(work.rows[test]["identity"]["kind"] == "ctest", test)
        closes[test] = work.add(test_lane, "command-complete", preset, row["owner"], parent=start,
                                argv=request["argv"], cwd=request["cwd"], env=request["env"],
                                seconds=request["deadline_s"], inputs=dict(ctest=test, watchdog_exit=8 if direct else 2))

    # Insert each close immediately after CTest in the definition order.
    # Consumers keep their previous edges and must also wait for the close.
    rows = {}
    for rid, row in work.rows.items():
        if rid in closes.values():
            continue
        request = row["request"]
        extra = [closes[dep] for dep in request["after"] if dep in closes]
        if extra:
            row["request"] = dict(request, after=[*request["after"], *extra])
        rows[rid] = row
        if rid in closes:
            rows[closes[rid]] = work.rows[closes[rid]]
    work.rows = rows
    return closes


def extend(work, folder):
    old = work.index()
    changes = dict(previous=old["commitment"], directories=directories(work))
    if work.name == "jump":
        changes["table"] = jump_products(work, folder)
    changes["closures"] = close_commands(work)
    work.tallies["corrections"] = changes
    work.finish()
    check(len(work.rows) == old["rows"] + len(changes["closures"]) and
          len(work.artifacts) == old["files"], "correction population")
    return work


def summary(work):
    index = work.index()
    return dict(commitment=index["commitment"], occurrences=index["rows"], files=index["files"],
                bytes=index["synthetic_bytes"], **work.tallies["corrections"])


def frozen(folder, catalogue, profile):
    work = extend(pilot_detail.frozen(folder, catalogue, profile), folder)
    doc = json.loads((HERE / "corrections.json").read_bytes())
    check(encode(summary(work)) == encode(doc["profiles"][profile]), profile + " corrections")
    return work
