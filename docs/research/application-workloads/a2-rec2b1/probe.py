"""Disposable static trace. Usage: probe.py BASE_DEV CANDIDATE_DEV PRIVATE_PE_ROOT"""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import runpy
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tests/integration"))
import saved_import

prior = runpy.run_path(str(HERE.parent / "a2-rec2b/verify.py"))
require = prior["require"]


def change(text, old, new):
    require(text.count(old) == 1, old)
    return text.replace(old, new)


def event(expr):
    return 'llvm::outs() << ' + expr + ' << "\\n";\n'


def instrument(name, text, current):
    text = '#include "llvm/Support/raw_ostream.h"\n' + text
    if name == "cfg":
        stmt = "auto targets = tables->targets(jump, proof, {begin, end});"
        text = change(text, stmt, stmt + '\n' + event(
            '"table " << jump.rva << " " << proof.tableRva << " " << proof.count')
            + 'for (auto dest : targets) ' + event('"dest " << jump.rva << " " << dest'))
        return change(text, "return partition();", event('"validated " << begin') + "return partition();")

    if name == "recovery":
        stmt = "caller.resolutions.emplace(step.rva, imported);"
        text = change(text, stmt, stmt + '\n' + event(
            '"bound " << step.rva << " " << imported.slot << " " << imported.binding.dll'
            ' << " " << imported.binding.name << " " << unsigned(imported.binding.returningEffects)'))
        stmt = "publishImport(caller, block, step, service, initializers);"
        return change(text, stmt, stmt + '\n' + event('"published " << step.rva << " " << service.slot'))

    visit = 'const auto visitPredecessor = [&](const Step &s) {'
    text = change(text, visit, 'size_t directEdges = 0;\n' + visit + '\n++directEdges;\n')
    recheck = 'call.registerImport' if current else 'call.registerImportSlot'
    direct = event('"direct " << call.rva << " " << bool(' + recheck + ') << " " << visited.size()'
                   ' << " " << directEdges << " " << sizeof(Step) << " " << slot.value_or(0)')
    fail = '!visitPredecessors(decoded, branchPredecessors, rva, false, visitPredecessor)) {'
    text = change(text, fail, fail + '\n' + direct)
    if not current:
        return change(text, 'return slot;', direct + 'return slot;')
    text = change(text, 'if (slot) {', direct + 'if (slot) {')
    # Fixed, node payload, heap capacity outside inline buffers and grounding scratch.
    # Storage counters live outside the sampled object. No change to its size.
    text = change(text, 'class SavedImportWalk {', 'size_t scratch = 0;\nclass SavedImportWalk {')
    end = 'return count == states.size();'
    text = change(text, end, 'scratch = sizeof(work) + (work.capacity() > 16 ? '
                  'work.capacity() * sizeof(void *) : 0);\n' + end)
    public = 'static constexpr size_t maxStates = 256;'
    report = """
          public:
            void report(const ImportProof &result) const {
                size_t payload = sizeof(*this) + states.size() * sizeof(Nodes::value_type);
                if (pending.capacity() > 16) payload += pending.capacity() * sizeof(void *);
                for (const auto &pair : states) {
                    const auto capacity = pair.second.dependents.capacity();
                    if (capacity > 1) payload += capacity * sizeof(void *);
                }
    """ + event('"proof " << call.rva << " " << bool(call.registerImport) << " "'
                ' << states.size() << " " << edges << " " << payload << " " << scratch << " "'
                ' << (result.target ? result.target->slot : 0) << " " << call.frameDepth.value_or(0)'
                ' << " " << frameOffset.value_or(0) << " " << (result.failure ? result.failure : "ok")')
    text = change(text, public, report + '}\n private:\n' + public)
    text = change(text, 'return walk.run(decoded, branchPredecessors);',
                  'scratch = 0;\nauto result = walk.run(decoded, branchPredecessors);\n'
                  'walk.report(result);\nreturn result;')
    for anchor, kind in [('need.point = s.rva;', 'edge'), ('frameOffset = offset;', 'reload'),
                         ('const auto &source = s.inst.getOperand(s.inst.getNumOperands() - 1);', 'store'),
                         ('node.grounded = true;', 'producer'),
                         ('const auto displacement = need.offset + *s.frameDepth;', 'service')]:
        extra = {'edge': ' << " " << need.point << " " << unsigned(need.phase)',
                 'service': ' << " " << binding->name << " " << unsigned(binding->returningEffects)'}
        text = change(text, anchor, event(f'"{kind} " << call.rva << " " << s.rva' + extra.get(kind, '')) + anchor)
    return text


