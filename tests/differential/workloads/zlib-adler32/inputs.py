"""Capture compiler inputs from the A1 target's actual Ninja commands and link map."""
import hashlib
from pathlib import Path
import json
import re
import shlex
import shutil
import subprocess

commands = [entry for entry in json.loads(Path("compile_commands.json").read_text())
            if "/a1/" in entry["file"]]
if {Path(entry["file"]).name for entry in commands} != {"adler32.c", "reference.c", "selected.c"} or len(commands) != 3:
    raise ValueError("expected the three A1 translation units")
inputs = set()
for entry in commands:
    args = shlex.split(entry["command"])
    # Replay preprocessing with the same flags, source, working directory and compiler.
    index = args.index("-o")
    del args[index:index + 2]
    args.remove("-c")
    source = Path(entry["file"])
    macros = subprocess.check_output(args + ["-dM", "-E"])
    Path(source.stem + ".macros").write_bytes(macros)
    if re.search(rb"^#define NO_DIVIDE\b", macros, re.M):
        raise ValueError("upstream default modulo configuration changed")
    # Driver expansion includes the compiler proper and assembler invocations.
    trace = subprocess.run(shlex.split(entry["command"]) + ["-###"], capture_output=True, check=True)
    Path(source.stem + ".commands").write_bytes(trace.stderr)
    inputs.add(source)
for line in Path("dependencies.txt").read_text().splitlines():
    if line.startswith("    "):
        inputs.add(Path(line.strip()))
for line in Path("a1.map").read_text().splitlines():
    # GNU PE ld's synthetic export/import data is labelled "dll stuff" in the map.
    if line.startswith("LOAD ") and line != "LOAD dll stuff":
        inputs.add(Path(line[5:].strip()))
for tool in ("x86_64-w64-mingw32-gcc-win32", "x86_64-w64-mingw32-as", "x86_64-w64-mingw32-ld",
             "x86_64-w64-mingw32-ar", "x86_64-w64-mingw32-objdump", "cmake", "ninja"):
    inputs.add(Path(shutil.which(tool)))
for name in ("cc1", "collect2"):
    inputs.add(Path(subprocess.check_output([commands[0]["command"].split()[0],
                    "-print-prog-name=" + name], text=True).strip()))
with Path("inputs.sha256").open("w") as manifest:
    for path in sorted(inputs):
        print(hashlib.sha256(path.read_bytes()).hexdigest(), path, sep="  ", file=manifest)
Path("a1-compile.json").write_text(json.dumps(commands, indent=2) + "\n")
