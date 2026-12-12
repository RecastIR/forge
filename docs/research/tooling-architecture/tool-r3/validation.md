# Lifecycle validation and prospective qualification

## Observed on Linux amd64

- [Original replay](history.json) passed 31/31 lifecycle tests at both accepted 2b.1 and reconciled #112. Both passed the 40 selection controls, including Make/CTest transport. The historical 54-name reader reproduced its archived comparison and compiled mutation records and 11 probes. The reconciled reader retained its own current selections. The 54 integrated Python observations matched, including the separate 38 expected discrepancies in the standalone shadow. No authority transfer is justified.
- The unmodified R1 research control driver passed 17 lifetime checks and 16 compiled admission omissions in a disposable copy. Its original go.sum was restored after research-only module acquisition, then verified before offline replay. No research dependency entered the production module.
- [Independent controls](controls.py) recorded [61 observations](controls.json) at `f94d5ec`. They use a fresh detached checkout with a space in its path, a separately retained entry script, real builds, processes, descriptor locks and files. The original private compiler and cache were recursively removed before repeated calls. The job launched successfully with invalid ambient compiler settings. See the separate [exec traces](traces.json) after removal.
- [Go checks](go-linux.log) passed module tests, vet, race tests, formatting, shell parsing and four two-worker fuzz runs of 15 seconds each on `44ac5e6`. Executions were 59,762 scanner, 98,024 mandatory selection, 124,613 lift and 326,181 receipt inputs. The subsequent Linux arm64 file-pattern correction and fixture expansion changed no Go production code. The expanded package passed tests and race again, plus module vet and Go formatting. The fixture exercised a vendor checksum pair, source bytes, extra files, package and target mismatches and assembly changing from inactive to selected. The publication test retained unrelated destination bytes and rejected a failed rename.
- [Prospective inventory](projection.json) contains all production and control hashes. Subsequent evidence and documentation commits are outside the guarded inputs. Establish a fresh session at the revision under review. Never reuse a receipt from an earlier commit.

## What the controls establish

| Family | Independently observed outcome |
|---|---|
| Bootstrap and build | Wrong archive, driver and installed tree fail. An unapproved branch and a second job fail. A separately committed disposable Go type error reaches compilation and fails. A newly added file during real construction fails rediscovery. Killing construction returns no capability. |
| Applicability | Correct session succeeds. Different worktree, changed ownership reservation, backlink or detached HEAD fail. Same-size same-time edit, added source, tag, assembly, profile and data, rename, removal, symlink, changed selection, inventory, module, bootstrap, launcher or loader fail. |
| Publication | Changed retained identities, altered worker, same-byte substituted inode, modified launcher, missing artifact and foreign cleanup fail. Malformed, duplicate, unknown, missing, wrong-type, incompatible-target and wrong-association receipts are rejected even with recomputed expected digests. A compiled barrier pauses immediately before the actual rename. Killing that publisher leaves only private staging. |
| Lifetime | A FIFO rendezvous after real exec observes two readers. Exclusive retirement remains blocked after the first is signalled and proceeds after the other completes successfully. A queued reader on a withdrawn namespace fails. Failed exec, malformed input and invocation errors release ownership. Retired capabilities fail. |
| Omission sensitivity | Three independently compiled owners first completed a successful normal publication and launch. The weakened source check accepted an added Go file. The weakened artifact check ran a worker with appended bytes. The descriptor mutant allowed exclusive locking while its worker was live. The corresponding unmodified checks rejected all three conditions. |

The historical suite remains the comparator for mutable behavior, including full rediscovery, cache availability, arbitrary roots and replacement. The sealed equivalent uses unique publications, fixed membership and a new establishment on uncertainty. R1's original disposition tests remain distinct from the stronger live scope and owner authentication here.

## Qualification

[Common candidate](common.json) and [R3](qualification.json) independently passed structural and historical replay against integrated `1cc33fb`, with no validation failures. Both retained 29 stale forms, two unqualified and one unknown. Nine coverage assertions across eight methods and four qualification-evidence assertions still fail. All 13 case, expression and result triples matched [the reconciled record](../junit-integration/reconciliation-results.json). There were no skips. No assertion, successor, protected baseline or association was changed.

