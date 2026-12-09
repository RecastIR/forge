"""Build the RTP.4a.0 provider-pair fixture and verify its PE shape with llvm-readobj.

The application, the positive provider and the five provider controls are linked by
generate.py. verify() checks every structural property the reference and future
Forge qualification rely on and writes the resulting facts to provider-pair.json.
llvm-readobj is the structural oracle. Raw file bytes are read only at offsets that
its section table supplies. Forge's own PE reader is never consulted.
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess

PREFERRED_BASE = 0x140000000
APPLICATION = "provider-app.exe"
PROVIDER = "ForgeProvider.dll"
FACTS = "provider-pair.json"
LIBRARY = "ForgeProvider.dll"
FUNCTIONS = ("provider_add", "provider_ref", "provider_self")
EXPORTS = (*FUNCTIONS, "provider_total")
PLATFORM = ("KERNEL32.dll", ("ExitProcess", "GetStdHandle", "WriteFile"))
SOURCES = ("provider-app.s", "provider.s", "provider-arm64.s", "provider_pair.py", "generate.py")

# Each provider control is one deliberate difference from ForgeProvider.dll.
CONTROLS = {
    "provider-decoy-pointer.dll": "provider_total_ref refers to a private writable object",
    "provider-decoy-self.dll": "provider_self returns another valid provider function",
    "provider-missing-export.dll": "provider_ref is not exported",
    "provider-fixed.dll": "base relocations are stripped at the conflicting preferred base",
    "provider-arm64.dll": "ARM64 machine with the same exports and DIR64 pointer",
}
# Every file the reference harnesses read, in a stable order.
FILES = (APPLICATION, PROVIDER, *CONTROLS)

MOV_RAX_RIP = bytes.fromhex("488b05")
LEA_RAX_RIP = bytes.fromhex("488d05")
LEA_R13_RIP = bytes.fromhex("4c8d2d")
RETURN_ZERO = bytes.fromhex("31c0c3")
IMAGE_DIRECTORIES = ("ExportTable", "ImportTable", "ResourceTable", "ExceptionTable", "CertificateTable",
                     "BaseRelocationTable", "Debug", "TLSTable", "LoadConfigTable", "BoundImport", "IAT",
                     "DelayImportDescriptor", "CLRRuntimeHeader")


class ShapeError(ValueError):
    """The linked bytes no longer have the shape the fixture contract requires."""


def build(work, output, run, link_image, mc):
    """Assemble and link every provider-pair file into output. Runs inside generate.py."""
    sources = Path(__file__).resolve().parent
    provider = (sources / "provider.s").read_text()

    def provider_object(name, decoy_pointer=0, decoy_self=0):
        (work / f"{name}.s").write_text(f"decoy_pointer = {decoy_pointer}\ndecoy_self = {decoy_self}\n" + provider)
        run(mc, "-triple=x86_64-pc-windows-msvc", "-filetype=obj", f"{name}.s", "-o", f"{name}.obj")
        return f"{name}.obj"

    def definition(exports):
        lines = [f"{name} DATA" if name == "provider_total" else name for name in exports]
        (work / "provider.def").write_text(f"LIBRARY {LIBRARY}\nEXPORTS\n" + "\n".join(lines) + "\n")

    def provider_dll(filename, obj, exports=EXPORTS, machine="x64", flags=(), implib="unused.lib"):
        definition(exports)
        # lld-link names the export directory after the output file, so every control
        # is linked as ForgeProvider.dll in its own directory.
        linked = Path(filename.removesuffix(".dll")) / LIBRARY
        (work / linked.parent).mkdir()
        # lld-link requires ASLR for ARM64. That control differs by machine regardless.
        aslr = ["/dynamicbase:no", "/highentropyva:no"] if machine == "x64" else []
        link_image("/nodefaultlib", "/timestamp:0", "/dll", "/noentry", f"/machine:{machine}",
                   f"/base:{PREFERRED_BASE:#x}", *aslr, *flags, "/def:provider.def", f"/implib:{implib}",
                   "/out:" + linked.as_posix(), obj)
        (output / filename).write_bytes((work / linked).read_bytes())

    positive = provider_object("provider")
    # The application imports through the library produced by the positive provider's link.
    provider_dll(PROVIDER, positive, implib="ForgeProvider.lib")
    provider_dll("provider-decoy-pointer.dll", provider_object("decoy-pointer", decoy_pointer=1))
    provider_dll("provider-decoy-self.dll", provider_object("decoy-self", decoy_self=1))
    provider_dll("provider-missing-export.dll", positive, exports=[n for n in EXPORTS if n != "provider_ref"])
    provider_dll("provider-fixed.dll", positive, flags=["/fixed"])
    run(mc, "-triple=aarch64-pc-windows-msvc", "-filetype=obj", sources / "provider-arm64.s", "-o", "arm64.obj")
    provider_dll("provider-arm64.dll", "arm64.obj", machine="arm64")

    run(mc, "-triple=x86_64-pc-windows-msvc", "-filetype=obj", sources / "provider-app.s", "-o", "provider-app.obj")
    link_image("/nodefaultlib", "/timestamp:0", "/entry:entry", "/subsystem:console", f"/base:{PREFERRED_BASE:#x}",
               "/fixed", "/dynamicbase:no", "/highentropyva:no", "/out:" + APPLICATION, "provider-app.obj",
               "ForgeProvider.lib", "KERNEL32.dll.lib")
    (output / APPLICATION).write_bytes((work / APPLICATION).read_bytes())


def parse_readobj(text):
    """Parse llvm-readobj's LLVM-style text into nested (key, value) lists."""
    root = []
    stack = [root]
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line in ("}", "]"):
            if len(stack) == 1:
                raise ShapeError("unbalanced llvm-readobj output")
            stack.pop()
            continue
        group = re.fullmatch(r"(\S+) (?:\{|\[)(?: \((0x[0-9A-Fa-f]+)\))?", line)
        if group:
            children = []
            stack[-1].append((group[1], children))
            if group[2]:
                children.append(("Value", group[2]))
            stack.append(children)
            continue
        key, colon, value = line.partition(": ")
        stack[-1].append((key, value) if colon else (line, None))
    if len(stack) != 1:
        raise ShapeError("unterminated llvm-readobj output")
    return root


