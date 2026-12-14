"""Independent occurrence and retained evidence contract for the native controls."""
from dataclasses import dataclass
from os.path import lexists
from pathlib import Path
import re
import signal

from retirement import (build_command, check_graph, command_digest, configuration, confirmed_cleanup,
                        execution_directory, expected, require, stage_plan, validate_history, validate_startup)

ADD = "arithmetic/add_i64"
WEIGHT = "arithmetic/weighted_pair_i64"
CONFIGS = ("debug", "release")
VARIANTS = ("baseline", "o2")
HARNESS = ("decimal_pairs", "calculate_pairs", "runtime_pairs", "workspace")


@dataclass(frozen=True)
class Case:
    name: str
    output: str | None = None
    outcomes: tuple[str, str] = ("completed", "completed")
    modified: tuple[str, ...] = ()


CASES = {
    "changed_return": [Case(ADD, "changed-return", ("mismatch", "completed"), ("baseline",)),
                       Case(WEIGHT, "changed-return", ("completed", "mismatch"), ("o2",))],
    "signed_comparison_with_truncated_right_operand": [
        Case(WEIGHT, "truncated-right", ("mismatch", "mismatch"), VARIANTS)],
    "stack_index_scale": [Case("memory/indexed", "byte-stride", ("mismatch", "mismatch"), VARIANTS)],
    "word_sign_extension": [Case("arithmetic/extensions", "unsigned-word", ("mismatch", "mismatch"), VARIANTS)],
    "native_build_failures": [Case(ADD, "invalid-ir", ("compile_failure",) * 2, VARIANTS),
                              Case(WEIGHT, "invalid-ir", ("compile_failure",) * 2, VARIANTS),
                              Case(WEIGHT, "missing-wrapper", ("link_failure",) * 2, VARIANTS)],
    "weighted_repeatability": [Case(WEIGHT), Case(WEIGHT)],
    "instrumented_harness_link": [Case(WEIGHT), Case(WEIGHT)],
    "nonterminating_lifted_loop": [Case("control_flow/counted_sum", "closed-loop",
                                      ("timeout", "completed"), ("baseline",))],
    "harness_failure": [Case(ADD, "invalid-operands", ("harness_error",) * 2)],
}
BOTH = {"calculate_driver": "frames/calculate", "runtime_entry": "imports/last_error",
        "continuation_faults": "functions/continuations", "mutable_state_in_a_fresh_process": "globals/counters",
        "lstrlen_rebased_reference": "imports/lstrlen"}
HELPERS = {"llvm-directory", "disassemble", "dispatch", "import-slot"}


def hashed(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value), "negative input identity")
    return value


