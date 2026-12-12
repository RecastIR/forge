"""Measure only the report-dependent portions of existing Python operations."""
from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import platform
import shutil
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter_ns
from unittest.mock import patch
from xml.etree import ElementTree as ET

from adapter import invoke, require
from reports import HERE, ROOT, assert_equal, digest, prepare, read_json

sys.path.insert(0, str(ROOT / "tests/differential"))
import compare_hosts
import host_evidence as host
import lift_inventory
import native_oracles as owner

spec = importlib.util.spec_from_file_location("trials", ROOT / "tools/qualify-native-ctest.py")
trial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trial)

BINARY = ROOT / "build/tools/bin/ctest-junit"
REPORT = "required-tests.xml"
DEV = "hosted-third-dev"
RELEASE = "hosted-third-release"
FAIL = "hosted-second-sanitize"
INVENTORY = Path("tests/integration/lift-inventory.json")
SAMPLES = 20


def setup(work):
    records = prepare(BINARY, work)
    dev = (work / DEV / REPORT).read_bytes()
    for label, raw in [("malformed", dev[:-25]), ("anonymous", dev.replace(b"<testcase name=", b"<testcase absent=", 1)),
                       ("bad-config", dev)]:
        folder = work / label
        folder.mkdir()
        (folder / REPORT).write_bytes(raw)
        records.append(dict(id=label, derived_from=DEV, member_sha256=digest(raw)))
    bad = work / "bad-config" / INVENTORY
    bad.parent.mkdir(parents=True)
    bad.write_bytes(b"{}")
    records[-1]["inventory_sha256"] = digest(bad.read_bytes())
    return records


def admission(folder, project):
    tests = host.read(folder / "inventory.json")["tests"]
    lift_inventory.validate_configuration(tests)
    configured = [t["name"] for t in tests]
    result = project(folder / REPORT)
    require(set(result["behavior"]) == set(owner.BEHAVIOR_TESTS) and all(result["behavior"].values()),
            "Incomplete deterministic CTest streams")
    rows = result["cases"]
    require(not result["missing_oracles"] and len(configured) == len(set(configured))
            and [r[0] for r in rows] == sorted(configured)
            and all(r[1:] == ["run", False, False, False] for r in rows), "rejected executed inventory")
    return result


def verify_project(folder, model, project):
    # Reopen the actual baseline producer, without pretending it is a matched-host receipt.
    product = host.read(folder / "producer.json")
    identity = host.read(folder.parent / "producer-input.json")
    shared = []

    def once(directory):
        shared.append(admission(directory, project))

    check = once if model.endswith("once") else host.native_tests
    with patch.object(host, "native_tests", check):
        observed = host.verify(folder, "dev", "macos-26", "baseline", identity["run"], identity["revision"])
    require(observed == product["host"], "host mismatch")
    with patch.object(compare_hosts, "junit_evidence", project):
        value = shared[0] if shared else compare_hosts.junit_evidence(folder / REPORT)
    # End at the comparison key. No differential artifacts get moved or certified.
    return compare_hosts.comparable(dict(host=observed, observation=value, products=product["products"]))[3]


def trial_cycle(work, report, project, once):
    # Exercise the real measure -> behavior.json -> compare path. Only supply fixed non-JUnit inputs.
    identity = {"forge": "control"}
    plan = {"rounds": [[1]], "preset": "dev"}
    resources = dict(seconds=1, peak_rss={"rss_kib": 1}, ctest_exit=0, timed_out=False, sample_errors=[],
                     process_samples=1, cleanup={"after_settling": []})

    def supply(build, path, workers, profile):
        (path / REPORT).write_bytes(report)
        (path / "ctest.log").write_text("control")
        (path / "processes.jsonl.gz").write_bytes(b"x")
        trial.write_json(path / "resources.json", resources)
        return resources

    original = trial.read_trial
    baseline = None

    def read(path):
        nonlocal baseline
        if not once or path != trial.trial_dir(work, 1, 1):
            return original(path)
        if baseline is None:
            baseline = original(path)
        return baseline

    with patch.multiple(trial, junit_evidence=project, run_ctest=supply, read_trial=read,
                        manifest=lambda _: {"fixture": "control"}, build_identity=lambda _: identity,
                        capture=lambda *a, **k: {"exit": 0, "stdout": "control", "stderr": ""}), redirect_stdout(io.StringIO()):
        trial.measure(work / "dev", work, 1, [1])
        return trial.compare(work, plan)


