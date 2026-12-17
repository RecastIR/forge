# TOOL.2d.2b · Validation and resource use

Validation ran locally on Linux amd64 with Go 1.27.4, Python 3.12.14 and CMake/CTest 4.5.1. The provisioning controls first observed denied IPv4 and IPv6 sockets, then compiled inside that environment. The official Go archives for all four proposed targets matched the release catalog and supplied the checked-in installation identities. Linux amd64 is the demonstrated native provisioning host. [Provisioning contract](provisioning.md) · [Validation results](provisioning-results.json)

## Portable validation

- The explicit Make target, 20 disposable lifecycle tests, distribution and executable substitution controls, real compile and publication failures, interrupt between renames, simultaneous builders, distinct worktrees and shared-lock consumption passed. An unsuccessful writer and a successful writer sharing a root supplied only one new valid pair. The source-drift control observed an active Go work directory before editing a production source.
- All Go module tests, vet, Go formatting, the reader race check and three 15-second fuzz targets passed. The shared-scalar Make target still built with the exact pin. Its protected sources and retained evidence stayed byte-identical.
- Both loaders matched all 40 selection controls. Ordered provenance, packaging, parser-only independence, exact native and Release filters, Make escaping and CTest name discovery passed. The runtime-only CTest configuration selected the expected intersections of six native names and two Release names. This run listed test registrations.
- All 53 frozen behavior cases, 29 parser/XML controls, 87 policy controls, 34 inventory and precedence controls, 14 lazy-acquisition controls, 29 prior mutation rejections and three retained A1.CPU.2 comparisons matched. The principal comparison and both compiled mutation records were identical to the retained records. The 11 integration probes and three focused build worker and qualification controls passed.
- YAML and static caller checks confirmed the two opt-in hooks, the pinned setup and offline build placement, and the existing workflows' disabled/default behavior. A Linux cross-build demonstrated that the verifier accepts the Go metadata and native-format description of the actual Darwin arm64 Mach-O output. No execution of the Darwin binary occurred here. Native platform controls and costs listed in the [handoff](provisioning.md#validation-record) remain prerequisites.
- The portable Python regression dispositions, test skips, history checks and exact names and assertions for the intermediate failures are in the [machine-readable results](provisioning-results.json). The integrated and candidate structural and historical commands completed successfully. Original historical commits, archive bytes and applicability checks remained intact.

Reproduce the provisioning controls under an outbound-denied environment, with the verified native Go installation selected. These commands also regenerate the proposal using a separate checkout at the integrated base. Use the [2s commands](selection.md#portable-validation) for the selection, projection and mutation replays. The original producer commits must be present. This run retrieved the reviewed PR history for #46, #48 and #65 and the serial CTest producer `266b3377029bb005b3edf36969c9b497425c5a00`.

```sh
d=docs/research/tooling-architecture/junit-integration
base=cd3a0bbe59dfc94000d8213194b713c0bbe07333
python3.12 -B tests/integration/test_ctest_junit_provisioning.py -v
receipt=$(make --no-print-directory tools-ctest-junit) || exit "$?"
python3.12 -B "$d/proposal.py" "$base" --baseline-checkout /path/to/integrated-forge \
  --receipt "$receipt" >build/transitions.json
cmp "$d/transitions.json" build/transitions.json
python3.12 -B "$d/measure_provisioning.py" --record build/provisioning-measurements.json
```

## Qualification applicability

The [2b proposal](transitions.json) has 29 selected contracts, 29 affected forms and 114 projected paths. It retains the reviewed 2s record of 109 paths and both 2s Python identity changes. The whole-file native composite binding adds one changed identity to each of the 29 selected contracts. The prescribed baseline comparison found the same nine coverage assertion failures and four qualification-evidence assertion failures on reviewed 2s and 2b, with the same failing subtests and assertions. Both suites pass on integrated main.

The coverage failures cover positive ordinary claims that now exit unsuccessfully, incomplete and missing source-dependent admission that now reports stale, a stale individual observation expected to qualify, and the extra stale condition reported alongside unknown or unsupported selections. The four evidence failures cover an ordinary form status, a sequence status, the count of derived qualified claims and the two-owner acceptance aggregate. Every assertion continues to run at its existing expectation. The [results](provisioning-results.json) record each comparison separately. Structural completion and the retained replay establish historical integrity. Current applicability still requires reviewed successors and fresh evidence. The protection baseline and associations remain at their integrated bytes.

## Resource observations

| Phase | Cold median | Cached median |
| --- | ---: | ---: |
| Complete provisioning | 8.055 s | 1.428 s |
| Installed toolchain verification | 1.105 s | 1.025 s |
| Source discovery and hashing, before / after | 160.6 / 64.9 ms | 61.7 / 60.6 ms |
| Go compilation | 5.776 s | 178.4 ms |
| Staged executable and selection verification | 20.3 ms | 19.7 ms |
| Executable rename / receipt publication | 0.026 / 1.249 ms | 0.549 / 1.276 ms |

Five fresh-cache and 20 cached observations used the same pinned installation. Five concurrent cached pairs took a median 1.735 s per pair. Independent distribution verification overlaps and the build and publication transactions serialize. A separate download sample transferred 70,680,823 archive bytes in 1.199 s and extraction took 1.927 s after the checksum check. This was one Cloud transfer through its configured network path. It is not a hosted CI cache-hit or installation estimate.

The verified executable is 4,863,883 bytes. The private compilation cache contained 50,160,176 file bytes. A receipt in the measurement layout occupied 2,544 bytes. The largest sampled temporary allocations were about 53.6 MiB cold and 4.7 MiB warm. The largest observed command max RSS was 277.1 MiB cold and 89.7 MiB warm. The sampler checks the owned compiler and publication staging paths every 20 ms. The RSS is operating-system `wait4` accounting, which includes attributed child usage and can include the launching process's memory at fork. It is not summed concurrent memory.

| Operation | Median |
| --- | ---: |
| Existing session verification | 126.4 ms |
| Retained Dev gate, bare Go / verified Go / incumbent Python | 12.7 / 130.1 / 34.1 ms |
| Release filter, bare Go / verified Go / incumbent Python | 1.7 / 121.7 / 30.8 ms |

Each comparison has 50 paired repetitions with alternating command order. The Dev report is the authenticated archived third A1.CPU.2 Dev report. Each pair checks identical reader output. Verified calls cost more than the incumbent calls in these observations, so the complete lifecycle has no finite break-even for either measured use. The build-once rationale remains maintainability and ownership. The [raw samples](provisioning-measurements.json) account for 98.5 summed seconds across measured commands and concurrent-pair spans, apart from acquisition, extraction, validation suites, benchmarking setup and publication. No Forge hosted jobs or runner minutes were allocated.
