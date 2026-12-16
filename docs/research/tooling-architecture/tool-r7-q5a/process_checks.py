"""Join the reopened process owner publications to the already matched physical requests."""
from collections import defaultdict
import json

from origins import DIFF, HERE, imports, sha
from strict import equal, require, Rejected


def consumers(work, snapshot, rows):
    """Every product has its own stream and every batch its declared consumers."""
    by_batch = defaultdict(list)
    used = set()
    total = 0
    for row in rows:
        rid, key = row["id"], row["identity"]
        if key["kind"] != "process-call" or key["label"] != "guest":
            continue
        submitted = row["request"]["inputs"]
        product = work.rows[submitted["executable"]]
        require(product["id"] not in used and product["identity"]["variant"] == key["variant"],
                "process.product", rid)
        used.add(product["id"])
        path = snapshot / product["artifacts"][0]["path"]
        equal(sha(path.read_bytes()), submitted["product"], "process.product", rid)
        batch = work.rows[submitted["batch"]]
        by_batch[batch["id"]].append(key["variant"])
        inputs = batch["request"]["inputs"]
        cases = inputs["ordered_cases"]
        answers = row["expect"]["effects"]["terminals"]
        ids = inputs["definition"]["ids"]
        for i, (case, label, request, terminal) in enumerate(zip(cases, ids, submitted["cases"], answers, strict=True), 1):
            args = [case["address"], case["count"]] if isinstance(case, dict) else list(case[:2])
            answer = case["result"] if isinstance(case, dict) else case[2]
            equal(dict(case=label, execution=i, inputs=args), request, "process.input", rid)
            equal(dict(case=label, execution=i, result=answer, outcome="observed"), terminal, "process.result", rid)
        total += len(answers)

    for batch in (r for r in rows if r["identity"]["kind"] == "batch"):
        cases = batch["request"]["inputs"]["ordered_cases"]
        count = 2 if isinstance(cases[0], dict) else 1
        equal(["baseline"]*count + ["o2"]*count, by_batch[batch["id"]], "process.variants", batch["id"])
    links = [r["id"] for r in rows if r["identity"]["kind"] == "process-call" and r["identity"]["label"] == "link"]
    lane = rows[0]["identity"]["lane"]
    equal(sorted(links), sorted(used), "process.orphan", lane)
    observed = dict(batches=len(by_batch), products=len(used), occurrences=total)
    equal({k: work.tallies[lane][k] for k in observed}, observed, "process.population", lane)
    return observed


def traces(record, rid):
    import execution_observation as owner
    tokens = set()
    bodies = {int(key): value for key, value in record["bodies"].items()}
    for i, case in enumerate(record["inputs"], 1):
        current = [event for event in record["events"] if event["execution"] == i]
        try:
            final = owner.validate_trace(current, bodies, case["result"], traced=record["traced"],
                                         contract=record["contract"])
        except ValueError as error:
            raise Rejected("retirement.trace", rid) from error
        require(final["invocation"] not in tokens, "retirement.invocation", rid)
        tokens.add(final["invocation"])
        for key in ("effects", "last_error"):
            equal(case[key], final[key], "retirement."+key, rid)
        if case["window"] is not None:
            equal([case["window"], case["pending"]], [final["stack"], final["progress"]],
                  "retirement.rep", rid)
    return len(tokens)


def retained_record(work, snapshot, directory, base, exports, record, row):
    import execution_observation as owner
    rid = row["id"]
    claim = row["request"]["inputs"]
    equal(claim["member"], record["record_path"], "retirement.member", rid)
    for descriptor, name in zip(row["artifacts"], (record["record_path"], record["stdout"]["path"],
                                                record["stderr"]["path"]), strict=True):
        equal((snapshot/descriptor["path"]).read_bytes(), (directory/name).read_bytes(), "retirement.copy", rid)
    command = work.rows[claim["command"]]
    inputs = command["request"]["inputs"]
    batch = work.rows[inputs["batch"]]
    equal(batch["request"]["inputs"]["ordered_cases"], record["inputs"], "retirement.inputs", rid)
    equal(bytes.fromhex(command["expect"]["stdout"]), (directory/record["stdout"]["path"]).read_bytes(),
          "retirement.stdout", rid)
    link = work.rows[inputs["executable"]]
    obj = work.rows[link["request"]["inputs"]["object"]]
    source = work.rows[obj["request"]["inputs"]["source"]]
    for stage, item in (("ir", source), ("object", obj), ("executable", link)):
        equal(sha((snapshot/item["artifacts"][0]["path"]).read_bytes()), record[stage+"_sha256"],
              "retirement."+stage, rid)

    # Rebuild the contract from the reopened selected module and fixture exports.
    ir = (directory / record["selected_ir"]["path"]).read_bytes().decode()
    observed, bodies = owner.native_returns(ir)
    contract = owner.scenario_contract(record["root"], exports, ir, bodies,
                                       optimized=record["variant"] == "retirement.o2.ll",
                                       image_base=base)
    equal(contract, record["contract"], "retirement.contract", rid)
    equal({str(k): v for k, v in bodies.items()}, record["bodies"], "retirement.bodies", rid)
    if record["traced"]:
        equal(observed.encode(), (snapshot/source["artifacts"][0]["path"]).read_bytes(),
              "retirement.instrumentation", rid)
    return traces(record, rid)


