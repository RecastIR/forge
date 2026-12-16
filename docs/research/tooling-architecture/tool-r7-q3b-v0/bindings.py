"""Resolve the subject from immutable Git objects. Never run archived programs."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = "482f269d84f4a676a0ca1b2a531c671f6e13fdec"
SUBJECT = "ee9d89036ab510ec8feef4126ee03a48e2023c45"
TREE = "41050eff2967d2501e2a7b92a266f37505d287bb"
TOOLS = "420390d74adf0fa96dd39063a5c7e6bd32883368"
PUBLICATION = "e2982904742d660f5f4e4eb1d11072d81c6ea733"
ACCEPTED = "13e6b9766b01d4a0215b8877132ceae72e4295a1"
FREEZE = "b794e294ef4541e8e5853b91f02d226485bb17a5"
PRIOR = HERE.parent / "tool-r7-q3b1/evidence"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "duplicate key")
    return dict(pairs)


def load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def save(path, data):
    path.write_text(json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n")


def digest(obj):
    return sha(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode())


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def verify_pins():
    for a, b in zip((BASE, SUBJECT, PUBLICATION, ACCEPTED, FREEZE),
                    (SUBJECT, PUBLICATION, ACCEPTED, FREEZE, "HEAD")):
        git("merge-base", "--is-ancestor", a, b)
    for ref, want in ((SUBJECT+"^{tree}", TREE), (SUBJECT+":tools", TOOLS),
                      (PUBLICATION+"^", SUBJECT), (ACCEPTED+"^", PUBLICATION), (FREEZE+"^", ACCEPTED)):
        require(git("rev-parse", ref).decode().strip() == want, "revision binding")
    require(not git("diff", "--name-only", SUBJECT, "HEAD", "--", "tools", ".github",
                    "docs/research/compilation-units"), "subject drift")
    prior = "docs/research/tooling-architecture/"
    for path in ("tool-r7-q3b/", "tool-r7-q3b1/", "tool-r7-q4a/validate.py"):
        require(not git("diff", "--name-only", ACCEPTED, "--", prior+path), "historical drift")
    frozen = HERE/"inputs.sha256"
    require(frozen.read_bytes() == git("show", FREEZE+":"+str(frozen.relative_to(ROOT))), "freeze manifest")
    for line in frozen.read_text().splitlines():
        expected, name = line.split("  ")
        require(sha((ROOT/name).read_bytes()) == expected == sha(git("show", FREEZE+":"+name)), name)
    impact = PRIOR/"impact.json"
    require(impact.read_bytes() == git("show", PUBLICATION+":"+str(impact.relative_to(ROOT))), "publication")
    binds = load(impact)
    require([binds[k] for k in ("base", "revision", "tree", "tools_tree")] ==
            [BASE, SUBJECT, TREE, TOOLS], "impact pins")
    return binds


def selected(cwd, pkg):
    fmt = '{{if not .Standard}}{{.Dir}} {{join .GoFiles " "}} {{join .EmbedFiles " "}}{{end}}'
    rows = subprocess.check_output(["go", "list", "-deps", "-mod=vendor", "-p=1",
                                    "-buildvcs=false", "-f", fmt, pkg], cwd=cwd, text=True)
    return {str((Path(folder)/name).relative_to(cwd.parent)): sha((Path(folder)/name).read_bytes())
            for folder, *names in map(str.split, rows.splitlines()) for name in names}


def stage(root):
    impact = verify_pins()
    prior = module(HERE.parent/"tool-r7-q3b/impact.py")
    _, maps, _, _ = prior.reconstruct()
    build = prior.history.sources(SUBJECT, shared=True)
    require(build == load(PRIOR/"snapshot.json")["Sources"] and
            prior.history.digest(build) == impact["build_sha256"], "BUILD inputs")
    target = root/"subject"
    target.mkdir()
    raw = git("archive", SUBJECT, "tools", *[k for k in build if k.endswith(".ll")])
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tar:
        for entry in tar:
            if entry.isdir():
                continue
            require(entry.isfile() and ".." not in Path(entry.name).parts and
                    not Path(entry.name).is_absolute(), "source member")
            path = target/entry.name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(tar.extractfile(entry).read())
    tools = target/"tools"
    require(all(sha((target/k).read_bytes()) == v for k, v in build.items()), "snapshot")
    launcher = {k: sha((target/k).read_bytes()) for k in maps["launcher"]}
    launcher["tools/go.mod"] = sha(b"module github.com/RecastIR/forge/tools\n\ngo 1.27\n\ntoolchain go1.27.4\n")
    actual = {"compilation-units": build, "launcher": launcher,
              "bootstrap": selected(tools, "./ctest-session"),
              "worker/darwin/arm64": selected(tools, "./ctest-junit"),
              "runner/darwin": selected(tools, "./compilation-units")}
    for key, files in actual.items():
        selection = impact["selections"][key]
        require(len(files) == selection["after"] and digest(files) == selection["after_sha256"], key)
        require(all((target/k).is_file() for k in files), "absent input")
    require(set(actual["runner/darwin"]) <= set(build), "unstaged runner dependency")
    save(root/"maps.json", actual)
    # Stage three non-executable data copies for the private preparation validator.
    # Recreate them before the repeat so no mutation becomes a new baseline.
    require(prior.history.r7() == load(PRIOR/"history.json")["R7"], "historical R7 replay")
    history = prior.history.load("retirement-f1")
    prior.history.replay("retirement-f1", history)
    for path, data in history[0].items():
        if not path.startswith("producer/"):
            continue
        name = Path(path.removeprefix("producer/"))
        require(not name.is_absolute() and ".." not in name.parts, "retained path")
        output = root/"archive/intact"/name
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)
        output.chmod(0o600)


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
