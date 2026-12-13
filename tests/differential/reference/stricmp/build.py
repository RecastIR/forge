"""Build one deterministic, freestanding Windows AMD64 producer with Forge LLVM."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

import corpus

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from matherr import imported_dlls

IMPORTS = {
    "kernel32": ("LoadLibraryExW GetProcAddress GetModuleHandleExA GetModuleFileNameW VirtualAlloc "
                 "VirtualProtect VirtualFree GetEnvironmentVariableA SetErrorMode SetLastError "
                 "GetLastError GetStdHandle WriteFile ExitProcess").split(),
    "version": "GetFileVersionInfoSizeW GetFileVersionInfoW VerQueryValueW".split(),
}
VERSION = "23.1.5"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def build(tools, out):
    out.mkdir(parents=True, exist_ok=False)
    commands = []

    def run(tool, *args):
        commands.append([tool, *args])
        return subprocess.check_output([tools / tool, *args], cwd=out, timeout=30)

    if run("llvm-config", "--version").strip() != VERSION.encode():
        raise ValueError(f"expected Forge LLVM {VERSION}")
    for name, exports in IMPORTS.items():
        definition = f"LIBRARY {name}.dll\nEXPORTS\n" + "\n".join(exports) + "\n"
        (out / f"{name}.def").write_bytes(definition.encode())
        run("llvm-dlltool", "-m", "i386:x86-64", "-d", name + ".def", "-l", name + ".lib")

    (out / "corpus.h").write_bytes(corpus.header().encode())
    (out / "probe.c").write_bytes((HERE / "probe.c").read_bytes())
    run("clang", "--target=x86_64-pc-windows-msvc", "-std=c11", "-Wall", "-Wextra", "-Werror",
        "-O1", "-ffreestanding", "-fno-builtin", "-fno-stack-protector", "-funwind-tables",
        "-Xclang", "-mno-incremental-linker-compatible", "-c", "probe.c", "-o", "probe.obj")
    run("lld-link", "/nodefaultlib", "/machine:x64", "/subsystem:console", "/entry:entry",
        "/timestamp:0", "/threads:1", "/out:probe.exe", "probe.obj", "kernel32.lib", "version.lib")
    pe = out / "probe.exe"
    info = run("llvm-readobj", "--file-headers", "--coff-imports", pe.name)
    (out / "imports.txt").write_bytes(info)
    assembly = run("llvm-objdump", "-d", pe.name)
    (out / "disassembly.txt").write_bytes(assembly)

    expected = sorted(name + ".dll" for name in IMPORTS)
    if sorted(dll.lower() for dll in imported_dlls(pe)) != expected:
        raise ValueError("unexpected import libraries")
    actual = sorted(re.findall(r"Symbol: (\S+)", info.decode()))
    if actual != sorted(symbol for names in IMPORTS.values() for symbol in names):
        raise ValueError("unexpected import names")

    record = {
        "schema": "forge.stricmp.producer.v1", "llvm": VERSION, "commands": commands,
        "tool_sha256": {tool: digest(tools / tool) for tool in sorted({cmd[0] for cmd in commands})},
        "source_sha256": {name: digest(HERE / name) for name in ("build.py", "corpus.py", "probe.c")},
        "sha256": {name: digest(out / name) for name in ("corpus.h", "probe.obj", "probe.exe",
                                                        "imports.txt", "disassembly.txt")},
        "groups": list(corpus.GROUPS), "valid": len(corpus.VALID), "invalid": len(corpus.INVALID),
        "imports": IMPORTS,
    }
    (out / "producer.json").write_bytes((json.dumps(record, indent=2) + "\n").encode())
    print(record["sha256"]["probe.exe"])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: build.py LLVM_BIN NEW_DIRECTORY")
    build(Path(sys.argv[1]).resolve(), Path(sys.argv[2]))
