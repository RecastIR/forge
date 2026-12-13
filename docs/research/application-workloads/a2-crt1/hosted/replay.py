"""Replay the archived A2.CRT.1c attempt from a disposable checkout of its tested merge."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import struct
import subprocess
import sys
import tarfile
from xml.etree import ElementTree
from zipfile import ZipFile


def check(condition, description):
    if not condition:
        raise ValueError(description)


def unique(pairs):
    values = {}
    for key, value in pairs:
        check(key not in values, f"duplicate JSON field: {key}")
        values[key] = value
    return values


def decode(text):
    return json.loads(text, object_pairs_hook=unique)


def read(path):
    return decode(path.read_bytes())


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def only(paths):
    path, = paths
    return path


def document(value):
    return json.dumps(value, indent=2, sort_keys=True) + "\n"


def extract(zipped, dest):
    if dest.is_dir():
        return
    pending = dest.with_suffix(".extract")
    if pending.exists():
        shutil.rmtree(pending)
    pending.mkdir()
    with ZipFile(zipped) as archive:
        paths = set()
        for entry in archive.infolist():
            path = PurePosixPath(entry.filename)
            kind = stat.S_IFMT(entry.external_attr >> 16)
            if (not path.parts or path.is_absolute() or ".." in path.parts or "\\" in entry.filename or
                    ":" in path.parts[0] or path in paths or kind not in (0, stat.S_IFDIR, stat.S_IFREG)):
                raise ValueError(f"unsafe member: {entry.filename!r}")
            paths.add(path)
            target = pending.joinpath(*path.parts)
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)
    pending.rename(dest)

class Campaign:
    def __init__(self, evidence, output):
        self.root = evidence
        self.output = output
        self.github = evidence / "github"
        self.preflight = evidence / "preflight"
        self.logs = evidence / "logs"
        self.archives = evidence / "archives"
        self.artifacts = output / "artifacts"
        self.review = read(self.preflight / "review.json")
        self.base = self.review["base"]
        self.tested = (self.github / "tested-merge.sha").read_text().strip()
        self.trigger = (self.preflight / "trigger.sha").read_text().strip()
        self.run_id = 49135161482
        self.identity = f"{self.run_id}-1-{self.tested}"
        self.env = dict(os.environ, FORGE_TEST_RUN_ID=self.identity, FORGE_STYLE_BASE=self.base)
        self.env.pop("GITHUB_STEP_SUMMARY", None)
        self.artifact_rows = read(self.github / "artifacts.json")["artifacts"]
        self.artifact_names = {str(row["id"]): row["name"] for row in self.artifact_rows}
        self.jobs = {row["name"]: row for row in read(self.github / "jobs.json")["jobs"]}
        self.needs = None
        self.raw_needs = None
        self.errors = []
        self.result = {}

    def describe_error(self, error):
        message = str(error)
        for path, marker in ((self.artifacts, "<artifacts>"), (self.output, "<output>"),
                             (self.root, "<evidence>"), (Path.cwd(), "<checkout>")):
            message = message.replace(str(path), marker)
        return message.replace(sys.executable, "python3.12")

    def attempt(self, name, fn):
        try:
            self.result[name] = fn()
        except (ValueError, OSError, KeyError, IndexError, TypeError, subprocess.SubprocessError) as error:
            self.errors.append(dict(check=name, error=self.describe_error(error)))

    def report(self, name, value):
        (self.output / name).write_text(document(value))

    def identity_and_jobs(self):
        tree = self.review["tree"]
        check(git("rev-parse", "HEAD", "HEAD^{tree}").splitlines() == [self.tested, tree],
              "checkout must be the tested merge")
        check(not git("status", "--porcelain"), "replay checkout must be clean")
        review = self.review["reviewed_head"]
        for path, sha, parents in (
            (self.preflight / "merge.commit", self.review["preflight_merge"], [self.base, review]),
            (self.preflight / "trigger.commit", self.trigger, [review]),
            (self.github / "tested-merge.commit", self.tested, [self.base, self.trigger]),
        ):
            check(git("hash-object", "-t", "commit", str(path)) == sha, f"Git object {path.name}")
            headers = path.read_text().split("\n\n", 1)[0].splitlines()
            check(headers[0] == f"tree {tree}" and [s[7:] for s in headers if s.startswith("parent ")] == parents,
                  f"integration tree or parents: {path.name}")
        check(digest(Path(".github/workflows/ci.yml")) == self.review["workflow_sha256"], "tested workflow")
        queues = list((self.preflight / "queues").glob("*.json"))
        check(len(queues) == 10 and all(read(path)["total_count"] == 0 for path in queues), "launch queues")
        snapshots = [decode(line) for line in (self.github / "watch.jsonl").read_text().splitlines()]
        check(snapshots and all(row["id"] == self.run_id and row["run_attempt"] == 1
                                for snap in snapshots for rows in snap["recent"].values() for row in rows),
              "overlapping campaign")
        final_triggers = read(self.github / "trigger-runs.final.json")
        check(final_triggers["total_count"] == 1 and final_triggers["workflow_runs"][0]["id"] == self.run_id,
              "extra trigger or attempt")
        run = read(self.github / "run.json")
        check((run["id"], run["head_sha"], run["run_attempt"], run["event"], run["path"]) ==
              (self.run_id, self.trigger, 1, "pull_request", ".github/workflows/ci.yml") and
              [entry["number"] for entry in run["pull_requests"]] == [126], "workflow identity")
        jobs = {}
        for name, job in self.jobs.items():
            check((job["run_id"], job["run_attempt"], job["head_sha"]) ==
                  (self.run_id, 1, self.trigger), f"{name} job identity")
            log = self.logs / f"{name}.log"
            if job["conclusion"] == "success":
                check(re.search(r"(?m)^.*Z " + self.tested + r"$", log.read_text()), f"{name} checkout evidence")
            jobs[name] = dict(id=job["id"], conclusion=job["conclusion"], labels=job["labels"])
        counts = Counter(row["conclusion"] for row in jobs.values())
        self.result["job_inventory"] = jobs
        check(run["conclusion"] == "success" and set(jobs) == set(self.review["jobs"])
              and counts == {"success": 16}, f"workflow={run['conclusion']}, jobs={dict(counts)}")
        check(all(jobs[f"macos-{role}"]["labels"] == ["macos-26"] for role in ("dev", "sanitize", "presets")),
              "macOS allocations")
        limits = {}
        for role in ("dev", "sanitize", "presets"):
            log = (self.logs / f"macos-{role}.log").read_text()
            build_workers = set(re.findall(r"(?m)CMAKE_BUILD_PARALLEL_LEVEL: (\d+)$", log))
            ctest_workers = set(re.findall(r"(?m)CTEST_PARALLEL_LEVEL: (\d+)$", log))
            expected = {str(self.review["ctest_workers"][role])} if role != "presets" else set()
            check(build_workers == {str(self.review["build_workers"])} and ctest_workers == expected,
                  f"{role} worker policy")
            limits[role] = dict(build=int(only(build_workers)),
                                ctest=int(only(ctest_workers)) if ctest_workers else 1)
        return dict(run=self.run_id, attempt=1, base=self.base, reviewed_head=review, trigger=self.trigger,
                    tested_merge=self.tested, tree=tree, monitor_snapshots=len(snapshots),
                    job_outcomes=dict(counts), workers=limits)

    def collection(self):
        receipt = read(self.github / "collection.json")
        self.artifacts.mkdir(exist_ok=True)
        for error in receipt["errors"]:
            self.errors.append(dict(check="collection", error=f"{error['name']}: {error['error']}"))
        check(len(self.artifact_names) == len(self.artifact_rows), "duplicate artifact ID")
        by_id = {row["id"]: row for row in receipt["archives"]}
        check(len(by_id) == len(receipt["archives"]), "duplicate collected archive")
        log_rows = {}
        uploads = {}
        for row in receipt["logs"]:
            log = self.logs / row["log"]
            check(row["id"] == self.jobs[row["name"]]["id"] and digest(log) == row["sha256"], row["log"])
            log_rows[row["name"]] = row["id"]
            for name, artifact_id in re.findall(
                    r"Artifact ([-\w.]+) has been successfully uploaded! Final size is \d+ bytes\. Artifact ID is (\d+)",
                    log.read_text()):
                uploads.setdefault(int(artifact_id), []).append((row["name"], name))
        records = {}
        for row in self.artifact_rows:
            try:
                recorded = by_id[row["id"]]
                zipped = self.archives / f"{row['id']}.zip"
                check(row["workflow_run"]["id"] == self.run_id and row["workflow_run"]["head_sha"] == self.trigger
                      and row["name"] == recorded["name"] and row["digest"] == f"sha256:{digest(zipped)}"
                      and row["digest"] == "sha256:" + recorded["sha256"]
                      and row["size_in_bytes"] == zipped.stat().st_size == recorded["bytes"], row["name"])
                extract(zipped, self.artifacts / row["name"])
                job, name = only(uploads[row["id"]])
                check(name == row["name"], f"{name}: uploader artifact name differs")
                records[name] = dict(id=row["id"], job=job, job_id=log_rows[job], sha256=recorded["sha256"],
                                     bytes=recorded["bytes"])
            except (ValueError, OSError, KeyError) as error:
                self.errors.append(dict(check="artifact", error=f"{row['name']}: {error}"))
        self.report("artifact-producers.json", records)
        return dict(archives=len(records), logs=len(log_rows), inventory=records)

    def bind_gate_inputs(self):
        raw, = re.findall(r"   JOBS: (\{.*?^\})$", (self.logs / "regression-gate.log").read_text(), re.M | re.S)
        self.raw_needs = raw
        self.needs = decode(raw)
        check(set(self.needs) == set(self.review["jobs"]) - {"regression-gate"}, "gate dependency inventory")
        for job, record in self.needs.items():
            check(job in self.jobs and record["result"] == self.jobs[job]["conclusion"], f"{job} result differs")
            for name, value in record["outputs"].items():
                if name.endswith("artifact_id") and value:
                    artifact = self.artifact_names[value]
                    check(self.result["collection"]["inventory"][artifact]["job"] == job,
                          f"{job}.{name}: artifact producer mismatch")
                if name.endswith("evidence_run_id") and value:
                    check(value == self.identity, f"{job}.{name}: wrong run identity")
        return dict(dependencies=len(self.needs))

    def outputs(self, job):
        return self.needs[job]["outputs"]

    def artifact_id(self, job, stem):
        key = "artifact_id" if stem == "artifact" else f"{stem}_artifact_id"
        return self.outputs(job)[key]

    def input_files(self, job, stem, artifact_name=None):
        name = self.artifact_names[self.artifact_id(job, stem)]
        check(artifact_name is None or name == artifact_name, f"{job}.{stem} artifact type")
        return self.artifacts / name

    def downloaded(self, consumer, producer, stem):
        artifact_id = self.artifact_id(producer, stem)
        name = self.artifact_names[artifact_id]
        row = self.result["collection"]["inventory"][name]
        expected = f"{name} (ID: {artifact_id}, Size: {row['bytes']}, Expected Digest: sha256:{row['sha256']})"
        check(expected in (self.logs / f"{consumer}.log").read_text(),
              f"{consumer} download for {producer}.{stem} differs")

    def input_manifest(self, stem, artifact_name, inventory):
        folder = self.input_files("macos-dev", stem, artifact_name)
        manifest = folder / "SHA256SUMS"
        check(digest(manifest) == self.outputs("macos-dev")[stem + "_sha256"], stem + " digest")
        hashes = {}
        for row in manifest.read_text().splitlines():
            value, filename = row.split("  ", 1)
            check(filename not in hashes, f"{stem}: duplicate fixture {filename}")
            hashes[filename] = value
        check(set(hashes) == set(inventory) and
              hashes == {file.name: digest(file) for file in folder.iterdir() if file.name != "SHA256SUMS"},
              f"{stem} input inventory")
        return folder, hashes

    def conditional(self):
        import crt_abort
        import virtual_query
        from termination import observe as termination

        dev = self.outputs("macos-dev")
        check(dev["capture_requested"] == dev["query_requested"] == "true", "conditional flags")
        required = dict.fromkeys(("termination", "abort", "query", "sdk"), "success")
        check(decode(self.outputs("legacy-windows-capture")["stages"]) == required and
              decode(self.outputs("wine-query-capture")["stages"]) == {"query": "success"},
              "conditional stage or SDK outcome")
        _, term_hashes = self.input_manifest(
            "termination", "termination-inputs",
            Path("tests/differential/reference/termination/inputs.txt").read_text().splitlines(),
        )
        abort_input, abort_hashes = self.input_manifest(
            "abort", "abort-inputs", [f"crt-abort-{suffix}.exe" for suffix in crt_abort.VARIANTS],
        )
        query_input, query_hashes = self.input_manifest(
            "query", "query-inputs", virtual_query.HERE.joinpath("virtual-query-inputs.txt").read_text().splitlines(),
        )

        term_dir = self.artifacts / "legacy-windows-observations"
        term = read(term_dir / "results.json")
        term_env = term["environment"]
        check(term["pe_sha256"] == term_hashes and (term_env["run"], term_env["commit"]) ==
              (str(self.run_id), self.tested), "termination producer identity")
        reference = Path("tests/differential/fixtures/startup/termination/windows-raw.zip")
        termination.verify(term, reference, term_env["startup_probe_path"])
        for name, case in term["observations"].items():
            folder = term_dir / name
            for stream in ("stdout", "stderr", "buffered"):
                if stream + "_hex" in case:
                    check((folder / (stream + ".bin")).read_bytes().hex() == case[stream + "_hex"],
                          f"{name} {stream} bytes")
            if "startup" in case:
                check(termination.startup_fields((folder / "record.bin").read_bytes()) == case["startup"], name)
        self.report("legacy-windows-termination.json", termination.comparable(
            term["observations"], launch_path=term_env["startup_probe_path"]))

        abort_dir = self.artifacts / "windows-crt-abort-observations"
        abort = read(abort_dir / "results.json")
        expected_abort = crt_abort.reference("windows")
        check(abort["environment"]["run"] == str(self.run_id) and
              abort["inputs"] == abort_hashes == crt_abort.checked_inputs(abort_input, expected_abort["inputs"]),
              "abort producer identity")
        observed_abort = {}
        for variant in crt_abort.VARIANTS:
            for mode in crt_abort.modes(variant):
                name = f"{variant}-{mode}"
                folder = abort_dir / name
                match = re.fullmatch(r"exit=(\d+)\s*", (folder / "observation.txt").read_text())
                check(match is not None, f"{name} child exit")
                observed_abort[name] = dict(status=int(match[1]), stdout=(folder / "stdout.bin").read_bytes().hex(),
                                            stderr=(folder / "stderr.bin").read_bytes().hex()
                                            if mode in ("pipe", "file") else None)
        check(observed_abort == abort["cases"] == expected_abort["cases"], "abort contract")
        self.report("legacy-windows-abort.json", observed_abort)

        for key in ("termination", "abort", "query"):
            self.downloaded("legacy-windows-capture", "macos-dev", key)
        self.downloaded("wine-query-capture", "macos-dev", "query")
        query_counts = {}
        for backend in ("windows", "wine"):
            folder = self.artifacts / f"{backend}-query-observations"
            raw = read(folder / "raw.json")
            check(raw["environment"]["run"] == str(self.run_id) and raw["inputs"] == query_hashes
                  and raw["manifest"] == dev["query_sha256"], f"{backend} query producer identity")
            observed = {}
            for pe, args, markers in virtual_query.cases():
                key = " ".join([pe, *args])
                child = raw["cases"][key]
                check(child["status"] == 42 and not child["stderr"], f"{backend}: {key} child")
                rows = virtual_query.decode(bytes.fromhex(child["stdout"]), markers)
                check(rows == child["records"], f"{backend}: {key} raw rows")
                observed[key] = virtual_query.contract(rows, virtual_query.image_size(query_input / pe))
            bound = dict(inputs=query_hashes, cases=observed)
            check(set(observed) == set(raw["cases"]) and bound == read(folder / "observed.json")
                  and bound == virtual_query.reference(backend, query_input), f"{backend} query contract")
            self.report(f"{backend}-query-observations.json", bound)
            query_counts[backend] = dict(cases=len(observed), rows=sum(map(len, observed.values())))
        return dict(termination_cases=len(term["observations"]), abort_cases=len(observed_abort),
                    query=query_counts, windows_sdk="success")

    def native(self, preset):
        import execution_retirement
        import native_oracles

        release = preset == "release"
        name = "diagnostics-presets-a1" if release else f"native-timings-{preset}-a1"
        folder = self.artifacts / name
        xml = only(folder.rglob("required-tests.xml"))
        tests = ElementTree.parse(xml).findall(".//testcase")
        by_name = {case.get("name"): case for case in tests}
        check(len(tests) == len(by_name), f"{preset} CTest inventory")
        expected = native_oracles.RELEASE_REQUIRED if release else native_oracles.NATIVE_TESTS
        check(set(by_name) == set(expected), f"{preset} CTest selection")
        faults = [case.get("name") for case in tests if case.get("status") != "run"
                  or any(case.find(kind) is not None for kind in ("failure", "error", "skipped"))]
        self.result[f"{preset}_ctest"] = dict(count=len(tests), unsuccessful=faults)
        if not release:
            self.attempt(f"{preset} service ABI", lambda: self.native_comparison(preset, xml.parent, xml))
        if "guest_process_managed" in faults:
            self.attempt(f"{preset} managed interruption", lambda: self.interruption(preset, by_name))
        check(not faults, f"{preset} unsuccessful CTests: {faults}")
        commands = native_oracles.configured_commands(read(xml.parent / "inventory.json")["tests"], preset)
        subprocess.run([sys.executable, "-B", "tools/native_oracles.py", "--preset", preset,
                        "--suite", "release" if release else "native", str(xml)], env=self.env, check=True)
        seconds, receipts = native_oracles.process.results(
            tests, release=release, commands=commands, run=self.identity, preset=preset)
        measured = {"release": seconds["process"]} if release else dict(seconds, combined=sum(seconds.values()))
        console = native_oracles.oracle_streams(tests, "system-out")
        if not release:
            check(set(console) == set(native_oracles.BEHAVIOR_TESTS) and all(console.values()),
                  f"{preset} oracle streams")
        native_text = by_name["native_executable"].findtext("system-out") or ""
        variants = re.findall(r"(?m)^stricmp (0x[0-9a-f]+) (baseline(?:\.o2)?\.ll) exit (\d+)$", native_text)
        wanted = [(base, ir, "42") for base in ("0x140000000", "0x143210000")
                  for ir in ("baseline.ll", "baseline.o2.ll")]
        check(variants == wanted, f"{preset} generated ARM64 _stricmp execution")
        if not release:
            memory = by_name["runtime_memory_qualification"].findtext("system-out") or ""
            sweeps = re.findall(r"(?m)^sweep (_stricmp(?: null)?): (\d+) allocation points, native at none$", memory)
            check(sweeps == [("_stricmp", "0"), ("_stricmp null", "0")], f"{preset} errno sweeps")
        retirement_dir = only((xml.parent / "exec-retirement").glob("run-*"))
        native = execution_retirement.native_run(retirement_dir)
        producer = native["producer"]
        check(len(native["records"]) == 36 and producer["tree"] == self.review["tree"] and
              producer["revision"] == self.tested and producer["test_run_id"] == self.identity and
              native["manifest_sha256"] == receipts["process"]["artifact"], f"{preset} retirement producer")
        comparisons = {}
        for backend, artifact in (("windows", "execution-retirement-windows-a1"),
                                  ("wine", "wine-crt-stream-observations-a1")):
            path = only((self.artifacts / artifact).rglob(f"execution-retirement-{backend}.json"))
            reference = read(path)
            inputs = self.artifacts / "executable-reference-inputs"
            facts = inputs / execution_retirement.FACTS
            check(reference["producer"] == dict(manifest_sha256=digest(inputs / "SHA256SUMS"),
                                                facts_sha256=digest(facts), facts=read(facts)),
                  f"{backend} retirement producer inputs")
            report = execution_retirement.compare(retirement_dir, reference)
            check(report["passed"] and report["comparisons"], f"{preset} retirement {backend}")
            self.report(f"{preset}-retirement-{backend}.json", report)
            comparisons[backend] = len(report["comparisons"])
        targets = self.review["engineering_targets_seconds"]
        limits = self.review["watchdogs_seconds"]
        target_overruns = {group: value for group, value in measured.items() if value > targets[group]}
        summary = dict(tests=len(tests), generated_stricmp=variants, retirement=comparisons, owner_receipts=receipts,
                       seconds=measured, target_overruns=target_overruns)
        self.report(f"{preset}-native.json", summary)
        check(all(value <= limits[group] for group, value in measured.items()), f"{preset} watchdog")
        return summary

    def interruption(self, preset, cases):
        paths = list((self.artifacts / f"native-timings-{preset}-a1").rglob("managed/progress.jsonl"))
        diagnostics = self.artifacts / f"native-diagnostics-{preset}-a1"
        paths.extend(diagnostics.rglob("managed/progress.jsonl"))
        progress = {}
        for path in paths:
            parsed = decode(subprocess.check_output(
                [sys.executable, "-B", "tests/integration/process_execution.py", str(path)]))
            parsed["file"] = str(path.relative_to(self.artifacts))
            progress[parsed["file"]] = dict(sha256=digest(path), summary=parsed)
        owner = {str(path.relative_to(self.artifacts)): path.read_text().strip()
                 for path in diagnostics.rglob("guest-process.active")}
        report = dict(preset=preset, run=self.identity, progress=progress, ownership_markers=owner,
                      ctest_seconds={name: case.get("time") for name, case in cases.items()
                                     if name in ("guest_process", "guest_process_managed")},
                      logs=sorted(str(path.relative_to(self.artifacts)) for path in diagnostics.rglob("*.log")))
        self.report(f"{preset}-managed-interruption.json", report)
        return report

    def native_comparison(self, preset, folder, xml):
        import receipts

        row = receipts.receipt(xml)
        retained = receipts.HERE / "native/receipts.json"
        baseline = receipts.verify(read(retained))[preset]
        check(row == dict(baseline, runtime=row["runtime"], binary=row["binary"]),
              f"{preset} _stricmp comparison to accepted Windows archive")
        check(all(re.fullmatch(r"[0-9a-f]{64}", row[key]) for key in ("runtime", "binary")),
              f"{preset} runtime and observer digests")
        producer_path = folder / "producer.json"
        if producer_path.is_file():
            producer = read(producer_path)
            check(producer["run_id"] == self.identity and producer["revision"] == self.tested
                  and producer["role"] == preset and producer["archives"]["libforge_runtime.a"] == row["runtime"],
                  f"{preset} receipt and runtime archive binding")
            self.report(f"{preset}-stricmp.json", row)
            self.result[f"{preset}_stricmp"] = row
        else:
            self.report(f"{preset}-stricmp-unbound.json", row)
            self.result[f"{preset}_stricmp_unbound"] = row

    def stricmp_pair(self):
        import receipts

        fresh = {preset: self.result[preset + "_stricmp"] for preset in ("dev", "sanitize")}
        reports = receipts.verify(fresh)
        self.report("stricmp-comparison.json", reports)
        return {name: dict(exact_returns=receipt["exact_returns"], checked_faults=receipt["checked_faults"],
                           runtime=receipt["runtime"], observer=receipt["binary"])
                for name, receipt in reports.items()}

    def reference_oracle(self, family, key, backend):
        import dynamic_tls
        import matherr

        job = f"{family}-windows"
        window_ref = f"{family}-{'reference' if family == 'matherr' else 'windows'}-a1"
        probe = digest(self.artifacts / window_ref / "oracle.exe")
        owners = self.result["collection"]["inventory"]
        check(owners[window_ref]["job"] == job, f"{family} Windows producer job")
        if self.needs is not None:
            check(self.input_files(job, "artifact").name == window_ref and
                  self.outputs(job)[key] == probe, f"{job} probe digest")
        name = f"{family}-{'reference' if family == 'matherr' and backend == 'windows' else backend}-a1"
        folder = self.artifacts / name
        if family == "dynamic-tls":
            observed_dir = folder / "windows" if backend == "windows" else folder
            contract = {}
            for case in dynamic_tls.SCENARIOS:
                row = read(observed_dir / f"{case}.json")
                stdout = (observed_dir / f"{case}.stdout.bin").read_bytes()
                stderr = (observed_dir / f"{case}.stderr.bin").read_bytes()
                rows = [dict(zip(dynamic_tls.FIELDS, values))
                        for values in dynamic_tls.ROW.iter_unpack(stdout)]
                check(row["pe_sha256"] == probe and row["backend"] == backend
                      and row["exit_code"] == dynamic_tls.EXIT_STATUS and not stderr
                      and row["stderr"] == stderr.hex() and row["rows"] == rows, f"{name} {case}")
                if backend == "windows":
                    check((row["run"], row["commit"]) == (str(self.run_id), self.tested), name)
                contract[case] = dict(exit_code=row["exit_code"], stderr=row["stderr"],
                                      rows=dynamic_tls.CANONICAL[case](rows))
            check(contract == read(observed_dir / "contract.json") == dynamic_tls.expected_contract(backend), name)
            self.report(f"{name}.json", contract)
        elif family == "critical-section":
            observed_dir = folder / "windows" if backend == "windows" else folder
            row = read(observed_dir / "observations.json")
            records = [dict(step=step, operation=op, object=obj, value=value, opaque=opaque.hex())
                       for step, op, obj, value, opaque in struct.iter_unpack(
                           "<IIII40s", (observed_dir / "stdout.bin").read_bytes())]
            operations = [(1, 0), (1, 1), (2, 0), (2, 0), (3, 0), (5, 0), (3, 0),
                          (5, 0), (4, 0), (1, 0), (2, 0), (3, 0), (4, 0), (4, 1)]
            expected = [(i, op, obj, {6: 2, 8: 3}.get(i, 0xdb000000 + i))
                        for i, (op, obj) in enumerate(operations, 1)]
            observed = [(r["step"], r["operation"], r["object"], r["value"]) for r in records]
            check(row["pe_sha256"] == probe and
                  row["exit_code"] == 42 and records == row["records"] and observed == expected and
                  not (observed_dir / "stderr.bin").read_bytes(), name)
            self.report(f"{name}.json", row)
        else:
            row = read((folder / "windows" if backend == "windows" else folder) / "raw.json")
            expected = read(matherr.HERE / f"matherr-{backend}.json")
            row["stderr"] = bytes.fromhex(row["stderr"]).decode("latin-1")
            check(row["probe"] == probe and
                  (row["run"], row["commit"]) == (str(self.run_id), self.tested) and
                  all(row[k] == expected[k] for k in matherr.PINNED[backend]), name)
            self.report(f"{name}.json", row)
        expected_owner = job if backend == "windows" else (
            "windows-executable-reference" if family == "matherr" else f"{family}-wine")
        check(owners[name]["job"] == expected_owner, f"{name} producer job")
        return dict(artifact_id=owners[name]["id"], probe=probe)

    def reference_bindings(self):
        self.downloaded("dynamic-tls-wine", "dynamic-tls-windows", "artifact")
        self.downloaded("critical-section-wine", "critical-section-windows", "artifact")
        self.downloaded("windows-executable-reference", "matherr-windows", "artifact")
        self.downloaded("windows-executable-reference", "macos-dev", "executable_inputs")
        self.downloaded("windows-integer-reference", "macos-dev", "executable_inputs")
        self.downloaded("windows-integer-reference", "macos-dev", "cpu3c_inputs")
        for consumer in ("windows-integer-reference", "macos-dev", "macos-sanitize", "regression-gate"):
            self.downloaded(consumer, "windows-fixtures", "fixture")
        executable, hashes = self.input_manifest(
            "executable_inputs", "executable-reference-inputs",
            Path("tests/differential/reference/executable-inputs.txt").read_text().splitlines(),
        )
        check(self.outputs("macos-dev")["executable_reference_ready"] == "true" and
              self.outputs("windows-executable-reference")["executable_inputs_sha256"] == digest(executable / "SHA256SUMS"),
              "executable reference consumer")
        fixtures = self.input_files("windows-fixtures", "fixture", "windows-x64-inputs")
        check(fixtures.is_dir() and digest(self.artifacts / "amsg-observer/capture.exe") ==
              self.outputs("windows-fixtures")["amsg_observer_sha256"], "Windows fixtures producer")
        for preset in ("dev", "sanitize"):
            evidence = self.input_files(f"macos-{preset}", "native", f"native-timings-{preset}-a1")
            check(read(evidence / "producer.json")["run_id"] == self.identity, f"{preset} native producer")
            with tarfile.open(self.artifacts / f"tested-macos-arm64-{preset}-a1/tested-{preset}.tgz") as archive:
                members = archive.getmembers()
                check(len(members) == 3 and all(member.isfile() for member in members), f"{preset} product inventory")
                tools = {Path(member.name).name: hashlib.file_digest(archive.extractfile(member), "sha256").hexdigest()
                         for member in members}
            check(tools == decode(self.outputs(f"macos-{preset}")["native_tools"]), f"{preset} tested products")
        return dict(standalone_inputs=len(hashes))

    def stage(self):
        staging = [
            ("windows-fixtures", "fixture", "."),
            ("macos-dev", "native", "quality/dev"),
            ("macos-sanitize", "native", "quality/sanitize"),
            ("macos-presets", "analysis", "quality/macos"),
            ("quality-linux", "analysis", "quality/linux"),
            ("macos-sanitize", "debug", "differential/windows-x64/debug"),
            ("macos-dev", "release", "differential/windows-x64/release"),
            ("macos-dev", "negative", "differential/negative-tests"),
            ("macos-dev", "cpu3c_inputs", "cpu3c/inputs"),
            ("macos-dev", "cpu3c_target", "cpu3c/target"),
            ("windows-integer-reference", "cpu3c_reference", "cpu3c/windows"),
            ("windows-integer-reference", "imul_reference", "differential/imul-windows"),
            ("windows-integer-reference", "memory_operands_reference", "differential/memory-operands-windows"),
            ("windows-integer-reference", "workspace_reference", "differential/workspace-windows"),
        ]
        build = Path("build")
        build.mkdir()
        available = []
        for job, key, path in staging:
            if self.outputs(job).get(key + "_artifact_id"):
                try:
                    self.downloaded("regression-gate", job, key)
                    shutil.copytree(self.input_files(job, key), build / path, dirs_exist_ok=(path == "."))
                    available.append((job, key))
                except (OSError, KeyError) as error:
                    self.errors.append(dict(check="gate input", error=f"{job}.{key}: {self.describe_error(error)}"))
        return available

    def replay_gate(self):
        reports = self.artifacts / "regression-coverage"
        coverage = Path("build/differential/coverage")
        coverage.mkdir(parents=True, exist_ok=True)
        qualify = ["tests/differential/qualification.py", "--format", "json"]
        memory = [arg for preset in ("dev", "sanitize")
                  for arg in ("--memory-event-receipt", f"build/quality/{preset}/memory-events.json")]
        ordinary = [arg for claim in self.review["ordinary_claims"] for arg in ("--require-qualified", claim)]
        managed = [arg for claim in self.review["managed_claims"] for arg in ("--require-qualified", claim)]
        base_flags = ["--jobs", self.raw_needs, "--qualification-report", str(coverage / "qualification.json")]
        for name in ("workspace", "imul", "memory-operands"):
            base_flags += [f"--{name}-windows", f"build/differential/{name}-windows"]
        experiments = [
            ("ordinary-independent", "cpu3c-independent.json", qualify + ["--require-independent-contract", "v3",
              "--independent-inputs", "build/cpu3c/inputs", "--independent-receipt", "build/cpu3c/target/ordinary/receipt.json",
              "--independent-receipt", "build/cpu3c/windows/receipt.json"], 0),
            ("failure-control", "cpu3c-failure-control.json", qualify + ["--require-independent-contract", "v3",
              "--independent-inputs", "build/cpu3c/inputs", "--independent-receipt", "build/cpu3c/target/control/receipt.json",
              "--independent-receipt", "build/cpu3c/windows/receipt.json"], 2),
            ("managed", "cpu3e-memory-events.json", qualify + memory + ["--require-memory-event-hosted"] + managed, 0),
            ("ordinary-gate", None, ["tests/differential/coverage_report.py"] + base_flags + memory + ordinary, 0),
        ]
        statuses = {}
        matched = []
        for kind, filename, args, expected_status in experiments:
            env = self.env.copy()
            if "--independent-inputs" in args:
                env.pop("FORGE_STYLE_BASE", None)
            result = subprocess.run([sys.executable, "-B", *args], env=env, capture_output=True)
            statuses[kind] = result.returncode
            (self.output / f"gate-{kind}.stderr").write_bytes(result.stderr)
            if filename is not None and result.stdout:
                (coverage / filename).write_bytes(result.stdout)
            names = ["coverage.json", "qualification.json"] if filename is None else [filename]
            for name in names:
                if (coverage / name).is_file():
                    shutil.copy2(coverage / name, self.output / name)
                    if (reports / name).is_file() and read(coverage / name) == read(reports / name):
                        matched.append(name)
            if expected_status != result.returncode:
                self.errors.append(dict(check=kind, error=f"exit {result.returncode}, expected {expected_status}"))
        expected_reports = sorted(("coverage.json", "qualification.json", "cpu3c-independent.json",
                                   "cpu3c-failure-control.json", "cpu3e-memory-events.json"))
        self.result["gate_reports"] = dict(matched=matched, exits=statuses)
        if (Path("build/cpu3c/inputs").is_dir() and
                Path("build/cpu3c/target/control/receipt.json").is_file()):
            control_check = subprocess.run(
                [sys.executable, "-B", "docs/research/guest-instruction-qualification/pilot.py",
                 "verify-independent", "--input-directory", "build/cpu3c/inputs", "--receipt",
                 "build/cpu3c/target/control/receipt.json", "--require-control", "--require-contract", "v3"],
                env=self.env, capture_output=True, check=False)
            (self.output / "cpu3c-control-verification.txt").write_bytes(control_check.stdout + control_check.stderr)
            check(control_check.returncode == 0, "independent CPU control owner verification")
        check(sorted(matched) == expected_reports, "incomplete or mismatching hosted gate reports")
        control = read(coverage / "cpu3c-failure-control.json")
        form = only(row for row in control["forms"] if row["id"] == "x86-64.mov.ah-dl.leaf")
        observation = only(row for row in form["associations"] if row["case"] == "cpu3a/cpuq_alias8")["outcomes"]
        check(form["status"] == "failed" and control["evidence"]["incomplete"] is True and
              observation["forge-baseline"]["status"] == "failed" and
              observation["forge-o2"]["execution_status"] == "passed" and observation["forge-o2"]["status"] == "missing"
              and observation["native-windows-x64"]["status"] == "passed", "intentional CPU target failure")
        proof = read(coverage / "coverage.json")
        qualification = read(coverage / "qualification.json")
        memory = read(coverage / "cpu3e-memory-events.json")
        claim_rows = qualification["acceptance"]["claims"]
        check(qualification["acceptance"]["required_claims"] == self.review["ordinary_claims"],
              "ordinary selection order")
        ordinary_claims = {row["id"]: row["status"] for row in claim_rows}
        managed_claims = {row["id"]: row["status"] for row in memory["forms"] if row["id"] in self.review["managed_claims"]}
        check(len(claim_rows) == len(ordinary_claims) == 19 and
              ordinary_claims == dict.fromkeys(self.review["ordinary_claims"], "qualified") and
              managed_claims == dict.fromkeys(self.review["managed_claims"], "qualified"), "mandatory claims")
        check(proof["gate"] == proof["ordinary_gate"] == qualification["acceptance"]["status"] == "passed"
              and not proof["errors"] and proof["run_id"] == self.identity and proof["revision"] == self.tested
              and all(row["run_id"] == self.identity for row in proof["producers"].values()), "qualification provenance")
        return dict(ordinary=ordinary_claims, managed=managed_claims, producers=proof["producers"],
                    stages=proof["job_stages"], negative=dict(Counter(row["status"] for row in proof["negative_tests"]["tests"])))

    def prior_local(self):
        root = self.root / "prior-local"
        prior = root / "quarantined"
        tracked = read(Path("docs/research/application-workloads/a2-crt1/native/timeout.json"))
        progress = prior / "progress.jsonl"
        sha = digest(progress)
        check(sha == "b9ec985b66389d4f683ec6d90bef5563a3a5249060eafe5cbe221891e2ce156a" and
              (prior / "guest-process.active").read_text().strip().endswith(" managed"),
              "prior interrupted build custody")
        decoded = decode(subprocess.check_output(
            [sys.executable, "-B", "tests/integration/process_execution.py", str(progress)]))
        decoded["file"] = tracked["file"]
        check(decoded == tracked, "prior interrupted progress replay")
        old = ElementTree.parse(prior / "sanitize-final.xml").findall(".//testcase")
        timeout = only(case for case in old if case.get("name") == "guest_process_managed")
        check(timeout.find("failure") is not None and float(timeout.get("time")) > 65,
              "prior managed timeout")
        fresh = ElementTree.parse(root / "fresh/isolated.xml").findall(".//testcase")
        check(len(fresh) == 6 and all(case.get("status") == "run" and
              all(case.find(tag) is None for tag in ("skipped", "error", "failure")) for case in fresh),
              "separate fresh-build result")
        return dict(quarantined=dict(timed_out_seconds=float(timeout.get("time")), progress_sha256=sha),
                    fresh=dict(cases=len(fresh),
                               seconds={c.get("name"): float(c.get("time")) for c in fresh
                                        if c.get("name") in ("guest_process", "guest_process_managed")}))

    def run(self):
        self.attempt("identity", self.identity_and_jobs)
        self.attempt("collection", self.collection)
        self.attempt("prior_local", self.prior_local)
        self.attempt("gate_inputs", self.bind_gate_inputs)
        for family, key in (("dynamic-tls", "sha256"), ("critical-section", "sha256"), ("matherr", "probe_sha256")):
            for backend in ("windows", "wine"):
                self.attempt(f"{family} {backend}", lambda: self.reference_oracle(family, key, backend))
        if self.needs is not None:
            self.attempt("reference_bindings", self.reference_bindings)
            self.attempt("conditional", self.conditional)
        for preset in ("dev", "sanitize", "release"):
            self.attempt(preset, lambda: self.native(preset))
        self.attempt("stricmp", self.stricmp_pair)
        if self.needs is not None:
            self.attempt("gate_staging", self.stage)
            if Path("build").is_dir():
                self.attempt("qualification", self.replay_gate)
        for preset in ("dev", "sanitize", "release"):
            targets = self.result.get(preset, {}).get("target_overruns", {})
            if targets:
                self.errors.append(dict(check=preset, error=f"engineering target exceeded: {targets}"))
        self.result["errors"] = self.errors
        self.result["qualified"] = not self.errors
        self.report("result.json", self.result)
        return not self.errors


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage from a clean tested-merge checkout: python3.12 -B replay.py EXTRACTED_EVIDENCE OUTPUT")
    evidence, output = (Path(value).resolve() for value in sys.argv[1:])
    check(git("rev-parse", "--show-toplevel") == str(Path.cwd()), "run from checkout root")
    check(not Path("build").exists(), "replay needs a fresh disposable checkout")
    check(not output.is_relative_to(Path.cwd()), "replay output must be outside the checkout")
    output.mkdir(parents=True, exist_ok=True)
    sys.path[:0] = [str(Path(source).resolve()) for source in
                    ("tests/differential/reference", "tools", "docs/research/application-workloads/a2-crt1")]
    raise SystemExit(0 if Campaign(evidence, output).run() else 1)


if __name__ == "__main__":
    main()
