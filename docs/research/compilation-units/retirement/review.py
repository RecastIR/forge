"""Independent data checks for the published retirement-only capture.

Run from the repository root with the path to a locally built verifier and
the extracted capture directory. Never launch a retained producer.
"""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


BASE = "d162439b4e30b2feffe8c388c75e24e6527afcff"
ORIGINAL = "afe666e06457added4eb79a376232891ffb9f9ee"
ACCEPTED = "be3c2a73f3fc8895766e481a2ad04c04abb5ba20"
CANDIDATE = "555ef3de9486b372d7be9d2ac2e87e8d45042a28"
PRODUCER = "afe5209af0896f266e1ddb78521cb753bddf045d"
DOCS = "docs/research/compilation-units"


def git(*args):
    return subprocess.check_output(["git", *args])


def digest(data):
    return sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def closure(ref):
    files = git("ls-tree", "-r", "--name-only", ref, "--", "tools/go.mod", "tools/internal/research",
                "tools/compilation-units", DOCS).decode().splitlines()
    return {name: digest(git("show", f"{ref}:{name}")) for name in files if name == "tools/go.mod" or
            (name.endswith(".go") and name.rpartition("/")[0] in ("tools/internal/research", "tools/compilation-units"))
            or (name.endswith(".ll") and name.rpartition("/")[0] == DOCS)}


def identity(inputs):
    return digest("".join(f"{p}\0{inputs[p]}\n" for p in sorted(inputs)).encode())


def audit(directory):
    build = read(directory / "producer/build.json")
    capture = read(directory / "receipt.json")
    prep = read(directory / "producer/receipt.json")
    assert capture["schema"] == "forge-build1-native-mechanism-v4"
    assert capture["status"] == "blocked" and len(capture["experiments"]) == 8
    assert all(row["status"] == "not_run" for row in capture["configurations"])
    assert [row["label"] for row in capture["commands"]] == ["repository-revision"]
    assert [row["label"] for row in prep["commands"]] == [
        "build-revision", "build-tree", "build-source-state", "tool-go", "build-runner"]
    assert build["build_command"] == prep["commands"][-1]
    for row in prep["commands"] + capture["commands"]:
        owner = row["ownership"]
        assert row["streams"] == "retained" and not row["timed_out"] and row["returncode"] == 0
        assert owner["primary"] == "exited" and not owner["cancelled"] and owner["retired"]
        assert 0 < owner["retirement_ns"] <= 1_000_000_000
        pid = owner["pid"]
        zero = {"code": 0, "signal": 0}
        assert pid > 1 and owner["steps"] == [
            {"operation": "acquire"}, {"operation": "observe", "exit": zero},
            {"operation": "members", "members": [pid]}, {"operation": "settle", "exit": zero, "members": [pid]},
            {"operation": "seal"}, {"operation": "reap", "exit": zero}, {"operation": "absent"}, {"operation": "release"}]
    for parent, receipt in ((directory, capture), (directory / "producer", prep)):
        files = {p.relative_to(parent).as_posix(): digest(p.read_bytes())
                 for p in parent.rglob("*") if p.is_file() and p != parent / "receipt.json"}
        assert receipt["retained_files"] == files
    refs = dict(original=ORIGINAL, main=BASE, accepted_tool_r7=ACCEPTED,
                consolidated=CANDIDATE, corrected=PRODUCER)
    maps = {key: closure(ref) for key, ref in refs.items()}
    assert maps["corrected"] == build["sources"] == prep["inputs"] == capture["inputs"]
    assert identity(maps["corrected"]) == build["source_digest"]
    assert build["revision"] == PRODUCER and build["tree"] == git("rev-parse", PRODUCER+"^{tree}").decode().strip()
    assert maps["original"] == maps["main"] and maps["consolidated"] == maps["accepted_tool_r7"]
    baseline = maps["main"]
    changes = {key: sorted(p for p in set(paths) | set(baseline) if paths.get(p) != baseline.get(p))
               for key, paths in maps.items()}
    assert changes["consolidated"] == ["tools/go.mod"]
    assert all(p.startswith("tools/compilation-units/") for p in changes["corrected"])
    queue = json.loads(git("show", BASE+":tests/differential/qualification-associations.json"))["observation_contracts"]
    assert not any(set(row["sources"]) & set(changes["corrected"]) for row in queue)
    protected = DOCS+"/evidence"
    assert git("rev-parse", f"{BASE}:{protected}") == git("rev-parse", f"{PRODUCER}:{protected}")
    return dict(revisions=refs, inventories=maps, source_digests={k: identity(v) for k, v in maps.items()},
                changed_from_main=changes, unchanged_evidence_tree=git("rev-parse", f"{BASE}:{protected}").decode().strip(),
                retained_observation_contracts=len(queue), directly_affected_observation_contracts=[],
                runner_sha256=digest((directory / "producer/runner").read_bytes()),
                receipt_sha256=digest((directory / "receipt.json").read_bytes()))


