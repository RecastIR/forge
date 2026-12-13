"""Observe ordinary and managed competitors before they can touch a private build."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile

import lab
from live_corpus import write


def snapshot(root):
    return {str(p.relative_to(root)): (p.lstat().st_ino, p.lstat().st_mtime_ns,
                                      lab.digest(p) if p.is_file() else None)
            for p in [root, *root.rglob("*")]}


def campaign(area):
    repo, root, env = first = lab.create(area / "first", lab.fixtures.PRESETS)
    second = lab.create(area / "second", ["dev"])
    worker = lab.OUT / "worker"
    rows = {}

    def blocked(label, command, directory=repo, data=b"", expected="Managed or unsettled build", **extra):
        before = snapshot(root)
        p = subprocess.run(command, cwd=directory, env=env | extra, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, input=data, timeout=15)
        assert p.returncode and expected.encode() in p.stderr, (label, p.returncode, p.stderr[-500:])
        assert before == snapshot(root)
        rows[label] = dict(exit=p.returncode, diagnostic=expected, unchanged=True)

    def retry(label, work=first, change=None, **extra):
        before = snapshot(root), snapshot(second[1])
        job = area / ("attempt-" + label)
        code, row = lab.run([worker], work, job, env=extra, adjust=change)
        assert code and not row.get("Registration", {}).get("PID") and not row.get("Execution", {}).get("PID")
        assert before == (snapshot(root), snapshot(second[1])), label
        rows[label] = dict(exit=code, diagnostic=(job / "stderr").read_text()[-300:], unchanged=True)

    for preset in lab.fixtures.PRESETS:
        build = root / preset
        for target in ("configure", "build", "test", "fixtures", "clean", "provision", "update-lock"):
            blocked(f"ordinary-{preset}-{target}", ["make", target, "PRESET="+preset], CACHE_ONLY="1")
        blocked("exact-"+preset, ["make", "test"], BUILD_DIR=str(build))
        blocked("shell-"+preset, ["sh", lab.TREE / "tools/test-forge.sh",
                                  "--native-"+("presets" if preset == "release" else preset)],
                directory=lab.TREE, FORGE_XCODE_PROVISION="failure")
    blocked("sanitize", ["make", "sanitize"])
    blocked("external-lint", ["make", "lint"], BUILD_ROOT=str(area / "ordinary"),
            LINT_DATABASE=str(root / "dev/compile_commands.json"))
    blocked("reprovision", ["make", "provision-managed", "PRESET=dev"],
            data=(sha256(("fixture/" + lab.keys[root]).encode()).hexdigest()+"\n").encode(),
            FORGE_CTEST_REVISION=lab.revision(lab.TREE), expected="File exists")
    blocked("foreign-key", ["make", "provision-managed", "PRESET=dev"], data=b"0"*64+b"\n",
            FORGE_CTEST_REVISION=lab.revision(lab.TREE), expected="Foreign managed configuration")
    retry("wrong-owner", change=lambda args, spec: spec.update(ManagedKey="1"*64))
    retry("changed-run", change=lambda args, spec: spec["Environment"].update(FORGE_TEST_RUN_ID="different"))
    retry("changed-revision", change=lambda args, spec: args.__setitem__(8, "0"*40))
    alias = area / "aliased"
    alias.symlink_to(root / "dev")
    blocked("alias", ["make", "clean"], BUILD_DIR=str(alias))
    for name in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY", "FORGE_MEMORY_EVENT_EVIDENCE"):
        retry("borrowed-"+name, second, **{name: str(root / "dev/receipt")})
    retry("borrowed-alias", second, GITHUB_OUTPUT=str(alias / "receipt"))
    # A genuine production-domain reservation cannot be used for a fixture call.
    fixture = area / "domain/source"
    lab.fixtures.stage(lab.MAIN, fixture)
    for path in ("Makefile", "cmake/workflow.py", "cmake/build_guard.py", "cmake/ctest_owner.py"):
        (fixture / path).write_bytes((lab.TREE / path).read_bytes())
    domain = lab.provision(fixture, fixture.parent, ["dev"], False)
    before = snapshot(domain[1])
    retry("fixture-in-application", domain)
    assert before == snapshot(domain[1]) and "foreign managed build" in rows["fixture-in-application"]["diagnostic"]
    for name, work in (("guest-process.active", first), (".ctest-unsettled", second)):
        directory = work[1] / "dev"
        (directory / name).write_text("uncertain")
        retry(name, work)
        assert name in rows[name]["diagnostic"]
        assert (directory / name).read_text() == "uncertain"
    # A recreated directory cannot inherit the physical binding.
    marker = ".forge-ctest-managed"
    misplaced = lab.create(area / "replacement", ["dev"])
    moved = misplaced[1] / "dev"
    moved.rename(moved.with_name("original"))
    moved.mkdir()
    (moved / marker).write_bytes((moved.with_name("original") / marker).read_bytes())
    replaced = snapshot(misplaced[1])
    retry("replaced", misplaced)
    assert snapshot(misplaced[1]) == replaced and "Foreign managed configuration" in (
        area / "attempt-replaced/stderr").read_text()
    return dict(revision=lab.revision(lab.TREE), worker=lab.digest(worker), checks=rows)


if __name__ == "__main__":
    assert __debug__ and lab.revision(lab.TREE) == os.environ["WORKER_REV"]
    root = Path(tempfile.mkdtemp(dir=lab.OUT, prefix="reuse-"))
    print(root, flush=True)
    result = campaign(root)
    write("reuse", result)
    print(len(result["checks"]), "competing calls refused without build mutations")