def observer(build, output, current):
    directory = build / "tests"
    flags = build / "compiler/CMakeFiles/forge_core.dir/flags.make"
    args = dict(line.split(" = ", 1) for line in flags.read_text().splitlines() if " = " in line)
    compile_args = [arg for k in ("CXX_DEFINES", "CXX_INCLUDES", "CXX_FLAGS") for arg in shlex.split(args[k])]
    link = shlex.split((directory / "CMakeFiles/executable_contract.dir/link.txt").read_text())
    obj = "CMakeFiles/executable_contract.dir/unit/executable.cpp.o"
    require(link.count(obj) == 1 and link.count("../libforge_core.a") == 1, "link recipe")
    cache = (build / "CMakeCache.txt").read_text().splitlines()
    home, = [Path(line.split("=", 1)[1]) for line in cache if line.startswith("CMAKE_HOME_DIRECTORY:INTERNAL=")]
    objects = []
    for name in ("guarded_call", "cfg", "recovery", "trace"):
        source = HERE.parent / "a2-rec1/trace.cpp"
        if name != "trace":
            original = home / f"compiler/src/lift/{name}.cpp"
            source = output.with_suffix(f".{name}.cpp")
            source.write_text(instrument(name, original.read_text(), current))
        objects.append(output.with_suffix(f".{name}.o"))
        subprocess.run([link[0], *compile_args, "-c", source, "-o", objects[-1]], cwd=directory,
                       check=True, timeout=120)
    link[link.index("-o") + 1] = output
    link[link.index(obj):link.index(obj)+1] = objects
    subprocess.run(link, cwd=directory, check=True, timeout=120)


def decode(trace):
    saved, direct, tables, validated = [], [], [], []
    bound, published = {}, {}
    pending = defaultdict(list)
    sizes = set()
    for line in trace.splitlines():
        kind, rva, *args = line.split()
        site = hex(int(rva))
        if kind == "direct":
            again, positions, edges, size, slot = map(int, args)
            sizes.add(size)
            direct.append((site, again, positions, edges, slot))
        elif kind == "bound":
            slot, dll, name, effect = args
            bound[site] = [hex(int(slot)), dll, name, int(effect)]
        elif kind == "published":
            published[site] = hex(int(args[0]))
        elif kind == "table":
            tables.append(dict(jump=site, table=hex(int(args[0])), count=int(args[1])))
        elif kind == "dest":
            pending[site].append(int(args[0]))
            if len(pending[site]) == tables[-1]["count"]:
                tables[-1]["distinct"] = len(set(pending.pop(site)))
        elif kind == "validated":
            validated.append(site)
        elif kind == "proof":
            again, states, edges, payload, scratch, slot, depth, offset = map(int, args[:8])
            steps = pending.pop(site, [])
            graph = [row for row in steps if row[0] == "edge"]
            require(len(graph) == edges <= 256 and states <= 256, line)
            row = dict(site=site, recheck=bool(again), states=states, edges=edges,
                       payload_bytes=payload, grounding_bytes=scratch, verdict=" ".join(args[8:]),
                       slot=hex(slot) if slot else None, depth=depth, entry_offset=offset)
            for label in ("producer", "store", "reload", "service"):
                row[label] = [hex(int(v[1])) for v in steps if v[0] == label]
            if len(graph) < 25:
                row["predecessors"] = [hex(int(v[1])) for v in graph]
            incoming = defaultdict(list)
            for _, source, point, phase in graph:
                incoming[hex(int(point)), phase].append(hex(int(source)))
            row["joins"] = [[pc, phase, sources] for (pc, phase), sources in incoming.items()
                            if len(sources) > 1]
            saved.append(row)
        else:
            require(kind in ("edge", "service", "producer", "store", "reload"), line)
            pending[site].append([kind, *args])
    require(not pending and len(sizes) == 1, pending)
    stats = dict(walks=len(direct), rechecks=sum(d[1] for d in direct), positions=sum(d[2] for d in direct),
                 edges=sum(d[3] for d in direct), peak_positions=max(d[2] for d in direct),
                 over_limit=sum(d[2] > 256 for d in direct))
    return dict(trace_sha256=sha256(trace.encode()).hexdigest(), step_bytes=sizes.pop(), direct=stats,
                saved=saved, tables=tables, validated_guards=validated), direct, bound, published


