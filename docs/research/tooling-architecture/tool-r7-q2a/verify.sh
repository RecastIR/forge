#!/bin/sh
set -eu
cd "$B"
c=$O/checks
test "$(git rev-parse HEAD)" = "$WORKER_REV"
test "$(git -C "$REVIEW" rev-parse HEAD)" = "87512e6b51cfef37b411faffb41148d443f8e1ff"
git merge-base --is-ancestor "87512e6b51cfef37b411faffb41148d443f8e1ff" "$WORKER_REV"
test "$(git -C "$BASE" rev-parse HEAD)" = "$CAND"
git diff --exit-code "87512e6b51cfef37b411faffb41148d443f8e1ff" "$WORKER_REV" -- docs/research/tooling-architecture/tool-r7-q2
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
original="$REVIEW/docs/research/tooling-architecture/tool-r7-q2"
(cd "$original" && shasum -a 256 -c SHA256SUMS)
python3.12 -B - "$original" "$O" <<'PY'
from pathlib import Path
import sys
import tarfile
original, scratch = map(Path, sys.argv[1:])
checks = scratch / "prior" / "checks"
checks.mkdir(parents=True, exist_ok=True)
with tarfile.open(original / "evidence/checks.tar.gz") as archive:
    for name in ("history.json", "observations.json"):
        member = archive.getmember("checks/" + name)
        assert member.isfile()
        (checks / name).write_bytes(archive.extractfile(member).read())
PY
(cd "$BASE" && WORKER_REV=93cb27253d81787677b48e06f60c4bf9cf6ea442 CAND=d2b5e9850d423aacb5df9c34719a29a76c9d3e6c O="$O/prior" \
    python3.12 -B "$original/observations.py" replay)
python3.12 -B "$original/history.py" > "$O/rechecked.json"
cmp "$O/rechecked.json" "$c/history.json"
python3.12 -B "$Q/observations.py" replay
python3.12 -B "$Q/graph.py" | cmp "$c/graph.json" -
python3.12 -B "$Q/preflight.py" | cmp "$c/preflight.json" -
python3.12 -B "$B/docs/research/tooling-architecture/tool-r7-q2/authority.py" > "$O/authority.json"
jq 'del(.changed.retirement.events[0][2][3])' "$O/authority.json" > "$O/authority.normalized"
jq 'del(.changed.retirement.events[0][2][3])' "$c/authority.json" | cmp "$O/authority.normalized" -
(cd "$REVIEW" && python3.12 -B "$Q/witness.py") | cmp "$c/witness.json" -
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
assert adler("base")
assert "Built target lint" in (checks / "quality.log").read_text()
assert "OK (skipped=5)" in (checks / "linux.log").read_text()
assert "Ran 86 tests" in (checks / "linux-injected.log").read_text()
for key in ("test_retirement", "test_invocation", "test_quarantine", "test_campaign", "test_differential",
            "test_workspace", "test_build_guard", "shellcheck", "actionlint", "linux", "linux-injected"):
    assert int((checks / (key + ".log.exit")).read_text()) == 0
for name in ("go", "race"):
    text = (checks / (name + ".log")).read_text()
    assert len(re.findall(r"^ok\s", text, re.M)) == 12 and "\nFAIL" not in text
rows = json.loads((checks / "omissions.json").read_bytes())
assert len(rows) == 50
for before, after in zip(rows[::2], rows[1::2]):
    assert before["observed"] == ["pass"] and before["test"] == after["test"]
    assert before["sha256"] == hashlib.sha256(Path(before["source"]).read_bytes()).hexdigest() != after["sha256"]
    assert len(after["observed"]) == 1 and after["expected"] in after["observed"][0]
    assert "AssertionError" in after["observed"][0]
PY
sh "$Q1/assessment.sh"
jq -e '.sets.reviewed.combined_count == 1941 and .sets.application.combined_count == 1820
       and .sets.worker.delta == {} and .executables.baseline.worker == .executables.corrected.worker' "$O/package/bindings.json"
jq -e '.corrected.structural.changed_count == 29 and .corrected.historical.changed_count == 29
       and .form_links == 36 and .successors == []' "$O/package/qualification.json"
