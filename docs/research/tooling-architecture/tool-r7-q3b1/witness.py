"""F1 regression witness against the original and corrected implementations.

Build one Go overlay that restores every production source of the shared
owner and the R7 adapter to the original measured revision. Keep the
corrected scripts and the one witness test file. Run the same witness with
and without the overlay. The original must fail at the boundary guard.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TOOLS = ROOT / "tools"
ORIGINAL = "e522ad4ca3a8fabd7061b0346ff932ca1d22822f"
PACKAGES = ("tools/internal/reservedwait", "tools/internal/cteststage")
WITNESS = "tools/internal/cteststage/boundary_test.go"
TEST = "TestQ3b1ExpiryWitness"
MESSAGE = "enclosing boundary ignored"


def check(ok, why):
    if not ok:
        raise ValueError(why)


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def listed(rev):
    # Direct package members only. The testkit stays corrected on purpose.
    names = git("ls-tree", "--name-only", rev, "--", *(p + "/" for p in PACKAGES)).decode().splitlines()
    return {p for p in names if p.endswith(".go")}


def main(out):
    check(not git("status", "--porcelain", "--untracked-files=all", "--", "tools").strip(), "dirty tooling")
    head = git("rev-parse", "HEAD").decode().strip()
    old, new = listed(ORIGINAL), listed("HEAD")
    replace, restored = {}, {}
    for path in sorted(old | new):
        if path == WITNESS:
            continue
        test = path.endswith("_test.go")
        before = git("show", f"{ORIGINAL}:{path}") if path in old else None
        after = (ROOT / path).read_bytes() if path in new else None
        if before == after:
            continue
        if test or before is None:
            replace[str(ROOT / path)] = ""
            restored[path] = None
            continue
        copy = out / "original" / path
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(before)
        replace[str(ROOT / path)] = str(copy)
        restored[path] = sha(before)
    check(WITNESS in new and WITNESS not in old, "witness file")
    # Every original production source is now effective under the overlay.
    for path in old:
        if not path.endswith("_test.go"):
            source = Path(replace.get(str(ROOT / path), ROOT / path))
            check(sha(source.read_bytes()) == sha(git("show", f"{ORIGINAL}:{path}")), "restoration " + path)
    overlay = out / "overlay.json"
    overlay.write_text(json.dumps({"Replace": replace}, sort_keys=True))
    result = dict(original=ORIGINAL, revision=head, witness=WITNESS, witness_sha256=sha((ROOT / WITNESS).read_bytes()),
                  testkit_sha256=sha((TOOLS / "internal/reservedwait/testkit/script.go").read_bytes()),
                  restored=restored, runs={})
    for label in ("corrected", "original"):
        cmd = ["go", "test", "-mod=vendor", "-buildvcs=false", "-p=1", "-parallel=1", "-count=1", "-v",
               "-run", "^" + TEST + "$"]
        if label == "original":
            cmd.append("-overlay=" + str(overlay))
        cmd.append("./internal/cteststage")
        run = subprocess.run(cmd, cwd=TOOLS, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        log = run.stdout.replace(str(out), "$OUT").replace(str(ROOT), "$ROOT")
        result["runs"][label] = dict(command=[a.replace(str(out), "$OUT") for a in cmd], exit=run.returncode, log=log)
        failed = label == "original"
        marker = "--- " + ("FAIL" if failed else "PASS") + ": " + TEST + " ("
        check(run.returncode == int(failed) and marker in log and "panic:" not in log and "[build failed]" not in log
              and "--- SKIP:" not in log and (not failed or MESSAGE in log), label + " witness " + log)
    (out / "witness.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
