"""Verify the original Windows fatal CRT probes without publishing their prose."""
import argparse
from functools import cache
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from crt_streams import producer_inputs

BASELINE = Path(__file__).resolve().parents[1] / "fixtures/startup/amsg-exit/windows-observations.json"
HISTORICAL_ARCHIVE_SHA256 = "d2781aae0442c28d4ea9e2ccb479f19811a28e2090403c35ea7d36b4e6e53379"
OBSERVER = Path(__file__).with_name("amsg-exit") / "observe.py"

PREFIX = b"\r\nruntime error "
PROSE_IDS = frozenset((2, 8, 9, 10, 16, 17, 18, 19, 24, 25, 26, 27, 28, 30, 31, 32, 33, 34))
MULTILINE_IDS = frozenset((10, 31, 33, 34))
SWEEP_IDS = (*range(257), 32767, 2147483647)


def byte_identity(data):
    return {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def prose_frame(number, data):
    """Check the delimiters bordering the explanatory fields of the listed IDs."""
    code = f"R{6000 + number}".encode("ascii") if number != 10 else b""
    header = PREFIX + code + b"\r\n"
    if number not in (10, 34):
        header += b"- "
    # Each explanatory line is nonempty. Only these four IDs carry an embedded bare LF.
    line = rb"[^\r\n]+"
    body = line + (rb"\n" + line if number in MULTILINE_IDS else b"") + rb"\r\n"
    if not data.startswith(header) or not re.fullmatch(body, data[len(header):]):
        raise ValueError(f"_amsg_exit({number}): unexpected explanatory field framing")
    return {"header_hex": header.hex(), "line_endings": ["lf", "crlf"] if number in MULTILINE_IDS else ["crlf"]}


def summarize_case(row, number=None):
    result = {"exit_code": row["exit_code"]}
    if "stdout_hex" in row:
        stdout = bytes.fromhex(row["stdout_hex"])
        if stdout not in (b"", b"M"):
            raise ValueError("unexpected stdout in Windows fatal probe")
        result["stdout_hex"] = stdout.hex()
    if "stderr_hex" in row:
        stderr = bytes.fromhex(row["stderr_hex"])
        result["stderr"] = byte_identity(stderr)
        if number in PROSE_IDS:
            result["stderr_frame"] = prose_frame(number, stderr)
    for screen in ("before", "after"):
        if screen in row:
            result[screen] = {key: row[screen][key] for key in ("screen_size", "cursor", "raw_sha256")}
    return result


def windows_observations(raw):
    """Project the legacy capture JSON into evidence with no recoverable diagnostic prose."""
    cases = {}
    for label, modes in raw["cases"].items():
        number = 31 if label == "marker-fatal" else int(label) if label.lstrip("-").isdigit() else None
        cases[label] = {mode: summarize_case(row, number) for mode, row in modes.items()}

    sweep = raw["error_id_sweep"]
    if set(sweep) != {str(number) for number in SWEEP_IDS}:
        raise ValueError("missing or extra Windows fatal sweep inputs")
    groups = {}
    for number in SWEEP_IDS:
        row = summarize_case(sweep[str(number)], number)
        key = json.dumps(row, sort_keys=True)
        if key not in groups:
            groups[key] = {"arguments": [], **row}
        groups[key]["arguments"].append(number)
    return {"cases": cases, "error_id_sweep": list(groups.values())}


def historical_summary(archive):
    if byte_identity(archive.read_bytes())["sha256"] != HISTORICAL_ARCHIVE_SHA256:
        raise ValueError("unexpected historical Windows archive SHA-256")
    with ZipFile(archive) as capture:
        raw = json.loads(capture.read("results.json"))
        dll_version = json.loads(capture.read("msvcrt-version.json"))
        os_version = json.loads(capture.read("windows-version.json"))
        # The aggregate lists the exact observations. Verify its byte fields against the
        # original separate files as well, including UTF-16LE cells where available.
        runs = [(f"{'control' if case == 'console-control' else case}-{mode}", row)
                for case, modes in raw["cases"].items() for mode, row in modes.items()]
        runs += [(f"sweep-{number}-pipe", row) for number, row in raw["error_id_sweep"].items()]
        for directory, row in runs:
            status = re.search(rb"^exit=(\d+)\r?$", capture.read(f"{directory}/observation.txt"), re.M)
            if status is None or int(status[1]) != row["exit_code"]:
                raise ValueError(f"historical {directory} exit status disagrees with results.json")
            for stream in ("stdout", "stderr"):
                field = stream + "_hex"
                if field in row and capture.read(f"{directory}/{stream}.bin").hex() != row[field]:
                    raise ValueError(f"historical {directory} {stream} disagrees with results.json")
            for screen in ("before", "after"):
                if screen in row:
                    actual = byte_identity(capture.read(f"{directory}/{screen}.utf16le"))["sha256"]
                    if actual != row[screen]["raw_sha256"]:
                        raise ValueError(f"historical {directory} {screen} disagrees with results.json")
    return {
        "source_archive": {"sha256": HISTORICAL_ARCHIVE_SHA256, "actions_artifact": 14477504752,
                           "msvcrt_version": dll_version, "windows_version": os_version},
        "environment": raw["environment"],
        "pe_sha256": raw["pe_sha256"],
        "observations": windows_observations(raw),
    }


def windows_evidence():
    return json.loads(BASELINE.read_bytes())


def check_windows_reference(observed, expected):
    for case in sorted(observed["cases"].keys() | expected["cases"].keys()):
        if observed["cases"].get(case) != expected["cases"].get(case):
            raise ValueError(f"Windows _amsg_exit case {case}: observed behavior differs from reference")
    if observed["error_id_sweep"] != expected["error_id_sweep"]:
        raise ValueError("Windows _amsg_exit sweep differs from reference")


# Operational records only: the observed status, the launcher's own diagnostics and
# the observer's wait/termination/drain results. They never contain guest output.
RETAINED_OPERATIONAL_FILES = frozenset({"observation.txt", "launcher-stderr.bin", "lifecycle.txt"})


def retain_windows_failure(work, destination, error, inputs, observer_sha256):
    """Keep operational diagnostics and identities, never captured CRT prose."""
    destination.mkdir(parents=True, exist_ok=False)
    failure = {"type": type(error).__name__}
    for field in ("returncode", "timeout"):
        if hasattr(error, field):
            failure[field] = getattr(error, field)
    if hasattr(error, "cmd"):
        command = error.cmd
        failure["command"] = ([str(arg) for arg in command]
                              if isinstance(command, (list, tuple)) else str(command))
    report = {"schema": "forge.amsg-exit-failure.v1", "failure": failure, "records": [],
              "observer_sha256": observer_sha256,
              "producer_manifest_sha256": byte_identity((inputs / "SHA256SUMS").read_bytes())["sha256"],
              "raw_aggregate": "not-retained-or-incomplete",
              "retention": "Only observation.txt, launcher-stderr.bin and lifecycle.txt are copied. Original stream, screen and "
                           "aggregate bytes are represented by lengths/digests; diagnostic prose and executable "
                           "products are omitted."}
    raw = work / "raw"
    for path in sorted(raw.rglob("*")):
        if not path.is_file() or path.is_symlink() or path.suffix.lower() == ".exe":
            continue
        relative = path.relative_to(work)
        copied = path.name in RETAINED_OPERATIONAL_FILES
        report["records"].append({"path": relative.as_posix(), **byte_identity(path.read_bytes()),
                                  "retained": copied})
        if copied:
            output = destination / relative
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, output)
    aggregate = raw / "results.json"
    if aggregate.is_file():
        try:
            recorded = json.loads(aggregate.read_bytes())
        except (ValueError, UnicodeError):
            report["raw_aggregate"] = "invalid-json"
        else:
            if isinstance(recorded, dict):
                report["raw_aggregate"] = "metadata-retained; observation bytes omitted"
                report["environment"] = recorded.get("environment")
                report["pe_sha256"] = recorded.get("pe_sha256")
    (destination / "failure.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def verify_windows(inputs, observer, observer_sha256, failure_directory=None):
    historical = windows_evidence()
    declared = producer_inputs(inputs)
    validate_file(observer, observer_sha256)
    with tempfile.TemporaryDirectory(prefix="forge-amsg-") as scratch:
        work = Path(scratch)
        try:
            shutil.copyfile(observer, work / "capture.exe")
            for name, checksum in historical["pe_sha256"].items():
                if name == "capture.exe":
                    # Shared observer source gained abort modes after the historical capture.
                    continue
                if declared.get(name) != checksum:
                    raise ValueError(f"{name}: historical PE differs from the native producer manifest")
                validate_file(inputs / name, checksum)
                shutil.copyfile(inputs / name, work / name)
            subprocess.run([sys.executable, "-B", str(OBSERVER), "--sweep"], cwd=work, check=True, timeout=360)
            raw = json.loads((work / "raw/results.json").read_bytes())
            if raw["pe_sha256"] != {**historical["pe_sha256"], "capture.exe": observer_sha256}:
                raise ValueError("Windows _amsg_exit inputs differ from the verified PE set")
            for field in ("dll_sha256", "architecture", "user_ui_language"):
                if raw["environment"].get(field) != historical["environment"][field]:
                    raise ValueError(f"Windows _amsg_exit reference identity changed for {field}")
            observed = windows_observations(raw)
            check_windows_reference(observed, historical["observations"])
            check_forge_sweep(observed)
            return {
                "environment": raw["environment"],
                "pe_sha256": raw["pe_sha256"],
                "producer_manifest_sha256": byte_identity((inputs / "SHA256SUMS").read_bytes())["sha256"],
                "observer_source_sha256": byte_identity(OBSERVER.with_name("capture.c").read_bytes())["sha256"],
                "observations": observed,
            }
        except Exception as error:
            if failure_directory is not None:
                try:
                    retain_windows_failure(work, failure_directory, error, inputs, observer_sha256)
                except (OSError, ValueError, TypeError) as retention_error:
                    print(f"Could not retain Windows fatal-probe failure evidence: {retention_error}", file=sys.stderr)
            raise


def validate_file(path, checksum):
    if byte_identity(path.read_bytes())["sha256"] != checksum:
        raise ValueError(f"{path.name}: SHA-256 mismatch")


@cache
def forge_messages():
    return json.loads(BASELINE.with_name("forge-stderr.json").read_bytes())


def expected_fatal_message(number):
    messages = forge_messages()
    return messages.get(str(number), messages["unknown"]).encode("ascii")


def forge_stderr(row, number):
    message = b"" if number is None else expected_fatal_message(number)
    if number in PROSE_IDS:
        if prose_frame(number, message) != row["stderr_frame"]:
            raise ValueError(f"_amsg_exit({number}): Forge framing differs from the Windows evidence")
    elif byte_identity(message) != row["stderr"]:
        raise ValueError(f"_amsg_exit({number}): exact stderr differs from the Windows evidence")
    return message


def check_forge_sweep(observations):
    rows = [(number, group) for group in observations["error_id_sweep"] for number in group["arguments"]]
    rows.extend((int(case), modes["pipe"]) for case, modes in observations["cases"].items()
                if case.startswith("-"))
    if sorted(number for number, _ in rows) != sorted((*SWEEP_IDS, -1, -2147483648)):
        raise ValueError("missing, extra or duplicate signed Windows fatal inputs")
    for number, row in rows:
        if (row["exit_code"], row["stdout_hex"]) != (255, ""):
            raise ValueError(f"_amsg_exit({number}): unexpected exit code or stdout")
        forge_stderr(row, number)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    convert = modes.add_parser("historical-summary")
    convert.add_argument("archive", type=Path)
    compare = modes.add_parser("verify-windows")
    compare.add_argument("inputs", type=Path)
    compare.add_argument("observer", type=Path)
    compare.add_argument("observer_sha256")
    compare.add_argument("summary", type=Path)
    options = parser.parse_args()
    if options.mode == "historical-summary":
        print(json.dumps(historical_summary(options.archive), indent=2))
    else:
        evidence = verify_windows(options.inputs, options.observer, options.observer_sha256,
                                  options.summary.parent / (options.summary.stem + "-failure"))
        options.summary.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        print("Windows _amsg_exit: verified original executable cases and full error-ID sweep")


if __name__ == "__main__":
    main()
