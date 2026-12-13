set -eu
cd "$B"
test "$(git rev-parse HEAD)" = "$WORKER_REV"
rc=0
"$O/producer/runner" -root "$B" -build-manifest "$O/v5/capture/producer/build.json" -out "$O/foreign" >"$O/checks/foreign.log" 2>&1 || rc=$?
test "$rc" = 1
grep 'executing runner was not built from the supplied source snapshot' "$O/checks/foreign.log"
cmp "$O/checks/candidate.launcher.txt" "$O/checks/integrated.launcher.txt"
cmp "$O/checks/candidate.owner.txt" "$O/checks/integrated.owner.txt"
cmp "$O/checks/candidate.worker.txt" "$O/checks/integrated.worker.txt"
cmp "$O/checks/extra.sealed.json" "$O/checks/integrated.sealed.json"
jq -e '(.checks | length)==43 and all(.checks[]; .unchanged==true)' "$OUT/reuse.json"
jq -e '(.observations | length)==97' "$OUT/lifecycle.json"
jq -e --slurpfile b "$OUT/bare.json" '.results==$b[0].results and (.results|length)==128' "$OUT/protected.json"
jq -e --slurpfile s "$OUT/stages.json" '.corpus==$s[0]' "$O/checks/stage-session.json"
