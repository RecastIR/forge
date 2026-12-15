"""Historical generation checks at Q1, BUILD and Q2 pins. No runner invocation."""
import ast
import gzip
from hashlib import sha256
import json
import tarfile

from generations import Q2, TRIAL, TRIAL_FILES
from investigation import expanded
from obligations import assigned
from origins import BUILD, DIFF, MIB, PINS, TOOL, check, encode, imports, module, sha
from strict import relative


def archive(path, wanted, limit):
    """Trust only digest-pinned historical archives. Hash as data, never extract paths."""
    files, selected = {}, {}
    size = 0
    with gzip.open(path) as plain:
        with tarfile.open(mode="r|", fileobj=plain) as entries:
            for member in entries:
                name = relative(member.name, "legacy")
                if member.isdir():
                    continue
                size += member.size
                check(size <= limit and member.isfile() and name not in files and len(files) < 256, name)
                digest, length = sha256(), 0
                raw = bytearray() if name in wanted else None
                with entries.extractfile(member) as stream:
                    while chunk := stream.read(65536):
                        length += len(chunk)
                        digest.update(chunk)
                        if raw is not None:
                            check(length <= 2*MIB, name)
                            raw.extend(chunk)
                check(length == member.size, name)
                if raw is not None:
                    selected[name] = bytes(raw)
                files[name] = (length, digest.hexdigest())
        # Exercise the gzip trailer too.
        check(len(plain.read(MIB)) < MIB, "unexpected historical archive tail")
    check(selected.keys() == set(wanted), "incomplete historical archive")
    return files, selected, size


def build(folder, catalogue, version):
    role = "build"+str(version)
    subject = catalogue["roles"][role]
    root = folder / (role+"record") / BUILD / ("retirement" if version == 4 else "retirement-f1")
    path = root / "evidence.tar.gz"
    sums = {row.split("  ")[1]: row.split("  ")[0] for row in (root / "SHA256SUMS").read_text().splitlines()}
    check(sha(path.read_bytes()) == sums[path.name], "BUILD archive")
    names = ["capture/receipt.json", "capture/producer/receipt.json", "capture/producer/build.json"]
    files, raw, size = archive(path, names, 24*MIB)
    report, producer, manifest = [json.loads(raw[k]) for k in names]
    schema = f"forge-build1-native-mechanism-v{version}"
    check(report["schema"] == producer["schema"] == schema and
          manifest["schema"] == f"forge-build1-runner-build-v{version-2}", "coupled BUILD generations")
    check(report["status"] == "blocked" and producer["status"] == "not_run" and
          report["guest_semantics_qualified"] is producer["guest_semantics_qualified"] is False, "blocked BUILD")
    stages = ["preconditions", *[opt+"-"+arm for opt in ("O0", "O2") for arm in
                                 ("positive", "missing-unit", "duplicate-support")], "incompatible-musttail"]
    check([x["id"] for x in report["experiments"]] == stages and
          [x["status"] for x in report["experiments"]] == ["blocked"] + ["not_run"]*7, "experiments")
    for prefix, receipt in (("capture/", report), ("capture/producer/", producer)):
        expected = {p[len(prefix):]: v[1] for p, v in files.items() if p.startswith(prefix) and p != prefix+"receipt.json"}
        check(expected == receipt["retained_files"], "retained BUILD "+prefix)
    tested = report["producer"]
    check(tested["revision"] == manifest["revision"] == PINS[role] and
          tested["tree"] == manifest["tree"] == subject["tree"] and
          tested["source_digest"] == manifest["source_digest"], "BUILD producer")
    for path, expected in manifest["sources"].items():
        check(files["capture/inputs/"+path][1] == expected, path)
        if path in subject["files"]:
            check(catalogue["sha256"][subject["files"][path]] == expected, "source "+path)
    for prefix, item in (("capture/producer/", manifest["executable"]), ("capture/", tested["executable"]),
                         ("capture/", tested["build_manifest"])):
        check(files[prefix+item["path"]] == (item["size"], item["sha256"]), item["path"])
    result = dict(schema=schema, build=manifest["schema"], status="blocked", producer="not_run",
                  retained=len(report["retained_files"]), inputs=len(manifest["sources"]),
                  included_git_sources=sum(p in subject["files"] for p in manifest["sources"]),
                  expanded_bytes=size, runner_rehashed=True, go_replay=False, open_obligations=9)
    return result, raw[names[2]]


