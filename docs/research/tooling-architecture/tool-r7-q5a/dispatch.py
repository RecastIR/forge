"""Saved dispatch and its distinct discovery, publication and omission controls."""
import json
from collections import Counter

from obligations import fixture_bytes, logical, result
from origins import INT, PARENT, check, encode, imports, module, sha

SAVED = "parent:" + INT + "saved_import.py"
METHOD = "parent:" + INT + "test_executable.py:4553-4605"
CONTROL = "parent:" + PARENT + "controls.py"
OMIT = "parent:" + PARENT + "omissions.py"
FAULT = b"forge: guest control fault\n"


def sample_ir(mode, base):
    # A small textual stand-in with the exact shape required by corrupt_reload.
    # The slot, numeric registers and all compiler products here are simulated.
    access = f"@forge_image_address(i64 {base + 0x2090}, i64 8, i1 false,"
    moves = [f"  %{i} = load i64, ptr %9, align 1\n"
             f"  %{i+1} = getelementptr inbounds i64, ptr %registers, i32 0\n"
             f"  store i64 %{i}, ptr %{i+1}, align 4\n" for i in (1, 3)]
    body = moves[0] + "  store i64 %1, ptr %7, align 1\n" + moves[1]
    count = 3 if mode == "qualified repeated" else 2 if mode.startswith("qualified") else 1
    text = f"; simulated {mode}\n{access}\n{body}" + (access + "\n") * count
    if mode.startswith("qualified"):
        text += "call i32 @forge_rt_msvcrt_stricmp(\n" * count
    return text, access


def assemble(w, folder, lane, parent, mode, prefix, libraries):
    """saved_import.assemble conditionally creates both import libraries once."""
    if not libraries:
        for dll, exports in (("KERNEL32", "SetLastError GetLastError ExitProcess WriteFile"),
                             ("msvcrt", "memcpy _stricmp _errno")):
            definition = f"LIBRARY {dll}.dll\nEXPORTS\n" + "\n".join(exports.split()) + "\n"
            libraries.append(w.add(lane, "library", dll, SAVED, parent=parent, seconds=30,
                                   argv=["/llvm/bin/llvm-dlltool", "-m", "i386:x86-64", "-d", dll + ".def",
                                         "-l", dll + ".lib"], files=[
                                       w.file(lane + "/" + dll + ".def", definition.encode()),
                                       w.file(lane + "/" + dll + ".lib", fixture_bytes("library", dll))]))
    flags = mode.split()
    slot = next((offset for key, offset in (("outgoing", 32), ("shadow", 8), ("return_slot", -8))
                 if key in flags), 56)
    padding = 256 if "exhausted" in flags else 255 if "limit" in flags else 0
    errno = 22 if "null_error" in flags or "repeated" in flags else 65
    header = f"slot = {slot}\npadding = {padding}\nexpected_errno = {errno}\n"
    header += "".join(f"{key} = 1\n" for key in flags)
    source = "tests/fixtures/executable-saved-import.s"
    data = header.encode() + (folder / "parent" / source).read_bytes()
    asm = w.add(lane, "assemble", mode, SAVED, parent=parent, seconds=30, inputs=dict(flags=flags),
                reference="parent:" + source, files=[w.file(prefix+"/image.s", data)],
                argv=["/llvm/bin/llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj",
                      "image.s", "-o", "image.obj"])
    image = w.add(lane, "link-pe", mode, SAVED, parent=parent, seconds=30, after=libraries,
                  inputs=dict(assembly=asm, libraries=libraries), files=[
                      w.file(prefix + "/image.exe", fixture_bytes("image", mode, "_stricmp"))],
                  argv=["/llvm/bin/lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0", "/entry:entry",
                        "/subsystem:console", "/export:site", "/out:image.exe", "image.obj",
                        "KERNEL32.lib", "msvcrt.lib"])
    if "missing_binding" in mode:
        image = w.add(lane, "modified-image", mode, SAVED, parent=parent, inputs=dict(original=image),
                      files=[w.file(prefix + "/modified.exe", fixture_bytes("image", mode, "_stricmX"))])
    return image