def sensitivity(verifier, directory):
    outcomes = {}
    for mutation, reason in [
        ("intact", None), ("build-reap", "invalid preparation command build-runner"),
        ("git-settle", "invalid preparation command build-tree"),
        ("manifest-only", "inconsistent preparation receipt"),
        ("preparation-inventory", "inconsistent preparation inventory"),
        ("late-signal", "out-of-order operation"), ("duplicate-reap", "out-of-order operation"),
        ("cancelled", "success contradicts"), ("unstable-stream", "unfinished output"),
        ("missing-false", "missing, aliased"), ("v3-relabel", "unsupported or modified historical")]:
        with tempfile.TemporaryDirectory() as temp:
            dst = Path(temp) / "copy"
            shutil.copytree(directory, dst)
            outer, inner, manifest = dst / "receipt.json", dst / "producer/receipt.json", dst / "producer/build.json"
            report, prep, build = map(read, (outer, inner, manifest))
            row = report["commands"][0]
            steps = row["ownership"]["steps"]
            if mutation == "build-reap":
                build["build_command"]["ownership"]["steps"].pop(5)
                prep["commands"][4] = build["build_command"]
            elif mutation == "git-settle":
                prep["commands"][1]["ownership"]["steps"].pop(3)
            elif mutation == "manifest-only":
                build["build_command"]["ownership"]["retirement_ns"] += 1
            elif mutation == "preparation-inventory":
                del prep["retained_files"]["tool-go.stdout"]
            elif mutation == "late-signal":
                steps.append({"operation": "kill"})
            elif mutation == "duplicate-reap":
                steps.insert(5, steps[5])
            elif mutation == "cancelled":
                row["ownership"]["cancelled"] = True
            elif mutation == "unstable-stream":
                row["streams"] = "partial"
            elif mutation == "missing-false":
                del row["ownership"]["cancelled"]
            elif mutation == "v3-relabel":
                report["schema"] = "forge-build1-native-mechanism-v3"
            if reason is not None:
                # Recompute both inventories and the outer manifest identity.
                manifest.write_text(json.dumps(build))
                data = manifest.read_bytes()
                prep["retained_files"]["build.json"] = digest(data)
                inner.write_text(json.dumps(prep))
                report["producer"]["build_manifest"].update(size=len(data), sha256=digest(data))
                report["retained_files"]["producer/build.json"] = digest(data)
                report["retained_files"]["producer/receipt.json"] = digest(inner.read_bytes())
                outer.write_text(json.dumps(report))
            result = subprocess.run([verifier, "-root", ".", "-verify", dst], capture_output=True,
                                    text=True, timeout=30)
            if reason is None:
                assert result.returncode == 2 and not json.loads(result.stdout)["native_qualified"], result.stderr
            elif result.returncode != 1 or reason not in result.stderr:
                raise RuntimeError(f"{mutation}: {result.returncode} {result.stderr}")
            outcomes[mutation] = dict(exit=result.returncode, diagnostic=result.stderr.strip())
    return outcomes


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    tool, capture = map(Path, sys.argv[1:])
    print(json.dumps(dict(assessment=audit(capture), sensitivity=sensitivity(tool.resolve(), capture)), indent=2))
