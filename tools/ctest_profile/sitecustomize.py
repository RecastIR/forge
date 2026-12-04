"""Opt-in observations for Python children of a native CTest qualification trial."""

import os
import sys


def observe(directory):
    import atexit
    from contextlib import contextmanager
    import json
    from pathlib import Path
    import re
    import shutil
    import subprocess
    import tempfile
    import time
    import unittest

    script = Path(sys.argv[0]).name
    mode = sys.argv[1] if script in ("test_build.py", "test_native.py", "test_executable.py", "workflow.py") else ""
    trace = tempfile.NamedTemporaryFile(mode="w", dir=directory, prefix=script + "-", suffix=".jsonl", delete=False)
    case = os.environ.get("FORGE_CTEST_PROFILE_CASE", "")
    context = os.environ.get("FORGE_CTEST_PROFILE_SUBTEST", "")
    started = time.monotonic()
    cpu = time.process_time()
    copies = {}

    def record(kind, label, start, **fields):
        row = dict(pid=os.getpid(), parent=os.getppid(), start=start, script=script, mode=mode,
                   case=case, subtest=context, kind=kind, name=label,
                   seconds=round(time.monotonic() - start, 6), **fields)
        print(json.dumps(row), file=trace, flush=True)

    @atexit.register
    def finish():
        for owner, (count, seconds) in copies.items():
            print(json.dumps(dict(kind="file-copies", script=script, mode=mode, case=owner,
                                  files=count, seconds=seconds)), file=trace)
        record("process", script, started, cpu_seconds=time.process_time() - cpu)
        trace.close()

    run_test = unittest.TestCase.run
    subtest = unittest.TestCase.subTest
    run_command = subprocess.run
    copy_file = shutil.copyfile

    def measured_test(self, *args, **kwargs):
        nonlocal case
        before = time.monotonic()
        cpu_before = time.process_time()
        previous, case = case, self.id()
        try:
            return run_test(self, *args, **kwargs)
        finally:
            record("test", case, before, cpu_seconds=time.process_time() - cpu_before)
            case = previous

    @contextmanager
    def measured_subtest(self, *args, **kwargs):
        nonlocal context
        before = time.monotonic()
        with subtest(self, *args, **kwargs):
            previous, context = context, str(kwargs)
            try:
                yield
            finally:
                record("subtest", context, before)
                context = previous

    def measured_command(*args, **kwargs):
        argv = args[0] if args else kwargs["args"]
        words = [os.fsdecode(a) for a in argv] if isinstance(argv, (tuple, list)) else [os.fsdecode(argv)]
        name = Path(words[0]).name
        if name == "cmake":
            label = next((arg for arg in ("--build", "--list-presets", "-P", "-E", "--version", "--help") if arg in words), "configure")
        elif name in ("conan", "forge", "make"):
            label = " ".join(words[1:3] if name == "conan" else words[1:2])
        elif name == "opt":
            label = next((word for word in words if word.startswith("-passes=")), "")
        else:
            label = ""
        env = kwargs.get("env")
        if (env if env is not None else os.environ).get("FORGE_CTEST_PROFILE_DIR"):
            kwargs["env"] = dict(os.environ if env is None else env,
                                 FORGE_CTEST_PROFILE_CASE=case, FORGE_CTEST_PROFILE_SUBTEST=context)
        before = time.monotonic()
        completed = None
        try:
            completed = run_command(*args, **kwargs)
            return completed
        except subprocess.CalledProcessError as error:
            completed = error
            raise
        finally:
            fields = {"exit": completed.returncode if completed is not None else None}
            if completed is not None and completed.stdout and name in ("cmake", "make"):
                output = completed.stdout
                if isinstance(output, bytes):
                    output = output.decode(errors="replace")
                fields.update(configured=output.count("-- Configuring done"),
                              generated=output.count("-- Generating done"),
                              compile_edges=len(re.findall(r"Building (?:C|CXX) object ", output)),
                              link_edges=len(re.findall(r"Linking (?:C|CXX) (?:executable|shared library) ", output)),
                              archives=len(re.findall(r"Linking (?:C|CXX) static library ", output)))
            record("command", " ".join(filter(None, (name, label))), before, **fields)

    def measured_copy(*args, **kwargs):
        before = time.monotonic()
        try:
            return copy_file(*args, **kwargs)
        finally:
            count, seconds = copies.get(case, (0, 0))
            copies[case] = count + 1, seconds + time.monotonic() - before

    def timed_phase(method):
        def timed(self, *args, **kwargs):
            before = time.monotonic()
            try:
                return method(self, *args, **kwargs)
            finally:
                record("phase", method.__name__, before)
        return timed

    unittest.TestCase.run = measured_test
    unittest.TestCase.subTest = measured_subtest
    unittest.TestCase._callSetUp = timed_phase(unittest.TestCase._callSetUp)
    unittest.TestCase.doCleanups = timed_phase(unittest.TestCase.doCleanups)
    subprocess.run = measured_command
    shutil.copyfile = measured_copy


if os.environ.get("FORGE_CTEST_PROFILE_DIR") and (
    "/tests/integration/test_" in sys.argv[0] or sys.argv[0].endswith(("tests/fixtures/generate.py", "cmake/workflow.py"))
):
    observe(os.environ["FORGE_CTEST_PROFILE_DIR"])
