"""Execute the RTP.4a.0 provider-pair fixture and its controls on Windows or Wine.

Each case stages provider-app.exe beside one provider file renamed ForgeProvider.dll.
The bytes are the producer's: every staged file is checked against the producer's
SHA256SUMS and the llvm-readobj facts that generate.py wrote. The harness reads no
PE structure itself.

Two independent runs observe each executing case. The plain run is the behavioral
reference. The loader run records where the loader placed each image: Windows debug
events on Windows, Wine's loaddll trace channel on Wine. Every address relation is
checked within one run. Absolute addresses are recorded and never compared across
runs or environments.

Each run is classified from its raw streams, which the receipt keeps when they fit the
protocol's stream limit. A run has a confirmed outcome only when the observer itself
reported one: a target exit status, or, on Wine, the capture parent's report that the
target ended in its loader before the parent's loader breakpoint. Anything else is an
incomplete observation and fails the fixture requirements.

The fixture requirements read each run's complete record, so the plain run and the loader
run each satisfy the whole behavioral contract on their own. contract() is only the
projection that a later run of the same backend is compared with.

Usage: provider_pair.py FIXTURE_DIR OUTPUT_DIR [--capture]. FORGE_WINE selects Wine.
--capture writes the observations without comparing them to provider-pair.json. The
fixture requirements are still applied, and a violation still fails.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import tempfile

from crt_streams import CaptureParentFailure, launch, producer_inputs
from protocol import STREAM_LIMIT

HERE = Path(__file__).resolve().parent
APPLICATION = "provider-app.exe"
LIBRARY = "ForgeProvider.dll"
FACTS = "provider-pair.json"
SCHEMA_VERSION = 2
# Statuses written by provider-app.exe. See tests/fixtures/provider-app.s.
STATUSES = {42: "passed", 10: "pointer identity", 11: "function identity", 12: "provider_add result",
            13: "shared storage read", 20: "observation write"}
# What each behavioral case must produce in every run: exit status, the fixture records in
# order, shared storage, and whether the relocated pointer and the provider's own function
# address equal the imported ones. A decoy breaks exactly one identity before any storage.
BEHAVIOR = {
    "positive": dict(status=42, records=["address", "storage"], storage=dict(sum=42, read=42), identity=(True, True)),
    "decoy-pointer": dict(status=10, records=["address"], storage=None, identity=(False, True)),
    "decoy-self": dict(status=11, records=["address"], storage=None, identity=(True, False)),
}
IDENTITY = ("relocated_pointer_is_import_data", "provider_self_is_import_function")
CASES = {
    "positive": (LIBRARY, "behavior"),
    "decoy-pointer": ("provider-decoy-pointer.dll", "behavior"),
    "decoy-self": ("provider-decoy-self.dll", "behavior"),
    "missing-export": ("provider-missing-export.dll", "loader"),
    "stripped-relocations": ("provider-fixed.dll", "loader"),
    "arm64": ("provider-arm64.dll", "loader"),
}
# Every fixture record starts with this versioned marker. It is not a file or test name.
MARKER = b"provider-pair/1"
ADDRESS = re.compile(rb"provider-pair/1 app=([0-9a-f]{16}) total=([0-9a-f]{16}) ref=([0-9a-f]{16}) "
                     rb"add=([0-9a-f]{16}) self=([0-9a-f]{16})\n")
STORAGE = re.compile(rb"provider-pair/1 sum=([0-9a-f]{8}) read=([0-9a-f]{8})\n")
CONFIRMED = ("exit", "loader")
WINE_LOADED = re.compile(r'Loaded L"([^"]+)" at ([0-9A-Fa-f]+): (\w+)')
# Wine's debug channels share stderr with the capture parent. Each line has a
# thread (and optionally process) prefix, then a class and a channel.
WINE_DEBUG_LINE = re.compile(rb"^(?:[0-9a-f]+:){1,2}(?:trace|warn|err|fixme):[^\n]*\n", re.M)
# capture.c's loader_failure(): the parent's last line when the target ended before
# the loader breakpoint, written in msvcrt text mode before ExitProcess(1).
LOADER_REPORT = re.compile(rb"(missing Windows runtime dependency|Windows loader startup failure) "
                           rb"\(0x([0-9a-f]{8})\)\r?\n\Z")
# Wine binds a missing export to a stub. Calling it ends the process with EXCEPTION_WINE_STUB.
WINE_STUB = re.compile(rb"unimplemented function ([\w.]+)")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hexa(value):
    return None if value is None else f"{value:#x}"


def producer(directory):
    """Bind the facts and every staged file to the producer's checksum manifest."""
    declared = producer_inputs(directory)
    facts_bytes = (directory / FACTS).read_bytes()
    if declared.get(FACTS) != digest(facts_bytes):
        raise ValueError("provider-pair facts differ from the producer manifest")
    facts = json.loads(facts_bytes)
    for name, sha in facts["files"].items():
        actual = digest((directory / name).read_bytes())
        if declared.get(name) != sha or actual != sha:
            raise ValueError(f"{name} differs from the producer manifest or facts")
    return facts, dict(facts_sha256=digest(facts_bytes), files=facts["files"])


