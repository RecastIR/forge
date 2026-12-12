# R2 independent replay

Use an isolated checkout. The commands below write temporary products and regenerate R2 evidence. Preserve existing observations before repeating. No hosted runner or native test execution is required. Use CPython 3.12.14 with its default 4,300-digit integer limit, CMake/CTest 4.5.1, GNU Make, Git, Go 1.27.4 and a C compiler for the race detector. The two qualification regression suites also used Unicorn 2.1.4. The full R1 origin and archive ledger remains [available](../tool-r1/README.md#source-ledger).

## Prepare inputs

Start from the Forge root on the R2 branch. Use a verified Go installation. The official Linux amd64 archive SHA-256 is `7226736c2339719cda28fbf3a54d71aa63bcefe376e98cef00034268dab24840`. Check before extraction. The local build procedure also verifies the installed tree and driver against the pinned [distribution record](../../../../tools/ctest-junit-go-distributions.json).

```sh
export PATH="$GO_ROOT/bin:$PATH" FORGE_CTEST_JUNIT_GO="$GO_ROOT/bin/go"
export GOENV=off GOWORK=off GOTOOLCHAIN=local GOFLAGS= GOEXPERIMENT= CGO_ENABLED=0
export GOPROXY=off GOSUMDB=off PYTHONDONTWRITEBYTECODE=1
export GOCACHE="$PWD/build/r2-cache" GOPATH="$PWD/build/r2-gopath" GOMODCACHE="$PWD/build/r2-empty"
export D=docs/research/tooling-architecture
export R="$PWD/$D/tool-r2"
export C="$PWD/../pr112" M="$PWD/../auth" H="$PWD/../history" I="$PWD/../integrated"
export MAIN=1cc33fb916ac36853261f6abcadfb2fb3136cd81
mkdir -p "$GOCACHE" "$GOPATH" "$GOMODCACHE"
git fetch --no-tags origin 4229677841f8036888e3594e48a7541e592ee59c 266b3377029bb005b3edf36969c9b497425c5a00 \
  refs/pull/46/head:refs/r1/pr46 refs/pull/48/head:refs/r1/pr48 refs/pull/65/head:refs/r1/pr65
git worktree add --detach "$C" 3e7fca9a113c5dadccb4b7405dcc48244a5f7440
git worktree add --detach "$M" 8ad875fa00ec1c9030191f0a828325993e09a683
git worktree add --detach "$H" 00e7906d8ec7bc1a27661a16a4cc4ddbbdb7e6ec
git worktree add --detach "$I" "$MAIN"
```

The only external acquisition for dependency review was the selected module through the Go proxy and checksum database. Skip this block for an ordinary offline replay. Use a disposable copy for regeneration, then compare with the checked-in contract. The module information must name the exact upstream Git origin and revision. The record generator recomputes the h1 hashes from the archive, checks the upstream module file, compares vendored source bytes and verifies the license. The generated profile is a separately checked derivative. Never trust a regenerated contract as approval of its own inputs.

```sh
export REVIEW_CACHE="$PWD/build/module-review"
(
  cd tools
  export GOMODCACHE="$REVIEW_CACHE"
  GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org go mod download -json github.com/go-xml-experiment/xml
  go mod verify
  go mod vendor
  git diff --exit-code -- go.mod go.sum vendor
)
python3.12 -B "$R/offline.py" --record "$REVIEW_CACHE"
git diff --exit-code -- "$R/contract.json"
(
  cd "$REVIEW_CACHE/github.com/go-xml-experiment/xml@v0.0.0-20261108153755-5b6beafd8ca9"
  go test -mod=readonly -count=1 -run '^Test(StrictProfileConformance|NameProfiles|Errors|PredefinedEntityEdges|Positions|InputNotModified|StrictByteOrderMark|StrictDeclarationErrorPrefixes|MaxDepth)$' ./xmltext
)
```

## Offline candidate

The single candidate mode is `-mod=vendor`. The upstream test and unchanged historical commands retain their original module modes. The R2 build uses a fresh private compilation cache and no module cache. Its output destination must be absent. Use a stable, trusted tree for all comparisons. The unchanged v2 builder rejects the dependency in R2. It is used only in the historical checkout.

```sh
python3.12 -B "$R/name_profile.py" | cmp - tools/internal/ctestreport/profile.go
python3.12 -B "$R/offline.py" --output build/verified
python3.12 -B "$R/inputs_test.py"
build/verified --help
(
  cd tools
  go test -mod=vendor -count=1 ./...
  go vet -mod=vendor ./...
  gofmt -l ctest-junit internal/ctestreport "$R/testdata"
  CGO_ENABLED=1 go test -mod=vendor -race -count=1 ./internal/ctestreport ./ctest-junit
  for n in ScanReport Mandatory Lift; do
    go test -mod=vendor -run='^$' -fuzz="^Fuzz${n}$" -fuzztime=15s -parallel=2 ./ctest-junit
  done
)
(cd "$C/tools" && go build -mod=readonly -trimpath -buildvcs=false -o "$R/../../../../build/old" ./ctest-junit)
python3.12 -B "$R/diagnostics.py" build/old build/verified
python3.12 -B "$R/historical.py"
python3.12 -B "$D/junit-policy/selection_checks.py" --binary build/verified
python3.12 -B "$R/lab.py" build/verified
python3.12 -B "$R/omissions.py"
python3.12 -B "$R/stress.py"
```

[Historical replay](results/historical.json) used the 54-name binary and a disposable copy of R2 with exactly those historical selection bytes. Both generated the same comparison digest. Each passed 53 dispositions including five CLI-only cases, 21 supplemental and eight additional XML controls, 87 policy cases, 34 inventory and precedence cases, 14 lazy acquisitions and three retained A1.CPU.2 reports. The original revision rejected 12 comparator and 17 compiled mutants. Inventory checks compare typed failures and required text. Go JSON library prose can alternate between “cannot” and “unable to” across runs. Preserve the original expectations.

The current selection check passed all 40 controls, ordering, regex bytes, packaging and actual Make/CTest transport against a disposable registration. [Current replay](results/current.json) authenticates the producer tree, split archive, members, report and inventory hashes before comparing V1 and all ordered stream digests for every occurrence. The independent comparator clears the source bytes before inspection. Direct policy results are compared against the previous candidate with four explicit integration corrections. The R1 admission overlay is generated only in a temporary directory. It must match exact exit, stdout, stderr and summary bytes on all 54 cases. Fourteen missing/FIFO inventory controls also pass. See [omission outcomes](results/omissions.json) for the twelve additional compiled mutants and [resource trials](results/resources.json) for the ten stress inputs.

## Measurements and qualification

Run each campaign serially. The compilation-cache sweep uses the same build flags for the dependency-free extended control and vendored reader. [Method and raw observations](measurements.md)

```sh
GOMAXPROCS=2 python3.12 -B "$R/measure.py" warm cli
GOMAXPROCS=4 python3.12 -B "$R/measure.py" builds
python3.12 -B "$R/impact.py" "$I"
python3.12 -B tests/differential/qualification.py --base-ref "$MAIN" --structural-only --format json >build/structural.json
python3.12 -B tests/differential/qualification.py --base-ref "$MAIN" --format json >build/historical.json
git diff --check 5dd4d5718283af9f5621ff8b6ad5a69cc523ca77
```

[Validation ledger](results/validation.json) records both qualification modes with zero validation failures, the bounded fuzz runs, observed quality blockers and existing failed assertions. Module tests, vet, formatting, race and all three fuzz targets passed. The following checks remain unsuccessful and are reported separately.

```sh
python3.12 -B tests/differential/test_coverage.py
python3.12 -B tests/differential/test_qualification_evidence.py
make format-check
make lint
```

The coverage suite had nine failures across 59 tests and qualification evidence had four across 66. Case names, expressions and assertion results match [the earlier record](../junit-integration/reconciliation-results.json). The candidate still changes four whole-file bindings. No assertion was relaxed. Repository C++ formatting stopped because LLVM 23 was unavailable. Lint requires its unprovisioned preset. No Darwin host, production registration, active verifier transition or hosted execution was exercised.
