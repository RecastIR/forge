"""Reconstruct differential retirement from events, without consulting the live owner."""
from hashlib import sha256
import json
import re
from pathlib import Path

from invocation import argv_digest

SCHEMA = "forge-differential-retirement-v3"
SECOND = 1_000_000_000


def require(condition, message):
    if not condition:
        raise ValueError("invalid retirement: " + message)


def terminal(value):
    return type(value) is int and -127 <= value <= 255


def summarize(trace):
    require(type(trace) is dict and set(trace) == {"schema", "events"} and trace["schema"] == SCHEMA, "generation")
    events = trace["events"]
    require(type(events) is list and 4 <= len(events) <= 8192, "event count")
    previous = -1
    for event in events:
        require(type(event) is list and len(event) == 3 and type(event[0]) is int and
                0 <= event[0] >= previous and type(event[1]) is str, "event or clock")
        previous = event[0]
    require(events[0][1] == "acquire" and events[-1][1] == "release", "acquisition or release")
    acquisition = events[0][2]
    require(type(acquisition) is list and len(acquisition) == 5, "acquisition fields")
    pid, command, pipes, attempt, registered = acquisition
    require(type(attempt) is str and re.fullmatch("[0-9a-f]{64}", attempt), "invocation identity")
    require(type(pid) is int and pid > 1 and type(command) is str and re.fullmatch("[0-9a-f]{64}", command)
            and type(registered) is bool, "identity")
    require(type(pipes) is list and pipes == [p for p in ("stdin", "stdout", "stderr") if p in pipes], "pipes")
    errors = []
    first = code = primary = deadline = None
    sealed = settled = absent = lost = pending = sent = fallback = False
    closed = []
    state = "start"

    def bind(status):
        nonlocal first
        require(status is None or terminal(status), "terminal type")
        if first is not None and status != first:
            errors.append("terminal status changed or disappeared")
        elif first is None:
            first = status

    for offset, op, value in events[1:-1]:
        if op == "failure":
            require(type(value) is list and len(value) == 3 and all(type(v) is str and v for v in value[:2])
                    and type(value[2]) is bool and (not lost or value[2]), "failure fields")
            errors.append(value[0] + ": " + value[1])
            lost = value[2]
        elif op == "conflict":
            require(not sealed and (value is None or terminal(value)), "conflicting sample")
            errors.append("contradictory terminal observation")
        elif op == "primary":
            require(primary is None and state == "start" and type(value) is list and len(value) == 3, "primary")
            primary, status, begin = value
            require(primary in ("exit", "cancelled", "timeout", "output_limit", "observer_failure",
                                "launch_failure", "closed", "interrupted") and type(begin) is int
                    and 0 <= begin <= offset, "primary disposition")
            require((primary == "exit") == terminal(status), "primary status")
            bind(status)
            deadline = begin + SECOND
            state = "scan"
        elif op == "scan":
            require(not sealed and not lost and state in ("scan", "rescan", "drain")
                    and type(value) is list and len(value) == 2, "membership order")
            status, members = value
            bind(status)
            if (type(members) is not list or len(members) not in (1, 2)
                    or any(type(p) is not int or p <= 1 for p in members)
                    or len(set(members)) != len(members) or len(members) == 1 and members != [pid]):
                errors.append("invalid group membership")
            if status is not None and members == [pid]:
                state = "settled"
            elif state == "scan":
                state = "authority"
            elif state == "rescan":
                state = "recheck"
        elif op == "recheck":
            require(state == "recheck" and not lost and value is not None, "authority after membership")
            bind(value)
            state = "request"
        elif op == "authority":
            require(not lost and state in ("authority", "fallback"), "wait authority")
            bind(value)
            if state == "fallback":
                state = "direct" if value is None else "drain"
            else:
                state = "request" if value is None else "rescan"
        elif op == "request":
            require(not lost and not sealed and not pending and offset < deadline and
                    ((state == "request" and value == "group" and not sent and not errors) or
                     (state == "direct" and value == "direct" and fallback and first is None)), "signal authority")
            pending = sent = True
            state = "result"
        elif op == "result":
            require(pending and (type(value) is int or value == "ESRCH"), "signal result")
            pending = False
            state = "drain"
            if value not in (0, "ESRCH"):
                errors.append(f"destructive request failed ({value})")
                if not fallback:
                    fallback = True
                    state = "fallback"
        elif op == "settled":
            require(state == "settled" and not settled and first is not None and value is None, "singleton settlement")
            settled = True
            state = "seal"
        elif op == "seal":
            require(primary is not None and not sealed and value is None and (settled or errors), "permanent seal")
            sealed = True
            state = "reap"
        elif op == "reap":
            require(sealed and not lost and state == "reap" and terminal(value), "exclusive consuming wait")
            bind(value)
            code = value
            state = "absence"
        elif op == "absence":
            require(state == "absence" and not absent, "final absence order")
            if value == "ESRCH":
                absent = True
                state = "close"
            elif value != "occupied":
                require(type(value) is int and value != 0, "absence outcome")
                errors.append(f"group absence denied or unavailable ({value})")
                state = "close"
        elif op == "close":
            require(sealed and value in pipes and value not in closed and (state == "close" or errors),
                    "stream disposition")
            closed.append(value)
            state = "close"
        else:
            raise ValueError("unknown retirement event " + op)

    require(primary is not None and sealed and type(events[-1][2]) is bool, "release")
    if not events[-1][2]:
        errors.append("active-process registration outstanding")
    if events[-1][0] >= deadline:
        errors.append("cleanup deadline exceeded")
    if pending or not settled or code is None or not absent or closed != pipes:
        errors.append("incomplete retirement")
    return dict(status="unconfirmed" if errors else "confirmed", group=pid,
                direct_reaped=code is not None, group_empty=absent, exit_observed=primary == "exit",
                returncode=code, errors=errors, retirement=trace)


