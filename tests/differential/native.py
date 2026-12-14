"""Compile a generated module through the Forge CMake project and observe its harness."""
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
import fcntl
import os
from pathlib import Path
import platform
import selectors
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from comparison import Observation
from invocation import Attempt, History, content, context, digest, scope
from manifests import SUITE

sys.path.insert(0, str(SUITE / "reference"))
from docker_wine import EXECUTION_TIMEOUT
from protocol import STREAM_LIMIT
from process_owner import CleanupFailure, ProcessOwner, deferred_stops
from retirement import confirmed_cleanup, replay
sys.path.insert(0, str(SUITE.parents[1] / "cmake"))

current_worker = ContextVar("differential_worker", default=None)

current_timings = ContextVar("differential_timings", default=None)
negative_projects = ContextVar("negative_harness_projects", default=None)

OPTIMIZED_IR = Path("native/tests/optimized.ll")
COMMAND_TIMEOUT = 180
# The shared deadline covers the former object-compilation and link commands.
NATIVE_BUILD_TIMEOUT = 2 * COMMAND_TIMEOUT


class ExecutionFailure(ValueError):
    def __init__(self, outcome, message, status=None):
        super().__init__(message)
        self.outcome = outcome
        self.status = status


class ActiveProcesses:
    """One admission boundary for constructing and running commands."""
    def __init__(self):
        self.lock = threading.RLock()
        self.reservation = None
        self.processes = set()
        self.cancelled = self.unsettled = False

    def check(self):
        if self.unsettled:
            raise ValueError("unsettled differential retirement prevents continuation")
        if self.cancelled:
            raise KeyboardInterrupt("differential worker cancelled")

    def add(self, process):
        with self.lock:
            self.check()
            if self.reservation:
                self.reservation.verify()
            self.processes.add(process)

    def remove(self, process):
        with self.lock:
            self.processes.remove(process)

    def cancel(self):
        with self.lock:
            self.cancelled = True
            active = tuple(self.processes)
        for process in active:
            process.terminate_group()

    def refuse(self):
        with self.lock:
            self.unsettled = True
        self.cancel()


current_stop = ContextVar("differential_admission", default=None)
current_commands = ContextVar("differential_commands", default=None)


@contextmanager
def commands():
    parent = current_commands.get()
    records = History(parent)
    token = current_commands.set(records)
    try:
        yield records
    finally:
        current_commands.reset(token)
        if parent is not None:
            parent.extend(records)


def unsettled():
    stop = current_stop.get()
    return stop is not None and stop.unsettled


class Reservation:
    """Only the initiating context owns the directory lock and may unlink the marker."""
    def __init__(self, root, descriptor):
        self.root = root
        self.identity = os.fstat(descriptor)
        self.marker = root / ".ctest-unsettled"
        self.claim = os.urandom(32)
        if not os.path.samestat(self.identity, root.lstat()):
            raise ValueError("replaced differential root")
        with self.marker.open("xb") as stream:
            stream.write(self.claim)
            stream.flush()
            os.fsync(stream.fileno())
            self.initial = os.fstat(stream.fileno())

    def verify(self, *paths):
        from build_guard import MARKERS, reject_unowned
        reject_unowned(self.root.parent)
        if not os.path.samestat(self.identity, self.root.lstat()):
            raise ValueError("replaced differential root")
        try:
            actual = self.marker.lstat()
        except FileNotFoundError:
            # Leave a refusal, never a new release capability.
            with self.marker.open("xb") as tombstone:
                tombstone.write(b"lost differential reservation")
            raise ValueError("missing differential reservation")
        if (not os.path.samestat(self.initial, actual) or actual.st_nlink != 1
                or self.marker.read_bytes() != self.claim):
            raise ValueError("changed differential reservation")
        for path in (self.root, *paths):
            path = Path(path).absolute()
            if not path.is_relative_to(self.root) or path.resolve() != path:
                raise ValueError(f"outside physical differential reservation: {path}")
            for directory in (path, *path.parents):
                for name in MARKERS:
                    candidate = directory / name
                    if candidate == self.marker:
                        continue
                    try:
                        candidate.lstat()
                    except FileNotFoundError:
                        continue
                    except NotADirectoryError:
                        if directory == path:
                            break
                        raise
                    raise ValueError(f"Managed or unsettled build ({candidate})")
                if directory == self.root:
                    break
            if path.is_file() and path.stat().st_nlink != 1:
                raise ValueError(f"multiply linked differential output: {path}")


