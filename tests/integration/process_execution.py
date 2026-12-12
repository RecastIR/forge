"""Observe one standalone process suite without transferring subprocess ownership."""
from contextlib import contextmanager
import functools
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unittest
import uuid

import process_inventory as policy


PROGRESS = "process progress "
LIMIT = 384 * 1024


def normalize(value):
    if isinstance(value, Path):
        return value.name
    if isinstance(value, bytes):
        return value.hex()
    return value


def record(*fields):
    print(policy.PREFIX + json.dumps(fields, separators=(",", ":")), flush=True)


def batch(function):
    """Capture arguments before defaults, transformations or compiler execution."""
    @functools.wraps(function)
    def observe(test, *args, **kwargs):
        observer = test.observer
        if observer is None:
            return function(test, *args, **kwargs)
        if function.__name__ == "exercise_retirement":
            fixture, entry, cases = args[0], args[6], args[5]
        else:
            fixture, entry, cases = args[:3]
        options = {k: normalize(v) for k, v in kwargs.items() if k not in ("recorder", "record")}
        selected = kwargs.get("record")
        ids = [row["id"] for row in selected["definition"]["cases"]] if selected else list(range(len(cases)))
        row = dict(fixture=normalize(fixture), entry=entry, options=options, ids=ids,
                   cases_sha256=hashlib.sha256(json.dumps(cases, sort_keys=True).encode()).hexdigest())
        observer.progress("batch", len(observer.batches), row["fixture"], entry, ids)
        result = function(test, *args, **kwargs)
        observer.batches.append(row)
        observer.progress("compared", len(observer.batches))
        return result
    return observe


