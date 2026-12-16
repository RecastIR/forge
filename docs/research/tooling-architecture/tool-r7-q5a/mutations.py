"""Test-only single-property changes, with new producer-side seals."""
from collections import Counter, defaultdict
from copy import deepcopy
from io import BytesIO
import json
import os
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from origins import check, encode, sha
from synthetic import Submission, stream


WATCHDOG = {"watchdog-clean", "green-make", "stale-make-retirement", "green-xml", "post-watchdog",
            "blocked-release", "blocked-negative", "blocked-acquisition", "blocked-result", "blocked-cleanup",
            "blocked-stream", "blocked-effects", "blocked-publication", "blocked-product", "blocked-stray",
            "missing-block", "sanitize-launch", "sanitize-partial"}
DROP = {"joint-omission", "missing-byte-trap", "missing-fixture", "skip-reference-only",
        "missing-setup", "missing-teardown", "missing-harness", "lift-launch"}
LOST = {"missing-modified-ir", "missing-closed-loop", "missing-nested-result", "lift-previous",
        "missing-trace", "missing-observed-ir"}
CONTEXT = {"wrong-revision", "wrong-tree", "wrong-run", "wrong-attempt", "wrong-producer",
           "bool-attempt", "unsupported-generation"}
ENTRY = {"duplicate-owner", "wrong-size", "path-traversal", "repeated-path", "malformed-sha"}


