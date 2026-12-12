"""Run bounded offline checks apart from measurement. Keep unsuccessful observations."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from inputs import C, M, results
from stage import HERE, BASE, admission
from builds import VARIANTS

history = Path(os.environ.get("H", "/workspace/historic"))
F = HERE.parents[3]
D = HERE.parent.relative_to(F)
record = []


def check(root, *args, env=None):
    proc = subprocess.run(args, cwd=root, capture_output=True, env=env)
    text = (proc.stdout+proc.stderr).decode(errors="replace")
    record.append(dict(root=str(root), command=list(map(str, args)), code=proc.returncode,
                       tail=text[-(1200 if proc.returncode else 400):]))
    (results / ("validation-"+sys.argv[1]+".json")).write_text(json.dumps(record, indent=1)+"\n")
    print(root, *args, proc.returncode, flush=True)
    return proc.returncode


def staging():
    check(HERE, "python3.12", "-B", "xml/supplement.py", env=os.environ | {"CGO_ENABLED":"0","GOMAXPROCS":"2"})
    check(HERE, "gofmt", "-l", "gate", "session", "xml")
    check(HERE / "session", "go", "vet", "-buildvcs=false", "./...")
    with tempfile.TemporaryDirectory() as tmp:
        for key in VARIANTS:
            src = Path(tmp) / key
            admission(C, src, key)
            check(src, "go", "vet", "-buildvcs=false", "-mod=readonly", ".")
            check(src, "go", "test", "-buildvcs=false", "-mod=readonly", "-race", "-count=1", ".")
            if key == "xmltext":
                for fuzz in ("ScanReport", "Mandatory", "Lift"):
                    check(src, "go", "test", "-buildvcs=false", "-mod=readonly", "-run=^$",
                          "-fuzz=^Fuzz"+fuzz+"$", "-fuzztime=15s", "-parallel=2", ".")


def reference():
    binary = C / "build/tools/bin/ctest-junit"
    check(C, "python3.12", "-B", D/"junit-policy/selection_checks.py", "--binary", binary)
    check(C, "python3.12", "-B", "tests/integration/test_ctest_junit_provisioning.py", "-v")
    check(C/"tools", "go", "test", "-mod=readonly", "-count=1", "./...")
    check(C/"tools", "go", "vet", "-mod=readonly", "./...")
    check(history, "make", "--no-print-directory", "tools-ctest-junit")
    binary = history / "build/tools/bin/ctest-junit"
    for name in ("compare", "mutations"):
        check(history, "python3.12", "-B", D/f"junit-policy/{name}.py", "--binary", binary,
              "--record", f"build/{name}.json", "--inventory-record", f"build/{name}-inventory.json")
    check(history, "python3.12", "-B", D/"junit-integration/test_probe.py", "-v")


def integrated():
    for suite in ("integration/test_process_inventory", "differential/test_workspace",
                  "differential/test_workspace_reference", "differential/test_coverage",
                  "differential/test_qualification_evidence"):
        check(F, "python3.12", "-B", f"tests/{suite}.py")
    for opts in (["--structural-only"], []):
        check(F, "python3.12", "-B", "tests/differential/qualification.py",
              "--base-ref", BASE, "--format", "json", *opts)
    check(F, "make", "format-check")
    check(F, "make", "lint")
    check(F, "git", "diff", "--check", BASE)


if __name__ == "__main__":
    {"integrated":integrated, "reference":reference, "staging":staging}[sys.argv[1]]()
    sys.exit(int(any(r["code"] != 0 for r in record)))
