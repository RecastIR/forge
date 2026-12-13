#!/bin/sh
set -eu
for label do
 case $label in
 baseline) root=$BASE; want=$CAND ;;
 main) root=$LATER; want=827e96d753a96bbbc25a75735c802431c7b38947 ;;
 corrected) root=$B; want=$WORKER_REV ;;
 *) exit 2 ;;
 esac
 cd "$root"
 test "$(git rev-parse HEAD)" = "$want"
 test -z "$(git status --porcelain)"
 for suite in test_coverage test_qualification_evidence test_qualification; do
   log="$O/checks/$label.$suite.log"
   code=0
   python3.12 -B "tests/differential/$suite.py" -v > "$log" 2>&1 || code=$?
   echo "$code" > "$log.exit"
   echo "$label $suite $code"
   tail -4 "$log"
 done
 for mode in structural historical; do
   flag=
   if [ "$mode" = structural ]; then flag=--structural-only; fi
   python3.12 -B tests/differential/qualification.py --base-ref "$PIN" $flag --format json > "$O/checks/$label.$mode.json"
 done
done
