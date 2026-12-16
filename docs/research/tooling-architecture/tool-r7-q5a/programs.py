"""Proposed occurrence expansion for Console, Native and EntryLifecycle.

Walk only the finite statement slices leading to a compiler, child, assertion
helper or subtest. Do not import the driver, execute a test or open a fixture.
The static source commitment covers the rest of each method.
"""
import ast
from dataclasses import dataclass
from pathlib import PurePosixPath as Path
from types import SimpleNamespace

from obligations import assigned
from origins import INT, check
import subtests

SITES = set("""
self.compile self.program self.abort_output self.run_output_pipe self.link_import_ir run subprocess.run
stricmp_fixture.assemble bounded_fixture diff.analyze diff.lift diff.parse_lift_failure diff.verified_call_target
""".split())
PURE = {"image", "console_image", "hex", "ord", "range", "bytes.fromhex", "str", "obj.with_suffix",
        "args.copy", "entry", "Path", "int", "dict", "GUEST_BUFFER_CASES.items", "MATHERR_CALLS.items",
        "IMPORT_TAIL.items", "LIFECYCLE_TRANSLATED.items", "expected.items"}
OUTPUTS = {"pe", "source", "modified", "bad", "probe", "truncated", "image_base_callback", "changed",
           "high", "invalid", "mutated", "self.output"}


@dataclass
class Event:
    parent: str
    line: int
    action: str
    argv: list
    values: dict
    expression: str


def expressions(node):
    if isinstance(node, (ast.FunctionDef, ast.ImportFrom, ast.Import)):
        return
    if isinstance(node, ast.Call):
        fn = ast.unparse(node.func)
        if fn in SITES:
            yield node
            return
        if isinstance(node.func, ast.Attribute):
            receiver = ast.unparse(node.func.value)
            if (receiver in OUTPUTS and node.func.attr in ("write_bytes", "write_text", "replace")
                    or fn == "shutil.copyfile"):
                yield node
                return
    for child in ast.iter_child_nodes(node):
        yield from expressions(child)


def active(node):
    return subtests.nested(node) or next(expressions(node), None) is not None


def pure(node, values):
    """Evaluate only literal data and pure path arithmetic at this immutable pin."""
    if isinstance(node, ast.Tuple):
        try:
            return tuple(arguments(node.elts, values))
        except TypeError:
            return None
    if isinstance(node, ast.List):
        try:
            return list(arguments(node.elts, values))
        except TypeError:
            return None
    if isinstance(node, ast.Dict):
        return {pure(k, values): pure(v, values) for k, v in zip(node.keys, node.values, strict=True)}
    for child in ast.walk(node):
        if isinstance(child, ast.Call) and ast.unparse(child.func) not in PURE:
            return None
        if isinstance(child, ast.Attribute) and child.attr.startswith("_"):
            return None
        if isinstance(child, (ast.Lambda, ast.comprehension, ast.NamedExpr)):
            return None
    try:
        return eval(compile(ast.Expression(node), "<frozen expression>", "eval"), values)
    except (NameError, AttributeError, TypeError, ValueError, KeyError, IndexError):
        return None


def arguments(nodes, values):
    for node in nodes:
        if isinstance(node, ast.Starred):
            yield from pure(node.value, values)
        else:
            yield pure(node, values)


