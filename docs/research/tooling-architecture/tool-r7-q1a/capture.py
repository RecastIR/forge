"""Capture or replay the harmless miniature at the selected producer revision."""
from hashlib import sha256
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, "tests/integration")
from test_qualify_native_ctest import qualification as runner

reader = runner.verifier
baseline = reader.SCHEMA == "forge-ctest-trial-v2"
root = Path(os.environ["O"]) / "checks"
folder = root / ("mini-v2" if baseline else "mini-v3")
revision = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
assert revision == os.environ["CAND" if baseline else "WORKER_REV"]


def capture():
    folder.mkdir()
    with tempfile.TemporaryDirectory() as work:
        build = Path(work).resolve() / "dev"
        build.mkdir()
        (build / "CTestTestfile.cmake").write_text('add_test(mini "/bin/sleep" "0.55")\n')
        plan = dict(schema=reader.SCHEMA, build=str(build), preset="dev", rounds=[[1]])
        trial = Path(work).resolve() / "evidence"
        trial.mkdir()
        key = runner.binding(plan, trial, 1, 1)
        with runner.Stops() as stops:
            runner.run_ctest(build, trial, key, stops)
        assert b"100% tests passed" in (trial / "ctest.log").read_bytes()
        runner.write_json(folder / "input.json", dict(plan=plan, trial=str(trial)))
        for name in ("retirement.json", "resources.json", "processes.jsonl.gz"):
            shutil.copyfile(trial / name, folder / name)


if sys.argv[1] == "capture":
    capture()
else:
    assert sys.argv[1] == "replay"
inputs = runner.read_json(folder / "input.json")
key = runner.binding(inputs["plan"], Path(inputs["trial"]), 1, 1)
data = runner.read_json(folder / "resources.json")
receipt = runner.read_json(folder / "retirement.json")
summary = {}
if baseline:
    outcome = reader.validate_resources(data, receipt, key)
    assert reader.samples(folder, data, receipt["owner"]["execution_ns"], outcome.pid)
    prior = Path(os.environ["Q1"]) / "evidence/controls.json"
    old = reader.decode(prior.read_text())
    for example in (old, runner.read_json(root / "v2.json")):
        historical = example["sandbox"]
        assert historical["receipt"]["schema"] == reader.SCHEMA
        owner = reader.replay(historical["receipt"]["owner"])
        assert owner.retired and owner.code == 0 and not owner.forced
        assert historical["disposition"] == "partial" and historical["guest"] == "unconfirmed"
        script = example["scripted"]
        assert reader.replay(script["natural"]).retired
        assert all(not reader.replay(row).retired for row in script["failed"].values())
    summary.update(original_controls=sha256(prior.read_bytes()).hexdigest(),
                   original_sandbox=old["sandbox"], original_raw_trace_retained=False)
else:
    result = reader.validate_resources(folder, data, receipt, key)
    outcome = result.owner
    assert result.safe and result.complete and result.observers_closed and result.family_clear
    try:
        runner.assessment(root / "mini-v2", key)
    except ValueError as error:
        summary["rejected_v2"] = str(error)
    else:
        raise AssertionError("v2 admitted")
assert outcome.retired and outcome.code == 0 and not outcome.forced
assert data["disposition"] == "partial" and data["guest"] == "unconfirmed"
raw = (folder / "processes.jsonl.gz").read_bytes()
print(json.dumps(dict(summary, producer=revision, schema=reader.SCHEMA, disposition=data["disposition"],
                      sampled=data["process_samples"], peak=data["peak_rss"]["rss_kib"], verified=True,
                      compressed=len(raw), expanded=len(gzip.decompress(raw)), trace=sha256(raw).hexdigest()),
                 indent=2, sort_keys=True))
