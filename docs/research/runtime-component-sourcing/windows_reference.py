#!/usr/bin/env python3
"""Observe legacy System32 MSVCRT strcmp on Windows x64 for RTP.1a.

This is a reference-only host experiment. It loads no user-supplied provider,
does not execute Forge, and writes only metadata and integer observations.
Every input is a host-owned valid NUL-terminated string. errno, last error,
access faults, concurrency and other runtime families are deliberately unmeasured.
"""

import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys


EXPECTED_CASES = 65590
RECEIPT_PREFIX = "RTP1A_WINDOWS_JSON="


def corpus():
    """Same ordered inputs as leaf_probe.py's 65,590-case source corpus."""
    for left in range(256):
        for right in range(256):
            yield bytes([left, 0]), bytes([right, 0])

    for length in [0, 1, 2, 7, 15, 31, 63, 127, 255]:
        prefix = bytes((index % 255) + 1 for index in range(length))
        yield prefix + b"\0", prefix + b"\0"
        for left, right in [(1, 127), (127, 128), (128, 255), (255, 1)]:
            yield prefix + bytes([left, 0]), prefix + bytes([right, 0])
        yield prefix + b"\0ignored", prefix + b"\0different"


def unsigned_difference(left, right):
    for a, b in zip(left, right):
        if a != b or a == 0:
            return a - b
    raise ValueError("corpus input lacks a terminating NUL")


def observe(compare):
    inputs = hashlib.sha256()
    values = hashlib.sha256()
    expected_values = hashlib.sha256()
    cases = sign_mismatches = exact_mismatches = 0
    examples = []
    for left, right in corpus():
        # Both owners remain live throughout the synchronous call.
        left_buffer = ctypes.create_string_buffer(left)
        right_buffer = ctypes.create_string_buffer(right)
        actual = compare(left_buffer, right_buffer)
        expected = unsigned_difference(left, right)
        cases += 1
        sign_mismatches += ((actual > 0) - (actual < 0)) != ((expected > 0) - (expected < 0))
        exact_mismatches += actual != expected
        for value in (left, right):
            inputs.update(struct.pack("<I", len(value)))
            inputs.update(value)
        values.update(struct.pack("<i", actual))
        expected_values.update(struct.pack("<i", expected))
        if actual != expected and len(examples) < 4:
            examples.append({"left_hex": left.hex(), "right_hex": right.hex(),
                             "actual": actual, "unsigned_difference": expected})

    if cases != EXPECTED_CASES:
        raise ValueError(f"incomplete reference corpus: {cases}, expected {EXPECTED_CASES}")
    representative_inputs = {
        "a_vs_z": (b"a", b"z"),
        "z_vs_a": (b"z", b"a"),
        "empty_vs_0x80": (b"", b"\x80"),
        "0x80_vs_empty": (b"\x80", b""),
        "0xff_vs_0x01": (b"\xff", b"\x01"),
        "identical": (b"same", b"same"),
    }
    representatives = {}
    for name, (left, right) in representative_inputs.items():
        left_buffer = ctypes.create_string_buffer(left)
        right_buffer = ctypes.create_string_buffer(right)
        representatives[name] = compare(left_buffer, right_buffer)

    return {
        "cases": cases,
        "single_byte_cases": 65536,
        "sign_mismatches": sign_mismatches,
        "exact_mismatches": exact_mismatches,
        "mismatch_examples": examples,
        "representative_values": representatives,
        "input_vector_sha256": inputs.hexdigest(),
        "result_vector_sha256": values.hexdigest(),
        "unsigned_difference_vector_sha256": expected_values.hexdigest(),
        "input_digest_encoding": "For each ordered pair: LE uint32 byte length then bytes, left then right",
        "result_digest_encoding": "65,590 ordered LE int32 return values; representative calls excluded",
        "comparison_rule": "Sign and exact unsigned-byte difference reported separately; exact nonzero magnitude is not assumed by the documented sign contract",
    }


