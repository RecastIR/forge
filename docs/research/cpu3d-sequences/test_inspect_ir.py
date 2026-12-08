"""Hermetic false-pass controls for the optional CPU.3d inspection capture."""

import copy
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import capture_producer
import inspect_ir


IR = ('source_filename = "forge_1000"\n'
      f'target datalayout = "{inspect_ir.DARWIN_LAYOUT}"\n'
      f'target triple = "{inspect_ir.DARWIN_TRIPLE}"\n'
      'define void @forge_lifted_1000(ptr %state) {\n  ret void\n}\n')
PROBE = {"schema": "forge.cpu3d-lift-inspection.v1", "status": "admitted-and-verified",
         "entry_rva": "0x1000", "target_triple": inspect_ir.DARWIN_TRIPLE,
         "data_layout": inspect_ir.DARWIN_LAYOUT}
OBJECT = """File: example.o
Format: Mach-O arm64
Arch: aarch64
AddressSize: 64bit
MachHeader {
  Magic: Magic64 (0xFEEDFACF)
  CpuType: Arm64 (0x100000C)
  FileType: Relocatable (0x1)
}
"""


class InspectionContracts(unittest.TestCase):
    def test_complete_matrix_and_independent_observations(self):
        total = 0
        for name in inspect_ir.sequences.NAMES:
            inputs, expected = inspect_ir.validated_inputs(name)
            self.assertEqual(len(inputs), inspect_ir.sequences.vector_count(name) * 4)
            self.assertEqual(len(inputs), len(expected))
            total += len(inputs)
        self.assertEqual(total, 200)

    def test_incomplete_nonfirst_manifest_cannot_pass_vacuously(self):
        name = inspect_ir.sequences.NAMES[1]
        original = inspect_ir.sequences.load_manifest(name)
        for arguments in ([], original["args"][:-2], original["args"] + ["0"],
                          original["args"][2:] + original["args"][:2]):
            changed = {**original, "args": arguments}
            with self.subTest(arguments=arguments), patch.object(inspect_ir.sequences, "load_manifest", return_value=changed):
                with self.assertRaisesRegex(ValueError, "complete ordered|unpaired"):
                    inspect_ir.validated_inputs(name)

    def test_expected_stream_must_match_independent_projection_formulas(self):
        name = inspect_ir.sequences.NAMES[1]
        changed = copy.deepcopy(inspect_ir.sequences.load_manifest(name))
        changed["expected"]["stdout"] = "0\n" * (inspect_ir.sequences.vector_count(name) * 4)
        with patch.object(inspect_ir.sequences, "load_manifest", return_value=changed):
            with self.assertRaisesRegex(ValueError, "independent complete matrix"):
                inspect_ir.validated_inputs(name)

    def test_probe_json_is_bound_to_entry_and_actual_ir(self):
        self.assertEqual(inspect_ir.validate_probe(PROBE, 0x1000, IR)["source_filename"], "forge_1000")
        mutations = (dict(schema="wrong"), dict(status="rejected"), dict(entry_rva="0x1001"),
                     dict(entry_rva=4096), dict(target_triple="x86_64-unknown-linux-gnu"),
                     dict(data_layout="e"), dict(extra="unexpected"))
        for fields in mutations:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                inspect_ir.validate_probe({**PROBE, **fields}, 0x1000, IR)
        for text in (IR.replace(inspect_ir.DARWIN_TRIPLE, "x86_64-unknown-linux-gnu"),
                     IR.replace(inspect_ir.DARWIN_LAYOUT, "e"), IR.replace("forge_1000", "forge_1001"),
                     IR.replace("forge_lifted_1000", "forge_lifted_1001"), IR + 'target triple = "duplicate"\n'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                inspect_ir.validate_probe(PROBE, 0x1000, text)

    def test_object_must_be_macho_arm64_relocatable(self):
        self.assertEqual(inspect_ir.darwin_object_header(OBJECT)["CpuType"], 0x100000c)
        for before, after in (("Mach-O arm64", "elf64-x86-64"), ("aarch64", "x86_64"),
                              ("64bit", "32bit"), ("0x100000C", "0x1000007"),
                              ("0xFEEDFACF", "0xFEEDFACE"), ("Relocatable (0x1)", "Executable (0x2)")):
            with self.subTest(before=before), self.assertRaises(ValueError):
                inspect_ir.darwin_object_header(OBJECT.replace(before, after))


class ProducerContracts(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="forge-cpu3d-producer-control-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for name in ("compiler/sample.cpp", "docs/research/cpu3d-sequences/lift_probe.cpp",
                     "docs/research/cpu3d-sequences/capture_producer.py"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("committed input\n")
        self.git("init", "-q")
        self.git("add", "compiler", "docs")
        self.git("-c", "user.name=CPU.3d test", "-c", "user.email=cpu3d@example.invalid", "commit", "-qm", "inputs")
        before = capture_producer.sources(self.root)
        self.record = {"schema": "forge.cpu3d-probe-build.v1", "status": "passed", "llvm_rtti": "NO",
                       "source_revision": self.git("rev-parse", "HEAD").strip(), "sources_before": before,
                       "sources_after": copy.deepcopy(before), "commands": []}
        for name, relative in (("cmake", "tools/cmake"), ("compiler", "llvm/bin/clang++"),
                               ("llvm_config", "llvm/bin/llvm-config"), ("core_archive", "build/libforge_core.a"),
                               ("configuration", "build/CMakeCache.txt"), ("probe", "build/lift_probe")):
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name + "\n")
            self.record[name] = {"path": str(path), **capture_producer.identity(path)}
        build, llvm = self.root / "build", self.root / "llvm"
        configure = [self.record["cmake"]["path"], "-S", str(self.root), "-B", str(build),
            "-DFORGE_BUILD_CLI=OFF", "-DBUILD_TESTING=OFF", "-DCMAKE_BUILD_TYPE=Debug",
            "-DLLVM_DIR=" + str(llvm / "lib/cmake/llvm"), "-DCMAKE_C_COMPILER=" + str(llvm / "bin/clang"),
            "-DCMAKE_CXX_COMPILER=" + str(llvm / "bin/clang++"), "-DCMAKE_CXX_FLAGS=-fno-rtti"]
        commands = (("configure", configure), ("build-core", [self.record["cmake"]["path"], "--build", str(build),
            "--target", "forge_core", "--parallel", "2"]), ("link-probe", [self.record["compiler"]["path"],
            str(self.root / "docs/research/cpu3d-sequences/lift_probe.cpp"), self.record["core_archive"]["path"],
            "-o", self.record["probe"]["path"]]))
        for label, argv in commands:
            row = {"label": label, "argv": argv, "exit_code": 0}
            for stream in ("stdout", "stderr"):
                path = build / (label + "." + stream)
                path.write_text(label + "/" + stream + "\n")
                row[stream] = {"path": str(path), **capture_producer.identity(path)}
            self.record["commands"].append(row)
        self.probe = Path(self.record["probe"]["path"])

    def git(self, *arguments):
        return subprocess.check_output(["git", *arguments], cwd=self.root, text=True, stderr=subprocess.PIPE)

    def test_matching_committed_inputs_artifacts_and_commands(self):
        self.assertIs(capture_producer.validate_record(self.record, self.probe, self.root), self.record)

    def test_stale_compiler_source_and_revision_are_rejected(self):
        path = self.root / "compiler/sample.cpp"
        path.write_text("changed compiler source\n")
        with self.assertRaisesRegex(ValueError, "source snapshot"):
            capture_producer.validate_record(self.record, self.probe, self.root)
        self.record["sources_before"] = capture_producer.sources(self.root)
        self.record["sources_after"] = copy.deepcopy(self.record["sources_before"])
        with self.assertRaisesRegex(ValueError, "recorded committed revision"):
            capture_producer.validate_record(self.record, self.probe, self.root)

    def test_stale_tool_archive_probe_cache_and_logs_are_rejected(self):
        items = [self.record[key] for key in ("compiler", "core_archive", "probe", "configuration")]
        items.append(self.record["commands"][1]["stdout"])
        for item in items:
            path = Path(item["path"])
            original = path.read_bytes()
            path.write_bytes(original + b"stale")
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "identity differs"):
                capture_producer.validate_record(self.record, self.probe, self.root)
            path.write_bytes(original)

    def test_command_must_bind_core_build_and_probe_link(self):
        changed = copy.deepcopy(self.record)
        changed["commands"][0]["argv"][2] = "/different/source"
        with self.assertRaisesRegex(ValueError, "configuration is not bound"):
            capture_producer.validate_record(changed, self.probe, self.root)
        changed = copy.deepcopy(self.record)
        changed["commands"][-1]["argv"][2] = "/different/core.a"
        with self.assertRaisesRegex(ValueError, "probe link is not bound"):
            capture_producer.validate_record(changed, self.probe, self.root)


if __name__ == "__main__":
    unittest.main()
