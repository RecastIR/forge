#!/bin/sh
set -eu
cd "$B"
c=$O/checks
test "$(git rev-parse HEAD)" = "$WORKER_REV"
test "$(git -C "$BASE" rev-parse HEAD)" = "$CAND"
test "$(git -C "$REVIEW" rev-parse HEAD)" = 478aa9966a6b72d4386ff12b324983ebaa7403b6
git diff --exit-code 478aa9966a6b72d4386ff12b324983ebaa7403b6 HEAD -- docs/research/tooling-architecture/tool-r7-q1/
(cd "$REVIEW" && python3.12 -B "$Q/witness.py") | cmp "$c/baseline.json" -
(cd "$BASE" && python3.12 -B "$Q/capture.py" replay) | cmp "$c/v2-replay.json" -
python3.12 -B "$Q/capture.py" replay | cmp "$c/v3-replay.json" -
jq -e 'length==11 and all(.[]; .intact.exit==0 and .altered.exit==1 and .intact.source!=.altered.source
       and (.expected as $e | .altered.diagnostics | any(contains("AssertionError:") and contains($e))))' "$c/f1-omissions.json"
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
jq -e 'length==10 and all(.[]; .intact.exit==0 and .altered.exit==1
  and .intact.source!=.altered.source and (.expected as $e | .altered.diagnostics|join("\n")|contains($e)))' "$c/omissions.json"
sh "$Q1/assessment.sh"
