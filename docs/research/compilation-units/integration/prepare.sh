set -eu
cd "$B"
test "$(git rev-parse HEAD)" = "$WORKER_REV"
test -z "$(git status --porcelain --ignored)"
go -C tools/compilation-units build -mod=vendor -buildvcs=false -o "$O/bootstrap" .
mkdir "$O/cold" "$O/coldmod"
GOCACHE="$O/cold" GOMODCACHE="$O/coldmod" "$O/bootstrap" -root "$PWD" -prepare-build "$O/producer"
test ! -e "$O/producer/inputs/tools/go.sum"
test ! -e "$O/producer/inputs/tools/vendor"
test -z "$(find "$O/coldmod" -type f)"
expected_block() {
  rc=0
  "$@" || rc=$?
  test "$rc" = 2
}
expected_block "$O/producer/runner" -root "$PWD" -build-manifest "$O/producer/build.json" -out "$O/capture" > "$O/checks/capture.log"
expected_block "$O/bootstrap" -root "$PWD" -verify "$O/capture" > "$O/checks/replay.json"
jq -e '.status == "blocked" and .native_qualified == false' "$O/checks/replay.json"
diff -qr "$O/producer" "$O/capture/producer"
go version -m "$O/producer/runner" > "$O/checks/runner.txt"
go version -m "$O/bootstrap" > "$O/checks/bootstrap.txt"
shasum -a 256 "$O/bootstrap" "$O/producer/runner" "$O/producer/receipt.json" "$O/producer/build.json" "$O/capture/receipt.json"
for sys in darwin linux; do
 for role in standalone candidate integrated snapshot; do
  case $role in
   standalone) root=$STAND ;;
   candidate) root=$BASE ;;
   integrated) root=$B ;;
   snapshot) root=$O/producer/inputs ;;
  esac
  GOOS="$sys" GOARCH=arm64 go -C "$root/tools/compilation-units" list -mod=readonly -buildvcs=false -deps -json . |
   jq -sc 'map({ImportPath,Standard,GoFiles,EmbedFiles,CgoFiles,SFiles,SysoFiles,CFiles,CXXFiles,HFiles})' > "$O/checks/$role.$sys.json"
  jq -e 'length > 0' "$O/checks/$role.$sys.json" >/dev/null
 done
 cmp "$O/checks/integrated.$sys.json" "$O/checks/snapshot.$sys.json"
 cmp "$O/checks/integrated.$sys.json" "$O/checks/standalone.$sys.json"
done
go -C tools list -mod=vendor -deps -buildvcs=false ./ctest-junit | grep '^github.com/go-xml-experiment/xml/xmltext$'
rc=0
go -C "$O/producer/inputs/tools" list -mod=readonly github.com/go-xml-experiment/xml/xmltext >"$O/checks/xml-negative.log" 2>&1 || rc=$?
test "$rc" = 1
grep -E 'missing go.sum entry|lookup disabled' "$O/checks/xml-negative.log"
test -z "$(find "$GOMODCACHE" -type f)"
