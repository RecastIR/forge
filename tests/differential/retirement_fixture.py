"""Synthetic differential receipts. Never used by a production producer."""
from retirement import SCHEMA, summarize
from invocation import Attempt, argv_digest, digest, scope


def receipt(code=0, pid=123, facts=None):
    command = argv_digest(facts["argv"]) if facts else f"{pid:064x}"
    events = [[0, "acquire", [pid, command, [], digest(facts), True]], [1, "primary", ["exit", code, 1]],
              [2, "scan", [code, [pid]]], [3, "settled", None], [4, "seal", None], [5, "reap", code],
              [6, "absence", "ESRCH"], [7, "release", True]]
    return summarize(dict(schema=SCHEMA, events=events))


def portable_membership():
    """Inject conservative observations for unit tests on ordinary Linux."""
    import sys
    import unittest
    import process_owner
    if sys.platform != "linux" or process_owner.linux_members is not None:
        return
    seen = {}
    def members(pid):
        seen[pid] = seen.get(pid, 0) + 1
        return (pid, pid + 1) if seen[pid] <= 2 else (pid,)
    process_owner.linux_members = members
    unittest.addModuleCleanup(setattr, process_owner, "linux_members", None)

def emit(records, role, args, *, cwd=None, code=0, **facts):
    with scope(operation=role, **facts):
        attempt = Attempt.plan(args, cwd, records)
    entry = attempt.entry(None)
    entry["cleanup"] = receipt(code, 100 + len(records), entry["invocation"])
    records.append(entry)
    return entry["cleanup"]


def synthetic_case(records, work, exe, args, code):
    from invocation import content, context
    from native import current_worker
    from retirement import configuration, build_command
    plan = context.get()["producer"]
    worker = current_worker.get()
    name = context.get()["fixture"]
    config = worker.config
    tree = str(worker.tree)
    image = work.parent / "enabled.exe"
    ir = work.parent / "generated/lifted.ll"
    if not records:
        forge = plan["forge"]
        pe = dict(pe=content(image))
        emit(records, "inspect", [forge, "inspect", image, "--format", "json"], inputs=pe, variant=None)
        emit(records, "analyze", [forge, "analyze", image, "--functions", "--format", "json"], inputs=pe, variant=None)
        emit(records, "lift", [forge, "lift", image, "--rva", "0x1234", "--signature", "i64(i64,i64)",
                               "--output", ir, "--diagnostics-format", "json"], inputs=pe, variant=None)
        options = ["-DFORGE_DIFFERENTIAL_CASES=unit/enabled:decimal_pairs", "-DFORGE_DIFFERENTIAL_OUTPUT=" + plan["root"]]
        emit(records, "configure", configuration(plan, config, tree, options), graph=tree)
        worker.authority = digest(records[-1])
    target = "diff-" + name.replace("/", "-") + "-" + work.name
    emit(records, "build", build_command(tree, config, target, worker.parallel is not None), graph=tree,
         inputs=dict(configuration=worker.authority, ir=content(ir)))
    return emit(records, "execute", [exe, *args], inputs=dict(executable=content(exe)), code=code,
                cwd=work / "tmp00000000")