@contextmanager
def admission(*paths, diagnostic=False):
    """Serialize disposition changes with short filesystem handoffs, never child waits."""
    stop = current_stop.get()
    if stop is None:
        yield
        return
    with stop.lock:
        if not diagnostic:
            stop.check()
        if stop.reservation:
            try:
                stop.reservation.verify(*paths)
            except BaseException:
                stop.refuse()
                raise
        yield


def reset_tree(folder):
    from build_guard import reject_nested
    with admission(folder):
        reject_nested(folder)
        shutil.rmtree(folder)


@contextmanager
def scratch(dir):
    """Preserve possibly live children on either failure or normal scope exit."""
    with admission(dir):
        folder = tempfile.mkdtemp(dir=dir)
    try:
        yield folder
    except BaseException as error:
        if (getattr(error, "cleanup", None) or {}).get("status") == "unconfirmed":
            if stop := current_stop.get():
                stop.refuse()
        elif not unsettled():
            reset_tree(folder)
        raise
    else:
        if not unsettled():
            reset_tree(folder)


@contextmanager
def invocation(root, *, borrow=False, fresh=False):
    from build_guard import reject_unowned
    root = Path(root).absolute()
    parent = current_stop.get()
    if borrow and parent is not None and parent.reservation:
        with admission(root):
            pass
        yield parent
        return
    reject_unowned(root)
    if root.resolve() != root:
        raise ValueError(f"refusing symbolic link in output path: {root}")
    root.mkdir(exist_ok=not fresh, parents=True)
    descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    stop = ActiveProcesses()
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        reject_unowned(root)
        reservation = stop.reservation = Reservation(root, descriptor)
        token = current_stop.set(stop)
        try:
            with admission(root):
                pass
            yield stop
        finally:
            current_stop.reset(token)
            with stop.lock:
                if stop.processes:
                    stop.refuse()
                    raise ValueError("unreleased differential registrations")
                if not stop.unsettled:
                    try:
                        reservation.verify()
                        reservation.marker.unlink()
                    except BaseException:
                        stop.refuse()
                        raise
    finally:
        os.close(descriptor)


@contextmanager
def supervised(args, **options):
    records = current_commands.get()
    args = tuple(args)
    attempt = Attempt.plan(args, options.get("cwd"), records)
    worker = current_worker.get()
    stop = current_stop.get() or (worker.stop if worker is not None else None)
    process = primary = None
    requested = None

    def request(*unused):
        nonlocal requested
        if requested is None:
            requested = time.monotonic_ns()
        if process is not None:
            process.terminate_group()

    if stop and stop.reservation:
        if "cwd" in options:
            with admission(options["cwd"]):
                pass
        if "env" not in options:
            options["env"] = dict(os.environ, TMPDIR=str(stop.reservation.root))
    with deferred_stops(request):
        try:
            process = ProcessOwner(args, registry=stop, attempt=attempt, **options)
        except BaseException as error:
            error.launch_failed = True
            if not hasattr(error, "cleanup"):
                error.cleanup = {"status": "not_applicable"}
            if records is not None:
                if error.cleanup.get("status") == "not_applicable":
                    error.cleanup.setdefault("launch", "not_started")
                    error.cleanup["attempt"] = attempt.identity
                records.append(attempt.entry(error.cleanup))
            if stop is not None and not isinstance(error, (KeyboardInterrupt, OSError)):
                stop.refuse()
            raise
        try:
            if requested is not None:
                process.terminate_group(at=requested)
                raise KeyboardInterrupt("cancelled during launch")
            yield process
        except BaseException as error:
            primary = error
            raise
        finally:
            reason = "closed"
            if isinstance(primary, ExecutionFailure):
                reason = primary.outcome
            elif isinstance(primary, KeyboardInterrupt):
                reason = "interrupted"
            elif isinstance(primary, subprocess.TimeoutExpired):
                reason = "timeout"
            elif primary is not None:
                reason = "observer_failure"
            try:
                cleanup = process.close(reason)
                replay(cleanup)
                if records is not None:
                    records.append(attempt.entry(cleanup))
            except BaseException:
                if stop is not None:
                    stop.refuse()
                raise
            if primary is not None:
                primary.cleanup = cleanup
            if cleanup["status"] != "confirmed":
                if stop is not None:
                    stop.refuse()
                failure = CleanupFailure(cleanup)
                if primary is None:
                    raise failure
                primary.add_note(str(failure))
                try:
                    print(str(failure), file=sys.stderr)
                except (OSError, ValueError) as output_error:
                    primary.add_note(f"could not print cleanup diagnostic: {output_error}")
            if primary is None and requested is not None:
                raise KeyboardInterrupt("differential command interrupted")


