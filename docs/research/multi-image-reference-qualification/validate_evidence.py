#!/usr/bin/env python3
"""Validate the retained RTP.4a.0 provider-pair observations without executing binaries.

  python3 -B <this-file> historical [--self-check]
  python3 -B <this-file> applicability [--revision REV]

historical checks that the receipts, the producer facts and the producer manifest
agree with one another and with capture.json, and that every recorded source digest
matches the capture revision's Git objects. It then replays each receipt from its raw
fields: it reparses the retained output, rederives every address relation, base and
status requirement from the pinned producer facts and the same run's loader records,
and requires the stored summaries to agree. A claim whose raw evidence was not retained
is listed under recorded_only rather than reported as replayed. Nothing is read from
the working tree outside this directory.
applicability first runs historical, then reports whether the recorded sources are
unchanged at REV (default HEAD). Unchanged sources are not a new qualification.

Use --directory for a copy of the evidence and --history for a repository that holds
the recorded revisions. Exit status: 0 passed, 1 contradictory evidence, 2 missing
evidence or history.
"""

import argparse
import base64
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
REFERENCE_HARNESSES = ("tests/differential/reference/provider_pair.py", "tests/differential/reference/crt_streams.py")
BOUNDARY_HARNESSES = ("tests/integration/test_provider_pair.py", "tests/integration/pe_layout.py")
HARNESSES = (*REFERENCE_HARNESSES, *BOUNDARY_HARNESSES)
# The corrected harness also imports the protocol's stream limit.
REQUALIFICATION = "requalification"
# Each later capture of the corrected harness is kept in a folder of its own, oldest first. A
# capture never replaces an earlier one, and each must descend from the one before it.
REQUALIFICATIONS = (REQUALIFICATION, "requalification-2")
REQUALIFIED_HARNESSES = (*REFERENCE_HARNESSES, "tests/differential/reference/protocol.py")
# Forge's inspection and translation depend on the implementation as a whole.
FORGE_IMPLEMENTATION = ("CMakeLists.txt", "cmake", "cli", "compiler", "runtime", "conanfile.py", "conan.lock")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
STATUS = {"positive": "0x2a", "decoy-pointer": "0xa", "decoy-self": "0xb"}
LOADER_CASES = ("missing-export", "stripped-relocations", "arm64")
SCOPE = ("Retained records are consistent and bound to the revisions they record. Binaries are not executed, and "
         "expired hosted artifacts are not rehashed. Passing establishes nothing about any other revision.")

# The replay below restates the fixture's output format and the capture parent's
# protocol. It deliberately shares no code with the capture harness.
ADDRESS_LINE = re.compile(r"provider-pair/1 app=([0-9a-f]{16}) total=([0-9a-f]{16}) ref=([0-9a-f]{16}) "
                          r"add=([0-9a-f]{16}) self=([0-9a-f]{16})")
STORAGE_LINE = re.compile(r"provider-pair/1 sum=([0-9a-f]{8}) read=([0-9a-f]{8})")
MARKER = b"provider-pair/1"
# Exit statuses that provider-app.exe itself can produce (tests/fixtures/provider-app.s).
APPLICATION_STATUSES = (10, 11, 12, 13, 20, 42)
IDENTITY = {"positive": (True, True), "decoy-pointer": (False, True), "decoy-self": (True, False)}
APPLICATION, LIBRARY = "provider-app.exe", "forgeprovider.dll"
BREAKPOINT = "0x80000003"
LOADDLL = re.compile(r'Loaded L"([^"]+)" at ([0-9A-Fa-f]+): \w+')
WINE_DEBUG_LINE = re.compile(rb"^(?:[0-9a-f]+:){1,2}(?:trace|warn|err|fixme):[^\n]*\n", re.M)
PARENT_REPORT = re.compile(rb"(missing Windows runtime dependency|Windows loader startup failure) "
                           rb"\(0x([0-9a-f]{8})\)\r?\n\Z")
PARENT_CATEGORIES = ("missing Windows runtime dependency", "Windows loader startup failure")
WINE_STUB = re.compile(rb"unimplemented function ([\w.]+)")
# Schema 1's plain run kept only the digest of the harness's failure message. That
# harness (crt_streams.py at the capture commit) formatted it like this.
SCHEMA1_PARENT_FAILURE = "Wine capture parent failed before reporting provider-app.exe []: exit 1, stderr {!r}"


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


