#!/usr/bin/env python3
"""Opt-in COMP.2 capture and substantive evidence check; see README.md for scope.

Python is used to call the upstream Python APIs and the existing research
evidence conventions. No upstream implementation is vendored. Capture requires
Linux, GCC, Make, and separately provisioned, pinned Python dependencies.
Verification needs only the standard library and retained text evidence.
"""

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import tempfile
import signal
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import build_evidence
import capture_contract as configuration
import observer
import outcome_evidence

# Kept as a public fixture API for the focused research tests.
raw_case_specs = observer.raw_case_specs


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


def build_rules(directory, kit, contract):
    (directory / "harness.c").write_text(HARNESS)
    (directory / "Makefile").write_text(build_evidence.makefile_text(kit, contract))


def file_snapshot(directory):
    result = {}
    for path in sorted(directory.rglob("*")):
        if path.is_file():
            result[str(path.relative_to(directory))] = {
                **configuration.identity(path), "mtime_ns": path.stat().st_mtime_ns}
    return result


def synthetic_reference(work):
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
    pe.close()
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)
    configuration.require((result["eax"], result["esp"], result["ebp"], result["eip"]) == (
        42, 0x420004, 0x421000, 0x430000), "synthetic reference contradicts fixture")


def api_probe(kind, root, work):
    """Invoke unchanged upstream APIs without copying their implementation."""
    kit = root / "pcrecomp"
    sys.path[:0] = [str(kit), str(kit / "tools/lift"), str(kit / "tools/pe")]
    if kind == "environment":
        configuration.capture_environment(configuration.read_json((HERE / "contract.json").read_text()))
    elif kind == "synthetic-reference":
        synthetic_reference(work)
    elif kind == "raw-observations":
        observer.capture_raw(work)
    elif kind == "observer-controls":
        observer.capture_controls(work)
    elif kind == "corpus-inventory":
        outcome_evidence.capture_corpus(root)
    elif kind == "function-self-check":
        outcome_evidence.capture_self_check()
    elif kind == "failure-policies":
        outcome_evidence.capture_failure_policies(work)
    elif kind == "patch-targets":
        outcome_evidence.capture_patch_targets(root)
    elif kind == "comparator-controls":
        outcome_evidence.capture_comparator_controls(root)
    elif kind == "artifact":
        outcome_evidence.capture_artifact(work)
    else:
        raise ValueError(kind)


def expected_commands(paths, contract):
    root, work, py = Path(paths["upstream"]), Path(paths["work"]), paths["python"]
    kit, minimal, scale = root / "pcrecomp", work / "minimal", work / "scale"
    make = contract["profile"]["tools"]["make"]["path"]
    commands = {}
    for name, directory, split in (("E1.translate", minimal, contract["fixture"]["minimal_split"]),
                                   ("E5.translate-cold", scale, contract["fixture"]["scalability_split"]),
                                   ("E5.translate-identical", scale, contract["fixture"]["scalability_split"]),
                                   ("E5.translate-edit", scale, contract["fixture"]["scalability_split"])):
        commands[name] = ([py, "-m", "tools", str(directory / "input.exe"), "--all", "--split", str(split),
                           "--output", str(directory / "gen"), "--functions-json", str(directory / "functions.json")], kit)
    for name, directory in (("E1.build", minimal), ("E5.build-cold", scale), ("E5.build-noop", scale),
                            ("E5.build-identical", scale), ("E5.build-edit", scale)):
        commands[name] = ([make, "-j1"], directory)
    flags = f"-std=gnu11 -O0 -fno-strict-aliasing -I{kit}/runtime/recomp32 -Igen"
    commands["E1.build-original"] = ([make, "-j1", "CFLAGS=" + flags], minimal)
    commands["E1.execute"] = ([str(minimal / "native-probe"),
                                str(contract["fixture"]["leaf_value"] + contract["fixture"]["minimal_functions"] - 1)], minimal)
    commands["E5.execute-edit"] = ([str(scale / "native-probe"),
                                    str(contract["fixture"]["edited_leaf_value"] + contract["fixture"]["scalability_functions"] - 1)], scale)
    for name in ("E2.original-differential", "E2.libm-differential"):
        commands[name] = ([py, "tools/lift/difftest.py", "-v"], kit)
    for name, kind in (("environment", "environment"), ("E1.reference", "synthetic-reference"),
                       ("E2.corpus-inventory", "corpus-inventory"), ("E2.raw-observations", "raw-observations"),
                       ("E2.observer-controls", "observer-controls"), ("E2.failure-policies", "failure-policies"),
                       ("E3.artifact", "artifact"), ("E4.patch-targets", "patch-targets"),
                       ("E6.function-self-check", "function-self-check"), ("E6.comparator-controls", "comparator-controls")):
        commands[name] = ([py, paths["producer"], "_api", kind, str(root), str(work)], work)
    return commands


