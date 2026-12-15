"""Parent differential workload with an explicitly synthetic candidate Q2a.1 envelope."""
from collections import Counter
from pathlib import Path
import signal

from obligations import fixture_bytes, logical, result
from origins import DIFF, check, encode, imports, sha

CASES = "parent:" + DIFF + "cases.json"
DIFFERENTIAL = "parent:" + DIFF + "differential.py"
NEGATIVE = "candidate:" + DIFF + "negative_plan.py"
RETIREMENT = "candidate:" + DIFF + "retirement.py"
NATIVE = {"debug": "sanitize", "release": "dev", "negative": "dev"}


def definitions(folder):
    with imports(folder / "parent"):
        import differential as parent
        import coverage_report as historical
        catalog = parent.load_catalog()
        cases = parent.case_definitions(catalog, parent.SUITE / "cases.json")
        mandatory = historical.mandatory_tests()
    with imports(folder / "candidate"):
        import coverage_report
        import differential as current
        check([(m.path, m.sha256, m.case) for m in catalog] ==
              [(m.path, m.sha256, m.case) for m in current.load_catalog()], "manifest drift")
        check(cases == current.case_definitions(catalog, current.SUITE / "cases.json"), "scope drift")
        check(mandatory == coverage_report.mandatory_tests() and len(mandatory) == 26, "negative drift")
    return catalog, cases, mandatory


def reference(w, catalog, config, *, focused=False):
    lane = w.lane(config, "windows", producer="windows-fixtures")
    result_ids = {}
    for item in catalog:
        name = item.case["id"]
        if focused and name not in ("arithmetic/add_i64", "arithmetic/basic", "arithmetic/carry_chain", "arithmetic/conditional_moves",
                                   "arithmetic/extensions", "control_flow/counted_sum"):
            continue
        prefix = f"windows/{config}/{name}/"
        pe = fixture_bytes(w.subject, config, item.case["binary"])
        observed = item.case["expected"]
        role = "parent:" + DIFF + item.path
        spec = dict(fixture=name, config=config, manifest=item.sha256, binary=sha(pe), observed=observed)
        result_ids[name] = w.add(lane, "wine-reference", name, role, inputs=dict(manifest=item.sha256),
            files=[w.file(prefix + "reference.json", encode(spec) + b"\n"),
                   w.file(prefix + item.case["binary"], pe)],
            want=logical(observed), reviewed=True)
    return result_ids


def synthetic_retirement(owner, facts, code, pid):
    # This is the finite fixture's event contract. The original owner decides
    # whether it is confirmed and independently checks every observed trace.
    pipes = ["stdout", "stderr"]
    start = 1 if code is not None else owner.SECOND
    events = [[0, "acquire", [pid, owner.argv_digest(facts["argv"]), pipes, owner.command_digest(facts), True]],
              [start, "primary", ["exit" if code is not None else "timeout", code, start]]]
    if code is None:
        events.extend([[start+1, "scan", [None, [pid]]], [start+2, "authority", None],
                       [start+3, "request", "group"], [start+4, "result", 0]])
        code = -9
    for offset, (op, data) in enumerate([("scan", [code, [pid]]), ("settled", None), ("seal", None),
                                          ("reap", code), ("absence", "ESRCH"), ("close", "stdout"),
                                          ("close", "stderr"), ("release", True)], start+5):
        events.append([offset, op, data])
    return owner.summarize(dict(schema=owner.SCHEMA, events=events))