def require_execution(cleanup, status):
    if not confirmed_cleanup(cleanup, status):
        stop = current_stop.get()
        if stop is not None:
            stop.refuse()
        error = ValueError("native execution lacks consistent retirement")
        error.cleanup = cleanup
        raise error


def failure_facts(error):
    """Recover the owned attempt through phase/configuration diagnostic wrappers."""
    while error is not None:
        cleanup = getattr(error, "cleanup", None)
        if cleanup is not None or isinstance(error, ExecutionFailure):
            stop = current_stop.get()
            if stop is not None and cleanup is not None and (
                    not isinstance(cleanup, dict) or cleanup.get("status") not in ("confirmed", "not_applicable")):
                stop.refuse()
            status = getattr(error, "status", None)
            if (isinstance(cleanup, dict) and cleanup.get("exit_observed") and "retirement" in cleanup
                    and cleanup.get("direct_reaped")):
                try:
                    status = next(e[2][1] for e in replay(cleanup)["retirement"]["events"] if e[1] == "primary")
                except (StopIteration, ValueError, TypeError, KeyError, IndexError):
                    status = None
            if isinstance(error, ExecutionFailure):
                outcome = error.outcome
            elif isinstance(error, CleanupFailure):
                outcome = ("unknown" if status is None else "signaled" if status < 0
                           else "nonzero_exit" if status else "completed")
            elif isinstance(error, KeyboardInterrupt):
                outcome = "interrupted"
            elif isinstance(error, subprocess.TimeoutExpired):
                outcome = "timeout"
            elif getattr(error, "launch_failed", False):
                outcome = "unavailable"
            else:
                outcome = "observer_failure"
            facts = dict(execution_outcome=outcome, native_process_status=status, cleanup=cleanup,
                         original_diagnostic=str(error), error_type=type(error).__name__)
            if hasattr(error, "stream_errors"):
                facts["stream_errors"] = error.stream_errors
            return facts
        error = error.__cause__
    return {}


def temporary_file():
    stop = current_stop.get()
    root = stop.reservation.root if stop and stop.reservation else None
    with admission():
        return tempfile.TemporaryFile(dir=root)


def capture(args, *, timeout=None, text=False, role="helper", inputs=None):
    """Helper invocation with the caller’s existing deadline. Read file-backed output only after settlement."""
    with temporary_file() as output, temporary_file() as errors:
        with scope(operation=role, inputs=inputs or {}):
            status = command_status(args, output, errors, timeout=timeout)
        output.seek(0)
        errors.seek(0)
        stdout, stderr = output.read(), errors.read()
    if text:
        stdout, stderr = stdout.decode(), stderr.decode()
    return subprocess.CompletedProcess(args, status, stdout, stderr)