def replay(cleanup):
    require(type(cleanup) is dict and "retirement" in cleanup, "missing retirement evidence")
    derived = summarize(cleanup["retirement"])
    # Python equality alone would allow bool to substitute for an integer.
    require(json.dumps(derived, sort_keys=True) == json.dumps(cleanup, sort_keys=True), "contradictory summary")
    return derived


def confirmed_cleanup(cleanup, status):
    try:
        record = replay(cleanup)
    except (ValueError, KeyError, TypeError, IndexError):
        return False
    return (record["status"] == "confirmed" and record["exit_observed"]
            and terminal(status) and status == record["returncode"])


def command_digest(records):
    return sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate_history(record, producer, *, test=None, offset=0, diagnostic=False):
    records = record.get("commands")
    require(isinstance(records, list), "missing command history")
    require(record.get("commands_sha256") == command_digest(records), "command history binding")
    seen = set()
    for pos, entry in enumerate(records, offset):
        require(type(entry) is dict and set(entry) == {"command", "invocation", "cleanup"}, "command fields")
        facts = entry["invocation"]
        require(type(facts) is dict and facts.get("producer") == command_digest(producer), "producer identity")
        require(facts.get("test") == test and facts.get("command") == entry["command"], "command role or test")
        require(type(facts.get("ordinal")) is int and facts["ordinal"] == pos, "unique command occurrence")
        validate_attempt(entry, diagnostic=diagnostic)
        identity = command_digest(facts)
        require(identity not in seen, "duplicate invocation")
        seen.add(identity)
    return records


def validate_attempt(entry, *, diagnostic=False, registered=True):
    facts = entry["invocation"]
    argv = facts["argv"]
    require(type(argv) is list and argv and all(type(a) is str and "\0" not in a for a in argv), "argv")
    cleanup = entry["cleanup"]
    if cleanup.get("status") == "not_applicable":
        require(diagnostic and cleanup.get("launch") in ("exec_failed", "not_started")
                and cleanup.get("attempt") == command_digest(facts), "non-launch disposition")
        return
    receipt = replay(cleanup)
    acquisition = receipt["retirement"]["events"][0][2]
    require(acquisition[3] == command_digest(facts), "acquired invocation differs")
    require(acquisition[1] == argv_digest(argv), "acquired argv differs")
    require(not registered or acquisition[4], "command registration")
    require(diagnostic or receipt["status"] == "confirmed", "unsettled command")


def stage_plan(suite, run_id, stage):
    plan = suite["producer"]
    require(plan["run_id"] == suite["run_id"] == run_id and plan["stage"] == stage, "producer run or stage")
    require(type(plan["attempt"]) is str and re.fullmatch("[0-9a-f]{32}", plan["attempt"]), "attempt identity")
    for key in ("native_tools", "fixture_artifact_id"):
        require(plan.get(key) == suite.get(key), "producer input " + key)
    for key in ("root", "forge", "source", "cwd"):
        path = Path(plan[key])
        require(path.is_absolute() and ".." not in path.parts, "producer anchor")
    if stage != "negative":
        require(suite["schema_version"] == 2 and plan["selection"] == suite["selection"]
                and suite["build_config"] == stage, "suite generation or selection")
        require(type(plan["workers"]) is int and 1 <= plan["workers"] <= len(suite["cases"]), "worker count")
    return plan


