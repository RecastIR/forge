"""Re-inventory immutable A1 inputs and inspect the ordinary IMUL fixture's linked bytes."""
import argparse
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[4]
A1 = ROOT / "docs/research/application-workloads/a1-1"
IDENTITIES = {"Debug": "bf6fa937c65483cd2a78ecd7b4fd194438131a6d47ecf7dbb8f5f2a486337a4f",
              "Release": "cc9524715f5bab0ed80e934021e57b7124c99072dd88d7cdf620d9f4b431147f"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(args, output):
    result = subprocess.run([str(arg) for arg in args], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    output.write_bytes(result.stdout)
    output.with_suffix(output.suffix + ".stderr").write_bytes(result.stderr)
    if result.returncode:
        raise ValueError(f"inspection failed ({result.returncode}): {args}")
    return result.stdout.decode()


def inspect_workloads(args, inventory):
    receipt = {}
    with zipfile.ZipFile(A1 / "evidence/static-receipts.zip") as historical, tempfile.TemporaryDirectory() as temporary:
        for config, expected in IDENTITIES.items():
            pe = args.frozen / config / "bin/a1_adler32.exe"
            if sha(pe) != expected:
                raise ValueError(f"{config}: frozen PE differs")
            tree = Path(temporary) / config
            (tree / "bin").mkdir(parents=True)
            shutil.copyfile(pe, tree / "bin/a1_adler32.exe")
            # Image metadata is historical, bound to identical PE bytes. Fresh
            # LLVM reports and the independent inventory recheck every field.
            for name in ("forge-inspect.json", "forge-functions.json", "symbols.txt", "a1_adler32_case.asm", "adler32_z.asm"):
                (tree / name).write_bytes(historical.read(f"{config}/{name}"))
            recovery = command([args.observer, pe, "0x1530"], tree / "recovery.txt")
            old = historical.read(f"{config}/recovery.txt").decode()
            previous_steps = [line for line in old.splitlines() if line.startswith("step ")]
            current_steps = [line for line in recovery.splitlines() if line.startswith("step ")]
            expected_steps = [line.replace("IMUL32rri unrecognized", "IMUL32rri integer") for line in previous_steps]
            if current_steps != expected_steps or ([line for line in old.splitlines() if not line.startswith("step ")]
                                                   != [line for line in recovery.splitlines() if not line.startswith("step ")]):
                raise ValueError(f"{config}: selected graph changed beyond IMUL classification")
            command([args.llvm / "llvm-readobj", "--file-headers", "--section-headers", "--coff-imports", "--coff-exports",
                     "--coff-basereloc", "--coff-tls-directory", "--coff-load-config", "--coff-debug-directory", "--unwind", pe],
                    tree / "llvm-image.txt")
            command([args.llvm / "llvm-objdump", "-d", "--x86-asm-syntax=intel", pe], tree / "llvm-disasm.txt")
            corpus = json.loads((ROOT / "tests/differential/workloads/zlib-adler32/corpus.json").read_bytes())
            rows = list(inventory.inventory(tree, corpus))
            # Preserve the original inventory's writer and all edge/call columns.
            output = args.output / f"{config}-instructions.tsv"
            with output.open("w") as stream:
                writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
                writer.writerow(["function_rva", "rva", "file_offset", "bytes", "llvm_opcode", "forge_classifier",
                                 "intel_operands", "static_successors_or_call_and_continuation"])
                writer.writerows(rows)
            original = (A1 / f"evidence/{config}-instructions.tsv").read_text()
            expected_ledger = original.replace("IMUL32rri\tunrecognized", "IMUL32rri\tinteger")
            if output.read_text() != expected_ledger:
                raise ValueError(f"{config}: ledger differs beyond the reviewed classifier change")
            shutil.copyfile(tree / "recovery.txt", args.output / f"{config}-recovery.txt")
            receipt[config] = {"pe_sha256": expected, "root_rva": "0x1530", "selected_sites": len(rows),
                               "imul_sites": sum(" IMUL32rri " in line for line in current_steps),
                               "unrecognized_before": sum(line.endswith(" unrecognized") for line in previous_steps),
                               "unrecognized_after": sum(line.endswith(" unrecognized") for line in current_steps),
                               "graph_and_calls": "byte-identical except exact IMUL classifier disposition",
                               "metadata_source": "A1.1 immutable image receipt; rechecked against fresh LLVM and identical PE",
                               "ledger_sha256": sha(output)}
    return receipt


def inspect_fixtures(args, inventory):
    vectors = json.loads((ROOT / "tests/differential/fixtures/arithmetic/imul_vectors.json").read_bytes())["vectors"]
    result = {}
    for config, root in (("debug", "0x17e0"), ("release", "0x1580")):
        pe = args.fixtures / config / "imul_immediate.exe"
        text = command([args.llvm / "llvm-objdump", "-d", "--x86-asm-syntax=intel", pe], args.output / f"{config}-imul-disassembly.txt")
        decoded = inventory.disassembly(text, 0x140000000)
        graph = command([args.observer, pe, root], args.output / f"{config}-imul-recovery.txt")
        selected = [line.split() for line in graph.splitlines() if " IMUL32rri " in line]
        if len(selected) != len(vectors):
            raise ValueError("ordinary fixture lacks the exact multiply sites")
        rows = []
        for step, vector in zip(selected, vectors):
            rva = int(step[1], 16)
            encoded, operands = decoded[rva]
            prefix = b"\x45" if vector["destination"] == "r9" else b""
            modrm = {("rax", "rax"): 0xc0, ("rax", "rcx"): 0xc1,
                     ("rdx", "rdx"): 0xd2, ("r9", "r10"): 0xca}[vector["destination"], vector["source"]]
            expected = prefix + bytes([0x69, modrm]) + int(vector["immediate"], 16).to_bytes(4, "little")
            if encoded != expected or step[3] != "integer":
                raise ValueError(f"wrong linked IMUL encoding at {rva:#x}")
            rows.append({"case": vector["id"], "rva": hex(rva), "bytes": encoded.hex(" "), "opcode": step[2], "operands": operands})
        result[config] = {"pe_sha256": sha(pe), "root_rva": root, "sites": rows}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("frozen", "fixtures", "observer", "llvm", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location("a1_inventory", A1 / "inventory.py")
    inventory = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(inventory)
    receipt = {"observer_sha256": sha(args.observer), "workloads": inspect_workloads(args, inventory),
               "fixtures": inspect_fixtures(args, inventory)}
    (args.output / "inventory.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
