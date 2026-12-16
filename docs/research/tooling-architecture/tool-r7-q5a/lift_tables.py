"""Extract bounded tables of lift helper arguments, without a PE or a driver."""
import ast
from copy import deepcopy
import struct

from origins import check, sha


def call_name(node):
    return ast.unparse(node.func) if isinstance(node, ast.Call) else ""


def normalize(item):
    if isinstance(item, bytes):
        return {"hex": item.hex()} if len(item) <= 64 else {"bytes": len(item), "sha256": sha(item)}
    if isinstance(item, (list, tuple)):
        return list(map(normalize, item))
    return item


class Loops(ast.NodeTransformer):
    """Keep only finite scalar expressions, nested labels and argument capture."""
    def visit_With(self, node):
        expr, = node.items
        check(call_name(expr.context_expr) == "self.subTest", node.lineno)
        return [ast.Expr(self.visit(expr.context_expr)), *[self.visit(n) for n in node.body]]

    def visit_Expr(self, node):
        # Extract an inner launch from an assertion without evaluating
        # the assertion, its other operands or any reported diagnostic.
        nested = [c for c in ast.walk(node) if call_name(c) in ("lift", "self.invoke")]
        check(len(nested) <= 1, "ambiguous helper order")
        return ast.Expr(self.visit(nested[0])) if nested else ast.Pass()

    def visit_Call(self, node):
        name = call_name(node)
        if name in ("self.subTest", "lift", "self.invoke"):
            args = [ast.Constant(name), ast.Constant(node.lineno)]
            if name != "self.invoke":
                args += [self.visit(n) for n in node.args]
            options = [] if name == "self.invoke" else [self.visit(kw) for kw in node.keywords]
            capture = {605: "opcode encoded", 643: "spelling code", 681: "block instruction opcode encoded",
                       693: "origin target", 971: "claimed", 1017: "opcode code"}
            if node.lineno in capture:
                fields = capture[node.lineno].split()
                data = ast.Dict([ast.Constant(key) for key in fields], [ast.Name(key, ast.Load()) for key in fields])
                options.append(ast.keyword("fields", data))
            return ast.Call(ast.Name("record", ast.Load()), args, options)
        if name == "layout.directory":
            check(ast.literal_eval(node.args[0]) == 3, node.lineno)
            return ast.Tuple([ast.Constant(0x3000), ast.Constant(36)], ast.Load())
        check(name in {"hex", "len", "bytes.fromhex", "nop", "enumerate", "range",
                       "flagged.format", "spelling.startswith", "struct.pack"} or
              name.endswith(".strip") and isinstance(node.func.value, ast.JoinedStr), (node.lineno, name))
        return self.generic_visit(node)

    def visit_FunctionDef(self, node):
        check(node.name == "nop" and not node.decorator_list, node.name)
        return self.generic_visit(node)


def selected(method):
    if method.name == "test_cyclic_state_and_reachability":
        return [n for n in method.body if n.lineno > 525]
    check(method.name == "test_inferred_leaf_boundaries_and_effects", method.name)
    rows = []
    for node in method.body:
        if node.lineno <= 899 or isinstance(node, ast.FunctionDef):
            continue
        if isinstance(node, ast.Assign):
            if not any(call_name(c) in ("lift", "self.invoke") for c in ast.walk(node)) and (
                    ast.unparse(node.targets[0]) not in ("literal", "sparse", "nop", "cs_nop")):
                continue
        rows.append(node)
    return rows


def commands(method):
    # Unavailable PE coordinates are declared simulation parameters.
    entries = []

    def record(name, site, *args, **kwargs):
        entries.append((name, site, normalize(args), kwargs))

    env = dict(__builtins__={}, len=len, range=range, enumerate=enumerate, hex=hex, bytes=bytes,
               struct=struct, record=record, entry=0x1000, caller=0x1000, start=0x4000, end=0x15000,
               fixup=0x4100, recorded_callee=0x1100, tls_index="tls_index", partial_record="partial_record",
               partial_after_complete_records="partial_after_complete_records")
    tree = ast.Module(deepcopy(selected(method)), [])
    table = ast.fix_missing_locations(Loops().visit(tree))
    for node in ast.walk(table):
        check(not isinstance(node, (ast.Import, ast.ImportFrom, ast.While, ast.With, ast.Try, ast.Lambda)), "table")
        if isinstance(node, ast.Attribute):
            check(node.attr in ("fromhex", "format", "strip", "startswith", "pack"), node.attr)
    exec(compile(table, "<lift argument tables>", "exec"), env)
    check(len(entries) <= 300, "lift table bound")
    return entries
