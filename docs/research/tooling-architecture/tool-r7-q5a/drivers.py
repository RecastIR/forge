"""Python driver order, cleanup boundaries, reference vectors, and focused effects."""
import ast
import itertools
import random

import dispatch
import executable
import guest
import service
import recovery
import subtests
import successor
from obligations import anchor, assigned, functions, logical, result, static_contract
from origins import INT, check, encode, sha

DRIVERS = {
    "native_console": ("test_executable", ["Console"]),
    "native_executable": ("test_executable", ["Native", "EntryLifecycle"]),
    "executable_contract": ("test_executable", ["Portable", "StartupAdmission"]),
    "executable_readiness": ("test_executable", ["Readiness"]),
    "executable_object": ("test_executable", ["Object"]),
    "guest_image": ("test_image", ["ImageTests"]),
    "guest_stack": ("test_stack", ["StackTests"]),
    "guest_jump": ("test_jump", ["JumpTables"]),
    "guest_indirect": ("test_indirect", ["IndirectCalls"]),
    "guest_checked_memory": ("test_checked_memory", ["CheckedMemory"]),
    "guest_lstrlen": ("test_lstrlen", ["StringService"]),
    "guest_imports": ("test_imports", ["Imports", "SavedImports"]),
    "guest_service_abi": ("test_service_abi", ["ServiceAbi"]),
}
FOCUS = {"native_console": {"test_crt_streams", "test_crt_stream_failures"},
         "native_executable": {"test_saved_import_dispatch"}, "guest_stack": {"test_rep_stosq_operands"}}


def executable_methods(folder, role):
    path = folder / role / INT / "test_executable.py"
    groups = ast.literal_eval(assigned(ast.parse(path.read_bytes()).body, "NATIVE_SUITES"))
    rows = {}
    for suite in ("native_console", "native_executable"):
        check(list(groups[suite]) == DRIVERS[suite][1], suite)
        rows[suite] = [name for name, _ in functions(path, groups[suite])]
    return rows


def comparison(w, folder):
    before, after = [executable_methods(folder, role) for role in ("main", "parent")]
    change = "Native.test_saved_import_dispatch"
    check(sum(map(len, before.values())) == 100 and sum(map(len, after.values())) == 101, "method populations")
    check(before == {k: [v for v in rows if v != change] for k, rows in after.items()}, "executable delta")
    w.tallies["executable-methods"] = dict(main=before, parent=after, added=change)


def methods(folder, role, suite):
    script, classes = DRIVERS[suite]
    path = INT + script + ".py"
    rows = [(name, node, f"{role}:{path}") for name, node in functions(folder / role / path, classes)]
    if suite == "guest_image":
        path = INT + "image_scaling.py"
        rows.extend(("ImageTests." + node.name, node, f"{role}:{path}")
                    for _, node in functions(folder / role / path, ["ImageScaling"]))
        rows.sort(key=lambda row: row[0])
    check(len({r[0] for r in rows}) == len(rows), suite)
    return rows


def project_method(w, folder, lane, label, node, owner, env, workspace, table):
    name = node.name
    source = anchor(owner, node)
    method = w.add(lane, "method", label, source, inputs=static_contract(node))
    if workspace:
        w.add(lane, "setup", label, owner, parent=method, want=logical({"empty_directory": True, "cleanup": "armed"}))

    if label.startswith("Imports."):
        forge, fixtures = w.rows[lane + "#0"]["request"]["argv"][4:6]
        w.add(lane, "imports-inspect", label, owner + ":13-32", parent=method, seconds=15,
              argv=[forge, "inspect", fixtures+"/last-error.exe", "--format", "json"],
              want=result(out=encode(dict(schema_version=1, inspection=dict(status="completed", root_module=0),
                                          modules=[dict(exports=["last_error", "last_error_set"])], diagnostics=[]))))

    def occurrences():
        for row in subtests.labels(node, env):
            params = row["parameters"]
            yield params, w.add(lane, "subtest", label, source, parent=method, inputs=row)

    if name == "test_saved_import_dispatch":
        dispatch.dispatch(w, folder, lane, method)
    elif name == "test_saved_import_refusals":
        dispatch.refusals(w, folder, lane, method)
    elif label.startswith("ServiceAbi."):
        service.service(w, folder, lane, method, node, table)
    elif w.subject == "jump" and name == "test_total_entry_budget_counts_duplicate_edges":
        successor.refusals(w, lane, method, node)
    elif name.startswith("test_byte_switch"):
        if name == "test_byte_switch":
            successor.positive(w, lane, method, node)
        else:
            successor.refusals(w, lane, method, node)
    elif isinstance(table, executable.Executable):
        table.project(method, node, source)
    elif table:
        guest.project(table, method, node, source)
    else:
        list(occurrences())

    # Preserve the entire test and its assertion sites, including conditional expressions.
    # A producer's method-pass claim cannot prove dynamic paths or helper effects.
    w.add(lane, "assertions", label, source, parent=method, want=logical(dict(
        unittest="passed", definition=w.rows[method]["request"]["inputs"]["definition"])))
    if workspace:
        w.add(lane, "teardown", label, owner, parent=method, want=logical({"workspace_removed": True}))


