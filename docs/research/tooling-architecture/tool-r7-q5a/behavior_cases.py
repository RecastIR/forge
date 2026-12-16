"""Controlled codegen, native and Unicorn comparison batches from test_native.py."""
import ast
import json
import operator
from pathlib import PurePosixPath as Path

from obligations import assigned, fixture_bytes, logical, result
from origins import INT, check, encode, sha

SOURCE = "parent:" + INT + "test_native.py"
UNICORN = "parent:" + INT + "unicorn_reference.py"
HARNESS = "parent:tests/support/native_harness.cpp"
MASK = (1 << 64) - 1


def arithmetic(node, env):
    """Only the pinned arithmetic functions, never cases(), main() or the emulator."""
    for item in ast.walk(node):
        if isinstance(item, ast.Call):
            check(ast.unparse(item.func) in ("int", "min", "signed", "pred"), "non-arithmetic expression")
        check(not isinstance(item, (ast.Attribute, ast.Import, ast.ImportFrom, ast.With, ast.While)), "reference")
    if isinstance(node, ast.Lambda):
        return eval(compile(ast.Expression(node), SOURCE, "eval"), env)
    check(isinstance(node, ast.FunctionDef) and not node.decorator_list, "reference function")
    exec(compile(ast.Module(body=[node], type_ignores=[]), SOURCE, "exec"), env)
    return env[node.name]


def definitions(folder):
    root = folder / "parent"
    funcs = {n.name: n for n in ast.parse((root / INT / "test_native.py").read_bytes()).body
             if isinstance(n, ast.FunctionDef)}
    statements = funcs["cases"].body
    env = dict(__builtins__={}, min=min, int=int, MASK=MASK)
    sources = {"add": "add.exe", "image": "arithmetic.exe", "stack_image": "stack.exe", "cfg_image": "cfg.exe"}
    cases = {}
    for row in statements:
        if isinstance(row, ast.FunctionDef):
            arithmetic(row, env)
        if isinstance(row, ast.Expr) and isinstance(row.value, ast.Yield):
            name, image, export, fn = row.value.value.elts
            symbol = ast.literal_eval(export.slice) if isinstance(export, ast.Subscript) else "entry_point"
            ref = env[fn.id] if isinstance(fn, ast.Name) else arithmetic(fn, env)
            patch = dict(file="patched.exe", offset=4, opcode=1) if name.value == "patched addition" else None
            cases[name.value] = sources[image.id], symbol, ref, patch
        if isinstance(row, ast.For) and len(row.target.elts) == 2:
            for name, fn in (item.elts for item in row.iter.elts):
                cases[name.value] = "arithmetic.exe", name.value, arithmetic(fn, env), None
        elif isinstance(row, ast.For):
            loop, = [s for s in row.body if isinstance(s, ast.For)]
            fn, = [s for s in loop.body if isinstance(s, ast.FunctionDef)]
            for symbol, width, prefix, taken, fall in (item.elts for item in row.iter.elts):
                for opcode, pred, signed in (item.elts for item in assigned(statements, "conditions").elts):
                    check(pred.attr in ("lt", "ge", "eq", "ne", "le", "gt"), "Jcc predicate")
                    local = dict(env, pred=getattr(operator, pred.attr), width=width.value, is_signed=signed.value,
                                 taken=MASK if isinstance(taken, ast.Name) else taken.value, fallthrough=fall.value)
                    patch = dict(file=f"jcc-{width.value}-{opcode.value:x}.exe", opcode=opcode.value,
                                 prefix=prefix.args[0].value, offset=len(bytes.fromhex(prefix.args[0].value))-1)
                    cases[f"Jcc {width.value} {opcode.value:x}"] = (
                        "arithmetic.exe", symbol.value, arithmetic(fn, local), patch)
    check(len(cases) == 35, "native definitions")
    harness = (root / "tests/support/native_harness.cpp").read_text()
    check("std::hex << std::bit_cast<std::uint64_t>(result)" in harness, "harness encoding")
    tails, = [ast.literal_eval(s.iter) for s in funcs["check_harness_input"].body if isinstance(s, ast.For)]
    probes = [(b"", 0, b""), (b"1 2", 0, b"3\n"), *((b"1 2\n"+tail, 1, b"3\n") for tail in tails),
              (None, 1, b"")]
    code = (root / INT / "unicorn_reference.py").read_text()
    check('uc.__version__ != "2.1.4"' in code and 'timeout=1000000, count=instruction_limit' in code
          and 'instruction_limit=100' in code and 'return [execute(code, a, b).result for a, b in vectors]' in code,
          "engine lifetime")
    return cases, probes


