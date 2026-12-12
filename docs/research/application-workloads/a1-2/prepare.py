"""Reopen two A1.1 builds per PE, reconcile selected sites and emit static ARM64 objects."""
import argparse
import json
import sys
import platform
import resource
import shutil
import subprocess
import time
import zipfile

from adler import (BASE, CPU, HERE, INPUTS, PES, PREFLIGHT, ROOT, SUITE, Path, descriptor,
                   pe_file, read, require, sha, workspace, write)
import native

ORIGINAL = HERE.parent / "a1-1"
PRODUCER = "4229677841f8036888e3594e48a7541e592ee59c"
CLOSURE = "29d097d75e3da70b30627c7160179e7858717b09"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def applicability():
    require(git("rev-parse", PRODUCER + "^{tree}") == PREFLIGHT["integration_tree"], "CI.6 tree")
    require(not git("status", "--porcelain"), "prepare from a clean checkout")
    changes = {}
    for old in (PRODUCER, CLOSURE):
        changes[old] = git("diff", "--name-only", old, BASE).splitlines()
        require(all(p.startswith("docs/") for p in changes[old]), "intervening implementation")
    require(not git("diff", "--name-only", BASE, "--", ".", ":(exclude)docs"),
            "non-documentation changes since accepted main")
    for name, digest in (PREFLIGHT["source_bindings"] | PREFLIGHT["frozen_workload_sha256"]).items():
        require(sha(ROOT / name) == digest, f"bound source differs: {name}")
    for name, obj in PREFLIGHT["frozen_implementation_objects"].items():
        require(git("rev-parse", PRODUCER + ":" + name) == obj, f"CI.6 binding differs: {name}")
    baseline = SUITE / "qualification-baseline.json"
    require(git("rev-parse", PRODUCER + ":tests/differential/qualification-baseline.json") ==
            git("hash-object", str(baseline)), "qualification history changed")
    data = read(baseline)
    contracts = data["observation_contracts"]
    require(len(contracts) == 459 and [c for c in contracts if c["active"]] == PREFLIGHT["active_successors"],
            "contract selection differs")
    for transitions in PREFLIGHT["approved_transitions"].values():
        for key, ledger in (("form_changes", "changes"), ("observation_changes", "observation_changes")):
            require(all(row in data[ledger] for row in transitions[key]), f"missing {ledger}")
    manifest = read(workspace.CORPUS / "upstream.json")
    require(manifest["commit"] == "51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf", "upstream revision")
    for name, entry in manifest["files"].items():
        path = workspace.CORPUS / "upstream" / name
        require(sha(path) == entry["sha256"] and git("hash-object", str(path)) == entry["git_blob"], name)
    return dict(base=BASE, head=git("rev-parse", "HEAD"), tree=git("rev-parse", "HEAD^{tree}"),
                changes=changes, contracts=len(contracts), baseline=sha(baseline),
                bound_sources=len(PREFLIGHT["source_bindings"]), upstream=manifest["commit"],
                corpus=workspace.CORPUS_SHA256, inputs=len(INPUTS))


def builds_for(builds, config, archive):
    receipts = []
    for number in (1, 2):
        pe = pe_file(builds, config, number)
        folder = pe.parents[1]
        for name in ("inputs.sha256", "packages.tsv", "gcc-options.txt"):
            require((folder / name).read_bytes() == archive.read(f"{config}/{name}"), f"{config}: {name}")
        # Build paths vary. Normalize only the mapped output directory for comparison.
        old = json.loads(archive.read(f"{config}/a1-compile.json"))
        new = read(folder / "a1-compile.json")
        require(json.dumps(new).replace(new[0]["directory"], old[0]["directory"]) == json.dumps(old),
                "compiler invocation differs")
        receipts.append(dict(bytes=pe.stat().st_size, sha256=sha(pe), inputs=sha(folder / "inputs.sha256"),
                             commands=sha(folder / "a1-compile.json"), log=sha(folder / "build.log")))
    require(pe_file(builds, config).read_bytes() == pe.read_bytes(), "repeat build differs")
    return receipts