def dispatch(w, folder, lane, method):
    with imports(folder / "parent"):
        import saved_import
    preset = lane.split("/")[0]
    root = f"/job/{lane}/work"
    build = "/build/" + preset
    guest = root + "/guest program"
    pe = root + "/image.exe"
    flags = ["-fsanitize=address,undefined"] if preset == "sanitize" else []
    start = len(w.commands[lane])
    counts = Counter()
    libraries = []
    for i, mode in enumerate(saved_import.POSITIVE):
        prefix = f"{lane}/saved/{i:02}"
        outer = w.add(lane, "subtest", mode, METHOD, parent=method, inputs=dict(mode=mode))
        image = assemble(w, folder, lane, outer, mode, prefix, libraries)
        qualified = mode.startswith("qualified")
        name = ["msvcrt.dll", "_stricmp"] if qualified else ["kernel32.dll", "GetLastError"]
        context = dict(image=image, execution_import=name, call="ffd0",
                       reload="" if mode.startswith(("direct", "observe")) else "488b442438")
        w.add(lane, "inspect", mode, METHOD, parent=outer, seconds=30, inputs=context,
              argv=[build + "/forge", "inspect", pe, "--format", "json"],
              want=result(out=encode(context)))
        w.add(lane, "compile", mode, METHOD, parent=outer, seconds=30, inputs=context,
              argv=[build + "/forge", "lift", pe, "--executable", "--output", guest,
                    "--diagnostics-format", "json"], want=result(err=encode(dict(code="EXECUTABLE_READY",
                    recovery_complete=True, unresolved_calls=[], imports=[name])), effects={"published": True}))

        for base in saved_import.BASES:
            loc = f"{prefix}/{base:#x}/"
            title = f"{mode} {base:#x}"
            text, access = sample_ir(mode, base)
            contract = w.add(lane, "contract", title, METHOD, parent=outer, seconds=30,
                             argv=[build + "/tests/executable_contract", "--guest-base", hex(base), pe],
                             inputs=dict(image=image, base=hex(base), access=access),
                             want=result(out=text.encode(), effects=dict(qword_reads=text.count(access))))
            sources = [("baseline", text, 42)]
            if mode == "saved":
                sources.append(("mismatch", saved_import.corrupt_reload(text, access), 125))
            for stem, ir, status in sources:
                original = stem + ".ll"
                optimized = stem + ".o2.ll"
                modified = status == 125
                owner = w.add(lane, "modified-ir" if modified else "source-ir", title, SAVED if modified else METHOD,
                              parent=outer, inputs=dict(contract=contract, xor=1 << 32 if modified else 0),
                              files=[w.file(loc + original, ir.encode())])
                opt = w.add(lane, "opt", title, "parent:" + INT + "native_inputs.py", parent=outer, seconds=30,
                            variant=optimized, inputs={"source": owner},
                            argv=["/llvm/bin/opt", "-S", "-passes=verify,default<O2>,verify", root + "/" + original,
                                  "-o", root + "/" + optimized],
                            files=[w.file(loc + optimized, b"; simulated O2\n" + ir.encode())])
                for variant, source in ((original, owner), (optimized, opt)):
                    inner = w.add(lane, "subtest", title, METHOD, parent=outer, variant=variant,
                                  inputs=dict(base=hex(base), variant=variant))
                    path = root + "/" + variant
                    obj = path[:-2] + "o"
                    llc = w.add(lane, "object", title, METHOD, parent=inner, variant=variant, seconds=30,
                                inputs=dict(source=source), argv=["/llvm/bin/llc", "-filetype=obj", path, "-o", obj])
                    # Equal binary bytes across occurrences are intentional. Attribution still matters.
                    product = w.add(lane, "link", title, METHOD, parent=inner, variant=variant, seconds=30,
                                    inputs=dict(object=llc, source=source), files=[
                                        w.file(loc + variant + ".native", fixture_bytes("program", status))],
                                    argv=["/usr/bin/xcrun", "--sdk", "macosx", "clang++", "-arch", "arm64", *flags,
                                          obj, build + "/libforge_startup.a", build + "/libforge_runtime.a", "-o", guest])
                    w.add(lane, "dispatch", f"saved-import {title} {variant} exit {status}", METHOD,
                          parent=inner, variant=variant, argv=[guest], seconds=10,
                          inputs=dict(executable=product, source=source, base=hex(base), mode=mode, stdin="null"),
                          reference=SAVED, want=result(status, err=FAULT if modified else b""),
                          branch="reload-corrupted" if modified else "intact")
                    counts[status] += 1
    calls = len(w.commands[lane]) - start
    check(counts == {42: 60, 125: 4} and calls == 316, lane)
    w.tallies[lane + "/dispatch"] = dict(modes=len(saved_import.POSITIVE), bases=list(map(hex, saved_import.BASES)),
                                         normal=counts[42], faults=counts[125], calls=calls)


