# Record only the public source, compilation and executable fields.
set -eu
umask 077
cd "$1"
rev=$(git rev-parse HEAD)
if [ "${3:-}" = guard ]; then
 test "$1" = "$DISPOSABLE"
 test "$rev" = "$WORKER_REV"
 test -z "$(git status --porcelain --ignored)"
fi
entry=$O/checks/$2.entry
git --no-replace-objects show "$rev:tools/sealed-ctest.sh" > "$entry"
chmod 500 "$entry"
setup=$("$entry" bootstrap "$rev" "$GO_ARCHIVE")
job=$(printf '%s\n' "$setup" | head -1)
owner=$(printf '%s\n' "$setup" | tail -1)
cap=$("$entry" establish "$job" "$owner")
session=${cap% *}
receipt=${cap#* }
proof=$job/$session/receipt
test "$(shasum -a 256 < "$proof" | cut -d' ' -f1)" = "$receipt"
jq -S '{Schema,ReviewSHA,BootstrapModuleSHA,Host,Target,Version,Selection,Release,Flags,BootstrapFlags,Bootstrap,Compilation,revision:.Job.Revision,sources:.Source.Sources,Owner:(.Owner|del(.File)),Worker:(.Worker|del(.File))}' "$proof" > "$O/checks/$2.sealed.json"
go version -m "$job/owner" | tail -n +2 > "$O/checks/$2.owner.txt"
if [ "${3:-}" = guard ]; then
 probe() {
  "$entry" run "$job" "$owner" "$session" "$receipt" -- --policy --suite release --ctest-regex
 }
 probe > "$O/selection"
 for name in README.md terminal_test.go observe_linux.go owner.go; do
  path="tools/compilation-units/$name"
  cp "$path" "$O/$name.saved"
  printf '\n' >> "$path"
  code=0
  probe > "$O/denied" 2> "$O/rejection" || code=$?
  cp "$O/$name.saved" "$path"
  test "$code" = 70
  test ! -s "$O/denied"
  grep -q 'inapplicable checkout or source' "$O/rejection"
  echo "$name exit=$code $(cat "$O/rejection")"
 done
 test -z "$(git status --porcelain --ignored)"
 probe | cmp "$O/selection" -
fi
go version -m "$job/$session/worker" | tail -n +2 > "$O/checks/$2.worker.txt"
(cd "$job/src" && find tools -type f -exec shasum -a 256 {} + | LC_ALL=C sort -k2) > "$O/checks/$2.launcher.txt"
"$entry" retire "$job" "$owner" "$session" "$receipt"
test ! -e "$job/$session"
test "$(cat "$(git rev-parse --absolute-git-dir)/locked")" = "forge-ctest:$job"
git worktree unlock "$1"
printf '%s\n' "$job" > "$O/$2.retired"
