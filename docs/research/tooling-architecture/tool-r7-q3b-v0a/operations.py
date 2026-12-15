"""Independent CTest operation and drain checks. No calls into the recorder."""
import json
import xml.etree.ElementTree as ET

from bindings import require, sha
import reader as v0
import uncapped

NS = 10**9
LISTINGS = {"full", "selected", "list", "writer", "overflow", "denied"}
DRAIN_ERRORS = {"writer": "context deadline exceeded", "overflow": "configured inventory exceeds limit",
                "denied": "unexpected EOF"}
SECOND = {"selected", "xml", "diagnostic"}
PAIR = {"T02", "T03", "T04"}


def owner(name):
    case, key = name.split("/")
    return name if key in ("acquire", "exit-race") else case


def groups(rows):
    result = {}
    for row in rows:
        result.setdefault(owner(row["ID"]), []).append(row)
    return result


def field(key):
    if key == "full":
        return "FullRegistration"
    return "Registration" if key in LISTINGS else "Execution"


def drain(row, key, outside=None, fault=""):
    data = row["Drain"]
    released = row["Calls"][-1]["End"]
    if key not in LISTINGS:
        require(data is None and row["Completed"] == released, "inherited stream")
    else:
        clocks = ("Entry", "Supplied", "Completed")
        require(isinstance(data, dict) and all(type(data.get(k)) is int for k in clocks), "drain evidence")
        require(data["Calls"] == data["WriterDrops"] == 1, "drain ownership")
        entry, supplied, completed = (data[k] for k in clocks)
        require(entry == released, "drain entry")
        if not row["Started"]:
            require(not any((supplied, row["Retiring"], row["Budget"], row["Elapsed"],
                             row["Complete"], row["EOF"])) and completed == entry, "refused drain")
        else:
            deadline = min(row["Retiring"] + 5*NS, row["Boundary"])
            require(supplied == deadline == row["Retiring"] + row["Budget"], "original deadline")
            if completed > deadline:
                require(not row["Complete"] and "deadline exceeded" in row["Failure"], "late completion")
            expected = deadline + 1 if fault == "late" else deadline if key == "writer" else entry
            require(completed == expected and entry <= completed, "drain completion")
        require(row["Completed"] == completed, "drain completion")
        require(data["Error"] == DRAIN_ERRORS.get(key, ""), "drain outcome")
        if outside is not None:
            require(outside.get("drain_ns") == [entry, supplied, completed], "outside drain")
    elapsed = row["Completed"] - row["Retiring"] if row["Started"] else 0
    require(type(row.get("Elapsed")) is int and row["Elapsed"] == elapsed, "elapsed")
    if row["Complete"]:
        require(row["EOF"] and row["Started"] and elapsed <= row["Budget"], "late completion")


def transport(row, key, fault):
    require(len(row["Data"]) == 3, "missing stream")
    kind = v0.RULES[key]["bytes"]
    if fault in ("second-no-room", "refusal"):
        kind = "empty"
    for entry, expected in zip(row["Data"], v0.EXPECTED["bytes"][kind]):
        raw = entry["Raw"].encode()
        require(entry["SHA256"] == sha(raw) and entry["Size"] == len(raw), "stream integrity")
        require(raw == expected.encode(), "transport bytes")
    require(row["SameFile"] is True, "file identity")
    if key in ("full", "selected", "list") and row["Started"]:
        tests = json.loads(row["Data"][0]["Raw"])["tests"]
        require([t["name"] for t in tests] == (["cli", "extra"] if key == "full" else ["cli"]),
                "registration content")
    if key == "xml" and row["Started"]:
        root = ET.fromstring(row["Data"][2]["Raw"])
        require(root.tag == "testsuite" and [c.get("name") for c in root] == ["cli"], "fixture XML")


