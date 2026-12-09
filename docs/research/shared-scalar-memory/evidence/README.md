# Retained CONC.2a evidence

**Current v2 Linux evidence: ACCEPTED, 500 records. Native macOS ARM64 evidence:
BLOCKED pending an applicable hosted capture and artifact review. Architecture:
CONDITIONAL.** These results do not change production memory operations or enable
another guest thread. The [architectural report](../README.md),
[semantic argument](../semantics.md) and [protocol guide](../../../../tools/shared-scalar/README.md)
own the interpretation and admission boundaries.

This ledger distinguishes the corrected v2 capture, the earlier incomplete v2
capture, explicitly superseded v1 observations, and diagnostic controls. Failed
and historical observations remain intact.

## Current v2 capture

[linux-v2-llvm23.1.5.tar.gz](linux-v2-llvm23.1.5.tar.gz) contains the complete
corrected capture: source snapshots, command receipts, raw output, optimized IR,
objects, executable binaries, disassembly and artifact digests.

| Identity | Recorded value |
| --- | --- |
| Capture schema | `forge.shared-scalar.v2` |
| Observation schema | `forge.shared-scalar.observation.v2` |
| Capture time | December 8, 2026, 18:58:48 EST (`2026-12-08T23:58:48Z`) |
| Repository baseline | `f9365422a9ec7928b4512a47f2813fc935a15072` |
| Native fixture SHA-256 | `067ef47cec4886437b63c7b021582494d8d341925f693c789e897b7b501cc58a` |
| Bundle SHA-256 | `3833ee364d011badef96ee21653110b4fc0d22471df6b63a6716876f05e6f5fa` |
| Bundle size | 1,094,508 bytes |
| Inventory | 53 commands, 21 source snapshots, 153 artifacts |
| Execution host | Linux x86-64; captured `uname`: `Linux 6.18.64 x86_64` |
| Go | `go1.27.4` |
| Clang, opt, llc, llvm-objdump | LLVM **23.1.5**, upstream `392dfff97d29b59d77e5cac6d4b6ef2585fe7117` |
| Native linker | GNU ld 2.44, explicitly selected and checked against the driver expansion |
| Native execution target | `x86_64-unknown-linux-gnu` |
| ARM64 lowering target | `arm64-apple-macosx11.0.0`; these objects were not executed on Linux |

Research corrections were uncommitted during capture. Exact source snapshots
and digests bind the tested implementation; the baseline commit alone does not
claim those corrections already existed in Git. The
[derived v2 summary](summary-v2.json) records both v2 capture identities, all
configuration totals, readable-copy digests and diagnostic artifact identities.

The local capture merge is retained in
[capture-baseline-v2.bundle](capture-baseline-v2.bundle), SHA-256
`8fd4d63582ee1193b5ec0a4478df35b06c60c6dac331a011128bfa45ec41eb35`.
Its prerequisites are the reviewed PR head `e23a4022a970f33e6359f0d4269a5929565a9be5`
and integrated main `bcf919aa1ada8b0bf2d7a351b4733ba2110ad061`.
The publication commit can differ from that local merge; exact tested source
snapshots remain authoritative. `git bundle verify` passed with those prerequisites.

### Observed results

Each configuration contains **250 records**: 48 sequential, 48 atomicity,
32 publication, 32 polling, 36 MP/SB/LB litmus, and 54 individually identified
admission rejection cases. The configured iteration count is 2,000. For
atomicity, this is the minimum qualifying reader-observation count; additional
samples remain visible and are checked.

| Observation | O0 | O2 |
| --- | ---: | ---: |
| Complete case records | 250/250 | 250/250 |
| Total recorded observations across all families | 397,430 | 483,446 |
| Atomicity cases observing both patterns in qualifying batches | 48/48 | 48/48 |
| Atomicity reader operations, including unqualified batches | 101,376 | 187,392 |
| Atomicity qualifying observations | 98,304 | 98,304 |
| Qualifying reader batches / total reader batches | 96/99 | 96/183 |
| Completed writer stores, including the setup burst | 176,256 | 318,592 |
| Admission cases rejected with unchanged output and storage | 54/54 | 54/54 |
| Forbidden observations | 0 | 0 |
| Atomicity timeouts / exhausted work bounds / construction failures | 0 / 0 / 0 | 0 / 0 / 0 |

Every accepted atomicity case has at least 2,048 qualifying samples, both scalar
patterns, and completed writer progress. A reader batch qualifies only when its
independent progress snapshots span at least two completed writer bursts. One
publication could follow stores completed before the first snapshot; the second
advance establishes a complete intervening burst. The validator recomputes this
classification and all counters from the retained batches. Neither worker-entry
flags nor a producer's `passed` status can substitute for the trace.

