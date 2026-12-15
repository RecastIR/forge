"""V.0a artifact bindings. Inherited modules are the original V.0 sources."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
V0 = HERE.parent / "tool-r7-q3b-v0"
sys.path.insert(0, str(V0))
import bindings
from bindings import ROOT, git, load, require, sha

REVIEW = "9912b01f9a215dc49e06db178825892c685b294d"
MEASURED = "b8770339e685f9270cfced81d648f810af3a6009"
FREEZE = "a59ca7c431ed5cdadce9677629d4bc5c9462e1fe"
# The replaced V.0a publication and the amendment expectations that follow it.
REPLACED = "1f32a7765b160dfcaf0bb3b16dded524c77a6fd4"
AMENDMENT = "5329363eb26dd05b3540d30faa468da9a577d63a"
HISTORY = "700b679a1907d79076ac0538fbeb7c4e20143a0f"
BUNDLE = V0 / "evidence/bundle"


def original(ref, path):
    return git("show", ref + ":" + str(path.relative_to(ROOT)))


def attest():
    bindings.verify_pins()
    for obj, want in ((MEASURED + "^", bindings.FREEZE), (REVIEW + "^", MEASURED),
                      (REVIEW + "^{tree}", "f6a141b42eb72724fb242f8517d3d4c93d346dd2"),
                      (FREEZE + "^", REVIEW)):
        require(git("rev-parse", obj).decode().strip() == want, "V.0 lineage")
    require(git("rev-parse", AMENDMENT + "^").decode().strip() == REPLACED, "V.0a lineage")
    git("merge-base", "--is-ancestor", FREEZE, REPLACED)
    git("merge-base", "--is-ancestor", AMENDMENT, "HEAD")
    git("merge-base", "--is-ancestor", HISTORY, bindings.SUBJECT)
    for name in ("contract.md", "mutations.tsv"):
        require((HERE/name).read_bytes() == original(FREEZE, HERE/name), "changed V.0a contract")
    for name in ("continuity.md", "continuity.tsv"):
        require((HERE/name).read_bytes() == original(AMENDMENT, HERE/name), "changed amendment")
    require(not git("diff", "--name-only", REVIEW, "--", str(V0.relative_to(ROOT))), "V.0 drift")
    require(not git("diff", "--name-only", MEASURED, REVIEW, "--",
                    *(str(p.relative_to(ROOT)) for p in V0.iterdir() if p.suffix in (".py", ".txt"))),
            "V.0 verifier drift")
    manifests = {}
    for ref, directory, count in ((REVIEW, V0, 43), (HISTORY, V0.parent/"tool-r7-q3b", 42),
                                  (bindings.PUBLICATION, bindings.PRIOR.parent, 33),
                                  (bindings.ACCEPTED, bindings.PRIOR.parent, 33), (REPLACED, HERE, 41)):
        raw = original(ref, directory/"SHA256SUMS")
        seen = set()
        for line in raw.decode().splitlines():
            digest, name = line.split("  ")
            name = name.removeprefix("./")
            require(sha(original(ref, directory/name)) == digest, "historical checksum " + name)
            seen.add(name)
        require(len(seen) == len(raw.splitlines()) == count, "checksum total")
        manifests[ref] = dict(count=count, sha256=sha(raw))
    return manifests


def pins():
    files = ("contract.md", "mutations.tsv", "continuity.md", "continuity.tsv", "baseline.py", "record.py",
             "ctest.go.txt", "uncapped.py", "replay.py", "operations.py", "adverse.py", "verify.py")
    return dict(freeze=FREEZE, amendment=AMENDMENT, replaced=REPLACED, reviewed=REVIEW, measured_v0=MEASURED,
                sources={k: sha((HERE/k).read_bytes()) for k in files},
                inherited=sha((V0/"SHA256SUMS").read_bytes()))


if __name__ == "__main__":
    output = Path(sys.argv[1])
    bindings.save(output/"history.json", attest())
    bindings.stage(output)
