"""Obligations for the retained execution-retirement v3 publication, derived before submission."""
import json

import matrix
from obligations import fixture_bytes
from origins import HERE, check, encode, sha


def module_cases(folder):
    import execution_observation as observer
    samples = json.loads((HERE/"retirement-inputs.json").read_bytes())
    source = folder / samples["source"].removeprefix("parent:")
    check(sha(source.read_bytes()) == samples["sha256"] and samples["base"] == matrix.BASE, "IR input source")
    exports = samples["exports"]
    check(len(set(exports.values())) == len(exports) and samples["modules"].keys() == observer.SCENARIOS.keys(),
          "retirement inputs")
    module = dict(image_base_va=hex(matrix.BASE), entry_point_rva="0x1000",
                  exports=[dict(names=[name], rva=hex(rva)) for name, rva in exports.items()])
    contracts = {}
    for name, variants in samples["modules"].items():
        for variant, ir in variants.items():
            observed, bodies = observer.native_returns(ir)
            contract = observer.scenario_contract(name, exports, ir, bodies, optimized=variant == "o2",
                                                  image_base=matrix.BASE)
            contracts[name, variant] = ir.encode(), observed.encode(), bodies, contract
    return module, contracts


def events_for(case, execution, traced, bodies, contract):
    """Map the original scenario's outcome selectors to one controlled invocation."""
    import execution_observation as observer
    result = case["result"]
    identity = dict(execution=execution, invocation=1000+execution)
    path = "returned" if result[0] == 1 else "terminal"
    ids = {body: i for i, body in bodies.items()}
    events = [dict(identity, event="admitted", result=observer.PENDING)]
    depth = maximum = total = 0
    if traced:
        for step in contract["paths"][path]:
            event = dict(identity, **step)
            event["body"] = ids[step["body"]]
            if step["event"] == "enter":
                depth += 1
                maximum = max(maximum, depth)
                total += 1
                event["result"] = observer.PENDING
            else:
                depth -= 1
                event["result"] = {"expected": result, "pending": observer.PENDING}[step["result"]]
            events.append(event)
    check(depth == 0, "open activation")
    events.append(dict(identity, event="boundary", result=result))
    # The REP cases constrain a specific memory window and pending progress.
    # Other unused snapshots are controlled values and still have to pair.
    events.append(dict(identity, event="retired", active=0, routing=0, callback=0, stacks=0, entered=total,
                       returned=total, depth=maximum, last_error=case["last_error"], effects=case["effects"],
                       stack=case["window"] or [[0, 0]]*4, progress=case["pending"] or [0, 0, 0], result=result))
    return events


def transcript(cases, traced, bodies, contract, exports):
    import execution_retirement as retained
    name = contract["root"]
    imports = {"runtime": ["SetLastError", "lstrlenA"], "runtime_then_fault": ["SetLastError"],
               "exit_root": ["ExitProcess"]}
    lines = [f"entry {matrix.BASE} {exports[name]} 4096"]
    lines.extend("import kernel32.dll "+symbol for symbol in imports.get(name, ()))
    if name == "callback":
        lines.append("import msvcrt.dll _initterm")
    events, final = [], []
    for execution, case in enumerate(cases, 1):
        current = events_for(case, execution, traced, bodies, contract)
        events.extend(current)
        final.append({key: current[-1][key] for key in retained.SNAPSHOT_FIELDS} | dict(progress=case["pending"]))
        lines.extend(encode(item).decode() for item in current)
        tag = case["result"][0]
        check(tag in (1, 2, 5), "retirement result")
        lines.append("return 42" if tag == 1 else "exit 57" if tag == 5 else
                     "memory " + " ".join(map(str, case["result"][4:])))
    return events, final, ("\n".join(lines)+"\n").encode()


def item(name, raw):
    return dict(path=name, bytes=len(raw), sha256=sha(raw))


def producer(stream, folder):
    import execution_retirement as retained
    import process_inventory
    tools, data = stream.tools()
    config = "Release" if stream.preset == "release" else "Debug"
    sanitize = stream.preset == "sanitize"
    cache = fixture_bytes("simulated-cache", stream.preset, config, sanitize)
    info = stream.owner
    fields = dict(schema="forge.execution-retirement-producer.v3", synthetic=True,
                  revision=info["revision"], tree=info["tree"], dirty=False, job=info["producer"],
                  run_id=info["run"], run_attempt=info["attempt"], preset=stream.preset, configuration=config,
                  host=dict(system="Darwin", machine="arm64", release="simulated"),
                  sanitizers_cache_value="ON" if sanitize else "OFF", sanitizers_requested=sanitize,
                  generated_objects_sanitized=False, cmake_cache_sha256=sha(cache), linker=stream.argv[12:],
                  products_sha256={name: tools[name]["sha256"] for name in retained.NATIVE_PRODUCTS},
                  sources_sha256={p: sha((folder/p).read_bytes())
                                  for p in (*retained.NATIVE_SOURCES, *process_inventory.SOURCES)})
    data["cache"] = cache
    return fields, {"products/"+key: raw for key, raw in data.items()}