class Mutation(Submission):
    def __init__(self, work, folder, case):
        self.key = key = case["id"].split(".")[1]
        self.target = rid = case["occurrence"]
        self.other = case.get("other")
        super().__init__(work, folder, omit=rid if key in DROP or key == "partial-green-xml" else None)
        self.row = work.rows.get(rid)
        self.changed = False
        self.deletions = set()
        self.blocked = set()
        self.context = deepcopy(self.context)
        if key in DROP:
            self.changed = True
            self.ids.remove(rid)
            self.deletions.update(a["path"] for a in self.row["artifacts"])
            self.deletions.update(self.views.get(rid, {}))
            self.relink = self.links()
        elif key == "partial-green-xml":
            self.changed = True
        elif key == "duplicate-replaces":
            self.ids[self.ids.index(self.other)] = rid
            self.changed = True
        elif key in ("orphan", "reorder", "lock-overlap", "fixture-close", "outside-producer", "before-packages",
                     "premature-close", "premature-consumer"):
            # Leave the plan intact. Submit a bad order of actual terminals.
            ids = self.orders["execution"] = self.ids.copy()
            ids.remove(rid)
            ids.insert(ids.index(self.other), rid)
            self.changed = True
        elif key == "manifest-omission":
            self.orders["manifest"] = [item for item in self.ids if item != rid]
            self.changed = True
        elif key in CONTEXT:
            if key == "unsupported-generation":
                self.context["version"] += 1
            else:
                field = key.split("-")[1]
                new = dict(revision=work.sources["main"]["revision"], tree=work.sources["main"]["tree"],
                           run="another-run", producer="macos-sanitize", attempt=True if key == "bool-attempt" else 2)
                self.context["lanes"][rid][field] = new[field]
            self.changed = True
        elif key in ("lock-clock", "artifact-binding"):
            self.process_publication()
        elif key in WATCHDOG:
            self.watchdog("sanitize" if key.startswith("sanitize-") else "dev")
        elif key == "jump-slot":
            # Independently locate the duplicate of the original first
            # destination in the corrupted fixture. Lose only slot 41.
            source, _ = self.row["artifacts"]
            path = source["path"]
            prefix, table = self.files[path].split(b'c"')
            zero = rb"\00" * 4
            tokens = re.findall(rb"\\[0-9A-F]{2}|[^\\]", table.removesuffix(b'"\n'))
            check(len(tokens) == 1024 and table.startswith(zero), path)
            start = 41 * 4
            check(tokens[start:start+4] == tokens[128*4:129*4] and
                  b"".join(tokens[start:start+4]) != zero, path)
            tokens[start:start+4] = [zero]
            self.files[path] = prefix + b'c"' + b"".join(tokens) + b'"\n'
            self.changed = True
        elif key in LOST:
            index = -1 if key == "missing-closed-loop" else 0
            path = self.row["artifacts"][index]["path"]
            self.deletions.add(path)
            self.changed = True
        elif key == "pilot-credit":
            path = self.row["artifacts"][0]["path"]
            report = json.loads(self.files[path])
            item, = [r for r in report["forms"] if r["case"] == "cpu3a/cpuq_alias8"]
            cell = item["outcomes"]["forge-o2"]
            check(cell["execution_status"] == "passed" and cell["status"] == "missing", key)
            cell["status"] = "passed"
            self.files[path] = encode(report)+b"\n"
            self.changed = True
        elif key == "reference-order":
            path = self.row["artifacts"][0]["path"]
            lines = self.files[path].splitlines(keepends=True)
            lines[0], lines[1] = lines[1], lines[0]
            self.files[path] = b"".join(lines)
            self.changed = self.files[path] != work.artifacts[path]
        elif key == "swapped-products":
            self.swap()
        elif key == "unexpected-file":
            self.files[rid] = b"unexpected"
            self.changed = True

    def watchdog(self, preset):
        self.outcome = "failed"
        self.driver = preset + "/native_console#0"
        driver = self.work.rows[self.driver]
        self.close = self.work.last[preset+"/ctest"]
        self.ctest = self.work.rows[self.close]["request"]["inputs"]["ctest"]
        if self.key != "green-xml":
            junit = self.reports[self.ctest]
            root = ET.fromstring(self.files[junit])
            timed_out, = [case for case in root if case.get("name") == driver["identity"]["label"]]
            timed_out.set("time", str(driver["request"]["deadline_s"]))
            ET.SubElement(timed_out, "failure", message="Timeout")
            root.set("failures", "1")
            self.files[junit] = ET.tostring(root, encoding="utf-8") + b"\n"
        if self.key in ("post-watchdog", "sanitize-launch"):
            return

        # Identify producer lanes directly, independently of the reader's
        # traversal. Never remove Windows references or native Release.
        config = "release" if preset == "dev" else "debug"
        lanes = {config + "/inputs", config + "/differential-suite"}
        lanes.update(config + "/worker-" + str(i) for i in range(1, 5))
        if preset == "dev":
            lanes.update(("negative/inputs", "negative/controls"))
        for rid, row in self.work.rows.items():
            if row["identity"]["lane"] not in lanes:
                continue
            self.blocked.add(rid)
            if rid == self.target and self.key in ("blocked-product", "blocked-stray"):
                continue
            for path in [a["path"] for a in row["artifacts"]] + list(self.views.get(rid, {})):
                del self.files[path]

    def nonlaunch(self, row):
        original, = row["terminals"]
        term = dict(acquisition=["planned", "not-started"], primary=dict(outcome="not-started", status=None),
                    effects=dict(blocked_by=self.close), streams=None, retirement=None, publication=[])
        result = dict(row, actual=[], terminals=[term])
        if row["id"] == self.target:
            if self.key in ("blocked-release", "blocked-negative"):
                result["actual"] = row["actual"]
            elif self.key == "missing-block":
                result["terminals"] = []
            elif self.key == "blocked-result":
                term["primary"] = original["primary"]
                term["effects"] = original["effects"]
            elif self.key in ("blocked-acquisition", "blocked-cleanup", "blocked-stream",
                              "blocked-effects", "blocked-publication"):
                field = {"blocked-cleanup": "retirement", "blocked-stream": "streams"}.get(
                    self.key, self.key.removeprefix("blocked-"))
                term[field] = original[field]
        return result

    def process_publication(self):
        path = self.reports[self.target]
        root = ET.fromstring(self.files[path])
        prefix = "process record "
        for case in root:
            suite = case.get("name")
            if suite not in ("guest_process", "guest_process_managed"):
                continue
            output = case.find("system-out")
            lines = output.text.splitlines()
            terminal = json.loads(lines[-1].removeprefix(prefix))
            item = terminal[-1]
            if self.key == "lock-clock":
                start = 2_000_000_001 if suite == "guest_process" else 1
                item.update(start_ns=start, end_ns=start+10**9)
            elif suite == "guest_process_managed":
                item["artifact"] = sha(self.files["dev/guest_process_managed/methods.json"])
            lines[-1] = prefix + encode(terminal).decode()
            output.text = "\n".join(lines)+"\n"
        altered = ET.tostring(root, encoding="utf-8")+b"\n"
        self.changed = altered != self.files[path]
        self.files[path] = altered

    def swap(self):
        a, b = [self.work.rows[rid]["artifacts"][0]["path"] for rid in (self.target, self.other)]
        check("/baseline/native/bin/" in a and "/o2/native/bin/" in b and self.files[a] != self.files[b], "swap")
        self.files[a], self.files[b] = self.files[b], self.files[a]
        # Post-execution storage substitution. Keep the acquisition facts.
        path = a.split("/baseline/")[0] + "/result.json"
        record = json.loads(self.files[path])
        for variant, product in (("baseline", a), ("o2", b)):
            record["variants"][variant]["native_product_sha256"] = sha(self.files[product])
        self.files[path] = encode(record)+b"\n"
        self.changed = True

    def links(self):
        """Recompute all command indices and parent slices around an omitted observation."""
        edits = {}
        target = self.target
        lane = self.row["identity"]["lane"]
        for rid, row in self.work.rows.items():
            request = row["request"]
            before = request["after"]
            changes = {}
            if target in before:
                changes["after"] = list(dict.fromkeys(
                    predecessor for step in before for predecessor in
                    (self.row["request"]["after"] if step == target else [step])))
            if row["identity"]["lane"] == lane and "argv" in request and "argv" in self.row["request"]:
                if request["command_index"] > self.row["request"]["command_index"]:
                    changes["command_index"] = request["command_index"]-1
                if row["identity"]["parent"] == self.row["identity"]["parent"] and rid != target:
                    group = [i for i in self.work.groups[lane, row["identity"]["parent"]] if i != target]
                    changes.update(parent_position=group.index(rid), parent_count=len(group), parent_slice=sha(encode(group)))
            if changes:
                edits[rid] = changes
        return edits

    def record(self, section, rid):
        if section == "manifest" and rid in self.blocked and not (
                rid == self.target and self.key == "blocked-product"):
            return dict(id=rid, plan=self.hashes["plan"][rid], execution=self.hashes["execution"][rid], files=[])
        original = super().record(section, rid)
        if self.key in DROP and rid in self.relink and section != "manifest":
            if section == "plan":
                original["request"] = dict(original["request"], **self.relink[rid])
            elif original["actual"]:
                original["actual"] = [dict(original["actual"][0], **self.relink[rid])]
        if self.key in WATCHDOG and section == "execution":
            if rid in self.blocked:
                return self.nonlaunch(original)
            term = original["terminals"][0]
            if rid == self.driver:
                limit = self.work.rows[rid]["request"]["deadline_s"] * 10**9
                term["primary"].update(outcome="watchdog", status=None)
                retired = term["retirement"]
                retired.update(exit=-9, primary_ns=limit, cleanup_ns=limit+12,
                               events=["stop", "kill"]+retired["events"])
                self.changed = True
            elif rid == self.ctest:
                name = self.work.rows[self.driver]["identity"]["label"]
                term["effects"] = dict(exit=8, skipped=[], watchdogs=[name])
            elif rid == self.close and self.key != "green-make":
                term["primary"]["status"] = 2
                if self.key != "stale-make-retirement":
                    term["retirement"]["exit"] = 2
            return original
        if rid != self.target:
            return original
        row = deepcopy(original)
        key = self.key
        if section == "manifest":
            if key in ENTRY:
                self.descriptor(row["files"][0])
            elif key in LOST:
                row["files"] = [entry for entry in row["files"] if entry["path"] not in self.deletions]
        elif section == "plan":
            if key == "workspace-dispatch":
                self.command(row["request"])
            elif key in ("duplicate-ordinal", "wrong-parent", "wrong-variant"):
                identity = row["identity"]
                if key == "duplicate-ordinal":
                    identity["ordinal"] = self.work.rows[self.other]["identity"]["ordinal"]
                elif key == "wrong-parent":
                    identity["parent"] = self.other
                else:
                    identity["variant"] = "baseline.o2.ll"
            elif key == "wrong-branch":
                row["request"]["branch"] = "reference-accepted"
            elif key == "wrong-registration":
                row["request"]["inputs"]["name"] = "unregistered"
            elif key == "invalid-command-hash":
                row["request"]["argv_sha256"] = "z"*64
        else:
            self.execution(row)
        self.changed |= encode(row) != encode(original)
        return row

    def descriptor(self, entry):
        key = self.key
        if key == "malformed-sha":
            entry["sha256"] = "f"*63
        if key == "wrong-size":
            entry["size"] += 1
        if key == "path-traversal":
            entry["path"] = "../"+entry["path"]
        if key == "repeated-path":
            entry["path"] = entry["path"].replace("/", "//", 1)
        if key == "duplicate-owner":
            entry["path"] = "dev/products/pe-images"

    def execution(self, row):
        key = self.key
        term = row["terminals"][0]
        if key == "fabricated-block":
            term.update(acquisition=["planned", "not-started"], primary=dict(outcome="not-started", status=None),
                        effects=dict(blocked_by="dev/ctest#1"))
        elif key == "omitted-call":
            row["actual"] = []
        elif key == "false-make-failure":
            term["primary"]["status"] = term["retirement"]["exit"] = 2
        elif key == "pilot-primary":
            check(term["primary"]["status"] == 97, key)
            term["primary"]["status"] = 0
            term["retirement"]["exit"] = 0
        elif key == "pilot-launch":
            check(not row["actual"], key)
            row["actual"] = [self.work.rows[self.other]["request"]]
        elif key == "zero-execution":
            case = term["effects"]["terminals"][0]
            check(case["execution"] == 1, key)
            case["execution"] = 0
        elif key == "duplicate-case":
            cases = term["effects"]["terminals"]
            check(len(cases) == 6 and cases[1]["case"] != cases[0]["case"], key)
            cases[1] = cases[0]
        elif key == "reference-observation":
            sample = term["effects"]["observation"]
            check(sample["result"] == 68, key)
            sample["result"] += 1
        elif key == "missing-terminal":
            row["terminals"] = []
        elif key == "second-terminal":
            row["terminals"] *= 2
        elif key == "unexpected-command":
            row["actual"] *= 2
        elif key == "acquired-refusal":
            term["acquisition"] = ["planned", "constructing", "acquired"]
        elif key == "foreign-execution":
            row["producer"] = self.producers["dev/native_console"]
        elif key in {"wrong-trap", "pipe-reader", "pipe-prefix", "merged-route", "merged-stderr",
                     "timeout-exit", "timeout-late", "wrong-fault", "unexpected-output",
                     "missing-eof", "unknown-absence", "conflicting-cleanup", "forbidden-publication",
                     "skipped", "truncated-tail", "gate-exit", "import-preservation", "lift-preservation"}:
            self.terminal(term)
        elif row["actual"]:
            self.command(row["actual"][0])

    def command(self, request):
        key = self.key
        if key in ("wrong-interpreter", "wrong-command"):
            if key == "wrong-interpreter":
                request["argv"][0] = "/bin/python3.11"
            else:
                request["argv"].append("-different")
            request["argv_sha256"] = self.work.argv_digest(request["argv"])
        if key == "lift-decoder":
            check(request["argv"][-4:] == ["--forward-target", "0x2008", "0x2010", "0x5012"], "pointer proof")
            request["argv"][-1] = "0x5013"
            request["argv_sha256"] = self.work.argv_digest(request["argv"])
        if key == "invalid-command-hash":
            request["argv_sha256"] = "z"*64
        if key == "wrong-fixture":
            request["inputs"]["fixture"] = ["dev/fixtures#0"]
        if key == "reference-swap":
            check(request["reference"] == "parent:tests/integration/unicorn_reference.py", "wrong reference target")
            request["reference"] = "parent:tests/integration/test_native.py"
        if key == "wrong-reference":
            request["reference"] = "parent:tests/integration/test_executable.py"
        if key in ("wrong-executable", "identical-bytes"):
            inputs = request["inputs"]
            left, right = [self.work.rows[k]["artifacts"][0] for k in (inputs["executable"], self.other)]
            check((left["sha256"] == right["sha256"]) == (key == "identical-bytes"), key)
            inputs["executable"] = self.other
        if key == "pilot-provenance":
            prior = self.work.rows[self.other]["artifacts"]
            check(request["inputs"]["prepared"] == prior[0]["sha256"], key)
            request["inputs"]["prepared"] = prior[1]["sha256"]
        if key == "managed-product":
            descriptor = self.work.rows[self.other]["artifacts"][0]
            check(descriptor["path"].endswith("process.o2.exe")
                  and request["inputs"]["product"] != descriptor["sha256"], key)
            request["inputs"]["product"] = descriptor["sha256"]
        if key == "workspace-dispatch":
            request["cwd"] = "/job/dev/native_executable/work"
        if key == "inherited-assembly":
            request["cwd"] = "/build/dev/tests"
        if key == "wrong-cwd":
            request["cwd"] += "/sibling"
        if key == "wrong-environment":
            request["env"] = []
        if key in ("missing-consumption", "configuration-splice"):
            request["inputs"]["consumes"]["configuration"] = self.other
        if key == "bad-slice":
            request["parent_slice"] = sha(encode([self.target]))

    def terminal(self, term):
        key = self.key
        primary, data, retired = term["primary"], term["streams"], term["retirement"]
        if key == "wrong-trap":
            primary["status"] = retired["exit"] = -6
        elif key == "lift-preservation":
            check(term["effects"]["preserved"] == sha(b"old contents"), "lift sentinel")
            term["effects"]["preserved"] = sha(b"new contents")
        elif key == "import-preservation":
            check(term["effects"]["preserved"] == "previous module", "wrong preservation target")
            term["effects"]["preserved"] = "changed"
        elif key == "pipe-reader":
            term["effects"]["reader_closed"] = False
        elif key in ("pipe-prefix", "truncated-tail"):
            role = "stdout" if key == "pipe-prefix" else "stderr"
            data[role] = stream(data[role]["hex"][:-2])
        elif key == "merged-route":
            data["routing"] = "separate"
        elif key == "merged-stderr":
            data["stderr"] = stream("")
        elif key == "timeout-exit":
            primary.update(outcome="exit", status=0)
            retired.update(exit=0, primary_ns=1, cleanup_ns=13, events=retired["events"][2:])
        elif key == "timeout-late":
            retired["cleanup_ns"] = retired["primary_ns"] + 10**9
        elif key == "wrong-fault":
            data["stderr"] = stream(b"forge: guest memory fault\n".hex())
        elif key == "unexpected-output":
            data["stdout"] = stream("00")
        elif key == "missing-eof":
            data["stdout"]["eof"] = False
        elif key == "unknown-absence":
            retired["absence"] = None
        elif key == "conflicting-cleanup":
            retired["exit"] = 0
        elif key == "forbidden-publication":
            term["effects"]["published"] = True
        elif key == "skipped":
            primary.update(outcome="skipped", status=None)
        elif key == "gate-exit":
            term["effects"]["exit"] = 0

    def serialize(self, name, data):
        if self.key == "duplicate-key" and name == "context":
            self.changed = True
            return b'{"version":1,' + data[1:]
        if self.key == "bad-count" and name == "summary":
            self.changed = True
            self.summary["occurrences"] += 1
            return encode(self.summary)+b"\n"
        if self.key == "truncated-row" and name == "execution":
            self.changed = True
            return data[:-1]
        return data

    def install(self, root, intact):
        """Edit only this campaign's generated copy. Keep it on unexpected rejection."""
        journal = self.journal()
        if self.key == "archive-truncation":
            journal = journal[:-11]
            self.changed = True
        if self.key == "archive-tail":
            journal += b"tail"
            self.changed = True
        (root / "receipts.zip").write_bytes(journal)
        self.undo = []
        for name, raw in self.files.items():
            if name in self.deletions or intact.files.get(name) != raw:
                path = root / name
                self.undo.append((path, intact.files.get(name)))
                if name in self.deletions:
                    path.unlink()
                else:
                    path.write_bytes(raw)
        if self.key in ("hardlink", "symlink", "alias-directory", "nonregular", "missing-bytes"):
            name = self.row["artifacts"][0]["path"]
            path = root / name
            if self.key == "alias-directory":
                path = path.parent
            backup = root.parent / "isolated-target"
            if self.key == "hardlink":
                os.link(path, backup)
            else:
                path.rename(backup)
                if self.key == "nonregular":
                    path.mkdir()
                elif self.key == "missing-bytes":
                    # Lose the final byte in storage without changing the file length.
                    check(self.files[name][-1:] != b"\0", "missing byte already zero")
                    path.write_bytes(self.files[name][:-1]+b"\0")
                else:
                    path.symlink_to(backup)
            self.attachment = path, backup
            self.changed = True
        check(self.changed, self.key+" had no effect")
        return journal

    def restore(self, root, original):
        if hasattr(self, "attachment"):
            path, backup = self.attachment
            if self.key == "hardlink":
                backup.unlink()
            else:
                if self.key == "nonregular":
                    path.rmdir()
                else:
                    path.unlink()
                backup.rename(path)
        for path, previous in self.undo:
            if previous is None:
                path.unlink()
            else:
                path.write_bytes(previous)
        (root / "receipts.zip").write_bytes(original)


