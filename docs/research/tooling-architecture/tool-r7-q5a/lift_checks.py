"""Reconcile the inventory and replay the pinned writable-target observer on private copies."""
from collections import Counter, defaultdict, deque
from contextlib import contextmanager
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from origins import encode, imports, sha
from strict import equal, require


def product(root, row, name):
    path, = [item["path"] for item in row["artifacts"] if Path(item["path"]).name == name]
    return (root / path).read_bytes()


def operation(row):
    if row["identity"]["kind"] == "lift-validation":
        return "validate_writable_target_failure"
    args = row["request"]["argv"]
    tool = Path(args[0]).name
    return tool+" "+args[1] if tool == "forge" else tool


def bindings(work, root):
    tokens = {r["id"]: r for r in work.rows.values() if r["identity"]["kind"] == "lift-token"}
    seen = set()
    counts = defaultdict(Counter)
    for row in work.rows.values():
        key = row["identity"]
        if key["kind"] not in ("lift-request", "lift-validation"):
            continue
        inputs = row["request"]["inputs"]
        rid, token = row["id"], inputs["token"]
        require(token in tokens and token not in seen and key["variant"] == token, "lift.token", rid)
        seen.add(token)
        old = tokens[token]["identity"]
        parent = old["parent"]
        method = work.rows[parent]["identity"]["parent"] if parent else ""
        name = work.rows[method]["identity"]["label"] if method else "WritableCode.setUpClass"
        equal([old["lane"]+"-calls", method, name, old["label"]],
              [key["lane"], inputs["method"], key["label"], operation(row)], "lift.binding", rid)
        equal(tokens[token]["request"]["inputs"]["direct"], "argv" in row["request"], "lift.direct", rid)
        preset = old["lane"].split("/")[0]
        counts[preset][operation(row)] += 1
        if "prior" in inputs:
            old_bytes = product(root, row, "previous")
            equal(inputs["prior"], sha(old_bytes), "lift.prior", rid)
            if row["expect"]["status"]:
                equal(sha(old_bytes), row["expect"]["effects"]["preserved"], "lift.preserved", rid)
        if "output" in inputs:
            published = any(a["path"].endswith("/module.ll") for a in row["artifacts"])
            equal(not row["expect"]["status"], published, "lift.publication", rid)
    require(seen == tokens.keys(), "lift.unmapped", work.name)
    return {preset: dict(values) for preset, values in counts.items()}


class Transcript:
    """The only two interfaces the original Python observer may call.

    The preceding wire pass checked every command and outcome. Here require
    the same requests in the owner's own order, including the pointer proofs.
    No process creation, command interpretation, or discovery of host tools.
    """
    def __init__(self, root, folder, local, launch, rows):
        self.root = root
        self.rid = launch["id"]
        self.rows = deque(rows)
        forge, _, image = launch["request"]["argv"][:3]
        self.paths = {str(folder / "cmake/llvm.cmake"): "/source/cmake/llvm.cmake",
                      str(local / "input"): image,
                      str(local / "tests/recovery_contract"): str(Path(forge).parent / "tests/recovery_contract")}

    def consume(self, argv, options):
        require(self.rows, "lift.unplanned", self.rid)
        row = self.rows.popleft()
        request = row["request"]
        actual = [self.paths.get(str(arg), str(arg)) for arg in argv]
        equal(request["argv"], actual, "lift.argv", row["id"])
        equal(dict(text=True, timeout=request["deadline_s"]), options, "lift.decoder-options", row["id"])
        equal(0, row["expect"]["status"], "lift.decoder-status", row["id"])
        return row

    def check_output(self, argv, **kwargs):
        row = self.consume(argv, kwargs)
        raw = product(self.root, row, "stdout")
        equal(row["expect"]["stdout"], raw.hex(), "lift.decoder-output", row["id"])
        return raw.decode()

    def run(self, argv, *, capture_output, **kwargs):
        row = self.consume(argv, kwargs)
        require(capture_output is True and operation(row) == "recovery_contract", "lift.helper", row["id"])
        expected = row["expect"]
        return SimpleNamespace(returncode=expected["status"], stderr=bytes.fromhex(expected["stderr"]).decode())


@contextmanager
def commands(source):
    # Swap only the two pinned modules' subprocess references for this
    # serial replay. No change to the real subprocess module or its API.
    import caller_tables
    import lift_diagnostics
    old = caller_tables.subprocess, lift_diagnostics.subprocess
    caller_tables.subprocess = lift_diagnostics.subprocess = source
    try:
        yield
    finally:
        caller_tables.subprocess, lift_diagnostics.subprocess = old
    require(not source.rows, "lift.unconsumed", source.rid)


