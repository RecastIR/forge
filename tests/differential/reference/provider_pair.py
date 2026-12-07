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

Usage: provider_pair.py FIXTURE_DIR OUTPUT_DIR [--capture]. FORGE_WINE selects Wine.
--capture writes the observations without comparing them to provider-pair.json.
"""
import argparse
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

from crt_streams import launch, producer_inputs

HERE = Path(__file__).resolve().parent
APPLICATION = "provider-app.exe"
LIBRARY = "ForgeProvider.dll"
FACTS = "provider-pair.json"
# Statuses written by provider-app.exe. See tests/fixtures/provider-app.s.
STATUSES = {42: "passed", 10: "pointer identity", 11: "function identity", 12: "provider_add result",
            13: "shared storage read", 20: "observation write"}
CASES = {
    "positive": (LIBRARY, "behavior"),
    "decoy-pointer": ("provider-decoy-pointer.dll", "behavior"),
    "decoy-self": ("provider-decoy-self.dll", "behavior"),
    "missing-export": ("provider-missing-export.dll", "loader"),
    "stripped-relocations": ("provider-fixed.dll", "loader"),
    "arm64": ("provider-arm64.dll", "loader"),
}
ADDRESS = re.compile(rb"provider-pair/1 app=([0-9a-f]{16}) total=([0-9a-f]{16}) ref=([0-9a-f]{16}) "
                     rb"add=([0-9a-f]{16}) self=([0-9a-f]{16})\n")
STORAGE = re.compile(rb"provider-pair/1 sum=([0-9a-f]{8}) read=([0-9a-f]{8})\n")
WINE_LOADED = re.compile(r'Loaded L"([^"]+)" at ([0-9A-Fa-f]+): (\w+)')
NTSTATUS = re.compile(rb"\(0x([0-9a-f]{8})\)")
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


def parse_output(stdout):
    """Split the application's output into its two optional lines. Anything else is malformed."""
    address = ADDRESS.match(stdout)
    rest = stdout[address.end():] if address else stdout
    storage = STORAGE.fullmatch(rest) if address else None
    if (address and not rest) or storage or not stdout:
        fields = ("app", "total", "ref", "add", "self")
        return dict(address=dict(zip(fields, (int(v, 16) for v in address.groups()))) if address else None,
                    storage=dict(sum=int(storage[1], 16), read=int(storage[2], 16)) if storage else None,
                    malformed=False)
    return dict(address=None, storage=None, malformed=True)


def plain_run(folder, wine):
    """The behavioral run. A loader failure before the program starts is an observation."""
    app = (folder / APPLICATION).resolve()
    try:
        child = launch(app, [], wine, capture_output=True)
        return dict(launcher_ready=True if wine else None, status=child.returncode, stdout=child.stdout,
                    stderr=child.stderr)
    except RuntimeError as error:
        # Wine's capture parent reports a process that ended before the loader breakpoint
        # with the process status. Windows reports a loader failure as the exit status.
        found = NTSTATUS.search(str(error).encode())
        return dict(launcher_ready=False, status=int(found[1], 16) if found else None, stdout=b"", stderr=b"",
                    diagnostic_sha256=digest(str(error).encode()))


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
    return dict(status=exit_status, stdout=stdout, stderr=stderr, modules=modules, exceptions=events)


def wine_loader_run(folder, wine):
    """Run with Wine's loaddll channel. Its lines name each mapped module and base."""
    app = (folder / APPLICATION).resolve()
    environment = dict(os.environ, WINEDEBUG="+loaddll")
    try:
        child = launch(app, [], wine, capture_output=True, env=environment)
    except RuntimeError as error:
        found = NTSTATUS.search(str(error).encode())
        return dict(status=int(found[1], 16) if found else None, stdout=b"", stderr=str(error).encode(),
                    modules=[])
    modules = []
    for path, base, kind in WINE_LOADED.findall(child.stderr.decode(errors="replace")):
        modules.append(dict(event="loaddll", base=int(base, 16), path=path.replace("\\\\", "\\"), kind=kind))
    # The trace channel shares stderr. Keep only the trace's digest, not Wine's wording.
    return dict(status=child.returncode, stdout=child.stdout, stderr=child.stderr, modules=modules)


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


def stream(data, application_output=False):
    """Retain the application's own output text. Keep other text, such as a backend's
    diagnostics, by size and digest only."""
    record = dict(bytes=len(data), sha256=digest(data))
    if application_output:
        record["text"] = data.decode("ascii")
    return record