def inspect(build, tool, pe, name, current):
    samples = []
    for base in saved_import.BASES:
        check = subprocess.run([build / "tests/executable_contract", "--guest-base", hex(base), pe],
                               capture_output=True, timeout=60, text=True)
        probe = subprocess.run([tool, pe, hex(base)], capture_output=True, timeout=60, text=True)
        require(probe.returncode == check.returncode and probe.returncode in (0, 1) and
                probe.stderr == check.stderr.replace("FLOW: ", "FLOW "), (name, probe.stderr, check.stderr))
        samples.append((probe.stderr.strip(), probe.stdout))
    require(samples[0] == samples[1], "base-dependent outcome")
    error, trace = samples[0]
    record, direct, bound, published = decode(trace)
    record["diagnostic"] = error
    if name not in ("Debug", "Release"):
        record.pop("validated_guards")
        record["published"] = published
        return record

    with TemporaryDirectory() as scratch:
        (Path(scratch) / "bin").symlink_to(pe.parent, target_is_directory=True)
        cli = subprocess.run([build / "forge", "lift", "bin/qrencode.exe", "--executable",
                              "--output", "qr-native", "--diagnostics-format", "json", "--profile"],
                             capture_output=True, cwd=scratch, timeout=60)
        require(cli.returncode == 1 and not cli.stdout and not (Path(scratch) / "qr-native").exists(),
                "unexpected product")
    raw, profile = cli.stderr.splitlines()
    diagnostic = json.loads(raw)
    context = diagnostic["context"]
    require(context["entry_recovered"] and not context["recovery_complete"] and
            error == diagnostic["code"] + " " + diagnostic["message"] and
            json.loads(profile)["counts"]["recovered_functions"] is None, "partial diagnostic")
    record["diagnostic_sha256"] = sha256(raw).hexdigest()
    baseline = json.loads((HERE.parent / "a2-crt1/native/admission.json").read_text())[name]
    require(record["tables"] == baseline["tables"]["reads"], record["tables"])
    if name == "Debug" or not current:
        require(record["diagnostic_sha256"] == baseline["diagnostic_sha256"] and
                record["validated_guards"] == baseline["tables"]["validated_guards"], "admission drift")
    else:
        require(context["instruction_rva"] == "0x175d2" and context["opcode"] == "JMP64r", error)

    tree = pe.parent.parent
    base, header, end, targets = prior["prior"]["independent"](tree, name)
    if name == "Debug":
        _, _, thunk, atoi = prior["previous"]["inspect_debug"](tree, base)
        require(context["branch_target"] == thunk and context["iat_slot_rva"] == hex(atoi) and
                context["import_symbol"] == "atoi", "Debug blocker")
        return record
    inventory = prior["release"](tree, base, header, end, targets)
    require(len(inventory["rax_calls"]) == 14, inventory)
    record["sites"] = {}
    for site in inventory["rax_calls"]:
        attempts = [d[2:4] for d in direct if d[0] == site]
        proofs = [row for row in record["saved"] if row["site"] == site]
        if site in bound:
            require(bound[site] == ["0x253b0", "msvcrt.dll", "_stricmp", 2], bound[site])
        if site == "0x174dd":
            require(site in bound and not proofs, site)
        elif site in bound:
            require(proofs and all(row["verdict"] == "ok" and row["slot"] == inventory["iat"] and
                                    row["depth"] == inventory["frame_bytes"] and
                                    row["entry_offset"] == inventory["slot_from_entry_rsp"][0] and
                                    row["producer"] == ["0x174d1"] and row["store"] == ["0x174d8"] and
                                    all(service in bound for service in row["service"]) for row in proofs), proofs)
        record["sites"][site] = dict(direct_positions_edges=attempts, binding=bound.get(site),
                                     saved_queries=len(proofs), rechecks=sum(p["recheck"] for p in proofs),
                                     function_validated=inventory["begin"] in record["validated_guards"],
                                     published_slot=published.get(site))
    return record


def main(baseline, candidate, private):
    manifest = json.loads((ROOT / "tests/differential/workloads/qrencode/images.json").read_text())
    output = dict(bases=list(map(hex, saved_import.BASES)), inputs={})
    with TemporaryDirectory() as temp:
        work = Path(temp)
        tools = [("baseline", baseline, work / "before"), ("candidate", candidate, work / "after")]
        for label, build, tool in tools:
            observer(build, tool, label == "candidate")
        cache = (candidate / "CMakeCache.txt").read_text().splitlines()
        readobj, = [line.split("=", 1)[1] for line in cache if line.startswith("llvm-readobj:FILEPATH=")]
        for name in ("Debug", "Release", "direct", "saved", "qualified repeated", "exhausted",
                     "split", "table", "split resumed different", "across", "missing_init"):
            pe = (private / (name + "-1") / "bin/qrencode.exe" if name in manifest
                  else saved_import.assemble(work, readobj, name))
            digest = sha256(pe.read_bytes()).hexdigest()
            if name in manifest:
                require(dict(bytes=pe.stat().st_size, sha256=digest) == manifest[name], name)
            row = output["inputs"][name] = dict(sha256=digest)
            for label, build, tool in tools:
                row[label] = inspect(build, tool, pe, name, label == "candidate")
    return output


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    print(json.dumps(main(*(Path(p).resolve() for p in sys.argv[1:])), indent=2))