def project(w, folder, preset, names, env):
    if "recovery_contract" in names:
        recovery.reconcile(w, folder, preset)
    for suite in names:
        if suite not in DRIVERS:
            continue
        lane = preset + "/" + suite
        role = "jump" if suite == "guest_jump" and w.subject == "jump" else "main" if w.subject == "main" else "parent"
        rows = methods(folder, role, suite)
        if w.name == "witness":
            rows = [row for row in rows if row[1].name in FOCUS[suite]]
        class_temp = suite in ("guest_image", "guest_stack", "guest_indirect", "guest_jump")
        workspace = DRIVERS[suite][0] in ("test_executable", "test_imports", "test_lstrlen")
        if class_temp or suite in ("guest_service_abi", "guest_lstrlen"):
            w.add(lane, "class-setup", rows[0][0].split(".")[0], rows[0][2],
                  want=logical(dict(inspect=True, temporary_workspace=class_temp)))
        table = guest.Table(w, lane, rows[0][2]) if suite in ("guest_stack", "guest_image") else None
        if suite == "guest_service_abi":
            table = service.setup(w, lane, rows)
        if suite in ("native_console", "native_executable"):
            table = executable.Executable(w, folder, lane, env)
        for label, node, owner in rows:
            project_method(w, folder, lane, label, node, owner, env, workspace, table)
        if class_temp:
            w.add(lane, "class-cleanup", rows[0][0].split(".")[0], rows[0][2],
                  want=logical(dict(workspace_removed=True)))
        subs = sum(count for key, count in w.positions.items() if type(key) is tuple
                   and key[0] == lane and key[2] == "subtest")
        w.tallies[lane] = dict(methods=len(rows), subtest_rows=subs)
        if role == "jump":
            successor.reconcile(w, lane)


def behavior(w, folder, preset):
    script = INT + "test_native.py"
    defs = {node.name: node for node in ast.parse((folder / "parent" / script).read_bytes()).body
            if isinstance(node, ast.FunctionDef)}
    block = defs["cases"].body
    names = []
    for stmt in block:
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Yield):
            names.append(ast.literal_eval(stmt.value.value.elts[0]))
        elif isinstance(stmt, ast.For) and len(stmt.target.elts) == 2:
            names.extend(ast.literal_eval(row.elts[0]) for row in stmt.iter.elts)
        elif isinstance(stmt, ast.For):
            for row in stmt.iter.elts:
                width = ast.literal_eval(row.elts[1])
                for condition in assigned(block, "conditions").elts:
                    names.append(f"Jcc {width} {ast.literal_eval(condition.elts[0]):x}")
    edges = [0, 1, 2, 0x7fffffff, 0x80000000, 0xffffffff, 2**32, 2**63-2, 2**63-1,
             2**63, 2**64-2, 2**64-1]
    vectors = list(itertools.product(edges, repeat=2))
    rng = random.Random(ast.literal_eval(assigned(defs["main"].body, "rng").args[0]))
    vectors.extend((rng.getrandbits(64), rng.getrandbits(64)) for _ in range(128))
    check(len(vectors) == 272 and len(names) == len(set(names)) == 35, "deterministic native cases")
    inputs = "".join(f"{a:x} {b:x}\n" for a, b in vectors).encode()
    for mode in ("codegen", "native", "differential"):
        lane = preset + "/" + mode
        data = w.add(lane, "vectors", mode, "parent:" + script,
                     files=[w.file(lane + "/vectors.txt", inputs)], inputs=static_contract(defs["cases"]))
        for name in names:
            independent = mode == "differential"
            case = w.add(lane, "behavior", name, "parent:" + script, parent=data,
                         want=logical(dict(fresh_unicorn=272 if independent else 0, llc="-O=2", object="Mach-O arm64")))
            for variant in (["o2"] if mode == "codegen" else ["baseline", "o2"]):
                w.add(lane, "behavior-variant", name, "parent:" + script, parent=case, variant=variant,
                      inputs=dict(vectors=data, stdin=sha(inputs)), want=logical(dict(
                          comparisons=0 if mode == "codegen" else len(vectors),
                          harness_rejections=mode == "native" and name == "C addition" and variant == "baseline")))