def configuration(plan, config, tree, options):
    return ["cmake", "-E", "env", "--unset=CMAKE_TOOLCHAIN_FILE", "cmake", "-S", plan["source"],
            "-B", str(tree), "-DBUILD_TESTING=OFF", "-DFORGE_BUILD_CLI=OFF",
            "-DCMAKE_BUILD_TYPE=" + config.capitalize(), *options]


def build_command(tree, config, target, parallel):
    args = ["cmake", "--build", str(tree), "--config", config.capitalize(), "--target", target]
    return args + (["--parallel", "1"] if parallel else [])


def check_graph(entry, graphs, tree):
    facts = entry["invocation"]
    require(facts["graph"] == tree, "wrong build graph")
    if entry["command"] == "configure":
        require(tree not in graphs and confirmed_cleanup(entry["cleanup"], 0), "configuration occurrence")
        graphs[tree] = (facts["config"], command_digest(entry))
    else:
        require(tree in graphs and graphs[tree] == (facts["config"], facts["inputs"].get("configuration")),
                "missing or foreign configuration authority")


def execution_directory(actual, parent):
    path = Path(actual)
    require(path.parent == Path(parent) and re.fullmatch(r"tmp[a-z0-9_]{8}", path.name), "execution cwd")
    return str(path)


def expected(entry, role, argv, plan, name, config, variant=None, *, inputs=None, graph=None, cwd=None):
    facts = entry["invocation"]
    require(entry["command"] == facts["command"] == role, "required command " + role)
    require(facts["fixture"] == name and facts["config"] == config and facts["variant"] == variant,
            "case, configuration or variant")
    require(facts["argv"] == list(map(str, argv)), "expected argv for " + role)
    require(facts["cwd"] == (cwd or plan["cwd"]) and facts["graph"] == graph, "working directory or graph")
    require(facts["inputs"] == (inputs or {}), "input binding for " + role)


def worker_layout(plan, name, selected, definitions, worker):
    config = plan["stage"]
    root = Path(plan["root"])
    if worker:
        return str(worker.tree), worker.harnesses, worker.parallel is not None
    ids = [m.case["id"] for m in selected]
    n = plan["workers"]
    index = ids.index(name) % n
    tree = root / "cmake-workers" / str(index + 1) if plan["selection"] == "all" else root / name / "cmake-worker"
    harnesses = {key: definitions[key, config]["harness"] for key in ids[index::n]
                 if (key, config) in definitions and "blocked_reason" not in definitions[key, config]}
    return str(tree), harnesses, n > 1


