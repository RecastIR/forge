"""Read-only BUILD.0d.3 receipt and source-applicability audit; not qualification."""
import argparse
import hashlib
import io
import json
import re
from pathlib import Path
import subprocess
import zipfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
HEAD = "7f8601270e6b475f408456155b251c8c3323566e"
MERGE = "5369a7a6f19204d60c8eb9e2fbf0498c7533171b"
ORDINARY = "a1d1f4cea3b12f5dc98260fec07ae964781e81db"
FOCUSED = "7d4e597a32a75d51f01f4668900a214aa1997b23"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def identity(data, expected):
    assert len(data) == expected["bytes"], "byte-count mismatch"
    assert hashlib.sha256(data).hexdigest() == expected["sha256"], "digest mismatch"


def archive(name, manifest, expected):
    data = (HERE / name).read_bytes()
    identity(data, expected)
    with zipfile.ZipFile(io.BytesIO(data)) as bundle:
        assert bundle.testzip() is None
        assert len(bundle.namelist()) == len(set(bundle.namelist()))
        assert set(bundle.namelist()) == set(manifest["members"])
        for member, recorded in manifest["members"].items():
            identity(bundle.read(member), recorded)
    return {"archive": name, **expected, "members_verified": len(manifest["members"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner-correction", action="store_true")
    parser.add_argument("--compound-correction", action="store_true")
    args = parser.parse_args()
    correction = args.owner_correction or args.compound_correction
    assert git("rev-parse", HEAD + "^{tree}") == git("rev-parse", MERGE + "^{tree}")
    assert git("rev-parse", ORDINARY + "^") == HEAD
    assert git("rev-parse", FOCUSED + "^") == ORDINARY
    for ancestor, descendant in [
        ("cc591629aa864ebe3d7fdba9ea71fc079ccfc401", HEAD),
        ("fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184", HEAD),
        (FOCUSED, "HEAD"),
    ]:
        subprocess.run(["git", "merge-base", "--is-ancestor", ancestor, descendant], cwd=ROOT, check=True)
    changed = git("diff", "--name-only", HEAD, "--", ".", ":(exclude)docs/research/compilation-validation/build0d").splitlines()
    permitted = {"tests/differential/native.py", "tests/differential/process_owner.py",
                 "tests/differential/test_differential.py", "tests/differential/README.md",
                 "tests/differential/qualification-associations.json",
                 "tests/differential/qualification-baseline.json"} if correction else set()
    if args.compound_correction:
        permitted.update("tests/differential/" + name + ".py" for name in (
            "differential", "coverage_report", "campaign_execution", "campaign_evidence", "startup",
            "test_coverage", "test_campaign", "test_native_differential", "test_qualification_evidence"))
        permitted.add("docs/research/cpu3f-scalability/capture_campaign.py")
    assert set(changed) <= permitted, changed
    assert not git("diff", HEAD, "--", "runtime", "compiler", ".github", "cmake")
    ordinary = json.loads((HERE / "ordinary-48538871675-manifest.json").read_text())
    focused = json.loads((HERE / "f1-48547316321-manifest.json").read_text())
    assert ordinary["head"] == focused["tested_source"] == HEAD
    assert ordinary["tested_merge"] == MERGE
    assert ordinary["tree"] == focused["tested_tree"] == git("rev-parse", HEAD + "^{tree}")
    receipts = [archive("ordinary-48538871675.zip", ordinary, ordinary["archive"]),
                archive("build0d2-f1-48547316321-a1.zip", focused,
                        {"bytes": focused["artifact"]["bytes"],
                         "sha256": focused["artifact"]["digest"].removeprefix("sha256:")})]
    historical = json.loads((HERE / "archives.json").read_text())
    for name, expected in historical.items():
        identity((HERE / name).read_bytes(), expected)
    with zipfile.ZipFile(HERE / "ordinary-48538871675.zip") as bundle:
        for role in ("dev", "sanitize"):
            prefix = f"artifacts/native-timings-{role}-a1/"
            producer = json.loads(bundle.read(prefix + "producer.json"))
            assert producer["revision"] == MERGE
            assert producer["run_id"] == "48538871675-1-" + MERGE
            root = ET.fromstring(bundle.read(prefix + "required-tests.xml"))
            tests = root.findall("testcase")
            assert root.get("tests") == "79"
            assert all(root.get(key) == "0" for key in ("failures", "disabled", "skipped"))
            assert len(tests) == 79 and all(t.get("status") == "run" for t in tests)
            assert not root.findall(".//failure") and not root.findall(".//error")
            for name, count in [("build_config", 27), ("lift", 27), ("compilation_scalability_summary", 257)]:
                case = next(t for t in tests if t.get("name") == name)
                assert re.search(rf"Ran {count} tests in ", case.findtext("system-out") or "")
            rows = json.loads(bundle.read(f"derived/{role}-lift.json"))
            assert len(rows) == 27 and sum(r["attempts"] for r in rows) + 1 == 528
        with zipfile.ZipFile(io.BytesIO(bundle.read("artifacts/regression-coverage.zip"))) as gate:
            assert gate.testzip() is None
            coverage = json.loads(gate.read("coverage.json"))
            assert coverage["revision"] == MERGE and coverage["gate"] == "passed"
            assert coverage["ordinary_gate"] == "passed" and not coverage["errors"]
            acceptance = coverage["qualification_acceptance"]
            assert len(acceptance["required_claims"]) == 13
            assert acceptance["status"] == "passed" and not acceptance["failures"]
    with zipfile.ZipFile(HERE / "build0d2-f1-48547316321-a1.zip") as bundle:
        assert json.loads(bundle.read("retirement.json"))["retired"] is True
        for number in range(1, 4):
            prefix = f"trial-{number}/"
            result = json.loads(bundle.read(prefix + "result.json"))
            assert result["revision"] == HEAD and result["status"] == "passed"
            assert result["commands"] == 12 and result["snapshots"] == 2
            assert result["temporary_owner_retired"] and result["private_root_empty"]
            children = json.loads(bundle.read(prefix + "children.json"))
            assert children["tracked"] == children["reaped"] == 12
            assert children["status"] == "confirmed" and not children["errors"]
            trial = json.loads(bundle.read(prefix + "trial.json"))
            assert trial["cleanup"]["group_empty"] and trial["cleanup"]["direct_reaped"]
            assert trial["cleanup"]["status"] == "confirmed" and trial["private_root_retired"]
            for suffix in ("command-05-stdin-closed.json", "command-06-stderr-closed.json"):
                assert json.loads(bundle.read(prefix + suffix))["returncode"] == 0
            for index, command, count, sanitizer in [(1, 4, 8, "OFF"), (2, 12, 9, "ON")]:
                snapshot = json.loads(bundle.read(prefix + f"ctest-{index}.json"))
                assert snapshot["cache"]["FORGE_ENABLE_SANITIZERS"] == sanitizer
                receipt = json.loads(bundle.read(prefix + f"command-{command:02d}-ctest.json"))
                assert receipt["returncode"] == 0
                assert f"100% tests passed out of {count}" in receipt["stdout"]
    baseline = json.loads((ROOT / "tests/differential/qualification-baseline.json").read_text())
    active = [c for c in baseline["observation_contracts"] if c.get("active")]
    assert len(active) == 18
    associations = json.loads((ROOT / "tests/differential/qualification-associations.json").read_text())
    active_ids = {c["id"] for c in active}
    affected = [c["id"] for c in associations["observation_contracts"]
                if c["id"] in active_ids and "tests/differential/native.py" in c["sources"]]
    assert len(affected) == 13
    if correction:
        original = json.loads(git("show", HEAD + ":tests/differential/qualification-associations.json"))
        current = {c["id"]: c for c in associations["observation_contracts"]}
        assert all(current[c["id"]] == c for c in original["observation_contracts"])
        transitions = json.loads((HERE / "owner-contract-transitions.json").read_text())
        if args.compound_correction:
            reviewed = "c08443b6c6a1408dc38dcc30eb1bb06318019f6f"
            candidates = json.loads(git("show", reviewed + ":tests/differential/qualification-associations.json"))
            assert all(current[c["id"]] == c for c in candidates["observation_contracts"])
            approved = "de8edfd13ac4f4395387f81ca8573501af150d28"
            intermediate = json.loads(git("show", approved + ":tests/differential/qualification-associations.json"))
            assert all(current[c["id"]] == c for c in intermediate["observation_contracts"])
            transitions = json.loads((HERE / "compound-final-transitions.json").read_text())
            checkpoint = (HERE / transitions["approved_inventory"]).read_bytes()
            assert hashlib.sha256(checkpoint).hexdigest() == transitions["approved_inventory_sha256"]
            prior = json.loads((HERE / "ordinary-48565946312-manifest.json").read_text())
            bundle = prior["archive"]
            receipts.append(archive(bundle["path"], bundle, {k: bundle[k] for k in ("bytes", "sha256")}))
            assert prior["head"] == reviewed and prior["conclusion"] == "failure" and prior["ordinary_gate"] == "failed"
            with zipfile.ZipFile(HERE / bundle["path"]) as retained:
                for role in ("dev", "sanitize"):
                    tree = ET.fromstring(retained.read(f"native-timings-{role}-a1/required-tests.xml"))
                    failed = {t.get("name") for t in tree.findall("testcase") if t.find("failure") is not None}
                    assert len(tree.findall("testcase")) == 79 and len(failed) == 6
                    assert failed == {t["name"] for t in prior["native"][role]["failed"]}
                coverage = json.loads(retained.read("regression-coverage/coverage.json"))
                assert coverage["revision"] == prior["tested_merge"] and coverage["ordinary_gate"] == "failed"
                assert coverage["qualification_acceptance"]["status"] == "failed"
            assert len(transitions["changed_forms"]) == 18
            assert {r["id"] for r in transitions["unchanged_managed"]} == active_ids - set(affected)
            assert {r["to_id"] for r in transitions["transitions"]} == set(affected)
        assert len(transitions["transitions"]) == 13
        for row in transitions["transitions"]:
            for side in ("from", "to"):
                value = current[row[side + "_id"]]
                digest = hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
                assert digest == row[side + "_sha256"]
            for path, digest in current[row["to_id"]]["sources"].items():
                assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, path
    scope = ("historical receipt integrity; corrected owner requires fresh native qualification" if correction
             else "receipt integrity and evidence-only source applicability; not native qualification")
    print(json.dumps({"status": "passed", "scope": scope,
                      "reviewed_source": HEAD, "tested_merge": MERGE,
                      "evidence_parent": FOCUSED, "archives": receipts,
                      "historical_archive_identities_verified": historical,
                      "active_contracts": active, "differential_owner_contracts": affected,
                      "pending_decisions": [] if correction else ["BUILD0D-D01", "BUILD0D-D02", "BUILD0D-D03", "BUILD0D-D04"],
                      "remaining_conditions": (["final ordinary CI", "final publication"] if args.compound_correction else
                                               ["exact successor review", "final ordinary CI", "final publication"] if correction else [])}, indent=2))


if __name__ == "__main__":
    main()