def inventory(builds, core, config, folder, archive):
    folder.mkdir()
    pe = pe_file(builds, config)
    (folder / "bin").mkdir()
    shutil.copyfile(pe, folder / "bin" / pe.name)
    for name in ("symbols.txt", "a1_adler32_case.asm", "adler32_z.asm"):
        shutil.copyfile(pe.parents[1] / name, folder / name)
    require("0000000140008040 b workspace.0" in (folder / "symbols.txt").read_text(), "workspace RVA")
    # This Linux core build has no CLI. Reuse only frozen container/function metadata;
    # recovery, LLVM disassembly and the independent traversal run again.
    for name in ("forge-inspect.json", "forge-functions.json"):
        (folder / name).write_bytes(archive.read(f"{config}/{name}"))
    log = folder / "commands.log"
    graph = folder / "recovery.txt"
    native.command([core / "a1_static_observer", pe, "0x1530"], log, graph)
    require(graph.read_bytes() == (CPU / f"{config}-recovery.txt").read_bytes(), "recovery differs")
    native.command(["llvm-readobj", "--file-headers", "--section-headers", "--coff-imports",
                    "--coff-exports", "--coff-basereloc", "--coff-tls-directory",
                    "--coff-load-config", "--coff-debug-directory", "--unwind", pe], log, folder / "llvm-image.txt")
    native.command(["llvm-objdump", "-d", "--x86-asm-syntax=intel", pe], log, folder / "llvm-disasm.txt")
    ledger = folder / "instructions.tsv"
    native.command([sys.executable, "-B", ORIGINAL / "inventory.py", folder,
                    workspace.CORPUS / "corpus.json"], log, ledger)
    require(ledger.read_bytes() == (CPU / f"{config}-instructions.tsv").read_bytes(), "site ledger differs")
    blocks, sites = (graph.read_text().count("\n" + marker) for marker in ("block ", "step "))
    require((blocks, sites) == {"Debug": (35, 415), "Release": (31, 309)}[config], "inventory count")
    return dict(blocks=blocks, sites=sites, graph=sha(graph), ledger=sha(ledger))


def realize(core, folder, config):
    log = folder / "commands.log"
    ir = folder / "lifted.ll"
    native.command([core / "tests/lift_contract", "--emit-rebased-checked", folder / "bin/a1_adler32.exe",
                    "0x1530", "0x140000000"], log, ir)
    info = dict(rows=descriptor(ir, config), canonical=sha(ir))
    for variant in ("baseline", "o2"):
        module = ir
        if variant == "o2":
            module = folder / "optimized.ll"
            native.command(["opt", "-passes=default<O2>", "-S", ir, "-o", module], log)
        native.command(["opt", "-passes=verify", "-disable-output", module], log)
        obj = folder / f"{variant}.o"
        native.command(["llc", "-filetype=obj", module, "-o", obj], log)
        require(obj.read_bytes()[:8] == bytes.fromhex("cffaedfe0c000001"), "expected ARM64 object")
        info[variant] = dict(verified=True, compiler_ir=sha(module), arm64_object=sha(obj))
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("builds", type=Path)
    parser.add_argument("core", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out, core = args.output.resolve(), args.core.resolve()
    out.mkdir()
    started = time.monotonic()
    result = dict(source=applicability(), host=platform.platform(), products={},
                  tools={str(p): sha(core / p) for p in ("a1_static_observer", "tests/lift_contract")},
                  image=(args.builds / "image.txt").read_text().strip())
    for tool in ("opt", "llc", "llvm-objdump", "llvm-readobj"):
        path = Path(shutil.which(tool))
        require("23.1.5" in subprocess.check_output([path, "--version"], text=True), tool)
        result["tools"][tool] = sha(path)
    with zipfile.ZipFile(ORIGINAL / "evidence/static-receipts.zip") as archive:
        for config in PES:
            entry = result["products"][config] = {}
            entry["builds"] = builds_for(args.builds, config, archive)
            entry["inventory"] = inventory(args.builds, core, config, out / config, archive)
            entry["static"] = realize(core, out / config, config)
            write(out / "preparation.json", result)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    result.update(seconds=time.monotonic() - started, child_cpu=usage.ru_utime + usage.ru_stime,
                  child_peak_rss_kib=usage.ru_maxrss)
    write(out / "preparation.json", result)


if __name__ == "__main__":
    main()
