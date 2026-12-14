#!/bin/sh
set -eu
cd "$B"
c=$O/checks
test "$(git rev-parse HEAD)" = "$WORKER_REV"
test "$(git rev-parse HEAD^^)" = "$CAND"
test "$(git -C "$BASE" rev-parse HEAD)" = "$CAND"
git diff --exit-code f8845b7091416f3847f3f69785edf51ef4d439de "$CAND"
cmp "$c/before.history.log" "$c/after.history.log"
for kind in launcher owner worker; do
  cmp "$c/baseline.$kind.txt" "$c/corrected.$kind.txt"
done
jq -e --slurpfile sealed "$c/corrected.sealed.json" --arg rev "$WORKER_REV" '
  .revision==$rev and .revision==$sealed[0].revision and .sources==$sealed[0].sources
  and .worker==$sealed[0].Worker.SHA256' "$OUT/live-guard.json"
jq -e '(.checks|length)==43 and all(.checks[]; .unchanged==true)' "$OUT/reuse.json"
jq -e '(.observations|length)==97' "$OUT/lifecycle.json"
jq -e --slurpfile b "$OUT/bare.json" '.results==$b[0].results and (.results|length)==128' "$OUT/protected.json"
jq -e --slurpfile s "$OUT/stages.json" --arg rev "$WORKER_REV" '
  .revision==$rev and .admissions==128 and .summary_failures==2 and (.corpus|length)==35 and .corpus==$s[0]' "$c/stage-session.json"
python3.12 -B "$Q/observations.py" replay
python3.12 -B "$Q/authority.py" | cmp "$c/authority.json" -
python3.12 -B - "$c" <<'PY'
from pathlib import Path
import hashlib
import json
import re
import sys
checks = Path(sys.argv[1])
for path in checks.glob("*.log.exit"):
    expected = path.name.startswith(("baseline.", "corrected.")) and path.name.split(".")[1] in ("test_coverage", "test_qualification_evidence")
    assert int(path.read_text()) == int(expected), path
def adler(name):
    text = (checks / ("adler." + name + ".log")).read_text()
    assert "bound source differs: .github/actions/native-test/action.yml" in text
    assert "FAILED (failures=1)" in text and "Ran 12 tests" in text
    return re.sub(r" in [\d.]+s", " in TIME", re.sub(r'File "[^"]+test_adler.py"', "File test_adler.py", text))
assert adler("base") == adler("final")
for name in ("go", "race"):
    text = (checks / (name + ".log")).read_text()
    assert len(re.findall(r"^ok\s", text, re.M)) == 12 and "\nFAIL" not in text
rows = json.loads((checks / "omissions.json").read_bytes())
assert len(rows) == 22
for before, after in zip(rows[::2], rows[1::2]):
    assert before["observed"] == ["pass"] and before["test"] == after["test"]
    assert before["sha256"] == hashlib.sha256(Path(before["source"]).read_bytes()).hexdigest() != after["sha256"]
    assert len(after["observed"]) == 1 and after["expected"] in after["observed"][0]
    assert "AssertionError" in after["observed"][0]
PY
sh "$Q1/assessment.sh"