def audit_omission(archive, summary, missing, products):
    """Audit the reduced producer on its own terms, without an expected ledger."""
    check(summary["result"] == "passed", "omission did not keep a green summary")
    plans, executions, requests = {}, {}, {}
    groups = defaultdict(list)
    counts, positions = Counter(), Counter()
    with archive.open("plan.jsonl") as stream:
        for line in stream:
            row = json.loads(line)
            rid, key, request = row["id"], row["identity"], row["request"]
            check(rid not in plans and rid != missing and all(k in plans for k in request["after"]), rid)
            plans[rid] = sha(line[:-1])
            counts[key["kind"]] += 1
            requests[rid] = sha(encode([request] if "argv" in request else []))
            if "argv" in request:
                lane = key["lane"]
                check(request["command_index"] == positions[lane], rid)
                positions[lane] += 1
                group = groups[lane, key["parent"]]
                check(request["parent_position"] == len(group), rid)
                group.append((rid, request["parent_slice"], request["parent_count"]))
    for group in groups.values():
        digest = sha(encode([rid for rid, _, _ in group]))
        check(all(stamp == digest and count == len(group) for _, stamp, count in group), "stale slice")
    with archive.open("execution.jsonl") as stream:
        for line in stream:
            row = json.loads(line)
            rid = row["id"]
            check(rid in requests and requests.pop(rid) == sha(encode(row["actual"])), rid)
            check(len(row["terminals"]) == 1, rid)
            executions[rid] = sha(line[:-1])
    files = dict(products)
    with archive.open("manifest.jsonl") as stream:
        for line in stream:
            row = json.loads(line)
            rid = row["id"]
            check(rid in executions and plans.pop(rid) == row["plan"] and executions.pop(rid) == row["execution"], rid)
            for item in row["files"]:
                data = files.pop(item["path"])
                check(len(data) == item["size"] and sha(data) == item["sha256"], item["path"])
    check(not any((files, requests, plans, executions)), "omission coverage")
    check(counts == summary["kinds"] and counts.total() == summary["occurrences"] == summary["terminals"]
          and len(products) == summary["files"] and sum(map(len, products.values())) == summary["bytes"],
          "omission reseal")


def audit_seals(data, *, omission=None):
    """Check member seals separately from the expected rejection."""
    with ZipFile(BytesIO(data)) as archive:
        summary = json.loads(archive.read("summary.json"))
        for name, expected in summary["sha256"].items():
            check(sha(archive.read(name)) == expected, "fixture seal " + name)
        if omission:
            check(not omission.deletions, "this dispatch owns no products")
            audit_omission(archive, summary, omission.target, omission.files)
        return summary
