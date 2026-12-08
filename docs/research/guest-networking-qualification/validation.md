# NET.1 validation record

## Audited baseline and scope

The production audit is `20b0d8d984ec8a35e253c034d59194d252bf93bb`.
All changes are research fixtures, validators, documentation and temporary
capture wiring. Production APIs, runtime owners and public ABI are unchanged.
Native producer revisions, receipts and final publication are recorded separately.

## Qualification status

The corrected Windows x64 capture is qualified with eleven schema-2 rows.
The corrected Darwin ARM64 release/ASan+UBSan captures are still being collected.
Their original failed captures do not satisfy successful-profile gates.
Local Linux execution is portability evidence only.
The source audit, native APIs, logical model and production Forge regression
gate remain four distinct forms of evidence.

## Initial local checks

- All eleven Go model/validator tests and `go vet` passed with Go 1.26.5,
  Linux x86_64. The final validator strengthens Windows failed-connect readiness
  using already captured fields; native recapture is unnecessary for that check.
- The model self-check rejects 21 semantic corruptions and accepts its unchanged
  trace. Native and receipt corruption-control results are recorded with the
  retained validation output after capture.
- `make format-check` could not select a full LLVM 23 installation in this
  environment. The repository's supported runtime-only quality entry point and
  separately installed clang-format 23.1.5 are used to check the same owned
  source inventory; the isolated specimen is checked explicitly.
- Full local `make lint` needs the provisioned LLVM/preset compilation database;
  its unavailable status must not be relabeled as a pass.

## Review

An independent architecture/source review checked the proposed profile,
upstream contracts, existing resource/output path and authority boundaries.
Corrections preserve already queued WSAAsyncSelect message ownership, distinguish
kernel transport activity from Forge-owned borrower drain, bound first TCP
shutdown to SD_SEND, defer connected UDP, state the documented concurrent-close
restriction and avoid prohibiting legitimate MEM-authorized synchronous access.
No source audit or native execution was inferred from those review conclusions.

## First committed producer and retained failures

The first hosted producer is
`f4cfc249ea77f25c4431c8571d36a0ea489fad23`. Its PR event merge is
`80e59457e542be6b2f7a288acb42a5525884e9b7`, retained by the evidence branch
`evidence/net1-initial-event-80e5945`. The producer remains an ancestor of the
research branch. Original receipts are immutable; corrections create new
producers and captures.

The first Windows capture built successfully and exited 2 during execution,
after complete NET-ABI and NET-W01 rows. The diagnostic `integer getsockopt
(native_error=0)` does not identify which option, native result or returned
extent violated the helper's assumption. The corrected observer records those
fields for named Boolean queries. Its original execution failure is retained,
not promoted to a successful Windows profile.

The first Darwin release and ASan/UBSan captures built and executed successfully,
emitted all ten rows, and failed semantic validation at NET-H01. Their instrumented
execution produced no sanitizer diagnostic; that does not turn a semantic
failure into a successful profile. TCP_NODELAY returned raw 4;
the original validator incorrectly required zero or one. Pinned XNU source
returns the TF_NODELAY bit, whose value is four. The same capture's held bound
nonlistener left the connection pending at the bounded observation: EINPROGRESS,
empty readiness, zero SO_ERROR and ENOTCONN from getpeername. This is consistent
with XNU dropping a SYN for an existing CLOSED TCP control block, rather than
treating it as an absent endpoint. Neither zero SO_ERROR nor elapsed watchdog
time establishes connection success or failure.

The bounded correction preserves those raw observations, records pending versus
refused explicitly, and adds a targeted Darwin experiment with an established
connection retaining the port after its listener closes. Until a new native
capture validates that experiment, asynchronous refusal remains unqualified.
Historical failure validation must substantively check the original observation
inventory and original producer's rejection predicate, not merely its digest
and explanation. [Native scenarios](native-scenarios.md) and the
[upstream inventory](upstream-sources.md) retain the exact contract boundaries.

