"""Source sites for the controlled lift projection. No real PE or CLI use."""
import ast
import struct

import lift_decoder
import lift_tables
from obligations import assigned, fixture_bytes
from origins import DIFF, check, encode


def fragments(*lines):
    """Simulated text for predicates. No executable LLVM module."""
    return ("Q5a simulated IR fragments\n" + "\n".join(lines) + "\n").encode()


DEFINITION = "define internal void @forge_lifted_1000("


def diagnostic(code, message="", *, category="unsupported", stage="lifting", **context):
    return encode(dict(schema_version=1, code=code, message=message or code, context=context,
                       stage=stage, category=category)) + b"\n"


def inspection(**module):
    return encode(dict(schema_version=1, inspection=dict(root_module=0, status="completed"),
                       modules=[module], diagnostics=[])) + b"\n"


def publication(p):
    output = p.directory / "function.ll"
    line = p.node.lineno
    if line in (1120, 1125):
        dest = p.directory / "100%" / "function.ll" if line == 1120 else p.directory / ("."+"x"*254)
        p.env.update(output=dest)
        effects = dict(mode=0o640, only_output=True, name_max=255 if line == 1125 else None)
        p.invoke(1114, ir=fragments(DEFINITION), effects=effects)
        return
    p.env.update(output=output, args=("lift", p.fixtures/"add.exe", "--rva", "0x1000", "--output", output))
    p.invoke(1096 if line == 1084 else 1138, err=b"OUTPUT_ERROR\n", prior=b"old contents",
             effects=dict(temporary_files=[]))
    if line == 1084:
        p.invoke(1101, prior=b"old contents", ir=fragments(DEFINITION),
                 effects=dict(previous_link=b"old contents".hex()))
        p.invoke(1108, err=b"OUTPUT_ERROR\n", variant="directory", prior=b"keep",
                 effects=dict(temporary_files=[], directory_sentinel=b"keep".hex()))


def usage(p):
    root = p.directory
    if p.node.lineno == 356:
        p.env.update(exe=p.fixtures/"arithmetic.exe", output=root/"existing.ll", fifo=root/"pipe")
        p.invoke(361, out=inspection(sections=[dict(name=".text", rva="0x1000", virtual_size=0x200)]))
        for address in ("0x1001", "0x11ff", "0x2000", "0xffffffff"):
            p.env.update(rva=address)
            p.invoke(364, err=b"exact, valid", prior=b"keep me")
        for args in p.table(366):
            p.env.update(args=args)
            p.invoke(368, prior=b"keep me")
        p.invoke(369)
        p.invoke(370, prior=b"keep me", err=b"unsupported")
        p.invoke(373, prior=b"keep me", err=b"input", variant="fifo")
    elif p.node.lineno == 429:
        image = root / "add.exe"
        for target in (image, root/"hard", root/"sym"):
            p.env.update(args=("lift", image, "--rva", "0x1001", "--output", target))
            for site in (438, 439):
                p.invoke(site, err=b"forge: --output must differ\n", prior=fixture_bytes("simulated-lift-input",
                         p.name, image.name, None), effects=dict(same_input=True))
        p.env.update(image=image)
        for args in p.table(443):
            p.env.update(args=args)
            p.invoke(448)
    else:
        good = p.fixtures / "add.exe"
        output = root / "result.ll"
        p.env.update(good=good, corrupt=root/"malformed.exe", missing=root/"missing.exe", output=output,
                     invalid_output=root/"absent/result.ll", unsupported=root/'encoded "name".exe')
        for image, dest, start, (stage, category, code) in p.table(390):
            p.subtest(code=code)
            p.env.update(args=("lift", image, "--rva", start, "--output", dest))
            context = dict(input=str(image), entry_rva=start)
            if image == p.env["unsupported"]:
                context.update(instruction_rva="0x1003", end_rva="0x1007", bytes="ff31", opcode="PUSH")
            if image.name == "i386.exe":
                context["architecture"] = "i386"
            if stage == "publication":
                context["output"] = str(dest)
            p.invoke(400, err=diagnostic(code, stage=stage, category=category, **context))
            for site in (420, 421):
                p.invoke(site, err=code.encode()+b"\n")
        p.top()
        p.invoke(424, ir=fragments(DEFINITION))


