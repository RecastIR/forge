"""Build two pinned upstream-component probes from explicitly provisioned inputs.

These custom-entry Windows PEs are compilation specimens, not representative
complete applications or Windows execution qualification. No downloads or guest
execution occur here. The upstream body is copied byte-for-byte under --out.
"""
import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

from run import digest, write_json
from workloads import pe_inventory


ROOT = Path(__file__).resolve().parents[3]
PROVENANCE = ROOT / "docs/research/runtime-component-sourcing/provenance-leaf.json"
STRING_HEADER = """/* Original BUILD.0 declaration; no upstream/SDK header content. */
/* SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception */
#ifndef BUILD_PROBE_STRING_H
#define BUILD_PROBE_STRING_H
int strcmp(const char *, const char *);
#endif
"""
WRAPPER = """/* Original BUILD.0 custom-entry upstream component probe. */
/* SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception */
int rtp_musl_strcmp(const char *, const char *);

static volatile char left_seed[] = {'a', 0};
static volatile char right_seed[] = {'z', 0};
static char left[2];
static char right[2];

int entry(void) {
    /* Copy with volatile accesses; strcmp reads ordinary writable buffers. */
    left[0] = left_seed[0];
    left[1] = left_seed[1];
    right[0] = right_seed[0];
    right[1] = right_seed[1];
    int raw = rtp_musl_strcmp(left, right);
    return raw == -25 ? 42 : 1;
}
"""


