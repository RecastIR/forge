"""Replay original application decisions on private copies of the reopened XML."""
from collections import defaultdict
import json
from xml.etree import ElementTree as ET

from origins import CRT, MIB, PARENT, encode, imports, module, sha
from strict import Rejected, equal, require


def cases(raw, preset, names, rid, failed):
    # A small UTF-8 profile. No DTD, entities, PI, comments or unbounded element count.
    require(len(raw) <= 2*MIB and raw.endswith(b"\n") and b"<!" not in raw and b"<?" not in raw
            and raw.count(b"<") < 1024 and b"\0" not in raw, "junit.format", rid)
    try:
        root = ET.fromstring(raw.decode("utf-8"))
    except (ValueError, ET.ParseError) as error:
        raise Rejected("junit.xml", rid) from error
    require(root.tag == "testsuite" and not root.text, "junit.root", rid)
    actual = [case.get("name") for case in root]
    equal(names, actual, "junit.partial", rid)
    equal(dict(name=preset, tests=str(len(names)), failures=str(len(failed)), skipped="0", errors="0"),
          root.attrib, "junit.summary", rid)
    for case in root:
        name = case.get("name")
        duration = "1.2" if name in ("guest_process", "guest_process_managed") else "1"
        if name in failed:
            duration = str(failed[name])
            require(len(case) == 3 and case[-1].tag == "failure" and case[-1].attrib == {"message": "Timeout"}
                    and not len(case[-1]) and not case[-1].tail and not case[-1].text, "junit.watchdog", rid)
        require(case.tag == "testcase" and case.attrib == dict(name=name, time=duration, status="run")
                and not case.text and not case.tail, "junit.case", rid, name)
        tags = ["system-out", "system-err"] + (["failure"] if name in failed else [])
        require([node.tag for node in case] == tags
                and all(not len(node) and not node.attrib and not node.tail for node in case[:2]), "junit.streams", rid)
        out, err = case[:2]
        require(out.text and out.text.endswith("\n") and not err.text and len(out.text.encode()) <= MIB
                and "removed since it exceeds" not in out.text, "junit.truncated", rid, name)
    equal(ET.tostring(root, encoding="utf-8") + b"\n", raw, "junit.encoding", rid)
    return list(root)


def application(rows, output, lane):
    lines = output.split("\n")
    for row in rows:
        key = row["identity"]
        kind = key["kind"]
        if kind == "method":
            owner, name = key["label"].split(".")
            wanted = f"{name} ({owner}) ... ok"
        elif kind == "dispatch":
            wanted = key["label"]
        elif kind == "stricmp":
            wanted = encode(row["expect"]["effects"]).decode()
        else:
            continue
        equal(wanted, lines.pop(0) if lines else None, "junit.observation", row["id"])
    equal(["complete " + lane, ""], lines, "junit.terminal", rows[-1]["id"])


def inventory_stream(owner, case, rid, group, receipt=None, records=()):
    # Require the whole controlled stream including the final byte. The
    # existing owners decide the method, operation and retirement rules.
    inventory = owner.inventory()[group]
    lines = [owner.PREFIX + json.dumps(["selected", group, list(inventory)])]
    for key, row in inventory.items():
        if records and key == owner.RETIREMENT:
            lines.extend(records)
        parts = [row] if receipt else [row["subtests"], row["operations"]]
        lines.append(owner.PREFIX + json.dumps(["passed", key, *parts]))
    if receipt:
        tail = encode(["complete", group, owner.digest(inventory), receipt]).decode()
    else:
        fixture = {"forge inspect": 1} if group == "lift_writable_code" else {}
        tail = json.dumps(["complete", group, fixture])
    lines.append(owner.PREFIX + tail)
    equal("\n".join(lines)+"\n", case.findtext("system-out"), "junit.inventory", rid)


