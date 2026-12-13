#!/bin/sh
set -eu
cd "$B"
logs="$O/checks"
failed=0
run() {
  name=$1
  shift
  log=$logs/$name.log
  code=0
  "$@" > "$log" 2>&1 || code=$?
  printf '%s %s\n' "$name" "$code"
  echo "$code" > "$log.exit"
  if [ "$code" != 0 ]; then failed=1; fi
  tail -4 "$log" | cut -c1-130
}
for t in differential/test_retirement differential/test_differential differential/test_campaign differential/test_workspace differential/test_workspace_reference differential/reference/test_runner integration/test_build_guard integration/test_process_inventory integration/test_qualify_native_ctest; do
  run "${t##*/}" python3.12 -B "tests/$t.py" -v
done
run trial python3.12 -B tests/integration/test_trial_owner.py -v Retirement FamilySampling
run reference python3.12 -B tests/differential/reference/test_lifecycle.py -v CaptureParentAttribution JobCleanup MinidumpFiles WindowsSnapshot CleanupPostconditions.test_failed_process_listing_is_an_incomplete_membership CleanupPostconditions.test_terminated_but_unreaped_members_are_not_survivors CleanupPostconditions.test_kernel_confirms_an_empty_group_without_a_process_listing CleanupPostconditions.test_failed_kernel_probe_is_an_incomplete_membership
run style python3.12 -B tests/integration/test_style.py "$B" "$(dirname "$LLVM_CONFIG")" "$TMPDIR"
run actionlint actionlint
run shellcheck shellcheck tools/test-forge.sh
run syntax bash -n tools/test-forge.sh
run diff git diff --check "$CAND"
exit "$failed"
