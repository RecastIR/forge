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
import struct
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "tests/differential"), str(ROOT / "tests/integration"),
               str(ROOT / "docs/research/cpu3d-sequences"), str(ROOT / "docs/research")]
import campaign
import campaign_execution as execution
import campaign_evidence
import inspect_ir
from evidence_revisions import History
from pe_layout import Layout
from provider_pair import number, one, parse_readobj, values
from unicorn_reference import ReferenceCode
from memory_events import Recorder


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
        super().__init__(args.output.resolve(), args.llvm_bin.resolve(), args.lift_probe.resolve(),
                         args.producer_build_record.resolve())
        self.args = args
        self.definitions_by_tag = {}
        self.report.update(schema="forge.cpu3f-experiment.v1", definitions=[], failures=[],
                           stage_receipts=[],
                           generation={"tier": args.tier, "count": args.count, "seed": args.seed, "mode": args.mode},
                           production_target="Windows x64 -> macOS ARM64",
                           qualification_effect="none: generated domains require explicit observation reassessment")
        self.recorder = CampaignCommands(self.report, self.output)

    def run(self, label, category, argv, data=None):
        campaign.require(data is None, "campaign execution must use bounded input batches")
        argv = [str(value) for value in argv]
        tool = CampaignCommands.command_tool(label)
        if tool in self.report.get("tools", {}):
            argv[0] = self.report["tools"][tool]["path"]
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
        import unicorn
        self.report["reference_runtime"] = {"unicorn": unicorn.__version__, "python": platform.python_version()}
        campaign.require(unicorn.__version__ == "2.1.4", "campaign requires pinned Unicorn 2.1.4")

    def prepare_images(self):
        self.source_identities()
        self.report["tools"] = {}
        for name in ("llvm-mc", "lld-link", "llvm-readobj", "llvm-objdump", "objcopy", "as", "nm", "g++"):
            import shutil
            tool = self.llvm / name if name.startswith(("llvm", "lld")) else Path(shutil.which(name) or name)
            version = self.run("version/" + name, "tool_identity", [tool, "--version"])
            if name.startswith(("llvm", "lld")):
                campaign.require("23.1.5" in version.stdout.decode(), "incompatible LLVM tool: " + name)
            self.report["tools"][name] = {"path": str(tool), **inspect_ir.identity(tool), "version": version.stdout.decode()}
        self.images = {}
        self.report["images"] = {}
        for steps in (0, 1, 2):
            source = self.output / f"template-{steps}.s"
            source.write_text(".set COFF, 1\n" + campaign.sequence_source(steps))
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
                # Reuse the frozen independent profile, including exact bodies.
                campaign.pilot.independent_image(image.read_bytes(), "exe")
            assembly = self.run(f"disassembly/{steps}", "guest_fixture_preparation",
                                [self.llvm / "llvm-objdump", "-d", image])
            disassembly = self.output / f"template-{steps}.disassembly.txt"
            disassembly.write_bytes(assembly.stdout)
            self.images[steps] = (image, names)
            self.report["images"][str(steps)] = {"source": self.artifact(source), "object": self.artifact(obj),
                "image": self.artifact(image), "disassembly": self.artifact(disassembly), "exports": names}

    def references(self):
        for steps, names in ((0, tuple(campaign.pilot.FUNCTIONS)), (1, ("cpuq_sequence",)), (2, ("cpuq_sequence",))):
            image, exports = self.images[steps]
            for name in names:
                begin = time.monotonic()
                definition = campaign.definition(name, self.args.count, self.args.seed, self.args.mode, steps)
                self.report["definitions"].append(definition)
                self.cost("input_vector_generation", time.monotonic() - begin)
                tag = name + (f"-template-{steps}" if steps else "")
                self.definitions_by_tag[tag] = definition
                code = ReferenceCode.from_image(image, exports[name])
                layout = Layout(image.read_bytes())
                pdata, size = layout.directory(3)
                raw = image.read_bytes()
                entries = [struct.unpack_from("<III", raw, layout.file_offset(pdata) + at) for at in range(0, size, 12)]
                end = next(end for start, end, _ in entries if start == exports[name])
                body = raw[layout.file_offset(exports[name]):layout.file_offset(exports[name]) + end - exports[name]]
                row = {"name": tag, "campaign_identity": definition["identity"], "entry_rva": exports[name],
                       "inputs": definition["inputs"], "expected": definition["expected"], "variants": {},
                       "template": steps, "specimen_hex": body.hex(), "specimen_sha256": hashlib.sha256(body).hexdigest(),
                       "outcomes": {"guest_input": "valid-section-local-profile"}, "executions": {}}
                self.report["cases"].append(row)
                row["executions"]["unicorn"] = execution.observe_reference(definition, code)
                self.cost("reference_execution", row["executions"]["unicorn"]["elapsed_seconds"])
                row["outcomes"]["reference"] = row["executions"]["unicorn"]["summary"]["status"]
                for config in ("forge-macos-baseline", "forge-macos-o2"):
                    row["executions"][config] = execution.missing(definition, "native macOS ARM64 producer unavailable on Linux")

    def linux_references(self):
        # Reuse the CPU.3c byte-identical SysV/Win64 bridge and scalar harness.
        harness = self.output / "reference-harness.o"
        self.run("compile-reference-harness", "reference_compilation",
                 ["g++", "-std=c++20", "-O2", "-c", ROOT / "tests/support/native_harness.cpp", "-o", harness])
        self.artifact(harness)
        objects = {}
        for steps in self.images:
            source, obj, raw = [self.output / f"reference-template-{steps}{suffix}" for suffix in (".s", ".o", ".bin")]
            source.write_text(campaign.sequence_source(steps))
            self.run(f"assemble-reference/{steps}", "reference_compilation", ["as", "--64", source, "-o", obj])
            self.run(f"extract-reference/{steps}", "reference_compilation", ["objcopy", "--only-section=.text", "-O", "binary", obj, raw])
            symbols = self.run(f"reference-symbols/{steps}", "reference_compilation", ["nm", "--format=posix", "--print-size", obj])
            bodies = {}
            for line in symbols.stdout.decode().splitlines():
                fields = line.split()
                if fields[0] in campaign.pilot.FUNCTIONS:
                    at, extent = int(fields[2], 16), int(fields[3], 16)
                    bodies[fields[0]] = raw.read_bytes()[at:at + extent].hex()
            objects[steps] = (obj, bodies)
            for path in (source, obj, raw):
                self.artifact(path)
        for case, definition in zip(self.report["cases"], self.report["definitions"]):
            obj, bodies = objects[case["template"]]
            campaign.require(bodies[definition["name"]] == case["specimen_hex"], "native reference and PE bytes differ")
            bridge, executable = self.output / (case["name"] + "-bridge.s"), self.output / (case["name"] + "-reference")
            bridge.write_text(campaign.pilot.independent_linux_bridge(definition["name"]))
            try:
                self.run("link-reference/" + case["name"], "reference_compilation", ["g++", harness, obj, bridge, "-o", executable])
                result = execution.observe_batches(definition, executable)
                result["executable"] = self.artifact(executable)
                result["object"] = self.artifact(obj)
                result["bridge"] = self.artifact(bridge)
                case["executions"]["native-linux-x64"] = result
                self.cost("native_reference_execution", sum(row["elapsed_seconds"] for row in result["batches"]))
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                case["executions"]["native-linux-x64"] = execution.missing(definition, str(error))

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
        result = execution.observe_batches(definition, executable)
        result.update(status="matches" if result["summary"]["status"] == "complete" else result["summary"]["status"],
                      object=self.artifact(obj), executable=self.artifact(executable))
        self.cost("native_execution", sum(row["elapsed_seconds"] for row in result["batches"]))
        return result

    def targets(self):
        try:
            self.native_tools()
            self.run("compile-existing-harness", "native_compilation", [self.llvm / "clang++",
                "-std=c++20", "-O2", "-c", ROOT / "tests/support/native_harness.cpp", "-o", self.output / "harness.o"])
            self.artifact(self.output / "harness.o")
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            self.report["target_setup_failure"] = str(error)
        for case, definition in zip(self.report["cases"], self.report["definitions"]):
            if "target_setup_failure" not in self.report:
                self.inspect_case(self.images[case["template"]][0], case)
            for variant, configuration in (("baseline", "forge-linux-baseline"), ("O2", "forge-linux-o2")):
                actual = case["variants"].get(variant, {}).get("linux_execution")
                case["executions"][configuration] = actual or execution.missing(definition,
                    self.report.get("target_setup_failure", case["variants"].get(variant, {}).get("failure", "translation failed")))
                if actual is not None:
                    case["variants"][variant]["linux_execution"] = {"configuration": configuration}
            # The definition is the sole retained input/oracle payload. The
            # existing inspection caller borrowed these lists during generation.
            del case["inputs"], case["expected"]

    def retain_failures(self):
        for failure in campaign_evidence.failure_payloads(self.report):
            path = self.output / f"failure-{failure['case_name']}.json"
            path.write_bytes(campaign.canonical(failure) + b"\n")
            self.report["failures"].append(self.artifact(path))

    def reduction_control(self):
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

    def finish(self):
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
    experiment = CampaignExperiment(args)
    try:
        campaign.require((platform.system(), platform.machine()) == ("Linux", "x86_64"),
                         "this existing supplemental producer requires Linux x64")
        experiment.prepare_images()
        experiment.references()
        experiment.linux_references()
        (experiment.output / "references-checkpoint.json").write_bytes(campaign.canonical(experiment.report) + b"\n")
        experiment.targets()
        experiment.retain_failures()
        experiment.reduction_control()
        completed = all(case["executions"][config]["summary"]["status"] == "complete"
                        for case in experiment.report["cases"] for config in
                        ("unicorn", "native-linux-x64", "forge-linux-baseline", "forge-linux-o2"))
        experiment.report["status"] = "supplemental-complete" if completed else "incomplete-or-failed"
    except (OSError, ValueError, AssertionError, subprocess.SubprocessError) as error:
        experiment.report.update(status="failed", failure=str(error))
    finally:
        experiment.finish()
    print(json.dumps({"status": experiment.report["status"], "report": str(experiment.output / "report.json")}))
    return int(experiment.report["status"] != "supplemental-complete")


if __name__ == "__main__":
    raise SystemExit(main())