Hosted provenance now independently binds each receipt to retained provider
run/job/artifact metadata and the original artifact ZIP, including exact member
bytes. This closes coordinated run/attempt reassociation while preserving the
reviewed trust boundary: the validator cannot attest execution against someone
who replaces every trusted ledger, provider snapshot and archive together.

## Corrected producer and source applicability

The corrected native producer is
`1bb869aef76ee64ef7f4260243d65ec5bba1a964`, event merge
`5ad2a758d5b99a99ef97a0bc3099c1f06210d600`, preserved by
`evidence/net1-second-event-5ad2a75`. It declares native schema 2, adds bounded
Windows Boolean-query diagnostics, distinguishes the bound-nonlistener
observation's pending/refused states, and adds the Darwin-only NET-H02b refusal
case. Its native source SHA-256 is
`83b2a9878a9bdb046f3c204c28872545dae00887db22b43be8d353459dd5b986`.

The current validator requires that schema from the committed source. The
original f4 specimen hash selects schema 1. Historical source maps remain
unchanged. The logical model remains schema 2 with thirteen schedules and its
original authoritative f4 receipt; no networking experiment is substituted for
that model evidence.

The successful corrected Windows capture records one-byte extents for the four
named Boolean queries despite four-byte offered buffers. Its retained-read
case reaches terminal cancellation and demonstrates subsequent socket usability.
A failed WSAGetOverlappedResult writes zero into byte-count storage but does not
make that output valid. The first helper failure's offending option/extent
remains unknown; the later capture does not retroactively add missing fields.

## Additional repository checks

The 47-file audit manifest matches the exact baseline Git objects, all three
required dependency merges are ancestors, and all three development archive
file hashes and the retained Git bundle validate. Relative links in the seven
initial report/package Markdown documents resolve; final additions receive the
same check before publication.

The local runtime-only build uses CMake 4.5.1, GCC 14.2.0 and Debug configuration:

```sh
/workspace/scratch/9fbb274d3252/net1-tools/cmake/data/bin/cmake -S . -B build/tmp/net1-runtime -DFORGE_RUNTIME_ONLY=ON -DBUILD_TESTING=ON -DCMAKE_BUILD_TYPE=Debug
/workspace/scratch/9fbb274d3252/net1-tools/cmake/data/bin/cmake --build build/tmp/net1-runtime -j3
/workspace/scratch/9fbb274d3252/net1-tools/cmake/data/bin/ctest --test-dir build/tmp/net1-runtime --output-on-failure
```

All five tests passed: runtime_contract, runtime_process_admission,
runtime_memory_qualification, runtime_sleep_adapter and runtime_c_smoke. Existing
compiler warnings were not suppressed or changed. No production source changed
between that check and this research package.

The supported formatting fallback passed using clang-format 23.1.5:

```sh
PATH=/workspace/scratch/9fbb274d3252/net1-tools/clang_format/data/bin:$PATH /workspace/scratch/9fbb274d3252/net1-tools/cmake/data/bin/cmake -DACTION=format-check -DFORGE_RUNTIME_ONLY=ON -P cmake/quality.cmake
/workspace/scratch/9fbb274d3252/net1-tools/clang_format/data/bin/clang-format --dry-run --Werror docs/research/guest-networking-qualification/native.cpp
```

The absolute executable paths identify the actual local toolchains. The
[retained CTest log](checks/local-runtime-ctest.log) records the five test executions. The failed full `make format-check` selection and unavailable local
`make lint` remain distinct from those passing checks. Hosted repository quality
and regression results are recorded separately.

## Final hosted gate

The dedicated research PR is [#71](https://github.com/RecastIR/forge/pull/71).
The corrected producer is running [Forge CI 48092052839](https://github.com/RecastIR/forge/actions/runs/48092052839).
Its native observations are separate from the final publication-head gate. Missing,
failed, canceled or skipped hosted jobs cannot satisfy acceptance. Existing
unrelated failures remain identified separately; no gate is disabled here.
