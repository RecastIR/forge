"""Expected outcomes of reliability launches, resolved from their existing owners.

reliability.py repeats focused launches. A launch counts as an expected completion
only when its status and required streams match the observation that the
repository already pins for the same executable, backend, arguments and launcher
redirection. Nothing here is a new expectation except the load probes, whose C
sources are their only owner (load-probes/expectations.json).

| Labels | Owner |
| --- | --- |
| crt-stream-reference.exe cases | reference/crt-stream-<backend>.json, compared by crt_streams.stream_observation |
| crt-matherr-direct.exe, executable-dynamic-tls.exe | tests/integration/test_executable.py, WindowsExecutable.check_image default |
| crt-amsg-* | fixtures/startup/amsg-exit/windows-observations.json, `pipe` mode |
| probe-*.exe | load-probes/expectations.json |

Resolution fails closed (ExpectationError) when an owner is missing, ambiguous or
does not cover the backend, and when an executable's identity cannot be bound.
"""
import ast
from dataclasses import dataclass, field
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
DIFFERENTIAL = HERE.parent
REPOSITORY = DIFFERENTIAL.parent.parent
INTEGRATION = REPOSITORY / "tests/integration/test_executable.py"
AMSG = DIFFERENTIAL / "fixtures/startup/amsg-exit/windows-observations.json"
PROBES = HERE / "load-probes/expectations.json"
# Owners are recorded by repository path, also where only this directory is mounted
# (the Wine container's /suite), so the summary never names a mount point.
HARNESS_PATH = "tests/differential/reference"
UINT32 = 0xffffffff

# Classifications of one launch. Only the first counts as a reliable observation.
EXPECTED = "expected-completion"
UNEXPECTED = "unexpected-completion"
INCOMPLETE = "incomplete-observation"
TIMEOUT = "timeout"
LAUNCH_FAILURE = "launch-failure"
OBSERVER_FAILURE = "observer-failure"
INFRASTRUCTURE_FAILURE = "infrastructure-failure"
CLASSIFICATIONS = (EXPECTED, UNEXPECTED, INCOMPLETE, TIMEOUT, LAUNCH_FAILURE, OBSERVER_FAILURE,
                   INFRASTRUCTURE_FAILURE)


class ExpectationError(ValueError):
    """An expected outcome or executable identity cannot be established."""


@dataclass(frozen=True)
class Expectation:
    label: str
    backend: str
    executable: str
    args: tuple
    redirection: str
    status: int
    source: dict
    identity: dict
    variation: str
    # compare(status, stdout, stderr) -> (classification, reasons)
    compare: object = field(repr=False, compare=False)

    def describe(self):
        return {"label": self.label, "backend": self.backend, "executable": self.executable, "args": list(self.args),
                "redirection": self.redirection, "status": f"0x{self.status:08x}", "source": self.source,
                "identity": self.identity, "variation": self.variation}


def file_digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def repository_path(path):
    if path.is_relative_to(HERE):
        return f"{HARNESS_PATH}/{path.relative_to(HERE).as_posix()}"
    return path.relative_to(REPOSITORY).as_posix()


def owner(path, key):
    try:
        return {"path": repository_path(path), "key": key, "file_sha256": file_digest(path)}
    except OSError as error:
        raise ExpectationError(f"expectation owner {path} is unavailable: {error}") from error


def load_json(path):
    try:
        return json.loads(path.read_bytes())
    except (OSError, ValueError) as error:
        raise ExpectationError(f"expectation owner {path} is unreadable: {error}") from error


def isolated_module(path, name):
    """Load one checkout module privately, leaving no import behind for the measured harness.

    The measured harness may be another revision. Its own `crt_streams` and
    `lifecycle` must resolve from its directory, never from this checkout.
    """
    before = set(sys.modules)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(path.parent))
        # Only this directory's modules; standard-library imports stay shared so
        # that exception classes such as subprocess.TimeoutExpired remain unique.
        for added in set(sys.modules) - before:
            origin = getattr(sys.modules[added], "__file__", None)
            if origin and Path(origin).resolve().parent == path.parent:
                del sys.modules[added]
    return module


def exact(status, stdout, stderr):
    """Compare a complete (status, stdout, stderr) observation exactly."""
    def compare(observed_status, observed_stdout, observed_stderr):
        reasons = []
        if observed_status != status:
            reasons.append(f"status 0x{observed_status:08x}, expected 0x{status:08x}")
        for name, observed, wanted in (("stdout", observed_stdout, stdout), ("stderr", observed_stderr, stderr)):
            if observed != wanted:
                reasons.append(f"{name} {len(observed)} bytes sha256={hashlib.sha256(observed).hexdigest()}, "
                               f"expected {wanted.hex() or 'empty'}")
        return (UNEXPECTED if reasons else EXPECTED), reasons
    return compare


