"""Q3b.1 regression witnesses. Each shows the defect before and not after.

F1: build one Go overlay that restores every production source of the
shared owner and the R7 adapter to the original measured revision. Keep the
corrected scripts and the one witness test file. Run the same witness with
and without the overlay. The original must fail at the boundary guard.

F6: remove the settlement guard before admission. The settlement test of the
earlier Q3b.1 measurement still passes. The current test fails.

F5 (--reader FOLDER): the earlier Q3b.1 reader accepts the named lifecycle
contradictions of the frozen catalogue. The current reader rejects them.
"""
import hashlib
import importlib.util
import json
import subprocess
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TOOLS = ROOT / "tools"
ORIGINAL = "e522ad4ca3a8fabd7061b0346ff932ca1d22822f"
PACKAGES = ("tools/internal/reservedwait", "tools/internal/cteststage")
WITNESS = "tools/internal/cteststage/boundary_test.go"
TEST = "TestQ3b1ExpiryWitness"
MESSAGE = "enclosing boundary ignored"
# The earlier Q3b.1 measurement, before the F5 and F6 corrections.
PRIOR = "d57e97664733b7e38f62697f30a04ea5d1c4fb1f"
LIVE = "tools/internal/cteststage/live.go"
SETTLEMENT = "tools/internal/cteststage/retirement_test.go"
GUARD = ("r.Execution.Exit == nil || !r.Execution.settled() || ctx.Err()", "r.Execution.Exit == nil || ctx.Err()")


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
    result["settlement"] = settlement(out)
    (out / "witness.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")


def settlement(out):
    source = (ROOT / LIVE).read_bytes().decode()
    check(source.count(GUARD[0]) == 1, "settlement guard")
    folder = out / "settlement"
    folder.mkdir()
    mutant = folder / "live.go"
    mutant.write_text(source.replace(GUARD[0], GUARD[1]))
    prior = folder / "retirement_test.go"
    prior.write_bytes(git("show", f"{PRIOR}:{SETTLEMENT}"))
    result = dict(prior=PRIOR, live_sha256=sha(source.encode()), mutant_sha256=sha(mutant.read_bytes()),
                  prior_test_sha256=sha(prior.read_bytes()), test_sha256=sha((ROOT / SETTLEMENT).read_bytes()), runs={})
    for label, replace in (("prior test", {LIVE: mutant, SETTLEMENT: prior}), ("current test", {LIVE: mutant})):
        overlay = folder / (label.split()[0] + ".json")
        overlay.write_text(json.dumps({"Replace": {str(ROOT / k): str(v) for k, v in replace.items()}}, sort_keys=True))
        cmd = ["go", "test", "-mod=vendor", "-buildvcs=false", "-p=1", "-parallel=1", "-count=1", "-v",
               "-run", "^TestQ3b1Settlement$/^C05-persistent$", "-overlay=" + str(overlay), "./internal/cteststage"]
        run = subprocess.run(cmd, cwd=TOOLS, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        log = run.stdout.replace(str(out), "$OUT").replace(str(ROOT), "$ROOT")
        result["runs"][label] = dict(command=[a.replace(str(out), "$OUT") for a in cmd], exit=run.returncode, log=log)
        failed = label == "current test"
        marker = "--- " + ("FAIL" if failed else "PASS") + ": TestQ3b1Settlement/C05-persistent ("
        check(run.returncode == int(failed) and marker in log and "panic:" not in log and "[build failed]" not in log
              and "--- SKIP:" not in log and (not failed or "unsettled admission" in log), label + " settlement " + log)
    return result


def reader(out, folder):
    # Load the earlier reader from Git, rooted at this directory so it reads
    # the same frozen tables. Nothing is written for it.
    path = "docs/research/tooling-architecture/tool-r7-q3b1/reader.py"
    prior = types.ModuleType("prior_reader")
    prior.__file__ = str(HERE / "reader.py")
    blob = git("show", f"{PRIOR}:{path}")
    exec(compile(blob, f"{PRIOR}:{path}", "exec"), prior.__dict__)
    spec = importlib.util.spec_from_file_location("current_reader", HERE / "reader.py")
    current = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(current)
    expected = {r[0]: r for r in (l.split("\t") for l in (HERE / "expected.tsv").read_text().splitlines()[1:])}
    rows = {r["Case"]: r for r in current.read(folder / "R7.json")}
    result = dict(prior=PRIOR, prior_sha256=sha(blob), current_sha256=sha((HERE / "reader.py").read_bytes()),
                  observations_sha256=sha((folder / "R7.json").read_bytes()), controls={})
    families = ("boundary-failure", "pre-start", "consumed", "absence", "waited", "launched")
    named = [c for c in current.catalogue() if c[2] not in families]
    check(len(named) == 4, "named controls")
    for control in named:
        row = rows[control[2]]
        prior.verify("R7", row, expected[control[2]])
        current.verify("R7", row, expected[control[2]])
        for label, calls, _ in current.variants(control, row):
            changed = json.loads(json.dumps(row))
            changed["Operations"] = calls
            prior.verify("R7", changed, expected[control[2]])
            try:
                current.verify("R7", changed, expected[control[2]])
            except (ValueError, KeyError) as error:
                result["controls"][label] = dict(case=control[2], calls=calls, prior="accepted", current=str(error))
            else:
                raise ValueError("current reader accepted " + label)
    (out / "reader-witness.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    if sys.argv[2:3] == ["--reader"]:
        reader(Path(sys.argv[1]), Path(sys.argv[3]))
    else:
        check(len(sys.argv) == 2, "usage")
        main(Path(sys.argv[1]))