def checked_output(args, **options):
    result = capture(args, **options)
    result.check_returncode()
    return result.stdout


def command_status(args, stdout, stderr, *, timeout=COMMAND_TIMEOUT, check=False):
    with supervised(args, stdout=stdout, stderr=stderr) as process:
        status = process.wait(timeout=timeout)
        if check and status:
            raise ExecutionFailure("signaled" if status < 0 else "nonzero_exit", f"{args[0]} exited {status}", status)
        return status


def command(args, log, stdout=None, *, timeout=COMMAND_TIMEOUT):
    with admission(log, *([stdout] if stdout else [])):
        pass
    with log.open("ab") as errors, (stdout.open("wb") if stdout else nullcontext(errors)) as output:
        try:
            command_status(args, output, errors, timeout=timeout, check=True)
        except ExecutionFailure as error:
            if unsettled():
                raise
            with log.open("rb") as stream:
                stream.seek(max(0, log.stat().st_size - 4096))
                tail = stream.read().decode("utf-8", "backslashreplace")
            raise ValueError(f"{error} ({log.name})\n{tail}") from error


def configure(tree, config, args):
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        raise ValueError("native differential execution requires macOS arm64")
    # The standalone harness and CMake's nested compiler probes both use the host toolchain.
    return ["cmake", "-E", "env", "--unset=CMAKE_TOOLCHAIN_FILE", "cmake", "-S", SUITE.parents[1], "-B", tree,
            "-DBUILD_TESTING=OFF", "-DFORGE_BUILD_CLI=OFF", f"-DCMAKE_BUILD_TYPE={config.capitalize()}", *args]


def phase(name, args, log, timings=None, *, objects_ready=None, timeout=COMMAND_TIMEOUT):
    if timings is None:
        timings = current_timings.get()
    with admission(log), log.open("a") as stream:
        print(f"\n--- {name} ---", file=stream)
    started = time.monotonic()
    try:
        with scope(operation={"configuration": "configure", "native build": "build"}[name]):
            command(args, log, timeout=timeout)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        failed = name
        if objects_ready is not None:
            failed = "linking" if objects_ready.is_file() else "object compilation"
        raise ValueError(f"native {failed} failed: {error}") from error
    finally:
        elapsed = time.monotonic() - started
        if timings is not None:
            timings[name] += elapsed
            timings[name + " invocations"] += 1
        with admission(log, diagnostic=True), log.open("a") as stream:
            print(f"{name}: {elapsed:.3f}s", file=stream)


def file_identity(path):
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    # ctime also changes on an in-place rewrite followed by restoring mtime.
    return info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns


def clear_products(work, products, ir):
    with admission(work, *(work / path for path in products)):
        _clear_products(work, products, ir)


def _clear_products(work, products, ir):
    for directory in (work / "native", work / "native/bin", work / "native/tests"):
        if directory.is_symlink():
            raise ValueError(f"refusing symlink in native output: {directory}")
    source = ir.resolve()
    if any((work / path).resolve() == source for path in products):
        raise ValueError(f"native output overlaps input IR: {ir}")
    for path in products:
        (work / path).unlink(missing_ok=True)


def shared_sources():
    root = SUITE.parents[1]
    inputs = [root / p for p in ("CMakeLists.txt", "compiler/CMakeLists.txt", "runtime/CMakeLists.txt",
                                "tests/CMakeLists.txt")]
    inputs.extend((root / "cmake").glob("*.cmake"))
    for folder in ("runtime/src", "runtime/include", "tests/support"):
        inputs.extend(path for path in (root / folder).rglob("*") if path.is_file())
    inputs.extend((SUITE / "fixtures").rglob("*.h"))
    return inputs


def configuration_authority():
    records = current_commands.get()
    if records and records[-1]["command"] == "configure":
        return digest(records[-1])
    return None