def stage(directory, provider, workspace):
    """A private application directory holding unchanged producer bytes."""
    folder = Path(tempfile.mkdtemp(prefix="provider-pair-", dir=workspace))
    shutil.copyfile(directory / APPLICATION, folder / APPLICATION)
    shutil.copyfile(directory / provider, folder / LIBRARY)
    return folder


def fixture_records(stdout):
    """Every reserved fixture record in a stream, wherever it appears.

    Returns (kind, values, start, end) tuples in order. kind is "address", "storage" or
    "malformed". A marker that does not begin a complete record, and a stream that ends
    inside a marker, are malformed records: they are never treated as absent output.
    Text between records is left to the caller.
    """
    records = []
    position = stdout.find(MARKER)
    while position != -1:
        address = ADDRESS.match(stdout, position)
        storage = None if address else STORAGE.match(stdout, position)
        if address:
            fields = ("app", "total", "ref", "add", "self")
            values = dict(zip(fields, (int(v, 16) for v in address.groups())))
            records.append(("address", values, position, address.end()))
        elif storage:
            values = dict(sum=int(storage[1], 16), read=int(storage[2], 16))
            records.append(("storage", values, position, storage.end()))
        else:
            records.append(("malformed", None, position, position + len(MARKER)))
        position = stdout.find(MARKER, records[-1][3])
    end = records[-1][3] if records else 0
    cut = next((length for length in range(len(MARKER) - 1, 0, -1)
                if len(stdout) - length >= end and stdout.endswith(MARKER[:length])), 0)
    if cut:
        records.append(("malformed", None, len(stdout) - cut, len(stdout)))
    return records


def parse_output(stdout):
    """The behavioral reading: the whole stream is one address record, optionally followed
    by one storage record, or nothing. Anything else is malformed."""
    records = fixture_records(stdout)
    kinds = [record[0] for record in records]
    covered = sum(end - start for _, _, start, end in records)
    if covered == len(stdout) and kinds in ([], ["address"], ["address", "storage"]):
        return dict(address=records[0][1] if records else None,
                    storage=records[1][1] if len(records) == 2 else None, malformed=False)
    return dict(address=None, storage=None, malformed=True)


def loader_report(returncode, ready, stderr):
    """The capture parent's pre-entry loader report, as (category, status), or None.

    The parent exits 1 without a readiness record, and its report is the last line of
    stderr once Wine's own debug-channel lines are set aside. Text anywhere else that
    merely contains a hexadecimal status is not a report.
    """
    if returncode != 1 or ready:
        return None
    found = LOADER_REPORT.search(WINE_DEBUG_LINE.sub(b"", stderr))
    return (found[1].decode(), int(found[2], 16)) if found else None


def incomplete(reason, stdout=b"", stderr=b"", parent=None):
    return dict(outcome="incomplete", reason=reason, status=None, stdout=stdout or b"", stderr=stderr or b"",
                parent=parent)


def wine_run(folder, wine, environment=None):
    """One run under Wine's capture parent, classified by the parent's protocol."""
    app = (folder / APPLICATION).resolve()
    try:
        child = launch(app, [], wine, capture_output=True, env=environment)
    except subprocess.TimeoutExpired as error:
        return incomplete("timeout", error.stdout, error.stderr)
    except CaptureParentFailure as failure:
        parent = dict(exit=failure.returncode, ready=failure.ready)
        report = loader_report(failure.returncode, failure.ready, failure.stderr or b"")
        if report is None:
            return incomplete("the capture parent failed without a loader report", failure.stdout, failure.stderr,
                              parent)
        return dict(outcome="loader", report=report[0], status=report[1], stdout=failure.stdout or b"",
                    stderr=failure.stderr or b"", parent=parent)
    # The parent read the status from exit.bin after its loader breakpoint.
    return dict(outcome="exit", status=child.returncode, stdout=child.stdout, stderr=child.stderr,
                parent=dict(exit=0, ready=True))