def ordinary(root, name="unit/x", plan=None, previous=None, names=None, harness="decimal_pairs"):
    from types import SimpleNamespace
    from invocation import History, producer
    from retirement import configuration, build_command
    plan = plan or producer("debug", root, root / "forge", workers=1, selection="all")
    names = names or [name]
    manifest = SimpleNamespace(case=dict(id=name, binary="x.exe", args=["2", "3"]))
    selected = [SimpleNamespace(case=dict(id=n)) for n in names]
    case = dict(harness=harness, signature="i64(i64,i64)")
    config = plan["stage"]
    definitions = {(n, config): case for n in names}
    options = dict(plan=plan, manifest=manifest, case=case, selected=selected, definitions=definitions)
    rows = History(None)
    work = root / name
    tree = str(root / "cmake-workers/1")
    identity = dict(fixture_id=name, build_config=config, run_id=plan["run_id"], binary_sha256="a"*64)
    variants = {}
    pe = work / "x.exe"
    forge = plan["forge"]
    authority = previous
    with scope(producer=plan, fixture=name, config=config):
        emit(rows, "inspect", [forge, "inspect", pe, "--format", "json"], inputs=dict(pe="a"*64))
        emit(rows, "analyze", [forge, "analyze", pe, "--functions", "--format", "json"], inputs=dict(pe="a"*64))
        lift = [forge, "lift", pe, "--rva", "0x1000", "--signature", case["signature"],
                "--output", work / "generated/lifted.ll", "--diagnostics-format", "json"]
        emit(rows, "lift", lift + (["--runtime"] if harness == "workspace" else []), inputs=dict(pe="a"*64))
        for variant in ("baseline", "o2"):
            with scope(variant=variant):
                if not authority:
                    entries = ";".join(n + ":" + harness for n in names)
                    args = ["-DFORGE_DIFFERENTIAL_CASES=" + entries, f"-DFORGE_DIFFERENTIAL_OUTPUT={root}"]
                    emit(rows, "configure", configuration(plan, config, tree, args), graph=tree)
                    authority = digest(rows[-1])
                target = "diff-" + name.replace("/", "-") + "-" + variant
                emit(rows, "build", build_command(tree, config, target, False), graph=tree,
                     inputs=dict(configuration=authority, ir="c"*64))
                folder = work / variant
                exe = folder / "native/bin" / ("differential_" + harness)
                row = variants[variant] = dict(identity, variant=variant, native_exit_code=0,
                    canonical_ir_sha256="c"*64, native_product_sha256="b"*64)
                if harness != "workspace":
                    row["cleanup"] = emit(rows, "execute", [exe, "2", "3"], cwd=folder / "tmp00000000",
                                          inputs=dict(executable="b"*64))
                else:
                    from retirement import workspace_plan
                    controls = dict(controls={}, alignment={}, truncated={}, trap=dict(native_process_status=-5, cleanup={}))
                    row.update(workspace_controls=controls, workspace_rva=4104, cleanup={})
                    for role, args, parent, request, cleanup, code in workspace_plan(folder, row):
                        cleanup.update(emit(rows, role, [exe, *args], cwd=parent / "tmp00000000", code=code,
                                            inputs=dict(executable="b"*64, request=request)))
    return dict(identity, schema_version=4, producer=digest(plan), function_rva="0x1000", status="passed",
                variants=variants, commands=list(rows), commands_sha256=digest(rows)), options

def negative_non_launch(root, plan):
    import differential as diff
    name = "arithmetic/add_i64"
    folder = root / "stale-pe/debug"
    work = folder / name
    work.mkdir(parents=True)
    stages = dict.fromkeys(diff.STAGES, "not_run")
    stages["reference_validation"] = "failed"
    result = dict(schema_version=4, producer=digest(plan), fixture_id=name, build_config="debug",
                  run_id=plan["run_id"], scope="function", status="infrastructure_failure",
                  commands=[], commands_sha256=digest([]), stages=stages,
                  diagnostic="reference binary_sha256 mismatch", failure_categories=["reference_validation_failure"])
    diff.write_json(work / "result.json", result)
    suite = dict(schema_version=2, producer=plan, build_config="debug", selection=name, run_id=plan["run_id"],
                 status="failed", cases=[], passed=0, uncovered=0, blocked=0, executed=0)
    diff.index_result(suite, name, result)
    diff.write_json(folder / "suite.json", suite)


def negative_suite(root, forge, run_id, artifact):
    from invocation import History, producer
    from evidence import native_tools
    inputs = dict(native_tools=native_tools(forge), fixture_artifact_id=artifact)
    plan = producer("negative", root, forge, **inputs)
    plan["run_id"] = run_id
    name = "test_both_conventional_initializer_tables"
    records = History(None)
    work = root.parent / "tmp00000000/tmp00000001"
    with scope(producer=plan, config="debug", test=name):
        for i in range(4):
            emit(records, "startup-probe", [forge, "lift", work / "probe.exe", "--executable", "--output",
                 work / "translated", "--diagnostics-format", "json"], inputs=dict(pe=str(i)*64), code=1)
    tests = [dict(name=name, status="passed", commands=list(records), commands_sha256=digest(records)),
             dict(name="test_stale_reference", status="passed", commands=[], commands_sha256=digest([]))]
    negative_non_launch(root, plan)
    return dict(schema_version=3, stage="negative_tests", status="passed", run_id=run_id,
                producer=plan, tests=tests, **inputs)