def validate_case(record, plan, manifest, case, *, graphs=None, selected=None, definitions=None, worker=None):
    name, config = manifest.case["id"], plan["stage"]
    require(record.get("schema_version") == 4, "case generation")
    require(record["producer"] == command_digest(plan) and record["run_id"] == plan["run_id"]
            and record["fixture_id"] == name and record["build_config"] == config, "case producer identity")
    records = validate_history(record, plan)
    if record.get("status") in ("blocked", "uncovered"):
        require(not records and (not case or "blocked_reason" in case), "unexpected command")
        return
    require(record.get("status") in ("passed", "behavioral_failure"), "incomplete case")
    require(set(record["variants"]) == {"baseline", "o2"}, "variant inventory")
    root, forge = Path(plan["root"]), plan["forge"]
    work = root / name
    image = work / manifest.case["binary"]
    ir = work / "generated/lifted.ll"
    harness = case["harness"]
    pe = dict(pe=record["binary_sha256"])
    if plan.get("native_tools"):
        require(record["forge_sha256"] == plan["native_tools"]["forge"], "Forge input")
    cursor = 0

    def take(role):
        nonlocal cursor
        require(cursor < len(records) and records[cursor]["command"] == role, "required command " + role)
        entry = records[cursor]
        cursor += 1
        return entry

    expected(take("inspect"), "inspect", [forge, "inspect", image, "--format", "json"], plan, name, config, inputs=pe)
    expected(take("analyze"), "analyze", [forge, "analyze", image, "--functions", "--format", "json"],
             plan, name, config, inputs=pe)
    args = [forge, "lift", image, "--rva", record["function_rva"], "--signature", case["signature"],
            "--output", ir, "--diagnostics-format", "json"]
    if harness in ("runtime_pairs", "workspace"):
        args.append("--checked-memory" if case.get("checked_memory") else "--runtime")
    expected(take("lift"), "lift", args, plan, name, config, inputs=pe)
    tree, targets, parallel = worker_layout(plan, name, selected, definitions, worker)
    if graphs is None:
        graphs = {}
        # A live worker can point back to a configuration it performed earlier.
        # Independent publication and aggregate readers always start from an empty ledger.
        if worker and worker.authority and not any(e["command"] == "configure" for e in records):
            graphs[tree] = (config, worker.authority)
    canonical = record["variants"]["baseline"]["canonical_ir_sha256"]
    for variant in ("baseline", "o2"):
        row = record["variants"][variant]
        require(row["variant"] == variant and row["canonical_ir_sha256"] == canonical
                and all(row[k] == record[k] for k in ("fixture_id", "build_config", "binary_sha256", "run_id")),
                "variant identity")
        if tree not in graphs:
            entry = take("configure")
            entries = ";".join(k + ":" + v for k, v in targets.items())
            options = ["-DFORGE_DIFFERENTIAL_CASES=" + entries, f"-DFORGE_DIFFERENTIAL_OUTPUT={root}"]
            expected(entry, "configure", configuration(plan, config, tree, options), plan, name, config, variant,
                     graph=tree)
            check_graph(entry, graphs, tree)
        entry = take("build")
        check_graph(entry, graphs, tree)
        target = "diff-" + name.replace("/", "-") + "-" + variant
        expected(entry, "build", build_command(tree, config, target, parallel), plan, name, config, variant,
                 graph=tree, inputs=dict(ir=canonical, configuration=graphs[tree][1]))
        folder = work / variant
        exe = folder / "native/bin" / ("differential_" + harness)
        product = dict(executable=row["native_product_sha256"])
        if harness == "workspace":
            for spec in workspace_plan(folder, row):
                role, args, parent, request, cleanup, code = spec
                entry = take(role)
                expected(entry, role, [exe, *args], plan, name, config, variant, inputs=dict(product, request=request),
                         cwd=execution_directory(entry["invocation"]["cwd"], parent))
                require(entry["cleanup"] == cleanup and confirmed_cleanup(cleanup, code), "workspace binding")
        else:
            entry = take("execute")
            expected(entry, "execute", [exe, *manifest.case["args"]], plan, name, config, variant, inputs=product,
                     cwd=execution_directory(entry["invocation"]["cwd"], folder))
            require(entry["cleanup"] == row["cleanup"] and confirmed_cleanup(row["cleanup"], row["native_exit_code"]),
                    "variant binding")
    require(cursor == len(records), "unexpected command")
    for entry in records:
        if entry["command"] in ("inspect", "analyze", "lift", "configure", "build"):
            require(confirmed_cleanup(entry["cleanup"], 0), "compiler command did not succeed")


def workspace_plan(folder, row):
    import workspace
    inputs = workspace.request(workspace.fixture_inputs())
    source = folder / "workspace-input.bin"
    rva = row["workspace_rva"]
    controls = row["workspace_controls"]
    for name in ("main", "controls", "truncated", "alignment", "trap"):
        work = folder if name == "main" else folder / ("workspace-" + name)
        rejected = name in ("truncated", "alignment")
        path = work / "input.bin" if rejected else source
        receipt = work / ("workspace-lifecycle.jsonl" if name == "main" else "lifecycle.jsonl")
        args = [str(rva + (name == "alignment")), path, receipt]
        if name in ("trap", "controls"):
            args.append("--" + name)
        code = 2 if rejected else 0
        if name == "trap":
            code = controls[name]["native_process_status"]
            require(type(code) is int and code < 0, "workspace trap exit")
        cleanup = row["cleanup"] if name == "main" else controls[name]
        data = inputs[:-1] if name == "truncated" else inputs
        yield "workspace-" + name, args, work, sha256(data).hexdigest(), cleanup["cleanup"] if name == "trap" else cleanup, code


