# INT.3 — Application-driven delivery roadmap

**A1 is complete and accepted for bounded selected-root native equivalence of
upstream zlib 1.3.1 Adler-32 in the fixed-buffer driver.** The native macOS
ARM64 baseline and LLVM `default<O2>` products for the frozen Debug and Release
Windows x64 PEs matched their respective Windows references for all ten corpus
cases. The accepted claim covers the selected root and observed effects.
General zlib compatibility and whole-executable support remain outside its scope.

The [A1.1 inventory](../../application-workloads/a1-1/README.md) records the linked
PEs. The [A1 disposition](../../application-workloads/a1-2/README.md) records
the accepted A1.2a run 49004487761, attempt 1, with 20 admitted Windows records
and 40 matching native comparisons. Its producer is
`cc1416f44c92030be9462cae783b0302219727fa` and its evidence publication is
`9e7857b03f88cc1860142f95f367b26fe82e6bb0`. The [original failed
campaign](../../application-workloads/a1-2/attempt-1/README.md) retains its
observations and incomplete disposition separately.

This roadmap starts at Forge main `9e85c3480c8ee4b53716a939a7c674a3bffad593`.
Use the [integration closeout](../int2/integration-readiness.md#acceptance-by-dimension)
for publication evidence, the [handoff](../int2/int3-handoff.md) for the 132
capability dispositions, and the [accepted owner amendments](../int2/architecture-amendments.md#amendment-map)
for architectural authority. Architecture owners determine how to implement a
capability. Use the [initial release priorities](#initial-release-priorities)
to schedule work against observed demand.

## Why Adler-32

The upstream C function contains byte reads, two checksum accumulators, branches
and unrolled loops. Lengths around 16 and 5,552 exercise distinct paths. Its
inputs and full-width result admit cheap independent observations. In comparison,
`compress2` would add initialization, deflate state, allocation and cleanup.
A file compression utility additionally brings process startup and file semantics.
Neither dependency is needed to observe a fixed-buffer checksum.
[Candidate assessment](../int2/application-driven-delivery.md#first-real-workload-recommended-selection)

| Frozen upstream input | Git identity at zlib v1.3.1 |
| --- | --- |
| [Commit](https://github.com/madler/zlib/commit/51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf) | `51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf` |
| [adler32.c](https://github.com/madler/zlib/blob/51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf/adler32.c) | `04b81d29bad1691878648d7ae1680726abd905e4` |
| zutil.h / zlib.h / zconf.h | `48dd7febae65eeeaad7794f0a9317bcd054c107f` / `8d4b932eaf6a0fbb8133b3ab49ba5ef587059fa0` / `62adc8d8431f2f9149ae0b1583915e21a28dd8b5` |
| [LICENSE](https://github.com/madler/zlib/blob/51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf/LICENSE) | `ab8ee6f71428c3e4646b12b64ad387cde33462e5` |

Keep upstream attribution and the full original notice in any source distribution.
Identify Forge's driver separately, mark any altered source, and preserve upstream
origin. Product documentation acknowledgment is appreciated and optional. Record
the actual transitive header set and toolchain inputs in the build manifest.

## First implementation task — freeze and inventory the PE

**Entry gate:** CI.5 is integrated, the implementation baseline has passed the
applicable native and process-owner gates, and the implementation task is released
in Slot A. BUILD owns reproducibility, PE/ARCH own admitted image facts, REC owns
reachable code and targets, and CPU/MEM/EXEC own semantics, memory and calls.
Use the established Linux amd64 fixture builder for inventory. No macOS runner
is needed to establish PE identity or disassemble it.

1. Use the pinned MinGW-w64 Win32-thread-model x64 GCC package `12.2.0-14+25.2`,
   headers/libraries `10.0.0-3` and binutils `2.40-2+10.4`. Keep the repository's
   C11 Debug (`-O0 -g`) and Release (`-O2 -DNDEBUG`) profiles, mapped paths,
   static link policy and zero PE timestamp. Compile the unmodified upstream
   algorithm in its default modulo configuration (`NO_DIVIDE` undefined).
   Record actual flags, macros, compiler defaults, startup objects, linker/map,
   sections, imports and archive members. Preserve optimizer-generated helpers
   or unexpected forms as inventory. [Builder and configuration](../../../../tests/differential/README.md#build-and-inspect)
2. Use one bounded driver with a named selected root, a case index, fixed guest
   buffers and a result record. Each invocation initializes the same bytes,
   calls upstream and captures the full checksum, status and buffer observations.
   The Windows driver invokes that root and serializes the observations outside
   it. Record the driver's startup/output dependencies and the transitive
   dependencies from the selected root separately. Debug and Release each get
   their own PE and map. Build each twice and require identical SHA-256 values.
3. Inventory the linked paths from the named root, the upstream body or its
   inlined ranges, and every callee. Bind roots, bytes, relocations, branch
   targets, helper calls and unresolved targets to image offsets. Inspect Win64
   argument passing (32-bit Adler seed, 64-bit guest pointer and 64-bit length),
   32-bit checksum return, shadow space, alignment, saved registers and stack
   bounds. Verify buffer extents, data permissions and lifetime, code immutability,
   TLS/unwind metadata, dispatch and imports. Record which requirements come
   from image admission, which from execution and which only from the reference driver.
4. Map exact form/width/operand and memory effects to existing owner evidence.
   The arithmetic, alias, flags, join and stack observations cover only named
   shapes. Managed exact-width and crossing-rejection evidence has production-path
   and configuration limits. Ordinary CPU evidence for add or shift cannot
   establish an entire checksum loop. Use the [qualification contract](../../../instruction-qualification.md)
   and [capability dispositions](../int2/int3-handoff.md#complete-capability-matrix-handoff).

**Completion evidence:** reviewed source/driver/corpus hashes, exact toolchain and
commands, both reproducible PE hashes and maps, target/ABI and dependency inventory,
per-obligation evidence or gaps, and build time/peak-memory measurements with method.
Candidate gaps include compiler-generated reduction arithmetic, vectorization,
recovery closure, stack usage, import admission and result capture. Their presence
requires binary evidence. Record the first unsupported dependency with its owner
and stop admission there. Any reduced compiler variant receives a new identity
and scope. General ISA completion, shared recovery, dynamic loading, general stack
growth and production implementation changes are outside this inventory.

## Second implementation task — compare the selected computation

**Entry gate:** a reviewed inventory and a qualified route for every required
obligation, including a way to observe the result record. If a prerequisite is
missing, finish its bounded owner task and repeat the affected inventory first.
The differential owner coordinates exact-PE reference and result comparison.
CPU/MEM/EXEC supply semantic and lifetime evidence. HOST/BUILD bind target,
products and configurations. Use native Windows x64 for the independent reference
and the established native macOS ARM64 roles for the translated results.

| Observation | Acceptance rule |
| --- | --- |
| Inputs | Freeze case IDs, order, byte arrays, lengths, initial Adler state and chunk boundaries. Cover valid buffers of lengths 0, 1, 15, 16, 17, 5,551, 5,552, 5,553 and multiple blocks plus a tail. Use all-zero, all-255, alternating, incremental and fixed-seed bytes. Include seed 1 and a valid prior checksum for continuation. |
| Value and memory | Execute identical PE bytes for each configuration. Compare all 32 checksum bits, driver status, full input contents and guard regions on Windows and macOS. Compare complete and chunked calls as a supplementary invariant. Add a negative control that changes one checksum bit above the low byte and a separate guard-byte mutation. The comparison must reject both. Use valid pointers throughout, including zero length. |
| Boundaries | Keep guest invocation, guest result, observer status, process outcome and cleanup evidence distinct. Fail closed on missing rows, stale binaries, mismatches, unknown targets, guard changes, timeouts, incomplete reference capture or unconfirmed retirement. A short exit code loses checksum bits. |
| Evidence and cost | Retain raw captures and receipts for Debug and Release and both required native optimization paths. Bind all records to source, PE, toolchain, runner, observer and corpus hashes. Record compilation/execution costs and memory, including failed cases. Reuse the ordinary qualified roles. Budget and obtain approval for any additional runner campaign before scheduling it. |

Accept only the frozen driver, selected entry, corpus, configurations and observed
effects. Whole-process return, general zlib, compression, files, guest threads and
other compiler profiles require their own consumers and evidence.

## Workload ladder

Choose among the following profiles using an actual binary and a scenario with a
measurable result. The classes express increasing application scope. They permit
independent branches, including a read-only utility that never needs multi-image
execution. Each row gives the entry condition, owner, existing maturity, acceptance
evidence, runner and exclusions for the proposed slice.

| Class and entry condition | Owners, maturity and required capability | Evidence for completion and runner boundary |
| --- | --- | --- |
| A0 · Existing controlled fixtures | CPU/MEM/EXEC/BUILD retain named per-form, memory and lifecycle claims. Use current-applicable owner inputs and preserve failures. | Existing ordinary reference/native roles and negative controls retain each named claim. No application claim. |
| A1 · Compiled-C calculation | Complete and accepted for the frozen zlib 1.3.1 Adler-32 selected root. | Reproducible Debug and Release PEs, exact recovery and dependency closure, and 40 matching native comparisons against 20 Windows records. [Accepted evidence](../../application-workloads/a1-2/README.md) |
| A2 · CRT-dependent CLI | Select a named tool/build once startup or argument handling is the practical demand. RTP/CRT/EXEC and HOST own startup, allocator, argv/environment, outputs and termination. Existing startup coverage is fixture-specific. | Freeze inputs and environment. Compare native Windows and ARM64 streams, status, initialization and cleanup for success and errors. Exclude general CRT, file and loader coverage. |
| A3 · Read-only file utility | Select a real synchronous reader. FS/IO, MEM and runtime resource owners implement the accepted FS-P1 slice. Sharing, access, cursor, buffer lifetime and settlement apply from first open. | Controlled file tree on Windows and ARM64. Match reads, EOF, error precedence, cursor, close/sharing effects and untouched file bytes. Exclude create/write and general asynchronous I/O. |
| A4 · First composition demand | Choose a frozen EXE/provider pair when imports require it. REC/RTP/EXEC own binding, one shared data instance, rollback and retirement. If actual demand is concurrency, MEM/EXEC first need the accepted all-access and lifecycle discipline. Both profiles have open implementation and evidence gates. | Compare Windows/ARM64 cross-image state and refused bindings, or the selected thread scenario with complete access and lifetime observations. Keep single-thread delivery available. Exclude dynamic loading and general concurrency. |
| A5 · Bounded graphical application | Select one window, input sequence and rendering path. RTP/HOST/EXEC own callback, thread affinity, event and buffer lifetimes. The chosen bridge needs qualification. | Repeat input on Windows and ARM64. Match state or frame checkpoints and shutdown/resource release. General graphics APIs and other backends are deferred. |
| A6 · Open-source game | Pick a redistributable build and assets with a finite, repeatable scenario. Compose only observed CPU, service, graphics and resource requirements under their existing owners. Application-level evidence is outstanding. | Bind input replay, asset/build hashes and selected state/frame/save observations on Windows and ARM64. Limit admission to the named scenario and enabled features. |
| A7 · More complex applications and games | Choose the next program or mode from observed load, compile cost or missing behavior. REC/BUILD and each demanded runtime owner bound dependency and resource growth. Feasibility awaits measurements. | Match late checkpoints and final effects on the declared reference/native runners within a measured budget. Release only the demonstrated scenarios, with explicit exclusions for unknown targets and executable mutation. |

### Initial release priorities

Across the ladder, protect correctness and safety in supported behavior first.
Then complete the current real application scenario, expand useful coverage,
optimize measured costs, address uncommon unsupported cases and finally prepare
for future platforms.

Move lower-priority work forward when evidence shows it blocks the named
scenario, violates an existing limit or breaks a supported guarantee. Record
the dependency and evidence in the plan. The [two-slot limit](#two-slot-execution)
still applies. This order changes no active assignment, runner priority or
allocation. Use the
[blocker guidance](../../../../AGENTS.md#handling-the-next-blocker) for individual decisions.

### Application progress

For each scenario, link the evidence for the exact build and input. State its
scope and the furthest stage demonstrated. Distinguish recovery, code emission,
native build, execution and a match against all required reference effects.
For A2 this includes both success and error paths under the
[proposed comparison boundary](../../application-workloads/a2-1/handoff.md#proposed-a22-qualification-boundary).
Retain failed observations and mark unknowns.

A synthetic pass can establish a prerequisite. Only application evidence
advances the scenario. For example, the
[qrencode admission replay](../../application-workloads/a2-crt1/implementation.md#application-admission-and-predecessor-controls)
showed a new service binding while recovery remained incomplete in both builds.

Where evidence exists, report counts of distinct applications and scenarios
that translate, run and match. Count build variants separately from applications.
Include application-specific changes needed for each port and measured
translation and runtime costs. Use existing reports without starting a new
dashboard or measurement campaign.

## Two-slot execution

At INT.3 planning, the architecture slot contained documentation and CI.5 owned
infrastructure correction and native runner priority. A1 has completed the PE
inventory and selected-computation qualification planned for **Slot A**. **Slot B** stays
available for the first independently demonstrated prerequisite or a bounded
infrastructure correction. If Slot A is blocked, record the binary, first failing
stage, owner, invariant and smallest independent acceptance test before assigning
Slot B. A follow-up occupies its parent's slot. Idle capacity creates no obligation
to launch another task.

For a measured compilation bottleneck, BUILD/REC may deliver serial exclusive-body
units before shared-block recovery. Require frozen summaries, one definition owner
per realization, equivalent native calls/effects and mixed-snapshot refusal.
The existing monolithic route remains available for A1. Synchronous files precede
general async, a frozen pair precedes dynamic loading, actual demanded forms
precede broad ISA work, single-threaded workloads precede general guest threads,
and a concrete graphical pilot precedes a general abstraction.
[Typed dependencies and ordering](../int2/dependency-analysis.md#typed-edge-register)

## DECOMP — Developer-assisted decompilation

**Future, unscheduled.** DECOMP sits outside the A1–A7 ladder and occupies
neither execution slot. A6 and A7 could supply examples without creating
dependencies in either direction.

Why does a player move faster at higher frame rates? A maintainer of an old
game could inspect and annotate one recovered function without the original
source and discover that it adds a fixed distance each frame.

A read-only, C-like view of selected functions could show branches, loops,
calls and memory accesses where evidence permits. Developers could trace
expressions to the exact input build and guest instructions. The view
would keep unknowns visible and distinguish recovered facts, inferred
types and names, and developer annotations.

Forge’s [recovered control flow and call evidence](../../../program-architecture.md)
could complement LLVM IR for expression analysis. Optimization can obscure
original locations, and generated runtime checks can resemble game logic.
The representation and integration point remain open.

Exact recovery of the original C or C++ cannot be guaranteed. Compilable
output, richer C++ recovery and developer-authored replacements are separate
possibilities. Inferences never authorize execution. Any executable change
requires separate authorization and validation under the
[PATCH contracts](../../../binary-transformation.md).

Revisit only when a reproducible workload raises a concrete maintenance
question. A feasibility study could use a function with known source to
test whether a developer can explain its behavior from the view and trace
the relevant condition or update to the original instructions.
