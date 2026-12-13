"""Independent map hashes for the wider review scope. No approved selector changes."""
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

package = Path(os.environ["O"]) / "package"
publication = Path(os.environ["Q1"]) / "evidence"
q1 = Path(__file__).resolve().parent
prefix = "docs/research/tooling-architecture/tool-r7-q1a/"
assert subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip() == os.environ["WORKER_REV"]


def digest(data):
    return sha256(data).hexdigest()


def identity(mapping):
    return digest(json.dumps(mapping, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode())


def load(name):
    return json.loads((package / name).read_bytes())


prior = json.loads((publication / "review.json").read_bytes())
previous = json.loads(gzip.decompress((publication / "membership.json.gz").read_bytes()))["reviewed"]
reviewed = load("membership.json")["reviewed"]
extra = prior["supplement"]
assert identity(previous | extra) == prior["expanded_sha256"] and len(previous | extra) == prior["expanded_count"]
assert all(digest(Path(p).read_bytes()) == h for p, h in (reviewed | extra).items())
programs = {prefix + path.name: digest(path.read_bytes()) for path in q1.iterdir()
            if path.name.endswith((".py", ".sh", ".go.txt"))}
assert not (set(programs) & (set(reviewed) | set(extra)))
expanded = reviewed | extra | programs
pilot = "tests/integration/test_trial_owner.py"
projection = load("prospective.json")
shared = projection["corrected"]
assert pilot not in shared and identity(shared) == projection["shared"]["combined_sha256"]
wider = shared | {pilot: reviewed[pilot]}
contracts = load("qualification.json")["contracts"]
catalog = json.loads(Path("tests/differential/qualification-associations.json").read_bytes())
changed = set(load("bindings.json")["sets"]["reviewed"]["delta"])
direct, coverage, supplemental = set(), {}, {}
for record in catalog["observation_contracts"]:
    name = record["id"]
    selected = record["sources"]
    for path in changed.intersection(selected):
        coverage.setdefault(path, [0, 0])[int(name in contracts)] += 1
    if name not in contracts:
        continue
    direct.update(selected)
    current = {p: digest(Path(p).read_bytes()) for p in selected}
    assert identity(current) == contracts[name]["direct"]["combined_sha256"]
    assert identity(shared | current) == contracts[name]["prospective"]["combined_sha256"]
    assert pilot not in current
    assert set(contracts[name]["direct"]["delta"]) == {"tests/integration/test_qualify_native_ctest.py",
                                                       "tools/qualify-native-ctest.py"}
    assert set(contracts[name]["prospective"]["delta"]) == changed - {pilot}
    prior_projection = prior["wider_prospective"][name]
    assert identity(wider | current) != prior_projection["sha256"]
    supplemental[name] = dict(previous=prior_projection, count=len(wider | current), sha256=identity(wider | current))
assert set(contracts) == set(supplemental)
print(json.dumps(dict(supplement=extra | programs, expanded_count=len(expanded), expanded_sha256=identity(expanded),
                      direct_union=len(direct), direct_changes_inactive_active=coverage,
                      wider_shared_count=len(wider), wider_shared_sha256=identity(wider),
                      extra_control=pilot, wider_prospective=supplemental), sort_keys=True, indent=2))
