"""Expand ordinary and managed work and prove the projection against method_summary."""
import ast
import json
from pathlib import PurePosixPath as Path

import matrix
from obligations import anchor, functions, static_contract, logical, result, fixture_bytes
from origins import DIFF, INT, check, encode, imports, sha

DRIVER = "parent:" + matrix.DRIVER
MEMORY = "parent:" + INT + "memory_events.py"
POLICY = "parent:" + INT + "process-inventory.json"
REFERENCE = "parent:" + INT + "memory_event_reference.py"


def normalize(item):
    if isinstance(item, Path):
        return item.name
    return item.hex() if isinstance(item, bytes) else item


class Projection:
    def __init__(self, w, lane, owner, memory, references):
        self.w, self.lane, self.owner = w, lane, owner
        self.memory, self.references = memory, references
        self.policy = owner.policy
        self.metadata = {}
        self.command = w.rows[lane + "#0"]["request"]["argv"]
        self.forge, self.fixtures, self.opt, self.llc, self.lift, self.harness, self.abi, self.runtime, *self.linker = (
            self.command[4:])
        self.managed = lane.endswith("_managed")
        self.retirements = []

    def step(self, kind, label, **spec):
        return self.w.add(self.lane, kind, label, DRIVER, **spec)

    def call(self, args, *, parent=None, seconds=30, want=None, **spec):
        argv = list(map(str, args))
        row = self.owner.operation(argv, seconds)
        self.calls.append(row + [want["status"] if want else 0])
        return self.step("process-call", row[0], argv=argv, seconds=seconds, parent=parent or self.method,
                         want=want, **spec)

    def inspect(self, image):
        pe = (Path(self.fixtures) / image).with_suffix(".exe")
        if pe not in self.metadata or pe.parent != Path(self.fixtures):
            self.metadata[pe] = self.call([self.forge, "inspect", pe, "--format", "json"])
        return pe, self.metadata[pe]

    def sub(self, parent=None, **labels):
        params = {k: normalize(v) for k, v in labels.items()}
        self.subtests.append(params)
        return self.step("process-subtest", self.name, parent=parent or self.method, inputs=params)

    def managed_inputs(self):
        for target in ("HEAD", "HEAD:compiler", "HEAD:runtime"):
            self.call(["git", "rev-parse", target], cwd="/source", seconds=None)
        tool = Path(self.opt).with_name("llvm-readobj")
        self.call([tool, "--version"])
        for fixture in ("stack", "image"):
            self.call([tool, "--coff-exports", Path(self.fixtures) / (fixture + ".exe")])
        for kind, ids in (("cases", self.references._case_ids()),
                          ("mutations", [row[0] for row in self.references.mutation_specs()])):
            for label in ids:
                self.refs.append([kind, label])
                self.w.add(self.lane, "managed-reference", label, REFERENCE, parent=self.method, variant=kind,
                           want=logical(dict(qualified_reference=True, outcome="completed")), reviewed=True)
        self.sub(memory_reference="independent")
        for args in ([self.opt], [self.llc], self.linker):
            self.call([*args, "--version"])
        for name in ("image", "stack"):
            self.call([self.forge, "inspect", Path(self.fixtures) / (name + ".exe"), "--format", "json"])
        for family in self.memory.FAMILIES:
            for selected in self.memory.case_groups(family, {"image": matrix.metadata("image")}):
                self.outer = self.sub(memory_family=family, memory_group=selected["id"])
                image = Path("/work/adjacent.exe") if selected["transform"] else selected["image"]
                cases = [(*item["inputs"], item["expected"]) for item in selected["cases"]]
                self.batch(image, selected["entry"], cases, dict(observe=selected["observe"]), selected)
        self.w.tallies[self.lane + "/matrix"] = dict(families=list(self.memory.FAMILIES),
                                                       references=self.refs)

    def ordinary_inputs(self, folder, node, message):
        if self.name == "test_writable_code_is_not_emitted":
            pe, observed = self.inspect("writable-code")
            loop, = [f for f in ast.walk(node) if isinstance(f, ast.For)]
            for name, reason in ast.literal_eval(loop.iter):
                sub = self.sub(root=name)
                rva = self.address(name)
                for rejected in (False, True):
                    target = "/work/writable-code.exe" if rejected else pe
                    self.call([self.lift, "--emit-process", target, rva, hex(matrix.BASE)], parent=sub,
                              seconds=10 if rejected else 30, inputs=dict(writable=rejected, metadata=observed),
                              want=result(1, err=reason.encode()) if rejected else result(out=b"define"))
            return
        if self.retirement:
            self.inspect("executable-execution-retirement")
            for tail in (["rev-parse", "HEAD"], ["rev-parse", "HEAD^{tree}"],
                         ["status", "--porcelain", "--untracked-files=no"]):
                self.call(["git", "-C", "/source", *tail])
        for kind, data in matrix.inputs(folder, node, message):
            if kind == "input":
                self.inspect(data.name)
            elif kind == "subtest":
                self.outer = self.sub(**data)
            else:
                self.batch(*data)
        if self.name == "test_header_entry":
            self.call([self.lift, "--emit-process", self.inspect("add")[0], "0x1000", "0x70000000"],
                      seconds=10, want=result(1, err=b"overlaps the guest stack"))

    @staticmethod
    def address(name):
        # Synthetic export identity, never an assertion about a historical PE.
        return hex(0x1000 + int(sha(name.encode())[:4], 16)) if name else "0x1000"

    def batch(self, image, entry, cases, options, selected):
        if isinstance(image, Path) and image.parent == Path("/fixtures"):
            image = Path(self.fixtures) / image.name
        ids = [r["id"] for r in selected["cases"]] if selected else list(range(len(cases)))
        row = dict(fixture=normalize(image), entry=entry, options={k: normalize(v) for k, v in options.items()},
                   ids=ids, cases_sha256=sha(json.dumps(cases, sort_keys=True).encode()))
        self.batches.append(row)
        parent = self.step("batch", entry or "<entry>", parent=self.outer, inputs=dict(
            definition=row, ordered_cases=cases, transform=selected["transform"] if selected else None))
        pe, meta = self.inspect(image)
        base = options.get("base") or matrix.BASE
        rva = self.address(entry)
        key = self.lane + "/" + parent.split("#")[1] + "/"
        prefix = "retirement" if self.retirement else "process"
        source = Path("/work/" + prefix + ".ll")
        optimized = source.with_suffix(".o2.ll")
        lift = self.call([self.lift, "--emit-process", pe, rva, hex(base)], parent=parent,
                         inputs={"metadata": meta, "batch": parent},
                         files=[self.w.file(key + "unobserved.ll", fixture_bytes("lift", row))])
        observed = self.step("process-ir", prefix, parent=parent, inputs=dict(lift=lift, options=row["options"]),
                             files=[self.w.file(key + "baseline.ll", fixture_bytes("instrumented", row))])

        def optimize(owner):
            return self.call([self.opt, *self.memory.OPTIMIZER, source, "-o", optimized], parent=owner,
                             inputs={"ir": observed}, files=[self.w.file(key + "o2.ll", fixture_bytes("o2", row))])

        def verify(target, owner, ir):
            self.call([self.opt, "-passes=verify", "-disable-output", target], parent=owner, inputs={"ir": ir})

        if not self.managed:
            opt = optimize(parent)
        for variant, path in (("baseline", source), ("o2", optimized)):
            if not self.retirement:
                sub = self.sub(parent, image=image, entry=entry, mode=path.name)
                if self.managed:
                    if variant == "baseline":
                        verify(path, sub, observed)
                    else:
                        opt = optimize(sub)
            ir = observed if variant == "baseline" else opt
            if self.retirement:
                traced = path.with_suffix(".trace.ll")
                trace = self.step("trace-ir", entry, parent=parent, variant=variant, inputs=dict(original=ir),
                                  files=[self.w.file(key + traced.name, fixture_bytes("trace", row, variant)),
                                         self.w.file(key + variant + ".contract", fixture_bytes("contract", entry, variant))])
                verify(traced, parent, trace)

            for instrumented in ((False, True) if self.retirement else (False,)):
                if self.retirement:
                    sub = self.sub(parent, root=entry, variant=path.name, traced=instrumented)
                native = traced if instrumented else path
                obj, exe = native.with_suffix(".o"), native.with_suffix(".exe")
                source_id = trace if instrumented else ir
                backend = self.call([self.llc, "-filetype=obj", native, "-o", obj], parent=sub, variant=variant,
                                    inputs=dict(source=source_id), files=[
                                        self.w.file(key + obj.name, fixture_bytes("object", source_id))])
                link = self.call([*self.linker, self.harness, self.abi, obj, self.runtime, "-o", exe], parent=sub,
                                 variant=variant, inputs=dict(object=backend, source=source_id),
                                 files=[self.w.file(key + exe.name, fixture_bytes("program", backend))])
                self.consume(sub, parent, key, exe, link, entry, cases, options, base, rva, variant, instrumented)

    def consume(self, sub, parent, key, exe, link, entry, cases, options, base, rva, variant, traced):
        if self.retirement:
            mode = f"retirement:{matrix.EFFECTS}"
            imports_ = {"runtime": [("kernel32.dll", "SetLastError"), ("kernel32.dll", "lstrlenA")],
                        "runtime_then_fault": [("kernel32.dll", "SetLastError")],
                        "callback": [("msvcrt.dll", "_initterm")], "exit_root": [("kernel32.dll", "ExitProcess")]}
            imports_ = imports_.get(entry, [])
            args = [v for case in cases for v in (case["address"], case["count"])]
            answers = []
            for i, case in enumerate(cases):
                outcome = case["result"]
                answers.append(encode(dict(execution=i, traced=traced, **case)).decode())
                answers.append("return 42" if outcome[0] == 1 else "exit 57" if outcome[0] == 5 else
                               "memory " + " ".join(map(str, outcome[4:])))
        else:
            mode = options.get("section_mode") or ("fail-get" if options.get("fail_get") else
                   "observe-" + options["observe"] if options.get("observe") else
                   "atomic-backing" if options.get("atomic_backing") else "run")
            imports_ = options.get("imports", [])
            args = [v for a, b, _ in cases for v in (a, b)]
            answers = [answer for _, _, answer in cases]
        lines = [f"entry {base} {int(rva,16)} 4096", *[f"import {dll} {name}" for dll, name in imports_], *answers]
        out = ("\n".join(lines) + "\n").encode()
        err = options.get("expected_stderr", b"")
        consumer = self.call([exe, mode, *args], parent=sub, variant=variant, want=result(out=out, err=err),
                             inputs=dict(executable=link, batch=parent, occurrences=len(cases)))
        if self.retirement:
            facts = dict(root=entry, variant=variant, traced=traced, command=consumer, executable=link,
                         raw_instrumented_match=True, observations=cases, validated=True)
            stem = key + exe.stem
            self.retirements.append(self.step("retirement-record", entry, parent=sub, variant=variant,
                inputs=dict(command=consumer, traced=traced), want=logical(facts),
                files=[self.w.file(stem + ".record.json", encode(facts) + b"\n"),
                       self.w.file(stem + ".stdout", out), self.w.file(stem + ".stderr", err)]))

    def expand(self, folder, node, message):
        self.name = node.name
        self.retirement = self.name == self.policy.RETIREMENT
        self.subtests, self.batches, self.calls, self.refs = [], [], [], []
        self.method = self.w.add(self.lane, "process-method", node.name, anchor(DRIVER, node),
                                 inputs=static_contract(node))
        self.outer = self.method
        if self.managed:
            self.managed_inputs()
        else:
            self.ordinary_inputs(folder, node, message)
        if self.retirement:
            check(len(self.retirements) == 36, "retirement inventory")
            self.step("retirement-publication", "manifest", parent=self.method, inputs={"records": self.retirements})
        summary = self.policy.method_summary(self.subtests, self.batches, self.calls, self.refs)
        self.w.add(self.lane, "process-completion", self.name, POLICY, parent=self.method, reviewed=True,
                   want=logical(summary))
        return summary


