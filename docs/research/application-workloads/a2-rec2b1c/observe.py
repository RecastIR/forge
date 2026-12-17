"""Diagnostic attachment to two existing unittest methods. No guest launch authority."""
from contextlib import contextmanager, nullcontext
import gzip
import inspect
import json
from pathlib import Path
import platform
import resource
import shlex
import shutil
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
import uuid

from history import APP, DRIVER, HERE, MAIN, ROOT, git, identity, read, require, sha

PYTHON = "/opt/homebrew/opt/python@3.12/bin/python3.12"
PLAN = read(HERE / "plan.json")
INVENTORY = json.loads(gzip.decompress((HERE / "inventory.json.gz").read_bytes()))
CLOCK = time.monotonic_ns
RUN = subprocess.run


def anchors():
    popen = subprocess.Popen
    lines = {}
    for fn, targets in (
        (popen._execute_child, {"self._child_created = True": "identity", "errpipe_data += part": "exec_pipe"}),
        (popen._communicate, {"if not data:": "read", "self.wait(timeout=self._remaining_time": "wait"}),
    ):
        source, offset = inspect.getsourcelines(fn)
        for start, label in targets.items():
            n, = [offset+i for i, line in enumerate(source) if line.lstrip().startswith(start)]
            lines[fn.__code__, n] = label
    returns = {popen.__init__.__code__: "constructed", popen._handle_exitstatus.__code__: "status",
               popen.communicate.__code__: "collected", popen.__exit__.__code__: "closed"}
    return lines, returns


@contextmanager
def observe(events):
    lines, returns = anchors()
    monitor = sys.monitoring
    tool = monitor.PROFILER_ID

    def line(code, n):
        label = lines.get((code, n))
        if not label:
            return
        now = CLOCK()
        if label == "read":
            local = sys._getframe(1).f_locals
            channel = "stdout" if local["key"].fileobj is local["self"].stdout else "stderr"
            events.append([now, label, channel, len(local["data"])])
        else:
            events.append([now, label])

    def returned(code, offset, value):
        now = CLOCK()
        label = returns[code]
        if label == "status":
            events.append([now, label, sys._getframe(1).f_locals["self"].returncode])
        else:
            events.append([now, label])

    monitor.use_tool_id(tool, "suite launch observation")
    try:
        monitor.register_callback(tool, monitor.events.LINE, line)
        monitor.register_callback(tool, monitor.events.PY_RETURN, returned)
        for code, _ in lines:
            monitor.set_local_events(tool, code, monitor.events.LINE)
        for code in returns:
            monitor.set_local_events(tool, code, monitor.events.PY_RETURN)
        yield
    finally:
        for code in set(returns) | {k for k, _ in lines}:
            monitor.set_local_events(tool, code, 0)
        monitor.register_callback(tool, monitor.events.LINE, None)
        monitor.register_callback(tool, monitor.events.PY_RETURN, None)
        monitor.free_tool_id(tool)


def cpu():
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time_ns(), round(child.ru_utime * 1e9), round(child.ru_stime * 1e9)


def byte_string(value):
    return value.encode() if isinstance(value, str) else value


def file_key(path):
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def configured(root, build, mode):
    cache = (build / "CMakeCache.txt").read_text().splitlines()
    for key in ("Python3_EXECUTABLE", "_Python3_EXECUTABLE"):
        value, = [s.split("=", 1)[1] for s in cache if s.startswith(key + ":")]
        require(value == PYTHON, key)
    require(not (build / "guest-process.active").exists(), "quarantined root")
    lines = (build / "tests/CTestTestfile.cmake").read_text().splitlines()
    argv, = [shlex.split(v[len("add_test("):-1])[1:] for v in lines if v.startswith('add_test("' + mode + '"')]
    require(argv[:5] == [PYTHON, "-B", str(root / DRIVER), mode, str(build / "fixtures/Debug")], "registration")
    require(argv[5:7] == [str(build / "forge"), str(build / "tests/executable_contract")], "tools")
    require(argv[12:14] == [str(build / "libforge_startup.a"), str(build / "libforge_runtime.a")], "archives")
    require((Path(argv[14]) / "SDKSettings.plist").is_file(), "SDK")
    require(argv[15:] == (["-fsanitize=address,undefined"] if build.name == "sanitize" else []), "flags")
    return argv


