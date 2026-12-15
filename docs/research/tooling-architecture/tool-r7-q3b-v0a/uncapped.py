"""Reconstruct the scheduled owner protocol from the *uncapped* call stream.

The fixture clock and the owner have different jobs. The clock may stop
charging for a repeated callback. The owner still has to issue it in order.
"""
from collections import Counter

from bindings import require

MS = 1_000_000
INTR = "interrupted system call"
DEADLINE = "context deadline exceeded"


class Calls:
    def __init__(self, row, key):
        self.key = key or row['ID'].split('/')[1]
        self.row = row
        self.raw = row["Calls"]
        self.i = 0
        self.now = self.raw[0]["Begin"] if self.raw else 0
        self.until = row["Retiring"] + row["Budget"]
        self.count = Counter()
        self.steps = []
        self.first = None

    def take(self, op, why="call order"):
        require(self.i < len(self.raw), why)
        call = self.raw[self.i]
        require(call["Op"] == op, why)
        self.i += 1
        self.count[op] += 1
        cap = {"exit": 5, "members": 5, "wait": 4}.get(op)
        duration = 0 if cap and self.count[op] > cap else 10_000
        finish = self.now + duration
        if op == "start" and self.key == "acquire":
            finish = self.row["Cutoff"] + MS
        pid = 0 if op in ("open", "close") else self.row["Trace"].get("pid", 0)
        require(call["PID"] == pid, "call identity")
        require(call["Begin"] == self.now and call["End"] == finish, "poll clock")
        if op in ("exit", "members", "stop", "wait", "absence"):
            require(not self.row["Boundary"] or self.now < self.row["Boundary"], "boundary refusal")
        self.now = finish
        return call["Result"]

    def retry(self, op, why):
        while True:
            value = self.take(op, why)
            if value != INTR or self.now >= self.until:
                return value

    def step(self, name, terminal=None, members=None, error=""):
        step = {"operation": name}
        if terminal is not None:
            step["exit"] = dict(code=max(-1, terminal), signal=max(0, -terminal))
        if members:
            step["members"] = members
        if error:
            step["error"] = error
            if error.startswith("terminal status "):
                step["terminal_conflict"] = error.removeprefix("terminal status ")
        self.steps.append(step)

    def bind(self, raw):
        if raw == "pending":
            return None, "terminal status disappeared" if self.first is not None else ""
        if not raw.lstrip("-").isdigit():
            return None, raw
        code = int(raw)
        require(str(code) == raw and -127 <= code <= 255, "signed terminal")
        if self.first is None:
            self.first = code
        return code, "terminal status changed" if self.first != code else ""

    def observe(self):
        cutoff = self.row["Cutoff"]
        # Cancellation at Start (T05) or latched by a pending callback
        # (C03/C05) becomes visible at the next loop head.
        cancel = self.row["ID"].split("/")[1] == "cancel"
        while True:
            before = self.now
            final = cancel or before >= cutoff
            value = self.take("exit", "primary order")
            if value == INTR and not final:
                continue
            if value != "pending" or final:
                terminal, err = self.bind(value)
                self.step("observe", terminal, error=err)
                if self.row["Boundary"] and final:
                    return before
                return self.now
            cancel = self.row["Trace"]["cancelled"]
            self.now = min(self.now + MS, max(self.now, cutoff))

    def group(self, why):
        require(self.now < self.until, "membership deadline")
        value = self.retry("members", why)
        if value.startswith("[]"):
            return None, value[2:]
        require(value in ("[41]", "[41 42]"), "membership result")
        return ([41] if value == "[41]" else [41, 42]), ""

    def intervention(self):
        members, err = self.group("initial membership")
        self.step("members", members=members, error=err)
        if err or self.row["Trace"]["primary"] == "observation_failure":
            return
        if self.first is not None and members == [41]:
            return
        terminal, err = self.bind(self.retry("exit", "stop authority"))
        self.step("authority", terminal, error=err)
        if err:
            return
        if terminal is not None:
            members, err = self.group("stop recheck")
            self.step("recheck", members=members, error=err)
            if err or members == [41]:
                return
        require(self.now < self.until, "stop deadline")
        self.step("kill", error=self.take("stop", "stop authority"))

    def pause(self):
        self.now = min(self.now + 2 * MS, self.until)
        return self.now < self.until

    def settle(self):
        witnessed = False
        while True:
            value = self.retry("exit", "settlement order")
            terminal, err = self.bind(value)
            members = None
            if not err and terminal is not None:
                if self.now >= self.until:
                    err = DEADLINE
                else:
                    members, err = self.group("settlement order")
            if err or members == [41]:
                expected = next(s for s in self.row["Trace"]["steps"] if s["operation"] == "settle")
                if expected.get("error") == DEADLINE and expected.get("members") == [41, 42]:
                    require(not err, "terminal consistency")
                    require(members != [41], "settlement membership")
                break
            if members and not witnessed:
                self.step("settlement_poll", terminal)
                self.step("additional", members=members)
                witnessed = True
            if not self.pause():
                err = DEADLINE
                break
        self.step("settle", terminal, members, err)

    def finish(self):
        self.step("seal")
        if self.row["Boundary"] and self.now >= self.row["Boundary"]:
            require(self.i < len(self.raw) and self.raw[self.i]["Op"] == "release", "boundary refusal")
            self.step("reap", error="enclosing boundary reached: " + DEADLINE)
            return
        if self.row["ID"].endswith(("first-at-wait", "interrupted-wait")):
            values = [c["Result"] for c in self.raw[self.i:self.i + 2]]
            require(values == [INTR, "pending"], "wait retry")
        while True:
            value = self.retry("wait", "wait retry")
            if value != "pending":
                break
            require(self.pause(), "wait deadline")
        terminal, err = self.bind(value)
        self.step("reap", terminal, error=err)
        if terminal is not None:
            while True:
                result = self.take("absence", "final lookup")
                if result != INTR or not self.pause():
                    break
            error = "" if result == "no such process" else result or "group present after reap"
            self.step("absent", error=error)

    def replay(self):
        key = self.key
        if not self.row["Started"]:
            for op in {"pre-cancel": (), "before": ("open",), "launch": ("open", "start", "close"),
                       "no-room": ("open", "close")}[key]:
                result = self.take(op)
                if op == "start":
                    self.step("launch", error=result)
        else:
            require(self.take("open") == self.take("start") == "", "acquisition")
            close = self.take("close")
            self.step("acquire", error=close)
            retiring = self.now if close else self.observe()
            require(self.row["Retiring"] == retiring, "retirement start")
            self.intervention()
            self.settle()
            self.finish()
            self.step("release", error=self.take("release", "exclusive release"))
        require(self.i == len(self.raw), "unconsumed calls")
        require(self.steps == self.row["Trace"]["steps"], "uncapped trace")
        return self.i


def replay(row, key=None):
    return Calls(row, key).replay()
