"""Read the A1.2 bindings and assertion as data. No product, workload or capture imports."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

checks = Path(os.environ["O"]) / "checks"
folder = "docs/research/application-workloads/a1-2/"
case = "test_producer_and_preflight_require_both_references"
original = (checks / "adler.base.log").read_text()
assert "FAIL: " + case in original and "FAILED (failures=1)" in original
observed = next(line for line in original.splitlines() if line.startswith("AssertionError: "))


def read(revision, name):
    return subprocess.check_output(["git", "show", revision + ":" + name])


def check(revision):
    spec = json.loads(read(revision, "docs/research/compilation-validation/ci6c3/preflight.json"))
    function = read(revision, folder + "capture.py").decode().split("def capture(args):", 1)[1]
    loop = 'for name, digest in (a.PREFLIGHT["source_bindings"] | a.PREFLIGHT["frozen_workload_sha256"]).items():'
    condition = 'require(sha(ROOT / name) == digest, f"bound source differs: {name}")'
    assert loop in function and function.index(loop) < function.index(condition) < function.index("pe_file(")
    test = read(revision, folder + "test_adler.py").decode()
    assertion = test.split("def " + case, 1)[1].split("capture.capture(args)", 1)[0].splitlines()[-2].strip()
    assert assertion == 'with self.assertRaisesRegex(ValueError, "incomplete capture: .*Release"):'
    for path, want in (spec["source_bindings"] | spec["frozen_workload_sha256"]).items():
        actual = sha256(read(revision, path)).hexdigest()
        if actual != want:
            diagnostic = "bound source differs: " + path
            assert diagnostic == "bound source differs: .github/actions/native-test/action.yml"
            assert not re.search("incomplete capture: .*Release", diagnostic)
            assert observed == 'AssertionError: "incomplete capture: .*Release" does not match "' + diagnostic + '"'
            return dict(case=case, expression=assertion, result=observed, path=path, expected=want,
                        actual=actual, diagnostic=diagnostic)
    raise AssertionError("missing preflight difference")


rows = {os.environ[key]: check(os.environ[key]) for key in ("CAND", "WORKER_REV")}
assert len(rows) == 2 and list(rows.values())[0] == list(rows.values())[1]
print(json.dumps(dict(method="static binding comparison against observed Q2 failure", revisions=rows), indent=2))
