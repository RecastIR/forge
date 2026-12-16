"""Independent Q5a verification of a single private receipt submission.

Requires the already reconstructed, committed profile. Never reads the
control catalogue, executes a command from a submission or imports a fixture.
"""
from collections import Counter

import stage_conditions
from journal import Journal
from obligations import logical
from retained import views
from origins import encode, sha
from strict import Rejected, digest, equal, fields, parse, relative, require

PLAN = ("id", "identity", "request")
EXECUTION = ("id", "producer", "actual", "terminals")
MANIFEST = ("id", "plan", "execution", "files")


def context(work, submitted):
    expected = work.context()
    fields(submitted, expected, "context.fields", "context")
    for key in ("version", "profile", "unknowns"):
        equal(expected[key], submitted[key], "context."+key, "context")
    lanes = submitted["lanes"]
    fields(lanes, work.lanes, "context.lanes", "context")
    for lane, facts in work.lanes.items():
        fields(lanes[lane], facts, "context.fields", lane)
        for k, v in facts.items():
            equal(v, lanes[lane][k], "context."+k, lane)


def identity(row, current):
    expected, rid = row["identity"], row["id"]
    fields(current, expected, "identity.fields", rid)
    for key in ("lane", "parent", "kind", "ordinal", "variant", "label"):
        equal(expected[key], current[key], "identity."+key, rid)


def request(row, current, argv_digest):
    """Bind the physical request separately from its planned counterpart."""
    expected, rid = row["request"], row["id"]
    fields(current, expected, "request.fields", rid)
    if "argv" in expected:
        args = current["argv"]
        require(type(args) is list and args and all(type(a) is str and "\0" not in a for a in args),
                "request.argv", rid)
        digest(current["argv_sha256"], rid)
        if expected["argv"][0].endswith("python3.12"):
            equal(expected["argv"][0], args[0], "request.interpreter", rid)
        equal(expected["argv"], args, "request.argv", rid)
        equal(argv_digest(args), current["argv_sha256"], "request.argv_sha256", rid)
        digest(current["parent_slice"], rid)
    for key in ("fixture", "executable", "configuration"):
        a, b = expected["inputs"], current["inputs"]
        if type(a) is dict and type(b) is dict:
            if key == "configuration":
                a, b = a.get("consumes"), b.get("consumes")
            if type(a) is dict and key in a:
                equal(a[key], b.get(key) if type(b) is dict else None, "request."+key, rid)
    for key in expected:
        equal(expected[key], current[key], "request."+key, rid)


def streams(want, record, rid):
    if "stdout" not in want:
        equal(None, record, "stream.unexpected", rid)
        return
    fields(record, ("routing", "stdout", "stderr"), "stream.fields", rid)
    equal(want["routing"], record["routing"], "stream.routing", rid)
    for role in ("stdout", "stderr"):
        observed = record[role]
        expected = want[role]
        if expected is None:
            equal(None, observed, "stream."+role, rid)
            continue
        fields(observed, ("hex", "size", "sha256", "eof"), "stream."+role, rid)
        require(observed["eof"] is True, "stream.incomplete", rid)
        digest(observed["sha256"], rid)
        equal(expected, observed["hex"], "stream."+role, rid)
        raw = bytes.fromhex(expected)
        equal(len(raw), observed["size"], "stream.length", rid)
        equal(sha(raw), observed["sha256"], "stream.digest", rid)


