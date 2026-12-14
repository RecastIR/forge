"""Match the two fresh runs to the archived Q2a assertions and diagnostics."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re

checks = Path(os.environ["O"]) / "checks"
prior = Path(__file__).resolve().parent.parent / "tool-r7-q2a/evidence/regression.json"
archived = json.loads(prior.read_bytes())["regression"]
results = {}
for suite, count in (("test_coverage", 9), ("test_qualification_evidence", 4), ("test_qualification", 0)):
    raw = {}
    normalized = {}
    cases = {}
    for label in ("baseline", "candidate"):
        path = checks / f"{label}.{suite}.log"
        log = path.read_bytes().decode()
        assert int(path.with_suffix(".log.exit").read_text()) == bool(count)
        assert "\nERROR:" not in log and " ... skipped " not in log
        text = re.sub(r"(?m)^(Ran \d+ tests in )[\d.]+s$", r"\1TIME", log)
        text = re.sub(r'(?m)^  File "[^"\n]*/tests/differential/', '  File "/tests/differential/', text)
        if suite == "test_coverage":
            text, changes = re.subn(r'(/tests/differential/test_coverage.py", line )(\d+)',
                                    lambda match: match[1] + str(int(match[2]) - 4), text)
            assert changes == 9
        normalized[label] = sha256(text.encode()).hexdigest()
        raw[label] = sha256(log.encode()).hexdigest()
        rows = []
        for block in text.split("\nFAIL: ")[1:]:
            lines = block.splitlines()
            assertion = next(i for i, line in enumerate(lines) if line.startswith("AssertionError:"))
            rows.append(dict(case=lines[0], expression=lines[assertion-1].strip(), result=lines[assertion]))
        assert len(rows) == count
        cases[label] = rows
    assert normalized["baseline"] == normalized["candidate"] == archived[suite]["corrected"]["normalized_sha256"]
    assert cases["baseline"] == cases["candidate"] == archived[suite]["corrected"]["failures"]
    results[suite] = dict(failures=cases["candidate"], tests=archived[suite]["corrected"]["tests"],
                          terminal=archived[suite]["corrected"]["terminal"], raw_sha256=raw,
                          normalized_sha256=normalized["candidate"])
print(json.dumps(results, indent=2, sort_keys=True))
