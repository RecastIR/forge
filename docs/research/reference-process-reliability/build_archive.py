#!/usr/bin/env python3
"""Preserve the text evidence of expiring CI.4 artifacts and job logs (one-time tool).

  python3 -I <this-file> DOWNLOADS [--directory DIR]

DOWNLOADS holds what was fetched through the GitHub REST API before expiry:
  artifacts.tsv  every artifact of every cited run: run, id, name, size, expired,
                 expires_at, API digest, created
  selected.tsv   the subset downloaded (same columns)
  zips/<id>.zip  each selected artifact, already checked against its API digest
  jobs.tsv       cited jobs: run, attempt, job, purpose, name
  logs/<job>.log each job's full log; logs/<job>.err the fetch's stderr
  fetched_at     UTC time by which every download had completed

It writes archive/ and artifacts.json (forge.reference-process-artifact-inventory.v1)
beside this file. Only failure-relevant text members are copied (RULES); every other
member is counted by class, with the artifact's API digest as its identity. Fresh-
container rounds are consolidated verbatim into one rounds.json per artifact; Windows
isolated and load launch records are reduced (reduce_launches) with their source digest. Files
already retained under reproductions/ are referenced, never copied twice. Re-running
on the same downloads reproduces the same bytes. Archives are read in place; nothing
from them is extracted to a path they name.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys
import zipfile

HERE = Path(__file__).resolve().parent
SCHEMA = "forge.reference-process-artifact-inventory.v1"
# (artifact-name pattern, member pattern) pairs whose members are preserved verbatim.
# Windows isolated and load arms: up to 22 MB of launch records each. Every launch that did not
# complete is kept verbatim; completions are counted by label, status and stream digest.
WINDOWS_LAUNCHES = r"reliability-windows-(isolated|load)-[a-z0-9-]+-a\d+"
RULES = [
    (r"executable-reference-inputs", r"SHA256SUMS"),
    (r"windows-crt-stream-observations(-a\d+)?", r"amsg-windows-observations-failure/failure\.json"),
    (r"windows-crt-stream-observations(-a\d+)?", r"amsg-windows-observations-failure/raw/[^/]+/launcher-stderr\.bin"),
    (r"windows-crt-stream-observations(-a\d+)?", r"stream-observations/[^/]+\.timeout\.json"),
    (r"reliability-windows-suite-\d+-a\d+", r"(inputs|suite)\.txt|suite-\d+/stages\.txt|suite-\d+/lifecycle/[^/]+\.json"),
    (r"reliability-wine-isolated-[a-z]+-[a-z]+-a\d+", r"host\.txt|isolated/(launches\.jsonl|summary\.json)"),
    (WINDOWS_LAUNCHES, r"host\.json|inputs\.txt|symbols\.json|isolated/summary\.json|lifecycle/[^/]+\.lifecycle\.json"),
]
FAILED_SUITE_LOG = re.compile(r"suite-(\d+)/log\.txt")
ROUND_MEMBER = re.compile(r"rounds/(\d+)/(launches\.jsonl|container-status|container\.log|summary\.json)")
SUITE_LINE = re.compile(r"repetition=(\d+) outcome=(success|failure) seconds=(\d+)")
# Job-log lines kept with LOG_CONTEXT lines around them; the first LOG_HEAD lines
# carry the runner image and version.
LOG_MATCH = re.compile(r"##\[error\]|Traceback|Timeout|timeout|did not terminate|[Ll]ifecycle|FAIL|ERROR|"
                       r"[Ee]xception|capture parent|page fault|exit code|outcome=|stage=|Image:|Version:")
LOG_HEAD, LOG_CONTEXT, LOG_LIMIT = 20, 3, 600


def digest(data):
    return hashlib.sha256(data).hexdigest()


def rows(path):
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines() if line]


def text(data, label):
    try:
        data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"{label}: preserved members must be text") from error
    return data


def safe(path):
    member = PurePosixPath(path)
    if member.is_absolute() or ".." in member.parts or "\\" in path:
        raise ValueError(f"unsafe member path {path!r}")
    return member


def member_class(path):
    name = PurePosixPath(path).name
    return name.rsplit(".", 1)[1] if "." in name else name


def failed_repetitions(archive):
    try:
        lines = archive.read("suite.txt").decode("utf-8").splitlines()
    except KeyError:
        return set()
    return {match.group(1) for match in map(SUITE_LINE.fullmatch, lines) if match and match.group(2) == "failure"}


def excerpt(data):
    lines = data.decode("utf-8", "replace").splitlines()
    keep = set(range(min(LOG_HEAD, len(lines))))
    for index, line in enumerate(lines):
        if LOG_MATCH.search(line):
            keep.update(range(max(0, index - LOG_CONTEXT), min(len(lines), index + LOG_CONTEXT + 1)))
    selected, previous, output = sorted(keep)[:LOG_LIMIT], -1, []
    for index in selected:
        if index != previous + 1:
            output.append(f"[forge-excerpt: {index - previous - 1} lines omitted]")
        output.append(lines[index])
        previous = index
    if previous != len(lines) - 1:
        output.append(f"[forge-excerpt: {len(lines) - previous - 1} lines omitted]")
    return ("\n".join(output) + "\n").encode("utf-8")


def reduce_launches(data, label):
    completed, other = collections.Counter(), []
    lines = text(data, label).decode("utf-8").splitlines()
    for number, line in enumerate(lines, 1):
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"{label}:{number}: unreadable launch record") from error
        if record.get("outcome") == "completed":
            completed[(record["label"], record["status"], record["streams"])] += 1
        else:
            other.append({"line": number, "record": record})
    reduced = {"schema": "forge.reference-process-launch-reduction.v1",
               "note": "Launches that did not complete are kept verbatim with their line number. Completed "
                       "launches are counted by label, status and stream digest; their durations are omitted.",
               "source": {"path": "isolated/launches.jsonl", "size": len(data), "sha256": digest(data),
                          "lines": len(lines)},
               "completed": [{"label": key[0], "status": key[1], "streams": key[2], "launches": count}
                             for key, count in sorted(completed.items())],
               "not_completed": other}
    return (json.dumps(reduced, indent=1, sort_keys=True) + "\n").encode("utf-8")


class Archive:
    def __init__(self, directory):
        self.directory = directory
        self.root = directory / "archive"
        self.files = {}
        # Retained earlier; identical members point here instead of being copied.
        self.existing = {digest(path.read_bytes()): path.relative_to(directory).as_posix()
                         for path in sorted((directory / "reproductions").rglob("*")) if path.is_file()}

    def put(self, relative, data):
        if relative in self.files and self.files[relative] != data:
            raise ValueError(f"conflicting archive member {relative}")
        self.files[relative] = data
        return f"archive/{relative}"

    def keep(self, relative, data):
        return self.existing.get(digest(data)) or self.put(relative, data)

    def write(self):
        if self.root.exists():
            raise ValueError(f"{self.root} exists; remove it to rebuild")
        for relative, data in sorted(self.files.items()):
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        listing = "".join(f"{digest(data)}  {relative}\n" for relative, data in sorted(self.files.items()))
        (self.root / "SHA256SUMS").write_text(listing, encoding="utf-8")


def preserve(archive, run, artifact, name, zipped):
    preserved, excluded, rounds = [], collections.Counter(), collections.defaultdict(dict)
    sizes = collections.Counter()
    with zipfile.ZipFile(zipped) as source:
        failed = failed_repetitions(source)
        for info in sorted(source.infolist(), key=lambda item: item.filename):
            if info.is_dir():
                continue
            path = safe(info.filename).as_posix()
            data = source.read(info)
            label = f"{artifact}:{path}"
            round_member = ROUND_MEMBER.fullmatch(path)
            if round_member and name.startswith("reliability-wine-isolated-"):
                number, kind = round_member.groups()
                rounds[int(number)][kind] = data
                continue
            if path == "isolated/launches.jsonl" and re.fullmatch(WINDOWS_LAUNCHES, name):
                data = reduce_launches(data, label)
                location = archive.put(f"{run}/{artifact}/isolated/launches.reduced.json", data)
                preserved.append({"path": "isolated/launches.jsonl", "size": len(data), "sha256": digest(data),
                                  "location": location, "reduced": True})
                continue
            suite_log = FAILED_SUITE_LOG.fullmatch(path)
            selected = any(re.fullmatch(artifacts, name) and re.fullmatch(members, path) for artifacts, members in RULES)
            if suite_log and name.startswith("reliability-windows-suite-") and suite_log.group(1) in failed:
                selected = True
            if not selected:
                excluded[member_class(path)] += 1
                sizes[member_class(path)] += len(data)
                continue
            text(data, label)
            if path == "SHA256SUMS":
                location = archive.keep(f"manifests/{digest(data)}.SHA256SUMS", data)
            else:
                location = archive.keep(f"{run}/{artifact}/{path}", data)
            preserved.append({"path": path, "size": len(data), "sha256": digest(data), "location": location})
    if rounds:
        consolidated = []
        for number in sorted(rounds):
            members = rounds[number]
            entry = {"round": number}
            for kind in ("launches.jsonl", "container-status", "container.log"):
                if kind in members:
                    entry[kind] = text(members[kind], f"{artifact}:rounds/{number}/{kind}").decode("utf-8")
            entry["sha256"] = {kind: digest(data) for kind, data in sorted(members.items())}
            consolidated.append(entry)
        data = (json.dumps({"schema": "forge.reference-process-rounds.v1", "artifact": int(artifact),
                            "note": "Round members verbatim; summary.json is represented by its digest only.",
                            "rounds": consolidated}, indent=1, sort_keys=True) + "\n").encode("utf-8")
        location = archive.put(f"{run}/{artifact}/rounds.json", data)
        preserved.append({"path": "rounds/*", "size": len(data), "sha256": digest(data), "location": location,
                          "consolidated_rounds": len(consolidated)})
    return preserved, {kind: {"members": excluded[kind], "bytes": sizes[kind]} for kind in sorted(excluded)}


def cited_runs(directory):
    incidents = json.loads((directory / "incidents.json").read_text(encoding="utf-8"))
    reproductions = json.loads((directory / "reproductions.json").read_text(encoding="utf-8"))
    purposes = collections.defaultdict(set)
    for incident in incidents["incidents"]:
        for kind in ("occurrences", "related"):
            for occurrence in incident.get(kind, []):
                purposes[occurrence["run_id"]].add(f"{incident['id']} {kind}")
    for run in reproductions["runs"]:
        purposes[run["run_id"]].add("reproduction")
        if run.get("source_run"):
            purposes[run["source_run"]].add("reproduction source")
    return {run: sorted(names) for run, names in purposes.items()}


def build(downloads, directory):
    archive = Archive(directory)
    selected = {row[1] for row in rows(downloads / "selected.tsv")}
    listed = collections.defaultdict(list)
    for row in rows(downloads / "artifacts.tsv"):
        listed[int(row[0])].append(row)
    jobs, purposes = collections.defaultdict(list), cited_runs(directory)
    for run, attempt, job, purpose, name in rows(downloads / "jobs.tsv"):
        if int(run) not in purposes or not purposes[int(run)]:
            # Runs the ledgers cite only in prose, such as the passing comparison run.
            purposes.setdefault(int(run), [])
            purposes[int(run)] = sorted(set(purposes[int(run)]) | {purpose.replace("-", " ")})
        log, failure = downloads / "logs" / f"{job}.log", downloads / "logs" / f"{job}.err"
        entry = {"job_id": int(job), "attempt": int(attempt), "name": name, "purpose": purpose}
        fetch_failed = failure.is_file() and failure.read_text(encoding="utf-8").strip()
        if fetch_failed:
            # The body of a failed fetch is the service's error page, not a job log.
            entry.update(status="unavailable", reason=f"log fetch failed: {fetch_failed}")
        elif log.is_file() and log.stat().st_size:
            data = log.read_bytes()
            entry.update(status="excerpt", size=len(data), sha256=digest(data),
                         excerpt=archive.put(f"logs/{job}.txt", excerpt(data)))
        else:
            entry.update(status="unavailable", reason="the REST API returned no log for this job")
        jobs[int(run)].append(entry)
    runs = []
    for run, run_purposes in sorted(purposes.items()):
        artifacts = []
        for _, artifact, name, size, expired, expires, api, created in sorted(listed.get(run, []), key=lambda row: int(row[1])):
            entry = {"id": int(artifact), "name": name, "size": int(size), "api_digest": api,
                     "created_at": created, "expires_at": expires}
            if expired == "true":
                entry.update(status="unavailable", reason="expired before the fetch")
            elif artifact not in selected:
                entry.update(status="metadata-only",
                             reason="not reference-observation evidence (build, quality, coverage or timing product)")
            else:
                preserved, excluded = preserve(archive, run, artifact, name, downloads / "zips" / f"{artifact}.zip")
                entry.update(status="preserved" if preserved else "excluded", preserved=preserved, excluded=excluded,
                             reason="failure-relevant text preserved; executables, stream bytes and passing "
                                    "observations are identified by the artifact digest only"
                             if preserved else "no failure-relevant text member; identified by the artifact digest")
            artifacts.append(entry)
        runs.append({"run_id": run, "purposes": run_purposes, "artifacts": artifacts,
                     "jobs": sorted(jobs.get(run, []), key=lambda job: job["job_id"])})
    archive.write()
    inventory = {
        "schema": SCHEMA,
        "fetched_at": (downloads / "fetched_at").read_text(encoding="utf-8").strip(),
        "selection": {
            "rules": [{"artifact": artifacts, "members": members} for artifacts, members in RULES]
            + [{"artifact": "reliability-windows-suite-*", "members": "suite-N/log.txt of failed repetitions"},
               {"artifact": "reliability-wine-isolated-*", "members": "rounds/* consolidated into rounds.json"}],
            "logs": {"head_lines": LOG_HEAD, "context_lines": LOG_CONTEXT, "line_limit": LOG_LIMIT,
                     "match": LOG_MATCH.pattern},
            "never": "executables, DLLs, minidumps, raw stream or record bytes, private-case material",
        },
        "archive_manifest_sha256": digest((archive.root / "SHA256SUMS").read_bytes()),
        "runs": runs,
    }
    (directory / "artifacts.json").write_text(json.dumps(inventory, indent=1) + "\n", encoding="utf-8")


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("downloads", type=Path)
    parser.add_argument("--directory", type=Path, default=HERE)
    options = parser.parse_args(arguments)
    build(options.downloads, options.directory)
    return 0


if __name__ == "__main__":
    sys.exit(main())
