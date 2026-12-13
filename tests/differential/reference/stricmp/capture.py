"""Windows-only capture. A complete observation is not a compatibility verdict."""
from hashlib import sha256
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import struct
import subprocess
import sys

import corpus

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import lifecycle
import module_identity
from matherr import imported_dlls

PRODUCER = HERE.parents[3] / "docs/research/application-workloads/a2-crt1/evidence/producer.json"
HEADER = struct.Struct("<10I520s64s64s")
BEFORE = struct.Struct("<IIi16s16s")
AFTER = struct.Struct("<IIiiI16s16s")
EXPORTS = ("_stricmp", "_errno", "setlocale", "_set_invalid_parameter_handler")
ACCESS_VIOLATION = 0xc0000005


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check_producer(pe):
    record = json.loads(PRODUCER.read_bytes())
    require(record["schema"] == "forge.stricmp.producer.v1" and
            record["groups"] == list(corpus.GROUPS) and
            record["valid"] == len(corpus.VALID) and record["invalid"] == len(corpus.INVALID),
            "producer inventory mismatch")
    for name in ("build.py", "probe.c", "corpus.py"):
        require(digest(HERE / name) == record["source_sha256"][name], name)
    expected = record["sha256"]
    require(sha256(corpus.header().encode()).hexdigest() == expected["corpus.h"], "wrong corpus")
    require(digest(pe) == expected["probe.exe"], "wrong probe")
    require(sorted(name.lower() for name in imported_dlls(pe)) == ["kernel32.dll", "version.dll"],
            "wrong PE imports")
    return expected["probe.exe"]


def check_lifecycle(child):
    event = child.lifecycle
    status = child.returncode & 0xffffffff
    require(event["schema"] == lifecycle.SCHEMA and event["platform"] == "win32" and
            event["ownership"]["mechanism"] == "job-object" and event["phase"] == "completed" and
            event["outcome"] == "completed" and event["process_terminated"] and
            event["termination"]["ended_by"] == "guest-before-deadline" and
            not event["termination"]["deadline_expired"] and event["guest_status"] == status and
            not event["failure_kinds"] and not event["errors"], "incomplete Windows lifecycle")
    cleanup = event["cleanup"]
    require(cleanup["status"] == "not-required" and
            cleanup["membership"] == {"pids": [], "complete": True, "error": None},
            "unexpected descendants or unconfirmed cleanup")
    for stream in ("stdout", "stderr"):
        row = event["streams"][stream]
        require(row["error"] is None and row["eof_seconds"] is not None and
                all(row[k] == v for k, v in lifecycle.digest(getattr(child, stream)).items()),
                f"bad {stream} receipt")
    require(not child.stderr, "unexpected stderr")
    return status


def locale_name(raw):
    text, separator, rest = raw.partition(b"\0")
    require(len(raw) == 64 and text and separator and not any(rest), "invalid locale record")
    return text.decode("ascii")


def module_header(data, group, system_dll, image):
    require(len(data) >= HEADER.size, "missing header")
    magic, selected, ms, ls, stamp, size, compare, slot, locale, handler, path, initial, active = (
        HEADER.unpack_from(data))
    require((magic, selected) == (0x31494353, group), "wrong protocol or case group")
    name, nul, padding = path.decode("utf-16-le").partition("\0")
    require(nul and not padding.strip("\0") and PureWindowsPath(name) == PureWindowsPath(system_dll),
            "unexpected legacy DLL path")
    require(image["machine"] == "x64" and (stamp, size) == (image["timestamp"], image["size_of_image"])
            and ms != 0, "wrong loaded image")
    addresses = (compare, slot, locale, handler)
    require(all(0 < rva < size for rva in addresses[:3]) and handler < size and
            len(set(addresses)) == len(addresses) and (group < corpus.HANDLER or handler),
            "missing or invalid export")
    dll = dict(path=name, version=[ms >> 16, ms & 65535, ls >> 16, ls & 65535],
               export_rvas=dict(zip(EXPORTS, addresses)), timestamp=stamp, size_of_image=size)
    initial, active = locale_name(initial), locale_name(active)
    require(initial == "C" and (active.endswith(".1252") if group == 2 else active == initial),
            "unexpected LC_CTYPE")
    return dll, initial, active


