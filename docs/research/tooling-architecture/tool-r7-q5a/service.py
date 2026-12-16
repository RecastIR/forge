"""Service ABI occurrence projection using the original Stage 1 authority."""
import ast
import signal

from obligations import fixture_bytes, logical, result
from origins import CRT, INT, check, encode, imports, sha

ABI = "parent:" + INT + "test_service_abi.py"
LEGACY = "parent:" + INT + "stricmp_comparison.py"


def legacy_rows(folder):
    with imports(folder / "parent"):
        import stricmp_comparison as owner
        groups, corpus = owner.reference()
        raw = bytearray()
        records = []
        for i, group in enumerate(groups):
            name = group["group"]
            if name == "english-1252":
                continue
            raw.extend(owner.GROUP.pack(i))
            offsets = []
            for row in group["rows"]:
                start = len(raw)
                raw.extend(owner.INDEX.pack(row["index"]))
                raw.extend(owner.state(row["before"]))
                if name in owner.FAULTS:
                    outcome = (9, -987, owner.FAULTS[name], 1, 2)
                    after = row["before"]
                else:
                    after = row["after"]
                    outcome = (0, after["result"], 31, 32, 33)
                raw.extend(owner.OUTCOME.pack(*outcome))
                raw.extend(owner.state(after))
                offsets.append([row["case"], row["index"], start, len(raw)])
            records.append((name, name in owner.FAULTS, offsets))
        counts = owner.compare(groups, bytes(raw))
        report = dict(schema="forge.stricmp.native.v1", run=owner.verify.RUN, attempt=1, artifact=16679198058,
                      archive=owner.verify.ARCHIVE, producer=owner.verify.PROBE, corpus=sha(corpus.header().encode()),
                      verifier=owner.digest(owner.STAGE / "verify.py"), comparison=owner.digest(owner.__file__),
                      driver=owner.digest(owner.DRIVER), observations=sha(raw), groups=counts,
                      exact_returns=sum(counts.values()) - len(owner.FAULTS), checked_faults=len(owner.FAULTS))
    return bytes(raw), records, report


def legacy(w, folder, lane, method):
    raw, records, report = legacy_rows(folder)
    binary = fixture_bytes("stricmp", w.subject, lane)
    runtime = fixture_bytes("runtime", w.subject, lane)
    report.update(binary=sha(binary), runtime=sha(runtime))
    request = w.rows[lane + "#0"]["request"]
    runtime_path, *linker = request["argv"][10:]
    work = "/job/" + lane + "/work"
    with imports(folder / "parent"):
        import stricmp_comparison as owner
        groups, corpus = owner.reference()
        header = corpus.header().encode()
        first = owner.GROUP.size + owner.INDEX.size + owner.STATE.size
        after = first + owner.OUTCOME.size
        damaged = [first+4, after, after+4, after+8, after+owner.STATE.size-1]
    build = w.add(lane, "stricmp-build", "stricmp", LEGACY, parent=method, seconds=30,
                  argv=[*linker, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-I", "/source/runtime/include",
                        "-I", work, "/source/tests/fixtures/stricmp-observer.cpp", runtime_path, "-o", work+"/stricmp"],
                  files=[w.file(lane + "/corpus.h", header), w.file(lane + "/stricmp", binary),
                         w.file(lane + "/runtime", runtime)])
    root = w.add(lane, "stricmp", "_stricmp", LEGACY, parent=method, reference="parent:" + CRT + "stage1/windows.zip",
                 argv=[work + "/stricmp"], seconds=45, inputs=dict(executable=build),
                 files=[w.file(lane + "/observations.bin", raw, comparator="Stage 1")],
                 want=result(out=raw, effects=report))
    for name, fault, offsets in records:
        group = w.add(lane, "service-group", name, LEGACY, parent=root,
                      want=logical(dict(count=len(offsets), checked_fault=fault)), reviewed=True)
        for case, index, start, end in offsets:
            w.add(lane, "service-row", case, LEGACY, parent=group, inputs=dict(index=index, start=start, end=end),
                  want=logical(dict(sha256=sha(raw[start:end]), fault=fault)), reviewed=True)
    w.add(lane, "stricmp-cleanup", "workspace", ABI, parent=method, want=logical(dict(removed=True)))
    for i, label in enumerate(("signed-result", "errno", "last-error", "input-first", "input-last", "short", "extra")):
        parent = method
        if i < 5:
            offset = damaged[i]
            parent = w.add(lane, "subtest", label, ABI, parent=method, inputs=dict(offset=offset))
            changed = raw[:offset] + bytes([raw[offset] ^ 1]) + raw[offset+1:]
        else:
            changed = raw[:-1] if label == "short" else raw+b"X"
        # The owner comparison must itself reject all seven corruptions.
        try:
            owner.compare(groups, changed)
        except ValueError as error:
            w.add(lane, "service-control", label, ABI, parent=parent, inputs=dict(sha256=sha(changed)),
                  want=logical(dict(raised="ValueError", message=str(error))))
        else:
            raise ValueError(label)
    w.tallies[lane + "/stricmp"] = {k: report[k] for k in ("groups", "exact_returns", "checked_faults")}


