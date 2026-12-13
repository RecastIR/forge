#!/bin/sh
set -eu
c=$O/checks
sh "$PUB/history.sh" "$BASE" "$BASE" > "$c/before.history.log"
(cd "$PUB" && shasum -a 256 -c SHA256SUMS) >> "$c/before.history.log"
(cd "$Q1" && shasum -a 256 -c SHA256SUMS) >> "$c/before.history.log"
(cd "$REVIEW" && python3.12 -B "$Q/witness.py") > "$c/baseline.json"
(
 cd "$BASE"
 python3.12 -B "$Q1/controls.py" > "$c/v2.json"
 for file in test_trial_owner test_qualify_native_ctest; do
  python3.12 -B "tests/integration/$file.py" -v > "$c/v2.$file.log" 2>&1
 done
)
(cd "$CONS" && python3.12 -B tests/integration/test_qualify_native_ctest.py -v) > "$c/historical-trials.log" 2>&1
sh "$Q1/regression.sh" baseline main
mkdir -p "$O/cons/checks"
BASE="$CONS" CAND=86b87ea4d9213d15642877f60084ea251d3ad29c O="$O/cons" sh "$Q1/regression.sh" baseline
for file in "$O"/cons/checks/baseline.*; do
 cp "$file" "$c/consolidated.${file##*baseline.}"
done
(cd "$BASE" && WORKER_REV="$CAND" python3.12 -B "$R/offline.py") > "$c/baseline.offline.json"
sh "$PUB/sealed.sh" "$BASE" baseline