class SuiteBuild:
    """One fresh CMake project for a worker's disjoint fixture and variant targets."""
    def __init__(self, tree, config, folder, cases, stop, timings, *, parallel=None, configuration_log=None):
        self.configuration_log = configuration_log or tree / "configuration.log"
        self.parallel = parallel
        self.tree = tree
        self.config = config
        self.folder = folder
        self.harnesses = {case["fixture_id"]: case["harness"] for case in cases}
        self.stop = stop
        self.timings = timings
        self.configured = False
        self.authority = None
        self.error = None
        self.identities = {}

    def changed_input(self):
        return next((path for path, old in self.identities.items()
                     if old is not None and file_identity(path) != old), None)

    def prepare(self):
        with admission(self.tree, self.configuration_log):
            pass
        if self.error is not None:
            raise ValueError(str(self.error)) from self.error
        if not self.configured:
            try:
                self.tree.mkdir(parents=True)
                self.configuration_log.parent.mkdir(parents=True, exist_ok=True)
                entries = ";".join(f"{name}:{contract}" for name, contract in self.harnesses.items())
                args = [f"-DFORGE_DIFFERENTIAL_CASES={entries}", f"-DFORGE_DIFFERENTIAL_OUTPUT={self.folder}"]
                with scope(graph=str(self.tree), config=self.config):
                    phase("configuration", configure(self.tree, self.config, args), self.configuration_log, self.timings)
                self.authority = configuration_authority()
                inputs = shared_sources()
                inventory = self.tree / "tests" / f"native-inputs-{self.config.capitalize()}.txt"
                inputs.extend(Path(line) for line in inventory.read_text().splitlines() if line)
                self.identities = {path: file_identity(path) for path in inputs}
            except (OSError, ValueError) as error:
                self.error = ValueError(f"native configuration failed ({self.configuration_log}): {error}")
                raise self.error from error
            self.configured = True
        elif changed := self.changed_input():
            raise ValueError(f"native configuration input changed during this suite: {changed}")

    def build(self, ir, harness, work, config, variant, *, evidence=None):
        case_id = work.parent.relative_to(self.folder)
        if config != self.config or self.harnesses.get(case_id.as_posix()) != harness:
            raise ValueError(f"unknown suite build target: {case_id} [{config}] harness {harness}")
        if variant not in ("baseline", "o2") or work.name != variant:
            raise ValueError(f"suite variant {variant} disagrees with output {work}")
        if ir != work.parent / "generated/lifted.ll":
            raise ValueError(f"unexpected suite compiler input: {ir}")
        evidence = evidence or work
        log_path = evidence / "compilation.log"
        with admission(log_path), log_path.open("a") as log:
            print(f"Shared configuration: {os.path.relpath(self.configuration_log, evidence)}", file=log)
        self.prepare()
        target = "-".join(("diff", *case_id.parts, variant))
        pending = [path for path, old in self.identities.items() if old is None and path.is_relative_to(self.tree)]
        try:
            with scope(graph=str(self.tree), config=config, variant=variant,
                       inputs=dict(configuration=self.authority, ir=content(ir))):
                return build_targets(self.tree, target, ir, harness, work, config, variant,
                                     self.timings, self.parallel, log_path)
        finally:
            # A failed link can still have built valid shared prerequisites.
            # Before that boundary, let CMake regenerate any partial product.
            completed_objects = (work / "native/tests/objects.ready").is_file()
            if pending and not unsettled():
                with admission(self.tree):
                    for path in pending:
                        if completed_objects:
                            self.identities[path] = file_identity(path)
                        else:
                            path.unlink(missing_ok=True)