def benchmark(work, label, mode, model):
    path = work / label / REPORT
    root = path.parent if label == "bad-config" else ROOT
    calls = 0

    def project(report):
        nonlocal calls
        calls += 1
        if model.startswith("go"):
            return invoke(BINARY, root, report)
        return owner.junit_evidence(report)

    if mode in ("filter", "gate"):
        suite = "release" if label == RELEASE else "native"
        args = [BINARY, "--policy", "--root", ROOT] if model == "go" else [sys.executable, "-B", owner.__file__]
        args.extend(["--suite", suite])
        args.extend(["--ctest-regex"] if mode == "filter" else ["--", path])
        start = perf_counter_ns()
        result = subprocess.run(args, capture_output=True, timeout=15)
        elapsed = perf_counter_ns() - start
        value = (result.returncode, result.stdout.hex(), result.stderr.hex())
        return elapsed, value, 1

    with patch.object(lift_inventory, "__file__", str(root / INVENTORY.with_name("lift_inventory.py"))):
        if mode == "trial":
            data = path.read_bytes()
            with tempfile.TemporaryDirectory(dir=work) as directory:
                where = Path(directory)
                (where / "setup").mkdir()
                shutil.copyfile(work / DEV / "inventory.json", where / "setup/inventory.json")
                trial.write_json(where / "setup/build-identity.json", {"forge": "control"})
                start = perf_counter_ns()
                value = trial_cycle(where, data, project, model.endswith("once"))
                elapsed = perf_counter_ns() - start
                saved = trial.read_json(trial.trial_dir(where, 1, 1) / "behavior.json")
                value = [value, saved.get("missing_oracles"), saved.get("junit_error", "").replace(directory, "<trial>")
                         .replace(str(work), "<work>")]
        else:
            start = perf_counter_ns()
            try:
                value = verify_project(path.parent, model, project) if mode == "host" else project(path)
            except (KeyError, OSError, ET.ParseError, ValueError) as exc:
                value = dict(error=type(exc).__name__, message=str(exc).replace(str(work), "<work>"))
            elapsed = perf_counter_ns() - start
    return elapsed, value, calls if model.startswith("go") else 0


def peak(work, label, mode, model):
    # Linux getrusage can inherit the pre-exec high-water mark. Use the new
    # interpreter's VmHWM and have GNU time fork each measured executable.
    original = subprocess.run
    with tempfile.NamedTemporaryFile(dir=work) as log:
        def instrument(command, **kwargs):
            return original([shutil.which("time"), "-q", "-a", "-o", log.name, "-f", "%M", *command], **kwargs)

        with patch("subprocess.run", instrument):
            _, _, calls = benchmark(work, label, mode, model)
        children = [int(row) for row in log.read().splitlines()]
    require(len(children) == calls and all(children), "invalid child accounting")
    status = Path("/proc/self/status").read_text().splitlines()
    return [next(int(line.split()[1]) for line in status if line.startswith("VmHWM:")), max(children, default=0)]


def memory(work, label, mode, model):
    command = [sys.executable, "-B", __file__, "--rss", work, label, mode, model]
    return [read_json(subprocess.check_output(command, timeout=60)) for _ in range(3)]


