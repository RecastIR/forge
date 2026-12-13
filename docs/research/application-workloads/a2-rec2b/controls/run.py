"""Opt-in PE-entry controls. Run with Python 3.12 from the Forge root on Apple Silicon."""
from contextlib import chdir
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4] / "tests/integration"))
from native_inputs import FixtureMetadata, verified_variants
from pe_layout import Layout

# Each row names a mode, the present gate, and the disposition after the proposed proof.
# The last column is a specification. It is never used to accept a result.
CASES = (
    ("direct", "ready", "admit"),
    ("direct split", "ready", "admit"),
    ("direct limit", "ready", "admit"),
    ("direct exhausted", "budget", "reject"),
    ("direct split different", "late", "reject"),
    ("direct split resumed different", "late", "reject"),
    ("direct bad_slot", "ownership", "reject"),
    ("direct missing_binding", "binding", "reject until bound"),
    ("observe across", "ready", "admit"),
    ("observe output", "ready", "admit"),
    ("saved", "reload", "admit"),
    ("across", "reload", "admit"),
    ("split", "reload", "admit"),
    ("split terminal", "reload", "admit"),
    ("split bypass", "reload", "reject"),
    ("split different", "reload", "reject"),
    ("split resumed different", "reload", "reject"),
    ("disjoint", "reload", "admit"),
    ("narrow", "reload", "reject"),
    ("partial", "reload", "reject"),
    ("overlap", "reload", "reject"),
    ("shifted", "reload", "reject"),
    ("alias", "reload", "reject"),
    ("output", "reload", "reject"),
    ("guest", "reload", "reject"),
    ("outgoing", "reload", "reject"),
    ("across shadow", "reload", "reject"),
    ("across return_slot", "reload", "reject"),
    ("exhausted", "reload", "reject"),
    ("saved missing_binding", "reload", "prove slot, reject until bound"),
    ("missing_binding unresolved", "reload", "reject without effects"),
)


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def run(*args, check=True):
    result = subprocess.run(args, text=True, capture_output=True, timeout=30)
    if check:
        require(result.returncode == 0, (args, result.stderr))
    return result


def tools(build):
    tests = json.loads(run("ctest", "--test-dir", build, "--show-only=json-v1",
                           "-R", "^native_executable$").stdout)["tests"]
    commands = {test["name"]: test["command"] for test in tests}
    fixture = commands["fixtures"]
    native = commands["native_executable"]
    require(native[3] == "native_executable" and Path(fixture[2]).name == "generate.py",
            "review the configured fixture and native driver arguments")
    return ({arg: fixture[fixture.index(arg)+1] for arg in ("--mc", "--link", "--dlltool")},
            native[5:9], native[12:])


def libraries(config):
    for dll, exports in (("KERNEL32", "SetLastError GetLastError ExitProcess WriteFile"),
                         ("msvcrt", "memcpy _stricmp")):
        Path(dll + ".def").write_text(f"LIBRARY {dll}.dll\nEXPORTS\n" + "\n".join(exports.split()) + "\n")
        run(config["--dlltool"], "-m", "i386:x86-64", "-d", dll + ".def", "-l", dll + ".lib")


def assemble(config, mode):
    flags = mode.split()
    slot = next((offset for key, offset in (("outgoing", 32), ("shadow", 8), ("return_slot", -8))
                 if key in flags), 56)
    padding = 256 if "exhausted" in flags else 255 if "limit" in flags else 0
    setup = f"slot = {slot}\npadding = {padding}\n" + "".join(f"{key} = 1\n" for key in flags)
    Path("image.s").write_text(setup + (HERE / "import.s").read_text())
    run(config["--mc"], "-triple=x86_64-pc-windows-msvc", "-filetype=obj", "image.s", "-o", "image.obj")
    run(config["--link"], "/threads:1", "/nodefaultlib", "/timestamp:0", "/entry:entry",
        "/subsystem:console", "/export:site", "/out:image.exe", "image.obj", "KERNEL32.lib", "msvcrt.lib")
    return Path("image.exe").resolve()


def execute(ir, opt, llc, link, fault):
    startup, runtime, sdk, *flags = link
    results = []
    for variant in verified_variants(opt, ir):
        run(llc, "-filetype=obj", variant, "-o", "image.o")
        run("/usr/bin/xcrun", "--sdk", sdk, "clang++", "-arch", "arm64", *flags,
            "image.o", startup, runtime, "-o", "native")
        child = run("./native", check=False)
        want = (125, "", "forge: guest control fault\n") if fault else (42, "", "")
        require((child.returncode, child.stdout, child.stderr) == want, (variant, child))
        results.append(child.returncode)
    return results