class HarnessProjects:
    """Serial owner of invocation-local CMake trees for negative test inputs."""

    harnesses = ("decimal_pairs", "calculate_pairs", "runtime_pairs", "workspace")

    def __init__(self, root, logs=None):
        self.logs = logs
        self.root = root
        self.projects = {}
        self.generations = 0

    def build(self, ir, harness, work, config, variant):
        if harness not in self.harnesses or config not in ("debug", "release") or variant not in ("baseline", "o2"):
            raise ValueError(f"unknown native harness build: {config}/{harness}/{variant}")
        # CMake initializes its cache from the environment, including compiler
        # selection, flags, SDK, deployment target, generators and tool selectors.
        key = (config, tuple(sorted(os.environ.items())))
        project = self.projects.get(key)
        if project is None or project.changed_input():
            self.projects.pop(key, None)
            self.generations += 1
            folder = self.root / str(self.generations)
            cases = [dict(fixture_id="harness/" + name, harness=name) for name in self.harnesses]
            log = self.logs / folder.name / "configuration.log" if self.logs else None
            project = SuiteBuild(folder / "cmake", config, folder, cases, None, None, configuration_log=log)

        slot = project.folder / "harness" / harness
        source = slot / "generated/lifted.ll"
        with admission(source, work, work / "compilation.log"):
            source.parent.mkdir(parents=True, exist_ok=True)
        scratch = slot / variant
        with admission(scratch):
            scratch.mkdir(exist_ok=True)
        executable = Path("native/bin") / ("differential_" + harness)
        intermediates = [Path("native/tests/lifted.o")]
        if variant == "o2":
            intermediates.append(OPTIMIZED_IR)
        products = [executable, *intermediates, Path("native/tests/objects.ready")]
        clear_products(work, products, ir)
        clear_products(scratch, products, ir)
        with (work / "compilation.log").open("a") as log:
            print(f"Native input: {ir} ({harness}, {config}, {variant})", file=log)
        # Release the slot even after an injected failure. The executable is
        # published last, after its intermediates have reached their owner.
        try:
            with admission(source):
                shutil.copyfile(ir, source)
            try:
                with scope(variant=variant, config=config):
                    project.build(source, harness, scratch, config, variant, evidence=work)
            except (OSError, ValueError) as error:
                if unsettled():
                    raise
                for relative in intermediates:
                    product = scratch / relative
                    if product.is_file() and not product.is_symlink():
                        try:
                            with admission(product, work / relative):
                                (work / relative).parent.mkdir(parents=True, exist_ok=True)
                                product.replace(work / relative)
                        except OSError as transfer:
                            with (work / "compilation.log").open("a") as log:
                                print(f"Could not preserve {relative}: {transfer}", file=log)
                raise ValueError(f"{error}\nNative input: {ir}") from error
            with admission(scratch, work):
                for relative in [*intermediates, executable]:
                    (work / relative).parent.mkdir(parents=True, exist_ok=True)
                    (scratch / relative).replace(work / relative)
        finally:
            # A failed variant can still leave a usable configured graph.
            if not unsettled():
                with admission(source, scratch):
                    if project.configured:
                        self.projects[key] = project
                    source.unlink(missing_ok=True)
                    (scratch / executable).unlink(missing_ok=True)
        return work / executable, work / OPTIMIZED_IR if variant == "o2" else ir


def build(ir, harness, work, config, variant):
    worker = current_worker.get()
    if worker is not None:
        return worker.build(ir, harness, work, config, variant)
    projects = negative_projects.get()
    if projects is not None:
        return projects.build(ir, harness, work, config, variant)
    tree = work / "native"
    args = [f"-DFORGE_DIFFERENTIAL_IR={ir}", f"-DFORGE_DIFFERENTIAL_VARIANT={variant}",
            f"-DFORGE_DIFFERENTIAL_HARNESS={harness}"]
    with scope(graph=str(tree), config=config, variant=variant):
        phase("configuration", configure(tree, config, args), work / "compilation.log")
        with scope(inputs=dict(configuration=configuration_authority(), ir=content(ir))):
            return build_targets(tree, "differential_" + harness, ir, harness, work, config, variant)