def values(node, key):
    return [value for name, value in node if name == key]


def one(node, key):
    found = values(node, key)
    if len(found) != 1:
        raise ShapeError(f"expected one llvm-readobj field {key}, found {len(found)}")
    return found[0]


def number(text):
    return int(text.strip("()").split()[-1].strip("()"), 0)


def flags(node):
    return sorted(name.split()[0] for name, value in node if value is None)


def readobj_facts(path, readobj):
    """Return the oracle's view of one image as plain data."""
    result = subprocess.run([readobj, "--file-headers", "--sections", "--coff-imports", "--coff-exports",
                             "--coff-basereloc", "--unwind", str(path)], capture_output=True, text=True)
    if result.returncode:
        raise ShapeError(f"llvm-readobj rejected {path.name}: {result.stderr.strip()}")
    tree = parse_readobj(result.stdout)
    header = one(tree, "ImageFileHeader")
    optional = one(tree, "ImageOptionalHeader")
    directory = one(optional, "DataDirectory")
    facts = dict(
        format=one(tree, "Format"),
        machine=one(header, "Machine").split()[0],
        characteristics=flags(one(header, "Characteristics")),
        magic=one(optional, "Magic"),
        image_base=number(one(optional, "ImageBase")),
        entry_rva=number(one(optional, "AddressOfEntryPoint")),
        size_of_image=number(one(optional, "SizeOfImage")),
        subsystem=one(optional, "Subsystem").split()[0],
        dll_characteristics=flags(one(optional, "Characteristics")),
        directories={name: (number(one(directory, name + "RVA")), number(one(directory, name + "Size")))
                     for name in IMAGE_DIRECTORIES},
        sections=[], imports=[], delay_imports=[], exports=[], relocations=[], handlers=0)
    for section in values(one(tree, "Sections"), "Section"):
        facts["sections"].append(dict(
            name=one(section, "Name").split()[0], rva=number(one(section, "VirtualAddress")),
            virtual_size=number(one(section, "VirtualSize")), raw_offset=number(one(section, "PointerToRawData")),
            raw_size=number(one(section, "RawDataSize")), flags=flags(one(section, "Characteristics"))))
    for kind, key in (("imports", "Import"), ("delay_imports", "DelayImport")):
        for entry in values(tree, key):
            symbols = [symbol.rsplit(" (", 1)[0] for symbol in values(entry, "Symbol")]
            facts[kind].append(dict(dll=one(entry, "Name"), iat_rva=number(one(entry, "ImportAddressTableRVA")),
                                    symbols=symbols))
    for entry in values(tree, "Export"):
        facts["exports"].append(dict(fields=sorted(name for name, _ in entry), ordinal=number(one(entry, "Ordinal")),
                                     name=one(entry, "Name"), rva=number(one(entry, "RVA"))))
    for reloc in values(one(tree, "BaseReloc"), "Entry") if values(tree, "BaseReloc") else ():
        facts["relocations"].append(dict(type=one(reloc, "Type"), rva=number(one(reloc, "Address"))))
    for function in values(one(tree, "UnwindInformation"), "RuntimeFunction"):
        info = one(function, "UnwindInfo")
        if flags(one(info, "Flags")):
            facts["handlers"] += 1
    return facts


