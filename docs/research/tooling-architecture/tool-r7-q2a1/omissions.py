"""One controlled omission per fresh reader process with no workload launch."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import unittest

READER = "negative_plan"
COVERAGE = "coverage_report"
mutations = {
    "invocation": (READER, "row.get(\"native_product_sha256\") == run[\"invocation\"][\"inputs\"][\"executable\"]",
                   "True", "invocation_executable"),
    "hashing": (READER, 'file_sha256(self.artifact(product)) == row["native_product_sha256"]',
                "self.artifact(product).is_file()", "executable_bytes"),
    "build_input": (READER, 'build["invocation"]["inputs"]["ir"] == source_digest', "True", "build_input"),
    "presence": (READER, 'file_sha256(self.artifact(product)) == row["native_product_sha256"]',
                 'not (self.folder / product).exists() or file_sha256(self.artifact(product)) == row["native_product_sha256"]',
                 "missing_executable"),
    "nested_result": (READER, "if case.output:\n            history = self.history[",
                      'if case.output and (self.folder / relative / "result.json").exists():\n'
                      '            history = self.history[', "missing_result"),
    "nested_suite": (READER, "nested = diff.read_json(self.artifact(path))",
                     "if not (self.folder / path).exists():\n                continue\n"
                     "            nested = diff.read_json(self.artifact(path))", "missing_suite"),
    "applicability": (READER, "and not lexists(self.folder / product),", ",", "build_failures"),
    "timeout": (READER, 'and row.get("execution_outcome") == outcome and "native_process_status" in row',
                'and "native_process_status" in row', "timeout"),
    "download": (COVERAGE, "    validate_negative(report, mandatory_tests(), folder)",
                 "    pass", "publication"),
}

if len(sys.argv) == 1:
    print(json.dumps([json.loads(subprocess.check_output([sys.executable, "-B", sys.argv[0], name, mode]))
                      for name in mutations for mode in ("intact", "altered")], indent=2))
    sys.exit(0)

name, mode = sys.argv[1:]
module, before, after, test = mutations[name]
sys.path.insert(0, "tests/differential")
target = __import__(module)
path = Path("tests/differential", module + ".py")
raw = path.read_text()
assert raw.count(before) == 1, (name, before)
effective = raw.replace(before, after) if mode == "altered" else raw
exec(compile(effective, str(path), "exec"), vars(target))
from test_negative_evidence import RetainedEvidence


class OmissionControl(RetainedEvidence):
    def test_build_input(self):
        # Choose the modified O2 input so compiler-IR hashing still checks the
        # unchanged optimized product independently of the omitted comparison.
        _, work = self.evidence.changed_return()
        (work / "o2/changed-return.ll").write_bytes(b"foreign O2 build input")
        with self.assertRaisesRegex(ValueError, "negative build input identity"):
            self.evidence.validate()


result = unittest.TestResult()
OmissionControl("test_" + test).run(result)
messages = [trace.splitlines()[-1] for _, trace in result.failures]
assert not result.errors and not result.skipped and result.testsRun == 1, result.errors
expected = "AssertionError: ValueError not raised" if mode == "altered" else "pass"
assert (messages or ["pass"]) == [expected], (name, messages)
print(json.dumps(dict(command=["python3.12", "-B", *sys.argv], omission=name, mode=mode, source=str(path),
                      sha256=sha256(effective.encode()).hexdigest(), test=test, expected=expected,
                      observed=messages[0] if messages else "pass")))
