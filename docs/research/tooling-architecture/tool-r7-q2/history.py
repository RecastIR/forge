"""Reopen archives in memory. Never extract, execute or modify the payloads."""
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import zipfile

def digest(data):
    return sha256(data).hexdigest()

def checksum(path):
    with path.open("rb") as stream:
        return file_hash(stream)

def file_hash(stream):
    h = sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(block)
    return h.hexdigest()

def load(path):
    return json.loads(path.read_bytes())

def verify(folder):
    for line in (folder / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        assert checksum(folder / name) == expected

def archive(stream):
    hashes, payload, checks = {}, {}, {}
    with tarfile.open(fileobj=stream, mode="r|xz") as bundle:
        for member in bundle:
            if not member.isfile():
                continue
            name = member.name.removeprefix("./")
            assert name not in hashes
            data = bundle.extractfile(member)
            if name in ("files.sha256", "manifest.sha256", "SHA256SUMS") or name.endswith(("/flag_sbb/result.json", "/workspace/checked/result.json")):
                raw = data.read()
                hashes[name] = digest(raw)
                if name.endswith("result.json"):
                    payload[name] = json.loads(raw)
                else:
                    for line in raw.decode().splitlines():
                        value, key = line.split(maxsplit=1)
                        checks[key.removeprefix("./")] = value
            else:
                hashes[name] = file_hash(data)
    for name, value in checks.items():
        assert hashes.get(name) == value, name
    return dict(files=len(hashes), embedded_checks=len(checks),
                members_sha256=digest(json.dumps(hashes, sort_keys=True).encode())), hashes, payload

root = Path("docs/research")
a = root / "application-workloads/a1-exec1/evidence"
c = root / "compilation-validation/ci6c3"
base = os.environ["CAND"]
frozen = [str(a.parent), str(c), "tests/differential/reference", "tests/differential/fixtures",
          "tests/differential/manifests", "tests/differential/qualification-associations.json", "tests/differential/qualification-baseline.json", "docs/research/compilation-units"]
frozen += [str(root / "tooling-architecture" / name) for name in ("tool-r7", "tool-r7-q1", "tool-r7-q1a")]
subprocess.run(["git", "diff", "--exit-code", base, "--", *frozen], check=True)
result = dict(frozen={name: subprocess.check_output(["git", "rev-parse", base + ":" + name]).decode().strip()
                      for name in frozen}, ordinary=[])
for prefix in ("", "second-", "third-", "fourth-", "fifth-"):
    meta = load(a / (prefix + "hosted-archive.json"))
    record = load(a / (prefix + "hosted-run.json"))
    path = a / meta["archive"]
    sha = checksum(path)
    assert sha == meta["sha256"] == (a / (prefix + "hosted-receipts.sha256")).read_text().split()[0]
    with path.open("rb") as stream:
        summary, hashes, payload = archive(stream)
    run = record["run"]
    producer = (record.get("approval") or record.get("authorization") or {}).get("tested_producer", record.get("producer"))
    assert producer and record.get("gates", {}).get("ordinary", record.get("ordinary_gate")) == "failed"
    result["ordinary"].append(dict(archive=path.name, run=run if isinstance(run, int) else run["id"],
                                    sha256=sha, producer=producer, gate="failed", **summary))
    if prefix == "fourth-":
        path = "artifacts/macos-arm64-differential-debug-a1/arithmetic/flag_sbb/result.json"
        assert hashes[path] == "665aaf6154805b4d093727b448a6842283dfc27dfa609f5fb4369a33f8ff9b6b"
        case = payload[path]
        o2 = case["variants"]["o2"]
        assert o2 == record["failed_cases"][0]["recorded_failure"]["variants"]["o2"]
        assert o2["status"] == "infrastructure_failure" and o2["stages"]["comparison"] == "not_run"
        assert o2["native_process_status"] == 0 and o2["cleanup"]["direct_reaped"]
        assert not o2["cleanup"]["group_empty"] and o2["cleanup"]["status"] == "unconfirmed"
        assert "Operation not permitted" in o2["cleanup"]["errors"][0]
        assert producer in case["run_id"] and len(record["gates"]["ordinary_validation_failures"]) == 19
        result["sbb"] = dict(path=path, sha256=hashes[path], generation=case["schema_version"], o2=o2)

z = a / "retirement-diagnostic.zip"
d = load(a / "retirement-diagnostic-run.json")
assert d["artifact"]["digest"] == "sha256:" + checksum(z)
with zipfile.ZipFile(z) as bundle:
    assert {name: digest(bundle.read(name)) for name in bundle.namelist()} == d["member_sha256"]
    obs = json.loads(bundle.read("observation.json"))
assert obs["revision"] == d["run"]["head_sha"] and obs["sbb"]["cleanup"]["status"] == "confirmed"
result["diagnostic"] = dict(sha256=checksum(z), producer=obs["revision"], run=obs["run"],
                            events=len(obs["events"]), members=d["member_sha256"], sbb=obs["sbb"])
verify(c)
verify(c / "attempt-2")
closure = load(c / "attempt-2/closure.json")
meta = load(c / "archive.json")
with tempfile.TemporaryFile() as joined:
    for segment in meta["parts"]:
        joined.write((c / segment["path"]).read_bytes())
    joined.seek(0)
    assert file_hash(joined) == meta["sha256"]
    joined.seek(0)
    first, hashes, payload = archive(joined)
bound = {}
for row in closure["attempt_2_workspace"]:
    path, = [name for name, value in payload.items()
             if digest(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()) == row["validated_result_sha256"]]
    record = payload[path]
    assert record["run_id"] == closure["attempt_1_producer_run_id"]
    assert row["status"] == record["status"] == "passed"
    for variant, data in record["variants"].items():
        assert data["status"] == "passed" and data["cleanup"]["status"] == "confirmed"
        bound[row["config"] + "/" + variant] = dict(path=path, sha256=hashes[path], cleanup=data["cleanup"])
assert len(bound) == 4 and closure["gate"]["ordinary"] == "passed"
with (c / "attempt-2/attempt-2.tar.xz").open("rb") as stream:
    second, hashes, _ = archive(stream)
with tarfile.open(c / "attempt-2/attempt-2.tar.xz") as bundle:
    payload = bundle.extractfile("./artifacts/regression-coverage-a2.zip").read()
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        assert {k: digest(z.read(k)) for k in z.namelist()} == closure["attempt_2_report_sha256"]
second["reports"] = closure["attempt_2_report_sha256"]
result["workspace"] = dict(producer=closure["attempt_1_producer_run_id"], gate=closure["attempt_2_gate_run_id"],
                           first=first, second=second, variants=bound)
print(json.dumps(result, indent=2))
