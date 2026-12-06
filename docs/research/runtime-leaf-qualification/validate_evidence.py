#!/usr/bin/env python3
"""Validate retained RTP.2a observations without downloading or executing binaries.

Two separate operations, run from any directory:

  python3 -B <this-file> historical --require-final --self-check
  python3 -B <this-file> applicability [--revision REV]

historical checks that the retained records are internally consistent and bound to
the revisions they recorded. Production sources and provenance authorities are read
from those revisions' Git objects, never from the working tree. It also checks the
PR #48 prefixed-NOP follow-up in prefixed-nop/. A bare invocation without an
operation runs historical. applicability first runs historical, then reports
whether each observation's recorded sources are unchanged, changed or requalified
at REV (default HEAD), or unknown when history is missing.

Use --directory for a disposable copy of the evidence, --root for its source
checkout and --history for a repository that holds the recorded revisions. The
self-check mutates in-memory copies only and must reject a changed vector hash,
missing optimization stage, altered axis, and boolean outcome ID.

Exit status: 0 passed, 1 contradictory or corrupted evidence, 2 missing evidence or
history.
"""

import argparse
import copy
import hashlib
import importlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys


HERE = Path(__file__).resolve().parent
RELATIVE = Path("docs/research/runtime-leaf-qualification")
sys.path.insert(0, str(HERE.parent))
from evidence_revisions import (APPLICABILITY_SCOPE, History, MissingEvidence, Observation,  # noqa: E402
                                assess, require_commit)

FOLLOW_UP = "prefixed-nop"
# The Forge sources that translate and run a guest executable. Guest receipts state no
# per-file digests, so applicability compares this declared scope by Git object identity.
FORGE_IMPLEMENTATION = ("CMakeLists.txt", "cmake", "cli", "compiler", "runtime", "conanfile.py", "conan.lock")
# Local Linux captures share fp-linux.json's source revision. Hosted receipts name a run
# in the ledger's retained_file_origins.
LOCAL_LINUX = ("forge-linux-evidence.json", "strcmp-linux.json", "fp-linux-vectors.json")
OPTIMIZATIONS = {"O0", "O2"}
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
BITS = re.compile(r"[0-9a-f]{16}\Z")
FINAL_RECEIPTS = (
    "source-audit.json", "forge-linux-evidence.json", "forge-darwin-evidence.json",
    "forge-darwin-sanitize-evidence.json", "strcmp-linux.json", "strcmp-darwin.json",
    "strcmp-windows.json", "strcmp-wine.json", "guest-windows.json", "guest-darwin.json",
    "fp-linux-vectors.json", "fp-windows-vectors.json", "fp-wine-vectors.json",
    "fp-darwin-vectors.json", "fp-windows-comparison.json", "hosted-evidence.json",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"non-JSON numeric constant: {value}")


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)


def matching_hash(raw, expected, label):
    require(isinstance(expected, str) and HEX64.fullmatch(expected), f"invalid SHA-256: {label}")
    require(sha(raw) == expected, f"SHA-256 mismatch: {label}")


def complete(builds, label):
    require(set(builds) == OPTIMIZATIONS, f"incomplete O0/O2 stages: {label}")


def normalize(name):
    """Resolve the audit's relative "../" references to a repository path."""
    parts = []
    for part in Path(name).parts:
        if part == "..":
            require(parts, f"path outside the checkout: {name}")
            parts.pop()
        elif part != ".":
            parts.append(part)
    return "/".join(parts)


