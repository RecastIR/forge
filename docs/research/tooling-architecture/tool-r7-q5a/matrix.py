"""Read pure case tables from the pinned process source without loading a driver."""
import ast
from contextlib import nullcontext
from pathlib import PurePosixPath

from origins import INT, check

DRIVER = INT + "test_process.py"
BASE = 0x140000000
# Proposed fixture coordinates. They must reproduce each *reviewed method digest*,
# including the exact bytes of every request and answer affected by placement.
SECTIONS = {
    "image": [(".literal", 0x4000, 16), (".mutable", 0x5000, 16)],
    "stack": [(".rdata", 0x2000, 4136)],
    "crt-service-buffers": [(".extra", 0x5000, 32768), (".payload", 0xd000, 12), (".sink", 0xe000, 4096)],
    "executable-cmp16mi": [(".worda", 0x5000, 4), (".wordb", 0x6000, 4)],
}
EFFECTS = BASE + 0x3000
PAYLOAD = EFFECTS + 80
HELPERS = ("memory", "stack", "progress", "edge", "retired")
CALLS = {*HELPERS, "str", "int", "next", "list", "map", "dict", "Path", "case", "fault",
         "cases.append", "imports.append", "root.startswith", "METADATA.read", "self.subTest",
         "' '.join", "self.exercise", "self.exercise_retirement"}


def metadata(name):
    return dict(image_base_va=hex(BASE), sections=[dict(name=k, rva=hex(rva), virtual_size=n)
                                                  for k, rva, n in SECTIONS.get(name, [])])


class Tables:
    """No filesystem or subprocess implementations. Emit table entries only."""
    def __init__(self):
        self.rows = []

    def read(self, path):
        self.rows.append(("input", path))
        return None, metadata(path.stem)

    def subTest(self, **labels):
        self.rows.append(("subtest", labels))
        return nullcontext()

    def exercise(self, image, entry, cases, **options):
        self.rows.append(("batch", (image, entry, cases, options, None)))

    def exercise_retirement(self, pe, _bytes, _module, _exports, _effects, cases, root, _evidence):
        self.exercise(pe, root, cases)


def selected(node):
    # Keys are pinned at the parent blob. Select the data-producing statements
    # only. Never execute a test, import a driver, touch a PE or invoke a helper tool.
    if node.name == "test_header_entry":
        return node.body[:1]
    if node.name == "test_native_fault_retirement":
        return [n for n in node.body if 179 <= n.lineno < 221]
    if node.name == "test_atomic_backing_alignment":
        return [n for n in node.body if n.lineno not in (715, 716)]
    if node.name in ("test_cmp16mi_read_boundaries", "test_scalar_crosses_image_intervals"):
        before = 828 if node.name == "test_cmp16mi_read_boundaries" else 757
        return ([n for n in node.body if n.lineno < before] + [
            n for n in node.body[-1].body if isinstance(n, ast.For) or (
                isinstance(n, ast.Expr) and ast.unparse(n.value.func) == "self.exercise")])
    return node.body


def inputs(folder, node, message):
    """Separate trusted, hash-pinned Python definitions from any receipt data."""
    owner = ast.parse((folder / "parent" / DRIVER).read_bytes())
    constants = [n for n in owner.body if isinstance(n, ast.Assign) and 35 <= n.lineno <= 45
                 and n.lineno not in (39, 40)]
    helpers = [n for n in owner.body if isinstance(n, ast.FunctionDef) and n.name in HELPERS]
    program = ast.Module(constants + helpers + selected(node), type_ignores=[])
    for item in ast.walk(program):
        check(not isinstance(item, (ast.Import, ast.ImportFrom, ast.ClassDef, ast.Global, ast.Nonlocal)),
              node.name)
        if isinstance(item, ast.Call):
            check(ast.unparse(item.func) in CALLS, (node.name, ast.unparse(item.func)))
        if isinstance(item, ast.Attribute):
            check(not item.attr.startswith("_"), item.attr)

    table = Tables()
    adjacent = PurePosixPath("/work/adjacent.exe")
    env = dict(__builtins__={}, Path=PurePosixPath, str=str, int=int, list=list, map=map, next=next, dict=dict,
               FIXTURES="/fixtures", METADATA=table, self=table, R6008=message,
               payload=PAYLOAD, effects=EFFECTS, size_of_image=0x5000,
               pe=PurePosixPath("/fixtures/executable-execution-retirement.exe")
               if node.name == "test_native_fault_retirement" else adjacent,
               image=adjacent, pe_bytes=None, module=None, exports=None, evidence=None)
    exec(compile(program, DRIVER, "exec"), env)
    return table.rows