def trial_binding(folder, inputs):
    # The historical binding includes old paths as strings. Do not resolve them.
    syntax = ast.parse((folder / "tools/qualify-native-ctest.py").read_bytes())
    offline = ast.literal_eval(assigned(syntax.body, "OFFLINE"))
    plan, trial = inputs["plan"], inputs["trial"]
    command = offline + ["ctest", "--test-dir", plan["build"], "-C", "Debug", "--no-tests=error",
                         "--parallel", "1", "--verbose", "--output-on-failure", "--test-output-size-passed",
                         "1048576", "--test-output-size-failed", "1048576", "--output-junit", trial+"/required-tests.xml"]
    return dict(plan=sha(encode(plan)), preset="dev", run=sha(encode(trial)), round=1, workers=1, command=command)


def first_generation(folder, reader, summary):
    path = folder / "q1publication" / TOOL / "tool-r7-q1/evidence/controls.json"
    document = reader.decode(path.read_text())
    sandbox = document["sandbox"]
    outcome = reader.replay(sandbox["receipt"]["owner"])
    check(outcome.retired and outcome.code == 0 and not outcome.forced and
          sandbox["disposition"] == "partial" and sandbox["guest"] == "unconfirmed", "original Q1")
    script = document["scripted"]
    check(reader.replay(script["natural"]).retired and all(
        not reader.replay(trace).retired for trace in script["failed"].values()), "Q1 controls")
    check(summary["original_controls"] == sha(path.read_bytes()) and summary["original_sandbox"] == sandbox
          and summary["original_raw_trace_retained"] is False, "Q1 trial attribution")
    return dict(outcome="partial", guest="UNCONFIRMED", retired=True, scripted_failed=len(script["failed"]),
                discarded_process_stream=True)


def trials(folder, scratch):
    root = folder / "trials" / TRIAL
    names = [f"checks/mini-v{n}/"+file for n in (2, 3) for file in TRIAL_FILES]
    _, records, size = archive(root / "checks.tar.gz", names, 96*MIB)
    results, views = {}, {}
    for version in (2, 3):
        role = f"trial{version}"
        target = scratch / role
        target.mkdir()
        for file in TRIAL_FILES:
            (target / file).write_bytes(records[f"checks/mini-v{version}/"+file])
        data, receipt, inputs = [json.loads((target / file).read_bytes()) for file in
                                 ("resources.json", "retirement.json", "input.json")]
        expected = json.loads((root / f"v{version}-replay.json").read_bytes())
        key = trial_binding(folder / role, inputs)
        with imports(folder / role):
            reader = module(folder / role / "tools/trial_evidence.py", role+"_replay")
            if version == 2:
                outcome = reader.validate_resources(data, receipt, key)
                check(reader.samples(target, data, receipt["owner"]["execution_ns"], outcome.pid), "v2 samples")
                results["q1"] = first_generation(folder, reader, expected)
                earlier = (target, data, receipt, key)
            else:
                result = reader.validate_resources(target, data, receipt, key)
                check(result.safe and result.complete and result.observers_closed and result.family_clear,
                      "v3 observer")
                outcome = result.owner
                try:
                    reader.validate_resources(*earlier)
                except ValueError as error:
                    check(str(error) == expected["rejected_v2"], "generation boundary")
                else:
                    raise ValueError("v3 accepted v2")
            check(outcome.retired and outcome.code == 0 and not outcome.forced and
                  data["disposition"] == "partial" and data["guest"] == "unconfirmed", role)
        trace = target / "processes.jsonl.gz"
        raw = trace.read_bytes()
        row = dict(producer=PINS[role], schema=reader.SCHEMA, disposition=data["disposition"],
                   sampled=data["process_samples"], peak=data["peak_rss"]["rss_kib"], verified=True,
                   compressed=len(raw), expanded=len(expanded(trace)), trace=sha(raw))
        check(all(expected[k] == value for k, value in row.items()), role+" evidence")
        results[role] = dict(row, guest="UNCONFIRMED", archive_member_bytes=size)
        views[role] = (target / "retirement.json").read_bytes()
    return results, views


def regression(folder):
    report = json.loads((folder / "q2publication" / Q2 / "regression.json").read_bytes())
    expected = dict(test_coverage=9, test_qualification=0, test_qualification_evidence=4)
    check({k: len(v["failures"]) for k, v in report.items()} == expected, "retained failures")
    for name, count in expected.items():
        row = report[name]
        check(row["terminal"] == (f"FAILED (failures={count})" if count else "OK"), name)
        if count:
            source = (folder / "q2a1" / DIFF / (name+".py")).read_text()
            check(all("def "+item["case"].split()[0]+"(" in source for item in row["failures"]), name)
    return {k: dict(tests=row["tests"], terminal=row["terminal"], failures=[f["case"].split()[0] for f in row["failures"]])
            for k, row in report.items()}