def check_reference_contract(backend, contract, schema):
    """The fixture contract, restated independently of the capture harness."""
    require(set(contract) == {*STATUS, *LOADER_CASES}, f"{backend}: incomplete case set")
    for name, status in STATUS.items():
        row = contract[name]
        relations = row["relations"]
        require(row["status"] == status and row["loader"]["status"] == status, f"{backend} {name}: status")
        require(row["stderr_bytes"] == 0 and not row["malformed_output"] and row["observation_written"],
                f"{backend} {name}: output")
        if schema >= 2:
            require(row["outcome"] == row["loader"]["outcome"] == "exit" and row["fixture_output"]
                    and row["loader"]["fixture_output"] and row["loader"]["malformed_output"] is False,
                    f"{backend} {name}: outcome or fixture output")
        for flag in ("application_at_preferred_base", "provider_bases_agree", "provider_rebased", "images_disjoint"):
            require(relations[flag] is True, f"{backend} {name}: {flag}")
        require(all(row["loader"]["agreement"].values()) and len(row["loader"]["agreement"]) == 2,
                f"{backend} {name}: the loader's bases differ from the reported addresses")
        identity = (relations["relocated_pointer_is_import_data"], relations["provider_self_is_import_function"])
        require(identity == IDENTITY[name], f"{backend} {name}: identity relations {identity}")
        require(row["storage"] == ({"sum": 42, "read": 42} if name == "positive" else None),
                f"{backend} {name}: storage")
    for name in LOADER_CASES:
        row = contract[name]
        for run in (row, row["loader"]):
            require(run["status"] is not None and int(run["status"], 16) not in (0, *APPLICATION_STATUSES),
                    f"{backend} {name}: the application ran with a rejected provider")
            if schema >= 2:
                require(run["outcome"] in ("exit", "loader") and run["fixture_output"] is False,
                        f"{backend} {name}: unconfirmed outcome or fixture output")
        require(not row["observation_written"], f"{backend} {name}: the application ran with a rejected provider")


def retained_bytes(record, label):
    """A stream's retained bytes, checked against its recorded size and digest. None when only
    the size and digest of nonempty output were kept."""
    if "text" in record:
        data = record["text"].encode("ascii")
    elif "base64" in record:
        data = base64.b64decode(record["base64"], validate=True)
    elif record["bytes"] == 0:
        data = b""
    else:
        return None
    require(len(data) == record["bytes"] and sha(data) == record["sha256"],
            f"{label}: retained stream differs from its recorded size or digest")
    return data


def module_bases(modules, label):
    """The single base the run's loader records give each image, or None."""
    bases = {}
    for module in modules:
        name = module["file"].lower()
        if name in (APPLICATION, LIBRARY):
            bases.setdefault(name, set()).add(int(module["base"], 16))
    for name, values in bases.items():
        require(len(values) == 1, f"{label}: conflicting loader records for {name}")
    return {name: next(iter(bases[name])) if name in bases else None for name in (APPLICATION, LIBRARY)}


