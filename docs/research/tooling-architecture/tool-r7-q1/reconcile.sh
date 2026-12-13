#!/bin/sh
set -eu
cd "$B"
c=$O/checks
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
python3.12 -B - "$c/controls.json" <<'PY'
import json
import sys
sys.path.insert(0, "tools")
import trial_evidence as reader

with open(sys.argv[1]) as stream:
    controls = json.load(stream)
real = reader.replay(controls["sandbox"]["receipt"]["owner"])
assert real.retired and real.code == 0 and not real.forced
script = controls["scripted"]
assert reader.replay(script["natural"]).retired
assert len(script["failed"]) == 5 and all(not reader.replay(row).retired for row in script["failed"].values())
assert len(script["rejected"]) == 19
PY
