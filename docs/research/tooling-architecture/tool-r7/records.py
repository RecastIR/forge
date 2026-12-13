"""Verify joins and publish only redacted lab observations, never launch credentials."""
from hashlib import sha256
import gzip
import json
import os
from pathlib import Path

from build_inputs import project

HERE = Path(__file__).resolve().parent
DEST = HERE / "evidence"
OUT = Path(os.environ["OUT"])
REV = os.environ["WORKER_REV"]
RAW = OUT / "originals"
home = str(Path.home()).encode()
aliases = {home: b"$HOME", str(OUT).encode(): b"$OUT"}
sources = {}


def digest(raw):
    return sha256(raw).hexdigest()


def identity(data):
    return dict(bytes=len(data), sha256=digest(data))


def encoded(data):
    return (json.dumps(data, indent=1, ensure_ascii=False, sort_keys=True) + "\n").encode()


def redacted(raw):
    for old, new in aliases.items():
        raw = raw.replace(old, new)
    assert b"/Users/" not in raw.replace(b"/Users/runner/", b"$RUNNER/")
    assert not any(term in raw for term in (b"ManagedKey", b"FORGE_LIVE_HANDOFF",
                                            b"/private/tmp/forge-ctest.", b"Authorization:"))
    return raw


def put(name, raw):
    if isinstance(raw, Path):
        raw = raw.read_bytes()
    data = redacted(raw)
    if name.endswith(".txt"):
        data = b"\n".join(line.rstrip() for line in data.splitlines()).rstrip() + b"\n"
    if name.endswith(".gz"):
        data = gzip.compress(data, mtime=0)
    dest = DEST / name
    dest.parent.mkdir(exist_ok=True, parents=True)
    dest.write_bytes(data)
    sources[name] = dict(original=identity(raw), published=identity(data))


def load(name):
    return json.loads((OUT / (name + ".json")).read_bytes())


def captures():
    graph = Path((OUT / "graph.log").read_text().splitlines()[0])
    log = load("registration")
    put("dependencies.json.gz", encoded(project(graph, load("live-guard")["sources"])))
    streams = {}
    for layout in ("explicit", "standard"):
        root = graph / layout
        for preset in ("dev", "sanitize", "release"):
            label = layout + "-" + preset
            row = json.loads((root / preset / "events" / preset / "outcome.json").read_bytes())
            assert row["Status"] == 0 and not row["Execution"]["PID"] and not row["Quarantined"]
            assert row["SourceSHA"] == load("qualification")["guard"]["application_sha256"]
            assert row["PreflightSHA"] == log[label]["observation"]["PreflightSHA"]
            build = Path(row["Directory"])
            for name, field in (("inventory", "PreflightSHA"), ("registered", "FullSHA")):
                if name == "registered" and preset != "release":
                    continue
                original = build / (name + ".json")
                if label == "explicit-dev":
                    original, = build.glob(".previous-*/inventory.json")
                raw = original.read_bytes()
                assert digest(raw) == row[field]
                copy = label + "-" + name + ".json"
                (RAW / copy).write_bytes(raw)
                put("captures/" + copy + ".gz", raw)
        for job in root.iterdir():
            if not (job / "stderr").exists():
                continue
            streams[layout + "-" + job.name] = {
                k: identity((job / k).read_bytes()) for k in ("stdout", "stderr")}
    failure = graph / "explicit/bad/stderr"
    put("reconfiguration.txt", failure)
    put("retry.txt", graph / "explicit/retry/stderr")
    put("repeat.json", graph / "explicit/again/events/dev/outcome.json")
    return streams


def main():
    assert __debug__
    RAW.mkdir(exist_ok=True, mode=0o700)
    worker = digest((OUT / "worker").read_bytes())
    checks = "go v2 regression offline admission stage interpreter focused resource lifecycle graph captures reuse live controls omissions boundaries session measure lint".split()
    for name in checks:
        assert (OUT / (name + ".status")).read_text().strip() == "0", name
    assert load("offline")["executable"] == worker
    assert load("lifecycle")["head"] == REV and len(load("lifecycle")["observations"]) == 97
    assert load("protected")["results"] == load("bare")["results"]
    assert len(load("protected")["results"]) == 128 and len(load("bare")["summary_failures"]) == 2
    for key in ("live-guard", "registration", "stage-session", "live", "boundaries", "reuse"):
        data = load(key)
        assert data["worker"] == worker and data["revision"] == REV, key
    assert load("measure")["sessions"]["go"]["worker"] == worker
    for name, count in (("controls", 8), ("r7-omissions", 5)):
        log = load(name)
        assert log["tested"] == REV and len(log["omissions"]) == count
    assert len(load("controls")["cases"]) == 21
    assert all(v["detected"] for v in load("r7-omissions")["omissions"].values())
    assert len(load("stage-session")["corpus"]) == 35
    assert len(load("interpreter")["matrix"]) == 26 and load("interpreter")["revision"] == REV
    for name in ("live-guard", "registration", "stage-session", "live", "controls", "boundaries", "offline",
                 "lifecycle", "omissions", "stage-omissions", "interpreter", "qualification", "preflight",
                 "measure", "r7-omissions", "reuse", "resource-omissions", "resources", "bare"):
        path = OUT / (name + ".json")
        if name == "stage-session":
            observed = load(name)
            observed.pop("owner")
            put(name + ".json", encoded(observed))
            sources["stage-session.json"]["original"] = identity(path.read_bytes())
        else:
            put(name + ".json", path)
    for src in sorted((OUT / "history").glob("*.json")):
        put("history/" + src.name, src)
    for name in ("go-all", "race", "captures"):
        put(name + ".txt", OUT / (name + ".log"))
    put("fuzz.txt", b"".join(p.name.encode() + b"\n" + p.read_bytes() for p in sorted(OUT.glob("fuzz-*.log"))))
    streams = captures()
    for check in ("controls", "live", "omissions", "boundaries"):
        folder = Path((OUT / (check + ".log")).read_text().splitlines()[0])
        for p in sorted(folder.rglob("*")):
            if p.name in ("stdout", "stderr") and p.is_file():
                streams[check + "/" + str(p.relative_to(folder))] = identity(p.read_bytes())
    put("streams.json", encoded(streams))
    if (OUT / "first-graph.log").exists():
        first = Path((OUT / "first-graph.log").read_text().splitlines()[0])
        put("first-rejection.json", first / "explicit/dev/events/dev/outcome.json")
    if (OUT / "early/registration.json").exists():
        put("prior-registration.json.gz", OUT / "early/registration.json")
    assert (OUT / "v2.log").read_text().splitlines().count("OK") == 2
    put("history/v2.txt", OUT / "v2.log")
    put("checks.json", encoded(dict(tested=REV, worker=worker, exits={k: 0 for k in checks},
        logs={k: identity((OUT / (k + ".log")).read_bytes()) for k in checks},
        raw={p: identity((OUT / p).read_bytes()) for p in (
            "structural.json", "historical.json", "stages-bare.json", "protected.json",
            "first-guard.json", "first-graph.log", "early/stage.log", "history.log",
            "early/reuse.log", "early/controls.log", "early/live.log", "early/measure.log") if (OUT / p).is_file()})))
    (DEST / "index.json").write_bytes(encoded(sources))
    manifest = "".join(f"{digest(p.read_bytes())}  {p.relative_to(DEST)}\n" for p in sorted(DEST.rglob("*"))
                       if p.is_file() and p.name != "SHA256SUMS")
    (DEST / "SHA256SUMS").write_text(manifest)


if __name__ == "__main__":
    main()
