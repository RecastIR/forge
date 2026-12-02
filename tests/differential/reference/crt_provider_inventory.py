"""Print the reviewed Wine 8 AMD64 MSVCRT binding inventory as TSV."""
import argparse
import hashlib
import json
import struct
import subprocess
from pathlib import Path


PROVIDER_SHA256 = "3e11c9af5a4b04da3e6b6626f181233a583ce173ce74910da4aad9742fcb585f"


def inventory(image, forge, nm):
    data = image.read_bytes()
    if hashlib.sha256(data).hexdigest() != PROVIDER_SHA256:
        raise ValueError("expected the pinned Debian Wine 8 AMD64 msvcrt.dll")

    report = json.loads(subprocess.check_output([forge, "inspect", image, "--format", "json"]))
    module = report["modules"][0]
    base = int(module["image_base_va"], 16)
    symbols = {}
    for line in subprocess.check_output([nm, "--defined-only", image], text=True).splitlines():
        address, _, name = line.split(maxsplit=2)
        if name.startswith(("__wine_stub_", "__wine_import_", "__imp_")):
            symbols[name] = int(address, 16) - base
    stubs = {rva for name, rva in symbols.items() if name.startswith("__wine_stub_")}

    def section(rva):
        return next(s for s in module["sections"]
                    if 0 <= rva - int(s["rva"], 16) < s["virtual_size"])

    def offset(rva):
        s = section(rva)
        return s["file_offset"] + rva - int(s["rva"], 16)

    def string(rva):
        start = offset(rva)
        return data[start:data.index(b"\0", start)].decode("ascii")

    yield "binding", "module", "symbol", "ordinal", "rva", "kind", "detail"
    for descriptor in module["imports"]:
        for entry in descriptor["symbols"]:
            name = entry["name"]  # All ordinary imports on this exact image are by name.
            slot = symbols["__imp_" + name]
            yield descriptor["load_type"], descriptor["name"], name, "-", hex(slot), "code", "IAT"

    # These descriptors have COFF symbols and incoming code references, with no
    # data-directory entry. Read their names and both thunk tables from the PE.
    for owner in ("advapi32", "user32"):
        desc = symbols[f"__wine_import_{owner}_desc"]
        flags, dll, _, iat, names, _, _, _ = struct.unpack_from("<8I", data, offset(desc))
        if flags != 1:
            raise ValueError("expected an RVA-based Wine delay descriptor")
        while (name_rva := struct.unpack_from("<Q", data, offset(names))[0]):
            thunk_va, = struct.unpack_from("<Q", data, offset(iat))
            yield "wine-delay", string(dll), string(name_rva + 2), "-", hex(iat), "code", hex(thunk_va - base)
            names += 8
            iat += 8

    for entry in module["exports"]:
        rva = int(entry["rva"], 16)
        detail = section(rva)["name"]
        if "forwarder" in entry:
            kind, detail = "forwarder", entry["forwarder"]
        elif rva in stubs:
            kind = "stub"
        else:
            kind = "code" if detail == ".text" else "data"
        for name in entry["names"]:
            yield "export", "msvcrt.dll", name, str(entry["ordinal"]), hex(rva), kind, detail


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--forge", default="build/dev/forge")
    parser.add_argument("--nm", default="llvm-nm")
    args = parser.parse_args()
    try:
        for row in inventory(args.image, args.forge, args.nm):
            print("\t".join(row))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
