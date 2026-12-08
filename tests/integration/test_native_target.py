"""Inspect real cross-compiled native products; no target program is executed."""
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest


DRIVER, CLANG, AR, ROOT, GENERATED = map(Path, sys.argv[1:])
DARWIN = "arm64-apple-macosx11.0.0"
SYMBOLS = {"runtime": "forge_runtime_native_contract", "startup": "forge_startup_native_contract"}


class NativeTargetAdmission(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="forge native archive ")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)

    def tool(self, *arguments):
        result = subprocess.run(arguments, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0,
                         f"tool failed: {arguments!r}\n{result.stdout}\n{result.stderr}")
        return result

    def compile(self, name, role="runtime", target=DARWIN, *, text=None, flags=(),
                generated=GENERATED, language="c"):
        source = ROOT / ("runtime/src/native_contract.cpp" if language == "c++"
                         else "compiler/probes/native_contract.c")
        if text is not None:
            source = self.directory / f"{name}.{'cpp' if language == 'c++' else 'c'}"
            source.write_text(text)
        output = self.directory / f"{name}.o"
        standard = "-std=c++20" if language == "c++" else "-std=c11"
        # Only compiler-provided C headers are needed by this freestanding ABI
        # record; do not require a cross-target C++ standard-library installation.
        headers = ["-nostdinc++"] if language == "c++" else []
        self.tool(CLANG, f"--target={target}", standard, *headers, "-ffreestanding", "-fno-lto",
                  "-I", generated, "-I", ROOT / "runtime/include", "-I", ROOT / "runtime/src",
                  f"-DFORGE_NATIVE_CONTRACT_SYMBOL={SYMBOLS[role]}", *flags,
                  "-c", source, "-o", output)
        return output

    def archive(self, name, *members, thin=False):
        output = self.directory / f"{name}.a"
        options = ["--format=gnu", "rcsT"] if thin else ["rcs"]
        self.tool(AR, *options, output, *members)
        return output

    def admitted(self, archive, role="runtime", deployment=11 << 16):
        result = self.tool(DRIVER, "--archive", role, archive)
        self.assertEqual(int(result.stdout.strip()), deployment)

    def rejected(self, archive, role="runtime"):
        result = subprocess.run([DRIVER, "--archive", role, archive],
                                capture_output=True, text=True, timeout=30)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("NATIVE_ARTIFACT_INCOMPATIBLE", result.stdout + result.stderr)

    def object_rejected(self, path):
        result = subprocess.run([DRIVER, "--object", path],
                                capture_output=True, text=True, timeout=30)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("NATIVE_CODEGEN_FAILED", result.stdout + result.stderr)

    def load_commands(self, data):
        # Bound every edit to an inspected little-endian Mach-O64 command table.
        self.assertGreaterEqual(len(data), 32)
        self.assertEqual(struct.unpack_from("<I", data)[0], 0xFEEDFACF)
        count, size = struct.unpack_from("<II", data, 16)
        end = 32 + size
        self.assertLessEqual(end, len(data))
        self.assertLessEqual(count, size // 8)
        offset = 32
        commands = []
        for _ in range(count):
            self.assertLessEqual(offset + 8, end)
            command, length = struct.unpack_from("<II", data, offset)
            self.assertGreaterEqual(length, 8)
            self.assertLessEqual(offset + length, end)
            commands.append((offset, command, length))
            offset += length
        self.assertEqual(offset, end)
        return commands

    def test_correct_archive_roles(self):
        for role in SYMBOLS:
            for language in ("c", "c++"):
                with self.subTest(role=role, language=language):
                    name = f"{role}-{language}"
                    archive = self.archive(name, self.compile(name, role, language=language))
                    self.admitted(archive, role)

    def test_swapped_archive_roles(self):
        for role in SYMBOLS:
            with self.subTest(role=role):
                archive = self.archive(role, self.compile(role, role))
                wrong = "startup" if role == "runtime" else "runtime"
                self.rejected(archive, wrong)

    def test_missing_contract(self):
        member = self.compile("ordinary", text="int fixture_value = 42;\n")
        self.rejected(self.archive("missing", member))

    def test_duplicate_contract_members(self):
        original = self.compile("original")
        duplicate = self.directory / "duplicate.o"
        shutil.copyfile(original, duplicate)
        self.rejected(self.archive("duplicate", original, duplicate))

    def test_incompatible_native_layout(self):
        for language in ("c", "c++"):
            with self.subTest(language=language):
                name = f"packed-{language}"
                packed = self.compile(name, flags=["-fpack-struct=1"], language=language)
                self.rejected(self.archive(name, packed))

    def test_wrong_architecture_format_or_platform(self):
        targets = ("x86_64-apple-macosx11.0.0", "aarch64-unknown-linux-gnu",
                   "x86_64-pc-windows-msvc", "arm64-apple-ios15.0.0",
                   "arm64_32-apple-watchos6.0.0")
        for index, target in enumerate(targets):
            with self.subTest(target=target):
                name = f"wrong-{index}"
                self.rejected(self.archive(name, self.compile(name, target=target)))

    def test_foreign_member_cannot_hide_behind_valid_contract(self):
        contract = self.compile("contract")
        foreign = self.compile("foreign", target="aarch64-unknown-linux-gnu",
                               text="int foreign_value = 7;\n")
        self.rejected(self.archive("mixed", contract, foreign))

    def test_rejects_non_archive_and_thin_archive(self):
        contract = self.compile("contract")
        self.rejected(contract)
        self.rejected(self.archive("thin", contract, thin=True))

    def test_truncated_object_and_archive(self):
        contract = self.compile("contract")
        archive = self.archive("original", contract)
        truncated_archive = self.directory / "truncated.a"
        truncated_archive.write_bytes(archive.read_bytes()[:20])
        self.rejected(truncated_archive)
        truncated_object = self.directory / "truncated.o"
        truncated_object.write_bytes(contract.read_bytes()[:32])
        # No symbol table is needed to retain a malformed member for inspection.
        malformed = self.directory / "malformed-member.a"
        self.tool(AR, "--format=gnu", "rcS", malformed, truncated_object)
        self.rejected(malformed)

    def test_wrong_contract_size(self):
        source = (ROOT / "runtime/src/native_contract.h").read_text()
        old = "sizeof(FORGE_NATIVE_CONTRACT_SYMBOL);"
        self.assertEqual(source.count(old), 1)
        source = source.replace(old, "sizeof(FORGE_NATIVE_CONTRACT_SYMBOL) + 8;")
        self.rejected(self.archive("wrong-size", self.compile("wrong-size", text=source)))

    def test_incompatible_header_identity(self):
        original = (GENERATED / "forge/native_target.h").read_text()
        pattern = r"(#define FORGE_NATIVE_ABI_DIGEST_WORD0 UINT64_C\(0x)([0-9a-fA-F]{16})(\))"
        changed, count = re.subn(pattern,
                                lambda match: f"{match[1]}{int(match[2], 16) ^ 1:016x}{match[3]}",
                                original)
        self.assertEqual(count, 1)
        generated = self.directory / "changed-include"
        (generated / "forge").mkdir(parents=True)
        (generated / "forge/native_target.h").write_text(changed)
        contract = self.compile("changed", generated=generated)
        self.rejected(self.archive("changed", contract))

    def test_deployment_includes_every_member(self):
        contract = self.compile("contract")
        newer = self.compile("newer", target="arm64-apple-macosx15.0.0",
                             text="int newer_value = 7;\n")
        self.admitted(self.archive("deployment", contract, newer), deployment=15 << 16)

    def test_object_requires_exact_deployment_profile(self):
        original = self.compile("current", text="int current_value = 7;\n")
        result = self.tool(DRIVER, "--object", original)
        self.assertEqual(int(result.stdout.strip()), 11 << 16)
        newer = self.compile("newer", target="arm64-apple-macosx14.0.0",
                             text="int newer_value = 7;\n")
        self.object_rejected(newer)

        # Clang raises ARM64 macOS targets below 11 to its minimum. Change the
        # retained object's declared requirement to exercise the lower mismatch.
        data = bytearray(original.read_bytes())
        versions = [(offset, command, length) for offset, command, length in self.load_commands(data)
                    if command in (0x24, 0x32)]
        self.assertEqual(len(versions), 1)
        offset, command, length = versions[0]
        self.assertGreaterEqual(length, 24 if command == 0x32 else 16)
        if command == 0x32:  # LC_BUILD_VERSION: platform, minos, sdk, ntools
            self.assertEqual(struct.unpack_from("<I", data, offset + 8)[0], 1)
        version_offset = offset + (12 if command == 0x32 else 8)
        struct.pack_into("<I", data, version_offset, (10 << 16) | (15 << 8))
        older = self.directory / "older.o"
        older.write_bytes(data)
        self.object_rejected(older)

    def test_object_rejects_contradictory_platform_commands(self):
        original = self.compile("platform", text="int platform_value = 7;\n").read_bytes()
        commands = self.load_commands(original)
        dynamic = [(offset, size) for offset, command, size in commands if command == 0x0B]
        self.assertEqual(len(dynamic), 1)
        offset, size = dynamic[0]
        self.assertEqual(size, 80)
        versions = [(position, length) for position, command, length in commands if command == 0x32]
        self.assertEqual(len(versions), 1)
        self.assertGreaterEqual(versions[0][1], 24)
        self.assertEqual(struct.unpack_from("<II", original, versions[0][0] + 8), (1, 11 << 16))
        self.assertFalse(any(command in (0x1B, 0x31) for _, command, _ in commands))

        for platform, command in (("iphone", 0x25), ("tv", 0x2F), ("watch", 0x30)):
            with self.subTest(platform=platform):
                data = bytearray(original)
                # Replace the optional 80-byte dynamic-symbol command with three
                # bounded commands of the same total size. Section/symbol offsets
                # and the original macOS LC_BUILD_VERSION remain unchanged.
                foreign = struct.pack("<IIII", command, 16, 11 << 16, 0)
                uuid = struct.pack("<II16s", 0x1B, 24, bytes(16))
                note = struct.pack("<II16sQQ", 0x31, 40, bytes(16), 0, 0)
                data[offset:offset + size] = foreign + uuid + note
                struct.pack_into("<I", data, 16, len(commands) + 2)
                self.assertEqual(len(self.load_commands(data)), len(commands) + 2)
                changed = self.directory / f"macos-and-{platform}.o"
                changed.write_bytes(data)
                self.object_rejected(changed)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]], verbosity=2)