class Stage:
    def __init__(self, w, folder, config, catalog, cases, references):
        with imports(folder / "candidate"):
            import invocation
            import negative_plan
            import retirement
            import differential
            import workspace
            from calculate_driver_cases import CASES as probe_vectors

        self.invocation, self.owner, self.negative = invocation, retirement, negative_plan
        self.diff, self.workspace, self.probes = differential, workspace, probe_vectors
        self.folder = folder
        self.w, self.catalog, self.cases, self.references = w, catalog, cases, references
        self.items = {m.case["id"]: m for m in catalog}
        self.stage = config
        self.preset = NATIVE[config]
        self.root = Path("/job") / config
        self.forge = "/build/" + self.preset + "/forge"
        self.producer = "macos-" + self.preset
        self.prefix = "differential/" + config + "/"
        self.plan = dict(stage=config, selection="all", workers=4, source="/source", root=str(self.root),
                         cwd="/source", forge=self.forge, run_id="synthetic-" + w.subject,
                         attempt=sha(encode([w.subject, self.producer, config]))[:32],
                         helpers={n: f"/build/{self.preset}/tests/{n}" for n in ("lift_contract", "recovery_contract")})
        self.graphs = {}
        self.test = None
        self.rows = []
        self.setup_id = w.add(w.lane(config, "inputs", producer=self.producer), "stage", config, DIFFERENTIAL,
                           inputs=dict(pairing=self.preset, plan=self.plan, executable=self.forge),
                           after=[w.last[self.preset + "/ctest"], *([w.last["release/differential-suite"]] if config == "negative" else [])])

    def artifact(self, path, data):
        check(isinstance(data, bytes), path)
        return self.w.file(self.prefix + str(Path(path).relative_to(self.root)), data)

    def document(self, path, body):
        return self.artifact(path, encode(body) + b"\n")

    def begin(self, lane, name, config, parent):
        self.lane, self.name, self.config, self.parent = lane, name, config, parent
        self.rows = self.invocation.History(None)

    def command(self, role, argv, code=0, *, inputs=None, cwd=None, graph=None, variant=None, files=(),
                want=None, transient=(), seconds=180, after=(), binding=None):
        cwd = str(cwd or self.plan["cwd"])
        with self.invocation.scope(producer=self.plan, operation=role, fixture=self.name, config=self.config,
                                   variant=variant, test=self.test, graph=graph, inputs=inputs or {}):
            attempt = self.invocation.Attempt.plan(argv, cwd, self.rows)
        entry = attempt.entry(None)
        facts = entry["invocation"]
        cleanup = synthetic_retirement(self.owner, facts, code, 100 + len(self.w.rows))
        entry["cleanup"] = cleanup
        check(cleanup["status"] == "confirmed", (role, code))
        self.rows.append(entry)
        if want is None:
            want = result(code, outcome="timeout" if code is None else "signal" if code < 0 else "exit")
        request = dict(invocation=facts, acquisition=self.owner.command_digest(facts),
                       command_sha256=self.owner.command_digest(entry), consumes=binding or {})
        rid = self.w.add(self.lane, "negative-call" if self.test else "differential-call", role,
                         NEGATIVE if self.test else RETIREMENT, parent=self.parent, variant=variant or "",
                         argv=argv, cwd=cwd, inputs=request, want=want, seconds=seconds,
                         transient=transient, files=files, after=after, reference=self.name or self.test or "")
        return rid, entry

    def identity(self, name, config):
        ref = self.w.rows[self.references[config][name]]
        return dict(fixture_id=name, build_config=config, binary_sha256=ref["artifacts"][1]["sha256"],
                    run_id=self.plan["run_id"])

    def record(self, history, **body):
        return dict(schema_version=4, producer=self.owner.command_digest(self.plan), commands=list(history),
                    commands_sha256=self.owner.command_digest(history), **body)

    def inspect(self, work, export, binary, *, retain):
        module = dict(machine="AMD64", image_kind="exe", relocations=[],
                      exports=[dict(names=[export], rva="0x1000")],
                      sections=[dict(rva="0x1000", virtual_size=256, raw_size=256, permissions="r-x", file_offset=512)])
        if self.cases[self.name, self.config]["harness"] == "workspace":
            module["exports"].append(dict(names=["workspace_bytes"], rva="0x3000"))
        inspection = dict(schema_version=1, inspection=dict(status="completed", root_module=0), modules=[module])
        analysis = dict(schema_version=1, functions=[dict(start_rva="0x1000", end_rva="0x1010",
                                                          liftable=True, status="valid")])
        self.diff.resolve_export(inspection, analysis, export)
        image = work / self.items[self.name].case["binary"]
        for op, flags, body, filename in (("inspect", [], inspection, "inspect.json"),
                                          ("analyze", ["--functions"], analysis, "analysis.json")):
            self.command(op, [self.forge, op, image, *flags, "--format", "json"], inputs={"pe": binary},
                         files=[self.document(work / filename, body)] if retain else [],
                         want=result(out=encode(body)), binding={"reference": self.references[self.config][self.name]})
        return image

    def lift(self, work, spec, binary, *, retain):
        image = self.inspect(work, spec["export"], binary, retain=retain)
        ir = work / "generated/lifted.ll"
        raw = fixture_bytes("ir", self.config, self.name, binary)
        argv = [self.forge, "lift", image, "--rva", "0x1000", "--signature", spec["signature"],
                "--output", ir, "--diagnostics-format", "json"]
        if spec["harness"] in ("runtime_pairs", "workspace"):
            argv.append("--checked-memory" if spec.get("checked_memory") else "--runtime")
        self.command("lift", argv, inputs=dict(pe=binary), files=[self.artifact(ir, raw)] if retain else [],
                     transient=[] if retain else ["temporary IR"])
        return raw

    def configure(self, tree, variant, options):
        tree = str(tree)
        if tree not in self.graphs:
            args = self.owner.configuration(self.plan, self.config, tree, options)
            rid, entry = self.command("configure", args, graph=tree, variant=variant)
            self.graphs[tree] = rid, self.owner.command_digest(entry)
        return self.graphs[tree]

    def ordinary(self, item, index):
        name = item.case["id"]
        config = self.stage
        work = self.root / name
        spec = self.cases.get((name, config))
        source = self.references[config][name]
        lane = self.w.lane(config, "worker-" + str(index % 4 + 1), producer=self.producer)
        enabled = spec and "blocked_reason" not in spec
        status = "passed" if enabled else "blocked" if spec else "uncovered"
        kind = "function" if enabled else "excluded" if spec else "reference-only"
        parent = self.w.add(lane, kind, name, CASES, inputs=dict(case=spec, windows=source, index=index),
                            reference="parent:" + DIFF + item.path, after=[self.setup_id, source], branch=kind,
                            want=logical(dict(status=status, reason=spec.get("blocked_reason") if spec else None),
                                         outcome="observed" if enabled else "not-started"))
        self.begin(lane, name, config, parent)
        identity = self.identity(name, config)
        body = dict(identity, scope="function" if enabled else None, status=status)
        if enabled:
            raw = self.lift(work, spec, identity["binary_sha256"], retain=True)
            tree, targets, parallel = self.owner.worker_layout(self.plan, name, self.catalog, self.cases, None)
            options = ["-DFORGE_DIFFERENTIAL_CASES=" + ";".join(k + ":" + v for k, v in targets.items()),
                       f"-DFORGE_DIFFERENTIAL_OUTPUT={self.root}"]
            shared, authority = self.configure(tree, "baseline", options)
            body.update(function_rva="0x1000", function=spec["export"], signature=spec["signature"], variants={})
            for variant in ("baseline", "o2"):
                folder = work / variant
                exe = folder / "native/bin" / ("differential_" + spec["harness"])
                product = fixture_bytes("differential", self.w.subject, config, name, variant)
                files = [self.artifact(exe, product)]
                if variant == "o2":
                    files.append(self.artifact(folder / self.diff.native.OPTIMIZED_IR, b"O2 " + raw))
                target = "diff-" + name.replace("/", "-") + "-" + variant
                build, _ = self.command("build", self.owner.build_command(tree, config, target, parallel),
                    graph=tree, inputs=dict(ir=sha(raw), configuration=authority), variant=variant,
                    after=[shared], files=files, seconds=360, binding={"configuration": shared})
                row = dict(identity, variant=variant, canonical_ir_sha256=sha(raw), native_product_sha256=sha(product),
                           compiler_ir_sha256=sha(raw if variant == "baseline" else b"O2 " + raw),
                           native_exit_code=0, execution_outcome="completed", status="passed",
                           stages=dict(native_compilation="passed", native_execution="passed", comparison="passed"))
                if spec["harness"] == "workspace":
                    self.workspace_commands(folder, row, build, exe)
                else:
                    _, entry = self.command("execute", [exe, *item.case["args"]], variant=variant,
                        inputs={"executable": sha(product)}, cwd=folder / "tmp00000000", seconds=10,
                        binding=dict(build=build, windows=source), want=manifest_result(item))
                    row.update(cleanup=entry["cleanup"])
                body["variants"][variant] = row
        record = self.record(self.rows, **body)
        rid = self.w.add(lane, "case-result", name, DIFFERENTIAL, parent=parent,
                         files=[self.document(work / "result.json", record)], want=logical(dict(status=status)))
        return kind, rid, record

    def workspace_commands(self, folder, row, build, exe):
        workspace = self.workspace
        controls = dict(controls={}, alignment={}, truncated={}, trap=dict(native_process_status=-int(signal.SIGTRAP),
                                                                         cleanup={}))
        row.update(workspace_controls=controls, workspace_rva=0x3000, cleanup={})
        request = workspace.request(workspace.fixture_inputs())
        with imports(self.folder / "candidate"):
            specs = list(self.owner.workspace_plan(folder, row))
        for role, args, parent, digest, cleanup, code in specs:
            files = []
            if role == "workspace-main":
                files.append(self.artifact(folder / "workspace-input.bin", request))
                cycle = ["enter", "invocation", "validate", "initialize", "initialized_read", "leave", "invoke_begin",
                         "invoke_return", "enter", "invocation", "readback", "leave"]
                events = [dict(phase="create"), dict(phase="thread_create"), dict(phase="register"),
                          dict(phase="image", base=0x140000000, address=0x140003000, rows=1,
                               descriptor="0x1", size=workspace.SIZE),
                          dict(phase="row", start=0x140003000, size=workspace.SIZE, backing="0x2", permissions=3)]
                events.extend(dict(phase=p, token=i+1) for i, p in enumerate(cycle * 4))
                events.extend(dict(phase=p) for p in ("detach", "thread_destroy", "destroy"))
                files.append(self.artifact(folder / "workspace-lifecycle.jsonl", lines(events)))
                want = result(out=workspace.encode(workspace.fixture_expected()))
            elif role == "workspace-controls":
                events = [dict(phase=p, status=0) for p in sorted(workspace.CONTROL_PHASES)]
                files.append(self.artifact(parent / "lifecycle.jsonl", lines(events)))
                want = result()
            else:
                if role == "workspace-trap":
                    files.append(self.artifact(parent / "lifecycle.jsonl", lines([dict(phase="invoke_begin", status=0)])))
                else:
                    files.append(self.artifact(parent / "input.bin", request[:-1] if role.endswith("truncated") else request))
                files.append(self.artifact(parent / "stdout.bin", b""))
                want = result(code, outcome="signal" if code < 0 else "exit")
            rid, entry = self.command(role, [exe, *args], code, variant=row["variant"], files=files,
                inputs=dict(executable=row["native_product_sha256"], request=digest),
                cwd=parent / "tmp00000000", seconds=10, binding=dict(build=build), want=want)
            cleanup.update(entry["cleanup"])
            if code == 2:
                self.w.rows[rid]["artifacts"].append(self.document(parent / "retirement.json", cleanup))