def admission(forge, pe, site, gate, slots):
    output = Path("product")
    sentinel = b"unchanged"
    output.write_bytes(sentinel)
    proc = run(forge, "lift", pe, "--executable", "--output", output,
               "--diagnostics-format", "json", check=False)
    diag = json.loads(proc.stderr)
    ctx = diag["context"]
    ready = gate == "ready"
    require(not proc.stdout and proc.returncode == int(not ready) and ctx["entry_recovered"]
            and ctx["recovery_complete"] == ready, diag)
    if ready:
        require(diag["code"] == "EXECUTABLE_READY" and not ctx["unresolved_calls"] and
                output.read_bytes() != sentinel, diag)
    else:
        require(diag["code"] == "LIFT_UNSUPPORTED_CONTROL_FLOW" and
                (ctx["instruction_rva"], ctx["opcode"], ctx["bytes"]) == (hex(site), "CALL64r", "ffd0")
                and output.read_bytes() == sentinel, diag)
        if gate == "binding":
            require((ctx["import_dll"], ctx["import_symbol"], ctx["iat_slot_rva"]) ==
                    ("msvcrt.dll", "_stricmp", hex(slots["msvcrt.dll", "_stricmp"])), diag)
        elif gate == "ownership":
            require(ctx["iat_slot_rva"] == hex(slots["kernel32.dll", "GetLastError"]+1) and
                    "no complete validated IAT slot" in diag["message"], diag)
        elif gate == "late":
            require("every incoming path" in diag["message"], diag)
        else:
            require("unsupported register call" in diag["message"], diag)
    return diag["code"], diag["message"] if not ready else "complete"


def mismatch(ir, source, address, slots):
    # Change only the scalar source. Keep the original IAT comparison at CALL.
    def access(name):
        return f"@forge_image_address(i64 {address + slots['kernel32.dll', name]}, i64 8, i1 false,"

    getter, setter = access("GetLastError"), access("SetLastError")
    require(source.count(getter) == 2 and setter in source, "review load and guard")
    ir.write_text(source.replace(getter, setter, 1))


def check_case(build, config, drivers, link, mode, gate, future):
    forge, contract, opt, llc = drivers
    pe = assemble(config, mode)
    data, info = FixtureMetadata(pe.parent, forge).read(pe)
    site, = [int(e["rva"], 16) for e in info["exports"] if "site" in e["names"]]
    layout = Layout(data)
    slots = layout.imported_slots()
    require(data[layout.file_offset(site):][:2] == b"\xff\xd0", "unexpected final CALL")
    code, reason = admission(forge, pe, site, gate, slots)
    require((code, reason) == admission(forge, pe, site, gate, slots), "admission drift")
    row = dict(case=mode, sha256=sha256(data).hexdigest(), site=hex(site), gate=gate,
               current=code, reason=reason, proposed=future)
    base = int(info["image_base_va"], 16)
    traces = []
    for address in (base, base + 0x3210000):
        trace = run(build / "import_trace", pe, hex(address), check=False)
        traces.append(trace.stdout.splitlines())
        result = run(contract, "--guest-base", hex(address), pe, check=False)
        if gate != "ready":
            require(result.returncode == trace.returncode == 1 and not result.stdout and
                    reason in result.stderr and reason in trace.stderr, (result, trace))
            continue
        require(result.returncode == trace.returncode == 0 and not trace.stderr, (result.stderr, trace))
        ir = Path("baseline.ll")
        ir.write_text(result.stdout)
        row.setdefault("baseline_O2", {})[hex(address)] = execute(ir, opt, llc, link, False)
        if mode == "direct":
            mismatch(ir, result.stdout, address, slots)
            row.setdefault("mismatch_control_fault", {})[hex(address)] = execute(ir, opt, llc, link, True)
    require(traces[0] == traces[1], "trace changed across bases")
    check_proof(traces[0], mode, site, gate, slots, data, layout)
    row["probe"] = traces[0]
    return row


def check_proof(events, mode, site, gate, slots, data, layout):
    walks = [line.split() for line in events if line.startswith(f"walk {site} ")]
    require(walks and all(w[3] == "256" for w in walks), (mode, walks))
    if gate == "ready":
        getter = slots["kernel32.dll", "GetLastError"]
        require(len(walks) >= 2 and all(w[4:] == ["candidate", str(getter)] for w in walks), walks)
    if gate == "budget":
        require(walks[-1][2:5] == ["257", "256", "budget"], walks)
    if "limit" in mode:
        require(walks[0][2:5] == ["256", "256", "candidate"], walks)
    if gate == "late":
        require(walks[0][4] == "candidate" and walks[-1][4] == "unproved", walks)
    if gate == "reload":
        require(data[layout.file_offset(site)-5:layout.file_offset(site)-1] == bytes.fromhex("488b4424"),
                "missing qword RSP reload at the final call")
        require(walks[0][2:5] == ["1", "256", "unproved"], walks)
    deferred = [line for line in events if line.startswith("deferred ")]
    if "unresolved" in mode:
        require(len(deferred) == 1 and "unsupported import msvcrt.dll!_stricmp" in deferred[0], events)
    elif gate not in ("binding", "ownership"):
        require(not deferred, (mode, deferred))


def main(build):
    config, drivers, link = tools(build)
    rows = []
    with TemporaryDirectory() as scratch, chdir(scratch):
        libraries(config)
        for mode, gate, future in CASES:
            print(mode, file=sys.stderr)
            rows.append(check_case(build, config, drivers, link, mode, gate, future))
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: run.py DEV_BUILD")
    main(Path(sys.argv[1]).resolve())
