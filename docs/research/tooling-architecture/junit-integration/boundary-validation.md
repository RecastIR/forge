# TOOL.2d.2b.1 · Validation and resource observations

[Responsibility assessment](boundary.md) · [D14 amendment](decisions.md#accepted-tool-d14-amendment-for-2b1) · [Interface and handoff](provisioning.md) · [Results](boundary-results.json) · [Paired samples](boundary-measurements.json) · [Process traces](boundary-processes.json)

## Assembly restriction and F1 closure

The maintainer accepted the [v2 design at `869d3ae`](https://github.com/RecastIR/forge/tree/869d3ae7b4fe654a5fbd8ac6c8478eb9ae53c43a/docs/research/tooling-architecture/junit-integration) and the reader-specific restriction in [D14](decisions.md#accepted-tool-d14-amendment-for-2b1). The original [assembly experiment](boundary.md#input-discovery-limits-and-owner-decision), 28-test results, process traces and timings below remain observations of that revision. No further optimization or resource trial was performed.

On Linux amd64 with offline Go 1.27.4, all **31** [provisioning tests](../../../../tests/integration/test_ctest_junit_provisioning.py) passed, including the previous 28. The three added tests also ran individually against the reviewed implementation. Each failed its assertions there after successful provisioning. The old verifier reported generic drift for changes and both warm rebuilds accepted the assembly.

| Added control | Positive prerequisite | Observed restriction |
| --- | --- | --- |
| `test_assembly_added_to_quick_session` | A fingerprinted session ran successfully. Only `probe.s` was added. | Ordinary use left the quick path. Both `run` and `verify` rejected the named assembly, as did the warm rebuild. |
| `test_transitive_assembly_becomes_active` | The reader imported a package importing a leaf. Provisioning, verification and use succeeded with an inactive leaf assembly file and active assembly in an unrelated package. | Changing only the leaf build constraint from the negated host OS to the host OS caused all three operations to reject the leaf and filename. |
| `test_assembly_appears_before_post_build_discovery` | A real compiler invocation succeeded. The test then introduced assembly before the second discovery. | The writer reported `source_drift` with package and filename, cleaned staging and retained the old binary and receipt set. |

Run the lifecycle command in [reproduction](#reproduction). For the negative comparison, copy only the updated test file to a disposable checkout of `869d3ae` and run `python3.12 -B tests/integration/test_ctest_junit_provisioning.py -v Provisioning.<test_name>` for each row. With that same offline environment, the following command in the unmodified module listed 22 standard packages containing active assembly and zero local packages. All standard packages remained eligible.

```sh
(cd tools && CGO_ENABLED=0 go list -mod=readonly -trimpath -buildvcs=false -deps \
    -f '{{if .SFiles}}{{.Standard}} {{.ImportPath}}{{end}}' ./ctest-junit)
```

### Reusing an assembly-bearing v2 session

A separate disposable worktree at `869d3ae` produced an actual cached assembly artifact. The original reader ran the Release filter successfully. Its receipt listed `probe.s` and omitted `probe.inc`. To reproduce, set `FINAL` to the corrected checkout's absolute path, keep the disposable worktree at the same Git revision throughout and use the offline environment above.

```sh
printf '#include "probe.inc"\n' >tools/ctest-junit/probe.s
printf '#define NUMBER 1\n' >tools/ctest-junit/probe.inc
receipt=$(make --no-print-directory tools-ctest-junit) || exit "$?"
executable="$PWD/build/tools/bin/ctest-junit"
./tools/build-ctest-junit.sh run --receipt "$receipt" --executable "$executable" -- \
    --policy --suite release --ctest-regex
sha256sum "$receipt" "$executable" >pair.sha256
cp "$FINAL/tools/provision_ctest_junit.py" tools/provision_ctest_junit.py
printf '#include "missing.inc"\n' >tools/ctest-junit/probe.inc
```

The first four commands below each returned 1 with empty stdout. Both consumption commands reported `stale_inputs` and both builds reported `unexpected_dependency`. All named `active local assembly in github.com/RecastIR/forge/tools/ctest-junit: probe.s`. The diagnostic establishes that discovery reached the restriction even though the verifier identity also changed. The cold root published no executable or receipt. The pair still matched its original hashes, including executable SHA-256 `835168f7b426619e2cf08154448a9ddf34ae2432fd81dd05dc8a6a77f5ee2ba7`.

```sh
./tools/build-ctest-junit.sh run --receipt "$receipt" --executable "$executable" -- \
    --policy --suite release --ctest-regex
./tools/build-ctest-junit.sh verify --receipt "$receipt" --executable "$executable"
./tools/build-ctest-junit.sh
BUILD_ROOT=uncached ./tools/build-ctest-junit.sh
sha256sum -c pair.sha256
```

### Final applicability

The normal reader retained the [measured executable digest](#before-and-after). Reprovisioning, full verification, protected Release filter use and regeneration of [the prospective proposal](transitions.json) passed. Go module tests, vet, focused gofmt, reader race tests, all three bounded fuzz targets, 40 selection controls and 11 integration probes passed again.

The [policy replay](selection.md#portable-validation) matched all 53 frozen cases, 87 policy cases, three retained reports, 34 inventory and precedence controls and 14 lazy checks. The principal equivalence record and both compiled mutation records (15 policy and two inventory rejections) matched the retained bytes. The inventory record differed from the reviewed run only in Go's documented “cannot” versus “unable to” wording.

Structural and historical replay found no validation failures. The ten Python suites reproduced the exact [source drift](#source-applicability-and-comparison) on 410 tests with 17 skips. No additional failures or authority changes accompanied F1 closure.

## Portable validation at the reviewed v2 revision

The Linux amd64 environment reported Linux 6.18.64, glibc 2.41, five visible CPUs, a four-CPU quota and 16 GiB memory limit. The reviewed samples also report this kernel, libc and five CPUs. CPU contention, storage and OS file caches are uncontrolled. Compare paired observations from the same run before comparing absolute values across runs. Python 3.12.14 used the default 4,300-digit integer limit. CMake/CTest 4.5.1 and Unicorn 2.1.4 were installed separately. Go 1.27.4 matched the pinned official archive, normalized installed tree and driver. The Linux archive occupied 70,680,823 bytes and the extracted tree contained 244,338,457 file bytes across 15,659 files. The driver alone occupied 17,256,487 bytes. Acquisition preceded offline execution.

- All 20 original tests passed on 2b. The corrected suite exercised those controls plus eight additional tests. Both fake scripts must be rejected without creating their execution marker. An injected version discrepancy after a real verified version call independently checks the other diagnostic. The original expectations and outcomes remain available at the reviewed SHA.
- The new controls exercise production additions, removals, renames, active constraints, same-size edits with restored timestamps, module and dependency changes, selection consumers, bootstrap sources, non-Go inputs, wildcard embeds, local packages, non-build edits, prerequisite loss and source drift between scans. A successful second build containing a local import and embedded directory must work before testing stale edits to that closure.
- Deliberate omissions from all three maps fail even with the digest recomputed. A disposable executable substitution cannot run. A deliberately disabled digest check lets the harmless substitute print a marker, which fails the independent rejection assertion. No build failure counts as a killed mutant.
- The active-reader test observes both readers inside their FIFO opens before a real writer attempts the exclusive lock. The old inode and lock persist through the first completion. The writer publishes after the second exits and a fresh exclusive acquisition succeeds. The original interrupted rename and failed-build controls remain. An abrupt interruption at receipt publication leaves only an unusable staging file. No stage searches for receipts.
- Offline provisioning observed IPv4 and IPv6 socket denial. Go module tests, vet, focused gofmt, race, three bounded fuzz targets and the shared-scalar target passed. Both action hooks remain disabled. All eight workflow triggers and the pinned setup and sandbox placement were inspected.
- All 40 selection controls, ordered provenance, packaging, exact filter and final LF, Make escaping, CTest listing and parser independence passed. Runtime-only CTest registration selected six native and two Release names. No native test execution follows from listing registrations.
- All 53 frozen cases, 21 supplemental parser controls, eight XML controls, 87 policy controls, 34 inventory/precedence controls, 14 live lazy checks and three archived A1.CPU.2 comparisons matched expectations. The 12 comparator, 15 compiled policy and two compiled inventory mutations were rejected. The principal equivalence and both compiled mutation records were byte-identical to the retained files. The inventory comparison differs from the policy reference only by binary digest and the documented Go JSON wording variation between “cannot” and “unable to”. All 11 integration probes passed.

## Source applicability and comparison

The base and original 2s and 2b commits were verified in separate worktrees. Historical sources include PR heads 46, 48 and 65 and serial producer `266b3377029bb005b3edf36969c9b497425c5a00`. Structural and historical replay returned zero on main, 2b and the corrected checkout, with 32 forms, 29 selected contracts and zero structural validation failures. The combined proposal still covers 29 affected forms and 114 distinct prospective paths. See [qualification](qualification.md#combined-tool2d2-proposal) for the changed and unchanged bindings.

All ten Python suites ran on main, 2b and the candidate. Each discovered 410 tests and skipped 17 optional controls for missing LLVM tools or fresh platform evidence. The pinned Unicorn pilot control ran here, removing the extra skip recorded in the earlier qualification-evidence suite. The two drift-sensitive suites also ran at 2s. Main passed. Each unqualified candidate returned the exact same nine coverage and four qualification-evidence failures as the [original record](provisioning-results.json), including subtests, expressions and actual assertion messages. No unrelated failures appeared. No expected failure was marked passing or excluded from the suite. Historical replay does not make the selected contracts current.

## Measurement method

Use [the paired driver](measure_boundary.py) with separate 2b and amended checkouts. It reuses the original build sampler and authenticated report extraction. Each build uses an isolated temporary root, with five fresh-cache pairs, 20 cached pairs and five concurrent cached writer pairs. The session lookup cost includes the same isolated Python command used by the opt-in action to extract the executable. Compilation and private-cache costs include Go's own work. OS page caches were left intact.

Measure 50 alternating rounds of complete commands per role. Compare exit code and exact stream bytes for each operation using the same absolute report and the appropriate checkout root. The rejected second Sanitize report must return 1 with the same diagnostic as the other readers. Twenty independent calls per version cover full revalidation, executable substitution rejection and phase instrumentation. A separate series times five complete cached sessions per version, three starting with one Dev gate and two with a Release filter and gate. Fill each to ten calls with Dev gates. Separately launch a writer with two readers and time completion. The barrier-controlled lifecycle test establishes actual lock contention independently.

[Instrumentation](profile_use.py) substitutes a timing harness at the Python entry of the same shell command. It attributes nested operations exclusively. Startup includes the wrapper, interpreter, imports and runpy harness. The final interval includes writing the timing line, exec, reader execution and parent wait. Use uninstrumented full calls for comparisons. CPU seconds, nanosecond wall observations for calls, second wall observations for builds, wait4 peak RSS bytes and sampled temporary allocations are retained. RSS can include inherited launcher memory and child accounting. It is not a simultaneous memory sum. A 20 ms temporary-file sampler can miss short peaks.

Separate Linux `strace -f -e trace=execve` trials count successful executable images and distinct PIDs executing them. This excludes failed PATH probes, shell-only forks without exec and threads. The ordinary outer wrapper, Python and final Go execution share a PID. Tracing required local ptrace access outside the socket-denied sandbox. All Go flags and local isolation remained set. Network denial is independently asserted by the lifecycle control. No hosted allocation was used.

## Before and after

| Linux build and publication | Reviewed 2b | 2b.1 |
| --- | ---: | ---: |
| Cold provisioning | 10.392 s | 10.361 s |
| Cached provisioning | 2.039 s | 2.018 s |
| Cold total including pair lookup | 10.421 s | 10.385 s |
| Cached total including pair lookup | 2.064 s | 2.048 s |
| Cached installation verification | 1.409 s | 1.400 s |
| Cached manifest before / after | 93.2 / 93.8 ms | 91.2 / 87.6 ms |
| Cached compilation / staged validation | 266.4 / 28.9 ms | 260.5 / 33.8 ms |
| Cached executable / receipt publication | 0.721 / 1.492 ms | 0.700 / 1.478 ms |
| Concurrent cached writer pair | 2.553 s | 2.459 s |
| Cold / warm peak observed RSS | 264.52 / 89.29 MiB | 272.55 / 89.81 MiB |
| Cold / warm peak sampled staging | 53.62 / 4.68 MiB | 53.62 / 4.68 MiB |
| Compiler cache file bytes | 50,125,887 | 50,125,964 |
| Executable bytes | 4,863,883 | 4,863,883 |
| Receipt / checkout marker bytes | 2,532 / 138 | 2,611 / 133 |
| Additional executables or persisted object types | 0 | 0 |

Values are medians except maxima marked peak. Paths and checkout identifiers affect receipt and marker sizes. The 77-byte cache difference is not an independent cache. All 50 builds produced the same SHA-256 as 2b, `de7ee53a7e61da939a45f92b151581329e6063a49138f4225a507b90d7a9d224`. The [original samples](provisioning-measurements.json) reported 8.055 s cold, 1.428 s cached and a 1.735 s writer pair. The repeat is slower on this machine. There is no material provisioning speed claim.

| Command | Reviewed PIDs / images | Candidate PIDs / images |
| --- | ---: | ---: |
| Cold | 207 / 208 | 206 / 207 |
| Cached | 28 / 29 | 27 / 28 |
| Explicit verify | 12 / 13 | 10 / 11 |
| Ordinary run, each of four operations | 12 / 14 | 5 / 7 |
| Bare Go or incumbent Python | 1 / 1 | 1 / 1 |

In this external root layout, both ordinary paths launched four Git commands. The candidate eliminated dirname, three driver launches and the compiler, assembler and linker identity probes from the reviewed call. Those probes are not a new compilation. Git counts depend on the root and surrounding metadata. Explicit verification retains module and dependency discovery. The bootstrap checks driver bytes independently instead of launching the same driver to repeat its version. The historical 2b consumption observations had no phase timers or process counts.

| Complete operation, median ms | 2b | 2b.1 | Bare Go | Python | Median paired saving vs 2b |
| --- | ---: | ---: | ---: | ---: | ---: |
| Accepted Dev | 198.82 | 105.43 | 17.46 | 53.90 | 93.14 |
| Rejected native | 197.12 | 108.34 | 16.92 | 56.07 | 93.18 |
| Release gate | 186.88 | 92.11 | 8.33 | 47.34 | 89.61 |
| Release filter | 183.19 | 90.86 | 2.48 | 49.41 | 89.90 |

The candidate improved on 2b in all 50 pairs per operation. Rounded displayed medians need not subtract to the paired median. The original Dev measurements were 12.7 / 130.1 / 34.1 ms for bare / verified / Python and the filter was 1.7 / 121.7 / 30.8 ms. Even the controls ran more slowly here. The maximum observed RSS was the same 58.32 MiB across the four use variants. The inherited process footprint limits inference about reader memory.

The complete per-call median exceeds Python for every operation. For establishment cost B and positive per-call savings S, break-even is the first integer at least B/S. All four savings are negative here. Neither cold nor warm sessions have a finite break-even against Python in this experiment, including the Release pair. No CI speedup follows.

### Recurring attribution

The instrumented Release filter isolates the common verification path. Each entry is an exclusive median in ms across 20 samples. Zero launches are marked absent. The instrumented totals were 181.88 and 94.46 ms. Medians of individual phases need not sum to those totals.

| Operation | 2b | 2b.1 |
| --- | ---: | ---: |
| Wrapper, interpreter, imports and instrumentation startup | 57.975 | 56.611 |
| Git queries | 9.404 | 8.803 |
| Physical root and ownership helpers excluding Git | 0.511 | 0.487 |
| Native host determination | 0.007 | 0.016 |
| Module pin and distribution lookup | 0.418 | 0.409 |
| Receipt reading and validation | 0.266 | 0.304 |
| Shared lock acquisition | 0.011 | 0.013 |
| Executable digest | 5.071 | 4.738 |
| Driver digest | 14.962 | 15.046 |
| Other driver checks | 0.041 | 0.012 |
| Go version | 3.462 | absent |
| Go module inspection | 3.646 | absent |
| Go dependency and embed listing | 75.069 | absent |
| Manifest construction excluding hashes and processes | 2.602 | 1.544 |
| Source hashes | 0.325 | 0.562 |
| Remaining validation including argument handling, marker, directory and settings comparisons | 1.889 | 1.671 |
| Timing output, exec, reader and wait | 3.139 | 2.830 |

Package discovery was the largest individually measured avoidable phase. After its removal, Python startup dominates. The driver digest is still material. Dropping the verified installation prerequisite or accepting a cached hash would change what an independent command establishes. A new bootstrap executable to avoid interpreter startup would add its own build, identity and lifecycle problem.

Explicit full revalidation measured 185.85 / 174.73 ms, compared with 126.4 ms in the historical run. Rejection of an executable with one extra byte took 77.36 / 73.72 ms. This rejection happens before source discovery. Each refusal required the expected diagnostic and empty stdout.

### Complete cached sessions

| Measured wall time, median seconds | 2b | 2b.1 |
| --- | ---: | ---: |
| Session establishment, five samples | 1.967 | 1.994 |
| Establish and run one Dev gate, three samples | 2.196 | 2.201 |
| Establish and run Release filter and gate, two samples | 2.285 | 2.136 |
| Establish and run ten operations, five samples | 3.918 | 3.041 |
| Two readers and one cached writer launched together, five spans | 1.884 | 1.947 |

The single-gate session shows how provisioning variability can absorb the per-use saving. Ten-call sessions show reuse without a second compilation. The concurrent spans use a verified existing pair and a separate same-input builder. They do not imply a particular scheduling order. The [independent lifecycle tests](../../../../tests/integration/test_ctest_junit_provisioning.py) exercise the ordering requirement. The completed paired run occupied 371 local wall seconds including setup, extraction of retained reports and cleanup. Hosted runner consumption was zero.

## Reproduction

Use clean independent checkouts, the official installed compiler and the original historical Git objects. Set `GO_ROOT`, `REVIEWED` and `MAIN` to physical paths for Go, 633a533 and cd3a0bb. Work from the candidate repository root. Run measurements alone. Keep the trace run separate from ordinary timing. The [2s commands](selection.md#portable-validation) cover the selection, comparison, mutation and integration probes. The [portable validation guide](validation.md#reviewed-commands) lists the ten Python suites and qualification commands. Use the base below and omit the historical generator and historical proposal commands.

```sh
export PATH="$GO_ROOT/bin:$PATH" FORGE_CTEST_JUNIT_GO="$GO_ROOT/bin/go"
export GOTOOLCHAIN=local GOWORK=off GOENV=off GOFLAGS= GOPROXY=off GOSUMDB=off
export GOCACHE="$PWD/build/test-cache"
mkdir -p "$GOCACHE"
d=docs/research/tooling-architecture/junit-integration
base=cd3a0bbe59dfc94000d8213194b713c0bbe07333
python3.12 -B tests/integration/test_ctest_junit_provisioning.py -v
receipt=$(make --no-print-directory tools-ctest-junit) || exit "$?"
python3.12 -B "$d/proposal.py" "$base" --baseline-checkout "$MAIN" --receipt "$receipt" >build/proposal.json
cmp build/proposal.json "$d/transitions.json"
make tools-shared-scalar
(
    set -e
    cd tools
    go test -mod=readonly -count=1 ./...
    go vet -mod=readonly ./...
    test -z "$(gofmt -l ctest-junit "../$d/builds.go")"
    go test -mod=readonly -race -count=1 ./ctest-junit
    for f in FuzzScanReport FuzzMandatory FuzzLift; do
        go test -mod=readonly -run '^$' -fuzz="^$f$" -fuzztime=15s -parallel=2 ./ctest-junit
    done
)
python3.12 -B "$d/measure_boundary.py" "$REVIEWED" build/paired.json
python3.12 -B "$d/measure_boundary.py" "$REVIEWED" build/trace.json --trace
python3.12 -B tests/differential/qualification.py --base-ref "$base" --structural-only --format json >build/structural.json
python3.12 -B tests/differential/qualification.py --base-ref "$base" --format json >build/historical.json
FORGE_STYLE_BASE="$base" cmake -DFORGE_RUNTIME_ONLY=ON -DACTION=format-check -P cmake/quality.cmake
git diff --check "$base"
```

## Limitations and unsuccessful attempts

The first resource trial hit Linux ETXTBSY during an in-place edit of a recently executed binary. It produced no complete record. The paired rerun swaps in a disposable modified sibling and restores the original. The initial focused BuildConfig harness passed `-c` as its script path and failed before loading any tests. Correcting the argument vector allowed all three BuildConfig controls to pass. The normal `make format-check` lacks LLVM 23 and `make lint` lacks its provisioned preset. The standalone quality check with clang-format 23.1.5 passed. No C++ change is proposed.

Native Darwin arm64 compiler acquisition, installed costs, real native metadata and Rosetta checks, physical aliases, simultaneous readers and writers, interruption, receipt replay and current preset registration are mandatory before combined qualification. Linux arm64 and Darwin amd64 remain unexecuted. No hosted, matched-host, native replacement, Windows or new reference campaign was run. The application slot retains runner priority. No active gate, filter, producer, watchdog or qualification authority changed.
