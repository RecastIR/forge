"""Project the two GuestExecution tables without inspecting, lifting or running a PE.

The only input to lowering is a hash-pinned definition. Keep the arithmetic,
loop order and harness input expressions. Replace effects by obligations and
PE edits by identities. No source or expression is taken from the submission.
"""
import ast
import copy
from contextlib import contextmanager
from pathlib import PurePosixPath as Path
import signal
import struct

from obligations import fixture_bytes, logical, result
from origins import check, encode

MASK = (1 << 64) - 1
BASE = 0x70000000
TOP = BASE + 4096
RSP = TOP - 40


class Exports(dict):
    """Stable stand-ins shared by all methods in a synthetic suite."""
    def __missing__(self, name):
        self[name] = 0x1000 + len(self) * 16
        return self[name]


def pairs_bytes(pairs):
    return "".join(f"{a & MASK:x} {b & MASK:x}\n" for a, b in pairs).encode()


def hex_lines(values):
    return "".join(f"{v & MASK:x}\n" for v in values).encode()


class Table:
    def __init__(self, w, lane, owner):
        self.w, self.lane, self.owner = w, lane, owner
        request = w.rows[lane + "#0"]["request"]
        self.cwd = request["cwd"]
        self.work = Path("/job", lane, "work")
        self.forge, image, self.opt, self.llc, self.normal, self.state, *self.linker = request["argv"][3:]
        self.image = Path(image)
        self.contract = dict(x.split("=", 1) for x in request["env"])["FORGE_TEST_LIFT_CONTRACT"]
        self.exports = Exports()
        self.base = self.image_base = 0x140000000
        self.sections = {name: dict(rva=hex(address), raw_size=512) for name, address in
                         ((".text", 0x1000), (".literal", 0x4000), (".mutable", 0x5000), (".pool", 0x7000))}
        self.parent = w.last[lane]
        self.products = {}
        self.variant = ""
        self.image_id = request["inputs"]["fixture"][0]
        self.inspect(self.image)

    def va(self, section):
        return self.base + int(self.sections[section]["rva"], 16)

    @contextmanager
    def subTest(self, **params):
        before = self.parent
        self.parent = self.add("subtest", self.w.rows[before]["identity"]["label"], inputs=params)
        try:
            yield
        finally:
            self.parent = before

    def add(self, kind, label, *, argv=(), output=None, seconds=30, inputs=None, want=None, data=None):
        dependencies = {str(a): self.products[a] for a in argv if a in self.products}
        payload = {"products": dependencies, **(inputs or {})}
        products = []
        if output:
            payload["path"] = str(output)
            index = self.w.positions[self.lane]
            path = f"{self.lane}/retained/{index}/{output.name}"
            if data is None:
                data = fixture_bytes(kind, self.lane, index, list(map(str, argv)), payload)
            products.append(self.w.file(path, data))
        rid = self.w.add(self.lane, kind, label, self.owner, parent=self.parent, argv=argv, cwd=self.cwd,
                         variant=self.variant, seconds=seconds, inputs=payload, want=want, files=products)
        if output:
            self.products[output] = rid
        return rid

    def inspect(self, image, error=False):
        argv = [self.forge, "inspect", image]
        if error:
            self.add("invalid-image", image.name, argv=argv, seconds=10, want=result(1, err=b"virtual section\n"))
        else:
            out = encode(dict(simulated=True, image=image.name, image_base_va=hex(self.base),
                              symbols=[dict(ordinal=1)] if image.name == "thunks.exe" else []))
            self.products[image] = self.add("inspect", image.name, argv=[*argv, "--format", "json"],
                                            inputs=dict(fixture=self.image_id), want=result(out=out))

    def edit(self, name, *recipe):
        path = self.work / (name + ".exe")
        self.add("modified-image", name, output=path, inputs=dict(recipe=recipe, fixture=self.image_id))
        return path

    def edit_ir(self, path, operation, source=None):
        self.add("modified-ir", path.name, output=path, inputs=dict(operation=operation,
                 original=self.products[source] if source else "inline"))

    def variants(self, name, *, state=False, corrupt_return=None, incoming_bits=None, image=None):
        path = self.work / (name + ".ll")
        signature = [] if state else ["--signature", "i64(i64,i64)"]
        self.add("lift", name, output=path,
                 argv=[self.forge, "lift", image or self.image, "--rva", hex(self.exports[name]), "--output",
                       path, *signature])
        if state or corrupt_return or incoming_bits is not None:
            self.edit_ir(path, dict(state=state, corrupt=corrupt_return, incoming=incoming_bits), path)
        return self.compile_variants(path, state)

    def rebased_command(self, name, base, image):
        return [self.contract, "--emit-rebased", image, hex(self.exports[name]), hex(base)]

    def emit(self, path, argv, repeat=False):
        data = fixture_bytes("emit", list(map(str, argv)), self.products.get(argv[2]))
        self.add("emit", path.name, argv=argv, output=path, want=result(out=data), data=data)
        if repeat:
            self.add("repeat-emit", path.name, argv=argv, inputs=dict(equal_to=self.products[path]),
                     want=result(out=data))

    def rebased(self, name, base, image=None):
        path = self.work / (name + "-rebased.ll")
        self.emit(path, self.rebased_command(name, base, image or self.image), repeat=True)
        return self.compile_variants(path)

    def failure(self, command, reason):
        self.add("invalid-rebase", str(command[2]), argv=command, seconds=10, want=result(1, err=reason.encode()))

    def reject(self, leaf, reason, image=None, code="LIFT_IMAGE_MEMORY", missing=False):
        output = self.work / (leaf + ".ll" if missing else "rejected.ll")
        diagnostic = dict(code=code, message=reason)
        if missing:
            diagnostic.update(stage="lifting")
        elif code.startswith("LIFT_"):
            diagnostic.update(context=dict(instruction_rva=hex(self.exports[leaf]), bytes="00"))
        effects = dict(publication=False, existing=None if missing else b"sentinel".hex())
        self.add("rejected-lift", leaf, seconds=30 if missing else 10,
                 argv=[self.forge, "lift", image or self.image, "--rva", hex(self.exports[leaf]),
                       "--signature", "i64(i64,i64)", "--diagnostics-format", "json", "--output", output],
                 want=result(1, err=encode(diagnostic), effects=effects))

    def compile_variants(self, ir, state=False):
        optimized = ir.with_suffix(".o2.ll")
        self.add("opt", ir.name, output=optimized,
                 argv=[self.opt, "-S", "-passes=verify,default<O2>,verify", ir, "-o", optimized])
        for self.variant, source in (("baseline", ir), ("o2", optimized)):
            obj, exe = source.with_suffix(".o"), source.with_suffix(".exe")
            self.add("object", obj.name, output=obj, argv=[self.llc, "-filetype=obj", source, "-o", obj])
            self.add("link", exe.name, output=exe,
                     argv=[*self.linker, self.state if state else self.normal, obj, "-o", exe])
            yield exe
        self.variant = ""

    def binary(self, exe, expected, stdin=b"", rule="bytes"):
        self.add("guest-return", exe.name, argv=[exe], inputs=dict(stdin=stdin.hex(), rule=rule),
                 want=result(out=bytes(expected)))

    def expect(self, exe, a, b, value):
        self.sequence(exe, [(a, b)], [value])

    def sequence(self, exe, pairs, expected):
        self.binary(exe, hex_lines(expected), pairs_bytes(pairs))

    def trap(self, exe, pairs):
        self.add("trap", exe.name, argv=[exe], seconds=15, inputs=dict(stdin=pairs_bytes(pairs).hex()),
                 want=result(-int(signal.SIGTRAP), outcome="signal"))

    def stats(self, image, base, ir, *, rejected=False, checks=None):
        self.add("image-stats", ir.name, argv=[self.contract, "--image-stats", image, hex(base), ir],
                 want=result(1, err=b"unexpected image constructor destination") if rejected
                 else result(out=encode(dict(simulated=True, **(checks or {})))))

    def counted(self, ir, *, rejected=False):
        measured = ir.with_suffix(".visits.ll")
        data = fixture_bytes("counted", self.products[ir])
        self.add("resolver", ir.name, argv=[self.contract, "--count-resolver-blocks", ir],
                 output=None if rejected else measured, data=data,
                 want=result(1, err=b"unmeasured call in image resolver") if rejected else result(out=data))
        return measured

    def scaling(self, node):
        if node.name == "test_counts_pointer_walking_resolver":
            ir = self.work / "linear-cursor.ll"
            inputs = b"0 0\n1 0\n0 0\n"
            self.edit_ir(ir, "linear-cursor")
            for exe in self.compile_variants(ir):
                self.binary(exe, b"0\n1\n0\n", inputs)
            for exe in self.compile_variants(self.counted(ir)):
                self.binary(exe, hex_lines([3, 34, 3]), inputs)
            delegated = self.work / "delegated-cursor.ll"
            self.edit_ir(delegated, "delegate", ir)
            for exe in self.compile_variants(delegated):
                self.binary(exe, b"0\n1\n0\n", inputs)
            self.counted(delegated, rejected=True)
            return

        check(node.name == "test_relocation_heavy_lookup", node.name)
        loop, = (stmt for stmt in node.body if isinstance(stmt, ast.For))
        for fields in ast.literal_eval(loop.iter):
            image = self.image.with_name(f"image-ranges-{fields}.exe")
            self.inspect(image)
            base = self.base + 0x1000000
            start = base + 0x1000
            hits = [base+0x4000, base+0x5000, start] + [start+16*i+8 for i in range(fields)]
            inputs = pairs_bytes([(addr, 0) for addr in hits])
            remaining = pairs_bytes([(start+16*i, 0) for i in range(1, fields)])
            ir = self.work / f"ranges-{fields}-current.ll"
            self.emit(ir, [self.contract, "--emit-rebased", image, "0x1000", hex(base)], repeat=True)
            self.stats(image, base, ir, checks=dict(selected_sections=3, intervals=len(hits),
                                                   ir_bytes=len(self.w.artifacts[self.path(ir)]), resolver_blocks=8))
            expected = [0, 0, 0x78563412] + [start]*fields + [0x78563412]*(fields-1)
            for exe in self.compile_variants(ir):
                self.binary(exe, hex_lines(expected), inputs + remaining)
                self.expect(exe, start+9, 0, start >> 8)
                for address in (start-1, start+1, start+4, start+16*fields-3,
                                start+16*(fields//2)+5, start+16*(fields-1)+1):
                    self.trap(exe, [(address, 0)])
            for exe in self.compile_variants(self.counted(ir)):
                self.binary(exe, hex_lines([4]*len(hits)), inputs, dict(minimum=1, maximum=len(hits).bit_length()+4))
            self.w.add(self.lane, "not-started", "previous", self.owner, parent=self.parent,
                       inputs=dict(fields=fields), branch="FORGE_TEST_PREVIOUS_LIFT_CONTRACT absent",
                       want=logical(outcome="not-started"))

    def path(self, product):
        return self.w.rows[self.products[product]]["artifacts"][0]["path"]


# Side effects in the pinned tables, indexed at their statement boundaries.
# Dropped expressions are static PE checks retained on the enclosing method.
STACK = {
    213: 'self.binary(exe, 2 * struct.calcsize("<I7QI"), rule="length")',
    287: 'self.emit(ir, [self.contract, "--emit-rebased", IMAGE, hex(rva), hex(base)])',
    310: 'self.reject(name, "", code=code, missing=True)',
    314: "",
}
IMAGE = {
    171: 'self.add("host-object", host.name, argv=[*self.linker, "-x", "c++", "-", "-c", "-o", host], '
         'inputs=dict(stdin=source.hex()), output=host)',
    178: 'self.add("host-link", exe.name, argv=[*self.linker, *objects, "-o", exe], output=exe)',
    195: 'self.failure(self.rebased_command("update_alias", base, IMAGE), message)',
    202: "", 203: "",
    213: 'self.failure(self.rebased_command("pointer_va", selected, image), '
         'f"LIFT_IMAGE_MEMORY stripped {hex(selected)} {hex(self.base)}")',
    216: "",
    311: 'self.emit(preferred, self.rebased_command("load64", self.base, image))',
    323: "", 328: "", 329: "", 330: "",
    334: 'self.edit_ir(omitted, "omit-tail-store", ir)',
    343: "",
    344: 'self.edit_ir(redirected, "redirect-store", ir)',
    346: 'self.stats(image, self.base+delta, redirected, rejected=True)',
    396: 'self.failure(self.rebased_command("load32", base+1, image), '
         '"selected guest load base overflows section .pool")',
    417: "",
    451: 'self.add("lift", "load32", argv=[self.forge, "lift", image, "--rva", hex(self.exports["load32"]), '
         '"--signature", "i64(i64,i64)", "--output", self.work / "budget.ll"], output=self.work / "budget.ll")',
    580: "self.inspect(image)", 590: "self.inspect(image, error=True)",
    675: "", 680: "", 681: "expected = 0x1234 if size else base + resume",
    724: 'self.emit(ir, [self.contract, "--emit-rebased", image, hex(entry), hex(self.base)])',
    726: 'self.stats(image, self.base, ir, checks=dict(virtual_bytes=size))',
    727: "", 728: "expected = 0x1234 if size else self.base + entry + 9",
    733: "", 734: "", 735: "", 736: "", 737: "", 740: "", 741: "expected = 0x1234", 742: "",
    743: 'image = self.edit("protected-continuation", 743)',
    748: "", 749: 'image = self.edit("protected-continuation", 749)',
}
ALLOWED = set("""
self.variants self.trap self.expect self.sequence self.subTest self.binary self.compile_variants
self.edit self.inspect self.add self.emit self.reject self.failure self.edit_ir self.stats self.va
self.rebased self.rebased_command int int.from_bytes address.to_bytes exposed.index initial_slots
expected.extend bytearray range hex struct.pack struct.calcsize sum dict source.hex Path
Path(IMAGE).with_name variant.with_suffix
""".split())


class Lower(ast.NodeTransformer):
    def __init__(self, replacements):
        self.replacements = replacements

    def visit(self, node):
        if isinstance(node, (ast.FunctionDef, ast.Import, ast.ImportFrom)):
            return None
        if isinstance(node, ast.stmt) and node.lineno in self.replacements:
            return ast.parse(self.replacements[node.lineno]).body
        return super().visit(node)

    def visit_Expr(self, stmt):
        call = stmt.value
        if isinstance(call, ast.Call) and ast.unparse(call.func).startswith("self.assert"):
            if isinstance(call.args[0], ast.Call) and ast.unparse(call.args[0].func) == "run":
                return ast.parse("self.binary(exe, " + ast.unparse(call.args[1]) + ")").body
            return None
        return self.generic_visit(stmt)

    def visit_Call(self, call):
        fn = ast.unparse(call.func)
        if fn == "self.edit":
            call.args[1] = ast.Constant(call.lineno)
        if fn in ("config", "records", "descriptor", "large"):
            call.func = ast.parse("self.edit", mode="eval").body
            call.args.insert(0, ast.Constant(dict(config="guard", records="relocation", descriptor="thunks",
                                                  large="large-writable")[fn]))
        if fn == "image_stats":
            call.func = ast.parse("self.stats", mode="eval").body
        return self.generic_visit(call)


def project(table, method, node, owner):
    table.parent, table.owner = method, owner
    if "image_scaling.py:" in owner:
        table.scaling(node)
        return
    tree = ast.Module(body=copy.deepcopy(node.body), type_ignores=[])
    Lower(STACK if "test_stack.py:" in owner else IMAGE).visit(tree)
    ast.fix_missing_locations(tree)
    for child in ast.walk(tree):
        if isinstance(child, ast.Call):
            check(ast.unparse(child.func) in ALLOWED, (owner, ast.unparse(child.func)))
        if isinstance(child, ast.Attribute):
            check(not child.attr.startswith("_"), child.attr)
        check(not isinstance(child, (ast.Import, ast.ImportFrom, ast.Lambda, ast.FunctionDef, ast.While)), owner)

    def slots(invocation):
        return [0xabcdef0123456000 + invocation*0x1000 + i*0x101 for i in range(7)]

    # This is the finite numeric projection of a trusted local definition only.
    env = dict(__builtins__={}, int=int, range=range, hex=hex, sum=sum, dict=dict, bytearray=bytearray,
               struct=struct, initial_slots=slots, Path=Path, self=table, MASK=MASK, BASE=BASE, TOP=TOP,
               RSP=RSP, IMAGE=table.image)
    exec(compile(tree, owner, "exec"), env)
