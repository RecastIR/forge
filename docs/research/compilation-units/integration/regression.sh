set -eu
for label do
 case "$label" in
 main) root=$MAIN; want=$PIN ;;
 later) root=$LATER; want=827e96d753a96bbbc25a75735c802431c7b38947 ;;
 candidate) root=$BASE; want=555ef3de9486b372d7be9d2ac2e87e8d45042a28 ;;
 integrated) root=$B; want=$WORKER_REV ;;
 *) exit 2 ;;
 esac
 cd "$root"
 test "$(git rev-parse HEAD)" = "$want"
 test -z "$(git status --porcelain)"
 for suite in test_coverage test_qualification_evidence test_qualification; do
  code=0
  python3.12 -B tests/differential/$suite.py -v >"$O/checks/$label.$suite.log" 2>&1 || code=$?
  echo "$label $suite $code"
  tail -4 "$O/checks/$label.$suite.log"
  case "$label/$suite" in
   main/*|later/*|*/test_qualification) test "$code" = 0 ;;
   *) test "$code" = 1 ;;
  esac
 done
 for mode in structural historical; do
  flag=
  if [ "$mode" = structural ]; then flag=--structural-only; fi
  python3.12 -B tests/differential/qualification.py --base-ref "$PIN" $flag --format json > "$O/checks/$label.$mode.json"
  echo "$label $mode passed"
 done
done