def crt_stream(backend, case):
    """The stream oracle's own comparison: records, output summary and Wine's page-fault form."""
    path = HERE / f"crt-stream-{backend}.json"
    document = load_json(path)
    expected = document.get("cases", {}).get(case)
    if not isinstance(expected, dict) or not isinstance(expected.get("status"), int):
        raise ExpectationError(f"{path.name}: no expected outcome for case {case}")
    observe = isolated_module(HERE / "crt_streams.py", "_forge_expected_crt_streams").stream_observation
    wine = backend == "wine"

    def compare(status, stdout, stderr):
        if status != expected["status"]:
            # A wrong status is wrong whatever the streams hold; never report it as merely incomplete.
            return UNEXPECTED, [f"status 0x{status:08x}, expected 0x{expected['status']:08x}"]
        try:
            row = observe(int(case), status, stdout, stderr, expected, wine)
        except ValueError as error:
            # Missing records mean the streams ended early; other differences are wrong bytes.
            return (INCOMPLETE if "missing" in str(error) else UNEXPECTED), [str(error)]
        row = json.loads(json.dumps(row))
        reasons = [f"{key} {row.get(key)!r}, expected {expected.get(key)!r}"
                   for key in sorted(row.keys() | expected.keys()) if row.get(key) != expected.get(key)]
        return (UNEXPECTED if reasons else EXPECTED), reasons

    variation = ("Wine reports a page fault for this case: status 0xc0000005 with the debugger report "
                 "normalized to 'wine page fault' by stream_observation") if expected["output"] == "wine page fault" \
        else "none: stream bytes must match the oracle's records and output summary"
    return expected["status"], owner(path, f"cases/{case}"), {"sha256": document.get("observer"),
                                                              "owner": owner(path, "observer")}, variation, compare


def integration_default(test_class):
    """WindowsExecutable.check_image's default observation, when test_class relies on it.

    test_executable.py parses its command line at import, so the literal default is
    read from its syntax tree. Any explicit observation in test_class is ambiguous.
    """
    try:
        tree = ast.parse(INTEGRATION.read_text(encoding="utf-8"))
    except (OSError, SyntaxError) as error:
        raise ExpectationError(f"{INTEGRATION.name} is unreadable: {error}") from error
    classes = {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)}
    base, test = classes.get("WindowsExecutable"), classes.get(test_class)
    inherits = test is not None and [getattr(node, "id", None) for node in test.bases] == ["WindowsExecutable"]
    if base is None or not inherits:
        raise ExpectationError(f"{INTEGRATION.name}: {test_class} no longer uses WindowsExecutable")
    check = next((node for node in base.body if isinstance(node, ast.FunctionDef) and node.name == "check_image"), None)
    names = [argument.arg for argument in check.args.args] if check else []
    if "expected" not in names:
        raise ExpectationError(f"{INTEGRATION.name}: check_image has no default observation")
    default = check.args.defaults[names.index("expected") - (len(names) - len(check.args.defaults))]
    calls = [node for node in ast.walk(test) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
             and node.func.attr == "check_image"]
    if not calls or any(len(call.args) != 1 or call.keywords for call in calls):
        raise ExpectationError(f"{INTEGRATION.name}: {test_class} does not use one default observation")
    status, stdout, stderr = ast.literal_eval(default)
    return status, stdout, stderr


def amsg(case):
    document = load_json(AMSG)
    row = document.get("observations", {}).get("cases", {}).get(case, {}).get("pipe")
    if not isinstance(row, dict) or set(row) != {"exit_code", "stdout_hex", "stderr"}:
        raise ExpectationError(f"{AMSG.name}: no pipe observation for case {case}")
    status, stdout = row["exit_code"], bytes.fromhex(row["stdout_hex"])
    stderr_identity = row["stderr"]

    def compare(observed_status, observed_stdout, observed_stderr):
        reasons = []
        if observed_status != status:
            reasons.append(f"status 0x{observed_status:08x}, expected 0x{status:08x}")
        if observed_stdout != stdout:
            reasons.append(f"stdout {observed_stdout.hex()!r}, expected {row['stdout_hex']!r}")
        identity = {"size": len(observed_stderr), "sha256": hashlib.sha256(observed_stderr).hexdigest()}
        if identity != stderr_identity:
            reasons.append(f"stderr {identity}, expected {stderr_identity}")
        return (UNEXPECTED if reasons else EXPECTED), reasons
    return status, owner(AMSG, f"observations/cases/{case}/pipe"), compare


def manifest(executables):
    """The producer's SHA256SUMS, itself bound to PE_MANIFEST_SHA256 when that is given."""
    path = executables / "SHA256SUMS"
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ExpectationError(f"producer manifest is unavailable: {error}") from error
    declared = os.environ.get("PE_MANIFEST_SHA256")
    if declared and hashlib.sha256(data).hexdigest() != declared:
        raise ExpectationError("producer manifest differs from PE_MANIFEST_SHA256")
    entries = {}
    for line in data.decode("utf-8", "strict").splitlines():
        checksum, separator, name = line.partition("  ")
        if not separator or name in entries:
            raise ExpectationError(f"producer manifest has a malformed or repeated entry: {line!r}")
        entries[name] = checksum
    return {"sha256": hashlib.sha256(data).hexdigest(), "entries": entries}