These are finite observations of the stated fixture. They establish meaningful
participation within common experimental intervals, not exact simultaneous
execution of individual native instructions, proof of indivisibility, or complete
x64 ordering. Unqualified batches remain in the record; an invalid value in any
batch rejects the experiment.

Readable byte-for-byte copies of current bundle members:

- [O0 observations](linux-v2-O0-observations.jsonl).
- [O2 observations](linux-v2-O2-observations.jsonl).
- [Optimized ARM64 probes](optimized-probes-arm64-O2-v2.ll).
- [ARM64 scalar disassembly](scalar-arm64-O2-v2-disassembly.txt).

These copies aid review; they do not replace complete-bundle validation.

### Ordering and lowering inspection

Store-buffering `00` outcomes, summed across the four checked/direct path pairs:

| Configuration | Relaxed | Acquire/release | SC |
| --- | ---: | ---: | ---: |
| O0 | 14 | 41 | 0 |
| O2 | 15 | 8 | 0 |

The weaker profiles permit `00`; SC forbids it. A permitted outcome need not
appear in a bounded run, and these counts are neither expected frequencies nor
performance results.

The actual retained helper IR contains all **24 aligned volatile atomic
width/order/operation combinations** in each configuration. O2 admission guards
precede scalar accesses. The retained ARM64 direct primitives use the
corresponding byte, halfword, word and doubleword LDR/STR operations for relaxed
access and LDAR/STLR-family operations for ordered access. This describes the
sampled backend and target, not a general result inferred from instruction names.
Native macOS execution remains a separate obligation.

## Earlier v2 capture: incomplete coverage retained

[linux-v2-incomplete-llvm23.1.5.tar.gz](linux-v2-incomplete-llvm23.1.5.tar.gz)
retains the first complete attempted O0/O2 execution, including its failure,
source snapshot, binaries and raw streams.

- Capture time: `2026-12-08T23:55:09Z` (18:55:09 EST).
- Bundle SHA-256: `cc55cc4f9780d1daca2bfa3585c4a1062fcc54416f972280b180b5e0b08ef018`.
- Size: 1,212,730 bytes; 52 command receipts, 21 source snapshots, 151 artifacts.
- Native source SHA-256: `f7d75b11f69f2be8a1975c313a5b270c560ce5412eba0e012e26cb7c730a2411`.
- Capture result: **FAILED**. `O2-execute` exited 1; no successful final revision
  receipt was fabricated after the capture stopped.

The O2 16-bit relaxed case with an optimized writer and checked reader completed
**16,777,216 writer stores** and **4,194,304 reader loads**, but all 4,096 reader
batches had identical before/after writer-progress counters. Every sample was
pattern A. There were **zero qualifying batches, zero qualifying observations,
zero pattern-B observations and zero forbidden values**. It exhausted the reader
work bound and reported `incomplete`.

The [complete failed case record](linux-v2-incomplete-atomicity.jsonl) retains
all 4,096 progress brackets. It is an exact selected line from the failed bundle's
`logs/O2-execute.stdout`; its digest and selection provenance are in
[summary-v2.json](summary-v2.json). The whole O0 and O2 streams remain in the
bundle. This failure demonstrates why worker completion alone is insufficient.
Even changing its producer status to `passed` and clearing the work-limit flag
would leave independently insufficient raw coverage.

The original v2 loops yielded only at completed writer and reader burst
boundaries. With unfavorable scheduling, both could repeatedly run between the
other's sampled intervals, and each writer yield left pattern A in storage.
The corrected fixture supplies coarse reader scheduling opportunities inside
its 1,024-load bracket and alternates writer pair order across 64-burst yield
groups. It still performs 32 complete A/B pairs per writer burst. No tested
scalar access waits for a corresponding peer access; no pattern acknowledgment
or synchronized demonstration is counted as coverage.

The successful bundle above is a **new capture of corrected source**, with the
same coverage obligations and bounds. There is no retry loop, discarded failed
case or statistical acceptance threshold. The earlier failed bundle remains
FAILED and inapplicable to the corrected source.

## Diagnostic controls and scheduling check

[linux-v2-diagnostics.tar.gz](linux-v2-diagnostics.tar.gz) retains the exploratory
controls before and after the scheduling correction, including exact fixture
snapshots, diagnostic wrapper source, command scripts, compiled outputs, raw
streams and verification summaries. Its SHA-256 is
`377c2b85b81844c1436600e3eee56d8e1a66c3dfc02d6a2507e78bf025ac34b9`;
size 150,386 bytes. All member digests are listed in `summary-v2.json`.

