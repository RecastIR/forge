# Offline reproduction

Use Darwin ARM64, the pinned Python 3.12.16 environment with Unicorn, Go 1.27.4, cached Conan packages and LLVM 23.1.5. Use physical, disposable paths. The Q2a offline setup records the tool and cache locations. Set `B` to a clean checkout of correction producer `8605686101f33480c2cfcef4ef530fef8f260eca`, `BASE` to measured Q2a `6aa3e561faf259dd6cd56a8614bec52921e1a957`, `Q2` to measured Q2 `93cb27253d81787677b48e06f60c4bf9cf6ea442`, and `DISPOSABLE` to a detached clean worktree of the correction producer. Set `Q` to the absolute path of this bundle, `O` to a fresh output directory, and `GO_ARCHIVE` to the pinned Darwin Go archive. Keep the authorized scope to synthetic controls and offline reads or tooling.

## Witnesses and controls

```sh
set -eu
export B BASE Q2 Q O DISPOSABLE GO_ARCHIVE
export WORKER_REV=8605686101f33480c2cfcef4ef530fef8f260eca
export CAND=6aa3e561faf259dd6cd56a8614bec52921e1a957
export TMPDIR="$O/tmp" OUT="$O/tool" GOCACHE="$O/cache" GOPATH="$O/gopath" GOMODCACHE="$O/empty"
export GOTOOLCHAIN=local GOENV=off GOWORK=off GOFLAGS='' GOEXPERIMENT='' GOPROXY=off GOSUMDB=off CGO_ENABLED=0
mkdir -p "$O/checks" "$O/package" "$TMPDIR" "$GOCACHE" "$GOPATH" "$GOMODCACHE"
cd "$B"
test "$(git rev-parse HEAD)" = "$WORKER_REV"
test "$(git -C "$BASE" rev-parse HEAD)" = "$CAND"
(cd "$Q" && shasum -a 256 -c SHA256SUMS)
python3.12 -B "$Q/witness.py" > "$O/witnesses.json"
python3.12 -B "$Q/omissions.py" > "$O/omissions.json"
prior=docs/research/tooling-architecture/tool-r7-q2a
for i in 11 15 16 17 18 19 20 21 22 23 24
do
  python3.12 -B "$prior/omissions.py" "$i" intact
  python3.12 -B "$prior/omissions.py" "$i" altered
done > "$O/retained-omissions.jsonl"
for name in test_negative_evidence test_invocation test_quarantine test_retirement test_differential test_workspace
do
  python3.12 -B "tests/differential/$name.py" -v
done
```

## Source and assertion attribution

The pinned Unicorn control uses the host's JIT permission. Rerun the affected module in an authorized native shell if the sandbox interrupts the process. The complete runs exit 1 with nine coverage failures and four qualification-evidence failures, respectively. The normalized logs must match the archived Q2a diagnostics.

```sh
for label in baseline candidate
do
  root=$BASE
  if [ "$label" = candidate ]; then root=$B; fi
  for name in test_coverage test_qualification_evidence test_qualification
  do
    rc=0
    (cd "$root" && python3.12 -B "tests/differential/$name.py" -v) > "$O/checks/$label.$name.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$O/checks/$label.$name.log.exit"
  done
done
python3.12 -B "$Q/attribution.py" > "$O/regression.json"
for label in baseline corrected
do
  root=$BASE
  if [ "$label" = corrected ]; then root=$B; fi
  (cd "$root" && python3.12 -B tests/differential/qualification.py --base-ref d162439b4e30b2feffe8c388c75e24e6527afcff --structural-only --format json) > "$O/checks/$label.structural.json"
  (cd "$root" && python3.12 -B tests/differential/qualification.py --base-ref d162439b4e30b2feffe8c388c75e24e6527afcff --format json) > "$O/checks/$label.historical.json"
done
archive=docs/research/tooling-architecture
tar -xOf "$archive/tool-r7-q2/evidence/checks.tar.gz" checks/adler.final.log > "$O/checks/adler.base.log"
python3.12 -B "$archive/tool-r7-q2a/preflight.py" > "$O/preflight.json"
pub=docs/research/compilation-units/integration
sh "$pub/sealed.sh" "$DISPOSABLE" corrected
tar -xOf "$archive/tool-r7-q2a/evidence/checks.tar.gz" checks/corrected.sealed.json > "$O/checks/baseline.sealed.json"
sed '/^func main() {/,$d' "$pub/bindings.go" > "$O/package/bindings.go"
cp "$pub/qualification.go" "$O/package/qualification.go"
cp "$Q/assessment.go.txt" "$O/package/assessment.go"
go run "$O/package/"*.go
```

## Historical and quality checks

```sh
git diff --exit-code 9cd7c5de181c1791d5a5c73319f3993c93f08023 HEAD -- "$archive/tool-r7-q2" "$archive/tool-r7-q2a"
for generation in q2 q2a
do
  pinned="$archive/tool-r7-$generation"
  (cd "$pinned" && shasum -a 256 -c SHA256SUMS)
  mkdir -p "$O/$generation/checks"
  for file in observations.json history.json
  do
    tar -xOf "$pinned/evidence/checks.tar.gz" "checks/$file" > "$O/$generation/checks/$file"
  done
done
(cd "$Q2" && O="$O/q2" WORKER_REV=93cb27253d81787677b48e06f60c4bf9cf6ea442 CAND=d2b5e9850d423aacb5df9c34719a29a76c9d3e6c python3.12 -B "$B/$archive/tool-r7-q2/observations.py" replay)
(cd "$BASE" && O="$O/q2a" WORKER_REV="$CAND" CAND=93cb27253d81787677b48e06f60c4bf9cf6ea442 python3.12 -B "$B/$archive/tool-r7-q2a/observations.py" replay)
export BUILD_ROOT="$O/quality" FORGE_STYLE_BASE="$CAND" CMAKE_BUILD_PARALLEL_LEVEL=1 FORGE_LINT_JOBS=1
make format-check
CACHE_ONLY=1 make provision PRESET=lint
make lint
actionlint
shellcheck tools/test-forge.sh
bash -n tools/test-forge.sh
git diff --check 9cd7c5de181c1791d5a5c73319f3993c93f08023 HEAD
```
