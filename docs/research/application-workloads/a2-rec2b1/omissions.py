"""Build single-omission observers under build/tmp and compare to ordinary recovery."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[4]
DEV = Path(os.environ.get("BUILD_ROOT", ROOT / "build")).resolve() / "dev"
TEMP = ROOT / "build/tmp/rec2b1/omit"
CORE = DEV / "compiler/CMakeFiles/forge_core.dir"
TEST = DEV / "tests/CMakeFiles/recovery_contract.dir"
LIFT = ROOT / "compiler/src/lift"
WALK = LIFT / "guarded_call.cpp"
CFG = LIFT / "cfg.cpp"
EFFECTS = LIFT / "import_preservation.h"
SUITE = ROOT / "tests/unit/recovery.cpp"
sys.path.insert(0, str(ROOT / "tests/integration"))
import saved_import
from pe_layout import Layout

# Exactly one replacement per build. Do not permit a changed source to silently
# drop a mutation or apply it at more than one site.
CHANGES = {
    "initialization": (
        WALK, "if (s.frameDepth != call.frameDepth || !s.frameDepth) {",
        "if (s.frameDepth == 0) { node.grounded = true; return true; }\n"
        "            if (s.frameDepth != call.frameDepth || !s.frameDepth) {"),
    "overlap": (
        WALK, 'return refuse("partial or overlapping write");',
        "return require(need, &node);"),
    "effects": (
        EFFECTS, 'return "unknown returning service effects";', "return nullptr;"),
    "errno": (
        EFFECTS, 'return managedStack ? nullptr : "unproved managed errno disjointness";',
        "static_cast<void>(managedStack); return nullptr;"),
    "revalidation": (
        CFG, "if (proof.target != call.registerImport) {",
        "if (!call.registerImport->frameOffset && proof.target != call.registerImport) {"),
    "states": (WALK, "maxStates = 256;", "maxStates = 257;"),
    "edges": (WALK, "maxEdges = 256;", "maxEdges = 257;"),
    "grounding": (WALK, "if (!grounded()) {", "if (!slot && !grounded()) {"),
}

EARLY = "saved import: "
LATE = "saved import lost on an incoming path: "
IMAGES = {
    "initialization": (["missing_init"], EARLY + "missing initialization"),
    "overlap": (["partial", "overlap"], EARLY + "partial or overlapping write"),
    "effects": (["across"], EARLY + "unknown returning service effects"),
    "revalidation": (["split different", "split resumed different"], LATE + "conflicting IAT slots"),
}
FAILURES = {
    "errno": "expected refusal 'unproved managed errno disjointness', got preservation",
    "states": "expected saved-import refusal 'state budget exhausted', got edge budget exhausted",
    "edges": "expected saved-import refusal 'edge budget exhausted', got success",
    "grounding": "expected saved-import refusal 'cyclic definition', got success",
}


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def run(cwd, *args, code=0, timeout=20):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    require(result.returncode == code, (args[0], result.returncode, result.stdout, result.stderr))
    return result


def compile_object(work, source):
    directory = TEST if source.name == SUITE.name else CORE
    flags = (directory / "flags.make").read_text()
    compiler, = re.findall(r"^# compile CXX with (.+)$", flags, re.M)
    args = []
    for key in ("DEFINES", "INCLUDES", "FLAGS"):
        value, = re.findall(rf"^CXX_{key} = (.*)$", flags, re.M)
        args.extend(shlex.split(value))
    obj = work / (source.name + ".o")
    run(work, compiler, "-I", work, *args, "-c", source, "-o", obj, timeout=90)
    return obj


def link(work, objects):
    args = shlex.split((TEST / "link.txt").read_text())
    original = "CMakeFiles/recovery_contract.dir/unit/recovery.cpp.o"
    archive = "../libforge_core.a"
    require(args.count(original) == args.count(archive) == args.count("-o") == 1, args)
    args.remove(original)
    output = work / "observer"
    args[args.index("-o") + 1] = output
    index = args.index(archive)
    args[index:index + 1] = [objects[SUITE], objects[WALK], objects[CFG], DEV / "libforge_core.a"]
    run(work, *args, timeout=120)
    return output


def variant(work, name, originals):
    source, old, new = CHANGES[name]
    text = source.read_text()
    require(text.count(old) == 1 and new != old, (name, old))
    private = work / ("lift" if source == EFFECTS else "") / source.name
    private.parent.mkdir(exist_ok=True)
    private.write_text(text.replace(old, new))
    objects = originals.copy()
    if source == EFFECTS:
        # The inline helper has two consumers in this binary. Compile both
        # against the private header, avoiding conflicting inline definitions.
        for owner in (SUITE, WALK):
            objects[owner] = compile_object(work, owner)
    else:
        objects[source] = compile_object(work, private)
    return link(work, objects), digest(private)


def observe(work, binary, pe):
    result = run(work, binary, "--discovery-bindings", pe)
    require(not result.stderr, result.stderr)
    return json.loads(result.stdout)


def check_image(work, baseline, mutant, mode, reason, readobj):
    pe = saved_import.assemble(work, readobj, mode)
    report = run(work, DEV / "forge", "inspect", pe, "--format", "json")
    module = json.loads(report.stdout)["modules"][0]
    site, = [int(e["rva"], 16) for e in module["exports"] if "site" in e["names"]]
    layout = Layout(pe.read_bytes())
    require(layout.data.startswith(bytes.fromhex("ffd0"), layout.file_offset(site)), mode)
    slot = hex(layout.imported_slots()["kernel32.dll", "GetLastError"])
    before = observe(work, baseline, pe)
    after = observe(work, mutant, pe)

    if reason:
        prior = work / "previous"
        prior.write_bytes(b"unchanged")
        result = run(work, DEV / "forge", "lift", pe, "--executable", "--output", prior,
                     "--diagnostics-format", "json", code=1)
        diagnostic = json.loads(result.stderr)
        context = diagnostic["context"]
        require(not result.stdout and prior.read_bytes() == b"unchanged", mode)
        require(diagnostic["code"] == "LIFT_UNSUPPORTED_CONTROL_FLOW" and
                diagnostic["message"].endswith(reason) and context["instruction_rva"] == hex(site)
                and context["opcode"] == "CALL64r" and context["bytes"] == "ffd0", diagnostic)
        require(before.get("failure") == diagnostic["code"] and before["instruction"] == hex(site)
                and hex(site) not in before["published"], before)
        provisional = [b["slot"] for b in before["bindings"] if b["instruction"] == hex(site)]
        require(provisional == ([slot] if reason.startswith(LATE) else []), before)
    else:
        require(before == after, (mode, before, after))
    require("failure" not in after and hex(site) in after["published"], (mode, after))
    binding, = [b for b in after["bindings"] if b["instruction"] == hex(site)]
    require((binding["slot"], binding["dll"].lower(), binding["symbol"]) ==
            (slot, "kernel32.dll", "GetLastError"), binding)
    return {"fixture": mode, "sha256": digest(pe), "call": hex(site), "slot": slot,
            "ordinary": reason or "published", "mutant": "published"}


def main():
    readobj = shutil.which("llvm-readobj")
    require(readobj, "put the provisioned LLVM tools on PATH")
    ctest = (DEV / "tests/CTestTestfile.cmake").read_text()
    command, = re.findall(r'^add_test\("recovery_contract" (.+)\)$', ctest, re.M)
    executable, *fixtures = shlex.split(command)
    require(len(fixtures) == 11 and all(Path(f).is_file() for f in fixtures), fixtures)
    sources = [WALK, CFG, EFFECTS, SUITE, saved_import.SOURCE, Path(saved_import.__file__)]
    original = {str(p.relative_to(ROOT)): digest(p) for p in sources}
    archive = digest(DEV / "libforge_core.a")
    results = {}
    TEMP.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=TEMP) as name:
        folder = Path(name)
        objects = {path: compile_object(folder, path) for path in (SUITE, WALK, CFG)}
        baseline = link(folder, objects)
        for binary in (executable, baseline):
            result = run(folder, binary, *fixtures, timeout=60)
            require(not result.stdout and not result.stderr, result)
        for key in CHANGES:
            work = folder / key
            work.mkdir()
            mutant, changed = variant(work, key, objects)
            row = {"modified_sha256": changed}
            if key in IMAGES:
                modes, reason = IMAGES[key]
                row["cases"] = [check_image(work, baseline, mutant, mode, reason, readobj)
                                for mode in modes]
                check_image(work, baseline, mutant, "saved", None, readobj)
            else:
                result = run(work, mutant, *fixtures, code=1, timeout=60)
                require(not result.stdout and result.stderr == FAILURES[key] + "\n", result)
                row["contract_failure"] = result.stderr.rstrip()
            results[key] = row
            print(key, "detected", file=sys.stderr, flush=True)
    require(original == {str(p.relative_to(ROOT)): digest(p) for p in sources} and
            archive == digest(DEV / "libforge_core.a"), "build changed during run")
    print(json.dumps({"sources": original, "results": results}, indent=2))


if __name__ == "__main__":
    main()
