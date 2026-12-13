"""Reconstruct differential retirement from events, without consulting the live owner."""
from hashlib import sha256
import json
import re

SCHEMA = "forge-differential-retirement-v2"
SECOND = 1_000_000_000


def require(condition, message):
    if not condition:
        raise ValueError("invalid retirement: " + message)


def terminal(value):
    return type(value) is int and -127 <= value <= 255


def summarize(trace):
    require(type(trace) is dict and set(trace) == {"schema", "events"} and trace["schema"] == SCHEMA, "generation")
    events = trace["events"]
    require(type(events) is list and 4 <= len(events) <= 8192, "event count")
    previous = -1
    for event in events:
        require(type(event) is list and len(event) == 3 and type(event[0]) is int and
                0 <= event[0] >= previous and type(event[1]) is str, "event or clock")
        previous = event[0]
    require(events[0][1] == "acquire" and events[-1][1] == "release", "acquisition or release")
    acquisition = events[0][2]
    require(type(acquisition) is list and len(acquisition) == 4, "acquisition fields")
    pid, command, pipes, registered = acquisition
    require(type(pid) is int and pid > 1 and type(command) is str and re.fullmatch("[0-9a-f]{64}", command)
            and type(registered) is bool, "identity")
    require(type(pipes) is list and pipes == [p for p in ("stdin", "stdout", "stderr") if p in pipes], "pipes")
    errors = []
    first = code = primary = deadline = None
    sealed = settled = absent = lost = pending = sent = fallback = False
    closed = []
    state = "start"

    def bind(status):
        nonlocal first
        require(status is None or terminal(status), "terminal type")
        if first is not None and status != first:
            errors.append("terminal status changed or disappeared")
        elif first is None:
            first = status

    for offset, op, value in events[1:-1]:
        if op == "failure":
            require(type(value) is list and len(value) == 3 and all(type(v) is str and v for v in value[:2])
                    and type(value[2]) is bool and (not lost or value[2]), "failure fields")
            errors.append(value[0] + ": " + value[1])
            lost = value[2]
        elif op == "conflict":
            require(not sealed and (value is None or terminal(value)), "conflicting sample")
            errors.append("contradictory terminal observation")
        elif op == "primary":
            require(primary is None and state == "start" and type(value) is list and len(value) == 3, "primary")
            primary, status, begin = value
            require(primary in ("exit", "cancelled", "timeout", "output_limit", "observer_failure",
                                "launch_failure", "closed", "interrupted") and type(begin) is int
                    and 0 <= begin <= offset, "primary disposition")
            require((primary == "exit") == terminal(status), "primary status")
            bind(status)
            deadline = begin + SECOND
            state = "scan"
        elif op == "scan":
            require(not sealed and not lost and state in ("scan", "rescan", "drain")
                    and type(value) is list and len(value) == 2, "membership order")
            status, members = value
            bind(status)
            if (type(members) is not list or len(members) not in (1, 2)
                    or any(type(p) is not int or p <= 1 for p in members)
                    or len(set(members)) != len(members) or len(members) == 1 and members != [pid]):
                errors.append("invalid group membership")
            if status is not None and members == [pid]:
                state = "settled"
            elif state == "scan":
                state = "authority"
            elif state == "rescan":
                state = "recheck"
        elif op == "recheck":
            require(state == "recheck" and not lost and value is not None, "authority after membership")
            bind(value)
            state = "request"
        elif op == "authority":
            require(not lost and state in ("authority", "fallback"), "wait authority")
            bind(value)
            if state == "fallback":
                state = "direct" if value is None else "drain"
            else:
                state = "request" if value is None else "rescan"
        elif op == "request":
            require(not lost and not sealed and not pending and offset < deadline and
                    ((state == "request" and value == "group" and not sent and not errors) or
                     (state == "direct" and value == "direct" and fallback and first is None)), "signal authority")
            pending = sent = True
            state = "result"
        elif op == "result":
            require(pending and (type(value) is int or value == "ESRCH"), "signal result")
            pending = False
            state = "drain"
            if value not in (0, "ESRCH"):
                errors.append(f"destructive request failed ({value})")
                if not fallback:
                    fallback = True
                    state = "fallback"
        elif op == "settled":
            require(state == "settled" and not settled and first is not None and value is None, "singleton settlement")
            settled = True
            state = "seal"
        elif op == "seal":
            require(primary is not None and not sealed and value is None and (settled or errors), "permanent seal")
            sealed = True
            state = "reap"
        elif op == "reap":
            require(sealed and not lost and state == "reap" and terminal(value), "exclusive consuming wait")
            bind(value)
            code = value
            state = "absence"
        elif op == "absence":
            require(state == "absence" and not absent, "final absence order")
            if value == "ESRCH":
                absent = True
                state = "close"
            elif value != "occupied":
                require(type(value) is int and value != 0, "absence outcome")
                errors.append(f"group absence denied or unavailable ({value})")
                state = "close"
        elif op == "close":
            require(sealed and value in pipes and value not in closed and (state == "close" or errors),
                    "stream disposition")
            closed.append(value)
            state = "close"
        else:
            raise ValueError("unknown retirement event " + op)

    require(primary is not None and sealed and type(events[-1][2]) is bool, "release")
    if not events[-1][2]:
        errors.append("active-process registration outstanding")
    if events[-1][0] >= deadline:
        errors.append("cleanup deadline exceeded")
    if pending or not settled or code is None or not absent or closed != pipes:
        errors.append("incomplete retirement")
    return dict(status="unconfirmed" if errors else "confirmed", group=pid,
                direct_reaped=code is not None, group_empty=absent, exit_observed=primary == "exit",
                returncode=code, errors=errors, retirement=trace)