def capture(args):
    if platform.system() != "Linux" or not hasattr(os, "wait4"):
        raise SystemExit("capture requires Linux wait4; other hosts are outside this profile")
    root, out, work = (Path(p).resolve() for p in (args.upstream, args.out, args.work))
    if out.exists() and any(out.iterdir()):
        raise SystemExit("refusing to overwrite retained evidence; choose a new output directory")
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    if any(work.iterdir()):
        raise SystemExit("work directory must be empty for a clean-object capture")
    contract = configuration.read_json((HERE / "contract.json").read_text())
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
    paths = {"upstream": str(root), "work": str(work), "deps": str(Path(args.deps).resolve()),
             "python": sys.executable, "producer": str(HERE / "probe.py")}
    records = []
    receipt = {
        "schema": "forge.comp2.capture.v2", "profile": contract["profile"]["id"],
        "repositories": repositories,
        "captured_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "producers": {name: digest(HERE / name) for name in contract["producer_files"]},
        "host": {"platform": platform.platform(), "system": platform.system(),
                 "machine": platform.machine(), "python_version": platform.python_version(),
                 "timezone_for_report": "America/New_York"},
        "measurement": contract["measurement"], "paths": paths,
        "stages": records, "snapshots": {}, "catalogues": {},
        "build_recipes": {}, "execution_artifacts": {},
    }
    commands = expected_commands(paths, contract)

    def save():
        write_json(out / "capture.json", receipt)

    def run(name):
        if name != contract["stages"][len(records)]:
            raise RuntimeError("producer/contract stage order differs")
        policy = contract["stage_policy"][name]
        if "excluded_profile" in policy:
            records.append({"id": name, "status": "environment_blocked",
                            "profile": policy["excluded_profile"], "reason": policy["reason"]})
            save()
            return False
        previous = {stage["id"]: stage for stage in records}
        blocked = configuration.blocked_dependencies(name, previous, contract)
        if blocked:
            records.append({"id": name, "status": "dependency_blocked", "blocked_by": blocked,
                            "reason": configuration.dependency_reason(blocked)})
            save()
            return False
        command, cwd = commands[name]
        env = configuration.child_environment(paths, contract, policy.get("adapter", False))
        if name in ("E1.execute", "E5.execute-edit"):
            receipt["execution_artifacts"][name] = {
                "input": configuration.identity(cwd / "input.exe"),
                "native": configuration.identity(cwd / "native-probe")}
        logname = name + ".log"
        start = time.monotonic()
        common = {"id": name, "command": command, "cwd": str(cwd),
                  "environment": env, "log": logname}
        with (out / logname).open("wb") as log:
            try:
                process = subprocess.Popen(command, cwd=cwd, env=env, stdout=log,
                                           stderr=subprocess.STDOUT, start_new_session=True)
            except OSError as error:
                log.write(str(error).encode())
                log.flush()
                records.append({**common, "status": "launch_failed", "reason": str(error),
                                "wall_seconds": time.monotonic() - start, "child_maxrss_kib": 0,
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
                time.sleep(contract["measurement"]["poll_seconds"])
            process.returncode = os.waitstatus_to_exitcode(status)
        state = "timeout" if timed_out else ("success" if process.returncode == 0 else "nonzero_exit")
        records.append({**common, "status": state, "exit_code": process.returncode,
                        "wall_seconds": time.monotonic() - start,
                        "child_maxrss_kib": usage.ru_maxrss, "log_sha256": digest(out / logname)})
        save()
        print(f"{name}: {state}, exit={process.returncode}, {records[-1]['wall_seconds']:.3f}s", flush=True)
        return state == "success"

    def snapshot(name, directory):
        receipt["snapshots"][name] = file_snapshot(directory)
        catalogue = directory / "functions.json"
        if catalogue.exists():
            receipt["catalogues"][name] = catalogue.read_text()
        save()

    run("environment")
    kit = root / "pcrecomp"
    minimal, scale = work / "minimal", work / "scale"
    for directory, count in ((minimal, contract["fixture"]["minimal_functions"]),
                             (scale, contract["fixture"]["scalability_functions"])):
        directory.mkdir()
        pe_fixture(directory / "input.exe", count, contract["fixture"]["leaf_value"])
        build_rules(directory, kit, contract)
        receipt["build_recipes"][directory.name] = {
            "content": (directory / "Makefile").read_text(), "sha256": digest(directory / "Makefile")}
    run("E1.translate")
    snapshot("minimal_generated", minimal)
    run("E1.reference")
    run("E1.build-original")
    snapshot("minimal_after_original", minimal)
    run("E1.build")
    run("E1.execute")
    snapshot("minimal", minimal)
    run("E2.corpus-inventory")
    run("E2.original-differential")
    wrapper = work / "gcc-with-libm"
    wrapper.write_text(configuration.compiler_adapter(contract))
    wrapper.chmod(0o755)
    receipt["compiler_adapter"] = {
        "path": str(wrapper), "content": wrapper.read_text(), "sha256": digest(wrapper),
        "purpose": contract["compiler_adapter_purpose"]}
    run("E2.libm-differential")
    run("E2.raw-observations")
    run("E2.observer-controls")
    run("E2.failure-policies")
    run("E3.artifact")
    run("E3.windows")
    run("E3.arm64-macos")
    run("E4.patch-targets")
    run("E5.translate-cold")
    snapshot("scale_generated", scale)
    run("E5.build-cold")
    snapshot("scale_cold", scale)
    run("E5.build-noop")
    snapshot("scale_noop", scale)
    run("E5.translate-identical")
    snapshot("scale_identical_before_build", scale)
    run("E5.build-identical")
    snapshot("scale_identical_after_build", scale)
    pe_fixture(scale / "input.exe", contract["fixture"]["scalability_functions"],
               contract["fixture"]["edited_leaf_value"])
    run("E5.translate-edit")
    snapshot("scale_edit_before_build", scale)
    run("E5.build-edit")
    run("E5.execute-edit")
    snapshot("scale_final", scale)
    run("E6.function-self-check")
    run("E6.comparator-controls")
    run("E6.gameplay")
    save()
    verify(out)


def verify(out):
    out = Path(out)
    contract = configuration.read_json((HERE / "contract.json").read_text())
    receipt = configuration.read_json((out / "capture.json").read_text())
    configuration.require(contract["schema"] == "forge.comp2.probe-contract.v2", "unknown contract schema")
    configuration.require(receipt.get("schema") == "forge.comp2.capture.v2",
                          "historical capture requires its original producer; use --at-revision")
    configuration.require(set(receipt.get("producers", {})) == set(contract["producer_files"]),
                          "producer inventory mismatch")
    for name in contract["producer_files"]:
        configuration.require(receipt["producers"][name] == digest(HERE / name), f"producer identity mismatch: {name}")
    configuration.require(set(receipt.get("repositories", {})) == set(contract["repositories"]),
                          "repository inventory mismatch")
    for name, sha in contract["repositories"].items():
        item = receipt["repositories"][name]
        configuration.require(item["revision"] == sha, f"repository revision mismatch: {name}")
        configuration.require(set(item) == {"revision", "git_tree"}
                              and isinstance(item["git_tree"], str)
                              and re.fullmatch(r"[0-9a-f]{40}", item["git_tree"]),
                              f"invalid repository tree identity: {name}")
    configuration.require([stage.get("id") for stage in receipt.get("stages", [])] == contract["stages"],
                          "stage inventory/order mismatch")
    logs, expected_files = {}, {"capture.json"}
    for stage in receipt["stages"]:
        if "log" in stage:
            name = stage["id"] + ".log"
            configuration.require(stage["log"] == name, "log/command binding mismatch")
            configuration.require(digest(out / name) == stage.get("log_sha256"), f"log digest mismatch: {name}")
            logs[stage["id"]] = (out / name).read_text()
            expected_files.add(name)
    configuration.require({p.name for p in out.iterdir()} == expected_files, "retained-file inventory mismatch")
    configuration.require(isinstance(receipt.get("snapshots"), dict)
                          and set(receipt["snapshots"]) == set(contract["snapshots"]),
                          "snapshot inventory mismatch")
    statuses = configuration.verify_configuration(receipt, logs, contract, expected_commands(receipt["paths"], contract))
    outcomes = outcome_evidence.verify_outcomes(receipt, logs, contract)
    builds = build_evidence.verify_builds(receipt, logs, contract, pe_fixture, HARNESS)
    stages = {stage["id"]: stage for stage in receipt["stages"]}
    raw, controls = None, None
    for name, validator in (("E2.raw-observations", observer.validate_raw),
                            ("E2.observer-controls", observer.validate_controls)):
        if name in logs:
            result = validator(logs[name], successful=stages[name]["status"] == "success")
            if name == "E2.raw-observations":
                raw = result
            else:
                controls = result
    result = {"stages": len(receipt["stages"]), "execution_outcomes": statuses,
              "outcomes": outcomes, "builds": builds, "raw_observations": raw,
              "observer_controls": controls}
    print(json.dumps(result, indent=2, sort_keys=True))
    return result


def verify_historical(revision, history_path):
    """Use the existing Git-history reader and the exact historical producer.

    This deliberately does not reinterpret old observations with today's rules.
    No network fetch or working-tree source substitution is performed.
    """
    from source_check import SourceHistory

    history = SourceHistory(history_path)
    revision = history.commit(revision)
    prefix = "docs/research/pcrecomp/"

    def read(path):
        # SourceHistory distinguishes absent paths from unavailable Git blobs.
        history.source(revision, path)
        return history.read(revision, path)

    raw_receipt = read(prefix + "evidence/capture.json")
    receipt = configuration.read_json(raw_receipt.decode())
    with tempfile.TemporaryDirectory(prefix="comp2-historical-") as temporary:
        # Preserve the repository-relative layout expected by archived CLI
        # defaults even though verification needs no original execution paths.
        target = Path(temporary) / prefix
        target.mkdir(parents=True)
        evidence = target / "evidence"
        evidence.mkdir()
        (evidence / "capture.json").write_bytes(raw_receipt)
        for name, expected in receipt["producers"].items():
            configuration.require(re.fullmatch(r"[a-z_][a-z0-9_]*\.(py|json)", name), "unsafe historical producer path")
            raw = read(prefix + name)
            configuration.require(hashlib.sha256(raw).hexdigest() == expected,
                                  f"historical producer identity mismatch: {name}")
            (target / name).write_bytes(raw)
        for stage in receipt["stages"]:
            if "log" in stage:
                name = stage["log"]
                configuration.require(name == stage["id"] + ".log" and "/" not in name,
                                      "unsafe historical log path")
                (evidence / name).write_bytes(read(prefix + "evidence/" + name))
        completed = subprocess.run([sys.executable, "-B", str(target / "probe.py"), "verify", str(evidence)],
                                   check=False)
    print(f"Historical contract at {revision}; this does not apply later observer corrections retroactively.")
    return completed.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    cap = sub.add_parser("capture")
    for name in ("upstream", "deps", "work", "out"):
        cap.add_argument("--" + name, required=True)
    ver = sub.add_parser("verify")
    ver.add_argument("out", nargs="?", default=str(HERE / "evidence"))
    ver.add_argument("--at-revision", help="read evidence and its producer from this full Git revision")
    ver.add_argument("--history", type=Path, default=HERE.parents[2])
    api = sub.add_parser("_api")
    api.add_argument("kind")
    api.add_argument("root")
    api.add_argument("work")
    args = parser.parse_args()
    if args.mode == "capture":
        capture(args)
    elif args.mode == "verify":
        incomplete_errors = (OSError,)
        if args.at_revision:
            from source_check import MissingEvidence
            incomplete_errors += (MissingEvidence,)

        try:
            if args.at_revision:
                return verify_historical(args.at_revision, args.history)
            verify(args.out)
        except incomplete_errors as error:
            print(json.dumps({"status": "incomplete", "reason": str(error)}))
            return 2
        except (ValueError, KeyError, TypeError) as error:
            print(json.dumps({"status": "failed", "reason": str(error)}))
            return 1
    else:
        api_probe(args.kind, Path(args.root), Path(args.work))
    return 0


if __name__ == "__main__":
    sys.exit(main())