def observe_case(name, directory, facts, wine, workspace):
    provider, kind = CASES[name]
    folder = stage(directory, provider, workspace)
    for staged, original in ((APPLICATION, APPLICATION), (LIBRARY, provider)):
        if digest((folder / staged).read_bytes()) != facts["files"][original]:
            raise ValueError(f"staged {staged} differs from {original}")
    plain = plain_run(folder, wine)
    output = parse_output(plain["stdout"])
    stub = WINE_STUB.search(plain["stdout"] + plain["stderr"]) if wine else None
    case = dict(provider=provider, provider_sha256=facts["files"][provider], kind=kind,
                plain=dict(launcher_ready=plain["launcher_ready"], status=hexa(plain["status"]),
                           meaning=STATUSES.get(plain["status"]),
                           stdout=stream(plain["stdout"], application_output=not output["malformed"]),
                           stderr=stream(plain["stderr"]), malformed_output=output["malformed"],
                           wine_stub=stub[1].decode().lower() if stub else None,
                           observation_written=output["address"] is not None,
                           storage=output["storage"]),
                relations=relations(output, facts, provider))
    if "diagnostic_sha256" in plain:
        case["plain"]["diagnostic_sha256"] = plain["diagnostic_sha256"]
    loader = wine_loader_run(folder, wine) if wine else windows_loader_run(folder)
    loader_output = parse_output(loader["stdout"])
    case["loader"] = dict(
        method="Wine +loaddll trace" if wine else "Windows debug events",
        status=hexa(loader["status"]),
        stdout=stream(loader["stdout"], application_output=not loader_output["malformed"]),
        stderr_sha256=digest(loader["stderr"]),
        modules=[dict(event=m["event"], base=hexa(m["base"]),
                      file=(m.get("path") or "").replace("/", "\\").rsplit("\\", 1)[-1]) for m in loader["modules"]],
        exceptions=loader.get("exceptions"),
        relations=relations(loader_output, facts, provider),
        agreement=loader_agreement(loader, loader_output if loader_output["address"] else None, facts))
    shutil.rmtree(folder)
    return case


def environment(wine):
    identity = dict(host=platform.platform(), machine=platform.machine(), python=platform.python_version(),
                    run=os.getenv("GITHUB_RUN_ID"), commit=os.getenv("GITHUB_SHA"))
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
    row = dict(status=plain["status"], observation_written=plain["observation_written"], storage=plain["storage"])
    if case["kind"] == "behavior":
        row.update(stderr_bytes=plain["stderr"]["bytes"], malformed_output=plain["malformed_output"])
    if plain["wine_stub"]:
        row["wine_stub"] = plain["wine_stub"]
    if case["relations"]:
        row["relations"] = {k: v for k, v in case["relations"].items() if isinstance(v, bool)}
    loader = case["loader"]
    row["loader"] = dict(status=loader["status"],
                         relations={k: v for k, v in (loader["relations"] or {}).items() if isinstance(v, bool)},
                         agreement={k: v for k, v in loader["agreement"].items() if isinstance(v, bool)})
    return row


def requirements(name, row):
    """The fixture contract, independent of any retained observation. Returns violations."""
    kind = CASES[name][1]
    failures = []

    def require(condition, message):
        if not condition:
            failures.append(f"{name}: {message}")

    if kind == "loader":
        require(not row["observation_written"] and row["status"] not in ("0x2a", "0xa", "0xb", "0xc", "0xd"),
                "the application wrote an observation with a structurally rejected provider")
        return failures
    relations = row.get("relations") or {}
    for flag in ("application_at_preferred_base", "provider_bases_agree", "provider_rebased", "images_disjoint"):
        require(relations.get(flag) is True, f"{flag} does not hold")
    require(row["stderr_bytes"] == 0 and not row["malformed_output"], "unexpected or malformed output")
    expected = {"positive": "0x2a", "decoy-pointer": "0xa", "decoy-self": "0xb"}[name]
    require(row["status"] == expected, f"status {row['status']} is not {expected}")
    require(row["loader"]["status"] == expected, f"loader-run status {row['loader']['status']} is not {expected}")
    require(row["loader"]["agreement"] == dict(application_matches_report=True, provider_matches_report=True),
            "the loader's bases differ from the addresses the same run reported")
    if name == "positive":
        require(relations.get("relocated_pointer_is_import_data") and relations.get("provider_self_is_import_function"),
                "identity relations do not hold")
        require(row["storage"] == dict(sum=42, read=42), "shared storage did not reach 42")
    else:
        # The decoy check must fail before anything is written through the pointer.
        require(row["storage"] is None, "the application continued past a failed identity check")
        flag = "relocated_pointer_is_import_data" if name == "decoy-pointer" else "provider_self_is_import_function"
        require(relations.get(flag) is False, f"{flag} unexpectedly holds")
    return failures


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
    report = dict(schema_version=1, backend=backend, environment=environment(wine),
                  producer=dict(manifest_sha256=os.environ["PE_MANIFEST_SHA256"], **inputs,
                                toolchain=facts["toolchain"], sources=facts["sources"]),
                  cases={})
    with tempfile.TemporaryDirectory() as workspace:
        for name in CASES:
            report["cases"][name] = observe_case(name, directory, facts, wine, workspace)
    observed = {name: contract(case) for name, case in report["cases"].items()}
    failures = [failure for name, row in observed.items() for failure in requirements(name, row)]
    report.update(contract=observed, requirement_failures=failures)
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
