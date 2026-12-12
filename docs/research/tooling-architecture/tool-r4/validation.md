# Independent validation of completed-report admission

The tested [combined revision](https://github.com/RecastIR/forge/commit/c74154c1af48c7c5cc424d8e493471093f97a9b9) used official Go 1.27.4 on native Darwin arm64. CPython 3.12.16 and Unicorn 2.1.4 supplied independent comparisons. The worker digest was `ebdd7e54ced0214c5487ec7dee036c99148d8ce76441d5193155206ba3f89bd3` in both the [offline replay](offline.md) and [sealed job](lifecycle.md). No hosted allocation was used.

## What passed

| Boundary | Observation |
| --- | --- |
| Syntax and ownership | Selected upstream strict conformance tests, 100 diagnostic controls, 53 frozen dispositions, 21 synthetic plus eight compatibility controls. [Independent replay](offline.json) |
| Generic policy and projections | 87 cases, 34 inventory and precedence controls, 14 lazy controls, three retained A1.CPU.2 reports. Historical selection and comparisons in [the R2 replay](history/historical.json). The 40 shared loader controls also checked ordered provenance, exact filters, Make/CTest, isolated packaging and parser independence |
| Completed admission | [128 exact observations](corpus.json) including 19 acceptances and 109 rejections. All 54 archived observations matched, including every one of the 38 prior false accepts. Another 74 independent variations matched. Two additional persistent summary failures matched under the comparison below |
| Counterexamples | [Twenty compiled admission omissions and three generic stream omissions](omissions.json), [R1 lifetime and sixteen prototype omissions](history/r1.json), [twelve R2 input mutations](history/inputs.json), [twelve R2 omissions](history/omissions.json), [moved reader and limit omissions](resource-omissions.json) |
| Sealed sessions | [61 historical observations](lifecycle-r3.json) and [97 combined observations](lifecycle-r4.json), including the three compiled R3 omissions on both, physical removal and native exec trace |
| Producer and aggregate | Separate authorities. No producer admission from Go. [Structural and historical results, assertion failures and affected paths](qualification.md) |

[The corpus driver](corpus.py) pins integrated main and checks the producer tree and the actual authority files at that identity. It reconstructs the archived inputs independently of the new command. Every original case checks XML and inventory digests, Python status and stderr. New transformations operate on real Dev XML and configuration, with Python constructing command digests and expected success or rejection specified before comparison. Each ordinary comparison starts with a nonempty summary, checks exact status, empty stdout, complete stderr and resultant file bytes. The same comparisons ran through a real sealed session and directly against its worker.

The adverse matrix includes missing obligations from both inputs, nonmandatory failures, repeated names, mixed failures, late or split truncation on either channel, method and terminal structure, run binding, command and group membership, lexical paths, Unicode digests, duplicate keys, numeric types, invalid durations, watchdog and review thresholds, overlapping or exactly touching intervals and large integer timestamps. The final eight controls close three gaps found on review of `bf2047e`. Python rejects 4,301-digit metadata integers and Unicode 17-only decimal digits, and accepts integer `-0` as zero. The initial 120 comparisons passed before that expansion. These checks do not establish full equivalence for arbitrary malformed inputs.

The two error cases set the summary destination to an existing directory for one otherwise successful admission and one rejection. Require status 1, empty stdout, no summary-file creation, the failed stage and both the OS exception class and full error text. Keep the exception chain including the unsuccessful incomplete-note retry. Only interpreter traceback headers and indented frames are excluded from the byte comparison. [Raw Python and Go stderr](corpus.json) retain both runs. Explicit CLI tests also check malformed invocation, D02, XML failure, output writer failure and absence of partial publication. [Limit tests](resources.md) check typed outcomes separately from Python.

[The omission driver](omissions.py) overlays one compiled change at a time. Each of the first sixteen R1 obligations and the additional run, summary digest, dependency and skip-code obligations has an independent negative specimen. Every intact worker matched Python before the weakened worker wrongly succeeded. All three generic stream mutations failed the ordered-truncation test. The prior 29 mutation rejections comprise twelve comparator changes and seventeen compiled policy/inventory changes. Retain the [original ledger](history/historical.json) at the matching 54-name selection. The historical adapter changes no current required name.

## Reproduction

Use the [R2 preparation procedure](../tool-r2/validation.md#prepare-inputs) to supply clean `C`, `M` and `H`, historical objects, a verified driver and separate caches. Supply `I` at the [main identity in the table](README.md#reviewed-inputs), `B` at the common base, `R2` and `R3` at their acceptance commits and `W` as a fresh detached linked checkout at the combined revision. Use physical absolute paths and an external private `OUT`. Export the variables before running. Use the integration branch as the current directory for the review harnesses. The expression `$R` below always refers to the combined evidence directory. Never write the output into the checkout being sealed.

```sh
export D=docs/research/tooling-architecture R="$PWD/docs/research/tooling-architecture/tool-r4"
export C M H I B R2 R3 W OUT A FORGE_CTEST_JUNIT_GO
export GOTOOLCHAIN=local GOENV=off GOWORK=off GOFLAGS= GOPROXY=off GOSUMDB=off PYTHONDONTWRITEBYTECODE=1
mkdir -p "$OUT/history"
python3.12 -B "$R/history.py" reader "$OUT/history"
GOMODCACHE="$R1_CACHE" python3.12 -B "$R/history.py" prototype "$OUT/history"
python3.12 -B "$R/omissions.py" "$OUT/omissions.json"
python3.12 -B "$R/corpus.py" "$OUT/bare.json" "$WORKER"
python3.12 -B "$D/junit-policy/selection_checks.py" --binary "$WORKER"
```

For the sealed comparison establish at `W` following [the job protocol](lifecycle.md). Keep the script and capability in the caller's private storage. Run from `W` and ensure retirement on every path. The research driver invokes Python and Git for expectation construction only. Its protected child receives only the new operation and explicit evidence inputs.

```sh
python3.12 -B "$R/corpus.py" "$OUT/protected.json" "$entry" run "$job" "$owner" "$session" "$receipt" --
```

Compare the two `results` arrays. The committed record adds their equality, the tested revision and worker digest, and the separate bare summary exceptions. Temporary paths in raw diagnostics vary by replay. The [offline procedure](offline.md), [lifecycle harness](lifecycle.md#reproduction), [resource campaign](resources.md), [cost driver](performance.md) and [assessment](qualification.md#reproduction) document the additional inputs.

### Historical controls

* The [host adapter](history.py) works in a temporary copy. Use a separate prepopulated R1 cache from `go mod download all` in a disposable copy of `tool-r1/xml`. The first offline prototype attempt lacked those research modules. For native Darwin arm64 the adapter selects the corresponding distribution and target flags, adjusts the device integer width and uses libproc to identify the executed image. It leaves the obligations, mutations and original research files intact.
* Both `H` and `C` ran the matching 31 unchanged v2 tests. Darwin initially encountered a temporary-path alias. With a physical temporary directory, 30 passed on each. The remaining control explicitly requires socket creation to fail, which the local Darwin network sandbox did not enforce. A root container also invalidated the write-denial test. The [successful replay](history/v2.txt) used unprivileged Linux arm64 locally with networking disabled and [a socket-denial filter](deny.py). At `H`, historical `test_probe.py` passed ten on Darwin and skipped the absent failing device. The [same write-failure test](history/write-error.txt) passed with Linux `/dev/full`.
* For the v2 replay mount `H` and `C` read-only. Set `INPUT` to an external directory containing the supplied `deny.py` and the official Go 1.27.4 Linux arm64 archive as `go.tar.gz`, verified SHA-256 `3392582988a273a87ab5043ee1b2c9c17a2c3c00580bf9326c47a2e0aaaeac92`. The local image contains CPython 3.12.14.

```sh
docker run --rm --user 1000:1000 -e HOME=/tmp --platform linux/arm64 --network none --pull never \
  -v "$INPUT:/input:ro" -v "$C:/current:ro" -v "$H:/history:ro" \
  python@sha256:dbbe4ceb97851e2e5fa83798b239811f871cb743b259ba3563737349f6bcfaa0 sh -ec '
    tar -C /tmp -xzf /input/go.tar.gz
    export FORGE_CTEST_JUNIT_GO=/tmp/go/bin/go PATH=/tmp/go/bin:$PATH
    for w in /history /current; do
      cd "$w"
      python -IB /input/deny.py tests/integration/test_ctest_junit_provisioning.py -v
    done'
```

### Local quality checks

* In `tools`, run `go test -count=1 -buildvcs=false -mod=vendor ./...`, `go vet -buildvcs=false -mod=vendor ./...` and repeat the tests with `CGO_ENABLED=1 -race`. All passed. Vendored builds used CGO disabled. The race run instruments Go packages and exercises their test paths. It supplies no native guest or C++ sanitizer qualification. Changed project Go sources passed gofmt. Both shell entry points passed `sh -n`. The development Make target and legacy provision, verify and run modes directed users to sealed sessions. The archive probe and compiler check passed with native Rosetta detection available.
* [Six bounded fuzz runs](history/go.txt) passed with two workers and 15 seconds per target. With the flags above run `go test -run '^$' -fuzz '^FuzzNAME$' -fuzztime 15s -parallel 2 ./PACKAGE` for ScanReport and Mandatory in ctest-junit, Lift and ConfiguredInventory in internal/ctestadmission, Admission in internal/ctestreport and Receipt in internal/ctestsession. A first module campaign and the full repeat after numeric corrections both passed. No unbounded coverage claim follows.
* All 15 process inventory tests passed using the direct Homebrew Python 3.12.16 launcher on main, common and combined. With the virtual-environment launcher the same Sanitize command binding failed on all three. Tests exercise a disposable invocation fixture. Workspace and workspace-reference controls passed 12 and two. See the [separate qualification assessment](qualification.md) for inherited assertion failures and the initial sandbox restriction.
* `make format-check` and `make lint` passed with the repository's pinned LLVM 23.1.5, Conan 2.34.0 and a private copy of the local package cache. Clang-tidy analyzed 157 translation units and reported warnings in unchanged C++ files. Earlier attempts selected LLVM 23.1.7, lacked the lint configuration or used an empty CLI11 cache. The successful attempt used the existing pinned tools, `CACHE_ONLY=1 make provision PRESET=lint` and the unmodified quality targets. Actionlint passed. The selected upstream conformance tests and independent re-vendor comparison followed the [R2 dependency review](../tool-r2/validation.md#prepare-inputs). No production workflow, full native CTest run or hosted job was launched.