def child(row, outside, fault=""):
    name = row["ID"]
    key = name.split("/")[1]
    script = {"failed-first": "diagnostic", "capped": "acquire", "refusal": "no-room",
              "second-no-room": "no-room"}.get(fault, key)
    vector = v0.VECTORS[name]
    expected = (None, "") if script == "no-room" else (vector["argv"], vector["cwd"])
    require((row["Argv"], row["Cwd"]) == expected, "command binding")
    require(not {"Ack", "SilentAck", "Release", "SilentRelease", "LockClosed", "Claim"} & row.keys(),
            "premature decision")
    require(row["Field"] == field(key), "observation field")
    # The legacy projection still checks the frozen per-child expectations.
    # Every invocation additionally passes the uncapped protocol parser.
    if fault == "second-no-room":
        require(row["Trace"] == dict(primary="owner_failure", cancelled=False, steps=[], retired=False,
                                      retirement_ns=0) and row["Code"] is None and not row["Timeout"]
                and not any(row[k] for k in ("Started", "Retiring", "Budget", "Cutoff"))
                and [c["Result"] for c in row["Calls"]] == ["", ""], "admission refusal")
    else:
        v0.lifecycle(row, script, v0.RULES[script])
    uncapped.replay(row, script)
    if outside is not None:
        v0.external(row, outside, key)
    transport(row, key, fault)
    preset = "release" if key in ("full", "selected") else "dev"
    path = vector["cwd"] + "/build/" + preset + "/required-tests.xml"
    flags = 'CTEST_ARGS=--test-output-size-passed 1048576 --test-output-size-failed 1048576 --output-junit "' + path + '"'
    flags += ' -R "^(cli)$$"' if preset == "release" else " --timeout 900"
    require(row["MakeArgv"] == ["make", "test", "PRESET="+preset, "BUILD_TESTING=ON", flags], "Make vector")
    require(row["Routing"] == ("inventory" if key in LISTINGS else "inherited"), "stream route")
    drain(row, key, outside, fault)
    complete = script in v0.EXPECTED["ctest_complete"] and fault != "late"
    status = 7 if script == "diagnostic" else 5 if script in (*DRAIN_ERRORS, "exit-race") or fault == "late" else 1
    require(row["Complete"] is complete and row["Sentinel"] is complete and row["GuardStatus"] == status,
            "downstream sentinel")
    require(row["EOF"] is (script not in (*DRAIN_ERRORS, "no-room", "exhausted")), "EOF")
    require(bool(row["Failure"]) == (not complete or script == "diagnostic"), "R7 failure")
    why = dict(DRAIN_ERRORS, diagnostic="exit status 7", cancel="context canceled", **{
        "no-room": "do not fit", "exhausted": "enclosing boundary reached",
        "acquire": "unconfirmed CTest completion", "exit-race": "unconfirmed CTest completion"})
    require(why.get(script, "") in row["Failure"], "failure attribution")


def operation(op, legs, names, fault=""):
    ident = owner(names[0])
    case = ident[:3]
    require(op["ID"] == (ident + "/" + fault if fault else ident), "owner continuity")
    if fault == "failed-first":
        require(len(legs) == 1 and legs[0]["Code"] == 7, "first-leg veto")
        names = names[:1]
    if fault == "second-no-room":
        require(len(legs) == 2 and not legs[1]["Started"] and not legs[1]["Complete"]
                and legs[1]["Calls"][0]["End"] >= op["Boundary"]-5*NS, "admission refusal")
    require([r["ID"] for r in legs] == names, "leg order")
    require(all(r["Field"] == field(r["ID"].split("/")[1]) for r in legs), "observation field")
    events = op["Events"]
    kinds = ["acquire"] + ["begin", "end"] * len(legs) + ["ack", "make-complete", "decision", "close"]
    require([e["Kind"] for e in events] == kinds, "operation order")
    require([e["Leg"] for e in events] == [""] + [n for n in names for _ in range(2)] + [""]*4, "leg order")
    for e in events:
        require(e["Owner"] == op["ID"]+"/make", "owner continuity")
        require(e["Lock"] == op["ID"]+"/lock", "lock continuity")
        if e["Kind"] != "close":
            require(e["Claim"] == op["ID"]+"/claim", "claim continuity")

    times = [0]
    for i, r in enumerate(legs):
        require(r["Boundary"] == op["Boundary"] and (case not in PAIR or op["Boundary"] == 15*NS),
                "shared boundary")
        start = 10*NS if fault == "second-no-room" and i else times[-1]
        require(r["Calls"][0]["Begin"] == start and r["Completed"] >= start, "shared clock")
        times.extend([start, r["Completed"]])
    require([e["At"] for e in events] == times + [times[-1]]*4, "shared clock")
    if case in PAIR:
        require(times[-1] <= op["Boundary"], "case expiry")

    actual = {r["Field"]: r for r in legs}
    full, reg, execution = (actual.get(k) for k in ("FullRegistration", "Registration", "Execution"))
    require(op["Full"] is bool(full and full["Complete"]), "Release prerequisites")
    require(op["Registered"] is bool(reg and reg["Complete"]) and
            op["Executed"] is bool(execution and execution["Complete"]), "observation fields")
    require(op["Report"] is bool(execution and execution["Data"][2]["Raw"]), "fixture report")
    if not fault and case == "T04":
        require(execution["Code"] == 7 and execution["Data"][1]["Raw"] == "fixture failed\n", "diagnostic")

    def successful(r):
        return r is not None and r["Complete"] and r["Code"] == 0 and not r["Failure"]

    registration_only = case in ("T01", "T02", "T06", "T07", "T08")
    allowed = successful(reg) and (case != "T02" or successful(full))
    allowed = allowed and (registration_only or successful(execution) and op["Report"])
    require(op["MakeStatus"] == 0, "Make prerequisite")
    ack = 0 if allowed else 1
    if execution and execution["Code"] not in (None, 0):
        ack = execution["Code"]
    elif reg and reg["Code"] not in (None, 0):
        ack = reg["Code"]
    require(type(op["Ack"]) is type(op["SilentAck"]) is int and
            op["Ack"] == op["SilentAck"] == ack, "Make acknowledgement")
    require(op["Release"] is allowed and op["SilentRelease"] is allowed, "false release")
    require(op["Claim"] is (not allowed) and op["ReuseRefused"] is (not allowed), "logical claim")
    require(events[-1]["Claim"] == ("" if allowed else op["ID"]+"/claim"), "claim continuity")
    return allowed
