#!/usr/bin/env python3
"""Opt-in COMP.2 capture and integrity check; see README.md for scope.

Python is used to call the upstream Python APIs and the existing research
evidence conventions. No upstream implementation is vendored. Capture requires
Linux, GCC, Make, and separately provisioned, pinned Python dependencies.
Verification needs only the standard library and retained text evidence.
"""

import argparse
import copy
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import signal
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def checked(command, cwd=None):
    return subprocess.check_output(command, cwd=cwd, text=True).strip()


def pe_fixture(path, count, leaf=41):
    """Construct an original, import-free fixture without an external SDK.

    Every nonleaf calls the next function and increments EAX; the leaf loads
    an immediate. Prologue/epilogue and guest return slots are exercised.
    Original Windows executable execution is not part of this probe.
    """
    raw_size = (count * 32 + 511) & ~511
    data_rva = (0x1000 + raw_size + 4095) & ~4095
    image = bytearray(512 + raw_size + 512)
    image[:2] = b"MZ"
    struct.pack_into("<I", image, 0x3C, 0x80)
    image[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", image, 0x84, 0x14C, 2, 0, 0, 0, 224, 0x103)
    opt = 0x98
    struct.pack_into("<H", image, opt, 0x10B)
    for offset, value in {4: raw_size, 8: 512, 16: 0x1000, 20: 0x1000,
                          24: data_rva, 28: 0x400000, 32: 4096, 36: 512,
                          56: data_rva + 4096, 60: 512, 72: 1048576,
                          76: 4096, 80: 1048576, 84: 4096, 92: 16}.items():
        struct.pack_into("<I", image, opt + offset, value)
    struct.pack_into("<H", image, opt + 40, 4)
    struct.pack_into("<H", image, opt + 48, 4)
    struct.pack_into("<H", image, opt + 68, 3)
    section = opt + 224
    for index, (name, rva, size, raw, flags) in enumerate([
            (b".text", 0x1000, raw_size, 512, 0x60000020),
            (b".data", data_rva, 512, 512 + raw_size, 0xC0000040)]):
        off = section + 40 * index
        image[off:off + len(name)] = name
        struct.pack_into("<IIII", image, off + 8, size, rva, size, raw)
        struct.pack_into("<I", image, off + 36, flags)
    image[512:512 + raw_size] = b"\xcc" * raw_size
    for index in range(count):
        code = b"\x55\x8b\xec"
        if index + 1 < count:
            code += b"\xe8" + struct.pack("<i", 32 - 8) + b"\x83\xc0\x01"
        else:
            code += b"\xb8" + struct.pack("<I", leaf)
        code += b"\x5d\xc3"
        off = 512 + 32 * index
        image[off:off + len(code)] = code
    if path is not None:
        Path(path).write_bytes(image)
    return bytes(image)


HARNESS = r'''#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "recomp_types.h"
#include "recomp_funcs.h"
uint32_t g_eax, g_ecx, g_edx, g_ebx, g_esp, g_ebp, g_esi, g_edi;
uint32_t g_fs_base, g_gs_base, g_cur_func;
uint16_t g_seg_cs, g_seg_ds, g_seg_es, g_seg_fs, g_seg_gs, g_seg_ss;
uint16_t g_fpu_cw = 0x027f;
double g_st[8];
int g_fp_top;
uint64_t g_mm[8];
xmm_t g_xmm[8];
uint32_t g_mxcsr = 0x1f80;
ptrdiff_t g_mem_base;
void recomp_dump_trace(const char *why) { (void)why; }
int main(int argc, char **argv) {
    unsigned char *memory = calloc(1, 0x40000);
    if (!memory || argc != 2) return 2;
    g_mem_base = (ptrdiff_t)memory - (ptrdiff_t)0x400000;
    g_esp = 0x420000;
    g_ebp = 0x421000;
    sub_00401000();
    printf("eax=%u esp=%u ebp=%u\n", g_eax, g_esp, g_ebp);
    int ok = g_eax == (uint32_t)strtoul(argv[1], NULL, 10)
             && g_esp == 0x420004 && g_ebp == 0x421000;
    free(memory);
    return ok ? 0 : 1;
}
'''


def build_rules(directory, kit):
    (directory / "harness.c").write_text(HARNESS)
    (directory / "Makefile").write_text(
        f"CC := /usr/bin/gcc\nCFLAGS := -std=gnu11 -O0 -fno-strict-aliasing "
        f"-I{kit}/runtime/recomp32 -Igen -include gen/recomp_funcs.h\n"
        "SOURCES := $(wildcard gen/recomp_*.c) harness.c\n"
        "OBJECTS := $(SOURCES:.c=.o)\n"
        "all: native-probe\n"
        "native-probe: $(OBJECTS)\n\t$(CC) $(OBJECTS) -o $@ -lm\n"
        f"%.o: %.c gen/recomp_funcs.h {kit}/runtime/recomp32/recomp_types.h\n"
        "\t$(CC) $(CFLAGS) -c $< -o $@\n")


def file_snapshot(directory):
    return {str(p.relative_to(directory)): {"bytes": p.stat().st_size,
                                            "sha256": digest(p),
                                            "mtime_ns": p.stat().st_mtime_ns}
            for p in sorted(directory.rglob("*")) if p.is_file()}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def raw_case_specs():
    scratch = 0x410000
    common = {"eax": 0x10, "ecx": 3, "edx": 0, "ebx": 0x80, "esp": 0x420000,
              "ebp": 0, "esi": scratch, "edi": scratch + 0x100}
    definitions = [
        ("comp2.add-carry", "01c8", {"eax": 0xFFFFFFFF, "ecx": 1}, {}),
        ("comp2.add-overflow", "01c8", {"eax": 0x7FFFFFFF, "ecx": 1}, {}),
        ("comp2.partial-al", "00d8", {"eax": 0x89ABCDFF, "ebx": 1}, {}),
        ("comp2.inc-carry", "f940", {"eax": 0xFFFFFFFF}, {}),
        ("comp2.zero-shift", "f9c1e000", {}, {}),
        ("comp2.backward-copy", "fdf3a4", {"ecx": 3, "esi": scratch + 2, "edi": scratch + 0x102},
         {scratch: b"ABC", scratch + 0x100: b"xyz"}),
        ("comp2.x87-store", "d906dd1f", {}, {scratch: struct.pack("<f", 3.25)}),
        ("comp2.sse-store", "f30f1006f30f104e04f30f58c1f30f111f", {}, {scratch: struct.pack("<ff", 1.5, 2.25)}),
    ]
    return [{"case": name, "code_hex": code, "initial_regs": common | regs,
             "initial_memory_hex": {str(k): v.hex() for k, v in memory.items()},
             "initial_eflags": 0x202, "initial_x87_cw": 0x027F,
             "initial_mxcsr": 0x1F80, "undefined_flags": []}
            for name, code, regs, memory in definitions]


def api_probe(kind, root, work):
    """Synthetic probes of unchanged upstream APIs, not copied algorithms."""
    kit = root / "pcrecomp"
    sys.path[:0] = [str(kit), str(kit / "tools/lift"), str(kit / "tools/pe")]
    if kind == "synthetic-reference":
        import pefile
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
        from unicorn import x86_const as regs
        pe = pefile.PE(str(work / "minimal/input.exe"))
        machine = Uc(UC_ARCH_X86, UC_MODE_32)
        machine.mem_map(0x400000, 0x40000)
        machine.mem_write(0x400000, pe.get_memory_mapped_image())
        machine.mem_write(0x420000, struct.pack("<I", 0x430000))
        machine.reg_write(regs.UC_X86_REG_ESP, 0x420000)
        machine.reg_write(regs.UC_X86_REG_EBP, 0x421000)
        machine.reg_write(regs.UC_X86_REG_EFLAGS, 0x202)
        machine.emu_start(0x401000, 0x430000, count=1000)
        result = {name: machine.reg_read(getattr(regs, "UC_X86_REG_" + name.upper()))
                  for name in ("eax", "esp", "ebp", "eip", "eflags")}
        result["input_sha256"] = digest(work / "minimal/input.exe")
        assert (result["eax"], result["esp"], result["ebp"], result["eip"]) == (
            42, 0x420004, 0x421000, 0x430000)
        pe.close()
    elif kind == "raw-observations":
        from tools.lift import difftest as dt
        specs = raw_case_specs()
        cases = [dt.Case(spec["case"], bytes.fromhex(spec["code_hex"]), regs=spec["initial_regs"],
                         mem={int(k): bytes.fromhex(v) for k, v in spec["initial_memory_hex"].items()})
                 for spec in specs]
        expected = json.loads((HERE / "contract.json").read_text())["raw_cases"]
        assert [case.name for case in cases] == expected
        references = []
        assert (dt.EFLAGS_START, dt.FPU_CONTROL_WORD) == (0x202, 0x027F)
        for case, spec in zip(cases, specs):
            observation = dt.run_unicorn(case)
            references.append(observation)
            print(json.dumps({"kind": "reference", **spec, "observation": observation}), flush=True)
        directory = work / "raw-instruction-observations"
        directory.mkdir()
        lifted = dt.run_lifted(cases, str(directory), False)
        assert len(lifted) == len(cases)
        failures = 0
        for case, got, want in zip(cases, lifted, references):
            differences = dt.diff(case, got, want)
            failures += bool(differences)
            print(json.dumps({"kind": "target", "case": case.name, "observation": got,
                              "differences": differences}), flush=True)
        assert failures == 0, f"{failures} bounded observation mismatches"
        return
    elif kind == "failure-policies":
        from capstone import Cs, CS_ARCH_X86, CS_MODE_32
        from tools.lift.lift32 import Lifter
        from tools.lift import translator
        from types import SimpleNamespace
        md = Cs(CS_ARCH_X86, CS_MODE_32)
        md.detail = True
        insn = next(md.disasm(bytes.fromhex("0fc7f0"), 0x401000))  # RDRAND EAX
        output = "\n".join(Lifter().lift_instruction(insn))
        result = {"instruction_hex": "0fc7f0", "decoded": insn.mnemonic,
                  "unimplemented_marker": "UNIMPLEMENTED" in output,
                  "todo_marker": "RECOMP_TODO" in output,
                  "emitted_sha256": hashlib.sha256(output.encode()).hexdigest()}
        class InjectedFailure:
            def __init__(self, **kwargs):
                pass

            def lift_function(self, function):
                raise RuntimeError("COMP2 deliberately injected emission failure")

        translator.Lifter = InjectedFailure
        out = work / "injected-generation"
        returned = translator.generate_recomp_files(
            {0x401000: SimpleNamespace(address=0x401000, name="sub_00401000")}, {}, str(out))
        text = (out / "recomp_0000.c").read_text()
        result.update({"injected_failure_returned_entries": len(returned),
                       "empty_failed_body_emitted": "{ /* FAILED */ }" in text,
                       "generated_sha256": digest(out / "recomp_0000.c")})
        assert result["unimplemented_marker"] and not result["todo_marker"]
        assert result["empty_failed_body_emitted"] and len(returned) == 1
    elif kind == "patch-targets":
        ra2 = load_module("comp2_ra2", root / "redalert2-recomp/run_lift.py")
        original = "void fixture(void) {\n    /* 0x00401000: fixture */ value = 1;\n}\n"
        present = ra2.apply_patches(original, {0x401000: "value = 2;"})
        absent = ra2.apply_patches(original, {0x401010: "value = 2;"})
        replaced = ra2.apply_patches(original, {0x401000: "@replace:value = 3;"})
        result = {"present_target_applied": "value = 2;" in present,
                  "absent_target_silently_unchanged": absent == original,
                  "replacement_removed_original": "value = 1;" not in replaced,
                  "replacement_present": "value = 3;" in replaced}
        assert all(result.values())
    elif kind == "comparator-controls":
        from tools.lift import difftest as dt
        base = {"stop": dt.FN_RET, "regs": {r: 0 for r in dt.REGS},
                "eflags": 0x202, "depth": 0, "st": [], "mem": {}}
        base["regs"]["esp"] = dt.FN_ESP
        a, b = copy.deepcopy(base), copy.deepcopy(base)
        for state, value in ((a, 0x3F800000), (b, 0x3F800001)):
            state["mem"] = {dt.FN_SCRATCH + i: x
                            for i, x in enumerate(value.to_bytes(4, "little"))}
        tolerated = dt.fn_diff(a, b)
        b["regs"]["eax"] = 1
        register_control = dt.fn_diff(a, b)
        skip = dt.fn_diff({"stop": "skip"}, {"stop": "fault"})
        oracle = load_module("comp2_oracle", root / "civ3/tools/oracle.py")
        scalar_a = (0x400000).to_bytes(4, "little")
        scalar_b = (0x400001).to_bytes(4, "little")
        masked = oracle.compare("synthetic", scalar_a, scalar_a, scalar_b, scalar_b)
        control_a, control_b = bytes(4), b"\x01\0\0\0"
        detected = oracle.compare("synthetic", control_a, control_a, control_b, control_b)
        result = {"function_adjacent_float_word_integer_delta": tolerated,
                  "function_gpr_negative_control": register_control,
                  "reference_fault_target_skip": skip,
                  "civ3_pointer_shaped_scalar_delta": masked,
                  "civ3_small_scalar_negative_control": detected,
                  "civ3_length_negative_control": oracle.compare("synthetic", b"0", b"00", b"0", b"0")}
        assert tolerated == [] and register_control and skip == []
        assert masked == [] and detected and result["civ3_length_negative_control"] is None
    elif kind == "artifact":
        exe = work / "minimal/native-probe"
        raw = exe.read_bytes()
        assert raw[:4] == b"\x7fELF" and raw[4:6] == b"\x02\x01"
        machine = struct.unpack_from("<H", raw, 18)[0]
        assert machine == 62
        result = {"format": "ELF64", "machine": machine,
                  "architecture": "x86_64", "sha256": digest(exe), "bytes": len(raw),
                  "meaning": "native synthetic translated artifact, not a game host or Windows executable"}
    else:
        raise ValueError(kind)
    print(json.dumps(result, indent=2, sort_keys=True))


def capture(args):
    if platform.system() != "Linux" or not hasattr(os, "wait4"):
        raise SystemExit("capture is qualified only for Linux wait4 observations")
    root, out, work = (Path(p).resolve() for p in (args.upstream, args.out, args.work))
    if out.exists() and any(out.iterdir()):
        raise SystemExit("refusing to overwrite retained evidence; choose a new output directory")
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    if any(work.iterdir()):
        raise SystemExit("work directory must be empty for a cold capture")
    contract = json.loads((HERE / "contract.json").read_text())
    repositories = {}
    for name, expected in contract["repositories"].items():
        path = HERE.parents[2] if name == "forge" else root / name
        revision = expected if name == "forge" else checked(["git", "rev-parse", "HEAD"], path)
        if revision != expected:
            raise SystemExit(f"{name}: wrong revision {revision}")
        tree = checked(["git", "rev-parse", f"{revision}^{{tree}}"], path)
        dirty = checked(["git", "status", "--porcelain", "--untracked-files=no"], path)
        if name != "forge" and dirty:
            raise SystemExit(f"{name}: tracked upstream changes")
        repositories[name] = {"revision": revision, "git_tree": tree}
    env = os.environ.copy()
    env.update(PYTHONPATH=str(Path(args.deps).resolve()), PYTHONDONTWRITEBYTECODE="1",
               PCRECOMP=str(root / "pcrecomp"), RECOMP_CC="/usr/bin/gcc")
    py = sys.executable
    records = []
    receipt = {"schema": "forge.comp2.capture.v1", "repositories": repositories,
               "captured_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
               "producers": {name: digest(HERE / name) for name in ("probe.py", "contract.json")},
               "host": {"platform": platform.platform(), "machine": platform.machine(),
                        "python": sys.version, "timezone_for_report": "America/New_York"},
               "measurement": "wall time per stage; child_maxrss_kib is Linux wait4 ru_maxrss (largest individual child-process high-water mark, not aggregate concurrent RSS); serial warm OS caches, not controlled cold-cache benchmarking",
               "paths": {"upstream": str(root), "work": str(work), "deps": env["PYTHONPATH"], "python": py,
                         "producer": str(HERE / "probe.py")},
               "stages": records, "snapshots": {}}

    def save():
        write_json(out / "capture.json", receipt)

    def run(name, command=None, cwd=None, reason=None):
        if name != contract["stages"][len(records)]:
            raise RuntimeError("producer/contract stage order differs")
        if command is None:
            records.append({"id": name, "status": "blocked", "reason": reason})
            save()
            return False
        logname = name + ".log"
        start = time.monotonic()
        with (out / logname).open("wb") as log:
            try:
                process = subprocess.Popen(command, cwd=cwd, env=env, stdout=log,
                                           stderr=subprocess.STDOUT, start_new_session=True)
            except OSError as error:
                log.write(str(error).encode())
                log.flush()
                records.append({"id": name, "status": "launch_failed",
                                "command": [str(x) for x in command], "cwd": str(cwd or Path.cwd()),
                                "reason": str(error), "log": logname,
                                "log_sha256": digest(out / logname)})
                save()
                return False
            timed_out = False
            while True:
                done, status, usage = os.wait4(process.pid, os.WNOHANG)
                if done:
                    break
                if time.monotonic() - start > contract["timeout_seconds_per_stage"]:
                    timed_out = True
                    os.killpg(process.pid, signal.SIGKILL)
                    _, status, usage = os.wait4(process.pid, 0)
                    break
                time.sleep(0.02)
            process.returncode = os.waitstatus_to_exitcode(status)
        records.append({"id": name, "status": "timeout" if timed_out else "observed",
                        "command": [str(x) for x in command], "cwd": str(cwd or Path.cwd()),
                        "environment": {k: env[k] for k in ("PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "PCRECOMP", "RECOMP_CC")},
                        "exit_code": process.returncode, "wall_seconds": time.monotonic() - start,
                        "child_maxrss_kib": usage.ru_maxrss, "log": logname,
                        "log_sha256": digest(out / logname)})
        save()
        print(f"{name}: exit={process.returncode}, {records[-1]['wall_seconds']:.3f}s", flush=True)
        return process.returncode == 0

    run("environment", [py, "-c", environment_code()], root)
    versions = json.loads((out / "environment.log").read_text())["packages"]
    if versions != contract["python_dependencies"]:
        raise SystemExit("Python dependency versions differ from contract")
    kit = root / "pcrecomp"
    minimal, scale = work / "minimal", work / "scale"
    for directory, count in ((minimal, 2), (scale, 64)):
        directory.mkdir()
        pe_fixture(directory / "input.exe", count)
        build_rules(directory, kit)

    def translate(directory, split):
        return [py, "-m", "tools", str(directory / "input.exe"), "--all", "--split", str(split),
                "--output", str(directory / "gen"), "--functions-json", str(directory / "functions.json")]

    def api(name, kind):
        return run(name, [py, str(HERE / "probe.py"), "_api", kind, str(root), str(work)], work)

    generated = run("E1.translate", translate(minimal, 1), kit)
    api("E1.reference", "synthetic-reference")
    original_flags = f"-std=gnu11 -O0 -fno-strict-aliasing -I{kit}/runtime/recomp32 -Igen"
    run("E1.build-original", ["make", "-j1", "CFLAGS=" + original_flags], minimal) if generated else run("E1.build-original", reason="translation failed")
    built = run("E1.build", ["make", "-j1"], minimal) if generated else run("E1.build", reason="translation failed")
    run("E1.execute", [str(minimal / "native-probe"), "42"], minimal) if built else run("E1.execute", reason="native build failed")
    receipt["snapshots"]["minimal"] = file_snapshot(minimal)
    run("E2.original-differential", [py, "tools/lift/difftest.py", "-v"], kit)
    wrapper = work / "gcc-with-libm"
    wrapper.write_text('#!/bin/sh\nexec /usr/bin/gcc "$@" -lm\n')
    wrapper.chmod(0o755)
    receipt["compiler_adapter"] = {"content": wrapper.read_text(), "sha256": digest(wrapper),
                                    "purpose": "explicit Linux libm link adaptation; upstream stays unchanged"}
    env["RECOMP_CC"] = str(wrapper)
    run("E2.libm-differential", [py, "tools/lift/difftest.py", "-v"], kit)
    api("E2.raw-observations", "raw-observations")
    env["RECOMP_CC"] = "/usr/bin/gcc"

    api("E2.failure-policies", "failure-policies")
    api("E3.artifact", "artifact") if built else run("E3.artifact", reason="native build failed")
    run("E3.windows", reason="no Windows reference or Windows native SDK/compiler/runtime; no Windows artifact generated")
    run("E3.arm64-macos", reason="no ARM64 execution host or Apple SDK; Linux x86_64 artifact is not cross-ISA evidence")
    api("E4.patch-targets", "patch-targets")
    run("E5.translate-cold", translate(scale, 8), kit)
    run("E5.build-cold", ["make", "-j1"], scale)
    receipt["snapshots"]["scale_cold"] = file_snapshot(scale)
    run("E5.build-noop", ["make", "-j1"], scale)
    run("E5.translate-identical", translate(scale, 8), kit)
    receipt["snapshots"]["scale_identical_before_build"] = file_snapshot(scale)
    run("E5.build-identical", ["make", "-j1"], scale)
    pe_fixture(scale / "input.exe", 64, leaf=42)
    run("E5.translate-edit", translate(scale, 8), kit)
    receipt["snapshots"]["scale_edit_before_build"] = file_snapshot(scale)
    built_edit = run("E5.build-edit", ["make", "-j1"], scale)
    run("E5.execute-edit", [str(scale / "native-probe"), "105"], scale) if built_edit else run("E5.execute-edit", reason="edited native build failed")
    receipt["snapshots"]["scale_final"] = file_snapshot(scale)
    run("E6.function-self-check", [py, "tools/lift/difftest.py", "--self-check"], kit)
    api("E6.comparator-controls", "comparator-controls")
    run("E6.gameplay", reason="no original game executables/assets/saves or Windows game execution environment; reported game scenarios not reproduced")
    save()
    verify(out)


def environment_code():
    return ("import importlib.metadata as m,json,platform,subprocess,hashlib,os; "
            "print(json.dumps({'packages':{x:m.version(x) for x in ['capstone','pefile','unicorn']},"
            "'distribution_metadata_sha256':{x:hashlib.sha256(m.distribution(x).read_text('METADATA').encode()).hexdigest() for x in ['capstone','pefile','unicorn']},"
            "'gcc_sha256':hashlib.sha256(open('/usr/bin/gcc','rb').read()).hexdigest(),"
            "'python_sha256':hashlib.sha256(open(__import__('sys').executable,'rb').read()).hexdigest(),"
            "'logical_cpus':os.cpu_count(),'physical_memory_bytes':os.sysconf('SC_PAGE_SIZE')*os.sysconf('SC_PHYS_PAGES'),"
            "'compiler':subprocess.check_output(['/usr/bin/gcc','--version'],text=True),"
            "'make':subprocess.check_output(['make','--version'],text=True),"
            "'cpu':platform.processor()},indent=2))")


def expected_commands(paths):
    root, work, py = Path(paths["upstream"]), Path(paths["work"]), paths["python"]
    kit, minimal, scale = root / "pcrecomp", work / "minimal", work / "scale"
    commands = {"environment": ([py, "-c", environment_code()], root)}
    for name, directory, split in (("E1.translate", minimal, 1),
                                   ("E5.translate-cold", scale, 8),
                                   ("E5.translate-identical", scale, 8),
                                   ("E5.translate-edit", scale, 8)):
        commands[name] = ([py, "-m", "tools", str(directory / "input.exe"), "--all", "--split", str(split),
                           "--output", str(directory / "gen"), "--functions-json", str(directory / "functions.json")], kit)
    for name, directory in (("E1.build", minimal), ("E5.build-cold", scale), ("E5.build-noop", scale),
                            ("E5.build-identical", scale), ("E5.build-edit", scale)):
        commands[name] = (["make", "-j1"], directory)
    flags = f"-std=gnu11 -O0 -fno-strict-aliasing -I{kit}/runtime/recomp32 -Igen"
    commands["E1.build-original"] = (["make", "-j1", "CFLAGS=" + flags], minimal)
    commands["E1.execute"] = ([str(minimal / "native-probe"), "42"], minimal)
    commands["E5.execute-edit"] = ([str(scale / "native-probe"), "105"], scale)
    for name in ("E2.original-differential", "E2.libm-differential"):
        commands[name] = ([py, "tools/lift/difftest.py", "-v"], kit)
    commands["E6.function-self-check"] = ([py, "tools/lift/difftest.py", "--self-check"], kit)
    for name, kind in (("E1.reference", "synthetic-reference"), ("E2.raw-observations", "raw-observations"),
                       ("E2.failure-policies", "failure-policies"), ("E3.artifact", "artifact"),
                       ("E4.patch-targets", "patch-targets"), ("E6.comparator-controls", "comparator-controls")):
        commands[name] = ([py, paths["producer"], "_api", kind, str(root), str(work)], work)
    return commands


def verify(out):
    out = Path(out)
    contract = json.loads((HERE / "contract.json").read_text())
    receipt = json.loads((out / "capture.json").read_text())
    if receipt["schema"] != "forge.comp2.capture.v1":
        raise ValueError("unknown capture schema")
    for name in ("probe.py", "contract.json"):
        if receipt["producers"].get(name) != digest(HERE / name):
            raise ValueError(f"producer identity mismatch: {name}")
    expected_repos = contract["repositories"]
    if set(receipt["repositories"]) != set(expected_repos):
        raise ValueError("repository inventory mismatch")
    for name, sha in expected_repos.items():
        if receipt["repositories"][name]["revision"] != sha:
            raise ValueError(f"repository revision mismatch: {name}")
    if [x["id"] for x in receipt["stages"]] != contract["stages"]:
        raise ValueError("stage inventory/order mismatch")
    commands = expected_commands(receipt["paths"])
    expected_env = {"PYTHONPATH": receipt["paths"]["deps"], "PYTHONDONTWRITEBYTECODE": "1",
                    "PCRECOMP": str(Path(receipt["paths"]["upstream"]) / "pcrecomp"), "RECOMP_CC": "/usr/bin/gcc"}
    expected_files = {"capture.json"}
    for stage in receipt["stages"]:
        if stage["status"] == "blocked":
            if not stage.get("reason") or "exit_code" in stage or "log" in stage:
                raise ValueError(f"invalid blocked record: {stage['id']}")
            continue
        if stage["status"] not in ("observed", "timeout", "launch_failed"):
            raise ValueError("invalid stage status")
        command, cwd = commands[stage["id"]]
        if stage["command"] != command or stage["cwd"] != str(cwd):
            raise ValueError(f"command/configuration mismatch: {stage['id']}")
        if stage["status"] != "launch_failed":
            stage_env = dict(expected_env)
            if stage["id"] in ("E2.libm-differential", "E2.raw-observations"):
                stage_env["RECOMP_CC"] = str(Path(receipt["paths"]["work"]) / "gcc-with-libm")
            if stage["environment"] != stage_env:
                raise ValueError("environment configuration mismatch")
        name = stage["id"] + ".log"
        if stage.get("log") != name or not stage.get("command"):
            raise ValueError("invalid log/command binding")
        expected_files.add(name)
        if digest(out / name) != stage["log_sha256"]:
            raise ValueError(f"log digest mismatch: {name}")
        if stage["status"] == "launch_failed":
            if not stage.get("reason") or "exit_code" in stage:
                raise ValueError("invalid launch failure")
            continue
        if not isinstance(stage["exit_code"], int) or stage["wall_seconds"] < 0 or stage["child_maxrss_kib"] < 0:
            raise ValueError("invalid observation fields")
    actual_files = {p.name for p in out.iterdir() if p.is_file()}
    if actual_files != expected_files:
        raise ValueError("retained-file inventory mismatch")
    snapshots = receipt.get("snapshots", {})
    if set(snapshots) != set(contract["snapshots"]):
        raise ValueError("snapshot inventory mismatch")
    for name, files in snapshots.items():
        count = 2 if name == "minimal" else 64
        parts = 2 if name == "minimal" else 8
        required = {"Makefile", "harness.c", "input.exe", "functions.json", "gen/recomp_funcs.h",
                    "gen/recomp_dispatch.c"} | {f"gen/recomp_{i:04d}.c" for i in range(parts)}
        if not required <= set(files):
            raise ValueError(f"missing fixture/generated artifact identities: {name}")
        for artifact in files.values():
            if not re.fullmatch(r"[0-9a-f]{64}", artifact["sha256"]) or artifact["bytes"] < 0 or artifact["mtime_ns"] < 0:
                raise ValueError("invalid artifact identity")
        leaf = 42 if name in ("scale_edit_before_build", "scale_final") else 41
        if files["input.exe"]["sha256"] != hashlib.sha256(pe_fixture(None, count, leaf)).hexdigest():
            raise ValueError("fixture bytes differ from producer contract")
        if files["harness.c"]["sha256"] != hashlib.sha256(HARNESS.encode()).hexdigest():
            raise ValueError("native observer identity mismatch")
    stages = {x["id"]: x for x in receipt["stages"]}
    for snapshot, stage in (("minimal", "E1.build"), ("scale_cold", "E5.build-cold"), ("scale_final", "E5.build-edit")):
        if stages[stage].get("exit_code") == 0 and "native-probe" not in snapshots[snapshot]:
            raise ValueError("successful build missing artifact identity")
    if stages["E3.artifact"].get("exit_code") == 0:
        artifact = json.loads((out / "E3.artifact.log").read_text())
        if artifact["sha256"] != snapshots["minimal"]["native-probe"]["sha256"] or artifact["machine"] != 62:
            raise ValueError("artifact observation mismatch")
    if stages["E1.reference"].get("exit_code") == 0:
        ref = json.loads((out / "E1.reference.log").read_text())
        if ref["input_sha256"] != snapshots["minimal"]["input.exe"]["sha256"]:
            raise ValueError("reference fixture mismatch")
        if (ref["eax"], ref["esp"], ref["ebp"], ref["eip"]) != (42, 0x420004, 0x421000, 0x430000):
            raise ValueError("successful synthetic reference contradicts fixture")
        if stages["E1.execute"].get("exit_code") == 0:
            expected = f"eax={ref['eax']} esp={ref['esp']} ebp={ref['ebp']}\n"
            if (out / "E1.execute.log").read_text() != expected:
                raise ValueError("reference/target observations disagree")
    if stages["E2.raw-observations"].get("exit_code") == 0:
        observations = [json.loads(line) for line in (out / "E2.raw-observations.log").read_text().splitlines()]
        for kind in ("reference", "target"):
            selected = [row for row in observations if row["kind"] == kind]
            if [row["case"] for row in selected] != contract["raw_cases"]:
                raise ValueError("raw observation inventory mismatch")
        if any(row.get("differences") for row in observations):
            raise ValueError("successful bounded observations contain a mismatch")
        if len(observations) != 2 * len(contract["raw_cases"]):
            raise ValueError("unexpected raw observation rows")
        refs = [row for row in observations if row["kind"] == "reference"]
        targets = [row for row in observations if row["kind"] == "target"]
        flag_mask = sum(1 << bit for bit in (0, 2, 4, 6, 7, 10, 11))
        for spec, ref, target in zip(raw_case_specs(), refs, targets):
            if {key: ref[key] for key in spec} != spec:
                raise ValueError("raw input/comparison contract mismatch")
            want, got = ref["observation"], target["observation"]
            for field in ("regs", "mem", "fp_depth"):
                if want[field] != got[field]:
                    raise ValueError(f"raw observation contradiction: {spec['case']} {field}")
            if (want["eflags"] ^ got["eflags"]) & flag_mask:
                raise ValueError("raw modeled-flags contradiction")
    for name, marker in (("E1.build-original", "error:"), ("E2.original-differential", "no compiler could build")):
        if marker in (out / (name + ".log")).read_text() and stages[name].get("exit_code") == 0:
            raise ValueError("failed command was relabeled successful")
    print(f"integrity verified: {len(receipt['stages'])} stages; no semantic qualification claim")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    cap = sub.add_parser("capture")
    for name in ("upstream", "deps", "work", "out"):
        cap.add_argument("--" + name, required=True)
    ver = sub.add_parser("verify")
    ver.add_argument("out")
    api = sub.add_parser("_api")
    api.add_argument("kind")
    api.add_argument("root")
    api.add_argument("work")
    args = parser.parse_args()
    if args.mode == "capture":
        capture(args)
    elif args.mode == "verify":
        verify(args.out)
    else:
        api_probe(args.kind, Path(args.root), Path(args.work))


if __name__ == "__main__":
    main()