def validate_startup(record, plan, manifest, config, work, *, test=None, offset=0):
    require(record.get("schema_version") == 3 and record["producer"] == plan, "startup generation or producer")
    require(plan["stage"] == ("negative" if test else "startup") and
            (test or Path(plan["root"]) == work), "startup producer location")
    commands = validate_history(record, plan, test=test, offset=offset)
    name = manifest.case["id"]
    require(record["config"] == config and record["fixture_id"] == name and record["args"] == manifest.case["args"],
            "startup fixture")
    require(len(commands) == (5 if record["status"] == "passed" else 1), "startup commands")
    stage = commands[0]["invocation"]
    pe = Path(stage["argv"][2])
    require(pe.name == manifest.case["binary"], "startup PE")
    execution_directory(pe.parent, work)
    exe = work / "translated"
    expected(commands[0], "startup-translate",
             [plan["forge"], "lift", pe, "--executable", "--output", exe, "--diagnostics-format", "json"],
             plan, name, config, inputs=dict(pe=record["binary_sha256"]))
    require(confirmed_cleanup(commands[0]["cleanup"], record["compiler_exit_code"]), "startup compiler status")
    if record["status"] != "passed":
        require(record["compiler_exit_code"] == 1 and record["failure_stage"] == "translation", "startup rejection")
        return
    require(record["compiler_exit_code"] == 0, "startup translation")
    inputs = dict(executable=record["native_product_sha256"])
    for entry, (role, tool, flag) in zip(commands[1:4], (("arch", "lipo", "-archs"), ("header", "otool", "-hv"),
                                                        ("links", "otool", "-L")), strict=True):
        expected(entry, "startup-" + role, ["/usr/bin/" + tool, flag, exe], plan, name, config, inputs=inputs)
        require(confirmed_cleanup(entry["cleanup"], 0), "startup helper")
    expected(commands[-1], "startup-execute", [exe, *manifest.case["args"]], plan, name, config, inputs=inputs,
             cwd=execution_directory(commands[-1]["invocation"]["cwd"], work))
    require(commands[-1]["cleanup"] == record["cleanup"] and
            confirmed_cleanup(record["cleanup"], record["native_exit_code"]), "startup execution")


def publication(root, run_id, stage):
    import differential as diff
    from build_guard import reject_nested, reject_unowned
    reject_unowned(root)
    reject_nested(root)
    suite = diff.read_json(root / "suite.json")
    require(run_id and suite["status"] == "passed", "incomplete publication")
    plan = stage_plan(suite, run_id, stage)
    require(Path(plan["root"]) == root.resolve(), "publication directory")
    if stage == "negative":
        import test_native_differential as negative
        from negative_plan import validate_negative
        validate_negative(suite, negative.mandatory_tests(), root)
        return
    catalog = diff.load_catalog()
    definitions = diff.case_definitions(catalog, diff.SUITE / "cases.json")
    names = [m.case["id"] for m in catalog]
    require(plan["selection"] == "all" and [row["fixture_id"] for row in suite["cases"]] == names, "suite membership")
    require(set(root.rglob("result.json")) == {root / name / "result.json" for name in names}, "unindexed results")
    graphs = {}
    for manifest, row in zip(catalog, suite["cases"], strict=True):
        name = manifest.case["id"]
        require(row["report"] == name + "/result.json", "report location")
        work = root / name
        record = diff.read_json(work / "result.json")
        require(record["status"] == row["status"] and row["status"] in ("passed", "uncovered", "blocked"),
                "case disposition")
        case = definitions.get((name, stage))
        validate_case(record, plan, manifest, case, graphs=graphs, selected=catalog, definitions=definitions)
        if record["status"] == "passed":
            from invocation import content
            require(content(work / manifest.case["binary"]) == record["binary_sha256"], "snapshot identity")
            validate_products(work, record, case)


def validate_products(work, record, case):
    from artifacts import file_sha256
    import differential as diff
    selected = diff.resolve_export(diff.read_json(work / "inspect.json"), diff.read_json(work / "analysis.json"),
                                   case["export"])
    require(record["function_rva"] == hex(selected.start), "lift RVA differs from inspection")
    canonical = file_sha256(work / diff.CANONICAL_IR)
    for variant, row in record["variants"].items():
        product = work / variant / "native/bin" / ("differential_" + case["harness"])
        require(row["canonical_ir_sha256"] == canonical, "canonical IR identity")
        require(file_sha256(product) == row["native_product_sha256"], "native executable identity")
        if case["harness"] == "workspace":
            import workspace
            workspace.validate_controls(work / variant, row["workspace_controls"])


if __name__ == "__main__":
    import sys
    publication(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