def pe_identity(path):
    data = path.read_bytes()
    if len(data) < 64 or data[:2] != b"MZ":
        raise ValueError(f"not a DOS/PE image: {path}")
    offset, = struct.unpack_from("<I", data, 0x3c)
    if offset < 64 or offset + 24 > len(data) or data[offset:offset + 4] != b"PE\0\0":
        raise ValueError(f"invalid PE header: {path}")
    machine, = struct.unpack_from("<H", data, offset + 4)
    optional_size, = struct.unpack_from("<H", data, offset + 20)
    optional = offset + 24
    if optional_size < 64 or optional + optional_size > len(data):
        raise ValueError(f"invalid PE optional-header size: {path}")
    magic, = struct.unpack_from("<H", data, optional)
    if machine != 0x8664 or magic != 0x20b:
        raise ValueError(f"reference requires AMD64 PE32+, got machine={machine:#x}, magic={magic:#x}")
    image_size, = struct.unpack_from("<I", data, optional + 56)
    if not image_size:
        raise ValueError("PE image size must be nonzero")
    return {"path": str(path), "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data), "machine": "IMAGE_FILE_MACHINE_AMD64",
            "size_of_image": image_size}


def system_directory(kernel32):
    kernel32.GetSystemDirectoryW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32]
    kernel32.GetSystemDirectoryW.restype = ctypes.c_uint32
    buffer = ctypes.create_unicode_buffer(32768)
    length = kernel32.GetSystemDirectoryW(buffer, len(buffer))
    if not 0 < length < len(buffer):
        raise OSError("GetSystemDirectoryW failed or truncated its result")
    directory = Path(buffer.value).resolve(strict=True)
    if not directory.is_absolute() or directory.name.lower() != "system32":
        raise ValueError(f"unexpected system directory: {directory}")
    return directory


def module_path(kernel32, handle):
    kernel32.GetModuleFileNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32]
    kernel32.GetModuleFileNameW.restype = ctypes.c_uint32
    buffer = ctypes.create_unicode_buffer(32768)
    length = kernel32.GetModuleFileNameW(handle, buffer, len(buffer))
    if not 0 < length < len(buffer):
        raise OSError("GetModuleFileNameW failed or truncated its result")
    return Path(buffer.value).resolve(strict=True)


