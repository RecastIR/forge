"""Proposed helper-level projection of Imports. SavedImports stays with dispatch."""
import ast
from collections import Counter
from pathlib import PurePosixPath as Path

from obligations import anchor, fixture_bytes, functions, logical, result
from origins import DIFF, INT, check, encode, sha
from subtests import bind, expansion, value

DRIVER = "parent:"+INT+"test_imports.py"
METHODS = ("self.invoke", "self.invoke_lift", "self.report", "self.parse_failure",
           "diff.analyze", "diff.parse_lift_failure")


def resolve(expression, env):
    if isinstance(expression, ast.IfExp):
        check(ast.unparse(expression.test) == "prefix == '48ff25'", "conditional argument")
        return value(expression.body if env["prefix"] == "48ff25" else expression.orelse, env)
    if isinstance(expression, ast.Name) and expression.id == "reason" and isinstance(env["reason"], dict):
        # Declared synthetic PE size for the header reservation test.
        check("SizeOfImage" in env["reason"]["expression"], "header message")
        return ("PE image overlaps the guest stack [0x70000000, 0x70001000) "
                "at selected image base 0x70000000 with SizeOfImage 0x6000")
    return value(expression, env)


def contains(statement):
    return any(isinstance(n, ast.Call) and ast.unparse(n.func) in (*METHODS, "self.subTest")
               for n in ast.walk(statement))


def calls(method, anchors, start):
    current = start
    observed = []

    def walk(body, env, indices, failure=None):
        nonlocal current
        for node in body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                env[node.targets[0].id] = value(node.value, env)
            if not contains(node):
                continue
            if isinstance(node, ast.For):
                group = expansion(node, method, env)
                check(isinstance(group, list) and len(group) <= 64, node.lineno)
                for index, item in enumerate(group):
                    inner = env.copy()
                    bind(node.target, item, inner)
                    yield from walk(node.body, inner, indices+[(node.lineno, index)], failure)
            elif isinstance(node, ast.If):
                condition = ast.unparse(node.test)
                if condition == "ctx['opcode'] == 'JMP64m'":
                    take = env["raw"] != "ffe0"
                else:
                    check(condition == "continuation == 'ff20'", condition)
                    take = env["continuation"] == "ff20"
                yield from walk(node.body if take else node.orelse, env.copy(), indices, failure)
            elif isinstance(node, ast.With):
                expression, = node.items
                expr = expression.context_expr
                if ast.unparse(expr.func) == "self.subTest":
                    key = node.lineno, tuple(indices)
                    observed.append(key)
                    current = anchors[key]
                    yield from walk(node.body, env.copy(), indices, failure)
                else:
                    check(ast.unparse(expr.func) in ("self.assertRaises", "self.assertRaisesRegex"), node.lineno)
                    yield from walk(node.body, env.copy(), indices, ast.unparse(expr))
            else:
                sites = [n for n in ast.walk(node) if isinstance(n, ast.Call) and ast.unparse(n.func) in METHODS]
                site, = sites
                yield current, site, env, indices, failure

    yield from walk(method.body, {}, [])
    check(observed == list(anchors), method.name+" subtest anchors")


def layout(lane):
    groups = {}
    for row in lane.rows:
        key = row["identity"]
        if not key["label"].startswith("Imports."):
            continue
        name = key["label"]
        sites = groups.setdefault(name, {"subtests": {}})
        if key["kind"] == "imports-inspect":
            sites["start"] = row["id"]
        if key["kind"] == "subtest":
            labels = row["request"]["inputs"]
            signature = labels["line"], tuple(map(tuple, labels["loops"]))
            sites["subtests"][signature] = row["id"]
    return groups


