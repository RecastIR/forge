"""Capture redirected legacy streams from the same producer PE on Windows and Wine."""
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

import lifecycle


def stream_digest(data):
    return f"{len(data)} bytes sha256={hashlib.sha256(data).hexdigest()}"


def summarize(data):
    return data.hex() if len(data) < 64 else stream_digest(data)


def evidence(backend):
    return json.loads(Path(__file__).with_name(f"crt-stream-{backend}.json").read_bytes())


def block_records(cases, setup=None):
    """Project the three independent C observations onto the assembly fixture's record layout."""
    output = cases[f"{setup}-16" if setup else "16"]
    initial = output["records"][:3]
    rows = []
    for case, index in (("06", 1), ("18", 0), (None, 1)):
        row = (cases[case] if case else output)["records"][3]
        rows.append(struct.pack("<Q4I", *row[:3], row[7], initial[index][8]))
    return b"".join(rows)


def focused_output(backend, name, directory):
    baseline = evidence(backend)
    pe = directory / f"crt-stream-{name}.exe"
    if hashlib.sha256(pe.read_bytes()).hexdigest() != baseline["inputs"][pe.name]:
        raise ValueError(f"unexpected {name} PE")
    if name == "block":
        return 42, b"A\0\r\n\r\r\nZ" + bytes(8186), block_records(baseline["cases"])
    row = baseline["cases"][pe.name]
    return row["status"], bytes.fromhex(row["stdout"]), bytes.fromhex(row["stderr"])


class CaptureParentFailure(RuntimeError):
    """Wine's capture parent reported no fixture exit status.

    The message is the established one. The parent's own exit status, whether it
    wrote its readiness record, and its complete captured streams (None when not
    captured) are kept so that a caller can interpret the parent's protocol itself.
    `record` is the forge.wine-capture-failure.v2 record. Its `failure_record`
    classifies the parent's own report, and `attribution` is `capture-parent` only
    when the parent demonstrably reported; otherwise it is `unresolved`. A missing
    record never attributes the failure to Wine: the parent may not have run, may
    have been killed, or may have lost its record and stderr together.
    """

    def __init__(self, message, returncode, ready, stdout, stderr, record=None):
        super().__init__(message)
        self.returncode = returncode
        self.ready = ready
        self.stdout = stdout
        self.stderr = stderr
        self.record = record