class Validator:
    def __init__(self, root, directory, history=None):
        self.root, self.directory = root.resolve(), directory.resolve()
        self.history = history or History(self.root)
        self.fixtures = self.root / RELATIVE
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(self.fixtures))
        self.pack = importlib.import_module("fp_pack")
        self.fp = importlib.import_module("fp_probe")
        self.comparator = importlib.import_module("fp_compare")
        self.forge = importlib.import_module("forge_probe")
        self.strings = importlib.import_module("strcmp_probe")
        self.documents, self.json_lines, self.fp_data = {}, {}, {}
        for path in sorted(self.directory.glob("*.json")):
            self.documents[path.name] = parse(path.read_bytes())
        for path in sorted(self.directory.glob("*.jsonl")):
            self.json_lines[path.name] = [parse(line) for line in path.read_bytes().splitlines()]
        if "source-audit.json" not in self.documents:
            raise MissingEvidence("missing source-audit.json, which records the audited revision")
        self.inputs, self.expected, self.reference = self.strings.reference_inputs()
        self.raw_strcmp = b"".join(struct.pack("<i", next(
            (a - b for a, b in zip(left, right) if a != b or a == 0), 0))
            for left, right in self.inputs)
        # The provenance authorities are those the audit cites, as committed at that revision.
        audit = self.documents["source-audit.json"]
        self.audit_commit = require_commit(audit["audit_commit"], "source-audit.json audit_commit")
        self.authorities = {normalize((RELATIVE / name).as_posix()) for name in audit["provenance_authorities"]}
        provenance = parse(self.authority("docs/research/runtime-component-sourcing/provenance-leaf.json"))
        self.musl_strcmp = next(row["sha256"] for row in provenance["incorporated_upstream_files"]
                                if row["source"] == "musl" and row["path"] == "src/string/strcmp.c")
        self.fp_authority = parse(self.authority("docs/research/runtime-provider-bootstrap/experiment-evidence.json"))["provenance"]
        self.follow_up = None

    def authority(self, path):
        require(path in self.authorities, f"provenance authority not cited by the source audit: {path}")
        return self.history.read(self.audit_commit, path)

    def file_hashes(self, mapping, base=None):
        """Check retained evidence-directory files: producers, harnesses and fixtures."""
        base = self.fixtures if base is None else base
        for name, expected in mapping.items():
            path = (base / name.replace("\\", "/")).resolve()
            require(path.is_relative_to(self.fixtures), f"evidence identity outside the evidence directory: {name}")
            matching_hash(path.read_bytes(), expected, name)

    def source_hashes(self, mapping, revision, label):
        """Check production identities as committed at the revision the record names."""
        for name, expected in mapping.items():
            matching_hash(self.history.read(revision, name.replace("\\", "/")), expected, f"{label} at {revision}:{name}")

    def split_sources(self, mapping):
        """Separate retained evidence-directory files from production sources."""
        prefix = RELATIVE.as_posix() + "/"
        evidence = {name.removeprefix(prefix): value for name, value in mapping.items() if name.startswith(prefix)}
        return evidence, {name: value for name, value in mapping.items() if not name.startswith(prefix)}

    def source_audit(self):
        audit = self.documents["source-audit.json"]
        # Only the audited revision's objects establish these identities. Later edits to the
        # same files are reported by the applicability operation, not here.
        self.source_hashes(audit["files"], self.audit_commit, "audited main")

    def forge_receipt(self, document, label):
        require(document["status"] == "passed", f"incomplete Forge receipt: {label}")
        require(document["sanitizers"]["enabled"] is ("sanitize" in label), f"Forge instrumentation stage differs: {label}")
        if "darwin" in label:
            require(document["host"]["platform"].startswith("macOS") and document["host"]["machine"] == "arm64",
                    f"Forge Darwin receipt is not native ARM64: {label}")
        revision = require_commit(document["source_commit"], f"{label} source_commit")
        retained, production = self.split_sources(document["source_sha256"])
        self.file_hashes(retained)
        self.source_hashes(production, revision, label)
        _, _, reference = self.forge.verified_corpus()
        require(document["reference"] == reference, f"retained corpus identity differs: {label}")
        complete(document["variants"], label)
        for build in document["variants"].values():
            require(build["status"] == "passed" and build["cases"] == len(self.expected), f"incomplete Forge corpus: {label}")
            require(build["exact_mismatches_with_windows"] == build["sign_mismatches_with_windows"] == 0,
                    f"unexpected Forge result mismatch: {label}")
            require(build["result_vector_sha256"] == reference["result_vector_sha256"], f"Forge output identity differs: {label}")
            require(build["state"] == {"managed_corpus_cases": len(self.expected), "guest_errno_changes": 0,
                                      "guest_last_error_changes": 0, "host_errno_changes": 0}, f"Forge state mismatch: {label}")
            rows = build["boundary_cases"]
            require(len(rows) == len({row["name"] for row in rows}) == 14, f"incomplete Forge boundaries: {label}")
            # Fixed original-fixture oracle, not a new production service signature.
            returned = {"nul_at_mapping_end": ("valid", 0), "prefix_across_distinct_backings": ("valid", -1),
                        "identical_pointer": ("valid", 0), "unaligned_overlapping_read_only": ("valid", 1),
                        "nul_at_uint64_max": ("synthetic_guest_valid", 0),
                        "difference_before_inaccessible_tail": ("invalid_C_characterization", -1)}
            faulted = {"first_left_fault": (0x2000, "UNMAPPED"), "first_right_fault": (0x3000, "UNMAPPED"),
                       "prefix_then_left_hole": (0x2000, "UNMAPPED"), "identical_unterminated_pointer": (0x2000, "UNMAPPED"),
                       "null_left": (0, "UNMAPPED"), "null_right_after_left_nul": (0, "UNMAPPED"),
                       "address_addition_overflow": ((1 << 64) - 2, "OVERFLOW"), "execute_only_read_denied": (0x1000, "PERMISSION")}
            header = self.history.read(revision, "runtime/include/forge/runtime.h").decode()
            constants = {name: int(number) for name, number in re.findall(r"#define (FORGE_RT_\w+) UINT32_C\((\d+)\)", header)}
            require({row["name"] for row in rows} == set(returned) | set(faulted), f"Forge boundary case names differ: {label}")
            for row in rows:
                expected = {"name": row["name"], "last_error": 0xfedcba98}
                if row["name"] in returned:
                    domain, result = returned[row["name"]]
                    expected.update(domain=domain, status=constants["FORGE_RT_OK"], result=result,
                                    fault_address=11, fault_access=12, fault_reason=13)
                else:
                    address, reason = faulted[row["name"]]
                    expected.update(domain="Forge_safety_characterization" if row["name"] == "execute_only_read_denied" else "invalid_C_characterization",
                                    status=constants["FORGE_RT_GUEST_FAULT"], result=0x1234567, fault_address=address,
                                    fault_access=constants["FORGE_RT_READ"], fault_reason=constants["FORGE_RT_FAULT_" + reason])
                require(row == expected, f"Forge boundary result/fault/state differs: {label}/{row['name']}")
        require(document["variants"]["O0"]["boundary_cases"] == document["variants"]["O2"]["boundary_cases"],
                f"Forge optimization changes boundary observations: {label}")

    def string_receipt(self, document, label):
        require(document["status"] == "passed", f"incomplete strcmp receipt: {label}")
        system, machine = ("Darwin", "arm64") if label == "strcmp-darwin.json" else ("Linux", "x86_64")
        require(document["environment"]["system"] == system and document["environment"]["machine"] == machine
                and document["stage"] == f"{system} {machine} host-owned harness execution", f"native strcmp stage differs: {label}")
        self.file_hashes(document["harnesses"])
        source = document["source"]
        revision = require_commit(document["source_commit"], f"{label} source_commit")
        self.source_hashes({source["provenance_record"]: source["provenance_sha256"]}, revision, label)
        require(source["sha256"] == self.musl_strcmp, f"musl source differs: {label}")
        require(document["reference"] == self.reference, f"retained corpus differs: {label}")
        complete(document["builds"], label)
        for opt, build in document["builds"].items():
            require(set(build["vectors"]) == set(self.strings.VARIANTS), f"missing strcmp variants: {label}/{opt}")
            for name, row in build["vectors"].items():
                require(row["cases"] == len(self.expected) and row["sign_mismatches_with_windows"] == row["errno_changes"] == 0,
                        f"strcmp corpus or state mismatch: {label}/{opt}/{name}")
                require(row["sign_normalized_vector_sha256"] == self.reference["result_vector_sha256"], f"strcmp sign vector differs: {label}/{name}")
                if name.endswith("normalized"):
                    require(row["exact_mismatches_with_windows"] == 0 and row["result_vector_sha256"] == self.reference["result_vector_sha256"],
                            f"normalized strcmp differs: {label}/{name}")
                if name == "musl_raw":
                    require(row["exact_mismatches_with_windows"] == 64797 and row["result_vector_sha256"] == sha(self.raw_strcmp),
                            f"raw/sign strcmp negative control differs: {label}")
            guard = build["guard_record"]
            name = guard.get("committed_file", label.removesuffix(".json") + f"-guards-{opt}.jsonl")
            matching_hash((self.directory / name).read_bytes(), guard["sha256"], name)
            groups, negative = self.strings.validate_guards(self.json_lines[name])
            require(build["guard_cases"] == 435 and groups == build["guards"] and negative == build["negative_controls"],
                    f"guard summary or staging negative control differs: {label}/{opt}")

    def windows_strings(self, document, label, wine=False):
        require(document["stage"] == ("Wine-native-reference-not-Windows-or-Forge" if wine else "actual-Windows-native-reference-not-Forge"),
                f"Windows/Wine stage classification differs: {label}")
        require(document["input_vector_sha256"] == self.reference["input_vector_sha256"], f"Windows corpus differs: {label}")
        if wine:
            matching_hash((self.directory / "strcmp-windows.json").read_bytes(), document["producer_windows_receipt_sha256"], "Wine Windows producer")
        else:
            require(document["prior_reference_sha256"] == self.reference["receipt_sha256"] and document["cases"] == len(self.expected),
                    "fresh Windows reference does not bind retained corpus")
            self.file_hashes({name: value for name, value in document["source_hashes"].items() if name != "strcmp.c"})
            require(document["source_hashes"]["strcmp.c"] == self.musl_strcmp, "Windows musl source differs")
            runtime = document["runtime"]
            require(all(runtime[key] == self.reference["runtime"][key] for key in ["path", "sha256", "file_version", "export"])
                    and runtime["resolved_rva"] == self.reference["runtime"]["export_rva"], "Windows runtime/export identity differs")
        builds = {row["optimization"].removeprefix("-"): row for row in document["builds"]}
        require(len(builds) == len(document["builds"]), f"duplicate optimization: {label}")
        complete(builds, label)
        for opt, build in builds.items():
            if not wine:
                require(build["child_identity"] == {"path": document["runtime"]["path"], "strcmp_rva": document["runtime"]["resolved_rva"]},
                        "Windows child resolved a different runtime/export")
            variants = {row["name"]: row for row in build["variants"]}
            require(len(build["variants"]) == 4 and set(variants) == {"msvcrt", "musl", "normalized", "staged-negative"}, f"missing variants: {label}/{opt}")
            for name, row in variants.items():
                require(row["cases"] == len(self.expected) and row["state_changes"] == row["legacy_errno_changes"] == row["caller_errno_changes"] == row["last_error_changes"] == 0,
                        f"Windows/Wine corpus state differs: {label}/{opt}/{name}")
                require(row["sign_windows_mismatches" if wine else "sign_mismatches"] == 0, f"Windows/Wine sign mismatch: {label}")
                want = sha(self.raw_strcmp) if name == "musl" else self.reference["result_vector_sha256"]
                require(row["result_vector_sha256"] == want and row["exact_windows_mismatches" if wine else "exact_mismatches"] == (64797 if name == "musl" else 0),
                        f"Windows/Wine exact/raw negative control differs: {label}/{name}")
                rows = row["boundary"]
                cases = ({(0, 0, 0), (0, 1, 63)} | {(kind, 0, 0) for kind in [1, 2, 3, 4, 5, 6, 9]} if wine else
                         {(kind, a, b) for kind in [0, 1] for a in [0, 1, 7, 31] for b in [0, 3, 15, 63]} |
                         {(kind, 0, 0) for kind in range(2, 10)})
                require(len(rows) == len(cases) and {(r["kind"], r["left_gap"], r["right_gap"]) for r in rows} == cases,
                        f"incomplete Windows/Wine boundary cases: {label}/{name}")
                sentinels = self.documents["strcmp-windows.json"]["sentinels"]
                for boundary in rows:
                    kind = boundary["kind"]
                    require(boundary["domain"] == ("valid-string" if kind < 5 else "invalid-input-characterization"), "boundary input-domain label differs")
                    fault = kind in {6, 7, 8} or (name == "staged-negative" and kind in {5, 9})
                    if wine:
                        require(boundary["timeout"] is False and boundary["completion"] ==
                                ("wine-diagnosed-read-page-fault" if fault else "fixture-returned-result"), f"Wine boundary stage differs: {name}/{kind}")
                        if fault:
                            require(boundary["diagnosed_read_page_fault"] is True and boundary["fault_diagnostic_lines"]
                                    and boundary["guest_exception_code"] is None and boundary["host_exit_status_is_guest_status"] is False,
                                    "Wine fault lacks distinct diagnostic evidence")
                        else:
                            require(boundary["host_returncode"] == 0, "Wine result lacks successful fixture exit")
                    else:
                        status = 0xc0000005 if fault else 0
                        require(boundary["returncode"] == status and boundary["termination_code_hex"] == f"0x{status:08x}",
                                f"Windows boundary exception/return differs: {name}/{kind}")
                    if not fault:
                        raw_value = {1: -254, 4: 120, 5: -25, 9: -25}.get(kind, 0)
                        require(boundary["value"] == (raw_value if name == "musl" else self.strings.sign(raw_value)), "boundary result differs")
                        require(boundary["legacy_errno"] == boundary["caller_errno"] == sentinels["errno"]
                                and boundary["last_error"] == sentinels["last_error"], "boundary error sentinel differs")
            if wine:
                windows_build = next(row for row in self.documents["strcmp-windows.json"]["builds"] if row["optimization"] == "-" + opt)
                require(build["binary_sha256"] == windows_build["binary_sha256"], "Wine did not reuse Windows fixture bytes")
            else:
                for kind in [5, 9]:
                    direct = next(row for row in variants["normalized"]["boundary"] if row["kind"] == kind)
                    staged = next(row for row in variants["staged-negative"]["boundary"] if row["kind"] == kind)
                    require(direct["returncode"] == 0 and staged["returncode"] == 0xc0000005,
                            f"staging additional-read negative control failed: {label}/{kind}")

    def guest_receipt(self, document, label, producer=None, executed=None):
        """Check one guest receipt. producer is its Windows receipt (default: the retained one).

        executed optionally requires each optimization's Darwin stage: True for translated
        execution, False for a rejection without publication.
        """
        producer = self.documents["guest-windows.json"] if producer is None else producer
        self.file_hashes({"strcmp_guest.c": document["fixture_sha256"], "guest_probe.py": document["producer_sha256"]})
        require(document["status"] == "completed", f"incomplete independent EXE observation: {label}")
        complete(document["builds"], label)
        windows = label.endswith("guest-windows.json")
        require(document["platform"].startswith("Windows" if windows else "macOS") and document["machine"] == ("AMD64" if windows else "arm64"),
                f"independent guest fixture host differs: {label}")
        if windows:
            require(document["musl_sha256"] == self.musl_strcmp, f"guest musl source differs: {label}")
        else:
            require(document["windows_producer_head"] == producer["source_head"], f"independent guest Windows producer differs: {label}")
        for opt, build in document["builds"].items():
            if windows:
                require(build["stage"] == "actual-Windows-independent-EXE-execution" and build["exit"] == build["expected_exit"] == 42,
                        f"Windows independent body differs: {label}")
            else:
                previous = producer["builds"][opt]
                require(build["pe_sha256"] == previous["sha256"] and build["windows_exit"] == previous["exit"] == 42,
                        f"translated body differs from Windows fixture identity: {label}")
                translated = build["stage"] == "translated-Darwin-execution"
                if translated:
                    require(build["compiler_exit"] == 0 and build["published"] and build["matches_windows"] and build["exit"] == 42
                            and not build["stdout"] and not build["stderr"], f"translated body execution differs: {label}")
                else:
                    require(build["stage"] == "Forge-rejected-or-build-blocked" and build["compiler_exit"] != 0 and not build["published"],
                            f"unqualified or incorrectly published guest stage: {label}")
                if executed is not None:
                    require(translated is executed[opt], f"guest {opt} stage differs from the recorded outcome: {label}")

    def packed_fp(self, document, label):
        pack = self.pack
        require(type(document["schema_version"]) is int and document["schema_version"] == 1
                and document["record_fields"] == pack.RECORD_FIELDS and document["outcome_fields"] == pack.RESULT_FIELDS,
                f"FP schema differs: {label}")
        require(document["axes"] == {"round": pack.ROUNDS, "seed": pack.SEEDS, "pattern_order": "receipt.patterns insertion order",
                                     "variant": pack.VARIANTS, "nesting": ["round", "seed", "x", "y", "variant"]}, f"FP axes differ: {label}")
        require(all(type(value) is int for value in document["axes"]["seed"]), f"FP seed axis type differs: {label}")
        receipt = document["receipt"]
        complete(document["builds"], label)
        complete(receipt["builds"], label + "/receipt")
        require(list(receipt["patterns"].items()) == list(self.fp.PATTERNS.items()), f"FP bit-pattern axis differs: {label}")
        require(document["receipt_line_ending"] in {"LF", "CRLF"}, f"invalid receipt line ending: {label}")
        newline = "\r\n" if document["receipt_line_ending"] == "CRLF" else "\n"
        receipt_raw = (json.dumps(receipt, indent=2) + "\n").replace("\n", newline).encode()
        matching_hash(receipt_raw, document["original_receipt_sha256"], label + "/receipt")
        matching_hash(("\n".join(receipt["patterns"].values()) + "\n").encode("ascii"), receipt["input_sha256"], label + "/corpus")
        self.file_hashes(receipt["fixture_sha256"])
        upstream = receipt["upstream"]
        require(upstream["provenance_record"].replace("\\", "/") == "docs/research/runtime-provider-bootstrap/experiment-evidence.json"
                and upstream["revision"] == self.fp_authority["musl_revision"]
                and upstream["source_sha256"] == self.fp_authority["source_sha256"]["src/math/fmax.c"], f"FP upstream identity differs: {label}")
        for outcome in document["outcomes"]:
            require(isinstance(outcome, list) and len(outcome) == len(pack.RESULT_FIELDS), f"invalid FP outcome width: {label}")
            for field, value in zip(pack.RESULT_FIELDS, outcome):
                if field in {"result", "control_before", "control_after"}:
                    require(isinstance(value, str) and BITS.fullmatch(value), f"invalid FP bit representation: {label}/{field}")
                else:
                    require(type(value) is int, f"invalid FP integer state: {label}/{field}")
        data = {}
        for opt, build in document["builds"].items():
            require(build["line_ending"] in {"LF", "CRLF"}, f"invalid FP vector line ending: {label}")
            require(build["original_vector_sha256"] == receipt["builds"][opt]["result_vector_sha256"], f"FP receipt/vector hash disagreement: {label}/{opt}")
            for row in document["vectors"][build["vector"]]:
                require(all(type(index) is int for index in row), f"invalid FP outcome index type: {label}")
            raw = pack.restore_vector(document, opt)
            rows = [parse(line) for line in raw.splitlines()]
            require(len(rows) == 16001 and rows[0]["kind"] == "identity", f"incomplete FP vector: {label}/{opt}")
            require(all(receipt["builds"][opt]["identity"].get(key) == value for key, value in rows[0].items() if key != "kind"),
                    f"FP identity header differs from receipt: {label}/{opt}")
            require(self.fp.summarize(rows[1:], receipt["platform"].startswith("Windows") or "Wine" in receipt["stage"]) == receipt["builds"][opt]["summary"],
                    f"FP summary does not reproduce: {label}/{opt}")
            data[opt] = {(row["round"], row["seed"], row["x"], row["y"], row["variant"]): row for row in rows[1:]}
        return receipt, data

    def fp_comparison(self, comparison):
        windows, reference = self.fp_data["fp-windows-vectors.json"]
        require(comparison["windows_identity"] == windows["windows"] and comparison["input_sha256"] == windows["input_sha256"], "FP Windows reference identity differs")
        require(comparison["windows_vector_sha256"] == {opt: windows["builds"][opt]["result_vector_sha256"] for opt in ["O0", "O2"]}, "FP Windows vector identity differs")
        require(len(comparison["candidates"]) == len(self.fp_data), "incomplete FP platform comparison")
        seen = set()
        for candidate in comparison["candidates"]:
            complete(candidate["builds"], "FP comparison candidate")
            matches = [(name, report, data) for name, (report, data) in self.fp_data.items()
                       if all(candidate[key] == report[key] for key in ["platform", "machine", "compiler", "source_sha"])]
            require(len(matches) == 1 and matches[0][0] not in seen, "missing or duplicate FP comparison platform")
            name, report, data = matches[0]
            seen.add(name)
            for opt, build in candidate["builds"].items():
                require(build["identity"] == report["builds"][opt]["identity"] and build["vector_sha256"] == report["builds"][opt]["result_vector_sha256"], "FP comparison capture identity differs")
                expected = {variant: self.comparator.compare(reference[opt], {key: row for key, row in data[opt].items() if key[-1] == variant},
                                                             report["machine"].lower() in {"amd64", "x86_64"})
                            for variant in ["runtime", "musl", "ordinary-max-negative"]}
                require(build["variants"] == expected, f"FP comparison does not reproduce: {name}/{opt}")

    def capture_revision(self, name, document):
        """Return the source revision a receipt records for its own capture."""
        if name.startswith("fp-") and name.endswith("-vectors.json"):
            return document["receipt"]["source_sha"]
        if name.startswith(("forge-", "strcmp-linux", "strcmp-darwin")):
            return document["source_commit"]
        return document["source_head"]

    def captures(self):
        """Bind each receipt's recorded revision to the ledger and the audited history.

        A hosted receipt must name the head of the run the ledger says produced it. The local
        Linux receipts must name fp-linux.json's revision. Every capture must descend from the
        audited main, so a receipt cannot borrow an unrelated revision whose files happen to match.
        """
        ledger = self.documents["hosted-evidence.json"]
        heads = {run["run_id"]: require_commit(run["head_sha"], f"ledger run {run['run_id']}") for run in ledger["capture_runs"]}
        local = require_commit(self.documents["fp-linux.json"]["native"]["source_sha"], "fp-linux.json native source_sha")
        captured = {}
        for name, document in sorted(self.documents.items()):
            if name.startswith(("forge-", "strcmp-", "guest-", "fp-")) and name.endswith(".json") and name not in {"fp-linux.json", "fp-windows-comparison.json"}:
                if name in LOCAL_LINUX:
                    expected = local
                else:
                    runs = {int(run) for run in re.findall(r"run(\d+)", ledger["retained_file_origins"].get(name, ""))}
                    require(len(runs) == 1 and runs <= heads.keys(), f"receipt has no unique ledger capture run: {name}")
                    expected = heads[runs.pop()]
                revision = require_commit(self.capture_revision(name, document), f"{name} capture revision")
                require(revision == expected, f"capture revision differs from the ledger: {name} records {revision}, expected {expected}")
                captured[name] = revision
        for revision in sorted(set(captured.values())):
            require(self.history.is_ancestor(self.audit_commit, revision),
                    f"capture revision {revision} does not descend from audited main {self.audit_commit}")
        return captured

    def follow_up_capture(self):
        """Check the PR #48 follow-up: new receipts at their own revision, historical receipts unchanged.

        The follow-up must execute both optimization levels. The historical Darwin receipt must
        still record the O2 rejection that the follow-up names, so the two stay distinguishable.
        """
        folder = self.directory / FOLLOW_UP
        if not (folder / "capture.json").exists():
            raise MissingEvidence(f"missing follow-up capture record: {FOLLOW_UP}/capture.json")
        capture = parse((folder / "capture.json").read_bytes())
        require(capture["schema_version"] == 1, "unsupported follow-up capture schema")
        revision = require_commit(capture["capture_commit"], "follow-up capture_commit")
        fix = require_commit(capture["fix_commit"], "follow-up fix_commit")
        require(self.history.is_ancestor(fix, revision), f"follow-up capture {revision} does not contain fix {fix}")
        require(self.history.is_ancestor(self.audit_commit, revision), f"follow-up capture {revision} does not descend from audited main")
        require(set(capture["receipts"]) == {"guest-windows.json", "guest-darwin.json"}, "follow-up receipts differ")
        receipts = {}
        for name, digest in capture["receipts"].items():
            raw = (folder / name).read_bytes()
            matching_hash(raw, digest, f"{FOLLOW_UP}/{name}")
            receipts[name] = parse(raw)
        windows, darwin = receipts["guest-windows.json"], receipts["guest-darwin.json"]
        require(windows["source_head"] == darwin["source_head"] == darwin["windows_producer_head"] == revision,
                "follow-up receipts are not bound to their capture revision")
        self.guest_receipt(windows, f"{FOLLOW_UP}/guest-windows.json")
        self.guest_receipt(darwin, f"{FOLLOW_UP}/guest-darwin.json", producer=windows, executed={"O0": True, "O2": True})
        retained = self.documents["guest-windows.json"]["builds"]
        for opt in sorted(OPTIMIZATIONS):
            identity = capture["identities"][opt]
            require(windows["builds"][opt]["sha256"] == retained[opt]["sha256"] == identity["pe_sha256"],
                    f"follow-up PE differs from the retained RTP.2a PE: {opt}")
            require(darwin["builds"][opt]["native_sha256"] == identity["native_sha256"], f"follow-up native identity differs: {opt}")
            require(capture["outcome"]["windows"][opt] == windows["builds"][opt]["exit"], f"follow-up Windows outcome differs: {opt}")
            outcome = {key: darwin["builds"][opt][key] for key in ("compiler_exit", "published", "exit", "stdout", "stderr")}
            require(capture["outcome"]["darwin"][opt] == outcome, f"follow-up Darwin outcome differs: {opt}")
        failure = capture["historical_failure"]
        require(failure["receipt"] == "../guest-darwin.json", "follow-up names a different historical receipt")
        historical = self.documents["guest-darwin.json"]
        self.guest_receipt(historical, "guest-darwin.json", executed={"O0": True, "O2": False})
        diagnostic = parse(historical["builds"]["O2"]["compiler_stderr"].encode())
        observed = {"instruction_rva": diagnostic["context"]["instruction_rva"], "opcode": diagnostic["context"]["opcode"],
                    "bytes": diagnostic["context"]["bytes"], "code": diagnostic["code"]}
        require(observed == {key: failure[key] for key in observed}, "follow-up historical failure differs from the retained O2 rejection")
        return {"capture_commit": revision, "fix_commit": fix, "historical_o2": "rejected", "follow_up_o2": "executed"}

    def run(self, require_final):
        if require_final:
            missing = [name for name in FINAL_RECEIPTS if name not in self.documents]
            if missing:
                raise MissingEvidence("missing final receipts: " + ", ".join(missing))
        self.source_audit()
        if "hosted-evidence.json" in self.documents:
            ledger = self.documents["hosted-evidence.json"]
            require(ledger["audited_main"] == self.documents["source-audit.json"]["audit_commit"], "hosted ledger audited main differs")
            for name, identity in ledger["retained_files"].items():
                raw = (self.directory / name).read_bytes()
                matching_hash(raw, identity["sha256"], "hosted ledger: " + name)
                require(len(raw) == identity["bytes"], f"hosted ledger file size differs: {name}")
                if "vectors_sha256" in identity:
                    packed = self.documents[name]
                    require(identity["original_receipt_sha256"] == packed["original_receipt_sha256"]
                            and identity["source_sha"] == packed["receipt"]["source_sha"]
                            and identity["vectors_sha256"] == {opt: packed["builds"][opt]["original_vector_sha256"] for opt in ["O0", "O2"]},
                            f"hosted ledger original FP capture identity differs: {name}")
        for name, document in self.documents.items():
            if name.startswith("forge-") and name.endswith("-evidence.json"):
                self.forge_receipt(document, name)
            elif name in {"strcmp-linux.json", "strcmp-darwin.json"}:
                self.string_receipt(document, name)
            elif name in {"strcmp-windows.json", "strcmp-wine.json"}:
                self.windows_strings(document, name, wine=name == "strcmp-wine.json")
            elif name in {"guest-windows.json", "guest-darwin.json"}:
                self.guest_receipt(document, name)
            elif name.startswith("fp-") and name.endswith("-vectors.json"):
                self.fp_data[name] = self.packed_fp(document, name)
        if "fp-wine-vectors.json" in self.documents:
            require(self.documents["fp-wine-vectors.json"]["receipt"]["producer_windows_receipt_sha256"] == self.documents["fp-windows-vectors.json"]["original_receipt_sha256"], "Wine FP producer receipt differs")
        if "wine-evidence.json" in self.documents:
            wine = self.documents["wine-evidence.json"]
            require(wine["complete"] is True and not wine["failures"], "incomplete Wine aggregate receipt")
            require(wine["fp"] == self.documents["fp-wine-vectors.json"]["receipt"]
                    and wine["strcmp"] == self.documents["strcmp-wine.json"], "Wine aggregate differs from retained component receipts")
        if "fp-windows-comparison.json" in self.documents:
            self.fp_comparison(self.documents["fp-windows-comparison.json"])
        summary = {"audit_commit": self.audit_commit}
        if require_final:
            summary["capture_revisions"] = self.captures()
            self.follow_up = self.follow_up_capture()
            summary["follow_up"] = self.follow_up
        return summary

    def observations(self):
        """Return each Forge-dependent observation, with its later observations of the same subject."""
        audit = self.documents["source-audit.json"]
        groups = [(Observation("RTP.2a source audit", self.audit_commit, files=audit["files"]), ())]
        for name in ("forge-linux-evidence.json", "forge-darwin-evidence.json", "forge-darwin-sanitize-evidence.json"):
            document = self.documents[name]
            _, production = self.split_sources(document["source_sha256"])
            groups.append((Observation(f"RTP.2a checked runtime service ({name})", document["source_commit"], files=production), ()))
        historical = Observation("RTP.2a guest translation (O0 executed, O2 rejected)",
                                 self.documents["guest-darwin.json"]["source_head"], trees=FORGE_IMPLEMENTATION)
        later = ()
        if self.follow_up:
            later = (Observation("PR #48 follow-up guest translation (O0 and O2 executed)",
                                 self.follow_up["capture_commit"], trees=FORGE_IMPLEMENTATION),)
        groups.append((historical, later))
        return groups

    def applicability(self, target):
        target = self.history.commit(target)
        return {"target_revision": target, "scope": APPLICABILITY_SCOPE,
                "observations": [assess(self.history, observation, target, later) for observation, later in self.observations()],
                "not_assessed": "Host-library strcmp and FP observations on Linux, Darwin, Windows and Wine do not depend on Forge sources."}

    def self_check(self):
        original = self.documents["fp-linux-vectors.json"]
        original_bytes = json.dumps(original).encode()
        mutations = {
            "tampered-vector-hash": lambda value: value["builds"]["O0"].update(original_vector_sha256="0" * 64),
            "missing-O2-stage": lambda value: value["builds"].pop("O2"),
            "altered-axis-order": lambda value: value["axes"].update(nesting=["x", "y", "round", "seed", "variant"]),
            "boolean-outcome-index": lambda value: value["vectors"][value["builds"]["O0"]["vector"]][0].__setitem__(0, False),
        }
        observations = {}
        for name, mutate in mutations.items():
            changed = copy.deepcopy(original)
            mutate(changed)
            try:
                self.packed_fp(changed, name)
            except ValueError as error:
                observations[name] = {"rejected": True, "reason": str(error)}
            else:
                raise ValueError(f"validator negative control was accepted: {name}")
        require(json.dumps(self.documents["fp-linux-vectors.json"]).encode() == original_bytes, "self-check mutated retained input")
        return observations