class Image:
    """An image's oracle facts and the file bytes at oracle-supplied offsets."""

    def __init__(self, directory, name, readobj):
        self.name = name
        self.data = (directory / name).read_bytes()
        self.facts = readobj_facts(directory / name, readobj)

    def section(self, rva):
        for section in self.facts["sections"]:
            if section["rva"] <= rva < section["rva"] + section["virtual_size"]:
                return section
        raise ShapeError(f"{self.name}: RVA {rva:#x} is outside every section")

    def section_named(self, name):
        found = [s for s in self.facts["sections"] if s["name"] == name]
        if len(found) != 1:
            raise ShapeError(f"{self.name}: expected one {name} section")
        return found[0]

    def offset(self, rva, length):
        section = self.section(rva)
        end = section["rva"] + min(section["virtual_size"], section["raw_size"])
        if rva + length > end:
            raise ShapeError(f"{self.name}: {length} bytes at RVA {rva:#x} are not file-backed")
        return section["raw_offset"] + rva - section["rva"]

    def read(self, rva, length):
        offset = self.offset(rva, length)
        return self.data[offset:offset + length]

    def section_bytes(self, name):
        section = self.section_named(name)
        return self.data[section["raw_offset"]:section["raw_offset"] + section["raw_size"]]

    def exports(self):
        return {export["name"]: export["rva"] for export in self.facts["exports"]}

    def dir64(self):
        return [r["rva"] for r in self.facts["relocations"] if r["type"] == "DIR64"]

    def rip_target(self, rva, opcode):
        """Return the RIP-relative target of a 7-byte load or LEA at rva."""
        instruction = self.read(rva, 7)
        if instruction[:3] != opcode:
            raise ShapeError(f"{self.name}: expected {opcode.hex()} at RVA {rva:#x}, found {instruction.hex()}")
        return rva + 7 + int.from_bytes(instruction[3:], "little", signed=True)


class Checks:
    def __init__(self):
        self.failures = []

    def require(self, condition, message):
        if not condition:
            self.failures.append(message)
        return condition


def check_common(checks, image, *, dll, machine):
    facts = image.facts
    name = image.name
    checks.require(facts["magic"] == "0x20B", f"{name}: not PE32+")
    checks.require(facts["machine"] == machine, f"{name}: machine {facts['machine']} is not {machine}")
    checks.require(facts["image_base"] == PREFERRED_BASE, f"{name}: preferred base {facts['image_base']:#x}")
    checks.require(("IMAGE_FILE_DLL" in facts["characteristics"]) == dll, f"{name}: wrong DLL characteristic")
    checks.require("IMAGE_FILE_EXECUTABLE_IMAGE" in facts["characteristics"], f"{name}: not an executable image")
    for directory in ("ResourceTable", "CertificateTable", "Debug", "TLSTable", "LoadConfigTable", "BoundImport",
                      "DelayImportDescriptor", "CLRRuntimeHeader"):
        checks.require(facts["directories"][directory] == (0, 0), f"{name}: unexpected {directory} directory")
    checks.require(not facts["delay_imports"], f"{name}: unexpected delay imports")
    checks.require(facts["handlers"] == 0, f"{name}: an unwind record declares a handler")


