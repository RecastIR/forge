"""Proposed Forge CLI expansion beneath the original lift inventory.

The inventory binds multiplicities, labels and partition. Project argv from
the source sites and bounded loop tables. Never infer a command from a log.
"""
import ast
from collections import Counter, defaultdict, deque
import json
from pathlib import PurePosixPath as Path
from types import SimpleNamespace

import companions
import lift_cases
import lift_tables
from obligations import anchor, assigned, fixture_bytes, functions, result
from origins import HERE, INT, check, encode, imports, sha

DRIVER = "parent:" + INT + "test_functions.py"


def scalar(node, env):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, (ast.List, ast.Tuple)):
        return [scalar(item, env) for item in node.elts]
    if isinstance(node, ast.Attribute):
        check(ast.unparse(node) in ("self.dir", "self.exports"), node.lineno)
        return getattr(env["self"], node.attr)
    if isinstance(node, ast.Subscript):
        return scalar(node.value, env)[scalar(node.slice, env)]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return scalar(node.left, env) / scalar(node.right, env)
    if isinstance(node, ast.IfExp):
        return scalar(node.body if scalar(node.test, env) else node.orelse, env)
    if isinstance(node, ast.Compare):
        check(ast.unparse(node) == "witness is not None", node.lineno)
        return env["witness"] is not None
    if isinstance(node, ast.Call):
        fn = {"int": int, "bool": bool, "hex": hex}[lift_tables.call_name(node)]
        return fn(scalar(node.args[0], env))
    raise ValueError((node.lineno, ast.unparse(node)))


def arguments(site, env):
    for item in site.args:
        if isinstance(item, ast.Starred):
            yield from scalar(item.value, env)
        else:
            yield scalar(item, env)


def positions(folder):
    path = folder / "parent" / INT / "test_functions.py"
    classes = {c.name: c for c in ast.parse(path.read_bytes()).body if isinstance(c, ast.ClassDef)}
    sites = {}
    anchors = ("self.invoke", "self.report", "cls().report", "diff.analyze", "diff.lift")
    for group in ("Lift", "WritableCode"):
        for item in ast.walk(classes[group]):
            if lift_tables.call_name(item) in anchors:
                check(item.lineno not in sites, item.lineno)
                sites[item.lineno] = item
    methods = dict(functions(path, ["Lift", "WritableCode"]))
    writable = ast.literal_eval(assigned(classes["WritableCode"].body, "INVENTORY"))
    return methods, sites, writable