def bind_identity(executables, name, declared, producer):
    """Bind the launched file to its authoritative digest, else to the producer manifest."""
    try:
        actual = file_digest(executables / name)
    except OSError as error:
        raise ExpectationError(f"{name}: executable is unavailable: {error}") from error
    if declared is not None:
        if actual != declared["sha256"]:
            raise ExpectationError(f"{name}: sha256 {actual} differs from {declared['owner']['path']}")
        return {"sha256": actual, "bound_to": declared["owner"]}
    if producer is None:
        raise ExpectationError(f"{name}: no authoritative digest and no producer manifest")
    if producer["entries"].get(name) != actual:
        raise ExpectationError(f"{name}: sha256 {actual} is not the producer manifest's entry")
    return {"sha256": actual, "bound_to": {"path": "SHA256SUMS", "file_sha256": producer["sha256"]}}


def probe_expectation(name):
    document = load_json(PROBES)
    row = document.get("probes", {}).get(name)
    if not isinstance(row, dict) or not isinstance(row.get("status"), int):
        raise ExpectationError(f"{PROBES.name}: no expected outcome for {name}")
    stdout, stderr = bytes.fromhex(row["stdout_hex"]), bytes.fromhex(row["stderr_hex"])
    return row["status"], stdout, stderr, owner(PROBES, f"probes/{name}"), row["identity"]


def resolve_one(entry, backend, executables, producer):
    label, name, args, redirection = entry
    declared = None
    if name == "crt-stream-reference.exe":
        if len(args) != 1:
            raise ExpectationError(f"{label}: a stream case takes exactly one case argument")
        status, source, declared, variation, compare = crt_stream(backend, args[0])
    elif backend != "windows":
        raise ExpectationError(f"{label}: no {backend} expectation is pinned for {name}")
    elif name in ("crt-matherr-direct.exe", "executable-dynamic-tls.exe") and not args:
        test_class = "WindowsMathErr" if "matherr" in name else "WindowsDynamicTLS"
        status, stdout, stderr = integration_default(test_class)
        source = owner(INTEGRATION, f"{test_class} -> WindowsExecutable.check_image default")
        variation, compare = "none", exact(status, stdout, stderr)
    elif name.startswith("crt-amsg-") and not args:
        case = name.removeprefix("crt-amsg-").removeprefix("exit-").removesuffix(".exe")
        status, source, compare = amsg(case)
        digest = load_json(AMSG).get("pe_sha256", {}).get(name)
        if digest is None:
            raise ExpectationError(f"{AMSG.name}: no PE identity for {name}")
        declared, variation = {"sha256": digest, "owner": owner(AMSG, f"pe_sha256/{name}")}, "none"
    elif name.startswith("probe-") and not args:
        status, stdout, stderr, source, identity = probe_expectation(name)
        if identity != "built-in-job":
            raise ExpectationError(f"{PROBES.name}: unknown identity rule {identity!r} for {name}")
        variation, compare = "none", exact(status, stdout, stderr)
        try:
            built = {"sha256": file_digest(executables / name), "bound_to": "built in this job from load-probes/"}
        except OSError as error:
            raise ExpectationError(f"{name}: executable is unavailable: {error}") from error
        return Expectation(label, backend, name, tuple(args), redirection, status, source, built, variation, compare)
    else:
        raise ExpectationError(f"{label}: no expectation owner for {name} {list(args)}")
    identity = bind_identity(executables, name, declared, producer)
    return Expectation(label, backend, name, tuple(args), redirection, status, source, identity, variation, compare)


def resolve(entries, backend, executables):
    """Resolve every arm entry before any launch; any gap fails the whole arm."""
    if backend not in ("windows", "wine"):
        raise ExpectationError(f"unknown backend {backend!r}")
    labels = [entry[0] for entry in entries]
    if len(set(labels)) != len(labels):
        raise ExpectationError("an arm repeats a label, so its expectation would be ambiguous")
    needs_manifest = any(not entry[1].startswith("probe-") for entry in entries)
    producer = manifest(executables) if needs_manifest else None
    return {entry[0]: resolve_one(entry, backend, executables, producer) for entry in entries}


def normalize(returncode):
    """A Windows-style 32-bit exit status, or None when the value is not one.

    A negative POSIX returncode reports a signal, not a guest status, and is never
    folded into the 32-bit range.
    """
    if type(returncode) is not int or returncode < 0 or returncode > UINT32:
        return None
    return returncode


def classify(expectation, returncode, stdout, stderr):
    """Classify one completed launch against its expectation."""
    status = normalize(returncode)
    if status is None:
        return UNEXPECTED, None, [f"returncode {returncode!r} is not a 32-bit exit status"]
    if stdout is None or stderr is None:
        return INCOMPLETE, status, ["a required stream was not captured"]
    classification, reasons = expectation.compare(status, stdout, stderr)
    return classification, status, reasons
