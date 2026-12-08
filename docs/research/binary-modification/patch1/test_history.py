#!/usr/bin/env python3
"""Hermetic validator controls; synthetic records are never execution evidence."""

import contextlib
import base64
import copy
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import verify_history as verifier

GIT_ENV = {
    **os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Forge test", "GIT_AUTHOR_EMAIL": "forge@example.invalid",
    "GIT_COMMITTER_NAME": "Forge test", "GIT_COMMITTER_EMAIL": "forge@example.invalid",
}


def specimen():
    """Independently assemble the reviewed 2 KiB fixture; never run Go here."""
    raw = bytearray(2048)
    def put(offset, value, width=4):
        raw[offset:offset + width] = value.to_bytes(width, "little")
    raw[:2], raw[128:132] = b"MZ", b"PE\0\0"
    put(60, 128)
    for at, value in ((132, 0x8664), (134, 3), (148, 240), (150, 0x23),
                      (152, 0x20b), (192, 6), (200, 6), (220, 3)):
        put(at, value, 2)
    for at, value in ((156, 512), (160, 1024), (168, 0x1000), (172, 0x1000),
                      (184, 4096), (188, 512), (208, 0x4000), (212, 512),
                      (260, 16), (288, 0x2000), (292, 12)):
        put(at, value)
    for at, value in ((176, 0x140000000), (224, 0x100000), (232, 0x1000),
                      (240, 0x100000), (248, 0x1000)):
        put(at, value, 8)
    for index, (name, rva, offset, virtual, flags) in enumerate((
        (b".text", 0x1000, 0x200, 0x200, 0x60000020),
        (b".pdata", 0x2000, 0x400, 0x200, 0x40000040),
        (b".data", 0x3000, 0x600, 0x300, 0xc0000040),
    )):
        at = 392 + 40 * index
        raw[at:at + len(name)] = name
        for relative, value in ((8, virtual), (12, rva), (16, 512), (20, offset), (36, flags)):
            put(at + relative, value)
    raw[512:518] = b"\xb8\x28\0\0\0\xc3"
    put(1024, 4096)
    put(1028, 4102)
    put(1032, 0x2020)
    raw[1056], raw[1536:1539] = 1, b"\1\2\3"
    return bytes(raw)


def result_view(domain="file"):
    original = specimen()
    derived = original[:513] + b"\x2a" + original[514:]
    original_id, derived_id = verifier.image_identity(original), verifier.image_identity(derived)
    locator = {"domain": domain, "file_offset": 512} if domain == "file" else {"domain": domain, "rva": 4096}
    operation = {"inventory_index": 0, "kind": "instruction", "input": original_id,
                 "output": derived_id, "locator": locator, "region": ".text", "file_offset": 512,
                 "rva": 4096, "expected": "uCgAAAA=", "replacement": "uCoAAAA=",
                 "prerequisite_inventory_indices": []}
    operation["id"] = verifier.operation_identity(operation)
    selection = [{"optional": False, "selected": True}]
    plan = {"original": original_id, "limits": verifier.DEFAULT_LIMITS.copy(),
            "selection": selection, "operations": [operation]}
    plan["id"] = verifier.plan_identity(plan)
    stage = {"order": 0, "inventory_index": 0, "operation_id": operation["id"],
             "input": original_id, "output": derived_id, "locator": locator, "region": ".text",
             "file_offset": 512, "rva": 4096, "expected_hex": "b828000000",
             "observed_hex": "b828000000", "replacement_hex": "b82a000000",
             "changed_byte_extents": [{"file_offset": 513, "length": 1}], "validation": "synthetic-stage-valid"}
    stage["id"] = verifier.stage_identity(stage)
    receipt = {"contract": verifier.TRANSFORMATION_CONTRACT, "profile": verifier.MODEL_PROFILE,
               "guest": verifier.MODEL_GUEST, "original": original_id, "plan_id": plan["id"],
               "selection": selection, "stages": [stage], "final": derived_id,
               "outcome": "model-transformation-complete"}
    receipt["id"] = verifier.receipt_identity(receipt)
    provenance = {"contract": verifier.TRANSFORMATION_CONTRACT, "original": original_id,
                  "derived": derived_id, "plan_id": plan["id"], "receipt_id": receipt["id"]}
    return {"original_bytes": base64.b64encode(original).decode(), "derived_bytes": base64.b64encode(derived).decode(),
            "derived_identity": derived_id, "plan": plan, "receipt": receipt, "provenance": provenance}


