# CPU.3c bounded architectural observations

## Decision and ownership

The implementation starts at
`20b0d8d984ec8a35e253c034d59194d252bf93bb`. Five additional cases extend the
existing ordinary differential suite. They use its Windows executable fixture
producer, decimal-pair driver, Wine reference, independent baseline/O2 native
variants, exact stream comparator and coverage/qualification evaluator. Existing
cases, expectations and historical CPU.3a receipts are preserved.

The selected mechanism is **multiple scalar projections of a fixed initialized
state**, implemented in
[`architectural_observations.S`](../../tests/differential/fixtures/arithmetic/architectural_observations.S).
It exposes more architectural effects without changing production execution
ownership, materializing a guest state snapshot, or introducing an observation
callback into generated code.

The existing [register-state harness](../../tests/support/register_state.cpp)
and [stack integration test](../../tests/integration/test_stack.py) read the seven
register-state ABI slots (RAX, RCX, RDX, R8–R11) after a function returns. That
boundary is useful for its existing alias tests, but it does not expose arithmetic
flags or establish the values of private registers at the instruction boundary.
The scalar path already has independent ordinary references and per-configuration
receipts; it is sufficient for this bounded slice. A private execution observer
would add optimizer and ownership questions without providing a necessary current
observation. No new execution boundary is added to CPU.2 or EXEC.

The projection helpers are part of the specimen and its reviewed observation
contract. They may affect liveness and optimization compared with a leaf returning
only one result. Claims therefore cover **these complete encoded specimens and
the stated boundary**, not an uninstrumented instruction step. No physical
register residency, instruction-by-instruction native trace, or surviving native
store is inferred. The ordinary scalar entry and backend are unchanged; there is
no hidden instrumentation mode to compare with ordinary execution.

## Exact specimens and observed effects

Every case takes `(vector_index, projection_index)` through the existing
`i64(i64,i64)` Windows x64 function entry. Its complete four-column observation is
obtained with four invocations of the same encoded function and vector.

| Ordinary case | Instruction bytes | Projection 0 | Projection 1 | Projection 2 | Projection 3 |
| --- | --- | --- | --- | --- | --- |
| `arithmetic/observe_add_byte` | `00 d1` — ADD CL,DL | Full post-ADD RCX | Full preserved RDX | Full initialized R8 | CF/PF/AF/ZF/SF/OF |
| `arithmetic/observe_mov_ah` | `88 d4` — MOV AH,DL | Full containing RAX | Full preserved RDX | Full initialized R8 | Six preserved arithmetic flags |
| `arithmetic/observe_mov_ax` | `66 89 d0` — MOV AX,DX | Full containing RAX | Full preserved RDX | Full initialized R8 | Six preserved arithmetic flags |
| `arithmetic/observe_mov_eax` | `89 d0` — MOV EAX,EDX | Full containing RAX, including zeroed upper dword | Full preserved RDX | Full initialized R8 | Six preserved arithmetic flags |
| `arithmetic/observe_shr_dword` | `d3 e8` — SHR EAX,CL | Full containing RAX | Full preserved RCX, copied before scratch use | Full initialized R8 | CF/PF/ZF/SF only |

These exact aliases retain distinct semantics: AH replaces bits 8–15 and preserves
all other RAX bits; AX replaces bits 0–15 and preserves bits 16–63; EAX replaces
bits 0–31 and clears bits 32–63. Each containing-register observation includes a
subsequent full-register read. ADD observes the low result byte and all 56 preserved
parent bits separately from its six flags. SHR observes the entire resulting RAX:
a zero effective count preserves EAX while the dword write clears the parent’s
upper dword. The original native Linux experiment confirms this distinction; it
does not reinterpret the zero-count obligation as preserving all 64 parent bits.

The fixture source owns initialization; its manifests own the actual ordered
input vectors and literal expected streams. The
[independent expectation/control tests](../../tests/differential/test_architectural_observations.py)
review the finite states and derive expected ADD results and flags, MOV alias
writes, CMP flag seeds and SHR results with mathematical integers. These formulas
share no Forge semantic implementation.

ADD and the three MOV cases each have eight initialized states and four
projections: **32 scalar observations per case**. Each initializes a mixed-bit
64-bit parent, a distinct full source, and a distinct R8 witness. Every parent and
source has nonzero upper dword bits. The ADD low-byte pairs are `00+00`, `0f+01`,
`7f+01`, `ff+01`, `80+80`, `81+01`, `fe+ff`, and `55+aa`. The low, upper and source
bits are chosen so truncation, unwanted zero extension, destination/source swaps,
and preservation failures are observable. The eight CMP seeds vary every one of
CF/PF/AF/ZF/SF/OF between zero and one. ADD’s independently computed defined flags
also vary every bit across its vectors.