| Final-source diagnostic | Observed result |
| --- | --- |
| First thread construction failure | `incomplete`, zero observations; construction failure retained. |
| Second thread construction failure | `incomplete`, zero observations; already-created peer cancelled and joined. |
| Expired deadline | `incomplete`, timeout retained, zero observations. |
| No writer progress | `incomplete` after 4,096 batches / 4,194,304 loads; work-bound exhaustion retained. |
| Invalid values exclusively in an unqualified batch | `failed`, all 1,024 invalid observations retained as forbidden. |
| Entire final fixture constrained to one Linux CPU | 250 records passed; all 48 atomicity cases observed both patterns; 2,019 qualifying batches / 2,067,456 qualifying reads; zero forbidden values. |

The single-CPU JSONL also passed the unchanged v2 observation validator. These
are **diagnostic checks, not an authoritative capture or native qualification**.
The fault-injection wrapper returns zero when the expected incomplete/failed
fixture result is observed. It deliberately replaces or controls experimental
inputs; those records cannot qualify real competing accesses. The diagnostic
archive does not have the authoritative capture tool's independent tool-identity
and per-command exit receipts. Its `pre-scheduling/failed-link-wrap` directory
also retains an earlier unsuccessful interception attempt.

## Validate current v2 evidence

From the repository root, with the pinned Go toolchain:

```sh
mkdir -p build/tmp/conc2a-v2-replay
tar -xzf docs/research/shared-scalar-memory/evidence/linux-v2-llvm23.1.5.tar.gz \
  -C build/tmp/conc2a-v2-replay
cd tools
go run ./shared-scalar validate --root .. --evidence ../build/tmp/conc2a-v2-replay
```

Validation after extraction was executed and returned:

```json
{
  "evidence": "ACCEPTED",
  "native": "BLOCKED",
  "architecture": "CONDITIONAL",
  "records": 500
}
```

The actual output includes an explanatory `reason`. Repeating validation with
`--require-native` was also executed and **exited 1**, rejecting Linux evidence
as native macOS qualification. Keep validation outputs outside the extracted
capture: additional files correctly change the artifact inventory and cause
rejection. Historical absolute command paths remain provenance and need not
exist; current experiment sources must match the captured snapshots.

## Native macOS ARM64 obligation

**BLOCKED: the corrected-source macOS presets job has not started, so no
applicable native capture or artifact is available to inspect.** At the
December 8, 2026, 19:19:41 EST check (`2026-12-09T00:19:41Z`):

