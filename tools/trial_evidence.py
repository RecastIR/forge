"""Independent reconstruction of trial v2. No dependency on the live owner."""
from dataclasses import dataclass
import gzip
import json
import signal
import zlib

SCHEMA = "forge-ctest-trial-v2"
SECOND = 1_000_000_000
GRACE = 5 * SECOND


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate field {key}")
        result[key] = value
    return result


def decode(text):
    return json.loads(text, object_pairs_hook=unique, parse_constant=lambda x: require(False, f"invalid number {x}"))


def exact(value, expected):
    return json.dumps(value, sort_keys=True, allow_nan=False) == json.dumps(expected, sort_keys=True, allow_nan=False)


def fields(obj, names):
    require(isinstance(obj, dict) and set(obj) == set(names.split()), "missing or unexpected trial fields")


def integer(value, low=0, high=2**63 - 1):
    return type(value) is int and low <= value <= high


def stop(value):
    return value is None or type(value) is int and value in (signal.SIGINT, signal.SIGTERM)


@dataclass(frozen=True)
class Outcome:
    pid: int | None
    code: int | None
    retired: bool
    cancelled: bool
    forced: bool


class Replay:
    def __init__(self, events):
        require(type(events) is list and events, "missing trial events")
        last = 0
        for event in events:
            require(type(event) is list and len(event) == 3 and integer(event[0], last)
                    and type(event[1]) is str, "invalid trial event or clock")
            last = event[0]
        self.steps = iter(events)
        self.current = next(self.steps)
        self.first = None
        self.failed = self.lost = self.forced = False

    @property
    def op(self):
        return self.current[1] if self.current else None

    def take(self, name):
        require(self.op == name, f"expected {name}, got {self.op}")
        when, _, value = self.current
        self.current = next(self.steps, None)
        return when, value

    def failure(self, allowed, conflict=None):
        _, detail = self.take("failure")
        require(type(detail) is list and len(detail) == 3, "invalid failure")
        op, message, lost = detail
        require(op in allowed and type(message) is str and message and type(lost) is bool, "unattributed failure")
        require(lost == message.startswith("ChildProcessError:"), "unsupported loss of wait authority")
        if conflict:
            require(message == "ValueError: terminal status " + conflict, "unreported terminal conflict")
        else:
            require(not message.startswith("ValueError: terminal status "), "unsupported terminal conflict")
        self.failed = True
        self.lost |= lost

    def status(self, phase):
        when, value = self.take(phase)
        require(integer(value, -127, 255) or value is None and phase != "reap", "invalid exit status")
        if self.first is None:
            self.first = value
        elif self.first != value:
            require(self.op == "failure", "contradictory terminal observation")
            self.failure((phase,), "disappeared" if value is None else "changed")
        return when, value

    def membership(self):
        _, ids = self.take("members")
        require(type(ids) is list and (len(ids) == 2 or ids == [self.pid])
                and all(integer(p, 2, 2**31 - 1) for p in ids) and len(set(ids)) == len(ids),
                "unsupported group membership")
        return ids

    def settlement(self, start, deadline):
        phase = "drain" if self.first is not None else "before_term"
        until = start + GRACE
        while not self.failed:
            if self.op == "failure":
                self.failure((phase, "settlement"))
                break
            _, status = self.status(phase)
            if self.failed:
                break
            if self.op == "failure":
                self.failure((phase,))
                break
            ids = self.membership()
            if status is not None and ids == [self.pid]:
                return True
            if phase in ("before_term", "before_kill"):
                if self.op == "failure":
                    self.failure(("authority",))
                    break
                _, terminal = self.status("authority")
                if self.failed:
                    break
                if terminal is not None:
                    if self.op == "failure":
                        self.failure(("recheck",))
                        break
                    self.status("recheck")
                    if self.failed:
                        break
                    if self.op == "failure":
                        self.failure(("recheck",))
                        break
                    if self.membership() == [self.pid]:
                        return True
                if self.op == "failure":
                    self.failure(("settlement",))
                    break
                request = phase[7:]
                sent, value = self.take(request)
                require(value is None and sent < deadline, "unauthorized or expired destructive request")
                self.forced = True
                phase = "grace" if request == "term" else "settle"
                until = sent + GRACE
                if self.op == "failure":
                    self.failure((request, phase, "settlement"))
                continue
            if phase in ("drain", "grace") and self.op in ("before_term", "before_kill"):
                require(self.current[0] >= until, "premature termination or escalation")
                phase = "before_term" if phase == "drain" else "before_kill"
            elif self.op == "failure":
                self.failure((phase, "settlement", "before_term", "before_kill", "members"))
        return False

    def reconstruct(self, row):
        fields(row, "events primary execution_ns retirement_ns retired")
        primary = row["primary"]
        self.pid = code = None
        if self.op == "acquire":
            _, self.pid = self.take("acquire")
            require(integer(self.pid, 2, 2**31 - 1), "invalid acquired leader")
            if self.op == "failure":
                self.failure(("observe",))
                require(primary == "observation_failure", "misattributed observation failure")
            elif self.op == "exception":
                reason = self.take("exception")[1]
                require(primary == "exception" and type(reason) is str and reason, "missing exception")
            else:
                _, code = self.status("observe")
                if code is None:
                    require(primary in ("timeout", "cancelled"), "missing primary status")
                else:
                    require(primary == ("signal" if code < 0 else "exit"), "changed primary outcome")
        elif self.op == "launch_failure":
            reason = self.take("launch_failure")[1]
            require(primary == "launch_failure" and type(reason) is str and reason, "invalid failed launch")
        else:
            require(primary == "cancelled", "missing acquisition")
        start, cause = self.take("primary")
        require(type(cause) is list and len(cause) == 2 and cause[0] == primary and stop(cause[1]),
                "invalid primary decision")
        if primary == "timeout":
            require(start >= 1500 * SECOND, "unsubstantiated timeout")
        if primary == "cancelled":
            require(cause[1] is not None, "unsubstantiated cancellation")
        deadline = start + (2 if primary in ("exception", "cancelled") else 3) * GRACE
        settled = False
        if self.pid is not None:
            settled = self.settlement(start, deadline)
            if settled and self.op == "failure":
                self.failure(("settlement",))
            require(self.take("seal")[1] is None, "invalid seal")
            if not self.lost:
                if self.op == "failure":
                    self.failure(("reap",))
                else:
                    self.status("reap")
                    if self.op == "failure":
                        self.failure(("absent",))
                    else:
                        require(self.take("absent")[1] is None, "missing final absence")
        end, cancelled = self.take("release")
        require(self.current is None and stop(cancelled) and cause[1] in (None, cancelled),
                "operation after release or lost cancellation")
        require(integer(row["execution_ns"]) and row["execution_ns"] == start and integer(row["retirement_ns"])
                and row["retirement_ns"] == end - start, "inconsistent trial durations")
        retired = settled and not self.failed and end <= deadline
        require(row["retired"] is retired, "unsupported retirement claim")
        return Outcome(self.pid, code, retired, cancelled is not None, self.forced)


