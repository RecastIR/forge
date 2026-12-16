"""Independently join definitions and observations, one bounded profile at a time."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
from io import BytesIO
from zipfile import ZipFile

from bindings import files_under, relocated, revision
from wire import CASES, LIMITS, MIB, SOURCES, compressed, encode, file, lines, load, need, parse, sha


@dataclass(slots=True)
class Occurrence:
    rid: str
    lane: str
    kind: str
    label: str
    job: str
    after: list
    acquisition: str
    outcome: str
    seconds: int | None
    cleanup: int
    streams: dict
    files: dict
    props: dict
    source: str | None
    content: dict
    requested: bool
    raw_request: str
    plan_hash: str
    execution_hash: str = ""

    @property
    def launched(self):
        return self.acquisition == "acquired"

    @property
    def driver(self):
        return self.lane.removesuffix("-calls")


def physical(acquisition, request, actual, rid):
    need(len(actual) == int(acquisition == "acquired"), "acquisition.state "+rid)
    if actual:
        need(sha(encode(actual[0])) == request, "actual.request "+rid)


def files_for(row, manifest, directory, seen):
    sizes = {}
    for entry in manifest:
        name = entry["path"]
        need(name not in seen and name in row.files, "file.owner "+row.rid)
        path = directory/name
        need(path.is_relative_to(directory) and path.resolve(strict=True) == path, "file.path "+row.rid)
        data = file(path)
        sizes[name] = len(data)
        need(entry["sha256"] == sha(data) and len(data) == entry["size"], name)
        seen[name] = len(data)
    need(sizes == row.files, "file.handoff "+row.rid)


def definitions(records, profile):
    plan = "witness" if profile == "watchdog" else profile
    expected = compressed(records/plan/"expected.jsonl.gz", SOURCES["streams"][plan]["expected"])
    handoff = compressed(records/profile/"handoff.jsonl.gz", SOURCES["streams"][profile]["handoff"])
    context, head = next(expected), next(handoff)
    need(context == head["context"] and head["schema"] == "q5a-handoff-v2" and
         context["profile"] == head["profile"] == plan, "lane context")
    lanes = context["lanes"]
    for name, lane in lanes.items():
        subject = lane["subject"]
        need(lane["preset"]+"/"+lane["suite"] == name and lane["attempt"] == 1 and
             lane["run"] == "synthetic-"+subject and lane["revision"] == revision(subject) and
             lane["tree"] == SOURCES["roles"][subject]["tree"], "lane identity "+name)

    rows, withheld = {}, set()
    delta = defaultdict(Counter)
    offsets = Counter()
    for ref, item in zip(expected, handoff, strict=True):
        key, request = ref["identity"], ref["request"]
        rid, lane = ref["id"], key["lane"]
        need(rid == lane+"#"+str(offsets[lane]) and rid not in rows, "ordinal "+rid)
        offsets[lane] += 1
        need(all(dep in rows for dep in request["after"]), "dependency "+rid)
        need(all(item[k] == ref[k] for k in ("id","identity","owner","policy")), "identity "+rid)
        need(all(item[k] == request[k] for k in ("inputs","after","reference","transient")) and
             item["command"] == request.get("argv_sha256") and item["condition"] == request["branch"]
             and item["cwd"] == request.get("cwd") and item["deadline_s"] == request.get("deadline_s"),
             "binding "+rid)
        for dep in request["after"]:
            if dep.endswith("/ctest#0") and key["kind"] != "command-complete":
                need(dep[:-1]+"1" in request["after"], "premature consumption "+rid)
        if profile == "watchdog" and any(dep == "dev/ctest#1" or dep in withheld for dep in request["after"]):
            withheld.add(rid)
        blocked = rid in withheld
        policy, want = ref["disposition"], ref["expect"]
        acquisition = "not-started" if blocked else policy["acquisition"]
        outcome = "not-started" if blocked else want["outcome"]
        streams = {} if blocked else {k: len(want[k])//2 if want[k] is not None else None
                                      for k in ("stdout","stderr") if k in want}
        need((item["acquisition"],item["expected"],item["streams"]) == (acquisition,outcome,streams),
             "disposition "+rid)
        need((acquisition == "acquired") == ("argv" in request and not blocked), rid)
        cleanup = policy.get("max_cleanup_ns", 0) if not blocked else 0
        need(cleanup == (LIMITS["command_cleanup_ns"] if acquisition == "acquired" else 0), "cleanup "+rid)
        need(not blocked or not item["files"], "blocked files "+rid)
        for artifact in ref["artifacts"] if not blocked else ():
            need(item["files"].get(artifact["path"]) == artifact["size"], "artifact "+rid)
        inputs = request["inputs"]
        properties = inputs["properties"] if key["kind"] == "driver" else {}
        product = inputs.get("executable")
        if not product and len(inputs.get("products", {})) == 1:
            product, = inputs["products"].values()
        delivery = {k: ref[k] for k in ("id","identity","request")}
        row = Occurrence(rid, lane, key["kind"], key["label"], lanes[lane]["producer"],
                         request["after"], acquisition, outcome, request.get("deadline_s"), cleanup,
                         streams, item["files"], properties, product if isinstance(product,str) else None,
                         {k:sha(bytes.fromhex(want[k])) for k in streams if want[k] is not None},
                         "argv" in request, sha(encode(request)), sha(encode(delivery)))
        rows[rid] = row
        shape = delta[lanes[lane]["preset"]]
        if lane.endswith("/guest_jump") and row.kind in ("method","subtest","assertions"):
            shape[row.kind] += 1
        if row.kind.startswith("byte-"):
            need(profile == "jump" and row.launched and lane.endswith("/guest_jump"), "delta "+rid)
            shape[row.kind] += 1
            if row.kind == "byte-return":
                size = len(bytes.fromhex(want["stdout"]).splitlines())
                shape["values"] += size
                shape["batch-"+str(size)] += 1
            if row.kind == "byte-refusal":
                need(want["status"] == 1, "refusal "+rid)
            if row.kind == "byte-trap":
                need(outcome == "signal" and want["status"] == -5, "trap "+rid)
        if row.kind in ("regenerated","recovered","edge-attempt","recovery","omission","control"):
            shape[row.kind] += 1
        if row.kind == "recovered":
            need(sum(want["effects"]["entries"]) == 427, "recovery "+rid)
    need(set(offsets) == set(lanes), "missing lane")
    return rows, context, head, withheld, {k:dict(v) for k,v in delta.items() if v}


def membership(rows, raw, seen, ordered):
    item = parse(raw)
    rid = item["id"]
    need(rid in rows and rid not in seen, "journal membership "+rid)
    row = rows[rid]
    if ordered:
        need(all(dep in seen for dep in row.after), "journal order "+rid)
    seen.add(rid)
    return item, row


def inspect_terminal(row, record, blocked, watchdog):
    rid = row.rid
    terminal, = record["terminals"]
    physical(row.acquisition, row.raw_request, record["actual"], rid)
    need(terminal["acquisition"][-1] == row.acquisition, "terminal.acquisition "+rid)
    sizes = {}
    if terminal["streams"] is not None:
        for name in ("stdout","stderr"):
            stream = terminal["streams"][name]
            sizes[name] = None if stream is None else stream["size"]
            if stream is not None:
                payload = bytes.fromhex(stream["hex"])
                need(len(payload) == stream["size"] and stream["eof"] is True and
                     sha(payload) == stream["sha256"] == row.content[name], "stream bytes "+rid)
    need(sizes == row.streams, "terminal.streams "+rid)
    if rid in blocked:
        need(terminal == {"acquisition":["planned","not-started"],
             "effects":{"blocked_by":"dev/ctest#1"}, "primary":{"outcome":"not-started","status":None},
             "streams":None, "retirement":None,"publication":[]}, "blocked.terminal "+rid)
    if watchdog and rid == "dev/native_console#0":
        need(terminal["primary"]["outcome"] == "watchdog" and terminal["retirement"]["exit"] == -9
             and terminal["retirement"]["primary_ns"] == 180_000_000_000, "watchdog primary")
    if rid in ("dev/native_console#1580","dev/native_console#1581"):
        expected = 0 if row.kind=="build" else 125
        need(terminal["primary"]["status"] == terminal["retirement"]["exit"] == expected, "focal status")
    if row.kind == "ctest":
        need(terminal["effects"]["exit"] == (8 if watchdog else 0), "ctest result")
    if row.kind == "command-complete":
        need(terminal["primary"]["status"] == terminal["retirement"]["exit"] == (2 if watchdog else 0),
             "enclosing result")


def journal(directory, records, profile, rows, context, head, blocked, verdict):
    archive = file(directory/"receipts.zip", 32*MIB)
    need(archive == file(records/profile/"observed.zip", 32*MIB) and
         verdict["archive"] == {"size":len(archive),"sha256":sha(archive)} and
         head["journal_bytes"] == len(archive), "journal identity")
    lane_hash = {key:sha(encode(value)) for key,value in context["lanes"].items()}
    owners, sizes = {}, {}
    held = {}
    with ZipFile(BytesIO(archive)) as z:
        members = ["context.json","plan.jsonl","execution.jsonl","manifest.jsonl","summary.json"]
        need(z.namelist() == members and head["observed_members"] == verdict["bytes_by_section"], profile)
        for name, cap in zip(members, (1,64,96,24,1), strict=True):
            seen = set()
            h = hashlib.sha256()
            need(z.getinfo(name).file_size == head["observed_members"][name] <= cap*MIB, name)
            with z.open(name) as stream:
                for raw in lines(stream, limit=cap*MIB):
                    h.update(raw)
                    if name == "context.json":
                        need(parse(raw) == context, name)
                    elif name == "summary.json":
                        need(parse(raw)["occurrences"] == len(rows), name)
                    else:
                        item, row = membership(rows, raw, seen, name != "manifest.jsonl")
                        if name == "plan.jsonl":
                            need(sha(raw[:-1]) == row.plan_hash, "plan "+row.rid)
                        elif name == "execution.jsonl":
                            row.execution_hash = sha(raw[:-1])
                            need(item["producer"] == lane_hash[row.lane], "producer "+row.rid)
                            inspect_terminal(row, item, blocked, profile == "watchdog")
                            preset, suite = row.lane.split("/")
                            for key in row.props.get("RESOURCE_LOCK", []):
                                need((preset,key) not in held, "owner overlap "+row.rid)
                                held[preset,key] = suite
                                owners.setdefault(preset,{}).setdefault(key,[]).append(suite)
                            if row.kind == "complete":
                                held = {k:v for k,v in held.items() if (k[0],v) != (preset,suite)}
                        else:
                            need((item["plan"],item["execution"]) == (row.plan_hash,row.execution_hash),
                                 "manifest "+row.rid)
                            files_for(row, item["files"], directory, sizes)
            need(h.hexdigest() == verdict["observations"][name], name)
            if name.endswith(".jsonl"):
                need(len(seen) == len(rows), "missing "+name)
    need(not held and owners == verdict["owners"]["locks"], "owner order")
    need(sizes == load(records/profile/"file-sizes.json") and sha(encode(sizes)) == verdict["file_sizes"],
         "file inventory")
    need(set(sizes) | {"receipts.zip"} == files_under(directory, len(sizes)+1), "delivered files")
    return len(sizes), sum(sizes.values()), len(archive)


def selection(rows, scope, verdict, index):
    drivers = {k.lane:k for k in rows.values() if k.kind == "driver"}
    need(set(drivers) == set(scope["drivers"]), "driver coverage")
    counts = Counter()
    outer = Counter()
    fixture_uses = Counter()
    for lane,row in drivers.items():
        preset, name = lane.split("/")
        counts[preset] += 1
        if scope["drivers"][lane]["verified_extent"] == "registration, selection, driver and completion only":
            outer[preset] += 1
        need(row.seconds == row.props.get("TIMEOUT"), "source window "+row.rid)
        if name in LIMITS["partitions_s"]:
            need(row.seconds == LIMITS["partitions_s"][name], lane)
        for expected in row.props.get("FIXTURES_REQUIRED", []):
            parents = [rows[key] for key in row.after]
            need(any(r.kind == "complete" and r.lane == preset+"/fixtures" for r in parents)
                 and any(r.kind == "shared" and r.label == expected for r in parents), "fixture close "+lane)
            fixture_uses[preset] += 1
    need(counts == {"dev":89,"sanitize":89,"release":7,"xcode-debug":2,"xcode-release":2}, "CTest")
    need(fixture_uses == {"dev":39,"sanitize":39,"release":3,"xcode-debug":1,"xcode-release":1}, "fixtures")
    for preset in counts:
        labels = [lane.split("/")[1] for lane in drivers if lane.startswith(preset+"/")]
        stage = index["derived"][preset+"/ctest"]
        need(set(labels) == set(stage["selected"]) and len(labels) == len(stage["selected"]), preset)
        need(not rows[preset+"/ctest#0"].launched and rows[preset+"/ctest#1"].launched, "double close")
    differential = verdict["owners"]["differential"]
    for config,host in (("debug","macos-sanitize"),("release","macos-dev")):
        need(differential[config] == {"blocked":2,"configurations":4,"passed":82,"reference_only":16},
             "paired cases")
        calls = Counter(r.lane for r in rows.values() if r.kind == "differential-call"
                        and r.lane.startswith(config+"/") and r.job == host and r.launched)
        need(set(calls) == {config+"/worker-"+str(n) for n in range(1,5)}
             and sum(calls.values()) == 586, "worker partition")
    need(differential["negative"] == 26 and sum(r.kind == "negative-call" for r in rows.values()) == 449,
         "negative stage")
    need(len(verdict["owners"]["gate"]["selections"]) == 24, "gate")
    return dict(drivers=dict(counts), outer_only=dict(outer), fixture_consumers=dict(fixture_uses))


def subjects(rows, profile, delta):
    if profile == "parent":
        old = dict(recovery=28, method=22, subtest=75, assertions=22)
        need(delta == {"dev":old, "sanitize":old,
                       "comparison":{"control":52,"omission":13}}, "parent comparisons")
    else:
        demand = dict(LIMITS["jump_calls"], regenerated=1, recovered=2, recovery=29, values=424)
        demand.update(method=25, subtest=114, assertions=25)
        demand.update({"edge-attempt":5,"batch-104":4,"batch-2":4})
        need(sum(LIMITS["jump_calls"].values())==87,"direct calls")
        need(delta == {"dev":demand,"sanitize":demand, "release":{"regenerated":1},
                       "xcode-debug":{"regenerated":1},"xcode-release":{"regenerated":1}}, "jump delta")
    active = [r.job for r in rows.values() if r.kind == "job" and r.acquisition == "in-process"]
    need(len(active) == (16 if profile == "parent" else 14), "workflow filters")
    return sorted(active)


def reconcile(inputs, profile):
    records = inputs.records
    rows, context, head, blocked, delta = definitions(records, profile)
    verdict = load(records/(profile+".json"))
    subject = context["profile"]
    index = load(records/subject/"index.json")
    scope = load(records/subject/"scope.json")
    need(verdict["profile"] == subject and verdict["accepted"] == (profile != "watchdog")
         and verdict["qualification"] == "denied" and not verdict["claim_clearance"]
         and verdict["completeness"] == "complete" and verdict["settlement"] == "simulated-confirmed"
         and verdict["expectation"] == index["commitment"] == SOURCES["streams"][subject]["expected"]
         and index["rows"] == len(rows) and verdict["occurrences"] == len(rows)
         and scope["scope"] == subject, "receipt "+profile)

    relocated(inputs.bundles)
    totals = journal(inputs.bundles/profile, records, profile, rows, context, head, blocked, verdict)
    relocated(inputs.bundles)
    measured = [len(rows),sum(r.launched for r in rows.values()),*totals]
    need(measured == LIMITS["projection"][profile], "population "+profile)
    result = dict(subject=subject, projection=measured, commitments=SOURCES["streams"][profile],
                  lanes=len(context["lanes"]), acquisition=dict(Counter(r.acquisition for r in rows.values())),
                  streams=sum(sum(n or 0 for n in r.streams.values()) for r in rows.values()),
                  members=head["observed_members"], authority="none", verdict=sha(encode(verdict)+b"\n"))
    exported = {name: (records/profile/name).stat().st_size
                for name in sorted(files_under(records/profile,10))}
    need(exported["observed.zip"] == measured[4], "replica")
    result.update(storage=dict(delivery_bytes=sum(measured[3:]), export=exported,
                  verdict_bytes=(records/(profile+".json")).stat().st_size,
                  retained_bytes=sum(measured[3:])+sum(exported.values())+(records/(profile+".json")).stat().st_size,
                  uncompressed_members=sum(head["observed_members"].values()),
                  unknown=["native_outputs","transients","custody"]),
                  terminal=dict(semantic=verdict["semantic"], completeness=verdict["completeness"],
                                settlement=verdict["settlement"], clearance=False))
    if profile in ("parent","jump"):
        result.update(selection(rows,scope,verdict,index))
        if profile == "parent":
            need(all(result["outer_only"][p] == 66 for p in ("dev","sanitize")), "coverage depth")
        comparisons = Counter(r.kind for r in rows.values() if r.lane.startswith("comparison/"))
        need(comparisons == ({"control":52, "rebase":104, "omission":13, "omission-image":10,
              "omission-contract":9, "original-binding":8, "control-observer":2}
              if profile=="parent" else {}), "comparison roles")
        result.update(delta=delta, comparison=dict(comparisons),jobs=subjects(rows,profile,delta),
                      locks=verdict["owners"]["locks"], owner_reports={})
        for name in ("cpu3c-independent.json","cpu3c-failure-control.json"):
            report = file(records/profile/name)
            result["owner_reports"][name] = dict(size=len(report),sha256=sha(report))
        need(verdict["owners"]["pilot"]["control"]["exit"] == 2, "owner negative")
    if profile == "watchdog":
        affected = [r for r in rows.values() if r.rid in blocked]
        withheld = Counter(r.kind for r in affected if r.requested)
        count = sum(r.launched for r in affected)
        need(len(blocked) == 72 and count == 0 and withheld == {"differential-call":39,"negative-call":8},
             "blocked requests")
        discrepancy, = verdict["discrepancies"]
        need([discrepancy["occurrence"],discrepancy["rule"]] == CASES["witness"]["terminal"]
             and verdict["semantic"] == "failed" and not verdict["owners"]["differential"], "watchdog")
        result.update(blocked=[r.rid for r in affected], withheld=dict(withheld), launched_blocked=count,
                      semantic=verdict["semantic"], completeness=verdict["completeness"],
                      settlement=verdict["settlement"], clearance=verdict["claim_clearance"])
    return rows, result


def contradictory(inputs, rows, watchdog):
    """The sealed earlier failure has the right plan but consumed a blocked stage."""
    raw = file(inputs.negatives/"witness/receipts.zip",32*MIB)
    amendment = load(inputs.evidence.parent/"applicability.json")
    need(sha(raw) == amendment["original_watchdog_sha256"], "contradiction digest")
    blocked = set(watchdog["blocked"])
    contradictions = {}
    launches = 0
    with ZipFile(BytesIO(raw)) as z:
        summary = parse(z.read("summary.json"))
        for member, digest in summary["sha256"].items():
            need(sha(z.read(member)) == digest, member)
        seen = set()
        with z.open("plan.jsonl") as stream:
            for line in lines(stream):
                item, row = membership(rows,line,seen,True)
                need(sha(line[:-1]) == row.plan_hash, "different plan")
        need(len(seen) == 730, "contradictory membership")
        seen.clear()
        with z.open("execution.jsonl") as stream:
            for line in lines(stream):
                item, row = membership(rows,line,seen,True)
                terminal, = item["terminals"]
                if row.rid == "dev/ctest#1":
                    need(terminal["primary"]["status"] == terminal["retirement"]["exit"] == 2, "failed close")
                if row.rid in blocked:
                    state = terminal["acquisition"][-1]
                    launches += len(item["actual"])
                    need(len(item["actual"]) == int(state == "acquired"), row.rid)
                    if state == "not-started":
                        # The original uncovered worker has a different reason.
                        need(row.rid == "release/worker-2#0" and terminal["effects"] ==
                             {"reason":None,"status":"uncovered"}, "nonstart reason")
                    contradictions[row.rid] = state
        counts = Counter(contradictions.values())
        need(len(seen) == 730 and set(contradictions) == blocked and launches == 47 and
             counts == {"acquired":47,"in-process":23,"not-started":1,"refused":1},
             "post-watchdog dispositions")
    first = next(key for key in rows if key in contradictions)
    partial = load(inputs.partial/"records/jump.json")
    need([first,"acquisition.state"] == CASES["witness"]["contradiction"] and
         partial["discrepancies"][0]["rule"] == CASES["witness"]["unsupported"], "failure applicability")
    return dict(first=first, rule="acquisition.state", violations=len(contradictions), states=dict(counts),
                launched=launches, zip_sha256=sha(raw),
                unsupported=partial["discrepancies"][0], completeness="incomplete", settlement="unknown")
