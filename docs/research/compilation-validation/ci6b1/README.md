# CI.6b.1 focused validation and activation

**The Linux `guard 3` discrepancies predate CI.6b.** The conditional approval
was satisfied. Commit `2811dd3c5e5f0823c73029b0496d0f4ecdd05f70` activated
the exact reviewed replacements in the two Python qualification registries.
[PR #106](https://github.com/RecastIR/forge/pull/106) remains a draft.
Native macOS ARM64 qualification remains outstanding.

## Attribution

The comparison used the same retained Linux x86-64 Debug and ASan/UBSan
products, checking all eight tool and product hashes per build against the
[original failures](../ci6b/validation.zip). It ran the three affected
ordinary methods and the intact managed matrix once per revision and build.
The original owner ran in one interpreter at `835eae329f08230dd4b0be84eddd1c801a6db610`.
The reviewed owner at `862932b86b2f30f92480623d71dfb31aa1aea4b6` used separate
interpreters and its observer. Both used the same Linux PIC override, link
flags, original assertions and operation deadlines. The respective CTest
watchdogs remained 120 s combined and 95 / 65 s split.

| Build | Before | Reviewed | Paired executions |
| --- | --- | --- | --- |
| Debug | 8 failures | 4 ordinary + 4 managed failures | 68 of 68 matched |
| ASan/UBSan | 8 failures | 4 ordinary + 4 managed failures | 68 of 68 matched |

Each pair covered 222 guest occurrences. The fixture hashes, arguments,
object and executable hashes, exit statuses and captured output matched.
All eight baseline failure IDs and messages also matched the original archive.
They cover forward calls, repeated store after a void service, both zero-count
directions and four managed REP controls. All 31 reference cases and five
mutations matched. Optimized IR hashes varied with temporary paths. All 29
retained managed O2 modules per build differed only in the module ID line.
The Linux mismatches remain supplemental limitations. Their underlying
code-generation cause was outside this comparison. The independent sanitizer
`runtime_memory_qualification` [timeout at 120.11 s](../ci6b/README.md)
remains recorded and was not rerun.

## Activation and checks

- Integrated `main` at `9c55afbbfa141a3baaf2ffefcc9307586b54c081` in
  `321968e70471e546372c350dfb19eb95640b6f59`. All 134 source hashes matched
  the [approved proposal](../ci6b/proposal.json), SHA-256
  `923a2ff850bc795b2eb12217287f26eb51e1cc272fc3f9c5eed3e7272557370f`.
  TOOL.2c is unchanged and Python remains authoritative.
- Preserved all 401 predecessor objects and prior ledger entries. Appended
  29 successors for 430 retained objects, 29 active. Exactly 29 of 32 forms
  changed. Both base-specific transition sets retain their original proposal
  wording verbatim. This record documents the subsequent approval.
- Structural and historical validation used the active registries against
  the reviewed head and main. Each verified exactly 29 observation and 29
  form transitions with zero stale bindings. Eight historical allocations
  replayed to the original history digest. The fifth Sanitize producer
  remained ineligible.
- Python reported 750 tests, 749 passed and one case-insensitive-volume
  check skipped. All 141 coverage, qualification-evidence and dependency
  tests passed, resolving all 14 prior failure reports. The differential
  tests used a disposable Linux subreaper for orphan cleanup.
- Unchanged registration sources, archived split traces and offline Dev and
  Sanitize inventory projections confirmed 89 entries, 27 + 1 methods, 630
  guest occurrences, the shared lock and 95 / 65 / 160 s limits. Each
  projection rejected all 89 single omissions. Release smoke retains seven.
- Formatting and diff checks passed. Go 1.27.4 tests passed after fetching
  missing historical blobs for the offline bundle test. Focused Go vet
  passed. Full lint was unavailable on Linux x86-64. The lint preset requires
  ARM64 and the reduced database lacks CLI and Apple harness units.

[Machine-readable record](activation.json) · [Validation archive](validation.tar.xz)
with checksums, comparison scripts, failed JUnit and captures, active
qualification reports and regression logs. No hosted run, retry, TOOL.2d
cutover or A1.2 execution was started. CI.6c requires separate authorization.