class Batch:
    def __init__(self, lane, mode, cases):
        self.lane = lane
        self.mode = mode
        self.reports = {}
        self.images = {}
        self.progress = ["Unicorn 2.1.4"] if mode == "differential" else []
        self.markers = []
        for image, symbol, _, _ in cases.values():
            exports = self.images.setdefault(image, {})
            exports.setdefault(symbol, 0x1000 + 0x100*len(exports))
        _, _, _, invocation, self.forge, fixtures, self.opt, self.llc, self.inspect, self.harness, *self.linker = (
            lane.request["argv"])
        check(invocation == mode, "driver argument")
        self.fixtures = Path(fixtures)
        self.work = Path("/job") / lane.primary / "work"
        self.ir, self.optimized, self.obj, self.program = [self.work / v for v in ("lift.ll", "opt.ll", "func.o", "harness")]
        self.stdin = lane.w.artifacts[lane.primary+"/vectors.txt"]
        self.vectors = [tuple(int(v, 16) for v in line.split()) for line in self.stdin.splitlines()]
        check(len(self.vectors) == 272 and all(len(pair) == 2 for pair in self.vectors), "native batch")

    def step(self, kind, argv=(), *, owner=SOURCE, inputs=None, want=None, outputs=(), reference=""):
        return self.lane.step(self.anchor, kind, self.name, owner, argv=argv, seconds=45 if argv else None,
                              variant=self.variant, inputs=inputs, outputs=outputs, want=want, reference=reference)

    def prepare(self, row, case):
        self.anchor = row["id"]
        self.name = row["identity"]["label"]
        self.variant = ""
        image, symbol, fn, patch = case
        if image not in self.reports:
            table = self.images[image]
            data = dict(entry_point_rva=hex(table["entry_point"])) if image == "add.exe" else dict(
                exports=[dict(names=[key], rva=hex(rva)) for key, rva in table.items()])
            self.reports[image] = self.step("behavior-inspect", [self.forge, "inspect", self.fixtures / image,
                "--format", "json"], inputs=dict(fixture=self.lane.fixture), want=result(out=encode(dict(modules=[data]))))
        self.image = self.fixtures / image
        self.source = self.reports[image]
        self.rva = hex(self.images[image][symbol])
        if patch:
            self.image = self.work / patch["file"]
            self.source = self.step("behavior-patch", inputs=dict(image=self.source, symbol=symbol, **patch),
                                    outputs=[(self.image.name, fixture_bytes(image, symbol, patch))])
        self.stdout = "".join(f"{fn(a, b) & MASK:x}\n" for a, b in self.vectors).encode()
        self.reference = None
        if self.mode == "differential":
            # One independent engine is required for each indexed input. The
            # controlled arithmetic values never substitute for a real run.
            data = b"".join(encode([i, a, b, text.decode(), "completed"])+b"\n"
                            for i, ((a, b), text) in enumerate(zip(
                                self.vectors, self.stdout.splitlines(), strict=True)))
            for status in ("starting", "completed"):
                self.progress.append(f"{self.name} {self.rva} unicorn 272 {status}; fresh engine per input")
                marker = dict(case=self.name, rva=self.rva, inputs=272, status=status)
                if status == "completed":
                    marker["elapsed_seconds"] = 0.0
                self.markers.append(json.dumps(marker, sort_keys=True))
            self.reference = self.step("unicorn-batch", owner=UNICORN, inputs=dict(
                image=self.source, rva=self.rva, fresh_per_input=True, timeout_us=1000000,
                instruction_limit=100, flags=2, version="2.1.4", vectors=sha(self.stdin)),
                want=logical(dict(markers=["starting", "completed"], simulated=True, indexed=272)),
                outputs=[("observations.jsonl", data)])
        if self.mode == "codegen":
            self.emit(False)
            self.object(self.optimized, self.sources[self.optimized])
        self.emit(True)

    def emit(self, wrapper):
        signature = ["--signature", "i64(i64,i64)"] if wrapper else []
        body = f"define internal void @forge_lifted_{int(self.rva,16):x}() {{ ret void }}\n"
        if wrapper:
            body += "define i64 @forge_lifted(i64 %a, i64 %b) { ; opaque simulated body }\n"
        raw = ("; simulated shape only\n"+body).encode()
        base = self.step("behavior-lift", [self.forge, "lift", self.image, "--rva", self.rva,
                         "--output", self.ir, *signature], inputs=dict(source=self.source, wrapper=wrapper),
                         outputs=[(self.ir.name, raw)])
        if wrapper:
            self.step("behavior-verify", [self.opt, "-passes=verify", "-disable-output", self.ir],
                      inputs={"ir": base})
        opt = self.step("behavior-opt", [self.opt, "-S", "-passes=default<O2>", self.ir, "-o", self.optimized],
                        inputs={"ir": base}, outputs=[(self.optimized.name, b"; O2\n"+raw)])
        self.sources = {self.ir: base, self.optimized: opt}

    def object(self, source, origin):
        obj = self.step("behavior-object", [self.llc, "-O=2", "-filetype=obj", source, "-o", self.obj],
                        inputs=dict(source=origin), outputs=[(self.obj.name, fixture_bytes("opaque-object", origin))])
        self.step("behavior-readobj", [self.inspect, "--file-headers", self.obj], inputs=dict(object=obj),
                  want=result(out=b"Mach-O arm64"))
        return obj

    def consume(self, row, probes):
        self.anchor = row["id"]
        self.variant = row["identity"]["variant"]
        source = self.ir if self.variant == "baseline" else self.optimized
        obj = self.object(source, self.sources[source])
        if self.mode == "codegen":
            self.progress.append(f"{self.name} {self.rva} codegen OK")
            return
        self.progress.append(f"{self.name} {self.rva} {self.variant} 272 compared; llc -O=2")
        if self.variant == "o2":
            self.progress.append(f"{self.name} {self.rva} {self.mode} 272")
        binary = self.step("behavior-link", [*self.linker, self.harness, self.obj, "-o", self.program],
                           inputs=dict(object=obj, harness=HARNESS),
                           outputs=[(self.program.name, fixture_bytes("opaque-program", obj))])
        if row["expect"]["effects"]["harness_rejections"]:
            for data, status, output in probes:
                self.step("harness-input", [self.program], inputs=dict(executable=binary,
                          stdin="directory" if data is None else data.hex()), want=result(status, out=output))
        self.step("harness-batch", [self.program], inputs=dict(executable=binary, stdin=sha(self.stdin),
                  batch=self.reference, vectors=row["request"]["inputs"]["vectors"]),
                  reference=UNICORN if self.reference else SOURCE,
                  want=result(out=self.stdout, effects=dict(compared=272)), outputs=[("stdout", self.stdout)])


def attach(lane, mode, definitions_):
    cases, probes = definitions_
    batch = Batch(lane, mode, cases)
    names = []
    for row in lane.rows:
        if row["identity"]["kind"] == "behavior":
            name = row["identity"]["label"]
            names.append(name)
            batch.prepare(row, cases[name])
        if row["identity"]["kind"] == "behavior-variant":
            check(row["identity"]["label"] == names[-1], "behavior variant")
            batch.consume(row, probes)
    check(names == list(cases) and len(batch.reports) == 4, "behavior inventory")
    outputs = [("junit.stdout", ("\n".join(batch.progress)+"\n").encode())]
    if batch.markers:
        outputs.append(("reference-batches.log", ("\n".join(batch.markers)+"\n").encode()))
    batch.name, batch.variant = mode, ""
    batch.step("behavior-complete", outputs=outputs, want=logical(dict(
        cases=len(names), batch_markers=len(batch.markers), timings="unavailable")))