def retirement(row, record, *, watchdog=False, enclosing_exit=None):
    want, rid, policy = row["expect"], row["id"], row["disposition"]
    if policy["retirement"] == "inapplicable":
        equal(None, record, "retirement.unexpected", rid)
        return
    fields(record, ("primary_ns", "cleanup_ns", "exit", "events", "absence", "status"), "retirement.fields", rid)
    primary, cleanup = record["primary_ns"], record["cleanup_ns"]
    require(type(primary) is int and type(cleanup) is int and 0 < primary < cleanup < 2**63,
            "retirement.clock", rid)
    limit = row["request"]["deadline_s"]
    timeout = watchdog or want["outcome"] == "timeout"
    if limit is not None:
        cutoff = limit * 1_000_000_000
        require(primary == cutoff if timeout else primary < cutoff, "retirement.primary", rid)
    require(cleanup-primary < policy["max_cleanup_ns"], "retirement.deadline", rid)
    require(record["status"] == "confirmed" and record["absence"] is True, "retirement.unconfirmed", rid)
    expected_exit = -9 if watchdog else policy["cleanup_exit"]
    if enclosing_exit is not None:
        expected_exit = enclosing_exit
    equal(expected_exit, record["exit"], "retirement.exit", rid)
    events = ["stop", "kill"] if timeout else []
    events.extend(["settled", "seal", "reap", "absence", "close", "release"])
    equal(events, record["events"], "retirement.sequence", rid)


def terminal(row, records, mirrors, failures, watchdogs):
    rid, want = row["id"], row["expect"]
    require(type(records) is list and records, "terminal.missing", rid)
    require(len(records) == 1, "terminal.duplicate", rid)
    record = records[0]
    keys = ("acquisition", "primary", "streams", "retirement", "effects", "publication")
    fields(record, keys, "terminal.fields", rid)
    state = row["disposition"]["acquisition"]
    events = ["planned", "constructing", "acquired"] if state == "acquired" else ["planned", state]
    equal(events, record["acquisition"], "acquisition.state", rid)
    primary = record["primary"]
    fields(primary, ("outcome", "status"), "terminal.primary", rid)
    outcome = primary["outcome"]
    if outcome == "watchdog":
        require(state == "acquired" and row["identity"]["kind"] == "driver"
                and row["request"]["deadline_s"] and primary["status"] is None,
                "terminal.primary", rid)
        streams(want, record["streams"], rid)
        equal({}, record["effects"], "effect.bytes", rid)
        retirement(row, record["retirement"], watchdog=True)
        equal([], record["publication"], "publication.files", rid)
        watchdogs[row["identity"]["lane"]] = row["request"]["deadline_s"]
        failures.append(Rejected("terminal.watchdog", rid, want["outcome"], outcome).record)
        return
    require(outcome != "skipped", "terminal.skip", rid, want["outcome"], outcome)
    equal(want["outcome"], outcome, "terminal.outcome", rid)
    # A terminal at command completion includes the outcome of this
    # preset's tests. Never let another preset or a local timeout select it.
    enclosing_exit = None
    if row["identity"]["kind"] == "command-complete":
        prefix = row["identity"]["label"] + "/"
        failed = any(lane.startswith(prefix) for lane in watchdogs)
        enclosing_exit = row["request"]["inputs"]["watchdog_exit"] if failed else want["status"]
    status = want.get("status") if enclosing_exit is None else enclosing_exit
    equal(status, primary["status"], "terminal.signal" if outcome == "signal" else "terminal.status", rid)
    streams(want, record["streams"], rid)
    effects = want["effects"]
    if row["identity"]["kind"] == "ctest":
        prefix = row["identity"]["label"] + "/"
        failed = [name for name in row["request"]["inputs"]["names"] if prefix + name in watchdogs]
        if failed:
            # A complete driver timeout is still a failed test. Its enclosing
            # CTest result must fail too, even if the child has since retired.
            effects = dict(exit=8, skipped=[], watchdogs=failed)
    equal(effects, record["effects"], "effect.bytes", rid)
    retirement(row, record["retirement"], enclosing_exit=enclosing_exit)
    equal([a["path"] for a in row["artifacts"]] + list(mirrors), record["publication"], "publication.files", rid)