SHR has ten initialized states and four projections: **40 scalar observations**.
Counts `0, 32, 64, 96` use the same initial EAX and four different incoming flag
patterns; each of CF/PF/ZF/SF takes both values among these masked-zero controls.
Counts `1, 2, 31, 33, 63` exercise effective classes 1 and 2–31, with two different
count-one operands. All RAX seeds have nonzero high bits, and all R8 witnesses are
distinct from the operand and count. The total slice is **168 scalar observations
per execution configuration**. This is bounded coverage, not exhaustive coverage
of values, count encodings or register assignments.

### Observation boundary and helper effects

Before initialization, the incoming projection selector is copied from RDX to
R11, and RDX is cleared so the selector cannot remain in another register at the
instruction boundary. Branches select the finite state; every path reaches one common CMP followed
by exactly one instruction under test. The selector changes only R11 at the
boundary, which is deliberately outside the preservation claim. All observed
registers and flags are otherwise identical between the four projection runs.
The source has no memory-dependent setup, imported calls, image-relative loads or
external state dependency. Stack access is the existing protected return only.

For ADD and MOV, the full destination is copied to R9 immediately after the
instruction, before LAHF can overwrite AH. SETO and LAHF capture the six flags;
MOV normalizes and saves the projection in R10. These capture instructions leave
the flags intact. Only afterward do selector CMPs execute. The returned flag word
is `OF | (LAHF << 8)`, including LAHF’s fixed bit 1. No result mask hides a mismatch.

For SHR, the full post-instruction RCX is first copied into RDX. SETC/SETP/SETZ/SETS
then capture four flags before any flag-changing helper. RCX, R9 and R10 become
scratch registers only after their claimed values have been captured; the full
result RAX remains untouched until copied to R9. The flag word places CF/PF/ZF/SF
at bits 0/8/16/24. It does not read AF or OF and does not mask arbitrary hardware
values after reading them.

[Linked fixture checks](../../tests/differential/build.py) require the exact core
operand spelling, uninterrupted capture sequence and unique full-width return
projections in each built PE. Shape controls reject an intervening flag-clobbering
CMP, the wrong alias/core operands and a truncated R8 projection. Fixture producer
receipts continue to bind the complete executable and source/build context.

## Definedness and remaining obligations

`flagEffect()` and `IntegerSemantics::shift()` in
[`integer.cpp`](../../compiler/src/lift/integer.cpp) distinguish statically known
zero/one counts from dynamic CL. The dynamic path carries CF/PF/ZF/SF when
initialized, but does not provide usable AF or OF facts across all possible
counts. The selected specimen has one shared dynamic CL instruction. Even though
some chosen inputs are masked-zero or count-one, the current proof model does
not establish a safe general AF/OF observation at that boundary. Neither
admission nor flag availability is widened. AF/OF obligations remain unresolved,
including preserved incoming AF/OF for this dynamic masked-zero path.

Only the named source register and initialized R8 witness are newly observed.
R9/R10/R11 and other registers are not a complete non-destination snapshot. The
broad existing other-register obligations remain unresolved. Other unaffected
flags, DF, explicit target RSP/continuation snapshots, complete memory effects,
faults, retry and resumption remain outside these five claims. The ordinary return
and harness completion must still succeed, but scalar equality does not establish
an independent architectural RSP/completion observation.

The ADD/MOV/SHR enclosing forms keep their historical required configurations and
unresolved obligations. New bounded ordinary obligations use the existing reviewed
observation-contract and baseline-transition mechanism. Their success cannot
satisfy an unobserved historical configuration or promote a whole instruction form.
The ordinary production target remains Windows x64 → macOS ARM64.

## Comparator and observer controls

The standard suite validates the complete ordered projection matrix and 13
specific exact-stream mutations: destination, upper parent bits, AH’s untouched
low byte, AX’s upper bits, EAX’s required zero extension, source, R8, ADD OF, MOV
AF/OF, masked-zero SHR CF, defined SHR CF, and count-register preservation.

An opt-in supplemental control also assembles and executes **actual mutated
specimens** on native Linux x64 using the existing
[`native_harness.cpp`](../../tests/support/native_harness.cpp) and CPU.3a’s existing
SysV-to-Windows register/stack bridge. It first runs all five unchanged bodies and
168 projections. Seven bounded mutations then alter exactly one projection for
vector zero, keeping the other three projections unchanged:

