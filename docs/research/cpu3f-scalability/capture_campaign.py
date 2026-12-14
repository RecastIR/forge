"""CPU.3f bounded campaigns using the CPU.3d production inspection producer.

Five existing pilot families, two additional reviewed flag-preserving templates,
fresh Unicorn references, existing scalar harness, and existing baseline/O2
pipeline. Linux execution is supplemental and never fills native acceptance.
"""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import resource
import shutil
import struct
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "tests/differential"), str(ROOT / "tests/integration"),
               str(ROOT / "docs/research/cpu3d-sequences"), str(ROOT / "docs/research")]
import campaign
import campaign_execution as execution
import native
from invocation import producer
import campaign_evidence
import inspect_ir
from evidence_revisions import History
from pe_layout import Layout
from provider_pair import number, one, parse_readobj, values
from unicorn_reference import ReferenceCode
from memory_events import Recorder


PREPARATION_ERRORS = (OSError, ValueError, AssertionError, struct.error, subprocess.SubprocessError)


class CampaignCommands(Recorder):
    """Use the existing recorder's stage hashing and failure/cleanup contract."""
    def __init__(self, report, output):
        self.report, self.output = report, output

    def save(self):
        # Shared inputs/reference observations have their own checkpoint. Do
        # not serialize every successful input again for each compiler command.
        value = {"source_revision": self.report["source_revision"], "stage_receipts": self.report["stage_receipts"]}
        (self.output / "stages-checkpoint.json").write_bytes(campaign.canonical(value) + b"\n")

    @staticmethod
    def command_tool(stage):
        prefix = stage.split("/", 1)[0]
        if prefix == "version":
            return stage.split("/", 1)[1]
        return {"lift": "lift_probe", "verify": "opt", "optimize": "opt",
                "codegen-linux": "llc", "codegen-arm64": "llc", "link-linux": "clang++",
                "assemble": "llvm-mc", "assemble-reference": "as", "link-pe": "lld-link",
                "exports": "llvm-readobj", "disassembly": "llvm-objdump", "inspect-arm64": "llvm-readobj",
                "reference-symbols": "nm", "compile-existing-harness": "clang++",
                "compile-reference-harness": "g++", "extract-reference": "objcopy", "link-reference": "g++"}[prefix]

    @staticmethod
    def command_files(stage, argv):
        if stage.startswith("lift/"):
            return {"fixture": argv[1]}, {"ir": argv[3]}
        if stage.startswith("verify/"):
            return {"ir": argv[-1]}, {}
        if stage.startswith("optimize/"):
            return {"ir": argv[-3]}, {"ir": argv[-1]}
        if stage.startswith(("codegen-linux/", "codegen-arm64/")):
            return {"ir": argv[-3]}, {"object": argv[-1]}
        if stage.startswith("link-linux/"):
            return {"harness": argv[1], "object": argv[2]}, {"executable": argv[-1]}
        if stage.startswith(("assemble/", "assemble-reference/")):
            return {"source": argv[-3]}, {"object": argv[-1]}
        if stage.startswith("link-pe/"):
            return {"object": argv[-1]}, {"image": next(value[5:] for value in argv if value.startswith("/out:"))}
        if stage.startswith(("exports/", "disassembly/", "inspect-arm64/", "reference-symbols/")):
            return {"input": argv[-1]}, {}
        if stage in ("compile-existing-harness", "compile-reference-harness"):
            return {"source": argv[argv.index("-c") + 1]}, {"object": argv[-1]}
        if stage.startswith("extract-reference/"):
            return {"object": argv[-2]}, {"text": argv[-1]}
        if stage.startswith("link-reference/"):
            return {"harness": argv[1], "object": argv[2], "bridge": argv[3]}, {"executable": argv[-1]}
        return {}, {}