def order(work, ids):
    seen = set()
    previous = {}
    for rid in ids:
        row = work.rows[rid]
        lane = row["identity"]["lane"]
        for dep in row["request"]["after"]:
            internal = work.rows[dep]["identity"]["lane"] == lane
            require(dep in seen, "order.lane" if internal else "order.dependency", rid, dep, previous.get(lane))
        previous[lane] = rid
        seen.add(rid)


def exclusion(work, ids):
    """A lock is local to one CTest. Permit either order, never an overlap."""
    held, schedule = {}, {}
    for rid in ids:
        row = work.rows[rid]
        key = row["identity"]
        if key["kind"] not in ("driver", "complete"):
            continue
        lane = key["lane"]
        preset, suite = lane.split("/")
        if key["kind"] == "driver":
            for lock in row["request"]["inputs"]["properties"].get("RESOURCE_LOCK", []):
                slot = preset, lock
                require(slot not in held, "order.lock", rid, "free", held.get(slot))
                held[slot] = lane
                schedule.setdefault(preset, {}).setdefault(lock, []).append(suite)
        else:
            for slot, owner in list(held.items()):
                if owner == lane:
                    del held[slot]
    require(not held, "order.unfinished", work.name)
    return schedule


def inventory(work, archive, section, validate):
    """Membership dominates all secondary differences caused by a joint omission."""
    fingerprints = {}
    problems = []
    duplicates = []
    label = "terminal" if section == "execution" else section
    for raw in archive.lines(section):
        record = parse(raw, section)
        require(type(record) is dict and type(record.get("id")) is str, label+".record", section)
        rid = record["id"]
        require(rid in work.rows, label+".extra", rid)
        if rid in fingerprints:
            duplicates.append(Rejected(label+".duplicate", rid).record)
            continue
        fingerprints[rid] = sha(raw)
        try:
            validate(work.rows[rid], record)
        except Rejected as error:
            problems.append(error.record)
    missing = [rid for rid in work.rows if rid not in fingerprints]
    if missing or duplicates:
        findings = [Rejected(label+".missing", rid, work.rows[rid]["identity"]).record for rid in missing]
        raise Discrepancies(duplicates + findings + problems, len(missing))
    if section != "manifest":
        order(work, fingerprints)
    if problems:
        raise Discrepancies(problems)
    return fingerprints


class Discrepancies(Exception):
    def __init__(self, findings, missing=0):
        super().__init__(findings[0]["rule"])
        self.findings = findings
        self.missing = missing


