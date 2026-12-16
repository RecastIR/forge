"""Finite subTest projection. Never import or evaluate the test scripts."""
import ast

from obligations import assigned
from origins import DIFF, INT, check, imports


def value(node, env):
    """Unknown PE-dependent leaf values retain the source expression and line."""
    if isinstance(node, ast.Name) and node.id in env:
        return env[node.id]
    if isinstance(node, (ast.Tuple, ast.List)):
        return [value(x, env) for x in node.elts]
    if isinstance(node, ast.Dict):
        return {value(k, env): value(v, env) for k, v in zip(node.keys, node.values, strict=True)}
    if isinstance(node, ast.Constant):
        return {"hex": node.value.hex()} if isinstance(node.value, bytes) else node.value
    if isinstance(node, ast.Call):
        key = ast.unparse(node.func)
        if key == "hex" and type(n := value(node.args[0], env)) is int:
            return hex(n)
        if key == "image" and type(n := value(node.args[0], env)) is str:
            return "executable-" + n + ".exe"
        if key == "dict":
            return {v.arg: value(v.value, env) for v in node.keywords}
    if isinstance(node, ast.Attribute) and node.attr == "name":
        base = value(node.value, env)
        if type(base) is str:
            return base
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and type(node.right) is ast.Constant:
        return value(node.right, env)
    return dict(expression=ast.unparse(node), line=node.lineno)


def bind(target, item, env):
    if isinstance(target, ast.Name):
        env[target.id] = item
    elif isinstance(target, (ast.Tuple, ast.List)):
        for pos, slot in enumerate(target.elts):
            if isinstance(slot, ast.Starred):
                bind(slot.value, item[pos:], env)
                break
            bind(slot, item[pos], env)
    else:
        raise ValueError(ast.unparse(target))


def reference_data(folder, role):
    base = folder / role / INT
    tree = ast.parse((base / "test_executable.py").read_bytes()).body
    env = {}
    for key in ("NAMES", "DYNAMIC_TLS", "IMPORT_TAIL", "AMSG_MARKERS", "AMSG_CASES", "MATHERR_CALLS",
                "STABLE_TARGET_GATES", "ARGV_LENGTH_CASES", "GUEST_BUFFER_CASES", "LIFECYCLE_TRANSLATED"):
        env[key] = value(assigned(tree, key), env)
    with imports(folder / "parent", DIFF + "reference"):
        import crt_abort
        import crt_puts
        import crt_vfprintf
        import entry_lifecycle
        import virtual_query

        env.update(abort={v: list(crt_abort.modes(v)) for v in crt_abort.VARIANTS},
                   puts=list(crt_puts.VARIANTS),
                   vfprintf={v: list(crt_vfprintf.failure_modes(v)) for v in crt_vfprintf.VARIANTS},
                   query=[r for r in virtual_query.cases() if r[0] != virtual_query.REFERENCE],
                   lifecycle={r["id"]: r for r in entry_lifecycle.load_manifest()["fixtures"]
                              if r.get("producer", "generate.py") == "generate.py"})
    env["legacy"] = (folder / "parent" / DIFF / "reference/termination/inputs.txt").read_text().splitlines()
    return env


def expansion(loop, method, env):
    expr = loop.iter
    key = ast.unparse(expr)
    if key == "crt_abort.VARIANTS":
        return list(env["abort"])
    if key == "crt_abort.modes(variant)":
        return env["abort"][env["variant"]]
    if key == "VARIANTS":
        return env["puts"] if method.name == "test_crt_puts" else list(env["vfprintf"])
    if key == "failure_modes(variant)":
        return env["vfprintf"][env["variant"]]
    if key == "query.cases()":
        return env["query"]
    if key.startswith("amsg_observations("):
        markers = "AMSG_MARKERS" in key
        prefix = "crt-amsg-" if markers else "crt-amsg-exit-"
        return [[prefix + case + ".exe", None] for case in env["AMSG_MARKERS" if markers else "AMSG_CASES"]]
    if key.startswith("legacy_observations("):
        prefix = ast.literal_eval(expr.func.value.args[1])
        return [[name, None] for name in env["legacy"] if name.startswith(prefix)]
    if key == "stable_target_images()":
        return [[m, k, f"executable-stable-{m}-{k}.exe"] for m in env["STABLE_TARGET_GATES"]
                for k in ("recorded", "inferred")]
    if key == "zip(bridges, guards)":
        return [["bridge." + k, "guard." + k] for k in ("ll", "o2.ll")]
    if method.name == "test_managed_services_require_process":
        rows = []
        for var in ("section_cases", "tls_cases"):
            comp = assigned(method.body, var)
            for pair in ast.literal_eval(comp.generators[0].iter):
                service = pair[1] + "CriticalSection" if var == "section_cases" else pair[0]
                rows.append([var, service, None])
        return rows + [value(v, env) for v in expr.elts[2:]]
    if key == "refused":
        return sorted(set(env["lifecycle"]) - set(env["LIFECYCLE_TRANSLATED"]))
    if key.startswith("stricmp_fixture.variants("):
        return [[name, None] for name in ("baseline.ll", "baseline.o2.ll")]
    if key.startswith("self.variants("):
        return ["increment_counter.exe", "increment_counter.o2.exe"]
    if key == "cases" and method.name == "test_immutable_specialized_targets_execute":
        stable = [[f"executable-stable-{m}-{k}.exe", 42] for m in env["STABLE_TARGET_GATES"]
                  for k in ("recorded", "inferred")]
        extra, = [n for n in method.body if isinstance(n, ast.AugAssign)]
        return stable + value(extra.value, env)
    if key in ("wrong", "forged"):
        # The lists start with mandatory replacements. Only these branches append.
        rows = list(env[key])
        for n in ast.walk(method):
            if isinstance(n, ast.If) and len(n.body) and isinstance(n.body[-1], ast.Expr):
                call = n.body[-1].value
                if isinstance(call, ast.Call) and ast.unparse(call.func) == key + ".append":
                    test = n.test
                    left = value(test.left, env)
                    right = value(test.comparators[0], env)
                    if left in right if isinstance(test.ops[0], ast.In) else left == right:
                        rows.append(value(call.args[0], env))
        return rows
    if key.endswith(".items()"):
        return list(value(expr.func.value, env).items())
    return value(expr, env)


def nested(node):
    return any(isinstance(n, ast.Call) and ast.unparse(n.func) == "self.subTest" for n in ast.walk(node))


def labels(method, globals_):
    def visit(body, env, indices):
        for node in body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                env[node.targets[0].id] = value(node.value, env)
            if not nested(node):
                continue
            if isinstance(node, ast.For):
                sequence = expansion(node, method, env)
                check(type(sequence) in (tuple, list) and len(sequence) <= 1024, ast.unparse(node.iter))
                for i, item in enumerate(sequence):
                    local = env.copy()
                    bind(node.target, item, local)
                    yield from visit(node.body, local, [*indices, [node.lineno, i]])
            elif isinstance(node, ast.With):
                for item in node.items:
                    expr = item.context_expr
                    if isinstance(expr, ast.Call) and ast.unparse(expr.func) == "self.subTest":
                        yield dict(line=node.lineno, loops=indices,
                                   parameters={arg.arg: value(arg.value, env) for arg in expr.keywords})
                yield from visit(node.body, env.copy(), indices)
            else:
                raise ValueError((method.name, node.lineno, type(node).__name__))

    return list(visit(method.body, globals_.copy(), []))