def relocation(p):
    if p.node.lineno == 1144:
        p.env.update(exe=p.directory/"relocated.exe")
        p.invoke(1152, err=b"base relocation at 0x1000")
    elif p.node.lineno == 1155:
        p.env.update(program=p.directory/"relocated.exe", entry=0x1004, output=p.directory/"function.ll")
        for fields, witness in p.table(1168):
            p.subtest(fields=tuple(fields))
            p.env.update(witness=witness)
            msg = diagnostic("ENTRY_RELOCATION_OVERLAP", f"base relocation at {witness:#x}") if witness else b""
            p.invoke(1183, variant=fields, err=msg)
    else:
        p.env.update(program=p.directory/"relocated-callee.exe", caller=0x1100)
        for opcode in p.table(1203):
            p.subtest(opcode=opcode)
            transfer = bytes([opcode]) + struct.pack("<i", 0x1000-0x1100-5)
            p.invoke(1208, variant=opcode, err=diagnostic("LIFT_UNSUPPORTED_CONTROL_FLOW", "base relocation at 0x10fe",
                     instruction_rva="0x1100", branch_target=0x1000, bytes=transfer.hex()))
        p.top()
        p.invoke(1228, variant="loader", err=diagnostic("LIFT_UNSUPPORTED_CONTROL_FLOW", "loader-written",
                 instruction_rva="0x1100", branch_target=0x1000))


def simple(p):
    line = p.node.lineno
    if line == 339:
        p.env.update(output=p.directory/"state.ll")
        module = fragments('target triple = "arm64-apple-macosx11.0.0"', DEFINITION + "ptr %state) {",
                           *(["load i64, ptr %state, align 4", "store i64 0, ptr %state, align 4"] * 7), "}")
        p.invoke(341, ir=module, effects=dict(loads=7, stores=7, alignment=4, target="arm64-apple-macosx11.0.0"))
    elif line == 453:
        p.env.update(image=p.directory/"changed.exe", output=p.directory/"existing.ll")
        for code, reason in p.table(459):
            p.subtest(code=code)
            p.invoke(487, variant=code, err=("LIFT_ERROR: 0x1000 "+reason).encode(), prior=b"sentinel",
                     effects=dict(temporary_files=[]))
    elif line == 295:
        p.env.update(args=("lift", p.directory/"callback.exe", "--rva", "0x1000",
                           "--signature", "i64(i64,i64)", "--output", p.directory/"callback.ll"))
        p.invoke(308, ir=fragments("call void @forge_guest_1100"))
        edits = assigned(p.node.body, "edits")
        details = [(row.elts[0].value, row.elts[-1].value) for row in edits.elts]
        details.extend([("writable cells", "stable read-only pointer"), ("missing DIR64 at 2000", "exact DIR64"),
                        ("missing DIR64 at 2008", "exact DIR64"),
                        ("overlapping fixups", "overlapping base relocations")])
        for variant, reason in details:
            p.subtest(name=variant)
            p.invoke(337, variant=variant, err=reason.encode())
    elif line == 1067:
        p.env.update(image=p.fixtures/"arithmetic.exe", changed=p.directory/"join.exe", rva=0x1700)
        p.invoke(1069, out=inspection(exports=[dict(names=["immediates"], rva="0x1700")]))
        for signature in p.table(1078):
            p.env.update(signature=signature)
            p.invoke(1079, err=b"0x1706: LAHF [9f] undefined condition flags: AF")
    elif line == 1026:
        p.env.update(image=p.directory/"import.exe", entry=0x1000)
        p.invoke(1038, err=diagnostic("LIFT_UNSUPPORTED_CONTROL_FLOW", opcode="CALL64m", bytes="ff15fa0f0000"))
    else:
        check(line == 1044, (line, p.name))
        p.env.update(image=p.fixtures/"import-call.exe", entry=0x1000)
        p.invoke(1058, err=diagnostic("LIFT_UNSUPPORTED_CONTROL_FLOW", opcode="CALL64pcrel32", branch_target=0x1100,
                 import_dll="Physics.DLL", import_symbol="Named", iat_slot_rva="0x2000"))