def correction_fixtures():
    """Synthetic validator controls, built from the independently pinned bytes.

    These metadata constructors are not Go executions or historical evidence.
    Mutation tests below change reviewed, rehashed captures of these controls.
    """
    first, second = result_view(), result_view("rva")
    contracts = [verifier.qualification_contract(first["provenance"]["original"], view["provenance"])
                 for view in (first, second)]
    original_contract = verifier.qualification_contract(first["provenance"]["original"])
    observations = [verifier.modeled_observation(first["original_bytes"], view) for view in (first, second)]
    original_observation = verifier.modeled_observation(first["original_bytes"])
    rows = []
    def add(name, classification, boundary="qualification", required=None, observed=None,
            actual=None, alternate=None, attempted=None, legacy=None):
        rows.append({"case": name, "expected_assessment": classification, "actual_assessment": classification,
                     "meets_expectation": True, "boundary": boundary, "required_contract": required,
                     "observation": observed, "actual_result": actual, "alternate_result": alternate,
                     "attempted_result": attempted, "legacy_reproduction": legacy})
    accepted, rejected = "accepted-model-observations", "rejected-qualification-applicability"
    add("F1.original-independent", accepted, required=original_contract, observed=original_observation)
    for name, selected, expected in (("F1.plan-a-own-contract", 0, 0), ("F1.plan-b-own-contract", 1, 1),
                                     ("F1.plan-a-under-b", 0, 1), ("F1.plan-b-under-a", 1, 0)):
        add(name, accepted if selected == expected else rejected, required=contracts[expected],
            observed=observations[selected], actual=(first, second)[selected], alternate=(second, first)[selected])
    add("F1.reconstructed-result", accepted, required=contracts[0], observed=observations[0], actual=first, alternate=first)
    coordinated = copy.deepcopy(observations[1])
    coordinated["binding"] = verifier.qualification_binding(contracts[0])
    add("F1.coordinated-observation-identifiers", rejected, required=contracts[0], observed=coordinated, actual=second, alternate=first)
    missing = copy.deepcopy(observations[0])
    missing["actual_authority"] = None
    add("F1.expected-cannot-supply-actual-provenance", "rejected-observation-provenance", required=contracts[0], observed=missing, alternate=first)
    relabeled = copy.deepcopy(original_observation)
    relabeled["binding"], relabeled["final"] = verifier.qualification_binding(contracts[0]), observations[0]["final"]
    add("F1.original-relabeled-modified", rejected, required=contracts[0], observed=relabeled, alternate=first)
    carrying = copy.deepcopy(original_observation)
    carrying["binding"]["transformation"] = first["provenance"]
    add("F1.original-carrying-modified-provenance", rejected, required=original_contract, observed=carrying, alternate=first)
    attempts = []
    view = copy.deepcopy(first)
    view["receipt"] = None
    attempts.append(("missing-receipt", "missing-transformation-receipt", view))
    view = copy.deepcopy(first)
    view["receipt"].update(id="", outcome="failed", final=verifier.empty_image_identity())
    view["derived_bytes"], view["derived_identity"] = None, verifier.empty_image_identity()
    attempts.append(("failed-receipt", "unsuccessful-transformation-receipt", view))
    view = copy.deepcopy(first)
    view["receipt"]["id"] = "0" * 64
    attempts.append(("incorrect-receipt-identity", "incorrect-receipt-identity", view))
    view = copy.deepcopy(first)
    view["receipt"] = second["receipt"]
    attempts.append(("unrelated-successful-receipt", "receipt-plan-mismatch", view))
    view = copy.deepcopy(first)
    raw = bytearray(specimen())
    raw[1536] += 1
    view["original_bytes"] = base64.b64encode(raw).decode()
    attempts.append(("wrong-original-input", "receipt-original-mismatch", view))
    view = copy.deepcopy(first)
    raw = bytearray(base64.b64decode(view["derived_bytes"]))
    raw[513] = 43
    view["derived_bytes"] = base64.b64encode(raw).decode()
    attempts.append(("wrong-derived-bytes", "derived-image-mismatch", view))
    view = copy.deepcopy(first)
    view["receipt"]["contract"] = "PATCH.1/unrelated-contract"
    attempts.append(("contradictory-contract-version", "contradictory-transformation-contract", view))
    view = copy.deepcopy(second)
    view["provenance"] = first["provenance"]
    attempts.append(("rewritten-result-identifiers", "contradictory-result-provenance", view))
    for name, classification, view in attempts:
        add("F1." + name, classification, boundary="transformation-result", required=contracts[0], alternate=first, attempted=view)
    add("F1.modified-without-result", "missing-transformation-provenance", boundary="modified-observer", required=contracts[0])
    legacy_contract = {
        "version": "PATCH.1/qualification-model-v1", "scope": "research-only-single-MOV-state-model",
        "role": "modified-behavior", "input": first["provenance"]["derived"], "plan_id": first["plan"]["id"],
        "observer": "PATCH.1/state-observer-model-v1", "comparison": "exact-typed-model-state-v1",
        "initial": verifier.initial_state(), "expected": verifier.expected_state("modified-behavior"),
        "required_observations": verifier.OBSERVATIONS,
    }
    legacy_contract["configuration_id"] = verifier.canonical_identity("qualification-configuration", b"".join(verifier.text(value) for value in (
        legacy_contract["version"], legacy_contract["scope"], legacy_contract["role"], legacy_contract["input"]["id"],
        legacy_contract["plan_id"], legacy_contract["observer"], legacy_contract["comparison"],
    )))
    legacy_contract["id"] = verifier.canonical_identity("qualification-contract", verifier.text(legacy_contract["configuration_id"]) +
        verifier.encoded_state(legacy_contract["initial"]) + verifier.encoded_state(legacy_contract["expected"]) +
        verifier.number(len(verifier.OBSERVATIONS)) + b"".join(verifier.text(name) for name in verifier.OBSERVATIONS))
    legacy_observation = {
        "binding": {"contract_id": legacy_contract["id"], "contract_version": legacy_contract["version"],
                    **{key: legacy_contract[key] for key in ("configuration_id", "input", "plan_id", "role", "scope", "observer", "comparison")}},
        "initial": legacy_contract["initial"], "final": legacy_contract["expected"], "observed": verifier.OBSERVATIONS,
    }
    legacy = {"source_revision": verifier.REPRODUCTION_SOURCE, "required_contract": legacy_contract,
              "observed_under_a_from_b": legacy_observation, "actual_plan_id": second["plan"]["id"],
              "actual_receipt_id": second["receipt"]["id"], "assessment": accepted}
    add("F1.historical-v1-observer-acceptance", "reproduced-v1-provenance-acceptance", boundary="legacy-v1-observer",
        required=contracts[0], actual=second, alternate=first, legacy=legacy)
    reproduced_f1 = {**legacy, "schema": "PATCH.1a/historical-f1-reproduction-v1", "original_bytes": first["original_bytes"],
                     "derived_bytes": first["derived_bytes"], "plan_a": first["plan"], "plan_b": second["plan"],
                     "receipt_a": first["receipt"], "receipt_b": second["receipt"]}
    qualification = []
    def qualify(name, classification, contract, observation):
        qualification.append({"case": name, "expected_assessment": classification, "actual_assessment": classification,
                              "meets_expectation": True, "contract": contract, "observation": observation})
    qualify("E6-original-behavior", accepted, original_contract, original_observation)
    qualify("E6-correct-modified-behavior", accepted, contracts[0], observations[0])
    corrupt = copy.deepcopy(observations[0])
    corrupt["final"][verifier.GPR_FIELD][3] ^= 1
    qualify("E6-intended-fix-preserved-RBX-corruption", "mismatch-preserved-register", contracts[0], corrupt)
    corrupt = copy.deepcopy(observations[0])
    corrupt["final"][verifier.GPR_FIELD][0] = 43
    qualify("E6-incorrect-modified-result", "mismatch-intended-result", contracts[0], corrupt)
    corrupt = copy.deepcopy(observations[0])
    corrupt["observed"].remove("flags")
    qualify("E6-missing-required-flags", "incomplete-required-observation", contracts[0], corrupt)
    corrupt = copy.deepcopy(original_observation)
    corrupt["binding"]["role"] = "modified-behavior"
    qualify("E6-original-evidence-relabeled-modified", rejected, contracts[0], corrupt)
    corrupt = copy.deepcopy(observations[0])
    corrupt["final"][verifier.GPR_FIELD][0] |= 0xfedcba9800000000
    qualify("E6-correct-EAX-uncleared-RAX", "mismatch-intended-result", contracts[0], corrupt)
    corrupt = copy.deepcopy(observations[0])
    corrupt["final"]["pc"] += 1
    qualify("E6-correct-result-wrong-continuation", "mismatch-control-or-completion", contracts[0], corrupt)
    bounded = list(verifier.bounded_work_expectations(specimen()).values())
    legacy_work = next(row for row in bounded if row["legacy_reproduction"])["processing"]
    reproduced_f2 = {
        "schema": "PATCH.1a/reproduction-f2-v1", "source_revision": verifier.REPRODUCTION_SOURCE,
        "case": "F2.legacy-v1-oversized-rejection", "applicable_limits": verifier.DEFAULT_LIMITS,
        "observed_input_bytes": 1048577, "failure": "resource-limit-image", "content_hash_extents": [0, 1048577],
        "content_hash_operations": 2, "content_hash_bytes": 1048577, "original_after": legacy_work["original_after"],
        "candidate_observation": verifier.identity(b""), "successful_receipt": False, "derived_published": False,
        "weakness_reproduced": True, "scope": "Synthetic verifier control; never executed.",
    }
    return {"qualification_cases": qualification, "provenance_cases": rows, "bounded_work_cases": bounded}, {"f1": reproduced_f1, "f2": reproduced_f2}