def manifest_result(item):
    row = item.case["expected"]
    return result(row["exit_code"], row["stdout"].encode(), row["stderr"].encode())


def lines(rows):
    return b"".join(encode(row) + b"\n" for row in rows)


def ordinary(w, folder, config, catalog, cases, refs):
    catalog = [m for m in catalog if m.case["id"] in refs[config]]
    stage = Stage(w, folder, config, catalog, cases, refs)
    summary = dict(schema_version=2, producer=stage.plan, run_id=stage.plan["run_id"], build_config=config,
                   selection="all", status="passed", cases=[], passed=0, executed=0, uncovered=0, blocked=0)
    totals = Counter()
    after = []
    for index, item in enumerate(catalog):
        kind, rid, record = stage.ordinary(item, index)
        after.append(rid)
        totals[kind] += 1
        stage.diff.index_result(summary, item.case["id"], record)
    if w.name != "witness":
        check(totals == {"function": 82, "excluded": 2, "reference-only": 16} and len(stage.graphs) == 4, totals)
    lane = w.lane(config, "differential-suite", producer=stage.producer)
    w.add(lane, "differential-suite", config, DIFFERENTIAL, after=after,
          files=[stage.document(stage.root / "suite.json", summary)], inputs={"selection": list(refs[config])})
    w.tallies[lane] = dict(totals, configurations=len(stage.graphs), references=len(after),
                           variants=2*totals["function"], paired_with=stage.preset)
