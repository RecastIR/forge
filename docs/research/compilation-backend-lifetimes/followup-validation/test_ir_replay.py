"""Small retained-IR controls; no compiler, Git history or native runner needed.

These test the IR consumer after main-capture validation. The separate full
replay exercises committed source/build/tool and measured-tree verification.
"""

import copy
import hashlib
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import verify_ir


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def encoded_stream(records):
    return "".join(json.dumps(record, sort_keys=True) + "\n" for record in records).encode()


def extract(archive, target):
    with tarfile.open(archive) as source:
        for member in source.getmembers():
            path = Path(member.name)
            if path.is_absolute() or ".." in path.parts or not (member.isfile() or member.isdir()):
                raise ValueError("unexpected retained test archive path")
            if member.isfile():
                destination = target / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(source.extractfile(member).read())


class RetainedIR(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="forge-retained-ir-controls-")
        root = Path(cls.temporary.name)
        evidence = Path(__file__).resolve().parent.parent
        extract(evidence / "linux-object-22702b8.tar.xz", root)
        extract(evidence / "ir-equivalence-22702b8.tar.xz", root)
        cls.capture = root / "linux-object-22702b8"
        cls.directory = root / "ir-equivalence-22702b8"
        cls.manifest = verify_ir.read(cls.capture / "manifest.json")
        cls.original = verify_ir.read(cls.directory / "comparison.json")
        cls.contracts = {role: verify_ir.contracts.resolve_observation_contract(
            source["revision"], source_sha256=source["source_sha256"])
            for role, source in cls.manifest["sources"].items()}

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.before = {}
        self.report = copy.deepcopy(self.original)

    def tearDown(self):
        for path, content in self.before.items():
            if content is None:
                path.unlink()
            else:
                path.write_bytes(content)

    def write(self, relative, content):
        path = self.directory / relative
        if path not in self.before:
            self.before[path] = path.read_bytes() if path.exists() else None
        path.write_bytes(content)

    def persist(self):
        """Keep surrounding identities coherent so mutations reach real checks."""
        for pair in self.report["pairs"]:
            for row in pair["runs"]:
                for stream in ("stdout", "stderr"):
                    row[stream + "_sha256"] = verify_ir.digest(self.directory / row[stream + "_path"])
                self.write(Path(row["stderr_path"]).parent / "receipt.json", encoded(row))
        self.write("comparison.json", encoded(self.report))
        files = {path.relative_to(self.directory).as_posix(): verify_ir.digest(path)
                 for path in self.directory.rglob("*") if path.is_file() and path.name != "files.json"}
        self.write("files.json", encoded(files))

    def verify(self):
        return verify_ir.validate_comparison(self.capture, self.directory, self.manifest, self.contracts)

    def test_original_ir_and_explicit_missing_observer_limit(self):
        pairs = self.verify()
        self.assertEqual(len(pairs), 5)
        self.assertTrue(all(pair["identical_ir"] and pair["identical_counts"] for pair in pairs))
        for pair in pairs:
            self.assertFalse(pair["runs"][0]["lifetimes"]["complete"])
            lifetime = pair["runs"][1]["lifetimes"]
            self.assertTrue(lifetime["complete"])
            self.assertTrue(lifetime["limitations"])

    def test_workload_and_pair_order_are_required(self):
        for selection in (self.original["pairs"][:-1], list(reversed(self.original["pairs"]))):
            self.report["pairs"] = copy.deepcopy(selection)
            self.persist()
            with self.assertRaisesRegex(ValueError, "workload inventory or order"):
                self.verify()

    def test_source_and_main_manifest_bindings(self):
        self.report["sources"]["candidate"]["driver_sha256"] = "a" * 64
        self.persist()
        with self.assertRaisesRegex(ValueError, "producer identities"):
            self.verify()
        self.report = copy.deepcopy(self.original)
        self.report["capture_manifest_sha256"] = "b" * 64
        self.persist()
        with self.assertRaisesRegex(ValueError, "another object capture"):
            self.verify()

    def test_reassigned_role_or_command_is_not_hidden_by_rehash(self):
        row = self.report["pairs"][0]["runs"][1]
        row["argv"][0] = self.manifest["sources"]["baseline"]["driver"]
        self.persist()
        with self.assertRaisesRegex(ValueError, "command differs"):
            self.verify()
        self.report = copy.deepcopy(self.original)
        self.report["pairs"][0]["runs"].reverse()
        self.persist()
        with self.assertRaisesRegex(ValueError, "pair role inventory or order"):
            self.verify()

    def test_profile_must_match_raw_stream(self):
        self.report["pairs"][0]["runs"][1]["profile"]["counts"]["llvm_instructions"] += 1
        self.persist()
        with self.assertRaisesRegex(ValueError, "profile differs"):
            self.verify()

    def test_shared_validator_rejects_missing_owning_ir_release(self):
        row = self.report["pairs"][0]["runs"][1]
        records = [json.loads(line) for line in (self.directory / row["stderr_path"]).read_text().splitlines()]
        records = [record for record in records if record["schema"] != "forge.compilation-lifetimes.v1"]
        self.write(row["stderr_path"], encoded_stream(records))
        self.persist()
        with self.assertRaisesRegex(ValueError, "omitted required lifetime record"):
            self.verify()

    def test_retained_ir_difference_survives_recomputed_identities(self):
        row = self.report["pairs"][0]["runs"][1]
        content = bytearray((self.directory / row["retained_ir"]).read_bytes())
        content[-2] ^= 1
        row["ir_sha256"] = hashlib.sha256(content).hexdigest()
        row["retained_ir"] = "ir/" + row["ir_sha256"] + ".ll"
        self.write(row["retained_ir"], content)
        self.persist()
        with self.assertRaisesRegex(ValueError, "paired IR bytes"):
            self.verify()

    def test_ir_frontend_counts_bind_to_validated_object_counts(self):
        row = self.report["pairs"][0]["runs"][1]
        row["profile"]["counts"]["llvm_instructions"] += 1
        records = [json.loads(line) for line in (self.directory / row["stderr_path"]).read_text().splitlines()]
        records[-1] = row["profile"]
        self.write(row["stderr_path"], encoded_stream(records))
        self.persist()
        with self.assertRaisesRegex(ValueError, "frontend counts differ"):
            self.verify()

    def test_missing_retained_inventory_entry_is_rejected(self):
        identities = verify_ir.read(self.directory / "files.json")
        del identities["capture_ir.py"]
        self.write("files.json", encoded(identities))
        with self.assertRaisesRegex(ValueError, "retained inventory differs"):
            self.verify()

    def test_changed_capture_producer_is_not_authorized_by_its_new_digest(self):
        changed = (self.directory / "capture_ir.py").read_bytes() + b"\n# changed producer\n"
        self.write("capture_ir.py", changed)
        self.report["script_sha256"] = hashlib.sha256(changed).hexdigest()
        self.persist()
        with self.assertRaisesRegex(ValueError, "unqualified retained IR capture producer"):
            self.verify()

    def test_missing_main_history_is_retained_as_failure(self):
        output = self.capture.parent / "missing-history-verification.json"
        argv = ["verify_ir.py", "--capture", str(self.capture), "--ir", str(self.directory),
                "--history", "/unavailable", "--output", str(output)]
        with patch.object(verify_ir.object_replay, "replay", side_effect=verify_ir.MissingEvidence("missing source")), \
                patch("sys.argv", argv):
            self.assertEqual(verify_ir.main(), 1)
        result = verify_ir.read(output)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["error"], "missing source")


if __name__ == "__main__":
    unittest.main()
