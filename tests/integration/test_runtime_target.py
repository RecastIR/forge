"""Check the current native archive producer without requiring a Darwin SDK."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SOURCE, CMAKE = (Path(value).resolve() for value in sys.argv[1:])


class RuntimeTargetTests(unittest.TestCase):
    def configure(self, success=True, **variables):
        selected = dict(CMAKE_SYSTEM_NAME="Darwin", CMAKE_SYSTEM_PROCESSOR="arm64",
                        FORGE_NATIVE_TARGET_CPU="generic", CMAKE_BUILD_TYPE="Release")
        selected.update(variables)
        with tempfile.TemporaryDirectory(prefix="forge-runtime-profile-") as directory:
            script = Path(directory) / "profile.cmake"
            script.write_text(
                f'include([=[{SOURCE / "cmake/runtime_target.cmake"}]=])\n'
                'forge_runtime_target_options(native_options)\n'
                'message(STATUS "runtime-options=${native_options}")\n')
            command = [str(CMAKE), *(f"-D{key}={value}" for key, value in selected.items()),
                       "-P", str(script)]
            result = subprocess.run(command, text=True, capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_current_producer(self):
        self.assertIn("runtime-options=-mcpu=generic", self.configure())
        self.assertIn("runtime-options=-mcpu=generic", self.configure(
            CMAKE_CXX_FLAGS="-mcpu=generic -g -fsanitize=address,undefined",
            CMAKE_CXX_FLAGS_RELEASE="-O3 -mmacosx-version-min=15.0"))

    def test_explicit_cpu_feature_or_abi_conflicts(self):
        for flags in ("-mcpu=apple-m1", "-march=armv8.3-a", "-mabi=darwinpcs",
                      "-mattr=+sve", "-mbranch-protection=pac-ret",
                      "-Xclang -target-feature -Xclang +sve",
                      "-Xclang=-target-cpu -Xclang=apple-m1"):
            with self.subTest(flags=flags):
                self.assertIn("unsupported runtime CPU/ABI", self.configure(
                    success=False, CMAKE_CXX_FLAGS=flags))

    def test_configuration_specific_flags(self):
        self.assertIn("unsupported runtime CPU/ABI", self.configure(
            success=False, CMAKE_CONFIGURATION_TYPES="Debug;Release",
            CMAKE_CXX_FLAGS_DEBUG="-mcpu=apple-m2"))

    def test_no_unqualified_runtime_architecture(self):
        for architecture in ("x86_64", "arm64;x86_64", "arm64e"):
            with self.subTest(architecture=architecture):
                self.assertIn("requires one macOS arm64 architecture", self.configure(
                    success=False, CMAKE_OSX_ARCHITECTURES=architecture))

    def test_existing_linux_analysis_profile(self):
        self.assertIn("runtime-options=", self.configure(
            CMAKE_SYSTEM_NAME="Linux", CMAKE_SYSTEM_PROCESSOR="x86_64",
            CMAKE_CXX_FLAGS="-march=x86-64"))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