class CampaignExperiment(inspect_ir.Experiment):
    def __init__(self, args):
        super().initialize(args.output.resolve(), args.llvm_bin.resolve(), args.lift_probe.resolve(),
                         args.producer_build_record.resolve())
        self.args = args
        self.definitions_by_tag = {}
        self.report.update(schema="forge.cpu3f-experiment.v5", definitions=[], failures=[],
                           stage_receipts=[], preparations={}, tools={}, images={},
                           generation={"tier": args.tier, "count": args.count, "seed": args.seed, "mode": args.mode},
                           capture_directory=str(self.output),
                           production_target="Windows x64 -> macOS ARM64",
                           qualification_effect="none: generated domains require explicit observation reassessment")
        self.report["producer"] = producer("campaign", self.output, revision=self.report["source_revision"],
                                           generation=self.report["generation"])
        self.recorder = CampaignCommands(self.report, self.output)
        self.images = {}
        self.reference_codes = {}

    def preparation(self, name, planned, *, error=None, blocked_by=(), status=None):
        """Record one fixed campaign boundary; execution remains with its caller."""
        attempted = [row for row in self.report["stage_receipts"] if row["stage"] in planned]
        failed = [row["stage"] for row in attempted if row["returncode"] != 0
                  or row["timed_out"] or row.get("boundary_error") or not row["started"]]
        row = {"status": status or ("not-attempted" if blocked_by else "failed" if error else "ready"),
               "stages": [item["stage"] for item in attempted],
               "not_attempted": [label for label in planned if label not in {item["stage"] for item in attempted}],
               "blocked_by": list(blocked_by)}
        if error is not None:
            row.update(reason=str(error), error_type=type(error).__name__,
                       failure_stage=failed[-1] if failed else name + "/validation")
        if blocked_by:
            row["reason"] = "unavailable prerequisite: " + ", ".join(blocked_by)
        self.report["preparations"][name] = row
        return row

    def tool(self, name):
        if name == "lift_probe":
            return self.probe
        key = "tool/" + name
        known = self.report["preparations"].get(key)
        if known is not None:
            campaign.require(known["status"] == "ready", known.get("reason", "unavailable tool: " + name))
            return Path(self.report["tools"][name]["path"])
        path = self.llvm / name if name.startswith(("llvm", "lld")) or name in ("opt", "llc", "clang++") else Path(shutil.which(name) or name)
        self.report["tools"][name] = {"path": str(path)}
        try:
            if path.is_file():
                self.report["tools"][name].update(inspect_ir.identity(path))
            version = self.run("version/" + name, "tool_identity", [path, "--version"])
            self.report["tools"][name]["version"] = version.stdout.decode()
            if path.parent == self.llvm:
                import re
                campaign.require(re.search(r"(?<![0-9.])23\.1\.5(?![0-9.])", version.stdout.decode()),
                                 "incompatible LLVM tool: " + name)
            self.preparation(key, ["version/" + name])
        except PREPARATION_ERRORS as error:
            self.preparation(key, ["version/" + name], error=error)
            raise
        return path

    def run(self, label, category, argv, data=None):
        campaign.require(data is None, "campaign execution must use bounded input batches")
        argv = [str(value) for value in argv]
        tool = CampaignCommands.command_tool(label)
        if not label.startswith("version/"):
            argv[0] = str(self.tool(tool))
        elif tool not in self.report["tools"]:
            self.report["tools"][tool] = {"path": argv[0]}
            if Path(argv[0]).is_file():
                self.report["tools"][tool].update(inspect_ir.identity(Path(argv[0])))
        if tool in self.report.get("tools", {}):
            argv[0] = self.report["tools"][tool]["path"]
        inputs, _ = CampaignCommands.command_files(label, argv)
        for path in inputs.values():
            selected = Path(path)
            if selected.is_file() and selected.is_relative_to(self.output):
                self.artifact(selected)
        started = time.monotonic()
        try:
            stdout = self.recorder.run(self.report["stage_receipts"], label, argv, timeout=45)
            return subprocess.CompletedProcess([str(value) for value in argv], 0, stdout.encode(),
                                               self.report["stage_receipts"][-1]["stderr"].encode())
        finally:
            receipt = self.report["stage_receipts"][-1]
            row = {"label": label, "argv": receipt["argv"], "exit_code": receipt["returncode"],
                   "stdout": receipt["stdout"], "stderr": receipt["stderr"], "elapsed_seconds": receipt["seconds"]}
            if receipt["timed_out"]:
                row["status"] = "timeout"
            self.report["commands"].append(row)
            self.cost(category, time.monotonic() - started)
            if label.startswith("version/"):
                failed = receipt["returncode"] != 0 or receipt["timed_out"] or receipt.get("boundary_error")
                self.preparation("tool/" + tool, [label],
                    error=ValueError(receipt["stderr"] or "tool query did not complete") if failed else None)
            # A failed stage may still produce useful partial artifacts. Keep
            # their actual identities; they never establish stage success.
            for identity in receipt["outputs"].values():
                self.artifact(Path(identity["path"]))

    def source_identities(self):
        # The existing producer validates all compiler/build inputs. This
        # consumer additionally records every direct generator/reference/helper.
        paths = campaign_evidence.source_paths()
        before = time.monotonic()
        history = History(ROOT)
        revision = history.commit("HEAD")
        originals = history.read_many(revision, sorted(paths))
        self.report["source_revision"] = revision
        self.report["source_directory"] = str(ROOT)
        self.report["working_tree_status"] = subprocess.check_output(
            ["git", "status", "--porcelain=v1", "--untracked-files=normal"], cwd=ROOT, text=True)
        self.report["sources"] = {}
        for path in sorted(paths):
            row = inspect_ir.identity(ROOT / path)
            row["matches_source_revision"] = hashlib.sha256(originals[path]).hexdigest() == row["sha256"]
            self.report["sources"][path] = row
        self.cost("source_identity", time.monotonic() - before)
        campaign.require(all(row["matches_source_revision"] for row in self.report["sources"].values()),
                         "commit campaign sources before capture; dirty source is not an applicable producer")

    def reference_runtime(self):
        runtime = self.report["reference_runtime"] = {"required_unicorn": "2.1.4", "python": platform.python_version()}
        try:
            import unicorn
            runtime.update(unicorn=unicorn.__version__, module=str(unicorn.__file__))
            campaign.require(unicorn.__version__ == "2.1.4", "campaign requires pinned Unicorn 2.1.4")
        except (ImportError, OSError, ValueError) as error:
            self.preparation("unicorn", [], error=error,
                             status="unavailable" if isinstance(error, (ImportError, OSError)) else "incompatible")
        else:
            self.preparation("unicorn", [])

    def definitions(self):
        for steps, names in ((0, tuple(campaign.pilot.FUNCTIONS)), (1, ("cpuq_sequence",)), (2, ("cpuq_sequence",))):
            for name in names:
                begin = time.monotonic()
                definition = campaign.definition(name, self.args.count, self.args.seed, self.args.mode, steps)
                self.report["definitions"].append(definition)
                self.cost("input_vector_generation", time.monotonic() - begin)
                tag = name + (f"-template-{steps}" if steps else "")
                self.definitions_by_tag[tag] = definition
                self.report["cases"].append({"name": tag, "campaign_identity": definition["identity"],
                    "template": steps, "variants": {}, "outcomes": {}, "executions": {
                        config: execution.missing(definition, "configuration not attempted", status="not-attempted")
                        for config in ("unicorn", "native-linux-x64", "forge-linux-baseline", "forge-linux-o2")}})
                for config in ("forge-macos-baseline", "forge-macos-o2"):
                    self.report["cases"][-1]["executions"][config] = execution.missing(
                        definition, "native macOS ARM64 producer unavailable on Linux")
        for key, (planned, _) in campaign_evidence.preparation_contract(self.report["cases"]).items():
            self.preparation(key, planned, status="not-attempted")["reason"] = "capture did not reach this preparation"

    def selected_specimens(self, image, exports, template):
        raw = image.read_bytes()
        layout = Layout(raw)
        pdata, size = layout.directory(3)
        campaign.require(size % 12 == 0, "malformed selected PE function table")
        entries = [struct.unpack_from("<III", raw, layout.file_offset(pdata) + at) for at in range(0, size, 12)]
        selected = []
        for case, definition in zip(self.report["cases"], self.report["definitions"]):
            if case["template"] != template:
                continue
            rva = exports[definition["name"]]
            ends = [end for start, end, _ in entries if start == rva]
            campaign.require(len(ends) == 1 and ends[0] > rva, "ambiguous selected PE function extent")
            begin = layout.file_offset(rva)
            body = raw[begin:begin + ends[0] - rva]
            campaign.require(len(body) == ends[0] - rva, "truncated selected PE body")
            code = ReferenceCode.from_image(image, rva)
            selected.append((case, rva, body, code))
        return selected

    def prepare_images(self):
        for steps in (0, 1, 2):
            planned = [f"{stage}/{steps}" for stage in ("assemble", "link-pe", "exports", "disassembly")]
            try:
                source = self.output / f"template-{steps}.s"
                source.write_text(".set COFF, 1\n" + campaign.sequence_source(steps))
                self.artifact(source)
                obj, image = self.output / f"template-{steps}.obj", self.output / f"template-{steps}.exe"
                self.run(f"assemble/{steps}", "guest_fixture_preparation",
                         [self.llvm / "llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj", source, "-o", obj])
                self.run(f"link-pe/{steps}", "guest_fixture_preparation", [self.llvm / "lld-link", "/threads:1",
                         "/nodefaultlib", "/timestamp:0", *["/export:" + name for name in campaign.pilot.FUNCTIONS],
                         "/entry:cpuq_add8", "/subsystem:console", "/out:" + str(image), obj])
                exports = self.run(f"exports/{steps}", "guest_fixture_preparation",
                                   [self.llvm / "llvm-readobj", "--coff-exports", image])
                tree = parse_readobj(exports.stdout.decode())
                names = {one(row, "Name"): number(one(row, "RVA")) for row in values(tree, "Export")}
                campaign.require(set(names) == set(campaign.pilot.FUNCTIONS), "campaign export set differs")
                if steps == 0:
                    campaign.pilot.independent_image(image.read_bytes(), "exe")
                assembly = self.run(f"disassembly/{steps}", "guest_fixture_preparation",
                                    [self.llvm / "llvm-objdump", "-d", image])
                disassembly = self.output / f"template-{steps}.disassembly.txt"
                disassembly.write_bytes(assembly.stdout)
                selected = self.selected_specimens(image, names, steps)
                self.images[steps] = (image, names)
                self.report["images"][str(steps)] = {"source": self.artifact(source), "object": self.artifact(obj),
                    "image": self.artifact(image), "disassembly": self.artifact(disassembly), "exports": names}
                for case, rva, body, code in selected:
                    case.update(entry_rva=rva, specimen_hex=body.hex(), specimen_sha256=hashlib.sha256(body).hexdigest())
                    case["outcomes"]["guest_input"] = "valid-section-local-profile"
                    self.reference_codes[case["name"]] = code
            except PREPARATION_ERRORS as error:
                self.preparation(f"specimen/{steps}", planned, error=error)
            else:
                self.preparation(f"specimen/{steps}", planned)

    def references(self):
        self.reference_runtime()
        for row, definition in zip(self.report["cases"], self.report["definitions"]):
            steps, name = row["template"], definition["name"]
            if steps not in self.images:
                row["executions"]["unicorn"] = execution.missing(definition, "selected specimen unavailable",
                    preparation=f"specimen/{steps}", status="not-attempted")
                continue
            if self.report["preparations"]["unicorn"]["status"] != "ready":
                row["executions"]["unicorn"] = execution.missing(definition,
                    self.report["preparations"]["unicorn"]["reason"], preparation="unicorn")
            else:
                row["executions"]["unicorn"] = execution.observe_reference(definition, self.reference_codes[row["name"]])
                self.cost("reference_execution", row["executions"]["unicorn"]["elapsed_seconds"])
            row["outcomes"]["reference"] = row["executions"]["unicorn"]["summary"]["status"]

    def linux_references(self):
        # Reuse the CPU.3c byte-identical SysV/Win64 bridge and scalar harness.
        harness = self.output / "reference-harness.o"
        try:
            self.run("compile-reference-harness", "reference_compilation",
                     ["g++", "-std=c++20", "-O2", "-c", ROOT / "tests/support/native_harness.cpp", "-o", harness])
        except PREPARATION_ERRORS as error:
            self.preparation("native-harness", ["compile-reference-harness"], error=error)
        else:
            self.preparation("native-harness", ["compile-reference-harness"])
        objects = {}
        for steps in (0, 1, 2):
            planned = [f"{stage}/{steps}" for stage in ("assemble-reference", "extract-reference", "reference-symbols")]
            if steps not in self.images:
                self.preparation(f"native-template/{steps}", planned, blocked_by=[f"specimen/{steps}"])
                continue
            try:
                source, obj, raw = [self.output / f"reference-template-{steps}{suffix}" for suffix in (".s", ".o", ".bin")]
                source.write_text(campaign.sequence_source(steps))
                self.artifact(source)
                self.run(f"assemble-reference/{steps}", "reference_compilation", ["as", "--64", source, "-o", obj])
                self.run(f"extract-reference/{steps}", "reference_compilation", ["objcopy", "--only-section=.text", "-O", "binary", obj, raw])
                symbols = self.run(f"reference-symbols/{steps}", "reference_compilation", ["nm", "--format=posix", "--print-size", obj])
                bodies = {}
                for line in symbols.stdout.decode().splitlines():
                    fields = line.split()
                    if fields and fields[0] in campaign.pilot.FUNCTIONS:
                        campaign.require(len(fields) == 4 and fields[1] == "T" and fields[0] not in bodies,
                                         "malformed native reference symbol")
                        at, extent = int(fields[2], 16), int(fields[3], 16)
                        bodies[fields[0]] = raw.read_bytes()[at:at + extent].hex()
                campaign.require(set(bodies) == set(campaign.pilot.FUNCTIONS), "missing native reference symbol")
                objects[steps] = (obj, bodies)
            except PREPARATION_ERRORS as error:
                self.preparation(f"native-template/{steps}", planned, error=error)
            else:
                self.preparation(f"native-template/{steps}", planned)
        for case, definition in zip(self.report["cases"], self.report["definitions"]):
            key, planned = "native/" + case["name"], ["link-reference/" + case["name"]]
            blocked = [name for name in (f"specimen/{case['template']}", "native-harness", f"native-template/{case['template']}")
                       if self.report["preparations"][name]["status"] != "ready"]
            if blocked:
                prep = self.preparation(key, planned, blocked_by=blocked)
                case["executions"]["native-linux-x64"] = execution.missing(definition, prep["reason"],
                    preparation=key, status="not-attempted")
                continue
            try:
                obj, bodies = objects[case["template"]]
                campaign.require(bodies.get(definition["name"]) == case["specimen_hex"], "native reference and PE bytes differ")
                bridge, executable = self.output / (case["name"] + "-bridge.s"), self.output / (case["name"] + "-reference")
                bridge.write_text(campaign.pilot.independent_linux_bridge(definition["name"]))
                self.artifact(bridge)
                self.run("link-reference/" + case["name"], "reference_compilation", ["g++", harness, obj, bridge, "-o", executable])
                self.preparation(key, planned)
                result = execution.observe_batches(definition, executable, plan=self.report["producer"],
                                                   configuration="native-linux-x64")
                result["executable"] = self.report["artifacts"][executable.name]
                result["object"] = self.report["artifacts"][obj.name]
                result["bridge"] = self.report["artifacts"][bridge.name]
                case["executions"]["native-linux-x64"] = result
                self.cost("native_reference_execution", sum(row["elapsed_seconds"] for row in result["batches"]))
            except PREPARATION_ERRORS as error:
                self.preparation(key, planned, error=error)
                case["executions"]["native-linux-x64"] = execution.missing(definition, str(error),
                    preparation=key, status="not-attempted")

    def compare_execution(self, label, ir, inputs, expected, *, mutation=False):
        # Called by the existing inspect_case baseline/O2 paths. Compilation is
        # once per specimen/configuration; only ordered input batches repeat.
        obj, executable = self.output / (label + ".o"), self.output / label
        self.run("codegen-linux/" + label, "native_compilation", [self.llvm / "llc", "-O=2",
                 "-mtriple=x86_64-unknown-linux-gnu", "-relocation-model=pic", "-filetype=obj", ir, "-o", obj])
        self.run("link-linux/" + label, "native_compilation",
                 [self.llvm / "clang++", self.output / "harness.o", obj, "-o", executable])
        definition = self.definitions_by_tag[label.rsplit(".", 1)[0]]
        campaign.require(inputs == definition["inputs"] and expected == definition["expected"], "variant input binding differs")
        result = execution.observe_batches(definition, executable, plan=self.report["producer"],
                                           configuration="forge-linux-" + label.rsplit(".", 1)[1].lower())
        result.update(status="matches" if result["summary"]["status"] == "complete" else result["summary"]["status"],
                      object=self.report["artifacts"][obj.name], executable=self.report["artifacts"][executable.name])
        self.cost("native_execution", sum(row["elapsed_seconds"] for row in result["batches"]))
        return result

    def targets(self):
        # Retain the rejected candidate as an attempted input, never as a
        # successful producer. The existing owner still validates the real build.
        self.report["target_selection"] = {"probe": str(self.probe), "record": str(self.producer_record)}
        try:
            if self.producer_record.is_file():
                candidate = self.output / "producer-build-attempt.json"
                candidate.write_bytes(self.producer_record.read_bytes())
                self.report["target_selection"]["record_artifact"] = self.artifact(candidate)
            self.native_tools()
            for tool in ("opt", "llc", "clang++"):
                import re
                if not re.search(r"(?<![0-9.])23\.1\.5(?![0-9.])", self.report["tools"][tool]["version"]):
                    error = ValueError("incompatible LLVM tool: " + tool)
                    self.preparation("tool/" + tool, ["version/" + tool], error=error)
                    raise error
            self.run("compile-existing-harness", "native_compilation", [self.llvm / "clang++",
                "-std=c++20", "-O2", "-c", ROOT / "tests/support/native_harness.cpp", "-o", self.output / "harness.o"])
            self.artifact(self.output / "harness.o")
        except PREPARATION_ERRORS as error:
            self.report["target_setup_failure"] = str(error)
            self.preparation("target", ["compile-existing-harness"], error=error)
        else:
            self.preparation("target", ["compile-existing-harness"])
        for case, definition in zip(self.report["cases"], self.report["definitions"]):
            tag = case["name"]
            blocked = [key for key in ("target", f"specimen/{case['template']}")
                       if self.report["preparations"][key]["status"] != "ready"]
            if blocked:
                self.preparation("lift/" + tag, ["lift/" + tag], blocked_by=blocked)
            else:
                case.update(inputs=definition["inputs"], expected=definition["expected"])
                try:
                    self.inspect_case(self.images[case["template"]][0], case)
                finally:
                    del case["inputs"], case["expected"]
                self.preparation("lift/" + tag, ["lift/" + tag],
                    error=ValueError(case["admission_failure"]) if "admission_failure" in case else None)
            for variant, configuration in (("baseline", "forge-linux-baseline"), ("O2", "forge-linux-o2")):
                key = "variant/" + tag + "/" + variant
                planned = [("verify/" if variant == "baseline" else "optimize/") + tag,
                    f"codegen-arm64/{tag}/{variant}", f"inspect-arm64/{tag}/{variant}",
                    f"codegen-linux/{tag}.{variant}", f"link-linux/{tag}.{variant}"]
                if self.report["preparations"]["lift/" + tag]["status"] != "ready":
                    prep = self.preparation(key, planned, blocked_by=["lift/" + tag])
                else:
                    failure = case["variants"].get(variant, {}).get("failure")
                    prep = self.preparation(key, planned, error=ValueError(failure) if failure else None)
                actual = case["variants"].get(variant, {}).get("linux_execution")
                case["executions"][configuration] = actual or execution.missing(definition,
                    prep.get("reason", "execution not attempted"), preparation=key, status="not-attempted")
                if actual is not None:
                    case["variants"][variant]["linux_execution"] = {"configuration": configuration}

    def retain_failures(self):
        for failure in campaign_evidence.failure_payloads(self.report):
            path = self.output / f"failure-{failure['case_name']}.json"
            path.write_bytes(campaign.canonical(failure) + b"\n")
            self.report["failures"].append(self.artifact(path))

    def reduction_control(self):
        blocked = [key for key in ("unicorn", "specimen/0") if self.report["preparations"][key]["status"] != "ready"]
        if blocked:
            self.preparation("reduction", [], blocked_by=blocked)
            return
        case = next(row for row in self.report["cases"] if row["name"] == "cpuq_alias8")
        definition = next(row for row in self.report["definitions"] if row["identity"] == case["campaign_identity"])
        # Execute a test-only semantic mutation of the exact original x86 body.
        # MOVABS R8,1<<32; XOR RAX,R8 before RET corrupts one preserved parent bit.
        original = bytes.fromhex(case["specimen_hex"])
        campaign.require(original[-1:] == b"\xc3", "alias control requires the reviewed leaf return")
        mutant = original[:-1] + bytes.fromhex("49b800000000010000004c31c0c3")
        code = ReferenceCode(0x100000, mutant, len(mutant), 0x100000)
        index = min(len(definition["inputs"]) - 1, 19)
        pair = definition["inputs"][index]
        from unicorn_reference import execute
        result = campaign.reduce_alias_input(pair, lambda a, b: execute(code, a, b).result)
        failure = {"schema": "forge.cpu3f-failure.v1", "classification": "deliberate-test-only-semantic-mutation",
                   "campaign_identity": definition["identity"], "generator": definition["generator"],
                   "original_input_index": index, "name": definition["name"], "input": pair,
                   "expected": definition["expected"][index], "initial_state": definition["initial_state"],
                   "specimen_hex": mutant.hex(), "specimen_sha256": hashlib.sha256(mutant).hexdigest(),
                   "original_specimen_hex": original.hex(), "source_revision": self.report["source_revision"],
                   "sources": self.report["sources"], "tools": self.report["tools"],
                   "outcomes": {"test-mutant-unicorn": execute(code, *pair).result},
                   "category": result["category"], "reduction": result}
        campaign.require(execution.reproduce_reference(failure) == failure["outcomes"]["test-mutant-unicorn"],
                         "independent failing-input replay changed the observed result")
        reduced = {**failure, "input": result["reduced_input"],
                   "expected": campaign.pilot.expected("cpuq_alias8", *result["reduced_input"])}
        campaign.require(execution.reproduce_reference(reduced) ^ reduced["expected"] == 1 << 32,
                         "reduced case changes mismatch category")
        path = self.output / "semantic-mutation-reduction.json"
        path.write_bytes(campaign.canonical(failure) + b"\n")
        self.report["reduction_control"] = self.artifact(path)
        self.preparation("reduction", [])

    def finish(self):
        for key, (planned, _) in campaign_evidence.preparation_contract(self.report["cases"]).items():
            row = self.report["preparations"].get(key)
            if row and row["status"] == "not-attempted" and not row["blocked_by"]:
                attempted = [item["stage"] for item in self.report["stage_receipts"] if item["stage"] in planned]
                row.update(stages=attempted, not_attempted=[label for label in planned if label not in attempted],
                           status="interrupted" if attempted else "not-attempted")
        self.report["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        sources = self.report.get("sources", {})
        self.report["source_unchanged_during_capture"] = bool(sources) and all(
            inspect_ir.identity(ROOT / path) == {key: row[key] for key in ("sha256", "bytes")}
            for path, row in sources.items())
        if sources and not self.report["source_unchanged_during_capture"]:
            self.report.update(status="failed", failure="source files changed during campaign")
        self.report["elapsed_seconds"] = time.monotonic() - self.started
        self.report["evidence_storage_bytes_without_report"] = sum(
            path.stat().st_size for path in self.output.iterdir() if path.is_file() and not path.name.endswith("checkpoint.json"))
        destination = self.output / "report.json"
        temporary = self.output / "report.json.tmp"
        raw = campaign.canonical(self.report) + b"\n"
        if len(raw) > campaign.MAX_REPORT_BYTES:
            # Preserve the actual payload for diagnosis, but never report an
            # over-budget campaign as successfully completed.
            self.report.update(status="budget-exceeded", failure="campaign report exceeds the declared 128 MiB budget")
            raw = campaign.canonical(self.report) + b"\n"
        temporary.write_bytes(raw)
        temporary.replace(destination)
        for name in ("stages-checkpoint.json", "references-checkpoint.json"):
            (self.output / name).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--llvm-bin", required=True, type=Path)
    parser.add_argument("--lift-probe", required=True, type=Path)
    parser.add_argument("--producer-build-record", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--tier", choices=campaign.TIERS, default="smoke")
    parser.add_argument("--count", type=int)
    parser.add_argument("--seed", type=lambda value: int(value, 0), required=True)
    parser.add_argument("--mode", choices=("boundary", "mixed", "randomized"), default="mixed")
    args = parser.parse_args()
    args.count = campaign.TIERS[args.tier] if args.count is None else args.count
    campaign.require(1 <= args.count <= campaign.MAX_INPUTS, "input budget must be 1..16384 per specimen")
    with native.invocation(args.output, fresh=True):
        experiment = CampaignExperiment(args)
        return run_experiment(experiment)


def run_experiment(experiment):
    try:
        campaign.require((platform.system(), platform.machine()) == ("Linux", "x86_64"),
                         "this existing supplemental producer requires Linux x64")
        experiment.source_identities()
        experiment.definitions()
        experiment.prepare_images()
        experiment.references()
        experiment.linux_references()
        try:
            (experiment.output / "references-checkpoint.json").write_bytes(campaign.canonical(experiment.report) + b"\n")
        except OSError as error:
            experiment.report["checkpoint_failure"] = {"path": "references-checkpoint.json", "reason": str(error),
                                                       "error_type": type(error).__name__}
        experiment.targets()
        experiment.retain_failures()
        try:
            experiment.reduction_control()
        except PREPARATION_ERRORS as error:
            experiment.preparation("reduction", [], error=error)
        completed = all(case["executions"][config]["summary"]["status"] == "complete"
                        for case in experiment.report["cases"] for config in
                        ("unicorn", "native-linux-x64", "forge-linux-baseline", "forge-linux-o2"))
        experiment.report["status"] = "supplemental-complete" if completed else "incomplete-or-failed"
    except KeyboardInterrupt as error:
        experiment.report.update(status="failed", failure=str(error) or "campaign interrupted")
        if hasattr(error, "batch_result"):
            experiment.report["interrupted_execution"] = error.batch_result
        raise
    except (OSError, ValueError, AssertionError, subprocess.SubprocessError) as error:
        experiment.report.update(status="failed", failure=str(error))
    finally:
        if native.unsettled():
            (experiment.output / "retirement-failure.json").write_bytes(campaign.canonical(experiment.report))
        else:
            experiment.finish()
    print(json.dumps({"status": experiment.report["status"], "report": str(experiment.output / "report.json")}))
    return int(experiment.report["status"] != "supplemental-complete")


if __name__ == "__main__":
    raise SystemExit(main())
