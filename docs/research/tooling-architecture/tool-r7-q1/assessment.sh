#!/bin/sh
set -eu
cd "$B"
test "$(git rev-parse HEAD)" = "$WORKER_REV"
mkdir -p "$O/package"
sed '/^func main() {/,$d' "$PUB/bindings.go" > "$O/package/bindings.go"
cp "$PUB/qualification.go" "$O/package/qualification.go"
cp "$Q/assessment.go.txt" "$O/package/assessment.go"
cp "$O/checks/integrated.offline.json" "$O/checks/corrected.offline.json"
if [ "${FROZEN:-0}" != 1 ]; then
  for role in baseline corrected; do
   case $role in baseline) root=$BASE ;; corrected) root=$B ;; esac
   for sys in darwin linux; do
    GOOS="$sys" GOARCH=arm64 go -C "$root/tools/compilation-units" list -mod=readonly -buildvcs=false -deps -json . |
      jq -sc 'map({ImportPath,Standard,GoFiles,EmbedFiles,CgoFiles,SFiles,SysoFiles,CFiles,CXXFiles,HFiles})' > "$O/checks/$role.$sys.json"
    jq -e 'length > 0' "$O/checks/$role.$sys.json" >/dev/null
   done
  done
fi
go vet "$O/package/"*.go
go run "$O/package/"*.go
gzip -n -c "$O/package/membership.json" > "$O/package/membership.json.gz"
python3.12 -B "$Q/attribution.py" > "$O/package/regression.json"
python3.12 -B "$Q/review.py" > "$O/package/review.json"