def general(p):
    line = p.node.lineno
    if line in (1084, 1120, 1125, 1130):
        publication(p)
    elif line in (356, 376, 429):
        usage(p)
    elif line in (1144, 1155, 1190):
        relocation(p)
    elif line == 494:
        cyclic(p)
    elif line == 699:
        targets(p)
    elif line == 860:
        leaves(p)
    else:
        simple(p)


def helpers(p):
    ranges = [n for n in ast.walk(p.node) if isinstance(n, ast.With)]
    for action, site, args, opts in lift_tables.commands(p.node):
        if action == "self.subTest":
            p.subtest(**opts)
        else:
            if not any(n.lineno <= site <= n.end_lineno for n in ranges):
                p.top()
            yield action, site, args, opts


def cyclic(p):
    image = p.directory / "graph.exe"
    p.env.update(args=("lift", image, "--rva", "0x1000", "--signature", "i64(i64,i64)",
                       "--diagnostics-format", "json", "--output", p.directory/"graph.ll"))
    for action, site, args, opts in helpers(p):
        check(action == "lift", site)
        code, failure, reason = (args+[None, None])[:3]
        p.env.update(failure=failure)
        raw = bytes.fromhex(code)
        context = dict(signature="i64(i64,i64)", entry_rva="0x1000", input=str(image),
                       block_rva="0x1000", instruction_rva="0x1000")
        fields = opts.get("fields", {})
        if site in (605, 681):
            if fields["opcode"]:
                context["opcode"] = fields["opcode"]
            context.update(bytes=fields["encoded"], block_rva=hex(0x1000+fields.get("block", 0)),
                           instruction_rva=hex(0x1000+fields.get("instruction", 0)))
        if site == 643:
            context.update(instruction_rva="0x1002", opcode="NOOPW" if fields["spelling"].startswith("66") else "NOOPL",
                           bytes=bytes.fromhex(fields["code"]).hex())
        if site == 693:
            context.update(instruction_rva=hex(0x1000+fields["origin"]), branch_target=0x1000+fields["target"])
        if site in (608, 651):
            context.update(instruction_rva="0x1002", branch_target=0x1005)
        if site in (696, 697):
            context.update(bytes="0f" if site == 696 else "ffe0", instruction_rva="0x1003" if site == 696 else "0x1000")
        if failure:
            error = diagnostic(failure, reason, category=opts.get("category", "unsupported"), **context)
            p.invoke(512, variant=dict(site=site, body=raw.hex()), err=error, prior=b"previous IR")
        else:
            # The flag-preserving NOP and its padding reference must produce
            # exactly the same bytes, even though the input spellings differ.
            body = ("padded", len(raw)) if site in (640, 641) else ("ordinary", raw.hex())
            p.invoke(512, variant=dict(site=site, body=raw.hex()), ir=fixture_bytes("simulated graph", body))