def process_case(owner, case, rid, lane, rows, snapshot, receipts, order):
    preset, name = lane.split("/")
    group = owner.GROUPS[name]
    marker = receipts[group]
    start = 1 + order.index(name)*2_000_000_000
    equal([start, start+10**9], [marker["start_ns"], marker["end_ns"]], "process.clock", rid)
    root = snapshot / lane
    equal(owner.inventory()[group], json.loads((root/"methods.json").read_bytes()), "process.methods", rid)
    records = []
    if group == "process":
        # Use the independently required record paths. The host path is only
        # a claim about the producer and must never be used for readback.
        for row in rows:
            if row["identity"]["kind"] == "retirement-record":
                raw = (snapshot / row["artifacts"][0]["path"]).read_bytes()
                records.append("EXEC_RETIREMENT " + encode(json.loads(raw)).decode())
        artifact = root/"retirement/manifest.json"
        original = f"/build/{preset}/exec-retirement/run-q5a/manifest.json"
        fields = dict(path=original, records=len(records), complete=True, sha256=sha(artifact.read_bytes()))
        records.append("EXEC_RETIREMENT_MANIFEST " + json.dumps(fields, sort_keys=True))
    else:
        artifact = root/"memory-events.json"
    equal(sha(artifact.read_bytes()), marker["artifact"], "process.artifact", rid)
    inventory_stream(owner, case, rid, group, marker, records)


def validate(work, folder, snapshot, watchdogs, lock_order):
    lanes = defaultdict(list)
    selected = {}
    for row in work.rows.values():
        lanes[row["identity"]["lane"]].append(row)
        if row["identity"]["kind"] == "ctest":
            selected[row["identity"]["label"]] = row
    decisions, services = {}, {}
    with imports(folder / "parent"):
        import lift_inventory as lift
        import native_oracles as native
        saved = module(folder / "parent" / PARENT / "receipts.py", "saved_replay")
        crt = module(folder / "parent" / CRT / "receipts.py", "service_replay")
        for preset, row in selected.items():
            rid = row["id"]
            spec = row["request"]["inputs"]
            path = snapshot / spec["archive"]
            failed = {name: watchdogs[preset+"/"+name] for name in spec["names"] if preset+"/"+name in watchdogs}
            items = cases(path.read_bytes(), preset, spec["names"], rid, failed)
            results = decisions[preset] = dict(selected=len(items), watchdogs=failed, exit=8 if failed else 0)
            try:
                for role in ("system-out", "system-err"):
                    native.oracle_streams(items, role)
                if "guest_process" in spec["names"]:
                    release = preset == "release"
                    required = native.RELEASE_REQUIRED if release else native.REQUIRED
                    inventory = json.loads((snapshot / preset / "inventory.json").read_bytes())
                    tests = [t for t in inventory["tests"] if t["name"] in spec["names"]]
                    configured = native.configured_commands(tests, preset)
                    equal([n for n in required if n in failed], native.missing_oracles(items, required),
                          "junit.oracles", rid)
                    _, receipts = native.process.results(items, release=release, commands=configured,
                                                         run=work.lanes[preset+"/ctest"]["run"], preset=preset)
                    results["process"] = sorted(receipts)
                for case in items:
                    name = case.attrib["name"]
                    lane = preset + "/" + name
                    if name in native.process.GROUPS:
                        process_case(native.process, case, rid, lane, lanes[lane], snapshot, receipts,
                                     lock_order[preset]["guest_process"])
                    elif name in lift.GROUPS:
                        lift.validate_output(name, case.findtext("system-out"))
                        inventory_stream(lift, case, rid, name)
                    elif name in native.BEHAVIOR_TESTS:
                        final, = [r for r in lanes[lane+"-calls"] if r["identity"]["kind"] == "behavior-complete"]
                        progress = snapshot / final["artifacts"][0]["path"]
                        equal(progress.read_bytes(), case.findtext("system-out").encode(), "junit.progress", final["id"])
                    else:
                        application(lanes[lane], case.findtext("system-out"), lane)
                if "native_executable" in spec["names"]:
                    results["saved"] = saved.inspect(path)
                    equal(list(failed), results["saved"]["incomplete"], "junit.incomplete", rid)
                if "guest_service_abi" in spec["names"]:
                    services[preset] = crt.receipt(path)
                    base = snapshot / preset / "guest_service_abi"
                    for field, name in (("runtime", "runtime"), ("binary", "stricmp"), ("corpus", "corpus.h")):
                        equal(sha((base/name).read_bytes()), services[preset][field], "service."+field, rid)
                    raw = (base / "observations.bin").read_bytes()
                    equal(sha(raw), services[preset]["observations"], "service.bytes", rid)
                    equal(services[preset]["groups"], crt.native.compare(crt.native.reference()[0], raw),
                          "service.observations", rid)
            except (KeyError, IndexError, TypeError, ValueError) as error:
                raise Rejected("junit.owner", rid) from error
        if work.name != "witness":
            try:
                crt.verify(services)
            except ValueError as error:
                raise Rejected("service.owner", "dev/guest_service_abi") from error
    return decisions
