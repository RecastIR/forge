# Portable validation and reproduction

Run from the repository root on the reviewed checkout, with the original Git objects available. This investigation used Linux amd64, Python 3.12.14 with the default 4,300-digit integer limit, Unicorn 2.1.4, Conan 2.34.0, CMake/CTest 4.5.1, GNU Make and GNU time 1.9. The official go1.27.4 Linux amd64 archive matched SHA-256 `7226736c2339719cda28fbf3a54d71aa63bcefe376e98cef00034268dab24840`. Provision dependencies before the offline build.

For candidate validation use [the 2s reproduction](selection.md#portable-validation). The commands below describe the reviewed research checkout.

## Reviewed commands

```sh
set -eu
base=9c55afbbfa141a3baaf2ffefcc9307586b54c081
d=docs/research/tooling-architecture/junit-integration
p=docs/research/tooling-architecture/junit-policy
binary="$PWD/build/tools/bin/ctest-junit"
export GOTOOLCHAIN=local GOWORK=off GOENV=off GOFLAGS= GOPROXY=off GOSUMDB=off
export GOCACHE="$PWD/build/tools/cache"
mkdir -p build/tools/bin "$GOCACHE"
python3.12 -I -B "$p/selections.py"
(
  cd tools
  go version
  env -i PATH="$PATH" LC_ALL=C GOTOOLCHAIN=local GOWORK=off GOENV=off \
    GOPROXY=off GOSUMDB=off GOFLAGS= CGO_ENABLED=0 GOCACHE="$GOCACHE" \
    go build -mod=readonly -trimpath -buildvcs=false -o "$binary" ./ctest-junit
  go version -m "$binary"
  go list -mod=readonly -deps -f '{{if not .Standard}}{{.ImportPath}}{{end}}' ./ctest-junit
  go test -mod=readonly -count=1 ./...
  go vet -mod=readonly ./...
  go test -mod=readonly -race -count=1 ./ctest-junit
  for f in FuzzScanReport FuzzMandatory FuzzLift; do
    go test -mod=readonly -run '^$' -fuzz="^$f$" -fuzztime=15s -parallel=2 ./ctest-junit
  done
  go vet "../$d/builds.go"
  go build -mod=readonly -o ../build/builds "../$d/builds.go"
)
test -z "$(gofmt -l "$d/builds.go" tools/ctest-junit)"
python3.12 -B "$p/compare.py" --binary "$binary" --record build/equivalence.json \
  --inventory-record build/inventory-equivalence.json
python3.12 -B "$p/mutations.py" --binary "$binary" --record build/mutations.json \
  --inventory-record build/inventory-mutations.json
python3.12 -B "$d/test_probe.py" -v
python3.12 -B "$d/build_check.py" >build/build-controls.json
build/builds >build/repeat.json
python3.12 -B "$d/bench.py" >build/callers.log
```

Run measurements separately from fuzzing and other CPU-intensive checks. The benchmark uses Linux `/proc`, GNU time on PATH and a fresh subprocess per memory observation. Keep new records under ignored `build`. Compare outcomes and identities independently of timing samples. The build experiment requires the exact native Linux amd64 toolchain. The race check uses a working C compiler separately from the CGO-disabled product.

```sh
for suite in integration/test_qualify_native_ctest differential/test_coverage \
  differential/test_qualification differential/test_qualification_evidence \
  differential/test_memory_qualification differential/test_memory_dependencies \
  differential/test_qualification_scalability integration/test_memory_events \
  integration/test_memory_variants integration/test_memory_event_reference; do
  python3.12 -B "tests/$suite.py"
done
python3.12 -B "$p/footprint.py" --base "$base" --record build/after.json
cmp "$d/applicability.json" build/after.json
python3.12 -B "$d/proposal.py" "$base" >build/review.json
cmp "$d/transitions.json" build/review.json
python3.12 -B tests/differential/qualification.py --base-ref "$base" \
  --structural-only --format json >build/structural.json
python3.12 -B tests/differential/qualification.py --base-ref "$base" \
  --format json >build/historical.json
FORGE_STYLE_BASE="$base" cmake -DFORGE_RUNTIME_ONLY=ON -DACTION=format-check -P cmake/quality.cmake
git diff --check "$base"
```

## Findings

- The pin, module, package, flags, standard library dependency check, tests, vet, formatting and reader race checks passed. Six packages passed and region-cache has no tests. Fuzz runs passed with 56,915 parser, 163,453 mandatory and 311,690 lift executions. The [build controls](build-controls.json) and [paired builds](builds.json) matched the isolated executable.
- The [comparison](../junit-policy/equivalence.json) reproduced 53/53 frozen cases with zero failures, omissions or corpus errors, including the nested raw and self checks at authority `cc558b9006bb65249f23e8e842377638cc35475d`. All 21 supplemental and eight XML controls, 87 policy controls, 34 inventory/precedence controls, 14 lazy checks and three retained A1.CPU.2 comparisons matched their declared dispositions. All 29 mutations were rejected, comprising 12 comparator, [15 policy](../junit-policy/mutations.json) and [two inventory](../junit-policy/inventory-mutations.json) defects. The principal comparison and both mutation records matched byte for byte. For [inventory](../junit-policy/inventory-equivalence.json), the Linux executable digest and [recorded diagnostic text](inventory-delta.json) differed. Every other field matched. The [explanation](diagnostics.md#ordering-and-adapter-requirements) applies to later reruns too.
- [Eleven focused tests](test_probe.py) passed, including strict types and duplicate-key rejection, interrupted and unavailable commands, statuses 1–5 with real failures on `/dev/full`, genuine successful and unsuccessful producer inputs, corrupted admission fields, changed XML across phases and disposable native and Release shell copies with stubbed Make. A separate real Make export and CTest listing selected the exact 54 and seven names among 86 retained names plus two decoys. No native code was executed by the CTest listing.
- Core Python suites passed 5, 58, 78 and 66 tests respectively. Two focused `BuildConfig` methods passed for worker validation and nested qualification evidence. The other six suites discovered 203 tests with 186 passing and 17 optional skips for unavailable LLVM readobj/opt and unsupplied fresh reference captures. No new reference execution claim.
- Pre-change and final [footprints](applicability.json) matched byte for byte. Structural and historical checks returned zero with no contract changes or validation failures. The first historical attempt lacked Git object `00e0f7c5ab922405c6aa533a58b0ac733831e81f`. Fetching the original historical objects including PR heads 46, 48 and 65 allowed full replay. The original pilot verified 464 observations per backend across five backends. The 39-file support audit retains its previously changed source status. No ordinary execution evidence was imported.
- Python syntax and indentation, JSON structure and duplicate keys, TSV coordinates and bindings, relative documentation links and fragments, new Go formatting and whitespace were checked. The normal `make format-check` lacked the LLVM 23 SDK. The repository quality script passed using standalone clang-format 23.1.5 via the command above. Offline `make provision PRESET=lint CACHE_ONLY=1` requires native Linux arm64 and `make lint` lacked that provisioned build. No full C++ lint, native build, sanitizer, Darwin, Windows, matched comparison, hosted CI or qualification campaign ran.

## Decision update

The [acceptance record](decisions.md) applies to [the reviewed research revision](https://github.com/RecastIR/forge/tree/0b5643d1d2a078a91acd0b8614d20b6bd30e8a12/docs/research/tooling-architecture/junit-integration). The experiments and measurements above describe that revision. The isolated `selections.py` check reproduces the historical shadow only. It is excluded from the proposed active qualification path.

Re-run the footprint, proposal and qualification commands above for the amendment. Compare against the unchanged applicability record and check that all four reviews feed one proposed transition per selected case. Verify rollback to the original ID, unchanged semantic fields and form links, shared data and loaders in scope, no generator dependency, and unresolved future digests. Re-run these checks against any revised baseline and final implementation before requesting activation.

## Research lifetime and publication

[Report extraction](reports.py), [benchmark](bench.py), [adapter](adapter.py) and [controls](test_probe.py) use the existing Python caller APIs to evaluate alternatives, including conditional producer delegation. Their patched hooks, synthetic inputs and local timeout are test-only. Reassess the [Go build driver](builds.go) and [disposable wrapper](build_check.py) at 2d.2. Replace these experiments with actual reviewed caller tests when adopted. The [proposal generator](proposal.py) is specific to this base and proposed order. Expire it on drift. Preserve the evidence and exact source revision for replay. No experiment is a production dependency.

All eight workflow triggers were inspected. Forge CI includes draft pull requests targeting main. Other push filters name unrelated research branches. There is no `pull_request_target` trigger. Use the established `[skip ci]` commit marker for this draft, then verify the published head and registered runs. Required checks can remain pending. No dispatch, retry, merge or release of the hold is authorized.
