"""Private L1 and L2 worker. No live staging, provisioning or Go entry point."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import suite
from facts import POLICY, SCHEDULE, V0, V0A
from bindings import ROOT, SUBJECT, digest, git, load, require, save, sha

V0C = HERE.parent / "tool-r7-q3b-v0c"
sys.path.insert(0, str(V0C))
import challenge
import baseline
import record
import replay

START = "2e4761fa9b78357da12b8a631d75b418fe97d220"
FREEZE = "06b9261b8d61dda92841377bb783161e7fdc6938"


def pins():
    require(git("rev-parse", FREEZE + "^", START + "^{tree}").decode().split()
            == [START, "ca3ffbb02bae32f311870d23d66b375c63306827"], "starting head")
    git("merge-base", "--is-ancestor", FREEZE, "HEAD")
    changed = git("diff", "--name-only", START, "HEAD").decode().splitlines()
    require(changed and all(path.startswith(str(HERE.relative_to(ROOT)) + "/") for path in changed),
            "V.0d scope")
    git("diff", "--check", START, "HEAD")
    frozen = ("contract.md", "policy.json", "cases.tsv", "challenges.tsv")
    for name in frozen:
        require((HERE / name).read_bytes() == baseline.original(FREEZE, HERE / name), "freeze " + name)
    files = {p.name: sha(p.read_bytes()) for p in sorted(HERE.glob("*.py"))}
    for file in (V0, V0A, V0C):
        manifest = file / "SHA256SUMS"
        require(manifest.read_bytes() == baseline.original(START, manifest), "historical manifest")
        for line in manifest.read_text().splitlines():
            expected, name = line.split("  ")
            require(sha((file / name).read_bytes()) == expected, "historical checksum " + name)
    print("L1 lineage, scope, whitespace, frozen contract, V.0/V.0a/V.0c checksums", flush=True)
    return dict(start=START, freeze=FREEZE, policy=digest(POLICY), sources=files,
                historical={p.name: sha((p / "SHA256SUMS").read_bytes()) for p in (V0, V0A, V0C)})


def source_maps(bundle):
    sources = load(bundle / "sources.json")
    replay.v0.producers(sources)
    maps = sources["maps"]
    # Check retained selections against measured blobs, including the
    # minimal module generated in memory by the V.0 launcher recipe.
    blobs = {}
    for name, entries in maps.items():
        for path, expected in entries.items():
            if (name, path) == ("launcher", "tools/go.mod"):
                data = b"module github.com/RecastIR/forge/tools\n\ngo 1.27\n\ntoolchain go1.27.4\n"
            else:
                if path not in blobs:
                    blobs[path] = git("show", SUBJECT + ":" + path)
                data = blobs[path]
            require(sha(data) == expected, name + "/" + path)
    return maps


def integration(root):
    # Verify the retained V.0a bytes before touching either private copy.
    stage = challenge.stage(root)
    bundle = root / "bundle"
    maps = source_maps(bundle)
    save(root / "maps.json", maps)
    rebuilt = root / "rebuilt"
    rebuilt.mkdir()
    record.record(rebuilt)
    expected = {"schedule.json", "sources.json", "outside.json", "amendment.json",
                "BUILD.in", "shared.in", "R7.in"}
    require({p.name for p in rebuilt.iterdir()} == expected, "regenerated inventory")
    for name in expected:
        require((rebuilt / name).read_bytes() == (bundle / name).read_bytes(), "record drift " + name)
    require(load(rebuilt / "schedule.json") == SCHEDULE, "retained schedule")
    print("L2 five subject maps and seven regenerated recording files matched", flush=True)

    for sidecar, mode, reference in (("full-first", "full", "bundle/verdict.json"),
                                     ("controls", "controls", "controls.json")):
        replay.validate(bundle, mode, root / "identities" / (sidecar + ".json"))
        require((bundle / "verdict.json").read_bytes() == (V0A / "evidence" / reference).read_bytes(),
                "readback drift " + mode)
    verdict = load(bundle / "verdict.json")
    require(verdict["controls"]["count"] == 1564 and verdict["live_credit"] == 0, "control coverage")
    print("L2 V.0a full and controls readback matched, 1564 expected rejections", flush=True)
    return dict(inputs=digest(stage["inputs"]), maps={k: len(v) for k, v in maps.items()},
                recording={name: sha((rebuilt / name).read_bytes()) for name in expected},
                controls_sha256=sha((bundle / "verdict.json").read_bytes()),
                controls=verdict["controls"]["count"], cases=verdict["cases"],
                invocations=verdict["invocations"])


if __name__ == "__main__":
    out = Path(sys.argv[1])
    bindings = pins()
    focused = suite.run(out)
    combined = integration(out)
    save(out / "verdict.json", dict(bindings=bindings, focused=focused, combined=combined))