| Mutation inserted immediately after the selected instruction | Required observation |
| --- | --- |
| MOV byte 1 to CL after ADD | Incorrect destination byte |
| MOV a parent with bit 40 changed to RCX after ADD | Incorrect preserved upper parent |
| MOV a source with bit 41 changed to RDX after MOV AH,DL | Incorrect source preservation |
| MOV an R8 witness with bit 45 changed after ADD | Incorrect non-destination preservation |
| STC after ADD | Incorrect defined CF |
| STC after MOV AH,DL | Incorrect preserved incoming CF |
| MOV count 1 to RCX after masked-zero SHR | Incorrect count-register preservation |

MOV and STC preserve the other declared observations. All seven executions must
complete normally, produce their exact intended mutation and fail the existing
exact comparator. Crashes, malformed streams or a changed unrelated projection
are not accepted as successful controls. Mutant instructions are test controls,
not new admitted target instructions or discovered production miscompilations.
They are never additional positive semantic observations.

Run the standard controls everywhere, and the optional native experiment only
on a Linux x64 host with installed GNU C++ and binutils:

```sh
python3 -B tests/differential/test_architectural_observations.py
python3 -B tests/differential/test_architectural_observations.py --native-controls build/tmp/cpu3c-observation-controls.json
python3 -B tests/differential/test_fixture_shape.py
```

The optional control records actual versions, commands, input/output streams,
original function encodings, source identities, precise mutations and elapsed
costs. It is supplemental experimental evidence; it supplies no ordinary
Windows/macOS qualification receipt and adds no normal-platform skip.

## Measurements and validation boundary

The retained
[`cpu3c-architectural-observations-linux.json`](cpu3c-architectural-observations-linux.json)
contains the original native x64 observations and all seven actual mutation
outcomes. Its `committed_sources` field is established by comparing each source
against the recorded Git commit, including files absent from that commit. An
uncommitted source is not silently considered identical.

A preliminary same-host run completed in 1.442 seconds: 0.573 seconds compiling
the existing harness, 0.004 seconds assembling original bodies, 0.386 seconds
linking the five original executables, 0.012 seconds executing their batches,
0.415 seconds assembling/linking controls, and 0.021 seconds executing controls.
The remaining time includes tool identity capture, text extraction, comparisons,
file I/O and orchestration. These are a single bounded local sample, not a
whole-ISA throughput estimate. The retained clean-source run has its own exact
timings; source capture and storage costs remain separately visible.

Standard tests passed locally: five observation/comparator tests, 26 fixture-shape
tests and six manifest tests; all 87 manifests validated. The native supplemental
run passed all 168 original observations and seven genuine execution mutations.
Neither this local host nor its supplemental report provides a Forge ARM64,
Windows/Wine, native sanitizer, or hosted-acceptance result. Those outcomes belong
to the existing producers and are reported separately by the CPU.3c implementation
report. No production instruction defect was established by this local slice.

### Hosted Wine reference capture