class Replay:
    """Rederive one receipt's semantic claims from its raw fields and the pinned facts."""

    def __init__(self, backend, receipt, facts):
        self.backend = backend
        self.receipt = receipt
        self.schema = receipt["schema_version"]
        self.wine = backend == "wine"
        exports = {name: int(rva, 16) for name, rva in facts["provider"]["exports"].items()}
        self.preferred = int(facts["preferred_base"], 16)
        self.entry = int(facts["application"]["entry_rva"], 16)
        self.sizes = (int(facts["application"]["size_of_image"], 16), int(facts["provider"]["size_of_image"], 16))
        controls = facts["controls"]
        # The RVA that each derivation subtracts. A decoy moves exactly one of them.
        self.targets = {name: dict(total=exports["provider_total"], ref=exports["provider_total"],
                                   add=exports["provider_add"], self=exports["provider_add"])
                        for name in STATUS}
        self.targets["decoy-pointer"]["ref"] = int(controls["provider-decoy-pointer.dll"]["target_rva"], 16)
        self.targets["decoy-self"]["self"] = int(controls["provider-decoy-self.dll"]["target_rva"], 16)
        self.replayed, self.recorded_only = [], []

    def run(self):
        for name, case in self.receipt["cases"].items():
            require(case["kind"] == ("behavior" if name in STATUS else "loader"), f"{self.backend} {name}: kind")
            if name in STATUS:
                self.behavior(name, case)
            else:
                self.structural(name, case)
        return dict(replayed=self.replayed, recorded_only=self.recorded_only)

    def report(self, name, label, stdout):
        """Reparse one behavioral run's output and rederive every relation it supports."""
        prefix = f"{self.backend} {name} {label} run"
        require(stdout is not None, f"{prefix}: no retained output to replay")
        text = stdout.decode("ascii")
        lines = text.split("\n")
        require(lines[-1] == "" and len(lines) == (3 if name == "positive" else 2),
                f"{prefix}: missing, extra or unterminated fixture records")
        address = ADDRESS_LINE.fullmatch(lines[0])
        require(address, f"{prefix}: malformed address record")
        app, total, ref, add, self_ = (int(value, 16) for value in address.groups())
        storage = None
        if name == "positive":
            found = STORAGE_LINE.fullmatch(lines[1])
            require(found, f"{prefix}: malformed storage record")
            storage = dict(sum=int(found[1], 16), read=int(found[2], 16))
        target = self.targets[name]
        bases = dict(import_data=total - target["total"], relocated_pointer=ref - target["ref"],
                     import_function=add - target["add"], rip_relative=self_ - target["self"])
        base, app_base = bases["import_data"], app - self.entry
        app_size, provider_size = self.sizes
        require(app_base == self.preferred, f"{prefix}: the application is not at its fixed base")
        require(len(set(bases.values())) == 1, f"{prefix}: the four provider-base derivations disagree")
        require(base != self.preferred and base % 0x10000 == 0, f"{prefix}: provider not rebased to a 64 KiB base")
        require(base + provider_size <= app_base or app_base + app_size <= base, f"{prefix}: images overlap")
        identity = (ref == total, self_ == add)
        require(identity == IDENTITY[name], f"{prefix}: identity relations {identity}")
        require(storage == ({"sum": 42, "read": 42} if name == "positive" else None), f"{prefix}: storage {storage}")
        relations = dict(application_base=hex(app_base), provider_bases={k: hex(v) for k, v in bases.items()},
                         application_at_preferred_base=True, provider_bases_agree=True, provider_rebased=True,
                         provider_aligned_64k=True, images_disjoint=True,
                         relocated_pointer_is_import_data=identity[0], provider_self_is_import_function=identity[1])
        return relations, storage, (app_base, base)

    def run_fields(self, name, label, run, storage, records):
        """The stored per-run summary must agree with the replayed output."""
        prefix = f"{self.backend} {name} {label} run"
        # Schema 1 kept no output summary for the loader run.
        if self.schema >= 2 or label == "plain":
            require(run["observation_written"] is ("address" in records) and run["storage"] == storage,
                    f"{prefix}: stored observation summary differs from the retained output")
        if "malformed_output" in run:
            require(run["malformed_output"] is False or not records,
                    f"{prefix}: stored malformed flag differs from the retained output")
        if self.schema >= 2:
            require(run["fixture_records"] == records, f"{prefix}: stored fixture records differ from the output")

    def behavior(self, name, case):
        plain, loader = case["plain"], case["loader"]
        expected = STATUS[name]
        for label, run in (("plain", plain), ("loader", loader)):
            require(run["status"] == expected, f"{self.backend} {name} {label} run: status {run['status']}")
            if self.schema >= 2:
                require(run["outcome"] == "exit", f"{self.backend} {name} {label} run: unconfirmed outcome")
                self.parent(name, label, run)
        stdout = retained_bytes(plain["stdout"], f"{self.backend} {name} plain stdout")
        relations, storage, _ = self.report(name, "plain", stdout)
        records = ["address", "storage"] if storage else ["address"]
        require(case["relations"] == relations, f"{self.backend} {name}: stored relations differ from the replay")
        self.run_fields(name, "plain", plain, storage, records)
        require(plain["malformed_output"] is False, f"{self.backend} {name} plain run: stored malformed flag")
        require(retained_bytes(plain["stderr"], f"{self.backend} {name} plain stderr") == b"",
                f"{self.backend} {name} plain run: standard error output")

        stdout = retained_bytes(loader["stdout"], f"{self.backend} {name} loader stdout")
        relations, storage, (app_base, base) = self.report(name, "loader", stdout)
        require(loader["relations"] == relations, f"{self.backend} {name}: stored loader relations differ")
        self.run_fields(name, "loader", loader, storage, ["address", "storage"] if storage else ["address"])
        bases = module_bases(loader["modules"], f"{self.backend} {name} loader run")
        require(bases[APPLICATION] == app_base and bases[LIBRARY] == base,
                f"{self.backend} {name}: the loader's records differ from the same run's reported bases")
        require(loader["agreement"] == dict(application=hex(app_base), provider=hex(base),
                                            application_matches_report=True, provider_matches_report=True),
                f"{self.backend} {name}: stored loader agreement differs from the replay")
        self.modules(name, loader)
        if not self.wine:
            require(any(e["code"] == BREAKPOINT and e["first_chance"] for e in loader["exceptions"]),
                    f"{self.backend} {name}: no initial loader breakpoint in a run that reached the entry")
        self.replayed.append(f"{name}: statuses, output, all relations, storage and loader agreement")

    def structural(self, name, case):
        replayed, recorded = [], []
        require(case["relations"] is None, f"{self.backend} {name}: relations for a rejected provider")
        for label, run in (("plain", case["plain"]), ("loader", case["loader"])):
            prefix = f"{self.backend} {name} {label} run"
            status = run["status"]
            require(status is not None and int(status, 16) not in (0, *APPLICATION_STATUSES),
                    f"{prefix}: status {status} is not evidence of a structural rejection")
            require(not run.get("observation_written") and run.get("storage") is None,
                    f"{prefix}: fixture observation")
            outcome = self.outcome(name, label, run)
            if self.wine and self.schema >= 2:
                replayed.append(f"{label} run: " + ("status is the capture parent's pre-entry loader report"
                                                    if outcome == "loader" else
                                                    "status was reported after the capture parent's loader breakpoint"))
            stdout = retained_bytes(run["stdout"], f"{prefix} stdout")
            if outcome == "loader-schema1":
                # The schema 1 harness substituted empty output for a failed observer.
                recorded.append(f"{label} run: status and absence of fixture output (the observer's failure text "
                                f"is kept only as a digest, and stdout was not captured)")
            elif outcome == "loader-confirmed-schema1":
                replayed.append(f"{label} run: status is the capture parent's pre-entry loader report, so the "
                                "entry was not reached (stdout was not captured)")
            elif stdout is None:
                stub = " and the Wine stub identity" if label == "plain" and run.get("wine_stub") else ""
                recorded.append(f"{label} run: absence of fixture output{stub} (stdout kept only as "
                                f"{run['stdout']['bytes']} bytes and a digest)")
            else:
                cut = any(stdout.endswith(MARKER[:n]) for n in range(1, len(MARKER)))
                require(MARKER not in stdout and not cut, f"{prefix}: fixture output with a rejected provider")
                self.run_fields(name, label, run, None, [])
                replayed.append(f"{label} run: no fixture output")
            if label == "plain" and run.get("wine_stub"):
                streams = [retained_bytes(run[s], f"{prefix} {s}") for s in ("stdout", "stderr")]
                if None not in streams:
                    stub = WINE_STUB.search(b"".join(streams))
                    require(stub and stub[1].decode().lower() == run["wine_stub"], f"{prefix}: stub identity")
                    replayed.append("plain run: Wine stub identity")
        loader = case["loader"]
        bases = module_bases(loader["modules"], f"{self.backend} {name} loader run")
        require(loader["relations"] is None and loader["agreement"] == dict(
                application=None if bases[APPLICATION] is None else hex(bases[APPLICATION]),
                provider=None if bases[LIBRARY] is None else hex(bases[LIBRARY])),
                f"{self.backend} {name}: stored loader bases differ from the module records")
        self.modules(name, loader)
        if not self.wine:
            require(not any(e["code"] == BREAKPOINT for e in loader["exceptions"]),
                    f"{self.backend} {name}: a rejected start reached the initial loader breakpoint")
            replayed.append("loader run: no initial loader breakpoint")
        self.replayed.extend(f"{name} {item}" for item in replayed)
        self.recorded_only.extend(f"{name} {item}" for item in recorded)

    def outcome(self, name, label, run):
        """Classify how the stored status was obtained, replaying the observer protocol where possible."""
        if not self.wine:
            if self.schema >= 2:
                require(run["outcome"] == "exit", f"{self.backend} {name} {label} run: unconfirmed outcome")
            return "exit"
        if self.schema >= 2:
            return self.parent(name, label, run)
        if label == "plain" and run["launcher_ready"] is False:
            value = int(run["status"], 16)
            candidates = {sha(SCHEMA1_PARENT_FAILURE.format(f"{category} (0x{value:08x})\r\n".encode()).encode())
                          for category in PARENT_CATEGORIES}
            return "loader-confirmed-schema1" if run["diagnostic_sha256"] in candidates else "loader-schema1"
        if label == "loader" and not run["modules"]:
            return "loader-schema1"
        return "exit"

    def parent(self, name, label, run):
        """Replay the Wine capture parent's protocol from the retained streams (schema 2)."""
        prefix = f"{self.backend} {name} {label} run"
        if not self.wine:
            return run["outcome"]
        parent = run["capture_parent"]
        if run["outcome"] == "exit":
            require(parent == dict(exit=0, ready=True), f"{prefix}: exit status without the parent's readiness")
            return "exit"
        require(run["outcome"] == "loader", f"{prefix}: unconfirmed outcome {run['outcome']}")
        stderr = retained_bytes(run["stderr"], f"{prefix} stderr")
        require(stderr is not None, f"{prefix}: the loader report was not retained")
        report = PARENT_REPORT.search(WINE_DEBUG_LINE.sub(b"", stderr))
        require(parent == dict(exit=1, ready=False) and report and int(report[2], 16) == int(run["status"], 16)
                and run["loader_report"] == report[1].decode(),
                f"{prefix}: the status is not the capture parent's pre-entry loader report")
        return "loader"

    def modules(self, name, loader):
        """Schema 2 Wine receipts keep the loaddll trace, so the module records are rederived."""
        if not (self.wine and self.schema >= 2):
            return
        trace = retained_bytes(loader["stderr"], f"{self.backend} {name} loader stderr")
        require(trace is not None, f"{self.backend} {name}: the loader trace was not retained")
        traced = [(re.split(r"[\\/]+", path)[-1], hex(int(base, 16)))
                  for path, base in LOADDLL.findall(trace.decode(errors="replace"))]
        require(traced == [(m["file"], m["base"]) for m in loader["modules"]],
                f"{self.backend} {name}: stored module records differ from the loaddll trace")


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

        replay = {}
        for backend in ("windows", "wine"):
            receipt = documents[f"{backend}.json"]
            require(receipt["schema_version"] == 1, f"{backend}: identity")
            replay[f"{backend}.json"] = Replay(backend, receipt, facts).run()
            check_receipt(backend, receipt, facts, sha(manifest), sha(self.files[FACTS]))
            require(producer_manifest(receipt) == capture["run"]["executable_inputs_sha256"],
                    f"{backend}: producer manifest differs")
            environment = receipt["environment"]
            require(str(environment["run"]) == str(capture["run"]["id"]) and environment["commit"] == merge,
                    f"{backend}: the receipt names another run or revision")

        boundary = documents["forge-boundary.json"]
        require(boundary["forge_sha256"] == capture["forge"]["sha256"], "the boundary names another Forge executable")
        require(boundary["fixture_facts_sha256"] == sha(self.files[FACTS]), "the boundary used other fixture facts")
        for name, attempt in boundary["translation"].items():
            require(attempt["exit"] == 1 and attempt["stdout_bytes"] == 0 and attempt["previous_output_preserved"]
                    and attempt["directory_unchanged"], f"Forge published or replaced output for {name}")
        self.requalified = self.requalifications(facts)
        return dict(capture_commit=head, audited_main=audited, run=capture["run"]["id"],
                    receipts=sorted(RECEIPTS), raw_replay=replay, requalification=self.requalified)

    def requalifications(self, facts, documents=None):
        """Every retained capture under the corrected harness, oldest first. The documents of a
        folder may be replaced in memory, keyed by folder name."""
        results, previous = [], None
        for folder in REQUALIFICATIONS:
            result = self.requalification(facts, (documents or {}).get(folder), folder, previous)
            results.append(result)
            previous = result["capture_commit"]
        return results

    def requalification(self, facts, documents=None, name=REQUALIFICATION, previous=None):
        """A separately retained capture under the corrected harness, with the same fixture bytes."""
        folder = self.directory / name
        path = folder / "capture.json"
        if not path.is_file():
            raise MissingEvidence(f"missing requalification record: {name}/capture.json")
        record = parse(path.read_bytes())
        missing = [receipt for receipt in record["receipts"] if not (folder / receipt).is_file()]
        if missing:
            raise MissingEvidence("missing requalification receipts: " + ", ".join(missing))
        raw = {receipt: (folder / receipt).read_bytes() for receipt in record["receipts"]}
        for receipt, digest in record["receipts"].items():
            require(HEX64.fullmatch(digest) and sha(raw[receipt]) == digest,
                    f"retained file digest mismatch: {name}/{receipt}")
        require(set(record["receipts"]) == {"windows.json", "wine.json"}, "requalification receipt inventory")
        documents = documents or {receipt: parse(data) for receipt, data in raw.items()}

        original = require_commit(self.capture["capture_commit"], "capture_commit")
        head = require_commit(record["capture_commit"], f"{name}.capture_commit")
        base = require_commit(record["run"]["merge_parents"][0], f"{name}.run.merge_parents")
        merge = require_commit(record["run"]["merge_commit"], f"{name}.run.merge_commit")
        require(record["historical_capture"] == original, "the requalification names another historical capture")
        require(self.history.is_ancestor(original, head), "the requalification does not descend from the capture")
        # A later capture names the one before it, and never replaces it.
        require(record.get("previous_capture") == previous
                and (previous is None or self.history.is_ancestor(previous, head)),
                "the requalification does not descend from its predecessor")
        require(self.history.is_ancestor(base, head), "the requalification head does not contain its merge base")
        require(record["run"]["merge_parents"] == [base, head], "requalification merge parents differ")
        require(record["run"]["merge_tree"] == self.history.object_id(head, ""),
                "the requalification merge tree differs from its capture revision's tree")
        require(set(record["harnesses"]) == set(REQUALIFIED_HARNESSES), "requalification harness inventory")
        for path, digest in record["harnesses"].items():
            require(sha(self.history.read(head, path)) == digest, f"harness {path} differs from {head}")
        for source, digest in facts["sources"].items():
            require(sha(self.history.read(head, FIXTURE_SOURCES + source)) == digest,
                    f"fixture source {source} differs at the requalification revision")

        # The same fixture bytes: the producer's manifest and facts are the retained ones.
        manifest, facts_sha256 = sha(self.files[MANIFEST]), sha(self.files[FACTS])
        require(record["run"]["executable_inputs_sha256"] == manifest, "the requalification used other inputs")
        replay = {}
        for backend in ("windows", "wine"):
            receipt = documents[f"{backend}.json"]
            require(receipt["schema_version"] == 2, f"{name} {backend}: schema")
            result = Replay(backend, receipt, facts).run()
            require(not result["recorded_only"], f"{name} {backend}: claims without raw evidence: "
                                                 f"{result['recorded_only']}")
            replay[f"{backend}.json"] = result
            check_receipt(backend, receipt, facts, manifest, facts_sha256)
            environment = receipt["environment"]
            # A receipt without the attempt is bound to it by its job ID (see attempt_binding).
            attempt = environment["attempt"]
            require(str(environment["run"]) == str(record["run"]["id"]) and environment["commit"] == merge
                    and (attempt is None or str(attempt) == str(record["run"]["attempt"]))
                    and record["run"]["jobs"][backend]["conclusion"] == "success",
                    f"{name} {backend}: another run, attempt or revision")
            for key, value in record["backends"][backend].items():
                require(environment.get(key) == value, f"{name} {backend}: backend identity {key}")
        return dict(capture_commit=head, run=record["run"]["id"], attempt=record["run"]["attempt"],
                    raw_replay={name: len(result["replayed"]) for name, result in replay.items()})

    def observations(self):
        head = self.capture["capture_commit"]
        facts = parse(self.files[FACTS])
        sources = {FIXTURE_SOURCES + name: digest for name, digest in facts["sources"].items()}
        harnesses = self.capture["harnesses"]
        # The boundary capture ran tests/integration/test_provider_pair.py, which imports the
        # fixture builder and pe_layout.py, not the reference harnesses.
        reference = {**sources, **{p: d for p, d in harnesses.items() if p in REFERENCE_HARNESSES}}
        boundary = {**sources, **{p: d for p, d in harnesses.items() if p in BOUNDARY_HARNESSES}}
        return (Observation("provider-pair references", head, files=reference),
                Observation("Forge boundary", head, files=boundary, trees=FORGE_IMPLEMENTATION))

    def requalified_observations(self):
        """One observation per retained capture under the corrected harness, oldest first."""
        facts = parse(self.files[FACTS])
        files = {FIXTURE_SOURCES + name: digest for name, digest in facts["sources"].items()}
        observations = []
        for number, folder in enumerate(REQUALIFICATIONS, 1):
            record = parse((self.directory / folder / "capture.json").read_bytes())
            label = "provider-pair references (corrected harness)" + (f" {number}" if number > 1 else "")
            observations.append(Observation(label, record["capture_commit"], files={**files, **record["harnesses"]}))
        return tuple(observations)

    def applicability(self, target):
        reference, boundary = self.observations()
        return dict(target=self.history.commit(target), scope=APPLICABILITY_SCOPE,
                    observations=[assess(self.history, reference, target, self.requalified_observations()),
                                  assess(self.history, boundary, target)])

    def self_check(self):
        documents = {name: parse(self.files[name]) for name in RECEIPTS}
        rejected = []
        for label, (mutate, expected) in MUTATIONS.items():
            variant = copy.deepcopy(documents)
            mutate(variant)
            try:
                self.run(variant)
            except ValueError as error:
                require(expected in str(error), f"self-check rejected {label} for another reason: {error}")
                rejected.append(label)
                continue
            raise ValueError(f"self-check accepted invalid evidence: {label}")
        return rejected


