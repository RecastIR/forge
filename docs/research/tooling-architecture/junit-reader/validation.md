# TOOL.2b validation and qualification applicability

This is the original TOOL.2b validation record. See [TOOL.2b.1 XML compatibility closure](xml-compatibility.md) for the follow-up controls, validation and maintainer dispositions.

## Reproduce the comparison

From the Forge root, use a checkout containing the frozen Git objects, the durable archives and the executable built by the [offline instructions](README.md).

```sh
python3.12 -B docs/research/tooling-architecture/junit-corpus/replay.py --check-raw --self-test
python3.12 -B docs/research/tooling-architecture/junit-reader/validate.py \
    --binary build/tools/bin/ctest-junit --record /tmp/forge-tool2b-equivalence.json
python3.12 -B docs/research/tooling-architecture/junit-reader/applicability.py \
    --base 4f6690db7b742966c0aa8b4ab2b79e0f8349161c --record /tmp/forge-tool2b-applicability.json
```

The original corpus, raw observations, expected dispositions, archive provenance and historical validation records are byte-identical to the integrated base. The retained [equivalence report](equivalence.json) lists every frozen case with its applicable responsibilities. The new [synthetic controls](controls.json) carry independently authored XML inputs, purposes and expected dispositions. The adverse comparator checks reject cross-type numeric equality, omission, unexpected fields, namespace loss, altered CRs, case reorder, duplicate collapse and duplicate JSON fields. A separate permission control produced an input-access error on this host.

A1.CPU.2 run `48860423553`, attempt 1, tested producer `290427658748eb547a7c3d1cd7c9d675f8d0250a`. The three supplemental report inputs are verified against the archive checksum and member manifest in the [retained receipt bundle](../../application-workloads/a1-cpu2/qualification.md#evidence-retention-and-publication). They contained 86 Dev, 86 Sanitize and seven Release cases. Their parsed facts matched an independent ElementTree extraction. They are supplemental observations with their own producer and are outside the 53-case original comparison.

## Current qualification footprint

The integrated base is `4f6690db7b742966c0aa8b4ab2b79e0f8349161c`. It contains TOOL.0, TOOL.1, TOOL.2a and TOOL.2a.1 through merges `26a1a5cf0860b71ebe5c26213e073cd1571e7efa`, `d180526b10b5eab2ec470d9bc9688802b03aa2af` and `699f6fab47661722377cbd0d5a6c012d49cde258`. The historical Python authority is `cc558b9006bb65249f23e8e842377638cc35475d`. Its reader blob `1657a7dd87b14de8c7eb6d4fe7670fdd0ef21f1f` also appears byte-for-byte at the integrated base. The replay materializes the historical sources from their own revisions. The frozen A1.CPU.1 supplement requires its tested merge `266b3377029bb005b3edf36969c9b497425c5a00`, which was fetched by identity after the initial history check.

The [applicability record](applicability.json) recomputes 29 selected observation contracts from 353 retained objects. Each selected contract binds the Python reader, producer and both lift-inventory files. Their 93 distinct reviewed source inputs, current manifest and configured definition identities, observation and input identities, and all 32 form digests agree with the integrated base. The baseline and associations remain byte-identical. The active owner continues to use the three groups and 27 assigned lift case definitions.

The shared-scalar inventory recomputation covers the two Go source directories, fixture subtree and fixed files used by its existing scanner. The new package and research bundle sit outside those paths. Compilation-unit and block-recovery scans use their own Go patterns, established fixture inputs and the same module file. The native differential scan covers CMake, runtime, test-support and fixture paths. The candidate adds files only under the package and research bundle. Original archived reports and inputs continue to replay under their recorded producers.

The current direct reader entry points are `tools/test-forge.sh`, `tools/qualify-native-ctest.py`, `tools/host_evidence.py` and `tests/differential/compare_hosts.py`. The native test Action and ordinary regression gate consume host evidence and producer verification. The presets Action retains the specialized Release report. The CI.5 lift validator and JSON inventory remain transitive policy inputs. The historical sanitizer research script does not invoke this JUnit reader. A future authority change must review the reader and producer bindings for all 29 selected contracts, the referring form digests and current evidence applicability.

## Local checks and publication

| Command or check | Observed result |
| --- | --- |
| Frozen Python 3.12 replay with `--check-raw --self-test` | 53 complete, zero failed, zero unexecuted, zero corpus-level errors. |
| `validate.py --binary build/tools/bin/ctest-junit` | 53 classified results, 21 supplemental synthetic controls, 12 rejected comparator mutants and three retained A1.CPU.2 report comparisons. |
| Exact Go 1.27.4 with local toolchain and offline module settings | Build and execution passed. `go list -deps` listed only the new command beyond the standard library. |
| `go test -mod=readonly ./...` and focused `go vet -mod=readonly ./ctest-junit` | Passed across the existing tools module and the new command. |
| `go test -mod=readonly -race ./ctest-junit` | Passed on Darwin arm64. |
| `go test -mod=readonly -fuzz=FuzzScanReport -fuzztime=15s -parallel=2 ./ctest-junit` | Passed, 73,023 executions with no failing reproducer. The invariant covers the no-partial-result rule and JSON round-trip. |
| `python3.12 -B tests/integration/test_qualify_native_ctest.py` and `python3.12 -B tests/differential/test_coverage.py` | 5 and 58 tests passed. |
| `python3.12 -B tests/differential/test_qualification.py` and `python3.12 -B tests/differential/test_qualification_evidence.py` | 78 and 66 passed. The latter used the existing build-tools environment with Unicorn 2.1.4 outside the sandbox after its emulation control hit SIGILL inside the sandbox. |
| `python3.12 -B tests/differential/qualification.py --structural-only --base-ref origin/main --format json` | Passed. |
| Same structural command without `--structural-only` | Historical replay passed after fetching the retained CPU.3c source `9e6d5b325b09b059ccfb9f59c25bf6e1d9699107`. The 2,320 scalar observations and the original failed captures retain their historical status. |
| `gofmt -l`, Python syntax and `tabnanny`, relative documentation links and `git diff --check` | Passed. |
| `make format-check` with `LLVM_CONFIG` set to the existing LLVM 23.1.5 toolchain | Passed. Native C++ lint and sanitizer campaigns were outside this parser-only validation. |

The offline build and portable checks ran on macOS 26.7.3 arm64. Go race detection exercised the Go parser and command tests. No native replacement reader was qualified, and Linux and Windows command runs were not executed.

A push to the dedicated branch matches no workflow branch filter. Opening a draft against `main` would normally trigger Forge CI through `pull_request`. The publication commit uses `[skip ci]` for the draft head. The workflow inventory has no `pull_request_target` trigger. Publication requires checking the branch, draft head and registered workflow runs without dispatching or retrying anything. [GitHub workflow skip rules](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs)