def operation(argv, timeout):
    words = [os.fsdecode(word) for word in argv]
    tool = Path(words[0]).name
    phase = {"git": "provenance", "forge": "inspect", "lift_contract": "lift", "llvm-readobj": "reference",
             "llc": "object", "xcrun": "link", "uname": "host", "file": "host"}.get(tool)
    if tool == "opt":
        phase = "verify" if "-passes=verify" in words else "optimize"
    if "--version" in words:
        phase = "version"
    if phase is None:
        if not tool.endswith(".exe") or len(words) < 4 or len(words) % 2:
            raise ValueError(f"unexpected process command: {tool}")
        phase = "guest"
    fixture = next((Path(word).name for word in words[1:] if word.endswith(".exe")), None)
    return [phase, tool, fixture, timeout, (len(words) - 2) // 2 if phase == "guest" else 0]


class Observer:
    def __init__(self, stream):
        self.stream = stream
        self.start = time.monotonic_ns()
        self.sequence = self.attempts = self.written = 0
        self.unsettled = False
        self.artifact = None
        self.completed = {}

    def progress(self, *fields):
        self.sequence += 1
        offset = (time.monotonic_ns() - self.start) // 1000
        line = PROGRESS + json.dumps([self.sequence, offset, *fields], separators=(",", ":")) + "\n"
        self.written += len(line)
        if self.sequence > 4096 or self.written > LIMIT:
            raise ValueError("process progress budget exhausted")
        self.stream.write(line)
        self.stream.flush()
        print(line, end="", flush=True)

    def begin(self, name):
        self.subtests, self.batches, self.calls, self.references = [], [], [], []
        self.progress("start", name, len(self.completed))

    def complete(self, name):
        summary = policy.method_summary(self.subtests, self.batches, self.calls, self.references)
        if name in self.completed:
            raise ValueError("duplicate process method")
        self.completed[name] = summary
        self.progress("passed", name, len(self.completed))
        record("passed", name, summary)

    def reference(self, kind, identifier):
        self.references.append([kind, identifier])
        self.progress("reference", kind, identifier)

    @contextmanager
    def commands(self):
        # This interpreter runs only the selected synchronous suite. Observe the
        # common call boundary used by check_output, the recorder and the helpers.
        # Keep the existing profiler, deadlines, waits, exceptions and output.
        original = subprocess.run

        def observed(*args, **kwargs):
            if self.unsettled:
                raise RuntimeError("previous process operation unsettled")
            row = operation(args[0] if args else kwargs["args"], kwargs.get("timeout"))
            self.attempts += 1
            self.progress("launch", self.attempts, *row)
            self.unsettled = True
            try:
                result = original(*args, **kwargs)
            except BaseException as error:
                self.progress("exception", self.attempts, type(error).__name__, getattr(error, "returncode", None))
                if isinstance(error, (subprocess.TimeoutExpired, subprocess.CalledProcessError)):
                    for channel in ("stdout", "stderr"):
                        data = getattr(error, channel, None)
                        if data is not None:
                            path = Path(self.stream.name).with_name(f"operation-{self.attempts}.{channel}")
                            with path.open("xb") as partial:
                                partial.write(data if isinstance(data, bytes) else data.encode())
                raise
            self.unsettled = False
            self.calls.append([*row, result.returncode])
            self.progress("returned", self.attempts, result.returncode)
            return result

        subprocess.run = observed
        try:
            yield
        finally:
            subprocess.run = original

    def publication(self, path):
        self.artifact = hashlib.sha256(path.read_bytes()).hexdigest()
        self.progress("published", path.name, self.artifact)


class Result(unittest.TextTestResult):
    def startTest(self, test):
        super().startTest(test)
        test.observer = self.observer
        self.observer.begin(test._testMethodName)

    def addSuccess(self, test):
        super().addSuccess(test)
        self.observer.complete(test._testMethodName)

    def stopTest(self, test):
        super().stopTest(test)
        self.observer.progress("end", test._testMethodName, len(self.observer.completed))
        if self.observer.unsettled:
            self.stop()


@contextmanager
def claim(build, group, run):
    # A hard stop cannot run finally blocks. Never reclaim by elapsed time,
    # lock release or PID. Preserve the entire build for inspection instead.
    marker = build / "guest-process.active"
    directory = build / "process-progress" / policy.digest(run) / group
    directory.mkdir(parents=True, exist_ok=False)
    with marker.open("x") as stream:
        print(run, group, file=stream)
    with (directory / "progress.jsonl").open("x") as stream:
        observer = Observer(stream)
        yield observer
    if observer.unsettled:
        raise RuntimeError("unconfirmed process operation, quarantine this build")
    marker.unlink()


def command_digest():
    command = sys.orig_argv
    launcher = sys.executable
    if command[0] == launcher or (Path(command[0]).name == command[0] and shutil.which(command[0]) == launcher):
        return policy.digest(command)

    # The CPython framework launcher preserves the venv path in sys.executable
    # and replaces only argv[0] with the interpreter inside Python.app.
    if (sys.platform == "darwin" and sys.implementation.name == "cpython"
            and not os.environ.get("PYTHONEXECUTABLE") and Path(launcher).is_absolute()):
        version = f"{sys.version_info.major}.{sys.version_info.minor}"
        resolved = Path(launcher).resolve(strict=True)
        framework = resolved.parent.parent
        app = framework / "Resources/Python.app/Contents/MacOS/Python"
        if (resolved.parts[-5:] == ("Python.framework", "Versions", version, "bin", f"python{version}")
                and Path(sys._base_executable).resolve(strict=True) == resolved
                and command[0] == str(app) and app.resolve(strict=True) == app):
            return policy.digest([launcher, *command[1:]])
    raise ValueError("unexpected process Python launcher or executable")


def execute(test_class, group, build):
    groups = policy.inventory()
    discovered = unittest.defaultTestLoader.getTestCaseNames(test_class)
    if discovered != sorted(method for methods in groups.values() for method in methods):
        raise ValueError("process unittest discovery differs from reviewed partition")
    expected = groups[group]
    cache = (build / "CMakeCache.txt").read_text().splitlines()
    preset, = [line.split("=", 1)[1] for line in cache if line.startswith("FORGE_PRESET:")]
    run = os.environ.get("FORGE_TEST_RUN_ID")
    if preset not in ("dev", "sanitize", "release") or (group == "managed" and preset == "release"):
        raise ValueError("wrong process preset")
    command = command_digest()
    if group == "managed":
        # Direct local CTest has no outer wrapper. Never fill a missing mandatory
        # producer destination or infer a configuration for a supplied capture.
        if not run and not os.environ.get("FORGE_MEMORY_EVENT_EVIDENCE"):
            os.environ["FORGE_MEMORY_EVENT_CONFIGURATION"] = preset
            os.environ["FORGE_MEMORY_EVENT_EVIDENCE"] = str(build / "local-memory" / uuid.uuid4().hex / "memory-events.json")
        if (os.environ.get("FORGE_MEMORY_EVENT_CONFIGURATION") != preset
                or not os.environ.get("FORGE_MEMORY_EVENT_EVIDENCE")):
            raise ValueError("managed group requires matching configuration and a fresh capture")
    run = run or uuid.uuid4().hex
    with claim(build, group, run) as observer:
        record("selected", group, list(expected))
        suite = unittest.TestSuite(test_class(name) for name in expected)

        def result_factory(*args):
            result = Result(*args)
            result.observer = observer
            return result

        with observer.commands():
            result = unittest.TextTestRunner(verbosity=0, resultclass=result_factory).run(suite)
        if not result.wasSuccessful() or result.skipped or result.expectedFailures:
            return 1
    if (not observer.artifact or list(observer.completed.items()) != list(expected.items())
            or result.testsRun != len(expected)):
        raise ValueError(f"{group}: process observations differ from reviewed inventory")
    record("complete", group, policy.digest(observer.completed),
           dict(start_ns=observer.start, end_ns=time.monotonic_ns(), run=run, preset=preset,
                command=command, artifact=observer.artifact))
    return 0


def diagnose(path):
    """Describe the retained prefix only, without inferring a child's fate."""
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    state = dict(last_passed=None, method=None, batch=None, cases=[], last_operation=None,
                 publication=None, last=None, truncated_tail=not data.endswith(b"\n"))
    if len(data) > LIMIT:
        raise ValueError("oversized process progress")
    for number, line in enumerate(data.split(b"\n")[:-1], 1):
        if not line.startswith(PROGRESS.encode()) or number > 4096:
            raise ValueError("invalid process progress")
        event = json.loads(line[len(PROGRESS):])
        sequence, _, kind, *fields = event
        if sequence != number:
            raise ValueError("discontinuous process progress")
        state["last"] = event
        if kind == "start":
            state["method"] = fields[0]
        elif kind == "batch":
            state["batch"] = fields
        elif kind == "compared":
            state["batch"] = None
        elif kind == "enter":
            state["cases"].append(fields)
        elif kind == "leave":
            state["cases"].pop()
        elif kind == "launch":
            state["last_operation"] = dict(launch=fields, observed=None)
        elif kind in ("returned", "exception"):
            state["last_operation"]["observed"] = [kind, *fields]
        elif kind == "passed":
            state["last_passed"] = fields[0]
        elif kind == "end":
            state["method"] = None
        elif kind == "published":
            state["publication"] = fields
    return state


if __name__ == "__main__":
    for filename in sys.argv[1:]:
        print(json.dumps({"file": filename, **diagnose(Path(filename))}, sort_keys=True))
