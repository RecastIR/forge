#!/usr/bin/env python3
"""Validate the retained RTP.4a.0 provider-pair observations without executing binaries.

  python3 -B <this-file> historical [--self-check]
  python3 -B <this-file> applicability [--revision REV]

historical checks that the receipts, the producer facts and the producer manifest
agree with one another and with capture.json, and that every recorded source digest
matches the capture revision's Git objects. It re-applies the fixture contract to
each receipt. Nothing is read from the working tree outside this directory.
applicability first runs historical, then reports whether the recorded sources are
unchanged at REV (default HEAD). Unchanged sources are not a new qualification.

Use --directory for a copy of the evidence and --history for a repository that holds
the recorded revisions. Exit status: 0 passed, 1 contradictory evidence, 2 missing
evidence or history.
"""

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import sys


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from evidence_revisions import (APPLICABILITY_SCOPE, History, MissingEvidence, Observation,  # noqa: E402
                                assess, require_commit)

RECEIPTS = ("windows.json", "wine.json", "forge-boundary.json")
FACTS = "provider-pair.json"
MANIFEST = "executable-inputs.SHA256SUMS"
FIXTURE_SOURCES = "tests/fixtures/"
HARNESSES = ("tests/differential/reference/provider_pair.py", "tests/differential/reference/crt_streams.py",
             "tests/integration/test_provider_pair.py", "tests/integration/pe_layout.py")
# Forge's inspection and translation depend on the implementation as a whole.
FORGE_IMPLEMENTATION = ("CMakeLists.txt", "cmake", "cli", "compiler", "runtime", "conanfile.py", "conan.lock")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
STATUS = {"positive": "0x2a", "decoy-pointer": "0xa", "decoy-self": "0xb"}
LOADER_CASES = ("missing-export", "stripped-relocations", "arm64")
SCOPE = ("Retained records are consistent and bound to the revisions they record. Binaries are not executed, and "
         "expired hosted artifacts are not rehashed. Passing establishes nothing about any other revision.")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"duplicate JSON key: {key}")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def check_reference_contract(backend, contract):
    """The fixture contract, restated independently of the capture harness."""
    require(set(contract) == {*STATUS, *LOADER_CASES}, f"{backend}: incomplete case set")
    for name, status in STATUS.items():
        row = contract[name]
        relations = row["relations"]
        require(row["status"] == status and row["loader"]["status"] == status, f"{backend} {name}: status")
        require(row["stderr_bytes"] == 0 and not row["malformed_output"] and row["observation_written"],
                f"{backend} {name}: output")
        for flag in ("application_at_preferred_base", "provider_bases_agree", "provider_rebased", "images_disjoint"):
            require(relations[flag] is True, f"{backend} {name}: {flag}")
        require(all(row["loader"]["agreement"].values()) and len(row["loader"]["agreement"]) == 2,
                f"{backend} {name}: the loader's bases differ from the reported addresses")
        identity = (relations["relocated_pointer_is_import_data"], relations["provider_self_is_import_function"])
        expected = {"positive": (True, True), "decoy-pointer": (False, True), "decoy-self": (True, False)}[name]
        require(identity == expected, f"{backend} {name}: identity relations {identity}")
        require(row["storage"] == ({"sum": 42, "read": 42} if name == "positive" else None),
                f"{backend} {name}: storage")
    for name in LOADER_CASES:
        row = contract[name]
        require(not row["observation_written"] and row["status"] not in (*STATUS.values(), "0xc", "0xd"),
                f"{backend} {name}: the application ran with a rejected provider")