def check_application(checks, app):
    facts = app.facts
    check_common(checks, app, dll=False, machine="IMAGE_FILE_MACHINE_AMD64")
    checks.require(facts["subsystem"] == "IMAGE_SUBSYSTEM_WINDOWS_CUI", "application: not a console executable")
    checks.require("IMAGE_FILE_RELOCS_STRIPPED" in facts["characteristics"], "application: relocations not stripped")
    checks.require("IMAGE_DLL_CHARACTERISTICS_DYNAMIC_BASE" not in facts["dll_characteristics"],
                   "application: dynamic base is enabled")
    checks.require(facts["directories"]["BaseRelocationTable"] == (0, 0) and not facts["relocations"],
                   "application: base relocations are present")
    checks.require(facts["directories"]["ExportTable"] == (0, 0), "application: exports are present")
    expected = [(LIBRARY, list(EXPORTS)), (PLATFORM[0], list(PLATFORM[1]))]
    observed = [(entry["dll"], entry["symbols"]) for entry in facts["imports"]]
    checks.require(observed == expected, f"application: imports {observed} are not exactly {expected}")
    entry = app.section(facts["entry_rva"])
    checks.require(entry["name"] == ".text" and "IMAGE_SCN_MEM_EXECUTE" in entry["flags"],
                   "application: entry is not in executable .text")
    checks.require([s["name"] for s in facts["sections"]] == [".text", ".rdata", ".data", ".pdata"],
                   "application: unexpected section set")
    # The reference subtracts the PE process-entry RVA from the reported address.
    # The generated ExitProcess wrapper makes that distinct from the program entry.
    text = app.section_named(".text")
    code = app.read(text["rva"], text["virtual_size"])
    if checks.require(code.count(LEA_R13_RIP) == 1, "application: expected one reported-address LEA"):
        offset = code.index(LEA_R13_RIP)
        target = app.rip_target(text["rva"] + offset, LEA_R13_RIP)
        checks.require(target == facts["entry_rva"], "application: reported address is not the process entry")


def check_provider(checks, provider, *, machine="IMAGE_FILE_MACHINE_AMD64", exports=EXPORTS, relocatable=True):
    facts = provider.facts
    name = provider.name
    check_common(checks, provider, dll=True, machine=machine)
    checks.require(facts["entry_rva"] == 0, f"{name}: has an entry point")
    checks.require(facts["directories"]["ImportTable"] == (0, 0) and not facts["imports"], f"{name}: has imports")
    checks.require(facts["directories"]["IAT"] == (0, 0), f"{name}: has an import address table")
    rows = facts["exports"]
    checks.require(sorted(r["name"] for r in rows) == sorted(exports), f"{name}: exports {rows}")
    checks.require(all(r["fields"] == ["Name", "Ordinal", "RVA"] and r["rva"] for r in rows),
                   f"{name}: an export is forwarded, unnamed or has extra fields")
    table = provider.exports()
    for export, rva in table.items():
        section = provider.section(rva)
        if export == "provider_total":
            checks.require("IMAGE_SCN_MEM_WRITE" in section["flags"]
                           and "IMAGE_SCN_MEM_EXECUTE" not in section["flags"],
                           f"{name}: provider_total is not writable data")
        else:
            checks.require("IMAGE_SCN_MEM_EXECUTE" in section["flags"], f"{name}: {export} is not executable code")
    if machine == "IMAGE_FILE_MACHINE_AMD64":
        # Rebasing must follow from the collision, not from ASLR.
        checks.require("IMAGE_DLL_CHARACTERISTICS_DYNAMIC_BASE" not in facts["dll_characteristics"],
                       f"{name}: dynamic base is enabled")
    stripped = "IMAGE_FILE_RELOCS_STRIPPED" in facts["characteristics"]
    checks.require(stripped != relocatable, f"{name}: relocation capability differs from its contract")
    if relocatable:
        pointers = provider.dir64()
        others = [r for r in facts["relocations"] if r["type"] not in ("DIR64", "ABSOLUTE")]
        checks.require(len(pointers) == 1 and not others, f"{name}: relocations {facts['relocations']}")
    else:
        checks.require(facts["directories"]["BaseRelocationTable"] == (0, 0) and not facts["relocations"]
                       and ".reloc" not in [s["name"] for s in facts["sections"]],
                       f"{name}: relocation data remains")


