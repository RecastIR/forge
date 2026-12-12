"""Capture ordinary nested success paths with the existing Windows/Wine launcher.

The producer links the unchanged retirement fixture object with a small reference
entry. It records actual return bits, runtime last error, inputs and effects before
calling output services. No Forge expected result is used to construct observations.
This collector verifies capture completeness; it does not declare differential
success or qualify Forge's native activations, terminal faults or ownership.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

from crt_streams import launch, producer_inputs


ROOTS = ("direct", "indirect", "runtime", "callback")
FILES = {root: f"executable-execution-retirement-reference-{root}.exe" for root in ROOTS}
FACTS = "execution-retirement-reference.json"
RECORD = struct.Struct("<8s14Q")
MARKER = b"EX2B1REF"
NATIVE_ROOTS = ("direct", "before_call", "indirect", "runtime", "runtime_then_fault",
                "callback", "repeat", "repeat_down", "exit_root")
NATIVE_SOURCES = ("tests/integration/test_process.py", "tests/integration/execution_observation.py",
                  "tests/support/process.cpp", "tests/support/abi_services.h",
                  "tests/fixtures/executable-execution-retirement.s", "tests/fixtures/generate.py")
NATIVE_PRODUCTS = ("forge", "lift_contract", "harness", "adapters", "runtime", "opt", "llc")
VARIANTS = ("retirement.ll", "retirement.o2.ll")
SNAPSHOT_FIELDS = ("result", "effects", "last_error", "stack", "active", "routing", "callback", "stacks")


def identical(left, right):
    """JSON equality that never treats a boolean or float as an observed integer."""
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def integer_payload(value):
    return type(value) is int or (type(value) is list and all(integer_payload(item) for item in value))


def producer(directory):
    declared = producer_inputs(directory)
    data = (directory / FACTS).read_bytes()
    if declared.get(FACTS) != hashlib.sha256(data).hexdigest():
        raise ValueError("retirement reference facts differ from the producer manifest")
    facts = json.loads(data)
    if facts.get("schema_version") != 1 or set(facts.get("references", {})) != set(ROOTS):
        raise ValueError("retirement reference scenario inventory differs")
    for root in ROOTS:
        entry = facts["references"][root]
        name = FILES[root]
        if (entry.get("file") != name or entry.get("sha256") != declared.get(name)
                or hashlib.sha256((directory / name).read_bytes()).hexdigest() != declared.get(name)):
            raise ValueError(f"{root}: retirement reference PE differs from the producer manifest")
    if not facts.get("fixture_input", {}).get("address"):
        raise ValueError("missing independently inspected original fixture input")
    return facts


def decode(data):
    if len(data) != RECORD.size:
        raise ValueError("missing, truncated or additional retirement reference record")
    marker, returned, last_error, address, count, initial_error, value, *effects = RECORD.unpack(data)
    if marker != MARKER:
        raise ValueError("malformed retirement reference marker")
    if not address or count != 0 or initial_error != 0:
        raise ValueError("retirement reference inputs differ from the selected success schedule")
    return dict(return_value=returned, last_error=last_error, effects=effects,
                inputs=dict(address=address, address_kind="payload", count=count,
                            last_error=initial_error, value=value))


def observe(directory, destination, wine):
    from provider_pair import environment, stream

    directory = directory.resolve()
    facts = producer(directory)
    backend = "wine" if wine else "windows"
    report = dict(schema_version=1, backend=backend, environment=environment(wine),
                  producer=dict(manifest_sha256=os.environ["PE_MANIFEST_SHA256"], facts=facts,
                                facts_sha256=hashlib.sha256((directory / FACTS).read_bytes()).hexdigest()),
                  comparison_performed=False,
                  scope="Ordinary nested success only; no terminal fault, native activation or ownership claim.",
                  cases={})
    destination.mkdir(parents=True, exist_ok=True)
    failures = []
    for root in ROOTS:
        entry = facts["references"][root]
        row = dict(file=entry["file"], pe_sha256=entry["sha256"], arguments=[], outcome="incomplete")
        report["cases"][root] = row
        try:
            child = launch(directory / entry["file"], [], wine, capture_output=True)
            row.update(exit_code=child.returncode & 0xffffffff,
                       stdout=stream(child.stdout), stderr=stream(child.stderr))
            if child.returncode != 0 or child.stderr:
                raise ValueError("reference entry did not complete its output and process exit")
            row["observation"] = decode(child.stdout)
            observed_input = row["observation"]["inputs"]
            if any(observed_input[key] != facts["fixture_input"][key] for key in ("count", "last_error", "value")):
                raise ValueError("reference input values differ from the producer's original fixture")
            row["outcome"] = "observed"
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error:
            row["reason"] = str(error)
            for name in ("stdout", "stderr"):
                captured = getattr(error, name, None)
                if captured is not None:
                    row[name] = stream(captured)
            for name in ("lifecycle", "record"):
                if getattr(error, name, None) is not None:
                    row[name] = getattr(error, name)
            failures.append(f"{root}: {error}")
    report["complete"] = not failures
    data = (json.dumps(report, indent=2) + "\n").encode("ascii")
    filename = f"execution-retirement-{backend}.json"
    (destination / filename).write_bytes(data)
    print(f"{filename} sha256={hashlib.sha256(data).hexdigest()} bytes={len(data)}")
    print(data.decode("ascii"), end="", flush=True)
    if failures:
        raise ValueError("\n".join(failures))
    return report


def captured_bytes(record):
    if "base64" in record:
        data = base64.b64decode(record["base64"], validate=True)
    elif "text" in record:
        data = record["text"].encode("ascii")
    else:
        raise ValueError("reference stream bytes were not retained")
    if len(data) != record["bytes"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise ValueError("reference stream identity differs")
    return data


def native_run(directory, *, historical_revision=None):
    """Read this fixture's one complete native owner receipt, without recursive discovery.

    Lifecycle/scenario correctness remains test_process.py's responsibility. Its
    successful, source-bound receipt and actual streams must survive intact before
    a reference comparator can reuse the observations. The inventory is deliberately
    specific to the nine retirement roots, two IR variants and paired observer runs.
    Historical v2 receipts retain their original interpretation and cannot satisfy
    the v3 scenario-specific return obligations through this current comparator.
    """
    directory = Path(directory)

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    def sha256(value):
        return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None

    require(directory.is_dir() and not directory.is_symlink(), "native evidence requires one retained run directory")
    require((directory / "manifest.json").is_file(), "native run manifest is absent")
    manifest_bytes = (directory / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    require(isinstance(manifest, dict) and manifest.get("schema") == "forge.execution-retirement-manifest.v3"
            and manifest.get("complete") is True, "native owner manifest is incomplete or unsupported")

    names = {"producer.json", "fixture.exe", "fixture.json"}
    expected = {}
    for root in NATIVE_ROOTS:
        for variant in VARIANTS:
            prefix = f"{root}-{'baseline' if variant == 'retirement.ll' else 'optimized'}"
            names.update(prefix + suffix for suffix in (".selected.ll", ".observed.ll", ".contract.json"))
            for traced in (False, True):
                record_name = prefix + ("-traced" if traced else "-raw")
                expected[record_name + ".record.json"] = (root, variant, traced, prefix, record_name)
                names.update(record_name + suffix for suffix in (".record.json", ".stdout", ".stderr"))
    inventory = manifest.get("records")
    require(type(inventory) is list and all(type(name) is str for name in inventory)
            and len(inventory) == 36 and inventory == list(expected),
            "native record inventory is incomplete, duplicated or mixed")
    files = {}
    require(type(manifest.get("files")) is list, "native file inventory is absent")
    for identity in manifest["files"]:
        require(type(identity) is dict and set(identity) == {"path", "bytes", "sha256"},
                "malformed native file identity")
        name = identity["path"]
        require(type(name) is str and name in names and name not in files, "unexpected or duplicate native file")
        require(type(identity["bytes"]) is int and identity["bytes"] >= 0 and sha256(identity["sha256"]),
                "malformed native file size or digest")
        files[name] = identity
    require(set(files) == names, "native retained files are incomplete")
    require({path.name for path in directory.iterdir()} == names | {"manifest.json"},
            "native directory contains missing, extra or mixed-run files")
    contents = {}
    for name in names | {"manifest.json"}:
        path = directory / name
        require(path.is_file() and not path.is_symlink(), "native retained file is not a regular file")
        if name == "manifest.json":
            continue
        data = path.read_bytes()
        require(len(data) == files[name]["bytes"] and hashlib.sha256(data).hexdigest() == files[name]["sha256"],
                f"{name}: native retained bytes differ from manifest")
        contents[name] = data
    require(identical(manifest.get("producer"), files["producer.json"]), "native producer identity differs")
    producer = json.loads(contents["producer.json"])
    require(type(producer) is dict and producer.get("schema") == "forge.execution-retirement-producer.v3"
            and producer.get("dirty") is False, "native producer is unsupported or has unbound local changes")
    configuration = producer.get("configuration")
    require(configuration in ("Debug", "Release", "RelWithDebInfo", "MinSizeRel")
            and configuration == manifest.get("configuration"), "native build configuration differs")
    require(producer.get("host", {}).get("system") == "Darwin"
            and producer.get("host", {}).get("machine") == "arm64", "native producer host is outside the qualified target")
    raw_sanitizers = producer.get("sanitizers_cache_value")
    require(type(raw_sanitizers) is str and type(producer.get("sanitizers_requested")) is bool
            and producer["sanitizers_requested"] == (raw_sanitizers.upper() in ("ON", "TRUE", "YES", "Y", "1"))
            and producer.get("generated_objects_sanitized") is False, "native sanitizer configuration is inconsistent")
    require(all(isinstance(producer.get(key), str) and re.fullmatch(r"[0-9a-f]{40}", producer[key])
                for key in ("revision", "tree")), "native source revision or tree is absent")
    repository = Path(__file__).resolve().parents[3]
    if historical_revision is None:
        sys.path.insert(0, str(repository / "tests/integration"))
        from process_inventory import SOURCES
        sources = {name: hashlib.sha256((repository / name).read_bytes()).hexdigest()
                   for name in (*NATIVE_SOURCES, *SOURCES)}
    else:
        # Explicit historical replay only. Never fall back on a current source mismatch.
        require(producer["revision"] == historical_revision, "different historical native revision")
        sources = {name: hashlib.sha256(subprocess.check_output(
            ["git", "show", historical_revision + ":" + name], cwd=repository)).hexdigest()
                   for name in NATIVE_SOURCES}
        require(sources[NATIVE_SOURCES[0]] == "64abcc4e5dff7cc46c0c9d9f5bdd18016d78ee52509e1de26c6ad6b390d9d21d",
                "unrecognized historical process owner")
    require(producer.get("sources_sha256") == sources, "native owner sources differ from the reviewed comparator checkout")
    products = producer.get("products_sha256", {})
    require(type(products) is dict and set(products) == set(NATIVE_PRODUCTS)
            and all(sha256(value) for value in products.values()) and sha256(producer.get("cmake_cache_sha256")),
            "native build product identities are incomplete")

    records = []
    for path, (root, variant, traced, prefix, record_name) in expected.items():
        record = json.loads(contents[path])
        require(type(record) is dict and record.get("schema") == "forge.execution-retirement.v3"
                and record.get("root") == root and record.get("variant") == variant
                and type(record.get("traced")) is bool and record["traced"] is traced
                and record.get("record_path") == path, "native record does not match its declared scenario")
        require(record.get("producer_sha256") == files["producer.json"]["sha256"]
                and record.get("configuration") == configuration, "native record mixes producers or configurations")
        require(record.get("validated") is True and record.get("raw_instrumented_match") is True
                and type(record.get("native_returncode")) is int and record["native_returncode"] == 0
                and ("native_timeout" not in record or record["native_timeout"] is False),
                "native owner did not successfully complete and pair this record")
        require(record.get("pe_sha256") == files["fixture.exe"]["sha256"], "native record fixture identity differs")
        for key, name in (("selected_ir", prefix + ".selected.ll"), ("contract_identity", prefix + ".contract.json"),
                          ("stdout", record_name + ".stdout"), ("stderr", record_name + ".stderr")):
            require(identical(record.get(key), files[name]), f"{path}: native {key} identity differs")
        require(record.get("ir_sha256") == files[prefix + (".observed.ll" if traced else ".selected.ll")]["sha256"]
                and sha256(record.get("object_sha256")) and sha256(record.get("executable_sha256")),
                "native selected IR or product identity differs")
        require(identical(record.get("contract"), json.loads(contents[prefix + ".contract.json"])),
                "native scenario contract differs from retained contract")
        require(record["contract"].get("schema") == "forge.execution-retirement-scenario.v3",
                "native scenario contract lacks v3 return outcome obligations")
        events = [json.loads(line) for line in contents[record_name + ".stdout"].decode().splitlines()
                  if line.startswith("{")]
        require(events and identical(record.get("events"), events) and not contents[record_name + ".stderr"],
                "native events differ from retained stdout or stderr is nonempty")
        require(all(type(event) is dict and type(event.get("event")) is str
                    and type(event.get("execution")) is int
                    and all(integer_payload(value) for key, value in event.items() if key != "event")
                    for event in events), "native event fields must contain exact observed integers")
        inputs = record.get("inputs")
        require(type(inputs) is list and inputs and all(type(case) is dict
                and type(case.get("address")) is int and type(case.get("count")) is int for case in inputs),
                "native input schedule is absent or malformed")
        executions = [event["execution"] for event in events]
        require(executions == sorted(executions) and set(executions) == set(range(1, len(inputs) + 1)),
                "native execution schedule differs from retained inputs")
        retired = [event for event in events if event["event"] == "retired"]
        require([event["execution"] for event in retired] == list(range(1, len(inputs) + 1)),
                "native retirement observations are missing or duplicated")
        observations = []
        for case, event in zip(inputs, retired):
            require(all(key in event for key in (*SNAPSHOT_FIELDS, "progress")), "native retired snapshot is incomplete")
            require(type(event["result"]) is list and len(event["result"]) == 7
                    and type(event["effects"]) is list and len(event["effects"]) == 8
                    and type(event["last_error"]) is int, "native result or retained effects are malformed")
            observations.append({key: event[key] for key in SNAPSHOT_FIELDS}
                                | dict(progress=event["progress"] if case.get("pending") is not None else None))
        require(identical(record.get("observations"), observations), "native observations differ from retained events")
        records.append(record)
    for raw, traced in zip(records[::2], records[1::2]):
        require(all(identical(raw.get(key), traced.get(key)) for key in ("inputs", "observations", "bodies", "contract")),
                "native raw/instrumented observations or scenario bindings differ")
    return dict(records=records, producer=producer,
                manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
                producer_sha256=files["producer.json"]["sha256"],
                records_sha256={name: files[name]["sha256"] for name in expected})


def compare(native, reference):
    """Compare actual successful-input observations, independently of Forge expectations.

    native is the exact directory containing one complete v3 owner manifest. The
    native owner validates scenario/lifecycle semantics; native_run authenticates
    its completion, provenance, paired observations and retained byte identities.
    """
    if (reference.get("schema_version") != 1 or reference.get("complete") is not True
            or set(reference.get("cases", {})) != set(ROOTS)):
        raise ValueError("reference capture is incomplete")
    retained = native_run(native)
    records = retained["records"]
    facts = reference["producer"]["facts"]
    if any(facts.get("sources", {}).get(name) != retained["producer"]["sources_sha256"]["tests/fixtures/" + name]
           for name in ("executable-execution-retirement.s", "generate.py")):
        raise ValueError("native and reference fixture source identities differ")
    observed = {}
    for root, case in reference["cases"].items():
        actual = decode(captured_bytes(case["stdout"]))
        if (case["outcome"] != "observed" or type(case["exit_code"]) is not int
                or case["exit_code"] != 0 or captured_bytes(case["stderr"])
                or not identical(actual, case["observation"]) or case["pe_sha256"] != facts["references"][root]["sha256"]
                or case["file"] != facts["references"][root]["file"]):
            raise ValueError(f"{root}: reference observation disagrees with retained capture")
        if any(actual["inputs"][key] != facts["fixture_input"][key] for key in ("count", "last_error", "value")):
            raise ValueError(f"{root}: reference input values differ")
        observed[root] = actual

    expected = {(root, variant, traced) for root in ROOTS
                for variant in VARIANTS for traced in (False, True)}
    selected = {}
    for record in records:
        if record.get("schema") != "forge.execution-retirement.v3":
            raise ValueError("native record is not the corrected retirement observation schema")
        root = record["root"]
        if root not in ROOTS:
            continue
        key = (root, record["variant"], record["traced"])
        if key not in expected or key in selected or type(record["traced"]) is not bool:
            raise ValueError("unexpected or duplicate native reference scenario")
        if record["pe_sha256"] != facts["fixture_sha256"]:
            raise ValueError("native and reference original fixture identities differ")
        selected[key] = record
    if set(selected) != expected:
        raise ValueError("native baseline/O2 raw/instrumented reference coverage is incomplete")

    comparisons = []
    for (root, variant, traced), record in sorted(selected.items()):
        retired = {}
        for event in record["events"]:
            if event["event"] == "retired":
                if event["execution"] in retired:
                    raise ValueError("duplicate native retirement observation")
                retired[event["execution"]] = event
        applicable = [number for number, inputs in enumerate(record["inputs"], 1)
                      if inputs["address"] == facts["fixture_input"]["address"] and inputs["count"] == 0]
        if not applicable:
            raise ValueError(f"{root}: no native input corresponding to the successful reference")
        reference_case = observed[root]
        expected_value = dict(result=[1, 0, reference_case["return_value"], 0, 0, 0, 0],
                              effects=reference_case["effects"], last_error=reference_case["last_error"])
        for execution in applicable:
            if execution not in retired:
                raise ValueError("missing native retirement for a reference input")
            actual = {key: retired[execution][key] for key in expected_value}
            differences = [key for key in expected_value if actual[key] != expected_value[key]]
            comparisons.append(dict(root=root, variant=variant, traced=traced, execution=execution,
                                    actual=actual, reference=expected_value, differences=differences))
    return dict(schema_version=1, comparison_performed=True,
                scope="Successful direct, indirect, runtime and initializer result/effects/last-error observations only.",
                fixture_sha256=facts["fixture_sha256"],
                native_producer=retained["producer"], native_manifest_sha256=retained["manifest_sha256"],
                native_producer_sha256=retained["producer_sha256"], native_records=retained["records_sha256"],
                passed=all(not case["differences"] for case in comparisons), comparisons=comparisons)


def compare_retained(native, reference_path, destination):
    reference_bytes = reference_path.read_bytes()
    result = compare(native, json.loads(reference_bytes))
    result.update(reference_sha256=hashlib.sha256(reference_bytes).hexdigest(),
                  comparator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "execution-retirement-comparison.json").write_text(json.dumps(result, indent=2) + "\n")
    if not result["passed"]:
        raise ValueError("native guest-visible observations differ from the independent reference")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="producer directory, or reference JSON with --compare-native")
    parser.add_argument("output", type=Path)
    parser.add_argument("--compare-native", type=Path, help="one retained native run directory")
    arguments = parser.parse_args()
    if arguments.compare_native:
        compare_retained(arguments.compare_native, arguments.source, arguments.output)
    else:
        observe(arguments.source, arguments.output, os.environ.get("FORGE_WINE"))