[Recomputation](assess.py) reopened the integrated catalog and compared the observed identities with real current source bytes. The 459 retained observations include 29 selected contracts with 134 active paths and 36 links to 29 forms. Makefile, the coverage test, lift inventory consumer and oracle remain the four changed bindings on every selection. R3 adds no direct drift. The projected union grows to 231 paths because the guard binds 90 files, including unrelated tools inputs, and the proposal also binds the controls. Shared scalar, compilation units, block recovery and native differential inventories remain 21, 20, 21 and 102. The five managed closures remain 19, 26, 30, 31 and 34. Reassess on the eventual R4 source and executable closure.

## Platform limits and unsuccessful observations

Only Linux amd64 ran natively. Cross-builds of both programs produced all four expected executable formats. Linux-host file inspection caught and corrected spelling differences for Mach-O x86_64 and ELF ARM aarch64. The corrected bootstrap patterns matched all four outputs. Native Darwin arm64 remains the primary open host. Verify its official installation, translation behavior, path resolution and aliases, filesystem ownership, native executable inspection, advisory lock inheritance through exec, concurrent readers, signals, retirement and full installed costs. Native Darwin amd64 and Linux arm64 also remain unverified. No hosted workflow or allocation was requested.

An early Linux observation raced a disappearing /proc/PID/exe entry during multithreaded exec. The test now tolerates that transient absence only while the child remains live and within the deadline. The first workload comparison expected empty stderr from all owners. Integrated process summaries are intentional. The repeat checks those bytes against authenticated expectations. Sandbox tracing was denied, so local exec tracing was repeated outside the sandbox. One qualification before/after cleanliness check caught a simultaneous measurement-script edit. It was repeated from a clean committed tree. The result files retain the tested revisions. The qualification suite ran at 82a0565. Later changes to the arm64 shell check, job cleanup, vendor assembly fixture and evidence scripts fall outside all directly bound sources. The prospective scan includes their final hashes.

## Reproduction

Use CPython 3.12.14, CMake/CTest 4.5.1, Unicorn 2.1.4, Git, Make, a race-capable C compiler, file and Linux strace for the evidence harness. Use the official Go 1.27.4 archive. Follow the [R1 worktree and retained-object instructions](../tool-r1/validation.md) for C, M and H, and [reconciliation replay](../junit-integration/reconciliation.md#reproduction) at the appropriate historical commits. Keep a separate integrated checkout I at `1cc33fb916ac36853261f6abcadfb2fb3136cd81`. Set R to a disposable copy of integrated tool-r1, A to the absolute verified archive, W to a fresh detached R3 worktree and OUT to an external empty results directory. Set FORGE_CTEST_JUNIT_GO to the verified physical driver and prepend its directory to PATH.

```sh
export GOTOOLCHAIN=local GOENV=off GOWORK=off GOFLAGS= GOPROXY=off GOSUMDB=off PYTHONDONTWRITEBYTECODE=1
export D=$PWD/docs/research/tooling-architecture/tool-r3
(cd tools && go test -buildvcs=false -mod=readonly ./... && go vet -buildvcs=false -mod=readonly ./... &&
 go test -race -buildvcs=false -mod=readonly ./... &&
 test -z "$(gofmt -l ctest-session internal/ctestsession)" && sh -n sealed-ctest.sh)
python3.12 -B "$D/controls.py" "$A" >"$OUT/controls.json"
python3.12 -B "$D/assess.py" "$I" >"$OUT/projection.json"
base=1cc33fb916ac36853261f6abcadfb2fb3136cd81
python3.12 -B tests/differential/qualification.py --base-ref "$base" --structural-only --format json >"$OUT/structural.json"
python3.12 -B tests/differential/qualification.py --base-ref "$base" --format json >"$OUT/historical.json"
python3.12 -B "$D/measure.py" "$OUT/builds.json"
python3.12 -B "$D/calls.py" "$OUT/calls.json"
python3.12 -B "$D/calls.py" "$OUT/rss.json" --rss
python3.12 -B "$D/calls.py" "$OUT/traces.json" --trace
```

Run the two known failing suites separately with `python3.12 -B tests/differential/test_coverage.py -v` and `python3.12 -B tests/differential/test_qualification_evidence.py -v`. Compare every failing assertion with the preserved record. The Go log includes exact individual fuzz commands and cross-build targets. Keep temporary output outside any sealed worktree.
