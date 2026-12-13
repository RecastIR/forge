# Reproduce the retirement assessment

Use a trusted checkout with the five Git objects in [the assessment](README.md)
and Go 1.27.4 already available. Commands below run from the repository root
in one shell on Darwin ARM64. They use fresh scratch paths and leave LLVM
unselected. Run the archive review at publication HEAD. To reproduce the
actual producer identity use a separate clean checkout at
`afe5209af0896f266e1ddb78521cb753bddf045d` for the fresh build and tests.
The later documentation commit has a different Git identity.

## Review the retained bytes

The archive includes binary evidence. Only the locally built verifier is
invoked here. The report requires the original and candidate Git objects
locally even though the latter was never integrated. Use Python 3.12 with
assertions enabled. The replay check requires a valid blocked control and
ten distinct contradictory copies.

```sh
set -eu
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOFLAGS=
export CGO_ENABLED=0 GOOS=darwin GOARCH=arm64
test "$(go version)" = 'go version go1.27.4 darwin/arm64'
DOC=docs/research/compilation-units/retirement
mkdir -p build/tmp
OUT=$(mktemp -d "$PWD/build/tmp/retirement-check.XXXXXX")
(cd "$DOC" && shasum -a 256 -c SHA256SUMS)
python3.12 -B - "$DOC/evidence.tar.gz" "$OUT/review" <<'PY'
import sys, tarfile
with tarfile.open(sys.argv[1], "r:gz") as bundle:
    assert len(bundle.getnames()) == len(set(bundle.getnames()))
    assert all(row.isfile() or row.isdir() for row in bundle.getmembers())
    bundle.extractall(sys.argv[2], filter="data")
PY
go -C tools/compilation-units build -mod=readonly -o "$OUT/bootstrap" .
python3.12 -B "$DOC/review.py" "$OUT/bootstrap" "$OUT/review/capture" > "$OUT/review.json"
cmp "$OUT/review.json" "$DOC/review.json"
```

## Fresh preflight and local corpus

Start with the same environment, new output path and bootstrap build as above.
A fresh `-prepare-build` needs clean sources. The following commands correspond
to the retained producer run with output paths parameterized. Each invocation
expects a new directory. The race run alone enables cgo. The independent
Darwin membership control uses `/usr/bin/python3 -ISB`. The compiled omissions
are constrained to the pinned native toolchain and replace the destructive
primitive even for the intact instrumented control.

```sh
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
python3.12 -B docs/research/compilation-units/retirement/omissions.py >"$OUT/omissions.json"
```

## Linux ARM64 control

Use an existing local Ubuntu 24.04 image. The recorded image ID was
`sha256:10e4e5c703ae64f9436e671f066cbd14bafc78b668f2ccc74d7ca2a24a2aa9f4`.
The executable temporary filesystem supports the launch-failure fixture,
and init handles orphan reaping. The Linux test binary SHA-256 for the
published run was `52f53a06b59e4e0f1d025d10bd8ce7090be9b7fb8f608448f4c11058bd64612b`.
The Linux verifier SHA-256 was
`d66276bc2fe4db33ebbaf49f50ed0e7a14d12675820187ffc45f2b5350581452`.
Do not expect local build paths or regenerated binary hashes to be identical.

```sh
(
  export GOOS=linux GOARCH=arm64
  go -C tools/compilation-units test -mod=readonly -c -o "$OUT/owner-linux.test" .
  go -C tools/compilation-units build -mod=readonly -o "$OUT/linux-runner" .
)
docker run --rm --init --platform=linux/arm64 --network=none --pull=never \
  --read-only --tmpfs /tmp:rw,exec,nosuid,nodev \
  --mount type=bind,src="$PWD",dst=/checkout,readonly \
  -w /checkout/tools/compilation-units ubuntu:24.04 \
  "/checkout/${OUT#"$PWD"/}/owner-linux.test" -test.v -test.timeout=90s \
  -test.run '^Test(RunReleases|Observe|Owner|InstrumentedRetirement|RemainingDescendant|PositiveCommand|UnexpectedFailures|ExpectedRejection|Timeout|InputsAre|GeneratedArtifact|ExpectedInventory|FailFast|InterruptedCommand|OfflineHistorical|OfflineProcess|OfflineInventory)' > "$OUT/linux.log" 2>&1
for sys in darwin linux; do
  GOOS="$sys" GOARCH=arm64 go -C tools/compilation-units list -mod=readonly -deps -test \
    -f '{{if not .Standard}}{{.ImportPath}} {{.GoFiles}} {{.TestGoFiles}}{{end}}' . > "$OUT/$sys-closure.log"
done
```

## Historical reads

Extract only checked data into an isolated directory. Build the original
verifier from trusted Git source solely for v3 offline verification.

```sh
original=afe666e06457added4eb79a376232891ffb9f9ee
evidence=docs/research/compilation-units/evidence
mkdir -p "$OUT/original" "$OUT/old"
git archive "$original" tools/go.mod tools/compilation-units tools/internal/research docs/research/compilation-units | tar -x -C "$OUT/original"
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
go -C "$OUT/original/tools/compilation-units" build -mod=readonly -o "$OUT/old-darwin-verifier" .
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
replay_historical "$OUT/old-darwin-verifier" "$OUT/original" "$OUT/old/capture" v3-original blocked
replay_historical "$OUT/bootstrap" "$PWD" "$OUT/old/capture" v3-linux blocked
replay_historical "$OUT/bootstrap" "$PWD" "$OUT/old/producer-build" v3-bootstrap failed
replay_historical "$OUT/bootstrap" "$PWD" "$OUT/old/capture/producer" v3-preparation not_run
for name in python-preflight go-preflight go-preflight-reviewed; do replay_historical "$OUT/bootstrap" "$PWD" "$evidence/$name" "$name" blocked; done
expected_block docker run --rm --init --platform=linux/arm64 --network=none --pull=never --read-only --tmpfs /tmp --mount type=bind,src="$OUT",dst=/review,readonly ubuntu:24.04 /review/linux-runner -root /review/original -verify /review/old/capture > "$OUT/v3-on-linux.json"
git diff --exit-code d162439b HEAD -- docs/research/compilation-units/evidence 'docs/research/compilation-units/*.ll'
```

## Repository checks

The recorded lint run used the existing cache, build virtual environment
and LLVM 23.1.5 installation under the original checkout's `build/tools`.
Set `TOOLS` to the equivalent local directory. Initial cache failure and
the successful retry are retained in `development/`. These repository checks
use no hosted runners. No guest instructions, production code or guest execution
contracts changed.

```sh
export PATH="$TOOLS/venv/bin:$PATH"
export LLVM_CONFIG="$TOOLS/llvm-23.1.5/bin/llvm-config" FORGE_LINT_JOBS=2
export CONAN_HOME="$TOOLS/conan-cache"
make format-check
make provision PRESET=lint CACHE_ONLY=ON
make lint
base=d162439b4e30b2feffe8c388c75e24e6527afcff
python3.12 -B tests/differential/qualification.py --base-ref "$base" --structural-only --format json > "$OUT/structural.json"
python3.12 -B tests/differential/qualification.py --base-ref "$base" --format json > "$OUT/historical.json"
for suite in test_qualification test_coverage test_qualification_evidence; do
  python3.12 -B tests/differential/$suite.py
done
git diff --check "$base"
git diff --exit-code "$base" -- docs/research/compilation-units/evidence 'docs/research/compilation-units/*.ll'
```
