"""Audit configured launcher, registered inventory and process owner invocation on macOS."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

build = Path(sys.argv[1]).resolve()
preset = build.name
python = "/opt/homebrew/opt/python@3.12/bin/python3.12"
if not sys.executable == sys._base_executable == python:
    raise ValueError("unexpected runtime identity")
cache = (build / "CMakeCache.txt").read_text().splitlines()
for key in ("Python3_EXECUTABLE", "_Python3_EXECUTABLE"):
    value, = [s.split("=", 1)[1] for s in cache if s.startswith(key + ":")]
    if value != python:
        raise ValueError((key, value))
sys.path.insert(0, "tools")
import native_oracles
inventory = ["ctest", "--test-dir", build, "-C", "Release" if preset == "release" else "Debug"]
if preset == "release":
    selector = subprocess.check_output([python, "-B", "tools/native_oracles.py", "--suite", "release",
                                        "--ctest-regex"], text=True).strip()
    inventory.extend(["-R", selector])
raw = subprocess.check_output([*inventory, "--show-only=json-v1"])
tests = json.loads(raw)["tests"]
by_name = {t["name"]: t.get("command", []) for t in tests}
for name in ("fixtures", "guest_process", "native_executable", *(() if preset == "release" else
                                                            ("guest_process_managed", "build_config"))):
    if by_name[name][:2] != [python, "-B"]:
        raise ValueError((name, by_name[name]))
print(preset, python, len(tests), hashlib.sha256(raw).hexdigest(), flush=True)
if "--built" in sys.argv:
    commands = native_oracles.configured_commands(tests, preset)
    for group, argv in commands.items():
        print(group, native_oracles.process.digest(argv), flush=True)
if preset != "release":
    sys.argv = by_name["build_config"][2:]
    sys.path.insert(0, "tests/integration")
    import test_build
    suite = unittest.TestSuite([test_build.BuildConfig("test_native_qualification_evidence")])
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        sys.exit(1)