def plain_run(folder, wine):
    """The behavioral run. A loader failure before the program starts is an observation."""
    if wine:
        return wine_run(folder, wine)
    try:
        child = launch((folder / APPLICATION).resolve(), [], None, capture_output=True)
    except subprocess.TimeoutExpired as error:
        return incomplete("timeout", error.stdout, error.stderr)
    # Windows reports a loader failure as the process exit status.
    return dict(outcome="exit", status=child.returncode, stdout=child.stdout, stderr=child.stderr)


def windows_loader_run(folder):
    """Run under a Windows debugger and record the base of every image the loader maps."""
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.WaitForDebugEvent.argtypes = (ctypes.c_void_p, wintypes.DWORD)
    kernel32.ContinueDebugEvent.argtypes = (wintypes.DWORD, wintypes.DWORD, wintypes.DWORD)
    kernel32.GetFinalPathNameByHandleW.argtypes = (wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD,
                                                   wintypes.DWORD)
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    debug_only_this_process, dbg_continue, dbg_exception_not_handled = 0x2, 0x00010002, 0x80010001

    def path_of(handle):
        if not handle:
            return None
        buffer = ctypes.create_unicode_buffer(1024)
        length = kernel32.GetFinalPathNameByHandleW(handle, buffer, len(buffer), 0)
        kernel32.CloseHandle(handle)
        return buffer.value if 0 < length < len(buffer) else None

    child = subprocess.Popen([str(folder / APPLICATION)], cwd=folder, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             creationflags=debug_only_this_process)
    modules, events, exit_status = [], [], None
    event = ctypes.create_string_buffer(176)
    try:
        while exit_status is None:
            if not kernel32.WaitForDebugEvent(ctypes.addressof(event), 20000):
                raise RuntimeError(f"WaitForDebugEvent failed: {ctypes.get_last_error()}")
            code, process, thread = struct.unpack_from("<III", event)
            disposition = dbg_continue
            if code == 3:
                file, _, _, base = struct.unpack_from("<QQQQ", event, 16)
                modules.append(dict(event="create_process", base=base, path=path_of(file)))
            elif code == 6:
                file, base = struct.unpack_from("<QQ", event, 16)
                modules.append(dict(event="load_dll", base=base, path=path_of(file)))
            elif code == 1:
                exception, = struct.unpack_from("<I", event, 16)
                first, = struct.unpack_from("<I", event, 168)
                events.append(dict(event="exception", code=hexa(exception), first_chance=bool(first)))
                # Only the loader's initial breakpoint is handled. Anything else reaches the program.
                if not (first and exception == 0x80000003 and len(events) == 1):
                    disposition = dbg_exception_not_handled
            elif code == 5:
                exit_status, = struct.unpack_from("<I", event, 16)
            if not kernel32.ContinueDebugEvent(process, thread, disposition):
                raise RuntimeError(f"ContinueDebugEvent failed: {ctypes.get_last_error()}")
        stdout, stderr = child.communicate(timeout=20)
    finally:
        if child.poll() is None:
            child.kill()
            child.communicate()
    return dict(outcome="exit", status=exit_status, stdout=stdout, stderr=stderr, modules=modules,
                exceptions=events)


def loader_run(folder, wine):
    """The loader-observed run: Windows debug events, or Wine's loaddll trace channel."""
    if wine:
        run = wine_run(folder, wine, dict(os.environ, WINEDEBUG="+loaddll"))
        # Each trace line names a mapped module and its base, also for a failed start.
        trace = run["stderr"].decode(errors="replace")
        run.update(exceptions=None, modules=[dict(event="loaddll", base=int(base, 16),
                                                  path=path.replace("\\\\", "\\"), kind=kind)
                                             for path, base, kind in WINE_LOADED.findall(trace)])
        return run
    try:
        return windows_loader_run(folder)
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        return dict(incomplete(f"debugger: {error}"), modules=[], exceptions=None)


def loader_bases(modules):
    bases = {}
    for module in modules:
        name = (module.get("path") or "").replace("/", "\\").rsplit("\\", 1)[-1].lower()
        if name in (APPLICATION.lower(), LIBRARY.lower()):
            bases.setdefault(name, []).append(module["base"])
    return {name: values[0] if len(set(values)) == 1 else None for name, values in bases.items()}