def build_targets(tree, target, ir, harness, work, config, variant, timings=None, parallel=None, log=None):
    command_line = ["cmake", "--build", tree, "--config", config.capitalize(), "--target", target]
    if parallel is not None:
        command_line.extend(["--parallel", str(parallel)])
    log = log or work / "compilation.log"
    executable = work / "native/bin" / ("differential_" + harness)
    objects = work / "native/tests"
    ready = objects / "objects.ready"
    # Every variant must consume this invocation's input, even on a retry
    # with identical timestamps. Keep only CMake-owned harness/runtime products.
    products = (executable.relative_to(work), ready.relative_to(work), Path("native/tests/lifted.o"), OPTIMIZED_IR)
    clear_products(work, products, ir)
    try:
        phase("native build", command_line, log, timings, objects_ready=ready, timeout=NATIVE_BUILD_TIMEOUT)
        if executable.is_symlink() or not executable.is_file() or not os.access(executable, os.X_OK):
            raise ValueError(f"native linking did not produce an executable harness: {executable} ({log.name})")
        required = [ready, objects / "lifted.o"]
        if variant == "o2":
            required.append(work / OPTIMIZED_IR)
        for path in required:
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"native object compilation did not produce {path} ({log.name})")
    except BaseException:
        if not unsettled():
            with admission(work):
                executable.unlink(missing_ok=True)
        raise
    return executable, work / OPTIMIZED_IR if variant == "o2" else ir


def execute(executable, args, work, *, timeout=EXECUTION_TIMEOUT, limit=STREAM_LIMIT, require_zero=True, retirement=None):
    streams = {"stdout": bytearray(), "stderr": bytearray()}
    primary = process = None
    try:
        role = context.get().get("operation", "execute")
        inputs = dict(executable=content(executable)) if context.get().get("producer") else {}
        if role.startswith("workspace-"):
            inputs["request"] = content(args[1])
        with scope(operation=role, inputs=inputs), scratch(work) as cwd, supervised(
                [executable, *args], cwd=cwd, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                env=dict(LC_ALL="C", TZ="UTC", HOME=cwd, TMPDIR=cwd, PATH="/usr/bin:/bin")) as process:
            deadline = time.monotonic() + timeout
            with selectors.DefaultSelector() as select:
                select.register(process.stdout, selectors.EVENT_READ, "stdout")
                select.register(process.stderr, selectors.EVENT_READ, "stderr")
                while select.get_map():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise ExecutionFailure("timeout", "native execution timeout")
                    if process.requested is not None:
                        raise KeyboardInterrupt("differential worker cancelled")
                    for key, _ in select.select(min(.02, remaining)):
                        chunk = os.read(key.fd, 65536)
                        if not chunk:
                            select.unregister(key.fd)
                            continue
                        data = streams[key.data]
                        room = limit - len(data)
                        data.extend(chunk[:room])
                        if len(chunk) > room:
                            raise ExecutionFailure("output_limit", f"{key.data} output-size limit exceeded "
                                                   f"({limit} bytes)")
            try:
                status = process.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired as error:
                raise ExecutionFailure("timeout", "native execution timeout") from error
            if status < 0:
                raise ExecutionFailure("signaled", f"native harness terminated by signal {-status}", status)
            if require_zero and status:
                raise ExecutionFailure("harness_error", f"native harness exited {status}", status)
    except BaseException as error:
        primary = error
        raise
    finally:
        stream_errors = []
        for name, data in streams.items():
            try:
                with admission(work / (name + ".bin"), diagnostic=True):
                    (work / (name + ".bin")).write_bytes(data)
            except OSError as error:
                stream_errors.append(f"{name}.bin: {error}")
        if stream_errors:
            if primary is None:
                primary = ExecutionFailure("completed", "could not retain native output", status)
                primary.cleanup = process.cleanup
                primary.stream_errors = stream_errors
                raise primary
            primary.stream_errors = stream_errors
            primary.add_note("; ".join(stream_errors))
    if retirement is not None:
        retirement.update(process.cleanup)
    return Observation(status, bytes(streams["stdout"]), bytes(streams["stderr"]))