def cases(node):
    # Literal entry tables and the two arithmetic reference projections.
    if node.name == "test_registers_and_returns":
        answers = (-7 * 2**32 + 0xfffffffe, 0x6000000000000000 - 4 + 21, 0xfffffff9, -81985529216486896)
        for pair, answer in zip(node.body[0].iter.elts, answers, strict=True):
            yield ast.literal_eval(pair.elts[0]), [(0, 0, f"{answer}\n".encode())], False
    elif node.name == "test_stack":
        total = 23 + 3*29 - 5 + 7*13 - 11*17 + 13*0x7000000000000013
        yield "six", [(23, 29, f"S{(total+2**63)%2**64-2**63}\n".encode()), (0, 29, None)], False
        yield "bad_stack", [(1, 2, None)], False
    else:
        for row in node.body:
            loop = isinstance(row, ast.For)
            call = row.body[0].value if loop else row.value
            check(ast.unparse(call.func) == "self.execute", node.name)
            names = ast.literal_eval(row.iter) if loop else [ast.literal_eval(call.args[0])]
            for name in names:
                yield name, ast.literal_eval(call.args[1]), ast.literal_eval(call.args[2])


def setup(w, lane, rows):
    _, _, _, forge, pe, *_ = w.rows[lane + "#0"]["request"]["argv"]
    names = []
    for _, node, _ in rows:
        if node.name == "test_rejections":
            names.extend(entry for entry, _, _ in ast.literal_eval(node.body[0].iter))
        elif node.name != "test_legacy_stricmp":
            names.extend(entry for entry, _, _ in cases(node))
    exports = {name: hex(0x1000 + 16*i) for i, name in enumerate(sorted(set(names)))}
    w.add(lane, "abi-inspect", "exports", ABI, argv=[forge, "inspect", pe, "--format", "json"], seconds=30,
          want=result(out=encode(dict(modules=[dict(image_base_va="0x140000000",
                      exports=[dict(names=[key], rva=value) for key, value in exports.items()])]))))
    return exports


def service(w, folder, lane, method, node, exports):
    forge, pe, opt, llc, lift, driver, adapters, runtime, *linker = w.rows[lane+"#0"]["request"]["argv"][3:]
    root = "/job/" + lane + "/work/"

    def command(name, checked):
        return [lift, "--emit-abi-checked" if checked else "--emit-abi", pe, exports[name], "0x140000000"]

    if node.name == "test_legacy_stricmp":
        legacy(w, folder, lane, method)
    elif node.name == "test_rejections":
        for name, checked, reason in ast.literal_eval(node.body[0].iter):
            sub = w.add(lane, "subtest", name, ABI, parent=method, inputs=dict(entry=name))
            w.add(lane, "abi-refusal", name, ABI, parent=sub, argv=command(name, checked), seconds=10,
                  want=result(1, err=reason))
        w.add(lane, "abi-refusal", "six", ABI, parent=method, seconds=10,
              argv=[forge, "lift", pe, "--rva", exports["six"], "--runtime", "--signature", "i64(i64,i64)",
                    "--output", root+"lifted.ll"], want=result(1, err=b"unsupported import ForgeAbi.dll!Six"))
    else:
        for name, pairs, checked in cases(node):
            work = root+name+"/"
            prefix = lane+"/abi/"+name+"/"
            data = fixture_bytes("IR", name, checked)
            ir = w.add(lane, "abi-emit", name, ABI, parent=method, argv=command(name, checked), seconds=30,
                       files=[w.file(prefix+"module.ll", data)], want=result(out=data))
            other = w.add(lane, "opt", name, ABI, parent=ir, seconds=30,
                          argv=[opt, "-S", "-passes=verify,default<O2>,verify", work+"module.ll",
                                "-o", work+"module.o2.ll"], files=[w.file(prefix+"module.o2.ll", b"O2 "+data)])
            for variant, source in (("module", ir), ("module.o2", other)):
                path = work+variant
                obj = w.add(lane, "object", name, ABI, parent=ir, variant=variant, seconds=30,
                            inputs=dict(source=source), argv=[llc, "-filetype=obj", path+".ll", "-o", path+".o"])
                link = w.add(lane, "link", name, ABI, parent=ir, variant=variant, seconds=30, inputs=dict(object=obj),
                             argv=[*linker, driver, adapters, path+".o", runtime, "-o", path+".exe"],
                             files=[w.file(prefix+variant+".exe", fixture_bytes("ABI", name, variant))])
                for a, b, output in pairs:
                    sub = w.add(lane, "subtest", name, ABI, parent=method, variant=variant,
                                inputs=dict(entry=name, args=[a, b], ir=variant+".ll"))
                    w.add(lane, "abi-execute", name, ABI, parent=sub, variant=variant,
                          argv=[path+".exe", a, b], seconds=10, inputs=dict(executable=link, checked=checked),
                          want=result(-int(signal.SIGTRAP), outcome="signal") if output is None else result(out=output))
            w.add(lane, "abi-cleanup", name, ABI, parent=ir, want=logical(dict(removed=True)))