def replay(cleanup):
    require(type(cleanup) is dict and "retirement" in cleanup, "missing retirement evidence")
    derived = summarize(cleanup["retirement"])
    # Python equality alone would allow bool to substitute for an integer.
    require(json.dumps(derived, sort_keys=True) == json.dumps(cleanup, sort_keys=True), "contradictory summary")
    return derived


def confirmed_cleanup(cleanup, status):
    try:
        record = replay(cleanup)
    except (ValueError, KeyError, TypeError, IndexError):
        return False
    return (record["status"] == "confirmed" and record["exit_observed"]
            and terminal(status) and status == record["returncode"])


def command_digest(records):
    return sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate_history(record):
    records = record.get("commands")
    validate_commands(records)
    require(record.get("commands_sha256") == command_digest(records), "command history binding")


def validate_commands(records):
    require(type(records) is list, "missing command history")
    seen = set()
    for entry in records:
        require(type(entry) is dict and set(entry) == {"command", "cleanup"} and
                entry["command"] in ("inspect", "analyze", "lift", "configure", "build", "execute", "helper"),
                "command role")
        receipt = replay(entry["cleanup"])
        fingerprint = command_digest(receipt)
        require(fingerprint not in seen, "duplicate retirement")
        seen.add(fingerprint)
        require(receipt["status"] == "confirmed", "unsettled command")
        require(receipt["retirement"]["events"][0][2][3], "command registration")


def validate_case(record):
    require(record.get("schema_version") == 3, "case generation")
    records = record.get("commands")
    validate_history(record)
    roles = [entry["command"] for entry in records]
    if record.get("status") in ("blocked", "uncovered"):
        require(not roles, "unexpected command")
        return
    if record.get("status") not in ("passed", "behavioral_failure"):
        return
    require(roles[:3] == ["inspect", "analyze", "lift"], "analysis and lift commands")
    cursor = 3
    for variant in ("baseline", "o2"):
        if roles[cursor:cursor + 1] == ["configure"]:
            cursor += 1
        require(roles[cursor:cursor + 2] == ["build", "execute"], "native commands")
        row = record["variants"][variant]
        require(records[cursor + 1]["cleanup"] == row["cleanup"] and
                confirmed_cleanup(row["cleanup"], row["native_exit_code"]), "variant binding")
        cursor += 2
        if record["fixture_id"] == "workspace/checked":
            require(roles[cursor:cursor + 4] == ["execute"] * 4, "workspace commands")
            controls = row["workspace_controls"]
            require(records[cursor]["cleanup"] == controls["controls"] and
                    records[cursor + 1]["cleanup"] == controls["truncated"] and
                    records[cursor + 2]["cleanup"] == controls["alignment"] and
                    records[cursor + 3]["cleanup"] == controls["trap"]["cleanup"], "workspace binding")
            for offset, code in enumerate((0, 2, 2, controls["trap"]["native_process_status"])):
                require(confirmed_cleanup(records[cursor + offset]["cleanup"], code)
                        and (offset != 3 or code < 0), "workspace exit")
            cursor += 4
    require(cursor == len(roles), "unexpected command")
    for entry in records:
        if entry["command"] != "execute":
            require(confirmed_cleanup(entry["cleanup"], 0), "compiler command did not succeed")


def validate_startup(record):
    require(record.get("schema_version") == 2, "startup generation")
    validate_history(record)
    commands = record["commands"]
    require([entry["command"] for entry in commands] == ["lift", "helper", "helper", "helper", "execute"],
            "startup commands")
    require(all(confirmed_cleanup(c["cleanup"], 0) for c in commands[:-1]), "startup construction")
    require(commands[-1]["cleanup"] == record["cleanup"] and
            confirmed_cleanup(record["cleanup"], record["native_exit_code"]), "startup execution")


def publication(root, run_id):
    from manifests import unique_keys

    def read(path):
        return json.loads(path.read_bytes(), object_pairs_hook=unique_keys)

    suite = read(root / "suite.json")
    require(suite["run_id"] == run_id and run_id, "stale suite")
    if suite.get("stage") == "negative_tests":
        require(suite["schema_version"] == 2, "negative generation")
        for test in suite["tests"]:
            validate_history(test)
            require(test["commands"] or test.get("name") == "test_stale_reference", "negative history")
        return
    require(suite["schema_version"] == 1, "suite generation")
    from manifests import FIXTURE_ID
    for row in suite["cases"]:
        require(FIXTURE_ID.fullmatch(row["fixture_id"]) and row["report"] == row["fixture_id"] + "/result.json",
                "report location")
    expected = {root / row["report"] for row in suite["cases"]}
    require(len(expected) == len(suite["cases"]), "duplicate result")
    require(expected == set(root.rglob("result.json")), "unindexed results")
    for path in expected:
        record = read(path)
        require(record["run_id"] == run_id, "stale result")
        validate_case(record)


if __name__ == "__main__":
    from pathlib import Path
    import sys

    publication(Path(sys.argv[1]), sys.argv[2])