def reports(work, root, launch, diff):
    rid, request = launch["id"], launch["request"]
    inputs = request["inputs"]
    data = product(root, launch, "input")
    result = []
    for ref, name in zip(inputs["reports"], ("inspect.json", "analysis.json"), strict=True):
        row = work.rows[ref]
        equal(data, product(root, row, "input"), "lift.image", rid)
        equal(inputs["image"], sha(data), "lift.image", rid)
        equal(inputs["case"], row["request"]["inputs"]["case"], "lift.subject", rid)
        raw = product(root, row, name)
        equal(row["expect"]["stdout"], raw.hex(), "lift.report", ref)
        result.append(json.loads(raw))
    selected = diff.resolve_export(*result, inputs["case"]["root"])
    equal(request["argv"][4], hex(selected.start), "lift.entry", rid)
    return data, selected, result


def validate_target(diff, raw, args, row, inspection, local):
    inputs = row["request"]["inputs"]
    change = inputs["change"]
    if change and "permissions" in change:
        section, = [s for s in inspection["modules"][0]["sections"] if s["name"] == ".wcode"]
        section.update(change)
        (local / "inspect.json").write_bytes(encode(inspection))
    elif change:
        doc = json.loads(raw)
        context = doc["context"]
        context.update(change)
        if context["branch_target"] is None:
            del context["branch_target"]
        raw = encode(doc)+b"\n"
    try:
        actual = diff.validate_writable_target_failure(raw, *args, target_rva=inputs["target_rva"],
                                                       target_kind=inputs["target_kind"])
    except ValueError as error:
        decision = dict(raised="ValueError", message=str(error))
    else:
        decision = dict(writable_code=actual.writable_code, recorded=actual.recorded)
    equal(row["expect"]["effects"], decision, "lift.target", row["id"])
    return "refused" if "raised" in decision else "accepted"


def replay(work, root, folder, local, diff, launch, calls, validations, counts):
    rid = launch["id"]
    data, selected, (inspection, analysis) = reports(work, root, launch, diff)
    failure = product(root, launch, "lifting.log")
    equal(launch["expect"]["stderr"], failure.hex(), "lift.log", rid)
    counts["selected"] += 1
    if not launch["expect"]["status"]:
        require(not failure and not calls and not validations, "lift.unexpected", rid)
        return

    image = local / "input"
    image.write_bytes(data)
    (local / "inspect.json").write_bytes(encode(inspection))
    (local / "analysis.json").write_bytes(encode(analysis))
    args = image, selected, local / diff.CANONICAL_IR, local / "forge"

    # Normalize only the checked logical image name for the owner's file reads.
    doc = json.loads(failure)
    equal(launch["request"]["argv"][2], doc["context"]["input"], "lift.path", rid)
    doc["context"]["input"] = str(image)
    raw = encode(doc)+b"\n"
    automatic = [row for row in calls if row["request"]["inputs"]["phase"] == "lift"]
    with commands(Transcript(root, folder, local, launch, automatic)):
        diff.parse_lift_failure(raw, *args)
    counts["parsed"] += 1
    consumed = [row["id"] for row in automatic]
    for row in validations:
        ids = row["request"]["inputs"]["calls"]
        consumed.extend(ids)
        with commands(Transcript(root, folder, local, launch, [work.rows[k] for k in ids])):
            counts[validate_target(diff, raw, args, row, json.loads(encode(inspection)), local)] += 1
    equal([row["id"] for row in calls], consumed, "lift.order", rid)
    counts["requests"] += len(calls)


def validate(work, folder, root):
    inventory = bindings(work, root)
    launches = {}
    calls, validations = defaultdict(list), defaultdict(list)
    for row in work.rows.values():
        key = row["identity"]
        if key["kind"] not in ("lift-request", "lift-validation"):
            continue
        inputs = row["request"]["inputs"]
        if "reports" in inputs:
            launches[row["id"]] = row
        if "diagnostic" in inputs:
            dest = validations if key["kind"] == "lift-validation" else calls
            dest[inputs["diagnostic"]].append(row)

    require(calls.keys() | validations.keys() <= launches.keys(), "lift.orphan", work.name)
    totals = defaultdict(Counter)
    with imports(folder / "parent"), TemporaryDirectory(dir=root.parent) as temporary:
        import differential as diff
        local = Path(temporary)
        (local / "tests").mkdir()
        # A regular non-executable marker selects the preset helper layout
        # in caller_tables.recovery_contract. Its bytes are never invoked.
        (local / "tests/recovery_contract").write_bytes(b"layout only\n")
        for rid, launch in launches.items():
            preset = rid.split("/")[0]
            replay(work, root, folder / "parent", local, diff, launch, calls[rid], validations[rid], totals[preset])
    require({"dev", "sanitize"} == inventory.keys(), "lift.presets", work.name)
    for preset in inventory:
        equal(dict(selected=20, parsed=10, accepted=9, refused=20, requests=123),
              totals[preset], "lift.population", preset)
    return dict(operations=inventory, writable_checks=dict(totals), responses="simulated")
