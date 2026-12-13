"""The checked PE-entry comparison and saved-slot data control."""
from pathlib import Path
import subprocess

from native_inputs import verified_variants


def assemble(work, readobj):
    tools = Path(readobj).parent
    source = Path(__file__).resolve().parents[1] / "fixtures/executable-stricmp.s"
    libraries = []
    for dll, exports in (("KERNEL32", "SetLastError GetLastError"), ("msvcrt", "_stricmp _errno malloc free memcpy")):
        definition = work / (dll + ".def")
        definition.write_text(f"LIBRARY {dll}.dll\nEXPORTS\n" + "\n".join(exports.split()) + "\n")
        library = work / (dll + ".lib")
        subprocess.run([tools / "llvm-dlltool", "-m", "i386:x86-64", "-d", definition, "-l", library],
                       check=True, timeout=30)
        libraries.append(library)

    obj, pe = work / "entry.obj", work / "stricmp.exe"
    subprocess.run([tools / "llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj", source, "-o", obj],
                   check=True, timeout=30)
    subprocess.run([tools / "lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0", "/entry:entry",
                    "/subsystem:console", "/export:direct_site", "/export:register_site", "/out:" + str(pe),
                    obj, *libraries], check=True, timeout=30)
    return pe


def variants(work, pe, base, contract, opt, llc, link):
    startup, runtime, sdk, *flags = link
    ir = work / "baseline.ll"
    ir.write_bytes(subprocess.check_output([contract, "--guest-base", hex(base), pe], timeout=30))
    for source in verified_variants(opt, ir):
        obj, binary = source.with_suffix(".o"), source.with_suffix(".native")
        subprocess.run([llc, "-filetype=obj", source, "-o", obj], check=True, timeout=30)
        subprocess.run(["/usr/bin/xcrun", "--sdk", sdk, "clang++", "-arch", "arm64", *flags,
                        obj, startup, runtime, "-o", binary], check=True, timeout=30)
        yield source, binary