def stream_identity(data):
    return None if data is None else {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


# capture.c's report_failure() format and each category's exit status.
FAILURE_RECORD = re.compile(r"category=(usage|operation|capture|loader) code=0x([0-9a-f]{8})(?: detail=([^\n]*))?\n")
CATEGORY_STATUS = {"loader": 1, "operation": 2, "capture": 3, "usage": 64}
PUBLICATION_FAILURE = re.compile(rb"failure record not published: (create|write|flush|close|rename|format) "
                                 rb"\(Win32 (\d+)\)")


def classify_failure_record(status, text, temporary_left, stderr):
    """Classify the capture parent's failure report and attribute the failure.

    States: `valid` (complete, well-formed and consistent with the exit status),
    `inconsistent` (well-formed but for another status), `malformed` (present but
    not one complete record), `publication-failed` (the parent reported on stderr
    that it could not publish), `incomplete-publication` (only its temporary file
    remains) and `missing`. Only `valid`, or `publication-failed` with one of the
    parent's category statuses, shows that the parent itself reported; every other
    state leaves the failure unresolved.
    """
    published = PUBLICATION_FAILURE.search(stderr or b"")
    if text is not None:
        match = FAILURE_RECORD.fullmatch(text)
        if match is None:
            state = {"state": "malformed"}
        else:
            category, code, detail = match.groups()
            state = {"state": "valid" if CATEGORY_STATUS[category] == status else "inconsistent",
                     "category": category, "code": int(code, 16), "detail": detail}
    elif published:
        state = {"state": "publication-failed", "step": published.group(1).decode(),
                 "win32_error": int(published.group(2))}
    elif temporary_left:
        state = {"state": "incomplete-publication"}
    else:
        state = {"state": "missing"}
    reported_by_parent = state["state"] == "valid" or (state["state"] == "publication-failed"
                                                       and status in CATEGORY_STATUS.values())
    attribution = "capture-parent" if reported_by_parent else "unresolved"
    return state, attribution


def capture_failure_record(pe, args, run, work):
    """Describe a failed capture parent from its work directory and exit status."""
    reported = work / "failure"
    text = reported.read_text("utf-8", "replace") if reported.is_file() else None
    state, attribution = classify_failure_record(run.returncode, text, (work / "failure.tmp").is_file(), run.stderr)
    return {"schema": "forge.wine-capture-failure.v2", "pe": pe.name, "args": list(args),
            "parent_exit": run.returncode, "ready": (work / "ready").is_file(),
            "exit_record": (work / "exit.bin").is_file(),
            "parent_failure": text, "failure_record": state, "attribution": attribution,
            "stdout": stream_identity(run.stdout), "stderr": stream_identity(run.stderr),
            "lifecycle": getattr(run, "lifecycle", None)}


def launch(pe, args, wine, private=False, **streams):
    """Run one guest PE natively or under Wine's capture parent.

    A missed deadline raises lifecycle.LifecycleTimeout (a TimeoutExpired) whose
    lifecycle record is retained before the exception propagates.
    """
    try:
        if not wine:
            with open(os.devnull, "rb") as stdin:
                return lifecycle.run([pe, *args], 20, stdin=stdin, private=private, **streams)
        return launch_wine(pe, args, wine, private, **streams)
    except (lifecycle.LifecycleTimeout, lifecycle.ObserverFailure) as error:
        lifecycle.retain(error.lifecycle, Path(pe).stem)
        raise


def launch_wine(pe, args, wine, private, **streams):
    app = "Z:" + str(pe).replace("/", "\\")
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        (work / "command.bin").write_bytes(subprocess.list2cmdline([app, *args]).encode("utf-16-le"))
        run = lifecycle.run([wine, r"Z:\opt\forge\capture.exe", app, "65536", "inherit"], 30,
                            cwd=work, private=private, **streams)
        ready = (work / "ready").is_file()
        if run.returncode or not ready:
            record = capture_failure_record(pe, args, run, work)
            detail = (run.stderr or b"")[-512:]
            failure = CaptureParentFailure(f"Wine capture parent failed before reporting {pe.name} {args}: "
                                           f"exit {run.returncode}, stderr {detail!r}",
                                           run.returncode, ready, run.stdout, run.stderr, record)
            retained = lifecycle.retain(record, f"{Path(pe).stem}-capture-parent")
            if retained is None:
                print(json.dumps(record, sort_keys=True), file=sys.stderr, flush=True)
            raise failure
        status, = struct.unpack("<I", (work / "exit.bin").read_bytes())
        return subprocess.CompletedProcess([pe, *args], status, run.stdout, run.stderr)


def stream_observation(case, status, stdout, stderr, expected, wine):
    record = struct.Struct("<12Q")
    records, output = (stdout, stderr) if case % 2 else (stderr, stdout)
    end = len(expected["records"]) * record.size
    if not wine and case in (36, 37):
        # A short or displaced record can overlap the diagnostic on stderr. Only
        # publish fields known to be records, including on comparison failures.
        prefix = b"".join(record.pack(*fields) for fields in expected["records"])
        if not records.startswith(prefix):
            raise ValueError("fatal CRT stream record prefix differs")
        if case == 37 and len(records) != end:
            raise ValueError("unexpected bytes after fatal CRT stream records")
        return dict(status=status, records=expected["records"], output=stream_digest(output),
                    log_suffix=stream_digest(records[end:]) if case == 36 else "")

    if len(records) < end:
        raise ValueError("missing CRT stream records")
    fields = list(record.iter_unpack(records[:end]))
    suffix = records[end:]
    row = dict(status=status, records=fields, output=summarize(output))
    if wine and status == 0xc0000005:
        # Wine writes the debugger report to stdout and the launch notice to stderr.
        report, notice = (suffix, output) if case % 2 else (output, suffix)
        if not (report.startswith(b"Unhandled exception: page fault on ") and
                notice.startswith(b"wine: Unhandled page fault on ")):
            raise ValueError("unexpected bytes at Wine debugger boundary")
        row["output"] = "wine page fault"
    elif case // 2 == 18:
        row["log_suffix"] = suffix.hex()
    elif suffix:
        raise ValueError("unexpected bytes after CRT stream records")
    return row


def producer_inputs(directory):
    manifest = (directory / "SHA256SUMS").read_bytes()
    if hashlib.sha256(manifest).hexdigest() != os.environ["PE_MANIFEST_SHA256"]:
        raise ValueError("producer manifest checksum mismatch")
    return {name: sha for sha, name in (line.split("  ", 1) for line in manifest.decode().splitlines())}


def retain_stream_timeout(prefix, case, redirect, wine, error):
    """Preserve available timeout observations without publishing fatal prose."""
    private = not wine and case in (36, 37)
    command = error.cmd
    command = [str(arg) for arg in command] if isinstance(command, (tuple, list)) else str(command)
    detail = {"schema": "forge.crt-stream-timeout.v1", "case": case, "redirect": redirect,
              "backend": "wine" if wine else "windows", "command": command,
              "timeout_seconds": error.timeout, "status": "timeout", "streams": {}}
    for stream, captured in (("stdout", error.output), ("stderr", error.stderr)):
        path = prefix.with_suffix("." + stream)
        if private:
            detail["streams"][stream] = {"retained": False, "reason": "Windows fatal diagnostic capture suppressed"}
            continue
        if redirect == "pipe" and captured is not None:
            path.write_bytes(captured)
        if path.is_file():
            raw = path.read_bytes()
            detail["streams"][stream] = {"retained": True, "path": path.name, "size": len(raw),
                                           "sha256": hashlib.sha256(raw).hexdigest()}
        else:
            detail["streams"][stream] = {"retained": False, "reason": "partial stream unavailable"}
    if getattr(error, "lifecycle", None) is not None:
        detail["lifecycle"] = error.lifecycle
    prefix.with_suffix(".timeout.json").write_text(json.dumps(detail, indent=2) + "\n", encoding="utf-8")


def observe_stream_case(pe, case, redirect, destination, expected, wine):
    args = [f"{case:02}"]
    prefix = destination / f"{redirect}-{case:02}"
    out, err = prefix.with_suffix(".stdout"), prefix.with_suffix(".stderr")
    private = not wine and case in (36, 37)
    try:
        if redirect == "pipe":
            run = launch(pe, args, wine, private=private, capture_output=True)
            stdout, stderr = run.stdout, run.stderr
            if not private:
                out.write_bytes(stdout)
                err.write_bytes(stderr)
        elif private:
            with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
                run = launch(pe, args, wine, private=True, stdout=output, stderr=errors)
                output.seek(0)
                errors.seek(0)
                stdout, stderr = output.read(), errors.read()
        else:
            with out.open("wb") as output, err.open("wb") as errors:
                run = launch(pe, args, wine, stdout=output, stderr=errors)
            stdout, stderr = out.read_bytes(), err.read_bytes()
    except subprocess.TimeoutExpired as error:
        try:
            retain_stream_timeout(prefix, case, redirect, wine, error)
        except OSError as retention_error:
            print(f"Could not retain timeout evidence for {prefix.name}: {retention_error}", file=sys.stderr)
        raise
    status = run.returncode & 0xffffffff
    try:
        row = stream_observation(case, status, stdout, stderr, expected, wine)
    except ValueError as exc:
        raise ValueError(f"{prefix.name}: {exc}") from exc
    print(prefix.name, hex(status), row["records"][3:], row["output"], flush=True)
    return row


def observe(directory, destination, wine=None):
    # Claim a new Windows capture directory before running any probes. Older
    # directories can contain raw diagnostics, including an old observations.json.
    destination.mkdir(parents=True, exist_ok=bool(wine))
    pe = (directory / "crt-stream-reference.exe").resolve()
    digest = hashlib.sha256(pe.read_bytes()).hexdigest()
    backend = "wine" if wine else "windows"
    expected = evidence(backend)
    declared = producer_inputs(directory)
    for name, checksum in {pe.name: expected["observer"], **expected["inputs"]}.items():
        if declared.get(name) != checksum or hashlib.sha256((directory / name).read_bytes()).hexdigest() != checksum:
            raise ValueError(f"{backend}: {name} checksum mismatch")
    from crt_puts import observe_puts
    observe_puts(directory, destination, wine, declared, launch, windows_output_failure)
    observed = {}
    if not wine:
        dll = Path(os.environ["SystemRoot"]) / "System32/msvcrt.dll"
        version = subprocess.check_output(["powershell", "-NoProfile", "-Command",
            "(Get-Item $env:SystemRoot/System32/msvcrt.dll).VersionInfo.FileVersion"], text=True).strip()
        print("Windows MSVCRT", version, hashlib.sha256(dll.read_bytes()).hexdigest(), digest, flush=True)
    for redirect in ("pipe", "file"):
        for case in range(48):
            key = f"{redirect}-{case:02}"
            observed[key] = observe_stream_case(pe, case, redirect, destination,
                                                expected["cases"][f"{case:02}"], wine)
    for pe_name in ("crt-stream-return.exe", "crt-stream-exit.exe", "crt-stream-state.exe", "crt-stream-sections.exe"):
        focus = (directory / pe_name).resolve()
        checksum = hashlib.sha256(focus.read_bytes()).hexdigest()
        for merged in (False, True):
            run = launch(focus, [], wine, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT if merged else subprocess.PIPE)
            key = pe_name + ("-merged" if merged else "")
            observed[key] = dict(status=run.returncode, stdout=run.stdout.hex(),
                                 stderr=(run.stderr or b"").hex())
            print(key, checksum, observed[key], flush=True)
    invalid = (directory / "crt-stream-invalid.exe").resolve()
    if not wine:
        run = launch(invalid, [], wine, capture_output=True)
        if (run.returncode & 0xffffffff, run.stdout, run.stderr) != (0xc0000005, b"", b""):
            raise ValueError(f"invalid FILE: {run.returncode:#x} {run.stdout.hex()} {run.stderr.hex()}")
    block = (directory / "crt-stream-block.exe").resolve()
    run = launch(block, [], wine, capture_output=True)
    if (run.returncode, run.stdout, run.stderr) != focused_output(backend, "block", directory):
        raise ValueError(f"{backend}: direct transfer record mismatch {run.stderr.hex()}")
    if not wine:
        observed.update(output_failures(pe, destination))
        output_failures(block, destination, block=True)
    # JSON normalizes the unpacked tuples to arrays. Both redirections must match
    # each independently captured row, including statuses and output hashes.
    checked = set()
    for key, row in json.loads(json.dumps(observed)).items():
        case = key.split("-", 1)[1] if key.startswith(("pipe-", "file-")) else key
        checked.add(case)
        if row != expected["cases"][case]:
            raise ValueError(f"{backend} {key}: observed {row}, expected {expected['cases'][case]}")
    if checked != expected["cases"].keys():
        raise ValueError(f"{backend}: missing observations {expected['cases'].keys() - checked}")
    (destination / "observations.json").write_text(json.dumps(observed, indent=2))
    print(f"{backend}: verified {len(observed)} observations")


def windows_output_failure(pe, args, name, log):
    import _winapi
    import msvcrt
    if name == "missing":
        info = subprocess.STARTUPINFO()
        info.dwFlags |= subprocess.STARTF_USESTDHANDLES
        info.hStdInput = info.hStdOutput = 0
        info.hStdError = msvcrt.get_osfhandle(log.fileno())
        os.set_handle_inheritable(info.hStdError, True)
        run = subprocess.run([pe, *args], startupinfo=info, close_fds=False,
                             timeout=20)
        output = b""
    else:
        if name == "prefix":
            r_handle, w_handle = _winapi.CreatePipe(None, 16384)
            read = msvcrt.open_osfhandle(r_handle, os.O_RDONLY | os.O_BINARY)
            write = msvcrt.open_osfhandle(w_handle, os.O_WRONLY | os.O_BINARY)
        else:
            read, write = os.pipe()
        with os.fdopen(write, "wb", buffering=0) as writer:
            if name == "broken":
                os.close(read)
            else:
                os.set_blocking(write, False)
                # The DLL fills a 5120-byte staging area until at least
                # 5119 physical bytes are ready or the input is exhausted.
                room = {"prefix": 5119, "short": 7, "full": 0}[name]
                filled = 0
                while filled < 1 << 20:
                    try:
                        n = writer.write(b"F" * 4096)
                    except OSError:
                        break
                    if not n:
                        break
                    filled += n
                if not room < filled < 1 << 20 or (room and os.read(read, room) != b"F" * room):
                    raise ValueError("nonblocking pipe did not reach its capacity")
            run = launch(pe, args, None, stdout=writer, stderr=log)
        output = b""
        if name in ("short", "prefix", "full"):
            with os.fdopen(read, "rb") as reader:
                remaining = reader.read()
            if not remaining.startswith(b"F" * (filled - room)):
                raise ValueError("child modified pipe prefix")
            output = remaining[filled - room:]
    return run, output


def output_failures(pe, directory, block=False):
    """Keep the diagnostic channel independent of the deliberately unusable stdout."""
    rows = {}
    for name in ("missing", "broken", "short", "prefix"):
        for case in ((16,) if block or name == "prefix" else (0, 16)):
            with (directory / (("block-" if block else "") + f"{name}-{case}.records")).open("wb") as log:
                run, output = windows_output_failure(pe, [f"{case:02}"], name, log)
            raw = Path(log.name).read_bytes()
            if block:
                cases = evidence("windows")["cases"]
                baseline = cases[f"{name}-16"]
                # The C observer adds two independent Win32 markers after the CRT call.
                wanted = "" if name == "short" else baseline["output"]
                if (run.returncode, summarize(output), raw) != (42, wanted, block_records(cases, name)):
                    raise ValueError(f"block {name}: {run.returncode} {summarize(output)} {raw.hex()}")
                continue
            fields = list(struct.iter_unpack("<12Q", raw))
            key = f"{name}-{case}"
            rows[key] = dict(status=run.returncode & 0xffffffff, records=fields, output=summarize(output))
            print(key, rows[key], flush=True)
    return rows


if __name__ == "__main__":
    observe(Path(sys.argv[1]), Path(sys.argv[2]), os.environ.get("FORGE_WINE"))