HISTORICAL_SCOPE = ("Retained records are consistent and bound to the revisions they record. Production sources and "
                    "provenance authorities were read from those revisions, not from the working tree. Binaries are not "
                    "executed, and omitted or expired binary artifacts are not rehashed. Passing establishes nothing about "
                    "any other revision; run the applicability operation for that.")


def main(argv):
    if not argv or argv[0] not in ("historical", "applicability", "-h", "--help"):
        argv = ["historical", *argv]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    operations = parser.add_subparsers(dest="operation", required=True)
    historical = operations.add_parser("historical", help="verify retained observations against their recorded revisions")
    applicable = operations.add_parser("applicability", help="compare recorded sources with another revision")
    for command in (historical, applicable):
        command.add_argument("--root", type=Path, default=HERE.parents[2])
        command.add_argument("--directory", type=Path, default=HERE)
        command.add_argument("--history", type=Path, help="Git repository holding the recorded revisions (default: --root)")
    historical.add_argument("--require-final", action="store_true", help="require all final cross-platform receipts and the follow-up")
    historical.add_argument("--self-check", action="store_true", help="reject four deliberate invalid in-memory evidence variants")
    applicable.add_argument("--revision", default="HEAD", help="revision to assess (default: HEAD; uncommitted edits are not seen)")
    args = parser.parse_args(argv)

    validator = Validator(args.root, args.directory, History(args.history or args.root))
    summary = validator.run(require_final=args.operation == "applicability" or args.require_final)
    result = {"operation": "historical-integrity", "status": "passed", **summary,
              "json_documents": len(validator.documents), "jsonl_documents": len(validator.json_lines),
              "strcmp_corpus_cases": len(validator.expected), "fp_platforms": sorted(validator.fp_data),
              "fp_records_per_platform_per_optimization": 16000, "scope": HISTORICAL_SCOPE}
    if args.operation == "historical":
        if args.self_check:
            result["negative_controls"] = validator.self_check()
    else:
        result = {"operation": "applicability", "historical_integrity": "passed",
                  **validator.applicability(args.revision)}
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except MissingEvidence as error:
        print(f"RTP.2a evidence validation incomplete: {error}", file=sys.stderr)
        sys.exit(2)
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as error:
        print(f"RTP.2a evidence validation failed: {error}", file=sys.stderr)
        sys.exit(1)