def retirement(work, snapshot, lane, rows):
    import execution_retirement as owner
    root = snapshot/lane
    directory = root/"retirement"
    captured = owner.native_run(directory)
    actor = captured["producer"]
    subject = work.lanes[lane]
    equal([subject[k] for k in ("revision", "tree", "preset", "run", "attempt", "producer")],
          [actor[k] for k in ("revision", "tree", "preset", "run_id", "run_attempt", "job")],
          "retirement.producer", lane)
    equal(rows[0]["request"]["argv"][12:], actor["linker"], "retirement.linker", lane)
    equal(sha((root/"products/cache").read_bytes()), actor["cmake_cache_sha256"], "retirement.cache", lane)
    products = {name: sha((root/"products"/name).read_bytes()) for name in owner.NATIVE_PRODUCTS}
    equal(products, actor["products_sha256"], "retirement.tools", lane)
    module = json.loads((directory/"fixture.json").read_bytes())
    base = int(module["image_base_va"], 16)
    exports = {name: int(e["rva"], 16) for e in module["exports"] for name in e["names"]}
    records = [r for r in rows if r["identity"]["kind"] == "retirement-record"]
    executions = events = 0
    for record, row in zip(captured["records"], records, strict=True):
        executions += retained_record(work, snapshot, directory, base, exports, record, row)
        events += len(record["events"])
    return dict(records=len(records), executions=executions, events=events, manifest=captured["manifest_sha256"],
                root_pairs=len(records)//2), products


def reference(folder, receipt, rows):
    import memory_event_reference as owner
    rid = rows[0]["id"]
    sources = {p: owner.identity(folder/p) for p in owner.SOURCE_PATHS}
    data = receipt["reference"]
    result = owner.validate_capture(data, expected_sources=sources, required_schema=owner.SCHEMA)
    require(result["status"] == "passed" and result["qualification_eligible"] is True, "memory.reference", rid)
    for name, fact in result["fixtures"].items():
        equal(receipt["inputs"][name]["sha256"], fact["sha256"], "memory.fixture", rid)
        module = receipt["metadata"][name]
        exports = {symbol: int(r["rva"], 16) for r in module["exports"] for symbol in r["names"]}
        equal(exports, fact["exports"], "memory.exports", rid)
    refs = [r for r in rows if r["identity"]["kind"] == "managed-reference"]
    for row, sample in zip(refs, data["cases"]+data["mutations"], strict=True):
        equal(row["identity"]["label"], sample["id"], "memory.reference-id", row["id"])
        equal(row["request"]["inputs"]["definition"], sample["definition"], "memory.reference-input", row["id"])
        equal(row["expect"]["effects"]["observation"], sample["observation"], "memory.observation", row["id"])
    return dict(cases=result["cases"], mutations=result["executed_mutations"],
                formulas={k: v["formula_cases"] for k, v in result["families"].items()},
                origin="controlled comparison only, no guest or reference engine")


def managed_groups(path, receipt, rows):
    import memory_events as owner
    import qualification_evidence as policy
    rid = rows[0]["id"]
    equal(("passed", None), policy.memory_input_preparation(path, receipt), "memory.prepare", rid)
    commands = receipt["setup_commands"].copy()
    families = receipt["families"]
    equal(sorted(owner.FAMILIES), sorted(families), "memory.families", rid)
    equal(owner.digest({key: owner.definition(key) for key in owner.FAMILIES}), receipt["catalog_sha256"],
          "memory.catalog", rid)
    for name in owner.FAMILIES:
        family = families[name]
        equal(owner.digest(owner.definition(name)), family["definition_sha256"], "memory.family", rid)
        expected = owner.case_groups(name, receipt["metadata"])
        equal(expected, [g["definition"] for g in family["groups"]], "memory.groups", rid)
        for selected, record in zip(expected, family["groups"], strict=True):
            setup = record["setup_commands"]
            equal(("passed", None), policy.memory_commands(setup, ["translation"], name), "memory.translation", rid)
            policy.memory_group_inputs(path, receipt, selected, record)
            commands.extend(setup)
            for variant in ("baseline", "o2"):
                equal(("passed", None), policy.memory_variant(path, receipt, selected, record, variant),
                      "memory.variant", rid)
                if selected["observe"]:
                    text, _ = policy.memory_publication(path, record["artifacts"][variant+"_ir"], variant)
                    for token in (b"call void @probe_scalar_boundary(", b"call ptr @probe_resolve_scalar(",
                                  b"call void @probe_process_view("):
                        require(token in text, "memory.observer", rid)
                commands.extend(record["variants"][variant]["commands"])

    stages = [r for r in rows if "stage" in r["request"]["inputs"]]
    for row, captured in zip(stages, commands, strict=True):
        actual = row["request"]
        terminal = row["expect"]
        wanted = dict(stage=actual["inputs"]["stage"], argv=actual["argv"], timeout_seconds=actual["deadline_s"],
                      inputs=actual["inputs"]["before"], outputs=terminal["effects"]["produced"],
                      inputs_after=terminal["effects"]["after"], returncode=terminal["status"],
                      stdout=bytes.fromhex(terminal["stdout"]).decode(), stderr=bytes.fromhex(terminal["stderr"]).decode(),
                      timed_out=False, started=True, seconds=0)
        equal(wanted, captured, "memory.handoff", row["id"])
    return len(commands)


def managed(work, folder, snapshot, lane, rows, ordinary, products):
    import memory_events as owner
    import qualification_evidence as policy
    path = snapshot/lane/"memory-events.json"
    raw = path.read_bytes()
    receipt = json.loads(raw)
    require(receipt["synthetic"] is True and receipt["capture_complete"] is True
            and receipt["collection_finished"] is True, "memory.incomplete", lane)
    equal("v2", policy.memory_producer_contract(receipt), "memory.schema", lane)
    actor = work.lanes[lane]
    equal([actor["revision"], actor["run"], actor["preset"]],
          [receipt["source_revision"], receipt["run_id"], receipt["configuration"]], "memory.producer", lane)
    trees = json.loads((HERE/"process-sources.json").read_bytes())
    equal(trees[actor["subject"]], receipt["production_source_objects"], "memory.trees", lane)
    identity = owner.source_identities(folder)
    for key in ("source_files", "source_files_after"):
        equal(identity, receipt[key], "memory.sources", lane)
    equal(owner.COMPARISON_POLICY, receipt["comparison_policy"], "memory.policy", lane)
    policy.bind_memory_command(rows[0]["request"]["argv"], receipt, "managed")
    policy.bind_memory_command(ordinary, receipt, "process")
    for key, expected in products.items():
        name = {"harness": "process_harness", "adapters": "abi_harness"}.get(key, key)
        equal(expected, receipt["tools"][name]["sha256"], "memory.tools", lane)
    identities = dict(receipt["tools"], readobj=receipt["reference"]["readobj"])
    for name, descriptor in identities.items():
        data = (path.parent/"products"/name).read_bytes()
        equal([len(data), sha(data)], [descriptor["size"], descriptor["sha256"]], "memory.tools", lane)

    result = reference(folder, receipt, rows)
    commands = managed_groups(path, receipt, rows)
    return dict(receipt=sha(raw), reference=result, commands=commands, families=len(receipt["families"]),
                hosted_applicability="unassessed")


def validate(work, folder, snapshot):
    streams = defaultdict(list)
    for row in work.rows.values():
        lane = row["identity"]["lane"]
        if lane.endswith(("/guest_process", "/guest_process_managed")):
            streams[lane].append(row)
    result = {}
    with imports(folder/"parent", DIFF+"reference"):
        for preset in ("dev", "sanitize", "release"):
            lane = preset+"/guest_process"
            rows = streams[lane]
            summary = result[lane] = consumers(work, snapshot, rows)
            summary["retirement"], products = retirement(work, snapshot, lane, rows)
            if preset == "release":
                require(lane+"_managed" not in streams, "process.selection", lane)
                continue
            second = lane+"_managed"
            previous = rows[0]["request"]["argv"]
            summary = result[second] = consumers(work, snapshot, streams[second])
            summary["managed"] = managed(work, folder/"parent", snapshot, second, streams[second], previous, products)
    equal(sorted(result), sorted(streams), "process.selection", work.name)
    return result
