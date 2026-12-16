"""Deterministic expansion and handoff. No admission arithmetic or timing policy."""
from collections import Counter
from gzip import GzipFile
from hashlib import file_digest
import json
from zipfile import ZipFile

from origins import check, encode
from retained import views


def write(path, value):
    path.write_bytes(encode(value) + b"\n")


def digest_file(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def series(path, records):
    with path.open("xb") as file:
        with GzipFile(filename="", fileobj=file, mode="wb", mtime=0, compresslevel=3) as output:
            for record in records:
                output.write(encode(record)+b"\n")


def expected(work, output, index):
    output.mkdir()
    write(output / "index.json", index)
    write(output / "scope.json", scope(work))
    series(output / "expected.jsonl.gz", expansion(work))
    # The decompressed stream must be exactly what was frozen.
    with GzipFile(output / "expected.jsonl.gz", "rb") as stream:
        check(file_digest(stream, "sha256").hexdigest() == index["commitment"], "expansion commitment")


def expansion(work):
    yield work.context()
    yield from work.rows.values()


def handoff(work, journal, sizes, blocked):
    mirrors = views(work)
    yield dict(schema="q5a-handoff-v2", profile=work.name, context=work.context(),
               ordered_by="definition with explicit required edges", sizes="synthetic bytes",
               observed_members=journal.lengths, journal_bytes=len(journal.raw),
               measurement="unavailable", capacity="unassessed", qualification="denied")
    for row in work.rows.values():
        request = row["request"]
        key = row["identity"]
        paths = [v["path"] for v in row["artifacts"]] + list(mirrors.get(row["id"], {}))
        if key["kind"] == "ctest":
            paths.append(request["inputs"]["archive"])
        streams = {k: len(v)//2 if v is not None else None for k, v in row["expect"].items()
                   if k in ("stdout", "stderr")}
        acquisition = row["disposition"]["acquisition"]
        expected = row["expect"]["outcome"]
        if row["id"] in blocked:
            acquisition = expected = "not-started"
            paths, streams = [], {}
        yield dict(id=row["id"], identity=key, owner=row["owner"], policy=row["policy"],
                   after=request["after"], condition=request["branch"], inputs=request["inputs"],
                   reference=request["reference"], transient=request["transient"],
                   acquisition=acquisition, expected=expected,
                   command=request.get("argv_sha256"), cwd=request.get("cwd"), deadline_s=request.get("deadline_s"),
                   files={path: sizes[path] for path in paths}, streams=streams)


def export(work, output):
    def store(journal, sizes, reports, blocked):
        for name, raw in reports.items():
            (output/name).write_bytes(raw)
        (output / "observed.zip").write_bytes(journal.raw)
        write(output / "file-sizes.json", sizes)
        series(output / "handoff.jsonl.gz", handoff(work, journal, sizes, blocked))
    return store


def check_watchdog(work, output):
    """Independently walk the witness edges and compare the delivered handoff to the journal."""
    with ZipFile(output/"observed.zip") as archive:
        actual = {r["id"]: r for r in map(json.loads, archive.read("execution.jsonl").splitlines())}
    with GzipFile(output/"handoff.jsonl.gz", "rb") as stream:
        check(json.loads(next(stream))["schema"] == "q5a-handoff-v2", "handoff generation")
        blocked = set()
        commands = Counter()
        products = {}
        for row, line in zip(work.rows.values(), stream, strict=True):
            rid, request = row["id"], row["request"]
            entry = json.loads(line)
            check(entry["id"] == rid and entry["identity"] == row["identity"] and
                  entry["command"] == request.get("argv_sha256") and entry["cwd"] == request.get("cwd") and
                  entry["after"] == request["after"], rid)
            record = actual[rid]
            terminal, = record["terminals"]
            check(entry["acquisition"] == terminal["acquisition"][-1] and
                  (entry["acquisition"] == "acquired") == bool(record["actual"]), rid)
            if "dev/ctest#1" in entry["after"] or blocked.intersection(entry["after"]):
                blocked.add(rid)
                if entry["command"]:
                    commands[entry["identity"]["kind"]] += 1
                check(entry["expected"] == entry["acquisition"] == "not-started" and
                      not entry["files"] and not entry["streams"] and
                      terminal["effects"] == {"blocked_by": "dev/ctest#1"}, rid)
            products.update(entry["files"])
    check(len(actual) == len(work.rows) == 730 and len(blocked) == 72 and
          commands == {"differential-call": 39, "negative-call": 8}, "blocked population")
    check(len(products) == 231 and products == json.loads((output/"file-sizes.json").read_bytes()),
          "watchdog file inventory")


def inventory(output):
    return {str(path.relative_to(output)): dict(size=path.stat().st_size, sha256=digest_file(path))
            for path in sorted(output.rglob("*")) if path.is_file()}


def positives(work):
    names = Counter()
    reused = {}
    for row in work.rows.values():
        rid, key = row["id"], row["identity"]
        if key["kind"] == "subtest":
            names[key["lane"], key["parent"], key["label"]] += 1
        if key["kind"] == "driver":
            for ref in row["request"]["inputs"]["fixture"]:
                reused.setdefault(ref, []).append(rid)
    repeated = next(k for k, n in names.items() if n > 1)
    matching = [r["id"] for r in work.rows.values() for k in [r["identity"]]
                if (k["lane"], k["parent"], k["label"]) == repeated and k["kind"] == "subtest"]
    refusal = next(r for r in work.rows.values() if r["disposition"]["acquisition"] == "refused")
    fixture = next(k for k in reused if k.startswith("dev/fixtures#"))
    check(len(reused[fixture]) >= 2 and len(matching) > 1, "positive witnesses")
    return dict(repeated=matching, shared={fixture: reused[fixture]},
                refusal=refusal["id"], justification=refusal["expect"]["effects"])


def scope(work):
    """Report what can be reconstructed at each selected driver. No implicit inner credit."""
    roles = {}
    for row in work.rows.values():
        key = row["identity"]
        if key["kind"] == "driver":
            roles[key["lane"]] = Counter()
        counts = roles.get(key["lane"].removesuffix("-calls"))
        if counts is not None:
            counts[key["kind"]] += 1
            if "argv" in row["request"] and key["kind"] != "driver":
                counts["inner_commands"] += 1
    details = {}
    for lane, counts in roles.items():
        if counts["process-method"]:
            level = "method summaries, commands, numbered consumers and owner publications"
        elif counts["lift-method"]:
            level = "methods, subtests, operation multisets, projected requests and diagnostic decisions"
        elif counts["inner_commands"]:
            level = "projected commands and declared effects"
        elif counts["method"] or counts["recovery"]:
            level = "methods and static checks"
        elif counts["behavior"]:
            level = "controlled reference vectors"
        elif counts["shared"]:
            level = "shared product and fixture dependencies"
        else:
            level = "registration, selection, driver and completion only"
        details[lane] = dict(obligations=dict(counts), verified_extent=level)
    return dict(scope=work.name, drivers=details, eligibility="none",
                unsupported=["unlisted helper operations", "PE-dependent applicability outside the static projection",
                             "native equivalence, cost and settlement"], unknowns=work.unknowns)
