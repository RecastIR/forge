"""A1.2 bounded producers. Only Windows and macOS outputs can enter replay."""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys
import time

import adler as a
from adler import (CPU, INPUTS, PES, ROOT, VARIANTS, Observation, identity,
                   pe_file, read, require, sha, workspace, write)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def host():
    return dict(system=platform.system(), machine=platform.machine(), version=platform.version(),
                python=platform.python_version(), runner_image=os.getenv("ImageVersion"))


@contextmanager
def attempt(folder, details):
    folder.mkdir(parents=True)
    started = time.perf_counter_ns()
    details.update(host=host(), stage="setup")
    try:
        yield
        details["stage"] = "completed"
    except BaseException as error:
        details.update(error=str(error), exception=type(error).__name__)
        life = folder / "lifecycle.jsonl"
        if life.exists():
            lines = life.read_bytes().splitlines()
            details["last_event"] = lines[-1].decode("ascii", "replace") if lines else None
            details["invocations_started"] = sum(b'"invoke_begin"' in line for line in lines)
        if hasattr(error, "lifecycle"):
            details["lifecycle"] = error.lifecycle
            for key in ("stdout", "stderr"):
                if getattr(error, key, None) is not None:
                    (folder / (key + ".bin")).write_bytes(getattr(error, key))
        if "native" in sys.modules:
            import native
            details["failure"] = native.failure_facts(error)
        raise
    finally:
        elapsed_ns = time.perf_counter_ns() - started
        clock = time.get_clock_info("perf_counter")
        details.update(elapsed_ns=elapsed_ns, seconds=elapsed_ns / 1_000_000_000,
                       clock=dict(name="perf_counter_ns", implementation=clock.implementation,
                                  resolution_seconds=clock.resolution))
        write(folder / "receipt.json", details)


def capture_windows(pe, folder, run, config):
    import crt_streams
    require(sys.platform == "win32" and platform.machine().lower() in ("amd64", "x86_64")
            and os.environ.get("PROCESSOR_ARCHITECTURE", "").lower() == "amd64"
            and not os.getenv("PROCESSOR_ARCHITEW6432"), "requires native Windows x64")
    details = dict(identity=identity(run, config, "windows", sha(pe)))
    require(sha(pe) == PES[config], "Windows PE changed before launch")
    with attempt(folder, details):
        details.update(stage="process", command=[str(pe)], deadline=20)
        result = crt_streams.launch(pe, [], None, capture_output=True)
        details.update(lifecycle=result.lifecycle, exit_code=result.returncode, stage="capture")
        (folder / "stdout.bin").write_bytes(result.stdout)
        (folder / "stderr.bin").write_bytes(result.stderr)
        require(sha(pe) == PES[config], "executed PE changed")
        details["stage"] = "reference validation"
        a.windows(Observation(result.returncode, result.stdout, result.stderr), details,
                  identity(run, config, "windows", PES[config]))


def macho(path, kind):
    magic, cpu, _, filetype = struct.unpack_from("<IIII", path.read_bytes())
    require((magic, cpu, filetype) == (0xfeedfacf, 0x100000c, kind), f"wrong Mach-O: {path}")
    return sha(path)


def native_inputs(folder, config, variant):
    ir = folder.parent / "generated/lifted.ll"
    module = folder / "optimized.ll" if variant == "o2" else ir
    return dict(canonical=sha(ir), compiler_ir=sha(module), target=a.TARGET, layout=a.LAYOUT,
                optimization="default<O2>" if variant == "o2" else "baseline",
                rows=[list(row) for row in a.descriptor(ir, config)],
                object=macho(folder / "lifted.o", 1), runtime=sha(folder / "libforge_runtime.a"),
                observer=sha(ROOT / "tests/support/workspace.cpp"), product=macho(folder / "product", 2))


def lift(folder, pe, core, config, run):
    import differential
    import native
    forge = core / "forge"
    details = dict(run=run, config=config, pe=sha(pe), forge=sha(forge), observer=sha(core / "a1_static_observer"))
    with attempt(folder, details):
        details["stage"] = "recovery"
        graph = folder / "recovery.txt"
        native.command([core / "a1_static_observer", pe, "0x1530"], folder / "recovery.log", graph)
        require(sha(graph) == sha(CPU / f"{config}-recovery.txt"), "selected graph differs")
        selected = differential.analyze(forge, pe, "a1_adler32_case", folder)
        require(selected.start == 0x1530 and sha(pe) == PES[config], "root/PE differs")
        details["stage"] = "lifting"
        ir = folder / "generated/lifted.ll"
        ir.parent.mkdir()
        case = dict(signature="i64(i64,i64)", harness="workspace", checked_memory=True)
        differential.lift(forge, pe, case, selected, ir)
        a.descriptor(ir, config)
        return ir