def relations(output, facts, provider):
    """Derive each base from a different mechanism and relate them within one run."""
    address = output["address"]
    if address is None:
        return None
    preferred = int(facts["preferred_base"], 16)
    exports = {name: int(rva, 16) for name, rva in facts["provider"]["exports"].items()}
    app_size = int(facts["application"]["size_of_image"], 16)
    provider_size = int(facts["provider"]["size_of_image"], 16)
    entry = int(facts["application"]["entry_rva"], 16)
    # Loader import binding (two slots), base relocation, and RIP-relative execution.
    bases = dict(import_data=address["total"] - exports["provider_total"],
                 relocated_pointer=address["ref"] - exports["provider_total"],
                 import_function=address["add"] - exports["provider_add"],
                 rip_relative=address["self"] - exports["provider_add"])
    control = facts["controls"].get(provider, {})
    if "target_rva" in control and provider == "provider-decoy-pointer.dll":
        bases["relocated_pointer"] = address["ref"] - int(control["target_rva"], 16)
    if "target_rva" in control and provider == "provider-decoy-self.dll":
        bases["rip_relative"] = address["self"] - int(control["target_rva"], 16)
    app_base = address["app"] - entry
    base = bases["import_data"]
    return dict(
        application_base=hexa(app_base), provider_bases={k: hexa(v) for k, v in bases.items()},
        application_at_preferred_base=app_base == preferred,
        provider_bases_agree=len(set(bases.values())) == 1,
        provider_rebased=base != preferred,
        provider_aligned_64k=base % 0x10000 == 0,
        images_disjoint=base + provider_size <= app_base or app_base + app_size <= base,
        relocated_pointer_is_import_data=address["ref"] == address["total"],
        provider_self_is_import_function=address["self"] == address["add"])


def loader_agreement(observed, output, facts):
    """Compare the loader's own bases with the addresses the same run reported."""
    bases = loader_bases(observed["modules"])
    reported = relations(output, facts, LIBRARY) if output else None
    app = bases.get(APPLICATION.lower())
    provider = bases.get(LIBRARY.lower())
    result = dict(application=hexa(app), provider=hexa(provider))
    if reported:
        result.update(application_matches_report=app == int(reported["application_base"], 16),
                      provider_matches_report=provider == int(reported["provider_bases"]["import_data"], 16))
    return result


def stream(data):
    """A captured stream, kept losslessly when it fits the protocol's stream limit: as
    text when it is ASCII, otherwise as base64. A larger stream keeps its size and digest
    only, and its run is incomplete."""
    record = dict(bytes=len(data), sha256=digest(data))
    if len(data) > STREAM_LIMIT:
        record["retained"] = False
    elif data.isascii():
        record["text"] = data.decode("ascii")
    else:
        record["base64"] = base64.b64encode(data).decode("ascii")
    return record


def run_record(run, wine):
    """The receipt's record of one run, derived from its raw streams.

    Returns the record and the run's behavioral reading of stdout.
    """
    records = fixture_records(run["stdout"])
    output = parse_output(run["stdout"])
    outcome, reason = run["outcome"], run.get("reason")
    if outcome in CONFIRMED and max(len(run["stdout"]), len(run["stderr"])) > STREAM_LIMIT:
        outcome, reason = "incomplete", f"a stream exceeds the {STREAM_LIMIT}-byte retention limit"
    record = dict(outcome=outcome, status=hexa(run["status"]), stdout=stream(run["stdout"]),
                  stderr=stream(run["stderr"]), fixture_records=[kind for kind, *_ in records],
                  malformed_output=output["malformed"],
                  observation_written=any(kind == "address" for kind, *_ in records),
                  storage=next((values for kind, values, *_ in records if kind == "storage"), None))
    if reason:
        record["reason"] = reason
    if wine:
        record["capture_parent"] = run.get("parent")
    if run.get("report"):
        record["loader_report"] = run["report"]
    return record, output