class Publication:
    def __init__(self, stream, folder, module):
        self.stream = stream
        self.producer, self.products = producer(stream, folder)
        self.files = dict()
        self.inventory = []
        self.exports = {e["names"][0]: int(e["rva"], 16) for e in module["exports"]}
        self.identity = self.add("producer.json", encode(self.producer)+b"\n")
        self.fixture = self.add("fixture.exe", fixture_bytes("retirement field view", module))
        self.add("fixture.json", encode(module)+b"\n")

    def add(self, name, raw):
        check(name not in self.files, name)
        self.files[name] = raw
        return item(name, raw)

    def record(self, row, contract_data):
        ir, observed, bodies, contract = contract_data
        key = row["identity"]
        command = self.stream.prior(row, "command")
        link = self.stream.prior(command, "executable")
        obj = self.stream.prior(link, "object")
        source = self.stream.prior(obj, "source")
        batch = self.stream.prior(command, "batch")
        inputs = batch["request"]["inputs"]["ordered_cases"]
        root = key["label"]
        traced = row["request"]["inputs"]["traced"]
        variant = key["variant"]
        name = "retirement.ll" if variant == "baseline" else "retirement.o2.ll"
        prefix = root + ("-baseline" if variant == "baseline" else "-optimized")
        stem = prefix + ("-traced" if traced else "-raw")
        check(self.stream.data(source) == (observed if traced else ir), stem)
        if not traced:
            self.add(prefix+".selected.ll", ir)
            self.add(prefix+".observed.ll", observed)
            self.add(prefix+".contract.json", encode(contract)+b"\n")

        def identity(suffix):
            path = prefix+suffix
            return item(path, self.files[path])

        events, final, stdout = transcript(inputs, traced, bodies, contract, self.exports)
        record = dict(schema="forge.execution-retirement.v3", synthetic=True, root=root, variant=name,
                      traced=traced, record_path=stem+".record.json", producer_sha256=self.identity["sha256"],
                      configuration=self.producer["configuration"], pe_sha256=self.fixture["sha256"],
                      selected_ir=identity(".selected.ll"), contract_identity=identity(".contract.json"),
                      ir_sha256=sha(self.stream.data(source)), object_sha256=sha(self.stream.data(obj)),
                      executable_sha256=sha(self.stream.data(link)), inputs=inputs, bodies=bodies,
                      contract=contract, validated=True, raw_instrumented_match=True, native_returncode=0,
                      stdout=self.add(stem+".stdout", stdout), stderr=self.add(stem+".stderr", b""),
                      events=events, observations=final)
        data = encode(record)+b"\n"
        self.add(record["record_path"], data)
        self.inventory.append(record["record_path"])
        self.stream.refine(command, output=stdout)
        self.stream.refine(row, products=[data, stdout, b""], bindings={"member": record["record_path"]},
                           observed=dict(events=len(events), snapshots=sha(encode(final))))

    def close(self, row):
        check(len(self.inventory) == 36 and len(self.files) == 165, "retirement record inventory")
        manifest = dict(schema="forge.execution-retirement-manifest.v3", synthetic=True, complete=True,
                        configuration=self.producer["configuration"], producer=self.identity, records=self.inventory,
                        files=[item(name, self.files[name]) for name in sorted(self.files)])
        self.add("manifest.json", encode(manifest)+b"\n")
        self.stream.refine(row, added={"retirement/"+path: raw for path, raw in self.files.items()},
                           observed=dict(artifact=sha(self.files["manifest.json"]), records=len(self.inventory)))


def derive(stream, folder):
    module, cases = module_cases(folder)
    publication = Publication(stream, folder, module)
    active = False
    for row in stream.rows:
        kind, label = (row["identity"][k] for k in ("kind", "label"))
        if kind == "process-method":
            active = label == "test_native_fault_retirement"
        if not active:
            continue
        if kind == "process-method":
            stream.refine(row, added=publication.products)
        elif kind == "process-call" and label == "inspect":
            stream.refine(row, output=encode(dict(schema_version=1, modules=[module]))+b"\n")
        elif kind == "process-call" and label == "provenance":
            marker = row["request"]["argv"][-1]
            if marker in ("HEAD", "HEAD^{tree}"):
                field = "revision" if marker == "HEAD" else "tree"
                stream.refine(row, output=(stream.owner[field]+"\n").encode())
        elif kind == "process-ir" or kind == "process-call" and label in ("lift", "optimize"):
            batch = stream.w.rows[row["identity"]["parent"]]["identity"]["label"]
            ir = cases[batch, "o2" if label == "optimize" else "baseline"][0]
            stream.refine(row, products=[ir], output=ir if label == "lift" else None)
        elif kind == "trace-ir":
            _, observed, _, contract = cases[label, row["identity"]["variant"]]
            stream.refine(row, products=[observed, encode(contract)+b"\n"])
        elif kind == "retirement-record":
            publication.record(row, cases[label, row["identity"]["variant"]])
        elif kind == "retirement-publication":
            publication.close(row)
            return len(publication.inventory)
    raise ValueError("missing retirement publication")
