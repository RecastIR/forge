"""One approved, serial BUILD.0d.1 diagnostic. The reviewed profiler owns each worker."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback


ROOT = Path("build/tmp/b0d").resolve()
EVIDENCE = ROOT / "evidence"
LOG = EVIDENCE / "campaign.json"
TOOLS = ROOT / "reviewed/tests/benchmarks/compilation"
PROFILER = TOOLS / "profile_validation.py"
OBSERVER = {
    "profile_validation.py": "0472f78cac24bcce47a29b8561558b728c83f0d5aade1baf8c6b69b15c22891d",
    "profile_ownership.py": "c091dd68b79e2393e2db982030f1ab6426fc011927bcb87067abe38961718cdc",
}
HISTORY = [
    "2eeb9ebf71a980068490abc70602b061ef30b84e",
    "177c453b4dca0a7f27564e66b593a573ac11a276",
    "673631e7b10f39d49969e6c7e7625307581adc48",
    "a36f45fc547cafec611944129648a08d11ed9e95",
]
SOURCES = {
    "before": {
        "head": "cc591629aa864ebe3d7fdba9ea71fc079ccfc401",
        "tree": "7f348f50831e13d1627a22bb8d38c7b5b2fe5608",
        "inputs": "7cc13847d796eccc14330158cb6f3b93aad25109fbbf372e371ab07162cebd93",
        "count": 250,
        "ids": "fce764b258c18a11b7093efd1538a05b744c099a712f032c909ad1dcc7a4c001",
    },
    "reviewed": {
        "head": "fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184",
        "tree": "ba7842a345c5ddaa433f72aac93ca5a3b4954aef",
        "inputs": "4480ddf76b0840430a71cde9d568ad3f4afa67969fb45b0e9762cbf66a14e2c1",
        "count": 257,
        "ids": "a00eb4c5a2bb037e60bdb7d7e8a615b5d4afa92222b38ae5f386e0c314874cc3",
    },
}
ORDER = ("before", "reviewed", "reviewed", "before", "before", "reviewed")
CONDITION = "BUILD.0d.1 matched native host; fresh process; serial campaign; filesystem caches uncontrolled"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def save(data):
    tmp = LOG.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    tmp.replace(LOG)


def plan():
    return [{"sequence": index, "source": role, "directory": f"{index:02d}-{role}",
             "status": "unstarted", "reason": "Preparation did not complete. See host and checkout logs."}
            for index, role in enumerate(ORDER, 1)]


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          check=True, timeout=5).stdout.strip()


def check_sources():
    for role, source in SOURCES.items():
        root = ROOT / role
        require(root.resolve() == root and Path(git(root, "rev-parse", "--absolute-git-dir")).resolve()
                == root / ".git", f"{role} is not an independent checkout")
        require(not (root / ".git/objects/info/alternates").exists(), f"{role} has alternate objects")
        require(git(root, "rev-parse", "HEAD", "HEAD^{tree}").splitlines() ==
                [source["head"], source["tree"]], f"{role} revision changed")
        require(not git(root, "status", "--porcelain"), f"{role} working tree changed")

    for name, digest in OBSERVER.items():
        require(hashlib.sha256((TOOLS / name).read_bytes()).hexdigest() == digest, f"Changed {name}")


def check_attempt(row):
    path = EVIDENCE / row["directory"]
    report = json.loads((path / "report.json").read_text())
    source = SOURCES[row["source"]]
    attempt, = report["attempts"]
    metrics = attempt.get("measurement", {})
    observed = metrics.get("test_observations", {})
    row.update(execution=attempt["execution"]["status"], profiler_status=report["status"],
               worker_seconds=attempt.get("process_wall_seconds"), suite_seconds=metrics.get("suite_wall_seconds"),
               root_cleanup=attempt.get("cleanup", {}).get("status"),
               worker_cleanup=metrics.get("cleanup", {}).get("status"), tests=metrics.get("tests"))
    require(row["root_cleanup"] == row["worker_cleanup"] == "confirmed",
            "Missing or unconfirmed root or worker cleanup")
    require(report["revision"] == {"head": source["head"], "worktree_status": ""} and
            report["inputs_sha256"] == attempt["inputs_before_sha256"] ==
            attempt["inputs_after_sha256"] == source["inputs"], "Input identities differ")
    require(report["profiler_sha256"] == OBSERVER[PROFILER.name], "Profiler changed")
    row["status"] = "failed"
    if row["returncode"] or report["status"] != "passed" or attempt["status"] != "passed":
        return
    ids = observed["loaded_ids"]
    digest = hashlib.sha256("".join(case + "\n" for case in ids).encode()).hexdigest()
    row["loaded_ids_sha256"] = digest
    require(ids == observed["executed_ids"] and digest == source["ids"] and
            len(ids) == source["count"] == metrics["tests"]["run"], "Unexpected summary inventory")
    row["status"] = "passed"


def run(data):
    started = int(os.environ["FORGE_STARTED_SECONDS"])
    initial = time.time()
    require(0 < started <= initial, "Invalid allocation start")
    deadline = time.monotonic() + 720 - (initial - started)
    data.update(allocation_start=started, identity_start=initial)
    check_sources()
    for role in SOURCES:
        for revision in HISTORY:
            require(git(ROOT / role, "cat-file", "-t", revision) == "commit", f"Missing {revision}")
    sys.path.insert(0, str(TOOLS))
    import profile_validation as profiler
    data["observed"] = {}
    for role, source in SOURCES.items():
        identity = profiler.input_identity(ROOT / role)
        data["observed"][role] = identity
        require(profiler.identity_digest(identity) == source["inputs"], "Initial inputs differ")
    data["identity_end"] = time.time()
    for row in data["rows"]:
        row["reason"] = "Campaign interrupted before admission"
    save(data)

    for row in data["rows"]:
        check_sources()
        path = EVIDENCE / row["directory"]
        require(not path.exists(), "Refusing to replace an existing observation")
        cmd = [sys.executable, "-B", str(PROFILER), "--repository", str(ROOT / row["source"]),
               "--suite", "summary", "--repetitions", "1", "--timeout", "30",
               "--condition", CONDITION, "--output", str(path)]
        require(time.monotonic() < deadline and time.time() < started + 720, "Admission window closed")
        row.update(status="incomplete", command=cmd, started=time.time())
        del row["reason"]
        save(data)
        with path.with_suffix(".stdout").open("xb") as stdout, path.with_suffix(".stderr").open("xb") as stderr:
            row["returncode"] = subprocess.run(cmd, stdout=stdout, stderr=stderr).returncode
        row["ended"] = time.time()
        save(data)
        check_attempt(row)
        check_sources()
        save(data)
        print(row["directory"], row["status"], row["worker_seconds"], flush=True)


def main():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    data = {"rows": plan(), "expected": SOURCES, "observer": OBSERVER, "required_history": HISTORY}
    if sys.argv[1:] == ["--plan"]:
        require(not LOG.exists(), "Campaign already initialized")
        save(data)
        return 0
    require(len(sys.argv) == 1, "Unexpected arguments")
    if LOG.exists():
        require(json.loads(LOG.read_text()) == data, "Campaign already started or plan changed")
    data["status"] = "incomplete"
    save(data)
    try:
        run(data)
        data["status"] = "passed" if all(r["status"] == "passed" for r in data["rows"]) else "failed"
    except Exception as exc:
        traceback.print_exc()
        data["stop_reason"] = f"{type(exc).__name__}: {exc}"
        for row in data["rows"]:
            if row["status"] == "unstarted":
                row["reason"] = data["stop_reason"]
    finally:
        data["finished"] = time.time()
        save(data)
    return 0 if data["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
