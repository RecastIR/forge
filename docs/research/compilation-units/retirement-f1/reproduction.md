# Reproduce the F1 review

Use the trusted Forge repository with the named Git objects, Go 1.27.4,
system Python for the Darwin libproc test and Python 3.12 for the existing
archive and repository tooling. Run from the repository root in a POSIX shell.
The retained audit and fresh campaign are separate sequences. Use a new
scratch directory for each. The LLVM mechanism matrix stays unselected.

## Common setup

```sh
set -eu
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOFLAGS=
export CGO_ENABLED=0 GOOS=darwin GOARCH=arm64
test "$(go version)" = 'go version go1.27.4 darwin/arm64'
DOC=docs/research/compilation-units/retirement-f1
producer=9d714ca5143b59d6401995bb652bb3b427136dd6
reviewed=d04c48292d173587a19da757d519af5b62e1b801
preceding=afe5209af0896f266e1ddb78521cb753bddf045d
mkdir -p build/tmp
F=$(mktemp -d "$PWD/build/tmp/terminal-check.XXXXXX")
OUT="$F/results"
mkdir "$OUT"
go -C tools/compilation-units build -mod=readonly -o "$OUT/bootstrap" .
```

## Review the publication without running retained programs

At the published revision run common setup, then the two blocks below.
Only freshly compiled programs run. The original v4 producer's matching
source tree lets the relabelling control reach binary metadata validation.
A rebuilt bootstrap verifier may have a different SHA-256. With the same
verifier, `cmp` must match the full report.

```sh
(cd "$DOC" && shasum -a 256 -c SHA256SUMS)
priorEvidence=docs/research/compilation-units/retirement
(cd "$priorEvidence" && shasum -a 256 -c SHA256SUMS)
mkdir -p "$OUT/v4-source" "$OUT/v4"
git archive "$preceding" tools/go.mod tools/compilation-units tools/internal/research docs/research/compilation-units | tar -x -C "$OUT/v4-source"
go -C "$OUT/v4-source/tools/compilation-units" build -mod=readonly -o "$OUT/v4-verifier" .
python3.12 -B - "$priorEvidence/evidence.tar.gz" "$OUT/v4" <<'PY'
import sys,tarfile
with tarfile.open(sys.argv[1]) as a:
 assert len(a.getnames())==len(set(a.getnames())) and all(t.isdir() or t.isfile() for t in a)
 a.extractall(sys.argv[2], filter="data")
PY
python3.12 -B - "$DOC/evidence.tar.gz" "$F/extracted" <<'PY'
import sys,tarfile
with tarfile.open(sys.argv[1]) as a:
    assert len(a.getnames())==len(set(a.getnames())) and all(t.isdir() or t.isfile() for t in a)
    a.extractall(sys.argv[2], filter="data")
PY
go run "$DOC/review.go" -verifier "$OUT/bootstrap" \
  -capture "$F/extracted/capture" -producer "$producer" \
  -historical "$OUT/v4/capture" -historical-root "$OUT/v4-source" > "$OUT/review.json"
diff -I '"verifier_sha256"' "$DOC/review.json" "$OUT/review.json"
```

