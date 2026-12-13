"""Exercise the CI gate with real publication formats and controlled executions."""
import contextlib
import copy
import io
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from retirement_fixture import portable_membership as setUpModule
from unittest.mock import patch
from xml.etree import ElementTree

import compare_hosts
import coverage_report as coverage
import differential as diff
import native_oracles
from process_evidence_fixtures import add_stream, configured
from lift_inventory import PREFIX, inventory as lift_inventory
from evidence import native_tools
from test_differential import ArtifactSetup, receipt
from retirement import command_digest
from test_native_differential import mandatory_tests, run_mandatory


class CoverageTests(ArtifactSetup):
    def setUp(self):
        super().setUp()
        self.revision = "a" * 40
        self.run_id = "42-1-" + self.revision
        self.fixture_artifact = "300"
        self.artifacts = {"debug": "301", "release": "302", "negative": "303"}
        self.forge.chmod(0o755)
        helpers = self.forge.parent / "tests"
        helpers.mkdir()
        for name in ("recovery_contract", "lift_contract"):
            helper = helpers / name
            helper.write_text(name)
            helper.chmod(0o755)
        self.prepare_exports("release")
        self.output = self.root / "out"
        self.negative = self.root / "negative"
        self.negative.mkdir()
        self.quality = self.root / "quality"
        self.style_base = "b" * 40
        self.quality_plan = {}
        for name, system in coverage.QUALITY_PLATFORMS.items():
            units = {f"{name}.cpp"}
            self.quality_plan[name] = {"phases": {"whole": units, "changed": set()}, "variants": {}}
            folder = self.quality / name
            folder.mkdir(parents=True)
            diff.write_json(folder / "analysis.json", dict(
                complete=True, scope="owned", base=self.style_base, platform=system,
                run_id=self.run_id, revision=self.revision, commands=dict.fromkeys(units, 1), variants={},
                phases={"whole": {unit: {"exit": 0} for unit in units}, "changed": {}}))
        self.negative_suite = self.negative / "suite.json"
        diff.write_json(self.negative_suite, dict(schema_version=2, stage="negative_tests", status="passed",
                        run_id=self.run_id, fixture_artifact_id=self.fixture_artifact,
                        native_tools=native_tools(self.forge),
                        tests=[dict(name=name, status="passed", commands=[dict(command="lift", cleanup=receipt())],
                                    commands_sha256=command_digest([dict(command="lift", cleanup=receipt())])) for name in mandatory_tests()]))
        self.baseline = self.suite / "coverage-baseline.json"
        self.required = [dict(id=self.case["fixture_id"], config=c, target=diff.TARGET) for c in diff.CONFIGS]
        diff.write_json(self.baseline, dict(schema_version=1, required_cases=self.required))
        self.host = dict(label="macos-26", architecture="arm64", system="Darwin", os="26.7.2",
                         xcode="Xcode 26.6\nBuild version 17F113", sdk="26.5", toolchain="baseline",
                         profile="macos-arm64-appleclang", compiler="Apple clang version 21.0.0 (clang-2100.1.1.101)",
                         profile_sha256=hashlib.sha256(
                             (Path(__file__).resolve().parents[2] / "conan/profiles/macos-arm64-appleclang").read_bytes()).hexdigest(),
                         os_build="25G332", sdk_build="25F70", linker=json.dumps(dict(version="1267", architectures=["arm64"])), image="macos26", image_version="1",
                         deployment_target="generator-default", cmake="4")
        for role in ("dev", "sanitize", "presets"):
            folder = self.quality / ("macos" if role == "presets" else role)
            folder.mkdir(exist_ok=True)
            self.write_producer(role)
        # The aggregate fixture supplies synthetic JUnit and products. Raw
        # artifact replay is exercised separately through the actual owners.
        self.enterContext(patch.object(coverage.host_evidence, "process_artifacts"))
        for config in diff.CONFIGS:
            self.assertEqual(self.run_config(config), 0)

    def write_producer(self, role, run_id=None, tools=None):
        folder = self.quality / ("macos" if role == "presets" else role)
        digests = tools or native_tools(self.forge)
        if role == "presets":
            digests = dict.fromkeys(coverage.host_evidence.PRESET_PRODUCTS, digests["forge"])
        fields = {}
        if role != "presets":
            names = native_oracles.NATIVE_TESTS
            diff.write_json(folder / "inventory.json", {"tests": [configured(n, role) for n in names]})
            suite = ElementTree.Element("testsuite")
            for name in names:
                case = ElementTree.SubElement(suite, "testcase", name=name, status="run")
                add_stream(case, role, run_id or self.run_id)
                if name in coverage.host_evidence.BEHAVIOR_TESTS:
                    ElementTree.SubElement(case, "system-out").text = "complete output"
            ElementTree.ElementTree(suite).write(folder / "required-tests.xml")
            diff.write_json(folder / "memory-events.json", {"synthetic": True})
            fields["process_evidence"] = {name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
                                          for name in ("inventory.json", "required-tests.xml", "memory-events.json")}
        diff.write_json(folder / "producer.json", dict(host=self.host, role=role, run_id=run_id or self.run_id, **fields,
            revision=self.revision, llvm="503de30ef90311e0b143623801b19af2250adac6d69faed65ad0051170202e3b",
            build_tools=dict(python="3.12.16", conan="2.34.0", unicorn="2.1.4", ninja="1.11.1.4"),
            archives=dict.fromkeys(("libforge_runtime.a", "libforge_startup.a"), "a" * 64),
            llvm_version="23.1.5", products={k: dict(arch="arm64", minos="26.0", sdk="26.5", sha256=v)
                                             for k, v in digests.items()}, lint="success",
            stages=dict.fromkeys(coverage.JOB_STAGES["macos-presets"], "success")))

    def run_config(self, config, *, build=None, execute=None, lift=None, failure=None, run_id=None):
        with contextlib.ExitStack() as stack:
            for ctx in (patch.dict(os.environ, FORGE_TEST_RUN_ID=run_id or self.run_id,
                                   FORGE_DIFF_INPUT_ARTIFACT=self.fixture_artifact,
                                   FORGE_DIFF_TESTED_TOOLS=json.dumps(native_tools(self.forge))),
                        patch.object(diff, "analyze", return_value=self.selected),
                        patch.object(diff, "lift", lift or self.lift_fixture),
                        patch.object(diff.native, "build", build or self.build_fixture),
                        patch.object(diff.native, "execute", execute or self.execute_fixture),
                        patch.object(diff.platform, "system", return_value="Darwin"),
                        patch.object(diff.platform, "machine", return_value="arm64"),
                        contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
                stack.enter_context(ctx)
            if failure:
                stack.enter_context(failure)
            return diff.run(config, binaries=self.binaries, references=self.references,
                            output=self.output, forge=self.forge, suite=self.suite, record_tools=True)

    def report(self, jobs=None, **kwargs):
        return coverage.aggregate(self.run_id, self.revision, jobs or dict.fromkeys(coverage.JOB_STAGES, "success"),
                                  suite_root=self.suite, binaries=self.binaries, references=self.references,
                                  output=self.output, negative_output=self.negative, **kwargs)

    def needs(self):
        needs = {job: {"result": "success", "outputs": {"stages": json.dumps(dict.fromkeys(stages, "success"))}}
                 for job, stages in coverage.JOB_STAGES.items()}
        for stage, job in coverage.DIFFERENTIAL_PRODUCERS.items():
            needs[job]["outputs"].update(native_tools=json.dumps(native_tools(self.forge)),
                                         evidence_run_id=self.run_id,
                                         **{f"{stage}_outcome": "success", f"{stage}_artifact_id": self.artifacts[stage]})
        needs["windows-fixtures"]["outputs"]["fixture_artifact_id"] = self.fixture_artifact
        needs["macos-dev"]["outputs"]["capture_requested"] = "false"
        needs["macos-dev"]["outputs"]["query_requested"] = "false"
        for job in ("macos-dev", "windows-executable-reference"):
            needs[job]["outputs"]["executable_inputs_sha256"] = "f" * 64
        needs["runners"] = {"result": "success", "outputs": dict.fromkeys(coverage.PRODUCTION, "macos-26")}
        needs["macos-dev"]["outputs"]["native_artifact_id"] = "306"
        needs["macos-sanitize"]["outputs"]["native_artifact_id"] = "307"
        needs["macos-presets"]["outputs"].update(analysis_artifact_id="304", evidence_run_id=self.run_id,
                                                lint_outcome="success")
        needs["quality-linux"]["outputs"]["evidence_run_id"] = self.run_id
        needs["quality-linux"]["outputs"].update(stages='{"formatting":"success","lint":"success"}',
                                                  analysis_artifact_id="305")
        return needs

    def hosted(self, needs, current_run=None, *, use_host_plan=False):
        return coverage.hosted_report(json.dumps(needs), current_run or self.run_id, self.revision,
                                      quality_root=self.quality,
                                      quality_plan=None if use_host_plan else (self.style_base, self.quality_plan),
                                      suite_root=self.suite, binaries=self.binaries,
                                      references=self.references, output=self.output, negative_output=self.negative)

    def test_actual_matrix(self):
        report = self.report()
        self.assertEqual(report["gate"], "passed", report)
        for summary in report["configurations"].values():
            self.assertEqual(summary["references_validated"], 2)
            self.assertEqual(summary["counts"], dict(passed=1, failed=0, error=0, blocked=0, reference_only=1))
            self.assertEqual(summary["passing_by_scope"], dict(function=1, application=0))
        for outcome in ("skipped", "failure", "cancelled"):
            self.assertEqual(self.report({"macos": outcome})["gate"], "failed")

    def test_required_jobs_fail_closed(self):
        valid = self.needs()
        self.assertEqual(self.hosted(valid)["gate"], "passed")
        for job in coverage.JOB_STAGES:
            for outcome in ("skipped", "failure", "cancelled", "missing"):
                with self.subTest(job=job, outcome=outcome):
                    needs = copy.deepcopy(valid)
                    if outcome == "missing":
                        del needs[job]
                    else:
                        needs[job]["result"] = outcome
                    report = self.hosted(needs)
                    self.assertEqual(report["gate"], "failed")
                    self.assertIn(f"{job}: {outcome}", report["errors"])

    def test_critical_section_windows_mismatch_with_successful_wine_capture(self):
        needs = self.needs()
        needs["critical-section-windows"] = {"result": "failure", "outputs": {"stages": '{"oracle":"failure"}'}}
        report = self.hosted(needs)
        self.assertEqual(report["gate"], "failed")
        self.assertIn("critical-section-windows: failure", report["errors"])
        self.assertEqual(report["job_stages"]["critical-section-windows"]["oracle"], "failure")
        self.assertEqual(report["job_stages"]["critical-section-wine"]["oracle"], "success")

    def test_windows_capture_required_when_requested(self):
        needs = self.needs()
        job = "legacy-windows-capture"
        needs[job] = {"result": "skipped", "outputs": {}}
        self.assertEqual(self.hosted(needs)["gate"], "passed")
        needs["macos-dev"]["outputs"]["capture_requested"] = "true"
        needs["wine-query-capture"] = {"result": "success", "outputs": {"stages": '{"query": "success"}'}}
        needs["macos-dev"]["outputs"]["query_requested"] = "true"
        del needs[job]
        self.assertEqual(self.hosted(needs)["gate"], "failed")
        complete = dict.fromkeys(("termination", "abort", "query", "sdk"), "success")
        for outcome in ("skipped", "failure", "cancelled", "success"):
            with self.subTest(outcome=outcome):
                needs[job] = {"result": outcome, "outputs": {"stages": json.dumps(complete)}}
                self.assertEqual(self.hosted(needs)["gate"], "passed" if outcome == "success" else "failed")

        needs[job] = {"result": "success", "outputs": {}}
        self.assertEqual(self.hosted(needs)["gate"], "failed")
        for observer in complete:
            for outcome in (None, "skipped", "failure", "cancelled"):
                with self.subTest(observer=observer, outcome=outcome):
                    stages = complete.copy()
                    if outcome is None:
                        del stages[observer]
                    else:
                        stages[observer] = outcome
                    needs[job]["outputs"]["stages"] = json.dumps(stages)
                    report = self.hosted(needs)
                    self.assertEqual(report["gate"], "failed")
                    self.assertIn(f"{job}: {observer}={outcome or 'not_run'}", report["errors"])

    def test_requested_query_requires_independent_wine_capture(self):
        needs = self.needs()
        # An unrelated compatibility observer can be skipped when only query was selected.
        needs["macos-dev"]["outputs"]["query_requested"] = "true"
        windows = dict(query="success", sdk="success", termination="skipped", abort="skipped")
        needs["legacy-windows-capture"] = {"result": "success", "outputs": {"stages": json.dumps(windows)}}
        for job, observer in (("skipped", None), ("failure", "failure"), ("success", "skipped"),
                              ("success", None), ("success", "success")):
            with self.subTest(job=job, observer=observer):
                stages = {"query": observer} if observer else {}
                needs["wine-query-capture"] = {"result": job, "outputs": {"stages": json.dumps(stages)}}
                self.assertEqual(self.hosted(needs)["gate"], "passed" if observer == "success" else "failed")

    def test_windows_capture_requires_an_explicit_decision(self):
        needs = self.needs()
        outputs = needs["macos-dev"]["outputs"]
        for decision in ("capture_requested", "query_requested"):
            del outputs[decision]
            self.assertEqual(self.hosted(needs)["gate"], "failed")
            outputs[decision] = "invalid"
            self.assertEqual(self.hosted(needs)["gate"], "failed")
            outputs[decision] = "false"

    def test_green_jobs_require_complete_stage_outputs(self):
        valid = self.needs()
        for job, required in coverage.JOB_STAGES.items():
            for stage in required:
                with self.subTest(job=job, stage=stage):
                    needs = copy.deepcopy(valid)
                    stages = json.loads(needs[job]["outputs"]["stages"])
                    del stages[stage]
                    needs[job]["outputs"]["stages"] = json.dumps(stages)
                    report = self.hosted(needs)
                    self.assertEqual(report["gate"], "failed")
                    self.assertEqual(report["job_stages"][job][stage], "not_run")
        for outputs in (None, [], {}, {"stages": "invalid"}, {"stages": "[]"},
                        {"stages": '{"release":"skipped","release":"success"}'}):
            with self.subTest(outputs=outputs):
                needs = copy.deepcopy(valid)
                needs["macos-presets"]["outputs"] = outputs
                self.assertEqual(self.hosted(needs)["gate"], "failed")

    def test_reference_stage_failures_fail_even_when_the_job_reports_success(self):
        # A timed-out or unattributed reference capture fails its stage; retained
        # lifecycle evidence never turns that stage, or the gate, into success.
        valid = self.needs()
        reference_jobs = [job for job in coverage.JOB_STAGES if "windows" in job or "wine" in job]
        self.assertGreaterEqual(len(reference_jobs), 8)
        for job in reference_jobs:
            for stage in coverage.JOB_STAGES[job]:
                for outcome in ("failure", "cancelled", "skipped"):
                    with self.subTest(job=job, stage=stage, outcome=outcome):
                        needs = copy.deepcopy(valid)
                        stages = json.loads(needs[job]["outputs"]["stages"])
                        stages[stage] = outcome
                        needs[job]["outputs"]["stages"] = json.dumps(stages)
                        report = self.hosted(needs)
                        self.assertEqual(report["gate"], "failed")
                        self.assertIn(f"{job}: {stage}={outcome}", report["errors"])

    def test_quality_uses_analysis_producer_image(self):
        self.host["image_version"] = "20261130.0538.1"
        self.write_producer("presets")
        needs = self.needs()
        units = [Path(f"unit{i}.cpp") for i in range(101)]
        portable = set(units[:6])
        for image in (coverage.LINUX_ANALYSIS_IMAGE, "new-image", None):
            with self.subTest(image=image):
                qualified = image == coverage.LINUX_ANALYSIS_IMAGE
                needs["runners"]["outputs"]["linux_image"] = "different" if qualified else coverage.LINUX_ANALYSIS_IMAGE
                if image is None:
                    del needs["quality-linux"]["outputs"]["linux_image"]
                else:
                    needs["quality-linux"]["outputs"]["linux_image"] = image
                self.assertEqual(coverage.qualified_analysis_pair(self.host, image), qualified)
                inventories = {"macos": set(units) - portable if qualified else set(units),
                               "linux": portable if qualified else set()}
                for name, inventory in inventories.items():
                    path = self.quality / name / "analysis.json"
                    record = diff.read_json(path)
                    record["commands"] = {str(unit): 1 for unit in inventory}
                    record["phases"]["whole"] = {str(unit): {"exit": 0} for unit in inventory}
                    diff.write_json(path, record)
                needs["quality-linux"]["outputs"]["stages"] = json.dumps(
                    dict(formatting="success", lint="success" if qualified else "skipped"))
                with patch.object(coverage, "comparison_base", return_value=self.style_base), \
                        patch.object(coverage, "changed_sources", return_value={}), \
                        patch.object(coverage, "first_party_units", return_value=set(units)), \
                        patch.object(coverage, "ownership", return_value=dict.fromkeys(units, "unqualified")), \
                        patch.object(coverage, "qualified_portable", return_value=portable), \
                        patch("lint_scope.needs_full_macos", return_value=False):
                    report = self.hosted(needs, use_host_plan=True)
                self.assertEqual(report["gate"], "passed", report["errors"])

    def test_quality_requires_correct_and_complete_analysis_evidence(self):
        valid = self.needs()
        self.assertEqual(self.hosted(valid)["gate"], "passed")
        for name in coverage.QUALITY_PLATFORMS:
            with self.subTest(platform=name):
                job = "macos-presets" if name == "macos" else "quality-linux"
                needs = copy.deepcopy(valid)
                del needs[job]
                self.assertEqual(self.hosted(needs)["gate"], "failed")
                needs = copy.deepcopy(valid)
                needs[job]["outputs"]["stages"] = '{"formatting":"success","lint":"skipped"}'
                self.assertEqual(self.hosted(needs)["gate"], "failed")
                needs = copy.deepcopy(valid)
                needs[job]["outputs"]["analysis_artifact_id"] = self.fixture_artifact
                self.assertEqual(self.hosted(needs)["gate"], "failed")
                path = self.quality / name / "analysis.json"
                report = diff.read_json(path)
                path.unlink()
                self.assertEqual(self.hosted(valid)["gate"], "failed")
                for updates in (dict(complete=False), dict(platform="unexpected"), dict(base="old"),
                                dict(run_id="999-1-" + self.revision), dict(commands={}),
                                dict(phases={"whole": {}, "changed": {}}),
                                dict(phases={"whole": {f"{name}.cpp": {"exit": 1}}, "changed": {}})):
                    diff.write_json(path, dict(report, **updates))
                    self.assertEqual(self.hosted(valid)["gate"], "failed")
                diff.write_json(path, report)

    def test_quality_requires_each_compile_variant(self):
        path = self.quality / "macos/analysis.json"
        report = diff.read_json(path)
        unit = "macos.cpp"
        targets = {"decimal_pairs": [], "calculate_pairs": ["FORGE_CALCULATE_PAIRS"]}
        self.quality_plan["macos"]["variants"] = {unit: targets}
        report.update(commands={unit: 2}, variants={unit: targets})
        diff.write_json(path, report)
        self.assertEqual(self.hosted(self.needs())["gate"], "passed")
        for count, observed in ((1, {"decimal_pairs": []}), (2, {"decimal_pairs": []}),
                                (2, dict(targets, calculate_pairs=[])), (3, targets)):
            with self.subTest(count=count, observed=observed):
                diff.write_json(path, dict(report, commands={unit: count}, variants={unit: observed}))
                self.assertEqual(self.hosted(self.needs())["gate"], "failed")

    def test_wine_requires_the_native_tested_pe_inputs(self):
        valid = self.needs()
        self.assertEqual(self.hosted(valid)["executable_inputs_sha256"], "f" * 64)
        for job in ("macos-dev", "windows-executable-reference"):
            for value in (None, "invalid", "0" * 64):
                with self.subTest(job=job, value=value):
                    needs = copy.deepcopy(valid)
                    if value is None:
                        del needs[job]["outputs"]["executable_inputs_sha256"]
                    else:
                        needs[job]["outputs"]["executable_inputs_sha256"] = value
                    report = self.hosted(needs)
                    self.assertEqual(report["gate"], "failed")
                    self.assertNotIn("executable_inputs_sha256", report)
                    self.assertTrue(any("standalone PE input checksums" in error for error in report["errors"]))

    def test_compatibility_keeps_independent_roles_and_checks_cmake(self):
        hosts = ["macos-15", "macos-26"]
        full = ["dev", "sanitize", "presets"]
        receipts = {host: dict(host=dict(self.host, cmake="cmake version 4.5.1\n" + host), products={})
                    for host in hosts}
        for roles, fixture, job, verified, mismatch in (
                (full, "success", "success", full, False),
                (full, "failure", "success", ["presets"], False),
                (["dev"], "failure", "skipped", [], False),
                (["presets"], "skipped", "success", ["presets"], False),
                (["presets"], "skipped", "success", ["presets"], True)):
            with self.subTest(roles=roles, fixture=fixture, mismatch=mismatch):
                if mismatch:
                    receipts["macos-26"]["host"]["cmake"] = "cmake version 3.27.9"
                env = dict(FORGE_TEST_RUN_ID=self.run_id, HOSTS=json.dumps(hosts), ROLES=json.dumps(roles),
                           FIXTURE_RESULT=fixture, FIXTURE_ID=self.fixture_artifact, JOB_RESULT=job)
                with patch.dict(os.environ, env), patch.object(diff, "BUILD", self.root), \
                        patch.object(compare_hosts, "check", side_effect=lambda host, *args: receipts[host]) as check, \
                        contextlib.redirect_stdout(io.StringIO()):
                    failed = compare_hosts.main()
                self.assertEqual(failed, fixture == "failure" or mismatch)
                self.assertEqual([call.args[:2] for call in check.call_args_list],
                                 [(host, role) for host in hosts for role in verified])
                report = diff.read_json(self.root / "compatibility-report.json")
                for host in hosts:
                    self.assertEqual(set(report["hosts"][host]), set(verified))
                    for role in set(roles) - set(verified):
                        self.assertIn(f"{host}/{role}: blocked by fixture publication ({fixture})", report["errors"])
                if mismatch:
                    self.assertIn("presets: CMake mismatch: macos-15 uses cmake version 4.5.1, "
                                  "macos-26 uses cmake version 3.27.9", report["errors"])

    def test_qualification_selects_actual_attempt_and_inspects_published_macho(self):
        for name in ("macos-15-native-timings-dev-a1", "macos-15-native-timings-dev-a3",
                     "macos-26-native-timings-dev-a2"):
            (self.root / name).mkdir()
        attempt, _ = compare_hosts.producer_artifact(self.root, "macos-15", "native-timings-dev", 2)
        self.assertEqual(attempt, 1)
        exe = self.root / "translated"
        header = struct.pack("<8I", 0xfeedfacf, 0x0100000c, 0, 2, 1, 24, 0, 0)
        def binary(minos, sdk):
            return header + struct.pack("<6I", 0x32, 24, 1, minos, sdk, 0)
        exe.write_bytes(binary(15 << 16, 26 << 16 | 2 << 8))
        self.assertEqual(compare_hosts.executable_contract(exe)[2], 15 << 16)
        for invalid in (binary(26 << 16, 26 << 16 | 2 << 8), binary(15 << 16, 25 << 16), header):
            exe.write_bytes(invalid)
            with self.assertRaises((ValueError, struct.error)):
                compare_hosts.executable_contract(exe)

    def test_rehashed_incomplete_process_cannot_publish_aggregate_success(self):
        needs = self.needs()
        folder = self.quality / "dev"
        path = folder / "producer.json"
        producer = diff.read_json(path)
        junit = folder / "required-tests.xml"
        original = junit.read_bytes()
        for group in ("guest_process", "guest_process_managed"):
            for defect in ("missing", "failure", "interrupted", "extra"):
                with self.subTest(group=group, defect=defect):
                    suite = ElementTree.fromstring(original)
                    case = suite.find(f"testcase[@name='{group}']")
                    stream = case.find("system-out")
                    if defect == "missing":
                        suite.remove(case)
                    elif defect == "failure":
                        ElementTree.SubElement(case, "failure")
                    elif defect == "interrupted":
                        stream.text = stream.text[:-8]
                    else:
                        stream.text += stream.text.splitlines(keepends=True)[1]
                    ElementTree.ElementTree(suite).write(junit)
                    producer["process_evidence"][junit.name] = hashlib.sha256(junit.read_bytes()).hexdigest()
                    diff.write_json(path, producer)
                    self.assertEqual(self.hosted(needs)["gate"], "failed")

    def test_incomplete_lift_cannot_publish_aggregate_success(self):
        needs = self.needs()
        folder = self.quality / "sanitize"
        junit = folder / "required-tests.xml"
        original = junit.read_bytes()
        for defect in ("group", "case", "duplicate", "selection", "subtest", "oracle", "completion"):
            with self.subTest(defect=defect):
                suite = ElementTree.fromstring(original)
                group = suite.find("testcase[@name='lift_writable_code']")
                stream = group.find("system-out")
                rows = [json.loads(line[len(PREFIX):]) for line in stream.text.splitlines()]
                if defect == "group":
                    suite.remove(group)
                elif defect == "case":
                    del rows[1]
                elif defect == "duplicate":
                    rows[1] = rows[2]
                elif defect == "selection":
                    rows[0][1] = "lift_general"
                elif defect == "subtest":
                    rows[1][2].pop()
                elif defect == "oracle":
                    rows[-2][3]["validate_writable_target_failure"] -= 1
                else:
                    rows.pop()
                stream.text = "\n".join(PREFIX + json.dumps(row) for row in rows)
                ElementTree.ElementTree(suite).write(junit)
                self.assertEqual(self.hosted(needs)["gate"], "failed")
        junit.write_bytes(original)
        path = folder / "inventory.json"
        data = diff.read_json(path)
        group = next(test for test in data["tests"] if test["name"] == "lift_cyclic_state")
        group["properties"] = [p for p in group["properties"] if p["name"] != "FIXTURES_REQUIRED"]
        diff.write_json(path, data)
        self.assertEqual(self.hosted(needs)["gate"], "failed")

    def test_native_producer_identity_and_inventory(self):
        valid = self.needs()
        path = self.quality / "dev/producer.json"
        producer = diff.read_json(path)
        for change in (dict(compiler="Apple clang version 21.wrong-build"), dict(linker="{}"),
                       dict(sdk_build="another SDK"), dict(deployment_target="90.0"), dict(architecture="x86_64")):
            with self.subTest(change=change):
                diff.write_json(path, dict(producer, host=dict(self.host, **change)))
                self.assertEqual(self.hosted(valid)["gate"], "failed")
        diff.write_json(path, producer)
        for field, value in (("archives", {}), ("build_tools", {"python": "3.13.2"}), ("llvm", "0" * 64)):
            diff.write_json(path, dict(producer, **{field: value}))
            self.assertEqual(self.hosted(valid)["gate"], "failed")
        diff.write_json(path, producer)
        junit = self.quality / "dev/required-tests.xml"
        suite = ElementTree.parse(junit)
        stream = suite.find(".//testcase[@name='differential']/system-out")
        for invalid in ("", "[This part of the test output was removed since it exceeds the threshold of 1024 bytes.]"):
            stream.text = invalid
            suite.write(junit)
            self.assertEqual(self.hosted(valid)["gate"], "failed")
        stream.text = "complete output"
        suite.write(junit)
        self.assertEqual(self.hosted(valid)["gate"], "passed")
        guest = suite.find(".//testcase[@name='guest_process']")
        for element in ("system-out", "system-err"):
            with self.subTest(truncated_guest_stream=element):
                diagnostic = ElementTree.SubElement(guest, element)
                diagnostic.text = "[This part of the test output was removed since it exceeds the threshold of 1024 bytes.]"
                suite.write(junit)
                rejected = self.hosted(valid)
                self.assertEqual(rejected["gate"], "failed")
                self.assertIn(f"macos-dev: guest_process: truncated CTest {element}", rejected["errors"])
                guest.remove(diagnostic)
        suite.getroot().remove(suite.find(".//testcase[@name='cli']"))
        suite.write(junit)
        self.assertEqual(self.hosted(valid)["gate"], "failed")
        manifest = self.quality / "dev/inventory.json"
        diff.write_json(manifest, {"tests": [t for t in diff.read_json(manifest)["tests"] if t["name"] != "cli"]})
        self.assertEqual(self.hosted(valid)["gate"], "failed")

    def test_reservation_oracle_must_execute_successfully(self):
        # MEM.2b.1 qualifies sparse reservations in runtime_reservation. A configured target is not
        # evidence: the gate requires one successful execution in each tested native build.
        valid = self.needs()
        name = "runtime_reservation"

        # Each tested build reports one successful execution, whatever the oracle list says, so
        # an unregistered oracle shows up as an accepted omission below.
        for role in ("dev", "sanitize"):
            junit = self.quality / role / "required-tests.xml"
            manifest = self.quality / role / "inventory.json"
            suite = ElementTree.parse(junit)
            tests = diff.read_json(manifest)["tests"]
            if {"name": name} not in tests:
                ElementTree.SubElement(suite.getroot(), "testcase", name=name, status="run")
                suite.write(junit)
                diff.write_json(manifest, {"tests": [*tests, {"name": name}]})

        report = self.hosted(valid)
        self.assertEqual(report["gate"], "passed", report["errors"])

        def omit(suite, tests):
            suite.getroot().remove(suite.find(f".//testcase[@name='{name}']"))
            tests.remove({"name": name})

        def skip(suite, tests):
            case = suite.find(f".//testcase[@name='{name}']")
            case.set("status", "notrun")
            ElementTree.SubElement(case, "skipped")

        def child(tag):
            return lambda suite, tests: ElementTree.SubElement(
                suite.find(f".//testcase[@name='{name}']"), tag)

        def duplicate(suite, tests):
            ElementTree.SubElement(suite.getroot(), "testcase", name=name, status="run")
            tests.append({"name": name})

        for role in ("dev", "sanitize"):
            junit = self.quality / role / "required-tests.xml"
            manifest = self.quality / role / "inventory.json"
            original_junit, original_manifest = junit.read_bytes(), manifest.read_bytes()
            for label, mutate in (("omitted", omit), ("skipped", skip), ("failed", child("failure")),
                                  ("error", child("error")), ("duplicate", duplicate)):
                with self.subTest(role=role, evidence=label):
                    suite = ElementTree.parse(junit)
                    tests = diff.read_json(manifest)["tests"]
                    mutate(suite, tests)
                    suite.write(junit)
                    diff.write_json(manifest, {"tests": tests})
                    try:
                        self.assertEqual(self.hosted(valid)["gate"], "failed")
                    finally:
                        junit.write_bytes(original_junit)
                        manifest.write_bytes(original_manifest)
                    self.assertEqual(self.hosted(valid)["gate"], "passed")

    def test_combined_job_requires_both_outcomes_from_its_producing_attempt(self):
        valid = self.needs()
        for outcome in ("skipped", "failure", ""):
            needs = copy.deepcopy(valid)
            needs["macos-presets"]["outputs"]["lint_outcome"] = outcome
            self.assertEqual(self.hosted(needs)["gate"], "failed")
        current = "42-2-" + self.revision
        valid["macos-presets"]["outputs"]["evidence_run_id"] = current
        self.write_producer("presets", current)
        self.assertEqual(self.hosted(valid, current)["gate"], "failed")
        report = self.quality / "macos/analysis.json"
        diff.write_json(report, dict(diff.read_json(report), run_id=current))
        self.assertEqual(self.hosted(valid, current)["gate"], "passed")
        valid["runners"]["outputs"]["presets"] = "macos-unknown"
        self.assertEqual(self.hosted(valid, current)["gate"], "failed")

    def test_both_tested_binaries_are_required(self):
        for config, job in (("debug", "macos-sanitize"), ("release", "macos-dev")):
            for value in (None, "invalid", "0" * 64):
                with self.subTest(config=config, value=value):
                    needs = self.needs()
                    key = "native_tools"
                    if value is None:
                        del needs[job]["outputs"][key]
                    elif value == "invalid":
                        needs[job]["outputs"][key] = value
                    else:
                        needs[job]["outputs"][key] = json.dumps(dict(native_tools(self.forge), forge=value))
                    report = self.hosted(needs)
                    self.assertEqual(report["gate"], "failed")
                    self.assertEqual(report["configurations"][config]["counts"]["error"], 1)
                    row = next(r for r in report["cases"] if r["status"] == "error")
                    self.assertIn("Forge executable differs", row["reason"])

        needs = self.needs()
        self.forge.write_bytes(b"sanitized Forge")
        self.assertEqual(self.run_config("debug"), 0)
        needs["macos-sanitize"]["outputs"]["native_tools"] = json.dumps(native_tools(self.forge))
        self.write_producer("sanitize")
        self.assertEqual(self.hosted(needs)["gate"], "passed")
        dev = needs["macos-dev"]["outputs"]
        sanitize = needs["macos-sanitize"]["outputs"]
        dev["native_tools"], sanitize["native_tools"] = sanitize["native_tools"], dev["native_tools"]
        report = self.hosted(needs)
        self.assertEqual(report["gate"], "failed")
        for config in diff.CONFIGS:
            self.assertEqual(report["configurations"][config]["counts"]["error"], 1)

    def test_partial_rerun_requires_the_differential_jobs_actual_evidence(self):
        valid = self.needs()
        current = "42-2-" + self.revision
        self.assertEqual(self.hosted(valid, current)["gate"], "passed")
        for run_id in (None, "previous", "41-1-" + self.revision, "42-0-" + self.revision,
                       "42-3-" + self.revision, "42-1-" + "b" * 40, current):
            with self.subTest(run_id=run_id):
                needs = copy.deepcopy(valid)
                if run_id is None:
                    del needs["macos-sanitize"]["outputs"]["evidence_run_id"]
                else:
                    needs["macos-sanitize"]["outputs"]["evidence_run_id"] = run_id
                report = self.hosted(needs, current)
                self.assertEqual(report["gate"], "failed")
                self.assertTrue(any("evidence run ID" in error or "fresh, full differential suite" in error
                                    for error in report["errors"]))
        self.assertEqual(self.hosted(valid, "42-2-" + "b" * 40)["gate"], "failed")
        self.assertEqual(self.run_config("debug", run_id=current), 0)
        valid["macos-sanitize"]["outputs"].update(evidence_run_id=current, debug_artifact_id="312")
        self.write_producer("sanitize", current)
        report = self.hosted(valid, current)
        self.assertEqual(report["gate"], "passed", report["errors"])
        self.assertEqual(report["producers"]["debug"]["run_id"], current)
        for reused in ("release", "negative"):
            self.assertEqual(report["producers"][reused]["run_id"], self.run_id)
        self.assertEqual(self.hosted(valid, "42-3-" + self.revision)["gate"], "passed")

    def test_artifact_isolation_and_identity(self):
        valid = self.needs()
        for stage, job in coverage.DIFFERENTIAL_PRODUCERS.items():
            for invalid in ("", self.fixture_artifact, "unrelated"):
                with self.subTest(stage=stage, invalid=invalid):
                    needs = copy.deepcopy(valid)
                    needs[job]["outputs"][f"{stage}_artifact_id"] = invalid
                    self.assertEqual(self.hosted(needs)["gate"], "failed")
        debug = self.output / "debug"
        release = self.output / "release"
        debug.rename(self.output / "isolated")
        shutil.copytree(release, debug)
        self.assertEqual(self.hosted(valid)["gate"], "failed")
        shutil.rmtree(debug)
        (self.output / "isolated").rename(debug)
        self.assertEqual(self.hosted(valid)["gate"], "passed")

    def test_invalid_fixture_and_helper_identity(self):
        for path in (self.output / "debug/suite.json", self.output / "release/suite.json", self.negative_suite):
            original = diff.read_json(path)
            for field, value in (("native_tools", dict(original["native_tools"], lift_contract="0" * 64)),
                                 ("fixture_artifact_id", "999")):
                with self.subTest(path=path, field=field):
                    diff.write_json(path, dict(original, **{field: value}))
                    self.assertEqual(self.hosted(self.needs())["gate"], "failed")
            diff.write_json(path, original)

    def test_negative_inventory_and_outcomes(self):
        needs = self.needs()
        complete = diff.read_json(self.negative_suite)
        tests = complete["tests"]
        for change in (
                dict(tests=tests[:-1]), dict(tests=tests + tests[:1]), dict(status="failed"),
                dict(tests=[dict(tests[0], status="skipped"), *tests[1:]]),
                dict(tests=[dict(tests[0], status="failed"), *tests[1:]]),
                dict(tests=[dict(name="unexpected", status="passed"), *tests[1:]]),
                dict(run_id="41-1-" + self.revision)):
            with self.subTest(change=change):
                diff.write_json(self.negative_suite, dict(complete, **change))
                self.assertEqual(self.hosted(needs)["gate"], "failed")
                self.assertEqual(self.report()["gate"], "failed")
        self.negative_suite.unlink()
        self.assertEqual(self.hosted(needs)["gate"], "failed")

    def test_failed_config_leaves_other_stage_evidence_usable(self):
        needs = self.needs()
        needs["macos-dev"]["result"] = "failure"
        needs["macos-dev"]["outputs"]["release_outcome"] = "failure"
        shutil.rmtree(self.output / "release")
        report = self.hosted(needs)
        self.assertEqual(report["gate"], "failed")
        self.assertEqual(report["configurations"]["debug"]["counts"]["passed"], 1)
        self.assertEqual(report["negative_tests"]["status"], "passed")
        self.assertIn("macos-dev: differential_release=failure", report["errors"])

    def test_membership_and_freshness(self):
        suite = self.output / "release/suite.json"
        original = diff.read_json(suite)
        for changes in (dict(selection="unit/enabled"), dict(run_id="previous"), dict(build_config="debug"),
                        dict(cases=original["cases"][:1]), dict(cases=original["cases"] * 2), dict(executed=0)):
            with self.subTest(changes=changes):
                diff.write_json(suite, dict(original, **changes))
                self.assertEqual(self.report()["gate"], "failed")
        diff.write_json(suite, original)
        extra = self.output / "release/copy/result.json"
        extra.parent.mkdir()
        shutil.copy(self.output / "release/unit/enabled/result.json", extra)
        self.assertTrue(any("unexpected ['copy/result.json']" in error for error in self.report()["errors"]))
        extra.unlink()
        (self.output / "release/unit/enabled/result.json").unlink()
        self.assertEqual(self.report()["gate"], "failed")

    def test_reclassification_or_skipped_stage(self):
        path = self.output / "release/unit/enabled/result.json"
        record = diff.read_json(path)
        for change in (dict(status="blocked"), dict(native_target="Linux/x86_64"), dict(run_id="previous"),
                       dict(reference={}), dict(stages=dict(record["stages"], lifting="not_run"))):
            with self.subTest(change=change):
                diff.write_json(path, dict(record, **change))
                self.assertEqual(self.report()["gate"], "failed")
        diff.write_json(self.suite / "cases.json", [dict(fixture_id=self.case["fixture_id"], blocked_reason="test")])
        self.assertIn("baseline disagrees", self.report()["errors"][0])
        diff.write_json(self.suite / "cases.json", [dict(self.case, configs=["debug"])])
        self.assertIn("baseline disagrees", self.report()["errors"][0])
        diff.write_json(self.baseline, dict(schema_version=1, required_cases=self.required[:1]))
        self.assertTrue(any("zero successful" in e for e in self.report()["errors"]))

    def test_disjoint_enabled_and_blocked_configurations(self):
        blocked = dict(fixture_id=self.case["fixture_id"], blocked_reason="release opcode", configs=["release"])
        path = self.suite / "cases.json"
        diff.write_json(path, [dict(self.case, configs=["debug"]), blocked])
        definitions = diff.case_definitions(self.catalog, path)
        self.assertEqual(definitions[self.case["fixture_id"], "release"], blocked)
        diff.write_json(self.baseline, dict(schema_version=1, required_cases=self.required[:1]))
        coverage.check_baseline(self.baseline, definitions)
        diff.write_json(path, [self.case, blocked])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            diff.case_definitions(self.catalog, path)

    def test_zero_cases(self):
        diff.write_json(self.suite / "cases.json", [])
        diff.write_json(self.baseline, dict(schema_version=1, required_cases=[]))
        report = self.report()
        self.assertEqual(report["gate"], "failed")
        self.assertEqual(sum("zero successful" in e for e in report["errors"]), 2)

    def test_three_observation_mismatches(self):
        folder = self.output / "release/unit/enabled"
        record = diff.read_json(folder / "result.json")
        for variant in diff.VARIANTS:
            for name in ("stdout", "stderr", "exit_code"):
                with self.subTest(variant=variant, name=name):
                    if name == "exit_code":
                        observed = copy.deepcopy(record)
                        observed["variants"][variant].update(native_exit_code=7, cleanup=receipt(7))
                        observed["commands"][-3 if variant == "baseline" else -1]["cleanup"] = receipt(7)
                        observed["commands_sha256"] = command_digest(observed["commands"])
                        diff.write_json(folder / "result.json", observed)
                    else:
                        (folder / variant / (name + ".bin")).write_bytes(b"different")
                    report = self.report()
                    self.assertEqual(report["gate"], "failed")
                    self.assertEqual(report["configurations"]["release"]["counts"]["failed"], 1)
                    self.assertEqual(report["configurations"]["debug"]["counts"]["passed"], 1)
                    row = next(r for r in report["cases"] if r["status"] == "failed")
                    self.assertIn(variant, row["reason"])
                    diff.write_json(folder / "result.json", record)
                    if name != "exit_code":
                        (folder / variant / (name + ".bin")).write_bytes(getattr(self.wanted, name))

    def test_success_requires_observed_and_confirmed_retirement(self):
        folder = self.output / "release/unit/enabled"
        path = folder / "result.json"
        original = diff.read_json(path)
        for changed in (None, {"status": "unconfirmed"}, {"direct_reaped": False}, {"group_empty": False},
                        {"exit_observed": False}, {"errors": ["denied"]}, {"returncode": -9}):
            with self.subTest(changed=changed):
                record = diff.read_json(path)
                row = record["variants"]["baseline"]
                if changed is None:
                    del row["cleanup"]
                else:
                    row["cleanup"].update(changed)
                diff.write_json(path, record)
                self.assertEqual(self.report()["gate"], "failed")
                diff.write_json(path, original)

    def test_missing_and_stale_variant(self):
        folder = self.output / "release/unit/enabled"
        record = diff.read_json(folder / "result.json")
        record["variants"]["baseline"]["run_id"] = "previous"
        diff.write_json(folder / "result.json", record)
        self.assertEqual(self.report()["gate"], "failed")
        record["variants"]["baseline"]["run_id"] = self.run_id
        diff.write_json(folder / "result.json", record)
        (folder / "o2/stdout.bin").unlink()
        self.assertEqual(self.report()["gate"], "failed")
        del record["variants"]["o2"]
        diff.write_json(folder / "result.json", record)
        self.assertEqual(self.report()["gate"], "failed")

    def test_substituted_debug_variant(self):
        name = self.case["fixture_id"]
        source, dest = (self.output / cfg / name for cfg in diff.CONFIGS)
        record = diff.read_json(dest / "result.json")
        record["variants"]["o2"] = diff.read_json(source / "result.json")["variants"]["o2"]
        diff.write_json(dest / "result.json", record)
        shutil.copytree(source / "o2", dest / "o2", dirs_exist_ok=True)
        report = self.report()
        self.assertEqual(report["gate"], "failed")
        row = next(r for r in report["cases"] if r["config"] == "release" and r["fixture_id"] == name)
        self.assertIn("o2: variant identity", row["reason"])

    def test_baseline_record_cannot_replace_o2_execution_evidence(self):
        """Matching scalar outputs do not discharge the separate O2 obligation."""
        folder = self.output / "release" / self.case["fixture_id"]
        original = diff.read_json(folder / "result.json")
        for relabel in (False, True):
            with self.subTest(relabel=relabel):
                record = copy.deepcopy(original)
                record["variants"]["o2"] = copy.deepcopy(record["variants"]["baseline"])
                if relabel:
                    record["variants"]["o2"]["variant"] = "o2"
                diff.write_json(folder / "result.json", record)
                report = self.report()
                self.assertEqual(report["gate"], "failed")
                row = next(r for r in report["cases"] if r["config"] == "release"
                           and r["fixture_id"] == self.case["fixture_id"])
                reason = "compiler input IR digest mismatch" if relabel else "variant identity"
                self.assertIn("o2: " + reason, row["reason"])

        diff.write_json(folder / "result.json", original)
        self.assertEqual(self.report()["gate"], "passed")

    def test_missing_or_changed_ir(self):
        work = self.output / "release" / self.case["fixture_id"]
        for path, variants in ((work / diff.CANONICAL_IR, diff.VARIANTS),
                               (work / "o2" / diff.native.OPTIMIZED_IR, ("o2",))):
            original = path.read_bytes()
            for damage in ("missing", "changed"):
                with self.subTest(path=path, damage=damage):
                    if damage == "missing":
                        path.unlink()
                    else:
                        path.write_bytes(original + b" changed")
                    report = self.report()
                    self.assertEqual(report["gate"], "failed")
                    row = next(r for r in report["cases"] if r["status"] == "error")
                    self.assertEqual((row["config"], row["fixture_id"]), ("release", self.case["fixture_id"]))
                    for variant in variants:
                        self.assertIn(variant, row["reason"])
                    path.write_bytes(original)

    def test_partial_execution(self):
        for failed in diff.VARIANTS:
            for stage in ("compilation", "execution"):
                with self.subTest(failed=failed, stage=stage):
                    def build(ir, harness, work, config, variant):
                        if failed == variant and stage == "compilation":
                            raise ValueError("compile failed")
                        return self.build_fixture(ir, harness, work, config, variant)

                    def execute(exe, args, work, **capture):
                        if work.name == failed and stage == "execution":
                            raise diff.native.ExecutionFailure("timeout", "deadline")
                        return self.execute_fixture(exe, args, work, **capture)

                    self.assertEqual(self.run_config("release", build=build, execute=execute), 1)
                    suite = diff.read_json(self.output / "release/suite.json")
                    self.assertEqual((suite["executed"], suite["passed"]), (1, 0))
                    self.assertNotIn("diagnostic", suite)
                    report = self.report()
                    self.assertEqual(report["gate"], "failed")
                    self.assertEqual(report["configurations"]["release"]["executed"], 1)
                    row = next(r for r in report["cases"] if r["status"] == "error")
                    diagnostic = "compile failed" if stage == "compilation" else "deadline"
                    self.assertIn(f"{failed}: {diagnostic}", row["reason"])

    def test_enabled_stage_errors_reach_gate(self):
        for stage, owner, method, failure in (
                ("analysis", diff, "analyze", ValueError("ambiguous export")),
                ("lifting", diff, "lift", diff.Unsupported("unsupported opcode at 0x10")),
                ("native_compilation", diff.native, "build", ValueError("compile failed")),
                ("native_execution", diff.native, "execute", diff.native.ExecutionFailure("timeout", "deadline")),
                ("native_execution", diff.native, "execute", diff.native.ExecutionFailure("signaled", "signal", -9)),
                ("native_execution", diff.native, "execute", diff.native.ExecutionFailure("output_limit", "overflow"))):
            with self.subTest(stage=stage, failure=failure):
                self.assertEqual(self.run_config("release", failure=patch.object(owner, method, side_effect=failure)), 1)
                report = self.report()
                row = next(r for r in report["cases"] if r["config"] == "release" and r["scope"])
                self.assertEqual((report["gate"], row["status"], row["stages"][stage]), ("failed", "error", "failed"))
                self.assertIn(str(failure), row["reason"])
                if isinstance(failure, diff.native.ExecutionFailure):
                    for variant in diff.VARIANTS:
                        self.assertEqual(row["variants"][variant]["execution_outcome"], failure.outcome)

    def test_lift_diagnostic_classification_reaches_gate(self):
        for code, category in (("LIFT_UNSUPPORTED_INSTRUCTION", "unsupported_lifting_capability"),
                               ("LIFT_FUNCTION_SIZE", "lifting_failure")):
            def reject(args, output, errors):
                context = dict(input=str(args[2]), entry_rva=hex(self.selected.start))
                diagnostic = dict(schema_version=1, stage="lifting", category="unsupported",
                                  code=code, message="test diagnostic", context=context)
                errors.write((json.dumps(diagnostic) + "\n").encode())
                return 1

            with self.subTest(code=code), patch.object(diff.native, "command_status", side_effect=reject):
                self.assertEqual(self.run_config("release", lift=diff.lift), 1)
                result = diff.read_json(self.output / "release/unit/enabled/result.json")
                self.assertEqual(result["failure_categories"], [category])
                self.assertEqual(result["stages"]["lifting"], "failed")
                self.assertEqual(result["stages"]["native_execution"], "not_run")
                self.assertEqual(self.report()["gate"], "failed")

    def test_reference_only_requires_a_trusted_reference(self):
        folder = self.references / "release/unit/uncovered"
        path = folder / "result.json"
        original = diff.read_json(path)
        for change in (dict(status="failed"), dict(binary_sha256="0"*64), dict(build_config="debug")):
            with self.subTest(change=change):
                diff.write_json(path, dict(original, **change))
                self.assertEqual(self.report()["gate"], "failed")
        diff.write_json(path, original)
        (folder / "stdout.bin").write_bytes(b"damage")
        self.assertEqual(self.report()["gate"], "failed")
        path.unlink()
        self.assertEqual(self.report()["configurations"]["release"]["references_validated"], 1)

    def test_producer_and_baseline_integrity(self):
        diff.write_json(self.baseline, dict(schema_version=1, required_cases=self.required * 2))
        self.assertEqual(self.report()["gate"], "failed")
        diff.write_json(self.baseline, dict(schema_version=1, required_cases=self.required))
        path = self.binaries / "debug/build.json"
        diff.write_json(path, dict(diff.read_json(path), reproducible=False))
        self.assertEqual(self.report()["gate"], "failed")


class StageOrchestrationTests(unittest.TestCase):
    def preset_environment(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = Path(tmp.name)
        tools = repo / "tools"
        tools.mkdir()
        (repo / "cmake").mkdir()
        shutil.copy2(diff.SUITE.parents[1] / "cmake/build_guard.py", repo / "cmake")
        for name in ("test-forge.sh", "native_oracles.py"):
            shutil.copy2(diff.SUITE.parents[1] / "tools" / name, tools / name)
        integration = repo / "tests/integration"
        integration.mkdir(parents=True)
        selections = tools / "ctest-junit"
        selections.mkdir()
        shutil.copy2(diff.SUITE.parents[1] / "tools/ctest-junit/selections.json", selections)
        for name in ("lift_inventory.py", "process_inventory.py", "process-inventory.json", "ctest_selections.py"):
            shutil.copy2(diff.SUITE.parent / "integration" / name, integration)
        for name, command in (
                ("uname", "echo 'Darwin arm64'"), ("git", ":"), ("cmake", ":"), ("ctest", ":"),
                ("make", '''printf "%s|%s\\n" "$2" "$CMAKE_ARGS"
if test "$2" = PRESET=release; then
    printf '%s\\n' "$@" > "$PRESET_CALL"
    test ! -e "$BUILD_ROOT/release/required-tests.xml" || exit 43
    test "$FAIL_RELEASE" != yes || exit 42
    if test "$OMIT_RELEASE_REPORT" != yes; then
        cp "$JUNIT_FIXTURE" "$BUILD_ROOT/release/required-tests.xml"
    fi
fi''')):
            path = tools / name
            path.write_text(f"#!/bin/sh\n{command}\n")
            path.chmod(0o755)
        for configuration in ("Debug", "Release"):
            binary = repo / "build" / "xcode" / configuration / "forge"
            binary.parent.mkdir(parents=True)
            binary.touch(mode=0o755)
        suite = ElementTree.Element("testsuite")
        for name in native_oracles.RELEASE_REQUIRED:
            add_stream(ElementTree.SubElement(suite, "testcase", name=name, status="run"), "release", "preset-launcher")
        release = repo / "build/release"
        release.mkdir()
        diff.write_json(release / "inventory.json", {"tests": [configured(n, "release") for n in native_oracles.RELEASE_REQUIRED]})
        fixture = repo / "junit.xml"
        ElementTree.ElementTree(suite).write(fixture)
        env = dict(os.environ, PATH=f"{tools}:{os.environ['PATH']}", BUILD_ROOT="build",
                   FORGE_TEST_RUN_ID="preset-launcher", CMAKE_ARGS="-DPython3_EXECUTABLE=/bin/python3",
                   FORGE_CI_TIMING_FILE="", GITHUB_OUTPUT=str(repo / "outcomes"), GITHUB_STEP_SUMMARY="",
                   FORGE_RELEASE_PROVISION="success", FORGE_XCODE_PROVISION="success", FORGE_PRESET_CCACHE="",
                   CTEST_PARALLEL_LEVEL="1", PRESET_CALL=str(repo / "make-call"), JUNIT_FIXTURE=str(fixture),
                   FAIL_RELEASE="no", OMIT_RELEASE_REPORT="no")
        return repo, tools / "test-forge.sh", env

    def test_lift_partition_rejects_a_duplicate_assignment(self):
        groups = lift_inventory()
        groups["lift_general"].update(groups["lift_cyclic_state"])
        with patch.object(Path, "read_bytes", return_value=json.dumps(groups).encode()):
            with self.assertRaisesRegex(ValueError, "duplicate case assignment"):
                lift_inventory()

    def test_lift_runner_rejects_new_discovery_and_real_unittest_skips(self):
        directory = diff.SUITE.parent / "integration"
        runner = str(directory / "test_functions.py")
        for mutation, message in (
                ("unittest.TestLoader.getTestCaseNames = lambda self, cls: ['test_unassigned']",
                 "discovery differs"),
                ("unittest.TestCase._callSetUp = lambda self: self.skipTest('mandatory control')", "skipped")):
            with self.subTest(mutation=mutation):
                # The cyclic case is intercepted before its first command, so
                # these controls require neither built PE images nor a compiler.
                code = ("import runpy,sys,unittest\n" + mutation +
                        "\nsys.path.insert(0, sys.argv.pop(1))\nsys.argv.pop(0)\n"
                        "runpy.run_path(sys.argv[0], run_name='__main__')")
                result = subprocess.run([sys.executable, "-B", "-c", code, str(directory), runner,
                                         "lift_cyclic_state", "/unused/forge", "/unused/fixtures", "/unused/readobj"],
                                        text=True, capture_output=True, timeout=10)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertNotIn('lift record ["complete"', result.stderr)

    def test_preset_launcher_scope(self):
        repo, script, env = self.preset_environment()
        base = env["CMAKE_ARGS"]
        for path in ("", str(repo / "tools/pinned cache")):
            with self.subTest(path=path):
                result = subprocess.run([script, "--native-presets"], check=True, text=True,
                                        capture_output=True, env=dict(env, FORGE_PRESET_CCACHE=path))
                release = f' -DCMAKE_CXX_COMPILER_LAUNCHER="{path}"' if path else ""
                xcode = f' -DCMAKE_XCODE_ATTRIBUTE_C_COMPILER_LAUNCHER="{path}"' if path else ""
                self.assertEqual(result.stdout.splitlines(), [f"PRESET=release|{base}{release}",
                                                              f"PRESET=xcode|{base}{xcode}"])
                call = (repo / "make-call").read_text().splitlines()
                self.assertEqual(call[:3], ["test", "PRESET=release", "BUILD_TESTING=ON"])
                self.assertEqual(shlex.split(call[3].removeprefix("CTEST_ARGS=")), [
                    "--test-output-size-passed", "1048576", "--test-output-size-failed", "1048576", "--output-junit",
                    str(repo / "build/release/required-tests.xml"), "-R",
                    "^(cli|execution_observation|fixtures|guest_process|native_executable|runtime_contract|runtime_process_admission)$$",
                ])

    def test_release_stage_requires_fresh_passing_oracles(self):
        repo, script, env = self.preset_environment()
        fixture = Path(env["JUNIT_FIXTURE"])
        valid = fixture.read_bytes()
        report = repo / "build/release/required-tests.xml"
        report.parent.mkdir(parents=True, exist_ok=True)
        for failure in ("missing", "duplicate", "skipped", "failure", "error", "notrun", "invalid", "no_report", "make",
                        "truncated_out", "truncated_err"):
            with self.subTest(failure=failure):
                suite = ElementTree.fromstring(valid)
                case = next(case for case in suite if case.get("name") == "guest_process")
                if failure == "missing":
                    suite.remove(case)
                elif failure == "duplicate":
                    suite.append(copy.deepcopy(case))
                elif failure in ("skipped", "failure", "error"):
                    ElementTree.SubElement(case, failure)
                elif failure == "notrun":
                    case.set("status", "notrun")
                elif failure.startswith("truncated_"):
                    element = "system-out" if failure == "truncated_out" else "system-err"
                    ElementTree.SubElement(case, element).text = (
                        "prefix\n[This part of the test output was removed since it exceeds the threshold of 1024 bytes.]\nsuffix")
                fixture.write_bytes(b"invalid XML" if failure == "invalid" else ElementTree.tostring(suite))
                report.write_bytes(valid)
                Path(env["GITHUB_OUTPUT"]).write_text("")
                result = subprocess.run([script, "--native-presets"], check=False, text=True, capture_output=True,
                                        env=dict(env, FAIL_RELEASE="yes" if failure == "make" else "no",
                                                 OMIT_RELEASE_REPORT="yes" if failure == "no_report" else "no"))
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(Path(env["GITHUB_OUTPUT"]).read_text().splitlines(), [
                    "release=failure", "xcode_debug=success", "xcode_release_build=success",
                    "xcode_release_ctest=success", "layout=success",
                ])
                if failure != "make":
                    self.assertIn("CTest", result.stderr)
                if failure.startswith("truncated_"):
                    self.assertIn(f"guest_process: truncated CTest {element}", result.stderr)
                if failure in ("make", "no_report"):
                    self.assertFalse(report.exists())

    def test_native_and_release_cli_reject_truncated_guest_diagnostics(self):
        script = diff.SUITE.parents[1] / "tools/native_oracles.py"
        self.assertNotIn("guest_process", native_oracles.BEHAVIOR_TESTS)
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "required-tests.xml"
            for suite, required in (("native", native_oracles.REQUIRED),
                                    ("release", native_oracles.RELEASE_REQUIRED)):
                cases = ElementTree.Element("testsuite")
                for name in required:
                    add_stream(ElementTree.SubElement(cases, "testcase", name=name, status="run"),
                               "release" if suite == "release" else "dev")
                guest = cases.find("testcase[@name='guest_process']")
                ElementTree.SubElement(guest, "system-err").text = "complete execution diagnostics"
                ElementTree.ElementTree(cases).write(report)
                command = [sys.executable, "-B", str(script), "--suite", suite, str(report)]
                accepted = subprocess.run(command, capture_output=True, text=True)
                self.assertEqual(accepted.returncode, 0, accepted.stderr)
                evidence = native_oracles.junit_evidence(report)
                self.assertNotIn("guest_process", evidence["behavior"])
                self.assertNotIn("guest_process", evidence["stderr"])
                for element in ("system-out", "system-err"):
                    with self.subTest(suite=suite, element=element):
                        original = guest.find(element).text
                        guest.find(element).text = (
                            "prefix\n[This part of the test output was removed since it exceeds the threshold of 1048576 bytes.]\nsuffix")
                        ElementTree.ElementTree(cases).write(report)
                        rejected = subprocess.run(command, capture_output=True, text=True)
                        self.assertNotEqual(rejected.returncode, 0)
                        self.assertIn(f"guest_process: truncated CTest {element}", rejected.stderr)
                        with self.assertRaisesRegex(ValueError, f"guest_process: truncated CTest {element}"):
                            native_oracles.junit_evidence(report)
                        guest.find(element).text = original

    def test_mandatory_oracle_sets_reject_missing_or_unsuccessful_results(self):
        self.assertIn("execution_observation", native_oracles.REQUIRED)
        self.assertIn("native_executable", native_oracles.RELEASE_REQUIRED)
        self.assertTrue(set(native_oracles.RELEASE_REQUIRED).issubset(native_oracles.REQUIRED))
        for required in (native_oracles.REQUIRED, native_oracles.RELEASE_REQUIRED):
            cases = [ElementTree.Element("testcase", name=name, status="run") for name in required]
            for case in cases:
                add_stream(case, "release" if required == native_oracles.RELEASE_REQUIRED else "dev")
            self.assertEqual(native_oracles.missing_oracles(cases, required), [])
            for name in required:
                for failure in ("missing", "duplicate", "skipped", "failure", "error", "notrun"):
                    with self.subTest(suite=required, name=name, failure=failure):
                        changed = copy.deepcopy(cases)
                        case = next(case for case in changed if case.get("name") == name)
                        if failure == "missing":
                            changed.remove(case)
                        elif failure == "duplicate":
                            changed.append(copy.deepcopy(case))
                        elif failure == "notrun":
                            case.set("status", "notrun")
                        else:
                            ElementTree.SubElement(case, failure)
                        self.assertEqual(native_oracles.missing_oracles(changed, required), [name])

    def test_full_and_individual_stage_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            tools = repo / "tools"
            tools.mkdir()
            script = tools / "test-forge.sh"
            shutil.copy2(diff.SUITE.parents[1] / "tools/test-forge.sh", script)
            stubs = {
                tools / "run-differential.sh": """#!/bin/sh
printf 'compare|%s|%s\n' "$CMAKE_GENERATOR" "$*" >> "$TRACE"
test "${FAIL_DEBUG:-}:$*" != "yes:--all --record-tools --jobs 4 --config debug --forge $BUILD_ROOT/sanitize/forge"
""",
                tools / "python3": """#!/bin/sh
if test "$2" = cmake/build_guard.py; then exec "$PYTHON" "$@"; fi
printf 'python|%s|%s\n' "${CMAKE_GENERATOR:-}" "$*" >> "$TRACE"
""",
            }
            for path, contents in stubs.items():
                path.write_text(contents)
                path.chmod(0o755)
            (repo / "cmake").mkdir()
            shutil.copy2(diff.SUITE.parents[1] / "cmake/build_guard.py", repo / "cmake")
            trace = repo / "calls"
            env = dict(os.environ, PYTHON=sys.executable, PATH=f"{tools}:{os.environ['PATH']}", FORGE_TEST_RUN_ID="local",
                       BUILD_ROOT="build", TRACE=str(trace), FORGE_DIFF_JOBS="4", GITHUB_ACTIONS="false",
                       GITHUB_OUTPUT="", GITHUB_STEP_SUMMARY="", FORGE_CI_TIMING_FILE="")
            env.pop("CMAKE_GENERATOR", None)
            env.pop("FORGE_DIFF_DEBUG_GENERATOR", None)

            def invoke(*modes, expected=0, **variables):
                trace.write_text("")
                for mode in modes:
                    result = subprocess.run([script, mode], env=dict(env, **variables), check=False)
                    self.assertEqual(result.returncode, expected, mode)
                return trace.read_text().splitlines()

            separate = invoke("--differential-debug", "--differential-release", "--differential-negative")
            self.assertEqual(separate, [
                f"compare|Xcode|--all --record-tools --jobs 4 --config debug --forge {repo}/build/sanitize/forge",
                f"compare|Unix Makefiles|--all --record-tools --jobs 4 --config release --forge {repo}/build/dev/forge",
                f"python|Unix Makefiles|-B tests/differential/test_native_differential.py --forge {repo}/build/dev/forge --record-suite",
            ])
            self.assertEqual(invoke("--differential"),
                             separate + ["python||-B tests/differential/coverage_report.py --comparison success"])
            self.assertEqual(invoke("--differential", FORGE_DIFF_DEBUG_GENERATOR="Ninja"),
                             [separate[0].replace("|Xcode|", "|Ninja|"), *separate[1:],
                              "python||-B tests/differential/coverage_report.py --comparison success"])
            self.assertEqual(invoke("--differential-debug", expected=2, FORGE_DIFF_DEBUG_GENERATOR="invalid"), [])
            self.assertEqual(invoke("--differential", expected=1, FAIL_DEBUG="yes"),
                             separate + ["python||-B tests/differential/coverage_report.py --comparison failure"])

    def test_mandatory_negative_runner_reports_failures_and_replaces_old_evidence(self):
        class Example(unittest.TestCase):
            def test_pass(self):
                pass

            def test_failure(self):
                with self.subTest(example=1):
                    self.fail("intentional")

            @unittest.skip("intentional")
            def test_skip(self):
                pass

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "negative-tests"
            output.mkdir()
            stale = output / "stale"
            stale.touch()
            with (patch("test_native_differential.OUTPUT", output),
                  patch("test_native_differential.NativeDifferentialTests", Example),
                  patch("test_native_differential.stage_inputs", return_value={}),
                  contextlib.redirect_stderr(io.StringIO())):
                self.assertEqual(run_mandatory(Path(tmp) / "forge"), 1)
            self.assertFalse(stale.exists())
            report = diff.read_json(output / "suite.json")
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["tests"], [
                dict(name="test_failure", status="failed", commands=[], commands_sha256=command_digest([])),
                dict(name="test_pass", status="passed", commands=[], commands_sha256=command_digest([])),
                dict(name="test_skip", status="skipped", commands=[], commands_sha256=command_digest([])),
            ])

    def test_negative_evidence_directory_preserves_selected_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "negative-tests"
            output.mkdir()
            forge = output / "forge"
            forge.touch()
            with patch("test_native_differential.OUTPUT", output):
                with self.assertRaisesRegex(ValueError, "overlaps native tool"):
                    run_mandatory(forge)
            self.assertTrue(forge.is_file())


class HostedQualificationAcceptanceTests(unittest.TestCase):
    """Synthetic owner records exercise the real hosted adapter and named gate."""

    CLAIMS = ("x86-64.observation.differential-flag-add",
              "x86-64.observation.differential-shift-dword")

    def invoke(self, names, *, mutate_owner=None, mutate_cases=None, adapter_error=None,
               hosted=True, base_ref=""):
        import qualification_evidence as evidence
        from test_qualification_evidence import synthetic_hosted_result

        owner_result = synthetic_hosted_result()
        owner_result["fixture_count"] = len(evidence.ORDINARY_OBSERVATIONS)
        for summary in owner_result["configurations"].values():
            summary.update(counts=dict.fromkeys(coverage.STATUSES, 0), by_category={},
                           references_validated=len(evidence.ORDINARY_OBSERVATIONS),
                           passing_by_scope={"function": len(evidence.ORDINARY_OBSERVATIONS), "application": 0})
            summary["counts"]["passed"] = len(evidence.ORDINARY_OBSERVATIONS)
        if mutate_owner:
            mutate_owner(owner_result)
        original_adapter = evidence.load_hosted_cases

        def adapt(report):
            self.assertIs(report, owner_result)
            if adapter_error:
                raise ValueError(adapter_error)
            cases, metadata = original_adapter(report)
            if mutate_cases:
                mutate_cases(cases)
            return cases, metadata

        with tempfile.TemporaryDirectory(prefix="forge-hosted-qualification-gate-test-") as temporary:
            root = Path(temporary)
            argv = ["coverage_report.py"] + (["--jobs", "{}"] if hosted else [])
            for name in names:
                argv.extend(["--require-qualified", name])
            output = io.StringIO()
            with patch.object(coverage, "hosted_report", return_value=owner_result) as hosted_owner, \
                    patch.object(coverage, "aggregate", return_value=owner_result) as local_owner, \
                    patch.object(diff, "BUILD", root), \
                    patch.object(evidence, "History") as history, \
                    patch.object(evidence, "working_changes", return_value=[]), \
                    patch.object(evidence, "load_hosted_cases", side_effect=adapt) as adapter, \
                    patch.dict(os.environ, {"FORGE_TEST_RUN_ID": owner_result["run_id"],
                                            "FORGE_STYLE_BASE": base_ref, "GITHUB_STEP_SUMMARY": ""}), \
                    patch("sys.argv", argv), contextlib.redirect_stdout(output):
                history.return_value.commit.return_value = owner_result["revision"]
                result = coverage.main()
            if hosted:
                hosted_owner.assert_called_once()
                local_owner.assert_not_called()
                adapter.assert_called_once()
            else:
                local_owner.assert_called_once()
                hosted_owner.assert_not_called()
                adapter.assert_not_called()
            folder = root / "differential/coverage"
            return (result, diff.read_json(folder / "coverage.json"),
                    diff.read_json(folder / "qualification.json"), output.getvalue())

    def test_multiple_selected_observations_consume_live_owner_and_default_report(self):
        import qualification

        with patch.object(qualification, "require_qualified", wraps=qualification.require_qualified) as gate:
            result, ordinary, report, summary = self.invoke(self.CLAIMS)
        gate.assert_called_once()
        self.assertEqual(gate.call_args.args[1], list(self.CLAIMS))
        self.assertEqual(result, 0)
        self.assertEqual(ordinary["ordinary_gate"], "passed")
        self.assertEqual(ordinary["gate"], "passed")
        acceptance = report["acceptance"]
        self.assertEqual(acceptance, ordinary["qualification_acceptance"])
        self.assertEqual(acceptance["required_claims"], list(self.CLAIMS))
        self.assertEqual(acceptance["status"], "passed")
        self.assertEqual(acceptance["failures"], [])
        self.assertEqual([form["kind"] for form in acceptance["claims"]], ["observation", "observation"])
        self.assertTrue(all(form["status"] == "qualified" for form in acceptance["claims"]))
        self.assertTrue(all(form["status"] != "qualified" for form in report["forms"]
                            if form["kind"] == "instruction"))
        self.assertIn("Ordinary regression: **passed**", summary)

    def test_passing_observation_does_not_satisfy_enclosing_instruction_claim(self):
        name = "x86-64.add.r8-r8.low-byte.leaf"
        result, ordinary, report, summary = self.invoke([self.CLAIMS[0], name])
        self.assertEqual(result, 1)
        self.assertEqual(ordinary["ordinary_gate"], "passed")
        self.assertEqual(ordinary["gate"], "failed")
        self.assertEqual(report["evidence"]["ordinary_owner"]["gate"], "passed")
        self.assertEqual(report["evidence"]["ordinary_owner"]["errors"], [])
        observation, instruction = report["acceptance"]["claims"]
        self.assertEqual(observation["status"], "qualified")
        self.assertEqual((instruction["id"], instruction["kind"], instruction["status"]),
                         (name, "instruction", "partial"))
        self.assertTrue(instruction["obligations"])
        self.assertTrue(any(row["classification"] in {"unresolved", "deferred"}
                            for row in instruction["obligations"]))
        self.assertIn("derived partial", report["acceptance"]["failures"][0])
        self.assertIn("Ordinary regression: **passed**", summary)
        self.assertIn("qualification acceptance: **failed**", summary)

    def test_cpu3c_named_claims_require_every_new_ordinary_configuration(self):
        names = ["x86-64.observation.differential-observe-" + suffix
                 for suffix in ("add-byte", "mov-ah", "mov-ax", "mov-eax", "shr-dword")]
        result, ordinary, report, _ = self.invoke([*self.CLAIMS, *names])
        self.assertEqual(result, 0)
        self.assertEqual(len(report["acceptance"]["claims"]), 7)
        self.assertEqual(ordinary["qualification_acceptance"]["status"], "passed")

        def remove_reference(cases):
            cases["differential/arithmetic/observe_mov_ax"]["configurations"].pop("differential-release-wine")

        result, ordinary, report, _ = self.invoke([*self.CLAIMS, *names], mutate_cases=remove_reference)
        self.assertEqual(result, 1)
        self.assertEqual(ordinary["ordinary_gate"], "passed")
        self.assertEqual(ordinary["qualification_acceptance"]["status"], "failed")
        self.assertEqual(len(report["acceptance"]["failures"]), 1)
        self.assertIn("differential-observe-mov-ax", report["acceptance"]["failures"][0])

    def test_sequence_named_claims_keep_baseline_o2_and_reference_obligations_separate(self):
        names = ["x86-64.sequence.differential-sequence-" + suffix
                 for suffix in ("alias", "carry-borrow", "flag-preserve", "shift", "join", "stack")]
        result, ordinary, report, _ = self.invoke(names)
        self.assertEqual(result, 0)
        self.assertEqual(ordinary["qualification_acceptance"]["status"], "passed")
        self.assertEqual(len(report["acceptance"]["claims"]), 6)
        self.assertTrue(all(row["kind"] == "sequence" and row["status"] == "qualified"
                            for row in report["acceptance"]["claims"]))

        for build in ("debug", "release"):
            for variant in ("baseline", "o2", "wine"):
                key = f"differential-{build}-{variant}"

                def remove_required(cases):
                    cases["differential/arithmetic/sequence_shift"]["configurations"].pop(key)

                with self.subTest(missing=key):
                    result, ordinary, report, _ = self.invoke(names, mutate_cases=remove_required)
                    self.assertEqual(result, 1)
                    self.assertEqual(ordinary["ordinary_gate"], "passed")
                    self.assertEqual(ordinary["qualification_acceptance"]["status"], "failed")
                    self.assertEqual(len(report["acceptance"]["failures"]), 1)
                    self.assertIn("differential-sequence-shift", report["acceptance"]["failures"][0])
                    other = [row for row in report["acceptance"]["claims"] if row["id"] != names[3]]
                    self.assertTrue(all(row["status"] == "qualified" for row in other))

    def test_unknown_and_unsupported_selections_are_never_omitted(self):
        names = [self.CLAIMS[0], "synthetic-test-only.unknown", "x86-64.shr.m32-cl.unsupported"]
        result, ordinary, report, _ = self.invoke(names)
        self.assertEqual(result, 1)
        self.assertEqual(ordinary["ordinary_gate"], "passed")
        self.assertEqual(report["acceptance"]["required_claims"], names)
        self.assertEqual([row["id"] for row in report["acceptance"]["claims"]], names)
        self.assertEqual(report["acceptance"]["claims"][1]["status"], "unknown")
        self.assertIsNone(report["acceptance"]["claims"][1]["kind"])
        self.assertEqual(report["acceptance"]["claims"][2]["admission"]["status"], "unsupported")
        self.assertEqual(len(report["acceptance"]["failures"]), 2)
        self.assertTrue(any("required support claim is unknown" in text
                            for text in report["acceptance"]["failures"]))

    def test_incomplete_or_incompatible_selected_evidence_fails_ordinary_success(self):
        for outcome, status in (("failed", "failed"), ("incompatible", "failed"),
                                ("unavailable", "unavailable"), ("stale", "stale"), ("missing", "partial")):
            def mutate(cases):
                configurations = cases["differential/arithmetic/flag_add"]["configurations"]
                key = "differential-debug-baseline"
                if outcome == "missing":
                    del configurations[key]
                    return
                configurations[key].update(status=outcome, historical_status="passed" if outcome == "stale" else outcome,
                                           reason="synthetic test-only qualification outcome")
                if outcome == "stale":
                    configurations[key]["source_applicability"]["status"] = "changed"
            with self.subTest(outcome=outcome):
                result, ordinary, report, _ = self.invoke([self.CLAIMS[0]], mutate_cases=mutate)
                self.assertEqual(result, 1)
                self.assertEqual(ordinary["ordinary_gate"], "passed")
                self.assertEqual(ordinary["gate"], "failed")
                self.assertEqual(report["acceptance"]["claims"][0]["status"], status)
                self.assertIn(f"derived {status}", report["acceptance"]["failures"][0])

    def test_failed_owner_cannot_import_its_unrelated_passing_cases(self):
        def fail_owner(report):
            report.update(gate="failed", errors=["synthetic unrelated producer failed"])
        result, ordinary, report, _ = self.invoke(self.CLAIMS, mutate_owner=fail_owner)
        self.assertEqual(result, 1)
        self.assertEqual(ordinary["ordinary_gate"], "failed")
        self.assertTrue(all(row["status"] == "passed" for row in ordinary["cases"]))
        self.assertTrue(all(row["status"] == "unavailable" for row in report["acceptance"]["claims"]))
        self.assertIn("synthetic unrelated producer failed", report["evidence"]["ordinary_owner"]["errors"])

    def test_structural_failure_retains_requested_claims_and_both_reports(self):
        result, ordinary, report, summary = self.invoke(self.CLAIMS, adapter_error="synthetic producer identity conflict")
        self.assertEqual(result, 1)
        self.assertEqual(ordinary["ordinary_gate"], "passed")
        self.assertEqual(ordinary["gate"], "failed")
        self.assertEqual(report["acceptance"]["required_claims"], list(self.CLAIMS))
        self.assertEqual(report["forms"], [])
        self.assertIn("synthetic producer identity conflict", report["acceptance"]["failures"])
        self.assertIn("synthetic producer identity conflict", summary)

    def test_named_acceptance_rejects_local_evidence_and_still_writes_reports(self):
        result, ordinary, report, _ = self.invoke(self.CLAIMS, hosted=False)
        self.assertEqual(result, 1)
        self.assertEqual(ordinary["ordinary_gate"], "passed")
        self.assertEqual(report["acceptance"]["required_claims"], list(self.CLAIMS))
        self.assertTrue(any("requires fresh --jobs" in text for text in report["validation_failures"]))

    def test_hosted_acceptance_compares_the_reviewed_base(self):
        import qualification

        baseline = qualification.read_json(qualification.BASELINE)
        with patch.object(qualification, "previous_baseline", return_value=baseline) as previous:
            result, _, _, _ = self.invoke(self.CLAIMS, base_ref="synthetic-test-only-reviewed-base")
        self.assertEqual(result, 0)
        previous.assert_called_once_with("synthetic-test-only-reviewed-base")


if __name__ == "__main__":
    unittest.main()
