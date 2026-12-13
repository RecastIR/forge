"""Independent map hashes for the wider review scope. No approved selector changes."""
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

package = Path(os.environ["O"]) / "package"
publication = Path(os.environ["REVIEW"]) / "docs/research/tooling-architecture/tool-r7-q2" / "evidence"
q2 = Path(__file__).resolve().parent
prefix = "docs/research/tooling-architecture/tool-r7-q2a/"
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
assert all(digest(Path(p).read_bytes()) == h for p, h in reviewed.items())
assert all(digest((Path(os.environ["REVIEW"]) / p).read_bytes()) == h for p,h in extra.items())
programs = {prefix + path.name: digest(path.read_bytes()) for path in q2.iterdir()
            if path.name.endswith((".py", ".sh", ".go.txt"))}
assert not (set(programs) & (set(reviewed) | set(extra)))
changes = subprocess.check_output(["git", "diff", "--name-only", os.environ["CAND"], "HEAD"]).decode().splitlines()
changes = [p for p in changes if not p.startswith("docs/research/tooling-architecture/tool-r7-q2/")]
for name in changes:
    if name not in reviewed:
        extra[name] = digest(Path(name).read_bytes())
expanded = reviewed | extra | programs
catalog = json.loads(Path("tests/differential/qualification-associations.json").read_bytes())["observation_contracts"]
contracts = load("qualification.json")["contracts"]
shared = load("prospective.json")["corrected"]
assert len(contracts) == 29 and len(catalog) == 459
links, direct, paths = {}, {}, {}
for row in catalog:
    name = row["id"]
    live = name in contracts
    for p in row["sources"]:
        if p in changes or "profile_ownership" in p or "differential/evidence" in p:
            paths.setdefault(p, {"active": [], "inactive": 0})
            if live:
                paths[p]["active"].append(name)
            else:
                paths[p]["inactive"] += 1
    if live:
        current = {p: digest(Path(p).read_bytes()) for p in row["sources"]}
        direct.update(current)
        contract = contracts[name]
        assert identity(current) == contract["direct"]["combined_sha256"]
        assert identity(current | shared) == contract["prospective"]["combined_sha256"]
        for form in contract["forms"]:
            links.setdefault(form, {})[name] = contract["prospective"]["combined_sha256"]
assert sum(map(len, links.values())) == 36
print(json.dumps(dict(supplement=extra | programs, expanded_count=len(expanded),
    expanded_sha256=identity(expanded), direct_union=direct, relationships=paths, changed_files=changes,
    form_projections={f: dict(contracts=v, sha256=identity(v)) for f,v in links.items()},
    additional_owners={p: digest(Path(p).read_bytes()) for p in changes if p not in shared and p not in direct}),
    sort_keys=True, indent=2))
