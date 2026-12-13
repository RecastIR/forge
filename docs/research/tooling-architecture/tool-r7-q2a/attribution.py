"""Compare complete suite logs, Q23 historical levels and independently preserved inputs."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import statistics
import subprocess

checks = Path(os.environ["O"]) / "checks"
publication = Path(os.environ["PUB"])
accepted = json.loads((publication / "qualification.json").read_bytes())["regression"]


def digest(data):
    return sha256(data).hexdigest()


def inspect(label, suite):
    log = checks / f"{label}.{suite}.log"
    code = int(Path(str(log) + ".exit").read_text())
    raw = log.read_bytes()
    text = re.sub(r"(?m)^(Ran \d+ tests in )[\d.]+s$", r"\1TIME", raw.decode())
    text = re.sub(r'(?m)^  File "[^"\n]*/tests/differential/', '  File "/tests/differential/', text)
    # Four additional fixture lines precede the same nine coverage assertions.
    # Require the exact known shift and compare the entire remaining log.
    if label in ("baseline", "corrected") and suite == "test_coverage":
        text, changes = re.subn(r'(/tests/differential/test_coverage.py", line )(\d+)',
                                lambda m: m[1]+str(int(m[2])-4), text)
        assert changes == 9
    assert "\nERROR:" not in text and " ... skipped " not in text
    methods = re.findall(r"(?m)^test_\w+ \((__main__\.[^)]+)\)", text)
    cases = []
    for block in text.split("\nFAIL: ")[1:]:
        lines = block.splitlines()
        index = next(i for i, line in enumerate(lines) if line.startswith("AssertionError:"))
        cases.append(dict(case=lines[0], expression=lines[index-1].strip(), result=lines[index]))
    result = dict(raw_sha256=digest(raw), normalized_sha256=digest(text.encode()),
                  ordered_methods_sha256=digest(json.dumps(methods, separators=(",", ":")).encode()),
                  tests=len(methods), failures=cases, terminal=text.rstrip().splitlines()[-1])
    reference = accepted[suite]["later" if label == "main" else "integrated"]
    for key in result.keys() - {"raw_sha256"}:
        assert result[key] == reference[key], (suite, label, key, result[key], reference[key])
    assert code == int(bool(cases))
    return result | dict(exit=code)


def historical():
    name = "docs/research/ci1b-native-qualification.json"
    raw = Path(name).read_bytes()
    assert raw == subprocess.check_output(["git", "show", os.environ["CAND"] + ":" + name])
    record = json.loads(raw)
    assert record["source_revision"] == "4b0658ca20e12774665a96f63397b774a5b49e3d"
    original = subprocess.check_output(["git", "show", record["source_revision"] + ":tools/qualify-native-ctest.py"])
    # Reuse only the level calculation in the exact historical reader. The
    # retained rows do not contain the original per-trial XML and captures.
    block = original.decode().split("    levels = []\n", 1)[1].split("    write_json(evidence", 1)[0]
    levels = {}
    for preset, case in record["presets"].items():
        data = {"rows": case["runs"], "statistics": statistics, "levels": []}
        exec("if True:\n" + block, data)
        assert data["levels"] == case["levels"]
        levels[preset] = data["levels"]
    return dict(summary=digest(raw), source=record["source_revision"], reader=digest(original), levels=levels)


result = {name: {label: inspect(label, name) for label in ("main", "baseline", "corrected")} for name in accepted}
q1 = json.loads((Path("docs/research/tooling-architecture/tool-r7-q2") / "evidence/regression.json").read_bytes())
assert historical() == q1["historical"]
for suite, current in result.items():
    for label, old in (("baseline", "corrected"), ("corrected", "corrected")):
        prior = q1["regression"][suite][old]
        assert all(current[label][k] == v for k, v in prior.items() if k != "raw_sha256")
print(json.dumps(dict(regression=result, historical=historical()), indent=2, sort_keys=True))