def observe_case(name, directory, facts, wine, workspace):
    provider, kind = CASES[name]
    folder = stage(directory, provider, workspace)
    for staged, original in ((APPLICATION, APPLICATION), (LIBRARY, provider)):
        if digest((folder / staged).read_bytes()) != facts["files"][original]:
            raise ValueError(f"staged {staged} differs from {original}")
    plain = plain_run(folder, wine)
    record, output = run_record(plain, wine)
    stub = WINE_STUB.search(plain["stdout"] + plain["stderr"]) if wine else None
    record.update(meaning=STATUSES.get(plain["status"]), wine_stub=stub[1].decode().lower() if stub else None)
    case = dict(provider=provider, provider_sha256=facts["files"][provider], kind=kind, plain=record,
                relations=relations(output, facts, provider))
    loader = loader_run(folder, wine)
    record, loader_output = run_record(loader, wine)
    record.update(
        method="Wine +loaddll trace" if wine else "Windows debug events",
        modules=[dict(event=m["event"], base=hexa(m["base"]),
                      file=(m.get("path") or "").replace("/", "\\").rsplit("\\", 1)[-1]) for m in loader["modules"]],
        exceptions=loader.get("exceptions"),
        relations=relations(loader_output, facts, provider),
        agreement=loader_agreement(loader, loader_output if loader_output["address"] else None, facts))
    case["loader"] = record
    shutil.rmtree(folder)
    return case


def environment(wine):
    identity = dict(host=platform.platform(), machine=platform.machine(), python=platform.python_version(),
                    run=os.getenv("GITHUB_RUN_ID"), attempt=os.getenv("GITHUB_RUN_ATTEMPT"),
                    commit=os.getenv("GITHUB_SHA"))
    if wine:
        identity.update(image=os.environ["FORGE_REFERENCE_IMAGE"],
                        wine=subprocess.check_output([wine, "--version"], text=True, timeout=30).strip(),
                        package=subprocess.check_output(["dpkg-query", "-W", "wine64", "libwine"], text=True,
                                                        timeout=30).strip())
    else:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as key:
            for value in ("ProductName", "EditionID", "DisplayVersion", "CurrentBuild", "UBR"):
                try:
                    identity[value] = winreg.QueryValueEx(key, value)[0]
                except OSError:
                    identity[value] = None
        identity.update(image=os.getenv("ImageVersion"), edition=platform.win32_edition(),
                        architecture=os.getenv("PROCESSOR_ARCHITECTURE"))
    return identity


def contract(case):
    """The outcome of one case that a later run of the same backend must reproduce.
    Absolute addresses and a backend's own diagnostics are not part of it."""
    plain = case["plain"]
    row = dict(outcome=plain["outcome"], status=plain["status"], fixture_output=bool(plain["fixture_records"]),
               observation_written=plain["observation_written"], storage=plain["storage"])
    if case["kind"] == "behavior":
        row.update(stderr_bytes=plain["stderr"]["bytes"], malformed_output=plain["malformed_output"])
    if plain["wine_stub"]:
        row["wine_stub"] = plain["wine_stub"]
    if case["relations"]:
        row["relations"] = {k: v for k, v in case["relations"].items() if isinstance(v, bool)}
    loader = case["loader"]
    row["loader"] = dict(outcome=loader["outcome"], status=loader["status"],
                         fixture_output=bool(loader["fixture_records"]),
                         relations={k: v for k, v in (loader["relations"] or {}).items() if isinstance(v, bool)},
                         agreement={k: v for k, v in loader["agreement"].items() if isinstance(v, bool)})
    if case["kind"] == "behavior":
        row["loader"]["malformed_output"] = loader["malformed_output"]
    return row


def structural_failures(label, run):
    """Requirements of one run of a structurally rejected provider, from its complete record."""
    status = None if run["status"] is None else int(run["status"], 16)
    failures = []
    # Backends may reject at different points, so each run needs its own confirmed rejection.
    if run["outcome"] not in CONFIRMED:
        failures.append(f"{label}: the observation is {run['outcome']}, not a confirmed target exit or loader "
                        "outcome")
    if status in (None, 0, *STATUSES):
        failures.append(f"{label}: status {run['status']} is not evidence of a structural rejection")
    if run["fixture_records"]:
        failures.append(f"{label}: the application wrote fixture output with a structurally rejected provider")
    return failures


