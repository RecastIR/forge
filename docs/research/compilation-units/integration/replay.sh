set -eu
cd "$B"
bundle="$O/package"
f=$O/checks
v3=afe666e06457added4eb79a376232891ffb9f9ee
v4=afe5209af0896f266e1ddb78521cb753bddf045d
v5=9d714ca5143b59d6401995bb652bb3b427136dd6
test "$(git -C "$STAND" rev-parse HEAD)" = "$v5"
F1_RAW="${F1_RAW:-}" sh "$bundle/history.sh" "$B" "$B" > "$f/after.history.log"
cmp "$f/before.history.log" "$f/after.history.log"
git diff --exit-code 18756d4 "$WORKER_REV" -- "$DOC" tools/compilation-units
git diff --exit-code 555ef3d "$WORKER_REV" -- docs/research/tooling-architecture
git diff --exit-code "$v5" "$WORKER_REV" -- "$DOC/evidence" "$DOC/retirement" "$DOC/*.ll"
for gen in v3 v4 v5; do
 mkdir -p "$O/$gen"
 case "$gen" in
 v3) ref=$v3 ;;
 v4) ref=$v4 ;;
 v5) go -C "$STAND/tools/compilation-units" build -mod=readonly -o "$O/v5-verifier" .; continue ;;
 esac
 mkdir -p "$O/$gen-source"
 git archive "$ref" tools/go.mod tools/compilation-units tools/internal/research "$DOC" | tar -xf - -C "$O/$gen-source"
 go -C "$O/$gen-source/tools/compilation-units" build -mod=readonly -o "$O/$gen-verifier" .
done
for file in "$DOC"/evidence/build1v/*.tar.gz; do
 meta=${file%.tar.gz}.json
 test "$(jq -r .size "$meta")" -eq "$(wc -c < "$file")"
 test "$(shasum -a 256 < "$file" | cut -d' ' -f1)" = "$(jq -r .sha256 "$meta")"
done
python3.12 -B - "$O" "$DOC" <<'PY'
import sys,tarfile
from pathlib import Path
o,doc=map(Path,sys.argv[1:])
for gen,archives in [('v3',(doc/'evidence/build1v').glob('*.tar.gz')),('v4',[doc/'retirement/evidence.tar.gz']),('v5',[doc/'retirement-f1/evidence.tar.gz'])]:
    for file in archives:
        with tarfile.open(file) as a:
            assert len(a.getnames())==len(set(a.getnames())) and all(t.isdir() or t.isfile() for t in a)
            a.extractall(o/gen,filter='data')
PY
shasum -a 256 "$O"/v?-verifier
read_back() {
 rc=0
 "$1" -root "$2" -verify "$3" >"$f/$4.json" || rc=$?
 test "$rc" = 2
 jq -e --arg s "$5" '.native_qualified == false and .status == $s' "$f/$4.json" >/dev/null
 echo "$4 exit=$rc $5"
}
for gen in v3 v4; do
 case "$gen" in v3) trusted=$V3ROOT; ref=$v3 ;; v4) trusted=$V4ROOT; ref=$v4 ;; esac
 test "$(git -C "$trusted" rev-parse HEAD)" = "$ref"
 read_back "$O/$gen-verifier" "$trusted" "$O/$gen/capture" "$gen-original" blocked
 read_back "$O/bootstrap" "$PWD" "$O/$gen/capture" "$gen-current" blocked
 read_back "$O/bootstrap" "$PWD" "$O/$gen/capture/producer" "$gen-preparation" not_run
done
read_back "$O/bootstrap" "$PWD" "$O/v3/producer-build" v3-bootstrap failed
for name in python-preflight go-preflight go-preflight-reviewed; do
 read_back "$O/bootstrap" "$PWD" "$DOC/evidence/$name" "$name" blocked
done
read_back "$O/v5-verifier" "$STAND" "$O/v5/capture" v5-original blocked
read_back "$O/bootstrap" "$STAND" "$O/v5/capture" v5-current blocked
(cd "$STAND" && go run "$DOC/retirement-f1/review.go" -verifier "$O/v5-verifier" -capture "$O/v5/capture" -producer "$v5" -historical "$O/v4/capture" -historical-root "$O/v4-source") > "$f/standalone-audit.json"
diff -I '"verifier_sha256"' "$DOC/retirement-f1/review.json" "$f/standalone-audit.json"