def llvm(name):
    return Path(os.environ["LLVM_CONFIG"]).resolve().parent / name


@contextmanager
def differential_environment(config):
    """Match the existing native differential Ninja profiles for serial builds."""
    import ci_host
    settings = {"CMAKE_GENERATOR": "Ninja"}
    if config == "Debug":
        settings.update(MACOSX_DEPLOYMENT_TARGET=ci_host.TOOLCHAINS["baseline"].debug_differential_deployment,
                        CXXFLAGS="-O0 -g -DDEBUG=1")
        for key, args in (("SDKROOT", ["--sdk", "macosx", "--show-sdk-path"]),
                          ("CC", ["--find", "clang"]), ("CXX", ["--find", "clang++"])):
            settings[key] = subprocess.check_output(["xcrun", *args], text=True).strip()
    previous = {key: os.environ.get(key) for key in settings}
    try:
        os.environ.update(settings)
        yield settings
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def build_mac(folder, ir, config, variant, details):
    import native
    details["stage"] = "native build"
    with differential_environment(config) as settings:
        details["build_environment"] = settings
        exe, module = native.build(ir, "workspace", folder, config.lower(), variant)
    build = folder / "native"
    shutil.copyfile(build / "tests/lifted.o", folder / "lifted.o")
    shutil.copyfile(build / "libforge_runtime.a", folder / "libforge_runtime.a")
    shutil.copyfile(exe, folder / "product")
    if variant == "o2":
        shutil.copyfile(module, folder / "optimized.ll")
    details["stage"] = "LLVM verification"
    log = folder / "verification.log"
    native.command([llvm("opt"), "-passes=verify", "-disable-output", module], log)
    details["realization"] = native_inputs(folder, config, variant)
    details["llvm_verified"] = True
    return exe


def build_linux(folder, ir, core, details):
    """Supplemental only. Retarget the verified IR as in the A1.EXEC.1 local experiment."""
    import native
    log = folder / "compilation.log"
    obj, exe = folder / "linux.o", folder / "linux"
    runtime = core / "libforge_runtime.a"
    details["stage"] = "supplemental Linux realization"
    native.command(["llc", "-mtriple=x86_64-unknown-linux-gnu", "-filetype=obj",
                    "-relocation-model=pic", ir, "-o", obj], log)
    native.command(["c++", "-std=c++20", "-I", ROOT / "runtime/include",
                    ROOT / "tests/support/workspace.cpp", obj, runtime, "-pthread", "-o", exe], log)
    details["realization"] = dict(compiler_ir=sha(ir), object=sha(obj), runtime=sha(runtime),
                                  product=sha(exe), target="x86_64-unknown-linux-gnu")
    return exe


def execute(folder, run, config, variant, core, ir, reference):
    import native
    import resource
    supplemental = reference is None
    role = "linux-" + variant if supplemental else variant
    details = dict(run=run, role=role, configuration=config, pe=PES[config])
    with attempt(folder, details):
        if supplemental:
            module = ir if variant == "baseline" else ir.parent / "optimized.ll"
            exe = build_linux(folder, module, core, details)
        else:
            exe = build_mac(folder, ir, config, variant, details)
        require(sha(exe) == details["realization"]["product"], "product changed before launch")
        details["stage"] = "workspace initialization"
        source, life = folder / "input.bin", folder / "lifecycle.jsonl"
        source.write_bytes(workspace.request(INPUTS))
        args = [str(a.RVA), str(source), str(life)]
        details.update(identity=identity(run, config, role, sha(exe)), retirement={},
                       command=[str(exe), *args], deadline=native.EXECUTION_TIMEOUT,
                       stream_limit=native.STREAM_LIMIT, stage="selected-root invocation")
        started = time.monotonic()
        actual = native.execute(exe, args, folder, retirement=details["retirement"])
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        details.update(execution_seconds=time.monotonic() - started, exit_code=actual.exit_code,
                       cumulative_child_cpu_seconds=usage.ru_utime + usage.ru_stime,
                       cumulative_child_maxrss=usage.ru_maxrss, stage="workspace admission")
        require(native.confirmed_cleanup(details["retirement"], 0), "native retirement failed")
        require(sha(exe) == details["realization"]["product"], "executed product changed")
        expected = identity(run, config, role, details["realization"]["product"])
        admit = a.workspace_wire if supplemental else a.native_wire
        observed = admit(actual, details, expected, life.read_bytes(), a.descriptor(ir, config))
        (folder / "a1v1.bin").write_bytes(observed.stdout)
        details["stage"] = "frozen comparison"
        a.verify_wire(observed)
        if not supplemental:
            details["stage"] = "Windows comparison"
            a.compare(reference, observed)