def decode(child, group, system_dll, image):
    status = check_lifecycle(child)
    data = child.stdout
    dll, initial, active = module_header(data, group, system_dll, image)
    indices = corpus.indices(group)
    require(status == 42 or (len(indices) == 1 and status == ACCESS_VIOLATION), "unexpected termination")
    cursor = HEADER.size
    rows = []
    cases = corpus.VALID + corpus.INVALID
    for index in indices:
        case = cases[index]
        require(len(data) >= cursor + BEFORE.size, "missing pre-call record")
        seed = (index, 0x43210000 + index, 71 + index % 11, case.left, case.right)
        require(BEFORE.unpack_from(data, cursor) == seed, "bad input, order or seed")
        cursor += BEFORE.size
        row = dict(index=index, case=case.name, before=dict(last_error=seed[1], errno=seed[2],
                                                          left=case.left.hex(), right=case.right.hex()))
        rows.append(row)
        if status == ACCESS_VIOLATION:
            require(cursor == len(data), "spurious exception with additional records")
            break
        require(len(data) >= cursor + AFTER.size, "missing return record")
        number, error, crt_error, result, handlers, left, right = AFTER.unpack_from(data, cursor)
        require(index == number, "mispaired return")
        cursor += AFTER.size
        row["after"] = dict(last_error=error, errno=crt_error, result=result, callbacks=handlers,
                            left=left.hex(), right=right.hex())

    final = None
    if status == 42:
        final = locale_name(data[cursor:])
        require(active == final, "LC_CTYPE changed during group")
    return dict(group=corpus.GROUPS[group], status=status, dll=dll, initial=initial, active=active,
                final=final, rows=rows)


def save(path, value):
    path.write_bytes((json.dumps(value, indent=2) + "\n").encode())


def observe(pe, out):
    require(sys.platform == "win32" and platform.machine().lower() == "amd64" and
            struct.calcsize("P") == 8 and not os.getenv("FORGE_WINE"), "native Windows x64 required")
    probe = check_producer(pe)
    dll = Path(os.environ["SystemRoot"]) / "System32" / "msvcrt.dll"
    identity = module_identity.from_file(dll)
    dll_hash = digest(dll)
    out.mkdir(parents=True, exist_ok=False)
    provenance = dict(probe=probe, producer_sha256=digest(PRODUCER), dll_sha256=dll_hash,
                      module=identity, platform=platform.platform(), python=sys.version,
                      github={k: os.getenv(k) for k in ("GITHUB_SHA", "GITHUB_RUN_ID",
                                                       "GITHUB_RUN_ATTEMPT", "ImageVersion")},
                      sources={p.name: digest(p) for p in (Path(__file__), HERE / "corpus.py",
                               *(HERE.parent / name for name in ("lifecycle.py", "lifecycle_windows.py",
                                                                "module_identity.py", "matherr.py",
                                                                "crt_streams.py")))})
    save(out / "environment.json", provenance)
    observations = []
    for group, name in enumerate(corpus.GROUPS):
        if group == corpus.HANDLER and not observations[0]["dll"]["export_rvas"][EXPORTS[-1]]:
            break
        child_dir = out / name
        child_dir.mkdir()
        require(digest(pe) == probe, "probe changed")
        env = dict(os.environ, FORGE_STRICMP_GROUP=chr(65 + group))
        try:
            child = lifecycle.run([pe], 20, capture_output=True, stdin=subprocess.DEVNULL,
                                  env=env, diagnostic_seconds=0)
        except (lifecycle.LifecycleTimeout, lifecycle.ObserverFailure) as error:
            save(child_dir / "lifecycle.json", error.lifecycle)
            if isinstance(error, lifecycle.LifecycleTimeout):
                for name, data in (("stdout", error.output), ("stderr", error.stderr)):
                    if data is not None:
                        (child_dir / f"{name}.bin").write_bytes(data)
            raise
        save(child_dir / "lifecycle.json", child.lifecycle)
        (child_dir / "stdout.bin").write_bytes(child.stdout)
        (child_dir / "stderr.bin").write_bytes(child.stderr)
        result = decode(child, group, dll, identity)
        require(not observations or result["dll"] == observations[0]["dll"], "DLL changed")
        observations.append(result)

    require(digest(pe) == probe and digest(dll) == dll_hash, "producer or DLL changed")
    save(out / "observations.tmp", dict(schema="forge.stricmp.capture.v1", environment=provenance,
                                       handler_available=len(observations) == len(corpus.GROUPS),
                                       groups=observations))
    (out / "observations.tmp").rename(out / "observations.json")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: capture.py PROBE_EXE NEW_DIRECTORY")
    observe(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
