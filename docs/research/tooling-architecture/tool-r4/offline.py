"""Independent offline replay. No provisioner or approval generation."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
R2 = Path(os.environ["R2"]).resolve()
H = Path(os.environ["H"]).resolve()
C = Path(os.environ["C"]).resolve()
OLD = R2 / HERE.parent.relative_to(ROOT) / "tool-r2"
CONTRACT = "5bb3ea884a6e20295ceacd4d89c17eae0299d6500446c75354186151c04b6465"
R2_PIN = "d9d34680da8c74ba06130c940926340472c2a4ad"
H_PIN = "00e7906d8ec7bc1a27661a16a4cc4ddbbdb7e6ec"


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root)


for repo, pin in ((R2, R2_PIN), (H, H_PIN)):
    if git(repo, "rev-parse", "HEAD").decode().strip() != pin:
        raise ValueError(repo)
    git(repo, "diff", "--exit-code", "HEAD")

sys.path.insert(0, str(OLD))
import offline as reviewed
import diagnostics
from lab import current
from offline import v2

same = current.same
digest = current.digest


def identity(data):
    return digest(v2.encoded(data))


LOCAL = ("ctestinput", "ctestadmission")
if os.getenv("R5_STAGE") == "1":
    LOCAL += ("ctestpublish", "cteststage")


def discover(driver, work, contract, root):
    # Reuse the pinned compiler-discovery assertions, extending only the
    # local allowlist and the root used to resolve the candidate's files.
    targets = {}
    original = reviewed.ROOT, reviewed.TOOLS, reviewed.LOCAL
    try:
        for target, expected in contract["targets"].items():
            env = v2.go_environment(driver, *target.split("/"), work / "cache", work)
            settings = {k: v for k, v in env.items()
                        if k.startswith("GO") and k not in ("GOROOT", "GOCACHE", "GOTMPDIR")}
            same(settings, expected["settings"])
            reviewed.ROOT, reviewed.TOOLS, reviewed.LOCAL = original
            before = reviewed.discover(driver, env)
            same(before, expected["discovery"])
            reviewed.ROOT, reviewed.TOOLS = root, root / "tools"
            reviewed.LOCAL = original[2] | {v2.MODULE + "/internal/" + p for p in LOCAL}
            after = reviewed.discover(driver, env)
            for name in reviewed.EXTERNAL:
                same(after["packages"][name], before["packages"][name])
            selected = {}
            for row in after["packages"].values():
                for names in row["selected"].values():
                    for name in names:
                        path = row["directory"] + "/" + name
                        selected[path] = v2.sha256(root / path)
            targets[target] = dict(settings=settings, standard=after["standard"], packages=after["packages"],
                                   selected=selected, discovery_sha256=identity(after))
    finally:
        reviewed.ROOT, reviewed.TOOLS, reviewed.LOCAL = original
    return targets


def replay(work, root, build):
    reference = json.loads(Path(os.environ["HISTORY"]).read_bytes())
    old = H / "build/tools/bin/ctest-junit"
    same(v2.sha256(old), reference["original"]["binary"])
    same(reference["pin"], H_PIN)
    history = json.loads((OLD / "results/historical.json").read_bytes())
    same(reference["original"]["comparison"], history["original"]["comparison"])
    selection = H / v2.SELECTION
    same(v2.sha256(selection), history["selection"])
    same(len(json.loads(selection.read_bytes())["native"]), 54)
    # Change only the embedded data in this disposable source snapshot.
    shutil.copyfile(selection, root / v2.SELECTION)
    worker = build("historical")
    record, inventory = work / "compare.json", work / "inventory.json"
    comparator = H / HERE.parent.relative_to(ROOT) / "junit-policy/compare.py"
    log = subprocess.check_output([sys.executable, "-B", comparator, "--binary", worker,
                                   "--record", record, "--inventory-record", inventory], cwd=H, text=True)
    main, ledger = (json.loads(p.read_bytes()) for p in (record, inventory))
    result = dict(binary=v2.sha256(worker), comparison=v2.sha256(record), prior=main["prior"],
                  additional=len(main["controls"]), frozen=len(main["frozen"]), retained=len(main["a1_cpu2"]),
                  inventory=len(ledger["inventory_and_precedence"]), lazy=len(ledger["lazy"]))
    same(ledger["candidate_binary_sha256"], result["binary"])
    same(result, reference["original"] | {"binary": result["binary"]})
    same([result[k] for k in ("frozen", "additional", "retained", "inventory", "lazy")], [53, 87, 3, 34, 14])
    return dict(selection=v2.sha256(selection), pin=H_PIN, original=reference["original"], combined=result,
                comparator=log.splitlines())


def run(work):
    same(reviewed.ROOT, R2)
    same(v2.sha256(reviewed.CONTRACT), CONTRACT)
    same(v2.sha256(HERE.parent / "tool-r2/contract.json"), CONTRACT)
    contract = json.loads(reviewed.CONTRACT.read_bytes())
    reviewed.check_files(R2, contract["files"])
    same(reviewed.authenticate(Path(os.environ["MODULE_CACHE"]), contract["files"]), contract["module"]["archive_sha256"])
    driver, native = v2.selected_go(), v2.native_target()
    pin, distribution = v2.release(*native)
    same(pin, contract["toolchain"])
    archive = Path(os.environ["GO_ARCHIVE"])
    same(v2.sha256(archive), distribution["archive_sha256"])
    same(v2.archive_identity(archive), distribution)
    v2.verify_go(driver, pin, distribution, *native)
    env = v2.go_environment(driver, *native, work / "cache", work)
    revision = git(ROOT, "rev-parse", os.environ.get("WORKER_REV", "HEAD") + "^{commit}").decode().strip()
    root = work / "candidate"
    root.mkdir()
    inputs = ["tools/" + name for name in ("go.mod", "go.sum", "vendor", "ctest-junit", "internal/ctestreport")]
    inputs += ["tools/internal/" + package for package in LOCAL]
    with tarfile.open(fileobj=io.BytesIO(git(ROOT, "archive", revision, "--", *inputs))) as snapshot:
        snapshot.extractall(root, filter="data")
    files = reviewed.inventory(root)

    def pinned(path):
        return path.startswith("tools/vendor/") or path in ("tools/go.mod", "tools/go.sum",
                                                           "tools/internal/ctestreport/profile.go", v2.SELECTION)

    same({k: v for k, v in files.items() if pinned(k)}, {k: v for k, v in contract["files"].items() if pinned(k)})
    same(contract["flags"], reviewed.FLAGS)
    targets = discover(driver, work, contract, root)

    def build(name):
        binary = work / name
        subprocess.run([driver, "build", *reviewed.FLAGS, "-o", binary, "./ctest-junit"],
                       cwd=root / "tools", env=env, check=True)
        same(subprocess.check_output([binary, "--provisioning-selection-sha256"], env=env).decode().strip(),
             v2.sha256(root / v2.SELECTION))
        return binary

    binary = build("combined")
    same(v2.sha256(binary), v2.sha256(build("cached")))
    metadata = subprocess.check_output([driver, "version", "-m", binary], env=env, text=True).splitlines()
    same([line.strip().split() for line in metadata if line.startswith("\tdep\t")],
         [["dep", reviewed.MODULE, reviewed.VERSION]])
    old = C / "build/tools/bin/ctest-junit"
    same(subprocess.check_output([old, "--provisioning-selection-sha256"]).decode().strip(), v2.sha256(C / v2.SELECTION))
    observed = {}
    diagnostics.save = lambda label, data: observed.update({label: data})
    with redirect_stdout(sys.stderr):
        diagnostics.check(work / "probe.xml", old, binary)
    checks = observed["diagnostics"]
    same(len(checks["checks"]), 100)
    same(checks["checks"], json.loads((OLD / "results/diagnostics.json").read_bytes())["checks"])
    return dict(revision=revision, contract=CONTRACT, reviewed=R2_PIN, driver=distribution,
                module=contract["module"], flags=reviewed.FLAGS, targets=targets, executable=v2.sha256(binary),
                linked=metadata[1:], diagnostics=dict(original=v2.sha256(old), expat=checks["expat"], count=100,
                                                    checks_sha256=identity(checks["checks"])),
                historical=replay(work, root, build))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(run(Path(tmp).resolve()), indent=1, sort_keys=True))
