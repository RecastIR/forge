"""Independent reconstruction of trial v3. No dependency on the live owner."""
from dataclasses import dataclass
import gzip
import hashlib
import json
import signal
import zlib

SCHEMA = "forge-ctest-trial-v3"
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


def observations(records, expected):
    require(type(records) is list, "missing identity observations")
    seen = {}
    for pair in records:
        require(type(pair) is list and len(pair) == 2, "invalid identity observation")
        pid, value = pair
        require(integer(pid, 2, 2**31 - 1) and pid not in seen, "duplicate or invalid identity")
        require(value is None or type(value) is str and value.strip()
                or type(value) is list and len(value) == 3 and integer(value[0], 1, 2**31 - 1)
                and integer(value[1], 1) and integer(value[2], 0, 999999), "invalid start identity")
        seen[pid] = value
    require(seen.keys() == expected, "missing or extraneous outside observation")
    return seen


def connected(rows, seeds):
    # Follow each parent chain backwards. Cache settled paths, including
    # disconnected cycles. No dependency on the producer's child traversal.
    reached = set(seeds)
    rejected = set()
    for pid in rows:
        path = set()
        while pid in rows and pid not in reached and pid not in rejected and pid not in path:
            path.add(pid)
            pid = rows[pid]["parent"]
        (reached if pid in reached else rejected).update(path)
    return reached


class Family:
    def __init__(self, leader):
        self.leader = leader
        self.open = {}

    def discover(self, item):
        rows = {}
        for row in item["rows"]:
            fields(row, "pid parent group rss_kib")
            pid = row["pid"]
            require(integer(pid, 2, 2**31 - 1) and pid not in rows
                    and integer(row["parent"], 0, 2**31 - 1) and pid != row["parent"]
                    and integer(row["group"], 1, 2**31 - 1) and integer(row["rss_kib"]),
                    "invalid or duplicate process")
            rows[pid] = row
        group = {pid for pid, row in rows.items() if row["group"] == self.leader}
        possible = group | (rows.keys() & self.open.keys())
        require(connected(rows, possible) == rows.keys(), "unrelated process outside family")
        required = self.open.keys() | (rows.keys() - group)
        results = observations(item["lookups"], required)
        valid = self.leader in group
        known = set(group)
        verified = {}
        for pid, value in results.items():
            previous = self.open.setdefault(pid, None)
            if value is None:
                del self.open[pid]
                valid &= pid not in rows
            elif (type(value) is not list or pid not in rows or rows[pid]["group"] != value[0]
                  or previous is not None and value != previous):
                valid = False
            else:
                verified[pid] = value
                if previous == value:
                    known.add(pid)

        members = connected(rows, known)
        for pid, value in verified.items():
            if pid in members:
                self.open[pid] = value
        return valid and members == rows.keys()

    def final(self, item):
        results = observations(item["final"], self.open.keys())
        return all(value is None for value in results.values())


def probe(record):
    fields(record, "code file_closed shutdown_error error output")
    error, shutdown = record["error"], record["shutdown_error"]
    code, closed = record["code"], record["file_closed"]
    for value in (error, shutdown, record["output"]):
        require(value is None or type(value) is str and value.strip(), "invalid probe detail")
    if closed is None:
        require(error and error.startswith("start: ") and code is None and shutdown is None
                and record["output"] is None, "unsubstantiated probe startup failure")
        return True
    require(type(closed) is bool and (code is None or integer(code, -127, 255)), "invalid probe shutdown")
    return closed and code is not None and shutdown is None


def succeeded(record, memory):
    return (record["error"] is None and record["code"] == 0
            and (record["output"] is not None) == memory)


@dataclass(frozen=True)
class Assessment:
    owner: Outcome
    complete: bool
    family_clear: bool
    observers_closed: bool
    safe: bool


