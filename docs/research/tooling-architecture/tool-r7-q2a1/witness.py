"""Compare the reviewed reader and correction with the same synthetic receipts."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, "tests/differential")
import differential as diff
from test_negative_evidence import Evidence, write_bytes

BASE = "9cd7c5de181c1791d5a5c73319f3993c93f08023"
READER = "tests/differential/negative_plan.py"
source = subprocess.check_output(["git", "show", f"{BASE}:{READER}"])
baseline = {}
exec(compile(source, f"{BASE}:{READER}", "exec"), baseline)
rows = {}
for scenario in ("invocation_vs_variant", "executable_bytes", "variant_digest", "missing_executable",
                 "variant_swap", "build_input", "missing_result", "missing_suite"):
    with tempfile.TemporaryDirectory() as temporary:
        fixture = Evidence(Path(temporary).resolve() / "negative")
        work = fixture.changed_return()[0] if scenario == "build_input" else fixture.harness()
        baseline["validate_negative"](fixture.report, fixture.names(), fixture.root)
        fixture.validate()
        unchanged = deepcopy(fixture.report)
        result = work / "result.json"
        record = diff.read_json(result)
        executable = work / "baseline/native/bin/differential_decimal_pairs"
        opted = work / "o2/native/bin/differential_decimal_pairs"
        acquired_digest = sha256(executable.read_bytes()).hexdigest()
        distinct_digest = sha256(b"replacement").hexdigest()
        if scenario in ("invocation_vs_variant", "executable_bytes"):
            write_bytes(executable, b"replacement")
        if scenario in ("invocation_vs_variant", "variant_digest"):
            record["variants"]["baseline"]["native_product_sha256"] = distinct_digest
            diff.write_json(result, record)
        if scenario == "missing_executable":
            executable.unlink()
        if scenario == "variant_swap":
            left, right = executable.read_bytes(), opted.read_bytes()
            executable.write_bytes(right)
            opted.write_bytes(left)
        if scenario == "build_input":
            write_bytes(work / "baseline/changed-return.ll", b"foreign build bytes")
        if scenario == "missing_result":
            result.unlink()
        if scenario == "missing_suite":
            (work.parents[1] / "suite.json").unlink()

        expected = {
            "invocation_vs_variant": "negative invocation executable identity",
            "executable_bytes": "negative retained executable identity",
            "variant_digest": "negative invocation executable identity",
            "missing_executable": "missing required negative artifact",
            "variant_swap": "negative retained executable identity",
            "build_input": "negative build input identity",
            "missing_result": "missing required negative artifact",
            "missing_suite": "missing required negative artifact",
        }[scenario]
        baseline["validate_negative"](fixture.report, fixture.names(), fixture.root)
        try:
            fixture.validate()
        except ValueError as error:
            observed = str(error)
        else:
            raise AssertionError(scenario)
        assert expected in observed, (scenario, observed)
        assert fixture.report == unchanged
        rows[scenario] = dict(reviewed="accepted", corrected=observed,
                              expected=expected, acquired_executable=acquired_digest,
                              variant_executable=record["variants"]["baseline"]["native_product_sha256"],
                              retained_executable=sha256(executable.read_bytes()).hexdigest() if executable.exists() else None)

print(json.dumps(dict(baseline=BASE, baseline_reader_sha256=sha256(source).hexdigest(), scenarios=rows),
                 indent=2, sort_keys=True))
