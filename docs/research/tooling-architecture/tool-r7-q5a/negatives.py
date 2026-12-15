"""Apply the Q2a.1 owner plan to the parent's mandatory negative test membership."""
from pathlib import Path
import signal

from obligations import anchor, functions, logical, static_contract, result, fixture_bytes
from origins import DIFF, check, encode, sha
from pairings import NEGATIVE, Stage, manifest_result

TESTS = "parent:" + DIFF + "test_native_differential.py"
TRANSIENT = ["temporary product", "temporary nested result"]
UNSUPPORTED = "LIFT_UNSUPPORTED_CONTROL_FLOW"
TRAP = -int(signal.SIGTRAP)


class Negatives(Stage):
    scratch = Path("/job/tmp00000000")

    def setup(self, folder, mandatory):
        self.tests = []
        self.indices = {}
        self.projects = 0
        self.nodes = {node.name: node for _, node in functions(
            folder / "parent" / DIFF / "test_native_differential.py", ["NativeDifferentialTests"])}
        check(list(self.nodes) == mandatory, "mandatory discovery")
        self.lane = self.w.lane("negative", "controls", producer=self.producer)

    def schedule(self, name):
        test = name.removeprefix("test_")
        node = self.nodes[name]
        method = self.w.add(self.lane, "mandatory-negative", name, anchor(TESTS, node),
                            after=[self.setup_id], inputs=static_contract(node))
        self.begin(self.lane, None, "debug", method)
        self.test = name
        policy = self.negative
        if test in policy.CASES:
            for spec in policy.CASES[test]:
                self.ordinary_negative(spec, "debug")
        elif test in policy.BOTH:
            for config in policy.CONFIGS:
                self.ordinary_negative(policy.Case(policy.BOTH[test]), config)
        elif test == "suite_build_isolates_native_link_failures":
            for config in reversed(policy.CONFIGS):
                self.ordinary_negative(policy.Case(policy.ADD, outcomes=("link_failure",)*2), config)
                self.ordinary_negative(policy.Case(policy.WEIGHT), config)
        elif test == "stale_reference":
            self.stale()
        elif test == "both_conventional_initializer_tables":
            self.startup()
        elif test in ("conventional_startup_readiness", "other_conventional_startup_blockers"):
            fixtures = ["argc"] if test == "conventional_startup_readiness" else [
                "argc_none", "argv", "argv_edges", "cleanup", "globals", "puts", "return"]
            for fixture in fixtures:
                for config in policy.CONFIGS:
                    self.startup("startup/" + fixture, config)
        elif test == "bound_iat_and_external_call_frames":
            for config in policy.CONFIGS:
                self.frames(config)
        elif test == "original_image_table":
            work = self.diagnostic_image("release")
            self.diagnostic_lift(work, False)
            self.name = "image/lookup"
            for variant in policy.VARIANTS:
                exe, binary, build, _ = self.build(work, variant, "decimal_pairs", b"table")
                self.execute(exe, binary, build, variant, self.items[self.name].case["args"],
                             manifest_result(self.items[self.name]))
        elif test == "real_unsupported_instruction_diagnostic":
            self.diagnostic_image("debug")
            self.diagnostic_lift(self.diagnostic_image("debug"), True)
        elif test in ("image_spill_selects_only_the_table", "undefined_af_at_shared_entry_and_return"):
            for config in policy.CONFIGS:
                work = self.diagnostic_image(config)
                failed = test.startswith("undefined")
                for _ in range(2 if failed else 1):
                    self.diagnostic_lift(work, failed)
        elif test == "mixed_import_and_guest_call_evidence":
            self.diagnostic_image("release")
            self.decode(4)
        elif test == "inferred_diagnostic_call_sites":
            work = self.diagnostic_image("debug")
            self.decode(1)
            for required in (1, 3, 1):
                self.diagnostic_lift(work, True)
                self.decode(required)
        else:
            raise ValueError(name)
        self.tests.append(dict(name=name, status="passed", commands=list(self.rows),
                               commands_sha256=self.owner.command_digest(self.rows)))
        self.w.add(self.lane, "negative-completion", name, TESTS, parent=method,
                   want=logical(dict(test="passed", commands=len(self.rows))))

    def index(self, work, record):
        self.indices[work.parent.parent / "suite.json"] = record
        self.w.add(self.lane, "nested-result", self.name, NEGATIVE, parent=self.parent, variant=self.config,
                   inputs={"commands": record["commands_sha256"]}, files=[self.document(work / "result.json", record)],
                   want=logical({"status": record["status"], "stages": record["stages"]}))

    def stale(self):
        self.name = self.negative.ADD
        stages = dict.fromkeys(self.diff.STAGES, "not_run")
        stages["reference_validation"] = "failed"
        record = self.record([], **self.identity(self.name, "release") | dict(build_config="debug"),
                             scope="function", status="infrastructure_failure", stages=stages,
                             diagnostic="reference binary_sha256 mismatch",
                             failure_categories=["reference_validation_failure"])
        pair = [self.references[c][self.name] for c in ("release", "debug")]
        self.w.add(self.lane, "non-launch", "stale-pe", NEGATIVE, parent=self.parent, branch="reference-rejected",
                   after=pair, inputs={"pe": pair[0], "reference": pair[1]},
                   want=logical({"reason": record["diagnostic"], "commands": [], "products": []}, outcome="not-started"))
        self.index(self.root / "stale-pe/debug" / self.name, record)

    def startup(self, name=None, config="debug"):
        self.name, self.config = name, config
        work = self.temporary()
        probes = [("selected-tls-init.exe", "independent")] if name else [("probe.exe", "translated")]*4
        if name:
            item = self.items[name]
            image = work / "tmp00000000" / item.case["binary"]
            identity = self.identity(name, config)
            code = "LIFT_UNSUPPORTED_PREFIX" if (name, config) == ("startup/argv_edges", "release") else UNSUPPORTED
            _, entry = self.command("startup-translate", [self.forge, "lift", image, "--executable", "--output",
                work / "translated", "--diagnostics-format", "json"], 1, inputs={"pe": identity["binary_sha256"]},
                want=result(1, err=encode({"code": code}), effects={"published": False}),
                after=[self.references[config][name]], transient=["temporary PE"])
            record = dict(schema_version=3, producer=self.plan, config=config, fixture_id=name,
                          binary_sha256=identity["binary_sha256"], args=item.case["args"],
                          commands=[entry], commands_sha256=self.owner.command_digest([entry]),
                          status="failed", failure_stage="translation", compiler_exit_code=1,
                          compiler_diagnostic=dict(code=code),
                          stages=dict(reference="passed", recovery="failed", translation="failed",
                                      native_build="not_run", publication="not_run", artifact="not_run",
                                      execution="not_run", comparison="not_run"))
            self.w.add(self.lane, "startup-result", name, NEGATIVE, parent=self.parent, variant=config,
                       files=[self.document(self.root / "startup" / config / name / "result.json", record)],
                       want=logical(dict(diagnostic=code, stages=record["stages"])))
            if name == "startup/argc":
                probes.append(("selected-tls-dtor.exe", "detach"))
        self.name = None
        for i, (pe, product) in enumerate(probes):
            data = {"pe": sha(fixture_bytes("startup", config, name, i))}
            self.command("startup-probe", [self.forge, "lift", work / pe, "--executable", "--output",
                         work / product, "--diagnostics-format", "json"], 1, inputs=data,
                         transient=["startup probe"], want=result(1, effects=dict(published=False)))
            if product == "independent":
                self.command("discovery", [self.plan["helpers"]["recovery_contract"], "--discovery-bindings",
                             work / pe], inputs=data, transient=["startup probe"])

    def temporary(self):
        return self.scratch / f"tmp{len(self.tests):04}{len(self.rows):04}"

    def build(self, work, variant, harness, raw, *, spec=None, canonical=None, failed=False):
        destination = work / variant
        standalone = self.test == "test_instrumented_harness_link"
        suite = self.test == "test_suite_build_isolates_native_link_failures"
        if standalone:
            tree = destination / "native"
            options = [f"-DFORGE_DIFFERENTIAL_IR={work}/generated/lifted.ll",
                       "-DFORGE_DIFFERENTIAL_VARIANT=" + variant, "-DFORGE_DIFFERENTIAL_HARNESS=" + harness]
            target = "differential_" + harness
        else:
            if suite:
                out = work.parents[1]
                tree = out / "cmake-workers/1"
                entries = ";".join(n + ":decimal_pairs" for n in (self.negative.ADD, self.negative.WEIGHT))
            else:
                if self.config not in self.shared:
                    self.projects += 1
                    self.shared[self.config] = self.scratch / "projects" / str(self.projects)
                out = self.shared[self.config]
                tree = out / "cmake"
                entries = ";".join("harness/" + h + ":" + h for h in self.negative.HARNESS)
            options = ["-DFORGE_DIFFERENTIAL_CASES=" + entries, f"-DFORGE_DIFFERENTIAL_OUTPUT={out}"]
            target = "diff-" + (self.name.replace("/", "-") if suite else "harness-" + harness) + "-" + variant
        rid, authority = self.configure(tree, variant, options)
        exe = destination / "native/bin" / ("differential_" + harness)
        product = fixture_bytes("negative", self.test, self.config, self.name, variant, sha(raw))
        files = []
        retained = spec and spec.output
        if retained:
            if variant in spec.modified:
                files.append(self.artifact(destination / (spec.output + ".ll"), raw))
            if not failed:
                files.append(self.artifact(exe, product))
            if variant == "o2" and (not failed or spec.output == "missing-wrapper"):
                files.append(self.artifact(destination / self.diff.native.OPTIMIZED_IR, b"O2 " + raw))
        build, entry = self.command("build", self.owner.build_command(tree, self.config, target, False),
            1 if failed else 0, graph=str(tree), inputs=dict(configuration=authority, ir=sha(raw)),
            variant=variant, seconds=360, files=files, after=[rid], transient=[] if retained else TRANSIENT,
            binding=dict(configuration=rid, canonical=canonical, publication=not failed))
        return exe, sha(product), build, entry

    def execute(self, exe, binary, build, variant, args, want, *, probe=False, parent=None, retained=False):
        code = want["status"]
        return self.command("probe" if probe else "execute", [exe, *args], code,
            cwd=self.plan["cwd"] if probe else (parent or exe.parents[2]) / "tmp00000000",
            variant=variant, want=want, inputs=dict(executable=binary), binding=dict(build=build),
            seconds=1 if self.test == "test_nonterminating_lifted_loop" else 10,
            transient=[] if retained else ["temporary executable"])[1]

    def ordinary_negative(self, spec, config):
        self.name, self.config = spec.name, config
        start = len(self.rows)
        item = self.items[self.name]
        definition = self.cases[self.name, config]
        harness = definition["harness"]
        identity = self.identity(self.name, config)
        if spec.output:
            work = self.root / spec.output / config / self.name
        elif self.test == "test_suite_build_isolates_native_link_failures":
            work = self.scratch / "suite" / config / self.name
        else:
            work = self.temporary() / config / self.name
        raw = self.lift(work, definition, identity["binary_sha256"], retain=bool(spec.output))
        attempts = {}
        variants = {}
        for v, outcome in zip(self.negative.VARIANTS, spec.outcomes, strict=True):
            failed = outcome in ("compile_failure", "link_failure")
            ir = raw
            if v in spec.modified:
                marker = b"@missing_wrapper(" if spec.output == "missing-wrapper" else spec.output.encode()
                ir = marker + b" " + raw
            exe, binary, build, command = self.build(work, v, harness, ir, spec=spec, canonical=sha(raw), failed=failed)
            row = variants[v] = dict(identity, variant=v, canonical_ir_sha256=sha(raw))
            if failed:
                phase = "linking" if outcome == "link_failure" else "object compilation"
                row.update(status="infrastructure_failure", diagnostic=f"native {phase} failed",
                           failure_categories=["native_compilation_failure"], cleanup=command["cleanup"],
                           execution_outcome="nonzero_exit", native_process_status=1,
                           stages=dict(native_compilation="failed", native_execution="not_run", comparison="not_run"))
                self.w.add(self.lane, "build-refusal", spec.name, NEGATIVE, parent=self.parent, variant=v,
                           branch=outcome, want=logical(dict(published=False, diagnostic=row["diagnostic"]),
                                                        outcome="not-started"))
                continue
            row.update(native_product_sha256=binary, compiler_ir_sha256=sha(ir if v == "baseline" else b"O2 " + ir))
            args = item.case["args"]
            if outcome in ("timeout", "harness_error"):
                timeout = outcome == "timeout"
                if not timeout:
                    args = ["invalid", "1"]
                want = result(None, outcome="timeout") if timeout else result(2)
                row.update(status="infrastructure_failure", failure_categories=["native_execution_failure"],
                           execution_outcome=outcome, native_process_status=want["status"],
                           stages=dict(native_compilation="passed", native_execution="failed", comparison="not_run"))
            else:
                mismatch = outcome == "mismatch"
                want = manifest_result(item)
                if mismatch:
                    want["stdout"] += "21"
                row.update(status="behavioral_failure" if mismatch else "passed", execution_outcome="completed",
                           failure_categories=["stdout_mismatch"] if mismatch else [], native_exit_code=0,
                           differences=[{"field": "stdout"}] if mismatch else [],
                           stages=dict(native_compilation="passed", native_execution="passed",
                                       comparison="failed" if mismatch else "passed"))
            run = self.execute(exe, binary, build, v, args, want, retained=bool(spec.output))
            row["cleanup"] = run["cleanup"]
            attempts[v] = (exe, binary, build)
        if spec.output:
            statuses = {v["status"] for v in variants.values()}
            status = "infrastructure_failure" if "infrastructure_failure" in statuses else "behavioral_failure"
            stages = dict(reference_validation="passed", analysis="passed", lifting="passed")
            for stage in self.diff.NATIVE_STAGES:
                states = {v["stages"][stage] for v in variants.values()}
                stages[stage] = next(s for s in ("failed", "not_run", "passed") if s in states)
            failures = sorted({f for v in variants.values() for f in v["failure_categories"]})
            self.index(work, self.record(self.rows[start:], **identity, status=status, scope="function",
                function=definition["export"], function_rva="0x1000", signature=definition["signature"],
                variants=variants, stages=stages, failure_categories=failures))
        self.extra_probes(work, item, harness, attempts, identity)

    def extra_probes(self, work, item, harness, attempts, identity):
        if self.test == "test_lstrlen_rebased_reference":
            self.command("rebase", [self.plan["helpers"]["lift_contract"], "--emit-rebased-checked",
                        work / item.case["binary"], "0x1000", "0x180000000"], inputs={"pe": identity["binary_sha256"]})
        for v, (exe, binary, build) in attempts.items():
            if self.test == "test_calculate_driver":
                for args, code, out in self.probes:
                    self.execute(exe, binary, build, v, args, result(code, out), probe=True)
            elif self.test == "test_runtime_entry":
                self.execute(exe, binary, build, v, ["--probe", "isolation", "get"], result(), probe=True)
                self.execute(exe, binary, build, v, ["5", "0", "bad", "0"], result(2), probe=True)
            elif self.test == "test_continuation_faults":
                for mode in ("3", "4"):
                    self.execute(exe, binary, build, v, ["0", mode], result(TRAP, outcome="signal"), parent=work.parents[2])
            elif self.test == "test_mutable_state_in_a_fresh_process":
                self.execute(exe, binary, build, v, item.case["args"], manifest_result(item), probe=True)
            elif self.test == "test_lstrlen_rebased_reference":
                exe, binary, rid, _ = self.build(work / "rebased", v, harness, b"rebased")
                self.execute(exe, binary, rid, v, item.case["args"], manifest_result(item), probe=True)

    def diagnostic_image(self, config):
        self.name, self.config = None, config
        work = self.temporary()
        self.image = work / "fixture.exe"
        self.pe = dict(pe=sha(fixture_bytes("diagnostic", self.test, config, len(self.rows))))
        for role, extra in (("inspect", []), ("analyze", ["--functions"])):
            self.command(role, [self.forge, role, self.image, *extra, "--format", "json"], inputs=self.pe,
                         transient=["diagnostic image"])
        return work

    def diagnostic_lift(self, work, failed):
        extra = ["--runtime"] if self.test == "test_bound_iat_and_external_call_frames" else []
        self.command("lift", [self.forge, "lift", self.image, "--rva", "0x1000", "--signature",
            "i64(i64,i64)", "--output", work / "generated/lifted.ll", "--diagnostics-format", "json", *extra],
            int(failed), inputs=self.pe, transient=["diagnostic directory"])

    def decode(self, minimum):
        for i in range(minimum):
            self.command("llvm-directory", ["cmake", "--log-level=ERROR", "-P", "/source/cmake/llvm.cmake"])
            self.command("disassemble", ["/llvm/bin/llvm-objdump", "-d", "--disassemble-zeroes",
                         "--x86-asm-syntax=intel", f"--start-address={4096+i}", f"--stop-address={4128+i}",
                         self.image], inputs=self.pe, transient=["decoder chunk"])

    def frames(self, config):
        for api, frame in ((None, None), ("set", 40), ("get", 40), ("get", 8), ("get", 32)):
            work = self.diagnostic_image(config)
            self.diagnostic_lift(work, False)
            self.name = "imports/last_error"
            for variant in self.negative.VARIANTS:
                exe, binary, build, _ = self.build(work, variant, "runtime_pairs", fixture_bytes("frame", api, frame))
                args = ["5", "0"] if api else ["4294967295", "0", "0", "1"]
                expected = {None: b"4294967295\n4294967295\n", "set": b"7\n", "get": b"0\n"}
                want = result(TRAP, outcome="signal") if frame in (8, 32) else result(out=expected[api])
                self.execute(exe, binary, build, variant, args, want, probe=True)
                if frame == 40:
                    for mode in ("zero", "foreign", "retired", "null"):
                        self.execute(exe, binary, build, variant, ["--probe", mode, api],
                                     result(TRAP, outcome="signal"), probe=True)

    def complete(self):
        for path, record in self.indices.items():
            summary = dict(schema_version=2, producer=self.plan, run_id=self.plan["run_id"],
                           build_config=record["build_config"], selection=record["fixture_id"], status="failed",
                           cases=[], executed=0, passed=0, uncovered=0, blocked=0)
            self.diff.index_result(summary, record["fixture_id"], record)
            self.w.add(self.lane, "nested-suite", str(path.relative_to(self.root)), NEGATIVE,
                       files=[self.document(path, summary)])
        report = dict(schema_version=3, stage="negative_tests", status="passed", run_id=self.plan["run_id"],
                      producer=self.plan, tests=self.tests)
        self.w.add(self.lane, "negative-suite", "mandatory", NEGATIVE, files=[
            self.document(self.root / "suite.json", report)])
        self.w.tallies[self.lane] = dict(tests=[r["name"] for r in self.tests], suites=len(self.indices),
                                         commands=sum(len(r["commands"]) for r in self.tests))


def reconcile(w, folder, catalog, cases, refs, mandatory):
    stage = Negatives(w, folder, "negative", catalog, cases, refs)
    stage.shared = {}
    stage.setup(folder, mandatory)
    for name in mandatory:
        if w.name != "witness" or name in ("test_nonterminating_lifted_loop", "test_stale_reference"):
            stage.schedule(name)
    stage.complete()