class Plan:
    def __init__(self, w, folder, lane, env):
        self.w, self.lane = w, lane
        request = w.rows[lane + "#0"]["request"]
        self.request = request
        path, *tools = request["argv"][4:]
        fixtures = Path(path)
        self.directory = Path("/job", lane, "work")
        self.tools = dict(zip(("FORGE", "CONTRACT", "OPT", "LLC", "READOBJ", "INVALID_ARTIFACT",
                               "PROCESS_HARNESS"), tools[:7], strict=True))
        self.tools.update(LINK=tools[7:], FIXTURES=fixtures)
        tree = ast.parse((folder / "parent" / INT / "test_executable.py").read_bytes())
        self.data = dict(env, **self.tools)
        for name in ("NAMES", "DYNAMIC_TLS", "IMPORT_TAIL", "AMSG_MARKERS", "AMSG_CASES", "MATHERR_CALLS",
                     "STABLE_TARGET_GATES", "ARGV_LENGTH_CASES", "LIFECYCLE_TRANSLATED", "BINARY", "GREETING"):
            self.data[name] = ast.literal_eval(assigned(tree.body, name))
        self.data.update(__builtins__={}, hex=hex, int=int, str=str, bytes=bytes, ord=ord, Path=Path,
                         dict=dict, range=range, entry=lambda _: 0x1000,
                         image=lambda name: fixtures / f"executable-{name}.exe",
                         console_image=lambda name: fixtures / ("hello.exe" if name == "hello" else
                                                                f"console-{name}.exe"))
        self.data["GUEST_BUFFER_CASES"] = pure(assigned(tree.body, "GUEST_BUFFER_CASES"), self.data)
        self.original = env

    def assign(self, stmt, values):
        if isinstance(stmt, ast.AugAssign):
            if stmt.lineno == 4141:
                values["cases"] += pure(stmt.value, values)
            return
        if not isinstance(stmt, ast.Assign):
            return
        target = stmt.targets[0]
        key = ast.unparse(target)
        if key == "self.output":
            values["self"].output = pure(stmt.value, values)
            return
        if key in ("broken[index]", "no_link[2]"):
            values[target.value.id][pure(target.slice, values)] = pure(stmt.value, values)
            return
        if isinstance(target, ast.Name):
            if stmt.lineno == 4140:
                values[key] = [(values["image"](f"stable-{m}-{k}"), 42)
                               for m in values["STABLE_TARGET_GATES"] for k in ("recorded", "inferred")]
            elif stmt.lineno == 4111:
                values[key] = self.directory / "stricmp.exe"
            elif key in ("preferred", "base") and "unpack_from" in ast.unparse(stmt.value):
                values[key] = 0x140000000
            elif key == "length" and stmt.lineno == 4913:
                values[key] = 0x400
            elif key == "thunk":
                values[key] = 0x1240
            elif key == "forged":
                values[key] = subtests.value(stmt.value, values)
            else:
                values[key] = pure(stmt.value, values)
        if isinstance(target, ast.Tuple):
            if stmt.lineno == 3942:
                values['filename'] = 'crt-amsg-exit-31.exe'
            if ast.unparse(stmt.value) == "LINK":
                subtests.bind(target, values["LINK"], values)
            if stmt.lineno == 4722:
                subtests.bind(target, pure(stmt.value, values), values)
            if any(ast.unparse(obj) == "preferred" for obj in target.elts):
                values["preferred"] = 0x140000000

    def loop(self, node, values):
        key = ast.unparse(node.iter)
        if key.startswith("stricmp_fixture.variants("):
            return [(self.directory / name, self.directory / name.replace(".ll", ".native"))
                    for name in ("baseline.ll", "baseline.o2.ll")]
        if key in ("refused", "forged", "query.cases()", "crt_abort.VARIANTS", "crt_abort.modes(variant)",
                   "failure_modes(variant)", "VARIANTS") or key.startswith(("legacy_observations(", "amsg_observations(")):
            return subtests.expansion(node, self.node, values)
        seq = pure(node.iter, values)
        check(isinstance(seq, (list, tuple, range, dict, type({}.items()))) and 0 < len(seq) <= 1024,
              (node.lineno, key))
        return seq

    def events(self, node, method, source):
        self.node = node
        self.source = source
        self.labels = iter(subtests.labels(node, self.original))
        values = dict(self.data)
        values.update(self=SimpleNamespace(dir=self.directory, output=self.directory / "guest program",
                                           fixtures=values["lifecycle"]),
                      base=0x140000000, preferred=0x140000000, original=None, wrapper=0x1230, iat=0x2080, sdk=values["LINK"][2],
                      flags=values["LINK"][3:], runtime=values["LINK"][1], startup=values["LINK"][0])
        yield from self.sequence(node.body, values, method)
        check(next(self.labels, None) is None, ("missing subtest", node.name))

    def sequence(self, body, values, parent):
        for stmt in body:
            if isinstance(stmt, ast.For):
                if not active(stmt):
                    continue
                for item in self.loop(stmt, values):
                    local = values
                    subtests.bind(stmt.target, item, local)
                    if stmt.lineno == 4131:
                        yield Event(parent, stmt.lineno, "stricmp-variant", [], local, ast.unparse(stmt.iter))
                    yield from self.sequence(stmt.body, local, parent)
                continue
            if isinstance(stmt, ast.With):
                current = parent
                for item in stmt.items:
                    expr = item.context_expr
                    if isinstance(expr, ast.Call) and ast.unparse(expr.func) == "self.subTest":
                        row = next(self.labels)
                        check(row["line"] == stmt.lineno, (row, stmt.lineno))
                        current = self.w.add(self.lane, "subtest", self.node.name, self.source, parent=current,
                                             inputs=row)
                        if "fixture_id" in values:
                            values["fixture"] = values["lifecycle"][values["fixture_id"]]
                yield from self.sequence(stmt.body, values, current)
                continue
            if isinstance(stmt, ast.If):
                if active(stmt):
                    condition = pure(stmt.test, values)
                    check(condition is not None or ast.unparse(stmt.test) == "base", ("branch", stmt.lineno))
                    yield from self.sequence(stmt.body if condition else stmt.orelse, values, parent)
                continue
            if isinstance(stmt, ast.Try):
                check(not any(active(n) for n in stmt.handlers + stmt.finalbody + stmt.orelse), "exception action")
                yield from self.sequence(stmt.body, values, parent)
                continue
            for call in expressions(stmt):
                yield self.event(call, values, parent)
            self.assign(stmt, values)

    def event(self, call, values, parent):
        action, line = ast.unparse(call.func), call.lineno
        cmd = []
        output = values["self"].output
        if action == "self.compile":
            cmd = [self.tools["FORGE"], "lift", pure(call.args[0], values), "--executable", "--output", output,
                   "--diagnostics-format", "json"]
        elif action in ("self.program", "self.abort_output", "self.run_output_pipe"):
            cmd = [output]
        elif action == "bounded_fixture":
            pe = pure(call.args[0], values) if call.args else values["image"]("bounded-call")
            cmd = [self.tools["FORGE"], "inspect", pe, "--format", "json"]
        elif action == "run":
            cmd = list(arguments(call.args, values))
            if line == 2877:
                cmd[2] = "0x170000000"
        elif action == "subprocess.run":
            cmd = pure(call.args[0], values)
        elif action.endswith((".write_bytes", ".write_text", ".replace")):
            cmd = [pure(call.func.value, values)]
            if action.endswith(".replace"):
                cmd.append(pure(call.args[0], values))
        elif action == "shutil.copyfile":
            cmd = list(arguments(call.args, values))
        check(None not in cmd, (line, ast.unparse(call), cmd))
        return Event(parent, line, action, cmd, values, ast.unparse(call))