def replay(row):
    require(type(row) is dict, "missing trial owner")
    return Replay(row.get("events")).reconstruct(row)


def memory(snapshot):
    require(type(snapshot) is dict and set(snapshot) == {"vm_stat", "swap_usage"}, "missing memory observations")
    for result in snapshot.values():
        fields(result, "exit stdout stderr")
        require(integer(result["exit"], 0, 0) and type(result["stdout"]) is str and result["stdout"].strip()
                and not result["stderr"], "incomplete memory observation")


def samples(trial, data, duration, pid):
    if (data["sample_errors"] or not data["trace_closed"] or not data["observers_closed"]
            or not data["family_clear"] or not integer(data["process_samples"], 1)):
        return False
    try:
        memory(data["memory_before"])
        memory(data["memory_after"])
        peak, last, count = {"rss_kib": 0}, -1, 0
        with gzip.open(trial / "processes.jsonl.gz", "rt", encoding="utf-8") as stream:
            for line in stream:
                item = decode(line)
                require(integer(item["ns"], last + 1, duration), "sample outside execution")
                last = item["ns"]
                if not count or "memory" in item:
                    memory(item["memory"])
                rows = item["processes"]
                require(type(rows) is list and all(integer(p["pid"], 2) and integer(p["rss_kib"])
                        for p in rows) and len({p["pid"] for p in rows}) == len(rows)
                        and any(p["pid"] == pid and p["group"] == pid for p in rows), "invalid process sample")
                require(integer(item["rss_kib"]) and item["rss_kib"] == sum(p["rss_kib"] for p in rows),
                        "invalid RSS sum")
                if item["rss_kib"] > peak["rss_kib"]:
                    peak = item
                count += 1
        return count == data["process_samples"] and peak["rss_kib"] > 0 and exact(peak, data["peak_rss"])
    except (OSError, ValueError, TypeError, KeyError, EOFError, zlib.error):
        return False


def validate_resources(data, receipt, binding):
    fields(receipt, "schema binding owner")
    fields(data, "schema binding ctest_exit timed_out seconds disposition guest process_samples sample_errors "
           "peak_rss shutdown_ns trace_closed observers_closed family_clear memory_before memory_after")
    require(receipt["schema"] == data["schema"] == SCHEMA and exact(receipt["binding"], binding)
            and exact(data["binding"], binding), "wrong trial generation or binding")
    outcome = replay(receipt["owner"])
    require(integer(data["process_samples"]) and type(data["peak_rss"]) is dict
            and integer(data["peak_rss"].get("rss_kib")), "invalid resource counters")
    require(type(data["sample_errors"]) is list and all(type(e) is str and e for e in data["sample_errors"])
            and integer(data["shutdown_ns"]) and all(type(data[k]) is bool for k in
            ("trace_closed", "observers_closed", "family_clear")), "invalid sampling disposition")
    require(exact(data["ctest_exit"], outcome.code)
            and data["timed_out"] is (receipt["owner"]["primary"] == "timeout")
            and exact(data["seconds"], round(receipt["owner"]["execution_ns"] / SECOND, 3)),
            "primary execution mismatch")
    require(data["guest"] in ("marker_absent", "unconfirmed") and data["disposition"] in ("settled", "partial"),
            "invalid artifact disposition")
    safe = (outcome.retired and data["guest"] == "marker_absent" and data["observers_closed"]
            and data["family_clear"] and data["trace_closed"])
    require(data["disposition"] == "partial" or safe, "final evidence without confirmed settlement")
    return outcome