def reconcile(w, folder, preset):
    with imports(folder / "parent", DIFF + "reference"):
        from amsg_exit import expected_fatal_message
        import memory_events
        import memory_event_reference
        import process_execution as owner
        policy = owner.policy
        methods = dict((node.name, node) for _, node in functions(folder / "parent" / matrix.DRIVER,
                                                                  ["ProcessExecution"]))
        check(sorted(methods) == sorted(k for group in policy.inventory().values() for k in group), "process methods")
        for suite, group in policy.GROUPS.items():
            if group == "managed" and preset == "release":
                continue
            lane = preset + "/" + suite
            expansion = Projection(w, lane, owner, memory_events, memory_event_reference)
            actual = {}
            for name in sorted(policy.inventory()[group]):
                actual[name] = expansion.expand(folder, methods[name], expected_fatal_message(8))
            check(actual == policy.inventory()[group], ("process method mismatches", [
                name for name, row in actual.items() if row != policy.inventory()[group][name]]))
            totals = {k: sum(row[k] for row in actual.values()) for k in
                      ("subtests", "calls", "batches", "products", "occurrences")}
            w.tallies[lane] = dict(methods=len(actual), **totals, retirements=len(expansion.retirements))
            w.add(lane, "process-publication", group, POLICY,
                  files=[w.file(lane + "/methods.json", encode(actual) + b"\n")], reviewed=True)
