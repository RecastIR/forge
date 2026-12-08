"""Name the system-module locations in retained lifecycle evidence (reproduction workflow only).

Lifecycle records hold thread locations as `module+0xoffset`. For the Windows
system modules this resolves each offset with cdb against Microsoft's public
symbols, and prints the thread stacks of every retained minidump. The result,
symbols.json, is diagnostic evidence; it never changes an outcome.

Usage: symbolize.py EVIDENCE_DIRECTORY CDB SYMBOL_PATH
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

LOCATION = re.compile(r"^([A-Za-z0-9_.-]+\.dll)\+0x([0-9a-f]+)$")
SYSTEM = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"


def locations(evidence):
    found = {}
    for path in sorted(evidence.rglob("*.lifecycle.json")):
        text = path.read_text(encoding="utf-8")
        for value in re.findall(r'"([A-Za-z0-9_.-]+\.dll\+0x[0-9a-f]+)"', text):
            match = LOCATION.match(value)
            found.setdefault(match.group(1).lower(), set()).add(int(match.group(2), 16))
    return found


def cdb(executable, target, symbols, commands):
    result = subprocess.run([executable, "-z", str(target), "-y", symbols, "-c", commands + "; q"],
                            capture_output=True, text=True, errors="replace", timeout=600)
    return {"status": result.returncode, "output": result.stdout[-20000:], "error": result.stderr[-4000:]}


def main():
    evidence, executable, symbols = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    report = {"schema": "forge.reference-symbols.v1", "modules": {}, "dumps": {}}
    for module, offsets in sorted(locations(evidence).items()):
        image = SYSTEM / module
        if not image.is_file():
            report["modules"][module] = {"error": "not a System32 module"}
            continue
        commands = "; ".join(f"ln {Path(module).stem}+0x{offset:x}" for offset in sorted(offsets))
        report["modules"][module] = cdb(executable, image, symbols, "lmv m " + Path(module).stem + "; " + commands)
    for dump in sorted(evidence.rglob("*.dmp")):
        report["dumps"][str(dump.relative_to(evidence))] = cdb(executable, dump, symbols, "~*kn 40")
    (evidence / "symbols.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"symbolized {sum(len(v) for v in locations(evidence).values())} locations and {len(report['dumps'])} dumps")


if __name__ == "__main__":
    main()