def pointer(provider):
    """The single DIR64 target and the preferred-base value stored there."""
    rva, = provider.dir64()
    return rva, int.from_bytes(provider.read(rva, 8), "little")


def check_positive(checks, provider):
    table = provider.exports()
    total = table["provider_total"]
    ref_rva, value = pointer(provider)
    section = provider.section(ref_rva)
    checks.require("IMAGE_SCN_MEM_WRITE" in section["flags"], "provider_total_ref is not in provider data")
    checks.require(ref_rva not in table.values() and ref_rva % 8 == 0, "provider_total_ref is exported or misaligned")
    checks.require(value == PREFERRED_BASE + total,
                   f"provider_total_ref holds {value:#x}, not the preferred-base address of provider_total")
    # provider_add and provider_ref load the stored pointer. provider_self forms provider_add from RIP.
    checks.require(provider.rip_target(table["provider_add"], MOV_RAX_RIP) == ref_rva,
                   "provider_add does not load provider_total_ref")
    checks.require(provider.read(table["provider_add"] + 7, 5) == bytes.fromhex("01088b00c3"),
                   "provider_add does not add and read through the loaded pointer")
    checks.require(provider.rip_target(table["provider_ref"], MOV_RAX_RIP) == ref_rva
                   and provider.read(table["provider_ref"] + 7, 1) == b"\xc3",
                   "provider_ref does not return provider_total_ref")
    checks.require(provider.rip_target(table["provider_self"], LEA_RAX_RIP) == table["provider_add"]
                   and provider.read(table["provider_self"] + 7, 1) == b"\xc3",
                   "provider_self does not return the RIP-relative provider_add")
    return dict(provider_total_ref_rva=ref_rva, provider_total_ref_value=value)


def differing(left, right):
    if len(left) != len(right):
        return None
    return [index for index, (a, b) in enumerate(zip(left, right)) if a != b]


def check_controls(checks, positive, controls):
    """Check each control's single difference. Returns the decoy targets."""
    table = positive.exports()
    ref_rva, value = pointer(positive)
    targets = {}

    decoy = controls["provider-decoy-pointer.dll"]
    check_provider(checks, decoy)
    if checks.require(decoy.dir64() == [ref_rva], "decoy pointer: relocation inventory changed"):
        field = positive.offset(ref_rva, 8)
        changed = differing(positive.data, decoy.data)
        target = int.from_bytes(decoy.read(ref_rva, 8), "little") - PREFERRED_BASE
        targets["provider-decoy-pointer.dll"] = target
        checks.require(changed and set(changed) <= set(range(field, field + 8)),
                       "decoy pointer: bytes other than provider_total_ref differ")
        checks.require(target != table["provider_total"] and target not in table.values()
                       and "IMAGE_SCN_MEM_WRITE" in decoy.section(target)["flags"],
                       "decoy pointer: provider_total_ref does not name a private writable object")

    self_control = controls["provider-decoy-self.dll"]
    check_provider(checks, self_control)
    site = table["provider_self"]
    other = self_control.rip_target(site, LEA_RAX_RIP)
    targets["provider-decoy-self.dll"] = other
    changed = differing(positive.data, self_control.data)
    displacement = positive.offset(site + 3, 4)
    checks.require(changed and set(changed) <= set(range(displacement, displacement + 4)),
                   "decoy self: bytes other than provider_self's displacement differ")
    checks.require(other != table["provider_add"] and other not in table.values()
                   and self_control.read(other, 3) == RETURN_ZERO,
                   "decoy self: provider_self does not return another valid function")

    missing = controls["provider-missing-export.dll"]
    check_provider(checks, missing, exports=[n for n in EXPORTS if n != "provider_ref"])
    checks.require(missing.section_bytes(".text") == positive.section_bytes(".text")
                   and missing.section_bytes(".data") == positive.section_bytes(".data")
                   and missing.dir64() == [ref_rva],
                   "missing export: code, data or relocations differ")

    fixed = controls["provider-fixed.dll"]
    check_provider(checks, fixed, relocatable=False)
    checks.require(all(fixed.section_bytes(n) == positive.section_bytes(n)
                       and fixed.section_named(n)["rva"] == positive.section_named(n)["rva"]
                       for n in (".text", ".rdata", ".data")) and fixed.exports() == table,
                   "stripped relocations: code, exports or data differ beyond relocation capability")

    arm64 = controls["provider-arm64.dll"]
    check_provider(checks, arm64, machine="IMAGE_FILE_MACHINE_ARM64")
    arm_rva, arm_value = pointer(arm64) if arm64.dir64() else (None, None)
    checks.require(arm_value == PREFERRED_BASE + arm64.exports().get("provider_total", -1),
                   "ARM64: the stored pointer does not name provider_total")
    return targets