def prepare(slot, app, main):
    require(slot in PLAN["focus"] and platform.system() == "Darwin" and platform.machine() == "arm64", "host")
    launched = subprocess.check_output([sys._base_executable, "-B", "-c", "import sys;print(sys.executable)"], text=True)
    require(sys.executable == sys._base_executable == launched.strip() == PYTHON, "Python")
    require(sys.version_info[:3] == (3, 12, 16) and sys.monitoring.get_tool(sys.monitoring.PROFILER_ID) is None,
            "monitor or Python version")
    anchors()
    root, commit = (main, MAIN) if slot.startswith("main") else (app, APP)
    for path, ref in ((app, APP), (root, commit)):
        require(git(path, "rev-parse", "HEAD").decode().strip() == ref and not git(path, "status", "--porcelain"), "source")
    san = slot.startswith("sanitize")
    label = "corrected" if san else "console"
    profile = INVENTORY["profiles"][label]
    mode = "native_executable" if san else "native_console"
    method = "Native.test_compiled_programs" if san else "Console.test_hello"
    calls = profile["methods"][method]["commands"]
    base = Path("build/tmp/rec2b1a/focus")
    build = root / base / ("sanitize" if san else "dev")
    argv = configured(root, build, mode)
    source = app / "docs/research/application-workloads/a2-rec2b1"
    host = read(source / "watchdog-investigation/static.json")["tools_at_inspection"]
    tools = Path(shutil.which("llc")).parent.parent.parent
    for name, digest in host.items():
        path = Path(name.replace("$TOOLS", str(tools)))
        require(sha(path.read_bytes()) == digest, path.name)
    for i, tool in enumerate(("opt", "llc", "llvm-readobj"), 7):
        require(argv[i] == str(tools / "llvm-23.1.5/bin" / tool), tool)
    require(sha(Path(argv[9]).read_bytes()) == "f6fac4c8aa986e878b22eddbf57729fb7e9fd4174e817c25df593334cb36b63c", "readobj")
    products = profile["tools"]
    if root == main:
        old = read(source / "follow-up/cost.json")["tools"]["base"]
        products = {"forge": old["forge"], "libforge_core.a": old["archive_sha256"],
                    "tests/executable_contract": old["contract"]}
    for name, digest in products.items():
        require(sha((build / name).read_bytes()) == digest, name)
    # Main's historical Dev target build did not generate PEs. Its generator is identical.
    require(not git(app, "diff", "--name-only", MAIN, APP, "--", "tests/fixtures/generate.py"), "generator")
    fixtures = app / base / build.name / "fixtures/Debug"
    expected = [r[3] for r in calls if r[3]]
    images = ["executable-" + n + ".exe" for n in ("return", "call", "data", "fault", "last-error")] if san else ["hello.exe"]
    inputs = {n: sha((fixtures / n).read_bytes()) for n in images}
    require(list(inputs.values()) == (expected[::2] if san else expected[:1]), "PE")
    info = dict(subject=commit, tree=identity(root, commit), preset=build.name, method=method, products=products,
                registration_sha256=sha(json.dumps(argv).encode()), inputs=inputs, interpreter=PYTHON,
                python_sha256=host[PYTHON], subprocess_sha256=sha(Path(subprocess.__file__).read_bytes()),
                readobj_sha256=sha(Path(argv[9]).read_bytes()), adapter_sha256=sha(Path(__file__).read_bytes()),
                plan_sha256=sha((HERE / "plan.json").read_bytes()), research=git(ROOT, "rev-parse", "HEAD").decode().strip())
    return argv, fixtures, calls, info


class Trace:
    def __init__(self, slot, calls, directory, journal, deadline):
        self.slot, self.calls, self.directory, self.journal = slot, calls, directory, journal
        self.deadline = deadline
        self.index = self.published = self.launched = 0
        self.key = None

    def record(self, **row):
        print(json.dumps(row, separators=(",", ":")), file=self.journal, flush=True)

    def __call__(self, *args, **kwargs):
        i = self.index
        name, status, subtest, pe, _, _ = self.calls[i]
        argv = args[0]
        path = Path(argv[0])
        require(path.name == name.split()[0] or (path.name == "guest program" and name == "guest program"), name)
        require(CLOCK() + 35_000_000_000 < self.deadline, "allocation")
        if pe:
            source, = [Path(p) for p in argv[1:] if str(p).endswith(".exe")]
            require(sha(source.read_bytes()) == pe, "input changed")
        native = name in ("translated", "guest program")
        row = dict(index=i, command=name, expected_exit=status, subtest=subtest, pe=pe,
                   timeout=kwargs["timeout"], native=native)
        require(row["timeout"] == (10 if name == "guest program" else 30), "deadline")
        require(not native or (self.published > 0 and self.launched < (2 if name == "translated" else 1)),
                "launch without a publication")
        probe = False
        if native:
            require(len(argv) == 1 and path.is_file(), "native command")
            if self.launched == 0:
                self.key = file_key(path)
            require(self.key == file_key(path), "product replaced")
            probe = self.slot.endswith("-probe") or (self.slot.startswith("sanitize") and
                    (self.published-1) % 2 == int(self.slot.endswith("-odd")))
            row.update(probe=probe, publication=self.published, ordinal=self.launched+1,
                       events=[], observation=str(uuid.uuid4()))
        self.record(begin=i, command=name, stamp=CLOCK())
        with (observe(row["events"]) if probe else nullcontext()):
            before = cpu()
            row["start"] = CLOCK()
            try:
                result = RUN(*args, **kwargs)
            except BaseException as exc:
                row.update(end=CLOCK(), error=type(exc).__name__)
                for channel in ("stdout", "stderr"):
                    value = getattr(exc, channel, None)
                    if value is not None:
                        (self.directory / f"{i}.{channel}.partial").write_bytes(byte_string(value))
                self.record(**row)
                raise
            row["end"] = CLOCK()
            row["cpu_ns"] = [b-a for a, b in zip(before, cpu())]
        out, err = byte_string(result.stdout), byte_string(result.stderr)
        row.update(exit=result.returncode, stdout_hash=sha(out), stderr_hash=sha(err))
        if pe:
            self.published += 1
            self.launched = 0
        if native:
            self.launched += 1
            row.update(stdout_hex=out.hex(), stderr_hex=err.hex())
            require(file_key(path) == self.key, "product changed during execution")
            if name == "guest program" or self.launched == 2:
                row["executable_sha256"] = sha(path.read_bytes())
        self.record(**row)
        for stream, raw in (("stdout", out), ("stderr", err)):
            (self.directory / f"{i}.{stream}").write_bytes(raw)
        require(result.returncode == status, "unexpected disposition")
        if probe:
            require([e[1:] for e in row["events"] if e[1] == "status"] == [["status", status]]
                    and row["events"][-1][1] == "closed", "terminal observation missing")
        self.index += 1
        return result


