"""Native Forge registration only, never invoke the application test suite."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import lab
from live_corpus import sealed, write
from lab import OUT, TREE, digest, read, request, launch, provision, fixtures

sys.path.insert(0, str(TREE / "tools"))
import native_oracles as oracle


def stage(area, standard, presets):
    source = area / "Forge π"
    source.mkdir(parents=True)
    policy = (TREE / "tools/internal/ctestsession/source.go").read_text()
    inputs = re.findall(r'"([^"]+)"', policy.split("var application = []string{")[1].split("}")[0])
    with subprocess.Popen(["git", "--no-replace-objects", "archive", "HEAD", "--", *inputs],
                          cwd=TREE, stdout=subprocess.PIPE) as archive:
        subprocess.run(["tar", "-xf", "-", "-C", source], stdin=archive.stdout, check=True)
        assert archive.wait() == 0
    return provision(source, area, presets, standard)


def observe(prefix, work, job, preset, override=None, reject=False):
    args, data = request(work, job, preset, override)
    args[0] = "--live-stage"
    args.append("--registration-only")
    build = work[1] / preset
    status = launch(prefix, job, args, data).wait(timeout=1800)
    row = read(job, preset)
    print(job, status, row.get("Failure"), file=sys.stderr, flush=True)
    assert not row.get("Execution", {}).get("PID") and not (build / "required-tests.xml").exists()
    if reject:
        assert status and not row.get("Registration", {}).get("PID")
        return row
    assert status == 0 and row["RegistrationOnly"] and not row["Fixture"], (job / "stderr").read_text()[-1500:]
    assert not row["Quarantined"] and not (build / ".ctest-unsettled").exists()
    assert not (job / "output").exists() and row["Oracle"] is None and row["Inspection"] is None
    selected = build / "inventory.json"
    full = build / "registered.json" if preset == "release" else selected
    assert digest(selected) == row["PreflightSHA"] and digest(full) == row["FullSHA"]
    rows = json.loads(full.read_bytes())["tests"]
    names = sorted(set(oracle.NATIVE_TESTS) - ({"guest_process_managed"} if preset == "release" else set()))
    assert len(oracle.REQUIRED) == 57 and len(oracle.NATIVE_TESTS) == 89 and len(oracle.RELEASE_REQUIRED) == 7
    assert sorted(r["name"] for r in rows) == names and all(r["command"] for r in rows)
    for row_test in rows:
        if row_test["name"] in ("build_config", "build_provisioning", "cpp_style"):
            assert work[2]["TMPDIR"] in row_test["command"]
            props = {item["name"]: item["value"] for item in row_test["properties"]}
            assert "FORGE_MEMORY_EVENT_EVIDENCE=" in props["ENVIRONMENT"]
    commands = oracle.configured_commands(json.loads(selected.read_bytes())["tests"], preset)
    assert all(c[0] == str(lab.old.VENV / "python") for c in commands.values())
    assert all(digest(Path(k)) == v["SHA256"] for k, v in row["Products"].items())
    return dict(observation=row, names=names, groups=commands)


def campaign(area, prefix, ledger):
    for standard in (False, True):
        label = "standard" if standard else "explicit"
        folder = area / label
        work = stage(folder, standard, fixtures.PRESETS)
        # One job-local ThinLTO cache for repeated LLVM archive links.
        cache = area / "lto"
        cache.mkdir(exist_ok=True)
        work[2]["CMAKE_ARGS"] += f" -DCMAKE_EXE_LINKER_FLAGS=-Wl,-cache_path_lto,{cache}"
        for preset in fixtures.PRESETS:
            override = {} if standard else dict(BUILD_DIR=str(work[1] / preset))
            ledger[label+"-"+preset] = observe(prefix, work, folder / preset, preset, override)
            write("registration", {k: v for k, v in ledger.items() if k != "owner"})
        if standard:
            continue
        build = work[1] / "dev"
        observe(prefix, work, folder / "again", "dev")
        old = digest(build / "tests/CTestTestfile.cmake")
        bad = dict(CMAKE_ARGS=f'-DPython3_EXECUTABLE="{sys._base_executable}"')
        fail = observe(prefix, work, folder / "bad", "dev", bad, True)
        assert "Cannot establish exact Python command binding" in (folder / "bad/stderr").read_text()
        assert old == digest(build / "tests/CTestTestfile.cmake")
        assert (build / ".ctest-unsettled").exists()
        retry = observe(prefix, work, folder / "retry", "dev", reject=True)
        assert ".ctest-unsettled" in (folder / "retry/stderr").read_text()
        ledger["failed_reconfigure"] = dict(retained=old, failure=fail, retry=retry, successful_reconfigure=True)


if __name__ == "__main__":
    root = Path(tempfile.mkdtemp(dir=OUT, prefix="graph-"))
    print(root, file=sys.stderr)
    ledger = {}
    with sealed(root, ledger) as prefix:
        campaign(root, prefix, ledger)
    ledger.pop("owner")
    write("registration", ledger)
