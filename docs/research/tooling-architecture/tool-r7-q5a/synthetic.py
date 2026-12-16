"""Emit private, entirely simulated observations. No import of the receipt reader.

All delivery is through serialized files. This writer may intentionally submit
a different plan and independently reseal its dependent statements.
"""
from collections import Counter, defaultdict, deque
from io import BytesIO
import json
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from retained import views
from origins import check, encode, imports, sha


def interleave(rows):
    """FIFO ready list. Mix workers without skipping any prerequisites."""
    pending = {}
    children = defaultdict(list)
    ready = deque()
    completed = {r["identity"]["lane"]: rid for rid, r in rows.items() if r["identity"]["kind"] == "complete"}
    last = {}
    for rid, row in rows.items():
        edges = row["request"]["after"].copy()
        key = row["identity"]
        if key["kind"] == "driver":
            for lock in row["request"]["inputs"]["properties"].get("RESOURCE_LOCK", []):
                slot = key["lane"].split("/")[0], lock
                if slot in last:
                    edges.append(last[slot])
                last[slot] = completed[key["lane"]]
        pending[rid] = len(edges)
        for edge in edges:
            children[edge].append(rid)
        if not edges:
            ready.append(rid)
    while ready:
        rid = ready.popleft()
        yield rid
        for child in children[rid]:
            pending[child] -= 1
            if pending[child] == 0:
                ready.append(child)
    check(not any(pending.values()), "fixture graph")


def application_output(rows, omit):
    for row in rows:
        if row["id"] == omit:
            continue
        key = row["identity"]
        if key["kind"] == "method":
            cls, method = key["label"].split(".")
            yield f"{method} ({cls}) ... ok"
        elif key["kind"] == "dispatch":
            yield key["label"]
        elif key["kind"] == "stricmp":
            yield encode(row["expect"]["effects"]).decode()
    yield "complete " + rows[0]["identity"]["lane"]


def process_stream(work, rows, output, group):
    from process_inventory import PREFIX, RETIREMENT, digest
    lane = rows[0]["identity"]["lane"]
    command = rows[0]["request"]["argv"]
    lines = output.text.splitlines()
    path = "memory-events.json"
    if group == "process":
        path = "retirement/manifest.json"
        manifest = work.artifacts[lane+"/"+path]
        data = json.loads(manifest)
        original = command[4].rsplit("/", 1)[0]+"/exec-retirement/run-q5a/manifest.json"
        inserted = ["EXEC_RETIREMENT " + work.artifacts[lane+"/retirement/"+name].decode().removesuffix("\n")
                    for name in data["records"]]
        marker = dict(complete=data["complete"], path=original, records=len(inserted), sha256=sha(manifest))
        inserted.append("EXEC_RETIREMENT_MANIFEST " + json.dumps(marker, sort_keys=True))
        pos, = [i for i, line in enumerate(lines) if json.loads(line.removeprefix(PREFIX))[:2] == ["passed", RETIREMENT]]
        lines[pos:pos] = inserted
    terminal = json.loads(lines[-1].removeprefix(PREFIX))
    terminal[-1].update(command=digest(command), artifact=sha(work.artifacts[lane+"/"+path]))
    lines[-1] = PREFIX + encode(terminal).decode()
    output.text = "\n".join(lines) + "\n"


def reports(work, folder, omit=None):
    lanes = defaultdict(list)
    for row in work.rows.values():
        lanes[row["identity"]["lane"]].append(row)
    with imports(folder / "parent"):
        import process_evidence_fixtures as source
        from process_inventory import GROUPS
        for row in work.rows.values():
            if row["identity"]["kind"] != "ctest":
                continue
            spec = row["request"]["inputs"]
            preset = row["identity"]["label"]
            names = list(spec["names"])
            if omit == row["id"]:
                names.pop()
            doc = ET.Element("testsuite", name=preset, tests=str(len(names)), failures="0", skipped="0", errors="0")
            for name in names:
                lane = preset + "/" + name
                run = work.lanes[lane]["run"]
                case = ET.SubElement(doc, "testcase", name=name, time="1", status="run")
                source.add_stream(case, preset, run)
                output = case.find("system-out")
                if lane + "-calls" in work.lanes and name in ("native", "codegen", "differential"):
                    final = lanes[lane+"-calls"][-1]
                    if output is None:
                        output = ET.SubElement(case, "system-out")
                    output.text = work.artifacts[final["artifacts"][0]["path"]].decode()
                elif output is None:
                    output = ET.SubElement(case, "system-out")
                    output.text = "\n".join(application_output(lanes[lane], omit)) + "\n"
                elif name in GROUPS:
                    process_stream(work, lanes[lane], output, GROUPS[name])
                else:
                    output.text += "\n"
                ET.SubElement(case, "system-err")
            yield row["id"], spec["archive"], ET.tostring(doc, encoding="utf-8") + b"\n"