def toolchain(core):
    import native
    sys.path.insert(0, str(ROOT / "cmake"))
    import ci_host
    profile = read(Path(os.environ["RUNNER_TEMP"]) / "forge-host.json")
    ci_host.validate_host(profile, "macos-26", "baseline")
    tools = dict(profile=profile, forge=sha(core / "forge"), observer=sha(core / "a1_static_observer"),
                 native_build_timeout=native.NATIVE_BUILD_TIMEOUT)
    for name in ("llc", "opt", "clang++", "ld"):
        if name in ("llc", "opt"):
            path = llvm(name)
            require("23.1.5" in subprocess.check_output([path, "--version"], text=True), name)
        else:
            path = Path(subprocess.check_output(["xcrun", "--find", name], text=True).strip())
        tools[name] = dict(path=str(path), sha256=sha(path))
    return tools


def capture(args):
    out, core = args.output.resolve(), args.core.resolve()
    system = (platform.system(), platform.machine())
    linux = args.mode == "linux"
    if linux:
        require(system == ("Linux", "x86_64") and args.prepared, "Linux preparation required")
        run = "supplemental-" + git("rev-parse", "HEAD")
    else:
        run = args.run
        for name, digest in (a.PREFLIGHT["source_bindings"] | a.PREFLIGHT["frozen_workload_sha256"]).items():
            require(sha(ROOT / name) == digest, f"bound source differs: {name}")
        require(re.fullmatch(r"[1-9]\d*-1-" + git("rev-parse", "HEAD"), run) and
                run == os.environ["FORGE_TEST_RUN_ID"] and not git("status", "--porcelain"),
                "wrong producer or unclean checkout")
    for config in PES:
        pe_file(args.builds, config)
    if args.mode in ("mac", "windows-preflight"):
        windows = out if args.mode == "windows-preflight" else out.parent / "windows"
        references = a.reference_bundle(windows, run, args.windows_digest)
        if args.mode == "windows-preflight":
            return
    out.mkdir(parents=True)
    if args.mode == "mac":
        require(system == ("Darwin", "arm64") and platform.mac_ver()[0].startswith("26."), "requires macOS 26 ARM64")
        write(out / "tools.json", toolchain(core))
    for config in PES:
        pe = pe_file(args.builds, config)
        folder = out / config
        if args.mode == "windows":
            capture_windows(pe, folder, run, config)
            continue
        reference = None
        if linux:
            prepared = args.prepared.resolve()
            ir = prepared / config / "lifted.ll"
            record = read(prepared / "preparation.json")["products"][config]
            require(record["static"]["canonical"] == sha(ir) and
                    record["static"]["o2"]["compiler_ir"] == sha(ir.parent / "optimized.ll") and
                    record["inventory"]["graph"] == sha(CPU / f"{config}-recovery.txt"), "stale preparation")
        else:
            reference = references[config]
            ir = lift(folder, pe, core, config, run)
        for variant in VARIANTS:
            execute(folder / variant, run, config, variant, core, ir, reference)
    if args.mode == "windows":
        a.references(out, run)
    files = a.inventory(out)
    write(out / "manifest.json", dict(run=run, mode=args.mode, files=files))
    print(sha(out / "manifest.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["windows", "windows-preflight", "mac", "linux"])
    parser.add_argument("builds", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--core", type=Path, default=Path("build/dev"))
    parser.add_argument("--prepared", type=Path)
    parser.add_argument("--run", default="")
    parser.add_argument("--windows-digest")
    capture(parser.parse_args())