def pinned_inputs(musl):
    provenance = json.loads(PROVENANCE.read_text())
    upstream = provenance["upstreams"]["musl"]
    revision = subprocess.run(["git", "-C", str(musl), "rev-parse", "HEAD"],
                              check=True, capture_output=True, text=True, timeout=30).stdout.strip()
    if revision != upstream["revision"]:
        raise ValueError("musl checkout does not match the recorded revision")
    source = next(item for item in provenance["incorporated_upstream_files"]
                  if item["source"] == "musl" and item["path"] == "src/string/strcmp.c")
    notice = next(item for item in provenance["source_inspected_excluded_files"]
                  if item["source"] == "musl" and item["path"] == "COPYRIGHT")
    for item in (source, notice):
        if digest(musl / item["path"]) != item["sha256"]:
            raise ValueError("musl incorporated file identity mismatch: " + item["path"])
    return upstream, source, notice


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("musl", "llvm-bin", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    musl, tools, out = (path.resolve() for path in (args.musl, args.llvm_bin, args.out))
    if out.exists():
        parser.error("--out must be a fresh directory")
    upstream, source, notice = pinned_inputs(musl)
    out.mkdir(parents=True)
    headers, sources, logs = (out / name for name in ("headers", "source", "logs"))
    for directory in (headers, sources, logs):
        directory.mkdir()
    (headers / "string.h").write_text(STRING_HEADER)
    (sources / "entry.c").write_text(WRAPPER)
    shutil.copyfile(musl / source["path"], sources / "strcmp.c")
    shutil.copyfile(musl / notice["path"], out / "COPYRIGHT.musl")
    shutil.copyfile(ROOT / "LICENSE", out / "LICENSE.probe")
    source_url = upstream["acquisition_mirror"] + "/blob/" + upstream["revision"] + "/" + source["path"]
    report = {
        "schema": "forge.compilation-components.v1", "status": "incomplete",
        "scope": "custom-entry upstream component probes; not representative complete applications",
        "guest_execution": "not-run; expected entry return 42 is a source-level expectation",
        "producer_sha256": digest(Path(__file__)), "provenance_sha256": digest(PROVENANCE),
        "upstream": upstream, "upstream_source_url": source_url,
        "source_sha256": source["sha256"], "notice_sha256": notice["sha256"],
        "implementation_edits": [],
        "adaptations": ["header-isolated declaration with -nostdinc",
                        "symbol renamed by -Dstrcmp=rtp_musl_strcmp",
                        "original wrapper/custom entry without CRT or imports",
                        "volatile seeds copied into ordinary writable buffers before strcmp",
                        "separate translation units without LTO or builtins"],
        "commands": [], "tools": {}, "variants": [],
        "inventory_exclusions": ["components.json", "inputs.json"],
    }

    def run(argv, label):
        argv = [str(value) for value in argv]
        result = subprocess.run(argv, check=False, capture_output=True, text=True, timeout=120)
        stdout, stderr = logs / (label + ".stdout.txt"), logs / (label + ".stderr.txt")
        stdout.write_text(result.stdout)
        stderr.write_text(result.stderr)
        report["commands"].append({"argv": argv, "returncode": result.returncode,
                                   "stdout": str(stdout.relative_to(out)),
                                   "stderr": str(stderr.relative_to(out))})
        if result.returncode:
            raise RuntimeError(f"{label} failed with status {result.returncode}: {result.stderr}")
        return result.stdout

    inputs = []
    try:
        for name in ("clang", "lld-link", "llvm-readobj", "llvm-objdump", "llvm-nm"):
            tool = tools / name
            report["tools"][name] = {"path": str(tool), "sha256": digest(tool),
                                      "version": run([tool, "--version"], name + "-version")}
        for optimization in ("O0", "O2"):
            directory = out / optimization
            directory.mkdir()
            flags = ["--target=x86_64-pc-windows-msvc", "-std=c11", "-" + optimization,
                     "-ffreestanding", "-fno-builtin", "-fno-stack-protector", "-fno-lto",
                     "-funwind-tables", "-nostdinc", "-I", headers]
            for name in ("strcmp", "entry"):
                source_path = sources / (name + ".c")
                defines = ["-Dstrcmp=rtp_musl_strcmp"] if name == "strcmp" else []
                command = [tools / "clang", *flags, *defines]
                run([*command, "-c", source_path, "-o", directory / (name + ".obj")],
                    optimization + "-" + name + "-object")
                run([*command, "-S", source_path, "-o", directory / (name + ".s")],
                    optimization + "-" + name + "-assembly")
                run([*command, "-M", source_path], optimization + "-" + name + "-includes")
            undefined = run([tools / "llvm-nm", "--undefined-only", directory / "entry.obj"],
                            optimization + "-entry-undefined")
            if [line.split()[-1] for line in undefined.splitlines() if line.strip()] != ["rtp_musl_strcmp"]:
                raise ValueError("wrapper lost the separate upstream call or gained an undeclared dependency")
            undefined = run([tools / "llvm-nm", "--undefined-only", directory / "strcmp.obj"],
                            optimization + "-strcmp-undefined")
            if undefined.strip():
                raise ValueError("upstream body gained an undeclared external dependency")
            disassembly = run([tools / "llvm-objdump", "-dr", directory / "entry.obj"],
                              optimization + "-entry-disassembly")
            if not re.search(r"\bcallq?\b", disassembly) or "rtp_musl_strcmp" not in disassembly:
                raise ValueError("object inspection did not retain the real upstream call")
            image = directory / "input.exe"
            run([tools / "lld-link", "/threads:1", "/nodefaultlib", "/machine:x64",
                 "/entry:entry", "/subsystem:console", "/timestamp:0", "/opt:noref", "/opt:noicf",
                 "/out:" + str(image), directory / "entry.obj", directory / "strcmp.obj"],
                optimization + "-link")
            inspection = run([tools / "llvm-readobj", "--file-headers", "--sections",
                              "--coff-imports", "--unwind", image], optimization + "-pe-inspection")
            if re.search(r"(?m)^\s*(?:Import|DelayImport)\s*\{", inspection):
                raise ValueError("component probe unexpectedly imports a runtime")
            run([tools / "llvm-objdump", "-d", image], optimization + "-pe-disassembly")
            inventory = pe_inventory(image)
            if inventory["timestamp"] != 0 or not inventory["entry_rva"]:
                raise ValueError("component PE lacks its deterministic custom entry")
            report["variants"].append({"source_optimization": optimization, "pe": inventory,
                                       "image": str(image.relative_to(out)), "expected_entry_return": 42,
                                       "expected_reachable_functions": 2, "expected_call_edges": 1})
            inputs.append({"id": "musl-strcmp-source-" + optimization, "path": str(image),
                           "sha256": inventory["sha256"],
                           "license": "MIT AND (Apache-2.0 WITH LLVM-exception)",
                           "source_revision": upstream["revision"], "source_sha256": source["sha256"],
                           "upstream_source_url": source_url, "source_optimization": optimization,
                           "expected_reachable_functions": 2, "expected_call_edges": 1,
                           "scope": report["scope"], "guest_execution": "not-run"})
        report["status"] = "cross-built-and-inspected"
    except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as error:
        report["status"] = "failed"
        report["error"] = str(error)
        raise
    finally:
        report["files"] = [{"path": str(path.relative_to(out)), "bytes": path.stat().st_size,
                            "sha256": digest(path)} for path in sorted(out.rglob("*")) if path.is_file()]
        write_json(out / "components.json", report)
    for item in inputs:
        item["build_manifest"] = {"path": str(out / "components.json"),
                                  "sha256": digest(out / "components.json")}
    write_json(out / "inputs.json", inputs)


if __name__ == "__main__":
    main()