class Reader:
    def __init__(self, plan, folder):
        self.plan = plan
        self.forge = Path(plan["forge"])
        self.root = Path(plan["root"])
        self.folder = folder
        self.scratch = None
        self.graphs = {}
        self.projects = 0
        self.catalog = None
        self.results = set()
        self.suites = {}

    def load(self):
        import differential as diff
        catalog = diff.load_catalog()
        self.cases = diff.case_definitions(catalog, diff.SUITE / "cases.json")
        self.catalog = {m.case["id"]: m for m in catalog}

    def location(self, value):
        path = Path(value)
        require(path.is_absolute() and ".." not in path.parts, "negative path")
        if not path.is_relative_to(self.root):
            require(path.is_relative_to(self.root.parent), "negative scratch placement")
            base = self.root.parent / path.relative_to(self.root.parent).parts[0]
            execution_directory(base, self.root.parent)
            self.scratch = self.scratch or base
            require(self.scratch == base, "different negative scratch")
        return path

    def next_role(self):
        return self.rows[0]["command"] if self.rows else None

    def take(self, role, code=0):
        require(self.next_role() == role, "required negative command " + role)
        entry = self.rows.pop(0)
        if code is not None:
            require(confirmed_cleanup(entry["cleanup"], code), "negative exit for " + role)
        return entry, entry["invocation"]["argv"], entry["invocation"]["inputs"]

    def helper(self, name):
        parent = self.forge.parent
        path = Path(self.plan["helpers"][name])
        require(path in (parent / "tests" / name, parent.parent / "tests" / parent.name / name), "helper location")
        return path

    def diagnostics(self, image, config, minimum=0):
        groups = 0
        while self.next_role() in HELPERS:
            role = self.next_role()
            row, args, data = self.take(role, None if role == "import-slot" else 0)
            if role == "llvm-directory":
                groups += 1
                require(self.next_role() == "disassemble", "missing disassembly")
                argv = ["cmake", "--log-level=ERROR", "-P", Path(self.plan["source"]) / "cmake/llvm.cmake"]
                inputs = {}
            else:
                inputs = dict(pe=hashed(data["pe"]))
                if role == "disassemble":
                    require(groups and Path(args[0]).name == "llvm-objdump" and
                            re.fullmatch("--start-address=[0-9]+", args[4]) and
                            re.fullmatch("--stop-address=[0-9]+", args[5]), "decoder range")
                    argv = [args[0], "-d", "--disassemble-zeroes", "--x86-asm-syntax=intel", args[4], args[5], args[6]]
                    actual = Path(args[6])
                else:
                    actual = Path(args[2])
                    flag = "--import-slot" if role == "import-slot" else "--check-dispatch-spans"
                    require(len(args) >= 4 and (role != "import-slot" or
                            len(args) == 4 and re.fullmatch("0x[0-9a-f]+", args[3])), "recovery arguments")
                    argv = [self.helper("recovery_contract"), flag, actual, *args[3:]]
                require(actual == image or self.test == "mixed_import_and_guest_call_evidence" and
                        self.location(actual).name == "forged.exe", "helper image")
            expected(row, role, argv, self.plan, None, config, inputs=inputs)
        require(groups >= minimum, "missing diagnostic helper")

    def analyze(self, config, name=None):
        row, argv, data = self.take("inspect")
        image = Path(argv[2])
        if name:
            require(image.name == self.catalog[name].case["binary"], "negative binary")
        if image.is_relative_to(self.root.parent):
            self.location(image)
        else:
            require(image.parent.name == config and self.test in (
                "mixed_import_and_guest_call_evidence", "image_spill_selects_only_the_table"), "negative source")
        pe = dict(pe=hashed(data["pe"]))
        expected(row, "inspect", [self.forge, "inspect", image, "--format", "json"], self.plan, name, config, inputs=pe)
        row, _, _ = self.take("analyze")
        expected(row, "analyze", [self.forge, "analyze", image, "--functions", "--format", "json"],
                 self.plan, name, config, inputs=pe)
        return image

    def lift(self, image, config, name=None, failure=False, decoders=0):
        row, args, data = self.take("lift", int(failure))
        case = self.cases[name, config] if name else {"signature": "i64(i64,i64)"}
        ir = self.location(args[8])
        require(ir.parts[-2:] == ("generated", "lifted.ll") and re.fullmatch("0x[0-9a-f]+", args[4]), "lift output")
        if name:
            require(ir.parent.parent == image.parent, "lift case directory")
        argv = [self.forge, "lift", image, "--rva", args[4], "--signature", case["signature"],
                "--output", ir, "--diagnostics-format", "json"]
        if self.test == "bound_iat_and_external_call_frames" or case.get("harness") == "runtime_pairs":
            argv.append("--checked-memory" if case.get("checked_memory") else "--runtime")
        expected(row, "lift", argv, self.plan, name, config, inputs=dict(pe=hashed(data["pe"])))
        if failure:
            self.diagnostics(image, config, minimum=decoders)
        return ir.parent.parent

    def build(self, folder, name, config, variant, harness, failed=False):
        standalone = self.test == "instrumented_harness_link"
        suite = self.test == "suite_build_isolates_native_link_failures"
        if self.next_role() == "configure":
            row, _, _ = self.take("configure")
            tree = self.location(row["invocation"]["graph"])
            if standalone:
                require(tree == folder / variant / "native", "standalone tree")
                opts = [f"-DFORGE_DIFFERENTIAL_IR={folder}/generated/lifted.ll",
                        "-DFORGE_DIFFERENTIAL_VARIANT=" + variant, "-DFORGE_DIFFERENTIAL_HARNESS=" + harness]
            else:
                if suite:
                    out = folder.parents[1]
                    require(tree == out / "cmake-workers/1", "suite tree")
                    entries = ";".join(n + ":decimal_pairs" for n in (ADD, WEIGHT))
                else:
                    self.projects += 1
                    out = self.scratch / "projects" / str(self.projects)
                    require(tree == out / "cmake", "negative project")
                    entries = ";".join("harness/" + h + ":" + h for h in HARNESS)
                opts = ["-DFORGE_DIFFERENTIAL_CASES=" + entries, f"-DFORGE_DIFFERENTIAL_OUTPUT={out}"]
            expected(row, "configure", configuration(self.plan, config, tree, opts), self.plan,
                     name, config, variant, graph=str(tree))
            check_graph(row, self.graphs, str(tree))
        row, _, data = self.take("build", None if failed else 0)
        tree = self.location(row["invocation"]["graph"])
        check_graph(row, self.graphs, str(tree))
        if failed:
            exit_code = row["cleanup"]["returncode"]
            require(confirmed_cleanup(row["cleanup"], exit_code) and exit_code > 0, "negative build did not fail")
        if standalone:
            require(tree == folder / variant / "native", "standalone build")
            target = "differential_" + harness
        else:
            if suite:
                require(tree == folder.parents[1] / "cmake-workers/1", "wrong suite graph")
            else:
                require(tree.parent.parent == self.scratch / "projects", "wrong harness graph")
            target = "diff-" + (name.replace("/", "-") if suite else "harness-" + harness) + "-" + variant
        expected(row, "build", build_command(tree, config, target, False), self.plan, name, config, variant,
                 graph=str(tree), inputs=dict(ir=hashed(data["ir"]), configuration=self.graphs[str(tree)][1]))
        return folder / variant / "native/bin" / ("differential_" + harness), row

    def execute(self, exe, name, config, variant, args, code=0, probe=False, parent=None):
        role = "probe" if probe else "execute"
        row, _, data = self.take(role, code)
        cwd = None if probe else execution_directory(row["invocation"]["cwd"], parent or exe.parents[2])
        identity = hashed(data["executable"])
        require(self.executables.setdefault(exe, identity) == identity, "negative executable changed between launches")
        expected(row, role, [exe, *args], self.plan, name, config, variant, cwd=cwd,
                 inputs=dict(executable=identity))
        if code is None:
            require(any(event == "primary" and value[0] == "timeout"
                        for _, event, value in row["cleanup"]["retirement"]["events"]), "timeout control")
        return row

    def artifact(self, relative):
        from artifacts import directory
        try:
            path = directory(self.folder, relative)
        except FileNotFoundError as error:
            raise ValueError(f"missing required negative artifact: {relative}") from error
        require(path.is_file(), f"invalid negative artifact type: {relative}")
        return path

    def result(self, relative, history):
        import differential as diff
        path = relative / "result.json"
        require(path not in self.results, f"duplicate planned negative result: {path}")
        self.results.add(path)
        record = diff.read_json(self.artifact(path))
        commands = record.get("commands")
        require(isinstance(commands, list)
                and record.get("commands_sha256") == command_digest(commands) == command_digest(history),
                f"nested history: {path}")
        return record

    def case_identity(self, record, name, config):
        require(record.get("schema_version") == 4 and record.get("producer") == command_digest(self.plan)
                and "run_id" in record and record["run_id"] == self.plan["run_id"] and record.get("fixture_id") == name
                and record.get("build_config") == config, "nested negative case identity")

    def retained_variant(self, relative, case, variant, outcome, row, attempt, identity, canonical):
        import differential as diff
        from artifacts import file_sha256, read_file
        exe, build, run = attempt
        work = relative / variant
        require(all(k in row and row[k] == value for k, value in identity.items()) and row.get("variant") == variant,
                f"negative variant identity: {work}")
        require(row.get("canonical_ir_sha256") == canonical, f"negative canonical IR identity: {work}")
        source = work / (case.output + ".ll") if variant in case.modified else relative / diff.CANONICAL_IR
        source_digest = file_sha256(self.artifact(source)) if variant in case.modified else canonical
        require(build["invocation"]["inputs"]["ir"] == source_digest, f"negative build input identity: {work}")
        product = exe.relative_to(self.root)
        optimized = work / diff.native.OPTIMIZED_IR

        if outcome in ("compile_failure", "link_failure"):
            phase = "object compilation" if outcome == "compile_failure" else "linking"
            require(row.get("status") == "infrastructure_failure" and row.get("stages") ==
                    dict(native_compilation="failed", native_execution="not_run", comparison="not_run")
                    and row.get("failure_categories") == ["native_compilation_failure"]
                    and f"native {phase} failed" in row.get("diagnostic", "")
                    and row.get("execution_outcome") == "nonzero_exit"
                    and confirmed_cleanup(build["cleanup"], row.get("native_process_status"))
                    and command_digest(row.get("cleanup")) == command_digest(build["cleanup"]),
                    f"negative build failure disposition: {work}")
            require("native_product_sha256" not in row and "compiler_ir_sha256" not in row
                    and not lexists(self.folder / product), f"unexpected negative executable: {product}")
            if outcome == "link_failure" and variant == "o2":
                # The producer retains this intermediate but a failed build
                # does not report a compiler-input digest for its bytes.
                require(b"@missing_wrapper(" in read_file(self.artifact(optimized), diff.native.STREAM_LIMIT),
                        f"negative link failure optimized IR: {work}")
            return

        compiled = source_digest if variant == "baseline" else file_sha256(self.artifact(optimized))
        require(row.get("compiler_ir_sha256") == compiled, f"negative compiler IR identity: {work}")
        require(row.get("native_product_sha256") == run["invocation"]["inputs"]["executable"],
                f"negative invocation executable identity: {work}")
        require(file_sha256(self.artifact(product)) == row["native_product_sha256"],
                f"negative retained executable identity: {work}")
        require(command_digest(row.get("cleanup")) == command_digest(run["cleanup"]),
                f"negative execution cleanup: {work}")

        if outcome in ("timeout", "harness_error"):
            process_status = None if outcome == "timeout" else 2
            require(row.get("status") == "infrastructure_failure"
                    and row.get("stages") == dict(native_compilation="passed", native_execution="failed",
                                                  comparison="not_run")
                    and row.get("failure_categories") == ["native_execution_failure"]
                    and row.get("execution_outcome") == outcome and "native_process_status" in row
                    and row["native_process_status"] == process_status, f"negative execution disposition: {work}")
        else:
            mismatch = outcome == "mismatch"
            require(row.get("stages") == dict(native_compilation="passed", native_execution="passed",
                                              comparison="failed" if mismatch else "passed")
                    and row.get("status") == ("behavioral_failure" if mismatch else "passed")
                    and row.get("execution_outcome") == "completed"
                    and type(row.get("native_exit_code")) is int and row["native_exit_code"] == 0
                    and row.get("failure_categories", []) == (["stdout_mismatch"] if mismatch else [])
                    and (set(entry.get("field") for entry in row.get("differences", [])) ==
                         ({"stdout"} if mismatch else set())), f"negative comparison disposition: {work}")

    def retained_case(self, relative, case, config, history, attempts):
        import differential as diff
        from artifacts import file_sha256
        record = self.result(relative, history)
        self.case_identity(record, case.name, config)
        definition = self.cases[case.name, config]
        inspect, _, lift = (row["invocation"] for row in history[:3])
        binary = inspect["inputs"]["pe"]
        require(record.get("binary_sha256") == binary == lift["inputs"]["pe"]
                and record.get("function_rva") == lift["argv"][4]
                and record.get("scope") == definition["scope"] and record.get("function") == definition["export"]
                and record.get("signature") == definition["signature"], f"negative case lift identity: {relative}")
        if self.plan.get("native_tools"):
            require(record.get("forge_sha256") == self.plan["native_tools"]["forge"], "negative case Forge identity")
        identity = dict(fixture_id=case.name, build_config=config, run_id=self.plan["run_id"], binary_sha256=binary)
        canonical = file_sha256(self.artifact(relative / diff.CANONICAL_IR))
        variants = record.get("variants", {})
        require(set(variants) == set(VARIANTS), f"negative variant inventory: {relative}")
        for variant, outcome in zip(VARIANTS, case.outcomes, strict=True):
            self.retained_variant(relative, case, variant, outcome, variants[variant], attempts[variant], identity,
                                  canonical)
        phases = dict(reference_validation="passed", analysis="passed", lifting="passed")
        for stage in diff.NATIVE_STAGES:
            states = {v["stages"][stage] for v in variants.values()}
            phases[stage] = next(state for state in ("failed", "not_run", "passed") if state in states)
        categories = sorted({c for v in variants.values() for c in v.get("failure_categories", [])})
        status = ("infrastructure_failure" if any(v["status"] == "infrastructure_failure" for v in variants.values())
                  else "behavioral_failure")
        require(record.get("status") == status and record.get("stages") == phases
                and record.get("failure_categories") == categories, f"negative case disposition: {relative}")
        return record

    def non_launch(self):
        import differential as diff
        relative = Path("stale-pe/debug") / ADD
        record = self.result(relative, [])
        self.case_identity(record, ADD, "debug")
        stages = dict.fromkeys(diff.STAGES, "not_run")
        stages["reference_validation"] = "failed"
        require(record.get("status") == "infrastructure_failure" and record.get("stages") == stages
                and record.get("failure_categories") == ["reference_validation_failure"] and "variants" not in record
                and "binary_sha256 mismatch" in record.get("diagnostic", ""), "negative non-launch")
        self.suites[Path("stale-pe/debug/suite.json")] = (ADD, "debug", record)

    def complete(self):
        import differential as diff
        for path, (name, config, record) in self.suites.items():
            expected = dict(schema_version=2, producer=self.plan, run_id=self.plan["run_id"],
                            build_config=config, selection=name, status="failed", cases=[],
                            executed=0, passed=0, uncovered=0, blocked=0)
            diff.index_result(expected, name, record)
            nested = diff.read_json(self.artifact(path))
            require(expected.keys() <= nested.keys()
                    and command_digest({key: nested[key] for key in expected}) == command_digest(expected),
                    f"nested negative suite: {path}")
        for filename, expected in (("result.json", self.results), ("suite.json", self.suites.keys())):
            actual = {path.relative_to(self.folder) for path in self.folder.rglob(filename)}
            actual.discard(Path("suite.json"))
            require(not actual - expected, f"negative {filename} inventory: unexpected {sorted(actual - expected)}")

    def ordinary(self, case, config):
        name = case.name
        start = len(self.history) - len(self.rows)
        image = self.analyze(config, name)
        folder = self.lift(image, config, name)
        if case.output:
            relative = Path(case.output) / config / name
            require(folder == self.root / relative, "retained negative case path")
        else:
            require(self.scratch and folder.is_relative_to(self.scratch)
                    and folder.parts[-3:] == (config, *name.split("/")), "transient negative case path")
        harness = self.cases[name, config]["harness"]
        args = self.catalog[name].case["args"]
        attempts = {}
        for variant, outcome in zip(VARIANTS, case.outcomes, strict=True):
            failed = outcome in ("compile_failure", "link_failure")
            exe, build = self.build(folder, name, config, variant, harness, failed)
            if failed:
                attempts[variant] = (exe, build, None)
                continue
            if outcome == "harness_error":
                run = self.execute(exe, name, config, variant, ["invalid", "1"], 2)
            else:
                run = self.execute(exe, name, config, variant, args, None if outcome == "timeout" else 0)
            attempts[variant] = (exe, build, run)
        if case.output:
            history = self.history[start:len(self.history) - len(self.rows)]
            record = self.retained_case(relative, case, config, history, attempts)
            # A subsequent single-case run replaces the index for this configuration.
            self.suites[Path(case.output) / config / "suite.json"] = (name, config, record)
        if self.test == "lstrlen_rebased_reference":
            row, argv, data = self.take("rebase")
            require(all(re.fullmatch("0x[0-9a-f]+", value) for value in argv[3:5]), "rebase arguments")
            expected(row, "rebase", [self.helper("lift_contract"), "--emit-rebased-checked", image, argv[3], argv[4]],
                     self.plan, name, config, inputs=dict(pe=hashed(data["pe"])))
        for v, (exe, _, run) in attempts.items():
            if run is None:
                continue
            if self.test == "calculate_driver":
                from calculate_driver_cases import CASES as vectors
                for vector, code, _ in vectors:
                    self.execute(exe, name, config, v, vector, code, True)
            if self.test == "runtime_entry":
                self.execute(exe, name, config, v, ["--probe", "isolation", "get"], 0, True)
                self.execute(exe, name, config, v, ["5", "0", "bad", "0"], 2, True)
            if self.test == "continuation_faults":
                for mode in ("3", "4"):
                    self.execute(exe, name, config, v, ["0", mode], -signal.SIGTRAP, parent=folder.parents[2])
            if self.test == "mutable_state_in_a_fresh_process":
                self.execute(exe, name, config, v, args, 0, True)
            if self.test == "lstrlen_rebased_reference":
                exe, _ = self.build(folder / "rebased", name, config, v, harness)
                self.execute(exe, name, config, v, args, 0, True)

    def startup(self, name=None, config="debug"):
        if name:
            row, argv, data = self.take("startup-translate", 1)
            image = self.location(argv[2])
            work = image.parent.parent
            execution_directory(image.parent, work)
            require(image.name == self.catalog[name].case["binary"], "negative startup case")
            expected(row, "startup-translate", [self.forge, "lift", image, "--executable", "--output",
                     work / "translated", "--diagnostics-format", "json"], self.plan, name, config,
                     inputs=dict(pe=hashed(data["pe"])))
            record = self.result(Path("startup") / config / name, [row])
            validate_startup(record, self.plan, self.catalog[name], config, work,
                             test="test_" + self.test, offset=row["invocation"]["ordinal"])
            require(record.get("status") == "failed" and record.get("stages") ==
                    dict(reference="passed", recovery="failed", translation="failed", native_build="not_run",
                         publication="not_run", artifact="not_run", execution="not_run", comparison="not_run"),
                    "negative startup disposition")
            code = "LIFT_UNSUPPORTED_PREFIX" if (name, config) == ("startup/argv_edges", "release") else (
                "LIFT_UNSUPPORTED_CONTROL_FLOW")
            require(record.get("compiler_diagnostic", {}).get("code") == code, "negative startup diagnostic")
        else:
            work = self.location(self.rows[0]["invocation"]["argv"][2]).parent
        probes = [("selected-tls-init.exe", "independent")] if name else [("probe.exe", "translated")] * 4
        if name == "startup/argc":
            probes.append(("selected-tls-dtor.exe", "detach"))
        for binary, product in probes:
            row, _, data = self.take("startup-probe", 1)
            pe = dict(pe=hashed(data["pe"]))
            expected(row, "startup-probe", [self.forge, "lift", work / binary, "--executable", "--output",
                     work / product, "--diagnostics-format", "json"], self.plan, None, config, inputs=pe)
            if product == "independent":
                row, _, _ = self.take("discovery")
                expected(row, "discovery", [self.helper("recovery_contract"), "--discovery-bindings", work / binary],
                         self.plan, None, config, inputs=pe)

    def frames(self, config):
        for api, frame in ((None, None), ("set", 40), ("get", 40), ("get", 8), ("get", 32)):
            work = self.lift(self.analyze(config), config)
            for v in VARIANTS:
                name = "imports/last_error"
                exe, _ = self.build(work, name, config, v, "runtime_pairs")
                args = ["5", "0"] if api else ["4294967295", "0", "0", "1"]
                self.execute(exe, name, config, v, args, -signal.SIGTRAP if frame in (8, 32) else 0, True)
                if frame == 40:
                    for mode in ("zero", "foreign", "retired", "null"):
                        self.execute(exe, name, config, v, ["--probe", mode, api], -signal.SIGTRAP, True)

    def read(self, record):
        self.history = validate_history(record, self.plan, test=record["name"])
        self.rows = list(self.history)
        self.executables = {}
        test = self.test = record["name"].removeprefix("test_")
        if test not in ("stale_reference", "both_conventional_initializer_tables") and self.catalog is None:
            self.load()
        if test in CASES:
            for case in CASES[test]:
                self.ordinary(case, "debug")
        elif test in BOTH:
            for config in CONFIGS:
                self.ordinary(Case(BOTH[test]), config)
        elif test == "suite_build_isolates_native_link_failures":
            for config in reversed(CONFIGS):
                self.ordinary(Case(ADD, outcomes=("link_failure",) * 2), config)
                self.ordinary(Case(WEIGHT), config)
        elif test == "both_conventional_initializer_tables":
            self.startup()
        elif test in ("conventional_startup_readiness", "other_conventional_startup_blockers"):
            names = ["argc"] if test == "conventional_startup_readiness" else (
                "argc_none", "argv", "argv_edges", "cleanup", "globals", "puts", "return")
            for name in names:
                for config in CONFIGS:
                    self.startup("startup/" + name, config)
        elif test == "bound_iat_and_external_call_frames":
            for config in CONFIGS:
                self.frames(config)
        elif test == "original_image_table":
            work = self.lift(self.analyze("release"), "release")
            for v in VARIANTS:
                name = "image/lookup"
                exe, _ = self.build(work, name, "release", v, "decimal_pairs")
                self.execute(exe, name, "release", v, self.catalog[name].case["args"])
        elif test == "real_unsupported_instruction_diagnostic":
            self.analyze("debug")
            self.lift(self.analyze("debug"), "debug", failure=True)
        elif test in ("image_spill_selects_only_the_table", "undefined_af_at_shared_entry_and_return"):
            for config in CONFIGS:
                image = self.analyze(config)
                failure = test.startswith("undefined")
                for _ in range(2 if failure else 1):
                    self.lift(image, config, failure=failure)
        elif test == "mixed_import_and_guest_call_evidence":
            self.diagnostics(self.analyze("release"), "release", minimum=4)
        elif test == "inferred_diagnostic_call_sites":
            image = self.analyze("debug")
            self.diagnostics(image, "debug", minimum=1)
            # One explicit failed lookup after each reachable lift, plus
            # two unreachable-site probes between the second and third.
            for required in (1, 3, 1):
                self.lift(image, "debug", failure=True, decoders=required)
        else:
            require(test == "stale_reference", "unreviewed negative test")
            self.non_launch()
        require(not self.rows, "extra negative command")


def validate_negative(report, names, folder):
    require(report["schema_version"] == 3 and report["stage"] == "negative_tests" and
            report["status"] == "passed", "negative generation or status")
    plan = stage_plan(report, report["run_id"], "negative")
    reader = Reader(plan, folder)
    tests = report["tests"]
    require(names and [t["name"] for t in tests] == list(names), "negative inventory")
    for test in tests:
        require(test["status"] == "passed", "negative outcome")
        reader.read(test)
    reader.complete()
