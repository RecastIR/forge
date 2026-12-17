"""SDK-free saved-import controls with an exported final CALL site."""
from pathlib import Path
import re
import subprocess

SOURCE = Path(__file__).resolve().parents[1] / "fixtures/executable-saved-import.s"
BASES = (0x140000000, 0x143210000)
POSITIVE = (
    "direct", "direct split", "direct limit", "observe across", "observe output",
    "saved", "disjoint", "split", "split terminal", "split terminal live", "replacement", "table",
    "qualified", "qualified null_error", "qualified repeated",
)


def assemble(work, readobj, mode):
    """Keep the original PE bytes for all 31 historical modes."""
    tools = Path(readobj).resolve().parent

    def run(tool, *args):
        subprocess.run([tools / tool, *args], cwd=work, check=True, timeout=30)

    for dll, exports in (("KERNEL32", "SetLastError GetLastError ExitProcess WriteFile"),
                         ("msvcrt", "memcpy _stricmp _errno")):
        definition = work / (dll + ".def")
        if not definition.exists():
            definition.write_text(f"LIBRARY {dll}.dll\nEXPORTS\n" + "\n".join(exports.split()) + "\n")
            run("llvm-dlltool", "-m", "i386:x86-64", "-d", definition.name, "-l", dll + ".lib")

    flags = mode.split()
    slot = next((offset for key, offset in (("outgoing", 32), ("shadow", 8), ("return_slot", -8))
                 if key in flags), 56)
    padding = 256 if "exhausted" in flags else 255 if "limit" in flags else 0
    expected_errno = 22 if "null_error" in flags or "repeated" in flags else 65
    setup = f"slot = {slot}\npadding = {padding}\nexpected_errno = {expected_errno}\n"
    setup += "".join(f"{key} = 1\n" for key in flags)
    (work / "image.s").write_text(setup + SOURCE.read_text())
    run("llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj", "image.s", "-o", "image.obj")
    run("lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0", "/entry:entry",
        "/subsystem:console", "/export:site", "/out:image.exe", "image.obj", "KERNEL32.lib", "msvcrt.lib")
    return work / "image.exe"


def missing(pe):
    """Keep the slot and all code identical while selecting an uncatalogued symbol."""
    data = pe.read_bytes()
    if data.count(b"_stricmp\0") != 1:
        raise ValueError("expected a unique comparison name")
    pe.write_bytes(data.replace(b"_stricmp\0", b"_stricmX\0"))


def corrupt_reload(ir, access):
    """Change bit 32 of the checked stack reload only, preserving the IAT and expected target."""
    # The plain save has exactly two guest qword reads into registers between
    # the producer's image lookup and the independent CALL guard's lookup.
    # Byte-aligned loads of validity marks never feed the register data stores.
    before, body, after = ir.split(access)
    move = (r"^  (%\d+) = (load i64, ptr %\d+, align 1)\n"
            r"  (%\d+) = getelementptr inbounds i64, ptr %registers, i32 0\n"
            r"  store i64 \1, ptr \3, align 4$")
    producer, reload = re.finditer(move, body, re.M)
    if not re.search(r"^  store i64 %\d+, ptr %\d+, align 1$", body[producer.end():reload.start()], re.M):
        raise ValueError("expected a checked qword save before the reload")
    changed = f"  %original.reload = {reload[2]}\n  {reload[1]} = xor i64 %original.reload, 4294967296"
    body = body[:reload.start()] + changed + body[reload.end(2):]
    return access.join((before, body, after))