def check_prefix(slot, work):
    # The first preflight stopped before creating the second slot. Pin that exact
    # diagnostic, the completed first method and the original allocation clock.
    require(slot in PLAN["focus"][1:] and (work / "stopped").read_text() == "dev-probe\n", "allocation")
    for filename, digest in (
        ("dev-minimal/trace.jsonl", "3a24518f9229f347e8dbb7f2118ef5493591f8b59c132b6d87fe110aa4c8f8a2"),
        ("dev-probe.log", "72d387b121014b0c6ae5e4ebb483ad76d0449790b5ec8dcbc8006ffc63a384e6"),
        ("start.json", "4c7c79135dfc189c2cefbcaae941da4b611d22d1d0872fe98f6bdf800a141ce3"),
    ):
        require(sha((work / filename).read_bytes()) == digest, filename)
    require((work / "active").read_bytes() == (work / "start.json").read_bytes(), "reservation")
    require(not (work / "halted").exists(), "later stop")
    prior = PLAN["focus"][:PLAN["focus"].index(slot)]
    require(sorted(p.name for p in work.iterdir() if p.is_dir()) == sorted(prior), "unexpected earlier attempts")
    for previous in prior:
        rows = [json.loads(v) for v in (work / previous / "trace.jsonl").read_text().splitlines()]
        require(rows[0]["slot"] == previous and rows[-1].get("complete") is True
                and len(rows) == 2 + 2 * rows[-1]["commands"], "incomplete previous observation")


def run(slot, work, prepared):
    argv, fixtures, calls, info = prepared
    check_prefix(slot, work)
    directory = work / slot
    directory.mkdir()
    deadline = read(work / "start.json")["start"] + PLAN["caps"]["seconds"] * 10**9
    require(CLOCK() + 180_000_000_000 < deadline, "insufficient allocation")
    local = directory / "fixtures"
    local.mkdir()
    for name, digest in info["inputs"].items():
        shutil.copyfile(fixtures / name, local / name)
        require(sha((local / name).read_bytes()) == digest, name)
    argv[4] = str(local)
    sys.argv = argv[2:]
    sys.path.insert(0, str(Path(argv[2]).parent))
    import test_executable as driver
    cls, method = info["method"].split(".")
    suite = unittest.TestSuite([getattr(driver, cls)(method)])
    with (directory / "trace.jsonl").open("x") as journal:
        owner = Trace(slot, calls, directory, journal, deadline)
        owner.record(kind="diagnostic", slot=slot, run=str(uuid.uuid4()), stamp=CLOCK(), **info)
        with patch.object(subprocess, "run", owner):
            result = unittest.TextTestRunner(verbosity=2, failfast=True).run(suite)
        require(result.wasSuccessful() and not result.skipped and result.testsRun == 1 and owner.index == len(calls),
                "method incomplete")
        require(sys.monitoring.get_tool(sys.monitoring.PROFILER_ID) is None, "monitor release")
        owner.record(complete=True, commands=owner.index, stamp=CLOCK())


if __name__ == "__main__":
    action, slot, folder, application, integrated = sys.argv[1:]
    prepared = prepare(slot, Path(application), Path(integrated))
    if action == "check":
        print(json.dumps(prepared[-1], indent=2))
    elif action == "record":
        run(slot, Path(folder), prepared)
    else:
        raise ValueError(action)
