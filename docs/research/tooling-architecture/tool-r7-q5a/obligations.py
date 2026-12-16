"""Proposed Python occurrence definitions. Knows nothing about receipts or mutations."""
import ast
from collections import Counter, defaultdict
from hashlib import sha256

from origins import PINS, check, encode, sha


def functions(path, classes):
    """Unittest order is by the selected classes, then the sorted method names."""
    tree = ast.parse(path.read_bytes())
    selected = {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)}
    for name in classes:
        nodes = [f for f in selected[name].body if isinstance(f, ast.FunctionDef) and f.name.startswith("test_")]
        check(len({f.name for f in nodes}) == len(nodes) and nodes, name)
        for method in sorted(nodes, key=lambda f: f.name):
            yield name + "." + method.name, method


def assigned(nodes, name):
    node, = [x.value for x in nodes if isinstance(x, ast.Assign) and any(
        isinstance(t, ast.Name) and t.id == name for t in x.targets)]
    return node


def anchor(path, node):
    return f"{path}:{node.lineno}-{node.end_lineno}"


def static_contract(node):
    # Bind the expressions themselves, not counts of assertions or executed paths.
    # Static sites are *not* a claim that each conditional path was reached.
    sites = []
    for child in ast.walk(node):
        if isinstance(child, ast.Call):
            fn = ast.unparse(child.func)
            if (fn.startswith("self.assert") or fn in ("self.subTest", "self.fail", "check", "check_observation",
                                                      "self.trap", "self.expect", "self.rejects")):
                sites.append([child.lineno, child.col_offset, fn, sha(ast.unparse(child).encode())])
    return dict(definition=sha(ast.dump(node).encode()), sites=sorted(sites))


def result(code=0, out=b"", err=b"", *, route="separate", effects=None, outcome="exit"):
    return dict(outcome=outcome, status=code, stdout=out.hex(), stderr=None if err is None else err.hex(),
                routing=route, effects=effects or {})


def logical(effect=None, *, outcome="observed"):
    return dict(outcome=outcome, effects=effect or {})


class Work:
    """The trusted context fixes scope and identity before receipt selection."""
    def __init__(self, name, catalogue, argv_digest):
        self.argv_digest = argv_digest
        self.subject = name if name in ("main", "jump") else "parent"
        self.name = name
        self.sources = catalogue["roles"]
        self.rows = {}
        self.last = {}
        self.artifacts = {}
        self.tallies = {}
        self.positions = Counter()
        self.commands = defaultdict(list)
        self.lanes = {}
        self.groups = {}
        self.unknowns = []

    def lane(self, preset, suite, role=None, producer=None):
        role = role or self.subject
        key = preset + "/" + suite
        record = dict(preset=preset, suite=suite, producer=producer or preset,
                      run="synthetic-" + role, attempt=1, subject=role,
                      revision=PINS[role], tree=self.sources[role]["tree"])
        check(self.lanes.setdefault(key, record) == record, key)
        return key

    def file(self, path, content, *, comparator="bytes"):
        check(path not in self.artifacts and isinstance(content, bytes), path)
        self.artifacts[path] = content
        return dict(path=path, size=len(content), sha256=sha(content), compare=comparator)

    def add(self, lane, kind, label, owner, *, parent="", variant="", after=(), want=None,
            files=(), argv=(), cwd=None, inputs=None, env=None, branch="always", seconds=None,
            reviewed=False, reference="", transient=()):
        """Lane order is a required edge. Only explicit other edges cross lanes."""
        role, _, file = owner.partition(":")
        check(file.split(":")[0] in self.sources[role]["files"], owner)
        if ":" in reference:
            source, path, *_ = reference.split(":")
            check(path in self.sources[source]["files"], reference)
        check(not parent or parent in self.rows, (parent, label))
        key = lane, parent, kind
        ordinal = self.positions[key]
        self.positions[key] += 1
        identity = dict(lane=lane, parent=parent, kind=kind, ordinal=ordinal,
                        variant=variant, label=label)
        rid = lane + "#" + str(self.positions[lane])
        self.positions[lane] += 1
        edges = list(dict.fromkeys(([self.last[lane]] if lane in self.last else []) + list(after)))
        check(all(e in self.rows for e in edges), (rid, edges))
        self.last[lane] = rid
        request = dict(branch=branch, inputs=inputs or {}, reference=reference,
                       transient=list(transient), after=edges)
        if argv:
            group = lane, parent
            args = list(map(str, argv))
            check(all(arg is not None for arg in argv), (rid, label, "missing argument"))
            request.update(argv=args, argv_sha256=self.argv_digest(args), command_index=len(self.commands[lane]),
                           cwd=cwd or "/job/" + lane + "/work", env=env or {}, deadline_s=seconds)
            self.commands[lane].append(rid)
            self.groups.setdefault(group, []).append(rid)
        terminal = want if want is not None else (result() if argv else logical())
        self.rows[rid] = dict(id=rid, identity=identity, owner=owner, policy="owner" if reviewed else "proposed",
                              request=request, expect=terminal, artifacts=list(files))
        return rid

    def finish(self):
        for ids in self.groups.values():
            commitment = sha(encode(ids))
            for index, rid in enumerate(ids):
                # A parent may be interrupted by a nested subtest in this lane.
                # The explicit ordinal vector cannot cover a sibling's command.
                self.rows[rid]["request"].update(parent_position=index, parent_slice=commitment, parent_count=len(ids))
        for row in self.rows.values():
            row["disposition"] = disposition(row)
        paths = [a["path"] for v in self.rows.values() for a in v["artifacts"]]
        check(len(paths) == len(set(paths)) == len(self.artifacts), "artifact ownership")
        check(self.rows and self.lanes.keys() == self.last.keys(), "empty lane")
        return self

    def context(self):
        return dict(version=1, profile=self.name, lanes=self.lanes, unknowns=self.unknowns)

    def index(self):
        state = sha256(encode(self.context()) + b"\n")
        for row in self.rows.values():
            state.update(encode(row) + b"\n")
        return dict(profile=self.name, commitment=state.hexdigest(), rows=len(self.rows), lanes=len(self.lanes),
                    kinds=dict(Counter(r["identity"]["kind"] for r in self.rows.values())),
                    files=len(self.artifacts), synthetic_bytes=sum(map(len, self.artifacts.values())),
                    derived=self.tallies, unknowns=self.unknowns)


def fixture_bytes(category, *identity):
    """Non-executable stand-ins for unavailable products. No real binary identity implied."""
    return encode(["simulation-v1", category, *identity]) + b"\n"


def disposition(row):
    """A compile refusal still requires an acquired process and a real exit."""
    request, terminal = row["request"], row["expect"]
    if terminal["outcome"] == "not-started":
        check("argv" not in request, row["id"])
        state = "refused" if request["branch"] == "reference-rejected" else "not-started"
        return dict(acquisition=state, retirement="inapplicable", comparison="branch-and-effects")
    if "argv" not in request:
        return dict(acquisition="in-process", retirement="inapplicable", comparison="exact-observation")
    check(set(terminal) == {"outcome", "status", "stdout", "stderr", "routing", "effects"}, row["id"])
    if terminal["outcome"] == "timeout":
        check(terminal["status"] is None and request["deadline_s"], row["id"])
    return dict(acquisition="acquired", retirement="confirmed", comparison="exact-bytes-and-effects",
                cleanup_exit=-9 if terminal["outcome"] == "timeout" else terminal["status"],
                max_cleanup_ns=1_000_000_000)