class HistoricalCaptureTests(unittest.TestCase):
    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], env=GIT_ENV,
                              capture_output=True, check=True).stdout.decode().strip()

    def write(self, path, raw):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)

    def commit(self, message):
        self.git("add", "-A")
        self.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("-c", "init.defaultBranch=main", "init", "-q")
        self.write("README.md", b"temporary independent history\n")
        self.baseline = self.commit("baseline")
        self.baseline_patch = patch.object(verifier, "BASELINE", self.baseline)
        self.baseline_patch.start()
        self.addCleanup(self.baseline_patch.stop)
        self.source_files = {verifier.PREFIX + "/" + name for name in verifier.REQUIRED_SOURCES} | verifier.SHARED_SOURCES
        for path in self.source_files:
            self.write(path, ("synthetic source contract: " + path + "\n").encode())
        self.write(verifier.PREFIX + "/test_history.py",
                   b"class HistoricalCaptureTests:\n    def test_synthetic(self):\n        pass\n")
        self.write(verifier.PREFIX + "/model_test.go",
                   b"package main\nfunc TestCoreE1ThroughE5(t *testing.T) {}\nfunc TestIndependentCompleteIdentityVectors(t *testing.T) {}\n")
        self.write(verifier.PREFIX + "/qualification_test.go",
                   b"package main\nfunc TestQualificationFiniteInventory(t *testing.T) {}\n")
        inventory = {"schema": "PATCH.1/case-inventory-v1",
                     "core_cases": {"E1.fixture": "success", "E2.fixture": "success"},
                     "qualification_cases": {"E6.fixture": "rejection"}}
        self.write(verifier.PREFIX + "/inventory-v1.json", json.dumps(inventory).encode())
        self.producer = self.commit("synthetic producer; never executed")
        self.evidence = verifier.PREFIX + "/evidence/test-capture"
        self.lanes = [{"id": name, "status": "not-executed", "reason": "synthetic validator control"}
                      for name in sorted(verifier.LANES)]
        self.report = {
            "schema": "PATCH.1/observations-v1", "baseline": self.baseline,
            "contract": "PATCH.1/model-v1", "identity_version": "PATCH.1/identity-v1",
            "qualification_contract": "PATCH.1/qualification-model-v1",
            "profile": "synthetic-pe32plus-amd64-mov32-v1", "guest": "windows-amd64-pe32plus",
            "core_cases": [{"case": name, "passed": True, "expected": "success", "actual": "success"}
                           for name in ("E1.fixture", "E2.fixture")],
            "qualification_cases": [{"case": "E6.fixture", "meets_expectation": True,
                                     "expected_assessment": "rejection", "actual_assessment": "rejection"}],
            "unexecuted_lanes": self.lanes, "limitations": ["synthetic validator input"],
            "all_model_expectations_met": True,
        }
        self.events = []
        for name in ("TestCoreE1ThroughE5", "TestCoreE1ThroughE5/E1.fixture", "TestCoreE1ThroughE5/E2.fixture",
                     "TestIndependentCompleteIdentityVectors",
                     "TestQualificationFiniteInventory", "TestQualificationFiniteInventory/E6.fixture"):
            self.events.extend([{"Action": "run", "Test": name}, {"Action": "pass", "Test": name}])
        self.events.append({"Action": "pass"})
        commands = {
            "go-test": ["/tools/go", "test", "-count=1", "-json", "."],
            "go-vet": ["/tools/go", "vet", "."],
            "go-build": ["/tools/go", "build", "-o", "/private/model", "."],
            "gofmt": ["/tools/gofmt", "-l", *sorted(Path(path).name for path in self.source_files if path.endswith(".go"))],
            "model": ["/private/model"],
            "history-tests": ["python3", "-B", "test_history.py"],
        }
        self.artifacts = {"report.json": json.dumps(self.report).encode(),
                          "go-test.jsonl": self.event_bytes()}
        self.commands = []
        for name, argv in commands.items():
            stdout = "report.json" if name == "model" else "go-test.jsonl" if name == "go-test" else name + ".stdout"
            stderr = name + ".stderr"
            self.artifacts.setdefault(stdout, b"")
            self.artifacts[stderr] = b""
            self.commands.append({"id": name, "argv": argv, "cwd": "/producer/" + verifier.PREFIX,
                                  "exit_code": 0, "stdout": stdout, "stderr": stderr})
        self.artifacts["history-tests.stderr"] = b"Ran 1 test in 0.001s\n\nOK\n"
        self.record = {
            "schema": "PATCH.1/evidence-v1", "baseline": self.baseline, "producer": self.producer,
            "producer_files": {path: verifier.identity((self.root / path).read_bytes()) for path in self.source_files},
            "artifacts": {}, "commands": self.commands, "lanes": self.lanes,
            "host": {"kind": "synthetic-not-executed"}, "limitations": ["validator mechanism test only"],
        }
        self.capture = self.publish("capture")

    def event_bytes(self):
        return b"\n".join(json.dumps(event).encode() for event in self.events) + b"\n"

    def publish(self, message):
        self.record["artifacts"] = {name: verifier.identity(raw) for name, raw in self.artifacts.items()}
        for name, raw in self.artifacts.items():
            self.write(self.evidence + "/" + name, raw)
        self.write(self.evidence + "/validation.json", json.dumps(self.record).encode())
        return self.commit(message)

    def verify(self, **overrides):
        values = {"history_root": self.root, "producer": self.producer, "capture": self.capture,
                  "evidence": self.evidence, "applicability": None}
        values.update(overrides)
        return verifier.verify(**values)

    def install_correction_capture(self):
        """Add a second synthetic version while retaining its predecessor."""
        parts, _ = correction_fixtures()
        old_inventory = json.loads((self.root / verifier.PREFIX / "inventory-v1.json").read_bytes())
        old_inventory["qualification_cases"] = {row["case"]: row["expected_assessment"] for row in parts["qualification_cases"]}
        self.write(verifier.PREFIX + "/inventory-v1.json", json.dumps(old_inventory).encode())
        self.write(verifier.PREFIX + "/identity.go",
                   b"package main\nfunc contentIdentity(value []byte) ContentIdentity {\n\treturn ContentIdentity{}\n}\n")
        self.review = self.commit("synthetic reviewed predecessor; never executed")
        selected_review = patch.object(verifier, "REPRODUCTION_SOURCE", self.review)
        selected_review.start()
        self.addCleanup(selected_review.stop)
        selected_main = patch.object(verifier, "RECONCILED_MAIN", self.baseline)
        selected_main.start()
        self.addCleanup(selected_main.stop)
        parts, reproductions = correction_fixtures()
        archived_sources = {path: (self.root / path).read_bytes() for path in self.source_files if path.endswith(".go")}
        for name in ("f1", "f2"):
            prefix = "repro-" + name + "/"
            source_records = {}
            for path, original in archived_sources.items():
                retained = original
                instrumented = name == "f2" and path.endswith("/identity.go")
                if instrumented:
                    retained = original.replace(b"func contentIdentity(value []byte) ContentIdentity {\n",
                        b"func contentIdentity(value []byte) ContentIdentity {\n\tlegacyContentHashExtents = append(legacyContentHashExtents, uint64(len(value)))\n")
                self.artifacts[prefix + "source/" + Path(path).name] = retained
                object_id = self.git("rev-parse", self.review + ":" + path)
                source_records[path] = ({**verifier.identity(original), "git_blob": object_id} if name == "f1" else {
                    "path": path, "git_blob": object_id, "original_sha256": verifier.sha256(original), "original_length": len(original),
                    "retained_sha256": verifier.sha256(retained), "retained_length": len(retained), "instrumented": instrumented,
                })
            test = "TestHistoricalF1ObserverMismatch" if name == "f1" else "TestHistoricalF2OversizedRejectionHashesInput"
            test_path = "source/reproduction_f1_test.go" if name == "f1" else "source/historical_f2_test.go"
            authored = ("package main\nfunc " + test + "(t *testing.T) {\n}\n").encode()
            self.artifacts[prefix + test_path] = authored
            directory = "/synthetic/reproduction-" + name + "/source"
            command = {"argv": ["/tools/go", "test", "-count=1", "-run", "^" + test + "$", "-json", "."],
                       "cwd": directory, "exit_code": 0, "stdout": "go-test.jsonl", "stderr": "go-test.stderr",
                       "environment": {"GO111MODULE": "off", "GOTOOLCHAIN": "local", "GOPROXY": "off", "GOSUMDB": "off"}}
            if name == "f1":
                manifest = {"source_revision": self.review, "producer_files": source_records}
                command.update(test_source=verifier.identity(authored), report="reproduction.json",
                               tool={"path": "/tools/go", "version": "synthetic compiler identity; not executed", "sha256": "1" * 64})
                command["environment"]["F1_REPRO_REPORT"] = str(Path(directory).parent / "reproduction.json")
            else:
                manifest = {"schema": "PATCH.1a/reproduction-source-identities-v1", "source_revision": self.review,
                            "files": list(source_records.values()), "instrumentation": {
                                "file": "identity.go", "exact_original": "func contentIdentity(value []byte) ContentIdentity {\n",
                                "exact_replacement": "func contentIdentity(value []byte) ContentIdentity {\n\tlegacyContentHashExtents = append(legacyContentHashExtents, uint64(len(value)))\n",
                                "effect": "Synthetic entry-only length hook control.",
                            }}
                command.update(schema="PATCH.1a/reproduction-command-v1", source_revision=self.review,
                               go_version="synthetic compiler identity; not executed", authored_test={"path": test_path, **verifier.identity(authored)})
                command["argv"] = ["/tools/go", "test", "-count=1", "-json", "-run", "^" + test + "$", "."]
            self.artifacts[prefix + "command.json"] = json.dumps(command).encode()
            self.artifacts[prefix + "producer-source-identities.json"] = json.dumps(manifest).encode()
            self.artifacts[prefix + "reproduction.json"] = json.dumps(reproductions[name]).encode()
            self.artifacts[prefix + "go-test.jsonl"] = b"\n".join(json.dumps(event).encode() for event in (
                {"Action": "run", "Test": test}, {"Action": "pass", "Test": test}, {"Action": "pass"},
            )) + b"\n"
            self.artifacts[prefix + "go-test.stderr"] = b""
        inventory = {**old_inventory, "schema": "PATCH.1a/case-inventory-v2"}
        for key in ("provenance_cases", "bounded_work_cases"):
            field = "expected_assessment" if key == "provenance_cases" else "expected"
            inventory[key] = {row["case"]: row[field] for row in parts[key]}
        self.write(verifier.INVENTORY_V2, json.dumps(inventory).encode())
        self.source_files.add(verifier.INVENTORY_V2)
        for filename, parent in (("provenance_test.go", "TestProvenanceFiniteInventory"),
                                 ("bounded_work_test.go", "TestBoundedWorkFiniteInventory")):
            self.write(verifier.PREFIX + "/" + filename, ("package main\nfunc " + parent + "(t *testing.T) {}\n").encode())
            self.source_files.add(verifier.PREFIX + "/" + filename)
        self.producer = self.commit("synthetic v2 producer; never executed")
        self.record.update(schema="PATCH.1a/evidence-v2", producer=self.producer,
                           correction_review=self.review, reconciled_main=self.baseline,
                           producer_files={path: verifier.identity((self.root / path).read_bytes()) for path in self.source_files},
                           reproductions={name: {"source_revision": self.review, "directory": "repro-" + name} for name in ("f1", "f2")})
        self.report.update(parts)
        for row in self.report["core_cases"]:
            row["original_observation_scope"] = "independent-known-bounded-harness-fixture"
        self.report.update(schema="PATCH.1a/observations-v2", qualification_contract="PATCH.1a/qualification-model-v2",
                           processing_contract=verifier.PROCESSING_VERSION,
                           correction_review=self.review, reconciled_main=self.baseline)
        self.events = []
        parents = [("core_cases", "TestCoreE1ThroughE5"), ("qualification_cases", "TestQualificationFiniteInventory"),
                   ("provenance_cases", "TestProvenanceFiniteInventory"), ("bounded_work_cases", "TestBoundedWorkFiniteInventory")]
        names = ["TestIndependentCompleteIdentityVectors"]
        for key, parent in parents:
            names += [parent] + [parent + "/" + row["case"] for row in self.report[key]]
        for name in names:
            self.events += [{"Action": "run", "Test": name}, {"Action": "pass", "Test": name}]
        self.events.append({"Action": "pass"})
        self.artifacts["go-test.jsonl"] = self.event_bytes()
        formatter = next(row for row in self.commands if row["id"] == "gofmt")
        formatter["argv"] = ["/tools/gofmt", "-l", *sorted(Path(path).name for path in self.source_files if path.endswith(".go"))]
        self.artifacts["report.json"] = json.dumps(self.report).encode()
        self.capture = self.publish("synthetic corrected capture; not execution evidence")

    def republish_report(self, message):
        self.artifacts["report.json"] = json.dumps(self.report).encode()
        self.capture = self.publish(message)

    def test_valid_history_and_current_source_are_separate(self):
        result = self.verify(applicability=self.producer)
        self.assertEqual((result["status"], result["applicability"]["status"]), ("valid", "unchanged"))
        self.assertEqual(result["outcomes"], {"recorded_go_tests": 6, "recorded_model_cases": 3})
        self.write(verifier.PREFIX + "/fixture.go", b"changed current source\n")
        self.assertEqual(self.verify(applicability=self.producer)["status"], "valid")
        changed = self.commit("later source")
        result = self.verify(applicability=changed)
        self.assertEqual((result["status"], result["applicability"]["status"]), ("valid", "changed"))
        self.assertEqual(self.verify(applicability="0" * 40)["applicability"]["status"], "unknown")
        self.assertEqual(self.verify()["applicability"]["status"], "unknown")

    def test_capture_bytes_cannot_be_rehashed_locally(self):
        self.artifacts["report.json"] += b"\n"
        self.record["artifacts"]["report.json"] = verifier.identity(self.artifacts["report.json"])
        self.write(self.evidence + "/report.json", self.artifacts["report.json"])
        self.write(self.evidence + "/validation.json", json.dumps(self.record).encode())
        with self.assertRaisesRegex(ValueError, "capture bytes differ"):
            self.verify()

    def test_missing_disk_record_is_incomplete(self):
        (self.root / self.evidence / "report.json").unlink()
        with self.assertRaises(verifier.MissingEvidence):
            self.verify()

    def test_required_missing_git_blob_is_incomplete(self):
        blob = self.git("rev-parse", self.producer + ":" + verifier.PREFIX + "/fixture.go")
        (self.root / ".git/objects" / blob[:2] / blob[2:]).unlink()
        with self.assertRaises(verifier.MissingEvidence):
            self.verify()

    def test_missing_optional_current_blob_stays_unknown(self):
        self.write(verifier.PREFIX + "/fixture.go", b"unique changed applicability source\n")
        changed = self.commit("changed current source")
        blob = self.git("rev-parse", changed + ":" + verifier.PREFIX + "/fixture.go")
        (self.root / ".git/objects" / blob[:2] / blob[2:]).unlink()
        result = self.verify(applicability=changed)
        self.assertEqual((result["status"], result["applicability"]["status"]), ("valid", "unknown"))

    def test_receipt_cannot_select_alternate_identical_source_producer(self):
        self.git("-c", "commit.gpgsign=false", "commit", "--allow-empty", "-q", "-m", "same source different producer")
        alternate = self.git("rev-parse", "HEAD")
        self.record["producer"] = alternate
        self.capture = self.publish("incorrect producer claim")
        with self.assertRaisesRegex(ValueError, "independently selected authority"):
            self.verify()

    def test_source_digest_and_inventory_come_from_selected_producer(self):
        source = verifier.PREFIX + "/fixture.go"
        self.record["producer_files"][source] = verifier.identity(b"different source")
        self.capture = self.publish("contradictory source identity")
        with self.assertRaisesRegex(ValueError, "producer identity mismatch"):
            self.verify()
        del self.record["producer_files"][source]
        self.capture = self.publish("missing source record")
        with self.assertRaises(verifier.MissingEvidence):
            self.verify()

    def test_inventory_derives_additional_producer_python_source(self):
        self.write(verifier.PREFIX + "/extra.py", b"additional producer input\n")
        self.producer = self.commit("extend producer source scope")
        self.record["producer"] = self.producer
        self.capture = self.publish("capture omitting extra source")
        with self.assertRaisesRegex(verifier.MissingEvidence, "producer sources"):
            self.verify()

    def test_skipped_and_incomplete_tests_cannot_become_success(self):
        self.events[1]["Action"] = "skip"
        self.artifacts["go-test.jsonl"] = self.event_bytes()
        self.capture = self.publish("skipped test")
        with self.assertRaisesRegex(ValueError, "skipped recorded Go test"):
            self.verify()
        self.events[1]["Action"] = "pass"
        self.events.pop()
        self.artifacts["go-test.jsonl"] = self.event_bytes()
        self.capture = self.publish("missing package completion")
        with self.assertRaisesRegex(ValueError, "incomplete test execution"):
            self.verify()

    def test_report_inventory_must_match_executed_cases(self):
        self.report["core_cases"][0]["case"] = "E1.unexecuted"
        self.artifacts["report.json"] = json.dumps(self.report).encode()
        self.capture = self.publish("unexecuted report case")
        with self.assertRaisesRegex(ValueError, "independently selected case inventory"):
            self.verify()

    def test_coordinated_case_and_transcript_deletion_rejects(self):
        self.report["core_cases"] = self.report["core_cases"][:1]
        self.events = [event for event in self.events if event.get("Test") != "TestCoreE1ThroughE5/E2.fixture"]
        self.artifacts["report.json"] = json.dumps(self.report).encode()
        self.artifacts["go-test.jsonl"] = self.event_bytes()
        self.capture = self.publish("coordinated incomplete inventory")
        with self.assertRaisesRegex(ValueError, "independently selected case inventory"):
            self.verify()

    def test_current_catalog_is_not_historical_authority(self):
        self.write(verifier.PREFIX + "/inventory-v1.json", b"{}")
        self.assertEqual(self.verify()["status"], "valid")

    def test_missing_entire_focused_test_rejects(self):
        self.events = [event for event in self.events if event.get("Test") != "TestIndependentCompleteIdentityVectors"]
        self.artifacts["go-test.jsonl"] = self.event_bytes()
        self.capture = self.publish("omitted whole focused test")
        with self.assertRaisesRegex(ValueError, "incomplete test execution"):
            self.verify()

    def test_history_and_format_command_labels_are_not_success_evidence(self):
        self.artifacts["history-tests.stderr"] = b""
        self.capture = self.publish("empty successful history test label")
        with self.assertRaisesRegex(ValueError, "complete successful unittest"):
            self.verify()
        self.artifacts["history-tests.stderr"] = b"Ran 1 test in 0.001s\n\nOK\n"
        command = next(row for row in self.record["commands"] if row["id"] == "gofmt")
        command["argv"] = ["/tools/gofmt", "-h"]
        self.capture = self.publish("wrong formatter selection")
        with self.assertRaisesRegex(ValueError, "every producer Go source"):
            self.verify()
        command["argv"] = ["/tools/gofmt", "-l", *sorted(Path(path).name for path in self.source_files if path.endswith(".go"))]
        command["argv"][2] = "../elsewhere/" + command["argv"][2]
        self.capture = self.publish("wrong formatter source directory")
        with self.assertRaisesRegex(ValueError, "outside the producer package"):
            self.verify()

    def test_command_failure_and_selected_subset_are_rejected(self):
        command = next(row for row in self.record["commands"] if row["id"] == "go-test")
        command["exit_code"] = 1
        self.capture = self.publish("failed command")
        with self.assertRaisesRegex(ValueError, "did not complete successfully"):
            self.verify()
        command["exit_code"] = 0
        command["argv"].insert(-1, "-run=OnlyOne")
        self.capture = self.publish("test subset")
        with self.assertRaisesRegex(ValueError, "command selection mismatch"):
            self.verify()

    def test_native_lane_cannot_be_promoted(self):
        self.report["unexecuted_lanes"] = copy.deepcopy(self.lanes)
        self.report["unexecuted_lanes"][0]["status"] = "passed"
        self.record["lanes"] = self.report["unexecuted_lanes"]
        self.artifacts["report.json"] = json.dumps(self.report).encode()
        self.capture = self.publish("invented native pass")
        with self.assertRaisesRegex(ValueError, "integration disposition"):
            self.verify()

    def test_paths_symlinks_and_extra_files_reject(self):
        with self.assertRaises(ValueError):
            self.verify(evidence="../outside")
        path = self.root / self.evidence / "go-vet.stdout"
        path.unlink()
        path.symlink_to("go-vet.stderr")
        with self.assertRaisesRegex(ValueError, "nonregular evidence"):
            self.verify()
        path.unlink()
        path.write_bytes(b"")
        self.write(self.evidence + "/extra.stdout", b"unlisted")
        with self.assertRaisesRegex(ValueError, "unexpected capture files"):
            self.verify()

    def test_duplicate_json_members_reject(self):
        path = self.root / self.evidence / "validation.json"
        raw = path.read_bytes().replace(b'{', b'{"schema":"PATCH.1/evidence-v1",', 1)
        path.write_bytes(raw)
        self.capture = self.commit("ambiguous receipt")
        with self.assertRaisesRegex(ValueError, "duplicate JSON member"):
            self.verify()

    def test_retained_transformation_matches_independent_v1_vectors(self):
        view = result_view()
        provenance = verifier.validate_transformation(view)
        self.assertEqual(provenance["original"]["id"], "69e065410081134c1a1e430c6b0a35ee63789824aae32462ce0311da6c034433")
        self.assertEqual(provenance["derived"]["content"]["sha256"], "4e9ce09048b3a080e65c9b0c067d6557140cd034f6223469c9986693ccb0f47c")
        self.assertEqual(view["plan"]["operations"][0]["id"], "fa0f0f4b6197a6d742c9f864395a656909ec533da4ddbbc60e09fca0117a4f82")
        self.assertEqual(provenance["plan_id"], "0384f9d367692b9458fa47e6e6cf01afd08c1230b5dd9b1920a64b35b0912fe0")
        self.assertEqual(view["receipt"]["stages"][0]["id"], "d841077c52345fab9c7b56e6afe433be7365435516c3bd123dab5eb64840de5e")
        self.assertEqual(provenance["receipt_id"], "afa0f7eef7577325d7ffad761592ba75f8588c49b3e90dcc735e10d2d69a5147")
        alternate = result_view("rva")
        other = verifier.validate_transformation(alternate)
        self.assertEqual(other["derived"], provenance["derived"])
        self.assertNotEqual(other["plan_id"], provenance["plan_id"])
        self.assertNotEqual(other["receipt_id"], provenance["receipt_id"])

    def test_retained_transformation_rejects_substantive_mutations(self):
        mutations = {
            "missing-receipt": lambda row: row.update(receipt={}),
            "failed-receipt": lambda row: row["receipt"].update(outcome="failed"),
            "wrong-plan": lambda row: row["receipt"].update(plan_id=result_view("rva")["plan"]["id"]),
            "changed-extent": lambda row: row["receipt"]["stages"][0].update(changed_byte_extents=[]),
            "changed-provenance": lambda row: row["provenance"].update(receipt_id="0" * 64),
            "different-bytes": lambda row: row.update(derived_bytes=row["original_bytes"]),
            "incomplete-stage": lambda row: row["receipt"].update(stages=[]),
            "unsupported-form": lambda row: row["plan"]["operations"][0].update(replacement="uSoAAAA="),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name):
                view = result_view()
                mutate(view)
                with self.assertRaises((ValueError, KeyError)):
                    verifier.validate_transformation(view)

        # Coordinate all easy hashes: reconstructed bytes still determine the
        # actual stage output, so a self-consistent substituted final rejects.
        view = result_view()
        view["receipt"]["final"] = view["plan"]["original"]
        view["receipt"]["stages"][0]["output"] = view["plan"]["original"]
        view["receipt"]["stages"][0]["id"] = verifier.stage_identity(view["receipt"]["stages"][0])
        view["receipt"]["id"] = verifier.receipt_identity(view["receipt"])
        view["provenance"]["receipt_id"] = view["receipt"]["id"]
        view["provenance"]["derived"] = view["plan"]["original"]
        with self.assertRaisesRegex(ValueError, "receipt stage"):
            verifier.validate_transformation(view)

        view = result_view()
        view["plan"]["limits"]["canonical_plan_bytes"] = 512
        view["plan"]["id"] = verifier.plan_identity(view["plan"])
        view["receipt"]["plan_id"] = view["plan"]["id"]
        view["receipt"]["id"] = verifier.receipt_identity(view["receipt"])
        view["provenance"].update(plan_id=view["plan"]["id"], receipt_id=view["receipt"]["id"])
        with self.assertRaisesRegex(ValueError, "storage exceed policy"):
            verifier.validate_transformation(view)

    def test_current_v2_inventory_does_not_reinterpret_historical_v1(self):
        self.write(verifier.INVENTORY_V2, b'{"schema":"new current source is not historical authority"}\n')
        self.write(verifier.PREFIX + "/qualification.go", b"corrected current source\n")
        changed = self.commit("later correction source, original capture unchanged")
        result = self.verify(applicability=changed)
        self.assertEqual((result["status"], result["applicability"]["status"]), ("valid", "changed"))
        self.assertEqual(result["outcomes"]["recorded_model_cases"], 3)

    def test_corrected_capture_validates_proof_state_work_and_reproductions(self):
        self.install_correction_capture()
        result = self.verify(applicability=self.producer)
        self.assertEqual((result["status"], result["applicability"]["status"]), ("valid", "unchanged"))
        self.assertEqual(result["outcomes"], {"recorded_go_tests": 57, "recorded_model_cases": 52, "historical_reproductions": 2})

    def test_v2_cannot_downgrade_schema_or_drop_original_objectives(self):
        self.install_correction_capture()
        for field, selected in (("correction_review", self.review), ("reconciled_main", self.baseline)):
            with self.subTest(field=field):
                self.report[field], self.record[field] = "0" * 40, "0" * 40
                self.republish_report("coordinated rehashed review/main relabel")
                with self.assertRaisesRegex(ValueError, "reviewed/main provenance"):
                    self.verify()
                self.report[field], self.record[field] = selected, selected
        unrelated = self.git("commit-tree", self.git("rev-parse", "HEAD^{tree}"), "-m", "unrelated synthetic main anchor")
        self.report["reconciled_main"], self.record["reconciled_main"] = unrelated, unrelated
        self.republish_report("self-consistent report cannot invent main ancestry")
        with patch.object(verifier, "RECONCILED_MAIN", unrelated):
            with self.assertRaisesRegex(ValueError, "reconciled main is not an ancestor"):
                self.verify()
        self.report["reconciled_main"], self.record["reconciled_main"] = self.baseline, self.baseline
        self.artifacts["report.json"] = json.dumps(self.report).encode()
        self.record["schema"] = "PATCH.1/evidence-v1"
        self.capture = self.publish("rehashed downgrade")
        with self.assertRaisesRegex(ValueError, "schema disagrees"):
            self.verify()
        self.record["schema"] = "PATCH.1a/evidence-v2"
        inventory = json.loads((self.root / verifier.INVENTORY_V2).read_bytes())
        del inventory["core_cases"]["E2.fixture"]
        self.write(verifier.INVENTORY_V2, json.dumps(inventory).encode())
        self.producer = self.commit("altered v2 inventory")
        self.record["producer"] = self.producer
        self.record["producer_files"][verifier.INVENTORY_V2] = verifier.identity((self.root / verifier.INVENTORY_V2).read_bytes())
        self.capture = self.publish("rehashed capture for altered inventory")
        with self.assertRaisesRegex(ValueError, "original finite objectives"):
            self.verify()

    def test_f1_rehashed_capture_cannot_replace_provenance_or_assessment(self):
        self.install_correction_capture()
        saved = json.loads(json.dumps(self.report))
        def case(name):
            return next(row for row in self.report["provenance_cases"] if row["case"] == name)
        def equal_provenance():
            case("F1.plan-b-own-contract")["actual_result"] = copy.deepcopy(case("F1.plan-a-own-contract")["actual_result"])
        def replace_receipt():
            view = case("F1.plan-a-own-contract")["actual_result"]
            view["receipt"]["final"] = view["plan"]["original"]
            view["receipt"]["stages"][0]["output"] = view["plan"]["original"]
            view["receipt"]["stages"][0]["id"] = verifier.stage_identity(view["receipt"]["stages"][0])
            view["receipt"]["id"] = verifier.receipt_identity(view["receipt"])
            view["provenance"]["receipt_id"] = view["receipt"]["id"]
            view["provenance"]["derived"] = view["plan"]["original"]
        def inherited_binding():
            row = case("F1.plan-b-under-a")
            row["observation"]["binding"] = verifier.qualification_binding(row["required_contract"])
        def reselected_requirement():
            row = case("F1.plan-a-under-b")
            row["required_contract"] = copy.deepcopy(case("F1.plan-a-own-contract")["required_contract"])
        def fabricated_rejection():
            row = case("F1.failed-receipt")
            row["attempted_result"] = copy.deepcopy(row["alternate_result"])
        mutations = {
            "equal-content-collapses-provenance": equal_provenance,
            "missing-successful-receipt": lambda: case("F1.plan-a-own-contract")["actual_result"].update(receipt=None),
            "rehashed-contradictory-receipt": replace_receipt,
            "missing-changed-extents": lambda: case("F1.plan-a-own-contract")["actual_result"]["receipt"]["stages"][0].update(changed_byte_extents=[]),
            "wrong-derived-identity": lambda: case("F1.plan-a-own-contract")["actual_result"].update(derived_identity=result_view()["plan"]["original"]),
            "expected-contract-supplies-actual-binding": inherited_binding,
            "self-selected-requirement": reselected_requirement,
            "successful-result-labeled-failed": fabricated_rejection,
            "invented-original-rejection-observation": lambda: case("F1.modified-without-result").update(observation=case("F1.original-independent")["observation"]),
            "legacy-weakness-not-reproduced": lambda: case("F1.historical-v1-observer-acceptance")["legacy_reproduction"].update(assessment="rejected-qualification-applicability"),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name):
                self.report = copy.deepcopy(saved)
                mutate()
                self.republish_report("rehashed F1 mutation " + name)
                with self.assertRaises((ValueError, KeyError, TypeError)):
                    self.verify()

    def test_e6_rehashed_capture_must_substantiate_preservation_and_result(self):
        self.install_correction_capture()
        saved = json.loads(json.dumps(self.report))
        def row(name):
            return next(row for row in self.report["qualification_cases"] if row["case"] == name)
        def corrupt_register():
            row("E6-correct-modified-behavior")["observation"]["final"][verifier.GPR_FIELD][3] ^= 1
        def corrupt_upper_bits():
            row("E6-correct-modified-behavior")["observation"]["final"][verifier.GPR_FIELD][0] |= 1 << 32
        def redefine_expected():
            selected = row("E6-correct-modified-behavior")
            selected["contract"]["expected"][verifier.GPR_FIELD][0] = 43
            selected["observation"]["final"][verifier.GPR_FIELD][0] = 43
            selected["contract"]["id"] = verifier.canonical_identity("qualification-contract", verifier.text(selected["contract"]["configuration_id"]) +
                verifier.encoded_state(selected["contract"]["initial"]) + verifier.encoded_state(selected["contract"]["expected"]) +
                verifier.number(len(verifier.OBSERVATIONS)) + b"".join(verifier.text(name) for name in verifier.OBSERVATIONS))
        mutations = {
            "preserved-rbx": corrupt_register, "full-rax": corrupt_upper_bits, "reauthored-result": redefine_expected,
            "missing-observation-claim": lambda: row("E6-missing-required-flags")["observation"].update(observed=verifier.OBSERVATIONS),
            "unexpected-memory-read": lambda: row("E6-correct-modified-behavior")["observation"]["final"].update(memory_reads=1),
            "lost-actual-authority": lambda: row("E6-correct-modified-behavior")["observation"].update(actual_authority=None),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name):
                self.report = copy.deepcopy(saved)
                mutate()
                self.republish_report("rehashed E6 mutation " + name)
                with self.assertRaises(ValueError):
                    self.verify()

    def test_f2_rehashed_capture_must_substantiate_bounds_and_no_publication(self):
        self.install_correction_capture()
        saved = json.loads(json.dumps(self.report))
        def row(name):
            return next(row for row in self.report["bounded_work_cases"] if row["case"] == "F2." + name)
        mutations = {
            "fixture-hash-mislabeled-as-processing": lambda: self.report["core_cases"][0].update(original_observation_scope="processing-path"),
            "hash-after-rejection": lambda: row("default-limit-exceeded")["processing"]["work"].update(content_hashes=1, content_hash_bytes=1048577),
            "oversized-bound-validated": lambda: row("default-limit-exceeded")["processing"].update(input_bound_validated=True),
            "enlarged-applicable-policy": lambda: row("reduced-limit-exceeded")["processing"]["applicable_limits"].update(image_bytes=2048),
            "unsupported-policy-acquired": lambda: row("unsupported-policy")["processing"].update(applicable_limits=verifier.DEFAULT_LIMITS),
            "early-empty-hash-is-not-unavailable": lambda: row("verify-oversized")["processing"].update(original_after=verifier.identity(b"")),
            "excluded-input-copied": lambda: row("oversized-excluded-target")["processing"]["work"].update(candidate_copies=1, candidate_copied_bytes=2048),
            "malformed-identity-erased": lambda: row("bounded-malformed")["processing"].update(original_before=None, original_after=None),
            "late-execution-progress-lost": lambda: row("late-execution-failure")["processing"].update(completed_private_stages=0),
            "late-private-candidate-replaced": lambda: row("late-execution-failure")["processing"].update(private_candidate=verifier.identity(specimen())),
            "late-failure-published": lambda: row("late-execution-failure").update(published=True),
            "failed-success-receipt": lambda: row("final-validation-failure").update(successful_receipt=True),
            "final-copy-unaccounted": lambda: row("final-validation-failure")["processing"]["work"].update(candidate_copied_bytes=4096),
            "full-hash-extent-lost": lambda: row("valid-bounded")["processing"]["work"].update(content_hash_bytes=9),
            "legacy-rejection-sanitized": lambda: row("legacy-v1-oversized-rejection")["processing"].update(original_after=None),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name):
                self.report = copy.deepcopy(saved)
                mutate()
                self.republish_report("rehashed F2 mutation " + name)
                with self.assertRaisesRegex(ValueError, "F2|harness scope"):
                    self.verify()

    def test_rehashed_reproductions_cannot_rewrite_source_or_raw_witness(self):
        self.install_correction_capture()
        saved = self.artifacts.copy()
        def rewrite(name, mutate):
            value = json.loads(self.artifacts[name])
            mutate(value)
            self.artifacts[name] = json.dumps(value).encode()
        def changed_original():
            name = "repro-f1/source/fixture.go"
            self.artifacts[name] += b"// changed original\n"
            rewrite("repro-f1/producer-source-identities.json", lambda value:
                    value["producer_files"][verifier.PREFIX + "/fixture.go"].update(verifier.identity(self.artifacts[name])))
        def widened_hook():
            self.artifacts["repro-f2/source/identity.go"] += b"// unrelated instrumentation\n"
            rewrite("repro-f2/producer-source-identities.json", lambda value: value["instrumentation"].update(exact_replacement="replacement hash implementation"))
        mutations = {
            "changed-original-source": changed_original, "widened-instrumentation": widened_hook,
            "legacy-actual-plan-relabel": lambda: rewrite("repro-f1/reproduction.json", lambda value: value.update(actual_plan_id=value["plan_a"]["id"])),
            "legacy-v1-acceptance-erased": lambda: rewrite("repro-f1/reproduction.json", lambda value: value.update(assessment="rejected-qualification-applicability")),
            "rejected-input-hash-extent-erased": lambda: rewrite("repro-f2/reproduction.json", lambda value: value.update(content_hash_extents=[0, 0], content_hash_bytes=0)),
            "invented-original-observation": lambda: rewrite("repro-f2/reproduction.json", lambda value: value.update(original_after=verifier.identity(b""))),
            "selected-test-changed": lambda: rewrite("repro-f2/command.json", lambda value: value.update(argv=["/tools/go", "test", "."])),
            "test-completion-omitted": lambda: self.artifacts.update({"repro-f1/go-test.jsonl": b'{"Action":"pass"}\n'}),
            "receipt-selects-source": lambda: self.record["reproductions"]["f1"].update(source_revision=self.producer),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name):
                self.artifacts = saved.copy()
                self.record["reproductions"]["f1"]["source_revision"] = self.review
                mutate()
                self.capture = self.publish("rehashed historical reproduction mutation " + name)
                with self.assertRaisesRegex(ValueError, "reproduction|F1|F2"):
                    self.verify()

    def test_missing_required_reproduction_is_incomplete(self):
        self.install_correction_capture()
        missing = "repro-f2/reproduction.json"
        del self.artifacts[missing]
        (self.root / self.evidence / missing).unlink()
        self.capture = self.publish("selected capture missing a required reproduction")
        with self.assertRaisesRegex(verifier.MissingEvidence, "reproduction artifacts"):
            self.verify()

    def test_cli_exit_classifications(self):
        arguments = ["--history", str(self.root), "--producer", self.producer,
                     "--capture", self.capture, "--evidence", self.evidence]
        for expected, producer in ((0, self.producer), (2, "0" * 40), (1, "not-a-commit")):
            with self.subTest(expected=expected):
                args = arguments[:]
                args[3] = producer
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    actual = verifier.main(args)
                self.assertEqual(actual, expected)
                self.assertEqual(json.loads(output.getvalue())["status"], {0: "valid", 1: "invalid", 2: "incomplete"}[expected])


if __name__ == "__main__":
    unittest.main(verbosity=2)
