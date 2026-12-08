"""Hermetic source-inventory controls; no upstream checkouts or network needed.

Run: python3 docs/research/pcrecomp/test_source_check.py

Each test uses six tiny temporary Git repositories and a copied checker. These
tests check retained evidence relationships, not CPU semantics or game behavior.
"""

import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
LOCAL = {"RecastIR/forge": "forge", "sp00nznet/pcrecomp": "pcrecomp",
         "sp00nznet/redalert2-recomp": "redalert2-recomp", "sp00nznet/civ3": "civ3",
         "sp00nznet/kotor-recomp": "kotor-recomp", "sp00nznet/systemes3recomp": "systemes3recomp"}
ENVIRONMENT = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_CONFIG_GLOBAL": os.devnull}


def git(path, *args):
    return subprocess.run(["git", "-C", str(path), *args], capture_output=True, check=True,
                          env=ENVIRONMENT, timeout=30).stdout.decode().strip()


class SourceInventoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="comp2-source-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.forge, self.upstream = self.root / "forge", self.root / "upstream"
        self.here = self.forge / "docs/research/pcrecomp"
        self.here.mkdir(parents=True)
        shutil.copy2(HERE / "source_check.py", self.here / "source_check.py")
        shutil.copy2(HERE.parent / "evidence_revisions.py", self.here.parent / "evidence_revisions.py")
        self.pins, self.paths = {}, {}
        for name in LOCAL.values():
            path = self.forge if name == "forge" else self.upstream / name
            (path / "src").mkdir(parents=True, exist_ok=True)
            (path / "src/fixture.c").write_text("first\nsecond\nthird\n", encoding="utf-8")
            git(path, "init", "-q")
            git(path, "add", "src/fixture.c")
            git(path, "-c", "user.name=Source controls", "-c", "user.email=controls@example.invalid",
                "-c", "commit.gpgsign=false", "-c", f"core.hooksPath={os.devnull}",
                "commit", "-qm", "Synthetic committed source")
            self.pins[name], self.paths[name] = git(path, "rev-parse", "HEAD"), path
        self.contract = {"schema": "forge.comp2.probe-contract.v1", "repositories": self.pins}
        self.contract_path = self.here / "contract.json"
        self.write_json(self.contract_path, self.contract)
        self.metadata = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))["external_metadata"]
        self.doc = self.here / "translation-and-certification.md"
        self.prose = "\n".join(f"https://github.com/{repo}/blob/{self.pins[name]}/src/fixture.c#L1-L3"
                               for repo, name in LOCAL.items())
        self.prose += "\n" + "\n".join(row["url"] for row in self.metadata) + "\n"
        self.doc.write_text(self.prose, encoding="utf-8")
        self.manifest = self.here / "sources.json"
        self.write_json(self.manifest, {"external_metadata": self.metadata})
        self.invoke("record")
        self.baseline = self.manifest.read_bytes()
        self.data = json.loads(self.baseline)
        self.capture = self.here / "capture.json"
        self.capture_data = {"schema": "forge.comp2.capture.v1", "repositories": {
            LOCAL[row["repository"]]: {field: row[field] for field in ("revision", "git_tree")}
            for row in self.data["repositories"]}}
        self.write_json(self.capture, self.capture_data)

    def write_json(self, path, value):
        path.write_text(json.dumps(value), encoding="utf-8")

    def invoke(self, command="verify", status=0, reason=None, capture=None):
        args = [sys.executable, str(self.here / "source_check.py"), command,
                "--upstream", str(self.upstream)]
        if capture:
            args += ["--capture", str(capture)]
        result = subprocess.run(args, capture_output=True, text=True, env=ENVIRONMENT, timeout=30)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        body = json.loads(result.stdout)
        self.assertEqual(body["status"], {0: "passed", 1: "failed", 2: "incomplete"}[status])
        if reason:
            self.assertIn(reason, body["reason"])
        return body

    def test_valid_inventory_and_capture(self):
        result = self.invoke(capture=self.capture)
        self.assertEqual(result["local_source_blobs_verified"], 6)
        self.assertEqual(result["capture_repository_trees_verified"], 6)
        self.assertEqual(result["external_metadata_records"], len(self.metadata))

    def test_v2_capture_preserves_source_contract(self):
        self.contract["schema"] = "forge.comp2.probe-contract.v2"
        self.write_json(self.contract_path, self.contract)
        self.capture_data["schema"] = "forge.comp2.capture.v2"
        self.write_json(self.capture, self.capture_data)
        result = self.invoke(capture=self.capture)
        self.assertEqual(result["capture_repository_trees_verified"], 6)

    def test_deterministic_record(self):
        self.invoke("record")
        self.assertEqual(self.manifest.read_bytes(), self.baseline)

    def test_reads_committed_bytes_despite_changed_checkout(self):
        for path in self.paths.values():
            (path / "src/fixture.c").write_text("changed working-tree source\n", encoding="utf-8")
        self.invoke(capture=self.capture)

    def test_manifest_tampering_is_contradictory(self):
        mutations = (
            ("digest", lambda v: v["sources"][0].update(sha256="0" * 64), ".sha256"),
            ("removed source", lambda v: v["sources"].pop(), "item count"),
            ("duplicate source", lambda v: v["sources"].append(v["sources"][0]), "item count"),
            ("removed citation", lambda v: v["sources"][0]["references"].clear(), "item count"),
            ("document digest", lambda v: v["documents"][0].update(sha256="0" * 64), ".sha256"),
            ("metadata promotion", lambda v: v["external_metadata"][0].update(
                verification="byte-verified"), "metadata-only"),
        )
        for name, mutate, reason in mutations:
            with self.subTest(name=name):
                value = copy.deepcopy(self.data)
                mutate(value)
                self.write_json(self.manifest, value)
                self.invoke(status=1, reason=reason)

    def test_missing_license_metadata_is_incomplete(self):
        self.data["external_metadata"].pop()
        self.write_json(self.manifest, self.data)
        self.invoke(status=2, reason="no local repository")

    def test_invalid_line_ranges_are_rejected(self):
        for replacement, reason in (("#L1-L99", "out-of-range"), ("#L0", "malformed"),
                                    ("#L3-L1", "reversed")):
            with self.subTest(range=replacement):
                self.doc.write_text(self.prose.replace("#L1-L3", replacement, 1), encoding="utf-8")
                self.invoke(status=1, reason=reason)

    def test_branch_citation_is_rejected(self):
        self.doc.write_text(self.prose.replace("/blob/" + self.pins["forge"], "/blob/main", 1),
                            encoding="utf-8")
        self.invoke(status=1, reason="invalid recorded commit")

    def test_external_line_range_requires_retained_bytes(self):
        url = self.metadata[0]["url"]
        self.doc.write_text(self.prose.replace(url, url + "#L1"), encoding="utf-8")
        self.invoke(status=1, reason="without source bytes")

    def test_absent_path_at_present_revision_is_contradictory(self):
        self.doc.write_text(self.prose.replace("src/fixture.c", "src/absent.c", 1), encoding="utf-8")
        self.invoke(status=1, reason="source path absent")

    def test_capture_tree_tampering_is_contradictory(self):
        self.capture_data["repositories"]["pcrecomp"]["git_tree"] = "0" * 40
        self.write_json(self.capture, self.capture_data)
        self.invoke(status=1, reason="capture.repositories.pcrecomp.git_tree", capture=self.capture)

    def test_missing_capture_is_incomplete(self):
        self.invoke(status=2, capture=self.here / "missing-capture.json")

    def test_missing_repository_is_incomplete(self):
        self.paths["pcrecomp"].rename(self.root / "hidden-pcrecomp")
        self.invoke(status=2, reason="not a Git repository")

    def test_missing_revision_is_incomplete(self):
        self.contract["repositories"]["pcrecomp"] = "0" * 40
        self.write_json(self.contract_path, self.contract)
        self.invoke(status=2, reason="not available")

    def test_missing_document_is_incomplete(self):
        self.doc.unlink()
        self.invoke(status=2, reason="research document is absent")

    def test_missing_blob_is_incomplete(self):
        path = self.paths["pcrecomp"]
        blob = git(path, "rev-parse", self.pins["pcrecomp"] + ":src/fixture.c")
        (path / ".git/objects" / blob[:2] / blob[2:]).unlink()
        self.invoke(status=2, reason="missing Git object")


if __name__ == "__main__":
    unittest.main()
