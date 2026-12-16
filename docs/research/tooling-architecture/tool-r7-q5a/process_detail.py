"""Version 2 process evidence. Derive every earlier expectation before refining its simulated bytes."""
from collections import Counter
import json

import lift_requests
import managed_cases
from process import Projection
from obligations import fixture_bytes
from origins import HERE, check, encode, imports, sha, DIFF
import retirement_cases


class Stream:
    """Keep the complete v1 method, operation, ordering, branch and artifact path inventories."""
    def __init__(self, work, preset, managed=False):
        self.w, self.preset = work, preset
        self.name = preset + ("/guest_process_managed" if managed else "/guest_process")
        self.rows = [r for r in work.rows.values() if r["identity"]["lane"] == self.name]
        self.owner = work.lanes[self.name]
        self.argv = self.rows[0]["request"]["argv"]
        self.changed = Counter()

    def prior(self, row, key):
        return self.w.rows[row["request"]["inputs"][key]]

    def data(self, row, i=0):
        return self.w.artifacts[row["artifacts"][i]["path"]]

    def refine(self, row, *, output=None, observed=None, products=(), added=None, bindings=None, export=None):
        rid, key = row["id"], row["identity"]
        current = self.w.rows[rid]
        expect = current["expect"].copy()
        request = current["request"].copy()
        files = list(current["artifacts"])
        if export:
            name, rva = export
            old = Projection.address(name)
            check(self.name.endswith("_managed") and key["label"] in ("lift", "guest"), rid)
            if key["label"] == "lift":
                argv = request["argv"].copy()
                check(argv[3] == old, rid)
                argv[3] = hex(rva)
                request.update(argv=argv, argv_sha256=self.w.argv_digest(argv))
            else:
                previous = bytes.fromhex(expect["stdout"])
                fields = previous.splitlines()[0].split()
                check(fields[0] == b"entry" and int(fields[2]) == int(old, 16), rid)
                fields[2] = str(rva).encode()
                check(output == b" ".join(fields) + b"\n" + previous.split(b"\n", 1)[1], rid)
            self.changed["controlled_rvas"] += 1
        if output is not None:
            check(key["kind"] == "process-call" and expect["status"] == 0, rid)
            previous = bytes.fromhex(expect["stdout"])
            if previous and not export:
                check(key["label"] == "guest" and request["argv"][1].startswith("retirement:"), rid)
                before = [line for line in previous.splitlines() if not line.startswith(b"{")]
                after = [line for line in output.splitlines() if not line.startswith(b"{")]
                check(before == after, "changed entry, imports or final result")
            expect["stdout"] = output.hex()
            self.changed["streams"] += 1
        if observed is not None:
            check(expect["effects"].keys().isdisjoint(observed), rid)
            expect["effects"] = {**expect["effects"], **observed}
            self.changed["effects"] += 1
        if bindings:
            check(request["inputs"].keys().isdisjoint(bindings), rid)
            request["inputs"] = {**request["inputs"], **bindings}
            self.changed["bindings"] += 1
        if products:
            check(len(files) == len(products), rid)
            for i, raw in enumerate(products):
                original = files[i]
                self.w.artifacts[original["path"]] = raw
                files[i] = dict(original, size=len(raw), sha256=sha(raw))
                self.changed["products"] += 1
        for path, data in (added or {}).items():
            files.append(self.w.file(self.name+"/"+path, data))
            self.changed["new_files"] += 1
        self.w.rows[rid] = dict(current, request=request, expect=expect, artifacts=files)

    def tools(self):
        names = ("forge", "fixtures", "opt", "llc", "lift_contract", "harness", "adapters", "runtime", "linker")
        paths = dict(zip(names, self.argv[4:4+len(names)], strict=True))
        del paths["fixtures"]
        raw = {k: fixture_bytes("simulated-tool", self.w.subject, path) for k, path in paths.items()}
        raw["forge"] = self.w.artifacts[self.preset+"/products/forge"]
        service = self.preset+"/guest_service_abi/runtime"
        if service in self.w.artifacts:
            raw["runtime"] = self.w.artifacts[service]
        return {k: dict(path=paths[k], sha256=sha(data), size=len(data)) for k, data in raw.items()}, raw


def consumption(stream):
    """Bind each ordered batch input to one terminal inside each actual guest call."""
    seen = Counter()
    count = 0
    for original in stream.rows:
        row = stream.w.rows[original["id"]]
        if row["identity"]["kind"] != "process-call" or row["identity"]["label"] != "guest":
            continue
        key, request = row["identity"], row["request"]
        batch = stream.prior(row, "batch")
        source = stream.prior(row, "executable")
        data = batch["request"]["inputs"]
        cases = data["ordered_cases"]
        ids = data["definition"]["ids"]
        check(request["inputs"]["occurrences"] == len(cases) == len(ids), row["id"])
        check(source["request"]["argv"][-1] == request["argv"][0], row["id"])
        seen[batch["id"]] += 1
        arguments, ordered, terminals = [], [], []
        for execution, (case_id, case) in enumerate(zip(ids, cases, strict=True), 1):
            if isinstance(case, dict):
                a, b = case["address"], case["count"]
                expected = case["result"]
            else:
                a, b, expected = case
            arguments.extend([str(a), str(b)])
            ordered.append(dict(execution=execution, case=case_id, inputs=[a, b]))
            terminals.append(dict(execution=execution, case=case_id, outcome="observed", result=expected))
        check(arguments == request["argv"][2:], row["id"])
        stream.refine(row, observed=dict(terminals=terminals), bindings=dict(
            cases=ordered, product=source["artifacts"][0]["sha256"], variant=key["variant"]))
        count += len(cases)
    totals = stream.w.tallies[stream.name]
    check(count == totals["occurrences"] and len(seen) == totals["batches"]
          and sum(seen.values()) == totals["products"], "process consumers")
    return count


def expand(folder, catalogue, profile):
    work = lift_requests.frozen(folder, catalogue, profile)
    if profile == "witness":
        return work
    prior = work.index()["commitment"]
    streams = {}
    with imports(folder / "parent", DIFF+"reference"):
        for preset in ("dev", "sanitize", "release"):
            ordinary = Stream(work, preset)
            records = retirement_cases.derive(ordinary, folder/"parent")
            streams[ordinary.name] = dict(records=records, cases=consumption(ordinary), changes=dict(ordinary.changed))
            if preset != "release":
                managed = Stream(work, preset, True)
                details = managed_cases.derive(managed, folder/"parent")
                streams[managed.name] = dict(managed=details, cases=consumption(managed),
                                              changes=dict(managed.changed))
    work.tallies["process_detail"] = dict(primary=prior, streams=streams)
    return work.finish()


def summary(work):
    index = work.index()
    return dict(commitment=index["commitment"], occurrences=index["rows"], files=index["files"],
                bytes=index["synthetic_bytes"], lanes=index["lanes"], **work.tallies.get("process_detail", {}))


def frozen(folder, catalogue, profile):
    work = expand(folder, catalogue, profile)
    doc = json.loads((HERE / "process-detail.json").read_bytes())
    check(encode(summary(work)) == encode(doc["profiles"][profile]), profile+" process detail")
    return work