The original before-and-after runs used the same overlay on each live
revision. This equivalent replay uses Git exports under the ignored build
directory. The harmless Git child reports the enclosing checkout revision.
Paths, PIDs, stream digests and times can differ. Compare the retirement,
stream, inventory and replay outcomes in [the witness table](README.md#reproduction-before-correction).

```sh
cp "$DOC/witness.go.txt" "$F/witness.go"
shasum -a 256 "$F/witness.go"
for rev in "$reviewed" "$producer"; do
  src="$F/$rev"
  mkdir "$src"
  git archive "$rev" tools/go.mod tools/compilation-units tools/internal/research docs/research/compilation-units | tar -x -C "$src"
  printf '{"Replace":{"%s/tools/compilation-units/f1_witness_test.go":"%s/witness.go"}}\n' "$src" "$F" > "$F/overlay.json"
  go -C "$src/tools/compilation-units" test -mod=readonly -overlay "$F/overlay.json" -run '^TestF1Witness$' -count=1 -v .
done
```

## Fresh correction campaign

Run common setup again from a clean checkout at the corrected producer
commit. The producer commit already contains the Go harnesses and witness.
The publication commit adds the reports. All output paths below are fresh.
The exact source-bound build argv and environment are retained in
`capture/producer/build.json`.

```sh
test "$(git rev-parse HEAD)" = "$producer"
test -z "$(git status --porcelain)"
"$OUT/bootstrap" -root "$PWD" -prepare-build "$OUT/producer" >"$OUT/prepare.log" 2>&1 || { cat "$OUT/prepare.log"; exit 1; }
cat "$OUT/prepare.log"
expected_block() {
  result=0
  "$@" || result=$?
  if [ "$result" -ne 2 ];then echo "unexpected exit $result" >&2;return 1; fi
}
expected_block "$OUT/producer/runner" -root "$PWD" -build-manifest "$OUT/producer/build.json" -out "$OUT/capture" > "$OUT/blocked.log"
expected_block "$OUT/bootstrap" -root "$PWD" -verify "$OUT/capture" > "$OUT/replay.json"
cat "$OUT/blocked.log"; head -c 200 "$OUT/replay.json"; echo
shasum -a 256 "$OUT/producer/runner" "$OUT/capture/receipt.json"
go version -m "$OUT/producer/runner" > "$OUT/build-info.log"; head -12 "$OUT/build-info.log"
test -z "$(gofmt -l tools/compilation-units/*.go)"
go -C tools/compilation-units test -mod=readonly -count=1 -v . > "$OUT/darwin.log" 2>&1 || { tail -35 "$OUT/darwin.log"; exit 1; }
go -C tools/compilation-units vet -mod=readonly . > "$OUT/vet.log" 2>&1
CGO_ENABLED=1 GORACE=atexit_sleep_ms=0 go -C tools/compilation-units test -race -mod=readonly -count=1 -v . >"$OUT/race.log" 2>&1 || { grep -B2 -A3 FAIL "$OUT/race.log"; exit 1; }
go -C tools/compilation-units test -mod=readonly -run '^$' -fuzz '^FuzzRetirementReplay$' -fuzztime=15s -parallel=2 . > "$OUT/fuzz.log" 2>&1 || { cat "$OUT/fuzz.log"; exit 1; }
go -C tools/compilation-units test -mod=readonly -run '^TestTerminal' -count=1 -v . > "$OUT/focused.log" 2>&1
python3.12 -B docs/research/compilation-units/retirement/omissions.py > "$OUT/original-omissions.json"
go vet "$DOC/review.go"
go vet "$DOC/omissions/main.go"
go run "$DOC/omissions/main.go" > "$OUT/omissions.json"
for mode in darwin race focused fuzz; do tail -3 "$OUT/$mode.log"; done
```

Linux execution uses the existing local Ubuntu 24.04 ARM64 image
`sha256:10e4e5c703ae64f9436e671f066cbd14bafc78b668f2ccc74d7ca2a24a2aa9f4`,
an init process, a read-only checkout and private executable tmpfs.

```sh
(
export GOOS=linux GOARCH=arm64
go -C tools/compilation-units test -mod=readonly -c -o "$OUT/owner-linux.test" .
go -C tools/compilation-units build -mod=readonly -o "$OUT/linux-runner" .
)
docker run --rm --init --platform=linux/arm64 --network=none --pull=never --read-only --tmpfs /tmp:rw,exec,nosuid,nodev --mount type=bind,src="$PWD",dst=/checkout,readonly -w /checkout/tools/compilation-units ubuntu:24.04 "/checkout/${OUT#"$PWD"/}/owner-linux.test" -test.v -test.timeout=90s -test.run '^Test(Terminal|RunReleases|Observe|Owner|InstrumentedRetirement|RemainingDescendant|PositiveCommand|UnexpectedFailures|ExpectedRejection|Timeout|InputsAre|GeneratedArtifact|ExpectedInventory|FailFast|InterruptedCommand|OfflineHistorical|OfflineProcess|OfflineInventory)' > "$OUT/linux.log" 2>&1 || { grep -B2 -A3 FAIL "$OUT/linux.log"; exit 1; }
tail -3 "$OUT/linux.log"
for sys in darwin linux; do GOOS="$sys" GOARCH=arm64 go -C tools/compilation-units list -mod=readonly -deps -test -f '{{if not .Standard}}{{.ImportPath}} {{.GoFiles}} {{.TestGoFiles}}{{end}}' . > "$OUT/$sys-closure.log"; done
shasum -a 256 "$OUT/owner-linux.test" "$OUT/linux-runner" > "$OUT/linux-binaries.log"
```

The following reads reproduce the original verifier builds, historical
replays and the rehashed sensitivity campaign. The restricted archive
extraction treats every retained executable as data.

```sh
original=afe666e06457added4eb79a376232891ffb9f9ee
evidence=docs/research/compilation-units/evidence
mkdir -p "$OUT/original" "$OUT/old"
git archive "$original" tools/go.mod tools/compilation-units tools/internal/research docs/research/compilation-units | tar -x -C "$OUT/original"
go -C "$OUT/original/tools/compilation-units" build -mod=readonly -o "$OUT/old-verifier" .
python3.12 -B - "$OUT" <<'PY'
import json, hashlib, tarfile, sys
from pathlib import Path
out=Path(sys.argv[1])
for p in Path("docs/research/compilation-units/evidence/build1v").glob("*.tar.gz"):
 d=json.loads(p.with_suffix('').with_suffix('.json').read_text())
 assert p.stat().st_size==d["size"] and hashlib.sha256(p.read_bytes()).hexdigest()==d["sha256"]
 with tarfile.open(p,"r:gz") as archive:
  files=archive.getmembers()
  assert all(m.isfile() or m.isdir() for m in files) and len(files)==len({m.name for m in files})
  archive.extractall(out/"old",filter="data")
 print(p.name,d["sha256"])
PY
replay_historical() {
  rc=0
  "$1" -root "$2" -verify "$3" >"$OUT/$4.json" || rc=$?
  echo "$4 exit=$rc"
  test "$rc" -eq 2
  python3.12 -B - "$OUT/$4.json" "$5" <<'PY'
import json,sys
r=json.load(open(sys.argv[1]))
assert not r['native_qualified'] and r['status']==sys.argv[2]
PY
}
replay_historical "$OUT/old-verifier" "$OUT/original" "$OUT/old/capture" v3-original blocked
replay_historical "$OUT/bootstrap" "$PWD" "$OUT/old/capture" v3-linux blocked
replay_historical "$OUT/bootstrap" "$PWD" "$OUT/old/producer-build" v3-bootstrap failed
replay_historical "$OUT/bootstrap" "$PWD" "$OUT/old/capture/producer" v3-preparation not_run
for name in python-preflight go-preflight go-preflight-reviewed; do replay_historical "$OUT/bootstrap" "$PWD" "$evidence/$name" "$name" blocked; done
docker run --rm --init --platform=linux/arm64 --network=none --pull=never --read-only --tmpfs /tmp --mount type=bind,src="$OUT",dst=/review,readonly ubuntu:24.04 /review/linux-runner -root /review/original -verify /review/old/capture > "$OUT/v3-on-linux.json" && exit 1 || test "$?" = 2
priorEvidence=docs/research/compilation-units/retirement
(cd "$priorEvidence" && shasum -a 256 -c SHA256SUMS)
mkdir -p "$OUT/v4-source" "$OUT/v4"
git archive "$preceding" tools/go.mod tools/compilation-units tools/internal/research docs/research/compilation-units | tar -x -C "$OUT/v4-source"
go -C "$OUT/v4-source/tools/compilation-units" build -mod=readonly -o "$OUT/v4-verifier" .
python3.12 -B - "$priorEvidence/evidence.tar.gz" "$OUT/v4" <<'PY'
import sys,tarfile
with tarfile.open(sys.argv[1]) as a:
 assert len(a.getnames())==len(set(a.getnames())) and all(t.isdir() or t.isfile() for t in a)
 a.extractall(sys.argv[2], filter="data")
PY
replay_historical "$OUT/v4-verifier" "$OUT/v4-source" "$OUT/v4/capture" v4-original blocked
replay_historical "$OUT/bootstrap" "$PWD" "$OUT/v4/capture" v4-current blocked
replay_historical "$OUT/bootstrap" "$PWD" "$OUT/v4/capture/producer" v4-preparation not_run
docker run --rm --init --platform=linux/arm64 --network=none --pull=never --read-only --tmpfs /tmp --mount type=bind,src="$OUT",dst=/review,readonly ubuntu:24.04 /review/linux-runner -root /review/v4-source -verify /review/v4/capture > "$OUT/v4-on-linux.json" && exit 1 || test "$?" = 2
git diff --exit-code "$reviewed" HEAD -- "$priorEvidence" "$evidence" 'docs/research/compilation-units/*.ll'
go run "$DOC/review.go" -verifier "$OUT/bootstrap" \
  -capture "$OUT/capture" -producer "$producer" \
  -historical "$OUT/v4/capture" -historical-root "$OUT/v4-source" > "$OUT/review.json"
```

## Repository checks

Set `TOOLS` to the pre-existing Forge build tools directory containing the
local virtual environment, LLVM 23.1.5 and Conan cache. The lint preset
was already configured. These checks need no new provisioning. The
qualification comparison uses the original PR base.

```sh
export LLVM_CONFIG="$TOOLS/llvm-23.1.5/bin/llvm-config" FORGE_LINT_JOBS=2
export PATH="$TOOLS/venv/bin:$PATH" CONAN_HOME="$TOOLS/conan-cache"
make format-check
make lint
base=d162439b4e30b2feffe8c388c75e24e6527afcff
python3.12 -B tests/differential/qualification.py --base-ref "$base" --structural-only --format json >"$OUT/structural.json"
python3.12 -B tests/differential/qualification.py --base-ref "$base" --format json >"$OUT/historical.json"
for suite in test_qualification test_coverage test_qualification_evidence;do
  python3.12 -B tests/differential/$suite.py > "$OUT/$suite.log" 2>&1 || { tail -20 "$OUT/$suite.log"; exit 1; }
  tail -4 "$OUT/$suite.log"
done
python3.12 -B - "$OUT" <<'PY'
import json,sys
for mode in ['structural','historical']:
 d=json.load(open(sys.argv[1]+'/'+mode+'.json'))
 print(mode,sorted(d),len(d['observation_contracts']),sum(bool(o['changed_identities']) for o in d['observation_contracts']),len(d['validation_failures']),len(d['contract_changes_requiring_review']))
PY
git diff --check "$base" HEAD
git diff --exit-code "$reviewed" HEAD -- docs/research/compilation-units/evidence docs/research/compilation-units/retirement 'docs/research/compilation-units/*.ll'
```