[Forge CI run 48086312518](https://github.com/RecastIR/forge/actions/runs/48086312518)
captured the actual pinned fixtures at merge source
`d348c54c19a6338cb6e644e839487b1f881af1dd`, for PR head
`5069371c41488aeb38ea6f8e844b14395219b6e0`.
The downloaded [Windows input artifact 16179956567](https://github.com/RecastIR/forge/actions/runs/48086312518/artifacts/16179956567)
has ZIP SHA256
`6d9cab3df5514d699286c61ca7df7718955f257a3069b69b149ff5aa790496c3`.

All ten new reference receipts (five cases in Debug and Release) record success,
exit code zero, empty stderr and the exact expected stdout: **168 scalar
observations per configuration, 336 total**. Inspection verified each executable
against both its receipt and `SHA256SUMS`, manifest identities, stream hashes and
sizes, and the two reproducible-build receipts' checksums bindings.

| Case suffix | Exact core bytes | Function extent | Observations per configuration |
| --- | --- | ---: | ---: |
| `observe_add_byte` | `00 d1` | 563 bytes | 32 |
| `observe_mov_ah` | `88 d4` | 560 bytes | 32 |
| `observe_mov_ax` | `66 89 d0` | 561 bytes | 32 |
| `observe_mov_eax` | `89 d0` | 560 bytes | 32 |
| `observe_shr_dword` | `d3 e8` | 695 bytes | 40 |

Every complete function body within its actual PE `.pdata` extent matches the
retained supplemental native Linux body byte for byte in both configurations.
No DIR64 relocation falls inside those bodies. The retained supplemental producer
is `a50fdd0cd27a535d0ed8086f389e288dcdb3dda8`; its observation assembly SHA256 is
`bbe04817a5dd5b9841670edfddd297d9430ac9a9fc7e869a626606d446708bbc`.
The separately identified executable containers and their drivers remain bound
by the ordinary producer receipts.

The observed reference is `wine-8.0 (Debian 8.0~repack-4)`, running in
`linux/amd64` on an `x86_64` Docker host. Build receipts identify toolchain image
`sha256:049bef20a2fff7fec5ebe48112c21aa1eaa17177dd2db5196ec47364dc82ec09`;
the [pinned toolchain definition](../../tests/differential/toolchain/Dockerfile)
specifies GCC/MinGW `12.2.0-14+25.2` and binutils `2.40-2+10.4`.
Reference receipts identify image
`sha256:dfed54aac688c0b51b510a4f95d18d93ae16505163a0db24c96fbe294e495532`
and runner
`1+sha256.ec1b13151bc9ed6c2f58f6c45e4594accdde32b498b5a2fdc221c6867ab6545c`,
which matches the reviewed capture sources.

The artifact contains `fixtures/windows-x64/{debug,release}/build.json`,
`SHA256SUMS` and the five executables, with individual receipts and streams under
`differential/reference/windows-x64/wine/{debug,release}/arithmetic/observe_*`.
No defect was found in this inspection. At this reference-review boundary,
macOS baseline/O2 comparisons remain separate and pending; these ten receipts
establish reference outcomes only, not successful target qualification or the
combined hosted acceptance gate.

### Hosted Release target and matching references

[Run 415, attempt 1](https://github.com/RecastIR/forge/actions/runs/48109164427)
captured the Release target results at merge source
`969e0cd0d7c79149a04904da04ae337d6fc43312`. The existing coverage owners
`build_metadata`, `verified_export`, `reference` and `inspect_result` reopened
the actual fixture executables, independent Wine receipts, canonical and O2 IR,
and target streams for the five new cases and the two original named cases.
All seven Release cases passed this review, with baseline and O2 outcomes kept
separate. Every variant completed with exit code zero, empty stderr and stdout
exactly equal to both its manifest and its independently captured Wine stream.

| Case suffix | Release baseline outputs | Release O2 outputs | Wine outputs in each of Debug and Release |
| --- | ---: | ---: | ---: |
| `observe_add_byte` | 32 | 32 | 32 |
| `observe_mov_ah` | 32 | 32 | 32 |
| `observe_mov_ax` | 32 | 32 | 32 |
| `observe_mov_eax` | 32 | 32 | 32 |
| `observe_shr_dword` | 40 | 40 | 40 |
| Original `flag_add` | 21 | 21 | 21 |
| Original `shift_dword` | 12 | 12 | 12 |
| **Selected total** | **201** | **201** | **201** |

The selected Release results contain **14 completed native variants and 402
scalar target observations**; the five new cases account for 336 observations.
The separate Debug/Release Wine review validates **14 reference receipts and
402 reference observations**, including ten receipts and 336 observations for
the new cases. No mismatch or execution failure was found in this selected
evidence. The complete Release suite records 69 executed cases, all passed,
with 16 reference-only and two blocked entries; detailed source/observation
review here covers the selected seven.

The executable digests match the unchanged checksum files and reference
receipts. Manifest identities, reference stream sizes/hashes and the exact
reference identity in every target receipt agree. The suite's run ID and
Forge/contract-helper digests match the retained Dev producer. Every selected
canonical/O2 IR digest validates, and the two IR artifacts differ for every
case. The seven active reviewed observation contracts match both the current
case owners and their committed source bytes at the captured merge revision.

All seven complete function bodies are byte-identical between Debug and
Release. The five new bodies match the retained native-x64 control bodies,
with the extents listed above. The original `flag_add` and `shift_dword` bodies
are 10 and 52 bytes respectively and match their run-405 bodies. No selected
body contains a DIR64 relocation. These byte checks do not replace the separate
container, driver, entry and reference identities checked by the owners.

The fresh Wine publication records the same Wine version and runner version
listed above, with reference image
`sha256:4990de9408a5a720ba3d3bf2ef52b6e9d9354210b9c675c13abbd8a50480e64c`
and toolchain image
`sha256:46f784ffad95bb4cd98f34f3bde0863b00458c401d6a37a25914948be94b206f`.
The native producer records Darwin ARM64, macOS 26.7.2, Xcode 26.6, Apple Clang
21.0.0, SDK 26.5, LLVM 23.1.5 and Python 3.12.10.

The actual [ordinary fixture build rules](../../tests/CMakeLists.txt) verify
canonical IR for baseline and apply `opt -passes=default<O2>` before verifying
the O2 artifact. Both invoke `llc -filetype=obj` **without an explicit `-O`
setting**. Baseline therefore identifies the IR configuration; it does not
claim unoptimized machine code. The separate integration reference helper's
explicit `llc -O=2` setting is not attributed to these ordinary fixture builds.

The retained compilation logs measure the following native-build elapsed times.
Each includes verification, O2 optimization where applicable, code generation
and linking; the phases are not individually timed in these logs.

| New Release case | Baseline build | O2 build |
| --- | ---: | ---: |
| `observe_add_byte` | 0.201 s | 0.347 s |
| `observe_mov_ah` | 0.169 s | 0.318 s |
| `observe_mov_ax` | 0.242 s | 0.338 s |
| `observe_mov_eax` | 0.271 s | 0.276 s |
| `observe_shr_dword` | 0.286 s | 0.230 s |
| **Sum of individual elapsed measurements** | **1.169 s** | **1.509 s** |

The sums are not suite wall time. Four workers share CMake configurations,
whose initial configuration costs are 7.297–7.399 seconds per worker across
the full suite. The retained `stages.tsv` records 55 seconds for the complete
Release stage. Separate per-case translation, native execution, comparison and
Wine execution times are not retained for these five cases and are not inferred
from the build measurements. These observations establish no whole-ISA rate.

#### Retained artifacts and selection provenance

The [original Release artifact](https://github.com/RecastIR/forge/actions/runs/48109164427/artifacts/16192171265)
is retained byte for byte as
[`cpu3c-run415-ordinary-release-a1.zip`](guest-instruction-qualification/evidence/cpu3c-run415-ordinary-release-a1.zip):
1,815,199 bytes, 1,197 members, SHA256
`e568d10eac5b84cb513134d7cafae71613375b9ed667cf2f39be5ff60c0b8363`.

The [original Windows input artifact](https://github.com/RecastIR/forge/actions/runs/48109164427/artifacts/16188773540)
was downloaded and verified at 17,190,495 bytes with SHA256
`9f939022ad89ea327ddabf2aabb507558eece1acf42bc35966acf0f18aab3438`.
The retained
[`cpu3c-run415-selected-references-a1.zip`](guest-instruction-qualification/evidence/cpu3c-run415-selected-references-a1.zip)
is explicitly a **derived selection**, not that original hosted ZIP. It has
60 members, 1,480,011 archive bytes, 3,626,176 uncompressed member bytes and SHA256
`81571b70ede9127f7a335a6e4024eb789240151cc0db962092cef10aafd710c7`.
The archive comment also identifies the original run, artifact and ZIP digest.

The selection contains the seven named complete executables in each of Debug
and Release under `fixtures/windows-x64/{debug,release}/`; the corresponding
`result.json`, `stdout.bin` and `stderr.bin` under
`differential/reference/windows-x64/wine/{debug,release}/arithmetic/<case>/`;
and both complete `build.json` and both complete `SHA256SUMS` files. Every member
path and byte was compared with the verified original ZIP; archive CRC checks
also passed. The checksum files are preserved whole because their exact bytes
are bound by `build.json`. Original receipts and streams are not rewritten.

The existing per-case owners can reopen these selected inputs without another
evidence format. The subset does not supply omitted fixtures for a full-suite
replay; the full Release result archive and subsequent combined gate remain
separate evidence. At finalization, **Debug target results and current combined
named-claim acceptance remain pending**. At the user's direction, the PR proceeds
to maintainer review without waiting for outstanding hosted validation. Queued
or running jobs, and future results not yet reviewed, are not counted as passes.
Passing Release and Wine observations do not discharge those requirements or
promote the enclosing instruction forms.

## Memory and resource safety

Production owners and the register-state ABI are unchanged. The observation
bodies use only volatile registers and do not allocate guest memory or modify
RSP. Every native control owns a temporary directory; `TemporaryDirectory` removes
objects, binaries, bridges and mutants on success or failure. Subprocess execution
has a 45-second bound and captures both output streams. The ordinary producers
retain their existing process, image and artifact ownership. Local native x64
controls are not sanitizer evidence for Forge or its runtime.
