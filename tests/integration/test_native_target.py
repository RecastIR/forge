"""Inspect real cross-compiled native products; no target program is executed."""
from pathlib import Path
import hashlib
import json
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
                generated=GENERATED, language="c", source=None, member=None, config=None,
                source_header=None):
        if source is None:
            source = ROOT / "compiler/probes/native_contract.c"
        if text is not None:
            source = self.directory / f"{name}.{'cpp' if language == 'c++' else 'c'}"
            source.write_text(text)
        output = self.directory / f"{name}.o"
        standard = "-std=c++20" if language == "c++" else "-std=c11"
        headers = ["-nostdinc++"] if language == "c++" else []
        observation = []
        if member is not None:
            inventory = self.inventory(role)
            config = config or (GENERATED / inventory["configuration_directory"] /
                                inventory["configuration"])
            observation = ["-I", config, "-include", ROOT / "runtime/src/native_member.h",
                           f'-DFORGE_NATIVE_MEMBER_SOURCE_HEADER="{source_header or member["header"]}"']
        if member is None or member["path"] == "runtime/src/native_contract.cpp":
            observation.append(f"-DFORGE_NATIVE_CONTRACT_SYMBOL={SYMBOLS[role]}")
        self.tool(CLANG, f"--target={target}", "-mcpu=generic" if target.startswith("arm64-") else "-O0",
                  "-x", language, standard, *headers, "-ffreestanding", "-fno-lto",
                  "-I", generated, "-I", GENERATED, "-I", ROOT / "runtime/include",
                  "-I", ROOT / "runtime/src", *observation, *flags,
                  "-c", source, "-o", output)
        return output

    @staticmethod
    def inventory(role):
        return json.loads((GENERATED / f"forge/forge_{role}_inventory.json").read_text())

    def member(self, role, path):
        return next(value for value in self.inventory(role)["members"] if value["path"] == path)

    def members(self, role="runtime", language="c++", flags=(), config=None):
        # Most entries are explicit SDK-free mechanism fixtures. The shared
        # startup CU is compiled from production source wherever C++ is selected.
        result = []
        for index, member in enumerate(self.inventory(role)["members"]):
            source = None
            if language == "c++" and member["path"] in (
                    "runtime/src/startup.cpp", "runtime/src/native_contract.cpp"):
                source = ROOT / member["path"]
            result.append(self.compile(f"{role}-{language}-{index}", role, language=language,
                                       member=member, flags=flags, config=config, source=source))
        return result

    def replace_member(self, members, role, path, name, **arguments):
        inventory = self.inventory(role)["members"]
        index = next(index for index, member in enumerate(inventory) if member["path"] == path)
        replaced = list(members)
        replaced[index] = self.compile(name, role, member=inventory[index], **arguments)
        return replaced

    def archive(self, name, *members, thin=False):
        output = self.directory / f"{name}.a"
        options = ["--format=gnu", "rcsT"] if thin else ["rcs"]
        self.tool(AR, *options, output, *members)
        return output

    def admitted(self, archive, role="runtime", deployment=11 << 16, link_flags=()):
        result = self.tool(DRIVER, "--archive", role, archive, *link_flags)
        self.assertEqual(int(result.stdout.strip()), deployment)

    def rejected(self, archive, role="runtime", *, reason=None, link_flags=()):
        result = subprocess.run([DRIVER, "--archive", role, archive, *link_flags],
                                capture_output=True, text=True, timeout=30)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("NATIVE_ARTIFACT_INCOMPATIBLE", result.stdout + result.stderr)
        if reason:
            self.assertIn(reason, result.stdout + result.stderr)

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
                    members = self.members(role, language)
                    self.assertGreater(len(members), 1)
                    self.admitted(self.archive(f"{role}-{language}", *members), role)

    def test_swapped_archive_roles(self):
        for role in SYMBOLS:
            with self.subTest(role=role):
                archive = self.archive(role, *self.members(role))
                self.rejected(archive, "startup" if role == "runtime" else "runtime", reason="role")

    def test_missing_contract(self):
        members = self.replace_member(self.members("startup"), "startup",
                                      "runtime/src/native_contract.cpp", "missing",
                                      language="c++", text="int ordinary_value = 42;\n")
        self.rejected(self.archive("missing", *members), "startup", reason="exactly one compatible")

    def test_missing_member_observation(self):
        members = self.members("startup")
        members[0] = self.compile("ordinary", text="int ordinary_value = 42;\n")
        self.rejected(self.archive("missing-member-record", *members), "startup",
                      reason="missing native implementation-member observation")

    def test_missing_required_implementation(self):
        for role in SYMBOLS:
            with self.subTest(role=role):
                members = self.members(role)
                # Both archives retain the correct archive-level observation.
                index = next(index for index, member in enumerate(self.inventory(role)["members"])
                             if member["path"] != "runtime/src/native_contract.cpp")
                del members[index]
                self.rejected(self.archive(f"missing-{role}", *members), role,
                              reason="missing required native implementation member")

    def test_duplicate_contract_members(self):
        members = self.members("startup")
        duplicate = self.directory / "duplicate.o"
        shutil.copyfile(members[-1], duplicate)
        self.rejected(self.archive("duplicate", *members, duplicate), "startup", reason="duplicate")

    def test_duplicate_implementation(self):
        members = self.members("startup")
        duplicate = self.directory / "duplicate-implementation.o"
        shutil.copyfile(members[0], duplicate)
        self.rejected(self.archive("duplicate-implementation", *members, duplicate), "startup",
                      reason="duplicate native implementation member")

    def test_unexpected_member(self):
        members = self.members("startup")
        extra = self.compile("extra", text="int unexpected_value = 7;\n")
        self.rejected(self.archive("extra", *members, extra), "startup", reason="member observation")

    def test_incompatible_native_layout(self):
        for language in ("c", "c++"):
            with self.subTest(language=language):
                members = self.members("startup", language)
                members = self.replace_member(members, "startup", "runtime/src/native_contract.cpp",
                                              f"packed-{language}", language=language,
                                              flags=["-fpack-struct=1"])
                self.rejected(self.archive(f"packed-{language}", *members), "startup",
                              reason="implementation ABI/layout/target")

    def test_actual_packed_startup_cannot_borrow_good_observation(self):
        # This is the production CU that the reviewed old validator accepted with
        # a correct observation despite its different artifact/result offsets.
        members = self.members("startup")
        summary = members[-1].read_bytes()
        members = self.replace_member(members, "startup", "runtime/src/startup.cpp", "packed-real",
                                      language="c++", source=ROOT / "runtime/src/startup.cpp",
                                      flags=["-fpack-struct=1"])
        self.assertEqual(members[-1].read_bytes(), summary)
        self.rejected(self.archive("packed-real", *members), "startup",
                      reason="implementation ABI/layout/target")

    def test_actual_member_options_are_observed(self):
        for name, flags, reason in (
                ("short-enums", ["-fshort-enums"], "implementation ABI/layout/target"),
                ("cpu", ["-mcpu=apple-m1"], "implementation ABI/layout/target"),
                ("rtti", ["-fno-rtti"], "mixed native implementation producer configurations"),
                ("exceptions", ["-fno-exceptions"], "mixed native implementation producer configurations")):
            with self.subTest(name=name):
                members = self.replace_member(self.members("startup"), "startup",
                                              "runtime/src/startup.cpp", name, language="c++",
                                              source=ROOT / "runtime/src/startup.cpp", flags=flags)
                self.rejected(self.archive(name, *members), "startup", reason=reason)

    def changed_source_header(self, member, name, macro, digest):
        header = self.directory / f"{name}.h"
        source = (GENERATED / member["header"]).read_text()
        words = ", ".join(f"UINT64_C(0x{digest[index:index + 16]})" for index in range(0, 64, 16))
        changed, count = re.subn(rf"(#define {macro} ).+", lambda match: match[1] + words, source)
        self.assertEqual(count, 1)
        header.write_text(changed)
        return header

    def test_stale_implementation_source(self):
        member = self.member("startup", "runtime/src/startup.cpp")
        # Compile an actual changed source with its matching source identity. It
        # must not be admitted by this compiler checkout's independent inventory.
        stale_source = self.directory / "stale-startup.cpp"
        stale_source.write_text((ROOT / member["path"]).read_text() + "\n// Earlier source recipe.\n")
        header = self.changed_source_header(member, "stale", "FORGE_NATIVE_MEMBER_SOURCE",
                                            hashlib.sha256(stale_source.read_bytes()).hexdigest())
        members = self.replace_member(self.members("startup"), "startup", member["path"], "stale",
                                      language="c++", source=stale_source, source_header=header)
        self.rejected(self.archive("stale", *members), "startup", reason="stale native implementation")

    def test_contradictory_member_identity(self):
        member = self.member("startup", "runtime/src/startup.cpp")
        for macro in ("FORGE_NATIVE_MEMBER_PATH", "FORGE_NATIVE_MEMBER_SOURCE_OPTIONS"):
            with self.subTest(macro=macro):
                header = self.changed_source_header(member, macro, macro, "0" * 64)
                members = self.replace_member(self.members("startup"), "startup", member["path"],
                                              macro, language="c++", source_header=header)
                self.rejected(self.archive(macro, *members), "startup",
                              reason="unexpected native implementation" if macro.endswith("PATH")
                              else "stale native implementation")

    def changed_configuration(self, role, name, macro="FORGE_NATIVE_MEMBER_PRODUCER"):
        inventory = self.inventory(role)
        original = (GENERATED / inventory["configuration_directory"] / inventory["configuration"] /
                    "forge/native_member_config.h").read_text()
        changed, count = re.subn(rf"(#define {macro} UINT64_C\(0x)([0-9a-fA-F]{{16}})(\))",
                                lambda match: f"{match[1]}{int(match[2], 16) ^ 1:016x}{match[3]}", original)
        self.assertEqual(count, 1)
        config = self.directory / name
        (config / "forge").mkdir(parents=True)
        (config / "forge/native_member_config.h").write_text(changed)
        return config

    def test_mixed_producer_configuration(self):
        config = self.changed_configuration("startup", "changed-producer")
        members = self.replace_member(self.members("startup"), "startup", "runtime/src/startup.cpp",
                                      "other-producer", language="c++", config=config)
        self.rejected(self.archive("other-producer", *members), "startup", reason="mixed native")

    def test_stale_private_header_closure(self):
        config = self.changed_configuration("startup", "changed-headers", "FORGE_NATIVE_MEMBER_HEADERS")
        members = self.replace_member(self.members("startup"), "startup", "runtime/src/startup.cpp",
                                      "other-headers", language="c++", config=config)
        self.rejected(self.archive("other-headers", *members), "startup", reason="stale native")

    def test_coherent_optimized_archive(self):
        config = self.changed_configuration("startup", "optimized-producer")
        self.admitted(self.archive("optimized", *self.members("startup", flags=["-O2"], config=config)),
                      "startup")

    def test_sanitizer_configuration_requires_matching_link_support(self):
        flags = ["-fsanitize=address,undefined"]
        archive = self.archive("sanitized", *self.members("startup", flags=flags))
        self.rejected(archive, "startup", reason="sanitizer link options")
        self.rejected(archive, "startup", reason="sanitizer link options",
                      link_flags=["-fsanitize=address"])
        self.admitted(archive, "startup", link_flags=flags)
        self.rejected(archive, "startup", reason="sanitizer link options",
                      link_flags=[*flags, "-fno-sanitize=all"])

    def test_wrong_architecture_format_or_platform(self):
        targets = ("x86_64-apple-macosx11.0.0", "aarch64-unknown-linux-gnu",
                   "x86_64-pc-windows-msvc", "arm64-apple-ios15.0.0",
                   "arm64_32-apple-watchos6.0.0")
        for index, target in enumerate(targets):
            with self.subTest(target=target):
                name = f"wrong-{index}"
                members = self.replace_member(self.members("startup"), "startup", "runtime/src/startup.cpp",
                                              name, language="c", target=target)
                self.rejected(self.archive(name, *members), "startup")

    def test_foreign_member_cannot_hide_behind_valid_contract(self):
        members = self.members("startup")
        foreign = self.compile("foreign", target="aarch64-unknown-linux-gnu",
                               text="int foreign_value = 7;\n")
        self.rejected(self.archive("mixed", *members, foreign), "startup")

    def test_rejects_non_archive_and_thin_archive(self):
        members = self.members("startup")
        self.rejected(members[-1], "startup")
        self.rejected(self.archive("thin", *members, thin=True), "startup")

    def test_truncated_object_and_archive(self):
        members = self.members("startup")
        archive = self.archive("original", *members)
        truncated_archive = self.directory / "truncated.a"
        truncated_archive.write_bytes(archive.read_bytes()[:20])
        self.rejected(truncated_archive, "startup")
        truncated_object = self.directory / "truncated.o"
        truncated_object.write_bytes(members[-1].read_bytes()[:32])
        malformed = self.directory / "malformed-member.a"
        self.tool(AR, "--format=gnu", "rcS", malformed, truncated_object)
        self.rejected(malformed, "startup")

    def test_wrong_contract_size(self):
        source = (ROOT / "runtime/src/native_contract.h").read_text()
        old = "sizeof(FORGE_NATIVE_CONTRACT_SYMBOL);"
        self.assertEqual(source.count(old), 1)
        source = source.replace(old, "sizeof(FORGE_NATIVE_CONTRACT_SYMBOL) + 8;")
        members = self.replace_member(self.members("startup"), "startup", "runtime/src/native_contract.cpp",
                                      "wrong-size", language="c++", text=source)
        self.rejected(self.archive("wrong-size", *members), "startup")

    def test_incompatible_header_identity(self):
        original = (GENERATED / "forge/native_target.h").read_text()
        pattern = r"(#define FORGE_NATIVE_ABI_DIGEST_WORD0 UINT64_C\(0x)([0-9a-fA-F]{16})(\))"
        changed, count = re.subn(pattern,
                                lambda match: f"{match[1]}{int(match[2], 16) ^ 1:016x}{match[3]}", original)
        self.assertEqual(count, 1)
        generated = self.directory / "changed-include"
        (generated / "forge").mkdir(parents=True)
        (generated / "forge/native_target.h").write_text(changed)
        members = self.replace_member(self.members("startup"), "startup", "runtime/src/startup.cpp",
                                      "changed", language="c++", generated=generated)
        self.rejected(self.archive("changed", *members), "startup", reason="ABI/layout/target")

    def test_deployment_includes_every_member(self):
        members = self.replace_member(self.members("startup"), "startup", "runtime/src/startup.cpp",
                                      "newer", language="c++", target="arm64-apple-macosx15.0.0")
        self.admitted(self.archive("deployment", *members), "startup", deployment=15 << 16)

    def test_member_compiler_and_native_deployment_must_agree(self):
        members = self.members("startup")
        data = bytearray(members[0].read_bytes())
        versions = [(offset, command) for offset, command, _ in self.load_commands(data)
                    if command in (0x24, 0x32)]
        self.assertEqual(len(versions), 1)
        offset, command = versions[0]
        struct.pack_into("<I", data, offset + (12 if command == 0x32 else 8), 15 << 16)
        members[0].write_bytes(data)
        self.rejected(self.archive("deployment-conflict", *members), "startup",
                      reason="compiler and Mach-O deployment disagree")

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
