# CI.6c.2 — Shared-scalar Darwin O0 linkage

The original O0 link reproduced the three unresolved libc++ atomic symbols.
The matching Apple libc++ headers resolved the link at the original deployment
target. F2 was accepted on the strength of the [first diagnostic](../README.md).

## Native controls

[Run 48953750276](https://github.com/RecastIR/forge/actions/runs/48953750276)
used one ARM64 job on macOS 26.7.2 build `25G332`, image `20261130.0538.1`.
The [isolated workflow](https://github.com/RecastIR/forge/blob/cf00fe1cc4388ee1f9c4697259a9d2d61e9bcd35/.github/workflows/ci6c2-f3-probe.yml)
was based on PR revision `2132cc285f658a1df3e830c8a094fcf54ed3dd8a`.
The job verified pinned LLVM 23.1.5, Apple Clang 21.0.0 and linker 1267,
Xcode 26.6 build `17F113`, and macOS SDK 26.5 build `25F70`.
Both controls used `arm64-apple-macosx11.0.0` and the exact
[retained fixture and tool inputs](scalar-input.json).

| Control | Selected libc++ headers | O0 link exit |
| --- | --- | ---: |
| Original | Pinned LLVM, `_LIBCPP_VERSION=230105` | 1 |
| Matching headers | SDK `usr/include/c++/v1`, `_LIBCPP_VERSION=210106` | 0 |

The SDK stub resolved to `MacOSX.sdk/usr/lib/libc++.1.tbd`, SHA-256
`5539059b5e609a9518358e42234cc9a439ae0f54e5e8ca136686a8c9ebc35c1a`.
Pinned `llvm-nm` parsed its ARM64 exports. Both literal `__atomic_` filters
were empty. The complete parsed listing identified the exact
`__libcpp_atomic_monitor`, `__libcpp_atomic_wait`, and
`__cxx_atomic_notify_all` entry points referenced by the candidate object.
The original object's `__atomic_monitor_global`,
`__atomic_wait_global_table`, and `__atomic_notify_all_global_table`
references appear in the actual linker's failure.

The candidate rebuilt the two C++ objects with `-nostdinc++ -isystem` and
the Apple-selected directory. The `atomic-access.o` digest and the full
linker expansion were identical across controls. The linked Mach-O recorded
minimum macOS 11.0 and SDK 26.5. Its SHA-256 is
`fac70da4309dae4d2603284138358844be85f4385a47f798c9c31bced04a51a0`.
Full native O0/O2 execution remains part of ordinary qualification.

The [diagnostic ZIP](evidence/darwin-link-controls.zip) contains the exact
commands, headers and tool hashes, SDK inspection, object identities and
undefined symbols, linker expansions and both link outcomes. The
[run record](evidence/run.json) binds the 160 ZIP members to the original
GitHub artifact. The single job used **78 assigned seconds** including
setup and teardown, with a 3-second queue wait and 82 seconds of workflow
elapsed time.

## Owner correction and contract activation

The shared-scalar owner records the selected Apple driver's C++ include
search. Capture and offline validation use that evidence to select the
matching headers for the pinned compiler's Darwin environment probe and
O0/O2 C++ compilation and IR emission. The fixture atomics, target, linker
and production runtime retain their existing behavior. Linux command
vectors and historical snapshot replay retain their original inputs.

The reviewed [proposal](../../ci6c1/proposal.json) has Git blob
`2f8e10abed051657ef3c4bf990b62f4a151a0541`. All 134 source bindings
matched after the scalar correction. The active registries apply the
exact 29 observation successors and 29 dependent form transitions against
both reviewed bases. All 430 predecessors remain in the 459-object ledger.
Current main `cd3a0bbe59dfc94000d8213194b713c0bbe07333` contributed only
merged tooling research outside the approved source closure.

## Local verification

- Seven SDK inspection controls passed on Linux with injected parser outcomes.
  A valid empty filter reached both simulated link calls with identical
  arguments. Missing, unreadable, blank, malformed and wrong-architecture
  inputs were rejected before either link call.
- Go module tests, shared-scalar vet and Go formatting passed. The Python
  shared-scalar suite passed all six tests. Its historical replay uses
  the extracted source snapshot, reports the original 500 records, and
  preserves rejection for current-source reuse and native acceptance.
- The active coverage and qualification-evidence suites passed 59 and
  66 tests. Qualification structure, managed qualification and managed
  dependencies passed 78, 114 and 16 tests with one optional skip.
  Structural and historical qualification reported 58 review entries and
  29 matching bindings for each reviewed base with zero validation failures.
- Runtime-only formatting, pinned scalar fixture formatting, historical
  archive verification and the final diff check passed.
