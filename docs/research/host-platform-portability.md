# Host platform portability and native Windows execution (HOST.0)

**Architectural investigation and proposed contracts.** Windows x64 → macOS
ARM64 remains Forge's sole production implementation target. This change adds
research documents and isolated mechanism probes. It changes no production
compiler/runtime, admission rule, public ABI, toolchain pin, workflow or required
check. Native Windows, Windows ARM64, Linux hosts and Windows x86 guests remain
unimplemented or unqualified as described below.

**Audited baseline:** `main` at
[`20b0d8d984ec8a35e253c034d59194d252bf93bb`](https://github.com/RecastIR/forge/commit/20b0d8d984ec8a35e253c034d59194d252bf93bb),
resolved on December 8, 2026. All current-source statements refer to this
baseline unless another immutable revision is named. Historical reports retain
their original baselines and statuses. A research merge is not implementation or
adoption of every proposal inside it.

## 1. Findings and recommended direction

**Windows x64 is a credible next native host for Forge's existing bounded guest
profile, but changing an LLVM triple is insufficient.** The guest decoder,
recovery and semantic lifting already have substantial separation from generated
native code. Guest virtual addresses are distinct from native pointers; guest
registers and flags have explicit representations; native C service adapters
sit behind the guest ABI. Preserve those boundaries and add narrowly owned host
mechanisms at the consumers identified by the source audit.

The material work is explicit target selection and native layout agreement;
COFF/PE generation, verification and linking; compiler input/publication on
Windows; runtime output/resource and process-startup adaptation; and independent
qualification of generated execution. Same OS and ISA provide useful comparison
conditions, not permission to expose native pointers, HANDLEs, TLS slots,
callbacks or host process termination as guest state.

**Recommend hybrid runtime integration:** existing guest semantics and state
owners remain authoritative; selected operations use native Windows mechanisms
through explicit adaptation and independently qualified contracts. Keep one
compiler pipeline and one guest process/address-space authority. Do not create
a second Windows-specific compiler, duplicate guest runtime, universal platform
layer or direct-execution fallback.

The memory baseline is especially important. MEM.2a.1–4 implement logical
allocation/backing/view identity, sparse guest page state, transactional
publication and guest commitment accounting. They do **not** implement a native
VM backend. Accepted Darwin `mmap` backing and retained logical decommit are
MEM.2b work. Windows can first host the current ordinary-storage profile; native
reservation/commit/protection/alias mechanisms need their own bounded gates when
those consumers arrive. [Current MEM status](../guest-memory-architecture.md)

Same-ISA semantic recompilation remains the intended path:

> Original Windows x64 PE → Forge recovery and lifting → target-specific LLVM
> IR → Windows x64 COFF object → newly linked Windows x64 native executable.

HOST.0 does not complete or execute that integrated path. Its standalone LLVM
experiment isolates object-generation feasibility; all absent native and
integration evidence stays explicit in the experiment package.

### Deliverable map

| Deliverable | Canonical record |
| --- | --- |
| Architecture, baseline, alternatives, ownership and implementation sequence | This report |
| Source-level host assumptions and qualification requirements | [Source audit](host-portability/source-audit.md) |
| Guest/host configuration, profile admission, native layout and artifact identity | [Target configuration proposal](host-portability/target-configuration.md) |
| Windows memory, execution, resources, compilation and loading | [Windows mechanisms](host-portability/windows-mechanisms.md) |
| Portable/direct/hybrid integration and delegation categories | [Same-OS integration assessment](host-portability/windows-mechanisms.md) |
| Three-path comparison, observations, normalization and failure localization | [Differential qualification](host-portability/qualification.md) |
| Preservation scope and future PATCH handoff | [Preservation profile](#7-game-and-application-preservation-profile) |
| Original probes, declared inventory, raw observations and reproduction | [Experiments](host-portability/experiments/README.md) |
| Decisions, unresolved questions and HOST roadmap | [Decision register](#8-proposed-decision-register) and [roadmap](#10-host-implementation-roadmap) |
| External primary sources and their claim scope | [Upstream source inventory](host-portability/upstream-sources.md) |

## 2. Baseline and cross-track reconciliation

Existing production behavior is established by the current source, not by the
word “current” inside an older research snapshot. The following merged inputs
were reviewed for their applicable contracts and limitations:

| Track | Baseline input | Status relevant to HOST.0 |
| --- | --- | --- |
| ARCH | [ARCH.1](guest-architecture-extensibility.md), merge `9ace454c1d59d037589c77b853e04d4f00e264c8` (#55) | Guest-width/ABI investigation; PE32/x86 support remains future work. Wide carriers and shared ownership do not establish a second guest. |
| CPU | [CPU.0](guest-cpu-architecture.md), merge `34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f` (#62); [CPU.3a](guest-instruction-qualification.md), `a80d4fccdd1e6f93876c5d6f3222e9cd508c99ad` (#65); [adopted qualification](../instruction-qualification.md), `c75ee7fdc8ca70f7236541d273f80a058785761b` (#68) | Direct ISA-specific lowering and existing selectors remain admission authority. CPU-D9/CPU-QI requirements are adopted; full state observation and complete x64 certification are not present. |
| MEM | [Memory architecture](../guest-memory-architecture.md); MEM.2a.4 merge `42b8012257599681e17d3b3e7fe399e049f898f6` (#67) | One logical address-space authority with explicit identities, page state, transactions and commitment accounting is implemented. Native sparse backing and general VM/access work remain MEM.2b. |
| EXEC | [EXEC.1](guest-execution-state-research.md), `6b6c6714160061b1969efb3c4fdab07ef82e4f6d` (#41); [EXEC.2a](managed-fault-effect-qualification.md), `0f5c3459935a69b7bf609a48b7413ff116f83263` (#42) | Preserve native call chains, mixed state ownership, tagged faults/terminal results and bounded managed effects. General guest exception dispatch, resumable contexts and nonlocal control remain absent. Historical EXEC.2a results are not new HOST evidence. |
| CONC | [CONC.1](concurrent-guest-execution-research.md), `df67f304106ecbfe0275df1dbf28e78c05eb6460` (#40) | Detailed protocols remain proposed. Preserve current single managed chain and distinct authority, storage lifetime and mutation completion. A native Windows thread primitive cannot enable concurrent guest execution by itself. |
| IO | [IO.1a](guest-resource-architecture.md), `2f27727a35f56a1d9977e38c3af7a4a58bffe594` (#61); [IO.1b](guest-io-execution-architecture.md), `3ffe6a11a83e39018089deffb89769ef93601ea8` (#64) | Resource/operation architecture is research, awaiting owning reconciliation/implementation. Current production output is bounded captured standard streams; general resource tables and async operations are not inferred. |
| FS | [FS.1](guest-filesystem-architecture.md), `ba7b67f806896349065ead040185287b59294144` (#66) | Proposed namespace/open/share model with native mechanism evidence at its recorded producers. No production guest filesystem API expansion. |
| NET | No merged NET implementation or report in the audited baseline | Active NET.1 is listed separately below. Socket-backed native output is not guest Winsock support. |
| RTP | [Provider architecture](../runtime-provider-architecture.md), `d291a0a20f0a46abf77f4e060b669fd4cf5c6b67` (#52), plus its RTP.1/1a/2a/2b evidence and [RTP.4a.0 reference](multi-image-reference-qualification.md) | Accepted selective reuse direction; the service catalogue remains the native signature authority. General provider composition, guest DLL execution and dynamic loading remain proposed/deferred. |
| BUILD | [BUILD.0 architecture](compilation-scalability-architecture.md), `4726d08f9c27431ac1067423f9a8346ac30bc6c6` (#63); historical binding `20b0d8d984ec8a35e253c034d59194d252bf93bb` (#69) | Current emission is monolithic. Host identity must reach future artifacts and evidence; HOST.0 adds no competing unit/cache model. |
| CI | [Runner/testing policy](../testing.md), [CI audit](ci-performance-audit.md); merges #31–38 through `cf96dde35f241b44c5a81ebffb93be7256016994` | Retain existing macOS allocation budget, native/reference stage ownership, required gate and explicit host/toolchain identity. Windows reference execution does not mean Windows Forge execution. |

### Active work inspected separately

These snapshots were open and unmerged when inspected on December 8, 2026. They
are not incorporated into the audit baseline or treated as established contracts.
Links below bind the exact reviewed source rather than a moving branch.

| Work | Inspected head | HOST relationship |
| --- | --- | --- |
| [CI.4 / #70](https://github.com/RecastIR/forge/pull/70) | [`9c3e0405f914d4cb5da0ab6d715e7a5cf8f17256`](https://github.com/RecastIR/forge/tree/9c3e0405f914d4cb5da0ab6d715e7a5cf8f17256) | Reported reference-process completion problem; informs the need to distinguish raw PE entry return, thread exit and process termination. Proposed fixture/observer changes are not assumed applied. |
| [NET.1 / #71](https://github.com/RecastIR/forge/pull/71) | [`f4cfc249ea77f25c4431c8571d36a0ea489fad23`](https://github.com/RecastIR/forge/blob/f4cfc249ea77f25c4431c8571d36a0ea489fad23/docs/research/guest-networking-architecture.md) | Proposed socket/transport/operation boundaries are compatible inputs to IO.2a. They do not add host or guest networking support to this baseline. |
| [CPU.3c / #72](https://github.com/RecastIR/forge/pull/72) | [`5069371c41488aeb38ea6f8e844b14395219b6e0`](https://github.com/RecastIR/forge/blob/5069371c41488aeb38ea6f8e844b14395219b6e0/docs/research/cpu3c-implementation.md) | Independent reference execution, deterministic reset and bounded architectural projections are prerequisites to consume once accepted. A successful source inspection is not hosted acceptance. |
| [BUILD.1 / #73](https://github.com/RecastIR/forge/pull/73) | [`2791dca3e26dfd0ce2f388c19606e3861de67122`](https://github.com/RecastIR/forge/blob/2791dca3e26dfd0ce2f388c19606e3861de67122/docs/research/compilation-unit-contracts.md) | Proposed coherent semantic snapshots, body/support ABI and artifact identity should consume resolved host configuration. No partitioning or cache dependency is introduced for the first host. |

Later work must reconcile against the then-current accepted contracts. HOST.0
does not freeze parallel tracks at these snapshots or require their research PRs
to merge before this report can be reviewed.

## 3. Present architectural dimensions

| Dimension | Explicit representation today | Coupling or missing boundary |
| --- | --- | --- |
| Guest ISA / mode | AMD64 PE admission, x86 decoder and typed x86 instruction/effect machinery | Windows x64 is implicit in many public/compiler execution and service types; there is no admitted selectable guest profile. |
| Guest address width / ABI | 64-bit guest carriers, x64 register and stack rules, `win64` service catalogue and explicit guest fields | Width is not a native-pointer permission. Future x86 serialization, handles, callbacks and layouts need specialization. |
| Guest format | LLVM COFF/PE parser, PE32+ metadata and input policies | PE unwind/startup facts are legitimately guest-specific; they must not be repurposed as native PE output policy. |
| Guest OS semantics | Win32/legacy CRT implementations and process state behind the runtime ABI | Concrete Darwin descriptor types appear in compatibility owners; native mechanism types need a narrower ownership boundary. |
| Host ISA / layout | Emission explicitly constructs `arm64-apple-macosx11.0.0` and its data layout | Selection lives inside shared emission. Native execution structures are hand-described in LLVM; another host requires verified layout agreement. |
| Host ABI / format | Native C adapters, ARM64 Mach-O object checks and Apple linking | Output validation, symbol/relocation/unwind rules, runtime archives and startup are not selected through an independent target model. |
| Host OS capabilities | Narrow Darwin I/O and wait code, native C++ storage/synchronization, POSIX compiler input/publication and Darwin startup | No native VM backend, general host exception recovery or dynamically selected capability interface exists. Missing implementations must not be presented as abstractions already available. |

The [target configuration proposal](host-portability/target-configuration.md)
separates these axes and adds the frequently missed build-machine versus
execution-host distinction. Its profile table covers every requested guest/host
combination without making implementation commitments.

## 4. Minimum architectural boundaries

These are proposed responsibilities at existing component seams, not a request
to add all the named types or virtual interfaces now.

| Owner | Inputs, outputs and lifetime | Required invariant and error boundary |
| --- | --- | --- |
| Guest executable loader | Own immutable input snapshot and observed PE facts; publish validated image interpretation | Guest format/machine disagreement is rejected; never reinterpret native output as guest input merely because both are PE. |
| Guest architecture frontend | Decode admitted guest mode/features and supply typed instruction effects, widths and provenance | Guest semantics remain independent of native ISA; unknown or unsupported forms remain explicit. |
| Guest ABI / execution model | Call/return geometry, guest state, origins, continuations and service argument/result interpretation | Guest stack, guest registers and native frames/registers are distinct. Reuse EXEC ownership; no second state authority. |
| Shared recovery/lifting | Consume guest facts, selected entry/provider contracts and coherent proofs; emit for resolved native layout | Preserve recovery admission, control/effect order and checked memory. No same-ISA direct instruction path. |
| Guest OS/provider owners | Guest API/CRT behavior, errors, handles, namespace, state and callbacks | Native capabilities implement the contract, never redefine it. Keep one signature/state/allocator authority. |
| Host target selection | Immutable resolved native target/ABI/product/runtime/toolchain description | Derive one consistent layout before target-sensitive IR. Reject mismatched runtime/artifact requirements. |
| Host memory mechanisms | Own concrete native storage/mappings; lend scoped canonical byte spans under core ownership | Core alone publishes guest allocation/page/view state. Host faults and native VM commitment do not replace guest faults/accounting. |
| Host execution mechanisms | Native routing/TLS, waits and eventual thread attachment/retirement mechanisms | Guest thread/invocation identity and terminal policy remain in core/compatibility owners. No arbitrary context resumption or guest callback on an unadmitted thread. |
| Host resource mechanisms | Own native descriptors/HANDLEs/SOCKETs and return effect/error observations | Preserve acquire/borrow/settle/release order and distinct close functions. Bind publication to the original guest resource/memory incarnation. |
| Native object/executable output | Generate and verify target-specific formats, symbols, relocations, native unwind and link dependencies | A valid object or successful linker is necessary but insufficient for runtime or guest correctness. |
| Host startup | Native loader/CRT entry, runtime invocation, result reporting and final native process policy | Embedding APIs do not call host `ExitProcess` for guest exit. Dedicated executable termination occurs only after Forge cleanup and the selected native startup contract. |
| Build-machine file/process substrate | Open/snapshot native compiler inputs; invoke tools; stage and publish outputs | Preserve input identity/alias prevention and publication transaction on Windows, including wide paths and replacement/sharing failures. This is not guest FS. |
| Qualification owners | Independent references, native execution, raw captures and reviewed comparison policies | Exact required inventory; no failed/skipped target promoted to qualification; historical integrity separate from applicability. |

The first concrete resource interface should expose what current standard-stream
consumers need: an owned output capability, borrowed operation access,
classification required by that guest contract, bytes transferred and a captured
native error. It should not export a generic `uintptr_t` as both descriptor and
HANDLE, or pre-create APIs for every future OS resource. New filesystem/socket
consumers compose with IO's owning contracts when accepted.

The first host-memory interface should serve the actual allocation class in its
consumer. Do not force private reservation, section-backed aliases and
ordinary fully committed storage into one native “decommit” operation. In
particular, host shared-section rules differ from private `VirtualAlloc`
reservation. Retained guest decommit and explicit zero-before-recommit remain
MEM semantics. [Windows assessment](host-portability/windows-mechanisms.md)

## 5. Same-ISA recompilation assessment

**Source-level feasibility: favorable for the admitted subset. Integrated
feasibility: unqualified.** Integer/flag operations and checked accesses are
already expressed in LLVM rather than retained guest opcodes. The shared
pipeline can in principle emit x64 native code after the host boundaries above
are supplied. There is no source-level justification for duplicating recovery
or removing the guest context just because the native CPU has similarly named
registers. [Source audit](host-portability/source-audit.md)

| Requirement | Existing mechanism to preserve | Windows x64 qualification still needed |
| --- | --- | --- |
| Registers and flags | Explicit guest GPR/origin storage, compiler-held flags and defined observation boundaries | Parent-register/preserved-state and flag observations across baseline/O2; native registers or SEH contexts cannot stand in for guest state. |
| Memory | Guest ranges resolve through core or qualified proofs; logical permissions and backing identity remain authoritative | Native layout/endian/alignment and atomic/helper interactions; native x86 memory ordering cannot repair invalid LLVM/C++ assumptions. |
| Control flow | Recovered admitted edges, checked indirect/callback targets, protected return slots and tagged outcome propagation | Same admitted direct/recursive/tail/callback behavior on Windows, including terminal and failure paths. |
| Calling convention | Guest register/stack extraction and catalogue-controlled native C adapters | Microsoft x64 native argument/home-space/alignment/preservation/result rules, aggregate restrictions and matching native runtime artifacts. |
| Guest stack | Guest memory and origin/return protection distinct from native call stack | Nested calls/callbacks, limits and cleanup; no execution on a raw original guest RSP. |
| Execution transitions | Existing one managed chain, native TLS routing and invocation checks | Correct native attachment, failure/retirement and no continuation after guest terminal results. |
| Providers | Existing guest semantics/state domains and source-backed bindings | Explicit Windows mechanism adaptation, error preservation, original-binding publication and callback policy. |
| Native unwind | Host frames generated under selected host ABI | `.pdata`/`.xdata` correctness for generated frames. This does not implement original PE exception dispatch or unwind. |

ARM64-specific assumptions are concentrated in target selection, product
verification, Apple tools and native test plumbing, but shared code also relies
on little-endian loads, concrete native context layout and explicit alignment
rules. Both proposed first hosts are little endian and 64-bit; those coincidences
reduce implementation work without proving equivalence. `musttail`, calling
conventions, attributes, pointer assumptions and atomic lowering must be checked
under the actual target and codegen options. Do not optimize once for Darwin and
substitute a Windows triple afterward.

### Routes that are different products

| Route | Relationship to HOST.0 |
| --- | --- |
| Same-ISA semantic lifting | Intended path; newly generated instructions implement the admitted guest contract. |
| Direct execution of guest instructions or a host fallback | Does not exercise Forge lifting; excluded from the proposed admission path. |
| Binary rewriting/trampolines | A possible separate patching technique; not evidence for semantic recompilation. |
| Native import forwarding | A provider strategy only when the full guest contract and adaptation are qualified; not a replacement for lifting. |
| Emulation/compatibility execution | Useful as a separately identified reference where appropriate; not native Forge-host execution evidence. |

## 6. Native Windows capability and delegation conclusions

The [detailed Windows assessment](host-portability/windows-mechanisms.md)
compares private memory and mapped views, protection/placement, threads/TLS,
cooperative cancellation, synchronization, native exceptions/unwind, HANDLE and
socket ownership, filesystem sharing/deletion, async completion, LLVM/COFF/PE
generation, loading and startup. Its primary-source references establish native
capabilities; applicability to Forge is explicitly an architectural inference
until the named gate is run.

The key conclusions are:

- Native reservation and commitment are usable mechanisms, but guest permission,
  commitment accounting, canonical backing and alias lifetime remain core state.
  Multiple guest aliases can refer to the same canonical native byte range;
  they do not require native alias mappings just to preserve guest identity.
- A native HANDLE, SOCKET, pointer, TLS index or function address must remain
  backend-private unless a specific guest representation/adaptation contract
  admits it. Matching width is not such a contract.
- Capture native errors immediately around the native operation, then map and
  publish the guest result at the correct boundary. Internal native calls must
  not accidentally overwrite guest last error or CRT errno.
- Cancellation requests and resource close are distinct from operation
  completion. Native facilities do not release Forge's obligation to retain
  buffers, operation state and original bindings until settlement.
- A native exception from generated code cannot be relabeled a guest exception
  without precise attribution/effect state and an admitted dispatcher. Preserve
  explicit checked guest failures and the existing native-failure boundary.
- A dedicated Windows executable needs explicit native startup/retirement
  semantics and full guest exit-value observation. Guest process exit in an
  embedded runtime must not kill the embedding process.

No native-delegation category is promoted to “established equivalence” by this
research alone. Existing pure guest algorithms may be reusable with their
existing evidence; a new native API delegation needs its own complete contract.

## 7. Game and application preservation profile

Windows-to-Windows recompilation is a useful prospective product because it
allows regeneration, inspection, selected runtime replacement and reproducible
application fixes while exercising independent host and guest dimensions.
Feasibility is bounded by recovery, instruction coverage, runtime services and
external application dependencies. HOST.0 contains no commercial-game
compatibility, performance or application-scale compilation claim.

| Scenario | What recompilation can contribute | Additional owner/dependency and honest limit |
| --- | --- | --- |
| Legacy Windows x86 application in a native x64 executable | Generate native x64 code while maintaining 32-bit guest state/address rules | ARCH/CPU x86 frontend, ABI, PE32 loader/layouts and providers; guest pointers and overflow behavior remain 32-bit. It does not automatically create a large-address-aware application. |
| Windows x86/x64 on Windows ARM64 | Regenerate admitted semantics for another native ISA | Windows ARM64 ABI, runtime/unwind/memory-event qualification and guest coverage. Equal OS APIs do not qualify cross-ISA behavior. |
| Obsolete runtime dependency | Preserve translatable embedded runtime code or select a coherent qualified RTP implementation | Exact CRT/API version, state domain, allocator family, callbacks and data imports matter. The modern host's DLL is not automatically the intended old contract. |
| Changed OS behavior | Apply an explicit compatibility profile or guest API adaptation | Requires documented/measured expected behavior and specific provider work; recompilation alone cannot infer what an application intended. |
| Community patch at compilation time | Apply reviewed image/function/semantic transformations before native generation, with exact provenance | Future PATCH ownership, original image identity, expected original bytes/proofs and an explicit changed-behavior contract. Patch ordering/conflicts and stale applicability must be checked. |
| Selected function replacement | Replace a known admitted function under a matching guest ABI/effect/state contract | Callback/indirect targets, address identity, data references, exceptions and allocator ownership must remain consistent. A matching native C signature is insufficient. |
| Instrumentation/tracing | Insert observations at qualified guest sites and transitions | Preserve registers/flags, side-effect order and provider/callback behavior; instrumentation cost/timing effects remain visible and can change some workloads. |
| Reproducible regeneration | Bind input, patches, configuration, providers, toolchain and output identities | BUILD owns artifact identity/reuse. Deterministic inputs and toolchain choices are necessary; bitwise reproducibility must be measured, including linker timestamps, paths, build IDs and signing. |

Graphics APIs, audio/middleware behavior, window/input services, networking,
external assets/configuration, installer assumptions and extra guest modules
are separate dependencies. Current DLL inspection is not guest DLL execution.
Dynamic code generation, executable mutation or unknown control flow cannot
silently select a native fallback to make preservation succeed. Unsupported
mechanisms remain explicit. DRM circumvention, anti-cheat bypass, obsolete
kernel-driver implementation and Win16 compatibility are outside this profile.

### Handoff to PATCH

Recommend that PATCH define one transformation chain over immutable original
image identity and admitted semantic sites. Each patch should name its origin,
applicability preconditions, target image/bytes/function, ordering/conflicts,
ABI/effect/ownership obligations, changed observations and output provenance.
Retain unpatched reference evidence separately; a deliberate behavior change
requires a new reviewed expected contract. Never make a failed original test
pass by silently replacing its expectation with patched output.

Patch selection belongs before the affected recovery/proof/emission boundary;
invalidate exactly the dependencies the change can affect, conservatively at
first. Runtime provider replacement belongs to RTP's coherent state-domain
contract. Native host selection belongs to HOST. BUILD owns the resulting
artifact identity. This is a boundary recommendation for future PATCH research,
not patch infrastructure implemented by HOST.0.

## 8. Proposed decision register

All HOST-D decisions below are **proposed**. Accepted existing owner contracts
are preserved and linked; this report does not silently amend them.

| ID | Recommendation and reason | Alternatives / tradeoff | Owner and admission evidence |
| --- | --- | --- | --- |
| HOST-D01 | First additional execution host is Windows x64 for the existing Windows x64 guest subset | Linux is also plausible; Windows provides same-OS and same-ISA comparison but introduces native ABI/CRT and input/publication work | HOST.1–3; integrated R/W/D results required |
| HOST-D02 | Resolve guest interpretation and host target independently, with explicit compatibility constraints | A triple flag is smaller but omits guest runtime, native ABI and artifact identity; an arbitrary cross-product is unjustified | Target configuration and CPU/ARCH; negative profile/layout tests |
| HOST-D03 | Retain one shared recovery/lifting pipeline and normal guest state/memory path on same ISA | Direct guest execution avoids work but bypasses the intended semantic pipeline and cannot provide this qualification | HOST.2c; actual PE-to-PE provenance and effects |
| HOST-D04 | Default to guest-owned semantics plus selectively adapted native mechanisms | Portable implementations alone may duplicate useful OS facilities; direct delegation leaks identity/ABI/state and version behavior | RTP/IO/HOST; per-service equivalence evidence |
| HOST-D05 | Isolate current concrete host consumers before adding general platform interfaces | Per-OS compiler forks duplicate semantics; a universal PAL front-loads unneeded abstractions | HOST.1; Darwin preservation and dependency audit |
| HOST-D06 | Preserve core memory ownership and initial current storage profile; introduce native VM per allocation class with MEM | Uniform native reserve/commit/decommit cannot represent all shared/private backing semantics; full native VM is not necessary for today's storage | MEM.2b + HOST.2b; transactional failure/alias/recommit gates |
| HOST-D07 | Keep native unwind/faults separate from guest exception delivery and resumable state | Native SEH is tempting on the same ISA but observes transformed host frames and incomplete guest state | EXEC/CPU/HOST; precise future exception consumer |
| HOST-D08 | Bind all consumed host/native ABI/toolchain facts into BUILD/RTP identities and CPU configurations | Triple-only keys admit stale/incompatible objects; duplicate HOST ledgers create conflicting authorities | BUILD/RTP/CPU; wrong-artifact and missing-evidence controls |
| HOST-D09 | Require independent original-Windows, translated-Windows and translated-Darwin paths for cross-host claims | A same-ISA pass helps localization but cannot establish cross-host correctness | HOST.3 and CPU owners; complete required matrix |
| HOST-D10 | Preserve guest width and explicit patch/provider provenance for preservation | Widening pointers by output target or silently replacing runtimes changes the program's contract | ARCH/CPU/PATCH/RTP; width, layout and changed-behavior qualification |
| HOST-D11 | Keep host process termination in dedicated startup policy, after Forge settlement | Native ExitProcess inside a guest service would bypass embedding and retirement rules; shell exit observations can truncate guest values | HOST.2a/2c + EXEC; full result and closure checks |
| HOST-D12 | Treat local alternative-toolchain objects as mechanism evidence only | Waiting for all native infrastructure gives no early evidence; treating cross-codegen as execution would overstate feasibility | Experiment receipts; exact version and explicit unexecuted inventory |

### Alternative architectures considered

| Design | Assessment |
| --- | --- |
| Change triple and linker command in place | Insufficient: leaves runtime native types, startup, product validation, native layout, build-machine file semantics and qualification implicit. Useful only inside an isolated probe. |
| Separate Windows compiler/runtime tree | Reject: creates duplicate guest semantics and ownership authorities, making same-input comparisons harder and fixes diverge. |
| Universal platform abstraction over every OS call | Defer: API name similarity does not define a common semantic/lifetime contract, and current consumers are much narrower. |
| Narrow host capabilities beneath existing owners, one resolved target | Recommended: moves demonstrated host responsibilities while preserving shared guest semantics and allowing consumer-specific qualification. |
| Native passthrough process on matching OS/ISA | Excluded from HOST's semantic-recompilation profile. A separate product would need explicit identity, lifecycle, qualification and user-facing claims. |

## 9. Unresolved questions and evidence gates

| ID | Question / risk | Next owner and resolving evidence |
| --- | --- | --- |
| HOST-Q01 | Exact first supported Windows version/SDK/native CRT and CPU-feature floor | HOST.1 chooses a bounded deployment profile; HOST.2 verifies artifacts and execution on it. No version range is selected by this report. |
| HOST-Q02 | Windows-hosted compiler support versus cross-generating Windows outputs first | HOST.1 makes build and execution hosts explicit; HOST.2a can first qualify objects/linking without promising a complete Windows developer toolchain. |
| HOST-Q03 | Native execution/descriptor layouts and body ABI compatibility on Windows | HOST.1 independent target-compiled layout oracle; HOST.2 ABI tests, including mismatched archives. |
| HOST-Q04 | Exact native storage realization for future sparse reservations and aliased mappings | MEM.2b/HOST.2b preserve D-P5–7, per-view guest state, zero/reuse and failure transactions. Windows mechanisms must be adopted in the owning contract at that consumer. |
| HOST-Q05 | Native API version behavior versus a historical guest platform profile | RTP/IO/FS/NET select each guest contract and measure required behavior; native availability alone never settles equivalence. |
| HOST-Q06 | Original entry return, CRT main return and explicit process exit | EXEC/startup plus the accepted successor to CI.4; full guest result, reference completion and resource cleanup witnesses. |
| HOST-Q07 | Generated native unwind and compiler exception paths | HOST.2a/2c inspect and exercise host frames; guest SEH/unwind remains a separate EXEC/CPU consumer. |
| HOST-Q08 | Cross-host pointer/atomic/alignment behavior and optimization assumptions | CPU.4/CONC/MEM + HOST.3 for the exact admitted events; stronger host hardware cannot validate invalid IR. |
| HOST-Q09 | Additional architectural observers and independent reference availability | CPU.3c acceptance and later CPU/EXEC observers. Missing fields stay explicit obligations. |
| HOST-Q10 | Full Windows production toolchain and target-native execution unavailable locally | Repeat mechanism probes with the Forge pin, then E2–E5 on actual target hosts; do not promote local cross-compilation. |
| HOST-Q11 | Partitioning/cache identity integration | Reconcile with accepted BUILD.1/BUILD.3 at implementation; no partitioning prerequisite for the first host. |
| HOST-Q12 | Cost and reproducibility of a native Windows CI campaign | Measure a bounded HOST.2/3 consumer, preserve existing CI gates and distinguish OS/compiler/runtime from test-fixture failures. |

## 10. HOST implementation roadmap

The suggested decomposition remains useful with two refinements: qualification
design starts in HOST.1, and current ordinary-storage integration need not wait
for a full sparse-VM backend that does not exist on the primary host yet.

| Task | Concrete outcome and scope | Dependencies and acceptance boundary |
| --- | --- | --- |
| **HOST.1 — Host contracts and platform separation** | Make the current guest/host pair explicit; define resolved target and native ABI/layout checks; isolate demonstrated output, startup and build-machine file/process seams. Keep Darwin behavior. Select the first bounded Windows native profile and exact qualified-observation plan. | Current owner contracts; coordinate BUILD/CPU identities. Validate existing Darwin outputs and negative target/layout/archive cases. No second guest, universal PAL or new default host. |
| **HOST.2a — Windows native compilation and executable generation** | Generate and inspect COFF, link a minimal native Windows program with explicit target runtime/startup selection, verify PE machine/imports/unwind/subsystem and full result reporting. Qualify native caller/callee ABI and target layout. Distinguish cross-build from Windows-hosted compiler operation. | HOST.1; exact LLVM/linker/SDK/CRT. Native Windows execution mandatory for executable/ABI success; static COFF is an earlier result only. |
| **HOST.2b — Windows runtime mechanisms** | Implement the concrete native output/resource/startup/routing mechanisms required by today's guest subset. Qualify ownership/error/retirement and current ordinary backing. Investigate/implement sparse Windows storage only with MEM.2b's actual reservation consumer and accepted backing contract. | HOST.1; can run beside HOST.2a. No new guest APIs, guest threads or asynchronous completion framework merely to port the host. Transactional acquisition/failure and release evidence required. |
| **HOST.2c — Minimal integrated Windows x64 execution** | Run existing admitted Windows x64 PE fixtures through the real shared recovery/lifting path, new Windows product output and native runtime. Observe memory/control/provider/terminal effects. | HOST.2a + the needed HOST.2b mechanisms; CPU qualification prerequisites for selected observations. R and D remain independently available. Unsupported neighbors remain refused. |
| **HOST.3 — Cross-host differential qualification** | Complete the declared R/W/D matrix across baseline/O2, full native codegen settings, errors and negative controls; attach evidence to existing owner claims and CI gates. | Begin fixtures/observers in HOST.1; integrate on HOST.2c. Measure CI cost; retain all failed/absent results. Broader API/instruction/guest profiles remain separate work. |

Windows x86 guest support follows ARCH/CPU/ABI/provider work after its own
admission plan; it is not inserted into HOST.2. Windows ARM64 then varies host ISA
and ABI under the same configuration/ownership boundaries. Linux varies native
object format, calling convention and OS mechanisms. Each host still needs
specific implementations and tests: an interface accommodating a capability is
not evidence that another platform satisfies it.

## 11. Evidence and validation boundary

The [experiment package](host-portability/experiments/README.md) is the canonical
record of commands, tool versions, producer/source identities, configuration,
objects, assembly, raw observations, failures and unexecuted native/integration
work. It uses the shared historical evidence mechanism and an independently
selected producer configuration. It does not introduce a CPU support ledger.

### Actual bounded experiment outcome

The original producer commit
`1f2f0c7910e61b584a26c38791688e0b7ec7b20a`, retained in the
[exact producer-history archive](host-portability/experiments/historical/producer.bundle),
emitted both objects on Linux x86-64 using an installed LLVM **19.1.7** shared
library. The exact same synthetic LLVM input drives both targets. The fixture
has six integer arguments, wrapping arithmetic, a mutable global, a global
pointer relocation and an external call. It has no guest input or Forge runtime.

| Declared experiment | Observed result | Limit |
| --- | --- | --- |
| E1 Windows x64 | 740-byte COFF object for `x86_64-pc-windows-msvc`; retained IR/layout, assembly, symbols, relocations and native unwind sections | Cross-compilation/static inspection only |
| E1 Darwin ARM64 | 1,000-byte Mach-O object for `arm64-apple-macosx15.0.0`; same input with distinct native layout, symbol and relocation rules | Cross-compilation/static inspection only; probe deployment target differs from production's macOS 11 triple |
| E2 Windows executable | `not_run` | Windows native link/load/run and complete process termination remain a gate |
| E3 Windows memory | `not_run` | Reservation, commitment, protection and mapped-view alias mechanisms remain a native experiment |
| E4 Windows ABI execution | `not_run` | Assembly shows calling-convention choices, but no executing caller/callee preservation witness exists |
| E5 three-path differential | `not_run` | No original-Windows/Forge-Windows/Forge-Darwin integrated comparison was performed |

LLVM IR optimization was **not** run; native code-generation optimization level
was 2. This is one configuration per target, not baseline/O2 guest qualification.
The library version is older than Forge's **23.1.5** pin, which remains unchanged.
The result supports only the feasibility of these LLVM object-generation
mechanisms. Repetition on the configured toolchain and native integration remain
HOST.2 obligations. [Raw receipt and retained artifacts](host-portability/experiments/evidence/linux-llvm19-attempt1/receipt.json)

Evidence labels used throughout this report mean:

| Label | Conclusion it supports |
| --- | --- |
| Source audit | Behavior and coupling visible in the exact baseline files; cited tests describe assertions unless rerun explicitly. |
| Architectural inference / proposed | Reasoned design based on source and documented contracts; not implemented behavior. |
| Upstream documented capability | A named native/LLVM API contract under its documented conditions; not Forge equivalence. |
| Cross-compilation/static inspection | Actual generated object/assembly/layout observations for the recorded toolchain; no target process execution. |
| Native execution | Only an actual recorded run on the named target OS/ISA; none may be inferred from cross-compilation. |
| Production integration | Actual guest input through Forge's complete relevant path and runtime with applicable observations; not established by HOST.0. |

Publication CI, if run, remains distinct from the HOST native feasibility gates.
No skipped or unavailable experiment counts as successful qualification.
Validation commands and their actual results are retained in
[validation](host-portability/validation.md).

### Memory and Resource Safety

No production memory/resource lifetime is changed. The audit traces core
allocation/backing/view ownership, guest borrow boundaries, native output owners,
invocation TLS routing and startup retirement. The proposed Windows design keeps
native objects private and guest identity in the existing owners. It preserves
revocation-before-success, original-binding publication and cleanup that does
not invoke guest code after terminal retirement. New mechanism probes run in
bounded child processes and document their own LLVM object/context ownership;
their limitations and any failed attempts remain in the evidence package.

Native Windows memory, ABI, cancellation, exception and resource-retirement
claims remain unqualified until their named native/integration gates run. No
sanitizer result for production or a native target is implied by a document,
validator or cross-object pass.