def series(work, label, mode):
    models = ["python", "go"]
    if mode in ("host", "trial"):
        models += ["python-once", "go-once"]
    values = {}
    samples = {m: [] for m in models}
    for index in range(SAMPLES):
        rotated = models[index % len(models):] + models[:index % len(models)]
        for model in rotated:
            ns, result, count = benchmark(work, label, mode, model)
            assert_equal(values.setdefault(model, [result, count]), [result, count])
            samples[model].append(ns)

    expected = values["python"][0]
    metrics = {}
    for model, (value, count) in values.items():
        if mode in ("filter", "gate"):
            assert_equal(value, expected)
            assert_equal(value[0], int(mode == "gate" and label == FAIL))
            outcome = {"exit": value[0], "stdout_hex": value[1], "stderr_hex": value[2]}
        elif mode == "trial":
            assert_equal(value[0], label == DEV)
            if label in ("malformed", "anonymous", "bad-config"):
                if model.startswith("go"):
                    wanted = {"malformed": "xml/malformed_xml", "anonymous": "policy/missing_name",
                              "bad-config": "input_access/lift_inventory"}[label]
                    require(value[2].startswith(wanted), "lost diagnostic")
                elif label == "bad-config":
                    assert_equal(value[1:], [list(lift_inventory.GROUPS), ""])
                else:
                    require(value[2] and value == expected, "lost Python diagnostic")
            else:
                assert_equal(value, expected)
            outcome = value
        elif label in ("malformed", "anonymous", "bad-config") and "error" in value:
            if model == "python":
                assert_equal(value["error"], {"malformed": "ParseError", "anonymous": "KeyError"}.get(label))
            if model == "go":
                code = {"malformed": "malformed_xml", "anonymous": "missing_name", "bad-config": "lift_inventory"}[label]
                require("/" + code + " " in value["message"], "wrong error")
            outcome = value
        else:
            require("error" not in value and label not in ("anonymous", "malformed"), "unexpected projection")
            require(label != "bad-config" or model == "python", "Go accepted invalid configuration")
            assert_equal(value, expected)
            if label == "bad-config":
                assert_equal(value["missing_oracles"], list(lift_inventory.GROUPS))
            outcome = dict(rows=len(value["cases"]), missing=value["missing_oracles"],
                           sha256=digest(json.dumps(value, sort_keys=True).encode()))
        metrics[model] = dict(median_ns=median(samples[model]), samples_ns=samples[model], children=count,
                              rss_kib=memory(work, label, mode, model), outcome=outcome)
    return dict(input=label, operation=mode, metrics=metrics)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--rss":
        print(json.dumps(peak(Path(sys.argv[2]), *sys.argv[3:])))
        return

    with tempfile.TemporaryDirectory(dir=ROOT / "build") as directory:
        work = Path(directory)
        reports = setup(work)
        source = next(row for row in reports if row["id"] == DEV)
        producer = source["tested_producer"]
        trial.write_json(work / "producer-input.json",
                         dict(run=f'{source["run"]}-{source["attempt"]}-{producer}', revision=producer))
        samples = []
        for mode, labels in [("filter", (DEV, RELEASE)), ("gate", (DEV, RELEASE, FAIL)), ("host", (DEV,)),
                             ("project", (DEV, RELEASE, FAIL, "anonymous", "malformed", "bad-config")),
                             ("trial", (DEV, FAIL, "anonymous", "malformed", "bad-config"))]:
            for label in labels:
                row = series(work, label, mode)
                print(mode, label, {m: (v["median_ns"] / 1e6, v["children"]) for m, v in row["metrics"].items()}, flush=True)
                samples.append(row)
        record = dict(host=platform.uname()._asdict(), python=platform.python_version(),
                      binary_sha256=digest(BINARY.read_bytes()), inventory_sha256=digest((ROOT / INVENTORY).read_bytes()),
                      reports=reports, measurements=samples)
        del record["host"]["node"]
        trial.write_json(ROOT / "build/callers.json", record)


if __name__ == "__main__":
    main()