class Sampling:
    def __init__(self, owner, pid):
        self.owner = owner
        self.family = Family(pid)
        self.closed = True
        self.errors = []
        self.peak = {"rss_kib": 0}
        self.count = self.next_memory = self.attempts = 0
        self.next_attempt = self.last = owner["events"][0][0]
        self.release = owner["events"][-1][0]
        # Pending owner polls are coalesced. The next recorded event after
        # acquisition is the terminal/stop observation, failure or exception.
        self.limit = owner["events"][1][0] if pid is not None else 0
        self.ended = False

    def snapshot(self, data, field):
        snapshot = data[field]
        fields(snapshot, "vm_stat swap_usage")
        for name in ("vm_stat", "swap_usage"):
            record = snapshot[name]
            self.closed &= probe(record)
            if error := record["error"] or record["shutdown_error"]:
                self.errors.append(f"{field}.{name}: {error}")
            else:
                require(succeeded(record, True), "unreported memory probe failure")

    def attempt(self, item):
        status = item.get("status")
        names = "trial id start_ns ns rows lookups probes status error end_ns"
        fields(item, names + (" rss_kib" if status == "complete" else ""))
        self.attempts += 1
        require(self.closed and not self.ended and integer(item["id"], self.attempts, self.attempts),
                "missing or out-of-order attempt")
        start, ns, end = item["start_ns"], item["ns"], item["end_ns"]
        require(integer(start, max(self.last, self.next_attempt), self.limit) and integer(end, start)
                and (ns is None or integer(ns, start, min(self.limit, end))), "sample outside execution")
        self.last = end
        self.next_attempt = start + 250_000_000
        require(type(item["rows"]) is list and type(item["lookups"]) is list, "invalid family witness")
        probes = item["probes"]
        sequence = ("process", "vm_stat", "swap_usage")
        require(type(probes) is dict and 1 <= len(probes) <= 3 and set(probes) == set(sequence[:len(probes)]),
                "invalid probe sequence")
        last = sequence[len(probes) - 1]
        for name, result in probes.items():
            self.closed &= probe(result)
            if name != last:
                require(succeeded(result, name != "process") and not result["shutdown_error"],
                        "probe after failure")
        terminal = probes[last]
        due = False
        if ns is None:
            require(last == "process" and not item["rows"] and not item["lookups"],
                    "invented process observation")
            valid = False
        else:
            require(succeeded(probes["process"], False), "unsupported process discovery")
            valid = self.family.discover(item)
            due = ns >= self.next_memory
            if last != "process":
                require(valid and due, "memory without valid discovery")
                self.next_memory = ns + 10 * SECOND

        if status == "failed":
            error = item["error"]
            require(type(error) is str and error.startswith(last + ": ") and error[len(last)+2:].strip(),
                    "unattributed sample failure")
            require(ns is not None and not valid or not self.closed or terminal["error"]
                    or self.owner["primary"] == "exception",
                    "unsupported sample failure")
            require(end <= self.limit or end >= self.release and
                    (not self.closed or self.owner["primary"] == "exception"),
                    "failure outside execution")
            self.errors.append(error)
            return

        require(self.closed and item["error"] is None and terminal["error"] is None, "unreported sampling failure")
        if status == "execution_ended":
            require(end >= self.release and terminal["output"] is None
                    and (ns is None or valid and last != "process"), "invalid abandoned attempt")
            self.ended = True
            return
        expected = "swap_usage" if due else "process"
        require(status == "complete" and valid and end <= self.limit and last == expected
                and succeeded(terminal, last != "process"), "unsupported completed measurement")
        rss = item["rss_kib"]
        require(integer(rss) and rss == sum(row["rss_kib"] for row in item["rows"]), "invalid RSS sum")
        if rss > self.peak["rss_kib"]:
            self.peak = dict(rss_kib=rss, attempt=self.attempts)
        self.count += 1

    def trace(self, path, receipt):
        with path.open("rb") as raw:
            digest = hashlib.sha256()
            for chunk in iter(lambda: raw.read(1024 * 1024), b""):
                digest.update(chunk)
            require(digest.hexdigest() == receipt["trace_sha256"], "changed trial trace")
            raw.seek(0)
            with gzip.open(raw, "rt", encoding="utf-8") as stream:
                header = decode(stream.readline())
                require(exact(header, dict(schema=SCHEMA, binding=receipt["binding"], pid=self.family.leader)),
                        "wrong trace generation or binding")
                encoded = json.dumps(header, sort_keys=True, separators=(",", ":")).encode()
                trial = hashlib.sha256(encoded).hexdigest()
                for line in stream:
                    item = decode(line)
                    require(type(item) is dict and item.get("trial") == trial, "wrong sample generation or binding")
                    if "final" in item:
                        fields(item, "trial final ns")
                        require(integer(item["ns"], max(self.release, self.last)) and not stream.readline(),
                                "invalid final observation boundary")
                        require(self.attempts == receipt["attempts"], "missing attempt")
                        return self.family.final(item)
                    self.attempt(item)
        raise ValueError("missing final family observation")


def validate_resources(trial, data, receipt, binding):
    fields(receipt, "schema binding owner attempts trace_sha256")
    fields(data, "schema binding ctest_exit timed_out seconds disposition guest process_samples sample_errors "
           "peak_rss resource_measurement_complete shutdown_ns trace_closed observers_closed family_clear "
           "memory_before memory_after")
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
    require(integer(receipt["attempts"]), "invalid attempt count")
    sampling = Sampling(receipt["owner"], outcome.pid)
    sampling.snapshot(data, "memory_before")
    if data["trace_closed"]:
        require(outcome.pid is not None, "trace without leader")
        require(receipt["attempts"] or not sampling.closed or receipt["owner"]["primary"] == "exception",
                "missing initial attempt")
        try:
            clear = sampling.trace(trial / "processes.jsonl.gz", receipt)
        except (OSError, EOFError, zlib.error) as error:
            raise ValueError(f"unreadable trial trace: {error}") from error
    else:
        require(receipt["trace_sha256"] is None and data["disposition"] == "partial",
                "unclosed trace with published evidence")
        # No acquired child is the only safe release without a trace.
        if outcome.pid is None:
            require(receipt["attempts"] == 0, "sampling without a trial")
        clear = False
    sampling.snapshot(data, "memory_after")
    if data["trace_closed"] or outcome.pid is None:
        require(sampling.closed is data["observers_closed"], "unsupported observer closure")
        require(data["sample_errors"] == sampling.errors, "inconsistent sampling errors")
        require(sampling.count == data["process_samples"] and exact(sampling.peak, data["peak_rss"]),
                "inconsistent process count or peak")
    else:
        sampling.closed = False
    complete = data["trace_closed"] and sampling.closed and not sampling.errors and sampling.peak["rss_kib"] > 0
    require(data["resource_measurement_complete"] is complete, "unsupported measurement completeness")
    require(data["family_clear"] is clear, "unsupported family clearance")
    safe = outcome.retired and sampling.closed and clear and data["trace_closed"]
    require(data["disposition"] == "partial" or safe and data["guest"] == "marker_absent",
            "final evidence without confirmed settlement")
    return Assessment(outcome, complete, clear, sampling.closed, safe)