def digest(data):
    return hashlib.sha256(data).hexdigest()


def tool_identity(tool):
    """The version line only. The rest of --version describes the host."""
    banner = subprocess.run([tool, "--version"], capture_output=True, text=True, check=True).stdout
    found = re.search(r"(?:LLVM version|LLD) [^\s]+", banner)
    if not found:
        raise ShapeError(f"cannot identify {tool}")
    return found[0]


def verify(directory, readobj, tools=()):
    """Check every provider-pair file in directory and return the facts. Raises ShapeError."""
    directory = Path(directory)
    images = {name: Image(directory, name, readobj) for name in FILES}
    app = images[APPLICATION]
    provider = images[PROVIDER]
    checks = Checks()
    check_application(checks, app)
    check_provider(checks, provider)
    if checks.failures:
        raise ShapeError("\n".join(checks.failures))
    reference = check_positive(checks, provider)
    targets = check_controls(checks, provider, {name: images[name] for name in CONTROLS})
    app_end = app.facts["image_base"] + app.facts["size_of_image"]
    provider_end = provider.facts["image_base"] + provider.facts["size_of_image"]
    checks.require(provider.facts["image_base"] < app_end and app.facts["image_base"] < provider_end,
                   "preferred image ranges do not overlap")
    if checks.failures:
        raise ShapeError("\n".join(checks.failures))

    slots = {}
    for entry in app.facts["imports"]:
        for index, symbol in enumerate(entry["symbols"]):
            slots[f"{entry['dll']}!{symbol}"] = f"{entry['iat_rva'] + 8 * index:#x}"
    sources = Path(__file__).resolve().parent
    return dict(
        schema_version=1,
        preferred_base=f"{PREFERRED_BASE:#x}",
        files={name: digest(images[name].data) for name in FILES},
        sources={name: digest((sources / name).read_bytes()) for name in SOURCES},
        toolchain={Path(tool).name: tool_identity(tool) for tool in tools},
        application=dict(entry_rva=f"{app.facts['entry_rva']:#x}",
                         size_of_image=f"{app.facts['size_of_image']:#x}", import_slots=slots),
        provider=dict(size_of_image=f"{provider.facts['size_of_image']:#x}",
                      exports={k: f"{v:#x}" for k, v in sorted(provider.exports().items())},
                      provider_total_ref_rva=f"{reference['provider_total_ref_rva']:#x}",
                      provider_total_ref_value=f"{reference['provider_total_ref_value']:#x}",
                      relocations=[dict(type=r["type"], rva=f"{r['rva']:#x}")
                                   for r in provider.facts["relocations"]]),
        controls={name: dict(difference=difference, **({"target_rva": f"{targets[name]:#x}"}
                                                       if name in targets else {}))
                  for name, difference in CONTROLS.items()})


def write_facts(directory, readobj, tools=()):
    facts = verify(directory, readobj, tools)
    (Path(directory) / FACTS).write_text(json.dumps(facts, indent=2, sort_keys=True) + "\n")
    return facts