def producer_manifest(receipt):
    return receipt["producer"]["manifest_sha256"]


def check_receipt(backend, receipt, facts, manifest_sha256, facts_sha256):
    """A reference receipt's identity, producer binding, contract and summaries."""
    producer = receipt["producer"]
    require(receipt["backend"] == backend and receipt["schema_version"] in (1, 2), f"{backend}: identity")
    require(producer["manifest_sha256"] == manifest_sha256, f"{backend}: producer manifest differs")
    require(producer["facts_sha256"] == facts_sha256 and producer["files"] == facts["files"],
            f"{backend}: producer facts differ")
    require(not receipt["requirement_failures"], f"{backend}: the receipt records requirement failures")
    check_reference_contract(backend, receipt["contract"], receipt["schema_version"])
    require(receipt["contract"] == {name: case_contract(case, receipt["schema_version"])
                                    for name, case in receipt["cases"].items()},
            f"{backend}: the contract summary differs from the raw cases")


def case_contract(case, schema=1):
    """The receipt's per-case contract, recomputed from its raw case record."""
    plain = case["plain"]
    row = dict(status=plain["status"], observation_written=plain["observation_written"], storage=plain["storage"])
    if schema >= 2:
        row = dict(outcome=plain["outcome"], status=plain["status"], fixture_output=bool(plain["fixture_records"]),
                   observation_written=plain["observation_written"], storage=plain["storage"])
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
    if schema >= 2:
        row["loader"] = dict(outcome=loader["outcome"], status=loader["status"],
                             fixture_output=bool(loader["fixture_records"]), **{
                                 k: v for k, v in row["loader"].items() if k != "status"})
        if case["kind"] == "behavior":
            row["loader"]["malformed_output"] = loader["malformed_output"]
    return row