class Validator:
    def __init__(self, directory, history):
        self.directory = directory.resolve()
        self.history = history
        path = self.directory / "capture.json"
        if not path.is_file():
            raise MissingEvidence(f"missing capture record: {path}")
        self.capture = parse(path.read_bytes())
        missing = [name for name in (*RECEIPTS, FACTS, MANIFEST) if not (self.directory / name).is_file()]
        if missing:
            raise MissingEvidence("missing retained files: " + ", ".join(missing))
        self.files = {name: (self.directory / name).read_bytes() for name in (*RECEIPTS, FACTS, MANIFEST)}

    def run(self, documents=None):
        capture = self.capture
        audited = require_commit(capture["audited_main"], "audited_main")
        head = require_commit(capture["capture_commit"], "capture_commit")
        merge = require_commit(capture["run"]["merge_commit"], "run.merge_commit")
        require(self.history.is_ancestor(audited, head), "the capture does not descend from audited main")
        # The merge commit is ephemeral. Its recorded parents and tree bind it to the retained head.
        require(capture["run"]["merge_parents"] == [audited, head], "merge commit parents differ from the record")
        require(capture["run"]["merge_tree"] == self.history.object_id(head, ""),
                "the merge commit's tree differs from the capture revision's tree")

        for name, digest in capture["retained"].items():
            require(name in self.files and HEX64.fullmatch(digest) and sha(self.files[name]) == digest,
                    f"retained file digest mismatch: {name}")
        require(set(capture["retained"]) == set(self.files), "retained inventory differs")
        documents = documents or {name: parse(self.files[name]) for name in RECEIPTS}
        facts = parse(self.files[FACTS])

        # The producer manifest binds the facts, which bind every provider-pair file.
        manifest = self.files[MANIFEST]
        listed = {name: digest for digest, name in (line.split("  ", 1) for line in manifest.decode().splitlines())}
        require(listed.get(FACTS) == sha(self.files[FACTS]), "facts differ from the producer manifest")
        for name, digest in facts["files"].items():
            require(listed.get(name) == digest, f"{name} differs between the facts and the manifest")
        require(facts["files"] == capture["fixture"]["files"], "fixture identities differ from capture.json")
        for name, digest in facts["sources"].items():
            require(sha(self.history.read(head, FIXTURE_SOURCES + name)) == digest,
                    f"fixture source {name} differs from the capture revision")
        for path, digest in capture["harnesses"].items():
            require(path in HARNESSES and sha(self.history.read(head, path)) == digest,
                    f"harness {path} differs from the capture revision")

        for backend in ("windows", "wine"):
            receipt = documents[f"{backend}.json"]
            producer = receipt["producer"]
            require(receipt["backend"] == backend and receipt["schema_version"] == 1, f"{backend}: identity")
            require(producer["manifest_sha256"] == sha(manifest) == capture["run"]["executable_inputs_sha256"],
                    f"{backend}: producer manifest differs")
            require(producer["facts_sha256"] == sha(self.files[FACTS]) and producer["files"] == facts["files"],
                    f"{backend}: producer facts differ")
            environment = receipt["environment"]
            require(str(environment["run"]) == str(capture["run"]["id"]) and environment["commit"] == merge,
                    f"{backend}: the receipt names another run or revision")
            require(not receipt["requirement_failures"], f"{backend}: the receipt records requirement failures")
            check_reference_contract(backend, receipt["contract"])
            require(receipt["contract"] == {name: case_contract(case) for name, case in receipt["cases"].items()},
                    f"{backend}: the contract summary differs from the raw cases")

        boundary = documents["forge-boundary.json"]
        require(boundary["forge_sha256"] == capture["forge"]["sha256"], "the boundary names another Forge executable")
        require(boundary["fixture_facts_sha256"] == sha(self.files[FACTS]), "the boundary used other fixture facts")
        for name, attempt in boundary["translation"].items():
            require(attempt["exit"] == 1 and attempt["stdout_bytes"] == 0 and attempt["previous_output_preserved"]
                    and attempt["directory_unchanged"], f"Forge published or replaced output for {name}")
        return dict(capture_commit=head, audited_main=audited, run=capture["run"]["id"],
                    receipts=sorted(RECEIPTS))

    def observations(self):
        head = self.capture["capture_commit"]
        facts = parse(self.files[FACTS])
        files = {FIXTURE_SOURCES + name: digest for name, digest in facts["sources"].items()}
        files.update(self.capture["harnesses"])
        return (Observation("provider-pair references", head, files=files),
                Observation("Forge boundary", head, files=files, trees=FORGE_IMPLEMENTATION))

    def applicability(self, target):
        return dict(target=self.history.commit(target), scope=APPLICABILITY_SCOPE,
                    observations=[assess(self.history, item, target) for item in self.observations()])

    def self_check(self):
        documents = {name: parse(self.files[name]) for name in RECEIPTS}
        mutations = {
            "positive status": lambda d: d["windows.json"]["contract"]["positive"].update(status="0xa"),
            "unrebased provider": lambda d: d["wine.json"]["contract"]["positive"]["relations"].update(
                provider_rebased=False),
            "loader disagreement": lambda d: d["windows.json"]["contract"]["decoy-pointer"]["loader"][
                "agreement"].update(provider_matches_report=False),
            "decoy continued": lambda d: d["wine.json"]["contract"]["decoy-self"].update(
                storage={"sum": 42, "read": 42}),
            "other facts": lambda d: d["windows.json"]["producer"].update(facts_sha256="0" * 64),
            "published output": lambda d: d["forge-boundary.json"]["translation"]["application_executable"].update(
                previous_output_preserved=False),
        }
        rejected = []
        for label, mutate in mutations.items():
            variant = copy.deepcopy(documents)
            mutate(variant)
            try:
                self.run(variant)
            except ValueError:
                rejected.append(label)
                continue
            raise ValueError(f"self-check accepted invalid evidence: {label}")
        return rejected


