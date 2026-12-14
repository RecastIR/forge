"""Inspect production sequence IR and run bounded supplemental Linux comparisons.

This experiment reuses the existing fresh Unicorn helper and native scalar
harness. It emits no qualification receipts and cannot satisfy a Darwin, Windows,
Debug/Release or v3 independent-capture requirement. All references execute before
the production lift probe is invoked. The emitted ARM64 objects are not executed.
"""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[3]
SUITE = ROOT / "tests/differential"
sys.path[:0] = [str(SUITE), str(ROOT / "tests/integration"), str(ROOT / "tests/fixtures")]

from comparison import Observation, differences
from provider_pair import number, one, parse_readobj, values
from unicorn_reference import ReferenceCode, execute
import capture_producer
import test_sequence_observations as sequences


DARWIN_TRIPLE = "arm64-apple-macosx11.0.0"
DARWIN_LAYOUT = "e-m:o-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-n32:64-S128-Fn32"


def identity(path):
    data = path.read_bytes()
    return {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def validated_inputs(name):
    """Require the complete matrix and independent expectations before execution."""
    pairs = sequences.manifest_pairs(name)
    expected = [sequences.expected_projections(name, index)[projection] for index, projection in pairs]
    stream = "".join(sequences.signed_decimal(value) + "\n" for value in expected)
    if sequences.load_manifest(name)["expected"] != {"exit_code": 0, "stdout": stream, "stderr": ""}:
        raise ValueError("sequence manifest observations differ from the independent complete matrix")
    return [list(pair) for pair in pairs], expected


def validate_ir_target(text, entry_rva):
    fields = {}
    for key, pattern, expected in (
            ("target_triple", r'^target triple = "([^"]+)"$', DARWIN_TRIPLE),
            ("data_layout", r'^target datalayout = "([^"]+)"$', DARWIN_LAYOUT),
            ("source_filename", r'^source_filename = "([^"]+)"$', f"forge_{entry_rva:x}")):
        found = re.findall(pattern, text, re.M)
        if found != [expected]:
            raise ValueError("generated IR has a different or ambiguous " + key)
        fields[key] = found[0]
    if len(re.findall(r"^define [^\n]* @forge_lifted_" + f"{entry_rva:x}" + r"\(", text, re.M)) != 1:
        raise ValueError("generated IR does not define the selected entry's state adapter")
    return fields


def validate_probe(metadata, entry_rva, text):
    required = {"schema", "status", "entry_rva", "target_triple", "data_layout"}
    if not isinstance(metadata, dict) or set(metadata) != required:
        raise ValueError("probe metadata fields differ from the inspection contract")
    if metadata["schema"] != "forge.cpu3d-lift-inspection.v1" or metadata["status"] != "admitted-and-verified":
        raise ValueError("probe did not report an admitted and verified inspection")
    encoded = metadata["entry_rva"]
    if not isinstance(encoded, str) or not re.fullmatch(r"0x[0-9a-fA-F]+", encoded) or int(encoded, 16) != entry_rva:
        raise ValueError("probe metadata refers to a different selected entry RVA")
    fields = validate_ir_target(text, entry_rva)
    if any(metadata[key] != fields[key] for key in ("target_triple", "data_layout")):
        raise ValueError("probe metadata disagrees with the emitted IR target")
    return fields


def darwin_object_header(text):
    tree = parse_readobj(text)
    facts = {key: one(tree, field) for key, field in
             (("format", "Format"), ("arch", "Arch"), ("address_size", "AddressSize"))}
    if facts != {"format": "Mach-O arm64", "arch": "aarch64", "address_size": "64bit"}:
        raise ValueError("generated object is not Mach-O ARM64")
    header = one(tree, "MachHeader")
    for field, expected in (("Magic", 0xfeedfacf), ("CpuType", 0x100000c), ("FileType", 1)):
        facts[field] = number(one(header, field))
        if facts[field] != expected:
            raise ValueError("generated Mach-O object has a different " + field)
    return facts


def ir_shape(path):
    """Diagnostic counts only: no required optimization or semantic verdict."""
    text = path.read_text()
    return {"lines": len(text.splitlines()),
            **{name: len(re.findall(pattern, text, re.M)) for name, pattern in {
                "load": r"^\s+%[^=]+ = load ", "store": r"^\s+store ",
                "phi": r"^\s+%[^=]+ = phi ", "select": r"^\s+%[^=]+ = select ",
                "alloca": r"^\s+%[^=]+ = alloca ", "branches": r"^\s+br ",
                "guest_bodies": r"^define .*@forge_guest_", "freeze": r" = freeze ",
                "nsw": r"\bnsw\b", "nuw": r"\bnuw\b", "exact": r"\bexact\b",
                "inbounds": r"\binbounds\b"}.items()},
            "attributes": [line for line in text.splitlines() if line.startswith("attributes #")]}


def changed_return(text):
    """Test-only result corruption after successful production lowering."""
    wrapper = re.search(r"^define [^\n]* @forge_lifted\([^\n]*\) [^\n]*\{\n.*?^\}",
                        text, re.M | re.S)
    if wrapper is None:
        raise ValueError("cannot identify the unique scalar wrapper for the IR mutation")
    body = wrapper.group()
    pattern = r"^([ \t]*)ret i64 ([^\n]+)$"
    returns = list(re.finditer(pattern, body, re.M))
    if len(returns) != 1 or "%cpu3d_wrong_result" in text:
        raise ValueError("IR mutation requires one scalar wrapper return")
    mutated = re.sub(pattern,
        r"\1%cpu3d_wrong_result = xor i64 \2, 1\n\1ret i64 %cpu3d_wrong_result",
        body, count=1, flags=re.M)
    return text[:wrapper.start()] + mutated + text[wrapper.end():]


class Experiment:
    def __init__(self, output, llvm, probe, producer_record):
        if output.exists():
            raise ValueError("output must be a fresh directory; retain previous results separately")
        output.mkdir(parents=True)
        self.initialize(output, llvm, probe, producer_record)

    def initialize(self, output, llvm, probe, producer_record):
        self.output, self.llvm, self.probe = output, llvm, probe
        self.producer_record = producer_record
        self.started = time.monotonic()
        self.report = {
            "schema": "forge.cpu3d-ir-experiment.v1", "status": "incomplete",
            "scope": "supplemental Linux x64 production-core inspection; no native Darwin qualification",
            "host": {"system": platform.system(), "machine": platform.machine(), "release": platform.release()},
            "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "commands": [], "cases": [], "mutation_controls": [], "artifacts": {}, "cost_seconds": {},
            "outstanding": ["native macOS ARM64 baseline and O2 execution", "ordinary Debug and Release receipts",
                            "ordinary Wine reference receipts", "fresh v3 CPU.3c native captures",
                            "combined hosted named qualification acceptance"],
        }

    def cost(self, category, elapsed):
        costs = self.report["cost_seconds"]
        costs[category] = costs.get(category, 0.0) + elapsed

    def run(self, label, category, argv, data=None):
        argv = [str(value) for value in argv]
        started = time.monotonic()
        row = {"label": label, "argv": argv}
        try:
            result = subprocess.run(argv, input=data, capture_output=True, timeout=45, check=False)
            row.update(exit_code=result.returncode, stdout=result.stdout.decode(), stderr=result.stderr.decode())
        except subprocess.TimeoutExpired as error:
            row.update(status="timeout", stdout=(error.stdout or b"").decode(), stderr=(error.stderr or b"").decode())
            raise
        finally:
            row["elapsed_seconds"] = time.monotonic() - started
            self.cost(category, row["elapsed_seconds"])
            self.report["commands"].append(row)
        if result.returncode:
            raise ValueError(f"{label} failed ({result.returncode}): {row['stderr']}")
        return result

    def artifact(self, path):
        started = time.monotonic()
        item = identity(path)
        item["path"] = str(path.relative_to(self.output))
        self.report["artifacts"][item["path"]] = item
        self.cost("evidence_validation", time.monotonic() - started)
        return item

    def source_identities(self):
        started = time.monotonic()
        paths = [Path(__file__), Path(__file__).with_name("lift_probe.cpp"),
                 Path(__file__).with_name("capture_producer.py"),
                 SUITE / "fixtures/arithmetic/sequence_observations.S", SUITE / "test_sequence_observations.py",
                 SUITE / "comparison.py", ROOT / "tests/support/native_harness.cpp",
                 ROOT / "tests/integration/unicorn_reference.py", ROOT / "tests/integration/pe_layout.py",
                 ROOT / "tests/fixtures/provider_pair.py"]
        paths.extend(SUITE / "manifests" / f"arithmetic_{name}.json" for name in sequences.NAMES)
        listed = subprocess.check_output(["git", "ls-files", "compiler", "runtime/include"], cwd=ROOT, text=True)
        paths.extend(ROOT / path for path in listed.splitlines())
        self.report["sources"] = {}
        for path in sorted(set(paths)):
            relative = str(path.relative_to(ROOT))
            row = identity(path)
            committed = subprocess.run(["git", "show", "HEAD:" + relative], cwd=ROOT,
                                       capture_output=True, check=False)
            row["matches_source_revision"] = (committed.returncode == 0
                and hashlib.sha256(committed.stdout).hexdigest() == row["sha256"])
            self.report["sources"][relative] = row
        self.cost("source_identity", time.monotonic() - started)
        if not all(row["matches_source_revision"] for row in self.report["sources"].values()):
            raise ValueError("experiment inputs do not match the recorded committed revision")

    def prepare(self):
        import unicorn
        if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
            raise ValueError("supplemental execution requires Linux x64")
        if unicorn.__version__ != "2.1.4":
            raise ValueError("existing reference contract requires Unicorn 2.1.4")
        self.source_identities()
        self.report["tools"] = {}
        for name in ("llvm-mc", "lld-link", "llvm-readobj"):
            tool = self.llvm / name
            version = self.run("version/" + name, "tool_identity", [tool, "--version"])
            self.report["tools"][name] = {"path": str(tool), **identity(tool), "version": version.stdout.decode()}
        self.report["tools"]["unicorn"] = {"version": unicorn.__version__, "module": str(unicorn.__file__)}
        obj, image = self.output / "sequences.obj", self.output / "sequences.exe"
        self.run("assemble-sequences", "guest_fixture_preparation", [self.llvm / "llvm-mc",
            "-triple=x86_64-pc-windows-msvc", "-filetype=obj",
            SUITE / "fixtures/arithmetic/sequence_observations.S", "-o", obj])
        self.run("link-sequences", "guest_fixture_preparation", [self.llvm / "lld-link", "/threads:1",
            "/nodefaultlib", "/timestamp:0", "/entry:" + sequences.NAMES[0], "/subsystem:console",
            "/out:" + str(image), obj])
        export_output = self.run("read-exports", "guest_fixture_preparation",
                                [self.llvm / "llvm-readobj", "--coff-exports", image])
        tree = parse_readobj(export_output.stdout.decode())
        exports = {one(row, "Name"): number(one(row, "RVA")) for row in values(tree, "Export")}
        if set(exports) != set(sequences.NAMES) | {"sequence_stack_reload"}:
            raise ValueError("independent export inventory differs from the selected sequence bodies")
        self.artifact(obj)
        self.artifact(image)
        for name in sequences.NAMES:
            started = time.monotonic()
            inputs, expected = validated_inputs(name)
            case = {"name": name, "entry_rva": exports[name], "inputs": inputs,
                    "expected": expected, "outcomes": {"guest_input": "valid-section-local-profile"}, "variants": {}}
            self.cost("input_vector_generation", time.monotonic() - started)
            self.report["cases"].append(case)
            code = ReferenceCode.from_image(image, exports[name])
            case["reference_code"] = {"address": code.address, "entry": code.entry, "memory_size": code.memory_size,
                "section_sha256": hashlib.sha256(code.contents).hexdigest(), "section_bytes": len(code.contents),
                "incoming_flags": 2, "instruction_limit": 1000}
            started = time.monotonic()
            observations = []
            try:
                for a, b in inputs:
                    observation = execute(code, a, b, instruction_limit=1000)
                    observations.append({"result": observation.result, "rip": observation.rip, "rsp": observation.rsp})
                case["reference"] = observations
                case["outcomes"]["reference"] = "agrees" if [row["result"] for row in observations] == expected else "mismatch"
            except (AssertionError, ValueError) as error:
                case["reference"] = observations
                case["outcomes"]["reference"] = "failed"
                case["reference_failure"] = str(error)
            finally:
                self.cost("reference_execution", time.monotonic() - started)
        return image

    def native_tools(self):
        # A missing producer or target tool cannot erase the completed references.
        started = time.monotonic()
        raw_record = self.producer_record.read_bytes()
        producer = capture_producer.validate_record(json.loads(raw_record), self.probe)
        if Path(producer["compiler"]["path"]) != self.llvm / "clang++":
            raise ValueError("producer and inspection selected different LLVM installations")
        retained = self.output / "producer-build-record.json"
        retained.write_bytes(raw_record)
        self.report["producer_build"] = {"record": self.artifact(retained),
            "source_revision": producer["source_revision"], "validation": "current-committed-inputs-and-artifacts-match"}
        for command in producer["commands"]:
            for stream in ("stdout", "stderr"):
                retained = self.output / ("producer-" + command["label"] + "." + stream)
                retained.write_bytes(Path(command[stream]["path"]).read_bytes())
                self.artifact(retained)
        retained = self.output / "producer-CMakeCache.txt"
        retained.write_bytes(Path(producer["configuration"]["path"]).read_bytes())
        self.artifact(retained)
        self.cost("producer_validation", time.monotonic() - started)
        for name in ("opt", "llc", "clang++"):
            tool = self.llvm / name
            version = self.run("version/" + name, "tool_identity", [tool, "--version"])
            self.report["tools"][name] = {"path": str(tool), **identity(tool), "version": version.stdout.decode()}
        self.report["tools"]["lift_probe"] = {"path": str(self.probe), **identity(self.probe)}

    def compare_execution(self, label, ir, inputs, expected, *, mutation=False):
        obj, executable = self.output / (label + ".o"), self.output / label
        prefix = "mutation_" if mutation else ""
        self.run("codegen-linux/" + label, prefix + "native_compilation", [self.llvm / "llc", "-O=2",
            "-mtriple=x86_64-unknown-linux-gnu", "-relocation-model=pic", "-filetype=obj", ir, "-o", obj])
        self.run("link-linux/" + label, prefix + "native_compilation", [self.llvm / "clang++",
            self.output / "harness.o", obj, "-o", executable])
        stdin = "".join(f"{a:x} {b:x}\n" for a, b in inputs)
        result = self.run("execute-linux/" + label, prefix + "native_execution", [executable], stdin.encode())
        started = time.monotonic()
        expected_stream = "".join(f"{value:x}\n" for value in expected).encode()
        errors = differences(Observation(0, expected_stream, b""),
                             Observation(result.returncode, result.stdout, result.stderr))
        actual = [int(line, 16) for line in result.stdout.decode().splitlines()]
        if mutation:
            passed = (actual == [value ^ 1 for value in expected]
                      and len(errors) == 1 and errors[0]["field"] == "stdout")
        else:
            passed = not errors
        self.cost(prefix + "comparison", time.monotonic() - started)
        return {"status": ("detected-semantic-mismatch" if mutation else "matches") if passed else "failed",
                "stdin": stdin, "stdout": result.stdout.decode(), "stderr": result.stderr.decode(),
                "exit_code": result.returncode, "comparison_errors": errors,
                "object": self.artifact(obj), "executable": self.artifact(executable)}

    def inspect_case(self, image, case):
        name = case["name"]
        baseline, optimized = [self.output / (name + suffix) for suffix in (".baseline.ll", ".O2.ll")]
        try:
            admitted = self.run("lift/" + name, "translation",
                                [self.probe, image, f"{case['entry_rva']:x}", baseline])
            case["production_lift"] = json.loads(admitted.stdout)
            case["ir_identity"] = validate_probe(case["production_lift"], case["entry_rva"], baseline.read_text())
            case["baseline_ir"] = self.artifact(baseline)
            case["outcomes"]["admission"] = "succeeds"
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            case["outcomes"]["admission"] = "failed"
            case["admission_failure"] = str(error)
            return
        for variant, path in (("baseline", baseline), ("O2", optimized)):
            record = case["variants"][variant] = {"status": "incomplete"}
            try:
                if variant == "baseline":
                    self.run("verify/" + name, "llvm_verification_optimization", [self.llvm / "opt",
                        "-passes=verify", "-disable-output", baseline])
                else:
                    self.run("optimize/" + name, "llvm_verification_optimization", [self.llvm / "opt", "-S",
                        "-passes=verify,default<O2>,verify", baseline, "-o", path])
                record.update(verification="succeeds", ir=self.artifact(path), shape=ir_shape(path),
                              target=validate_ir_target(path.read_text(), case["entry_rva"]))
                arm = self.output / (name + "." + variant + ".arm64.o")
                self.run("codegen-arm64/" + name + "/" + variant, "arm64_object_generation",
                    [self.llvm / "llc", "-O=2", "-filetype=obj", path, "-o", arm])
                record["darwin_object"] = self.artifact(arm)
                inspected = self.run("inspect-arm64/" + name + "/" + variant, "evidence_validation",
                    [self.llvm / "llvm-readobj", "--file-header", arm])
                record["darwin_object_header"] = darwin_object_header(inspected.stdout.decode())
                record["darwin_execution"] = "not-run"
                record["linux_execution"] = self.compare_execution(name + "." + variant, path,
                    case["inputs"], case["expected"])
                record["status"] = record["linux_execution"]["status"]
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                record.update(status="failed", failure=str(error))

    def mutation(self, case):
        name = case["name"]
        baseline = self.output / (name + ".baseline.ll")
        if not baseline.exists():
            self.report["mutation_controls"].append({"case": name, "status": "not-attempted",
                "reason": "no successfully produced baseline IR"})
            return
        mutant = self.output / "wrong-result.baseline.ll"
        mutant.write_text(changed_return(baseline.read_text()))
        for variant in ("baseline", "O2"):
            row = {"case": name, "variant": variant, "kind": "test-only-lowered-ir-result-xor-1"}
            self.report["mutation_controls"].append(row)
            path = mutant if variant == "baseline" else self.output / "wrong-result.O2.ll"
            try:
                if variant == "baseline":
                    self.run("verify-mutated-ir", "mutation_verification", [self.llvm / "opt",
                             "-passes=verify", "-disable-output", path])
                else:
                    self.run("optimize-mutated-ir", "mutation_verification", [self.llvm / "opt", "-S",
                             "-passes=verify,default<O2>,verify", mutant, "-o", path])
                row["verification"] = "succeeds"
                row["ir"] = self.artifact(path)
                row["execution"] = self.compare_execution("wrong-result." + variant, path,
                    case["inputs"], case["expected"], mutation=True)
                row["status"] = row["execution"]["status"]
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                row.update(status="failed", failure=str(error))

    def finish(self):
        sources = self.report.get("sources", {})
        unchanged = all(identity(ROOT / path) == {key: row[key] for key in ("sha256", "bytes")}
                        for path, row in sources.items())
        self.report["source_unchanged_during_capture"] = bool(sources) and unchanged
        if sources and not unchanged:
            self.report.update(status="failed", failure="source files changed during experiment")
        self.report["elapsed_seconds"] = time.monotonic() - self.started
        self.report["evidence_storage_bytes_without_report"] = sum(path.stat().st_size
            for path in self.output.iterdir() if path.is_file() and path.name != "report.json")
        (self.output / "report.json").write_text(json.dumps(self.report, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--llvm-bin", required=True, type=Path)
    parser.add_argument("--lift-probe", required=True, type=Path)
    parser.add_argument("--producer-build-record", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    experiment = Experiment(args.output.resolve(), args.llvm_bin.resolve(), args.lift_probe.resolve(),
                            args.producer_build_record.resolve())
    try:
        image = experiment.prepare()
        # Preparation finishes every independent reference before reading the probe
        # or querying any tool required only by native production.
        experiment.native_tools()
        experiment.run("compile-existing-harness", "native_compilation", [experiment.llvm / "clang++",
            "-std=c++20", "-O2", "-c", ROOT / "tests/support/native_harness.cpp",
            "-o", experiment.output / "harness.o"])
        for case in experiment.report["cases"]:
            experiment.inspect_case(image, case)
        experiment.mutation(experiment.report["cases"][0])
        success = all(case["outcomes"].get("reference") == "agrees"
            and case["outcomes"].get("admission") == "succeeds"
            and set(case["variants"]) == {"baseline", "O2"}
            and all(row["status"] == "matches" for row in case["variants"].values())
            for case in experiment.report["cases"])
        success = success and len(experiment.report["mutation_controls"]) == 2 and all(
            row["status"] == "detected-semantic-mismatch" for row in experiment.report["mutation_controls"])
        experiment.report["status"] = "passed" if success else "failed"
    except (OSError, ValueError, AssertionError, subprocess.SubprocessError) as error:
        experiment.report.update(status="failed", failure=str(error))
    finally:
        experiment.finish()
    print(json.dumps({"status": experiment.report["status"], "cases": len(experiment.report["cases"]),
                      "report": str(experiment.output / "report.json")}))
    return int(experiment.report["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