class Invocations:
    def __init__(self, lane, name, metadata):
        self.lane, self.name, self.metadata = lane, name, metadata
        self.forge, self.fixtures = lane.request["argv"][4:6]
        self.work = Path("/job") / lane.primary / "work"
        self.preceding = None
        self.active = None
        self.analysis = None

    def direct(self, site, env):
        status = ast.literal_eval(site.keywords[0].value)
        args = [self.forge, "lift"]
        effects = dict(published=False)
        if site.lineno in (85, 92):
            args.extend([self.fixtures+"/last-error.exe", "--rva", "0x1000", "--output", self.work/"lifted.ll"])
            if status == 2:
                args.append(env["flag"])
                return args, result(2, err=b"signature required", effects=effects)
            diagnostic = dict(message="--runtime", context=dict(signature="register-state"))
        else:
            partial = site.lineno == 323
            check(partial or site.lineno == 354, "executable diagnostics")
            args.extend([self.work/("partial.exe" if partial else "unproved.exe"), "--executable", "--output",
                         self.work/("program" if partial else "lifted.ll")])
            context = dict(recovery_complete=False)
            if partial:
                context.update(import_symbol="SwitchToThread", imports=[dict(dll="kernel32.dll", name="GetLastError")],
                               unresolved_calls=[dict(caller_rva="0x1000", instruction_rva="0x1000", target_rva="0x1100")])
            else:
                # Include the six-byte call and two-byte test, then the
                # exact bytes before the first matching indirect call.
                body = b"".join(bytes.fromhex(item[0]) + bytes(4) if isinstance(item, list)
                                else bytes.fromhex(item) for item in env["body"])
                offset = 8 + body.index(bytes.fromhex(env["call"]))
                context.update(opcode="CALL64r", bytes=env["call"], instruction_rva=hex(0x1000 + offset))
                effects["preserved"] = "previous output"
            diagnostic = dict(code="LIFT_UNSUPPORTED_CONTROL_FLOW", context=context)
        return [*args, "--diagnostics-format", "json"], result(status, err=encode(diagnostic), effects=effects)

    def invoke(self, site, env):
        opts = []
        for expr in site.args[1:]:
            if isinstance(expr, ast.Starred):
                opts.extend(value(expr.value, env))
            else:
                opts.append(value(expr, env))
        opts = opts or ["--signature", "i64(i64,i64)", "--runtime"]
        arguments = {kw.arg: resolve(kw.value, env) for kw in site.keywords}
        entry = arguments.get("entry", {"expression": "self.root"})
        check(entry["expression"] in ("self.root", "self.helper"), "entry")
        image = self.work / "guest.exe"
        args = [self.forge, "lift", image, "--rva", "0x1100" if entry["expression"] == "self.helper" else "0x1000",
                "--output", self.work / "lifted.ll", "--diagnostics-format", "json", *opts]
        if "reason" not in arguments:
            return args, result(effects=dict(published=True))
        context = dict(input=str(image))
        for key, field in (("symbol", "import_symbol"), ("name", "import_dll")):
            if key in arguments:
                context[field] = arguments[key]
        check(all(type(v) is str for v in (*context.values(), arguments["code"], arguments["reason"])), site.lineno)
        if site.lineno == 241:
            context.update(caller_rva="0x1000", call_site_rva="0x1004", function_rva="0x1200", opcode="CPUID")
        if site.lineno == 401:
            context.update(import_dll="KERNEL32.dll")
        diagnostic = dict(code=arguments["code"], message=arguments["reason"], context=context)
        return args, result(1, err=encode(diagnostic), effects=dict(published=False, preserved="previous module"))

    def analyze(self, rid, inputs):
        target = "parent:" + DIFF + "differential.py"
        image = self.work / "guest.exe"
        section = dict(name=".text", rva="0x1000", permissions="r-x", virtual_size=515, raw_size=1024, file_offset=512)
        module = dict(image_kind="exe", machine="AMD64", sections=[section], relocations=[],
                      exports=[dict(names=["last_error"], rva="0x1000")])
        inspection = dict(schema_version=1, inspection=dict(status="completed", root_module=0), modules=[module])
        function = dict(start_rva="0x1000", end_rva="0x1100", status="valid", liftable=True)
        analysis = dict(schema_version=1, functions=[function])
        pairs = [("inspect", inspection, []), ("analyze", analysis, ["--functions"])]
        members = []
        for action, data, options in pairs:
            raw = encode(data)
            stem = "inspect" if action == "inspect" else "analysis"
            members.append(self.lane.step(rid, "import-"+action, self.name, target,
                inputs=dict(inputs, image=self.active, export="last_error"),
                argv=[self.forge, action, image, *options, "--format", "json"], seconds=180,
                outputs=[(stem+".json", raw), (stem+".log", b"")], want=result(out=raw)))
        self.analysis = members
        return members[-1]

    def project(self, rid, site, env, indices, failure):
        kind = ast.unparse(site.func)
        owner = anchor(DRIVER, site)
        inputs = dict(expression=ast.unparse(site), loops=indices, inspection=self.metadata, fixture=self.lane.fixture)
        if kind == "diff.analyze":
            return self.analyze(rid, inputs)
        if kind == "diff.parse_lift_failure":
            check(self.analysis and self.active == self.preceding, self.name)
            return self.lane.step(rid, "import-leaf-parser", self.name, owner,
                inputs=dict(inputs, diagnostic=self.preceding, reports=self.analysis),
                want=logical(dict(accepted=True, decoder_calls="PE-dependent")))
        if kind == "self.parse_failure":
            check(self.preceding, self.name)
            return self.lane.step(rid, "import-parser", self.name, owner,
                inputs=dict(inputs, diagnostic=self.preceding, modification=bool(site.args)),
                want=logical(dict(rejection=failure, accepted=not failure, decoder_calls="PE-dependent")))
        if kind == "self.report":
            delayed = ast.unparse(site.args[0]) == "delayed"
            image = self.fixtures+"/last-error-delay.exe" if delayed else str(self.work/"guest.exe")
            modules = [dict(exports=[dict(names=["last_error"], rva="0x1000")])] if delayed else [
                dict(imports=[dict(normalized_name="kernel32.dll", symbols=[{"unresolved": True}]*3)])]
            report = dict(schema_version=1, inspection=dict(status="completed", root_module=0),
                          diagnostics=[], modules=modules)
            return self.lane.step(rid, "import-report", self.name, owner,
                inputs=dict(inputs, image=self.active if not delayed else self.lane.fixture),
                argv=[self.forge, "inspect", image, "--format", "json"], seconds=15, want=result(out=encode(report)))
        args, want = self.direct(site, env) if kind == "self.invoke" else self.invoke(site, env)
        outputs = []
        if isinstance(args[2], Path):
            # Bind each mutation independently even at repeated guest.exe paths.
            raw = fixture_bytes("simulated-import-image", owner, indices, self.name)
            inputs["image"] = sha(raw)
            outputs.append((args[2].name, raw))
        effects = want["effects"]
        if "preserved" in effects:
            outputs.append(("previous", effects["preserved"].encode()))
        if effects["published"]:
            outputs.append(("lifted.ll", fixture_bytes("simulated-import-ir", owner, indices)))
        command = self.lane.step(rid, "import-lift", self.name, owner,
            inputs=inputs, outputs=outputs, argv=args, seconds=15, want=want,
            branch="accepted" if effects["published"] else "refused")
        if kind == "self.invoke_lift":
            self.active = command
            if want["status"]:
                self.preceding = command
        return command


def attach(lane, folder):
    methods = dict(functions(folder / "parent" / INT / "test_imports.py", ["Imports"]))
    native = (folder / "parent" / DIFF / "native.py").read_text()
    check("COMMAND_TIMEOUT = 180" in native, "inspect and analysis timeout")
    groups = layout(lane)
    check(list(methods) == list(groups), "import selection")
    for name, method in methods.items():
        group = groups[name]
        replay = Invocations(lane, name, group["start"])
        for args in calls(method, group["subtests"], group["start"]):
            replay.project(*args)

    totals = Counter()
    for index in range(lane.w.positions[lane.lane]):
        row = lane.w.rows[f"{lane.lane}#{index}"]
        kind = row["identity"]["kind"]
        totals[kind] += 1
        if kind == "import-lift":
            totals["status"+str(row["expect"]["status"])] += 1
    lane.w.tallies[lane.lane] = dict(totals)