def case_contract(case):
    """The receipt's per-case contract, recomputed from its raw case record."""
    plain = case["plain"]
    row = dict(status=plain["status"], observation_written=plain["observation_written"], storage=plain["storage"])
    if case["kind"] == "behavior":
        row.update(stderr_bytes=plain["stderr"]["bytes"], malformed_output=plain["malformed_output"])
    if plain["wine_stub"]:
        row["wine_stub"] = plain["wine_stub"]
    if case["relations"]:
        row["relations"] = {k: v for k, v in case["relations"].items() if isinstance(v, bool)}
    loader = case["loader"]
    row["loader"] = dict(status=loader["status"],
                         relations={k: v for k, v in (loader["relations"] or {}).items() if isinstance(v, bool)},
                         agreement={k: v for k, v in loader["agreement"].items() if isinstance(v, bool)})
    return row


def main(argv):
    if not argv or argv[0] not in ("historical", "applicability", "-h", "--help"):
        argv = ["historical", *argv]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    operations = parser.add_subparsers(dest="operation", required=True)
    historical = operations.add_parser("historical", help="verify retained observations against their revisions")
    applicable = operations.add_parser("applicability", help="compare recorded sources with another revision")
    for command in (historical, applicable):
        command.add_argument("--directory", type=Path, default=HERE)
        command.add_argument("--history", type=Path, default=HERE.parents[2],
                             help="Git repository holding the recorded revisions (default: this checkout)")
    historical.add_argument("--self-check", action="store_true", help="reject deliberate invalid in-memory variants")
    applicable.add_argument("--revision", default="HEAD", help="revision to assess (default: HEAD)")
    args = parser.parse_args(argv)

    validator = Validator(args.directory, History(args.history))
    result = dict(operation="historical-integrity", status="passed", **validator.run(), scope=SCOPE)
    if args.operation == "historical" and args.self_check:
        result["negative_controls"] = validator.self_check()
    if args.operation == "applicability":
        result = dict(operation="applicability", historical_integrity="passed",
                      **validator.applicability(args.revision))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except MissingEvidence as error:
        print(f"RTP.4a.0 evidence validation incomplete: {error}", file=sys.stderr)
        sys.exit(2)
    except (ValueError, KeyError, TypeError, OSError) as error:
        print(f"RTP.4a.0 evidence validation failed: {error}", file=sys.stderr)
        sys.exit(1)
