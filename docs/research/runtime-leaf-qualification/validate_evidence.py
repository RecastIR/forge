#!/usr/bin/env python3
"""Validate retained RTP.2a observations without downloading or executing binaries.

Run from any directory: python3 -B <this-file> --require-final --self-check
Use --directory for a disposable copy of the evidence and --root for its source
checkout. The self-check mutates in-memory copies only and must reject a changed
vector hash, missing optimization stage, altered axis, and boolean outcome ID.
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


class Validator:
    def __init__(self, root, directory):
        self.root, self.directory = root.resolve(), directory.resolve()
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
        self.inputs, self.expected, self.reference = self.strings.reference_inputs()
        self.raw_strcmp = b"".join(struct.pack("<i", next(
            (a - b for a, b in zip(left, right) if a != b or a == 0), 0))
            for left, right in self.inputs)
        provenance = parse((self.root / "docs/research/runtime-component-sourcing/provenance-leaf.json").read_bytes())
        self.musl_strcmp = next(row["sha256"] for row in provenance["incorporated_upstream_files"]
                                if row["source"] == "musl" and row["path"] == "src/string/strcmp.c")
        self.fp_authority = parse((self.root / "docs/research/runtime-provider-bootstrap/experiment-evidence.json").read_bytes())["provenance"]

    def file_hashes(self, mapping, base=None):
        base = self.root if base is None else base
        for name, expected in mapping.items():
            path = (base / name.replace("\\", "/")).resolve()
            require(path.is_relative_to(self.root), f"source identity outside checkout: {name}")
            matching_hash(path.read_bytes(), expected, name)

    def source_audit(self):
        audit = self.documents["source-audit.json"]
        for name, expected in audit["files"].items():
            blob = subprocess.run(["git", "show", f"{audit['audit_commit']}:{name}"],
                                  cwd=self.root, capture_output=True, check=True).stdout
            matching_hash(blob, expected, f"audited main:{name}")
            if name.startswith(("runtime/", "compiler/")) or name in {"CMakeLists.txt", "tests/CMakeLists.txt", "LICENSE"}:
                self.file_hashes({name: expected})

    def forge_receipt(self, document, label):
        require(document["status"] == "passed", f"incomplete Forge receipt: {label}")
        require(document["sanitizers"]["enabled"] is ("sanitize" in label), f"Forge instrumentation stage differs: {label}")
        if "darwin" in label:
            require(document["host"]["platform"].startswith("macOS") and document["host"]["machine"] == "arm64",
                    f"Forge Darwin receipt is not native ARM64: {label}")
        self.file_hashes(document["source_sha256"])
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
            constants = {name: int(number) for name, number in re.findall(r"#define (FORGE_RT_\w+) UINT32_C\((\d+)\)",
                                                                        (self.root / "runtime/include/forge/runtime.h").read_text())}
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
        self.file_hashes(document["harnesses"], self.fixtures)
        source = document["source"]
        self.file_hashes({source["provenance_record"]: source["provenance_sha256"]})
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
            self.file_hashes({name: value for name, value in document["source_hashes"].items() if name != "strcmp.c"}, self.fixtures)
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

    def guest_receipt(self, document, label):
        self.file_hashes({"strcmp_guest.c": document["fixture_sha256"], "guest_probe.py": document["producer_sha256"]}, self.fixtures)
        require(document["status"] == "completed", f"incomplete independent EXE observation: {label}")
        complete(document["builds"], label)
        windows = label == "guest-windows.json"
        require(document["platform"].startswith("Windows" if windows else "macOS") and document["machine"] == ("AMD64" if windows else "arm64"),
                f"independent guest fixture host differs: {label}")
        if windows:
            require(document["musl_sha256"] == self.musl_strcmp, f"guest musl source differs: {label}")
        else:
            require(document["windows_producer_head"] == self.documents["guest-windows.json"]["source_head"], "independent guest Windows producer differs")
        for opt, build in document["builds"].items():
            if windows:
                require(build["stage"] == "actual-Windows-independent-EXE-execution" and build["exit"] == build["expected_exit"] == 42,
                        f"Windows independent body differs: {label}")
            else:
                previous = self.documents["guest-windows.json"]["builds"][opt]
                require(build["pe_sha256"] == previous["sha256"] and build["windows_exit"] == previous["exit"] == 42,
                        f"translated body differs from Windows fixture identity: {label}")
                if build["stage"] == "translated-Darwin-execution":
                    require(build["compiler_exit"] == 0 and build["published"] and build["matches_windows"] and build["exit"] == 42
                            and not build["stdout"] and not build["stderr"], f"translated body execution differs: {label}")
                else:
                    require(build["stage"] == "Forge-rejected-or-build-blocked" and build["compiler_exit"] != 0 and not build["published"],
                            f"unqualified or incorrectly published guest stage: {label}")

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
        self.file_hashes(receipt["fixture_sha256"], self.fixtures)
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

    def run(self, require_final):
        if require_final:
            require(all(name in self.documents for name in FINAL_RECEIPTS), "missing final receipts: " + ", ".join(name for name in FINAL_RECEIPTS if name not in self.documents))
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parents[2])
    parser.add_argument("--directory", type=Path, default=HERE)
    parser.add_argument("--require-final", action="store_true", help="require all final cross-platform receipts")
    parser.add_argument("--self-check", action="store_true", help="reject four deliberate invalid in-memory evidence variants")
    args = parser.parse_args()
    validator = Validator(args.root, args.directory)
    validator.run(args.require_final)
    result = {"status": "passed", "json_documents": len(validator.documents), "jsonl_documents": len(validator.json_lines),
              "audit_commit": validator.documents["source-audit.json"]["audit_commit"], "strcmp_corpus_cases": len(validator.expected),
              "fp_platforms": sorted(validator.fp_data), "fp_records_per_platform_per_optimization": 16000,
              "scope": "Retained record consistency and source identities; binaries are not executed and omitted binary artifacts are not rehashed"}
    if args.self_check:
        result["negative_controls"] = validator.self_check()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as error:
        print(f"RTP.2a evidence validation failed: {error}", file=sys.stderr)
        sys.exit(1)