def leaves(p):
    p.env.update(caller=0x1000, start=0x4000, image=p.directory/"candidate.exe", ir=p.directory/"candidate.ll")
    p.invoke(862, out=inspection(image_base_va=hex(lift_decoder.BASE),
             exports=[dict(names=["call_leaves"], rva="0x1000")],
             sections=[dict(name=".probe", rva="0x4000", virtual_size=0x11000, raw_size=0x11000)],
             relocations=[dict(entries=[dict(type=10, rva="0x4100")])]))
    analysis = encode(dict(schema_version=1, diagnostics=[], functions=[dict(start_rva="0x1000")]))
    p.invoke(869, out=analysis)
    last = None
    for action, site, args, opts in helpers(p):
        if action == "self.invoke":
            if site == 951:
                p.invoke(site, variant=last, out=encode(dict(diagnostics=[dict(code="PARTIAL_RUNTIME_FUNCTION")])))
            elif site == 981:
                p.invoke(site, variant=last, out=analysis)
            else:
                check(site == 982, site)
                p.invoke(site, variant=last, err=diagnostic("ENTRY_INVALID_START"))
            continue
        reason = args[2] if len(args) > 2 else ""
        code = args[3] if len(args) > 3 else "LIFT_UNSUPPORTED_CONTROL_FLOW"
        fields = opts.pop("fields", {})
        last = dict(targets=args[0], fragments=args[1], options=opts)
        p.env.update(reason=reason)
        failure = b""
        if reason:
            context = leaf_context(site, args, fields)
            invalid = code in ("LIFT_INVALID_CALL_TARGET", "LIFT_INVALID_ENCODING")
            category = "invalid_input" if invalid else "unsupported"
            failure = diagnostic(code, reason, category=category, **context)
        ir = fragments("define internal void @forge_guest_4000(") if site in (978, 980) else None
        p.invoke(891, variant=last, prior=b"previous IR", err=failure, ir=ir)


def leaf_context(site, args, fields):
    leaf = args[0][0]
    context = dict(instruction_rva="0x1006", branch_target=leaf)
    if site in (918, 971, 985, 1011, 1017) or site == 908 and args[1][0][1]["hex"] == "ebfd":
        context = dict(function_rva=hex(leaf), instruction_rva=hex(leaf+8 if site == 985 else leaf),
                       caller_rva="0x1000", call_site_rva="0x1006")
        if site == 908:
            context["branch_target"] = leaf-1
        if site == 971:
            context.update(bytes=fields["claimed"], file_offset=0x600+leaf-0x4000)
        if site == 1011:
            context["bytes"] = "f0"
        if site == 1017:
            context.update(opcode=fields["opcode"], bytes=bytes.fromhex(fields["code"]).hex())
    if site in (993, 1008):
        context["branch_target"] = 0x4001
    return context