def stream(value):
    if value is None:
        return None
    raw = bytes.fromhex(value)
    return dict(hex=value, size=len(raw), sha256=sha(raw), eof=True)


def result(row, producer, mirrors):
    rid, spec, want = row["id"], row["request"], row["expect"]
    action = row["disposition"]["acquisition"]
    events = ["planned", action]
    retirement = streams = None
    if "argv" in spec:
        events.insert(1, "constructing")
        timeout = want["outcome"] == "timeout"
        start = spec["deadline_s"] * 10**9 if timeout else 1
        steps = ["stop", "kill"] if timeout else []
        steps += ["settled", "seal", "reap", "absence", "close", "release"]
        retirement = dict(primary_ns=start, cleanup_ns=start+12, exit=-9 if timeout else want["status"],
                          absence=True, status="confirmed", events=steps)
    if "stdout" in want:
        streams = dict(routing=want["routing"], stdout=stream(want["stdout"]), stderr=stream(want["stderr"]))
    terminal = dict(acquisition=events, primary=dict(outcome=want["outcome"], status=want.get("status")),
                    streams=streams, retirement=retirement, effects=want["effects"],
                    publication=[a["path"] for a in row["artifacts"]] + list(mirrors))
    return dict(id=rid, producer=producer, actual=[spec] if "argv" in spec else [], terminals=[terminal])


def plan(row):
    return dict(id=row["id"], identity=row["identity"], request=row["request"])


def member(archive, name, data):
    archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED, compresslevel=1)
    return sha(data)


def inventory(row, files, hashes, reports, mirrors):
    rid = row["id"]
    names = [entry["path"] for entry in row["artifacts"]] + list(mirrors)
    if rid in reports:
        names.append(reports[rid])
    entries = [dict(path=name, size=len(files[name]), sha256=sha(files[name])) for name in names]
    return dict(id=rid, plan=hashes["plan"][rid], execution=hashes["execution"][rid], files=entries)


class Submission:
    """The positive writer. Negative fixtures override individual producer observations."""
    def __init__(self, work, folder, *, mixed=True, omit=None):
        self.work = work
        self.context = work.context()
        self.files = work.artifacts.copy()
        self.views = views(work)
        for files in self.views.values():
            self.files.update(files)
        self.reports = {}
        for rid, path, raw in reports(work, folder, omit):
            self.files[path] = raw
            self.reports[rid] = path
        self.ids = list(interleave(work.rows) if mixed else work.rows)
        self.orders = {name: self.ids for name in ("plan", "execution", "manifest")}
        self.hashes = defaultdict(dict)
        self.omit = omit
        self.outcome = "passed"

    def record(self, section, rid):
        row = self.work.rows[rid]
        if section == "plan":
            return plan(row)
        if section == "execution":
            return result(row, self.producers[row["identity"]["lane"]], self.views.get(rid, {}))
        return inventory(row, self.files, self.hashes, self.reports, self.views.get(rid, {}))

    def serialize(self, name, data):
        return data

    def journal(self):
        storage = BytesIO()
        self.producers = {k: sha(encode(v)) for k, v in self.context["lanes"].items()}
        with ZipFile(storage, "w") as archive:
            seals = {}
            occurrences = terminals = count = size = 0
            kinds = Counter()
            seals["context.json"] = member(archive, "context.json", self.serialize("context", encode(self.context)+b"\n"))
            for section in ("plan", "execution", "manifest"):
                buf = BytesIO()
                for rid in self.orders[section]:
                    record = self.record(section, rid)
                    if record is None:
                        continue
                    if section == "plan":
                        occurrences += 1
                        kinds[record["identity"]["kind"]] += 1
                    elif section == "execution":
                        terminals += len(record["terminals"])
                    else:
                        count += len(record["files"])
                        size += sum(f["size"] for f in record["files"])
                    raw = encode(record)
                    if section != "manifest":
                        self.hashes[section][rid] = sha(raw)
                    buf.write(raw)
                    buf.write(b"\n")
                name = section + ".jsonl"
                seals[name] = member(archive, name, self.serialize(section, buf.getvalue()))
            self.summary = dict(result=self.outcome, kinds=dict(kinds), occurrences=occurrences, terminals=terminals,
                                files=count, bytes=size, sha256=seals)
            member(archive, "summary.json", self.serialize("summary", encode(self.summary)+b"\n"))
        return storage.getvalue()

    def write(self, path):
        path.mkdir()
        for name, raw in self.files.items():
            dst = path / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(raw)
        (path / "receipts.zip").write_bytes(self.journal())