class Requests:
    def __init__(self, lane, definitions):
        self.lane = lane
        self.methods, self.sites, self.writable = definitions
        self.forge, fixtures = lane.request["argv"][4:6]
        self.fixtures = Path(fixtures)
        self.directory = Path("/job") / lane.primary / "work"
        self.counter = Counter()
        self.visited = set()
        self.tokens = defaultdict(deque)
        self.methods_by_id = {}
        self.labels = defaultdict(deque)
        self.setup = {}
        for row in lane.rows:
            key = row["identity"]
            parent = key["parent"]
            kind = key["kind"]
            if kind == "lift-method":
                self.methods_by_id[row["id"]] = key["label"]
            elif kind in ("setup", "class-setup"):
                self.setup[parent] = row["id"]
            elif kind == "lift-subtest":
                self.labels[parent].append(row)
            elif kind == "lift-token":
                owner = lane.w.rows[parent]["identity"]["parent"] if parent else ""
                self.tokens[owner, key["label"]].append(row["id"])
        self.exports = lift_cases.exports(self.writable)

    def start(self, method, name):
        self.method, self.name = method, name
        self.origin = self.setup[method]
        self.current = None
        self.env = dict(self=SimpleNamespace(dir=self.directory, exports=self.exports), FIXTURES=self.fixtures)
        self.node = self.methods.get(name)

    def subtest(self, **parameters):
        row = self.labels[self.method].popleft()
        label = "(" + ", ".join(f"{k}={v!r}" for k, v in parameters.items()) + ")"
        check(row["identity"]["label"] == label, (self.name, label, row["identity"]["label"]))
        self.current = self.origin = row["id"]

    def table(self, line):
        loop, = [n for n in ast.walk(self.node) if isinstance(n, ast.For) and n.lineno == line]
        return scalar(loop.iter, self.env)

    def top(self):
        # The preceding subtest is still a required predecessor.
        self.current = None

    def invoke(self, line, **kwargs):
        site = self.sites[line]
        name = lift_tables.call_name(site)
        args = list(arguments(site, self.env))
        options = {}
        status = 0
        if name == "self.invoke":
            for kw in site.keywords:
                if kw.arg == "code":
                    status = scalar(kw.value, self.env)
                else:
                    check(kw.arg in ("preexec_fn", "umask"), line)
                    options[kw.arg] = ast.unparse(kw.value)
        else:
            check(name in ("self.report", "cls().report"), line)
            args = ["inspect", *args, "--format", "json"]
        return self.emit(line, args, status, options=options, **kwargs)

    def emit(self, line, args, status=0, *, options=None, variant=None, out=None, err=None, prior=None,
             effects=None, ir=None, timeout=15, owner=None, data=None, outputs=(), reports=()):
        self.visited.add(line)
        operation = "forge " + args[0]
        target = self.tokens[self.method, operation].popleft()
        inputs = dict(fixture=self.lane.fixture, method=self.method, subtest=self.current, token=target,
                      options=options or {}, case=variant, site=line)
        paths = list(outputs)
        if reports:
            inputs["reports"] = list(reports)
        if len(args) >= 2 and isinstance(args[1], Path):
            image = args[1]
            if image.is_relative_to(self.directory) and image.name not in ("pipe", "missing.exe"):
                raw = data
                if raw is None:
                    raw = fixture_bytes("simulated-lift-input", self.name, image.name, variant)
                paths.append(("input", raw))
                inputs["image"] = sha(raw)
            else:
                inputs["image"] = str(image)
        if "--output" in args:
            destination = str(args[args.index("--output")+1])
            inputs["output"] = destination
            if prior is not None:
                paths.append(("previous", prior))
                inputs["prior"] = sha(prior)
            if status == 0:
                body = ir if ir is not None else fixture_bytes("simulated-lift-result", self.name, variant)
                paths.append(("module.ll", body))
        terminal = dict(effects or {})
        terminal.update(published="--output" in args and not status, preserved=sha(prior) if status and prior else None)
        if err is None:
            err = b"forge: usage\nUsage: forge\n" if status == 2 else b""
        if status:
            check(err, (self.name, line))
        self.counter[operation] += 1
        self.counter["exit-"+str(status)] += 1
        return self.lane.step(self.origin, "lift-request", self.name, owner or anchor(DRIVER, self.sites[line]),
                              argv=[self.forge, *args], inputs=inputs, seconds=timeout, outputs=paths,
                              variant=target, want=result(status, out=out or b"", err=err, effects=terminal),
                              branch="admitted" if status == 0 else "refused")

    def project(self):
        if "" in self.setup:
            self.start("", "WritableCode.setUpClass")
            self.env["fixture"] = self.fixtures / "writable-code.exe"
            self.invoke(1269, out=lift_cases.inspection(exports=[
                dict(names=[name], rva=hex(addr)) for name, addr in self.exports.items()],
                sections=[dict(name=name, rva=hex(base), permissions=permissions) for name, base, permissions in
                          ((".wcode", 0x5000, "r-x"), (".text", 0x1000, "r-x"), (".data", 0x3000, "rw-"))]))
        for method, label in self.methods_by_id.items():
            self.start(method, label)
            if label.startswith("WritableCode."):
                lift_cases.permissions(self)
            else:
                lift_cases.general(self)
            check(not self.labels[method], (label, "missing labels"))
        for (method, name), queue in self.tokens.items():
            check(not queue, (method, name, len(queue)))
        self.lane.w.tallies[self.lane.lane] = dict(operations=dict(self.counter))
        return self.visited


def expand(folder, catalogue, profile):
    work = companions.frozen(folder, catalogue, profile)
    if profile == "witness":
        return work
    previous = work.tallies["extension"]
    graph = companions.Insertions(work)
    definitions = positions(folder)
    with imports(folder / "parent"):
        import lift_inventory
        groups = lift_inventory.GROUPS
    for preset in ("dev", "sanitize"):
        visited = set()
        for group in groups:
            lane = companions.Lane(graph, preset, group)
            visited.update(Requests(lane, definitions).project())
        check(visited == definitions[1].keys(), ("lift site coverage", sorted(definitions[1].keys()-visited)))
    graph.finish()
    work.tallies["lift_extension"] = work.tallies["extension"]
    work.tallies["extension"] = previous
    return work


def summary(work):
    index = work.index()
    return dict(commitment=index["commitment"], occurrences=index["rows"], files=index["files"],
                bytes=index["synthetic_bytes"], lanes=index["lanes"], **work.tallies.get("lift_extension", {}))


def frozen(folder, catalogue, profile):
    work = expand(folder, catalogue, profile)
    doc = json.loads((HERE / "lift-detail.json").read_bytes())
    check(encode(summary(work)) == encode(doc["profiles"][profile]), profile+" lift detail")
    return work