| Native attempt | Observed state |
| --- | --- |
| Corrected source revision | `d7bc830cf1c952d13a5e8a1d729eb95f75208a04` |
| Forge CI | [Run 48193648107](https://github.com/RecastIR/forge/actions/runs/48193648107), queued |
| Existing macOS presets allocation | [Job 147929139271](https://github.com/RecastIR/forge/actions/runs/48193648107/job/147929139271), queued on `macos-26`; no assigned runner or executed steps |
| Prerequisites | `runners` and `quality-linux` succeeded |
| Applicable shared-scalar artifact | None; the eight available artifacts concern other CI checks |
| Native capture identity / qualification | No capture produced; **BLOCKED** |

The precise observed blocker is the queued native job after its prerequisites
completed. The API does not establish the cause of the queue. No native compiler,
linker, SDK, executable or observation result is inferred from this state. The
follow-up ledger publication does not change the corrected experiment sources;
subsequent workflow status must be checked independently.

The earlier reviewed PR head's workflow run
[48166736955](https://github.com/RecastIR/forge/actions/runs/48166736955) also had
its macOS presets job queued when checked. Even a successful result from that old
source could not close the revised v2 gate.

The existing [shared-scalar action](../../../../.github/actions/shared-scalar-qualification/action.yml)
runs inside the existing macOS presets allocation. No additional ordinary macOS
job is introduced. The current-head native artifact must supply pinned LLVM,
native compiler/linker/SDK/host identity, actual ARM64 executable architecture,
O0 and O2 observations, helper lowering and exact source/artifact applicability.
Inspect that artifact before recording a native capture identity and changing
this status. An unrelated green CI run or cross-target object is insufficient.

To capture on a native macOS ARM64 host:

```sh
cd tools
go run ./shared-scalar capture --root .. \
  --llvm-bin /path/to/pinned/llvm/bin \
  --out ../build/tmp/conc2a-native --iterations 2000 --require-native
```

A successful applicable native capture would close only this bounded native
evidence obligation. General guest-byte lifetime, overlapping widths, population
transitions, revocation, locked operations and guest fences remain outside the
qualified profile and within the stated CONC.2b/adjacent-track boundaries.

## Superseded v1 evidence

The original [v1 bundle](linux-x86_64-llvm23.1.5.tar.gz),
[summary](summary.json), [O0 observations](linux-O0-observations.jsonl),
[O2 observations](linux-O2-observations.jsonl),
[optimized probes](optimized-probes-arm64-O2.ll),
[disassembly](scalar-arm64-O2-disassembly.txt), and development-timeout material
remain **byte-identical** to reviewed head
`e23a4022a970f33e6359f0d4269a5929565a9be5`.

The v1 bundle SHA-256 remains
`c91f138a14446ca084c008111ce218d6def8efbe063fbbcaa2c133f854e1e425`
(919,464 bytes), captured at `2026-12-08T21:26:18Z` against baseline
`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`. It contains 53 commands, 20 source
snapshots and 152 artifacts, with 200 case records per configuration.

Its old atomicity fixture accepted either pattern after a shared start barrier
without establishing competing writes during the observation interval.
**7/48 O0 cases and 28/48 O2 cases observed only pattern A.** Those results do
not prove a lack of worker overlap, but cannot establish the revised coverage
contract. The old `ACCEPTED`/`passed` summaries remain historical statements
under v1; they are explicitly **SUPERSEDED**, not reinterpreted as v2 success.

Historical integrity was revalidated with the retained v1 source validator,
returning 400 accepted records under that old contract. The current v2 validator
was separately exercised against v1 evidence and correctly exited 1 for
incompatibility. To reproduce historical validation:

```sh
mkdir -p build/tmp/conc2a-v1-replay
tar -xzf docs/research/shared-scalar-memory/evidence/linux-x86_64-llvm23.1.5.tar.gz \
  -C build/tmp/conc2a-v1-replay
cd build/tmp/conc2a-v1-replay/sources/tools
go run ./shared-scalar validate --root .. --evidence ../..
```

Do not run the current producer over old observations or add missing coverage
fields after capture. Doing so would replace their historical meaning.

### Older exploratory polling timeout

The original [development timeout observations](development-timeout/o2.jsonl),
[source archive](development-timeout/sources.tar.gz) and
[limitation record](development-timeout/note.json) retain a 32-bit SC publication
case with 1,999 observed publications, zero stale payloads and one timeout.
It used a fixed one-million-poll budget. The original native binary hash,
independent native exit status and stderr were not retained before rebuilding;
this remains exploratory data, not a qualification bundle. The old native source
SHA-256 is `523f5920c025f15a07c6a9497128ca70fc5310dad68116d680b4d3039c435f7f`.
No missing metadata has been invented. Scheduler delay remains a plausible
explanation, not a diagnosis established by a scheduling trace.

## Validation and limits

[Validation logs](validation-v2.tar.gz) retain the Go test stream, quality-tool
output, sanitizer observations, historical preservation checks and extracted
bundle validation. `checks.json` indexes the supplemental commands and their
exit codes; these logs do not replace the authoritative capture receipts.
The archive SHA-256 is
`22a102c70d0f5655160d275481502f00f3d0f2b3fb19605e8d577f95967dd282`.

| Check | Result |
| --- | --- |
| `go test ./shared-scalar` and `go vet ./shared-scalar` | Passed, including complete v2 acceptance; all 54 missing admission cases; missing coverage/batch fields; single-pattern and unqualified-only patterns; inconsistent counts; invalid values concealed in qualified/unqualified batches; timeout/construction/budget false success; historical incompatibility. Existing integrity, identity and command checks remain enforced. |
| Corrected O0/O2 Linux capture and extracted-bundle validation | Passed; exact authoritative receipts are retained. |
| Linux validation with `--require-native` | Expected exit 1; native BLOCKED. |
| LLVM 23.1.5 fixture C++ compilation with `-Wall -Wextra -Werror -Wconversion` | Passed in focused checks; authoritative capture retains its own exact flags. |
| Pinned fixture `clang-format --dry-run --Werror` | Passed. |
| Pinned fixture `clang-tidy` | Exit 0; eight reviewed advisories: six nesting/function-size findings, intentional completed-record flushing via `std::endl`, and adjacent load/store case-name parameters. No blocking finding or warning suppression. |
| `make format-check` | Passed with pinned LLVM and locally provisioned CMake. |
| `make lint` | Not completed: lint preset is not provisioned locally; command requests `make provision PRESET=lint`. Focused fixture analysis above is separate. |
| ASan + UBSan, final C++ fixture and checked helper at O2 | Passed: 250 records, zero forbidden observations, empty stderr. Native C++ was compiled with `-g -fsanitize=address,undefined -fno-omit-frame-pointer`; direct LLVM atomic object was linked uninstrumented. `ASAN_OPTIONS=detect_leaks=0` accommodates the host's ptrace restriction; no leak-detection or fully instrumented direct-IR claim. |
| Historical preservation | All nine retained v1 evidence files other than this explanatory ledger are byte-identical to the reviewed head. |
| Full Forge build / CTest / Windows differential execution | Not run locally. No production behavior changed; normal CI gates remain required. |

Hashes and receipts establish internal consistency under the trusted-capture
model; they cannot prove that a malicious publisher executed a command. Source
review, controlled capture, platform applicability and architectural acceptance
remain distinct obligations.