def definitions(folder):
    with imports(folder / "parent"):
        library = module(folder / "parent" / PARENT / "controls.py", "saved_controls")
        lost = module(folder / "parent" / PARENT / "follow-up/omissions_followup.py", "lost_controls").suite
    return library, lost


def rejection(mode, reason):
    slot = ("GetLastError+1" if "bad_slot" in mode else "_stricmX" if mode.endswith("missing_binding")
            else "GetLastError" if reason.startswith("saved import lost") or "every incoming path" in reason
            else None)
    return dict(code="LIFT_UNSUPPORTED_CONTROL_FLOW", instruction="site", opcode="CALL64r", bytes="ffd0",
                entry_recovered=True, recovery_complete=False, message=reason, slot=slot)


def refusals(w, folder, lane, method):
    library, _ = definitions(folder)
    rejected = library.refusals()
    build = "/build/" + lane.split("/")[0]
    libraries = []
    root = f"/job/{lane}/work"
    for i, (mode, reason) in enumerate(rejected.items()):
        row = w.add(lane, "subtest", mode, "parent:" + INT + "test_imports.py:575-655", parent=method,
                    inputs=dict(mode=mode, missing_binding="missing_binding" in mode))
        image = assemble(w, folder, lane, row, mode, f"{lane}/refusal/{i:02}", libraries)
        inspect = w.add(lane, "inspect", mode, SAVED, parent=row, seconds=15, inputs=dict(image=image),
                        argv=[build + "/forge", "inspect", root+"/image.exe", "--format", "json"],
                        want=result(out=encode(dict(schema_version=1, inspection=dict(status="completed",
                                    root_module=0), diagnostics=[], modules=[dict(exports=[dict(
                                        rva="0x1000", names=["site"])])]))))
        w.add(lane, "saved-refusal", mode, CONTROL, parent=row, seconds=15,
              argv=[build + "/forge", "lift", root+"/image.exe", "--executable", "--output", root+"/program",
                    "--diagnostics-format", "json"], inputs=dict(mode=mode, image=image, inspect=inspect, call="ffd0"),
              reference=SAVED, want=result(1, err=encode(rejection(mode, reason)), effects=dict(
                  previous="previous output", published=False)))
    check(len(rejected) == 34, "saved refusals")
    w.tallies[lane + "/saved-refusals"] = len(rejected)