def replace_stream(record, old, new):
    """Edit a retained stream and keep its recorded size and digest consistent with the edit."""
    text = record["text"]
    require(old in text, f"mutation target absent: {old}")
    record["text"] = text.replace(old, new, 1)
    raw = record["text"].encode("ascii")
    record.update(bytes=len(raw), sha256=sha(raw))


def set_stream(record, text):
    raw = text.encode("ascii")
    record.update(text=text, bytes=len(raw), sha256=sha(raw))


def cases(documents, backend):
    return documents[f"{backend}.json"]["cases"]


POSITIVE_LINE = ("provider-pair/1 app=0000000140001000 total=0000000000523008 ref=0000000000523008 "
                 "add=0000000000521000 self=0000000000521000\n")
# Each mutation and the message its rejection must carry. Raw-field mutations keep the
# stream's size and digest consistent, so only the semantic replay can reject them.
MUTATIONS = {
    "positive status": (lambda d: d["windows.json"]["contract"]["positive"].update(status="0xa"),
                        "windows positive: status"),
    "unrebased provider": (lambda d: d["wine.json"]["contract"]["positive"]["relations"].update(
        provider_rebased=False), "wine positive: provider_rebased"),
    "loader disagreement": (lambda d: d["windows.json"]["contract"]["decoy-pointer"]["loader"][
        "agreement"].update(provider_matches_report=False), "the loader's bases differ"),
    "decoy continued": (lambda d: d["wine.json"]["contract"]["decoy-self"].update(
        storage={"sum": 42, "read": 42}), "wine decoy-self: storage"),
    "other facts": (lambda d: d["windows.json"]["producer"].update(facts_sha256="0" * 64),
                    "windows: producer facts differ"),
    "published output": (lambda d: d["forge-boundary.json"]["translation"]["application_executable"].update(
        previous_output_preserved=False), "Forge published or replaced output"),
    "raw preferred-base pointer": (lambda d: replace_stream(
        cases(d, "windows")["positive"]["plain"]["stdout"], "ref=0000000000523008", "ref=0000000140003008"),
        "windows positive plain run: the four provider-base derivations disagree"),
    "raw loader-run pointer": (lambda d: replace_stream(
        cases(d, "wine")["decoy-self"]["loader"]["stdout"], "ref=0000000000733008", "ref=0000000140003008"),
        "wine decoy-self loader run: the four provider-base derivations disagree"),
    "raw loader base": (lambda d: cases(d, "windows")["decoy-self"]["loader"]["modules"][-1].update(
        base="0x510000"), "windows decoy-self loader run: conflicting loader records"),
    "conflicting module records": (lambda d: cases(d, "wine")["positive"]["loader"]["modules"].append(
        dict(event="loaddll", base="0x750000", file="ForgeProvider.dll")),
        "wine positive loader run: conflicting loader records"),
    "moved loader base": (lambda d: [m.update(base="0x740000") for m in cases(d, "wine")["positive"]["loader"][
        "modules"] if m["file"] == "ForgeProvider.dll"], "wine positive: the loader's records differ"),
    "raw storage value": (lambda d: replace_stream(
        cases(d, "wine")["positive"]["plain"]["stdout"], "read=0000002a", "read=00000028"),
        "wine positive plain run: storage"),
    "storage after decoy failure": (lambda d: replace_stream(
        cases(d, "windows")["decoy-pointer"]["loader"]["stdout"], "\n",
        "\nprovider-pair/1 sum=0000002a read=0000002a\n"),
        "windows decoy-pointer loader run: missing, extra or unterminated fixture records"),
    "fixture record in a structural run": (lambda d: set_stream(
        cases(d, "windows")["arm64"]["loader"]["stdout"], POSITIVE_LINE),
        "windows arm64 loader run: fixture output with a rejected provider"),
    "unconfirmed structural status": (lambda d: cases(d, "wine")["stripped-relocations"]["loader"].update(
        status=None), "wine stripped-relocations loader run: status None"),
    "stream digest tamper": (lambda d: cases(d, "windows")["positive"]["plain"]["stdout"].update(
        text=POSITIVE_LINE.replace("ref=0000000000523008", "ref=0000000000523009")),
        "windows positive plain stdout: retained stream differs from its recorded size or digest"),
}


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