def file_version(path, directory):
    version = ctypes.WinDLL(str(directory / "version.dll"), use_last_error=True,
                            winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
    version.GetFileVersionInfoSizeW.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_uint32)]
    version.GetFileVersionInfoSizeW.restype = ctypes.c_uint32
    version.GetFileVersionInfoW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32,
                                          ctypes.c_uint32, ctypes.c_void_p]
    version.GetFileVersionInfoW.restype = ctypes.c_int
    version.VerQueryValueW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p,
                                      ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_uint32)]
    version.VerQueryValueW.restype = ctypes.c_int
    unused = ctypes.c_uint32()
    size = version.GetFileVersionInfoSizeW(str(path), ctypes.byref(unused))
    if not size:
        raise ctypes.WinError(ctypes.get_last_error())
    buffer = ctypes.create_string_buffer(size)
    if not version.GetFileVersionInfoW(str(path), 0, size, buffer):
        raise ctypes.WinError(ctypes.get_last_error())
    pointer = ctypes.c_void_p()
    length = ctypes.c_uint32()
    if not version.VerQueryValueW(buffer, "\\", ctypes.byref(pointer), ctypes.byref(length)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not pointer.value or length.value < 52:
        raise ValueError("missing VS_FIXEDFILEINFO")
    fields = struct.unpack("<13I", ctypes.string_at(pointer, 52))
    if fields[0] != 0xfeef04bd:
        raise ValueError("invalid VS_FIXEDFILEINFO signature")
    return [fields[2] >> 16, fields[2] & 65535, fields[3] >> 16, fields[3] & 65535]


def windows_identity(directory):
    import winreg

    class VersionInfo(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("major", ctypes.c_uint32),
                    ("minor", ctypes.c_uint32), ("build", ctypes.c_uint32),
                    ("platform", ctypes.c_uint32), ("service_pack", ctypes.c_wchar * 128),
                    ("sp_major", ctypes.c_uint16), ("sp_minor", ctypes.c_uint16),
                    ("suite_mask", ctypes.c_uint16), ("product_type", ctypes.c_ubyte),
                    ("reserved", ctypes.c_ubyte)]

    if ctypes.sizeof(VersionInfo) != 284:
        raise ValueError("unexpected OSVERSIONINFOEXW layout")
    ntdll = ctypes.WinDLL(str(directory / "ntdll.dll"), winmode=0x800)
    ntdll.RtlGetVersion.argtypes = [ctypes.POINTER(VersionInfo)]
    ntdll.RtlGetVersion.restype = ctypes.c_int32
    info = VersionInfo()
    info.size = ctypes.sizeof(info)
    status = ntdll.RtlGetVersion(ctypes.byref(info))
    if status != 0:
        raise OSError(f"RtlGetVersion failed: NTSTATUS {status & 0xffffffff:#x}")

    values = {}
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                        r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", 0,
                        winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
        for name in ["ProductName", "EditionID", "InstallationType", "CurrentBuildNumber", "UBR"]:
            values[name] = winreg.QueryValueEx(key, name)[0]
    if int(values["CurrentBuildNumber"]) != info.build:
        raise ValueError("registry and RtlGetVersion build numbers disagree")
    return {"major": info.major, "minor": info.minor, "build": info.build,
            "product_type": info.product_type, "edition_registry": values,
            "runner_image": os.getenv("ImageOS"), "runner_image_version": os.getenv("ImageVersion")}


def capture(expected_sha):
    if sys.platform != "win32" or struct.calcsize("P") != 8:
        raise RuntimeError("reference capture requires 64-bit Windows Python")
    if platform.machine().lower() not in {"amd64", "x86_64"}:
        raise RuntimeError("reference capture requires an x64 Windows host")
    root = Path(__file__).resolve().parents[3]
    source_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    if expected_sha and source_sha != expected_sha:
        raise ValueError(f"checked-out source SHA {source_sha} differs from expected {expected_sha}")
    python_image = pe_identity(Path(sys.executable).resolve(strict=True))
    kernel32 = ctypes.WinDLL("kernel32.dll", use_last_error=True, winmode=0x800)
    directory = system_directory(kernel32)
    requested = (directory / "msvcrt.dll").resolve(strict=True)
    before = pe_identity(requested)
    library = ctypes.CDLL(str(requested), winmode=0x800)
    loaded = module_path(kernel32, library._handle)
    if os.path.normcase(str(loaded)) != os.path.normcase(str(requested)):
        raise ValueError(f"loaded unexpected legacy CRT: {loaded}")
    compare = library.strcmp
    compare.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    compare.restype = ctypes.c_int32
    address = ctypes.cast(compare, ctypes.c_void_p).value
    if address is None:
        raise ValueError("strcmp address is NULL")
    rva = address - library._handle
    if not 0 < rva < before["size_of_image"]:
        raise ValueError("strcmp resolves outside loaded MSVCRT; forwarded export is not this probe contract")

    observed = observe(compare)
    version = file_version(loaded, directory)
    after = pe_identity(loaded)
    if before != after:
        raise ValueError("reference DLL file changed during capture")
    return {
        "schema_version": 1, "probe": "RTP.1a Windows legacy strcmp reference", "status": "passed",
        "source": {"checked_out_sha": source_sha, "expected_sha": expected_sha,
                   "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        "workflow": {"run_id": os.getenv("GITHUB_RUN_ID"), "run_attempt": os.getenv("GITHUB_RUN_ATTEMPT"),
                     "event_sha": os.getenv("GITHUB_SHA"), "event": os.getenv("GITHUB_EVENT_NAME"),
                     "repository": os.getenv("GITHUB_REPOSITORY")},
        "windows": windows_identity(directory),
        "python": {"version": platform.python_version(), "machine": platform.machine(),
                   "pointer_bits": 64, "executable": python_image},
        "runtime": {**after, "requested_absolute_path": str(requested),
                    "loaded_absolute_path": str(loaded), "file_version": version,
                    "family": "legacy MSVCRT", "export": "strcmp", "export_rva": rva,
                    "call_abi": "Windows x64 C; (const char *, const char *) -> int32"},
        "observations": observed,
        "limits": ["host-owned valid byte strings only", "no Forge execution or guest provider admission",
                   "no Darwin execution", "no UCRT or versioned CRT observation",
                   "errno, last error, faults, guard pages and concurrency unmeasured",
                   "no proprietary runtime file or implementation bytes retained"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-source-sha")
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f"refusing to reuse a reference receipt: {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        receipt = capture(args.expected_source_sha)
    except Exception as error:
        receipt = {"schema_version": 1, "status": "failed", "error_type": type(error).__name__,
                   "error": str(error), "host_platform": sys.platform}
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(receipt, indent=2) + "\n")
        print(RECEIPT_PREFIX + json.dumps(receipt, separators=(",", ":")), flush=True)
        raise

    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(receipt, indent=2) + "\n")
    print(RECEIPT_PREFIX + json.dumps(receipt, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