class Verifier:
    def __init__(self, work):
        self.failures = []
        self.watchdogs = {}
        self.blocked = {}
        self.views = views(work)
        self.work = work
        self.producers = {lane: sha(encode(facts)) for lane, facts in work.lanes.items()}
        self.archives = {r["id"]: r["request"]["inputs"]["archive"] for r in work.rows.values()
                         if r["identity"]["kind"] == "ctest"}

    def plan(self, row, current):
        fields(current, PLAN, "plan.fields", row["id"])
        identity(row, current["identity"])
        request(row, current["request"], self.work.argv_digest)

    def execution(self, row, current):
        rid = row["id"]
        fields(current, EXECUTION, "execution.fields", rid)
        digest(current["producer"], rid)
        equal(self.producers[row["identity"]["lane"]], current["producer"], "execution.producer", rid)
        actual = current["actual"]
        require(type(actual) is list, "execution.requests", rid)
        if rid in self.blocked:
            equal([], actual, "execution.unplanned", rid)
            want = logical(dict(blocked_by=self.blocked[rid]), outcome="not-started")
            policy = dict(acquisition="not-started", retirement="inapplicable")
            effective = dict(row, expect=want, disposition=policy, artifacts=[])
            terminal(effective, current["terminals"], {}, self.failures, self.watchdogs)
            return

        if "argv" in row["request"]:
            require(actual, "execution.missing", rid)
            require(len(actual) == 1, "terminal.extra", rid)
            request(row, actual[0], self.work.argv_digest)
        else:
            equal([], actual, "execution.unplanned", rid)
        terminal(row, current["terminals"], self.views.get(rid, {}), self.failures, self.watchdogs)
        # Only the validated enclosing status can change what its consumers
        # owe. Order, inventory, summary and JUnit must still agree before
        # any failure can receive a complete verdict.
        if row["identity"]["kind"] == "command-complete" and current["terminals"][0]["primary"]["status"]:
            self.blocked.update(stage_conditions.blocked_by(self.work, rid))

    def manifest(self, row, current):
        rid = row["id"]
        fields(current, MANIFEST, "manifest.fields", rid)
        equal(self.plan_hashes[rid], digest(current["plan"], rid), "manifest.plan", rid)
        equal(self.evidence_hashes[rid], digest(current["execution"], rid), "manifest.execution", rid)
        files = current["files"]
        require(type(files) is list, "manifest.files", rid)
        if rid in self.blocked:
            equal([], files, "manifest.files", rid)
            return
        expected = [a["path"] for a in row["artifacts"]] + list(self.views.get(rid, {}))
        if rid in self.archives:
            expected.append(self.archives[rid])
        require(len(files) <= len(expected), "manifest.files", rid, expected, len(files))
        cursor = 0
        for entry in files:
            fields(entry, ("path", "size", "sha256"), "manifest.entry", rid)
            path = relative(entry["path"], rid)
            require(path not in self.declared, "file.duplicate", rid)
            require(path in expected[cursor:], "file.path", rid, expected[cursor:], path)
            cursor = expected.index(path, cursor) + 1
            digest(entry["sha256"], rid)
            require(type(entry["size"]) is int and entry["size"] >= 0, "file.size", rid)
            self.declared[path] = rid, entry

    def products(self, root, snapshots):
        # Walk *expected* artifacts. The manifest cannot reduce the read set.
        sizes = {}
        for row in self.work.rows.values():
            rid = row["id"]
            mirrors = self.views.get(rid, {})
            paths = [item["path"] for item in row["artifacts"]] + list(mirrors)
            if rid in self.archives:
                paths.append(self.archives[rid])
            for path in paths:
                if rid in self.blocked:
                    root.require_absent(path, rid)
                    continue
                raw = root.read(path, rid)
                require(path in self.declared, "manifest.files", rid, path)
                owner, item = self.declared[path]
                equal(rid, owner, "file.owner", rid)
                equal(len(raw), item["size"], "file.size", rid)
                require(sha(raw) == item["sha256"], "file.digest", rid)
                if rid not in self.archives:
                    original = mirrors[path] if path in mirrors else self.work.artifacts[path]
                    require(raw == original, "file.content", rid, original, raw)
                sizes[path] = len(raw)
                if snapshots is not None:
                    target = snapshots / path
                    target.parent.mkdir(exist_ok=True, parents=True)
                    with target.open("xb") as output:
                        output.write(raw)
        root.finish()
        return sizes

    def read(self, root, snapshots):
        journal = Journal(root)
        context(self.work, journal.one("context"))
        self.plan_hashes = inventory(self.work, journal, "plan", self.plan)
        self.evidence_hashes = inventory(self.work, journal, "execution", self.execution)
        self.lock_order = exclusion(self.work, self.evidence_hashes)
        stage_conditions.supported(self.work, self.watchdogs)
        self.declared = {}
        inventory(self.work, journal, "manifest", self.manifest)
        counts = Counter(row["identity"]["kind"] for row in self.work.rows.values())
        summary = journal.one("summary")
        expected = dict(result="failed" if self.failures else "passed",
                        occurrences=len(self.work.rows), terminals=len(self.work.rows),
                        kinds=dict(counts), files=len(self.declared), bytes=sum(x["size"] for _, x in self.declared.values()),
                        sha256={name: value for name, value in journal.hashes.items() if name != "summary.json"})
        equal(expected, summary, "summary.counts", "archive")
        sizes = self.products(root, snapshots)
        return journal, sizes