def targets(p):
    # The reviewed labels constrain caller + 1, helper, peer and the
    # exception directory. Require their agreement at every nested use.
    caller, helper, peer = 0x102a, 0x1000, 0x1018
    image, output = p.directory/"calls.exe", p.directory/"calls.ll"
    p.env.update(caller=caller, image=image, output=output,
                 args=("lift", image, "--rva", hex(caller), "--signature", "i64(i64,i64)", "--output", output))
    invalid, unsupported = "LIFT_INVALID_CALL_TARGET", "LIFT_UNSUPPORTED_CONTROL_FLOW"

    def reject(site, code=unsupported, message="", **inputs):
        p.invoke(717, prior=b"previous IR", variant=dict(site=site, **inputs), err=diagnostic(code, message, **inputs))

    for line in (732, 734):
        p.invoke(line, variant="recursive", ir=fragments(f"rva_{caller:x}:", f"rva_{helper:x}:"))
    for target, code in ((caller+1, invalid), (helper+1, unsupported), (-100, invalid), (0x70000000, invalid)):
        p.subtest(target=target)
        reason = f"enters decoded instruction at {caller:#x}" if target == caller+1 else ""
        reject(746, code, reason, branch_target=target, block_rva=hex(caller), instruction_rva=hex(caller),
               opcode="CALL64pcrel32", bytes="e8"+struct.pack("<i", target-caller-5).hex())
    for leaf, source in ((helper, peer), (peer, helper)):
        for delta, code in ((1, invalid), (3, unsupported)):
            p.subtest(leaf=leaf, delta=delta)
            reject(767, code, function_rva=hex(source), block_rva=hex(source), instruction_rva=hex(source),
                   branch_target=leaf+delta, bytes="e8"+struct.pack("<i", leaf+delta-source-5).hex(),
                   file_offset=512+source-0x1000)
    p.top()
    p.invoke(782, variant="tail", ir=fragments(f"musttail call void @forge_guest_{helper:x}("))
    for body, reason in (("c3", "undefined RAX"), ("74 00 89 c8 c3", "flags"),
                         ("4c 89 c0 c3", "undefined incoming R8")):
        p.subtest(target_body=body)
        reject(789, message=reason, target_body=body)
    for target in (helper+1, helper+3, 0x3000):
        p.subtest(tail_target=target)
        reject(797, message="outside executable" if target == 0x3000 else "interior", branch_target=target,
               instruction_rva=hex(caller), bytes="e9"+struct.pack("<i", target-caller-5).hex())
    p.top()
    for kind in ("jump", "call"):
        reject(806, message="recursive cross-function tail transfer", opcode="JMP_4", transfer=kind)
    for reason in ("unambiguous", "unwind-backed"):
        reject(817, message=reason, branch_target=helper, scenario=reason, instruction_rva=hex(caller))
    reject(822, opcode="CALL64r")
    reject(831, opcode="CALL64pcrel32", branch_target=caller+5)
    reject(838, invalid, branch_target=helper)
    reject(845, branch_target=helper)
    reject(852, "LIFT_UNSUPPORTED_INSTRUCTION", entry_rva=hex(caller), function_rva=hex(helper), bytes="f7f1",
           instruction_rva=hex(helper), block_rva=hex(helper), file_offset=512, end_rva=hex(caller+24))


def exports(writable):
    # Only target addresses are constrained by the independent inventory.
    addresses = {"wc_root": 0x5000, "wc_callee": 0x5006, "wc_lea_target": 0x500c, "wc_cell_target": 0x5012,
                 "wc_tail": 0x5018, "wc_leaf": 0x5020, "write_data": 0x1000}
    for i, (root, _, _, _) in enumerate(writable.values(), 1):
        addresses.setdefault(root, 0x1000+0x20*i)
    return addresses


def pair(p, lines, name, root, target, code, *, mechanism=None, kind="recorded"):
    owner = "parent:" + DIFF + "differential.py"
    image = p.directory / ("specialized.exe" if mechanism else "writable-code.exe")
    selected = 0x1000 if mechanism else p.exports[root]
    path = mechanism or name
    if kind == "inferred":
        kind = "inferred_leaf"
    raw, listing, transfer, proof = lift_decoder.window(path, selected, target)
    end = selected + (len(raw) if raw else 6)

    def function(start, stop):
        return dict(start_rva=hex(start), end_rva=hex(stop), liftable=True, status="valid")

    functions = [function(selected, end)]
    exports = [dict(names=[root], rva=hex(selected))]
    if target is not None:
        if mechanism:
            symbol = {"recorded": "recorded", "inferred_leaf": "inferred", "import_thunk": "import"}[kind]
            label = symbol + "_target"
        else:
            label = p.writable[name][1]
        exports.append(dict(names=[label], rva=hex(target)))
        if kind == "recorded":
            functions.append(function(target, target+6))
    analysis = encode(dict(schema_version=1, functions=functions))
    for writable, (analyze, launch) in enumerate(lines):
        shape = dict(source=name, root=root, writable=bool(writable), target=target, kind=kind)
        sections = lift_decoder.sections(writable)
        data = lift_decoder.snapshot(sections, selected, raw, target, kind, path)
        report = inspection(image_kind="exe", machine="AMD64", sections=sections, relocations=[],
                            image_base_va=hex(lift_decoder.BASE), exports=exports)
        inspect_id = p.emit(analyze, ["inspect", image, "--format", "json"], out=report, data=data,
                            outputs=[("inspect.json", report)], variant=shape, owner=owner+":241-246", timeout=180)
        analysis_id = p.emit(analyze, ["analyze", image, "--functions", "--format", "json"], out=analysis, data=data,
                             outputs=[("analysis.json", analysis)], variant=shape, owner=owner+":241-246", timeout=180)
        extra = ["--checked-memory"] if mechanism else []
        category = "invalid_input" if code == "LIFT_INVALID_CALL_TARGET" else "unsupported"
        failure = diagnostic(code, stage="lifting" if target is not None else "entry", category=category,
                             input=str(image), entry_rva=hex(selected), signature="i64(i64,i64)", **transfer)
        output = p.directory / "generated/lifted.ll"
        rid = p.emit(launch, ["lift", image, "--rva", hex(selected), "--signature", "i64(i64,i64)",
                     "--output", output, "--diagnostics-format", "json", *extra], writable,
                     err=failure if writable else b"", variant=shape, owner=owner+":249-279", timeout=180,
                     data=data, outputs=[("lifting.log", failure if writable else b"")],
                     reports=[inspect_id, analysis_id],
                     effects=dict(unlinked_after_use=not writable))
    if target is not None:
        decoder = lift_decoder.Decoder(p, rid, image, selected, end, listing, proof, target, kind)
        decoder.decode("lift")
        decoder.validate()
        return decoder


