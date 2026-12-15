"""Proposed managed command and product expectations at the pinned CPU.3e split owner."""
import json
from pathlib import PurePosixPath

import managed_fields as fields
import matrix
from obligations import fixture_bytes
from origins import HERE, check, encode, sha


def metadata():
    import memory_events as owner
    modules, facts = {}, {}
    for name in ("image", "stack"):
        entries = {group["entry"] for family in owner.FAMILIES
                   for group in owner.case_groups(family, {"image": matrix.metadata("image")})
                   if group["image"] == name}
        modules[name], facts[name] = fields.layout(name, entries)
    return modules, facts


def inventory(stream):
    batches = [i for i, row in enumerate(stream.rows) if row["identity"]["kind"] == "batch"]
    for i, start in enumerate(batches):
        end = batches[i+1] if i+1 < len(batches) else len(stream.rows)
        rows = stream.rows[start:end]
        calls = [r for r in rows if r["identity"]["kind"] == "process-call"]
        yield rows[0], next(r for r in rows if r["identity"]["kind"] == "process-ir"), calls


def publication(row, name, data):
    identity = dict(sha256=sha(data), size=len(data))
    return dict(path="memory-events.artifacts/"+name, source=dict(path=row, **identity), **identity)


class Capture:
    def __init__(self, stream, folder):
        import memory_events as owner
        self.stream = stream
        self.files = {}
        self.paths = {}
        self.modules, self.facts = metadata()
        tools, raw = stream.tools()
        for name in ("opt", "llc", "linker"):
            tools[name]["version"] = "Q5a simulated LLVM version 23.1.5\n"
        for old, key in (("harness", "process_harness"), ("adapters", "abi_harness")):
            tools[key] = tools.pop(old)
            raw[key] = raw.pop(old)
        tools["linker"]["path"] = "/usr/bin/"+tools["linker"]["path"]
        readobj = str(PurePosixPath(tools["opt"]["path"]).with_name("llvm-readobj"))
        raw["readobj"] = fixture_bytes("simulated-tool", stream.w.subject, readobj)
        for key, data in raw.items():
            self.files["products/"+key] = data
            if key != "readobj":
                self.paths[tools[key]["path"]] = data
        tool = dict(path=readobj, size=len(raw["readobj"]), sha256=sha(raw["readobj"]),
                    version="Q5a simulated LLVM version 23.1.5\n")
        self.reference = fields.reference_envelope(folder, self.facts, tool)
        self.trees = json.loads((HERE/"process-sources.json").read_bytes())[stream.w.subject]
        sources = owner.source_identities(folder)
        self.data = dict(schema=owner.SCHEMA, synthetic=True, source_revision=stream.owner["revision"],
                         source_files=sources, source_files_after=sources, run_id=stream.owner["run"],
                         comparison_policy=owner.COMPARISON_POLICY, production_source_objects=self.trees,
                         host=dict(system="Darwin", machine="arm64"), configuration=stream.preset,
                         catalog_sha256=owner.digest({key: owner.definition(key) for key in owner.FAMILIES}),
                         tools=tools, linker_argv=stream.argv[12:], metadata=self.modules, setup_commands=[],
                         inputs={}, families={}, reference=self.reference, capture_complete=True,
                         collection_finished=True, elapsed_seconds=0)

    def add(self, source, name, raw):
        item = publication(source, name, raw)
        check(item["path"] not in self.files, item["path"])
        self.files[item["path"]] = self.paths[source] = raw
        return item

    def command(self, row, stage):
        import memory_events as owner
        current = self.stream.w.rows[row["id"]]
        argv, expected = current["request"]["argv"], current["expect"]

        def snapshots(paths):
            return {key: dict(path=path, size=len(self.paths[path]), sha256=sha(self.paths[path]))
                    for key, path in paths.items()}

        before, after = map(snapshots, owner.Recorder.command_files(stage, argv))
        self.stream.refine(row, bindings=dict(stage=stage, before=before),
                           observed=dict(after=before, produced=after))
        return dict(stage=stage, argv=argv, timeout_seconds=current["request"]["deadline_s"], inputs=before,
                    inputs_after=before, outputs=after, started=True, seconds=0, timed_out=False,
                    returncode=expected["status"], stdout=bytes.fromhex(expected["stdout"]).decode(),
                    stderr=bytes.fromhex(expected["stderr"]).decode())

    def prepare(self):
        report = self.reference
        rows = self.stream.rows
        readobj = report["readobj"]
        for row, name in zip(rows[2:5], ("HEAD", "HEAD:compiler", "HEAD:runtime"), strict=True):
            check(row["request"]["argv"] == ["git", "rev-parse", name], name)
            revision = self.data["source_revision"] if name == "HEAD" else self.trees[name.split(":")[1]]
            self.stream.refine(row, output=(revision+"\n").encode())
        self.stream.refine(rows[5], output=readobj["version"].encode())
        for row, name in zip(rows[6:8], ("stack", "image"), strict=True):
            fact = self.facts[name]
            self.stream.refine(row, output=fact["readobj_stdout"].encode(), bindings=dict(
                fixture=fact["sha256"], reader=readobj["sha256"]))
        for row, sample in zip(rows[8:44], report["cases"]+report["mutations"], strict=True):
            check(row["identity"]["label"] == sample["id"], row["id"])
            self.stream.refine(row, bindings=dict(definition=sample["definition"]),
                               observed=dict(observation=sample["observation"]))
        setup = self.data["setup_commands"]
        for row, tool in zip(rows[45:48], ("opt", "llc", "linker"), strict=True):
            self.stream.refine(row, output=self.data["tools"][tool]["version"].encode())
            setup.append(self.command(row, tool+"-version"))
        for row, name in zip(rows[48:50], ("image", "stack"), strict=True):
            path = row["request"]["argv"][2]
            data = bytes.fromhex(self.facts[name]["pe_hex"])
            self.data["inputs"][name] = self.add(path, "inputs/"+name+".exe", data)
            self.inspect(row, self.modules[name], data)
            setup.append(self.command(row, "fixture-inspection"))

    def inspect(self, row, module, data):
        output = encode(dict(schema_version=1, modules=[module]))+b"\n"
        self.stream.refine(row, output=output, bindings=dict(fixture=sha(data)))

    def group(self, family, selected, rows):
        import memory_events as owner
        batch, ir, calls = rows
        data = batch["request"]["inputs"]
        name, entry = selected["image"], selected["entry"]
        check(entry == batch["identity"]["label"] and selected["transform"] == data["transform"]
              and [c["id"] for c in selected["cases"]] == data["definition"]["ids"]
              and encode([c["inputs"]+[c["expected"]] for c in selected["cases"]]) == encode(data["ordered_cases"]),
              batch["id"])
        module, fact = self.modules[name], self.facts[name]
        fixture = bytes.fromhex(fact["pe_hex"])
        if selected["transform"]:
            fixture, module = fields.adjacent(fixture, module)
        if calls[0]["identity"]["label"] == "inspect":
            self.inspect(calls.pop(0), module, fixture)
        check([r["identity"]["label"] for r in calls] ==
              ["lift", "verify", "object", "link", "guest", "optimize", "object", "link", "guest"], batch["id"])
        prefix = "groups/"+family+"/"+selected["id"]
        rva = fact["exports"][entry]
        lift = calls[0]
        title = "observe-"+selected["observe"] if selected["observe"] else "run"
        raw, baseline, optimized = fields.ir_views(prefix, selected["observe"])
        self.stream.refine(lift, products=[raw], output=raw, export=(entry, rva))
        self.stream.refine(ir, products=[baseline])
        self.stream.refine(calls[5], products=[optimized])
        assets = dict(fixture=self.add(lift["request"]["argv"][2], prefix+"/input.exe", fixture),
                      unobserved_ir=self.add("/work/unobserved.ll", prefix+"/unobserved.ll", raw),
                      baseline_ir=self.add("/work/process.ll", prefix+"/baseline.ll", baseline),
                      o2_ir=self.add("/work/process.o2.ll", prefix+"/o2.ll", optimized))
        record = dict(definition=selected, artifact_prefix=prefix, metadata=module, entry_rva=rva,
                      image_base=matrix.BASE, pe_entry_rva=4096, mode=title, optimizer=owner.OPTIMIZER,
                      artifacts=assets, setup_commands=[self.command(lift, "translation")], variants={})
        for variant, start in (("baseline", 1), ("o2", 5)):
            commands = calls[start:start+4]
            obj, link, guest = commands[1:]
            artifacts = {}
            for kind, (row, key, suffix) in enumerate(((obj, "object", ".o"), (link, "executable", ".exe")), 1):
                product = fields.product(kind, self.stream.data(row))
                self.stream.refine(row, products=[product])
                path = row["request"]["argv"][-1]
                artifacts[key] = self.add(path, prefix+"/"+variant+suffix, product)
            expected = [sample["expected"] for sample in selected["cases"]]
            stdout = "\n".join([f"entry {matrix.BASE} {rva} 4096", *expected])+"\n"
            self.stream.refine(guest, output=stdout.encode(), export=(entry, rva))
            first = "baseline-verification" if variant == "baseline" else "optimization"
            stages = (first, "native-object", "native-link", "execution")
            captured = [self.command(r, stage) for r, stage in zip(commands, stages, strict=True)]
            record["variants"][variant] = dict(commands=captured, artifacts=artifacts, expected_lines=expected,
                                                expected_stdout=stdout, actual_stdout=stdout, matches_expected=True)
        return record


def derive(stream, folder):
    import memory_events as owner
    capture = Capture(stream, folder)
    capture.prepare()
    observed = inventory(stream)
    total = 0
    for name in owner.FAMILIES:
        selected = owner.case_groups(name, capture.modules)
        groups = [capture.group(name, case, next(observed)) for case in selected]
        capture.data["families"][name] = dict(definition_sha256=owner.digest(owner.definition(name)), groups=groups)
        total += len(groups)
    check(next(observed, None) is None and total == 29, "managed groups")
    row, = [r for r in stream.rows if r["identity"]["kind"] == "process-publication"]
    receipt = encode(capture.data)+b"\n"
    capture.files["memory-events.json"] = receipt
    stream.refine(row, added=capture.files, observed=dict(artifact=sha(receipt), groups=total))
    return dict(families=len(owner.FAMILIES), groups=total, commands=len(capture.data["setup_commands"])+9*total,
                references=len(capture.reference["cases"]), mutations=len(capture.reference["mutations"]))
