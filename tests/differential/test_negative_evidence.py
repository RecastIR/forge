"""Negative reader controls using sealed synthetic receipts and inert artifact bytes."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import shutil
import signal
import tempfile
import unittest
from unittest.mock import patch

import coverage_report as coverage
import differential as diff
from invocation import History, digest, producer, scope
from negative_plan import validate_negative
from retirement import build_command, configuration, publication, summarize
from retirement_fixture import emit, negative_non_launch

ADD = "arithmetic/add_i64"
WEIGHT = "arithmetic/weighted_pair_i64"
VARIANTS = ("baseline", "o2")
RUN_ID = "1-1-" + "a" * 40
TOOLS = dict(forge="3" * 64, recovery_contract="4" * 64, lift_contract="5" * 64)
ACTION = Path(__file__).resolve().parents[2] / ".github/actions/differential-test/action.yml"


def hash_bytes(data):
    return sha256(data).hexdigest()


def write_bytes(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return hash_bytes(data)


class Evidence:
    def __init__(self, root):
        self.root = root
        self.scratch = root.parent / "tmp00000000"
        self.forge = root.parent / "forge"
        inputs = dict(native_tools=TOOLS, fixture_artifact_id="10")
        helpers = {tool: str(root.parent / "tests" / tool) for tool in ("recovery_contract", "lift_contract")}
        self.plan = producer("negative", root, self.forge, helpers=helpers, **inputs)
        self.plan["run_id"] = RUN_ID
        self.report = dict(schema_version=3, stage="negative_tests", status="passed", run_id=RUN_ID,
                           producer=self.plan, tests=[], **inputs)
        self.graphs = {}
        catalog = diff.load_catalog()
        self.catalog = {manifest.case["id"]: manifest.case for manifest in catalog}
        self.cases = diff.case_definitions(catalog, diff.SUITE / "cases.json")

    def add(self, name, commands):
        self.report["tests"].append(dict(name="test_" + name, status="passed", commands=list(commands),
                                         commands_sha256=digest(commands)))

    def case(self, rows, test, name, label, outcomes, modified=(), config="debug"):
        manifest = self.catalog[name]
        definition = self.cases[name, config]
        harness = definition["harness"]
        work = (self.root / label if label else self.scratch) / config / name
        image, canonical = work / manifest["binary"], work / "generated/lifted.ll"
        pe = hash_bytes(name.encode())
        ir = hash_bytes(b"canonical")
        if label:
            write_bytes(canonical, b"canonical")
        identity = dict(fixture_id=name, build_config=config, run_id=RUN_ID, binary_sha256=pe)
        start = len(rows)
        if config not in self.graphs:
            index = len(self.graphs) + 1
            tree = self.scratch / "projects" / str(index) / "cmake"
        else:
            tree, authority = self.graphs[config]
        variants = {}
        with scope(producer=self.plan, test="test_" + test, fixture=name, config=config):
            emit(rows, "inspect", [self.forge, "inspect", image, "--format", "json"], inputs=dict(pe=pe))
            emit(rows, "analyze", [self.forge, "analyze", image, "--functions", "--format", "json"], inputs=dict(pe=pe))
            emit(rows, "lift", [self.forge, "lift", image, "--rva", "0x1000", "--signature", definition["signature"],
                               "--output", canonical, "--diagnostics-format", "json"], inputs=dict(pe=pe))
            for variant, outcome in zip(VARIANTS, outcomes, strict=True):
                folder = work / variant
                with scope(variant=variant):
                    if config not in self.graphs:
                        kinds = ("decimal_pairs", "calculate_pairs", "runtime_pairs", "workspace")
                        entries = ";".join("harness/" + h + ":" + h for h in kinds)
                        opts = ["-DFORGE_DIFFERENTIAL_CASES=" + entries, f"-DFORGE_DIFFERENTIAL_OUTPUT={tree.parent}"]
                        emit(rows, "configure", configuration(self.plan, config, tree, opts), graph=str(tree))
                        authority = digest(rows[-1])
                        self.graphs[config] = tree, authority
                    source = ir
                    if variant in modified:
                        source = write_bytes(folder / (label + ".ll"), f"modified {variant}".encode())
                    failed = outcome in ("compile_failure", "link_failure")
                    build = emit(rows, "build", build_command(tree, config, f"diff-harness-{harness}-{variant}", False),
                                 graph=str(tree), inputs=dict(configuration=authority, ir=source), code=int(failed))
                    stages = dict(native_compilation="passed", native_execution="not_run", comparison="not_run")
                    row = variants[variant] = dict(identity, variant=variant, canonical_ir_sha256=ir, stages=stages)
                    if variant == "o2" and label and outcome != "compile_failure":
                        optimized = b"optimized @missing_wrapper(" if outcome == "link_failure" else b"optimized"
                        compiled = write_bytes(folder / "native/tests/optimized.ll", optimized)
                    else:
                        compiled = source
                    if failed:
                        stages["native_compilation"] = "failed"
                        phase = "object compilation" if outcome == "compile_failure" else "linking"
                        row.update(status="infrastructure_failure", execution_outcome="nonzero_exit",
                                   native_process_status=1, cleanup=build, diagnostic=f"native {phase} failed",
                                   failure_categories=["native_compilation_failure"])
                        continue
                    exe = folder / "native/bin" / f"differential_{harness}"
                    product = hash_bytes(variant.encode())
                    if label:
                        write_bytes(exe, variant.encode())
                    wrong_args = outcome == "harness_error"
                    code = 2 if wrong_args else -signal.SIGKILL if outcome == "timeout" else 0
                    args = ["invalid", "1"] if wrong_args else manifest["args"]
                    cleanup = emit(rows, "execute", [exe, *args], cwd=folder / "tmp00000001", code=code,
                                   inputs=dict(executable=product))
                    if outcome == "timeout":
                        trace = deepcopy(cleanup["retirement"])
                        trace["events"][1][2] = ["timeout", None, 1]
                        cleanup = rows[-1]["cleanup"] = summarize(trace)
                    row.update(native_product_sha256=product, compiler_ir_sha256=compiled, cleanup=cleanup)
                    if outcome in ("harness_error", "timeout"):
                        stages["native_execution"] = "failed"
                        row.update(status="infrastructure_failure", execution_outcome=outcome,
                                   native_process_status=None if outcome == "timeout" else code,
                                   failure_categories=["native_execution_failure"])
                    elif outcome == "mismatch":
                        stages.update(native_execution="passed", comparison="failed")
                        row.update(status="behavioral_failure", execution_outcome="completed", native_exit_code=0,
                                   differences=[dict(field="stdout")], failure_categories=["stdout_mismatch"])
                    else:
                        stages.update(native_execution="passed", comparison="passed")
                        row.update(status="passed", execution_outcome="completed", native_exit_code=0)
        if label:
            failure = any(row["status"] == "infrastructure_failure" for row in variants.values())
            stages = dict(reference_validation="passed", analysis="passed", lifting="passed")
            for stage in diff.NATIVE_STAGES:
                states = [row["stages"][stage] for row in variants.values()]
                stages[stage] = "failed" if "failed" in states else "not_run" if "not_run" in states else "passed"
            commands = list(rows[start:])
            result = dict(identity, schema_version=4, producer=digest(self.plan), scope=definition["scope"],
                          function=definition["export"], signature=definition["signature"], function_rva="0x1000",
                          forge_sha256=TOOLS["forge"], commands=commands, commands_sha256=digest(commands),
                          variants=variants, stages=stages, status="infrastructure_failure" if failure else "behavioral_failure",
                          failure_categories=sorted({c for row in variants.values() for c in row.get("failure_categories", [])}))
            diff.write_json(work / "result.json", result)
            suite = dict(schema_version=2, producer=self.plan, run_id=RUN_ID, build_config=config, selection=name,
                         status="failed", cases=[], passed=0, uncovered=0, blocked=0, executed=0)
            diff.index_result(suite, name, result)
            diff.write_json(self.root / label / config / "suite.json", suite)
        return work

    def harness(self):
        rows = History(None)
        work = self.case(rows, "harness_failure", ADD, "invalid-operands", ("harness_error",) * 2)
        self.add("harness_failure", rows)
        return work

    def changed_return(self):
        rows = History(None)
        one = self.case(rows, "changed_return", ADD, "changed-return", ("mismatch", "completed"), ("baseline",))
        two = self.case(rows, "changed_return", WEIGHT, "changed-return", ("completed", "mismatch"), ("o2",))
        self.add("changed_return", rows)
        return one, two

    def startup(self):
        test = "conventional_startup_readiness"
        name = "startup/argc"
        manifest = self.catalog[name]
        rows = History(None)
        for config in ("debug", "release"):
            work = self.scratch / ("tmp00000001" if config == "debug" else "tmp00000002")
            pe = work / "tmp00000003" / manifest["binary"]
            with scope(producer=self.plan, test="test_" + test, fixture=name, config=config):
                emit(rows, "startup-translate", [self.forge, "lift", pe, "--executable", "--output",
                     work / "translated", "--diagnostics-format", "json"], inputs=dict(pe=hash_bytes(b"pe")), code=1)
                commands = [rows[-1]]
            record = dict(schema_version=3, producer=self.plan, fixture_id=name, config=config, args=manifest["args"],
                          binary_sha256=hash_bytes(b"pe"), compiler_exit_code=1, status="failed",
                          failure_stage="translation", compiler_diagnostic=dict(code="LIFT_UNSUPPORTED_CONTROL_FLOW"),
                          stages=dict(reference="passed", recovery="failed", translation="failed", native_build="not_run",
                                      publication="not_run", artifact="not_run", execution="not_run", comparison="not_run"),
                          commands=commands, commands_sha256=digest(commands))
            path = self.root / "startup" / config / name / "result.json"
            path.parent.mkdir(parents=True)
            diff.write_json(path, record)
            with scope(producer=self.plan, test="test_" + test, config=config):
                for binary, output in (("selected-tls-init.exe", "independent"), ("selected-tls-dtor.exe", "detach")):
                    inputs = dict(pe=hash_bytes(binary.encode()))
                    emit(rows, "startup-probe", [self.forge, "lift", work / binary, "--executable", "--output",
                          work / output, "--diagnostics-format", "json"], inputs=inputs, code=1)
                    if output == "independent":
                        emit(rows, "discovery", [self.plan["helpers"]["recovery_contract"], "--discovery-bindings",
                                                work / binary], inputs=inputs)
        self.add(test, rows)

    def names(self):
        return [entry["name"] for entry in self.report["tests"]]

    def validate(self):
        validate_negative(self.report, self.names(), self.root)


class RetainedEvidence(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.evidence = Evidence(self.tmp / "negative")

    def product(self, work, variant="baseline"):
        return work / variant / "native/bin/differential_decimal_pairs"

    def change_variant(self, work, variant="baseline", **changes):
        path = work / "result.json"
        record = diff.read_json(path)
        record["variants"][variant].update(changes)
        diff.write_json(path, record)

    def test_consistent(self):
        self.evidence.harness()
        self.evidence.validate()

    def test_invocation_executable(self):
        work = self.evidence.harness()
        before = deepcopy(self.evidence.report)
        different = write_bytes(self.product(work), b"different")
        self.change_variant(work, native_product_sha256=different)
        with self.assertRaisesRegex(ValueError, "negative invocation executable identity"):
            self.evidence.validate()
        self.assertEqual(before, self.evidence.report)

    def test_executable_bytes(self):
        work = self.evidence.harness()
        write_bytes(self.product(work), b"different")
        with self.assertRaisesRegex(ValueError, "negative retained executable identity"):
            self.evidence.validate()

    def test_variant_executable(self):
        work = self.evidence.harness()
        self.change_variant(work, native_product_sha256=hash_bytes(b"different"))
        with self.assertRaisesRegex(ValueError, "negative invocation executable identity"):
            self.evidence.validate()

    def test_executable_swap(self):
        work = self.evidence.harness()
        base, opt = (self.product(work, v) for v in VARIANTS)
        first, second = base.read_bytes(), opt.read_bytes()
        base.write_bytes(second)
        opt.write_bytes(first)
        with self.assertRaisesRegex(ValueError, "negative retained executable identity"):
            self.evidence.validate()

    def test_missing_executable(self):
        work = self.evidence.harness()
        self.product(work).unlink()
        with self.assertRaisesRegex(ValueError, "missing required negative artifact: .*differential_decimal_pairs"):
            self.evidence.validate()

    def test_false_transience(self):
        work = self.evidence.harness()
        self.product(work).unlink()
        self.change_variant(work, artifact_disposition="transient")
        with self.assertRaisesRegex(ValueError, "missing required negative artifact"):
            self.evidence.validate()

    def test_build_input(self):
        work, _ = self.evidence.changed_return()
        write_bytes(work / "baseline/changed-return.ll", b"different")
        with self.assertRaisesRegex(ValueError, "negative build input identity"):
            self.evidence.validate()

    def test_optimized_ir(self):
        work = self.evidence.harness()
        write_bytes(work / "o2/native/tests/optimized.ll", b"different")
        with self.assertRaisesRegex(ValueError, "negative compiler IR identity"):
            self.evidence.validate()

    def test_canonical_ir(self):
        work = self.evidence.harness()
        write_bytes(work / "generated/lifted.ll", b"different")
        with self.assertRaisesRegex(ValueError, "negative canonical IR identity"):
            self.evidence.validate()

    def test_build_failures(self):
        rows = History(None)
        for name, label, outcome in ((ADD, "invalid-ir", "compile_failure"),
                                     (WEIGHT, "invalid-ir", "compile_failure"),
                                     (WEIGHT, "missing-wrapper", "link_failure")):
            work = self.evidence.case(rows, "native_build_failures", name, label, (outcome,) * 2, VARIANTS)
        self.evidence.add("native_build_failures", rows)
        self.evidence.validate()
        write_bytes(self.product(work), b"unexpected")
        with self.assertRaisesRegex(ValueError, "unexpected negative executable"):
            self.evidence.validate()

    def test_timeout(self):
        rows = History(None)
        work = self.evidence.case(rows, "nonterminating_lifted_loop", "control_flow/counted_sum", "closed-loop",
                                  ("timeout", "completed"), ("baseline",))
        self.evidence.add("nonterminating_lifted_loop", rows)
        self.evidence.validate()
        self.change_variant(work, execution_outcome="harness_error")
        with self.assertRaisesRegex(ValueError, "negative execution disposition"):
            self.evidence.validate()

    def test_transient_signal(self):
        test = "continuation_faults"
        name = "functions/continuations"
        rows = History(None)
        for config in ("debug", "release"):
            work = self.evidence.case(rows, test, name, None, ("completed",) * 2, config=config)
            with scope(producer=self.evidence.plan, test="test_" + test, fixture=name, config=config):
                for variant in VARIANTS:
                    with scope(variant=variant):
                        for mode in ("3", "4"):
                            emit(rows, "execute", [self.product(work, variant), "0", mode],
                                 cwd=self.evidence.scratch / "tmp00000001", code=-signal.SIGTRAP,
                                 inputs=dict(executable=hash_bytes(variant.encode())))
        self.evidence.add(test, rows)
        self.evidence.validate()
        self.assertFalse(self.evidence.scratch.exists())

    def test_missing_result(self):
        earlier, _ = self.evidence.changed_return()
        (earlier / "result.json").unlink()
        with self.assertRaisesRegex(ValueError, "missing required negative artifact: .*add_i64/result.json"):
            self.evidence.validate()

    def test_missing_suite(self):
        work = self.evidence.harness()
        (work.parents[1] / "suite.json").unlink()
        with self.assertRaisesRegex(ValueError, "missing required negative artifact: .*suite.json"):
            self.evidence.validate()

    def test_replaced_index(self):
        work, _ = self.evidence.changed_return()
        self.evidence.validate()
        path = work.parents[1] / "suite.json"
        suite = diff.read_json(path)
        suite["selection"] = ADD
        suite["cases"][0].update(fixture_id=ADD, report=ADD + "/result.json")
        diff.write_json(path, suite)
        with self.assertRaisesRegex(ValueError, "nested negative suite"):
            self.evidence.validate()

    def test_foreign_result(self):
        work = self.evidence.harness()
        shutil.copyfile(work / "result.json", self.evidence.root / "result.json")
        with self.assertRaisesRegex(ValueError, "negative result.json inventory: .*unexpected"):
            self.evidence.validate()

    def test_nested_history(self):
        work, other = self.evidence.changed_return()
        shutil.copyfile(other / "result.json", work / "result.json")
        with self.assertRaisesRegex(ValueError, "nested history"):
            self.evidence.validate()

    def test_nested_history_digest(self):
        work = self.evidence.harness()
        path = work / "result.json"
        record = diff.read_json(path)
        record["commands"][0]["invocation"]["ordinal"] = False
        diff.write_json(path, record)
        with self.assertRaisesRegex(ValueError, "nested history"):
            self.evidence.validate()

    def test_stale_non_launch(self):
        negative_non_launch(self.evidence.root, self.evidence.plan)
        self.evidence.add("stale_reference", [])
        self.evidence.validate()
        path = self.evidence.root / "stale-pe/debug" / ADD / "result.json"
        result = diff.read_json(path)
        diff.write_json(path, dict(result, status="passed"))
        with self.assertRaisesRegex(ValueError, "negative non-launch"):
            self.evidence.validate()

    def test_startup_result(self):
        self.evidence.startup()
        self.evidence.validate()
        path = self.evidence.root / "startup/release/startup/argc/result.json"
        path.unlink()
        with self.assertRaisesRegex(ValueError, "missing required negative artifact: .*startup/argc/result.json"):
            self.evidence.validate()

    def test_startup_result_identity(self):
        self.evidence.startup()
        path = self.evidence.root / "startup/release/startup/argc/result.json"
        record = diff.read_json(path)
        diff.write_json(path, dict(record, schema_version=2))
        with self.assertRaisesRegex(ValueError, "startup generation or producer"):
            self.evidence.validate()

    def test_publication(self):
        work, _ = self.evidence.changed_return()
        self.evidence.startup()
        negative_non_launch(self.evidence.root, self.evidence.plan)
        self.evidence.add("stale_reference", [])
        diff.write_json(self.evidence.root / "suite.json", self.evidence.report)
        root = self.evidence.root
        names = self.evidence.names()
        with patch("test_native_differential.mandatory_tests", return_value=names):
            publication(root, RUN_ID, "negative")

        # Materialize the action's current archive layout in a different directory.
        prefix = "${{ steps.layout.outputs.path }}/"
        patterns = [line.strip().removeprefix(prefix) for line in ACTION.read_text().splitlines()
                    if line.strip().startswith(prefix)]
        target = root.parent / "download"
        for path in {file for pattern in patterns for file in root.glob(pattern) if file.is_file()}:
            dest = target / path.relative_to(root)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
        owner = coverage.StageEvidence(run_id=RUN_ID, native_tools=TOOLS, fixture_artifact_id="10", artifact_id="11")
        with patch.object(coverage, "mandatory_tests", return_value=names):
            coverage.inspect_negative(target, RUN_ID, owner)
            selection = dict(negative_output=target, producers={"negative": owner}, configs=())
            aggregate = coverage.aggregate(RUN_ID, "a" * 40, {}, **selection)
            self.assertEqual(aggregate["errors"], [])
            self.assertEqual(aggregate["negative_tests"], self.evidence.report)
            missing = (work / "baseline/changed-return.ll").relative_to(root)
            (target / missing).unlink()
            with self.assertRaisesRegex(ValueError, "missing required negative artifact: .*changed-return.ll"):
                coverage.inspect_negative(target, RUN_ID, owner)
            aggregate = coverage.aggregate(RUN_ID, "a" * 40, {}, **selection)
            self.assertEqual(aggregate["gate"], "failed")
            self.assertRegex(aggregate["errors"][0], "negative tests: .*missing required negative artifact")

    def test_publication_refuses_unsettled(self):
        work = self.evidence.harness()
        report = self.evidence.report
        root = self.evidence.root
        diff.write_json(root / "suite.json", report)
        marker = work / ".ctest-unsettled"
        marker.touch()
        with patch("test_native_differential.mandatory_tests", return_value=self.evidence.names()):
            with self.assertRaisesRegex(ValueError, "Managed or unsettled build"):
                publication(root, RUN_ID, "negative")
            marker.unlink()
            test = report["tests"][0]
            command = test["commands"][-1]
            receipt = deepcopy(command["cleanup"]["retirement"])
            receipt["events"][-2][2] = "occupied"
            command["cleanup"] = summarize(receipt)
            test["commands_sha256"] = digest(test["commands"])
            diff.write_json(root / "suite.json", report)
            with self.assertRaisesRegex(ValueError, "unsettled command"):
                publication(root, RUN_ID, "negative")


if __name__ == "__main__":
    unittest.main()