def control_rules(library):
    old = {row["case"]: row for row in json.loads(library.FROZEN.read_text())}
    crt = {row["case"]: row for row in json.loads(library.SUCCESSORS.read_text())["successors"]}
    rejected = library.refusals()
    check(len(old) == 31 and len(crt) == 3 and crt.keys() <= old.keys(), "prior ledger")
    for mode in [*library.saved_import.POSITIVE, *rejected]:
        kinds = ["originals", "crt_successors"] if mode in crt else ["originals" if mode in old else "additional"]
        for kind in kinds:
            reason = rejected.get(mode)
            if kind == "originals" and mode in crt:
                reason = "read of undefined incoming RCX" if mode == "missing_binding unresolved" else None
            stage = library.stage_for(mode, reason)
            complete = stage in ("ready", "post-recovery register check")
            code = ("LIFT_UNDEFINED_REGISTER" if complete else library.UNSUPPORTED) if reason else "EXECUTABLE_READY"
            identity = old.get(mode, {}).get("sha256")
            if kind == "crt_successors":
                check(crt[mode]["original"] == identity, mode)
                identity = crt[mode]["successor"]
            yield kind, mode, dict(stage=stage, reason=reason, code=code, complete=complete, previous=bool(reason),
                                   bound=complete or stage == "revalidation", pe=identity,
                                   site=old.get(mode, {}).get("site"), successor_of=library.QUALIFIED.get(mode),
                                   bases=list(map(hex, library.saved_import.BASES)))


def omission_rules(suite):
    for key, (path, old, new) in suite.CHANGES.items():
        text = path.read_text()
        check(text.count(old) == 1 and old != new, key)
        modified = text.replace(old, new).encode()
        yield key, dict(file=str(path.relative_to(suite.ROOT)), modified=sha(modified),
                        failure=suite.FAILURES.get(key), images=suite.IMAGES.get(key))


def controls(w, folder):
    # The research observers are a separate Dev comparison, once at their own pin.
    library, suite = definitions(folder)
    lane = w.lane("comparison", "discovery", role="parent")
    totals = Counter()
    for group, mode, rule in control_rules(library):
        root = w.add(lane, "control", mode, CONTROL, variant=group, inputs=rule,
                     want=logical(dict(bound=rule["bound"], published=rule["complete"], code=rule["code"],
                                       previous_unchanged=rule["previous"], diagnostic=rule["reason"])))
        totals[group] += 1
        for base in rule["bases"]:
            w.add(lane, "rebase", mode, CONTROL, variant=base, parent=root, want=logical(dict(
                exit=int(rule["previous"]), stderr=rule["reason"], lookup_min=None if rule["previous"] else 2)))
            if mode.endswith("missing_binding") and not rule["previous"]:
                for suffix in ("baseline", "o2"):
                    w.add(lane, "original-binding", mode, CONTROL, parent=root, variant=base + "/" + suffix,
                          argv=["/comparison/" + suffix + ".native"], seconds=30, want=result(255))
    check(totals == {"originals": 31, "crt_successors": 3, "additional": 18}, totals)
    w.tallies[lane] = dict(totals)
    lane = w.lane("comparison", "omissions", role="parent")
    for name in ("recovery_contract", "baseline"):
        w.add(lane, "control-observer", name, OMIT, want=logical(dict(exit=0, stdout="", stderr="")))
    for key, rule in omission_rules(suite):
        root = w.add(lane, "omission", key, OMIT, inputs=rule,
                     reference="parent:" + PARENT + "follow-up/omissions_followup.py")
        if rule["images"]:
            modes, reason = rule["images"]
            for mode in [*modes, "saved"]:
                w.add(lane, "omission-image", mode, OMIT, parent=root, want=logical(dict(
                    before="published" if mode == "saved" else reason, mutant="published",
                    binding="kernel32.dll!GetLastError", preserved=mode != "saved")))
        else:
            w.add(lane, "omission-contract", key, OMIT, parent=root, want=logical(dict(
                exit=1, stdout="", stderr=rule["failure"] + "\n")))
    check(len(suite.CHANGES) == 13 == len(suite.FAILURES) + len(suite.IMAGES), "omissions")
    w.tallies[lane] = len(suite.CHANGES)