def permissions(p):
    line = p.node.lineno
    p.env.update(output=p.directory/"lifted.ll", image=p.directory/"writable-code.exe")
    if line == 1301:
        return
    if line == 1409:
        for mechanism, kind in p.table(1416):
            p.subtest(mechanism=mechanism, kind=kind)
            source = mechanism+"-"+kind if mechanism == "forward" else mechanism
            code = "LIFT_INVALID_CALL_TARGET" if mechanism == "forward" else "LIFT_UNSUPPORTED_CONTROL_FLOW"
            pair(p, [(1424, 1429), (1436, 1439)], "executable-stable-"+source+".exe",
                 mechanism+"_root", 0x5000, code, mechanism=mechanism, kind=kind)
        return
    if line in (1312, 1321, 1362):
        for path, (root, target, code, message) in p.writable.items():
            if line == 1362:
                resolved = p.exports[target] if target else None
                p.top()
                decoder = pair(p, [(1372, 1373), (1377, 1379)], path, root, resolved, code,
                               kind="inferred_leaf" if path == "inferred_leaf" else "recorded")
                if resolved:
                    for change in (dict(branch_target=resolved+1), dict(branch_target=None),
                                   dict(function_rva=hex(resolved))):
                        p.subtest(changed=change, path=path)
                        decoder.validate(change)
                    p.top()
                    decoder.validate(dict(permissions="r-x"))
                # The enclosing label completes after its mutations.
                p.subtest(path=path)
            else:
                p.subtest(path=path)
                failed = line == 1321
                p.env.update(root=root, code=int(failed))
                context = dict(branch_target=p.exports[target]) if target else dict(entry_rva=hex(p.exports[root]))
                ir = fragments(DEFINITION, f"@forge_guest_{p.exports[target]:x}") if target else fragments(DEFINITION)
                p.invoke(1297, prior=b"previous IR", variant=".wcode" if failed else "immutable", ir=ir,
                         err=diagnostic(code, message, **context) if failed else b"")
        return
    if line == 1350:
        p.env.update(root="wc_root", image=p.directory/"relocated.exe", code=1)
        p.invoke(1297, prior=b"previous IR", variant="relocated", err=diagnostic("ENTRY_RELOCATION_OVERLAP"))
    else:
        check(line in (1339, 1344), line)
        rejected = line == 1344
        p.env.update(root="write_data", code=int(rejected))
        detail = diagnostic("ENTRY_WRITABLE_CODE", "writable executable section .text") if rejected else b""
        p.invoke(1297, prior=b"previous IR", variant=".text" if rejected else ".wcode", err=detail,
                 ir=fragments(DEFINITION))