def behavioral_failures(name, label, run, relations, agreement, wine):
    """Requirements of one run of a behavioral case, from its complete record.

    The plain run and the loader run are checked by this one function. The loader run adds
    only its own observation: its reported addresses against the loader's module bases.
    """
    expected = BEHAVIOR[name]
    failures = []

    def require(condition, message):
        if not condition:
            failures.append(f"{label}: {message}")

    require(run["outcome"] == "exit", f"the observation is {run['outcome']}, not a target exit")
    require(run["status"] == hexa(expected["status"]), f"status {run['status']} is not {hexa(expected['status'])}")
    require(run["malformed_output"] is False and run["fixture_records"] == expected["records"],
            "missing, duplicate, out-of-order or malformed fixture records")
    if name == "positive":
        require(run["storage"] == expected["storage"], "shared storage did not reach 42")
    else:
        # The decoy check must fail before anything is written through the pointer.
        require(run["storage"] is None, "the application continued past a failed identity check")
    # Wine's loader run carries the +loaddll trace on standard error. Every other run stays silent.
    require(run["stderr"]["bytes"] == 0 or (wine and label == "loader run"), "unexpected standard error output")
    if relations is None:
        failures.append(f"{label}: no address record to derive the image relations from")
    else:
        for flag in ("application_at_preferred_base", "provider_bases_agree", "provider_rebased",
                     "provider_aligned_64k", "images_disjoint"):
            require(relations[flag] is True, f"{flag} does not hold")
        for flag, holds in zip(IDENTITY, expected["identity"]):
            require(relations[flag] is holds, f"{flag} {'does not hold' if holds else 'unexpectedly holds'}")
    if agreement is not None:
        require(agreement.get("application_matches_report") is True
                and agreement.get("provider_matches_report") is True,
                "the loader's bases differ from the addresses the same run reported")
    return failures


def requirements(name, case, wine):
    """The fixture contract, independent of any retained observation. Returns violations.

    It reads the complete record of each run, before contract() projects anything away.
    """
    prefix = f"{name}: "
    if CASES[name][1] == "loader":
        runs = (("plain run", case["plain"]), ("loader run", case["loader"]))
        return [prefix + failure for label, run in runs for failure in structural_failures(label, run)]
    loader = case["loader"]
    runs = (("plain run", case["plain"], case["relations"], None),
            ("loader run", loader, loader["relations"], loader["agreement"]))
    return [prefix + failure for label, run, relations, agreement in runs
            for failure in behavioral_failures(name, label, run, relations, agreement, wine)]


def publish(label, data):
    """Copy a retained file into the job log. Hosted artifacts expire, and logs are kept longer."""
    print(f"provider-pair evidence {label} sha256={digest(data)} bytes={len(data)} begin")
    print(data.decode("ascii"), end="")
    print(f"provider-pair evidence {label} end", flush=True)


def observe(directory, destination, wine, capture):
    directory = directory.resolve()
    facts, inputs = producer(directory)
    backend = "wine" if wine else "windows"
    if not wine:
        import ctypes
        # Loader failures must end the child rather than wait on an error dialog.
        ctypes.windll.kernel32.SetErrorMode(0x8003)
    destination.mkdir(parents=True, exist_ok=True)
    report = dict(schema_version=SCHEMA_VERSION, backend=backend, environment=environment(wine),
                  producer=dict(manifest_sha256=os.environ["PE_MANIFEST_SHA256"], **inputs,
                                toolchain=facts["toolchain"], sources=facts["sources"]),
                  cases={})
    with tempfile.TemporaryDirectory() as workspace:
        for name in CASES:
            report["cases"][name] = observe_case(name, directory, facts, wine, workspace)
    observed = {name: contract(case) for name, case in report["cases"].items()}
    failures = [failure for name, case in report["cases"].items() for failure in requirements(name, case, bool(wine))]
    report.update(contract=observed, requirement_failures=failures)
    # The receipt is written and published even when it records failures, as a diagnostic.
    receipt = (json.dumps(report, indent=2) + "\n").encode("ascii")
    (destination / f"provider-pair-{backend}.json").write_bytes(receipt)
    for label, data in ((f"provider-pair-{backend}.json", receipt), (FACTS, (directory / FACTS).read_bytes()),
                        ("SHA256SUMS", (directory / "SHA256SUMS").read_bytes())):
        publish(label, data)
    if failures:
        raise ValueError("\n".join(failures))
    if capture:
        return
    expected = json.loads((HERE / "provider-pair.json").read_text())[backend]
    if observed != expected:
        differing = sorted(k for k in expected.keys() | observed.keys() if expected.get(k) != observed.get(k))
        raise ValueError(f"{backend} provider-pair observations differ for {differing}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--capture", action="store_true")
    arguments = parser.parse_args()
    observe(arguments.fixtures, arguments.output, os.environ.get("FORGE_WINE"), arguments.capture)
