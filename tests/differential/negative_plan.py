"""Independent occurrence and argv contract for the mandatory native controls."""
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
CASES = {
    "changed_return": [ADD, WEIGHT],
    "signed_comparison_with_truncated_right_operand": [WEIGHT],
    "stack_index_scale": ["memory/indexed"],
    "word_sign_extension": ["arithmetic/extensions"],
    "native_build_failures": [ADD, WEIGHT, WEIGHT],
    "weighted_repeatability": [WEIGHT, WEIGHT],
    "instrumented_harness_link": [WEIGHT, WEIGHT],
    "nonterminating_lifted_loop": ["control_flow/counted_sum"],
    "harness_failure": [ADD],
}
BOTH = {"calculate_driver": "frames/calculate", "runtime_entry": "imports/last_error",
        "continuation_faults": "functions/continuations", "mutable_state_in_a_fresh_process": "globals/counters",
        "lstrlen_rebased_reference": "imports/lstrlen"}
HELPERS = {"llvm-directory", "disassemble", "dispatch", "import-slot"}


def hashed(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value), "negative input identity")
    return value


class Reader:
    def __init__(self, plan):
        self.plan = plan
        self.forge = Path(plan["forge"])
        self.root = Path(plan["root"])
        self.scratch = None
        self.graphs = {}
        self.projects = 0
        self.catalog = None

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
            require(row["cleanup"]["returncode"] > 0, "negative build did not fail")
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
        return folder / variant / "native/bin" / ("differential_" + harness)

    def execute(self, exe, name, config, variant, args, code=0, probe=False, parent=None):
        role = "probe" if probe else "execute"
        row, _, data = self.take(role, code)
        cwd = None if probe else execution_directory(row["invocation"]["cwd"], parent or exe.parents[2])
        expected(row, role, [exe, *args], self.plan, name, config, variant, cwd=cwd,
                 inputs=dict(executable=hashed(data["executable"])))
        if code is None:
            require(any(event == "primary" and value[0] == "timeout"
                        for _, event, value in row["cleanup"]["retirement"]["events"]), "timeout control")

    def ordinary(self, name, config, failed=False):
        image = self.analyze(config, name)
        folder = self.lift(image, config, name)
        require(folder.parts[-3:] == (config, *name.split("/")), "negative case path")
        harness = self.cases[name, config]["harness"]
        args = self.catalog[name].case["args"]
        products = {}
        for variant in VARIANTS:
            exe = self.build(folder, name, config, variant, harness, failed)
            if failed:
                continue
            products[variant] = exe
            if self.test == "harness_failure":
                self.execute(exe, name, config, variant, ["invalid", "1"], 2)
            else:
                timeout = self.test == "nonterminating_lifted_loop" and variant == "baseline"
                self.execute(exe, name, config, variant, args, None if timeout else 0)
        if self.test == "lstrlen_rebased_reference":
            row, argv, data = self.take("rebase")
            require(all(re.fullmatch("0x[0-9a-f]+", value) for value in argv[3:5]), "rebase arguments")
            expected(row, "rebase", [self.helper("lift_contract"), "--emit-rebased-checked", image, argv[3], argv[4]],
                     self.plan, name, config, inputs=dict(pe=hashed(data["pe"])))
        for v, exe in products.items():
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
                exe = self.build(folder / "rebased", name, config, v, harness)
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
                exe = self.build(work, name, config, v, "runtime_pairs")
                args = ["5", "0"] if api else ["4294967295", "0", "0", "1"]
                self.execute(exe, name, config, v, args, -signal.SIGTRAP if frame in (8, 32) else 0, True)
                if frame == 40:
                    for mode in ("zero", "foreign", "retired", "null"):
                        self.execute(exe, name, config, v, ["--probe", mode, api], -signal.SIGTRAP, True)

    def read(self, record):
        self.rows = list(validate_history(record, self.plan, test=record["name"]))
        test = self.test = record["name"].removeprefix("test_")
        if test not in ("stale_reference", "both_conventional_initializer_tables") and self.catalog is None:
            self.load()
        if test in CASES:
            for name in CASES[test]:
                self.ordinary(name, "debug", failed=test == "native_build_failures")
        elif test in BOTH:
            for config in CONFIGS:
                self.ordinary(BOTH[test], config)
        elif test == "suite_build_isolates_native_link_failures":
            for config in reversed(CONFIGS):
                self.ordinary(ADD, config, failed=True)
                self.ordinary(WEIGHT, config)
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
                exe = self.build(work, name, "release", v, "decimal_pairs")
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
        require(not self.rows, "extra negative command")


def validate_negative(report, names, folder):
    import differential as diff
    require(report["schema_version"] == 3 and report["stage"] == "negative_tests" and
            report["status"] == "passed", "negative generation or status")
    plan = stage_plan(report, report["run_id"], "negative")
    reader = Reader(plan)
    tests = report["tests"]
    require(names and [t["name"] for t in tests] == list(names), "negative inventory")
    for test in tests:
        require(test["status"] == "passed", "negative outcome")
        reader.read(test)
    histories = {test["name"]: test["commands"] for test in tests}
    for path in folder.rglob("suite.json"):
        if path.parent != folder:
            nested = diff.read_json(path)
            require(nested["schema_version"] == 2 and nested["producer"] == plan, "nested suite producer")
    for path in folder.rglob("result.json"):
        record = diff.read_json(path)
        rows = record["commands"]
        if not rows:
            require(record["fixture_id"] == ADD and record["build_config"] == "debug" and
                    path.parent.relative_to(folder) == Path("stale-pe/debug") / ADD and
                    record["failure_categories"] == ["reference_validation_failure"] and
                    record["producer"] == command_digest(plan) and record["schema_version"] == 4 and
                    record["commands_sha256"] == command_digest([]), "negative non-launch")
            continue
        first = rows[0]["invocation"]
        test, offset = first["test"], first["ordinal"]
        require(histories[test][offset:offset+len(rows)] == rows and record["commands_sha256"] == command_digest(rows),
                "nested history")
        name = first["fixture"]
        config = first["config"]
        if first["command"] == "startup-translate":
            validate_startup(record, plan, reader.catalog[name], config, Path(first["argv"][5]).parent,
                             test=test, offset=offset)
        else:
            require(record["schema_version"] == 4 and record["producer"] == command_digest(plan)
                    and record["fixture_id"] == name and record["build_config"] == config and
                    Path(first["argv"][2]).parent == reader.root / path.parent.relative_to(folder), "nested case")
            launches = 0 if test == "test_native_build_failures" else 2
            require(sum(e["command"] == "build" for e in rows) == 2 and
                    sum(e["command"] == "execute" for e in rows) == launches and
                    set(record["variants"]) == set(VARIANTS), "nested occurrences")
            for v, variant in record["variants"].items():
                launches = [e for e in rows if e["command"] == "execute" and e["invocation"]["variant"] == v]
                if launches:
                    require(len(launches) == 1 and variant["cleanup"] == launches[0]["cleanup"], "negative execution")
